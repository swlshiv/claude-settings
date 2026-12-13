# A pull request the queue drops for a lost runner is queued again by hand

**What.** When the merge queue drops a pull request because a GitHub runner was lost, nothing queues it again. A session queues it by hand. This happened to #4716 (18:45 CST, 2026-12-12).

**Where.** `merge/merge.py`, the queue path that handles a dropped entry.

**Decision.** `none`.

**Retire.** A dropped entry for a lost runner is queued again by the tool. The case that shows it is in `merge/test_merge.py`.

Seen: 2026-12-12 x1
