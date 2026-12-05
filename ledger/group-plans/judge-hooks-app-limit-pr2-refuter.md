# Judge hooks app limit, second PR: refuter report

## Brief, word for word

C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\judge-hooks-app-limit-pr2-plan.md
(the task brief it answers, word for word: C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\judge-hooks-app-limit-pr2-brief.md)

## Plan, word for word

**Verdict: revise.** The plan reaches the outcome: no model-judge call left with a fixed limit. Its census, its use of the pre-PR-4277 margins (P4), and the deadline idea hold up. Four things change the acts.

The input has no extra parts. It was read against origin/main 5831b9c743. The plan read 9a9ee2f501, and the only change since then is 5 notes files, so its line numbers still match.

**Premises**
- P1, ruling 92 means a bandaid now and measured cuts later: holds. `docs/decisions/outsider-fixed-numbers.md` still says the fail-closed margins wait for the owner.
- P2, PR 4277 (judge kills to 600 s) moved the 6 hook kills plus the reply judge, prose judge and spawn check: holds. All judge hooks carry 600 in `settings.json`. `call_judge.py:236` reads `spawn_timeout()`. The `QUESTION_TIMEOUT` 60 (`:83`), `PAST_RULING_TIMEOUT` 60 (`:155`) and `REPEAT_TIMEOUT` 45 (`feedback_guard.py:1232`) literals are still fixed. So are `MODEL_TIMEOUT` 25 and `WORDING_TIMEOUT` 30 (`sendmessage_state.py:63,65`).
- P3, a cut judge lets the act go on: holds. `guard-hooks-fail-closed.md:10` says no guard carries `onFailure`, and `hooks/test_wrappers.py:1185` goes red if one does. So the "add onFailure: block" route is closed.
- P4, use the margins from before PR 4277: holds. It is the only reading under which anything moves.
- P5, an old session may keep its 70 s or 80 s kill: unknown. The probe saw a timeout edit picked up live (1.8 s) and a link swap never picked up. How the install moves `stable` decides which case applies, and I did not read the install.
- P7, cost_probe swaps out the whole model call: holds (`testing/cost_probe.py:255`).
- **T4's premise "no case pins 25/30": fails.** `hooks/test_sendmessage_state.py:1306` and `:1339` both assert `[25, 30]`, and `:1314` is the PR 1 control. Under decision `test-practices` P12 (extend before add), re-point these cases. Do not add new rows.
- The line "keeps main's behaviour, so no question": fails, by the plan's own text. Section 2 names a safety hole that main does not have. A stuck past-ruling call plus more than 20 s of later Stop checks gives a silent pass, where main gives an Unvetted block. Brief item 8 asks for a question wherever the work departs from main. So either close the hole (size that margin from measured post-call work) or bring the question. Filing it as a note alone does not meet the brief.

**Simpler route**
- **Do not build a second home for the elapsed-time budget.** `hooks/guard_merge.py:548` `ready_budget_left()` already does this: `command-hook-timeout` row, minus a margin row, minus time since the hook started. Move that logic into `hooks/limits.py` and call it from both places. The plan's new `judge_seconds_left` is a copy, which rule `building-one-home-per-capability` (one home per capability) bars without a stated reason. This costs nothing.
- **Put the margins in `hooks/limits.json` rows, not literals marked `time-pinned-ok`.** `outsider-fixed-numbers.md` says each number that cuts a run is one row there. Its one precedent margin, `ready-hook-cleanup`, is a measured row (1.215 s, 40 samples). This costs four rows, or one row if the margins are merged.
- Also note: with time-since-start subtracted, a margin only has to cover post-call work and start-up. The old 10/20/15/3 values also paid for pre-call work, so under the new form their numbers have no basis. They are safe because they are larger than needed. The SendMessage 3 s margin is the exception (next section).

**Gaps**
- **The log lock eats the SendMessage margin.** `guard_core.LOG_LOCK_WAIT` is 2.0 s (`hooks/guard_core.py`, just below `record` at `:2308`). The plan adds one `judge-call` line inside `invoke_model`. With a 3 s margin, the order becomes: busy call ends at the deadline, its log line waits up to 2 s, then the refusal line waits up to 2 s. That passes 600 s under log contention, the app cuts the hook, and the held wording refusal is lost. The plan's "Same outcome as main. No hole." misses this. Fix: count the log writes inside the margin, or write the call line after the verdict is out. The same issue exists in smaller form for the 10 s and 15 s margins.
- **Logging in local_time is extra scope.** Pick 93a puts the typed-prompt hook out of this PR. `call_judge.py` already says its 20 + 8 s of model asks may pass its 30 s limit. Adding up to two lock waits makes that worse. Drop `log_as` from local_time's three call sites, or name the change as a departure from 93a.
- A refused call writes two lines with the same durations: the existing refusal line and the new `judge-call` line. Owner ruling 86e says the durations "stay on the line it already writes". This is defensible, because the reader then filters one rule. But the plan should say so, and the double write feeds the lock problem above.
- The merge gate (PR 4310 installed on both machines, or the coordinator's word) is a new wait the brief does not ask for. The brief lists step `hook-changes-live` (settings that running sessions reload) as staying out. The guard's own case accepted this window instead (ruling 64c, in `guard-hooks-fail-closed.md:10`). Keep the gate only if P5 is confirmed. Otherwise follow the 64c precedent and name the window.
- Collisions with open PRs: unknown. My brief names no `gh` call, so I made no REST read.

Files:
- C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\judge-hooks-app-limit-pr2-plan.md
- C:\Users\ShivamSemwal\Clones\claude-settings\hooks\guard_merge.py (`ready_budget_left`, line 548)
- C:\Users\ShivamSemwal\Clones\claude-settings\hooks\test_sendmessage_state.py (lines 1306, 1314, 1339)
- C:\Users\ShivamSemwal\Clones\claude-settings\hooks\guard_core.py (`record`, `LOG_LOCK_WAIT`)
- C:\Users\ShivamSemwal\Clones\claude-settings\docs\decisions\outsider-fixed-numbers.md
