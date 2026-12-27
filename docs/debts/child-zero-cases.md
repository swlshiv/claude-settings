# Strict passes a child suite that runs no case

- **What.** The rule: A test file with a TestCase runs its cases when run directly (calls unittest.main). The strict group `suites` finds such a file in a child. This record waits for its closing test to stand on main.
- **Where.** lint/check_suites_have_main.py; decision zero-cases-fail; ci-hygiene step 10.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** `lint/test_compliance_probes.py::ChildSuites` passes.

Holes: 16, 34, 92
