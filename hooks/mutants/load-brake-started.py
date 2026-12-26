# Mutant rows for the Full stop of a session that another session started (hooks/guard_load_brake.py started_session_hit, decision
# machine-load-brake, "Started sessions"). Each row drops one proof or one pass. Row shape: (label, old text, new text, target,
# required case name), read by hooks/mutate_shared.py folder_files.

ROWS = [
    ("load-brake started: a session the owner opened is stopped too",
     '        if ids is None or holds_standing_hat(payload, ids) is not False:',
     '        ids = ids or []\n        if holds_standing_hat(payload, ids) is not False:',
     "guard", "a session the owner opened, memory 97.2%: allowed"),
    ("load-brake started: a fork the owner made is stopped",
     '    if record.get("forkedFromSessionId") and parent.get("userFork") is not False:\n        return None\n', '',
     "guard", "a session the owner forked himself, memory 97.2%: allowed"),
    ("load-brake started: a standing hat no longer spares its holder",
     '        if ids is None or holds_standing_hat(payload, ids) is not False:',
     '        if ids is None:',
     "guard", "a started session that holds the triage hat, memory 97.2%: allowed"),
    ("load-brake started: a hat is not matched on an earlier chat of the session",
     '    return [host, record.get("cliSessionId")] + (prior if isinstance(prior, list) else [])',
     '    return [host, record.get("cliSessionId")]',
     "guard", "a started session whose hat names an earlier chat, memory 97.2%: allowed"),
    ("load-brake started: the last commit is stopped",
     '        if not full or last_commit_call(tool, given) or audit_cleanup_form(tool, given):',
     '        if not full or audit_cleanup_form(tool, given):',
     "guard", "a started session's last commit, memory 97.2%: allowed"),
    ("load-brake started: a disk cleanup is stopped",
     '        if not full or last_commit_call(tool, given) or audit_cleanup_form(tool, given):',
     '        if not full or last_commit_call(tool, given):',
     "guard", "a started session's disk cleanup, 3.1 GB free of 926 GB: allowed"),
]
