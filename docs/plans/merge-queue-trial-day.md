# Runbook: the merge queue

Status: the queue stands (owner, 2026-12-13 18:49 CST). The one-day trial, approved in ruling 20a (owner, 2026-11-28 23:31 CST), is over. This file is the queue's runbook. It is process only. The rulings are in decision `merge-needs-current-base`.

Refuter: refuter opus, 2026-12-12, REVISE (read before the builds; the plan takes its cloud-path change and claims no lock-hold win; its full report is in the lane's session, not in this repo).

## What was built

Five merges are on main:

- PR 4693, the clear-rule change (merge commit `388195a0f8`): `actions/ci-alarm/clear_rule.py` reads `||`.
- PR 4692, the queue run trigger (merge commit `36b82dd164`): `.github/workflows/checks.yml` runs on `merge_group`.
- PR 4694, the queue wake (merge commit `47355ea9e5`): `hooks/ci_wake.py` watches a queued PR's group run.
- PR 4695, the enqueue (merge commit `2bf243a465`): `merge/merge_host.py` enqueues under a `merge_queue` rule. It does not make the direct merge call (PUT).
- PR 4696, the fast-PR form (merge commit `941a2472f8`): the scope flag `pr_full` and the marker job `queue-deferred`.

## The ruleset

- Ruleset id `29362865`, name `main-merge-queue-trial`. The name still says trial.
- Created 06:56 CST Dec 12, 2026, with method MERGE and grouping ALLGREEN.
- Current values are the ruleset's own. The rulings that set them are in decision `merge-needs-current-base`. The check timeout of 360 minutes is GitHub's maximum.
- Required check `all-jobs-passed`, app id (integration_id) 15368.
- No bypass actors.
- Classic branch protection on main stays as it is (as at creation).

## Undo, in order (only if the owner reverses the queue)

1. Disarm each armed PR. List them with `gh pr list --state open --json number,autoMergeRequest`, then run `gh pr merge N --disable-auto` on each armed one. An armed PR merges at once when the ruleset goes. A cloud session may have armed one too (see the next section).
2. Delete the ruleset: `gh api repos/swlshiv/claude-settings/rulesets/29362865 --method DELETE`.
3. Re-run the checks of each ready PR whose last run was fast-only. Its run shows a `queue-deferred` job.
4. Run `merge N --confirm` again. With no queue rule, the merge tool falls back to its direct merge call (PUT).

## Cloud path

- owner, 2026-12-12 13:53 CST: never arm auto-merge by hand, including through `mcp__github__enable_pr_auto_merge`. Before that ruling, the 22:32 CST Dec 11 grant's bar on auto-merge arming bound only the lane that wrote the ruleset, so undo step 1 may find armed PRs.
- owner, 2026-12-21 17:15 CST: cloud sessions may merge (commit b5b88f55c19).
- In the code: `merge N --confirm` in a cloud session arms the pull request itself, by REST, after every merge check (`Host.cloud_enqueue`). A green pull request joins the queue at once. No session arms by hand.

## Open notes, not fixed

Each open note is its own file in `docs/notes/`. The text stays there, not here.

- `queue-merged-rewake-on-confirm`
- `queue-wake-run-list-no-branch`
- `queue-wake-window-ends-silent`
- `base-rules-read-per-confirm`
- `claim-push-enqueues-no-run`
- `waited-unlocked-head-untested`
- `fast-pr-lint-runs-ci-done-skips`
- `merge-group-pr-only-steps`
- `express-path-ignores-pr-full`

## Measures

No trial numbers are recorded in this plan or in decision `merge-needs-current-base`. Unmeasured: ready-to-enqueue wait, queue wait, group run time, time to main and time to `stable`, rebuilt runs per merge, ejects and their causes, job-minutes per merge, and lock hold time.

A lane-lint PASS does not lift the queue's run, so a lane-lint PASS does not skip the queue's wait. The lint-lifted baseline class applies only to the direct merge path.
