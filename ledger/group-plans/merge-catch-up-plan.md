# Remove the catch-up loop: plan (Opus, 22:47 CST Nov 28)

## Task brief (word for word)
Task: plan how swlshiv/claude-settings stops paying the "catch up with main, then prove again" loop before each merge, and say what role GitHub's merge queue plays in that. Read only; make no git fetch or other write.

The owner's challenge (typed by him, 22:25 to 22:27 CST Nov 28), which this plan must answer directly:
- "I was sold heavily on how it would be a game changer for this repo so your findings now are extremely underwhelming to the point where I'm unsure if you processed this correclty"
- On "a PR does not have to be current with main; the queue builds the combined tree itself": "Isn't this the biggest savings hten cuz currently PRs need to bring main in and then run their lint and usch right? I feel like this might be the huge unlock?"
- On parallel landing: "testing in parallel might also mean less load on my device then no? especially if/when CI becomes improved on speed/time?"
- On lane time not measured: "yeah i feel like this is not being accounted for?"
- Earlier, 20:29 CST: batching and the queue go forward together ("wasn't the goal kinda both?"). 22:22 CST: the `stable` branch exists (sessions install from it; it moves only on a green main).
- His outcome: "cheap, fast, efficient, accurate, effective merging".

Read first, in /Users/shivinate/Developer/claude-settings-group-plans/:
- merge-catch-up-measures.md: the new measures. 86% of 80 recent merged PRs caught up with main at least once (median 2 times; 29 PRs 3 or more); median 324 min from ready to merge with a catch-up against 66 without; median 125 min from the last catch-up to merge; median 22 CI runs per PR among the heaviest 15. Transcripts show the merge tool's own `--ready` step merges main in and the ready mark starts a full run.
- merge-queue-stage2-plan.md: the stage 2 plan, both refuter verdicts, the owner's stable note. That plan and its refuter priced one run per merge and never counted the catch-up loop or lane time; treat their cost conclusions as unproven.
- merge-queue-probes.md: every probe fact (1 to 9, C1 to C4).
- merge-queue-plan-3.md for the earlier job-minute measures.
Then the code on the local origin/main ref of /Users/shivinate/Developer/claude-settings (use `git show origin/main:<path>` and `git grep ... origin/main`): merge/merge.py (`--ready`, `holds_base`, the main merge at ready, `confirm`, the first-proof setting, `relayed_head_holds`), docs/decisions/merge-needs-current-base.md, draft-until-reviewed.md, standing-merge-grant.md, push-skip-on-proven-tree.md, .github/workflows/checks.yml and stable.yml, bin/ci-job (lane lint), skills/ci-hygiene/SKILL.md merge steps.

