# A session's cancel of a moving CI run is refused

## The ruling

Question: who may cancel a CI run? Two answers.

- A session: not in three cases. The cancel guard (rule `run-cancel`) judges a session's own commands. It refuses a cancel of a run on the default branch, a run whose jobs are all completed, or a run with a job in progress whose latest finished CI step ended within `HANG_SECONDS_DEFAULT` seconds of the cancel. Every other cancel the guard sees passes.
- The merge tool: it cancels a merge queue run whose group branch is gone and whose head is not on its base, save a front entry's run with a failed job (section "The replaced queue run", below). The guard does not judge that cancel, and no guard code changed for it.

Pick, for a session's cancel: the Mac lane's and the Sim Manager's pick after a refuter consult, not an owner ruling; the owner was told at 02:57 CST Dec 4, 2026 and may overrule.

- The guard refuses a session's cancel when one of these holds (hooks/guard_run_cancel.py verdict_of):
  - Every job of the run is completed. Nothing is left to cancel.
  - The run is on the default branch. `skills/ci-hygiene/SKILL.md`, step 4, says never cancel a run on the default branch.
  - A job is in progress, and its latest finished CI step ended within `HANG_SECONDS_DEFAULT` seconds of the cancel. The guard reads that constant by name from `hooks/_nowindow.py` (hooks/_nowindow.py HANG_SECONDS_DEFAULT), the one home of the hang stop (decision `hang-stop`). It copies no value. A job that finished a CI step inside that window has not yet met the repo's own hang definition.
- Scope: three Bash or PowerShell forms, `gh run cancel <id>`, a `gh api` POST to `.../actions/runs/<id>/cancel`, and the `force-cancel` form. Also the MCP call `mcp__github__actions_run_trigger` with method `cancel_workflow_run`. A label add and a push are not cancels, so the rule does not refuse them.
- The guard makes one REST read of the run's jobs (`actions/runs/<id>/jobs`) per cancel, one REST call per 100 jobs. The response carries each job's branch, CI steps and finish time, so the read decides.
- A failed read passes. This follows the push guard (rule `ready-pr-push`, ruling `handed-in-push-fourth-way`, 21:17 CST Nov 18). It is part of the same pick, not an owner ruling. The pass prints one stderr line, and that line never reaches Claude (`hooks/guard_core.py` says Claude does not see the stderr of a hook that exits 0). The read has no total time: it stops only on a hang (decision `hang-stop`), and the first hung read ends the reads of the call.
- A typed override from the owner (glossary term `override`, decision `owner-override`) lifts the refusal. The guard refuses or passes (hooks/guard_run_cancel.py judge). It never asks (decision `guards-never-ask`, the record that guards do not ask).

## The replaced queue run

Owner's ask (18:15 CST Dec 13 2026), the record for this behaviour: "Give me the prompt specific to this improvement to the merge tool I'll get it landed".

Owner's ruling (18:33 CST Dec 13 2026), on cancelling replaced runs that are still moving: "it should cancel those too if it can correctly detect them with the csript shouldn't it?".

