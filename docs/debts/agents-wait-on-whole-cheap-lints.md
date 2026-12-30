# Agents wait on a whole cheap-lints run against their brief

- **What.** On Dec 15-16 a test-author or record-writer waited on a whole `cheap-lints` run before its push four times, though its brief said not to wait. Each time the spawner had to message it to stop and push (pull requests 4886 and 4895). On this PC one whole run took 1,375 s and another was stopped at 540 s, so each wait held the lane for many minutes. On 2026-12-28 a spawner's brief asked a record-writer to run `bin/cheap-lints --diff origin/main` before its push. On pull request 6087 (Close two Windows test debts, a records-and-one-test change) the run took about 20 minutes on Windows and gave no verdict. The spawner then told the agent to stop and push. CI ran the same lint and passed, and the pull request merged. Time cost in all: unmeasured.
- **Where.** The agents' own rules ask for a lint verdict before a push, and a brief line does not outweigh them. On 2026-12-28 the cause was the spawner's brief, which asked for the whole run by habit. Decision `lanes-run-no-full-ci-job` names `bin/cheap-lints --diff <base>` as a local run for an agent (owner, 2026-12-12 17:38 CST). The agent definitions are in the `agents` folder of this repo; the lint is `bin/cheap-lints`.
- **Decision.** `lanes-run-no-full-ci-job`.
- **Retire.** Not built. An agent pushes without a whole cheap-lints verdict when its brief says not to wait, or the agent rules run only the lints of the changed files before a push. No runnable test file exists yet: `hooks/test_agent_lint_wait.py`.

Seen: 2026-12-16 x4
Seen: 2026-12-28 x1
