# Mutant rows for the target-id-in-roster rule (hooks/own_session.py): a sighting with no tags is still a sighting.
# Row shape: (label, old text, new text, target, required case name), read by hooks/mutate_shared.py folder_files.

ROWS = [
    ("target-id-in-roster: an untagged sighting is no roster source",
     '            if isinstance(row, dict) and isinstance(row.get("id"), str)]',
     '            if isinstance(row, dict) and isinstance(row.get("id"), str) and isinstance(row.get("tags"), list)]',
     "guard", "a lane seen on a list row with no tags is allowed"),
    ("target-id-in-roster: a create_session call is no sighting",
     "                if created:  # this session started it",
     "                if False:  # this session started it",
     "guard", "created with no tags is allowed, by a sender whose own id is unknown"),
    ("target-id-in-roster: the own record is read only when it holds a tags list, so the parent a record with none names is refused",
     '                        if ccr["id"] == own_id:\n                            newest = ccr\n',
     '                        if ccr["id"] == own_id and isinstance(ccr.get("tags"), list):\n                            newest = ccr\n',
     "guard", "the parent id that the sender's own get_session names is allowed"),
]