- When GitHub replaces a merge queue group, the group's `checks` run keeps moving and nothing reads its result.
- The merge tool cancels each `checks` run of event `merge_group`, not yet completed, whose queue branch (`gh-readonly-queue/<base>/...`) no longer exists and whose head is not on that base (merge/queue_runs.py `cancel_replaced`). It cancels no run of another event or workflow, no run on the default branch, no run whose branch exists, no run whose head is on its base, and not the kept run below. A moving run is cancelled, with no hang stop read.
- The kept run (owner, 01:28 CST Dec 24, 2026, to the option "The red PR leaves the queue at its first failed job, so the PRs behind it move on right away. Its own run finishes in the background, only to list everything else that is broken.": "oh wait this is perfect i didnt even know this is possible yes do this"). Neither cancel route, this tool or `.github/scripts/cancel_closed_pr_runs.py`, cancels a run whose queue branch is gone when its group's base commit (in the branch name) is on the base branch, so it was the front entry, and a job of it failed, or a step of a job still running did (merge/queue_runs.py `job_failed`). It finishes, to list every other failure. However it left the queue counts, a drop for its red, a hand dequeue, a new push or a rebuild: keeping it costs runner time only. A run built on a red entry, and a replaced run with no failure, are cancelled.
- The early red check (the owner's words above: "at its first failed job"). It is opt-in: the input `early-red` of `actions/ci-done-comment` is off by default, so it is off in every other repo. Each job of `checks.yml` that `all-jobs-passed` needs and that ends in the wake step passes `early-red: true` and holds `checks: write`, and no other job does (`actions/ci-done-comment/test_comment.py`, class `JobSteps`). In a `merge_group` run, a failing one of them posts one check run: the name `REQUIRED_CHECK` (hooks/required_check.py), the group's head commit, conclusion `failure` and never another (actions/ci-done-comment/early_red.py). Only a group whose base commit is on the base branch already posts, so an entry that waits behind others can still be re-run to green. A cancelled or skipped job posts nothing. A failed read or post only warns, and the job stays red. Its cost is one compare read and one POST for each such failing job, and nothing in a green run. `permissions` takes no expression, so those jobs hold `checks: write` in pull request runs too.
  - Proof that the queue drops the entry (test pull request 5915, never merged; queue run 52010930599, Dec 26, 2026 CST). A failing guard mutation job of the front entry posted `all-jobs-passed` as failed at 15:51:19, with app id 15368 (the one the ruleset wants) in the run's own check suite 140607174219. GitHub removed the entry from the queue at 15:51:30, while the run's own `all-jobs-passed` job was pending and another job still ran.
  - Measured gain (red queue runs from Dec 22 to 13:40 CST Dec 26, 2026): 129 red runs, 49 of which reached the front of the queue before they ended. A post at each red that ends at the front saves 261 minutes over 21 runs.
  - Red first, front later: an entry whose job failed behind others becomes the front when the group ahead merges, which deletes a queue branch. In the same runs a post at that moment adds 136 minutes over 24 runs. After its cancels, `.github/scripts/cancel_closed_pr_runs.py` (`post_red_front`) finds the live group of that base whose base commit is on the base branch. It posts through `early_red.py` when that group's unfinished `checks` run at its live head has a failed job in the latest attempt that `all-jobs-passed` needs, and the head carries no failed `all-jobs-passed` yet. `needs` is read from `checks.yml` on the default branch. A failed read or post changes neither the cancels nor the exit code. `cancel-on-close.yml` holds `checks: write` for it. It runs in this repo only: the child-repo form of that workflow has no delete event.
  - Cost of that per deleted queue branch, over the cancel's own reads, whose run list and branch list it reuses: one compare for each live group of that base with an unfinished run, up to the front (a queue of 6 builds makes at most 6); one jobs read for the front (one call per 100 jobs); and, only when the front is red, one check-runs read, plus one POST when no failed row is there. A delete with no such group adds no call.
  - Unguarded: the check-runs read and the POST are two calls. Two deletes whose runs both read before either posts make two identical failed rows on one head.
- It runs after a successful enqueue (merge/merge_queue.py `enqueue_step`), with the merge lock released, and in a confirm of a pull request the queue merged (merge/merge_confirm.py `confirm_merged`).
- A merged group has no branch either. Its head is on its base and its run proves that tree, so main can skip the suites (decision `push-skip-on-proven-tree`). The base read is the compare `{sha}...{base}`: `ahead` or `identical` means on base (merge/merge_host.py `on_base`).
- It reads the unfinished runs first and the live queue branches second. It then reads the base of each run whose branch is gone, and the jobs of each such run that is not on its base (and, for one with a failed job, whether its group's base commit is on the base branch). It cancels only after all those reads. A failed read of any of them cancels nothing and prints one line that says unknown. A branch list that names no queue branch, while a queue run is unfinished, is a failed read (merge/merge_host.py `queue_branches`).
- It never changes the command's verdict or exit code. A refused cancel prints one line. A cloud session makes no call.
- Cost per call site: five runs reads, one for each status short of completed (merge/merge_host.py `unfinished_runs`, pinned by `merge/test_queue_runs.py`), because GitHub's status filter takes one value. When a queue run is unfinished, one branches read follows (`queue_branches`, pinned by `merge/test_queue_runs.py`). A candidate is a run whose branch is gone, and it costs one compare read (`on_base`, pinned by `merge/test_queue_runs.py`). A candidate that is not on its base costs one jobs read, one call per 100 jobs (`has_failed_job`, pinned by `merge/test_queue_runs.py`), and one with a failed job costs one more compare read. The workflow's script makes the same jobs and compare reads. A cancel costs one POST (`cancel_run`, pinned by `merge/test_queue_runs.py`). Extra pages add reads. No file, timer or process is added.
- Departs from the ask, which named two reads. A single list of unfinished runs needs a lookback window, a number the repo would pick to decide which runs get cancelled (decision `time-limits-end-hangs-only`).
- Second home beside `.github/scripts/cancel_closed_pr_runs.py`: that script runs in a workflow when a pull request closes or returns to draft. The queue re-forms with no such event, and no workflow sees it. This rule runs in the local tool.

## Incident, risk and cost

- Incident 1, mailaudit PR 427, run id 47274485039, attempt 1, job `duo-ui`. Times are REST reads in UTC. CI step "flat pass" ran 05:46:25 to 06:49:05 (63 min). The next CI step, "close the Duo", began at 06:49:18. A session cancelled the run at 06:49:42. That was 37 s after "flat pass" ended, and 24 s into "close the Duo". The cancel treated a moving job as hung. Harm: about 1 h of reruns.
- Incident 2, mailaudit PR 427. A label add (`pro-ui`) at 08:07:29 started run id 47294812557 at 08:07:32. That run's concurrency group cancelled the older run's job `duo-ui` (attempt 2). That job had finished "flat pass" at 08:06:41 (62 min) and was in "closed pass" when the group cancelled it at 08:07:46. Harm: about 1 h of reruns. Both points are inferred from timing, not read from the run: its cause is a `labeled` event in a concurrency group, and no session cancelled this run, so the guard does not catch it. `skills/ci-hygiene/SKILL.md` step 4 and a compliance probe carry the fix.
- Risk kind: named incident, two incidents on one repo. Unmeasured: how often a session cancels a moving run outside these two.
- Cost: at most one REST call per 100 jobs for each cancel act the guard sees. No other call reads anything. No log, timer, watcher or file is written. The cost test is `runc_cost_case`, a case of the run-cancel family that `hooks/test_guard.py` runs. It counts the gh calls in `RUNC_COUNT` and pins one per cancel. Time per read is unmeasured on Mac and cloud.
- `HANG_SECONDS_DEFAULT` has no row in `hooks/limits.json`. The guard adds none.

## Unguarded

- A replaced queue run stays moving while no other queue group is live, because the branch list then names none.
- A replaced queue run stays moving until a session next enqueues or confirms.

- A cancel in the middle of a long CI step passes. The rule reads the latest finished CI step's end, not how long the current step has run. A CI step that has run 2 h passes when the CI step before it ended 2 h before the cancel. The test "Unguarded gap" pins this as allowed in `tests/guard/s43884-run-cancel.py`.
- A green-run range design (each CI step's range measured on recent green runs) comes back only after an incident of that shape.
- A label add or a push that starts a run in the same concurrency group (incident 2).
- A cancel made outside the session, by a person in the GitHub page or by another tool. The guard sees only the session's own calls.
- A failed read passes, so a moving run can be cancelled while the read fails.
- A cancel whose run id is a shell variable, such as `gh run cancel $VAR`. The guard reads only a digit id (hooks/guard_run_cancel.py cancel_of), so the cancel is not matched and passes unread.
- A cancel by `curl` or `Invoke-RestMethod` to the cancel route. The guard reads only the forms named under Scope (hooks/guard_run_cancel.py cancel_of), so these pass unread.
- A run with no job in progress, but a job queued after a job that just completed. The moving-run test needs a job in progress, so this run passes.
- A cancel on a named repo whose default branch is not `main` or `master`, such as through the MCP form. The fallback, `hooks/guard_push_delete.py` `DEFAULT_BRANCH_FALLBACK`, names only the usual defaults, and a named repo adds no local default, so a run on another default branch passes.

Kind: build
Plan: docs/decisions/run-cancel.md#the-ruling (all)
Home: hooks/guard_run_cancel.py, merge/queue_runs.py
