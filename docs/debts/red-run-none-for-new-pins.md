# Red-run none passes new pins with no red run

- **What.** About 10 of 203 `Red-run: none` reasons in `tests/guard` commits pin present behaviour with no red run. The check cannot tell a pin from a rename, so these pins pass. 28% of adding commits use none.
- **Where.** `lint/check_red_run.py`, the `Red-run: none` rule. Examples: commit 33088a1e, which pins the owned-job, Apple and bang cases of the kill family; commit c86c62f4, which pins that an agent's red-run call from its own worktree passes the guard; commit 7b7b8553, which pins the allow side of the lint start at a full disk.
- **Decision.** `test-practices`, P2: prove red first on a named old commit, with a green control beside it.
- **Retire.** `lint/test_check_red_run.py` gains a case: a commit that adds a pinned case with no red run fails, and a pure rename passes.
