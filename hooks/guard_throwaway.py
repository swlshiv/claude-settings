"""The guard's git-throwaway family: where a git write runs, and whose worktree it is.

guard.py is the only entry point, and it calls these helpers in its fixed order. The family holds the reader of a
git call's own options (`_git_option_tokens`, `_git_dir_target`), the test of a write that runs under the temp folder
(`in_throwaway`, with `WORK_TREE_WRITES`), and the test of a worktree the harness made for an agent
(`agent_owned_worktree`). Other files reach these names through `guard`. This module's own `Rule index:` section
lists each rule added here; guard.py's header lists the earlier ones.
"""
# INSTALL_ID = "uninstalled"

import os

from guard_cite import _unexpanded
from guard_core import (
    _git_subcommand_index, _segment_git_c_target, basename, dir_before_segment, git_calls, path_is_inside,
    primary_checkout, resolve_command, segment_tokens, shell_abs,
)


def _git_option_tokens(tokens):
    """The words of a segment's git call that sit before its subcommand: git's own options."""
    index = resolve_command(tokens)
    if index is None or basename(tokens[index]) not in ("git", "git.exe"):
        return []
    return tokens[index + 1:_git_subcommand_index(tokens, index)]


def _git_dir_target(tokens):
    """The `--git-dir` the git call names before its subcommand, either spelling, or None."""
    options = _git_option_tokens(tokens)
    for at, token in enumerate(options):
        if token.startswith("--git-dir="):
            return token[len("--git-dir="):]
        if token == "--git-dir":
            return options[at + 1] if at + 1 < len(options) else None
    return None


# The writes that change the work tree as well as the repository. `commit`, `tag` and a `fetch`
# write only the repository.
WORK_TREE_WRITES = ("merge", "rebase", "cherry-pick", "pull")


def in_throwaway(segments, number: int, cwd: str, ends=()) -> bool:
    """True when the write in `segments[number]` runs under the temp folder, where a lost trace
    costs nothing real. Only a local git write counts: a `push`, `gh pr merge` or `make merge`
    reaches past the folder, wherever it runs. The folder is read the way
    the shell reads it (`dir_before_segment`: cd, pushd, Set-Location, cd -, a subshell's cd),
    then its own `-C`, then its own `--git-dir`, which names the repository and outranks `-C`.
    A `--git-dir` leaves the work tree in the folder, so a write that changes the work tree
    (WORK_TREE_WRITES) needs that folder under the temp folder too. A
    path that holds a variable, an unknown cwd, a `GIT_DIR` or `--work-tree` all read as not
    throwaway: this fails closed."""
    if any(subcommand == "push" for subcommand, _ in git_calls(segments[number])):
        return False
    tokens = segment_tokens(segments[number])
    index = resolve_command(tokens) if tokens else None
    if index is None or basename(tokens[index]) not in ("git", "git.exe"):
        return False
    where = dir_before_segment(segments, number, cwd, ends)
    options = _git_option_tokens(tokens)
    if any(t.startswith(("GIT_DIR=", "GIT_WORK_TREE=")) for t in tokens[:index]) or any(
            t.startswith("--work-tree") for t in options):
        return False
    judged = []
    for named in (_segment_git_c_target(tokens), _git_dir_target(tokens)):
        if named is not None:
            where = None if _unexpanded(named) else shell_abs(named, where)
        judged.append(where)
    # judged[0] is the work tree, judged[1] the repository
    if not any(subcommand in WORK_TREE_WRITES for subcommand, _ in git_calls(segments[number])):
        judged = judged[1:]
    import tempfile   # lazy: only a silenced write reaches here
    return all(folder and path_is_inside(folder, tempfile.gettempdir()) for folder in judged)


# agent-worktree-discard-is-noted: inside a worktree the harness made FOR an agent
# (`<primary>/.claude/worktrees/<name>`, the same shape `agent_worktree_home` in hooks/guard_checkout.py reads), a
# discard is ALLOWED and logged as a note, not asked. MEASURED: 18 shared-tree asks in
# ~/.claude/guard.log since 2026-09-16, and the owner reports the prompt is frequent in
# agent-heavy repos and carries nothing to judge there, because the lane is the agent's own and
# its commits already sit on its own branch and in its own reflog. A worktree anywhere else keeps
# "ask": the loss there may still be a person's own work in a lane they made by hand.
def agent_owned_worktree(root: str):
    """True when `root` resolves under some primary checkout's own `.claude/worktrees/`, the
    folder the harness makes agent worktrees in. False when it plainly does not, None when
    either path could not be resolved. Real paths only (CLAUDE.md "building-allow-list-is-the-
    constant"): a `..` or a symlink that climbs back out must not pass."""
    primary = primary_checkout(root)
    if not primary:
        return None
    return path_is_inside(root, os.path.join(primary, ".claude", "worktrees"))
