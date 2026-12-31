# A refused command leaves a later amend on a commit the session did not make

**What.** A shell call of `git commit && git push` that a pre-tool hook refuses runs neither command. A session that then amends rewrites the previous HEAD (2026-12-15, lane guardset-crlf-windows: it rewrote a merge commit and pushed it). The guard `amend-pushed` now refuses an amend when HEAD is a merge commit or a remote ref holds it. Still open: an amend of an unpushed HEAD that is not this session's own (step `amend-after-refused-commit`), and an amend with nothing staged (step `amend-guard-merge-head`, which the red-run remedy uses to reword). Claude hits the first whenever a hook refuses a chained commit and the older HEAD is local only.

**Stray branch.** `claude/beautiful-chatelet-a5a754` is on origin, a reworded copy of main's tip, so nothing is lost. The owner said to ignore it (13:18 CST, 2026-12-15).

**Where.** `hooks/guard_amend.py`: `head_held` judges only merge and pushed heads.

**Decision.** `amend-pushed-head` (no amend of a merge commit or a pushed commit), section "Not covered".

**Retire.** Close this debt after a case exists that refuses an amend of an unpushed commit this session did not make, and `hooks/test_guard_amend.py::AmendPushedCase` runs it green.
