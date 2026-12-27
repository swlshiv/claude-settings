Main's daily run has been red since 02:49 CST Dec 25, 2026 (run 51758029797): both "macOS: shell suites" jobs fail in the sim-test fixture suite, 39 cases, each with "steps seen: 'run run '" where one run is expected.

**Cause.** Pull request 5832 slows builds on a Mac by the brake mode. A test run then takes two xcodebuild calls: a slowed compile, then the test at full speed. That is intended. It is off in CI, but this suite unsets `CI` for the tool it starts, so on a macOS runner the slow-down was on. No push, pull request or queue run starts a macOS job, so only the daily run showed it.

**Fix.** The suite names a `taskpolicy` that does not exist (`COMPILE_QUEUE_TASKPOLICY`), so no build is slowed in it, on any host. It already stands in the memory reading the same way. The two calls keep their own cases in `hooks/test_compile_queue_cpu.py`. No product code changes, and no assert changes.

## Test plan

- Red: runs 51758029797 (main) and 51778161578. Green: a hand-started run of checks.yml on this branch, its two "macOS: shell suites" jobs. The duo-fold suite, which was skipped behind the red step, runs there too.

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
