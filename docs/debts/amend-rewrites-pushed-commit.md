# A `git commit --amend` on a commit already pushed passes the guards

- **What.** No guard refuses `git commit --amend` when HEAD is already on its upstream. A session that amends after a refused or skipped commit rewrites the pushed commit with a new message, and the next push is rejected as non-fast-forward. It happened on PR 5037: a hook refused the commit call, so the fix commit never existed, and the amend then rewrote the pushed commit `6ad1cd1f53`. Nothing was lost (the tree was equal) and a soft reset to the pushed tip repaired it. The red-run hook's own remedy text says "reword it with `git commit --amend`", which invites the act.
- **Where.** Guard family `hooks/guard_shared_tree.py` or `hooks/guard_push_delete.py` would hold the rule; the remedy text is in the red-run rule's refusal.
- **Decision.** none. Related: rule `shared-trees-no-destructive-git`.
- **Retire.** A rule refuses `git commit --amend` when `git rev-list @{u}..HEAD` is empty, and the red-run remedy says to amend only an unpushed commit. A red case and a green case in the guard family prove it.

Seen: 2026-12-18 x1
