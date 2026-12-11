# A same-head full repost can read done over a failed round 3

**What.** `round_three_refusal`'s first branch tests only the new record's rounds 1 and 2, and its triggers need an earlier log at another head. So a full review at the same head, [1 PASS, 2 FAIL, 3 PASS] with net value positive, is accepted over an earlier same-head [1 PASS, 2 FAIL, 3 FAIL] that reads open (guard or check yes, no net value stated). The state then reads done. Found by the round-1 reviewer of PR 4627 (the full review in place pull request). PR 4627 did not add it: origin/main has the same first branch.

**Where.** `merge/merge.py`, `round_three_refusal` (its first branch).

**Decision.** `pr-review-record` (the review record form and the done rules).

**Harm.** A guard or check change whose round 3 FAILed can reach done at the head that round reviewed, with no fix. The safety holes that round named can merge to main. Mistake: a lane or a reviewer reposts the full review at an unchanged head after a failed round 3.

**Retire.** `round_three_refusal` refuses that repost. A case in `merge/test_merge.py` posts the same-head repost over the failed round 3 and expects exit 2.
