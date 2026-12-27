#!/usr/bin/env python3
"""The branch sweep (decision cloud-branch-delete): lists each origin branch whose tip is on the default branch or on an archive/* branch,
and deletes it only when SWEEP_DELETE is exactly `true`.

    python3 actions/branch-sweep/sweep.py --repo DIR [--default NAME]

DIR is a full checkout (actions/checkout with fetch-depth 0); a shallow one reads `unknown`. It reads GITHUB_REPOSITORY, and SWEEP_NOW (the clock, unset for the real
one). It prints `delete <name>` for each branch to delete and `count <kind> <N>` for `delete` and for each kept kind. Every read finishes
before the first of those lines: a read that fails prints `unknown`, lists nothing and deletes nothing.

It deletes in batches of BATCH, one push each with a lease per branch. Before each batch it reads again the open pull requests, the step
leases and the live tips of the default and archive/* branches. A re-read that fails, or a push that gives no answer for a branch, stops
the loop. Each batch prints one line: the number deleted and the push's seconds.

It exits 0 on `unknown`, on a refused delete and on a stopped loop, with a warning: a red run on main stops merges, and a failed sweep
leaves only an old branch behind.

It imports hooks/ and lint/ from the folder above actions/: a caller's `uses:` downloads the whole repo, so they are there in any repo.
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "lint"))
sys.path.insert(0, os.path.join(ROOT, "hooks"))
import _nowindow  # noqa: E402  the one home of a child start and its hang stop
import git_reads  # noqa: E402  the one home of the shallow probe
import layout  # noqa: E402  the one home of the record branch
import lease  # noqa: E402  the one home of a step lease
from shared_names import lane_head_refs, step_lease_name  # noqa: E402  the one home of a step's lease and head names

REMOTE = "refs/remotes/origin/"
# The kept names that are patterns live here because the keep list of the repo's config takes no `*`. The merge lock's prefix is a copy:
# merge/merge_lock.py loads only inside the merge tool.
KEPT_PREFIXES = ((lease.REF_PREFIX[len("refs/heads/"):], "lease-ref"), ("gh-readonly-queue/", "queue"), ("merge-lock/", "merge-lock"),
                 ("archive/", "archive"))
SAFE_NAME = re.compile(r"[A-Za-z0-9._/-]+")
RECENT = datetime.timedelta(hours=24)
BATCH = 50  # deletes per push, and the most a re-read can be out of date for


class Unread(Exception):
    """A read that failed or returned what cannot be judged. Nothing is listed."""


def run(args, stdin=None):
    return _nowindow.run(args, hang=_nowindow.hang_seconds_default(), input=stdin, capture_output=True, text=True, encoding="utf-8",
                         errors="replace")


def read(args, stdin=None):
    done = run(args, stdin)
    if done.returncode:
        raise Unread("%s failed: %s" % (" ".join(args[:4]), done.stderr.strip()))
    return done.stdout


def rest(path):
    """Every item of a paginated REST list, in one gh process."""
    return [item for page in json.loads(read(["gh", "api", "--paginate", "--slurp", path])) for item in page]


def kept_by_config(repo):
    """(merge.keepBranches of the repo's config, its record branch). No config file keeps no extra name; a broken one is a failed read."""
    keep = []
    path = os.path.join(repo, ".github", "stamp.json")  # glossary-ok: the file of the tool in actions/stamp, not a Verified line
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            keep = json.load(f).get("merge", {}).get("keepBranches", [])
        if not isinstance(keep, list) or not all(isinstance(name, str) for name in keep):
            raise Unread("merge.keepBranches in .github/stamp.json is not a list of names")  # glossary-ok: the file of the tool in actions/stamp, not a Verified line
    return set(keep), layout.record_branch(repo)


def open_pull_names(name):
    """(heads, bases) of the open pull requests: deleting either one closes its pull request."""
    pulls = rest("repos/%s/pulls?state=open&per_page=100" % name)
    return {p["head"]["ref"] for p in pulls}, {p["base"]["ref"] for p in pulls}


def pushed_lately(name, now):
    """The branches pushed in the last 24 hours. A commit date is no push time, so the push log answers. time_period bounds the pages; the
    cutoff is checked again here against the caller's clock."""
    found = set()
    for item in rest("repos/%s/activity?time_period=day&per_page=100" % name):
        when = datetime.datetime.fromisoformat(item["timestamp"].replace("Z", "+00:00"))
        if now - when < RECENT:
            found.add(item["ref"].removeprefix("refs/heads/"))
    return found


def leased_names(repo):
    """The head names of each step that holds a live lease."""
    prefix = step_lease_name("")
    return {head for held in lease.tips(repo, "origin", prefix) for head in lane_head_refs(held.removeprefix(prefix))}


def remote_branches(repo):
    """{name: sha} for every origin branch but HEAD."""
    out = read(["git", "-C", repo, "for-each-ref", "--format=%(refname) %(objectname)", REMOTE])
    found = {ref[len(REMOTE):]: sha for ref, sha in (line.split(" ", 1) for line in out.splitlines())}
    found.pop("HEAD", None)
    return found


def live_heads(repo):
    """{name: sha} for every branch origin holds now, from one `ls-remote`."""
    out = read(["git", "-C", repo, "ls-remote", "--heads", "origin"])
    return {ref[len("refs/heads/"):]: sha for sha, ref in (line.split("\t", 1) for line in out.splitlines())}


def merged_commits(repo, default, branches):
    """Every commit on the default branch or an archive/* branch of `branches`, {name: sha}. A tip the clone does not hold adds nothing.
    The tips go in on stdin: a repo can hold thousands of archive branches."""
    tips = [sha for name, sha in branches.items() if name == default or name.startswith("archive/")]
    return set(read(["git", "-C", repo, "rev-list", "--ignore-missing", "--stdin"], stdin="".join(tip + "\n" for tip in tips)).split())


def survey(repo, default):
    """-> ({branch: kind}, {branch: sha}). The kind `delete` is a branch to delete; every other kind is why it stays."""
    slug = os.environ.get("GITHUB_REPOSITORY")
    if not slug:
        raise Unread("GITHUB_REPOSITORY is not set")
    # A shallow clone holds only part of history, so a merged tip would read unmerged and the empty list would look clean.
    if git_reads.is_shallow(repo) is not False:
        raise Unread("no full history here, or git could not tell: check out with fetch-depth: 0")
    stated = os.environ.get("SWEEP_NOW")
    now = datetime.datetime.fromisoformat(stated.replace("Z", "+00:00")) if stated else datetime.datetime.now(datetime.timezone.utc)
    keep, record = kept_by_config(repo)
    branches = remote_branches(repo)
    if default not in branches:
        raise Unread("origin/%s does not exist" % default)
    merged = merged_commits(repo, default, branches)
    heads, bases = open_pull_names(slug)
    recent = pushed_lately(slug, now)
    leased = leased_names(repo)

    def kind(name):
        if name == default:
            return "default"
        if name == "main":
            return "main"
        if name == "stable":
            return "stable"
        if name == record:
            return "record"
        if name in keep:
            return "keep-list"
        for prefix, why in KEPT_PREFIXES:
            if name.startswith(prefix):
                return why
        # A name outside this set is never handed to git: a leading `-` reads as an option.
        if not SAFE_NAME.fullmatch(name) or name.startswith("-"):
            return "unsafe-name"
        if name in heads:
            return "pr-head"
        if name in bases:
            return "pr-base"
        if name in leased:
            return "step-lease"
        if name in recent:
            return "recent-push"
        if branches[name] not in merged:
            return "unmerged"
        return "delete"

    return {name: kind(name) for name in sorted(branches)}, branches


def warn(message):
    print("::warning::" + " ".join(message.split()), flush=True)


def still_deletable(repo, default, names, shas):
    """Those of `names` that may still be deleted, from fresh reads; a line says why each other one stays. Raises when a read fails."""
    heads, bases = open_pull_names(os.environ["GITHUB_REPOSITORY"])
    leased = leased_names(repo)
    live = live_heads(repo)
    if default not in live:
        raise Unread("origin no longer lists %s" % default)
    merged = merged_commits(repo, default, live)
    found = []
    for name in names:
        if name in heads or name in bases:
            why = "an open pull request names it"
        elif name in leased:
            why = "a step lease names it"
        elif shas[name] not in merged:
            why = "its tip is on no default or archive branch that origin and this clone both hold"
        else:
            found.append(name)
            continue
        print("kept %s: %s" % (name, why), flush=True)
    return found


def push_deletes(repo, names, shas):
    """One push that deletes `names`, each only while it still holds its sha. Not atomic: a refused ref costs that branch only.
    -> ({name: (porcelain flag, words)} for each branch git answered for, git's stderr)."""
    refs = {name: "refs/heads/" + name for name in names}
    done = run(["git", "-C", repo, "push", "--porcelain", *["--force-with-lease=%s:%s" % (refs[n], shas[n]) for n in names], "origin",
                *[":" + refs[n] for n in names]])
    answers = {}
    for line in done.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) == 3:
            answers[parts[1].rpartition(":")[2].removeprefix("refs/heads/")] = (parts[0], parts[2])
    return answers, done.stderr


