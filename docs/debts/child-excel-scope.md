# Strict does not read how far a child's Excel checks reach

- **What.** The rule: Excel repos run the shared excel checks over the whole repo. A breach that passes today: excel-checks with `checks: ascii-source` only.
- **Where.** excel probe.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Run excel_checks.py over the child from the probe. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 51
