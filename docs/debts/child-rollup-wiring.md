# Strict does not read a child's all-jobs-passed wiring

- **What.** Fixed by the `rollup` item of the strict `ci` group: it runs the child rules on each workflow that holds `all-jobs-passed`, and asks the shared action for `workflow:`. The debt waits for its closing test on main.
- **Where.** lint/compliance_probes.py ci_rollup; lint/all_jobs_passed_rules.py child_problems; hand:ci-rollup-job, ci-rollup-needs.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Closed when `lint/test_compliance_probes.py::ChildCiRollup` passes: it holds a red case for a job left out of `needs:`.

Holes: 8, C5
