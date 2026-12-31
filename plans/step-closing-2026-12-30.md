# step-closing: design reports (2026-12-30)

Card 1467 option e (owner, 19:10 CST Dec 30). Where a refuter and a planner disagree, the refuter fixes stand.
Agent reports, not owner words.

## Report: planner, machine side (a887c15e6285462f0)

**Point:** a merge can't prove a step finished, but the author can say so at a moment the tool already controls. Each PR body carries one `Step:` line that says what the merge leaves. `merge N --ready` refuses a PR without a valid line. The merge makes the line true. The page writer's next commit files it on the step. Nobody types `doing` any more.

Read at origin/main `5aa103e079` (stable is the same) and origin/roadmap `6d48c6d41f`. My fetch failed to update some lane refs, not these two. Nothing is built.

## Premises
- P1 [measured] About 101 steps read doing. **Holds:** 103 now. 65 were last touched before Dec 24.
- P2 [notes] 39 have a merged PR and 15 were finished. **Unknown:** I did not re-judge them. By number, 43 doing steps cite a merged PR.
- P3 [read] Decision `step-state-reads-live` exists. **Fails:** it is only a roadmap step, status todo. The decision is `stalled-steps`.
- P4 [read] Decision `stalled-steps` already rules "Nobody types a step's `doing` status". **Holds, but is not built** (lines 24-25). It also owes a guard that refuses a lane PR naming no step. This plan builds both.
- P5 [read] Main already records which step a PR serves. **Fails in practice:**
  - The commit trailer `Step:` has a reader (`skills/roadmap/build.py:552`), but only 2 of the 103 doing steps have one.
  - 75 of 1,781 PRs merged in December used a step id as their branch.
  - `live_file.py` never writes the `landedPulls` list the build expects.
- P6 [read] The merge tool always runs after a merge. **Fails:** the queue merges on GitHub, and `confirm_merged` runs only if someone reruns `--confirm`. So `after_landed` is the wrong place to close.
- P7 [ruling] Triage is the only writer of the roadmap (owner, 2026-10-28, decision `session-tiers`). **Holds.** This rules out a CI job that writes steps.
- P8 [read] Closing at merge has a precedent. **Holds:** ruling `own-ruled-entries-close-when-record-lands-a` (owner, Dec 6) closes a ruling when its record PR merges.

**Simpler route:** lane `status-file-build` (unmerged) already adds a hook to both page writers' commits. Use that hook, with no new workflow or process.

## The design
**The fact** is one or more lines in the PR body:

| Line | After the merge the step reads |
|---|---|
| `Step: <id> done: <check that proves it>` | `done` |
| `Step: <id> trial: <what to run>` | `todo`, next act "run the trial" |
| `Step: <id> owner: <page item id>, closes on <option>` | `blocked` on that item |
| `Step: <id> left: <the part left>` | `todo`, next act is that part |
| `Step: none: <why>` | nothing |

**Hook 1, where it is written:** `draft_step`, `merge/merge_ready_pass.py:680`, just after the head-config refusal (line 706).
- It refuses a missing or malformed line, an unknown step, `none` when the branch or the step's `pr` field names a step, and `done` on an umbrella with open parts.
- It prints open steps whose text cites this PR, but does not refuse on those. Such cites are often incidental: 142 of 959 recent merges.
- If the step still has a wait from an earlier PR, `done` must say `covers #N`. This stops two parallel PRs closing each other's leftovers.
- An unreadable roadmap prints unknown and does not refuse. A repo with no roadmap skips the check.
- The remedy is a body edit, so no push and no new draft run.
- An integration PR must carry its members' lines.

**Truth check:** the reviewer compares each line with the step's text and its `done_check`. A false `done` is a finding. This adds no model call.

**Hook 2, what closes it:** a new function `settle` in `skills/roadmap/build.py`. It runs inside the commit that `export_page.py` `commit_copies` (1364) and `store_write.py` `commit` (373) already make, before the status file is built.
- It reads merged PRs changed since a saved mark, by extending the REST reader `open_pulls_rest` (1752).
- It writes `status`, `waits`, `closedBy` and the phrase `Done check green on main: #N` on the step.
- A failed read changes nothing and leaves the mark, so the next run catches up.
- A merged PR that names a step but has no valid line never closes it. It is listed as "landed, not said what is left".
- A merged revert reopens the step that the reverted PR closed.

