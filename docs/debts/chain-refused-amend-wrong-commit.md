# A refused command leaves a later amend on the wrong commit

**What.** A shell call of `git commit && git push` that a pre-tool hook refuses runs neither command. A session that then runs `git commit --amend` rewrites the previous HEAD instead (2026-12-15, lane guardset-crlf-windows: it rewrote the merge commit f47749c8ce and pushed it to `claude/beautiful-chatelet-a5a754`). The refusal's own printed remedy led there: see debt `red-run-new-amend-hint`, which holds the remedy text. This debt holds the gap after it: no guard refuses an amend whose target the session did not make (`own_changes` in `hooks/guard_paths.py` reads amend entries only to judge builder test paths). Claude hits it whenever a push guard refuses a chained call.

**Stray branch.** `claude/beautiful-chatelet-a5a754` is on origin. It is a reworded copy of main's tip (tree equal to f47749c8ce), so nothing is lost with it. Its delete was refused by the archive-before-delete guard (`hooks/guard_push_delete.py`) after the owner typed that guard's override once. Why the override did not lift it is unmeasured. The owner said to ignore it (13:18 CST, 2026-12-15).

**Where.** `hooks/guard_push_delete.py` holds the delete refusal. No file holds an amend guard.

**Decision.** shared-trees-archive-then-delete (root CLAUDE.md rule).

**Retire.** A `git commit --amend` is refused when the commit it rewrites was not made in this session.
