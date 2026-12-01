# A first-attempt red with no job still gets the --failed remedy

- **What.** A first-attempt red run with no job, such as `startup_failure` from a broken workflow file, is named with `gh run rerun <id> --failed`. The decision says a run with no jobs gets the plain `gh run rerun <id>`. The first-red line does not read the jobs. It is taken when `blames()` is false, which is always so on attempt 1, so the failed-only form is printed. Main has the same literal.
- **Where.** `merge/merge.py` lines 2115 and 5461, the first-red remedy (`RERUN_FAILED_ONLY`). `actions/ci-alarm/clear_rule.py` line 360, `blames`. Main's copies are `merge/merge.py` lines 2097 and 5443, which print the literal `--failed`.
- **Decision.** `no-merge-onto-red-main` (the remedy rule: the plain form for a run with no jobs).
- **Retire.** Closed when a case in `merge/test_merge.py` pins the plain form for a first-attempt red run with no job, and the first-red line names it.
