Four more known gaps are closed on main, so their records go.

| Debt | What was wrong | Fixed by |
|---|---|---|
| `child-zero-cases` | A child repo's test file could run no case at all and still read green | pull request 5956 |
| `clash-hides-ready-checks` | A clash with another open pull request showed up only after the ready checks had run | pull request 5964 |
| `ready-count-reads-wrong` | A passing run read as "2466 skipped", because an app's own log line held that word | pull request 5964 |
| `ready-also-fails-false` | A failing check was said to fail on main too, only because the copy of main had no packages installed | pull request 5964 |

A debt is judged by its text on main, so each fix could not delete its own record. Each one names a single test case or class. The debt retire check runs them in the merge queue. The two records that cited one of them now name the pull request. One more sentence, in decision ci-wait-reads-run-status, now says "the CI step" where a roadmap step could be read.

It also files one new debt, rules-lines-miss-uncommitted: the tool that prints the "Rules checked" lines says nothing when the change is not committed yet. This pull request met it.

Rules checked: ci-wait-reads-run-status — no change
Rules checked: lanes-run-no-full-ci-job — no change

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
