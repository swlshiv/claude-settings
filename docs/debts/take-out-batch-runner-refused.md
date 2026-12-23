# The merge tool refused a batch runner every pull request in `--take-out`

**What.** Moot since the batch runner role was retired (ruling `own-eliminate-batch-runner`, owner, 15:04 CST Dec 22, 2026): no session takes other sessions' pull requests out of the merge queue to batch them. This record stays only until its file is deleted in a change of its own, because the debt close check reads a Retire from main.

**Where.** `merge/merge_queue.py` `take_out_refusal`.

**Decision.** `session-tiers`, Merge duties.

**Retire.** `merge/test_merge_queue.py::TakeOut.test_a_local_session_is_unjudged_though_it_holds_the_old_batch_lease` shows that the retired lease changes no take-out verdict.

Seen: 2026-12-16 x1
