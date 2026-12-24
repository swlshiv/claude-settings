"""Mutant rows for the readonly-shell-write family (decision mutants-one-file-per-rule): the arms of
hooks/guard_readonly.py `_git_move_hit` and its readers that see a branch switch in a folder the call does not surely name.

Row shape: (label, old text, new text, target, required case name), read by hooks/mutate_shared.py folder_files."""

ROWS = [
    ("readonly-shell-write: a gh pr checkout is not read as a branch switch, so a read-only agent runs it",
     "if gh_switches_branch(bare):",
     "if False:",
     "guard", "shared checkout, an Explore's gh pr checkout is refused"),
    ("readonly-shell-write: a git move in a folder the text does not name is not read, so it passes",
     "verb = session_home_git_hit(command, where, lambda _folder, _at: False, unknown_hits=True)",
     'verb = ""',
     "guard", 'shared checkout, git -C "$D" switch is refused'),
    ("readonly-shell-write: a made folder is trusted whatever joins the cd to the switch",
     "(not by_name or all(",
     "(True or all(",
     "guard", "shared checkout, mkdir; cd into it; gh pr checkout is refused"),
    ("readonly-shell-write: gh co is not read as gh pr checkout",
     ' or words[:1] == ["co"]',
     "",
     "guard", "shared checkout, an Explore's gh co, the default alias of pr checkout, is refused"),
    ("readonly-shell-write: a git worktree add counts as making the folder",
     "made = _made_folders(read, number, cwd, ends, worktree=False)",
     "made = _made_folders(read, number, cwd, ends)",
     "guard", "readonly-shell-write: git worktree add && cd into it && gh pr checkout is refused"),
    ("readonly-shell-write: wrapped text after an unnamed cd is read in the call's cwd",
     'here = dir_the_call_names(segments, number, where, ends) or ""',
     "here = dir_the_call_names(segments, number, where, ends) or where",
     "guard", 'an Explore in a temp repo runs cd "$D" && a nested bash -c gh pr checkout, refused'),
]
