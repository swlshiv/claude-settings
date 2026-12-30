# A foreground merge --ready sets no check-in after its ready watch

- **What.** On main, a successful foreground `merge N --ready` that prints the mark adds a ready watch, with no check-in wait (commit 73467383292, "Block a second ready call whose push no watch covers", 2026-12-19, which commit d6911b85fc5 contains). No check-in is set for the next merge step. On 2026-12-27, pull request 6000 (swlshiv/claude-settings) sat from 16:09 to 17:55 CST after `bin/merge --ready`, on the code at d6911b85fc5. The code as read does not explain that silence. Its cause is unmeasured.
- **Where.** `hooks/stall_watch.py`: the markready path in `OpenedPRs.apply` and its caller in `scan_ci_wait`, as read at origin/main e98c23f33e0.
- **Decision.** `ci-wait-reads-run-status` (CI waits read the run status).
- **Retire.** Close it when a case in `hooks/test_stall_watch.py` shows the Stop asks for a check-in after a later unknown or red verdict on a PR that a foreground `merge N --ready` marked, and a case in the same file shows the Stop wakes the session for the next merge step after a green run on a PR that a foreground `merge N --ready` marked. No such case exists yet.
