# A Retire-run cite on a run off the PR head

- **What.** Claude cited CI runs that were not on the PR head in a `Retire-run:` line. The debt-retire check refused each cite, but only in CI after a push, so the session spent rounds on refusals.
- **Where.** `lint/check_debt_retire.py` (the `Retire-run:` reader, `CITE`, and `judge_run`), run by the `Debt retire check` step in `.github/workflows/checks.yml`. PR 3251 (merged) moved the Retire run into CI, so `merge --confirm` no longer runs it. The guard that would stop it: the same head check run locally before the ready mark (proposed, not built). In claude-settings on a base with a merge queue, `merge --ready` runs no Retire check, so a cite off the PR head first shows in the queue run.
- **Decision.** `debt-close-runs-retire` (a `Retire-run:` cite must be a run on the PR head or on a commit above it).
- **Retire.** `lint/test_check_debt_retire.py` gains a case: a cite on a run below the head is refused before a CI run starts. Write it first and see it red on the current code. Not yet written.

Seen: 2026-12-18 x1
