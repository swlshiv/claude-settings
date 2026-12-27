# Only a reader sees a child file that raises the agent model

- **What.** The rule: Only the owner raises the agent model cap (rule roles-opus-override-guarded). A breach that passes today: A child workflow sets `CLAUDE_CODE_SUBAGENT_MODEL: opus` in its env.
- **Where.** hand:model-raise.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Grep the whole tracked tree in that row. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 70
