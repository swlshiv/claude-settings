# Split method and check-hygiene mission: plan (Plan agent, Opus, 20:13 CST Nov 28)

## Task brief (word for word)
Plan one mission for claude-settings (checkout /Users/shivinate/Developer/claude-settings; read origin/main; no writes): a written, mechanized method for splitting big files and slow jobs, kept inside an overhauled hygiene skill. The owner picked "one mission" at 20:03 CST Nov 28 (6a).
Outcome: any session in any of the owner's repos can make a slow or crowded thing small again by following one method, and a check stops it growing back; and a targeted clean of one area (CI only, say) runs without a whole barrage of checks.
Owner words, the mission's source (quote them in the plan; they are arguments to serve, with what each protects):
- 16:04 CST Nov 25: "i want sim manager as part of its plan to create the ci-hygiene overhaul to think about expanding it to be called check-hygiene and its scope expanded to be able to cover everything that takes time in any of my repos, or if they should all be separate skills in tehe same repo so that way a targeted clean of just ci in a repo can occur without a whole barrage of checks". Also wanted in it: detection of a slow silent step (case: an 811 s mutant).
- 10:07 CST Nov 25: "are we doing a good job at ensuring files are small and spliced ... best in efficiency at allowing multiple agents to work on the same area at once".
- 10:38 CST Nov 25: /ci-hygiene "needs a drastic update first too of course" before its passes on the child repos.
- 16:24 CST Nov 26: split the checks-hooks CI job "into smaller checks like how we did for the guard work".
- 17:35 CST Nov 28: "how to do splits mechanizably / defensibly ... ingrain it into a broader hygiene skill or ci-hygiene and essentially develop splitting efficiciencies".
- 19:09 and 19:13 CST Nov 25: a structure is a standing rule (a split makes a rule for where the next piece goes).
Prior work, read before planning: /Users/shivinate/Developer/claude-settings-group-plans/structure-is-standing-rule-plan.md and guard-split-plan.md (guard.py was split Oct 12-13 and grew back because no check stopped it; "fix the practice, not the size"); skills/ci-hygiene/SKILL.md on main; the open-work sheet /Users/shivinate/Developer/claude-settings-open-work.md lines "MISSION split-method", "Q47-E2", "Split CI job checks-hooks", "K48" (mechanize skill steps into checks), "Q32", "fb-1606-1", and the guard split queue; decision docs for one-unit-per-file and guard-split-by-family if present; the move-proof script from PR 3995.
Measured: the `checks` CI job took 42.9 min on PR 4021, longest of 31 jobs, no step over 4.8 min; checks-hooks 19 min on a docs-only PR; PR CI median 27 min (7 runs).
The plan must give: (1) premises, each read / measured / notes with source; (2) the method itself as short numbered steps a builder can follow for a file split and for a CI job split (how to pick the seams, the proof that a move changed nothing, the check that stops regrowth, how parallel agents then share the area); (3) one skill or several: argue it from his "targeted clean" words, with a recommendation; (4) the first three real uses of the method, as lanes with red tests first: the checks / checks-hooks job split, the remaining guard family moves' regrowth check, and one more the reading finds; (5) which steps become checks or hooks rather than skill text (rule: turn each rule into a hook or check; the skill is the fallback), and the slow-silent-step detector; (6) how it reaches child repos and in what order; (7) collisions with open PRs on .github/workflows/checks.yml and hooks/guard.py; (8) departures from main as owner questions in the form Goal / Problem / Based on / Departs from / options with Gain and Lose / recommendation, none blocking; (9) proof of done per lane as one `verdict` command.
Report cap: 90 lines.

## Plan (word for word)
**Plan: one `check-hygiene` skill with a file per area. The first CI cut needs no family split: move one CI step and `checks` stops waiting on the four guard shards. The guard regrowth check departs from a ruling, so it waits on the owner.**

