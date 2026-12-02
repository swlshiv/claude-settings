# guard.py split plan (Plan agent, Opus, 18:57 CST 2026-11-25)

**guard.py was already split, then grew back. Main a275c4ed64 has 16 `guard_*.py` modules holding 18,063 lines, and guard.py itself is 8,977 lines. The plan is to finish the owner's own split ruling, not to start a new one.**

Premises:
- P1 "the guard is one file" (owner chat). **Fails.** ce976e0432 pulled shared code into guard_core.py. 4fd6d58a4e ("guard split PR4") moved families into `guard_<family>.py`. Decision `guard-split-by-family` (one module per guard rule family, owner Oct 12–13) was deleted as "build done" in 706f1bc175.
- P2 "talk of splitting" (owner chat). **Holds.** After the split, guard.py held 1,852 lines (Oct 13). It reached 5,416 by Nov 8 and 8,977 today. New rules landed in guard.py, and no check stopped them. That missing check is the cause to fix.
- P3 "3924 collides with 3935, 3946, 3952" (brief). **Fails as a git conflict.** Their hunks do not overlap: 457 and 4644–4762, 2310–2622, 795 and 6139, 729 and 3955. GitHub reports none of the four as conflicting. 17 open PRs touch guard.py, and they meet in three shared places: 9 edit the header rule index (lines 2–642), 6 edit the import block (725–885), and about 7 edit the dispatch functions `judge`, `judge_shell` and `main`. Moving family bodies alone does not cut these.
- P4 "Q9(a) covers this split" (crosscheck F28). **Unknown.** Q9(a) names merge/test_merge.py and an audit of other files, not guard.py. The ruling that does cover guard.py is the deleted `guard-split-by-family`. I read it as still in force.
- P5 "suites pass unchanged" (brief). **Holds only for some families.** Tests set names on the `guard` module, so a caller moved out of guard.py would no longer see the patch:
  - hooks/test_start_check.py:92-95 sets `read_load`, `is_cloud` and `load_full`.
  - tests/guard/s22868-paths.py:348 sets `settings_roots`.
  - tests/guard/s30130-rule9.py:2659 sets `_expanded`.
  - hooks/test_guard.py:416 keys `("hooks/guard.py", "_read_memory")`.
  - lint/check_layout.py:37 and lint/test_layout.py:1720 pin `RECORD_LAYOUT_FILE` at guard.py:1990.
- P6 "no extra process or latency" (brief). **Holds, and the split should speed the hook up.** The hook runs guard.py as a script (~/.claude/settings.json:239), and Python never caches a script's bytecode. Compiling it costs 42–52 ms on every tool call (7 in-process runs). The `guard_*.py` modules load from __pycache__ (claude-settings-live/hooks/__pycache__).
- P7 "busy files go to back-to-back batches" (restart-plan.md:259-262). **Unknown.** I found no code for it in merge/ or bin/.

**Size today (main lines):**

| Part of guard.py | Lines |
|---|---|
| Spawn group: rule9/lane 3951–4316, brief 4317–4830, role-model 4831–5407 | 1,457 |
| Ask-alone, Opus spawn, audit cleanup 5662–5901 | 240 |
| diff / builder-refuse 3076–3950 | 875 |
| paths / role-write 2292–3075 | 783 |
| Checkout group: worktree-home, other-checkout, session-home (1482–1574, 7081–7649) | about 760 |
| Header rule index | 641 |
| write 898–1297 | 584 |
| `judge_shell` | 564 |
| scratchpad-owner 7650–8131 | 482 |

**Layout.** One `guard_<family>.py` per family in hooks/test_guard.py `FAMILIES` (line 130), as the deleted ruling said.
- New modules: guard_write, guard_model_cap, guard_session_home, guard_simulator, guard_handoff, guard_scratchpad, guard_readonly, guard_checkout, guard_diff, guard_pages, guard_spawn, guard_brief, guard_role_model.
- hand-made-worktree (1298–1458) goes into the existing guard_branch_worktree.py.
- Stays in guard.py: the loader (643–896), `judge_shell`, `never_lifted`, `judge`, `main`, and the families the tests pin (load brake 5408–5661, paths 2292–3075, cite 1990–2291). That leaves about 3,450 lines.
- Departs from "suites unchanged": moving those pinned families needs the patches above moved to the owning module. That takes guard.py to about 2,100 lines. This is the owner's call and blocks nothing.

**Dispatch shape.** Keep PR4's shape:
- guard.py stays the only entry point, and checks run in the same order.
- New modules go into `_FAMILY_MODULES` (guard.py:663) before `"guard_mask_script"`. tests/guard/s35642-fail-closed.py:221 pins the tail of that tuple.
- Each module loads inside the retry loop. Moved names are re-imported one per line, in PR 3952's format, so the 203 Markdown cites of guard.py names stay bound (lint/stale_cites.py STALE002).
- Rules added after the split are called as `guard_x.hit()`, so a new rule does not edit the import list.
- The last PR moves each family's rule-index entries into its module's docstring. guard.py keeps one line per rule, in check order.

