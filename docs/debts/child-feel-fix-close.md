# Strict reads no feel-fix debt that a child closed early

- **What.** The rule: A feel-fix debt is closed only after a recorded device trial. A breach that passes today: A child iPhone app's merged pull request deletes a debt with a `**Feel.**` line and no `**Device check.**` line.
- **Where.** lint/check_record_slugs.py unchecked_feel_debts; decision feel-fix-waits-device-check.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Have strict run unchecked_feel_debts over the child's main history from the rule's date. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 18
