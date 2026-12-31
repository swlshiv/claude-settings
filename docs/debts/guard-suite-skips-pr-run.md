# A pull request run skips the guard suite and no lane is told

- **What.** In a repo whose base has a merge queue, no run of a pull request starts the guard suite, so the merge queue run is its first. Nothing tells a lane to start the manual run (`workflow_dispatch` of `checks.yml`) before it queues. Pull request 6108 (the edit record on a step lease) failed in the merge queue twice this way. A manual run cannot go on the pull request's head once that head has a run: decision `dispatch-not-on-pr-head` gives the route, a branch with one empty commit on top.
- **Where.** `.github/workflows/checks.yml`, the guard suite jobs and their `if` on `pr_full`; `.github/scripts/ci-scope.sh`, which sets it.
- **Decision.** `lanes-run-no-full-ci-job`.
- **Retire.** Not built. A lane whose change reaches the guard suite is told to start the manual run before it queues, or a pull request run starts that suite. No runnable test file exists yet.

Seen: 2026-12-31 x2
