# Strict reads no plan without its refuter line in a child repo

- **What.** The rule: A record in the plans folder carries a Refuter line. A breach that passes today: A child's docs/plans/x.md has no Refuter line. Seen on 2026-12-26: Plans with no line, exempt if old: home docs/plans/plan-automations.md; mailaudit docs/plans/cloud-sessions.md. Not settled: whether the rule binds a child repo in this form.
- **Where.** lint/check_plan_refuter.py; decision plan-needs-refuter.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Run it over the child's plans home in strict, or state in the record that it binds claude-settings only. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 24
