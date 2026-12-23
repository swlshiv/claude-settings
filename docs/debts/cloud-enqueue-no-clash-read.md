# A cloud enqueue skips the clash read

**What.** A cloud enqueue does not run the clash read. `confirm` skips `queue_clash`, and `enqueue_step` prints the auto-merge call, because a cloud session has no GraphQL to read the queue. A conflicting queue entry therefore reaches the queue and fails there.

**Where.** `merge/merge_confirm.py`, `confirm`: the `CLAUDE_CODE_REMOTE` condition on the `queue_clash` call.

**Decision.** `merge-lock` (the merge lock and its queue bullet).

**Retire.** Closed when a cloud enqueue either runs the clash read or refuses to enqueue without it. The case `merge/test_merge_queue.py::QueueClash.test_a_cloud_enqueue_never_skips_the_clash_read` shows it closed. The case is not written yet, so the check reads red until the fix adds it.
