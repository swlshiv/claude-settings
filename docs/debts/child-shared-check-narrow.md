# A shared check that a child narrowed counted as wired

- **What.** Fixed by the item `shared-checks` of the strict `ci` probe: it reads the inputs of each shared check against `actions/shared-check-inputs.json`, and an input that narrows a check, or a code-check with no `base`, is a gap. This record waits for its closing test to stand on main.
- **Where.** ci probe item shared-checks (`ci_input_faults`); `actions/shared-check-inputs.json`.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Closed when `lint/test_compliance_probes.py::ChildCiSharedWiring` passes: it holds a red case for each input that narrows a check.

Holes: 32
