# The time scanner reads only assert statements

- **What.** `lint/find_time_pinned.py` reads only `assert` statements. A guard case that returns `(False, msg)` shows 0 elapsed-assert and 0 test-cap, so a new real-time verdict would pass the lint.
- **Where.** `lint/find_time_pinned.py`. It finds 0 when given `tests/guard` as its root (filed in commit 487ca50bc6, 2026-12-07; measured 2026-12-19 on origin/main 4db1098a379: 0 findings, 0 unread), and it works from the repo root only (unmeasured here).
- **Decision.** `test-practices`, P5: a verdict that depends on elapsed time uses a synthetic clock. The Checks part of that decision names this scanner as built in part.
- **Retire.** Extend `lint/test_find_time_pinned.py` with two cases. A function that returns `(False, msg)` after a real-time read is listed. The scan finds the same read when `tests/guard` is the root.
