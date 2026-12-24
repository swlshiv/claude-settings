# The Windows stamp suite fails when its job helper answers slowly

**What.** On Windows CI, the watchdog of the stamp suite starts a PowerShell helper that puts the suite in a job object. When the helper gives no answer in 25 s, the suite fails before its first test. The text is "the job helper gave no answer in 25 s". Each such red drops an unrelated pull request from the merge queue or rebuilds the entries behind it. Two cases on Dec 24, 2026: job 159236816043, in the queue run of PR 5601, and job 159359349765, in run 51561792330 of PR 5659. Whether the helper hung or the runner was slow is unread.

**Where.** `ASSIGN_WAIT_MS` in actions/stamp/suite_watchdog.mjs. It is a total time, not a hang stop. Roadmap step windows-stamp-watchdog-flake holds the fix, on branch lane/windows-stamp-watchdog.

**Decision.** `time-limits-end-hangs-only` (a limit ends a hang, never a slow run).

**Retire.** `actions/stamp/test_stamp.mjs` passes with a case, red first, where a helper that answers late does not fail a CI run.

Seen: 2026-12-24 x2
