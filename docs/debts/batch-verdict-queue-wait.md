# The batch verdict's queue-wait case waits to close this debt

**What.** `batch_verdict` in `merge/combine_train.py` now compares the queue's wait and queue runs (`queue_wait`), built in swlshiv/claude-settings#5254. The finding is fixed, and this record stays only until a change of its own deletes it. Closing it in that pull request ran every case of `merge/test_merge.py`, because its Retire line named the whole file.

**Where.** `merge/combine_train.py` `queue_wait` and `batch_verdict`.

**Decision.** `session-tiers` (the batch test, owner, 19:56 CST Dec 16, 2026).

**Retire.** `merge/test_merge.py::BatchVerdictQueueWait` passes; delete this record.

Seen: 2026-12-19 x1
