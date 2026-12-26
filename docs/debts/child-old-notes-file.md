# Strict reads no added line in a child's old notes file

- **What.** The rule: The old notes file takes deletes only, and each finding has its own file (rule roles-findings-are-debts-or-notes). A breach that passes today: A child keeps adding lines to docs/debts/notes.md, already on main. Seen on 2026-12-26: degen commit 02412791e, on origin/main, edited a line in docs/debts/notes.md (1 added, 3 deleted), after docs/notes existed.
- **Where.** lint/check_record_slugs.py; hand:record-files.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Extend hand:record-files to ask whether the old notes file has grown since the notes folder came. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 66
