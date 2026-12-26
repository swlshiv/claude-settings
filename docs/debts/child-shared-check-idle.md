# A shared check that no pull request starts counted as wired

- **What.** Fixed by the item `shared-checks` of the strict `ci` probe: a shared check counts only in a job that the rollup needs, which a ready pull request and the merge queue start. This record waits for its closing test to stand on main.
- **Where.** ci probe item shared-checks (`ci_action_calls`, `ci_wiring_faults`).
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Closed when `lint/test_compliance_probes.py::ChildCiSharedWiring` passes: it holds a red case for a check that no pull request starts.

Holes: 33
