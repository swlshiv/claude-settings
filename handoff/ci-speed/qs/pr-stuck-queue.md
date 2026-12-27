One dead CI job can hold the merge queue, and nobody is told. It happened on Dec 25 (28 minutes) and on Dec 26 (41 minutes, with several pull requests behind it). GitHub ends such a job only after six hours, and the owner has ruled out time limits on jobs.

- **The watch that a merge starts now wakes the session when a queue run waits for one job that looks dead.** The wake names the job, the CI step and its start time, and gives the command to cancel the run and the one to queue the pull request again.
- **A green pull request right behind a stuck one also wakes its session.** That wake names the session to tell, and says not to cancel the other run.
- **It stops nothing by itself.**

**When a job looks dead:** it is the only job left, nothing in the run has moved for 600 seconds, and its step has stood 600 seconds longer than that step took in the newest green queue run. No new number is set.

**Measured by a replay on Dec 26, 2026:** 204 finished queue runs here gave 4 hits, 1 of them false. 192 queue runs of banchi gave 1 hit. Without the comparison to a green run, 11 of 14 hits here were false.

**Cost:** nothing until a run is 600 seconds old. Then at most one jobs read per look at the queue.

**Limits, in decision ci-wait-reads-run-status:** a run with several unfinished jobs is not judged. A step whose time depends on the pull request, such as the debt check, can wake falsely. How far GitHub's live step times lag is not measured.

**Tests:** nine new cases, red before and green after. The reviewer planted three faults, and each turned its named case red.

This closes debt `ci-uses-step-hang`. Its last sentence, that a `run:` step wakes nobody, was wrong: a lost runner takes the hang stop with it, so a `run:` step can hang there too.

Rules checked: ci-wait-reads-run-status — no change
Rules checked: hang-stop — no change

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
