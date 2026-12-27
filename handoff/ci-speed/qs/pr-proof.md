**Never to be merged.** This is one test of the merge queue, and I close it after the test.

The merge queue should drop a pull request at its first failed job, so that the ones behind it move on. Decision `run-cancel` asks for one real run that shows it: an entry at the front of the queue leaves while its other jobs still run.

This change adds one step to the job "Linux: guard mutation test (1 of 8)". The step fails, but only in the merge queue run of this pull request. Its own checks stay green.

- It cannot merge: the required check needs that job.
- If it did merge by mistake, the step would do nothing, because it names this pull request's number.

**What I read afterwards, by REST:** the app, the suite and the time of the posted check, the time the entry left the queue, and which jobs still ran then.

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
