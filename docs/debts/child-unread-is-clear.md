# Strict reads no child check that prints pass after a failed read

- **What.** The rule: A read that could not run is reported as unknown, never as clear or broken (as code does it). A breach that passes today: A child's health script catches a failed request and prints OK. Another: A child check script does `git diff $BASE || exit 0`; or code-check runs in a shallow clone and prints `comment check: unknown` on a green run. Another: A child check tool does `except OSError: return []` and then prints pass. Seen on 2026-12-26: ios-adblock .github/workflows/checks.yml:193: the base is empty on workflow_dispatch, its only trigger, so the comment check skips and stays green. Not settled: whether the rule binds a child repo in this form.
- **Where.** lint/check_unknown_reads_contract.py; rule verification-report-unknown-reads; decision ci-unknown-is-red; ci-hygiene step 3; hand:ci-pipe-exit; hand:ci-queue-narrowing.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** Add one hand row that asks, for each child health or status check, what it prints when its read fails. Also: Fail on unknown in code-check when CI is set, and add a hand row for the child's own check scripts. Also: Add a hand row that reads each of the child's check and gate scripts for a failed read that ends as pass. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: 21, 39, 55
