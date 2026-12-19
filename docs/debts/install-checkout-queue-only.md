# A docs-only pull request runs the install suite only in the merge queue

- **What.** A ready pull request whose `code` flag is on runs the three install suite jobs (`checks-install-checkout`, -2 and -3) on its own run. Pull request 5049's ready run proved it live: all three jobs passed and logged their case verdicts (run 50423785413). One gap stays: a `.md`-only pull request sets no `code`, so it stays queue-only, though `case8` in `hooks/test_install_src.sh` reads tracked files under `agents`, `skills`, `output-styles` and `docs/design`. Incident that opened the debt: pull request 4956 dropped from the queue on group run 50053253062, where pinlive1, pinlive2 and cloud_stale3 failed.
- **Where.** `.github/scripts/ci-scope.sh`: the `install_pr` line tests the `code` flag on a ready pull request. Cases: `InstallPrFlag` in `lint/test_ci_scope.py`.
- **Decision.** `none`.
- **Retire.** Closed when a ready pull request that changes only `.md` files under a folder `case8` reads runs the three jobs on its own run, or when `case8` reads no `.md` file.

Seen: 2026-12-17 x1
