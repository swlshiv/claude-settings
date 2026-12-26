# `merge N --ready` prints a skipped count that the test log does not hold

- **What.** On the q_max pull request 41, `merge N --ready` printed "2466 skipped" for a test step. The step's log says 5772 passed, 6 skipped, 0 failed. Reported by q_max's session in its final report (13:16 CST Dec 26). Cause not proven.
- **Where.** `merge/merge_ready_pass.py`, `run_ready_checks`: the `skipped` count is the sum of the `skip` rows (a listed step the tool cannot run, or a row CI's scope skips), printed with `READY_PASS_SKIPPED_FMT`. The count sums check rows, so the code read does not show how a test count reached the line. `step_verdicts` reads each check's ci-job line with `STEP_LINE`, which also matches a line that starts with `skipped`. Which read gave 2466 is not traced.
- **Decision.** `none`.
- **Retire.** Closed when a case in `merge/test_merge_ready_pass.py` shows that a ready pass line for a test step whose log says 5772 passed, 6 skipped and 0 failed names 6 skipped, and no other number. No case covers it now.

Seen: 2026-12-26 x1
