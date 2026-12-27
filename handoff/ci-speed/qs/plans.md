# PLAN
## summary
- Let the first failing job of a queue run post the required check `all-jobs-passed` as red itself, at once, and let the run go on. The post can only be red, so it cannot land a red PR. If the post fails, or GitHub ignores it, the queue behaves as it does today.

Gain, from the last 100 red merge_group runs of checks.yml:
- First red job to the end of the run's last job: median 17.9 min, worst 102.3.
- First red job to the red rollup: median 18.2 min, worst 102.6.
- In 55 of these runs GitHub dropped the PR within 60 s of the red rollup. For those the wait was median 22.4 min, about 1,198 min in total over 6.5 days.

One part needs the owner's word. When GitHub drops an entry it deletes the queue branch, and our own cancel-on-close workflow then cancels the run. That would lose the list of other red jobs, and 40 of the 100 runs had more than one. The dropped entry's own run must be spared from that cancel, which narrows two of his Dec 13 rulings.

Two GitHub behaviours are unchecked: that the queue drops an entry while other jobs still run, and that a check posted by API counts as the required one. The first red queue run after landing answers both.

PREMISES (source: the brief, unless named)
1. all-jobs-passed reports only when every job has ended: HOLDS. checks.yml `all-jobs-passed` needs 71 jobs with `always()`. In 4 of 4 moving queue runs it had no job row and no check row yet (51532116284, 51531221546, 51529318247, 51524484787).
2. ALLGREEN, 6 entries to build, one required check: HOLDS. Ruleset 29362865 also pins the check to app 15368, with a 360 min check timeout and no bypass actor.
3. Three mutation jobs were red by about 06:23Z in run 51524484787: PARTLY FAILS. They ended at 06:22:43, 06:24:49 and 06:26:42Z. A fourth red, 'Windows: verdict/janitor/stamp suites', ended at 06:25:04Z. The debt retire job was still going at my read, after 07:02Z.
4. A red entry is dropped as soon as its required check is red: HOLDS ONLY AT THE FRONT of the queue. A red entry further back waits. PR 5578 went red at 23:01:09Z and was removed at 23:14:30Z (run 51457433633).
5. (found) A dropped entry's run keeps its list of reds: FAILS once the drop comes early, because of cancel-on-close.
6. (found) A cancelled run still reports the rollup red: HOLDS, 40 of 40 cancelled queue runs sampled.
## route
- EARLY RED POST, with the run left going.

1. Each job already ends with a wake step: `if: failure() && github.event_name == 'pull_request'`, `uses: $/actions/ci-done-comment`. Widen the `if` to admit `merge_group` too. No job, step, poller or timer is added, and a green run pays nothing.
2. On a merge_group the action makes one POST to `repos/{repo}/check-runs`: name `all-jobs-passed`, head_sha `github.sha`, status completed, conclusion `failure`. The title names the red job and links the run. The conclusion is a fixed word in the script, never an input. A failed post warns and exits 0. The job is already red, so nothing is hidden.
3. The real `all-jobs-passed` job does not change. It still needs every job and still ends red.
4. The two cancel paths keep a run when both are true: the base commit in its queue branch name is on main, so it was the front entry, and its head carries a red `all-jobs-passed`. Runs built on a red entry have that entry's head as their base, so they are still cancelled.

Why no red PR can land: the route only adds a red. A green can come only from the unchanged rollup.

Why no green PR is dropped by mistake:
- A failed job, flaky or not, already makes the rollup red today. The verdict is the same, only earlier.
- A cancelled job does not run a `failure()` step, so it posts nothing early.
- Re-run: 1 of 900 queue runs was re-run (51457433633). An early red is a separate check row, so a later green rollup would sit beside it. Which row GitHub reads is unchecked. The worst case is that the PR must be queued again. At the front the entry is gone before a re-run could help, as happens today after a red rollup.

