# Plan: the one-day merge queue trial

Status: the owner approved the one-day trial in ruling 20a (owner, 2026-11-28 23:31 CST). The trial rulings of Dec 11 to 12 are recorded in decision `merge-needs-current-base`. This plan is the trial day's runbook. It is process only. It grants nothing past the trial.

Refuter: refuter opus, 2026-12-12, REVISE (read before the builds; the plan takes its cloud-path change and claims no lock-hold win; its full report is in the lane's session, not in this repo).

## What was built

Five merges are on main:

- PR 4693, the clear-rule change (merge commit `388195a0f8`): `actions/ci-alarm/clear_rule.py` reads `||`.
- PR 4692, the queue run trigger (merge commit `36b82dd164`): `.github/workflows/checks.yml` runs on `merge_group`.
- PR 4694, the queue wake (merge commit `47355ea9e5`): `hooks/ci_wake.py` watches a queued PR's group run.
- PR 4695, the enqueue (merge commit `2bf243a465`): `merge/merge.py` enqueues under a `merge_queue` rule. It does not make the direct merge call (PUT).
- PR 4696, the fast-PR form (merge commit `941a2472f8`): the scope flag `pr_full` and the marker job `queue-deferred`.

## The ruleset

Created at 06:56 CST Dec 12, 2026 (created_at 06:56:24 CST), on `swlshiv/claude-settings`:

- Ruleset id `29362865`, name `main-merge-queue-trial`.
- Merge queue at creation: method MERGE, build 5, merge 1 to 5, min entries 1, wait 0 minutes, grouping ALLGREEN, check timeout 90 minutes.
- Merge queue live at 17:29 CST Dec 13, 2026 (read back): build 5, merge at most 100, check timeout 360 minutes (GitHub's maximum; see decision `merge-needs-current-base`).
- Required check `all-jobs-passed`, with app id (integration_id) 15368.
- No bypass actors.
- Classic branch protection on main stays as it is.

## Undo, in order

1. Disarm each armed PR. List them with `gh pr list --state open --json number,autoMergeRequest`, then run `gh pr merge N --disable-auto` on each armed one. An armed PR merges at once when the ruleset goes. A cloud session may have armed one too (see the next section).
2. Delete the ruleset: `gh api repos/swlshiv/claude-settings/rulesets/29362865 --method DELETE`.
3. Re-run the checks of each ready PR whose last run was fast-only. Its run shows a `queue-deferred` job.
4. Run `merge N --confirm` again. With no queue rule, the merge tool falls back to its direct merge call (PUT).

## Trial end and cloud path

- The trial runs until the owner says it is over. He judges speed. The lane that wrote the ruleset runs the undo on his word, and writes the measured numbers into the ruling in place.
- Cloud path: a cloud session arms auto-merge through `mcp__github__enable_pr_auto_merge` itself. The 22:32 grant's bar on auto-merge arming binds only the lane that wrote the ruleset. So undo step 1 may find armed PRs.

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

## What to measure on the trial day

Ready-to-enqueue wait, queue wait, group run time, time to main and time to `stable`, rebuilt runs per merge, ejects and their causes, job-minutes per merge, and lock hold time.

Count the lint-lifted merges as their own baseline class. Today, a lane-lint PASS merge skips the full wait.

Numbers: unmeasured until the day ends.
