# The unlock DELETE has no landed check

**What.** After retry-net-method-safe, a 5xx on the unlock DELETE stops the unlock with a network stop, and the lock stays until a later run proves its holder gone, or someone unlocks it. Before, it was retried 3 times.

**Where.** `merge/merge_lock.py`, `GhLock.unlock` (the DELETE of the lock ref).

**Decision.** `standing-merge-grant`, the merge tool retries a lost write only after a check that it did not land (option c).

**Retire.** Give the DELETE the `landed` check that `GhLock.delete` has: a missing ref means done, a ref that names this run's commit means resend, another sha means never resend (a blind resend would delete another run's fresh lock). Shown closed by `merge/test_merge.py`.
