# A cloud lane's after-merge confirm is refused in a child repo

**What.** Guard rule `merge-confirm-repo` refused the after-merge `merge N --confirm` in four banchi pull requests (1351, 1352, 1353 and 1356). The cause is unknown. The session that saw it believed the deleted head branch was the cause. The code does not show that: `_lane_branch_proves` and `_lane_pr_is_checkout` in `hooks/guard_merge.py` read the origin URL, the local branch and the REST pull request. So those four have no after-merge step and no pace numbers, and the CI wake still asks for it. In claude-settings the same call passes.

**Where.** Guard rule `merge-confirm-repo` in `hooks/guard.py`, and its refusal text `REPO_REASON` in `hooks/guard_merge.py`.

**Decision.** `merge-confirm-repo` (a cloud merge acts only from a checkout that proves the session).

**Retire.** Closed when a cloud lane in a child repo runs the after-merge confirm of a merged pull request, and a test pins the cause that is found. No test file yet.

Seen: 2026-12-25 x4
