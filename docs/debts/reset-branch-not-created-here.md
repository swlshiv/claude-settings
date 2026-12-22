# Guard passes a reset of a local branch

- **What.** The guard does not read who created a local branch. `git checkout -B <branch>` and `git switch -C <branch>` pass when no other worktree holds the branch, so a worktree can reset a branch it did not create. Read, not run: the guard refuses these forms only when another worktree holds the branch, in the pointer rule (`hooks/guard_pointer.py`), or while a background command runs in the checkout (rule fg-bash-while-bg). On 2026-12-13 a builder reset an existing local branch and then put it back.
- **Where.** `hooks/guard_branch_worktree.py`, rule `two-worktrees-one-branch`: the comment block "Two worktrees never hold one branch" and the held-branch check behind it.
- **Decision.** `two-worktrees-one-branch`. It covers only the held-elsewhere case. Its sentence "For `-B`, `-C` and a forced add, a branch that no other worktree holds passes" is the design this gap sits in. Closing the gap reverses that sentence, so it needs the owner's grant first.
- **Retire.** After the owner's grant: a case in `hooks/test_guard.py` that runs `git checkout -B` and `git switch -C` on a local branch this worktree did not create, with no other worktree holding it, and expects a refusal. It is red on the current code. A guard change then makes it green.

Seen: 2026-12-13 x1
