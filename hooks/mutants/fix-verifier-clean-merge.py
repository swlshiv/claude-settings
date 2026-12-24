# Mutant rows for rule fix-verifier-clean-merge (hooks/guard_agent_spawn.py, decision pr-review-record).
# Row shape: (label, old text, new text, target, required case name), read by hooks/mutate_shared.py folder_files.

ROWS = [
    ("fix-verifier-clean-merge: the tree comparison is dropped, so an edited merge is refused",
     "\n               and merge_tree(where, first, second) == (tree, []) for tree, first, second in commits)",
     " for tree, first, second in commits)",
     "guard", "fix-verifier clean merge: a merge edited with no clash is allowed"),
    ("fix-verifier-clean-merge: the second parent is not checked against main, so a clean merge of any branch is refused",
     "git_reads.branch_ancestry(where, base, second, hang=git_reads.silence_window())[0] is True\n               and ",
     "",
     "guard", "fix-verifier clean merge: a clean merge of a branch main lacks is allowed"),
    ("fix-verifier-clean-merge: the walk's start is not checked, so a merge that took the older commit as second parent is refused",
     "any(len(c) != 3 for c in commits) or commits[-1][1] != old:",
     "any(len(c) != 3 for c in commits):",
     "guard", "fix-verifier clean merge: a clean merge whose second parent is the older commit is allowed"),
    ("fix-verifier-clean-merge: the count test lets three commits through, so two of them are judged",
     "if len(shas) != 2 or not cwd:\n            continue\n        old, new = shas",
     "if len(shas) < 2 or not cwd:\n            continue\n        old, new = shas[:2]",
     "guard", "fix-verifier clean merge: a brief naming three commits is allowed"),
]
