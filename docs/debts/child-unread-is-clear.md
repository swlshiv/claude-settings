# The shared code check passes in CI when a read of it is unknown

- **What.** The rule: A read that could not run is reported as unknown, never as clear or broken. A breach that passes today: code-check runs in a shallow clone and prints `comment check: unknown` on a green run. Seen on 2026-12-26: ios-adblock .github/workflows/checks.yml:193: the base is empty on workflow_dispatch, its only trigger, so the comment check skips and stays green.
- **Where.** `actions/code-check`; rule verification-report-unknown-reads; decision `ci-unknown-is-red`; ci-hygiene step 3. The hand row `own-checks` reads the child's own checks.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** With CI set, each read of the Code check that is unknown ends it red. `actions/code-check/test_action.py::UnknownIsRedInCI` shows it.

Holes: 39
