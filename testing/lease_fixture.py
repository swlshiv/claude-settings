"""Lease record fixtures for the roster and send-check tests (decision lease).

A lease record is the text hooks/lease.py writes on take: a `lease <hat>` line, then `holder:`, `repo:`, `taken:`,
and `roster:` and `local:` when the take names them. A held lease has no `expires:` line, so lease.live reads no
clock. A case writes each record by hand, as a commit's message on refs/remotes/origin/lease/<hat>, or with plant on
a bare remote's refs/heads/lease/<name>. No case calls
lease.take: the take on the old code writes no `local:` line, so a fixture built with it would differ from the tree
the reader reads.
"""
import json
import time

EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"  # git's empty tree: the tree of a lease commit, as lease.take writes it
REPO = "example-org/roster-fixture"  # the owner and name of the repo a lease names
TAKEN = "2026-11-10T14:29:00Z"


def lease_ref(hat):
    """The tracking ref the roster and the send check read for a hat's lease."""
    return "refs/remotes/origin/lease/" + hat


def lease_text(hat, holder, title=None, local=None):
    """A hat's live lease record, as lease.take writes it. `local` is a desktop session's `local_<uuid>` id, and `title`
    is the roster line's title."""
    lines = ["lease " + hat, "holder: " + holder, "repo: " + REPO, "taken: " + TAKEN]
    if title is not None:
        lines.append("roster: " + title)
    if local is not None:
        lines.append("local: " + local)
    return "\n".join(lines)


def released_text(hat):
    """A released hat's record, as lease.give writes it."""
    return "lease %s\nexpires: 0\nreleased: 1768000000\nby: give" % hat


def step_text(name, holder, topic, ago_s, files=None, branch=None):
    """A step's live lease record with its topic, taken `ago_s` seconds before now. `files` and `branch` add the lines
    lease.add_files writes, with `touched:` at the same time as `taken:`."""
    taken = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - ago_s))
    lines = ["lease " + name, "holder: " + holder, "repo: " + REPO, "taken: " + taken, "topic: " + topic]
    if files is not None:
        lines += ["files: " + json.dumps(files), "branch: " + (branch or "lane/fixture"), "touched: " + taken]
    return "\n".join(lines)


def plant(bare, name, text):
    """Write `text` as the lease NAME's record on the bare remote at `bare`. The caller has hooks/ on sys.path."""
    import _nowindow  # the one home of a child start (hooks/_nowindow.py); lazy, so a text-only importer needs no hooks/

    def git(*args):
        code, out, _ = _nowindow.run_until_hang(["git", "--git-dir", bare, "-c", "user.name=lease-fixture",
                                                "-c", "user.email=lease@localhost", *args])
        assert code == 0, "fixture git %s exited %d" % (args[0], code)
        return out.strip()

    git("update-ref", "refs/heads/lease/" + name, git("commit-tree", EMPTY_TREE, "-m", text))


def held_line(hat):
    """The line a session that holds `hat` reads after a resume or a compaction."""
    return "you hold `%s`; run `~/.claude/bin/lease take %s` now" % (hat, hat)
