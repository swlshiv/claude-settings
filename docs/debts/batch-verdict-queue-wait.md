# The batch verdict does not test the queue wait or the run count

**What.** `batch_verdict` in `merge/combine_train.py` compares the separate lane lints with one lint of the batch head plus the clash rate times one rebuild. It reads no merge queue wait and counts no queue run. So its hint can call for a batch that merges no sooner, or that adds a run.

**Where.** `merge/combine_train.py` `batch_verdict` and `read_measures`.

**Decision.** `session-tiers` (the batch test, owner, 19:56 CST Dec 16, 2026).

**Retire.** A case in `merge/test_merge.py` (red first): the verdict sends each pull request alone when the batch would not beat the queue's wait, or would add a queue run. Not built: the case is not written.

Seen: 2026-12-19 x1
