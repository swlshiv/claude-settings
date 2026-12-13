# The fixed-number scan misses common forms of a default number

- **What.** The fixed-number scan in `lint/find_time_pinned.py` does not flag these forms of a default number: `timeout = timeout if timeout is not None else 30`, `timeout = x or 30`, `{"timeout": 30}`, `add_argument("--timeout", default=30)`, `t.join(30)`, `wait_for(c, 30)`, `max_wait=30` as a keyword, `timedelta(hours=1)` and `timeout += 30`. It reads only `timeout=` keywords.
- **Where.** `lint/find_time_pinned.py`, category `fixed-number`.
- **Decision.** `outsider-fixed-numbers` (only an outsider's or the owner's number may stop or alter a run).
- **Harm.** A new self-imposed number lands unflagged.
- **Retire.** Closes when `lint/test_find_time_pinned.py` has a case that flags each form above, and a case that passes a `limits.limit("<id>")` line.
