# No strip_redirections row for three redirect forms

The scanner table `STRIP_REDIRECT_CASES` (tests/guard/s29942-merge.py) has no row for `<<<`, a spaced `>& log`, or `2>&1)`. `<<<` has no case at any level. Decision: `test-practices`. Seen by the round 1 review of PR 4798, 2026-12-13.
