# The cloud CI wake is unproven for a draft run

- **What.** No live cloud run shows the CI-done wake firing for a draft run. On 2026-12-23 no wake came for two draft runs, and the session's machine had restarted both times. The wake did reach that session for the ready run of PR 5565, at 15:13 CST.
- **Where.** `hooks/ci_wake.py` (the draft watch), and its PostToolUse rows in `settings.json`.
- **Decision.** `ci-wait-reads-run-status` (the CI wait reads the run's status).
- **Retire.** One cloud session pushes to a draft PR, stays on one machine until the run ends, and reads the wake line that follows. No runnable test shows this, so the Retire is prose. The closing PR cites the cloud run with `Retire-run:`.
