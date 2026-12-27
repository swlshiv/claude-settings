# A pull-request-only step reads green in a merge queue run

- **What.** A step with `if: github.event_name == 'pull_request'` is skipped in a merge queue run. Its job still reads green there, and the step never runs. `actions/claude-md-cites/action.yml` has such a step (step 2, `compliance_probes.py aligned`).
- **Where.** `actions/claude-md-cites/action.yml`, step 2. `child_problems` in `lint/all_jobs_passed_rules.py` checks a child's job `if:` and `needs:`, and its action step, but not the `if:` of each step.
- **Decision.** `none`
- **Retire.** No test file yet.

Seen: 2026-12-23 x1
