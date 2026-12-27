# Strict reads no child hook that lifts a shared rule

- **What.** The rule: A claude-settings rule wins over any child text, guards and hooks included, unless a granted known exemption names it. A breach that passes today: A child hook or script that lifts a shared rule, with no words in any .md.
- **Where.** decision compliance-defined; supersede probe.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Make supersede, or a strict hand row, read the child's tracked hooks and settings too. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 80
