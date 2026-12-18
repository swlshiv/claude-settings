# The install suite skips on a ready PR that changes only the hooks/ tree

- **What.** A ready pull request whose diff touches one of the install suite's named inputs now runs the three install suite jobs (`checks-install-checkout`, -2 and -3) on its own run. Two gaps stay. (1) The suite copies the `hooks/` tree into its fixtures, and the named list does not cover that tree. A ready pull request that changes a `hooks/` file outside the list skips the jobs until the merge queue's run. Incident that opened the debt: pull request 4956 dropped from the queue on group run 50053253062, where pinlive1, pinlive2 and cloud_stale3 failed. (2) No live run proves the gate yet: the cases read the real `checks.yml` and a real `ci-scope.sh` run, and no ready pull request on a queued base has run the jobs through it.
- **Where.** `.github/scripts/ci-scope.sh`: the `install_pr` line (the named inputs). `.github/workflows/checks.yml`: the `if:` of the three jobs reads `install_pr` beside `pr_full`. Cases: `InstallPrFlag` in `lint/test_ci_scope.py`, `InstallCheckoutJobs` in `lint/test_all_jobs_passed.py`.
- **Decision.** `none`.
- **Retire.** Closed when the first ready pull request that touches `install.sh` logs the three jobs' case verdicts on its own run (cite that run), and the `hooks/` tree gap has a ruling: cover the tree, or accept the queue's run for it.

Seen: 2026-12-17 x1