**`doing` becomes derived:** an open PR naming the step, or a step lease newer than its last merge. The lease age matters because lanes can leave leases behind (debt `lane-lease-never-given-back`). The record branch's pre-commit then refuses a typed `doing`.

## The four unfinished kinds
- **Trial:** whoever runs it edits the merged PR's line to `done: <trial and result>`. The edit moves the PR's update time, so `settle` sees it with no extra read. Feel-fixes keep `deviceCheck`.
- **Owner:** when the page item closes on the named option, that same commit closes the step. Any other answer sets it to `todo` with the answer as next act. A deleted item never counts as yes.
- **Part left:** the step returns to the ready list with the leftover as its next act.
- **Umbrella:** a new `parts` list of step ids. It closes when every part is done and it has no wait of its own.

## Cost
- Each ready: one fetch and one search of the step files.
- Each page commit: usually one GitHub call. The record branch took 516 commits since Dec 24.
- No timer, new process, log or per-tool-call work. A test pins these counts.
- Filing waits for the next page write. Until then the live Status tab (lane `status-live-build`) should show "landed, not filed".

## Order of work
Tests come first (practices P2 red first, P3 named cause, P11 allowed cases, P12 remold).
1. **Record.** Rewrite `stalled-steps` in place, `skills/roadmap/SKILL.md:150-170` and the glossary rows. Fold step `step-state-reads-live` into this work. Check: record lints pass.
2. **Line reader and `settle`.** Files: `build.py`, `test_derived_status.py`. Check: one red case each for the five lines, the revert, the parallel PRs, the failed read and the old lease.
3. **Page-writer hook.** Files: `export_page.py`, `store_write.py` and their tests. It waits for `status-file-build` to merge. Check: one write yields one commit holding both the step and the status file.
4. **Ready refusal.** Files: `merge_ready_pass.py`, `test_merge_ready_pass.py`, the PR template, `brief.md`, `agents/reviewer.md`. It lands after 2 and 3. Check: each refusal goes red, and `none` and a no-roadmap repo pass. Merges follow M3.
5. **Backlog, then the ban on typed `doing`.** Check: the build's `status drift` row reads 0.

## Backlog
- **No merged PR cited (60 of 103):** script only. Keep `doing` where an open PR or fresh lease holds the step, else `todo` with its note kept.
- **Merged PR cited (43):** read-only agents judge each one into the same five answers, citing the commit. A second agent tries to refute every `done`. Triage files them with that evidence, never in bulk.
- The Nov 19 sweep did not last because nothing changed at the source. Run this one after act 4, so the pile cannot refill.

## Risks
- **A wrong `done` that the reviewer misses.** This is the main one left. The step keeps `closedBy`, so it can be traced and reopened.
- **`Step: none` used out of habit.** The step then reads `todo`, not `doing`, so finished work could be started again. The prior-work search is the backstop.
- **Unknown:** whether a cloud session may edit a merged PR's body, and whether every page writer has a GitHub token. Test both before act 2.

## Rejected
- **CI job on PR close:** instant, but a second roadmap writer (P7).
- **Commit trailer only:** correcting one needs a push and a new draft run.
- **Closing on any merge:** wrong for 24 of the 39 in the brief's count.

## Input Needed
Card 1467 should be rewritten around this design. Two points need his yes:
1. **Every PR must carry a `Step:` line, `none` allowed.** Recommended: yes. December ran at about 60 merges a day, one line each.
2. **A script may close a step.** Departs from: `skills/roadmap/SKILL.md:153`, "It never closes a step: triage closes it". Recommended: yes, only on a `done` line, a named owner option, or all parts done.

**Next:** send this to refuters. The weakest points are the `covers #N` rule, and closing at the next page write instead of at the merge.

## Report: planner, filing side (a4c06919e88e7a9a6)

**Plan: a step is one mergeable piece of work. Its merge closes it, and what is left becomes a new step.**

"Doing" is no longer stored. The page works it out.
Read at origin/main 5aa103e079 and origin/roadmap 6d48c6d41f. Counts come from the roadmap checkout, which differs from that tip by 2 files. Nothing was changed.

