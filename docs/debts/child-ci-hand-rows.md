# Only a reader grades most CI audit rules in a child

- **What.** The `ci` probe grades pins, checkout credentials, pipes and a missing depth comment. A reader alone still judges `continue-on-error` and `|| true` (ci-pipe-exit), whether a comment names the true reader (ci-fetch-depth), and the other hand rows. A quote that does not answer its row passes strict.
- **Where.** hand:ci-pipe-exit, ci-fetch-depth, ci-token-scope, ci-pr-target and the other hand rows in skills/compliance-check/probes.md and ci-hygiene 'Audit a repo'.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Closed part: class `ChildCiAuditItems` in `lint/test_compliance_probes.py`. Open part: turn ci-token-scope and ci-pr-target into probe items.

Holes: 41, 53, 95
