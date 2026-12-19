# The review log rules contradict each other

**What.** Both pairs of `pr-review-record` are settled by pull request #5079 (settle the review log's two clashing pairs). This debt closes in the next pull request, which deletes this file.

**Decision.** `pr-review-record`, the review log on a PR. It holds both settled pairs.

**Retire.** The next pull request deletes this file once `merge/test_merge.py::ReviewFixRules.test_a_fix_pass_after_round_three_is_done_whatever_the_net_value` passes. That case is the successor of the case named with_guard_no_is_done, which commit dffdcf087d deleted when it dropped the guard path.
