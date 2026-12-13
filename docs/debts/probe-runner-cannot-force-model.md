# The probe runner cannot force a model

- **What.** The 2026-12-12 15:04 CST probe of whether agent types load root CLAUDE.md cannot force a model, and it ran with hooks off. So the model that ran is not pinned, and agent behaviour with hooks on is unmeasured.
- **Where.** The Act 0 probe in `docs/decisions/restated-text-follows-home.md`, Agents section.
- **Decision.** `restated-text-follows-home` (the one-home decision, which runs this probe as Act 0).
- **Retire.** A case that runs the probe with a forced model and hooks on, and checks that each agent type echoes the scratch CLAUDE.md marker: `hooks/test_agent_probe.py`, not yet written.
