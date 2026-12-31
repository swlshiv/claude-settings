# No strict row asks a child for the README link check

- **What.** Skill `fresh-prose` says to adopt `actions/readme-links`. A child with a README that holds links and no caller passes strict.
- **Where.** `actions/readme-links`; `skills/fresh-prose/SKILL.md`.
- **Decision.** `opt-in-ci-templates-composite` (opt-in templates are composite actions).
- **Retire.** Strict reads the child's workflows for the caller. A case in `lint/test_compliance_probes.py` shows the breach red.
