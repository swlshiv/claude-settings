# A pull request can open over uncommitted edits

**What.** A hook refused a whole command that staged and committed, so no part of it ran. The session's next commit
staged no files, so it held only a file that an earlier `git rm` had staged. The push and the draft pull request then
went out with one deleted line, under a message that described eleven files, and the session reported the work built.
A reviewer caught it (round 1 of pull request 4821, 19:36 CST Dec 13 2026). Harm: a false "built" report.

**Where.** `git push` and `gh pr create` in any checkout. No check reads whether tracked files still hold uncommitted
edits.

**Decision.** none

**Retire.** Not yet built. A case in `hooks/test_guard.py` shows it closed: opening a pull request is refused while a
tracked file holds an uncommitted edit, and passes on a clean tree.
