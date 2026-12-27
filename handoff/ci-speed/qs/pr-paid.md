Four known gaps are closed on main, so their records go.

| Debt | What was wrong | Fixed by |
|---|---|---|
| `confirm-skips-draft-inside` | The after-merge steps skipped a merged pull request that still read as a draft | pull request 5936 |
| `close-reopen-leaves-red-check` | A draft closed and opened again kept a red check on its head | pull request 5936 |
| `child-shared-check-idle` | A child repo could hold a shared check that no pull request starts | pull request 5941 |
| `child-shared-check-narrow` | A child repo could narrow a shared check with an input, unseen | pull request 5941 |

A debt is judged by its text on main, so each fix could not delete its own record. Each one names a single test case or class. The debt retire check runs them in the merge queue.

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
