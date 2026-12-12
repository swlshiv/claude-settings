# Judge hooks to the app's 600 s limit: brief and plan (Plan opus, Dec 4, 2026)

## Brief, word for word

Your brief is this file; read it whole and follow it: C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\judge-hooks-app-limit-brief.md
Repo: C:\Users\ShivamSemwal\Clones\claude-settings (read origin/main; the checkout may be behind). Read only. Do not run `cheap-lints` or any heavy suite.

## Plan, word for word

Verdict: the plan needs two PRs, not one. A running session keeps the hook kills it read at start (guard-hooks-fail-closed.md:10). If an inner limit near 600 s landed in the same PR, an old session that still holds its 70 s or 80 s kill would turn every slow call into a silent pass. So PR 1 moves the kills, and PR 2 derives the inner limits once old sessions are gone, the same split ruling 58b used for the guard (move 1, then move 2 = PR 4210). Nothing needs stopping: I started no background task.

**Premises** (main 08b7b5da6f)
- P1 [notes] 86e moves every model-judge hook to the `command-hook-timeout` row. Source: owner 01:38 CST Dec 4 (Mac mail). **Holds**: the row exists, 600 s (limits.json:24-32).
- P2 [read] 58b moved the guard. Source: settings.json:326, tests/guard/s43880-hook-timeout-row.py. **Holds.**
- P3 [read] hang-stop R2: "no arbitrary time limits, only hangs". Source: hang-stop.md:7. **Holds.** outsider-fixed-numbers.md:111 had parked the other hook timeouts on it, and 86e now rules them.
- P4 [read] invoke_model drops `duration_ms` and `duration_api_ms`. **Holds**: decision_watch.py:743-747 reads only `result`.
- P5 [notes] "the line it already writes". **Fails in part.** No judge writes any line on a pass. A timeout writes stderr only and has no envelope, so it has no duration fields. The feedback repeat check writes only a systemMessage.
- P6 [read] 81b's 45 s is in PR 4264 (head 6ce21a616). **Holds, not merged.** It adds row `reply-judge-model-seconds` and sets the Stop kill to 50.
- P7 [notes] 77c has a home. **Fails.** It is not on main or origin/roadmap. Only ledger open-work line 587 holds it.
- P8 [read] PR 4210 derives its budget from the 600 s kill. **Holds, unmerged** (branch ready-budget-derived-2: row minus `ready-hook-cleanup`, ruling 59a). Main still has `READY_HOOK_BUDGET = 50` (guard_merge.py:482).
- P9 [read] "Both the kill and the inner limit move" (the Sim Manager's reading). **Holds**: 45 s is an inner limit, and the words say "each limit". One record contradicts it in part: outsider-fixed-numbers "Not decided here" says a safety margin under an outsider number waits for the owner. That touches only the margin (Q1).
- P10 [read, hooks doc] Facts from the hooks doc that change the plan:
  - "its matching hooks run in parallel".
  - The doc says a timeout "Claude Code doesn't enforce" on an `async: true` command hook. So today the reply judge's only limit is its inner 20 s.
  - A sync hook that hits its timeout is cancelled and "renders no decision". That is the silent pass.
  - UserPromptSubmit's own default is 30, not 600.

**1. The model calls today** (each line: hook, its kill in settings.json, the call, its inner limit, what a timeout does)
- **report_guard** (Stop, kill 80, :145). Call `report_guard.py:3817` `past_ruling_problem`, inner `PAST_RULING_TIMEOUT` 60 (call_judge.py:153). A timeout gives an Unvetted block (:3820). An app kill is a silent pass.
- **feedback_guard** (Stop, kill 60, :191). Call `feedback_guard.py:1489` `judge`, inner `REPEAT_TIMEOUT` 45 (:1231). A timeout gives the note "repeats not checked", and the items still count as judged (:1548-1559).
- **reply_judge** (Stop, async, kill 25 that the app does not enforce, :181). Call `reply_judge.py:459`, inner 20 (:94), or 45 with PR 4264. A timeout fails open with one stderr line (:464).
- **call_judge** (PreToolUse, kill 70, :346). Call `call_judge.py:498`, inner `SPAWN_TIMEOUT` 30 or `QUESTION_TIMEOUT` 60 (:80-81). A question gets an Unvetted refusal. A spawn fails open (:503-507).
- **prose_judge** (PreToolUse, kill 45, :366). Call `prose_judge.py:97`, inner 40 (:34). Fails open (:101-103).
- **sendmessage_state** (PreToolUse, kill 50, :376). Busy call 25, wording call 30, joined with 5 s more (:61-64, :341-349). Both fail open (:357).
- **local_time** (UserPromptSubmit, kill 30, :449), through override.py. `call_judge._ask_verdict` at :286 waits `OPUS_ASK_TIMEOUT` 20 (:85). On a timeout:
  - the override ask grants nothing;
  - the model ask ends a held model;
  - `opus_scope` (:340, 8 s) falls back to every role.
- **Not command hooks:** the decision-watch mod (register.mjs:300, `MODEL_MS` 50000) and the plain-diff mod. Q3 asks about them.
- **Count:** 7 kills and 10 inner limits. His "13 local raises" on the Mac do not match that count. Their list is unknown.

**2. The change**
- **PR 1:**
  - Each kill becomes the row. The pin is in decision `test-practices` P12.
  - The reply judge's inner limit becomes the row directly. Its kill is not enforced, so no margin is needed. This replaces 81b's 45 s.
  - The duration fields are added (point 5).
  - The other inner limits stay as they are. Each is below any kill, so they are safe in every session.
- **PR 2:** every sync inner limit is derived from the row (point 3).
- Non-model limits inside these hooks stay: `REVIEW_CHECK_BUDGET` 70 (report_guard.py:3421), the git 10 s reads, and sendmessage's board read 12 s and rulings read 5 s. Only their comments that name the old kill change.

**3. The margin** (PR 2, needs Q1)
- One home computes the limit: inner = `command-hook-timeout` minus a new measured row `judge-hook-tail` minus the seconds already spent. A second call in the same hook, such as `opus_scope`, gets what is left. sendmessage's join uses the same deadline. This follows PR 4210's pattern, so put the helper in `hooks/limits.py` and let 4210 adopt it (rule building-one-home-per-capability).
- Every number has a source:
  - 600: hooks doc (the row).
  - The tail: measured the way `ready-hook-cleanup` part (i) was, from launcher start to exit on the settings.json command line, n = 40, Windows only. Mac is unmeasured.
  - Elapsed time: the clock.
- **Risk.** invoke_model does not pass `tree=True` (decision_watch.py:715). On Windows, `subprocess.run` then kills only the `claude` child and waits on its pipes with no limit (_nowindow.py:65-71). A grandchild that holds a pipe would block past any margin. PR 2 passes `tree=True`, which bounds the wait at `TREE_REAP` 5 (_nowindow.py:74, a number of ours).

**4. What a Stop can wait** (cost, his ruling)
- Stop hooks run in parallel, so one Stop waits at most max(kill) = 600 s, against 80 s today.
- An Unvetted block makes the session rewrite and Stop again, so the worst case is 600 s for each rewrite in a turn.
- The async reply judge: no one waits for it. Each process can live up to its inner limit, so several can overlap.
- PreToolUse on Agent, AskUserQuestion, ArtifactData, a decision-prose Edit or Write, and SendMessage: up to 600 s.
- UserPromptSubmit: the owner's own typed prompt could be held 600 s, against 30 s today (Q2).

**5. Duration fields**
- invoke_model drops them at decision_watch.py:743-747. The smallest fix: add `duration_ms` and `duration_api_ms` to the verdict dict it returns. This keeps the 2-value return, so no stub breaks, and it does not race on sendmessage's threads.
- Lines that already exist and would carry them:
  - reply_judge `log_finding` (:405-412);
  - report_guard's past-ruling refusal (:3835);
  - the refuse paths in call_judge :363, prose_judge :65 and sendmessage_state :300;
  - override.py's grant line (:923).
- Put the fields at the front of `matched`, because `log_line` cuts that field at LOG_MAX_MATCHED (guard_core.py:2277). A new tab field would change the format `guard_log_report.py` reads.
- Reader: step `judge-limits-drawn-down-to-measure`, through `lint/guard_log_report.py`.
- **Limits:** passes and timeouts get no fields, and feedback_guard has no persistent line.

**6. Records to rewrite in place**
- 77c: nothing in the repo (P7).
- reply-judge-samples-never-refuses.md:22, or the PR 4264 text if it merged.
- outsider-fixed-numbers.md:111.
- haiku-prompt-hooks.md:42.
- question-reviewer-agent-hook.md:27.
- owner-feedback-inbox.md:167-168.
- limits.json:
  - the `command-hook-timeout` note;
  - delete `reply-judge-model-seconds`;
  - add `judge-hook-tail` (outside-measured, PR 2);
  - add the UserPromptSubmit row (outside-doc) if Q2 b;
  - update `MAIN_KINDS` in test_limits.py.
- docs/map/hooks.md:9, the value cite `MODEL_TIMEOUT = 40` (PR 2).
- docs/catalog.md: regenerate.
- The budget comments: call_judge.py:78-85,111,152; sendmessage_state.py:56-64; feedback_guard.py:155,1231; report_guard.py:3421; prose_judge.py:34.

**7. Red-first tests** (decision `test-practices` P2 red through bin/red-run, P3 named cause, P5 fake clock and counts, P12 extend before add)
- **PR 1:**
  - Extend `timeout_row_case` in s43880 so its scope is every settings.json command hook whose (script, event) has a `lint/hook_catalog.model_table` row (rule building-allow-list-is-the-constant). This catches local_time, which the AST check misses. Red on main because of the 70.
  - Re-point test_call_judge.py:1643 and test_reply_judge.py:3102.
  - Extend test_decision_watch.py (:788) with an envelope that carries both fields.
  - Extend each line's test so the line carries the fields.
- **PR 2:**
  - Re-point test_prose_judge.py:224,528; test_sendmessage_state.py:1277; test_local_time.py:3668; test_call_judge.py:2342-2353; and report_guard's call. Each asserts the inner limit equals row minus tail minus elapsed on a fake clock.
  - One count test: `tree=True` is passed.
- Files, PR 1: settings.json, limits.json, decision_watch.py, reply_judge.py, the refuse and log sites above, tests, records.
- Files, PR 2: limits.py, the 6 callers, `_nowindow` use, map, records.
- Merge (decision `merge-practices`): M3, merge on a green run of the head; M6, a fix check for a fix to a finding.

**8. CI-only steps a Windows ready pass does not prove**
- Guard shards `checks-guard` to `-4` read as unknown in a lane lint (debt `guard-lane-lint-unknown`). The s43880 case runs there.
- `checks-macos` (Reply judge, Prose judge and Decision watch suites) and `shell-macos` run only on events that are neither PR nor push (checks.yml ~2185, ~2294). So they are proved nightly, not by the PR run.
- The exact list is the `not run` lines that `merge --lane-lint` prints.

**Input Needed** (the build waits on none of these: PR 1 and the tail measure go ahead)
- **Q1. Should the sync judges' inner limit be the 600 s row minus a measured tail?** Departs from: "moves to the app's 600 s limit", for the inner call. Gain: the judge's own Unvetted or UNKNOWN answer comes before the app's kill. Lose: a new owner-picked margin row (outsider-fixed-numbers says margins wait for you).
  - (a) Row minus measured tail. Recommended.
  - (b) Inner limit 600 flat. A call that runs to the end becomes a silent pass.
  - (c) Kill set to row plus tail, inner limit 600.
- **Q2. Which limit does local_time get on UserPromptSubmit?** Departs from: the 600 s row, because the app's own default on that event is 30.
  - (a) 600: your prompt can be held 10 minutes.
  - (b) The app's 30 for that event, read from the doc. Recommended.
- **Q3. Are the two model-calling mods in "every model-judge hook"?** Departs from: the row names command hooks.
  - (a) Out for now. Recommended.
  - (b) In, under their own row later.
- **Q4. Should a pass verdict add one guard.log line that carries the fields?** Departs from: "the line it already writes". Today the later cut would see only refusals and findings.
  - (a) No.
  - (b) Yes, in the existing log, with the draw-down step as its reader. Recommended.

**Next**
- Start PR 1 from main after PR 4264 merges or closes. The end state is the same either way.
- PR 2 lands after the old sessions are gone. How PR 4210 judges that is unknown; read its PR body.
- The coordinator mails the merge sha to the Mac.

Files:
- C:\Users\ShivamSemwal\Clones\claude-settings\settings.json
- C:\Users\ShivamSemwal\Clones\claude-settings\hooks\limits.json
- C:\Users\ShivamSemwal\Clones\claude-settings\hooks\decision_watch.py
- C:\Users\ShivamSemwal\Clones\claude-settings\hooks\call_judge.py
- C:\Users\ShivamSemwal\Clones\claude-settings\lint\report_guard.py
- C:\Users\ShivamSemwal\Clones\claude-settings\tests\guard\s43880-hook-timeout-row.py
