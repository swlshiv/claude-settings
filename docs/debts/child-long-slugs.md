# Nothing stops a new long slug in a child

- **What.** The rule: A record slug is 32 characters or fewer, and no branch allocates a number (rule git-slug-then-claim-number). A breach that passes today: A child lane merges a 40-character slug past the warning. The shared action `actions/claude-md-cites` runs `slugs` with `--report-only`, so it stops nothing. A strict run names the slug only after the merge.
- **Where.** actions/claude-md-cites; probe slugs.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Fail a long slug that a child's pull request adds. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 60, 90
