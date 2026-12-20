# An unnamed ready call holds every push

- **What.** After a ready call on a PR with no visible branch, the Stop hook blocks again on every unrelated push.
- **Where.** `hooks/stall_watch.py` ~1611-1620 (`unnamed_ready`), used at ~1755-1756 for a push that names no PR. As read at the head of branch stop-cover-gaps, d6911b85fc5.
- **Decision.** `ci-wait-reads-run-status` (CI waits read the run status).
- **Retire.** Close it when a case in `hooks/test_stall_watch.py` shows an unrelated push does not block the Stop after a ready call on a PR with no visible branch. No such case exists yet.