What the session sees: per decision ci-wait-reads-run-status, the queue watch sees a drop during a moving run only when that run ends, the PR closes or the deadline comes. So it should still wake with the full list (read in the record, not run).
## rejected_routes
- A failing job cancels its own run, in the queue only. It would work with one check name: 40 of 40 cancelled queue runs still reported all-jobs-passed as failure. Rejected because it loses the other reds: 40 of 100 red runs had more than one failed job, and 38 had another red over 2 min after the first. It also goes against decision ci-wait-reads-run-status: 'so the run is not cancelled: the other jobs run on and name any second bad lane.' Matrix fail-fast has the same fault. This is the fallback if GitHub ignores the posted check, and it needs the owner's word.
- A small separate job that reports the red. GitHub Actions has no 'run when any needed job fails': a job waits for all its needs. So it would have to poll for the whole run, holding a runner and making API reads on green runs too. Its one benefit is that `checks: write` would sit in one job that runs no tests. Take it only if a reviewer refuses that permission on the test jobs.
- Quick checks in front, with slow jobs waiting on them. It adds the front layer's time to every green run (605 of the last 900 queue runs were green). The first red was often itself a suite: the merge and install suites 12 times and hook suites (1 of 2) 12 times in 100. It also hides the slow jobs' reds.
- GitHub's own settings. I found no fail-fast setting in the merge queue documentation. Turning off 'Only merge non-failing pull requests' lets a PR with failed required checks join a group, so a red PR could land behind a green one. A shorter check timeout (now 360 min) would drop slow green entries, and it is a time limit on moving work.
- Rewrite all-jobs-passed to poll the jobs API instead of using `needs`. One check name, but it replaces the tested fan-in and its wiring rules, and a job not yet listed could be missed, which is a new way to read green.
- Make each job a required check. The ruleset would hold a copied list of 71 names, a job skipped by its `if` counts as passing, and it departs from the ruling that the queue requires all-jobs-passed.
## files_and_steps
- Order: start after PR 5623 (cut the slow queue jobs) lands, because both edit checks.yml. Line numbers are left out for that reason. Read origin/main again first.
- 1. Test-author: add the red cases listed under tests and record each red run. Builders edit no test.
- 2. Builder, /home/user/claude-settings/actions/ci-done-comment/action.yml and comment.sh: pass the event name and `github.sha`; on merge_group with JOB set, make the one red POST and no PR comment. Reuse the script's job-label reader. Take the check name from one home: push-skip.py already holds `ROLLUP = "all-jobs-passed"`, so point at it, or add a check that keeps the two equal. Done when the new action cases pass.
- 3. Builder, /home/user/claude-settings/.github/workflows/checks.yml: in the 69 jobs the rollup needs that hold a wake step (71 less nightly-skip and push-skip), set the `if` to `failure() && (github.event_name == 'pull_request' || github.event_name == 'merge_group')` and add `checks: write`, placed before `pull-requests: write`. Leave the 18 jobs that never start in the queue. nightly-skip and push-skip have no wake step, so a red there waits for the rollup as today. Done when the caller cases pass.
- 4. Builder, after the owner's word, /home/user/claude-settings/.github/scripts/cancel_closed_pr_runs.py (`cancel_deleted_queue_runs`) and /home/user/claude-settings/merge/queue_runs.py (`cancel_replaced`): keep a run whose branch's base commit is on main and whose head has a red all-jobs-passed. A failed read cancels nothing, as now. The workflow's token may also need `checks: read`. Steps 3 and 4 land in one PR, so no red list is lost in between.
- 5. Record-writer: rewrite in place the records ci-wait-reads-run-status (a queue red posts the rollup), run-cancel ('The replaced queue run') and ci-speed-no-time-targets (the replaced-run bullet). Add the owner's answer with its time.
- 6. Record-writer, /home/user/claude-settings/skills/ci-hygiene/SKILL.md and snippets.md (the 'Child form on a merge queue' part): the lesson, the step's `if`, the permission and the cancel exception. Lesson: 'A fan-in check reports last, so one red job holds the queue until the slowest job ends. Let the failing job post the required check red. Never let that post say green, and keep the front entry's run going for the full list.' Children call the action at `stable`, so they can use it only after stable moves.
- 7. Proof after landing: on the first red queue run at the front, read by REST the early red's time, the `removed_from_merge_queue` time, the jobs still going then, and the run's final list of reds. If the entry is not dropped before the run ends, the route gives no gain: take steps 3 and 4 out and bring the cancel route to the owner.
## tests
- Practices used from decision test-practices: P1 (assert the outcome), P2 (red first, with a green control), P3 (red for the named cause) and P9 (loosen a test only with proof of coverage). From merge-practices: M3 (merge on the live head's own green run while main has a queue).
- /home/user/claude-settings/actions/ci-done-comment/test_comment.py, action cases: with a fake gh, a failing job on a merge_group makes exactly one check-runs POST with the rollup's name, the group's sha and conclusion failure, and posts no PR comment. Control: on a pull_request it posts the comment and no check run.
- Same file, safety case: no input or environment value makes the script post any conclusion but failure. Mutant: change the word to success, and the case goes red.
- Same file, failed POST: the script warns and exits 0, and the job stays red.
- Same file, caller cases on checks.yml: every job the rollup needs that has a wake step admits merge_group in its `if` and holds checks: write. Mutants: drop either one from one job. The present checks look for `failure()` and `github.event_name == 'pull_request'` as text, so the new `if` should still pass them. bin/ci-job already reads merge_group as false in a local run (lines 403-404). Both were read, not run.
- /home/user/claude-settings/lint/test_cancel_on_close.py and /home/user/claude-settings/merge/test_queue_runs.py: (a) front entry with a red rollup is kept; (b) run built on a red entry is cancelled; (c) replaced run with no red is cancelled, as today; (d) a failed check-runs read cancels nothing. Case (a) is the one that goes red on today's code.
- test_queue_runs.py pins the number of reads per candidate, so the new read may turn a cost case red. The test-author re-points that pin under the owner's answer. The builder does not touch it.
## rulings_touched
- NARROWED, needs his word. docs/decisions/ci-speed-no-time-targets.md: 'A replaced merge queue run is cancelled too (owner, 17:40 CST Dec 13 2026: "still act on F though too its valuable"; the delete trigger, 18:34 CST: "good").' The early red route would keep one kind of run on a deleted branch: the dropped front entry's own.
- NARROWED, same question. docs/decisions/run-cancel.md: 'Owner's ruling (18:33 CST Dec 13 2026), on cancelling replaced runs that are still moving: "it should cancel those too if it can correctly detect them with the csript shouldn't it?".'
- KEPT by this route, broken by self-cancel. docs/decisions/ci-wait-reads-run-status.md: 'Red builds carry about 2 bad lanes each (147 drops over 74 builds, Nov 11 audit), so the run is not cancelled: the other jobs run on and name any second bad lane.' It is the reason given in the bullet of the owner's pick (2026-11-12 12:14 CST, waiting page item 559 pick c).
- KEPT. docs/decisions/main-branch-protection.md: 'the queue's ruleset requires `all-jobs-passed`' (owner, 2026-12-22 15:06 CST). No ruleset edit. The settings route and the one-check-per-job route would touch it.
- KEPT. docs/decisions/ci-speed-no-time-targets.md: 'A change that speeds CI sets no fixed time target. Its proof is a measure of the change itself.' The proof is step 7.
- KEPT. docs/decisions/draft-until-reviewed.md: the rollup's `if:` and the draft run do not change. docs/decisions/ci-job-caps.md: no cap or time limit is added; I searched that record for queue and debt retire lines only.
- The run-cancel guard judges a session's own commands only. It does not judge a workflow's cancel, so it does not block the fallback route.
## needs_owner_word
- Yes, one question, for step 4 and the merge. Building and testing the rest can go on meanwhile.

Question: when the queue drops a PR for its own red, may that PR's run finish instead of being cancelled?
a) Yes, let it finish (recommended). The queue moves at once, and the session still gets every red job in one go. Cost: that run holds its runners until it ends, as it does today (median about 18 min).
b) No, cancel it at the drop. The runners come free, but in about 40 of 100 red runs the session may not see every red job and may queue again only to meet the next one.

