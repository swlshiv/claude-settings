# The time scanner reads only assert statements

- **What.** `lint/find_time_pinned.py` reads a clock only inside an `assert` (elapsed-assert). It also lists `sleep`, `wait-cap` and `test-cap` in other forms. A guard case that returns `(False, msg)` after a real-time read shows 0 elapsed-assert and 0 test-cap, so a new real-time verdict would pass the lint. Measured on origin/main 4db1098a379, the commit read, with a three-function fixture (an assert clock, a return clock, a `time.sleep`): the scan lists the assert and the sleep, not the return clock.
- **Where.** `lint/find_time_pinned.py`. It finds 0 when given `tests/guard` as its root, and it works from the repo root only.
- **Decision.** `test-practices`, P5: a verdict that depends on elapsed time uses a synthetic clock. The Checks part of that decision names this scanner as built in part.
- **Retire.** Extend `lint/test_find_time_pinned.py` with two cases. A function that returns `(False, msg)` after a real-time read is listed. The scan finds the same read when `tests/guard` is the root.
