Small findings of the CI speed lane, each from a passed review or from an incident of Dec 24 and 25, 2026.

**A retire or drop line above the posted session link counts now.** GitHub's route rewrites the text of a pull request that a cloud session opens, and leaves the session link as its last paragraph. A `Retire-run:` line above that link was not read, so `merge 5829 --ready` refused a right text. The reader now skips a last paragraph that holds only the session link or the `Session:` line, when the posted footer stands in the text. Prose with a link in it is still read as text.

**The push guard**
- `git commit -F <file> --trailer "Red-run: ... $SHA"` is allowed or refused by its typed values, also when the message comes from a file.

**The CI watcher**
- `x=$(cd a && merge 1 --ready)` and `(cd x && gh pr ready 12)` name the right folder and number.
- A `cd` inside a many-line `case` arm or a function that nobody calls does not move the folder.
- `merge -C /c/Users/...` in Git Bash on Windows finds its folder.

**Tests that were missing**
- Two texts that the lane lint reader copies from `bin/ci-job` are matched against the line that `bin/ci-job` really prints.
- A narrowed scope-script change that also holds lint/workflow_steps.py stays narrow.

**Texts**
- New debt `ci-uses-step-hang`: no hang stop covers a third-party `uses:` step, so one hung checkout held the merge queue for 28 minutes.
- Skill ci-hygiene, merge steps: how to end a stuck queue run of your own pull request and queue it again, and when the guard allows it. Both ways to cancel work in a cloud session.
- A main run that covers a reverted commit is described in narrower words, and one test is renamed to what it asserts.

Rules checked: hang-stop — no change
Rules checked: run-cancel — no change

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

Drops-lines: docs/notes/revert-inside-own-push-unread.md -- the one-line note is rewritten in place and keeps every case, with the squash or rebase branch commit added