Tell him too: the route gives 69 CI jobs the right to write check results (`checks: write`). They already hold the right to write PR comments. I found no ruling that forbids it.
## measured
- Sample: the 100 newest merge_group runs of checks.yml with conclusion failure, from 50118169699 (2026-12-17T17:48Z) to 51528101865 (2026-12-24T06:36Z), read by REST. All 100 were attempt 1. The rollup itself is left out of the red jobs. The runs span several job layouts, all before PR 5623. I counted every job that ran, and did not check each old layout's needs list.
- First red job to the end of the last other job: n=100, median 17.9 min, 90th percentile 28.1, worst 102.3 (run 50716027002, PR 4851).
- First red job to the end of the rollup: n=100, median 18.2 min, 90th percentile 28.4, worst 102.6 (same run). Next worst: 49.4 (50586521837) and 48.9 (50572493890).
- The first red came at median 11.2 min after the run was created. The whole run took median 30.1 min, worst 106.3 (n=100).
- Drop timing: 55 of the 100 were removed from the queue within 60 s of the red rollup, median 13 s. None was removed before it. 40 were removed later, 31 of them after a newer run of the same PR. 5 had no later removal event.
- The 55 dropped at once are where the queue gains directly: first red to rollup median 22.4 min, 90th percentile 31.7, worst 102.6, sum 1,198 min.
- More than one failed job: 40 of 100. Another red more than 2 min after the first: 38 of 100.
- Cancelled queue runs: all 40 sampled reported all-jobs-passed as failure. Of 900 queue runs: 605 green on attempt 1, 190 cancelled, 100 red, 4 unfinished, 1 re-run to green.
- Incident run 51524484787: first red 06:22:43Z, still going at my read after 07:02Z, so at least 40 min of wait. The four runs built on it ended red between 06:44Z and 06:51Z.
- Code read at origin/main 25016106e12 and origin/lane/cut-slow-queue-jobs f1708daf1fa.
## risks
- GitHub may wait for the whole check suite, or ignore a check posted by API. Then there is no gain and no harm. Step 7 shows it.
- `checks: write` lets a job's token write any check result, a green all-jobs-passed too. Our script never does. A same-repo PR can already edit the workflow file, so I judge this no new power there. Checkouts use persist-credentials: false, and 5 needed jobs hold a step that mentions a token, so review those. A child repo that takes fork PRs needs its own review.
- The gain covers the front entry. A red entry further back still waits for the ones ahead of it, and entries built on a red one are still rebuilt. They only start again sooner.
- A job that dies with no `failure()` step, such as a lost runner, posts nothing early. The queue then waits for the rollup, as today.
- Several failing jobs each post one red, so the head shows several red all-jobs-passed rows. Tools that read the newest row see red either way.
- A dropped run that finishes shares runners with the rebuilt entries. The effect on their waiting time is unmeasured.
- PR 5623 cuts the slow jobs, so the minutes saved per red run should fall below the figures here. By how much is unmeasured.
## unchecked
- That the queue drops an entry on a red required check while other jobs still run. GitHub's page says a PR is removed for failed required status checks and does not say when. In all 100 red runs here the rollup ended last, so our history cannot show it.
- That a check run posted with the workflow token carries app id 15368 and satisfies the ruleset's pin. The rollup job's own rows do carry 15368 (read on run 51457433633).
- Which row the queue reads when two check runs share one name. GitHub's pages give a rule only for a check and a commit status of one name (both must pass) and warn that duplicate job names are ambiguous. In this route both rows are red, except after a re-run.
- The GitHub pages were read through a summarising fetch tool, so its quotes may not be word for word.
- Whether the repo's or organisation's token settings allow `checks: write`: that read was refused (HTTP 403).
- Whether every other test that reads checks.yml accepts the new `if` and permission lines. I read test_comment.py, the wake-step cases in test_ci_job.py and test_windows_split.py, and bin/ci-job's merge_group lines. I ran no test.
- Whether child repos have their own cancel-on-close script that needs the same exception.
- A possible false alarm: the guard scratchpad-owner refused my first write to a scratch file named checks.yml that another agent owned. I used my own file names instead.
# PLAN
## summary
- Take the four guard shards' pass on the queue's own merged tree as the proof. It is a 2-line change to one CI step, plus comments, the decision record and the skill. In the incident all four Linux guard shards had passed by 06:25:36Z. The Debt retire step then ran the same suite again, as one serial process.

