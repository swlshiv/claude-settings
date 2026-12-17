# A section file's first line reads as a comment

- **What.** `lint/comment_only.py` drops a Python file's line-1 comment, so a push after a green head that only changes a guard section file's `# section <n>` line reads as comment-only. `ci-scope.sh` then turns the test flags off and `Record slug length` does not run, so a renumber onto a number another PR holds passes the PR's own run.
- **Where.** `py_code` in `lint/comment_only.py`; its caller in `.github/scripts/ci-scope.sh` (the comment-only skip after a green head).
- **Decision.** `section-number-clash-ready` (a clash of guard section numbers is red before ready): its open items name this gap.
- **Retire.** A line-1 `# section <n>` comment counts as code, so a header change is not comment-only. The fix adds a case to `lint/test_ci_scope.py` (`CommentOnlyDelta`) that shows it. Owner asked for the fix at 09:20 CST Dec 17 2026 ("fix this please").
