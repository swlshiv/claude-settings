# Strict misses spellings of a time cap in a child's CI

- **What.** The rule: No CI step caps its time. The `ci` probe reads a `timeout` command in a step and in a script the step names, and Playwright's whole-run cap. A cap still passes in a make recipe, an npm script, Python or Node `timeout=`, a script that a script calls, a script named through a variable, and a cap held in a variable.
- **Where.** ci probe item hang-stop; decision hang-stop; ci probe `hang-stop`.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** class `ChildCiCommandCaps` in `lint/test_compliance_probes.py`

Holes: 44, 88