Cause: the proof also asks that the merged tree equal the PR head's tree. In 142 of 142 queue entries I could compare, the two trees differ, so the queue never gets the proof. The step log of run 51495567938 shows `DEBT_RETIRE_SHARD_PROVEN` empty, although its four shards passed.

PREMISES
1. "Runs the whole suite when a PR closes a debt whose Retire names it" (brief; code): holds. See lint/check_debt_retire.py `judge_close` and `run_span`. PR 5601 closes `process-args-misses-pgrep`, whose Retire names `hooks/test_guard.py`.
2. "The proof almost never holds in the queue" (brief): holds, and is stronger than stated: 0 of 142.
3. "The queue waits 30 minutes or more" (brief): too low. The one finished whole-suite case took 101.9 min. The likely reason is that a shard runs one process per CPU, while a run with no `GUARD_SHARD` runs one process (hooks/test_guard.py `parse_jobs`).
4. "Ruling: a debt close runs its Retire check" (decision debt-close-runs-retire): holds and is kept. The shards run every case of that suite on the tree that lands.
5. "PR 5623 changes this job" (possible clash): fails for this job. The `checks-debt-retire` block is the same on main 25016106e1 and on the lane head f1708daf1f. 5623 does edit lint/test_windows_split.py, so build after it lands.
6. "Narrow the Retire to one case" as a quick way out: fails today. The form `file::Class.test` needs `unittest.main(`, and hooks/test_guard.py has none.
7. "The debt check alone made run 51524484787 red": fails. Guard mutation jobs 4, 6 and 8 of 8 made it red. The debt job only delayed the run's end.
## route
- Route A: on a merge queue run, the shards' pass on this run's own merged tree is the proof.

Change the script of the step with id `debt_proof_tree` in .github/workflows/checks.yml (lane file, about lines 1803-1820). It already receives `QUEUED_HEAD`, which is set only on a merge_group run. New logic:

    queued_lands=false
    if [ -n "${QUEUED_HEAD-}" ] && git merge-base --is-ancestor "$QUEUED_HEAD" HEAD; then queued_lands=true; fi
    if [ -n "$merge_tree" ] && { [ "$merge_tree" = "$head_tree" ] || [ "$queued_lands" = true ]; }; then

Every other condition of `DEBT_RETIRE_SHARD_PROVEN` stays: all four shards succeeded, scope's `checks_guard` is true, and each shard's recorded tree equals this job's tree. A failed git read leaves the proof empty, and the suite runs as today.

Why it is sound:
- The merged tree is what lands on main.
- If the suite passes on the PR head but fails on the merged tree, a shard is red and all-jobs-passed is red.
- Only the exact whole-file span `hooks/test_guard.py` is skipped. Other suites, named cases, prose Retires and cites are judged as before.

Why the script and not the env expression: I tried `github.event_name == 'merge_group' || ...` in the env line. `bin/ci-job` `expand` then returns None where lint/test_ci_job.py `test_d` wants ''. A new step output makes the proof tests in lint/test_windows_split.py fail with a KeyError. The script form needs no change to an existing test.

