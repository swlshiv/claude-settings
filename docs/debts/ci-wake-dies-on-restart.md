# An app restart ends the CI watch

- **What.** An app restart ends the CI watch, and the Stop hook sees no reliable restart marker in the transcript, so no check-in is asked for. Seen on PR 4797, 2026-12-13: the app restarted at 16:24 CST, the run ended green at 16:45, no wake. Option: a GitHub Action comment on a green run. A comment from `github-actions[bot]` alone, with no failed check in the event, woke a desktop session with Auto-fix on (PR 5106, 2026-12-19 18:46 CST). Unmeasured: a comment on a green run.
- **Where.** `hooks/ci_wake.py`, `hooks/stall_watch.py --stop`.
- **Decision.** `ci-wait-reads-run-status` (CI waits read the run status).
- **Retire.** A run that ends after a restart still wakes its session. No runnable test file exists yet: `hooks/test_ci_wake_restart.py`.

Seen: 2026-12-13 x1