## Premises

- P1 [measured] Steps are stale. **Holds.** 103 read `doing`, of 3,559 steps. 2,013 more read `todo` or `ready`.
- P2 [notes] Only 15 of 39 `doing` steps with a merged PR were finished. **Unknown**; I did not re-sort them. It fits the cause: steps have no finish line. No step file has a `done_check` field, though `brief_from_step.py:13` reads one.
- P3 [assumed] Steps need a stored `doing`. **Fails.** The owner ruled on Nov 11 that nobody types it (`docs/decisions/stalled-steps.md`, The ruling). That record says the build that sets it is "owed, not built".
- P4 [assumed] A merged PR can be matched to its step. **Fails today.** Of 1,781 PR merges since Dec 1, 74 came from a branch named after a step. Since Nov 20, `Step:` trailers name only 17 distinct ids.
- P5 [assumed] Triage's publish can do the closing. **Fails.** `waiting/status.json` was last committed on Dec 28, and its `landedPulls` is null. Closing must not depend on a session remembering.
- P6 [read] A sweep fixes it. **Fails.** The Nov 18 sweep closed 44 steps (step `stale-doing-steps-audit`), and the pile came back.

**Simpler route:** `pages.yml` already runs on each push to main and writes to another branch. The closing can be a second job there. It needs no timer, hook or session.

## The design

1. **What a step is.** One result that one PR can finish, with a required `done_check` sentence. An umbrella is not a step; its text goes to a file in `plans/`.
2. **Three stored statuses:** `todo`, `done`, `dropped`.
   - "Being worked" is computed from a live step lease or an open PR that names the step.
   - "Waiting" is computed from the existing `blockedBy` or `paused` fields.
   - A lane that dies leaves the step at `todo`, so nothing has to be corrected.
3. **Two lines in each PR body:**
   - `Step: <id>` (repeatable) or `Step: none`
   - `Left: none` or `Left: <slug> -- <what is left> [-- waits: owner|trial]`
4. **The merge closes the step.** The job sets it `done` with the PR number and files each `Left:` line as a new `todo` step. A trial or an owner wait is therefore its own step.
5. **The reviewer answers one question:** does this diff meet the `done_check`, and is everything else under `Left:`? The judging happens while the work is fresh.

Not every PR needs a step, which keeps the consultant's pick against one step per open PR (`consultant-no-step-per-open-pr`).

## Acts, in order

1. **Record.** Rewrite `docs/decisions/stalled-steps.md` in place. Update the step rows in `GLOSSARY.md` (112-120), `skills/roadmap/SKILL.md`, and the "only triage closes" lines in `operating-model.md` (37, 186).
   - Check: the records checks pass.
2. **Computed state.** `skills/roadmap/build.py` computes the shown state and accepts old and new statuses during the change. `idle_lanes` (2474) reads the lease instead of `doing`. Both page templates follow.
   - Check: a leased step reads "being worked"; once the lease ends it reads `todo`.
3. **PR lines.** Add them to `.github/pull_request_template.md` and the lane brief. Check them in the action that `pr-body-records.yml` already runs, so there is no new workflow. It refuses:
   - a missing line
   - an unknown step id
   - `Step: none` on a branch named after a step
   - Check: one red case for each, plus a green control.
4. **Closing job.** Add it to `pages.yml`, with one script.
   - It stores the last main commit it handled, so a failed run is caught up by the next one.
   - It retries when triage pushes at the same time.
   - Check: a repeat run changes nothing; a missed run is caught up; two PRs in one push both close; an unreadable PR closes nothing and does not move the stored commit.
5. **Filing check.** `roadmap/build.py --check-staged` refuses a new step with no `done_check`, or with a retired status.
   - Check: a staged bad step is refused.
6. **Migrate** (below).
7. **Delete.** Remove the stalled-step code in `build.py`, the step half of `triage_hold` (`lint/report_guard.py:5497`), the "todo step with an open PR" red line and the hand-status drift row. Keep the stalled waiting-item check. Trim `STEP_OPEN` and `STEP_CLOSED` (`hooks/override.py:1305`).
   - Check: each removed case has proof that its outcome is still covered.

