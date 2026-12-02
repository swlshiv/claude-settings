# The CI wait names check-ins from another PR

- **What.** The Stop hook's CI-wait message named PR 4126's check-ins (commits b7e24be2 and cc2089f9) as PR 4136's CI wait. This happened twice on Dec 1, 2026, after 16:00 CST. The wait adds every check-in, and no test covers the prompt's PR.
- **Where.** `hooks/stall_watch.py` line 1438 (the add), line 1478 (the message).
- **Decision.** `ci-wait-reads-run-status` (CI waits read the run status).
- **Retire.** Closes when a test sends the Stop prompt for one PR and shows that a check-in on another PR is not named.
