# Strict reads no test retry in a child repo

- **What.** The rule: An unfixable flaky test is deleted, never given a retry (test-practices P6, every test and CI run). A breach that passes today: playwright.config.ts with `retries: 2`, or `xcodebuild test -retry-tests-on-failure`. Seen on 2026-12-26: mailaudit .github/workflows/duo-ui.yml:42.
- **Where.** decision test-practices P6.
- **Decision.** `strict-run` (what a strict run checks).
- **Retire.** No function reads this today. Add a 'retry' category to lint/find_time_pinned.py, read by the coming fixed-wait group: a non-zero `retries:` in a test runner config, retryTimes, -retry-tests-on-failure, -test-iterations, --reruns, in configs, workflows, Makefiles and scripts, comments skipped. Settle the ios-apps line first. A case in `lint/test_compliance_probes.py` shows the breach red.

Holes: C4
