# Mutant rows for the lane-closes-after-records rule (hooks/guard_merge.py) on a record with no tags field.
# Row shape: (label, old text, new text, target, required case name), read by hooks/mutate_shared.py folder_files.

ROWS = [
    ("lane-closes-after-records: a named branch with no evidence counts as covered",
     "        if not held:\n",
     "        if False:\n",
     "guard", "whose named branch was never pushed and has no pull request is refused"),
    ("lane-closes-after-records: a newer record with no tags field wipes an older tagged one",
     '        ccrs += [older for older in under if ARCHIVE_LANE_TAG in older["tags"]]\n',
     "",
     "guard", "a lane stays a lane past a newer record with no tags field"),
]
