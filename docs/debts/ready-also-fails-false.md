# A ready check reads "also fails on" a base where it passes in a clean checkout

- **What.** Fixed. `merge N --ready` said that q_max's invariant check also fails on commit 4cd6df850, the merge base, where it passes in a clean checkout. Cause: the base copy held no `node_modules`. Without them the harness fails on that commit (`Cannot find module 'typescript'`). After `npm ci` it passes there, with `CLAUDE_SETTINGS_DIR` set to a claude-settings checkout (measured 2026-12-26, one run). The base read now runs each in-tree install step above the check, and ci-job's rerun cache never serves an install. Not the same as `base-read-diff-only-check`, which gives a false "passes on" phrase.
- **Left open.** Another ignored file in a lane's own checkout, such as build output or a local env file, can still make a base read differ from a `bin/cheap-lints` run there. Only a step whose every run line matches `INSTALL_CMD` runs on the base, so another install form (`npm install`, `npm ci && npm run gen`, a mixed step, a composite setup action) can still give a false `also fails on`.
- **Where.** `merge/merge_ready_pass.py`, `base_read_phrases`; `lint/workflow_steps.py`, `installs_before`; `bin/ci-job`, `run_step`.
- **Decision.** `lanes-run-no-full-ci-job`: the base read of a failing ready check.
- **Retire.** `merge/test_merge_lane_ready_checks.py::PreReadyBaseRun.test_a_check_that_needs_an_install_is_not_said_to_fail_on_the_base`.

Seen: 2026-12-26 x1
