# No strict row reads how a child installs on the phone from CI

- **What.** Skill `ios-apps` asks that a child's workflow calls `actions/phone-install` at `@stable` and adds no tool of its own. The copy read finds only a copy of the action's files, so a child tool written another way passes.
- **Where.** `skills/ios-apps/SKILL.md`; `actions/phone-install`.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** A strict item reads the child's workflows and scripts for an install of its own. A case in `lint/test_compliance_probes.py` shows the breach red.