Expected gain: the 101.9 min step should fall to seconds, as in the other runs (median step 1 s, 172 runs). The job still waits for the shards. This gain is not measured on a live queue run.
## rejected_routes
- Run the Retire suite in shards inside the debt job (`GUARD_SHARD: 1/1` in the step env gives one process per CPU). It repeats work the four shards already did on the same tree. The variable would also reach every other Retire suite. Keep it only as a later fix for the leftover case named under risks. Its time is unmeasured. Touches no owner ruling that I found.
- Prove it on the draft or ready run of the PR head and read that verdict in the queue. On a base with a queue, draft and ready runs skip the guard shards (`pr_full` false), so this adds four heavy jobs to each such PR. It also proves the PR head, not the tree that lands. It touches docs/decisions/draft-until-reviewed.md: 'Owner, 18:49 CST Dec 13 2026: "approved", to one run per PR', and 'No other heavy job starts. Ruling: owner, 10:53 CST Dec 18, 2026, "yes do so"'. Needs the owner's word.
- Narrow the Retire texts. At least 45 debts on main name `hooks/test_guard.py` on their Retire line. The named-case form cannot run that file, so the check needs a new selector first. The Retire is read from base, so each edit must land before its close. It has separate value: note `debt-retire-names-green-suite` says a whole-file Retire passes even when its own fix case is absent. Propose it as its own slice. It stays inside the record's line 'Name cases so a Retire runs only what it needs.'
- Drop the Retire check from the queue run. It breaks the ruling 'CI runs the check on each merge queue run' (docs/decisions/debt-close-runs-retire.md). Not proposed.
- Remove the tree comparison on every event. On a ready run with no queue the merge commit is a preview, not what lands, so that comparison stays.
## files_and_steps
- 1. Wait for PR 5623 (the slow queue job cuts) to land, then branch from main. Check: `git diff` of the `checks-debt-retire` block against this plan is empty.
- 2. Test-author: add the new cases listed under Tests to lint/test_windows_split.py `ChecksShardCases`, and record the red run through `bin/red-run`. Existing cases stay untouched.
- 3. Builder: .github/workflows/checks.yml, step id `debt_proof_tree`: the script change above. Update the comment above that step, the comment above `DEBT_RETIRE_SHARD_PROVEN`, and the job's header comment: on a queue run, `equal` also reads true when this checkout holds the queued PR head. Check: the new cases go green.
- 4. Record-writer: docs/decisions/debt-close-runs-retire.md, first bullet. After 'It judges the PR head, as a pull request run does', add: on a queue run, a whole-file `hooks/test_guard.py` Retire counts as run when all four Linux guard shards passed on that run's own merged tree, which is the tree that lands. Check: the record and lint checks pass.
- 5. Record-writer: skills/ci-hygiene/SKILL.md step 15 (split the slowest job) or step 20 (skip a proven tree). Suggested text: 'A job that takes its proof from other jobs of the same run compares the trees those jobs tested with its own. In a merge queue run, never ask that the merged tree equal the PR head's: over 142 queue entries of claude-settings the two never matched, and the repeat ran 102 minutes (run 51495567938).' In skills/ci-hygiene/snippets.md section 20 or 21, add the shard's `tree` output and the comparison as YAML.
- 6. After the merge, read the first queue run that closes a debt whose Retire names the guard suite. Check: its Debt retire step shows `DEBT_RETIRE_SHARD_PROVEN: hooks/test_guard.py` and ends in under 1 minute.
## tests
- New case, queue run: `QUEUED_HEAD` is an ancestor of HEAD and the trees differ, so `equal` is true. Red on today's script, green after (test-practices P2, prove red first; P3, a red counts only on the named cause).
- New control: `QUEUED_HEAD` is not an ancestor of HEAD and the trees differ, so `equal` is not true.
- New control: `QUEUED_HEAD` cannot be read, so `equal` is not true.
- New control: with no `QUEUED_HEAD`, a pull request run with different trees still reads not equal. Existing case g6 holds this.
- Each new case asserts first that the fixture's trees differ (test-practices P7, assert the scope first).
- Existing g8, g14 and g15 already hold the safety side: a red, skipped or cancelled shard, a shard on another tree, or an empty tree leaves the proof unset.
- I tried the change in a scratch copy of the lane head. `ChecksShardCases` and `DebtRetireJob` pass (21 tests), and `OtherJobEnv` with `DebtRetireInLint` in lint/test_ci_job.py passes (11 tests). The new script read: queued head merged with different trees, true; unreadable queued head, false; pull request with different trees, false.
- Not run by me: the non-ancestor case with different trees (my fixture had equal trees), and a live queue run.
- Merge: only on a green run of the live head, through the queue (merge-practices M3).
## rulings_touched
- docs/decisions/debt-close-runs-retire.md: 'A PR closes a debt when it deletes the debt file, or renames it out of `docs/debts/`' and 'CI runs the check on each merge queue run'. Route A keeps both.
- Same file: 'It judges the PR head, as a pull request run does (owner, 18:49 CST Dec 13 2026, one run per PR; decision `draft-until-reviewed`).' Route A changes this for one suite on queue runs. The owner's quoted words there are 'approved', to one run per PR. docs/decisions/draft-until-reviewed.md says of its reading of that approval: 'This session's reading of that approval, not the owner's words'. I found no owner words that choose the PR head's tree.
- Same file: 'there the merge queue run is the one judge of the close' (owner, 04:06 CST Dec 23 2026: "i know for sure i would never approve double work for no reason"). Route A follows this: the queue run stays the judge and stops doing the work twice.
- Same file: '`DEBT_RETIRE_SHARD_PROVEN` skips only the exact whole-file span; named spans of that file still run.' Unchanged.
- Same file: 'A red check refuses the close. A check that cannot run refuses it too'. Unchanged.
## needs_owner_word
- No, on my reading. Route A keeps the ruling, and I found no owner words that choose the PR head's tree. But the sentence it changes carries an owner date, so ask the consultant or a refuter first, and name the pick under Done. If they read that date as an owner ruling on the tree, ask the owner this: 'In the merge queue, may the four guard shards' pass on the merged tree count as the debt's Retire run? Recommended: yes.' The draft-run route would need his word.
## measured
- Sample: the newest 200 merge_group runs of checks.yml, created 2026-12-23 08:04Z to 2026-12-24 07:02Z. The Debt retire step has a start and an end in 172 of them, with a median step time of 1 s.
- Debt retire job over 5 minutes: 2 finished runs and 1 still running.
- Run 51495567938 (PR 5466): job 103.2 min, step 101.9 min, success. Its four shard jobs passed in 14.1, 9.4, 10.7 and 8.8 min. The debt job ended 97.1 min after the last other job, so it alone held the run.
- Run 51501024971 (PR 5554): job 12.0 min, step 11.2 min, success. Its Retire names lint/test_compliance_probes.py, not the guard suite. It ended 7.0 min before the run's last job, so it cost no wait. Route A does not change it.
- Run 51524484787 (PR 5601): still running at 07:08:59Z, 43 min after its job start at 06:25:43Z.
- Knock-on: PR 5554's own run ended by 03:52:08Z, but it merged at 04:53:40Z, one second after PR 5466 (04:53:39Z). That is about 61 min of waiting behind PR 5466.
- Merged tree against PR head tree: 142 of the 200 queue commits could be compared locally. 0 equal, 142 differ.
- At least 45 debt files on main name `hooks/test_guard.py` on their Retire line, so this will come back. Since Dec 1, at least 3 merges to main deleted such a debt: PRs 5466, 4572 and 4210.
- A Linux guard shard was red in 3 of the 200 runs: 51505365285, 51508831573 and 51510237829. None of them had a debt job over 5 minutes.
- Code read at main 25016106e1 and lane/cut-slow-queue-jobs f1708daf1f.
## risks
- Leftover case: a PR that closes such a debt but changes no guard code. Scope's `checks_guard` can then be false, the shards skip, and the debt job still runs the whole suite. PR 4572 had this shape: 2 files, both under docs/. Follow-up slice: have scope set `checks_guard` when the diff deletes a debt whose Retire names the suite, or run the fallback with one process per CPU.
- Leftover case: a guard shard is red in a queue run that closes such a debt. The proof is empty, so the suite runs again for about 100 min and delays the red verdict. A follow-up could skip the step then, since the red shard already fails all-jobs-passed. Not seen in the 200 runs.
- The output name `equal` becomes wider than its word on a queue run. The comment must say so. A rename would mean editing existing tests.
- If the queue ever squashes, the PR head is no ancestor of the merged commit. The proof then stays empty, and the slow path returns with no false pass.
- Route A does not touch the wait for a red run to end. In the incident three mutation jobs were red by 06:26:42Z, and other jobs could still hold the group.
## unchecked
- Why the serial run took 102 min, against the 21 to 27 min in the workflow comment. One process against one per CPU is my reading of `parse_jobs`, not a timed comparison.
- Whether runs 51525614395, 51525717794, 51525792550 and 51526832987 failed only because of PR 5601's red. I took this from the brief.
- The 58 queue commits not held locally, for the tree comparison.
- Whether any child repo has its own debt retire job or this proof.
- Which record or trailer checks a checks.yml change must satisfy, such as a `Scope-output` trailer.
- The debt counts read only Retire text on the marker's own line, so the true counts may be higher.
- Possible false alarm: the guard rule `agent-full-lint` refused one of my read-only scripts because its heredoc text held the path hooks/test_guard.py. The script ran no suite. Decision lanes-run-no-full-ci-job says a heredoc body 'is no call'. I used plain `git grep` and `git log` reads for the counts instead. I did not record it with `guard-outcome`.
# VERDICT stands with changes
## verdict
- stands with changes
## refuted_premises
- Fails: Route A alone "stops the repeat". It does not cover a docs-only PR that closes a debt whose Retire names hooks/test_guard.py. In a docs-only queue run the four guard shards end success with their suite step skipped, and the debt check still runs. I read shard 1 and the debt job in 4 such runs: 51512925521, 51489892065, 51477806978, 51427467334. There scope's checks_guard is not true, so DEBT_RETIRE_SHARD_PROVEN stays empty and the whole suite would run serially (about 100 min in the one finished case, run 51495567938). This is not rare: of the 3 merges since Dec 1 that I found closing such a debt (PRs 5466, 4572, 4210), PR 4572 changed only files under docs/. 45 open debts name that suite. The plan lists this only as a risk.
- Fails in part: premise 7, "Guard mutation jobs 4, 6 and 8 of 8 made it red". Run 51524484787 has a fourth red job, "Windows: verdict/janitor/stamp suites", at 06:25:04Z. The main point holds: the debt job made nothing red. The last other job ended at 06:37:03Z, so the debt job alone has held the run since then.
- Fails in part, from the brief: the four later runs "failed with its red". All four do show the same red mutation jobs 4, 6 and 8. Two also had reds of their own: 51525717794 (Windows janitor sweep 1 of 2) and 51526832987 (merge and install suites, Windows janitor sweep 1 of 2). I did not read why those failed.
- Holds, checked at origin/main 25016106e1 and lane f1708daf1f. (a) The check runs the whole file for a whole-file span and skips only the exact proven path: lint/check_debt_retire.py:355-360. (b) The tree comparison blocks the proof: checks.yml:1816-1824 and 1837 on main. The log of run 51495567938 shows the variable empty although all four shards passed. (c) The trees never match in the queue: my own count over first-parent merges since 2026-12-23 08:00Z is 0 equal, 134 different. (d) The checks-debt-retire block is identical on main and on the PR 5623 head. (e) The queue's merge method is MERGE, so the PR head is an ancestor of the merged commit. (f) The four shards together hold every case of a plain run; the fixtureless family is opt-in, so a plain run does not run it either. (g) The one-process reading is right: parse_jobs in hooks/test_guard.py gives 1 process unless GUARD_SHARD is set.
- Unknown: the 1 s median over 172 runs, the scratch-copy test results, and the claim that an env-line change breaks lint/test_ci_job.py. I did not repeat them.
## simpler_route
- Same route, one condition less: drop the `git merge-base --is-ancestor` test. On a queue run (QUEUED_HEAD set), write equal=true when merge_tree is not empty. The env expression already requires all four shards to succeed, checks_guard to be true, and each shard's tree to equal this job's tree, which is the tree that lands. The ancestor test adds no proof of that. If the queue ever squashes or rebases, the merged tree is still what lands, but the ancestor test would fail and bring the 100 min run back. An unread PR is already red in the step before ("Read the queued pull request", checks.yml:1791-1805). It gives up only a check that the PR number in the group's branch name belongs to this commit. It also removes two of the planned control tests. I found no simpler route of another kind. Running the fallback with one process per CPU still costs about 40 min (the four shard jobs took 43 min in total on run 51495567938; estimate, not measured), and GUARD_JOBS or GUARD_SHARD in the step env would reach other Retire suites too.
## needs_owner_word
- No. The ruling "a debt close runs its Retire check" stays true, because the four shards run every case on the tree that lands. The dated text "It judges the PR head ... (owner, 18:49 CST Dec 13 2026, one run per PR)" in docs/decisions/debt-close-runs-retire.md:7 is not an owner choice of tree. docs/decisions/draft-until-reviewed.md:9 quotes his word as "approved", to one run per PR, and calls the rest "This session's reading of that approval, not the owner's words". His 04:06 CST Dec 23 2026 words, "i would never approve double work for no reason", support Route A. Take the pick and name it under Done. The scope change for docs-only closes needs no owner word that I found; it adds guard shard time only to PRs that close such a debt. Note on this check: guard rule scratchpad-owner refused one write of mine to a scratchpad file that another agent owns. I used a new file name.
## must_change
- Close the docs-only case in this slice, or queue it as a named step and stop saying the repeat is stopped. Preferred: scope sets checks_guard when the diff deletes, moves out or rewrites a debt whose Retire at base names `hooks/test_guard.py`. Then the shards run and give the proof in about 9 to 14 min (run 51495567938) in place of about 100. Also check that the records-only conditions on the shard jobs do not skip them in that case. This needs its own red-first test in lint/test_ci_scope.py. Read note `debt-retire-selector-not-small` first: it records that a deleted debt file is dropped before the touched-test selector reads it. Reuse the Retire reader in lint/check_debt_retire.py (`retire_text`, `spans`); do not write a second one.
- Drop the ancestor condition, or state in the workflow comment which real failure it stops. See the simpler route.
- Make the new queue test match a real queue run: HEAD_SHA empty and QUEUED_HEAD set. The helper `run_step_script` in lint/test_windows_split.py passes only a non-empty HEAD_SHA, so the test-author must extend it or add a sibling. Only the case "QUEUED_HEAD set, trees differ, equal is true" can be red first. The controls are green on today's script, so do not claim a red run for them.
- Rewrite the record sentence in place; do not only append. After the change, "It judges the PR head" in docs/decisions/debt-close-runs-retire.md is not true for a whole-file guard suite Retire on a queue run. State the exception in that sentence, and give the owner date only to what he approved.
- Update every comment that the change makes false: the two lines above the `debt_proof_tree` step, the comment above DEBT_RETIRE_SHARD_PROVEN, and the comment on TREE_STEP in lint/test_windows_split.py:5258 ("says the merge commit and the PR head hold one tree"). The last one is a test file, so the test-author does it. Keep the step name "Compare the merge commit's tree with the PR head's": lint/test_checks_step_scope.py:2229 pins it.
- Put the skill lesson in step 15 of skills/ci-hygiene/SKILL.md (split the slowest job), not step 20, which is about skipping a push. Add the second half of the lesson: a shard whose steps all skip still reads success, so the proof must also read the scope flag, and a skipped shard must not send the check to a slow serial run.
- Correct the incident facts in any text that lands: run 51524484787 had four red jobs, not three, and two of the four later runs had reds of their own.
# VERDICT stands with changes
## verdict
- stands with changes
## refuted_premises
- FAILS: 'push-skip.py already holds ROLLUP, so point at it' (step 2). The one home of the check name is REQUIRED_CHECK in /home/user/claude-settings/hooks/required_check.py. Its docstring says so, and hooks/guard_merge.py:28 imports it. ROLLUP at actions/push-skip/push-skip.py:67 is a second copy.
- FAILS: 'each job ends with if: failure() && pull_request' (route 1, step 3). Seven wake steps read `!cancelled() && failure() && ...`, on origin/main 25016106e12 and on PR 5623's head f1708daf1fa. The `checks` job is one. The `if` text in step 3 would drop `!cancelled()` from them.
- NOT PROVEN, and the brief forbids the risk: 'no green PR is dropped by mistake', re-run case. The plan says a re-run could not help because a front entry is already gone. The one re-run in its sample was not such a case. PR 5578 went red at 23:01:09Z (run 51457433633), stayed queued until 23:14:30Z, and was re-run twice. Attempt 3 went green at 23:16:31Z, after the removal. Today the three rollup rows sit in one check suite (139041722853), so a newer row can replace an older one. A row posted by API is not a job of the run, so no re-run replaces it. If GitHub counts it, a flaky red in a waiting entry could no longer be re-run to green. I could not find which row GitHub reads.
- FAILS: 'the first red queue run after landing answers both' unknowns. A drop would prove both. No drop would not say whether GitHub ignored the posted check or waits for the whole run. That run also says nothing about the re-run case.
- UNKNOWN, as the plan says: that the queue drops an entry on a red required check while other jobs still run. GitHub's merge queue page gives the removal reasons and no timing. This repo's history cannot show it, because the rollup ends last. I could not read banchi, the pilot queue repo (HTTP 403).
- HOLDS: the rollup waits for every job. PR 5623's layout has 71 needed jobs, 69 with a wake step, and 18 shard or macOS jobs that never start in the queue. There is no matrix and no job-level continue-on-error.
- HOLDS: ruleset 29362865 is ALLGREEN, 6 entries to build, a 360 min check timeout, and one required check pinned to app 15368.
- HOLDS: a red entry behind others waits. PR 5578 shows it.
- HOLDS: an early drop would cancel the red PR's own run. `cancel_deleted_queue_runs` in .github/scripts/cancel_closed_pr_runs.py and `cancel_replaced` in merge/queue_runs.py both cancel an unfinished run whose branch is gone and whose head is not on main. The watch in hooks/ci_wake.py does not count a cancelled run as red (`red_run`), so the session would get only 'dropped', with no job names.
- HOLDS: the gain. My own read of the 100 newest failed merge_group runs of checks.yml gives a median of 17.5 min and a worst of 102.35 min from the first red job to the end of the last other job. The plan has 17.9 and 102.3.
## simpler_route
- No simpler route keeps the whole outcome. Three parts can be smaller.

