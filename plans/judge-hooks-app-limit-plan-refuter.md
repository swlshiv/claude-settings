# Refuter verdict: judge hooks to the app's 600 s limit

## Brief, word for word

C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\judge-hooks-app-limit-plan.md

## Plan, word for word

**Verdict: revise.** The plan reaches the outcome, but it delays the move for three hooks that could take it now. Its reason for two PRs rests on a premise the hooks doc disputes.

**Extra parts:** none. The task brief arrived as a file path, not word for word. I judged it from `judge-hooks-app-limit-brief.md`.

**Premises**
- **Holds:**
  - **P1, the 600 s row:** limits.json:24-32.
  - **P2, ruling 58b (the guard's 600 s kill):** settings.json:326 and the s43880 test (the guard timeout pin).
  - **P3, hang-stop R2 ("no arbitrary time limits"):** hang-stop.md:7.
  - **P4, the dropped duration fields:** decision_watch.py reads only `result`.
  - **P9, the margin clash:** outsider-fixed-numbers.md:106 says margins wait for the owner.
  - **P10, the hooks doc:** I re-read it. Async timeouts are not enforced. Matching hooks run in parallel. A timed-out sync hook renders no decision. UserPromptSubmit defaults to 30.
- **Stale since the plan, P6, PR 4264 (reply judge 45 s):** it merged after the plan's read, so main is now cdd7b3497c. Main has row `reply-judge-model-seconds` (45, owner-picked), a Stop kill of 50, and reply_judge.py:460 reads the row. The plan's section 1 still says 25 and 20. The plan's Next condition ("after 4264 merges or closes") is met.
- **Unknown, and it carries the split, "a running session keeps the hook kills it read at start":** guard-hooks-fail-closed.md says this, citing an Oct 25 incident. The hooks doc says: "Direct edits to hooks in settings files are normally picked up automatically by the file watcher." If the doc holds for this setup (settings.json is a symlink to stable), the split guards nothing. The brief's default of one PR would then apply. A short probe in a scratch session settles it.
- **Unknown, "600 is the app's limit":** the doc gives 600 only as a default and names no cap. settings.json:496 already carries 3600, though that hook is `asyncRewake`. Q1 (c) depends on whether a sync hook over 600 is honoured.

**Simpler route**
- **Fail-open judges:** the prose judge (prose_judge.py:101-103), both sendmessage calls (:357) and the call judge's spawn path (call_judge.py:505-507) end a timeout with exit 0 and one stderr line. That is the same outcome as an app kill.
  - Their inner limits can go straight to the row in PR 1. They need no margin and no wait for old sessions, because an old 45 s or 50 s kill still gives the same pass.
  - This gives the owner's "now" to three more hooks.
- **Fail-closed judges:** a margin matters only where the judge's own timeout answer differs from a kill:
  - report_guard: Unvetted block (report_guard.py:3820).
  - call_judge on a question: Unvetted (call_judge.py:503).
  - feedback_guard: the "not checked" note (:1557).
  - local_time: its override grants nothing on a timeout. Under Q2 (b) its kill stays 30 anyway.
- **What the route gives up:** the stderr "failed open" line on a fail-open call that runs past 600. Today nothing reads that line.
- **Result:** PR 2 and Q1 shrink from "6 callers plus the sendmessage join" to 2 or 3 call sites.

**Gaps**
- **TREE_REAP missing from the tail (the 5 s wait after a cut):** with `tree=True`, `_nowindow._reap` waits up to 5 s after an inner timeout. The formula row minus tail minus elapsed must also subtract that 5 s, or the margin is short by up to 5 s. The plan measures the tail from launcher start to exit, which leaves this wait out.
- **PR 2 has no trigger:** "after old sessions are gone" names no event, and the plan says how PR 4210 judges it is unknown. The 58b precedent (PR 4210, move 2) is itself still unmerged. Name a closing condition, or settle it with the probe above.
- **Sections 1 and 6 need a re-read on cdd7b3497c:**
  - The reply judge row is now an owner-picked row on main. Deleting it is a rewrite of a live owner-ruling row, which 86e covers ("replaces 81b's 45 s").
  - reply-judge-samples-never-refuses now holds PR 4264's text.
- **No gap here:** the s43880 scope through `model_table` catches local_time (UserPromptSubmit, agent-model-cap.md row 79). Its `--agent` and `--page-note` entries fall under other events, so it adds no false scope.

Files read:
- C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\judge-hooks-app-limit-plan.md
- C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\judge-hooks-app-limit-brief.md
- On origin/main: docs/decisions/guard-hooks-fail-closed.md, docs/decisions/outsider-fixed-numbers.md, hooks/limits.json, hooks/decision_watch.py, hooks/_nowindow.py, hooks/call_judge.py, hooks/prose_judge.py, hooks/sendmessage_state.py, hooks/feedback_guard.py, lint/report_guard.py, lint/hook_catalog.py
