# The touched-tests action is one more runner beside three loops and run_touched_tests

- **What.** `actions/touched-tests` runs a pull request's edited test files. Claude-settings already runs that pick in three bash loops in `lane-touched-tests.yml` and in the merge tool's `run_touched_tests`. With the action, five copies pick and run the same files. A change to the pick or the run has to land in each copy. Nothing checks that the copies agree, so a child and claude-settings can run different tests for one pull request.
- **Where.** `.github/workflows/lane-touched-tests.yml` (the three loops), `merge/merge_lane_lint.py` (`run_touched_tests`), `actions/touched-tests/touched_tests.py`.
- **Decision.** `child-ci-split` (part C is the action; part D calls it from `lane-touched-tests.yml`).
- **Retire.** Closed when `lane-touched-tests.yml` and `run_touched_tests` call `actions/touched-tests`, and `python3 lint/check_touched_runners.py` exits 0 with one runner left. The check is not built, so the command fails today.
