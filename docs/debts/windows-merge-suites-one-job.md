# The Windows merge suites run one after another on one job

- **What.** In a narrowed merge queue run, the Windows merge suites that are not sharded run on one job, `Windows: merge tool git half (1 of 10)`, one after another. Pull request 5515's queue run took 40.5 min (run 51384060230), and pull request 5519's took over 44 min (run 51387240067). Each pull request behind it in the queue waits that long.
- **Where.** `.github/workflows/checks.yml`, job `Windows: merge tool git half (1 of 10)`. Only its step that runs `merge/test_merge.py` takes a shard setting (`MERGE_SHARD: 1/10`). The steps after it run `merge/test_merge_audit_prs.py` through `merge/test_merge_review_log.py` with no shard setting.
- **Decision.** `ci-job-caps` (each CI job's cap leaves its slowest run under 80%).
- **Retire.** No test file yet.

Seen: 2026-12-23 x1
