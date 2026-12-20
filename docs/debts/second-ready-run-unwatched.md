# A second ready run goes unwatched

- **What.** A PR goes back to draft, is pushed, and its run goes green. Then `gh pr ready` runs while the first ready run still goes. The Stop hook stays silent, and the second run has no watch.
- **Where.** `hooks/stall_watch.py` ~2197-2204 and `hooks/ci_wake.py` ~932, as read at the head of branch stop-cover-gaps, d6911b85fc5.
- **Decision.** `ci-wait-reads-run-status` (CI waits read the run status).
- **Retire.** Close it when a case in `hooks/test_stall_watch.py` shows the Stop asks for a check-in while a second ready run goes. No such case exists yet.
