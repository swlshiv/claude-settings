# Merge records and code still speak as if there is no queue or a trial

- **What.** With the merge queue on, only a green run of the live head counts. Five decisions and one code constant still name a lane-lint PASS as a merge proof, or call the queue a one-day trial.
- **Where.**
  - Decision `merge-practices`, rule M3: allows a pending head on a lane-lint PASS.
  - Decision `no-merge-onto-red-main`: a lane-lint PASS lifts a pending head on a red main.
  - Decision `draft-until-reviewed`: names a lane-lint PASS as a merge proof for a ready PR.
  - Decision `batch-freeze-lane-set`: names a batch-head lane-lint PASS as a merge proof.
  - Decision `lanes-run-no-full-ci-job`: names a lint PASS as a merge proof.
  - `merge/merge.py`, constant `QUEUE_CITE`: calls the queue "a one-day queue trial".
- **Decision.** `merge-needs-current-base`, which records that the queue stands (owner, 2026-12-13 18:49 CST).
- **Retire.** Close when each line above says that while the queue is on, only a green run of the live head counts. A test in `merge/test_merge.py` must check it. No test checks this wording yet.
