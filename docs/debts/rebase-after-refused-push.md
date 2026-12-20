# A rebase of unpushed commits after a refused push

- **What.** After its push was refused (14:38 CST Dec 18), the PR 5045 test agent rebased its own unpushed commits. The rule "No destructive git" (`shared-trees-no-destructive-git`, CLAUDE.md) bars destructive git, and the rule's words do not name rebase. Whether a rebase of one's own unpushed commits counts as destructive is not settled.
- **Where.** No guard refuses a local `git rebase` in the session's own worktree. The guards that name rebase refuse it only in another checkout of this clone (`other-checkout`) or when the session's worktree is gone (`session-home`): `hooks/guard_checkout.py` (lines 24 and 40) and `SESSION_HOME_GIT_VERBS` (line 781). Nothing in `hooks/` reads the rule `shared-trees-no-destructive-git`. The guard that would stop it: none. Proposed, not built: a refusal of `git rebase` in the session's own worktree when the branch holds commits its remote lacks.
- **Decision.** none
- **Retire.** `hooks/test_guard.py` gains a case: a `git rebase` of a branch with unpushed commits, in the session's own worktree, is refused. Write it first and see it red on the current code. Not yet written.

Seen: 2026-12-18 x1
