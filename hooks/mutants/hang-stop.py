# Mutant rows for the hook reads that stop on silence (hooks/guard_merge.py, decision hang-stop).
# Row shape: (label, old text, new text, target, required case name), read by hooks/mutate_shared.py folder_files.

ROWS = [
    ("hang-stop: a ready mark reads the head with less than one hang stop left",
     "                if seconds < max(1, needs):",
     "                if seconds < 1:",
     "guard", "a head read with under 1 s of budget left refuses the mark"),
    ("hang-stop: an unreadable budget counts as spent, so the behind tool is not named",
     "spent = ready_hook_budget() is not None and ready_budget_left() <= 0",
     "spent = ready_budget_left() <= 0",
     "guard", "an unreadable budget still names the merge tool that is behind"),
    ("hang-stop: a hung list read ends no push reads",
     "                hung = isinstance(rows, HungCause)\n                if warning is None:",
     "                hung = False\n                if warning is None:",
     "guard", "the first hung read ends the reads of a call, and the push is warned"),
    ("hang-stop: a hung list read ends no dispatch reads",
     "            hung = isinstance(rows, HungCause)\n            warning = warning or",
     "            hung = False\n            warning = warning or",
     "guard", "a hung pull-request list read ends the reads of a call"),
]
