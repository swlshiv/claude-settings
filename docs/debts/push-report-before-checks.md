# A lane's draft push is not checked for CI

- **What.** The Stop check of a report after a push returns "none" for a draft PR, and for a branch with no open PR, and so names no CI state. Drafts do run CI (the lane-touched-tests workflow runs on drafts), so a lane that pushes to its own draft PR can report the push as done before its checks finish, and the guard stays quiet. The cause is the early return in `head_state`, not a lack of CI.
- **Where.** `hooks/ci_wake.py`, `head_state` (the `isDraft` and `NoPR` returns of "none"); `lint/report_guard.py`, `push_ci_problem`.
- **Decision.** `push-report-names-ci` (a report after a push names its CI state; its known limits name this gap).
- **Retire.** `head_state` reads a draft PR's runs and names their state, or the owner accepts the gap for a draft.
