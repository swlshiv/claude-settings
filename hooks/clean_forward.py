#!/usr/bin/env python3
"""Fast-forwards a session's own clean checkout to origin/main at a start or an owner prompt.

Decision fast-forward-clean-start. `session_start.sh` runs this file at a startup or resume start, with the hook payload on
stdin, after its own fetch of origin/main. `local_time.py` calls `forward` for a prompt the owner typed, which moves only
to the origin/main already fetched and makes no network call (decision stale-install-cost).

The checkout moves only when all of these hold: it is on a branch; that branch, its upstream and origin/<branch> have no
commit that origin/main lacks (the two remote reads use the refs of the last fetch); it has no uncommitted or untracked file, no merge, am, rebase, cherry-pick or revert is in progress, it is no agent's worktree,
no other live session stands in it, and the session's process runs no agent, background
command, Monitor or Workflow, those launched before a `/clear` included. A checkout whose files show nothing to move (a detached
HEAD, no origin/main, a branch that is at origin/main or ahead of it on top of it, or a layout the files do not give)
is left with no git start. The move is
`git merge --ff-only --no-overwrite-ignore`, so an ignored file in the way stops it. A read that cannot answer holds the
checkout. A move prints one "moved X to Y, N commits" line. At a start, a checkout that could move but is held says why.

Cost: no timer, no long-lived process, and `forward` writes no file but git's own. At a start: one python start, and local git reads; no
fetch of its own. At an owner prompt: no network call, and no git start where the files
show nothing to move; else one git read for a branch that cannot move, and more local git reads for one that is behind.
A checkout that is behind and otherwise free also reads each transcript the session's process wrote. Each git call stops on a hang
(decision hang-stop).

`local_time.py` calls `behind_line` on every prompt, a notice or a peer's message included, after any move. Cost: no
network. No git start where the files show HEAD at or on top of origin/main, or HEAD and both tips as the checkout was
last judged.
Else up to 6 git reads, and <session_id>.behind is rewritten. The sixth is a `merge-tree`, run only when the line is about
to print; it writes the merged objects into the object store, and in a partial clone it may fetch the blobs it lacks. One
case is not kept and pays on each prompt: a branch 20 or more behind with no work of its own.
"""
import json
import os
import sys

import git_reads  # the one home of a hook's git read, its stop, and the session records

REF = "refs/remotes/origin/main"
SHORT = 12
IN_PROGRESS = ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-merge", "rebase-apply")
START_SOURCES = ("startup", "resume")


def _git(where, *args, **kwargs):
    """The stripped stdout of one git command, or None when it did not run or failed."""
    done = git_reads._git(where, *args, **kwargs)
    return done.stdout.strip() if done is not None and done.returncode == 0 else None


def _checkout_of(folder):
    """The nearest folder at or above `folder` that holds `.git`, resolved, or None. A linked worktree under a checkout
    has its own. No process start."""
    at = os.path.realpath(folder)
    while not os.path.exists(os.path.join(at, ".git")):
        up = os.path.dirname(at)
        if up == at:
            return None
        at = up
    return at


def _shared(top, session_id):
    """True when another session that is live, or may be, stands in this checkout."""
    records = git_reads.session_records()
    if records is None:
        return True
    mine = os.path.normcase(os.path.realpath(top))
    for record in records:
        if not isinstance(record, dict) or record.get("sessionId") == session_id:
            continue
        cwd = record.get("cwd")
        there = _checkout_of(cwd) if isinstance(cwd, str) and cwd else None
        if there and os.path.normcase(there) == mine and git_reads.session_is_live(record) is not False:
            return True
    return False


def _earlier_transcripts(transcript, session_id):
    """The other transcripts beside this one that were written since this session's process started, oldest first.
    `/clear` keeps the process and its jobs, and starts a transcript with no launch record."""
    starts = [record["startedAt"] for record in git_reads.session_records() or []
              if isinstance(record, dict) and record.get("sessionId") == session_id
              and git_reads.session_is_live(record) is not False]
    folder = os.path.dirname(transcript)
    if not starts or not os.path.isdir(folder):
        return []
    with os.scandir(folder) as entries:
        found = [(entry.stat().st_mtime, entry.path) for entry in entries
                 if entry.name.endswith(".jsonl") and entry.name != os.path.basename(transcript)]
    return [path for written, path in sorted(found) if written * 1000 >= min(starts)]


