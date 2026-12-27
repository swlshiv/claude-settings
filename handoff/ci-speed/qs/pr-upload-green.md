The shared mutation report keeps its logs as a file for later reading. When that upload failed, the whole job went red, and in a repo with a merge queue that drops a pull request whose tests all passed. banchi met this with its own measurement uploads.

- **A failed upload of the logs no longer fails the job** (`continue-on-error: true` on that step only). The two steps that run the report and the replay can still turn the job red.
- **The upload action moves from v4 to v7.0.2**, since v4 runs on a Node version that GitHub is ending. Name, overwrite and missing-file handling stay the same.
- **Skill `ci-hygiene` says the rule:** a step that keeps a trace or a log for later takes `continue-on-error: true`, except a step that runs only on a red job.

After a failed upload the job is green and the file is missing, so a reader takes a missing file as missing. Decision `mutation-ci-report-and-replay` says so.

**Tests:** two cases, red before and green after. Not measured: a live run with a failed upload. That rests on GitHub's documentation and the runner's code.

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
