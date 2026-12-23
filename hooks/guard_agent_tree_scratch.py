"""The guard's agent-tree-scratch family: an agent's scratch file written inside a git checkout.

guard.py is the only entry point, and it calls this check in its fixed order. Decision `agent-tree-scratch`
holds the incident and the ruling. This module's own `Rule index:` section lists each rule added
here; guard.py's header lists the earlier ones.

An agent's throwaway files (a PR body, a one-off script) belong in the session scratchpad. Written into a
checkout they leave the tree dirty, and a sweep that refuses a dirty tree then stops on them.
"""
# INSTALL_ID = "uninstalled"

import os

from guard_checkout import AGENT_ID, write_targets
from guard_core import (
    SHELL_TOOLS, WRITE_TOOLS, _checkout_root_by_stat, _git, _resolved, shell_abs, strip_heredoc_bodies,
)
from guard_frozen import _resolve_vars, _shell_write_hit
from guard_handoff import scratchpad_copies

AGENT_TREE_SCRATCH_REASON = (
    "Rule (agent-tree-scratch): an agent's scratch file written inside a repository's folder leaves that tree dirty, "
    "and a sweep of the trees then stops on it. "
    "Remedy: write the file in the session scratchpad instead, by its absolute path, and pass that path to "
    "the command that reads it (for a PR body, `--body-file <scratchpad path>`). "
    "(decision agent-tree-scratch, an agent's scratch lives in the session scratchpad, never in a repository's folder)"
)
# A shell verb that removes a file writes nothing: cleaning scratch out of a tree must stay possible.
SCRATCH_REMOVERS = ("rm", "unlink", "shred", "rmdir")
# A path with neither text (in any case) cannot name a scratch file: no stat is spent on it.
SCRATCH_MARKS = ("pr-body", "tmp")


def scratch_name(rel: str) -> bool:
    """True when RELATIVE path `rel` (slash-separated, from a checkout root) is one of the scratch names:
    `pr-body*.md` at any depth, anything under `.tmp/`, a `.sh` file under `tmp/`, anything under `.claude/tmp/`.
    The match is case-blind: a case-insensitive disk reads `PR-BODY.md` and `pr-body.md` as one file."""
    parts = [part for part in rel.lower().split("/") if part]
    if not parts:
        return False
    name = parts[-1]
    return ((name.startswith("pr-body") and name.endswith(".md"))
            or (parts[0] == ".tmp" and len(parts) > 1)
            or (parts[0] == "tmp" and len(parts) > 1 and name.endswith(".sh"))
            or (parts[:2] == [".claude", "tmp"] and len(parts) > 2))


def tracked_in_checkout(root: str, rel: str) -> bool:
    """True when the checkout at `root` tracks the file `rel` (in its index). A tracked file is no scratch: git already
    holds it, so editing it leaves no stray file. A failed read (git missing, a timeout, a git error, a raise) is False, so the
    path is judged as scratch and refused, never passed."""
    try:
        done = _git(root, "--literal-pathspecs", "ls-files", "-z", "--", rel)
    except Exception:
        return False
    if done is None or done.returncode != 0:
        return False
    return rel in done.stdout.split("\0")


def scratch_in_checkout(path: str, at: str) -> bool:
    """True when `path`, read from folder `at`, sits inside a git checkout (the primary or a linked one) under a
    scratch name and is not a file that checkout tracks. The checkout is the nearest folder above the path that holds
    a `.git` entry, found by stat."""
    if not any(mark in path.lower() for mark in SCRATCH_MARKS):
        return False
    try:
        full = os.path.realpath(_resolved(path, at))
        root = _checkout_root_by_stat(os.path.dirname(full))
        if not root:
            return False
        rel = os.path.relpath(full, root).replace(os.sep, "/")
        return scratch_name(rel) and not tracked_in_checkout(root, rel)
    except Exception:
        return False   # a path that cannot be read is not judged, never a failed call


def agent_tree_scratch_hit(payload, tool: str, tool_input: dict, cwd: str) -> str:
    """The scratch path an agent's call writes inside a git checkout, else ''. A call with no valid `agent_id`
    (the top-level session), a read, a removal and a target outside every checkout pass."""
    agent = payload.get("agent_id") if isinstance(payload, dict) else None
    if not isinstance(agent, str) or not AGENT_ID.match(agent) or not isinstance(cwd, str) or not cwd:
        return ""
    if tool in WRITE_TOOLS:
        return next((target for target in write_targets(tool_input) if scratch_in_checkout(target, cwd)), "")
    if tool not in SHELL_TOOLS:
        return ""
    command = tool_input.get("command", "")
    if not isinstance(command, str) or not any(mark in command.lower() for mark in SCRATCH_MARKS):
        return ""

    # The sources an `mv` moves to a name that is no scratch name: the move is the cleanup, so it passes.
    moved_out = {os.path.normpath(source) for verb, source, dest, _into in scratchpad_copies(_resolve_vars(command), cwd, ("mv",))
                 if not scratch_in_checkout(dest, cwd)}

    def scratch_write(path, at, verb=""):
        if verb in SCRATCH_REMOVERS:
            return False
        if verb == "mv" and os.path.normpath(shell_abs(path, at) or "") in moved_out:
            return False
        return scratch_in_checkout(path, at)

    try:
        return _shell_write_hit(strip_heredoc_bodies(command), cwd, scratch_write, follow_cd=True, predicate_command=True)
    except Exception:
        return ""   # a command that cannot be read is not judged, never a failed call
