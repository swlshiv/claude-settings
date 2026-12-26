# No strict row reads a test stand-in that lacks a keyword in a child

- **What.** A child test stand-in that cannot take a call the product makes fails only when the test runs, and no strict row reads it.
- **Where.** `lint/check_standin_signatures.py`.
- **Decision.** `standins-accept-callers-keywords` (a stand-in takes each keyword its callers pass).
- **Retire.** Strict runs the check over the child, or the table says why the rule does not bind a child. A case in `lint/test_compliance_probes.py` shows the breach red.