Find out and state, with sources:
1. Exactly why a PR catches up today: which step merges main (the tool at `--ready`, the tool at `--confirm`, a lane by hand, a conflict), which rule or record demands it, and what each catch-up then costs (a local lint run on the owner's Mac, a full CI run, a draft return, a new review or fix check).
2. From the measures and the code, an estimate of the share of catch-ups that are forced by the tool on a clean merge against those forced by a real textual conflict. If it cannot be told from what exists, give the one bounded command or probe that would measure it.
3. What the merge queue removes of that cost, what it does not (real conflicts; the records-page heal that 76 of 218 main commits touch), and what a change to the merge tool alone could remove without a queue (for example: never merge main at ready when the merge is clean; prove once; rely on `stable` and main's own run).

Then give 2 or 3 routes, each with: what changes (files, symbols), what a PR's life looks like from ready to main (steps, runs, where they run: the owner's Mac or GitHub), expected catch-ups and runs per PR against today's measured numbers, load on the owner's Mac, which standing rulings it departs from (each with a Departs-from line and what protects that ruling's outcome afterwards), how tournament batching fits, how local and cloud sessions do it alike, and its rollback. One route must be "the queue for every PR" priced with the catch-up loop counted; one must be "fix the catch-up loop in the merge tool, no queue"; a third may combine them.

Recommend one route, with the smallest first slice that can be turned on and measured for a day, the measure that would prove it worked (catch-ups per PR, minutes ready to merge, CI runs per PR, local lint runs), and the lanes in order with their collisions (branch batch-verdict on merge/merge.py; PR 4037 checks-needs-cut on checks.yml).

End with the questions that need the owner, in his form (Goal; Problem with its stake; Based on; Departs from; options each with Gain and Lose; a recommendation), only where a ruling changes; mark none blocking.

Premises: mark each measured, read, ruling or assumed, with its source. Report cap 90 lines.

## Plan (word for word)
The merge loop is real, and the earlier plans missed it. You were right on that: they priced one CI run per merge and never counted the merges of main into a branch, which the repo calls "main-ins" and the brief calls catch-ups. But 85% of main-ins are clean, and the merge tool makes most of them on purpose. The tool already merges a clean head that lacks main's tip, and GitHub's PR run already tests the PR merged with main. So a small change to the merge tool removes about 4 of every 5 main-ins without GitHub's merge queue. The queue would add only three things on top: the combined tree tested before main moves, no need for a lane-lint run on your Mac as the merge proof, and cheaper fix pushes. One correction: most main-ins ride on a run that happens anyway. The larger time cost is fixes pushed after ready, and neither route removes those.

**Premises** (origin/main 34501e1aed; my measures replay the audit's own TSV files in the scratchpad)
- P1 [measured] 69 of 80 PRs had a main-in; median 324 against 66 min from ready to merge (merge-catch-up-measures.md). Holds, but confounded: long-lived PRs collect main-ins.
- P2 [measured, mine] 148 unique main-in commits. 125 are clean (85%; one of them conflicts on docs/records.md only, which the tool counts as a page rebuild) and 23 conflict (16%), by `git merge-tree --write-tree` of each commit's parents. 14 of the 115 commits with the tool's message (`base_merge_message`, merge.py:5956) conflict, so sessions reuse that message by hand, and the message cannot tell tool from hand.
- P3 [measured, mine] 138 main-ins on 67 PRs, leaving out batch PR 3993:
  - 83 before the first ready (63 clean): mostly `--ready`'s own main-in, whose ready run happens anyway.
  - 50 after a return to draft (49 clean).
  - 5 while the PR was ready.
  - 0 in the 15 min before a merge, so the main-in inside `confirm`'s page heal is rare.
- P4 [measured, mine] 43 returns to draft: 34 carried a lane fix (30 of them also a main-in), and 9 carried only a main-in. The pure "main moved, prove again" re-runs are about 14 (9 + 5).
- P5 [read] M3 (a PR merges when its head merges cleanly with main's tip) is live: `holds_base` (merge.py:2644-2670) passes a clean head that lacks the tip, and `confirm` prints "The green run stands" (merge.py:6260-6264).
- P6 [read] None of the 47 checkouts in checks.yml sets `ref:`, so a PR run tests the merge ref, refs/pull/N/merge. That this is GitHub's default comes from its docs, not a probe.
- P7 [read] The tool makes the main-ins:
  - `--ready` (draft_step, merge.py:6011-6014; commit 59ed0afac0, "Only --ready merges main into a draft", Nov 15).
  - lane lint pushes a merge commit M of main into the branch on any PR, draft or ready, that lacks the tip (merge.py:4451-4476, push at 4568-4570).
  - the page heal in `confirm` (heal_page, merge.py:6169-6181).
- P8 [read] Each push to a ready PR starts a full run and cancels the one running (checks.yml:7, 29-31). A ready PR takes no push; it returns to draft first (standing grant "Main merge into handed-in branches").
- P9 [ruling] Rule d, owner 14:20 CST Nov 17: "the merge tool does one main-in at merge time" (merge-needs-current-base.md:24). PR 3481 (lane lint reads main's tip) merged Nov 20 and PR 3552 (lane lint pushes the merge) merged Nov 22. FAILS as written: merge-needs-current-base.md:26 and SKILL.md:162-163 still say ruling `own-923-c-ready-lanes-bring-main-in` (ready lanes bring main in after each merge) stands.
- P10 [ruling] The accepted gap (merge-needs-current-base.md:22): a lane and main's new commits are not run together before the merge; main's run is the check. Q5 v (no-merge-onto-red-main.md) holds too.
- P11 [read] `stable` moves only on a green push or schedule run (stable.yml:3-6, 25-29).
- P12 [read] push-skip skips main's run only when the merged tree equals a proven PR head tree (push-skip-on-proven-tree.md:11-13).
- P13 [read] No CI check proves the records page; the tool is its only keeper (records_proof, merge.py:2586). [measured] 76 of 218 commits on main since Nov 21 touch docs/records.md.
- P14 [measured] Probes 1-9 and C1-C4 (merge-queue-probes.md):
  - REST merge answers 405 under a queue.
  - GraphQL enqueue works locally only; a cloud session gets 403.
  - Cloud joins the queue through the GitHub MCP auto-merge call.
  - One group run per entry.
  - A push to a queued branch is refused.
- P15 [measured] A lane lint takes 8-10 min at idle and 30-120 min under load (draft-until-reviewed.md). A PR run takes 39.9 min median, 271 job-min mean (plan 3 P8).
- P16 [unknown] What fills the 125 min median from the last main-in to merge: CI, lint, the load brake, or an idle lane.

**1. Why a PR has a main-in today, and what each costs**
- `--ready`: on a clean merge, the tool merges main in, rebuilds the page and runs the 17 ready checks on your Mac (stamp.json readyChecks), then marks the PR ready. That starts a full GitHub run. Each return to draft repeats all of it.
- Lane lint: it pushes M after a PASS, which cancels the running ready run and starts a new one. The lint already reads the merge with the tip (merge.py:4480-4486), so the push adds nothing to the test.
- Conflict, by hand (SKILL.md:137-150): return to draft, merge, a fix verifier (Sonnet), a review log, a lane lint and a new ready. That is lane time the earlier plans did not count. Agent minutes per main-in are unmeasured; `pace_numbers.py` over the transcripts measures them.
- Stale text (P9): lanes may still bring main in by hand after each merge.

**2. Clean against conflict:** 85% against 16% (P2). Splitting the clean ones between `--ready` and lint M needs one probe: match each main-in sha against the PR's lane-lint comments (REST issue comments) and its ready event.

**3. What each fix removes**
- GitHub's merge queue removes the clean main-ins and their re-proofs. It keeps the conflicts (16%), and it cannot heal the records page inside a group, so PRs that both touch the page would conflict there and be removed from the queue (unmeasured). It frees the Mac only if lane lint stops being a merge proof.
- A tool change alone removes the same clean main-ins: no main-in at `--ready`, no pushed M. The one main-in left is the merge itself, plus the page heal in `confirm`.

**Routes**
- **A. GitHub merge queue for every PR.**
  - What changes: stage-2 lanes A1 (checks.yml group run), A2 (fast PR run), B (ruleset), C (merge tool joins the queue), D (guard), H (merged wake), I (re-fold an ejected batch), E (records). Plus a new records-page design.
  - A PR's life: `--ready` with no main-in → fast PR run on GitHub → `confirm` joins the queue (GraphQL locally, MCP in the cloud) → full group run on GitHub → GitHub merges → `stable` moves (needs the A1 change).
  - Main-ins drop to about 0.34 per PR plus page conflicts in the queue. One group run per PR, plus 1-2 rebuilds behind a red at build count 5. Fix pushes run only the fast set. The Mac may drop lane lint.
  - Cost: about 30-40 min more to main per PR, and two transports (GraphQL locally, MCP in the cloud, where a fix cannot jump the queue).
  - Departs from: `own-all-jobs-passed-removed`, `own-merge-on-lint-pass`, Q5 v, ruling r's admin bypass, `records-index-at-merge` (the heal at merge), and local/cloud parity. Protected afterwards by: a tested main, a jump for the fix, and the turn-off.
  - Batching: fold before the queue; a red integration PR ejects all its members.
  - Rollback: delete the ruleset, then disarm each armed PR.
- **B. Fix the loop in the merge tool, no queue.**
  - What changes:
    - merge.py `draft_step`: no main-in on a clean merge. The ready checks read the merged tree in a worktree that is not pushed, as `open_merge_worktree` already does for other bases (merge.py:5908, 5998). Conflicts still stop the step.
    - `lane_lint`: no pushed M.
    - Records: merge-needs-current-base.md:24-26, SKILL.md:68 and 159-163.
  - A PR's life: `--ready` (ready checks on your Mac, once) → PR run on the merge ref (GitHub) alongside one lane lint (Mac) → `confirm`, which heals the page if needed → REST merge → main's push run on GitHub (collapses under bursts) → `stable`.
  - Expected: main-ins per PR from a mean of 2.06 to about 0.34 (conflicts only). About 14 full re-runs per 67 PRs removed, about 55 job-min per PR. Up to 63 lint re-runs before ready removed (their count is unmeasured). Minutes saved: unknown, at most the 125 min re-proof wait for those about 14.
  - Moved to GitHub: push-skip skips less, so main runs scoped Linux suites more often, and `stable` waits on them. Measure time to `stable`.
  - Departs from: the built form of rule d (PR 3552's pushed M, and commit 59ed0afac0's main-in at `--ready`). It keeps rule d's words. Protected by: `holds_base` at ready and at `confirm`, the merge-ref PR run, main's run, and `stable`.
  - Batching: unchanged (`batch_verdict`; lint already skips M for integration PRs, merge.py:4454-4455).
  - Local and cloud: the same git and REST in both.
  - Rollback: one revert PR.
- **C. B now, then the queue for integration PRs only** (refuter's option d), with lone PRs still merging by REST under the PR-only bypass.
  - Departs from `own-all-jobs-passed-removed` only.
  - Needs one probe first: does a cloud REST merge carry the bypass?

**Recommendation: B, then decide C on the measures.**
- First slice, one lane `ready-no-clean-main-in`:
  - Files: merge.py (`draft_step` and `lane_lint` only).
  - Tests: re-point `DraftReady` (test_merge.py:29540) and `MergedLintTree` (test_lane_lint.py:6563) red then green, through `bin/red-run` (test-practices P2, P3, P11). Merge practice M3 is kept.
  - It changes program logic, so it gets a reviewer.
  - Proof: `verdict pytest merge/test_merge.py merge/test_lane_lint.py`.
- Day-one measures (rerun the audit by REST on PRs merged after the switch):
  - main-ins per PR and after-ready main-ins (target: conflicts only)
  - full ready runs per PR
  - lane-lint comments per PR
  - minutes from ready to merge, and from merge to `stable`
  - main push runs not skipped, and how many went red.
- Lanes, in order:
  1. `ready-no-clean-main-in`. It can run beside branch batch-verdict: that branch edits merge.py 44, 191 and 3364-3460, so the only shared files are test_merge.py and test_lane_lint.py, and the second to land merges main.
  2. `rule-d-records`, after Q1. It files an owner ruling, so it gets a reviewer; proof `verdict merge --lane-lint <pr>`.
  3. The route C lanes only on Q3: A1 after PR 4037 (checks-needs-cut, which edits the same checks.yml rules), then B, then C after batch-verdict.

**Deviations:** `--write-tree` wrote merge objects into scratchpad/mtobj, not into the repo. The guard refused one compound command; I split it into plain commands and used no override. No fetch.

**Input Needed** (none blocking; lane 1 builds meanwhile)
- **Q1. Retire the stale ready-lane reading** (stale-decision protocol). The sentence at merge-needs-current-base.md:26 (copied at SKILL.md:162-163) says `own-923-c` stands until PRs 3481 and 3552 are on main. Both are, since Nov 20 and Nov 22. Unmeasured: how many of the 33 main-ins with git's or other hand messages it caused.
  - Goal: "cheap, fast... merging".
  - Problem: lanes may still merge main in by hand after each merge.
  - Based on: P9.
  - Departs from: no ruling; it carries out rule d.
  - a) Delete the sentence. Gain: no hand main-ins. Lose: nothing found.
  - b) Keep it. Gain: none. Lose: the hand main-ins go on.
  - Recommend a.
- **Q2. Stop the tool's clean main-ins.**
  - Goal: as above.
  - Problem: 85% of main-ins are clean, and the tool makes most of them.
  - Based on: P2-P7.
  - Departs from: PR 3552's pushed M and commit 59ed0afac0. Rule d's words are kept.
  - a) Stop both. Gain: about 0.34 main-ins per PR. Lose: push-skip skips less.
  - b) Stop `--ready`'s only. Gain: a smaller change. Lose: lint pushes still cancel runs.
  - c) Keep both. Gain: none. Lose: the loop stays.
  - Recommend a.
- **Q3. The GitHub merge queue after the day's numbers.**
  - Goal: as above.
  - Problem: main is tested only after a merge, and the Mac lints every head.
  - Based on: P10-P15.
  - Departs from: see routes A and C.
  - a) Every PR. Gain: a tested main; the Mac's lint can go; cheaper fix pushes. Lose: about 30-40 min per PR, a records-page redesign, and six departures.
  - b) Integration PRs only. Gain: tests the batches, the merges with the most members. Lose: one departure and a bypass probe.
  - c) No queue. Gain: none of those costs. Lose: no combined-tree test before main.
  - Recommend b, if the day shows a red main or main-ins still left. Your Mac-load point fits here: lint costs your Mac for nothing once CI is as fast as lint, under any route.

