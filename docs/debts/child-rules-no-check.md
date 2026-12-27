# Only a reader grades if a child's rules have checks

- **What.** The rule: Each rule has a hook or check, or says why not. A breach that passes today: A child rule that cites a check nothing runs, if the reader misses it.
- **Where.** lint/rule_audit.py; rule outcomes-mechanize-rules.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Keep the hand row, since a code read would need a mechanism map in each child. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 28
