# `checks` CI job: where the time goes (lane worker read, 09:38 CST Nov 29)

Read only. Explore sonnet for the measure, haiku for prior work. Run ids are in the lane's jobs.tsv (lane worker scratchpad).

- Sample: 100 checks runs, 12:32 to 15:33 UTC Nov 29. The `checks` job ran in 19 (15 PR, 4 main).
- Job time: median 38.2 min, range 20.4 (run 46264556557) to 46.4 (run 46264427148), n=19. Code PRs median 43.9 min. Docs-only PRs median 26.0 min (6 runs; scope skips about 100 of 159 steps).
- Queue wait: PR runs median 64 s (50-79 s). Main runs median 473 s (238-811 s, n=4), likely the one-group-per-ref concurrency (checks.yml:29-31), inferred.
- Cause: one runner runs about 114 test files one after another (summed "Ran" time median 2231 s; runs 46271353605, 46269625987, 46275109590).
- Top five steps (median s, share of the 2288 s step sum, n=19): lint/test_ci_job.py 287 (12.5%); lint/test_report_guard.py 264 (11.5%); compliance probes 158 (6.9%); cannot-claim 130 (5.7%); verdict runner 117 (5.1%). Together 42%.
- PR 4067 (42.9 min) and PR 4075 (44.0 min) are the code-PR norm, not a spike. The same files ran slower later in the morning: report_guard 163 s at 12:50, 272 s at 14:11, same 688 tests. Cause unmeasured.
- Prior work: PR 3973 (four Linux merge shards) failed round 1 (lane lint ran only shard 1 of 4), untouched since Nov 26. PR 3986 has round 1 PASS but 0 check runs; its own change may stop the draft run the ready mark waits for (inferred). PR 3982's round 2 PASS is on an older head. Merged cuts with no measured saving: PR 3408, PR 3584, PR 3376, PR 4037.
- Stale: the 75-min cap comment (checks.yml:208) cites a 19.8 min median from Nov 5-6.

## Three cuts

1. Split `checks` into three parallel jobs of about equal summed step time (about 760 s each). Code-PR wall time about 44 to about 15-16 min; saves about 28 min per code PR. Risk: about 1 min setup per extra job (unmeasured); more jobs in flight; all-jobs-passed must need all three; bin/ci-job must still read every step (ci-hygiene :73-74).
2. Move test_ci_job.py and test_report_guard.py into their own parallel job. Saves about 9 min (551 s) per code PR. Low risk.
3. Scope those two suites to the files they read. Saves up to 9 min on code PRs that touch neither. Risk: a miss when a shared helper changes. Not measured how many PRs touch them.

Lane's lean: cut 1 if one lane can own checks.yml; else cut 2.
