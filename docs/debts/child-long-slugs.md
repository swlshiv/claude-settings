# Strict reads a child's long record slugs on added files only

- **What.** The rule: A record slug is 32 characters or fewer, and no branch allocates a number (rule git-slug-then-claim-number). A breach that passes today: A 50-character record name already on the child's main passes. Another: A child lane merges a 40-character slug past the warning; strict then lists it as old. Seen on 2026-12-26: mailaudit docs/debts/native-packages-labels-stay-after-failed-refresh.md (48 characters, added 2026-12-02). Long names: mailaudit 14, degen 3, home 1.
- **Where.** probe slugs; hand:record-files; slugs probe; rule git-slug-then-claim-number.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Make probe_slugs grade the old long slugs as a gap under strict. Also: Fail a long slug added after the repo adopted the rule, or make the action blocking. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 60, 90
