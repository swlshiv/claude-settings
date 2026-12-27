The second cut of the merge queue run. In 20 full green queue runs from 00:00 CST Dec 25, 2026 the longest job took 17.3 min in the middle and 19.2 at most. The Windows janitor sweep shard 2 of 2 led 11 of them, its mutation test 4, the compliance probe suite 3. No job waited for a runner.

- **The Windows janitor sweep runs in three shards**, one new job `checks-windows-sweep-3`.
- **Its Windows mutation test runs in two halves**, one new job `checks-windows-sweep-mutation-b`. macOS still runs it whole.
- **The compliance probe suite runs in four shards side by side** inside its own job, `checks-14`.
- **The scope job fetches no old file contents** (`filter: blob:none`).

Expected by a model from those 20 runs: 14.4 min in the middle, 17.2 at most. The real numbers come from five full queue runs after the merge. The home of the measures is decision ci-job-caps.

No test is dropped: the shards of each suite add up to the whole suite, and a case per suite pins that each test runs exactly once. Two pins that expected one whole mutation run on Windows now hold the two halves, so no sliced run passes as the whole.

## Test plan

- Red before and green after: `lint/test_windows_split.py`, `lint/test_push_skip.py`, `lint/test_checks_step_scope.py`, `lint/test_all_jobs_passed.py` and the ShardWiring class of `lint/test_compliance_probes.py`.
- Before the merge: a run of checks.yml started by hand on this branch, since a ready pull request starts no Windows job, with the shard counts read from its logs.

Rules checked: ci-checkout-cut — no change
Rules checked: ci-job-caps — no change
Rules checked: lanes-run-no-full-ci-job — no change

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
