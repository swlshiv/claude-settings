# A refused command chain runs none of its steps, so a later amend hits the wrong commit

**What.** A Bash call of `git commit && git push` that a pre-tool hook refuses runs neither step. A session that then runs `git commit --amend` assumes the commit exists and rewrites the previous HEAD instead (2026-12-15, lane guardset-crlf-windows: it rewrote the merge commit f47749c8ce and pushed it to `claude/beautiful-chatelet-a5a754`). Claude hits it in normal work whenever a push guard (red-run, pipe-hides-git-failure) refuses a chained call. No guard checks that HEAD is the commit the session made before an amend.

**Stray branch.** `claude/beautiful-chatelet-a5a754` is still on origin. It holds a flattened copy of old main, so nothing is lost with it. Its delete is refused by `archive-push-gates-delete`, even after the owner typed `override archive-push-gates-delete` once. Whether the override failed because it must stand alone as a message, or because the guard read it too early, is unmeasured. Removing it needs a fresh override, or an archive copy first.

**Where.** `hooks/guard_push_delete.py` holds the delete refusal; the amend step has no guard, and no file for one was looked up.

**Decision.** shared-trees-archive-then-delete (root CLAUDE.md rule).

**Retire.** A `git commit --amend` is refused when the commit it rewrites was not made in this session, and the stray branch is deleted.
