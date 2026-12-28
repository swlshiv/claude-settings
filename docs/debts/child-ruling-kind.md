# No strict row reads the Kind line of a child's records

- **What.** A child that does not call the ruling-kind action can add a decision record with no Kind line, and strict passes it.
- **Where.** `lint/check_ruling_kind.py`; `actions/ruling-kind`.
- **Decision.** `rulings-declare-kind` (each ruling declares its kind).
- **Retire.** Strict asks for the action or runs the check on the child, or the table says why the rule does not bind a child. A case in `lint/test_compliance_probes.py` shows the breach red.
