# A fresh review after a passed round 2 has no accepted record form

- **What.** Some fresh reviews are owed after a passed round 2, for a reason the merge tool cannot read from the records, such as a round that read an older head or a record made by hand. The record `[1, 2 PASS, 3]` is then refused as "round 3 follows a passed round 2, and a pass ends the review."
- **Where.** `round_three_refusal`, the refusal of a third round in the merge tool.
- **Decision.** `pr-review-record` (the review record form, and when a changed head owes a fresh full review).
- **Retire.** A case in `merge/test_merge.py` shows that such a fresh review has an accepted record form that matches the decision.
- **Not this debt.** A small fix after a passed round 2 that fails its fix check owes no round 3. It goes into a new pull request, which starts at round 1 (owner, 2026-12-24 16:33 CST, page item 1334 b; decision `hold-unsafe-after-round-3`). Pull request 5512 was that case, and 5537 replaced it. What stays open is the fresh full review of a head that no fix check covers (owner, 2026-12-11 13:27 CST, page item 1088 c, in the decision above).

Seen: 2026-12-23 x1