Test practices used: P2 and P3 (a real red first, for the named cause), P8 (real step files as fixtures), P9 (proof before deleting a test), P12 (remold existing cases). Merge practices used: M3 (clean, green head) and M7 (one file per record).

## Migration

- **By script:**
  - 365 `ready`, 2 `open` and 1 `parked` become `todo`.
  - 84 `folded` and 6 `done-obsolete` become `dropped`, with their notes kept.
  - 127 `blocked` become `todo` and keep their wait. 96 of them have an empty `blockedBy`, so the script writes a `paused` reason from the note.
- **By agents, once:** the 103 `doing` steps.
  - Finished ones become `done`, with proof.
  - Others are rewritten to only what is left, with a `done_check`, and become `todo`.
  - A second agent tries to refute each `done`.
  - This is a one-time cutover. The merge job is what stops the pile returning.
- **Not swept:** the other `todo` steps. Each gets its `done_check` when a lane picks it up. Some may already be finished; that count is unknown.

## What it breaks

- Work that needs several PRs becomes a chain of steps.
- Open PRs need the two lines before they can be marked ready.
- A relayed yes ends when its step closes, so leftover work needs a new one. No open step carries one today.
- The job covers this repo's PRs only. The few steps that name another repo still close by hand.

## Risks

- An agent can write `Left: none` falsely. The reviewer question is the only protection.
- An agent can write `Step: none` on a branch with another name. The check cannot see that, so the step stays `todo`. The lane brief should print the exact line.
- A reverted PR does not reopen its step. The revert PR carries a `Left:` line for the redo.

## Cost

One more short Linux job per push to main (958 PR merges since Dec 20; run time unmeasured). It makes one PR read per merge, and one commit to `roadmap` only when a step changes. It adds no tool-call hook, timer, log or long-lived process.

## Input needed

**May the merge job close steps and file their leftovers?**
Departs from: only triage writes or closes a step (`operating-model.md:37`).
- **a (recommended): yes, only from the two PR lines.** Gain: closing needs no session. Lose: triage no longer sees each close first.
- **b: triage runs the same script at its next roadmap write.** Gain: one writer stays. Lose: steps go stale whenever triage is quiet, as the page has since Dec 28.

Acts 1, 3, 4, 6 and 7 wait for this answer. Acts 2 and 5 do not.

## Report: refuter, machine side (a077e62c0ed3db3fc)

**Verdict: revise.** The core idea holds: the lane says what its merge leaves, in the PR body, checked at `merge N --ready`. Five parts fail or are missing, and a smaller version reaches the same outcome.

I read origin/main `5aa103e079`, origin/roadmap `44c65c1b39` and the unmerged `origin/lane/status-file-build`. I ran no tests. The input had no extra parts.

## Premises
| Premise | Mark | Evidence |
|---|---|---|
| About 101 steps read doing | holds | I count 103. |
| `stalled-steps` already bans a typed `doing`, and it is not built | holds | `docs/decisions/stalled-steps.md`, The ruling and Mechanisms |
| One writer for the roadmap | holds, wrong cite | The 2026-10-28 ruling was replaced on 2026-11-24 by "one holder per repo" (`docs/decisions/session-tiers.md:49`). It still rules out a CI writer. |
| **The ready check makes a PR name its step** | **fails** | See 1. |
| **A lane can write `owner: <page item id>` at ready** | **fails** | See 2. |
| **One commit can hold both the step and the status file** | **fails as designed** | See 3. |
| **`status drift` reads 0 when the work is done** | **fails** | See 4. |
| A step waiting on a trial can sit at `todo` | fails | See 5. |
| 15 of 39 were finished; a cloud session can edit a merged PR's body; every page writer has a token | unknown | The plan says so too. I did not check them. |

## What must change
1. **The missing link is step to PR, and the plan does not fix it.**
   - `none` is refused only when the branch or the step's `pr` field names a step.
   - Of 1,781 December merges, 74 had a step id as the branch name. Even among the 382 `lane/` branches, only 47 did.
   - So about 96% can pass with `Step: none: <any words>`, unless a step's `pr` field names them. I did not count those.
   - The plan lists this as a habit risk. It is the main hole.
   - Fix it at lane start. The brief template already sets the branch to `lane/{{slug}}` (`skills/project-ops/templates/brief.md:5`), and `brief_from_step.py` already knows the step. Have the brief carry the exact `Step: <id>` line. Refuse `none` on any `lane/` branch, or require a filed step there.

