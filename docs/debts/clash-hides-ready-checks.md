# An open-PR clash stops every ready check after it, so each clash costs one round

- **What.** Fixed. An open-PR clash that fails or reads unknown still refuses before any ci-job run. The rows that CI or a lane lint already ran print their verdicts, and so does the debt-close lint of a head that closes no debt. Before the fix, every other row printed one `not run` line and the debt-close lint did not run (claude-settings pull request 5882, 13:29 CST Dec 26).
- **Kept.** An uncovered row still waits for the clash to clear: it needs a ci-job run here. So a repo with no draft run and no lane-lint PASS gets `not run` for each of its rows. A head that closes a debt, or whose close cannot be read, prints `not run debt retire`.
- **Where.** `merge/merge_ready_pass.py`, `pre_ready_rows`.
- **Decision.** `lanes-run-no-full-ci-job`: the clash read runs first.
- **Retire.** `merge/test_ready_pass.py::ClashReadFirst.test_a_counted_clash_refuses_before_any_ci_job_run`.

Seen: 2026-12-26 x2
