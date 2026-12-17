# Red-run check keeps a reverted pending commit

- **What.** A plain `git revert` of a `Red-run: ci-pending` commit leaves the original pending: `lint/check_red_run.py --base` still fails it until a later `ci` line with N 1 or more names it. A PR cannot go green that way, and history cannot be rewritten (no force push).
- **Where.** `lint/check_red_run.py`, `ci_pending_gaps`, read on origin/main 1739c61671. Its revert skip reads only the revert commit's own message, so the reverted commit is still judged.
- **Decision.** `red-run-trailer-on-test-commits` (item 7 skips a revert commit only), and `lanes-run-no-full-ci-job` (a lane never runs a full CI job), which names the ci-pending route.
- **Retire.** Add a case to `lint/test_check_red_run.py`, class `CiPendingCase`: a `ci-pending` test commit, then a plain `git revert` of it that deletes its file and has no `ci` line. `--base` must exit 1 and name the original's short sha. The case must be red on origin/main. The nearest case, `test_pending_revert_is_not_judged`, puts the pending line on the revert commit, so it does not show this.
