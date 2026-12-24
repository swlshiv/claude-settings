# Mutant rows for the hook reads that stop on silence (hooks/guard_merge.py, decision hang-stop).
# Row shape: (label, old text, new text, target, required case name), read by hooks/mutate_shared.py folder_files.

ROWS = [
    ("hang-stop: a ready mark reads the head with less than one hang stop left",
     "                if seconds < max(1, needs):",
     "                if seconds < 1:",
     "guard", "a head read with under 1 s of budget left refuses the mark"),
    ("hang-stop: an unreadable budget skips the read that names the behind tool",
     "    if ready_hook_budget() is None:\n        return True",
     "    if ready_hook_budget() is None:\n        return False",
     "guard", "an unreadable budget still names the merge tool that is behind"),
    ("hang-stop: a hung list read ends no push reads",
     "                hung = isinstance(rows, HungCause)\n                if warning is None:",
     "                hung = False\n                if warning is None:",
     "guard", "the first hung read ends the reads of a call, and the push is warned"),
    ("hang-stop: a hung list read ends no dispatch reads",
     "            hung = isinstance(rows, HungCause)\n            warning = warning or",
     "            hung = False\n            warning = warning or",
     "guard", "a hung pull-request list read ends the reads of a call"),
    ("hang-stop: the read that names the behind tool runs with less than one hang stop left",
     "        return ready_budget_left() >= max(1, ready_start_needs())",
     "        return True",
     "guard", "an unreadable budget still names the merge tool that is behind"),
]
