# Strict reads no child test that skips its scope assert

- **What.** The rule: A test asserts that its scope is present before it asserts on the subject (test-practices P7). A breach that passes today: `if (await bar.count()) { expect(bar).toBeVisible() }` in a child with no `.code-check.json`.
- **Where.** code-check scope_before_subject_check.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Make strict run scope_findings over every JS and TS test file of the child. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 36
