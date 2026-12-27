# Strict reads a child's test map on recent changes only

- **What.** The rule: Each repo's tests are split and mapped, so no file picks more than half of them and each path has a test. A breach that passes today: A helper that picks 80% of the tests and was not changed in the last 20 merges: test-pick reads `in shape`.
- **Where.** test-pick probe; skills/ci-hygiene/pick_check.py.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** On a strict run, give select every tracked non-Markdown path. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 37
