# The review log rules contradict each other

**What.** Pair (a) of rules in `pr-review-record` clashes. The code follows one side, and the owner has not ruled which side holds. Pair (b) is ruled, and the record does not match the ruling yet.

(a) The clean-merge walk. The clean-merge rule says every commit after the Head is a two-parent merge. The limits say a one-parent commit ends the walk as stale. The page-commit rule in "The review a changed head owes" says a one-parent page commit carries the review log and the lane lint. The code follows the page-commit rule (`merge/merge.py` `clean_merges_after`).

(b) The fresh full review. Rulings: owner, 2026-11-10 15:44 CST: a fix verifier PASS ends review after any round, a failed round 1, 2, 3 or 4 too (item 471 a). owner, 2026-11-13 18:35 CST: a passing fix verifier after a failed round 1 or 2 reads done too. owner, 2026-11-05 21:31 CST: a fix check may follow a FAIL in any round (item 271 b). The section "The review a changed head owes" still says a head that moved after round 3, and a round that read an older head, owe a fresh full review with no `Fix check:` line. That bullet is a coordinator pick, not a ruling. `pr-review-record` must let a passing fix verifier end review on those two cases. It may keep the fresh full review for a head with no passing fix verifier. The code accepts a fix verifier on such a head (`merge/merge.py` `main`, the `--fix-check` branch).

**Where.** `docs/decisions/pr-review-record.md`: the section "The review a changed head owes", and "The limits". Code: `merge/merge.py` `clean_merges_after` and `main`.

**Decision.** `pr-review-record`, the review log on a PR. It holds both pairs.

**Retire.** Closed when the owner rules (a), and `pr-review-record` is rewritten in place to the ruled reading of (a) and (b). `merge/test_merge.py::ReviewFixRules.test_a_fix_pass_after_round_three_with_guard_no_is_done` must still pass.
