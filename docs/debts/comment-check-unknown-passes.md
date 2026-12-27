# A comment-check unknown reads the Code check PASS

**What.** In a local ready run, which has no env `CI`, a comment check that exits 2, for example because `--base` names a ref that does not exist, prints "comment check: unknown" and adds no failure. The Code check then reads PASS and exits 0, so an unread diff passes. In CI the same read is red.

**Where.** `actions/code-check/code_check.py`, `red_in_ci()` and `comment_check()`; the ready run is `bin/ci-job`.

**Decision.** `lanes-run-no-full-ci-job` (the Code check is a ready check; an unread check reads unknown, not pass).

**Retire.** `actions/code-check/test_action.py` gets a red case: in a local ready run with no env `CI`, a comment check that exits 2 makes the Code check read unknown or FAIL, never PASS.