def _job_runs(transcript, session_id):
    """True when an agent, a background command, a Monitor or a Workflow of this session's process has not ended. An
    agent that waits on its own background work has not ended."""
    if not isinstance(transcript, str) or not transcript:
        return False
    import stall_watch  # the one reader of a session's background jobs
    paths = _earlier_transcripts(transcript, session_id) + ([transcript] if os.path.exists(transcript) else [])
    running, newest = {}, None
    for at in paths:
        extra = {}
        jobs = stall_watch.scan_jobs(at, keep_waiting=True, extra=extra, tasks=True)[0]
        for job in extra["closed"]:  # a notice after a clear lands in the newer transcript
            running.pop(job, None)
        for job, (path, _note, _logs, started, *_rest) in jobs.items():
            running[job] = (path, started)
        if extra["newest"] is not None and (newest is None or extra["newest"] > newest):
            newest = extra["newest"]
    for path, started in running.values():
        if path is not None:
            if stall_watch.job_running(path, started, newest):
                return True
        elif started is None or newest is None or newest - started < stall_watch.JOB_AGE_CAP_SECONDS:
            return True  # no output file to read: open until its notice, or the age cap
    return False


def _agent_tree(top):
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "janitor"))
    import sweep  # the one test of an agent worktree's name
    common = _git(top, "rev-parse", "--git-common-dir")
    return common is None or sweep._is_agent_worktree(os.path.dirname(os.path.join(top, common)), top)


def _remote_hold(top):
    """Why the branch's upstream or origin/<branch> holds the checkout, or None."""
    head = _git(top, "symbolic-ref", "-q", "HEAD")
    upstream = None if head is None else _git(top, "for-each-ref", "--format=%(upstream)", head)
    if upstream is None:
        return "the branch's upstream did not read"
    refs = ["refs/remotes/origin/" + head[len("refs/heads/"):]] + ([upstream] if upstream else [])
    # A ref that does not exist counts no commit.
    count = _git(top, "rev-list", "--count", "--ignore-missing", "^" + REF, *refs)  # bounded: at most two refs
    if count is None:
        return "the branch's remote commits did not read"
    return None if count == "0" else "its remote branch has commits origin/main lacks"


def _hold(top, session_id, transcript):
    """Why this checkout must not move now, or None."""
    status = _git(top, "status", "--porcelain", "--untracked-files=normal")
    if status is None:
        return "git status did not run"
    if status:
        return "uncommitted or untracked files"
    paths = _git(top, "rev-parse", *[arg for name in IN_PROGRESS for arg in ("--git-path", name)])
    if paths is None or any(os.path.exists(os.path.join(top, path)) for path in paths.splitlines()):
        return "a merge, rebase or the like is in progress"
    reason = _remote_hold(top)
    if reason:
        return reason
    if _shared(top, session_id):
        return "another live session uses this folder"
    if _job_runs(transcript, session_id):
        return "an agent, background command, Monitor or Workflow is running"
    if _agent_tree(top):
        return "an agent's worktree"
    return None


def forward(payload, prompt):
    """Moves the checkout of the payload's cwd when it may, and returns the line to print, or None. `prompt` is True for an
    owner prompt, which prints no held line. Neither fetches: a start has fetched already."""
    cwd = payload.get("cwd")
    if not isinstance(cwd, str) or not cwd or not os.path.isdir(cwd):
        return None
    # Files first: most prompts have nothing to move, and those start no git.
    top = _checkout_of(cwd)
    tips = None if top is None else git_reads.tips_from_files(top, REF)
    if tips is None or git_reads.loose_descends(top, *tips):
        return None
    session_id, transcript = payload.get("session_id"), payload.get("transcript_path")
    counts = _git(top, "rev-list", "--left-right", "--count", "HEAD..." + REF)
    if counts is None:
        return None
    ahead, behind = (int(count) for count in counts.split())
    if ahead or not behind:
        return None
    reason = _hold(top, session_id, transcript)
    if reason is None:
        old, new = _git(top, "rev-parse", "HEAD"), _git(top, "rev-parse", REF)
        if old and new and _git(top, "merge", "--quiet", "--ff-only", "--no-overwrite-ignore", new) is not None:
            text = "checkout %s: moved %s to %s, %d commit%s" % (
                top, old[:SHORT], new[:SHORT], behind, "" if behind == 1 else "s")
            # A prompt's CLAUDE.md was loaded before the move.
            if prompt and _git(top, "diff", "--quiet", old, new, "--", "CLAUDE.md", ".claude/CLAUDE.md") is None:
                text += "; CLAUDE.md changed, read it again"
            return text
        reason = "the merge failed, for example over an ignored file"
    return None if prompt else "checkout %s: %d commits behind origin/main, not fast-forwarded: %s" % (top, behind, reason)


