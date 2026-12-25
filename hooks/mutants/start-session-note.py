# Mutant rows for the prior-work note of hooks/start_session_audit.py (rule spawn-searches-existing-builds, ruling
# own-translator-every-family). Row shape: (label, old text, new text, target, required case name).

ROWS = [
    ('start-note: the prior-work note never prints',
     '        note = prior_work_note(payload)\n',
     '        note = ""\n',
     'guard', 'a started lane with no backed line is told to send the hits'),
    ('start-note: the note is one more reason of a bad start',
     'note = prior_work_note(payload)\n        parts = [note] if note else []\n',
     'note = prior_work_note(payload)\n        found, note, parts = found + ([note] if note else []), "", []\n',
     'guard', 'a bad-start flag and the note print together, each in its own words'),
    ('start-note: a proposal is told what a started session is told',
     'if PROPOSAL_ID.search(text) and not SESSION_ID.search(text)',
     'if False',
     'guard', 'a proposal is told to fix the brief before the card runs'),
    ("start-note: the card's run judges the proposal's brief and notes it again",
     'tool_input = payload.get("tool_input")\n    try:\n        if not isinstance(tool_input, dict) or "proposal_id" in tool_input or',
     'tool_input = judged_input(payload, payload.get("tool_input"))\n    try:\n        if not isinstance(tool_input, dict) or',
     'guard', "one note per start, so the card's run after a noted proposal prints none"),
]
