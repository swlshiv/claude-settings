# Strict reads two of the four silent-undo reads, and no caller

- **What.** The hand row `silent-undo` audits history for lost lines and reversals only, so a revived note and a lost owner quote pass. A child with no `silent-undo` caller passes too, and its merge outside the merge tool is read by nothing before it lands.
- **Where.** `lint/check_silent_undo.py`; `actions/silent-undo`; hand row `silent-undo` of skill `compliance-check`.
- **Decision.** `silent-undo-check-design` (the reads of the silent-undo check).
- **Retire.** Strict reads the child's workflows for the caller, or runs all four reads. A case in `lint/test_compliance_probes.py` shows the breach red.
