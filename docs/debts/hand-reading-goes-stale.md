# A hand reading in a child's scorecard goes stale when its row's text changes

- **What.** A hand reading in a child repo's compliance scorecard turns stale when the text of its row in claude-settings changes, though the thing it judged did not change. Five of q_max's 39 rows went stale in about a day. That count is from q_max's session report and was not measured here.
- **Where.** `lint/compliance_probes.py`, `strict_hand`: the stale fault compares the row's words at the parent commit the reading names with the row's words now (`then.get(rid)[1] != words`). `hand_rows` keys each row's words by its marker. The comparison reads the row's text, not the paths or quotes the reading cites.
- **Decision.** `strict-run`: a reading is stale, and unknown, when the row's text changed since the parent commit it names.
- **Retire.** Closed when a case in `lint/test_compliance_probes.py` shows that a row's text edit which leaves the judged thing and its cited paths unchanged keeps the child's reading in shape. The decision line then changes in place. No case covers it now.

Seen: 2026-12-26 x1
