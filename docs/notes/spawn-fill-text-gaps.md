# Two small gaps in the spawn model fill

- Seen: 2026-12-19, review of PR 5102, checked at commit 3709b76c61. Decision `agent-model-cap`, The fill.
- The Opus or Fable refusal says the hook fills the model, also for a spawn with no `subagent_type`, where it fills nothing (`MODEL_SPAWN_TAIL`, `hooks/guard_agent_spawn.py`).
- `hooks/probe.py` runs with no pointer checkout, so no fill runs there. A round 2 reviewer with no model probes as refused by `roles-third-round-steps-up`; the live guard fills it.
