# A red daily has no revert route

- **What.** The 13 Windows shard jobs run on the daily schedule and on manual dispatch only. They are not in the `needs` of `all-jobs-passed`. The red-main read names a red daily to the next merge, but the rule that blames a red run never blames a schedule run. So no revert lifts a red daily: a green manual run of a fixed head clears it only until the next push.
- **Where.** `actions/ci-alarm/clear_rule.py` (`blames()`). The shard jobs `checks-windows-guard-2` to `-5` and `checks-windows-merge-2` to `-10` in `.github/workflows/checks.yml`.
- **Decision.** `windows-prs-run-marked-tests` (the shards run daily only; owner, 2026-11-24 22:27 CST). The gap is Risk B of `push-skip-on-proven-tree`.
- **Retire.** A red daily blames the merges since its green head, so a revert of the breaking merge lifts it. A case in `merge/test_merge_main_run.py::RedMainBrake.test_a_revert_of_the_breaking_merge_lifts_a_red_daily` holds a reverted red daily and expects it to read cleared.
- **Reported.** 2026-11-24 23:06 CST (lane `windows-prs-run-marked-tests`).
