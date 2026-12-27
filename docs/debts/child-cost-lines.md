# Strict reads no cost line of what a child builds

- **What.** The rule: A record's Cost sentence pins each file and count with a test or says unmeasured (outcomes-mechanize-rules, cost-line-pinned). A breach that passes today: A child decision that says 'Cost: one file written per run.' with no test. Another: A child adds a hook that appends to a log on every tool call, with no reader and no cost record. Another: A child record claims a cost that no test pins. Seen on 2026-12-26: Candidate only, check not run: mailaudit docs/decisions/milestone-runs-full-suite.md:39 states counts with no 'unmeasured' mark.
- **Where.** lint/check_cost_pins.py; hand:local-rule-checks; decision recovery-independent-of-state; rule outcomes-mechanize-rules.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Add a strict row that runs check_cost_pins.py --root <child>. Also: Add a hand row that lists each timer, logger and always-run hook of the child with its reader and pinned cost. Also: Run check_cost_pins --root <child> in strict, and leave recovery to a hand row. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 9, 58, 94