Premises (origin/main 086b7c8a98, read 20:05 CST):
- P1 [ruling] One mission (pick 6a). Source: brief, owner 20:03 Nov 28, NO HOME YET. Checked never. Holds.
- P2 [read] "A check stops regrowth" fails for guard.py as the default. guard-split-by-family.md:24 says "No size budget and no growth check guards this. The practice does." Checked 11-28.
- P3 [measured] The practice alone did not hold. 23 top-level defs were added to guard.py since the `hit()` dispatch merged (66b6e6a3de, 23:59 Nov 25), over 44 commits: handoff, hold, floor, mcp_allow. Source: comm of the def lists. Whether each one is a rule body is unknown.
- P4 [read] `checks` needs the four guard shards (checks.yml:201) for one reason: the PR-only Debt retire CI step (:768-776, `DEBT_RETIRE_SHARD_PROVEN`). Holds. The wall-time gain is unmeasured. This opens a simpler route than a family split.
- P5 [notes] `checks` 42.9 min, checks-hooks 19 min, median 27 min. Source: brief and sheet:18. Unknown, because the brief names no `gh` read.
- P6 [read] `checks` holds 155 CI steps (:197-960). 139 run `lint/` and 55 run only on the single `code` flag. In checks-hooks, 16 of 53 CI steps carry no `code` flag (for example :993 and :997), so they run on docs-only PRs. Their inputs are unmeasured.
- P7 [read] The proofs exist:
  - `CHECKS_SUITE_JOBS` (lint/workflow_steps.py:14), with `SplitJobs` and `CiCoverage` (lint/test_windows_split.py), proves each suite runs once and every test file has a CI step.
  - lint/guard_move_proof.py:106 `is_guard_module` reads guard files only.
- P8 [read] ci-hygiene SKILL.md is 377 lines. Step 8 (:59-164) is the batch and merge flow. Step 5 (:42-45) splits a job when it "nears its cap". Root CLAUDE.md `git-integration-branch-merge` says the skill "holds the merge steps".
- P9 [read] Q47-E2 (a structure is a standing rule) is not on main. No placement line exists in CLAUDE.md, agents/ or docs/map/. Holds.
- P10 [ruling] Q9(a) (split merge/test_merge.py), 15:56 Nov 25: "approved + ... identify others that should be split now too". Source: owner-decisions:488, NO HOME YET (fb-1556-4).
- P11 [read] test_merge.py had 0 conflicts in 42 merges (lists-one-line-per-item.md, Measured). A split of it is justified by CI time and read cost, not by collisions.
- P12 [notes] The 811 s mutant has no source found: unknown. The hang stop skips mutation CI steps (hang-stop.md:26). R2 says "no arbitrary time limits, only hangs", so the detector only reports.
- P13 [read] 48 files here cite `ci-hygiene`, and 28 files in the local child checkouts do (their refs may be stale).

Owner words this plan serves:
- 16:04 Nov 25 ("check-hygiene ... separate skills ... targeted clean"): protects a cheap one-area clean.
- 10:07 Nov 25 ("multiple agents ... same area"): protects parallel lanes.
- 10:38 Nov 25 ("drastic update first"): protects the order, here before children.
- 16:24 Nov 26 (split checks-hooks "like the guard work"): protects merge wait.
- 17:35 Nov 28 ("mechanizably / defensibly"): protects against regrowth.
- 19:09 and 19:13 Nov 25 (a split makes a placement rule): protects where the next piece goes.

**(2) The method**
File split:
1. Pick seams by measured harm, never by line count alone. Inputs: `lint/conflict_hotspots.py --exposure` for collisions, `bin/outline` for read cost, CI time. A seam is one family: the units one concern owns, plus the tests that name them.
2. Write the placement rule first (Q47-E2): the entry file's header, a "next X goes in Y" line in docs/map/homes.md, and a record with Kind: process.
3. Make the right place the easy place. The dispatcher discovers each family, as `run_family_hits` does (guard.py:7508). A new piece then edits only its family file.
4. One PR per family. Never move a range that an open PR edits; order the moves by the collision schedule (sheet:70-76).
5. Prove a pure move: the move proof passes, the case list is equal and the mutation kill count does not drop (test-practices P9). Fixes go in their own PR after the move.
6. Prove the placement rule with a red-first case (P2, P3): "a new piece edits one file."

CI job split:
1. Read step and job `started_at` times of the slowest run through REST, and trace the `needs:` chain.
2. Cut first any `needs:` that holds a whole job for one CI step.
3. Group CI steps by the scope flag they share, so a flag skips a whole job. This is the targeted clean.
4. Find each suite's inputs before narrowing a flag. Imports come from .github/scripts/touched-tests.py. A file a suite reads by path must be read by hand. An unmapped path runs everything (ci-hygiene step 3).
5. Balance jobs on measured time, under the next-slowest job (sheet:18: 30.6 min).
6. Proof: a `CHECKS_SUITE_JOBS` row, `SplitJobs` exactly-once, `CiCoverage`, a step-body move compare (new, in workflow_steps.py), and the `all-jobs-passed` and `ci-done` needs.

Parallel agents: one unit per file and generated tables rebuilt (merge-practices M7), lists one entry per line, one lane per family file at a time, and merge on a clean head (M3).

