# Strict does not read a child's all-jobs-passed wiring

- **What.** The rule: The all-jobs-passed job needs every job that runs on a pull request. A breach that passes today: A child test job left out of needs, with a hand reading that says pass and no workflow: input. Another: A hand-written rollup `run: echo ok`, or the shared action with no `workflow:` input, so nothing checks its wiring by code. Seen on 2026-12-26: mailaudit-duo/.github/workflows/checks.yml:493 milestone-proof runs on a ready PR (if: !draft) and is not in needs (:536). Its comment says this is on purpose for now. mailaudit .github/workflows/checks.yml:567.
- **Where.** lint/check_all_jobs_passed.py; hand rows ci-rollup-job, ci-rollup-needs; lint/all_jobs_passed_rules.py child_problems; hand:ci-rollup-job, ci-rollup-needs.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Have the strict ci probe run all_jobs_passed_rules' child rules on each child workflow that holds the rollup. Also: In probe_ci (lint/compliance_probes.py), for each workflow that holds the rollup, call all_jobs_passed_rules.child_problems on the raw text and print each problem as a gap item `rollup`. Do not require the `workflow` input: no rule asks for it, and strict would then run the same check itself. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 8, C5
