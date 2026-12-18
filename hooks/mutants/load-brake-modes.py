# Mutant rows for the brake modes' CPU limits (hooks/guard_load_brake.py _mode_limit, decision machine-load-brake, the modes).
# A mode's limit is the platform's normal row times its factor; a mode with no factor row reads the normal row, never ok. Each row
# breaks one of those two rules. Row shape: (label, old text, new text, target, required case name), read by
# hooks/mutate_shared.py folder_files.

ROWS = [
    ("load-brake modes: a mode judges the normal limit, its factor is dropped, so turbo refuses a 4.5 per CPU heavy shell",
     '    return normal if factor is None else normal * factor',
     '    return normal',
     "guard", "turbo, 4.5 per CPU, heavy pytest: allowed"),
    ("load-brake modes: a mode with no factor row reads ok (no limit) instead of the normal row",
     '    return normal if factor is None else normal * factor',
     '    return None if factor is None else normal * factor',
     "guard", "the light factor row missing"),
]
