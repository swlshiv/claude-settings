# Mutant rows for the merge guard's reads (hooks/guard_merge.py, decision git-wait-for-required-checks).
# Row shape: (label, old text, new text, target, required case name), read by hooks/mutate_shared.py folder_files.

ROWS = [
    ("merge-checks: the merge tool is never put in hook mode, so its reads have no silence stop",
     '            getattr(module, "enter_hook", lambda: None)()',
     "            pass",
     "guard", "a gh that never answers still denies"),
]
