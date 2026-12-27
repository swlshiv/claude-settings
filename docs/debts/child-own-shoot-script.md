# Strict misses a child's own screenshot script

- **What.** The rule: The shared shoot command takes a repo's screenshots, with no own script. A breach that passes today: .claude/shoot.json plus scripts/screenshot.mjs that still runs.
- **Where.** design probe `screenshot command`; decision shoot-is-one-shared-command.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Grade partial when an own screenshot command exists beside the config. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 86