2. **The `owner:` line names an id that does not exist yet.**
   - The page writer creates the item from the lane's report, and lanes are told never to write one (`skills/waiting-page/SKILL.md:374`).
   - The link already exists the other way: each item's `home` names its step. Close from `home` and drop the id from the PR line.

3. **The status file would lag one commit behind.**
   - Both writers build it from the tip that exists before the commit: `build_status(top, branch, "HEAD", held)` in `export_page.py`, and `tip` in `store_write.py:255-260` on the lane.
   - Step changes made by `settle` in that same commit are not in that tree. The plan needs an act that builds from the new tree.
   - The cost is understated. The lane's own docstring puts a rebuild at about 11 s, and each settled step triggers one.
   - `commit_copies` also returns early when the copy is clean (`export_page.py`, `if not wheres: return True`). `settle` must run before that check, or a quiet page never settles.

4. **Existing code still reads any merged proof as done.**
   - `status_drift` derives `done` for any step with a `Step:` trailer or a `landedPulls` row (`skills/roadmap/build.py:2788`).
   - A trial or part-left step with either proof would show drift for good, so act 5's check cannot reach 0. The plan must change `status_drift` and name it.
   - The plan also never says where derived `doing` lives. If `settle` writes it to the step file, `export_page.py`'s `git commit` runs the pre-commit that refuses `doing`. If it does not, every reader of the stored status must change: `build.py:2005`, `2202`, `2419`, `2538`, `2808`; `merge/merge_lost_work.py:238`; `skills/waiting-page/page.html:7278`.

5. **`trial` as `todo` invites a second build of finished work.**
   - `ready_steps` lists each `todo` step in phase `now` with no lane (`build.py:2136-2160`). It skips landed steps only by trailer or `landedPulls`, not by the new body line.
   - Use `blocked` with the reason, or the existing `deviceCheck` row "landed, waiting for a device trial".

## Simpler route
Keep three lines, not five: `done: <check>`, `left: <what remains, who holds it>` and `none: <why>`.
- **Trial and owner** become `left`. The step reads `blocked` with that text. It closes when the page item homed to it closes on the option that finishes it, or when the page writer files the trial result.
- **This drops** the item id, editing a merged PR's body to record a trial, and the unknown about cloud body edits. Each such edit also starts a `pr-body-records` CI run (`.github/workflows/pr-body-records.yml:11`), which the plan's cost omits.
- **Umbrella** still needs the `parts` list.
- **It gives up** automatic closing of a trial that has no page item. The page writer closes that one by hand.

Keep `covers #N`, or a plainer rule: `done` is refused while another open PR names the same step. The second needs no new syntax, but it misses a leftover from a PR that already merged.

## Other gaps
- **Steps for other repos.** About 7 steps name a child repo. `settle` as described reads one repo's PRs. Say these are out of scope, or read each repo.
- **The saved mark has no home.** Name its file on the record branch, and say what happens when two writers race. `store_write.py` rebuilds its commit on each lost push, so the GitHub read should sit outside that retry.
- **Closing is not at the moment of merge.** The brief asked for that. The plan admits it closes at the next page write. The "landed, not filed" view depends on a second unmerged lane, `status-live-build`, so make that lane a stated prerequisite.

## Not needed
Reopening a step on a merged revert has no incident cited. Leave it out of the first build and list it as a note.

## Input Needed
The two asks to the owner are right: a line on every PR, and a script that may close a step. Put them to him after points 1 to 5 are fixed, since point 1 changes what the first ask means.

## Report: refuter, filing side (afd42ca07a805b9b7)

**Verdict: revise.** The core idea holds: a step ends at a merge, and what is left becomes a new step. Two premises fail and one is overstated. The "being worked" half, as designed, would create a new pile of false states.

Read at origin/main 5aa103e079 and origin/roadmap 44c65c1b39. Step statuses come from the roadmap checkout, which may be a few files behind that tip.

## Premises

