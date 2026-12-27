# Strict reads no kill by name in a child's scripts

- **What.** The rule: No script stops servers or processes by name across the machine (shared-trees-no-machine-wide-kill). A breach that passes today: A child scripts/dev.sh that runs `pkill -f vite`, then is started as `./scripts/dev.sh`.
- **Where.** guard machine-wide-kill; skipped as a session-command guard.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Call `kill_hit`, `kill_fed_by_name` and `lsof_pids_reach_kill` of hooks/guard_kill.py over shell scripts, Makefile recipes, package.json scripts and workflow lines, split with `split_segments` and `segment_tokens` of hooks/guard_core.py. Low priority: no repo breaks it today. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: C11
