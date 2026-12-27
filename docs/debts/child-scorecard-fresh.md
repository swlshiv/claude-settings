# Strict does not say that a child's scorecard is old

- **What.** Strict runs every group but `scorecard`. So a child's docs/health/compliance.md can hold scores of weeks ago beside a passing run, and a reader takes them as today's.
- **Where.** `lint/compliance_probes.py`, `NOT_STRICT`; skill `compliance-check`, step 4.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** A strict row compares the scorecard's own commit and date with the child's head and the parent's rows, and names an old one. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: M2
