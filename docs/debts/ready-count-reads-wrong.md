# `merge N --ready` prints a skipped count that the test log does not hold

- **What.** On the q_max pull request 41, `merge N --ready` printed "2466 skipped" for a test step whose log says 5772 passed, 6 skipped, 0 failed. Fixed for one cause that gives such a number: `bin/verdict` summed each `N skipped` in the log, so an app's log line with a count of 2460 beside node's `skipped 6` read 2466. Beside a unittest or node summary, a count now stands only on a line that reads as a summary. The real log line is not proven: no log of that run was read. The count of lines that start `SKIP`, which `bin/verdict` also takes, was not ruled out.
- **Left open.** A real skip printed beside a node or unittest summary in a form `stray_count` does not list is left out. An app line that reads as a summary, such as `3 failed, 2 skipped`, still counts.
- **Where.** `bin/verdict`, `SKIPPED` and `stray_count`.
- **Decision.** `none`.
- **Retire.** `lint/test_verdict.py::Skips.test_a_node_run_counts_its_summary_not_an_app_log_line`.

Seen: 2026-12-26 x1
