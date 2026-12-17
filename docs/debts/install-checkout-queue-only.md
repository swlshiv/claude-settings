# The install suite runs only in the merge group

- **What.** When the base has a merge queue, the install suite job `checks-install-checkout` runs only in the merge group, not on a pull request's own run. A pull request that changes install.sh can pass its own run, then drop from the queue. Incident: pull request 4956 dropped from the queue on group run 50053253062. In that run, pinlive1, pinlive2 and cloud_stale3 failed.
- **Where.** `.github/workflows/checks.yml`: the `if:` of `checks-install-checkout` needs `pr_full` not false. `.github/scripts/ci-scope.sh` sets `pr_full` false on any pull request whose base has a merge queue.
- **Decision.** `none`.
- **Retire.** Closed when a pull request that changes install.sh runs the install suite on its own run, so a failure shows before the queue. The test file is `lint/test_ci_scope.py`. The case for the queue-base rule is not written yet.

Seen: 2026-12-17 x1
