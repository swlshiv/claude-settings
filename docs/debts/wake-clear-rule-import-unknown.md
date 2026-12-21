# The CI watcher reads a false unknown when clear_rule cannot be imported

- **What.** At 06:37 CST on 2026-12-20 the CI watcher woke with `main run eb93e56cd: unknown. No module named 'clear_rule'`, though GitHub's checks for that commit were all success or skipped. `load_clear_rule` imports `clear_rule` from the `actions/ci-alarm/` folder beside the merge tool it loaded. The watcher loaded a copy of the merge tool whose folder had no `clear_rule.py`. Which copy it loaded is unmeasured. Harm: a green main reads as unknown, and a session wakes on that read.
- **Where.** `merge/merge_main_run.py`, `load_clear_rule` and `main_run_judged`. `hooks/guard_merge.py`, `merge_module` (it picks the copy). `hooks/ci_wake.py`, the wake text.
- **Decision.** `ci-wait-reads-run-status` (CI waits read the run status). It is the closest decision. It does not name the copy rule.
- **Retire.** A new case in `merge/test_merge.py` that loads a copy of the merge tool with no `actions/ci-alarm/clear_rule.py`. It passes only when that copy reads the verdict from a clone that holds the file. On the current code that copy gives unknown, so the case fails.
