# A PR dropped from the merge queue can wake no one

- **What.** A queued or backgrounded `merge N --confirm` closes its PR's wait, so the Stop asks for no check-in. The merge watch (`watch_queue` in `hooks/ci_wake.py`) surely wakes the session on a drop only when a `merge_group` run completed red. With no group run (a merge conflict, or a run slower than `QUEUE_WINDOW`), it ends silent. With a cancelled newest run on a PR still open, it says "still queued" only at the deadline. Read from code.
- **Where.** `hooks/ci_wake.py`: `watch_queue`. `hooks/stall_watch.py`: `scan_ci_wait`.
- **Decision.** `ci-wait-reads-run-status` (the CI wait reads the run's status).
- **Retire.** A green case pins that a drop with no red group run wakes the session, or that the Stop asks for a check-in.

Seen: 2026-12-21 x1
