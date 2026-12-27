# Strict reads a child's agent models in agent files only

- **What.** The rule: No agent or skill file sets a model below Sonnet, and each agent file pins its role's model (agent-model-floor, agent-model-cap). A breach that passes today: A child .claude/skills/x/SKILL.md with 'model: haiku', or an agent file in a subfolder of .claude/agents. Another: `.claude/agents/helper.md` with `name: helper`, `model: opus` and a local-only tool list, or `claude -p --model opus` in a child script.
- **Where.** lint/check_agent_models.py; compliance_probes.strict_agents; strict_agents.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Pass the child's tracked .claude/skills/*/SKILL.md and nested agent files to the same check in strict_agents. Also: Have strict run check_agent_models over the whole child tree, skills and `--model` calls included, and fail an above-Sonnet pin on a name with no row. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 7, 57
