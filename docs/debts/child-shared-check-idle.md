# Strict counts a shared check that no pull request starts as wired

- **What.** The rule: Each shared check runs on the child's pull requests and merge queue. A breach that passes today: A workflow with only `on: workflow_dispatch` calls code-check and zizmor; shared-checks passes. Seen on 2026-12-26: ios-adblock and degen checks.yml start only by workflow_dispatch, and their code-check calls still count. strict would still fail them on the pull-request item.
- **Where.** ci probe item shared-checks (ci_used_actions).
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Require each shared check in a job that the rollup needs and that runs on pull_request. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 33
