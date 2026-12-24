# A re-post of rounds 1 to 3 on a moved head is taken after a failed round 3

**What.** After a failed round 3, a re-post of rounds 1 to 3 on a moved head is taken as a valid record. The merge tool pins that behaviour in its tests.

**Where.** `merge/merge.py`, the re-post path, and `merge/test_merge_review_rounds.py`, which pins it.

**Decision.** `hold-unsafe-after-round-3`, the round rules after round 3.

**Retire.** A re-post of rounds 1 to 3 after a failed round 3 is refused. The case that shows it is in `merge/test_merge_review_rounds.py`.

Seen: 2026-12-12 x1
