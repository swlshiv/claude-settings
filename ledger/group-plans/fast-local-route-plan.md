# Fast local merge route: repair plan (Plan agent, 11:27 CST Dec 1, 2026)

## Task brief (word for word)
Task: plan the repair of the fast local merge route in swlshiv/claude-settings, so a lane on Windows or Mac can merge on a local lane-lint PASS without waiting for the PR's CI run, as the owner ruled. Read only; no build; never switch branches in C:\Users\ShivamSemwal\Clones\claude-settings (read main there, and `origin/` refs after a fetch).

Owner's words. 09:49 CST Dec 1: "i thought we shove it all to main and then if main remains green stable gets promoted else if main's red it's the frist thing addressed?" 09:56 CST Dec 1, on "repair the fast local route first (my pick, pending that measure)": "approved". Same message, on a lane-lint run cut at its cap: "the 3600s cap was to ahve been deleted loing ago after we figured out how to find stalled tests no? this kinda work is already on main in some other shape/form". Also: "i thought the lane lint run has been sped up considerably ... and now lints are done in seconds?"

Measures and reads (lane note, read it whole first): C:\Users\ShivamSemwal\AppData\Local\Claude-Data\claude_pzs8sxrjxfjjc\side-session-notes\local_cb618494-6d72-432c-b078-37e33b67a146\q23-fast-local-route.md. In short: one plain `merge 4115 --lane-lint` alone on this Windows PC ended UNKNOWN at 3679.4 s (LINT_SECONDS 3600, merge.py:2673, :3857); the hang stop is off on Windows (bin/verdict:179); two fixture suites ran 48 and 56 minutes printing F/E, one with HTTPError 404 warnings (names from log order, unconfirmed: near "Glossary fixture suite" and "Debt retire fixture suite"); the touched-tests loop has no hang stop on any OS (merge.py:4309, :4332); after the cap the merge tool left 68 ci-job child processes running; skill ci-hygiene step 9 (SKILL.md:167-169) tells lanes to mark ready and wait for the CI wake; `--confirm` needs a ready head (merge.py:6331, :6356) and a PASS lifts only a pending run on a ready head (:6405); 0 of the last 18 merges carried a lane-lint PASS. On the Mac a lane lint took 8 to 10 min idle, 30 to 120 min loaded (decision draft-until-reviewed:14-15).

Also read: decisions hang-stop, ci-job-caps, lanes-run-no-full-ci-job, draft-until-reviewed, merge-needs-current-base, no-merge-onto-red-main, push-skip-on-proven-tree, stable-branch; skill ci-hygiene's merge steps; C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\merge-catch-up-measures.md and ready-pass-scope-audit.md. Premises to name: sessions install from the `stable` branch, which moves only on a green main run; a PR may merge onto a red main and the red becomes the top lane; never merge a PR whose own run is red; local and cloud sessions behave alike; a repo changes to fit a shared tool; PR 4115 (raises LINT_SECONDS to 5400) is held as a draft.

The plan states: premises (each measured, read, ruling or assumed, with file and line; flag any ruling that looks stale); what exactly stops the fast route today, in order of weight; the smallest set of lanes that makes "lane-lint PASS, then merge" work and be the written default (candidates: confirm the two stalling suites and fix their cause on Windows; the hang stop on Windows and on the touched-tests loop, with the cap removed where the hang stop covers the step; the merge tool reaping its children on a cap; ci-hygiene step 9 and lane briefs rewritten; whether the ready mark and the 17-check ready pass are still needed before a lint-PASS merge, and what the four lint forms fold into), each lane with files, red tests first, and one bounded proof command; what protects main and stable when the PR run no longer gates (name it for each lane); what to measure first; rollback; owner questions in his form (Goal, Problem with its stake, Based on, Departs from, options each with Gain and Lose, a recommendation), only where a ruling changes.

Report cap: 80 lines.

## Plan (word for word)
# Plan: repair the fast local merge route (claude-settings, main 45fbe228af; origin/main and origin/stable sit on the same commit)

Read only, nothing built or run. The Windows stall is wider than two suites, and a hang stop alone will not fix it, so a measure comes before any build.

