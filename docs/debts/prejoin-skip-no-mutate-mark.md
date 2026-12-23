# A pre-join skip could run with no mutation run

**What.** Moot since the batch runner role was retired (ruling `own-eliminate-batch-runner`, owner, 15:04 CST Dec 22, 2026): the pre-join lint and its skip are gone, and every lane lint of a touched head runs the mutation test. This record stays only until its file is deleted in a change of its own, because the debt close check reads a Retire from main.

**Where.** `lane_lint` in `merge/merge_lane_lint.py`.

**Decision.** `lanes-run-no-full-ci-job` (a lane runs no full CI job, and the lint runs the mutation test shards on a touched head).

**Retire.** `merge/test_merge_lane_mutate.py::LaneLintMutation.test_mutation_test_touched_lane_on_a_normal_clone_starts_one_run` shows that a touched head starts the run.
