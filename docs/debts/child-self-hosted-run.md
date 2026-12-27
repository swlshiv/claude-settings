# Strict asks no public child about a self-hosted runner

- **What.** The rule: A public repo avoids a self-hosted runner; where a record allows one, fork pull requests need approval. A breach that passes today: A public child with `runs-on: [self-hosted, macOS]` on pull_request.
- **Where.** skills/ci-hygiene/SKILL.md section 'Public repos' (line 399); decision mac-runner-try.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Add to 'Audit a repo', n/a allowed: 'In a public repo, does no job run on a self-hosted runner? Read each runs-on, its matrix and variables. One that does passes only where an owner's record allows it and actions/permissions/fork-pr-contributor-approval reads all_external_contributors.' Code cannot read the setting, or a label held in a variable. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: C3
