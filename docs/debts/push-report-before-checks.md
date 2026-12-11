# A lane's draft push is not checked for CI

- **What.** The Stop check of a report after a push reads a draft PR, and a branch with no open PR, as having no CI to name. A lane that pushes to its own draft PR can report the push as done before its checks finish, and the guard stays quiet.
- **Where.** `hooks/ci_wake.py`, `head_state` (the `isDraft` and `NoPR` returns of "none"); `lint/report_guard.py`, `push_ci_problem`.
- **Decision.** `push-report-names-ci` (a report after a push names its CI state; its known limits name this gap).
- **Retire.** The guard reads a draft PR's runs and names their state, or the owner accepts the gap for a draft.