1. **"A lane that dies leaves the step at `todo`, so nothing has to be corrected": fails.**
   - A step lease does not end when its lane dies. Only the lane gives it back, or the owner lifts it (`docs/decisions/lease.md`, "Only the lane gives a step lease back").
   - A merge gives back only a lease marked `by: code`, and no code takes step leases yet (same record, "Not built").
   - Debt `lane-lease-never-given-back` already records this gap.
   - Measured now: 38 step leases are live on origin. 16 of them sit on steps already `done`, and only 9 on `doing` steps.
   - "Being worked = live lease" therefore moves the staleness from the status to the lease. The plan never mentions this.

2. **Act 3 can put the check in the action `pr-body-records.yml` runs: fails.**
   - That action is `actions/claude-md-cites`, which is shared. Child repos call it (`docs/decisions/child-cites-not-copies.md:35`).
   - "It refuses a missing line" would turn child repos' pull requests red, once they take that version. The plan says the job covers this repo only.
   - The "unknown step id" check also needs `origin/roadmap`. The plan names no fetch or read of that branch.

3. **P6, "the sweep closed 44 and the pile came back": not shown.**
   - The Nov 18 audit covered 303 `doing` steps. It closed 44, set 3 to `todo` and left 256 waiting (`plans/step-audit-2026-11-18.md`; step `stale-doing-steps-audit`).
   - That sweep was partial, and the count is now 103. The record does not prove that a sweep cannot hold. It also does not prove that one can.

4. **P2, "steps have no finish line": partly holds.**
   - No step has a `done_check` field. But 248 steps carry a "Done check:" line in their text, and `build.py:302` (`DONE_CHECK_SINCE`) already judges it at close.
   - Only 1 of the 103 `doing` steps has such text, so the cause is plausible. The plan must say what happens to the old line, or there are two finish lines.

5. **Hold:** 103 steps read `doing`. There are 17 distinct `Step:` trailers since Nov 20. Setting `doing` from live pull requests is ruled but not built (`stalled-steps.md`).

6. **Unknown:** 15 of 39 finished. I did not re-sort them.

## Gaps

- **A failed closing job is silent.** `pages` is in `ignoreChecks` (`.github/stamp.json:101-105`), so no merge reader reports a red run. "The next run catches up" covers one failure, not a lasting one. The page must show the last main commit the job handled, and how far behind it is.
- **`Step:` would have two homes.** A `Step: <id>` commit trailer already exists, with a reader (`step_trailers`, `skills/roadmap/build.py:552`; `skills/roadmap/SKILL.md:150`). The plan adds a pull request body line with the same name and never retires or reuses the trailer.
- **Batch pull requests are missing.** An integration pull request carries several lanes, and the member pull requests are closed, not merged (`close_members_landed`, `merge/merge.py:1817`). Their `Step:` and `Left:` lines are lost unless the job reads each member, or the batch body copies them.
- **A record is missing from act 1.** `records-index-at-merge` and the header of `pages.yml` say that job writes no other branch.
- **The input question understates the departure.** "Only triage writes steps" is the owner's own ruling (2026-12-06 17:48 CST, `operating-model.md:29`), not only the text at line 37. Quote it in the question.
- **Not needed for the outcome:** moving the `ready`, `open`, `parked`, `folded`, `done-obsolete` and `blocked` steps to new statuses. That is 585 step files, plus the readers. The staleness is in the 103 `doing` steps. Split it out as a later clean-up.

## Simpler route

It keeps the outcome with fewer acts:

1. "Being worked" means an open pull request names the step. Do not use the lease. This is what the owner already agreed ("agreed on p", 2026-11-11 16:44 CST). It gives up showing a lane that has no pull request yet. To show that too, first make the merge or the close job end the lease, which changes the ruling "Only the lane gives it back".
2. Reuse the existing `Step:` name and its reader, and add only `Left:`. If both stay commit trailers, the job reads main's git log and needs no pull request read, and batches work because the lane commits are in the log. It gives up editing the lines without a push. If they go in the body instead, retire the trailer in the same change.
3. Close and file from those lines in the job on push to main, as the plan says.
4. Put the check in a script that only this repo's workflow calls, not in the shared action.
5. Judge the 103 `doing` steps once. Leave the other statuses alone.

The owner's question (may the job close and file steps) still stands, and option a is still the right lean.
