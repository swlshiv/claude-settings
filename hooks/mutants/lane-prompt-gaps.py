# Mutant rows for the two lane-start refusals that judge a create_session by its prompt.
# Row shape: (label, old text, new text, target, required case name), read by hooks/mutate_shared.py folder_files.

ROWS = [
    ("lane-prompt-gaps: a start with no brief line is no longer refused",
     '        hits.append(("lane-start-no-brief-line", LANE_NO_BRIEF_REASON, first[:80] or "a start with no prompt"))',
     "        pass",
     "guard", "lane-prompt-gaps: a hand-typed lane prompt with no brief line is refused"),
    ("lane-prompt-gaps: a handed-away merge is no longer refused",
     '        hits.append(("lane-start-merge-away", LANE_MERGE_AWAY_REASON, away[:120]))',
     "        pass",
     "guard", "lane-prompt-gaps: the incident's sentence in a lane brief is refused"),
]