## Premises
1. **Ruling:** a merge takes a green run or a lane-lint PASS on a pending run; main's run after the merge is the check (merge-needs-current-base.md:5-7, owner Nov 15 "B for sure"; draft-until-reviewed.md:9-11).
2. **Ruling:** a PR may merge onto a red main and the red becomes the top lane; a PR whose own run is red never merges (no-merge-onto-red-main.md:5-9).
3. **Ruling:** stable moves only on a green push or daily run of main, and sessions install from it (stable-branch.md:7-13). A push run is Linux only, so Windows and mutation breaks show at the daily (push-skip-on-proven-tree.md:37, :71).
4. **Ruling, Dec 1:** no time cap, only hangs. This turns the consultant's reading at hang-stop.md:25 into a ruling.
5. **Stale:** LINT_SECONDS 3600 is the Nov 10 interim stopgap (ci-job-caps.md:12; merge.py:2673). PR 4115 raises it, which goes against the Dec 1 words, so close it unmerged.
6. **Stale:** "No stop on Windows until it has a CPU read" (hang-stop.md:26; bin/verdict:174-179). It is a consultant line, not an owner ruling.
7. **Stale, collides with the 09:49 words:** a lint PASS lifts no pending head while main is red (no-merge-onto-red-main.md:11; merge.py:5463, :6405).
8. **Stale clause:** a local lint "starts only when it is likely to finish before CI" (draft-until-reviewed.md:9). Its Mac times (:15) date from Nov 20, before the lint family grew to three jobs (stamp.json `lintJobs`).
9. **Measured:** all 80 sampled merges waited for a green run, a median of 77 min; only 16 of 152 landed the tree that was tested (merge-catch-up-measures.md:33-39). The PR run already does not prove the tree that lands.
10. **Read, corrects "lints are done in seconds":** only `bin/cheap-lints` (26 to 39 s) and a cached rerun (1.6 s) take seconds (lanes-run-no-full-ci-job.md:65). A lane lint is 8 to 10 min on an idle Mac.
11. **Assumed (from the brief):** local and cloud sessions behave alike, and a repo changes to fit a shared tool. Cloud is Linux with the hang stop on; Windows has it off.

## What stops the fast route today, by weight
1. **The lane lint cannot PASS on Windows (measured).** In verdict-td04w97f.log, 16 step logs passed 120 s:

   | Step log | Longest heartbeat |
   |---|---|
   | 22 | 3361 s |
   | 32 | 2880 s |
   | 25 | 1200 s |
   | 37 | 1200 s |
   | 10, 40, 54 | 480 s each |

   - The two long steps printed F/E. A step that prints is not a hang, so the 600 s stop would not have cut them, and a finished run would read FAIL.
   - The lane note's suite names are likely wrong. Log 22 started about 120 s after log 10, before "Glossary fixture suite" started. The only HTTPError home under lint/ is lint/compliance_probes.py:1704, so log 22 is probably "Compliance probes fixture suite" (assumed).
   - The step log folder is gone, so the names need a fresh measure.
2. **The written default says wait.** ci-hygiene step 9 (SKILL.md:167-169), the lane brief (brief.md:43-44) and premise 8 all send a lane to the CI wake.
3. **Fixed cost before any merge.** `--confirm` on a draft never merges (merge.py:6331, :6356), and the ready mark needs a ready pass (ready-mcp-mark-guard.md:5). That pass took 3062 s on Windows before the Nov 30 scope skip (ready-pass-scope-audit.md:16); since then it is unmeasured.
4. **Red main switches the lift off** (premise 7). How often main is red is unmeasured.
5. **A cap, not a hang stop.** `ci_job_run` passes only `timeout=LINT_SECONDS` (merge.py:3857), and the touched-tests loop shares that bound with no stop (:4309, :4332).
6. **A cut leaves children running.** `sh` kills only the direct child, and on Windows `kill_tree` walks no tree (_nowindow.py:191-198). The 68 leftover processes and the locked merge-wt folder raise load for the next lint.
7. **Unmeasured:** a lint-lifted merge may not heal a stale records page (merge.py:6432, `lint_lifted`). How often that refuses is unknown.

## Measure first (no build; each bounded by a 900 s Bash timeout, through verdict)
- **M1:** `python bin/ci-job checks --lint --plan --base origin/main` maps step index to name. Then run the five worst suites alone with `-v`, one at a time. Sort each as failing, slow (process start cost) or stalled.
- **M2:** one `merge <pr> --lane-lint` on an idle Mac and one in a cloud session, on today's main.
- **M3:** one `merge <pr> --ready` on Windows for a small diff, after the scope skip.
- **M4:** hours main was red in the last 7 days (REST read), to weigh stopper 4.
- **M5:** run `--ready` after a lint PASS on the same head and count the `PASS (cached)` rows.

