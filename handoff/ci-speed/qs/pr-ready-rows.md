In a repo whose CI is off, such as q_max, nothing ran the repo's own ready checks before a merge. The merge tool read a lane-lint PASS as proof, and that PASS did not cover them.

- **The ready checks run once, when the pull request is marked ready.** `merge N --ready` runs each check that the repo lists. When all pass, it adds the line `Ready checks: PASS` to the lane-lint comment of that head. A merge refuses a PASS without that line.
- **A draft's lint stays quick.** It skips those checks and says that they are owed. In q_max one run of them takes about 1,000 seconds with its test step, and three lints per pull request would have run them three times.
- **The proof stays with its head.** The line is posted only for the head that was linted, or one that adds a clean merge of main. A later commit needs both again.
- **What is owed is visible:** `--audit-prs` and `--reviewed` print `ready rows owed` for such a draft.

Repos whose CI is on do not change: their run on GitHub is the proof, as before.

**Limits, in decision private-repos-no-ci:** a check that the lint skipped by scope, and one added to the base after the lint, are named as covered though they did not run.

**Tests:** each point is red before and green after, in seven merge suites. A planted fault that posts the line without a PASS of that head turns four cases red.

Rules checked: hang-stop — no change
Rules checked: lanes-run-no-full-ci-job — no change
Rules checked: private-repos-no-ci — no change

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
