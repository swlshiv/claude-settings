# A lane can queue a whole test file on a busy Mac

- **What.** Nothing stops a lane session's own call from running whole test files on the Mac when the load is high, though the ruling sends those runs to CI. Of whole test files, the guard rule `agent-full-lint` stops only an agent's run of a heavy or long one. On 2026-12-23 one lane queued `hooks/test_session_start.py` with `hooks/test_limits.py` three times (761.8 s and 745.3 s for two of them) and started `hooks/test_install_src.sh`, until the owner's reminder at 01:52 CST.
  Harm: the lane's work waits, and it holds compile queue slots that other sessions wait for.
- **Where.** `hooks/guard.py`, the `load-brake` rule that sends a test run through `compile-queue`. It does not tell a single case from a whole file. `agent-full-lint` lets the session's own call pass.
- **Decision.** `lanes-run-no-full-ci-job` (owner, 2026-12-12 17:38 CST: when the load rises, test runs go to CI). Built: `busy_test_refusal` in `hooks/compile_queue.py` refuses a whole test-file run that the draft run takes while the CPU is over the Busy limit, and names CI (roadmap step `compile-queue-wait-says-push`; ruling `own-busy-mac-test-run-stops-and-says-push`, owner, 2026-12-23 11:45 CST). The Retire condition holds on origin/main 24f0412e367; the debt stays until its close check runs.
- **Retire.** Closes when a check refuses, or names CI for, a whole-file test run started while the load is over the Busy limit.

Seen: 2026-12-23 x1
