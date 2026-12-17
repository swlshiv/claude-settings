# The one-line relay guard refuses the required after-merge report

- **What.** The one-line relay guard (rule `output-tracking-turn-one-line`) refused the after-merge report four times on Dec 15. Each refusal came on a turn that a check-in started and that ran `merge N --confirm` for a merged pull request (4877, 4886, 4891, 4894). The rule `reports-batch-pace-numbers` requires that report, with four pace numbers, after each merge. Each refusal was recorded with `guard-outcome output-tracking-turn-one-line false-alarm`.
- **Where.** The Stop hook that judges a relay turn's length. It treats a check-in turn that only ran the after-merge steps as a turn that landed nothing.
- **Decision.** `guard-remedy-not-to-owner` (guard remedies go to the session, not the owner).
- **Retire.** The guard counts a turn that ran `merge N --confirm` on a merged pull request as a landing turn. No runnable test file exists yet: `hooks/test_one_line_relay.py`.

Seen: 2026-12-15 x4
