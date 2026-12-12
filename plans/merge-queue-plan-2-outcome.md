# Merge system against the GitHub merge queue, judged by outcome: plan 2 (Plan agent, Opus, 17:00 CST Nov 28)

## Task brief (as given to the Plan agent)
Review the claude-settings merging system against what GitHub's merge queue now makes possible, judged only by outcome. The owner's words (16:46 CST Nov 28): "Weren't these 'rulings' kinda made in order to compensate for not having a merge queue yet? ... my real 'ruling' is the outcome ... cheap, fast, efficient, accurate, effective merging." Treat every recorded merge ruling as an argument, not a law. A first plan (merge-queue-plan.md in this folder, with its refuter's verdict) recommended leaving the queue off. Inventory every merge mechanism and mark it redundant, simpler, unchanged or harder under a queue; say what each "reversed" ruling compensated for; list the probes needed; design the best queue-based system; compare both in a table; recommend, with a staged route and owner questions.

## Plan (word for word)
The GitHub merge queue should become the one merge path. Probe it on the org's test repo first, trial it on mailaudit, then move claude-settings. The first plan's case for leaving it off rests on four facts the records disprove. Everything below was read at `6f5eb9d313`; I made no gh calls and changed nothing.

**Premises** (form from decision `premise-format`)
- P1 [notes] "The queue reverses three rulings, so leave it off." Fails: a ruling is an argument (rule `outcomes-decision-is-argument`, owner 16:46 CST Nov 28). Source: brief. Checked 2026-11-28.
- P2 [read] "No recorded break the queue would have caught." Fails. Nov 21-24: 5 merges broke main, 33 of 100 main runs were red, 38 of 100 merges landed on a red main, and the first fix came 11 h 53 min after the first red. Source: claude-settings-gripes.md:157,163. The rate after PR 3860 and the local-proof fix is unmeasured. Checked 2026-11-28.
- P3 [measured] "About 22 merges a day." Fails. `git log --first-parent main --since=2026-11-14` gives 474 merges in 15 days: about 32 a day, peak 60 a day and 8 an hour. Checked 2026-11-28.
- P4 [read] "One entry at a time gives about 39 a day; bursts wait hours." Fails: the number of merge groups running at once is a ruleset setting (github-org-plan.md:75). Throughput is concurrency C × group size G × 60/T per hour, where T is one run's minutes.
- P5 [ruling] R42 part 2 (13:43 CST Nov 11) chose merge, then test, then revert. Holds as ruled, but its reasons have moved:
  - The queue was not available on a personal repo (skills/ci-hygiene/SKILL.md:125, now stale).
  - It replaced a batch train that dropped 147 lanes in 15 batches (restart-plan.md:752). That train has merged twice since Nov 14 (git log).
  - Anthropic's post argues from Anthropic's scale, not this repo's (restart-plan.md:749).
- P6 [notes] The queue works on the org: 1 PR queued, its merge group ran green, it merged. Source: github-org-plan.md:20. Not re-run.
- P7 [read] A cloud session gets HTTP 403 on GraphQL. Holds (merge/merge.py:286). How a cloud session adds a PR to the queue is unknown.
- P8 [read] Private repos run no CI (`requiredChecks: "none"`). Holds, but is weakening: the degen pilot (16:18 CST Nov 28, private-repos-no-ci.md) and 50,000 Actions minutes a month (github-org-plan.md:31).
- P9 [read] The CI limit of about 40 running jobs was measured on the personal account (ci-queue-remeasure.md:13). The Enterprise cap is 500 (github-org-plan.md:7). Queue wait on the org is unmeasured.
- P10 [read] claude-settings claims no record numbers (`kinds: []`, .github/stamp.json:3). Banchi has 3 kinds, degen 1, q_max 1.
- P11 [read] Why the required check was removed (19:08 CST Nov 15) is not on record. main-branch-protection.md:62 gives the cause of ruling r, not of the removal. The removal came 47 minutes after `own-merge-on-lint-pass` (18:21). Unknown.
- Simpler route: the queue alone does the work of the lock, the head proof, the base check, the red-main gate and the batch train.
- Glossary: "merge queue" already means the batch runner's own ordering (runner-state-on-record.md:5), and GLOSSARY.md has no row for it. This plan says "GitHub merge queue" and "merge group".

**1. Inventory** (lines: merge.py function spans plus named files; test counts marked ~ come from matching test-class names and are approximate)

| Mechanism | Protects | Cost on record | Under queue | Code / tests |
|---|---|---|---|---|
| confirm + direct merge call (merge.py:6207, :2293) | lands the proven head | phases take seconds (transcripts, n≈8) | SIMPLER: add to queue, then exit | 384 → ~100 |
| merge lock (:862-1243) | two merges at once on one base | stuck-lock incident (practice M5) | REDUNDANT; kept only for claims | 308 / ~1,577 |
| clean merge with the tip (`holds_base`, M3) | head merges onto main | 2 git merge-tree runs per merge | REDUNDANT: a conflict drops the PR from the queue | 67 / 148 |
| head proof and carry (`proven_head`, Host check reads) | the merged tree was tested | 3 PRs refused Nov 25 on cancelled runs; 863 jobs cancelled that day | REDUNDANT: the proof is the merge-group run on the exact commit | 634 / ~1,038 |
| lane lint as merge proof (`lint_carried` and others) | a fast proof while CI is slow | 8-10 min idle, 30-120 min loaded; 2 of the 5 breaks | proof role REDUNDANT; the lint stays as a local pre-check | 159 |
| red-main gate and revert lift (`red_base`, `revert_proven`) | knowing main's state before a merge | main red a third of the time | SIMPLER: keep `--main-run` for daily-only jobs | ~120 of 246 / ~2,576 (part) |
| push-skip (actions/push-skip) | no duplicate main run | rarely fires, since main moves (push-skip-on-proven-tree.md:80) | SIMPLER: skip when the commit equals a green merge group | 423 / 1,758 |
| records page rebuild and heal | one generated index | 154 page commits against 474 merges | HARDER: any push to a queued PR drops it | 170 / ~2,174 |
| record-number claim | unique ids | none here; banchi, degen, q_max | HARDER: claim before adding to the queue, under the lock | 143 / ~570 |
| batch or combine train, express batch | a hand-built queue | 2 merges since Nov 14 | REDUNDANT: the queue groups PRs itself | 329 + 566 / 509 + 1,419 |
| ready checks, review record, role guards | review and lint before merge | `merge-confirm-repo` false alarm blocked Degen (gripes:186) | UNCHANGED: they gate adding to the queue | ~560 |
| stall watch, CI wake, check-ins | the session learns when CI ends | 14-day false-alarm claims: ci-wait 11, stall-watch 5 | SIMPLER: one wake, on merged or removed from the queue | mostly kept |
| stable mover | sessions run green code | none | UNCHANGED: every main commit was tested by its merge group | 85 |
| afterMerge install, `ff_main`, `cut_branch`, idle lanes, prose and where-else judges (:6458-6490) | pin current, branches cut, judges run | none | HARDER: no moment right after the merge | 297 |

Deletable: about 2,000 lines of merge.py (of 9,008), plus combine_train.py (566). Tests: roughly 6,000-8,000 lines, approximate. Practice P9 applies: each removed test needs a mutant that the remaining tests catch.

**2. Rulings the first plan said the queue reverses**
- Q5 v (a PR may merge onto a red main, 10:42 CST Nov 20). It compensated for a red main that was frequent and caused by merges, under the older rulings Q3 i, 745 b and 746 b, where a red main held every lane for hours. Under the queue, a merge can no longer turn a required suite red. A red merge group lets only the fix through, which is the old Q3 i applied only to flakes and real breaks. Red runs from daily-only jobs (Windows, macOS, mutation) never stall the queue. Departs from: Q5 v.
- `own-merge-on-lint-pass` (18:21 CST Nov 15). It compensated for 35-39 min PR runs (draft-until-reviewed.md:14) and runner waits up to 27.7 min at p90, against an 8-10 min lint. Equivalent under the queue: the lane adds its PR to the queue and moves on. The required merge-group check runs the lint-level set: the checks job plus the suites the change reaches. Nothing merges untested. Departs from: the rule's text, not its speed.
- `own-all-jobs-passed-removed` (19:08 CST Nov 15). Reason not on record (P11); it likely let lint-pass merges get past a pending check. Equivalent: `all-jobs-passed` is required again, but only on merge groups.
- R42 part 2. Its reasons are gone (P5). Its revert half was never fully built: "Nothing acts on a red main" (gripes:163).

**3. Probes, in order, on the org's test repo**
1. Adding a PR to the queue from a cloud session. Try these:
   - `mcp__github__enable_pr_auto_merge`
   - `mcp__ccd_pr__set_auto_merge`, both listed at hooks/guard_merge.py:116
   - the REST merge call, expected to return 405; record the reply
   - fallback: a label added over REST or MCP starts a job that runs `gh pr merge --auto`
   
   Check whether a PR added with `GITHUB_TOKEN` still starts a merge-group run. Locally, try GraphQL `enqueuePullRequest`.
2. Can `all-jobs-passed` pass quickly on the PR and run for real on the merge group? Does a skipped job count as passed?
3. With no required check, does the queue merge at once? This matters for the private repos with no CI.
4. Set concurrency to 5 and group size to 1-3, then add 6 PRs, one of them red. Measure the wall time and how many runs restart behind the red one.
5. Make main's tip red, then add a PR. Check that the fix can go to the front of the queue.
6. Does an admin's direct merge call skip the queue? Can the PR-only bypass (protect.py) be kept without that hole?
7. Does a push to a queued PR remove it? Does the queue honour branch auto-delete? Does main's push carry the merge group's own commit?

**4. Design**
- **Merge tool.**
  - `--ready` is unchanged: ready checks, review record, role.
  - `--confirm` runs the role or grant check, the review check and the head config check. For repos with kinds it claims under the lock. Then it adds the PR to the queue through one `Host.enqueue` and exits.
  - A new `merge N --after` runs on the merged wake: `ff_main`, afterMerge, local branch cut, idle lanes, both judges, and the republish line.
- **CI.**
  - Draft PRs keep lane-touched-tests.yml.
  - A ready PR's run shrinks to the cheap side of probe 2.
  - The merge group runs the lint set plus the reached suites, scoped from `merge_group.base_sha`, with the silent-undo check in strict mode. This is required.
  - Main's push always skips. The daily run is unchanged.
- **Same path everywhere.** Local and cloud sessions use the route probe 1 finds. Repos with no CI use the queue with no required check (probe 3), or a one-job merge group of about 1 min, inside the 50,000 minutes.
- **Throughput.** At T = 37 min, the peak of 8 an hour needs C × G ≥ 5. At T = 10 min it needs ≥ 2. The Enterprise cap of 500 jobs allows about 45 groups of 11 jobs at once. Computed, not measured.
- **Practices used.** From merge-practices: M2 (the queue judges the base by design), M3 (rewritten: the proof is the merge-group run), M5 (the lock stays only for claims), M7 (the records page). From test-practices: P2 (`bin/red-run` cases, red first), P6 (a flake that drops a PR is a defect), P9, and P11 (adding a PR with its checks pending is allowed).

**5. Comparison**

| Measure | Today | Queue design | Gold standard |
|---|---|---|---|
| Cost per merge | PR run (11 runners × 35-39 min) or local lint, plus main's run; 154 page commits and 595 merges of main into lane branches restart runs (git log, 2 weeks) | one merge-group run; push skipped; restarts behind a red entry (unmeasured) | one run per merged tree |
| Time to merge | lint path 8-10 min (30-120 loaded), CI path 35-39 min | queue wait + T, with the lane not waiting | at most one run, no agent wait |
| Red-main rate | 33 of 100 runs (Nov 21-24, measured) | flakes and daily-only jobs only (unmeasured) | 0 |
| Code to maintain | merge.py 9,008, guard_merge.py 4,139 | about −2,000, plus −566 | a thin enqueue wrapper |
| False alarms | 14 days: ci-wait 11, octopus-push 7, stall-watch 5, ready-mark 3; plus 3 cancelled-proof refusals | removed-from-queue wakes (unmeasured) | 0 |

**6. Recommendation and route**
1. **Probe:** answer the 7 probes above in one probe record.
2. **Child repo trial:** mailaudit (it already requires `all-jobs-passed` and has no kinds), then degen to test claims. Done when 20 merges go through the queue with no direct merge call, and no main run goes red in a required suite.
3. **claude-settings:** in order, test cases red first, the `merge_group` trigger, the `--after` step, the ruleset change, and then the deletions after a week of measured runs.

Owner questions (none blocking; the probes go first):
- **Q1. One merge path.**
  - Goal: cheap, fast, correct merges.
  - Problem: main was red a third of the time and took 11 h 53 min to fix.
  - Based on: gripes:157,163 (read), git log (measured).
  - Departs from: Q5 v, `own-merge-on-lint-pass`, `own-all-jobs-passed-removed`, R42 part 2.
  - a) Queue in every repo, staged (recommended). Gain: no break from untested combinations, about 2,500 fewer lines. Lose: the cloud route is unknown until probe 1.
  - b) Queue only in repos with CI. Gain: no-CI repos are untouched. Lose: the shared tool gets a second form.
  - c) Leave it off. Gain: no change. Lose: the measured red rate stays.
