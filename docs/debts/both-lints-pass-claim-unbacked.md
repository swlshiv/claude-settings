# A lints-pass claim with no source

- **What.** Claude wrote "both CI lints pass" with no source: no run, no verdict line, no cite. The owner reads a pass that nothing shows.
- **Where.** `lint/report_guard.py` (its pass-claim read). The guard that would stop it: the pass-claim check. Open PR 2851 builds the rule that a pass claim cites its verdict line; it is not merged.
- **Decision.** `claims-carry-backing` (every definitive prose claim carries its backing).
- **Retire.** `lint/test_report_guard_review.py` gains a case: a reply that says "both CI lints pass" with no verdict cite is blocked. Write it first and see it red on the current code. Not yet written.

Seen: 2026-12-18 x1
