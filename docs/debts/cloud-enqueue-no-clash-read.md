# A cloud enqueue skips the clash read

**What.** A cloud enqueue does not run the clash read. `enqueue_step` prints the auto-merge call and returns before `queue_clash`, because a cloud session has no GraphQL to read the queue. A conflicting queue entry therefore reaches the queue and fails there.

**Where.** `merge/merge.py`, `enqueue_step`: the `CLAUDE_CODE_REMOTE` branch that returns before `queue_clash`.

**Decision.** `merge-lock` (the merge lock and its queue bullet).

**Retire.** Closed when a cloud enqueue either runs the clash read or refuses to enqueue without it. The case `merge/test_merge.py::QueueClash.test_a_cloud_enqueue_never_skips_the_clash_read` shows it closed. The case is not written yet, so the check reads red until the fix adds it.