**(3) One skill or several.** Recommend one skill, `check-hygiene`. SKILL.md is a router of 60 lines or fewer plus the shared method. Each area gets its own file and its own audit list: `ci.md`, `files.md`, `hooks.md` (per-call cost, such as the guard compile) and `tests.md` (slow cases, mutants). `/check-hygiene ci` loads the router and `ci.md` only. That is "a targeted clean of just ci" with no barrage, and the split method keeps one home. Separate skills would each add a description to every session and would still need a shared method file. `snippets.md` is the precedent for an area file. `ci-hygiene` stays as a stub pointing at `check-hygiene ci` until the 76 cites move; that is the stated reason for the duplicate.

**(4) Lanes.** Red tests go first through `bin/red-run` (P2, P3), with checks tested on cases the rule allows (P11).
- **L0 skill and text** (docs; a fresh reviewer, because it files rulings):
  - skills/check-hygiene/{SKILL,ci,files,hooks,tests}.md and the ci-hygiene stub.
  - Q47-E2 text: root CLAUDE.md `building-one-home-per-capability`, agents/builder.md, docs/map/homes.md, skills/plain-english-map/SKILL.md:78.
  - The Q9(a) record.
  - Starts now.
- **L1 checks and checks-hooks** (after PR 3986, per sheet:75):
  - Act 1: REST read of run 46193839789's job and step times.
  - Act 2: the test-author adds red cases in lint/test_windows_split.py: "`checks` needs only scope" (red at :201) and "Debt retire runs in a job that needs the 4 shards".
  - Act 3: the builder moves :753-776 into `checks-debt-retire`. It cuts `checks` into flag families: text lints, stop-hook, CI and scope suites, records. It cuts checks-hooks into question-form, stall and handoff, mailbox and judges. New jobs go in `CHECKS_SUITE_JOBS`, `all-jobs-passed` and `ci-done`.
- **L2 guard regrowth** (after PR 4030, per sheet:72):
  - Red case `FamilyHitsLeaveGuardPy`: a fixture family adds a rule through `hit`, `never_lifted_hit` and `stop_hit`. The rule fires and guard.py is byte-identical.
  - The builder adds the `never_lifted` and `judge_stop` family calls (guard-split-by-family.md:37).
  - The placement check only on owner Q1.
- **L3 test_merge.py** (the third use the reading found; after the linux-merge-shards decision, PR 3973):
  - Give guard_move_proof.py a `--modules GLOB` option. The default stays the guard set.
  - Split by test class into merge/test_merge_<area>.py, keeping the case ids equal.
- **L4 slow silent CI step:**
  - lint/case_times_report.py gains a check that reads mutation rows: hooks/mutate_guard.py writes one row per mutant to `RUNNER_TEMP/case-times`.
  - bin/verdict prints a `SILENT` note when silence passes N/2 while CPU still advances. It reports only and exits 0.
  - Cost: one JSONL row per mutant, no new process. Named reader: the Case timing report CI step.
  - After PR 4030.

**(5) Checks, not skill text:**
- Move proof, exactly-once and coverage already exist; widen them.
- The step-body move compare is new.
- `FamilyHitsLeaveGuardPy` is new.
- The CI placement check is on Q3: a new suite's CI step sits in the job its folder maps to (a constant in workflow_steps.py).
- The guard placement check is on Q1.
- `SILENT` and the mutant outlier line are reports only.
- These stay as skill text: seam choice, PR order, and when to ask.
- K48 (mechanize skill steps) takes this pattern for the other skills.

**(6) Child repos.** Skill text reaches every repo at install and at each move of `stable`. A check reaches a child only by a lane in that child. `workflow_steps.py` reads only this repo's layout, so whether it fits a child is unknown.
- Order: claude-settings first (10:38 Nov 25).
- Then degen and home, which already run the per-lane flow (SKILL.md:59).
- Then the rest by PR CI median, read through REST (unmeasured now).
- sillage last: 1 workflow, 0 cites.
- Each child pass needs the owner's yes, because it is work in another repo (`parallelism-keep-going`).

