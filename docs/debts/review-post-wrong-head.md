# A review round can post at a head it never read

**What.** `merge N --review-record --head <sha> --round 1:reviewer:sonnet:FAIL --post` takes a round for a head that the round never read. The tool checks `--head` only against the live head and the heads the pull request had before it. A record holds no field for the head its round read. On Dec 27, 2026, 14:22 CST, a session posted round 1 of pull request 5995 at the live head, though the round had read an earlier head, and had to delete the comment.

**Where.** `merge/merge.py`, the `--review-record` branch: its live-head check, which `pr_had_head` in `merge/merge_review_read.py` answers, and the record text that `review_body` in `merge/merge_review_log.py` writes.

**Decision.** `pr-review-record`, the review log's form and its head rules (a round that read an older head owes a fresh review).

**Retire.** A round line names the head its reviewer read, and `--review-record` refuses a `--head` that differs from it. The runnable test file that shows it closed: `merge/test_merge_review_log.py`.

Seen: 2026-12-27 x1
