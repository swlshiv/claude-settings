# Mutant rows for the lane-closes-after-records rule (hooks/guard_merge.py) on a record judged by its work.
# Row shape: (label, old text, new text, target, required case name), read by hooks/mutate_shared.py folder_files.

ROWS = [
    ("lane-closes-after-records: a named branch with no evidence counts as covered",
     '        if not held:\n            return "archive of a record with a branch that was never pushed"',
     '        if False:\n            return "archive of a record with a branch that was never pushed"',
     "guard", "whose named branch was never pushed and has no pull request is refused"),
    ("lane-closes-after-records: a record tagged with no lane tag passes unread",
     '    records = [c for c in ccrs if isinstance(c, dict)]\n',
     '    records = [c for c in ccrs if isinstance(c, dict)]\n'
     '    if any("cs-build:triage" in (c.get("tags") or ()) for c in records):\n        return None\n',
     "guard", "a record tagged cs-build:triage whose named branch is ahead on no pull request is refused"),
    ("lane-closes-after-records: a desktop record is not judged",
     '        hit = _desktop_archive_hit(desk, bool(work))\n',
     '        hit = None\n',
     "guard", "a desktop lane record with an open pull request beside a tagged cloud record is refused"),
]
