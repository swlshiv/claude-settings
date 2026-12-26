# A ready check reads "also fails on" a base where it passes in a clean checkout

- **What.** `merge N --ready` said that q_max's invariant check also fails on commit 4cd6df850, the merge base. In a clean checkout of that commit the check passes. Reported by q_max's session. Cause not proven. Not the same as `base-read-diff-only-check`, which gives a false "passes on" phrase.
- **Where.** `merge/merge_ready_pass.py`, `base_read_phrases`: the base read runs the failing check once, alone, in a detached worktree of the merge base, and reads only that run's own PASS or FAIL line. The code read does not show why the base run fails where a clean checkout passes. A file the worktree does not hold, or a stale cache, would do it. Neither is traced. ci-job's rerun cache serves a passing base only, by its docstring.
- **Decision.** `lanes-run-no-full-ci-job`: the base read of a failing ready check, and its `also fails on` phrase.
- **Retire.** Closed when a case in `merge/test_merge_lane_ready_checks.py` shows that a check which passes on a clean copy of the merge base prints no `also fails on` phrase for that base. No case covers it now.

Seen: 2026-12-26 x1
