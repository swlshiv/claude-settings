# Revised plan for step:cite-resolver-one-home (101c, all four raises): brief pointer and plan, for a refuter

## Brief, word for word

C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\cite-resolver-one-home-brief2.md

Read that brief file whole and follow it. It names three more files to read first.

## Plan, word for word

**Revised plan for step:cite-resolver-one-home (101c, all four raises). It is complete for the four, and it adds one slice outside them.** Build order: Prior work first, then brief-claim, then plan-refuter. Cite-by-id has no incident, so I ask before it is built. None of the four would catch the Dec 4 incident. Its catcher is a fifth small slice: extend the reply judge. All reads are on origin/main 1a5075c315.

**Premises**
- P1 [ruling] Plan all four, build one PR at a time (101c). Source: owner 14:11 CST Dec 4, home NO HOME YET. Checked never. Holds per the brief.
- P2 [read] The resolver extends `hooks/ruling_home.py`. Source: guard_handoff.py:348-354 (a guard module, lazy import), ruling_home.py is itself the Stop hook (settings.json:162), feedback_guard.py:193, check_plan_refuter.py:31-36 appends `hooks/`. Checked 2026-12-04. **Holds**, but guard.py itself does not import it.
- P3 [read] A `step:` resolves against the record branch and the sheet. Source: ruling_home.py:396-418 skips ledger refs on purpose; the sheet is on `origin/ledger/sim-manager` (bin/push-ledger:3, `show-ref`). Checked 2026-12-04. **Holds only as a separate read.** A new step may not be pushed yet, so a miss is `unknown`, never dead.
- P4 [read] The first raise does not wait for caller moves. Source: feedback_guard.py:225 and guard_handoff.py:354 already call `resolve_values`. Checked 2026-12-04. **Holds.**
- P5 [read] The decision says "No git read" and lists `n/a` as a hole. Source: spawn-searches-existing-builds.md:15, :20. Checked 2026-12-04. **Holds.**
- P6 [read] New reads go in a family module. Source: .claude/rules/hooks.md:30-35; `prior_work_agent_hit` sits in the dispatcher at guard.py:1862. Checked 2026-12-04. **Holds.**
- P7 [read] Brief-claim reads only builder and test-author briefs. Source: guard.py:1618 and :1855-1859 (the brief's :1849-1853 has moved). Checked 2026-12-04. **Holds.**
- P8 [read] The transcript reader the plan uses for `none` (`searches` plus `agent_searches`) can match a probe. Source: search_claims.py:37 (`Search` keeps word stems only), :436-457. Checked 2026-12-04. **Fails.** The command text is the job of `_transcript.tool_uses` and `tool_results` (lint/_transcript.py:139, :151).
- P9 [read] "Rewrite in place lives only as two rules." Source: cull-rules.md:11 and :28 (`Home: rule:speak-rewrite-superseded-in-place`). It is already a member of guard-overrides.md:10 and records-prose.md:42. Checked 2026-12-04. **Fails.** A record exists, which opens a simpler route (Q3).
- P10 [read] building.md has 26 members and holds two of the three pieces. Source: building.md:7-32, :8, :21. Checked 2026-12-04. **Holds.**
- P11 [read] `check_plan_refuter` reaches the plans being made. Source: layout.json:37-38 (`docs/plans` only). Ledger group-plans holds 102 plan files and 57 refuter files, with 0 `Refuter:` lines (measured with ls and grep). Checked 2026-12-04. **Fails.** The practice is a refuter file beside the plan, in a folder the check never reads.
- P12 [notes] The Dec 4 claim was in a reply, not a brief. Source: brief2. Checked never. reply_judge.py:119 `MAIN_CLAIM` does not match "exists on main". It only notes and never refuses.

**1. The refuter's fixes, applied**
- **Unknown.** A missing PR, branch, commit or other-repo name gives `unknown` and passes. Only two things can be `dead`:
  - A path. It is dead only when the line names no rev, its first folder is a top-level folder of origin/main, and no non-ledger ref holds it.
  - A record slug. It is dead only when the slug is in neither the cwd repo nor the install root (`shared_names.install_root`), because these rules load in every repo.
- **The PR lookup is dropped.** A PR can only come back `real` or `unknown`, and both pass, so no PR lookup can change a verdict. Its cost is 0, and the scan over 23,724 commits never runs. This is simpler than pricing it.
- **The honest none.** The words come from the line itself: `Prior work: none found for &lt;words&gt;`, cut by the Sheet-check term splitter (search_claims.py:50).
  - Builder: backed only by `every_state_pr_search` (:582), from `_pr_all_listing` (:243). Searches from this session count, and so do its agents' through `agent_searches` (:460), read only when the session's own searches leave it unbacked (the pattern at guard_search_claim.py:96-101).
  - Test-author: `none` means no covering case (decision line 12), so a PR search is the wrong backing. Back it with `item-search --in &lt;suite&gt;` reporting 0 hits (search_claims.py:376). This needs its own check, because `backed()` demands `s.sheet` (:490-497).
  - False-alarm class: `_calls` reads only Grep, Read, Bash and PowerShell (:346-363). An MCP PR search or `merge --touches` backs nothing, so an honest none from a cloud session refuses. The fix: read the MCP PR-search tool calls. Their names are unknown.
  - Departs from: decision line 12, form `none found` — the line must name its words.
- **Cost of the Prior work raise.** A line that names only PRs, commits or branches costs 0 git starts. Paths and slugs take one `resolve_values` batch: 1 `cat-file`, plus `for-each-ref` and 1 more `cat-file` on a miss (ruling_home.py:47-55). A `path::case` is a file read with no git (`citation_problem` exists_only, rule_audit.py:241-301). A transcript is read only for a `none` line. Seconds are unmeasured. A CostTests class (pattern at hooks/test_answered_claims.py:602) pins the process count, and timing the guard on the replay measures seconds.
- **Decision rewrite.** The raise PR rewrites spawn-searches-existing-builds lines 12-15 and 20 in place.
- **Family module.** Add a new `hooks/guard_prior_work.py` with `hit(call)`, plus its `FAMILIES` and `GUARD_MODULE_FAMILIES` rows (hooks.md:33). It takes `prior_work_agent_hit` (guard.py:1862) and the guard.py:3963-3967 call site, plus `prior_work_named` and `prior_work_lane_hit` (guard_merge.py:3955-3990). guard.py only loses lines.

**2. What "real" means for each check**
- **Prior work.** As in section 1. `n/a`, `-`, `tbd` and placeholder-only lines refuse. Any other text passes unless a path or slug in it is dead. Strict "must name a thing" would refuse real lines like "a test author added the red cases", so it is not used.
- **Brief-claim.** A probe counts as run when a Bash or PowerShell call in this session, or in its agents, holds the probe's command (spaces normalised) and its result text holds the probe's result line. The new reader goes in lint/_transcript.py, the one transcript home. It reads only briefs that already carry a probe row (guard.py:1830-1852), so other briefs cost nothing.
  - Dec 4 incident: **not caught.** It was a reply, and the verb ("exists") is not in the verb list (guard.py:1619).
  - The catcher is slice R: add existence phrases ("is on main", "exists on main", "main has") to `MAIN_CLAIM` (reply_judge.py:119-136). It writes a note and never refuses.
  - The probe-match false-alarm rate (a `verdict` wrapper, a probe copied from a handoff) is unmeasured.
- **Cite-by-id.** Ids in fixed positions resolve: `decision &lt;slug&gt;`, `debt &lt;slug&gt;`, `rule:&lt;id&gt;` through rule_audit.py:424 and :470. A `step:` is unknown on a miss (P3). **Incident: none found** in a grep of docs/debts, docs/notes and docs/decisions. Under rule `building-guard-needs-incident` it should not be built until one exists. Cost: one batch per message that holds an id.
- **Plan-refuter.** There is no git trace of a refuter run. Each trace below is a guess.
  - (a) A refuter file beside the plan. For ledger plans, a new check_ledger rule pairs `&lt;x&gt;-plan.md` with `&lt;x&gt;-refuter.md`, at 0 git starts because the folder is already read. For docs/plans, one more `cat-file` per plan. Guess: it proves a report exists, not who wrote it.
  - (b) A transcript read of an Agent call of type refuter whose prompt names the plan path. It can only run in a hook, since CI has no transcript. One transcript read per plan write. Guess: a compaction or a change of session loses the trace.
  - Incident: none. plan-needs-refuter.md:34 calls it a "likely risk".

**3. Order.** Each PR merges alone on its own green run or lane-lint PASS (merge-practices M3), and findings go into note files (M7). For tests:
- Extend the existing cases first (test-practices P12): `prior-work:` in tests/guard/s40805-role-model.py:1591-1597 (15 cases) and s42910-lane-step-pr.py (5 cases); brief-claim in tests/guard/s28508-rule9.py (106 cases).
- Show them red with `bin/red-run` (P2), with a `Case:` trailer (red-run-trailer item 10, :18).
- Each refusal names its rule (P3), and the cases the rule allows pass (P11).
- Replay the sample before the next PR starts.

The PRs, in order:
1. **Prior work raise** (incident: the Nov 15 rebuilds, decision :7). It holds the ruling_home kinds, the none backing, the new family module and the decision rewrite.
2. **Slice R** (the Dec 4 incident). It runs beside PR 1 and is outside 101c, so I flag it.
3. **Brief-claim raise** (incident: PR #1581, brief-claim-has-probe.md:7, a brief written from memory of main).
4. **Plan-refuter raise**, trace by Q2.
5. **Cite-by-id**, only if Q1 says build.

**Sample**
- Source: [notes] the first planner's 807-line extract (scratchpad pw.txt). It mixes in quoted reason text.
- Pick: every 27th line from line 13 gives 30 lines; 1 is quoted reason text, so 29 are real.
- Every path in them resolves on main (one `cat-file --batch-check`), except a ledger path (line 12). It is `unknown` under the path rule above, but a naive any-ref check would refuse it.
- **Resolver-mode refusal rate: 0 to 3 of 29 (0-10%).** The 3 are `none` lines whose backing the sample cannot show. One of them reads "search PRs in every state for…", which is an order to search, so its refusal would be a true catch.

**4. Caller moves** (the brief's "folds"; I avoid that word because the glossary's "folded step", GLOSSARY.md:107, is a step status). None blocks a raise.
- Already callers: feedback_guard and guard_handoff.
- Not worth moving, because each reads a different tree and gains only an import:
  - check_prompt_rule_ids, check_glossary and compliance_probes (work tree, CI, no git).
  - check_artifact_cites (its own registry).
  - stale_cites STALE003/004 (the merge tool).
  - guard_review_log.py:65 (a missing commit may decide its verdict; unknown).

**Input Needed**
- **Q1, cite-by-id with no incident.**
  - Goal: your 101c ruling whole.
  - Problem: it is a guard with no mistake behind it. Stake: refusals on commits and PRs that catch nothing.
  - Based on [read]: a grep found no incident.
  - Departs from: 101c's "build one at a time" — the fourth is planned, but built only after an incident.
  - (a, recommended) Hold it until a note records a dead id in a message. Gain: no cry-wolf cost. Lose: three of four built.
  - (b) Build it last. Gain: the ruling whole. Lose: a refusal cost with no proven mistake.
- **Q2, the plan-refuter trace.**
  - Goal: a `Refuter` claim is real.
  - Problem: plans live in a folder the check never reads (P11).
  - Based on [measured]: 57 refuter files and 0 lines.
  - Departs from: check_plan_refuter's `Refuter:` line — a refuter file beside the plan, checked by check_ledger.
  - (a, recommended) A sibling refuter file. Gain: matches practice, runs in CI. Lose: it proves the file exists, not the run (a guess).
  - (b) A transcript hook. Gain: closer to the run. Lose: hook only, lost on compaction (a guess).
- **Q3, the concept home.**
  - Goal: your three pieces under one home (your words at 10:01).
  - Problem: building.md's scope line (:3) names four principles, and rewrite-in-place is none of them.
  - Based on [read]: P9.
  - Departs from: building.md's member list — it gains `cull-rules`.
  - (a, recommended) Add `- record: cull-rules` and widen the scope line. Gain: no code change, no new record. Lose: cull-rules also holds cull rules.
  - (b) A new concept page with three members. Gain: exactly your three. Lose: one more page.
  - (c) Let a concept page list a `rule:` as a member. That changes CONCEPT_MEMBER (hook_catalog.py:788), the render and unknown line (:1098-1107) and check_silent_undo.py:1060. Gain: rules join any page. Lose: a change to the shared renderer.
  - (d) A new decision record. Lose: it duplicates cull-rules' bullet (one record per question).

**Deviations**
- I ran `git fetch origin main`, as the brief allows.
- I read the scratch sample file the first planner wrote.
- I wrote no file and started no background task.

**Next:** a refuter reads brief2 and this plan. Unstarted: all five PRs, because nothing is built before the refuter and your answers to Q1-Q3.

Files: `C:\Users\ShivamSemwal\Clones\claude-settings\hooks\ruling_home.py`, `C:\Users\ShivamSemwal\Clones\claude-settings\hooks\guard.py`, `C:\Users\ShivamSemwal\Clones\claude-settings\hooks\guard_merge.py`, `C:\Users\ShivamSemwal\Clones\claude-settings\lint\search_claims.py`, `C:\Users\ShivamSemwal\Clones\claude-settings\lint\_transcript.py`, `C:\Users\ShivamSemwal\Clones\claude-settings\hooks\reply_judge.py`, `C:\Users\ShivamSemwal\Clones\claude-settings\lint\check_plan_refuter.py`, `C:\Users\ShivamSemwal\Clones\claude-settings\lint\check_ledger.py`, `C:\Users\ShivamSemwal\Clones\claude-settings\docs\decisions\spawn-searches-existing-builds.md`, `C:\Users\ShivamSemwal\Clones\claude-settings\docs\decisions\cull-rules.md`, `C:\Users\ShivamSemwal\Clones\claude-settings\docs\concepts\building.md`, `C:\Users\ShivamSemwal\Clones\claude-settings\lint\hook_catalog.py`
