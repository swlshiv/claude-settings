# Mutant rows for the lane-one-topic rule (hooks/guard_merge.py brief_hit): the target is judged by its work.
# Row shape: (label, old text, new text, target, required case name), read by hooks/mutate_shared.py folder_files.

ROWS = [
    ("lane-one-topic: a brief to a target with no lease and no start call is allowed",
     '        return "lane brief to a target with no lease and no start call", BRIEF_NO_RECORD_REASON',
     "        return None",
     "guard", "known only by its tagged record, with no start call and no lease, is refused"),
    ("lane-one-topic: a lease holder is judged by the start call, not the lease topic",
     "    if leased:\n        return _brief_lease_hit(",
     "    if False:\n        return _brief_lease_hit(",
     "guard", "whose step lease holds topic icons is refused, though its record names no topic"),
    ("lane-one-topic: the start call's topic is not judged",
     "    return topic_hit(first, made[target])",
     "    return None",
     "guard", "is refused, though it names the lane's own step"),
]
