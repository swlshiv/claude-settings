# Strict misses spellings of a time cap in a child's CI

- **What.** The rule: No CI step caps its time. A breach that passes today: `run: timeout 600 npm test`. Another: `run: timeout 300 npm test`, or playwright.config.ts with `globalTimeout`.
- **Where.** ci probe item hang-stop; decision hang-stop; ci probe `hang-stop`.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Flag a `timeout` or `gtimeout` command in a run script. Also: Also flag `timeout` commands and runner-wide time caps in configs and scripts CI calls. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 44, 88
