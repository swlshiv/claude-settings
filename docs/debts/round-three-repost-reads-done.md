# A same-head full repost can read done over a failed round 3

- **What.** The record `[1 PASS or FAIL, 2 FAIL, 3 PASS]` is accepted at the same head as an earlier record whose round 3 FAILed. The review then reads done with no fix. The first branch of `round_three_refusal` reads only the new record's rounds 1 and 2.
- **Where.** `round_three_refusal`, the refusal of a third round in `merge/merge_review_read.py`.
- **Decision.** `pr-review-record` (the review record form and the done rules).
- **Retire.** A case in `merge/test_merge.py` posts that repost over the failed round 3 and expects exit 2.