## Lanes (smallest set, in order)
- **L1 `win-lint-suites-pass`** (after M1).
  - Files: the suites M1 names, tests only where the cause is a fixture. Candidates are lint/test_compliance_probes.py and lint/test_check_debt_retire.py (its child timeout is 1800 s, check_debt_retire.py:38).
  - Red first: each suite is red on Windows today.
  - Proof: `verdict python lint/<suite>.py`, 900 s.
  - Guards main: tests only; CI runs the same suites on Linux.
- **L2 `hang-stop-windows`.**
  - Files: hooks/_nowindow.py, bin/verdict:174-179, hang-stop.md:26.
  - Build: a Windows branch in `proc_table` and `tree_cpu` (ctypes, as janitor/sweep.py:1066 already does), `kill_tree` calling `taskkill_tree` (:209) on Windows, and the `nt` exclusion dropped.
  - Red first in lint/test_verdict.py: a silent idle child is stopped on Windows; a silent busy child is not.
  - Proof: `python lint/test_verdict.py -k hang` with VERDICT_HANG_SECONDS=4, 120 s.
  - Guards main: the stop reads unknown, never PASS (hang-stop.md:19).
- **L3 `lint-cap-to-hang-stop`** (after L2; includes reaping, same call sites).
  - Files: merge/merge.py:2673, :3857, :4309-4335; lanes-run-no-full-ci-job.md:27, :43; ci-job-caps.md:12; ci-hygiene step 8 timeout text.
  - Build: delete LINT_SECONDS; run each touched test through bin/verdict with the 600 s default; make `ci_job_run` end its whole tree on any exit path.
  - Red first in merge/test_lane_lint.py: class `TouchedTests`, a silent idle test reads HANG; class `LaneLint`, a run past the old bound keeps its verdict, and a stopped lint leaves no child and removes its worktree.
  - Proof: `python merge/test_lane_lint.py -k TouchedTests`, 900 s.
  - Guards main: a hang still refuses and no flag lifts it. Mutation shards keep their job caps (bin/ci-job:189). The caller's Bash timeout is the outer net for a silent poll loop (hang-stop.md:13).
- **L4 `lint-first-default`** (records only, after L1 to L3 and M2, M3).
  - Files: SKILL.md:167-169 and the step 8 per-lane text, brief.md:43-44, draft-until-reviewed.md:9.
  - New order: lint, then `--ready`, mark ready, `--confirm` at once. The PASS carries over the page commit and clean merges of main (lanes-run-no-full-ci-job.md:26).
  - Proof: `bin/cheap-lints main`.
  - Guards main: unchanged tool gates; a finished red run still refuses.
- **L5 `lint-pass-lifts-on-red-main`** (only on a yes to Q1).
  - Files: merge.py:5463, :6405 and the help text at :38, :6326; merge/test_merge.py class `RedMainBrake`; the two decision lines in premise 7.

**Ready mark and the 17 checks:** keep both. GitHub merges no draft, and the ready pass is what stops a PR that only CI would fail (lanes-run-no-full-ci-job.md:61). The lint already starts most of those steps, so M5 decides whether the rerun cache makes the pass near free.

**The four lint forms:** I take these to be cheap-lints, `--fast-checks`, the ready pass and `--lane-lint`; the brief does not define them. The first three already share `pre_ready_rows` (merge.py:5830). Folding further is a later lane, not in this set.

## What protects main and stable once the PR run no longer gates
- Main's push run after each merge reads the commits no run proved (push-skip-on-proven-tree.md:9).
- Stable moves only on green and by fast-forward.
- A red main is the top lane.
- The PR's own run still finishes after the merge. L4 should tell the lane to read it and treat a red as a top lane (assumed, within Q5 v).
- Named gap: a Windows-only break shows at the daily, and stable can pass it meanwhile (push-skip-on-proven-tree.md:71, owner-accepted "for now").

## Rollback
Each lane is one PR, undone by a revert PR. L3's revert restores the constant, and L4 is text. A bad tool change reaches sessions only after a green main run; `CLAUDE_SETTINGS_REF=main` stays as the recovery switch (stable-branch.md:27).

