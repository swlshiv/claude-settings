"""The guard's amend family: `git commit --amend` on a commit that is not this work's own.

guard.py is the only entry point, and it calls these checks in its fixed order.

Rule index:

  amend-pushed
      deny. A Bash or PowerShell `git commit --amend` whose HEAD is a merge commit or is on a remote-tracking ref, in any
      tree, a worktree too. An unreadable HEAD is allowed and noted as `subject-unread`. An owner override lifts it.
  subject-unread
      noted. An amend whose HEAD git could not read.
"""
import os

from guard_core import (
    _absolute, _git, _segment_cd_target, git_calls, long_flag_abbrev, segment_tokens, split_segments,
)
import guard_core  # attribute call keeps `refuse` readable by rule_audit
from guard_merge import _COMMIT_VALUE_FLAGS, _COMMIT_VALUE_LETTERS
from guard_pointer import head_root

# An amend rewrites HEAD. After a refused or skipped commit HEAD is still the older commit, so the amend lands on it:
# main's merge commit, or a commit already pushed.
# Cost: a substring test per shell call. Only an amend starts git, at most two reads. No file beyond the guard log.
CITE = "(rule shared-trees-no-destructive-git, no destructive git)"
REASON = (
    "Rule (amend rewrites): HEAD is %s, and `git commit --amend` would replace it. After a commit that was refused, "
    "HEAD is still the older commit. Remedy: read HEAD with `git log -1`, then run `git commit -m <message>` without "
    "the amend flag. To amend a commit made earlier in this same call, run the amend as its own call once that commit "
    "has landed. " + CITE
)
GLUED_LETTERS = "Su"   # their value is in the same word, never the next one


def commit_amends(args) -> bool:
    """True when `git commit <args>` rewrites HEAD: the amend flag, or a prefix git takes, and no dry run. A flag's
    value and everything after `--` are not flags."""
    amend = False
    skip = False
    for arg in args:
        if skip:
            skip = False
        elif arg == "--":
            break
        elif arg.startswith("--"):
            if arg == "--dry-run":
                return False
            amend = amend or long_flag_abbrev(arg, "--amend", "--am")
            skip = arg in _COMMIT_VALUE_FLAGS
        elif arg.startswith("-"):
            for at, letter in enumerate(arg[1:], 1):
                if letter in _COMMIT_VALUE_LETTERS:
                    skip = at == len(arg) - 1
                if letter in _COMMIT_VALUE_LETTERS + GLUED_LETTERS:
                    break
    return amend


def head_held(where: str):
    """What HEAD is when an amend must be refused, '' when it may run, None when git cannot say."""
    if not where or not os.path.isdir(where):
        return ""
    merge = _git(where, "rev-parse", "--verify", "--quiet", "HEAD^2")
    if merge is None:
        return None
    if merge.returncode == 0:
        return "a merge commit"
    held = _git(where, "for-each-ref", "--count=1", "--format=%(refname:short)", "--contains=HEAD", "refs/remotes")
    if held is None:
        return None
    if held.returncode != 0:
        return ""   # no repository, or no commit yet: git refuses the amend itself
    name = held.stdout.strip()
    return "already pushed (the remote ref %s holds it)" % name if name else ""


def shell_hit(call):
    """Judge each amend of a Bash or PowerShell call, in the tree its segment runs in."""
    stripped = getattr(call, "stripped", None)
    if not stripped or "commit" not in stripped or "--am" not in stripped:
        return
    from guard_env import substitution_commands  # a later family, read at call time: what `$( )` and backticks run
    from guard_shared_tree import under_session_scratchpad
    for text in [stripped, *substitution_commands(call.raw, stripped)]:
        here = call.cwd
        for segment in split_segments(text):
            words = segment_tokens(segment)
            moved = _segment_cd_target(words) if words else None
            if moved is not None:
                here = _absolute(moved, here)
                continue
            if not any(verb == "commit" and commit_amends(args) for verb, args in git_calls(segment)):
                continue
            where = head_root(segment, here)
            if under_session_scratchpad(where, call.session_id):
                continue   # private to this session, so a rewrite there costs nobody else
            what = head_held(where)
            if what is None:
                guard_core.record(call.tool, "noted", "subject-unread", "git commit --amend")
            elif what:
                guard_core.refuse(call.tool, "deny", "amend-pushed", REASON % what, "git commit --amend")


# INSTALL_ID = "uninstalled"
