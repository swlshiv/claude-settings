# Merge records and code still count a lane-lint PASS as proof while the queue is on

- **What.** While the merge queue is on, only a green run of the live head counts as a merge proof. A lane-lint PASS counts only where main has no merge queue. owner, 2026-12-13 18:49 CST: the merge queue stays. It is no longer a trial. owner, 2026-12-14 00:53 CST: keep the root rule text that lets a lane-lint PASS merge only where main has no merge queue.
- **Where.** Each line below still states the old rule, with no queue qualifier, or calls the queue a trial.
  - Decision `merge-practices`, rule M3: a pending head may merge under a lane-lint PASS.
  - Decision `no-merge-onto-red-main`: a lane-lint PASS stands for a pending head, and lifts a pending head on a red main.
  - Decision `draft-until-reviewed`: a ready PR merges on a local lane-lint PASS of its head.
  - Decision `batch-freeze-lane-set`: a batch head merges on a batch-head lane-lint PASS.
  - Decision `lanes-run-no-full-ci-job`: a lint PASS is not needed before the ready mark, and the PR merges on whichever proof arrives first.
  - `merge/merge.py`, constant `QUEUE_CITE`: calls the queue "a one-day queue trial". Its PUT fallback is still true (decision `merge-needs-current-base`, section "Direct merge (the queue off)"). The constant's text prints in the refusals that cite it.
- **Decision.** `merge-needs-current-base`, which records that the queue stands.
- **Retire.** Close when each line above says that while the queue is on, only a green run of the live head counts, and `QUEUE_CITE` no longer says "one-day queue trial". A test in `merge/test_merge.py` must check it. No test checks this wording yet.
