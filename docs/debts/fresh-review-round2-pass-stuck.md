# A fresh review after a passed round 2 has no accepted record form

- **What.** Some fresh reviews are owed after a passed round 2, for a reason the merge tool cannot read from the records, such as a round that read an older head or a record made by hand. The record `[1, 2 PASS, 3]` is then refused as "round 3 follows a passed round 2, and a pass ends the review."
- **Where.** `round_three_refusal`, the refusal of a third round in the merge tool.
- **Decision.** `pr-review-record` (the review record form, and when a changed head owes a fresh full review).
- **Retire.** A case in `merge/test_merge.py` shows that such a fresh review has an accepted record form that matches the decision.
- **Sighting, 2026-12-23 11:14 CST, pull request 5512.** A failed fix check after a passed round 2 was taken as owing a round 3. The tool refused both forms of that round: `--round 3` alone after a posted round 3 ("this pull request already holds a round 3"), and rounds 1 to 3 in one record ("round 3 follows a passed round 2"). The way out was a new pull request, 5537. Decision `pr-review-record` says "A failed fix check owes the next round at the live head", but its round 3 line says "Round 3 runs only after a round 2 FAIL", and the `round_three_refusal` docstring says a failed fix verifier leads to the second round, never to the last. The decision and the code disagree. The owner rules which holds.

Seen: 2026-12-23 x1
