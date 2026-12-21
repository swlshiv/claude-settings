# Agents stall on a background cheap-lints run

- **What.** Agents of roles builder, test-author and record-writer started `cheap-lints --diff origin/main` in the background, then stopped with "waiting on its own background work". On 2026-12-18 four agents stalled. The stream watchdog ("no progress for 600s") failed three of them, one of them twice. A fourth, a test-author, was stopped after more than 40 minutes with no verdict. Impact: commits sat unpushed for 20 to 60 minutes, and the spawner had to push the stranded commit or resume the agent. Unmeasured: how long a cheap-lints run takes in these worktrees on average, and how often a push waits on it. Related: `agents-wait-on-whole-cheap-lints` (agents that wait on purpose, against their brief) and `cheap-lints-silent-locally` (a slow run prints no progress).
- **Where.** The agent rules for roles builder, test-author and record-writer, which ask for a cheap-lints verdict before a push. The lint is `~/.claude/bin/cheap-lints`.
- **Decision.** none.
- **Retire.** Not built. No runnable test file exists yet.

Seen: 2026-12-18 x4
