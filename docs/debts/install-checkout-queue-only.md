# No live run yet proves the install suite runs on a ready pull request

- **What.** A ready pull request whose `code` flag is on now runs the three install suite jobs (`checks-install-checkout`, -2 and -3) on its own run, with no path list: the suite tars every tracked file, so no list of its inputs is complete. One gap stays: no ready pull request on a queued base has run the jobs through the gate yet. The cases read the real `checks.yml` and a real `ci-scope.sh` run, and no live run backs them. A second gap: a `.md`-only pull request sets no `code`, so it stays queue-only, though `case8` in `hooks/test_install_src.sh` reads tracked files under `agents`, `skills`, `output-styles` and `docs/design`. Incident that opened the debt: pull request 4956 dropped from the queue on group run 50053253062, where pinlive1, pinlive2 and cloud_stale3 failed.
- **Where.** `.github/scripts/ci-scope.sh`: the `install_pr` line. `.github/workflows/checks.yml`: the `if:` of the three jobs reads `install_pr` beside `pr_full`. Cases: `InstallPrFlag` in `lint/test_ci_scope.py`, `InstallCheckoutJobs` in `lint/test_all_jobs_passed.py`.
- **Decision.** `none`.
- **Retire.** Closed when the first ready code pull request on a queued base logs the three jobs' case verdicts on its own run. The closing pull request cites that run in a `Retire-run:` line.

Seen: 2026-12-17 x1
