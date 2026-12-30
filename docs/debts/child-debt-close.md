# No strict row reads how a child closed a debt

- **What.** The merge tool runs a debt's Retire check. A child debt closed by a merge outside that tool has no proof, and no strict row reads it.
- **Where.** `lint/check_debt_retire.py`.
- **Decision.** `debt-close-runs-retire` (a debt closes only when its Retire check passes).
- **Retire.** A strict row reads the child's closed debts, or the table says why no row is needed. A case in `lint/test_compliance_probes.py` shows the breach red.
