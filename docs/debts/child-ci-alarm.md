# No strict row asks a child for a reader of a red main

- **What.** Skill `ci-hygiene` step 3 and its `platforms.md` ask that a red run of main has a reader, the `ci-alarm` action. A child with no such reader passes strict.
- **Where.** `actions/ci-alarm`; `skills/ci-hygiene/SKILL.md`.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Strict reads the child's workflows for a reader of the alarm. A case in `lint/test_compliance_probes.py` shows the breach red.
