"""The guard's waiting-raw-commit family: a hand-made change to the record branch's waiting store.

guard.py is the only entry point, and it calls these checks in its fixed order. Other files reach
these names through `guard`.

Rule index:

  waiting-raw-commit
      deny. In a checkout whose tree holds a `waiting/` folder, a Write or Edit whose path is under that folder, and a Bash
      `git add`, `git rm`, `git mv` or `git commit` that names a path under it. A bare `git commit -a` (no path) is refused
      only when `git status --porcelain --untracked-files=no -- waiting/` lists a tracked change, since `-a` would commit it.
      The store writer's run (skills/waiting-page/export_page.py), a read, a path outside the folder, a string or comment
      that holds a git line, and a checkout with no `waiting/` folder pass. An owner override lifts it. The reason names no path.
"""
# INSTALL_ID = "uninstalled"

import os
import re

from guard_checkout import write_targets
from guard_core import (
    WRITE_TOOLS, _absolute, _checkout_root_by_stat, _git, _resolved, _segment_git_c_target, dirs_before_segments,
    redirect_width, segment_tokens, split_segments,
)
import guard_core  # attribute call keeps `refuse` readable by rule_audit
from guard_merge import _add_shape, _commit_shape, git_call_of

# A hand-made change to the record branch's waiting store (rule waiting-raw-commit).
# Mistake: a session hand-edits or hand-commits the store (a `git rm` of one item, commit 2c1a483799), which skips the hit list
# and leaves the generated view stale (decision page-moves-off-claude-artifacts, rulings own-565-a-poll-30s).
# Harm: the waiting page's copy and its view disagree, and the owner reads a stale page.
# A commit that names a store path is refused with or without -a: it commits the same hand-made change.
# UNGUARDED GAP (passes): `git add .` or `-A` that reaches the store without naming it, a `bash -c` string, and a magic pathspec.
# Cost: one path match per Write, Edit or Bash call (a substring test first, a stat walk only for a path that holds the word),
# and one `git status` only for a bare `git commit -a`. A failed status passes. No log, timer or process.
STORE = "waiting"
STORE_VERBS = ("add", "rm", "mv", "commit")
GLOB_MARK = re.compile(r"[*?\[]")
WAITING_RAW_REASON = (
    "Rule (waiting store): the record branch's waiting copy is made by its writer, and a hand-made change skips the hit "
    "list and leaves the generated view stale. "
    "Remedy: run the store writer, skills/waiting-page/export_page.py; it writes the copy, its view and its commit together. "
    "(decision page-moves-off-claude-artifacts, a hand-made commit to the waiting store is refused)"
)


def store_top(folder: str) -> str:
    """The checkout root at or above `folder` when its tree holds a `waiting/` folder, else ''. Stat only."""
    top = _checkout_root_by_stat(folder) if folder else ""
    return top if top and os.path.isdir(os.path.join(top, STORE)) else ""


def under_store(full: str, top: str) -> bool:
    """True when the resolved path `full` is the store folder or sits under it, read from checkout root `top`."""
    rel = os.path.relpath(full, os.path.normcase(top))
    return rel == STORE or rel.startswith(STORE + os.sep)


def names_store(specs, where: str, top: str) -> bool:
    """True when a pathspec, read from folder `where`, names the store folder or a path under it. A glob is read up to its
    first glob character. A magic pathspec (`:(...)`) is not read."""
    for spec in specs:
        if not spec or spec.startswith(":"):
            continue
        cut = GLOB_MARK.search(spec)
        literal = spec[:cut.start()] if cut else spec
        if under_store(_resolved(literal or ".", where), top):
            return True
    return False


def plain_specs(args):
    """The non-flag words of a `git rm` or `git mv` call (every word after `--` too), without shell redirections."""
    specs, index, only_paths = [], 0, False
    while index < len(args):
        skipped = redirect_width(args, index)
        if skipped:
            index += skipped
            continue
        arg = args[index]
        index += 1
        if only_paths or not arg.startswith("-"):
            specs.append(arg)
        elif arg == "--":
            only_paths = True
    return specs


def bare_commit_changes_store(top: str) -> bool:
    """True when `git status` lists a tracked change under the store. A failed read is False, so the commit passes."""
    try:
        done = _git(top, "status", "--porcelain", "--untracked-files=no", "--", STORE)
    except Exception:
        return False
    return done is not None and done.returncode == 0 and bool(done.stdout.strip())


def segment_hit(segment: str, here: str) -> str:
    """The matched text when one shell segment hand-changes the store, else ''. `here` is the folder the shell is in."""
    call = git_call_of(segment) if segment.strip() else None
    if call is None or call[0] not in STORE_VERBS:
        return ""
    verb, args = call
    target = _segment_git_c_target(segment_tokens(segment) or [])
    where = _absolute(target, here) if target is not None else here
    top = store_top(os.path.realpath(where)) if where and os.path.isdir(where) else ""
    if not top:
        return ""
    if verb == "add":
        specs = _add_shape(args)[1]
    elif verb == "commit":
        all_flag, specs = _commit_shape(args)
        if not specs and all_flag and bare_commit_changes_store(top):
            return "git commit -a with a change in the store"
    else:
        specs = plain_specs(args)
    return "git %s of a store path" % verb if names_store(specs, where, top) else ""


def shell_hit(call):
    """Refuse a Bash or PowerShell git call that hand-changes the store, read segment by segment from the folder the shell is
    in when it runs. A call with no `git` word reads nothing."""
    stripped = getattr(call, "stripped", None)
    if not stripped or "git" not in stripped:
        return
    ends = []
    segments = split_segments(stripped, ends)
    folders = dirs_before_segments(segments, call.cwd, ends)
    for segment, (folder, _maybe) in zip(segments, folders):
        matched = segment_hit(segment, folder or call.cwd)
        if matched:
            guard_core.refuse(call.tool, "deny", "waiting-raw-commit", WAITING_RAW_REASON, matched)


def hit(call):
    """Refuse a Write or Edit whose path is under the store folder of the checkout it sits in."""
    if call.tool not in WRITE_TOOLS or not isinstance(call.tool_input, dict) or not call.cwd:
        return
    for path in write_targets(call.tool_input):
        if STORE not in path:
            continue
        full = _resolved(path, call.cwd)
        top = store_top(os.path.dirname(full))
        if top and under_store(full, top):
            guard_core.refuse(call.tool, "deny", "waiting-raw-commit", WAITING_RAW_REASON, "write to a store path")