**Next:** a refuter gets the brief and this plan (decision `plan-refuter`). I started no background tasks.

Files:
- /Users/shivinate/Developer/claude-settings/merge/merge.py
- /Users/shivinate/Developer/claude-settings/merge/test_merge.py
- /Users/shivinate/Developer/claude-settings/merge/test_lane_lint.py
- /Users/shivinate/Developer/claude-settings/docs/decisions/merge-needs-current-base.md
- /Users/shivinate/Developer/claude-settings/skills/ci-hygiene/SKILL.md
- /private/tmp/claude-501/-Users-shivinate-Developer-claude-settings/832d4fa2-05ac-4d6f-94e9-28140861f7e3/scratchpad/catchup-commits-x7.tsv

## Refuter verdict (Opus, 22:55 CST Nov 28): revise
Route B is a sound first step, but:
- P6 overstates: the PR run tests the head merged with main as it was when the run STARTED. Between each PR's last ready and its merge, main moved a median of 4 commits (P90 28; zero for only 6 of 80 PRs). Only 16 of 152 merges since Nov 23 landed a tree equal to the PR head. Staleness is the same today and under B. Only the queue tests the tree that lands; the plan never prices that.
- The claim "the larger time cost is fixes after ready" is unsupported: over 79 PRs, 29.4k min were spent ready against 9.4k in draft. One REST read would settle it: each PR's final-head all-jobs-passed completion time against merged_at. That green-but-unmerged wait is the most likely real unlock: the queue merges on green by itself; B keeps a session running confirm.
- B departs from an owner ruling the plan does not name: own-840-a-ready-merges-main-skip-page-commits (records-index-at-merge.md, "the branch is final at ready"), and rule d's own words name PR 3552. So Q2 is not "none blocking": lane 1 may build, its merge waits on Q2.
- Simpler route: stop ONLY lane lint's pushed merge commit: the one main-in that cancels and restarts a ready run and breaks the "ready PR takes no push" grant. Keeps ruling 840 a.
- Mac load: neither route removes local work by itself. Under first-proof a green rollup already merges with no lint, so lint can stop being a merge proof under B too, by waiting for green; that reverses own-merge-on-lint-pass in either route. Both keep the 17 ready checks on the Mac.
- Order: B first is right; its --ready change is a subset of the queue's merge-tool lane. But the day-one list cannot decide the queue without two more measures: the green-to-merge wait, and red main runs caused by clean merges.
- Q1 (the stale sentence at merge-needs-current-base.md:26, :32 and SKILL.md:162-163) is a coordinator's reading, not an owner ruling; its condition is met (PR 3481 and PR 3552 are on main). Recast as a plain rewrite, tied to Q2.
- B must state which tree its ready step rebuilds the records page on.

## Owner ruling, 23:31 CST Nov 28 (question 20)
To "20a) Both, in order (my pick): stop the lint step's pushed merge commit now (one small lane, keeps your ready-step ruling); run the two remaining probes; then a one-day queue trial for every PR, measured against tonight's numbers. Gain: the quick win lands this week, and the queue is judged on a real day. Lose: one required check comes back on main, and the trial takes four lanes." he answered: "approved".
Covers: the lane that stops lane lint's pushed merge commit; the probes (turn-off with armed PRs; a cloud REST merge and the admin bypass; C5); the one-day queue trial for every PR on claude-settings (lanes A1, B, minimal C, short E of merge-queue-stage2-plan.md, with the required check back on main for the trial). It does not cover the `--ready` step's merge of main (ruling own-840-a stays), nor keeping the queue on after the trial day: that is a new question with the day's numbers.
