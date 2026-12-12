# The review record rules contradict each other

**What.** Two pairs of rules in `pr-review-record` clash. The code follows one side of each pair. The owner has not ruled which side holds.

(a) The clean-merge walk. The clean-merge rule says every commit after the Head is a two-parent merge. The limits say a one-parent commit ends the walk as stale. The page-commit rule in the review-a-changed-head list says a one-parent page commit carries the record and the lane lint. The code follows the page-commit rule (`merge/merge.py` `clean_merges_after`).

(b) The fresh full review. The rules on a head that moved after round 3, and on a round that read an older head, say that head owes a fresh full review with no `Fix check:` line. The `--fix-check` order in the limits, and decision `hold-unsafe-after-round-3`, allow a fix verifier on such a head. The code accepts a `Fix check:` line on any record that has none (`merge/merge.py` `main`, the `--fix-check` branch).

**Where.** `docs/decisions/pr-review-record.md`: the section on the review a changed head owes, and the limits. Code: `merge/merge.py` `clean_merges_after`, `merge/merge.py` `main`.

**Decision.** `pr-review-record`, the review record on a PR. It holds both pairs.

**Retire.** Closed when the owner rules each pair (waiting-page item), `pr-review-record` is rewritten in place to the ruled reading, and the pinned case in `merge/test_merge.py` passes on that reading.