## Owner questions
**Q1. Lint PASS on a red main**
- Goal: one merge rule on a red or green main.
- Problem: while main is red, a lint PASS lifts nothing, so every lane waits about 77 min for its own run. Stake: the fast route is off exactly when merges pile up.
- Based on: no-merge-onto-red-main.md:11; merge.py:6405.
- Departs from: that line. It fits your 09:49 words.
- (a) The PASS lifts on a red main too. Gain: one rule. Lose: a PASS rests on a red base, so a new break hides behind the old one until the red line names it.
- (b) Keep it. Gain: no stacking on red. Lose: the fast route stops on a red main.
- Recommendation: (a), after M4.

**Q2. When a lane starts its local lint**
- Goal: lint first as the written default.
- Problem: the rule says start a lint only when it is likely to beat CI, so lanes skip it. 0 of the last 18 merges carried a PASS. Stake: each merge pays the full PR run.
- Based on: draft-until-reviewed.md:9, your Nov 20 "whatever's fastest".
- Departs from: that clause only.
- (a) Always lint first, under the load gate. Gain: merge in lint time. Lose: one lint per head even when CI would have won.
- (b) Keep the clause. Gain: no wasted lint. Lose: the default stays "wait".
- Recommendation: (a), once L1 to L3 land.

## Deviations
- No fetch: `git ls-remote` showed the local refs already current.
- No gh call, so M4 and the PR 4115 state are unread.
- merge-catch-up-plan.md was not read.

### Critical Files for Implementation
- C:\Users\ShivamSemwal\Clones\claude-settings\merge\merge.py
- C:\Users\ShivamSemwal\Clones\claude-settings\bin\verdict
- C:\Users\ShivamSemwal\Clones\claude-settings\hooks\_nowindow.py
- C:\Users\ShivamSemwal\Clones\claude-settings\skills\ci-hygiene\SKILL.md
- C:\Users\ShivamSemwal\Clones\claude-settings\docs\decisions\hang-stop.md

## Refuter verdict (12:01 CST Dec 1, 2026; Sim Manager's summary of its report): HOLDS WITH CHANGES
- Premises that fail: (1) stopper 2 in part: the lane brief already says lint first (skills/project-ops/templates/brief.md:43); only ci-hygiene step 9 (SKILL.md:167) says wait, and SKILL.md:61 is stale; (2) the suite names are not proven (compliance_probes.py:1704-1707 handles a 404 silently): unknown until M1; (3) L3's "outer net": hang-stop.md:13 says a poll loop falls back to its cap, and a background lane lint has no Bash timeout, so deleting LINT_SECONDS (merge.py:2673) leaves a silent poll loop with no stop.
- no-merge-onto-red-main.md:11 (a lint PASS does not lift a merge while main is red) is not in the owner's Q5 v words (:5); builder commit bf4bd10849 added it Nov 20.
- L1 holds, first; add a gate: a passing Windows lint must beat the 35 to 39 min PR run (draft-until-reviewed.md:15). Both suites run only on the Linux checks job (checks.yml:197-198, :329, :378). Simpler route named: run Windows lanes' lint on Linux (cloud or WSL), which gives up checking the lint on Windows.
- Reaping: split out and land first: taskkill_tree exists (hooks/_nowindow.py:209); kill_tree walks no tree on Windows (:195-198).
- L2 holds but does not move speed (the long steps printed F/E, so a hang stop would not cut them); it serves ruling R2 (hang-stop.md:7).
- L3 holds with changes: keep a large outer cap for silent poll loops (hang-stop.md:27); check_debt_retire.py:38 TIMEOUT 1800 is under the same stopgap, in no lane.
- L4 holds, can land first or beside L1; text only: SKILL.md:167 and :61.
- L5 gated on Q1, value likely small: the lint runs on the merge of the head with main's tip (merge-needs-current-base.md:26), so main's red inside the lint already fails it. M4 should count reds outside the lint.
- Q1 is the stale-decision protocol on no-merge-onto-red-main.md:11, not a new question: .claude/CLAUDE.md:44, draft-until-reviewed.md:9 and ci-hygiene SKILL.md:68 say first proof with no red-main exception.
- Q2 is already answered by draft-until-reviewed.md:9 ("whatever's fastest", "whichever proof of its head arrives first"); drop Q2 and reword step 9.