**(7) Collisions.** Local origin refs, 20:05. The brief names no `gh` call, so open or closed state comes from the sheet's REST read at 16:41.
- checks.yml, inside `checks` at merge-base lines: merge-405-reads-main (367), tool-pins-wiring, PR 3968, PR 3982 and tool-alignment-before-ready (423, 507), scope-lists-one-per-line (427), ci-steps-for-test-checks (554), guard-refuses-unknown-pin-string (620). linux-merge-shards (PR 3973) is at 1482-1512. PR 3986 is at 46-80. Nothing touches checks-hooks.
- guard.py: PR 3981, PR 4031, PR 4030, PR 4027, PR 4026, PR 3962, PR 3924, plus compaction-audit-allows-remedy, merge-405-reads-main and scope-lists-one-per-line.
- The sheet's checks.yml order is stale at its head: PR 3987 merged (a2251fba3a).

**(9) Proof of done per lane:**
- L0: `verdict ~/.claude/bin/merge --lane-lint <PR>`
- L1: `verdict python3 lint/test_windows_split.py`
- L2: `verdict python3 hooks/test_guard.py`, holding `FamilyHitsLeaveGuardPy`
- L3: `verdict python3 lint/guard_move_proof.py origin/main HEAD --modules 'merge/test_merge*.py'`
- L4: `verdict python3 lint/test_case_times_report.py`

Deviations:
- No `gh` reads, and `conflict_hotspots.py` was not run, because its replay writes objects into .git.
- My zsh `$m:h` slip broke one read. It is the zsh history modifier that queued step `zsh-colon-modifier-guard` (sheet:284) would refuse.

Input Needed (none blocking; the lanes that do not depend on an answer start meanwhile):
- **Q1, the guard placement check.**
  - Goal: guard.py stays a dispatcher.
  - Problem: P3 shows 23 new defs in 3 days.
  - Based on: 17:35 Nov 28 against 19:09 Nov 25.
  - Departs from: guard-split-by-family.md:24.
  - Options: (a) structural only (L2). Gain: honours the ruling. Lose: a rule body can still land unseen. (b) Also refuse a new literal-id `refuse()` in guard.py outside the dispatch set. Gain: regrowth is seen at the PR. Lose: it departs from the ruling and may give false alarms.
  - Recommend b, because P3 is the incident.
- **Q2, the skill shape.**
  - Goal: a targeted clean.
  - Departs from: the skill name `ci-hygiene`, which 76 files cite.
  - Options: (a) one `check-hygiene` with area files and the stub. Gain: one home, one trigger. Lose: a rename ripples. (b) Separate skills per area. Gain: separate triggers. Lose: the method is shared across skills, with more descriptions per session.
  - Recommend a.
- **Q3, the skill's split and merge text.**
  - Departs from: ci-hygiene step 5 (:42, "nears its cap") and root CLAUDE.md "holds the merge steps".
  - Options: (a) step 5 follows the family map and the merge flow moves to decision `session-tiers`. Gain: the skill is about time only. Lose: a rule edit. (b) Keep both.
  - Recommend a.

Next: a refuter gets this brief and this plan. L0 starts now. L1 starts after PR 3986. L2 and L4 start after PR 4030. L3 starts after the PR 3973 decision.

Files:
- /Users/shivinate/Developer/claude-settings/.github/workflows/checks.yml
- /Users/shivinate/Developer/claude-settings/lint/workflow_steps.py
- /Users/shivinate/Developer/claude-settings/lint/test_windows_split.py
- /Users/shivinate/Developer/claude-settings/lint/guard_move_proof.py
- /Users/shivinate/Developer/claude-settings/lint/case_times_report.py
- /Users/shivinate/Developer/claude-settings/hooks/guard.py
- /Users/shivinate/Developer/claude-settings/hooks/mutate_guard.py
- /Users/shivinate/Developer/claude-settings/skills/ci-hygiene/SKILL.md
- /Users/shivinate/Developer/claude-settings/docs/decisions/guard-split-by-family.md

## Refuter verdict (Opus, 20:16 CST Nov 28): revise
**Verdict: revise.** The input is the task brief and the plan, with no extra parts. P4 holds and the debt-retire move is sound. But L1 and L4 break the plan's own method or miss the case they target, and three acts are missing.

