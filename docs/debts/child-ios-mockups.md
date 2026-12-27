# Strict reads no iPhone mockup of a child repo

- **What.** The rule: An iPhone mockup uses the system font, safe-area insets and folded-then-unfolded Duo frames (skill ios-apps). A breach that passes today: A tracked child mockup set in Georgia with no env(safe-area-inset-*). Seen on 2026-12-26: home: 17 tracked docs/design pages have no safe-area-inset, such as docs/design/duo-folded-blockers.html. Their age against the rule is not checked. Not settled: whether the rule binds a child repo in this form.
- **Where.** lint/check_ios_mockup.py.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Have the strict ios group run the check on the child's tracked mockup pages. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 12
