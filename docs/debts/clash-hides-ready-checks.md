# An open-PR clash stops every ready check after it, so each clash costs one round

- **What.** An open-PR clash that fails or reads unknown stops every ready check after it. Each of them prints `not run NAME: the open-PR clash read failed first`, and the pass refuses. So each clash costs one more round. Seen by q_max's session, and by this session on claude-settings pull request 5882 at 13:29 CST Dec 26 (`not run debt retire: the open-PR clash read failed first`).
- **Where.** `merge/merge_ready_pass.py`, `pre_ready_rows`: the clash read runs first, and a clash that fails or reads unknown returns at once, before any ci-job run. The ready checks behind it are never run.
- **Decision.** `lanes-run-no-full-ci-job`: the clash read runs first (2026-12-01). Its reason is that PR 4119's pass spent 1,140 s on ci-job runs before a clash read refused it. A fix must keep that saving.
- **Retire.** Closed when `merge/test_ready_pass.py::ClashReadFirst.test_a_counted_clash_refuses_before_any_ci_job_run` is re-pointed to show that a counted clash still refuses, and that the other ready checks run in the same round with their verdicts printed, and that the test passes. That case pins the current order, so it is red-then-green on the change.

Seen: 2026-12-26 x2