**Premises**
- P2 holds: `docs/decisions/guard-split-by-family.md:24` says "No size budget and no growth check guards this." Line 37 names the `never_lifted` and `judge_stop` gaps.
- P3 holds as a count: 23 new top-level defs over 81 guard.py commits since `66b6e6a3de` (PR 3983, the `hit()` dispatch). Whether any is a rule body is still unknown, yet Q1 recommends departing from an owner ruling "because P3 is the incident". Measure first: check whether any of the 23 calls `refuse()` with a rule id.
- P4 holds: `checks.yml:201` needs the four guard shards only for `DEBT_RETIRE_SHARD_PROVEN` at `:775`, and nothing else in `checks` reads `needs.checks-guard*`.
- P6 holds: 16 suite steps in checks-hooks (`:994` to `:1192`) are gated only on `records_only_skip`, not `code`.
- P7: `CHECKS_SUITE_JOBS` is at `lint/workflow_steps.py:14`, `is_guard_module` at `lint/guard_move_proof.py:106` and `run_family_hits` at `guard.py:7508`, as cited. `_FAMILY_MODULES` sits at `guard.py:629`. P8 (377 lines, step 5 at `:40-45`) and P9 (Q47-E2 ruled at 19:26) hold. P5 and P12 stay unknown, as the plan says.
- An L4 premise fails: `hooks/mutate_guard.py` writes no case-times rows today. So "writes one row per mutant" is a new act, not a premise.

**Simpler routes**
- docs-only checks-hooks (19 min): add the `code` flag to those 16 steps once their inputs are read. This needs no new job and is method step 3 applied. It gives up nothing on code PRs, and a job split can follow if it is still needed.
- L4: the mutant rows plus a `case_times_report.py` outlier line cover the 811 s case on their own. Drop the `SILENT` note in `bin/verdict`. Mutation steps never run through verdict: `test_no_mutation_step_runs_through_verdict_or_sets_the_hang_stop` pins that (`hang-stop.md:26`). With `VERDICT_HANG_SECONDS` unset, N is 0, so "N/2" is undefined and the note can never fire on the case it is for. Watching CPU with hang stop off would also add process-table reads to every verdict run.

**Gaps**
- L1 breaks method step 4. Act 3 recuts the whole `checks` job (`:197-960`), but section (7) lists seven open branches inside it (lines 367-620), and L1 waits only on PR 3986 (the nightly and push skip jobs, `:46-80`). The fix is to split L1:
  - L1a: debt-retire job (`:753-776` sit outside those ranges), plus the checks-hooks work.
  - L1b: the `checks` family cut, after those branches land.
- L1 Act 3 fixes the job families before Act 1 measures anything, which contradicts method step 5. The cut list should come out of Act 1.
- L0 "starts now" but builds the `check-hygiene` rename, its stub and the step-5 rewrite, which hang on Q2 and Q3. Only the Q47-E2 text and the Q9(a) record (owner approval to split `merge/test_merge.py`) are free to start. Also, the stub adds a second skill description to every session, the same cost the plan cites against separate skills.
- L3:
  - Widening the move proof does not fit test files. Its rule 2 (`__getattr__` first-module) and rule 4 (`from guard_<x>` imports) are guard semantics, so shared test helpers would trip them.
  - Nothing proves "case ids equal". The L3 verdict command checks neither the case list nor the new CI steps that `CiCoverage` will demand. Those steps are `checks.yml` edits, which collide with the open branches.
- Q2 counts "76 files" cite the skill, but P13 says 48 are in this repo and 28 are in child checkouts. Only the 48 can move in L0.

Files: /Users/shivinate/Developer/claude-settings/.github/workflows/checks.yml, /Users/shivinate/Developer/claude-settings/lint/guard_move_proof.py, /Users/shivinate/Developer/claude-settings/bin/verdict, /Users/shivinate/Developer/claude-settings/docs/decisions/hang-stop.md (origin/main), /Users/shivinate/Developer/claude-settings/docs/decisions/guard-split-by-family.md (origin/main)

## Sim Manager picks after the refuter (20:18 CST Nov 28, undoable) and owner words since
- Owner 20:14: "Approved to express land this" for the debt-retire move (L1a part 1); fed to the lane worker 20:16.
- Owner 20:15: regrowth of guard.py is a "symptom" of his principles failing, not a thing to check against. So Q1 (b), a growth check, is dropped. L2 keeps only the structural part: the right place is the easy place (family calls for never_lifted and judge_stop) and the placement rule written where a builder reads it (Q47-E2). First measure whether any of the 23 new defs is a rule body, and find why each landed in guard.py (which brief or agent file sent it there): that cause is the fix.
- L1 split as the refuter says: L1a debt-retire job (fed), then add the `code` flag to the 16 checks-hooks steps once their inputs are read; L1b the `checks` family cut only after the seven open branches inside it land, with the cut list taken from measured step times.
- L4: mutant rows plus an outlier line in case_times_report.py only; no SILENT note in bin/verdict.
- L3: needs its own proof (equal case ids, CI steps); not a widened guard move proof. After the PR 3973 decision.
- L0: start only the Q47-E2 text and the Q9(a) record; the skill rename waits on the owner's picks Q2 and Q3.
