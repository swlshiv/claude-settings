# Mutant rows for the lane-step-dup rule (hooks/guard_merge.py): a carrier is known by start calls and leases, not tags.
# Row shape: (label, old text, new text, target, required case name), read by hooks/mutate_shared.py folder_files.

ROWS = [
    ("lane-step-dup: an archived row frees nothing",
     "            if sid == target or archived.get(sid):",
     "            if sid == target:",
     "guard", "archived row is on the first page of a whole chain"),
    ("lane-step-dup: a brief's target takes no step from its work",
     "    return [repo.lower() for _, repo, _ in work if repo], [step for step, _, _ in work]",
     "    return [repo.lower() for _, repo, _ in work if repo], []",
     "guard", "holder of the step's own lease is allowed while that step's pull request is open"),
    ("lane-step-dup: an unreadable transcript is no refusal",
     '        return "lane step with no proof", STEP_DUP_UNKNOWN_REASON % steps[0]',
     "        return None",
     "guard", "is refused when the transcript cannot be read"),
    ("lane-step-dup: a start with no readable repo passes",
     '        if not repos:\n            raise ValueError("no repo")',
     "        if not repos:\n            return None",
     "guard", "a start whose source_url is a short name is refused"),
]
