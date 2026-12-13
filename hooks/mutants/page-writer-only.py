# Mutant rows for the page-writer-only rule (decision session-tiers, decision lease). The rule's call sits in hooks/guard.py's
# ArtifactData branch, and its check (page_writer_hit) is in hooks/guard_pages.py. Each row breaks the call site, so the
# named case goes red when the refusal is off, or when the holder's session is lost before the check.
# Row shape: (label, old text, new text, target, required case name), read by hooks/mutate_shared.py folder_files.

ROWS = [
    ("page-writer-only: the refusal is off, so a session that does not hold lease/triage writes a waiting-page item",
     "            if not_writer[0]:\n",
     "            if False:\n",
     "guard", "a session that does not hold lease/triage is refused its item write"),
    ("page-writer-only: the session id is dropped before the check, so the holder's own item write is refused",
     "not_writer = page_writer_hit(payload, cwd)",
     'not_writer = page_writer_hit(dict(payload, session_id=""), cwd)',
     "guard", "the holder's own session is allowed its item write"),
    ("page-writer-only: the delete clause is off, so a session that does not hold lease/triage deletes a waiting-page item",
     "if data_tool_writer_writes(tool_input, cwd):",
     "if item_writes:",
     "guard", "a session that does not hold lease/triage is refused a delete of a waiting item"),
]
