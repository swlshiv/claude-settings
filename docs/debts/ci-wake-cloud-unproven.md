# The cloud CI wake is unproven for a draft run

- **What.** No live cloud run shows the CI-done wake firing for a draft run. On 2026-12-23 no wake came for two draft runs, and the session's machine had restarted both times. The wake did reach that session for the ready run of PR 5565, at 15:13 CST.

Later samples, from GitHub REST (runs by head SHA, issue events; CST = UTC minus 6):

- PR 5591: draft run created 19:04:49 CST, completed 19:16:07. Ready mark 19:18:46 CST. Ready run created 19:18:49, completed 19:28:52. Added to the queue 19:31:56. Removed by the queue bot at 20:18:17.
- PR 5602: draft run created 20:50:04 CST, completed 21:02:30. Ready mark 21:10:30 CST. Ready run created 21:10:33, completed 21:21:18. Added to the queue 21:23:43 (event 40522330530).
- Missed: a run on aa54f8d97d, created 18:17:55 CST, completed 18:29:37. The container restarted.

The session's handoff labels the 19:18 and 21:10 wakes as draft-run wakes. GitHub shows both as ready runs. Whether each wake came is not measured here.
- **Where.** `hooks/ci_wake.py` (the draft watch), and its PostToolUse rows in `settings.json`.
- **Decision.** `ci-wait-reads-run-status` (the CI wait reads the run's status).
- **Retire.** One cloud session pushes to a draft PR, stays on one machine until the run ends, and reads the wake line that follows. No runnable test shows this, so the Retire is prose. The closing PR cites the cloud run with `Retire-run:`.