1. Prove it on a few jobs first. Put the early post in the eight 'Linux: guard mutation test' jobs only, not in 69 jobs. It costs one small PR and answers the unknowns before the wide edit. It gives up the gain on other reds until the second PR.

2. In step 4, tell a red run by its jobs, not by its check rows. Read `actions/runs/<id>/jobs` and keep the run when a job has failed. The cancel workflow already holds `actions: write`, so it needs no `checks: read`. It also keeps the list when the early post itself failed. It gives up nothing.

3. If the re-run risk proves real, post early only when the base commit in the queue branch name is already on main, so only for the front entry. Waiting entries can then be re-run as today. It gives up the gain for an entry that goes red while waiting and then reaches the front.

Routes I checked and drop:
- Do not start late jobs after a red. Only the debt retire check starts after the first red (74 of 100 runs), and skipping it saves about 2 of 1,823 min in total. In the incident it is the long tail: it started at 06:25:43Z, after three reds, and still ran at 07:17Z. That looks like a separate slow or hung job, cause unknown. It needs its own fix, and this plan does not fix it.
- A failing job cancels its own run. It is smaller and needs no `checks: write`, but it loses the other reds, which the brief forbids. Keep it as the fallback, with the owner's word.
- A fan-in job on `if: failure()`. It still waits for all its needs, so it reports no sooner.
## needs_owner_word
- Yes, for step 4 only: may the run of a PR that the queue dropped for its own red finish, and not be cancelled? It narrows his ruling in docs/decisions/ci-speed-no-time-targets.md: 'A replaced merge queue run is cancelled too (owner, 17:40 CST Dec 13 2026: "still act on F though too its valuable"; the delete trigger, 18:34 CST: "good")', and the matching ruling in docs/decisions/run-cancel.md. The plan's recommended answer, let it finish, is right, because without it the session loses the list of other red jobs. The wide change must not land before he answers. The small trial needs his word too if it can cause an early drop before step 4 is in, or it must carry step 4 with it. Tell him also that 69 jobs would gain `checks: write`. I found no ruling against that.
## must_change
- Add a trial before the wide edit: the early post in the eight guard mutation jobs only, with the step 4 exception in the same PR. Go on to the other 61 jobs only after a front entry is seen dropped while its other jobs still run.
- Make the trial tell its causes apart. Read the posted row by REST: its app id (must be 15368), its check suite id, and its time against `removed_from_merge_queue`. Then a missing drop can be explained.
- Settle the re-run case before the wide edit. On a red entry that waits behind others, re-run to green and see whether the posted red still blocks it. If it blocks, or cannot be tested, post only for the front entry (base commit on main). Do not accept 'the PR must be queued again' as the worst case: the brief rules out a new way to drop a green PR.
- Step 2: take the check name from REQUIRED_CHECK in /home/user/claude-settings/hooks/required_check.py, not from ROLLUP in push-skip.py, and add no new equality check. comment.sh already reaches ../../lint from the action folder, so ../../hooks is reachable the same way, in child repos too.
- Step 3: change only the event part of each `if`. Keep `!cancelled()` in the seven steps that have it. Add a test case that a cancelled job posts nothing on a merge_group.
- Step 4: decide 'red' from the run's failed jobs, through the jobs API, not from a posted all-jobs-passed row. Drop the `checks: read` addition. Add a test: the early post failed, a job is red, the front run is kept.
- Update the description in /home/user/claude-settings/actions/ci-done-comment/action.yml. It says the step needs only `pull-requests: write` and only posts a comment. Child repos read it.
- Step 6: write the ci-hygiene lesson only after the trial proves the drop. Until then it would teach child repos an unproven route.
- Name the incident's debt retire job as a separate item. In run 51524484787 it was still in progress at 07:17Z, about 51 min after its step began, so the queue was still held. The early post would hide that cost from the queue and not fix it.
