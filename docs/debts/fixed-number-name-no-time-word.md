# The fixed-number scan reads only time and size words in a name

- **What.** The fixed-number scan in `lint/find_time_pinned.py` flags a number bound to a name only when the name holds a time or size word. `SPARE_WINDOW = 12` and `BACKOFF = 12` pass unflagged. PR #4750 merged `SPARE_WINDOW = timedelta(hours=12)` in `hooks/feedback_guard.py` with no owner pick. The `timedelta` form is also missed; `docs/debts/fixed-number-scan-misses-forms.md` records that half.
- **Where.** `lint/find_time_pinned.py`, category `fixed-number`, the time and size word list.
- **Decision.** `outsider-fixed-numbers` (only an outsider's or the owner's number may stop or alter a run).
- **Harm.** A time window that the owner never picked lands unflagged.
- **Retire.** Closes when `lint/test_find_time_pinned.py` has a case that flags `SPARE_WINDOW = 12` and a case that passes a `limits.limit("<id>")` line for the same name.
