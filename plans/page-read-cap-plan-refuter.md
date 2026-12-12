# Refuter verdict on page-read-cap-plan.md (returned 21:20 CST, word for word)

**Verdict: revise.** Route C (take the page verdict from the ready pass) is sound, and every code premise I checked holds. Two things change the acts. First, deleting the 40 s cap (60a) does nothing until 59a lands. Second, a simpler route removes the live read entirely.

**Extra parts:** one. Line 35 of the plan file is a harness note about neutralized tags, inserted inside the plan text. It is not the planner's words. I judged the plan without it.

**Premises** (checked on origin/main 7184ea6b5c; the plan's base 38a2326bf2 is an ancestor of it)
- P1 holds. The cap, cleanup, budget and `_READY_START` are at `hooks/guard_merge.py:478-481`. The min() is at :553.
- P2 holds, but the count is off. guard.log has 11 "page read unknown" denies on Dec 1, not 12, and 2 on Dec 2. All 13 are Bash `gh pr ready` calls.
- P3: slow, not hung. Unmeasured beyond the transcript claim, which I did not re-read. The generator is the same one: `merge/merge.py:314` (RECORDS) and `run_records` at about :2648.
- P4 holds (`docs/decisions/guard-hooks-fail-closed.md:5,10`; `hooks/test_wrappers.py:9,128`). The docs claim about `onFailure` and v2.1.295 is unknown, since I did not fetch the docs.
- P5 holds. hang-stop covers CI and lane lint steps only, with N 600 s.
- P6 holds. `ready_budget_left` starts its clock at the first call (`guard_merge.py:484-488`). `sweep_dead_folders` does its listdir, process-hold read and rmtree outside `sh()` (`merge.py:3441-3456`).
- Route C's safety premise holds. The draft step prints the pass line after the page commit (`merge.py:6273-6274`, then `:6024`) and pushes after that (`:6276`). The lines a run with no ready checks prints each name a head the page rule would call current or skip (`:6243-6282`). A pass on a non-default base maps to the head through the dry-merge line (`:6149`). Corner case: GitHub retargets a stacked PR to main, and the head already holds main's tip. Then C trusts a pass made on the other base. The confirm heal covers it (`docs/decisions/records-index-at-merge.md` about :36), and the mark rule accepts that pass today anyway.
- **Unstated premise, fails:** "60a gives the page read more time." Today `min(40, budget_left - 10)` equals 40 at the first read, because 50 - 10 = 40 (`guard_merge.py:553`). Deleting the cap changes nothing until 59a raises the budget. Red test 4 ("a 45 s read with budget left reads current, red today") cannot go green on 60a plus 34d alone. The plan orders the change after 34d (the one head read) but not after 59a (the derived budget) or 58b (the 600 s kill).

**Simpler route**
- Under C, the page rule's verdict equals the mark rule's whenever the transcript can be read. The live read survives only for a missing or unreadable transcript. Claude Code always passes `transcript_path`, so that path is close to dead code. It still keeps the worktree, the 10 s cleanup term, the sweep hang from question 3, and test 4.
- The simpler route drops the live read. On no transcript, the page rule allows, as the mark rule already does (`guard_merge.py:2626`). The confirm heals a stale page with one page commit and skips the full CI run (records-index-at-merge, about :30-36).
- What it gives up: a mark with no transcript on a stale page is caught at the confirm, not at the mark. That frequency is unmeasured.
- What it gains: no worktree inside the hook. 59a needs no measured cleanup time. Question 3's leftover hang (the sweep running to the 600 s kill) goes away.
- It narrows rule records-page-ready, so it needs the owner's grant under the stale-decision protocol. It should be an option in the owner question.

**Gaps**
- Missing: sequence the change after 59a, not just 34d, or rewrite test 4 to patch the budget. As written, the plan claims test 4 is "red today" with no path to green.
- Missing: under C both rules need the transcript read and the pass scan. The plan keeps the shas per process, but it should say the agent-file scan runs once. Today `_ready_pass_shas` reads agent files while budget is left (`guard_merge.py:2795-2797`). Run twice, the second scan sees less budget and can count fewer passes.
- The probe for 58b's re-check debt has three faults:
  - Both calls (`echo`, `date`) are read-only, so the app may run them side by side whatever the hook does. The probe needs a non-read-only second call too, or it conflates the two cases.
  - "No file written" is false. The scratch `settings.json` and the hook script are both files.
  - The probe settles latency only, not safety. A PreToolUse deny is that call's own result, and each sibling call runs its own guard. The debt record should say so, so it is not read as a safety hole.

Files:
- C:\Users\ShivamSemwal\Clones\claude-settings\hooks\guard_merge.py
- C:\Users\ShivamSemwal\Clones\claude-settings\hooks\guard.py
- C:\Users\ShivamSemwal\Clones\claude-settings\merge\merge.py
- C:\Users\ShivamSemwal\Clones\claude-settings\docs\decisions\records-index-at-merge.md
- C:\Users\ShivamSemwal\Clones\claude-settings\docs\decisions\guard-hooks-fail-closed.md
- C:\Users\ShivamSemwal\Clones\claude-settings\docs\debts\ready-mark-read-timeout-refusal.md
