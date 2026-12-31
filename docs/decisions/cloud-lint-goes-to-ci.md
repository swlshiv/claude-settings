# A cloud session reads CI, not a lane lint

Question: what does a cloud session do for the lint of its head?

## The ruling

Owner, 01:04 CST Dec 23, 2026 (ruling `own-cloud-lint-goes-to-ci`), typed in the cloud parity lane's chat "1000% agreed" to "So the fix is for cloud sessions to always send the lint to CI."

A cloud session never runs or waits on `merge <pr> --lane-lint` where CI can prove the head. It reads its pull request's CI run.

- CI can prove the head when `merge.requiredChecks` is `"first-proof"` or a list that holds `all-jobs-passed`. It can also prove the head when the value is the default `"protection"` and a workflow of the checkout defines that job (`hooks/ci_wake.py` `job_defined`).
- A computer whose CPU is over the brake's limit, or whose memory holds, stops there too (owner, 00:41 CST Dec 31 2026, ruling `own-busy-load-sends-work-to-github`; decision `machine-load-brake`). The owner's `override load-brake` runs the lint here.
- There `merge --lane-lint` stops after its first disk read: no CPU wait, worktree, lint or comment, and a non-zero exit. This covers a ref target, a mutation test diff, `--touched-tests` and `--lint-unknown-ok` (`merge/merge_lane_lint.py` `refuse_cloud_lint`).
- Under `"none"`, or with no such job, the cloud session lints, since the lint is the only proof there.
- A config or workflow read that fails is unknown: no lint runs and no pass is claimed.
- A `hooks/mutate_*` diff goes to CI in the cloud: the full guard mutation test is the `checks-mutate-guard*` jobs of `.github/workflows/checks.yml`, which run under the scope flag `guard`. On a base with a merge queue only the queue run holds them; with no queue the ready run does (`pr_full` in `.github/scripts/ci-scope.sh`).
- Known limit: `ready_batch_numbers` (`merge/merge.py`) takes a reviewed draft only with a lint PASS, so a cloud lane's draft joins no batch hint.

Session pick after a refuter, not the owner's words: on a base with a merge queue a computer owes no routine full lane lint, since the PASS lifts no pending run there. The lint stays an optional tool. A `hooks/mutate_*` diff keeps it on a computer under the brake's limit (page item 463 a, recorded in decision `lanes-run-no-full-ci-job`).

Check: `merge/test_merge_lane_mutate.py` class `CloudLaneLint`
Kind: process
Home: rule:roles-each-layer-proves-once