def delete_batches(repo, default, names, shas):
    """Delete `names` in batches of BATCH. -> the number that are gone."""
    gone = 0
    for number, at in enumerate(range(0, len(names), BATCH), 1):
        try:
            batch = still_deletable(repo, default, names[at:at + BATCH], shas)
        except Exception as err:  # whatever broke the read, nothing more is deleted
            warn("unknown: a re-read before a batch failed, so the sweep deletes no more: %s" % err)
            break
        if not batch:
            print("batch %d: deleted 0, nothing to push" % number, flush=True)
            continue
        start = time.monotonic()
        try:
            answers, said = push_deletes(repo, batch, shas)
        except (OSError, subprocess.TimeoutExpired) as err:
            warn("the delete push of %d branches hung or did not start, so the sweep deletes no more; none of them is counted, "
                 "and some may be gone: %s" % (len(batch), err))
            break
        took = time.monotonic() - start
        deleted = [name for name in batch if answers.get(name, ("", ""))[0] == "-"]
        stale = [name for name in batch if "stale info" in answers.get(name, ("", ""))[1]]
        if stale:  # git says the same for a moved tip and for a branch already gone
            try:
                live = live_heads(repo)
            except Exception:  # untold reads as kept
                live = None
            for name in stale:
                if live is not None and name not in live:
                    deleted.append(name)
                else:
                    print("kept %s: its tip moved since the read, or it is already gone" % name, flush=True)
        for name in deleted:
            print("deleted " + name)
        print("batch %d: deleted %d in %.1fs" % (number, len(deleted), took), flush=True)
        gone += len(deleted)
        for name in batch:
            if name in answers and name not in deleted and name not in stale:
                warn("could not delete %s: %s" % (name, answers[name][1]))
        if any(name not in answers for name in batch):
            warn("the delete push gave no answer for a branch, so the sweep deletes no more: %s" % said)
            break
    return gone


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--repo", required=True)
    parser.add_argument("--default", default="main")
    args = parser.parse_args(argv)
    try:
        kinds, branches = survey(args.repo, args.default)
    except Exception as err:  # whatever broke the read, the answer is the same: nothing is listed
        print("::warning::unknown: the branch sweep could not read the repo, so it lists and deletes nothing: %s" %
              " ".join(str(err).split()), flush=True)
        return 0
    deletes = [name for name, why in kinds.items() if why == "delete"]
    for name in deletes:
        print("delete " + name)
    print("count delete %d" % len(deletes))
    for why in sorted(set(kinds.values()) - {"delete"}):
        print("count %s %d" % (why, list(kinds.values()).count(why)))
    sys.stdout.flush()
    if os.environ.get("SWEEP_DELETE") != "true":
        print("list only: nothing is deleted")
        return 0
    gone = delete_batches(args.repo, args.default, deletes, branches)
    print("deleted %d of %d" % (gone, len(deletes)))
    return 0


if __name__ == "__main__":
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main(sys.argv[1:]))
