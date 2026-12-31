# A Haiku probe that runs a workflow can spend on Sonnet

- **What.** A `claude -p` probe on model Haiku that runs a Workflow sends the workflow's agents to the model that `CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL` names in the user's settings, over the script's own model. One run of the probe for briefs spent about $0.06 on Sonnet, outside the Haiku grant (2026-12-30).
- **Where.** The "Haiku measurement probes" grant in `.claude/CLAUDE.md`; no hook or check reads a probe's command.
- **Decision.** none
- **Retire.** A check that stops a probe on Haiku that runs a workflow without the workflow model set to Haiku, shown by `hooks/test_probe_workflow_model.py`.

Seen: 2026-12-30 x1
