# Mutant row for the compressed-memory hold (hooks/guard_load_brake.py load_hit, decision machine-load-brake): the busy test drops
# the compressed share, so a Workflow starts at any share. Row shape: (label, old text, new text, target, required case name), read
# by hooks/mutate_shared.py folder_files.

ROWS = [
    ("load-brake compressed: a new start passes with compressed memory over its line",
     '                        compressed_hold_text(_load_value(reading, "compressed_pct")),\n',
     '',
     "guard", "Workflow at compressed memory 40%: refused, names compressed memory and no critical pressure"),
]
