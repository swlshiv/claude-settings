# The probe runner cannot force a model

- **What.** The 2026-12-12 probe of whether agent types load the global CLAUDE.md cannot force a model, and it ran with hooks off. Each run's model comes from its transcript: Haiku, except the claude-type run, which ran on claude-sonnet-5-5. Its prompt asked for Haiku, and its Agent call carried no model field. That run fell outside the owner's Haiku probe grant (2026-12-04 23:12 CST); the owner was told on 2026-12-12. The scratch CLAUDE.md marker loaded in no run, and the marker check failed. Hooks-on behaviour is unmeasured.
- **Where.** The Act 0 probe in `docs/decisions/restated-text-follows-home.md`, Agents section.
- **Decision.** `restated-text-follows-home` (the one-home decision, which runs this probe as Act 0).
- **Retire.** A case that reads each run's model and loaded CLAUDE.md paths from its transcript and meta file, and passes only when each agent type echoes the scratch CLAUDE.md marker: `hooks/test_agent_probe.py`, not yet written.
