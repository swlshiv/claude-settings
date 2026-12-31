# A local merge can pass with no review record

- **What.** Ios-adblock pull request 234 (merge commit 6bc21db) merged with no review record on the pull request. The review ran (a fail, then a fix check that passed), but no log of it was posted. The session's mail to the Mac says so. Pull request comments were not re-read, so a later post is unchecked. A local session is the usual merger, so the gap is likely to recur.
- **Where.** `merge/merge.py:2773` asks for a review record only when the session is cloud and a standing role or a lane on another head applies. A local merge asks for none. The debt `merge-commit-skips-review` covers a change made after review, not a missing review. The ios-adblock `CLAUDE.md` says whether a change needs a review is judged, not checked.
- **Decision.** none.
- **Retire.** `merge/test_lane_lint.py` gets a case: a local `--confirm` merge of a pull request with no review log is refused. It is red on today's code and green after the fix. No such case exists yet.

Seen: 2026-12-30 x1