BEHIND_PULL_REQUESTS = 20  # page card 1108, option F


def behind_line(payload, base):
    """The line for a branch with work of its own that lacks BEHIND_PULL_REQUESTS or more landings on origin/main, or
    "". Said once per checkout and branch until the branch takes main in. A second line says that main now clashes, when
    merging the fetched main into HEAD would conflict. It moves and merges nothing. `base` is the session's
    file stem: <base>.behind holds, per checkout, the tips last judged, and, per checkout and branch, the oldest
    landing the line was said for."""
    cwd = payload.get("cwd")
    if base is None or not isinstance(cwd, str) or not cwd or not os.path.isdir(cwd):
        return ""
    top = _checkout_of(cwd)
    tips = None if top is None else git_reads.tips_from_files(top, REF)
    if tips is None or git_reads.loose_descends(top, *tips):  # nothing lacked, as the files show: no git start
        return ""
    try:
        with open(base + ".behind", encoding="utf-8") as handle:
            kept = json.load(handle)
    except (OSError, ValueError):
        kept = {}
    judged, told = kept.get("judged", {}), kept.get("told", {})
    try:  # HEAD names the branch, with no git start
        with open(os.path.join(git_reads.checkout_git_dir(top), "HEAD"), encoding="utf-8") as handle:
            state = [handle.read()] + list(tips)
    except OSError:
        return ""
    if judged.get(top) == state:
        return ""
    branch = _git(top, "symbolic-ref", "-q", "--short", "HEAD")
    if branch is None:
        return ""
    line = ""
    # A shallow clone with no shared commit would count all of main: say nothing.
    if branch != "main" and _git(top, "merge-base", "HEAD", REF) is not None:
        lacked = _git(top, "rev-list", "--first-parent", "HEAD.." + REF)
        if lacked is None:
            return ""
        lacked, key = lacked.split(), top + " " + branch
        if len(lacked) >= BEHIND_PULL_REQUESTS and told.get(key) != lacked[-1]:
            # Work of its own: a commit origin/main lacks, or uncommitted or untracked files.
            if _git(top, "rev-list", "--max-count=1", REF + "..HEAD") == "" and _git(top, "status", "--porcelain") == "":
                return ""  # not kept: unsaved work can start with no tip move
            told[key] = lacked[-1]
            line = ("checkout %s: %s is behind origin/main by %d merged pull requests (as last fetched); read code "
                    "outside your own diff from origin/main (git show origin/main:<path>)" % (top, branch, len(lacked)))
            # Exit 1 is a conflict. A read that did not run or failed some other way adds nothing.
            merged = git_reads._git(top, "merge-tree", "--write-tree", "HEAD", tips[1])
            if merged is not None and merged.returncode == 1:
                line += "\nmain now clashes with %s, so a main-in is due" % branch
    judged[top] = state
    try:
        os.makedirs(os.path.dirname(base), exist_ok=True)
        with open(base + ".behind", "w", encoding="utf-8") as handle:
            json.dump({"judged": judged, "told": told}, handle)
    except OSError:
        pass  # the next prompt judges again
    return line


def main():
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        if payload.get("source") in START_SOURCES:
            text = forward(payload, prompt=False)
            if text:
                print(text)
    except Exception as error:  # advisory: a start never fails for it
        print("checkout not fast-forwarded: %s" % error)
    return 0


if __name__ == "__main__":
    try:
        import utf8_streams  # the one home of the UTF-8 stream switch
    except ImportError:
        pass
    else:
        utf8_streams.force_utf8_streams()
    sys.exit(main())
