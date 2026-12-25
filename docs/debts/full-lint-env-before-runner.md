# Full-lint guard drops env words before a runner

- **What.** The guard `agent-full-lint` (it stops a whole run of a heavy suite) refused a guard-suite run that is narrowed, when the narrowing word sat before a runner. It is fixed; the close waits for proof (Retire). `GUARD_FAMILY=<family> compile-queue run -- python3 hooks/test_guard.py` runs one family, and it read as a whole run. The load brake sends test runs through `compile-queue run --`, so one command met both rules.
- **Where.** `hooks/guard_stream.py`: `_judged_commands` now keeps the env words in front of the run behind a runner.
- **Decision.** `lanes-run-no-full-ci-job`, its pick 4, the guard.
- **Retire.** Section `s43885-agent-full-lint` of `hooks/test_guard.py` holds an allow row for `GUARD_FAMILY=<family>` before a runner, with a refused row beside it for the same run with no narrowing word. Both are there, and `_judged_commands` keeps the env words. The debt closes on a pull request whose merge queue run holds the guard suite.

Seen: 2026-12-23 x1
