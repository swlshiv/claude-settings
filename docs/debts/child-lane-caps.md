# Strict misses spellings of a guessed lane cap in a child

- **What.** The rule: A brief or plan never caps lanes by a guessed number (rule parallelism-no-guessed-lane-cap). A breach that passes today: `Run at most 3 lanes` in the child's CLAUDE.md, or `cap lanes at 3` in a brief.
- **Where.** probe lanecap.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Read the rule files, agent files and skills too, and add the `lanes at N` and `max lanes N` spellings. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 62