**PR order.** Each PR is one family. A move never takes a range that an open PR edits, because a rebase cannot follow code into a new file.
1. Merge the ready PRs first: 3972, 3946, 3935, 3894, 2851. Then the outline tool (3939). Then 3952, which rewrites the import block one name per line and must land before any move.
2. Ranges with no open edits: write, hand-made-worktree, model-cap, session-home (7447–7649).
3. After each blocking PR merges or closes:
   - simulator, after 3972
   - handoff, after 3962 and 3894
   - scratchpad-owner, after 3659 and 2851
   - readonly, after 3770
   - checkout, after 3575 and 3328
   - diff, after 3286 and 3339
   - pages, after 3286 and 3328
4. Spawn, brief and role-model go last, after 3974, 3924 and 3952.
5. The header rule index split.
6. A regrowth check: it refuses any new top-level unit in guard.py outside the dispatch set. Proving it needs a red run first, plus test-practices P2 and P11.

Stale drafts (3286, 3328, 3339, 3575, 3659, 3709, 3789): rebase or close is the owner's call.

**Proof for each PR:**
- An ast check: every moved unit's `ast.dump` is identical before and after, and no unit is added or lost across guard*.py. Moved reason constants are therefore the same, so each refusal prints the same rule id and remedy.
- STALE002 at merge stays clean.
- The suites pass with no case removed or loosened (test-practices P9): hooks/test_guard.py, hooks/test_guard_protected.py, hooks/test_checks_never_raise.py, hooks/test_start_check.py, hooks/test_handoff_wave2.py, lint/test_layout.py, lint/test_guard_inputs.py, hooks/test_mutate_ci.py.
- The mutation anchor check: `find_anchor` (hooks/mutate_guard.py:5226) still finds each anchor once across the guard modules.
- Merge on a green run or a lane-lint PASS, on a head that merges cleanly (merge-practices M3). The outcome is lanes editing separate files (M7).
- A test-author adds each new module's `GUARD_MODULE_FAMILIES` row. hooks/mutate_guard.py counts as test code (guard.py:2311).
- A fresh reviewer reads round 1, because the moves change program logic.

**Import-time measure.** End-to-end timing cannot be read now: load average was 82 at 18:55. A Read call took a median of 1,010 ms, against 39 ms for a bare `python3`. Method for each PR:
- Run base and head in alternating pairs, 20 each, with a Read payload and a Bash payload.
- Set `CLAUDE_CONFIG_DIR` and `PYTHONPYCACHEPREFIX` to a scratch folder, and add one `-X importtime` run.
- Pass when the head median is at most the base median and the process-start count is unchanged.
- Cloud and Windows stay unknown: whether `guard.d/<id>/__pycache__` is writable there is unread.

**Risks:**
- Five reads use `_HERE` or `__file__`: guard.py:4890, 6538, 6754, 7010, 7030. An installed copy loads modules from `guard.d/<id>/` (guard.py:673-696), so a moved module's `..` path would point to the wrong folder, and repo tests cannot see that. Pass in the hooks folder, as `question_form.use_hooks_home(_HERE)` already does.
- A moved unit that reads a name only guard.py defines cannot import guard, because guard runs as the main script. Each PR runs a free-name check first.
- `__getattr__` (guard.py:891) returns the first module that holds a name, so a moved name must not already exist in an earlier module.
- Three Markdown line anchors fall past the new end of guard.py: notes `stale-merge-ref-ready-red` (:6915), `workflow-args-guard-notes` (:5934) and `guard-2321-mutants` (:3485). They are judged only in `--tree` mode. Whether that mode runs at merge is unknown.

Files: /Users/shivinate/Developer/claude-settings/hooks/guard.py, /Users/shivinate/Developer/claude-settings/hooks/mutate_guard.py, /Users/shivinate/Developer/claude-settings/hooks/test_guard.py, /Users/shivinate/Developer/claude-settings/tests/guard/s35642-fail-closed.py, /Users/shivinate/Developer/claude-settings/lint/check_layout.py
## Refuter (Opus, 19:02 CST): ACCEPT WITH CHANGES
Land the collision fixes first: (1) decision record plus a growth check refusing any new top-level unit in guard.py (red run first); (2) PR 3952 one import per line, then `guard_x.hit()` call shape, then the rule index split; (3) move families with no open edits; (4) move the rest as blockers clear, spawn group last. Proof per PR: ast.dump identical, suites unchanged, mutation kill count does not drop (GUARD_MODULE_FAMILIES rows), STALE002 clean, in-process import-time gate (not end-to-end medians). Add PR 3977 to the order; PR 3939 not a prerequisite; extra pin tests/guard/s39497-load-brake.py:228 (floor_hit). Decision guard-split-by-family was deleted as done (706f1bc175): no ruling in force. Collisions in judge/judge_shell remain after the split.

## Owner 19:09 CST: no growth check, no size budget
Fix the practice, not the size: restore the decision guard-split-by-family (it exists on main now, see decision guard-split-by-family; the "deleted" claim is stale) as the standing rule (a new rule goes in its family module; guard.py is the dispatcher only), make the dispatcher call `guard_x.hit()` so adding a rule never edits guard.py, and put that step in whatever a builder reads when adding a guard. Family moves stay; guard dedup in scope.
