# No strict row asks a child for the push skip

- **What.** Skill `ci-hygiene` step 20 and the iOS workflow template ask a child to skip a push whose tree a run already proved. A child with no `push-skip` caller passes strict.
- **Where.** `actions/push-skip`; `skills/ios-apps/templates/.github/workflows/ios.yml.tmpl`.
- **Decision.** `push-skip-on-proven-tree` (a push skips on a proven tree).
- **Retire.** Strict reads the child's workflows for the caller. A case in `lint/test_compliance_probes.py` shows the breach red.
