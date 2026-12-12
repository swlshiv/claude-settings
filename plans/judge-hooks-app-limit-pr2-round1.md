# Judge hooks app limit, second PR: round 1 review report

## Brief, word for word

Round 1 of 3
Review draft PR 4326 in swlshiv/claude-settings (branch judge-hooks-app-limit-2, head 910e0c8c84aee094b4995d76ff2cf548fb2e2b42; confirm the head by REST). Guard or check: yes (it changes when model-judge hooks time out and what they log). Fetch the branch and read by `git diff origin/main...FETCH_HEAD`; switch no branch; edit nothing.

Context files, read whole (the third wins where they differ; they are the Sim Manager's working files, not rulings, except the quoted owner words in the first):
- C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\judge-hooks-app-limit-pr2-brief.md
- C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\judge-hooks-app-limit-pr2-plan.md
- C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\judge-hooks-app-limit-pr2-picks.md
Governing decisions on the branch: outsider-fixed-numbers (rewritten here), guard-hooks-fail-closed, hang-stop.

What the PR claims: six model-judge calls (question reviewer, page reviewer, past-ruling vetter, feedback repeat check, SendMessage busy judge, SendMessage wording judge) take their timeout from the time left of the 600 s command-hook-timeout row less a margin row less time since the hook's start; one home in hooks/limits.py, also used by guard_merge's ready budget; one guard-log line per judge call (rule judge-call) written after the verdict, for those six plus the reply judge, the prose judge and the Agent spawn check; local_time's three calls unchanged and unlogged.

Hunt bypasses and false alarms; do not replay passing runs (the recorded red runs are in the test commits' `Red-run:` trailers). Judge:
1. Safety holes against main: is there any path where the app's 600 s cut can come BEFORE a fail-closed judge's own refusal or Unvetted block, so an act main refuses or asks about goes through? Check for each of the six: work done before the call that is not counted in "time since the hook started" (where is `started` read: at process start or later?), work after the call that the margin row must cover (log lines under the 2.0 s log lock wait, later Stop checks, git reads), a negative or zero time left (what does the model call do with timeout <= 0?), a margin row that cannot be read (the builder says time left is then 0: confirm the judge then refuses by its own answer and does not pass), and the SendMessage deadline with both calls and the join. Are the margin values (5, 60, 5, 5, 5) enough for what each must cover? Name file and line for each claim.
2. The judge-call line: exactly one per call on every return path (verdict, timeout, error)? Written after the verdict is out, never between the model call's end and the refusal? Can a log lock wait or a log write error lose or delay a refusal? Is local_time really unlogged? Does a `noted` decision with rule judge-call disturb any reader of guard.log (guard_log_report, the cull report, pace or load-brake readers)?
3. One home: is the time-left logic in one place, with guard_merge's ready budget calling it and behaving as on main (compare the old ready_budget_left with the new call)?
4. Tests: can each new or re-pointed case go red for its named cause (look for an assert that cannot fail, a fake clock that hides the real path, a margin read that would pass for any value)? Is lint/test_settings_matcher.py's re-pointed case still proving each fail-closed limit sits strictly below the hook limit? Is the mutant anchor in hooks/mutate_guard.py pointing at a live line?
5. Records: does decision outsider-fixed-numbers quote the owner's 09:26 CST Dec 4, 2026 words exactly, mark 92b, 93a, 94b and the margins as picks and not rulings, and state only what the code does? Any record on the branch that still states an old limit?
6. Scope: anything in the diff beyond the owner's words and the picks file? Any fixed number outside hooks/limits.json?
You may run single cases through `verdict` where a point needs it. Do not run the whole hooks/test_feedback_inbox.py, hooks/test_handoff_wave2.py, the scope detector suite, merge/test_merge.py, hooks/test_guard.py, or the full `cheap-lints main`: the owner's rule for every agent; it wins over a general contract line.

Report in 25 lines or fewer: PASS or FAIL first; the full head sha; each numbered point in one or two lines with file and line; then findings F1.. each marked blocking or nit, each as a debt or a note with a slug of 32 characters or fewer.

## Plan, word for word

Done: FAIL, round 1 of 3, claude-haiku-5-5. Head 910e0c8c84aee094b4995d76ff2cf548fb2e2b42 (PR 4326, draft; REST confirmed).
1. App cut vs refusal: question, past-ruling and SendMessage refuse in time in normal work. A time left of 0 refuses (decision_watch.py:777-800). An unreadable margin row refuses (limits.py `hook_budget`). SendMessage holds: the busy call ends at the deadline, and two log lines take 4 of 5 s. Holes: F1-F3. `started` is read at main() entry, so imports are uncounted (F8).
2. Judge-call line: one per call on verdict, timeout and error (decision_watch.py:739-768), written after the verdict, never raises. Misses F1 and F7. local_time unlogged. Readers unaffected: guard_log_report adds a noted row and keeps deny totals; probe.py:170 and decision_watch.py:1208 match their own rules.
3. One home: limits.py `seconds_left` and `judge_seconds_left`. guard_merge returns the same value; its clock starts a few ms earlier, never later. PASS.
4. Tests: T1-T6 and the matcher go red on main by their fixed values, through the real hook path. Gaps: the matcher loop skips the past-ruling vetter (lint/test_settings_matcher.py); cost_probe's stub replaces invoke_model's wrapper, which only test_decision_watch pins. Mutant anchor live (call_judge.py:85).
5. Records: the 09:26 CST words quote exactly; 92b, 93a and 94b are marked as picks. Margins are not marked (F4). Stale cost line (F6).
6. Scope: no fixed number outside limits.json in production code (0.0 clamps only).
F1 blocking (other; debt `judge-timeout-line-lost`): prose_judge.py:40-42 and call_judge.py:254-258 take the whole 600 s row in sync hooks (settings.json:346, :366). The app cut at 600 comes first, so no outcome=timeout line is written. The test only stubs a timeout. Fix: a margin row for both, or drop the claim.
F2 blocking (silent failure; debt `limits-import-fails-open`): call_judge.py main's try (`call_timeout`, ~:539) turns a broken hooks/limits.py into a fail-open question. Main has no such path. sendmessage_state.py main (`import limits`, `limits.limit(WORDING_MARGIN_ROW)`, ~:347-357) sits outside any try, so a malformed limits.json crashes the hook and skips the wording judge. Fix: refuse on a failed read.
F3 blocking (other; debt `repeat-margin-misses-git`): feedback_guard.py:1872 runs judge_stop before problems() (~:1885), whose homes.prefetch starts up to 3 git reads at 10 s each (ruling_home.py:91). Row judge-margin-repeat-check (5 s) claims only marks and output. A stuck judge plus a git stall over 5 s cuts the Stop's blocks. Fix: size the row from problems(), or judge after it.
F4 blocking (other; debt `margins-not-ruling-92`): outsider-fixed-numbers.md "Not decided here" says the margins are set by ruling 92. question-reviewer-agent-hook.md and owner-feedback-inbox.md tie margins to it. The owner's words set none. The margins are unmarked picks, labelled outside-measured in limits.json. The "n = 67, median 0.0001 s" measure has no method or data on the branch or in the ledger. Fix: mark them as picks, drop the attribution, and state the method or call it unmeasured.
F5 blocking (other, test class c; debt `judge-line-repoints-need-ruling`): these re-points pin pick 94b, which the owner has not ruled on: test_reply_judge.py (ok-true case, CostTests counters), test_call_judge.py (spawn, page and question "writes no file"), test_report_guard.py `test_refusal_appends_one_guard_log_line`, test_prose_judge.py (allowed edit and write), test_sendmessage_state.py (reader case). Blocks until the owner rules.
F6 nit (note `reply-cost-line-stale`): reply-judge-samples-never-refuses.md Cost still says one append per finding.
F7 nit (note `judge-line-raise-path`): a raise inside _run_model writes no line, though invoke_model's docstring says every return path.
F8 nit (note `pre-main-time-uncounted`): pre-main import time is in no row. The past-ruling 60 s equals its stated budget (50 s git, 10 s lines) with no slack. Question and repeat keep about 1 s after lock waits.
F9 nit (note `wording-debt-delete-reason`): docs/debts/notes.md drops sendmessage-wording-judge-unrun with no reason. The 94b line now answers its question.
F10 nit (note `hook-started-fallback-full`): report_guard.py:3822 and feedback_guard.py:1493 fall back to now when HOOK_STARTED is empty, giving a caller outside main a full budget. Test-only today.
F11 pre-existing (debt `model-reap-unbounded`, not this PR's): decision_watch.py `_run_model` calls _nowindow.run without tree=True, so after a timeout Windows waits with no bound on a pipe an orphan holds. Main has it too. No main-tip run shows it yet.
Checks: REST head; fetch of the branch and main (read only); diff stat; code reads of the four hooks, guard_core, git_reads, ruling_home and _nowindow; CPython 3.14 subprocess (stdin is joined against the timeout, so bounded); Red-run trailers read, not replayed. No suite run, no edit.
Deviations: no probe run, because judging this branch needs its checkout and the brief says switch none. I also fetched origin main, read only.
Input Needed: owner rules on pick 94b (F5) and on whether the margins stand as picks (F4). Options: accept both, or drop the per-call line and restore the old pins. Recommend: accept 94b and mark the margins as picks.
Next: round 2 fixes F1-F5. F6-F10 become one note file each in docs/notes/. F11 is a debt on main's record.
