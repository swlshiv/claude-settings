# A grant cite to an unknown ruling is not checked on the merge read

**What.** Only `--review-record` reads the ruled store, through `ruling_cite_unproven` in `merge/merge_review_read.py`. `parse_review` and `merge --reviewed` take any well-formed `#N, own-N-x` Grant cite with no store read, so a hand-posted record that cites a closed or unknown ruling parses. The `item N x` cite is format-only too. Round 1 finding F5 on PR 4488 (the granted round-4 row, merge ea9aa010cd) first named the gap, seen 2026-12-09 x1. Incident: a session posted an invented ruling id on PR 4481, corrected in comment 7604368402 (date unchecked).

**Where.** `merge/merge_review_log.py`: `parse_review`. `merge/merge.py`: `merge --reviewed`. `merge/merge_review_read.py`: `ruling_cite_unproven`.

**Decision.** `pr-review-record` (the review record and its Grant cite).

**Retire.** Closed when `merge --reviewed` reads the store for a ruling-id cite, and a case in `merge/` shows a hand-posted record that cites an unknown or closed ruling refused. Or, if the record tool stays the only reader, a case shows that a hand-posted record is refused at the merge read. Until then this debt stays open. Claude is not likely to hit it in normal work, since a hand-posted record is not the usual path; the PR 4481 incident is the reason it is a debt.
