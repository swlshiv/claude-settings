# A foreground merge --ready opens no wait

- **What.** A successful foreground `merge N --ready` opens no ready wait. So a later unknown or red verdict on that PR is silent. Also, with no check-in set, nothing wakes the session for the next merge step: on 2026-12-27, pull request 6000 (swlshiv/claude-settings) sat from 16:09 to 17:55 CST after `bin/merge --ready`.
- **Where.** `hooks/stall_watch.py` ~2182-2196, as read at the head of branch stop-cover-gaps, d6911b85fc5.
- **Decision.** `ci-wait-reads-run-status` (CI waits read the run status).
- **Retire.** Close it when a case in `hooks/test_stall_watch.py` shows the Stop asks for a check-in after a later unknown or red verdict on a PR that a foreground `merge N --ready` marked, and a case in the same file shows the Stop wakes the session for the next merge step after a green run on a PR that a foreground `merge N --ready` marked. No such case exists yet.