- **Q2. Records page.**
  - Problem: a push to a queued PR drops it, and 154 page commits landed in 2 weeks.
  - Departs from: decision `records-index-at-merge`.
  - a) Stop committing docs/records.md and generate it on demand (recommended). Gain: no page commits. Lose: no git copy of the index.
  - b) Rebuild it in the `--after` step through a follow-up PR. Gain: the page stays in git. Lose: one more PR per merge.
  - c) Keep it as it is. Gain: no change. Lose: dropped queue entries.
- **Q3. Repos with no CI.**
  - Departs from: decision `private-repos-no-ci`.
  - a) A one-job merge group, about 1 min per merge (recommended if probe 3 fails). Gain: one path for every repo. Lose: minutes, still inside the included 50,000.
  - b) No required check (only if probe 3 passes). Gain: $0. Lose: those repos stay untested.

**Deviations:** I measured line counts from function spans, and transcript timings only roughly. I measured no REST counts.

**Next:** a refuter gets the brief and this plan (decision `plan-refuter`). Rewrite the stale queue line at skills/ci-hygiene/SKILL.md:125 at stage 3.

Files:
- /Users/shivinate/Developer/claude-settings/merge/merge.py
- /Users/shivinate/Developer/claude-settings/hooks/guard_merge.py
- /Users/shivinate/Developer/claude-settings/docs/decisions/merge-needs-current-base.md
- /Users/shivinate/Developer/claude-settings/docs/decisions/no-merge-onto-red-main.md
- /Users/shivinate/Developer/claude-settings-gripes.md
- /Users/shivinate/Developer/claude-settings-group-plans/github-org-plan.md

## Refuter verdict (Opus, 17:04 CST Nov 28): revise
- The queue can still reach the outcome, but the red-main numbers (33 of 100, Nov 21-24) are from before two fixes aimed at those breaks: PR 3863 (confirm needs proof) and PR 3860 (lint covers every picked suite). None of the five breaks was a combination break.
- Measure main's red rate since 11:13 CST Nov 25 first; if near zero, argue the queue on less code and lower cost per merge, not red-main harm.
- A 10-minute merge-group run needs the lint-scoped suite set, which accepts reds from untouched suites; a full run is 35-39 min.
- Deletable code is overstated: the lock, about 120 lines of red-main code and the relayed-head binding stay; added code is not counted.
- Trial on claude-settings itself after the test-repo probes, not on mailaudit first (decision uniform-over-variants: one tool form for every repo).
- The merge guard treats the auto-merge tools as merges outside the merge tool; standing grants and two rules name today's proof forms and would need rewriting.
