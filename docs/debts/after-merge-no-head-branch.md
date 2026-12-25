# A cloud lane cannot run the after-merge confirm in a child repo

**What.** In a child repo a cloud lane cannot run the after-merge `merge N --confirm`. GitHub deletes the head branch at the merge. Guard rule `merge-confirm-repo` then finds no head branch on origin, and refuses. So banchi pull requests 1351, 1352, 1353 and 1356 have no after-merge step and no pace numbers, and the CI wake still asks for it. In claude-settings the same call passes.

**Where.** Guard rule `merge-confirm-repo` in `hooks/guard.py`, and its refusal text `REPO_REASON` in `hooks/guard_merge.py`.

**Decision.** `merge-confirm-repo` (a cloud merge acts only from a checkout that proves the session).

**Retire.** Closed when, for a pull request that REST shows merged, the guard accepts the local lane branch that holds its head commit, and a test shows it. No test file yet.

Seen: 2026-12-25 x4
