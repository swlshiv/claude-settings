# Strict asks no old child guard for its red case

- **What.** The rule: A guard is trusted only after it goes red on its defect (rule verification-trust-guard-after-red). A breach that passes today: An older child lint has tests that only feed clean input. Not settled: whether the rule binds a child repo in this form.
- **Where.** hand:tests-first.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Add a hand row that names, for each child guard or check, the case that goes red. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 65
