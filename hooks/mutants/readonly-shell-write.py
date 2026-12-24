"""Mutant rows for the readonly-shell-write family (decision mutants-one-file-per-rule): the two arms of
hooks/guard_readonly.py `_git_move_hit` that see a branch switch with no named git folder.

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
]
