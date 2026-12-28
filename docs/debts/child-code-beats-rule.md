# Strict reads no child script that does what a guard refuses

- **What.** The rule: A claude-settings rule wins over any child text, guards and hooks included, unless a granted known exemption names it. The part that went: the group `lifts` of `lint/compliance_probes.py` reads the child's tracked settings files for a setting, an `env` name or an allow hook that lifts a guard. The part still open: a breach that passes today is a child script that does by itself what a guard refuses, and an allow answer that a file called by a hook's script gives, with no words in any .md.
- **Where.** decision compliance-defined; supersede probe; lifts probe.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** A group `scripts`, or a strict hand row, reads the child's tracked scripts for what a guard refuses. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 80
