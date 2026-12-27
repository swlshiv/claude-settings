# Only a reader grades a child's screens at each size and theme

- **What.** The rule: Each screen is checked at every size and theme it ships in (rule verification-screens-verdict). A breach that passes today: A new screen that no check draws passes until a reader notices it.
- **Where.** hand:screen-checks; probe design.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Have probe design compare the child's screen files with the routes in shoot.json. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 72
