**Point.** Prove the mechanism first with one test pull request on the eight jobs that already have it. Then opt in all 74 rollup-needed jobs that end in the wake step. Cover "red first, front later" from `cancel-on-close`, which already starts when a queue branch is deleted. No timer, waiting step or new job.

Read at origin/main `8a98e627d1` and PR #5884 (queue speed) head `dd6c37192c` ("c.yml" below; open at my read). Nothing was run or built.

## Premises
- **Holds:** eight jobs opt in (main checks.yml:4324-4754). An entry behind others posts nothing (comment.sh:33).
- **Holds:** the required check is `all-jobs-passed`, app 15368, ALLGREEN, 6 builds (ruleset 29362865, REST).
- **Holds:** a check at the red misses a later front. PR 5879's run was red at 12:45Z. The merge ahead deleted a queue branch at 12:56:23Z, and `cancel-on-close` finished by 12:56:45Z. PR 5879 left the queue at 13:01:38Z.
- **Holds:** one step is in every job that matters. c.yml's rollup needs 76 jobs, and 74 end with the wake step. The other two, `nightly-skip` and `push-skip`, do no work in a queue run.
- **Fails:** "`test_branch_sweep.py` moves". It pins only branch-sweep.yml (lines 723-729).
- **Fails:** "the eight jobs can prove it by waiting". Four reds in a day, none at the front.
- **Unknown:** whether GitHub drops the entry while the real rollup is pending.

## Acts
**1. Prove it (no product change).** After #5884 lands, open a test pull request. Its only change is a first step in `checks-mutate-guard`: `if: github.event_name == 'merge_group'`, `run: exit 1`.
- Its own run stays green. Queue it when the queue is empty. It cannot merge, because the rollup needs that job.
- Read by REST: the posted row's app id, suite id and time; the `removed_from_merge_queue` time; whether other jobs still ran.
- Then close it and archive the branch.
- Pass: removed before the rollup ends. Fail: stop here and record it.

**2. Tests, red first** (`test-practices` P2, P3, P4, P7).
- `actions/ci-done-comment/test_comment.py`:
  - `per_job_problems` (371): replace `TRIAL_JOB_NAME` (353) and the count of 8 (423). A job must opt in exactly when it is in the rollup's `needs` and has the wake step. Read `needs` with `needs_of` (lint/all_jobs_passed_rules.py), so there is no copied list.
  - `test_detector_goes_red`: needed job without opt-in; non-needed job with opt-in; missing `checks: write`; step that runs on cancel.
  - New: the name reader works when only `python` exists, and a `\r\n` name posts without `\r`.
- `lint/test_cancel_on_close.py`:
  - Permission pin (412).
  - A merged branch's delete, with the new front red and running: one post.
  - No post for: front with no failure; front run completed; red entry not at front; failed job outside `needs`; failed read. A failed post never changes the cancel's exit code.
  - Rerun: a red attempt 1 with a clean attempt 2 posts nothing.

**3. One poster.** New `actions/ci-done-comment/early_red.py`, which fixes the conclusion to `failure` and reads `REQUIRED_CHECK`. `comment.sh` calls it through its existing `python3`/`python` loop. This is needed because comment.sh:36 calls `python3` only, and 23 needed jobs are Windows (`pointer-windows` has no setup-python).

**4. All jobs.** In `checks.yml`, 66 more jobs get `checks: write`, `merge_group` in the wake step's `if`, and `early-red: true`. Put that line after `job:`, because `WAKE_STEP` (lint/workflow_steps.py:105) needs `job:` first. Keep the seven `!cancelled()` guards.

**5. Front later.** In `.github/scripts/cancel_closed_pr_runs.py`, after the cancel part: among live queue branches, find the one whose base commit is on main. If its run is unfinished and a needed job failed, post through act 3's helper. Add `checks: write` to `cancel-on-close.yml`.

**6. Records.** Rewrite the trial bullet in `run-cancel` and its line in `ci-wait-reads-run-status` with act 1's proof. The owner's 01:28 CST Dec 24 words already cover "its first failed job", so no new grant is needed.

**Done when:** the suites above and `lint/test_windows_split.py` pass, and `qs/trial.py` shows natural front drops, one of them through act 5.

## "Red first, front later"

| Option | API calls | Added runner time |
|---|---|---|
| Every closing step asks | about 74-148 per run, green ones too; can near the token's hourly limit | seconds × 74 |
| Red job waits | one per poll | minutes; a timer, refused |
| Rollup job | 0 | 0, but it starts only after all jobs end |
| **Branch-delete job** | up to about 6 compares, 1 jobs read, 1 post per deletion; run list and branch reads already made | seconds in an existing job |

An entry becomes front on the same run only when the one ahead merges, and that deletes a branch. A drop ahead rebuilds it as a new run.

## False drops
- A failed needed job always fails the rollup (all-jobs-passed/check.sh), so the verdict does not change.
- GitHub reruns jobs only after the run ends, and a red front entry is dropped then today. So no rerun is lost.
- A cancelled or skipped job posts nothing. checks.yml has no matrix.
- A late green cannot follow in that attempt. A re-queue should build a new group commit (unchecked), so the red should not stick.

## What GitHub does
- **Docs:** a pull request leaves the queue when a required check fails for its group.
- **Not in the docs I read:** two rows of one name and app, one failed and one pending; which suite the posted row joins. Act 1 answers both.

## Permissions
- `checks: write` goes from 8 to 74 jobs, on pull request runs too, since `permissions` takes no expression.
- Fork pull requests get a read-only token.
- The real widening: a bad dependency in any of those jobs that steals the token could post a green required check. A same-repo writer can already do that by editing the workflow.
- Tests that move: `JobSteps` in test_comment.py and the job permission pin in test_cancel_on_close.py. I found no other.

## After a drop
- Entries behind it are rebuilt without it. `cancel-on-close` cancels their old runs.
- The dropped run finishes, by the owner's ruling, to list other failures.

## Risks
- The kept run competes with the rebuilt runs for runners, which can eat part of the gain. Measure it after act 4.
- Act 1 costs one full queue run and delays anything queued behind it.
- A lost runner never reaches its last step, so that red waits for the run's end, as today.

**Simplest version:** acts 1 to 4. They reach every red that happens at the front; the trial's rough read is 11 minutes each over about 18 runs a day. Act 5 adds the rest.
