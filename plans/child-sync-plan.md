# Child-repo auto-update plan (Plan agent, Opus, 18:26 CST 2026-11-25)

The child-owned files are what lag. Code and settings the parent supplies already reach each child: shared actions reach four children fully and home partly through `@stable`. The layout comes from the parent's `lint/layout.json`, and the merge tool fills in missing `stamp.json` fields with defaults. So the best route is a new probe group, run from the `claude-md-cites` action at `@stable` in each child's CI and printed at each session start.

**Premises**
- P1 [ruling] Nearly every child already adopts claude-settings. Source: owner, 18:17 Nov 25. Checked 2026-11-25. Holds for 7 of 8: each has `stamp.json`, the `"rolled-out"` mark in `.claude/layout-extras.json` and `claude-md-cites`. sillage has none. These are reads of local checkouts; some are a week old.
- P2 [notes] `docs/children.txt` exists. **Fails** on main. It is only on the unmerged branch `child-list-reader` (PR 3947, the child list, open).
- P3 [notes] A decision `repo-files-override-defaults` exists. **Fails**: no record has that name. The nearest behaviour is the merge tool filling `MERGE_DEFAULTS` and printing "leaves out X" (merge/merge.py:2760, :2969).
- P4 [ruling] Q20 (15:14), the 15:27 exemption ruling and the 15:02 ask, all Nov 25. **Unknown**: neither main nor `origin/roadmap` `roadmap/rulings` holds them. NO HOME YET.
- P5 [notes] Children need a hand sweep. **Fails in part**:
  - q_max, banchi, degen and mailaudit use only `@stable` pins.
  - home pins `ci-done-comment` and `zizmor` at bedbce7b.
  - joyous and ios-adblock are pinned to SHAs.
  - Page-code lag already prints at start (hooks/session_start.sh:565-585).
- P6 [read] Three files still teach SHA pins: skills/ci-hygiene/SKILL.md:285, skills/ci-hygiene/snippets.md:152 and skills/ios-apps/templates/.github/workflows/ios.yml.tmpl:63 (an Oct 27 SHA). Holds. Every new child starts out lagging, so fix these first (docs/plans/r42-part2-design.md:16).
- P7 Whether the lane lint runs a child's `claude-md-cites@stable` step: **unknown**. Its `--pinned` passage names only code-check, zizmor and ste-lint (decision `lanes-run-no-full-ci-job`). A child merges on whichever proof comes first, its CI run or a lane-lint PASS (M3). If the lane lint skips the step, a CI-only probe can be bypassed.

**Ideas.** All four share one probe: a new group `lag` in `GROUPS` (lint/compliance_probes.py:1804). It compares the child's tree against stable, never main, and looks for missing layout kinds (:256-311), required stamp fields, SHA pins and exemptions.
1. **Lag probe in child CI.**
   - Trigger: every child PR run and main run.
   - Does: a fourth step in actions/claude-md-cites/action.yml:20-32 runs `lag` from the action's own checkout, prints each item and fails the job.
   - Cost: one Python start per run (unmeasured). Extends the three probe steps that action already runs.
   - Risk: when stable moves, every open child PR turns red at once (the 2026-11-08 q_max incident). It also misses any child still pinned to a SHA.
2. **A line at session start.**
   - Trigger: SessionStart in any repo.
   - Does: prints "this repo lags claude-settings: N items" and the fix command into the session's context. This is how the Q20 teaching would land at start-up.
   - Cost: one local Python start, the same as the page-stale line. Extends hooks/session_start.sh:565-585 and :507.
   - Risk: it only prints. The hook has a 10 s timeout. In the cloud it is only as fresh as the install (settings.json:190). It is the only trigger that reaches sillage.
3. **The merge tool refuses a lagging head.**
   - Trigger: `merge <pr> --ready` or `--confirm` in a child repo.
   - Does: runs `lag` on the head and refuses. The remedy: fix it in this PR, or name `rule:<id>` with a reason. This is the 15:02 failing check.
   - Extends `load_config` validation (merge/merge.py:2948-2957) and the pre-ready run (:5638-5700). It closes the P7 gap.
   - Risk: it blocks urgent work that has nothing to do with the lag. Debt `old-merge-tool-refuses-stamp` shows the reverse lag, an old merge tool refusing a new stamp.
4. **Fix mode writes the child's own PR.**
   - Trigger: the line from 2 or the refusal from 3.
   - Does: writes only the mechanical fixes (missing folder or file, stamp field, SHA pin to `@stable`) on a child branch and opens a draft PR there. Other items go to lanes, ranked by skills/compliance-check/SKILL.md:94-99.
   - Cost: one lane per lagging child, and only when a session works there.
   - Risk: a wrong automatic fix ships. Each fix kind needs tests that are red first (P2) and cover the cases the rule allows (P11).

**Simpler route:** give each new shared field a parent default, as `MERGE_DEFAULTS` already does. Most changes then never lag, and only required child-owned files need `lag`.

**Ranking:**
- First: fix the P6 templates and move the joyous, ios-adblock and home pins to `@stable`.
- Then 1 and 2 together: one probe, with CI forcing the fix and session start teaching it.
- 3 only if P7 shows that CI can be bypassed.
- 4 as the remedy the lines in 2 and 3 name.
- Last, and rejected: a claude-settings merge opening one PR per child. It needs PR 3947, decision `action-pins-follow-sessions` ("Why not a bot") argues against it, and Q20 says children clean up after themselves.

**Open for the owner:**
- Which side goes red: the claude-settings PR that ships a structure change, or the child's run.
- Warn first or fail at once when stable moves.
- `stamp.json` fields and `readyChecks` have no `rule:<id>` an exemption could name. The supersede probe checks neither the reason nor staleness (decision `compliance-defined`, "Not mechanized").