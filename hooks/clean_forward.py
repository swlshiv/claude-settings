#!/usr/bin/env python3
"""Fast-forwards a session's own clean checkout to origin/main at a start or an owner prompt.

Decision fast-forward-clean-start. `session_start.sh` runs this file at a startup or resume start, with the hook payload on
stdin, after its own fetch of origin/main. `local_time.py` calls `forward` for a prompt the owner typed, and this module
then fetches origin/main itself.

The checkout moves only when all of these hold: it is on a branch; that branch, its upstream and origin/<branch> have no
commit that origin/main lacks (the two remote reads use the refs of the last fetch); it has no uncommitted or untracked file, no merge, am, rebase, cherry-pick or revert is in progress, it is no agent's worktree,
no other live session stands in it, and the session's transcript shows no running agent,
background command, Monitor or Workflow. The move is
`git merge --ff-only --no-overwrite-ignore`, so an ignored file in the way stops it. A read that cannot answer holds the
checkout. A move prints one "moved X to Y, N commits" line. At a start, a checkout that could move but is held says why.

Cost: no timer, no file written but git's own, no long-lived process. At a start: one python start, and local git reads; no
fetch of its own. At an owner prompt: no process start of its own, local git reads, and one `git fetch` of origin/main only
when no local hold applies. Each git call stops on a hang (decision hang-stop).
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


def _job_runs(transcript):
    """True when the transcript shows an agent, a background command, a Monitor or a Workflow that has not ended."""
    if not isinstance(transcript, str) or not transcript or not os.path.exists(transcript):
        return False
    import stall_watch  # the one reader of a session's background jobs
    extra = {}
    jobs = stall_watch.scan_jobs(transcript, extra=extra, tasks=True)[0]
    newest = extra.get("newest")
    for path, _note, _logs, started, _agent, _pause in jobs.values():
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
    if _job_runs(transcript):
        return "an agent, background command, Monitor or Workflow is running"
    if _agent_tree(top):
        return "an agent's worktree"
    return None


def forward(payload, prompt):
    """Moves the checkout of the payload's cwd when it may, and returns the line to print, or None. `prompt` is True for an
    owner prompt, which fetches origin/main here; a start has fetched it already."""
    cwd = payload.get("cwd")
    if not isinstance(cwd, str) or not cwd or not os.path.isdir(cwd):
        return None
    top = _git(cwd, "rev-parse", "--show-toplevel")
    if not top or _git(top, "symbolic-ref", "-q", "HEAD") is None:  # no checkout, or a detached HEAD
        return None
    session_id, transcript = payload.get("session_id"), payload.get("transcript_path")
    if prompt:
        if _hold(top, session_id, transcript):
            return None
        env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never")
        if _git(top, "fetch", "--quiet", "--no-tags", "origin", "+refs/heads/main:" + REF, env=env) is None:
            return None
    counts = _git(top, "rev-list", "--left-right", "--count", "HEAD..." + REF)
    if counts is None:
        return None
    ahead, behind = (int(count) for count in counts.split())
    if ahead or not behind:
        return None
    reason = None if prompt else _hold(top, session_id, transcript)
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
