# Full-lint guard drops env words before a runner

- **What.** The guard `agent-full-lint` (it stops an agent's whole run of a heavy suite) refuses a guard-suite run that is narrowed, when the narrowing word sits before a runner. `GUARD_FAMILY=<family> compile-queue run -- python3 hooks/test_guard.py` runs one family, and it reads as a whole run. The load brake sends test runs through `compile-queue run --`, so an agent meets both rules on one command.
- **Where.** `hooks/guard_stream.py`: `_unwrap_runner` keeps only the words after the first `--`, and `_suite_narrowed` looks for the env word before the script in what is left. Way round: put the word after the `--`, as `env GUARD_FAMILY=<family> python3 hooks/test_guard.py` (not run through the guard), or `export` it in an earlier segment.
- **Decision.** `lanes-run-no-full-ci-job`, its pick 4, the guard.
- **Retire.** `tests/guard/s43885-agent-full-lint.py` gains an allow row for `GUARD_FAMILY=<family>` before a runner, red on the old code, with a refused row beside it for the same run with no narrowing word.

Seen: 2026-12-23 x1
