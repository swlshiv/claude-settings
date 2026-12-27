A child repo's "edited tests" job runs every test file that a change edits in one job. In banchi such a job grew longer than the rest of the run. The shared action `actions/touched-tests` can now split those files over several jobs.

- **Two new inputs.** `shard` is `<i>/<n>`. `seconds` names a JSON file in the child's repo with the measured seconds of each test file. Both may stay empty: the action then runs every file in one job, as today.
- **An even split.** The longest file goes first to the lightest job. With no seconds file, the jobs differ by at most one file. The other jobs' files show in the line `not run here:`.
- **No silent gap.** A bad `shard`, or a seconds file that is missing or cannot be read, fails the job and runs nothing. A job with no file stays green and says that it proves no test.
- **One splitter.** This repo's own edited-tests job already had the balancing code. It moved to `hooks/shard_balance.py`, and both use it.
- **How a child takes it up:** skill ci-hygiene, snippet "Child's edited-tests job", with a small count job and a matrix.

**Limit:** the split is by file. One test file of 22 minutes, as banchi has, still takes 22 minutes.

**Not proven here:** the snippet has not run in a child repo yet. The Windows step runs first in this pull request's CI.

**Cost:** no new process in a job. A child that uses the snippet starts one short count job.

Rules checked: child-ci-split — no change

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
