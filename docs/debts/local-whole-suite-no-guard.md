# A lane can queue a whole test file on a busy Mac

- **What.** A lane session's own call could run whole test files on the Mac while the load was high, though the ruling sends those runs to CI. The queue now refuses some of them (see Where). Of whole test files, the guard rule `agent-full-lint` stops only the heavy and the long ones that its lists name, for a session and an agent alike. On 2026-12-23 one lane queued `hooks/test_session_start.py` with `hooks/test_limits.py` three times (761.8 s and 745.3 s for two of them) and started `hooks/test_install_src.sh`, until the owner's reminder at 01:52 CST.
  Harm: the lane's work waits, and it holds compile queue slots that other sessions wait for.
- **Where.** `busy_test_refusal` in `hooks/compile_queue.py` refuses a whole test-file run that the draft run takes, on a busy CPU. `hooks/test_install_src.sh` is not refused: it is heavy and not in `PLAIN_HEAVY` (`.github/scripts/touched-tests.py`), so the draft run does not take it, and the queue waits for the CPU instead.
- **Decision.** `lanes-run-no-full-ci-job` (owner, 2026-12-12 17:38 CST: when the load rises, test runs go to CI). Built for a whole test file that the draft run takes, on a busy CPU: `busy_test_refusal` in `hooks/compile_queue.py` refuses it and names CI (roadmap step `compile-queue-wait-says-push`; ruling `own-busy-mac-test-run-stops-and-says-push`, owner, 2026-12-23 11:45 CST). Open: a whole file the draft run does not take waits on the Mac, such as `hooks/test_install_src.sh`, so the Retire condition is not met; and a run already waiting for a slot when the CPU goes over is not stopped.
- **Retire.** Closes when a check refuses, or names CI for, a whole-file test run started while the load is over the Busy limit.

Seen: 2026-12-23 x1
