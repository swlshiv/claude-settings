# Strict asks no child if each built part can be reached

- **What.** The rule: A design is landed in a record or declared abandoned, and no capability is left unreachable (rule building-land-design-or-abandon). A breach that passes today: A finished screen with no route or menu entry. Not settled: whether the rule binds a child repo in this form.
- **Where.** hand:design-records.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Add the unreachable-capability question to the row. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 77
