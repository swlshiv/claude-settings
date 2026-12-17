# Agents wait on a whole cheap-lints run against their brief

- **What.** On Dec 15-16 a test-author or record-writer waited on a whole `cheap-lints` run before its push four times, though its brief said not to wait. Each time the spawner had to message it to stop and push (pull requests 4886 and 4895). On this PC one whole run took 1,375 s and another was stopped at 540 s, so each wait held the lane for many minutes. Time cost in all: unmeasured.
- **Where.** The agents' own rules ask for a lint verdict before a push, and a brief line does not outweigh them. The agent definitions are in the `agents` folder of this repo; the lint is `bin/cheap-lints`.
- **Decision.** none.
- **Retire.** Not built. An agent pushes without a whole cheap-lints verdict when its brief says not to wait, or the agent rules run only the lints of the changed files before a push. No runnable test file exists yet: `hooks/test_agent_lint_wait.py`.

Seen: 2026-12-16 x4
