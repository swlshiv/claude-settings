# take out reads local line

**What.** `take_out_refusal` in `merge/merge_queue.py` reads `own_session_link`, which accepts a cloud session link or a desktop `Session: local_` line, as main's reader has since the stamp change of 2026-12-13. A local session with a lease or role record can take out its own pull request, reversible and limited to its own. `merge/test_merge_queue.py` pins only the no-link refusal, so the own-pull-request pass of a local session has no case.

**Where.** `merge/merge_queue.py` `take_out_refusal`; `merge/test_merge_queue.py` `TakeOut`.

**Decision.** `session-tiers` (take-out of pull requests past the queue window, the batch runner's duty until its role was retired).

**Retire.** A case `merge/test_merge_queue.py::TakeOut.test_a_local_session_takes_out_its_own_queued_pull_request` (not written yet) fails while a local session holding a lease takes out a queued pull request whose body holds its own `Session: local_` line, past the window, and is refused.

Seen: 2026-12-20 x2
