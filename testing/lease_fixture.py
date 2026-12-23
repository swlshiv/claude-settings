"""Lease record fixtures for the roster and send-check tests (decision lease).

A lease record is the text hooks/lease.py writes on take: a `lease <hat>` line, then `holder:`, `repo:`, `taken:`,
and `roster:` and `local:` when the take names them. A held lease has no `expires:` line, so lease.live reads no
clock. A case writes each record by hand, as a commit's message on refs/remotes/origin/lease/<hat>. No case calls
lease.take: the take on the old code writes no `local:` line, so a fixture built with it would differ from the tree
the reader reads.
"""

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


def held_line(hat):
    """The line a session that holds `hat` reads after a resume or a compaction."""
    return "you hold `%s`; run `~/.claude/bin/lease take %s` now" % (hat, hat)
