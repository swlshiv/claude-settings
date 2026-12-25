# A lane lint in the background is stopped at 30 minutes

- **What.** Claude Code stops a background Bash call after 30 minutes when the call names no `timeout`; the longest it takes is 2 hours (`timeout` 7200000). The guard rule `check-timeout` refuses every `timeout` on a `merge --lane-lint` call, so a lane lint always gets the 30 minutes. A lint that waits on the load brake, or runs long suites on a slow machine, ends there with no verdict. Seen on 2026-12-24: the lane lint of ios-adblock 219 in a cloud container was stopped at 30 minutes and had to run again.
- **Where.** `hooks/guard_stream.py`: `check_timeout_hit`. Its record gives the incident of a 590000 ms limit, which a limit of 7200000 in the background does not repeat.
- **Decision.** `background-check-through-verdict`, the bullet "A `merge --lane-lint` run takes no time limit". It calls the refusal a session's pick, not an owner ruling.
- **Retire.** When `check-timeout` lets a background `merge --lane-lint` call name the longest limit, 7200000, still refuses a shorter one, and `tests/guard/s06591-check-timeout.py` holds a case for each.
