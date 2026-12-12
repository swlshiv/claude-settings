# Judge hooks app limit, second PR: brief and plan

## Brief, word for word

Your task brief is one file. Read it whole and follow it: C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\judge-hooks-app-limit-pr2-brief.md

## Plan, word for word

The plan is ready, with no owner question. Six judge calls move to the 600 s limit in this PR, not three, and three more stay out under pick 93a. The second PR waits for step hook-changes-live (PR 4310, settings that running sessions reload). I started no background task, so there is nothing to stop.

**Premises** (main 9a9ee2f501)
- P1 [ruling] Ruling 92 means "ensure they're not timing out as in bandaid", then measure and cut. Source: owner 09:26 CST Dec 4, home `outsider-fixed-numbers`. Holds, but `outsider-fixed-numbers.md:110` still says the margin "waits for the owner's answer". Rewrite that sentence.
- P2 [read] PR 4277 (judge kills to 600 s) moved the 6 hook kills to 600 s. It also moved the inner limits of the reply judge, the prose judge and the spawn check to the row. Source: `git diff 3455220a1^1 3455220a1 -- settings.json hooks/*.py`. Holds.
- P3 [read] A judge that the app cuts at its timeout lets the action go on. Source: `guard-hooks-fail-closed.md` "No guard carries `onFailure`". Holds.
- P4 [notes] "Keep main's margins" can be read two ways. On main today every kill is already 600 s, so the margin would be 540 s and nothing moves. The reading that raises anything takes the margins at `3455220a1^1`. **I plan on that reading.** Confirm it.
- P5 [measured] A timeout change is picked up live on the PC (1.8 s). A link swap was never picked up. Source: `hook-changes-live-pc-probe-result.md`, lines 18-19. So a session started before PR 4277 may still hold the 70 s or 80 s kill. Open-work line 311 makes hook-changes-live this PR's trigger. Holds.
- P6 [read] The reader step `judge-limits-drawn-down-to-measure` exists only as open-work line 147. It is not on origin/roadmap. The reader is named, but its home is weak.
- P7 [read] cost_probe swaps out the whole model call (`testing/cost_probe.py:255`). A line written inside the model call would be hidden from every cost_probe test. That would be a false green.

**1. Census.** The answer to "more than 3?" is yes: **9 judge calls whose own limit PR 4277 left fixed.** 6 move in this PR. 3 stay out under 93a.

| # | Judge call (file:symbol) | Hook kill | Inner limit, where it lives | Status |
|---|---|---|---|---|
| 1 | Past-ruling vetter, `lint/report_guard.py:3817` `past_ruling_problem` | Stop 600 (`settings.json:145`) | `PAST_RULING_TIMEOUT` 60, literal (`call_judge.py:153`) | left fixed |
| 2 | Question reviewer, AskUserQuestion, `call_judge.py:525` | PreToolUse 600 (:346) | `QUESTION_TIMEOUT` 60, literal (:83) | left fixed |
| 3 | Page-item reviewer, ArtifactData (same call) | same | same `QUESTION_TIMEOUT` | left fixed |
| 4 | Feedback repeat check, `feedback_guard.py:1490` `judge` | Stop 600 (:191) | `REPEAT_TIMEOUT` 45, literal (:1232) | left fixed |
| 5 | SendMessage busy judge, `sendmessage_state.py:338` | PreToolUse 600 (:376) | `MODEL_TIMEOUT` 25 (:63), after the reads at :62 and :64 | left fixed |
| 6 | SendMessage wording judge (thread) | same | `WORDING_TIMEOUT` 30, join +5 (:65, :341) | left fixed |
| 7-9 | local_time: model ask, override ask, scope read (`call_judge.py:295,359`) | UserPromptSubmit 30 (:450) | `OPUS_ASK_TIMEOUT` 20 for the two asks, `OPUS_SCOPE_TIMEOUT` 8 (:86, :115) | left fixed, **out (93a)** |
| - | Reply judge, prose judge, spawn check | 600 | the row | moved by PR 4277 |

Out of scope, because none is a settings command hook:
- the decision-watch mod (`MODEL_MS` 50000, register.mjs:300);
- the plain-diff mod (20000 ms, register.mjs:186);
- the merge tool's judges (`merge.py:5372,5600`);
- `lint/prove_route_judge.py:100`;
- `decision_watch.run` (default 120).

Reads inside judge hooks that call no model also stay as they are: `REVIEW_CHECK_BUDGET` 70, `REVIEW_READ_TIMEOUT` 30, the git reads at 10, and the board read 12 and rulings read 5 in `sendmessage_state.py`.

**2. New values under 92b, and the safety hole**
- Margins at `3455220a1^1` (outer minus inner):
  - question call: 70−60 = **10**
  - past-ruling call: 80−60 = **20**
  - repeat check: 60−45 = **15**
  - SendMessage: 50−47 = **3** (its 47 s longest path)
- A flat inner limit of 600 minus the margin (590, 580, 585) **opens a silent pass that main does not have**. Each judge does work before its call:
  - report_guard runs the review check (up to 70 s) before `relay_reasons` (`report_guard.py` main, around :4266 then :4272). 70 + 580 &gt; 600.
  - call_judge does git reads in `past_ruling_context` (:518).
  - feedback_guard does its export, link and inbox reads first. One Stop measured about 68 s (`judge-timeout-under-load-plan.md` P3).
  - In each case the app cuts the hook, the Unvetted block is lost, and the act goes on.
- **The plan's form:** inner limit = row − kept margin − seconds since the hook started. It has one home, a new `limits.judge_seconds_left(margin, started, now=time.monotonic)`. It follows the pattern of `guard_merge.ready_budget_left` (`guard_merge.py:548`). It keeps main's outcome: the judge's own Unvetted answer or note comes before the app's cut. This keeps main's behaviour, so I ask no question. The refuter should test this reading.
- What each judge does at its limit, today and after:
  - **Past-ruling (fails closed: Unvetted block, :3820).** Today the call ends by 60 s. A silent pass needs more than 540 s of other work. After, the call ends by 580 − elapsed. A silent pass needs the work *after* the call to take more than 20 s. That work is the later Stop checks, unmeasured. **This leftover window is a safety hole.** It is the same width as main's margin before PR 4277. It needs a stuck call, so expected harm is low. File it as a note (`past-ruling-post-call-margin`).
  - **Question and page reviewer (fails closed: Unvetted refusal, :529).** Today the call ends by 60 s. After, it ends by 590 − elapsed. The work after the call is one override read and one log line. No hole.
  - **Repeat check (fails soft: a "repeats not checked" note, items count as judged, :1549-1559).** An app cut would drop the hook's other blocks too. Today the call ends by 45 s. After, it ends by 585 − elapsed. The work after the call is `mark_items` and one write. No hole.
  - **SendMessage (each call fails open, :357).** An app cut loses a wording refusal already held, which is why PR 4277 kept these limits. The new design uses one deadline D = start + 600 − 3:
    - the busy call gets D − now;
    - the wording call gets D − 5 − now;
    - the join waits until D.
    
    Same outcome as main. No hole.
- **Merge gate (not built here):** PR 4310 is merged and installed on both machines. Or the coordinator confirms that no session started before PR 4277's install is still running. Until then, an old session's 70 s or 80 s kill would turn calls 1-6 into silent passes (P5).

**3. Pick 94b: one guard.log line per judge call**
- **Home:** one function, `decision_watch.log_judge_call(log_as, verdict, error, timeout, model)`, called by `invoke_model` on every return path. A caller opts in with `log_as=(label, session_id)`.
  - All 9 hook call sites pass it, local_time's included: logging changes no limit.
  - Callers that are not hooks pass nothing and write nothing.
  - The session id is passed on each call, so the wording thread gets it too.
- **Fields:** tool = the judge label, decision `noted`, rule `judge-call`. The matched field is `duration_ms=N duration_api_ms=N limit=&lt;s&gt; outcome=&lt;verdict|timeout|error&gt; model=&lt;m&gt;`, about 95 characters, under the 120 cap.
  - A timeout or error has no envelope, so its line has no durations, but it still writes `outcome=timeout`. Without that line, the draw-down step would see only calls that finished.
  - With `noted`, the cull report gets one row of counts. A word that guard_log_report does not count would print every line in full (`guard_log_report.py:143,194`).
- **Cost:** one appended line per call, under the log lock (at most 2 s, `LOG_LOCK_WAIT`). A refused call now writes 2 lines: the refusal and the call. No new file, process or timer.
- **Reader:** step `judge-limits-drawn-down-to-measure`, through `guard_log_report.py --between START END --rule judge-call`.
- **Test:** see T5 and T6.

**4. Tests first** (decision `test-practices`: P2 red through `bin/red-run` with a control, P3 red for the named cause, P5 a fake clock, P12 extend before add)
- **T1** `lint/test_report_guard.py`: extend the past-ruling refusal case (around :6680-6697). A stubbed review check advances a fake clock 70 s. The call's `timeout` must equal 600 − 20 − 70. Red on main: 60.
- **T2** `hooks/test_call_judge.py:2374`: split `test_the_fail_closed_inner_limits_keep_their_values`.
  - The question and page calls derive their limit on a fake clock. The past-ruling margin is 20. Red on main: 60/60.
  - The 20/8 half stays as the 93a control.
- **T3** `hooks/test_feedback_inbox.py:5724`: re-point `case_repeat_check_keeps_its_inner_limit` to the derived value. Red on main: 45.
- **T4** `hooks/test_sendmessage_state.py`: no case pins 25/30. Add rows to the cost_probe class (around :1277-1311): the busy and wording `timeout` values follow the deadline above. Red on main: 25/30.
- **T5** The 94b line:
  - Re-point `hooks/test_reply_judge.py:1547` ("ok true writes nothing"). It runs the real model call through the sitecustomize stub. Expect exactly one `judge-call` line with both durations. Red on main: 0 lines.
  - Extend the reply judge's timeout case: one line with `outcome=timeout`. Red on main: 0 lines.
- **T6** Cost:
  - Extend the finding case at `test_reply_judge.py:1507`: exactly 2 lines. Red on main: 1.
  - Change the cost_probe stub so it calls `log_judge_call` when `log_as` is passed (P7).
  - Then re-point the "writes no file" asserts to `["guard.log"]`: `test_call_judge.py:2323,2331,2341`, `test_prose_judge.py:534`, `test_sendmessage_state.py:1311`. Red on main: `[]`.
  - Other guard.log-count cases may go red too, for example `test_reply_judge.py:904` and `test_local_time.py:3482`. The test-author's red run lists them. Unknown until run.

**5. Records to rewrite in place** (found by grep of the old values)
- Decisions:
  - `outsider-fixed-numbers.md:106` (judge margins kept under 92b) and `:110`: ruling 92 with its words, pick 92b, the 6 calls named, 93a, and the Cost sentence for the 94b line, pinned by T5 and T6.
  - `haiku-prompt-hooks.md:42` (25/30/35 s, 47 s).
  - `question-reviewer-agent-hook.md:27` (60 s).
  - `question-form.md:34,37,58` (60 s).
  - `owner-feedback-inbox.md:167-168` (45 s).
  - `reply-judge-samples-never-refuses.md:22` ("A call that times out ... writes no durations").
- Code and data:
  - the `hooks/limits.json` `command-hook-timeout` note;
  - comments at `call_judge.py:78-81,152`, `sendmessage_state.py:56-62`, `feedback_guard.py:155,1232` (the `time-pinned-ok` interim marker).
- Delete only: `docs/debts/notes.md:272` (wording judge, 30 s), if it is stale. That file takes deletes only.
- Unknown whether plans count as records: `docs/plans/align-watchers.md:67` quotes the kills from before PR 4277.
- Regenerate `docs/catalog.md` if `hook_catalog.py --check` fails.

**6. Order of acts (one PR)**
1. **Test-author** (Sonnet, own worktree): T1-T6, each red on main and recorded.
   - Files: the tests above, plus `testing/cost_probe.py`.
2. **Builder** (Sonnet):
   - `hooks/limits.py`: the helper.
   - `hooks/call_judge.py`: question margin 10, past-ruling margin 20; the JUDGES entry uses None; `log_as` on 3 call sites.
   - `lint/report_guard.py`: hook start clock, `log_as`.
   - `hooks/feedback_guard.py`: margin 15, `log_as`.
   - `hooks/sendmessage_state.py`: the deadline, `log_as`.
   - `hooks/decision_watch.py`: `log_judge_call`.
   - `hooks/reply_judge.py` and `hooks/prose_judge.py`: `log_as`.
   - `hooks/mutate_guard.py:3226`: the mutant anchor sits on the `QUESTION_TIMEOUT` line and must follow the new line.
   - Margin constants carry a `time-pinned-ok` comment naming 92b, the same way `feedback_guard.py:1232` does on main today.
3. **Record-writer:** section 5.
4. **Review:** this changes a check's verdict, so mark the brief `Guard or check: yes`. Round 1 uses the `1 guard` row, with at most 3 rounds. The net-value test applies only at round 3.
5. **Merge:** `merge-practices` M2 (base branch's newest runs), M3 (green run or lane-lint PASS on a head that merges cleanly), M6 (fix check for a finding fix), M7 (rebuild the catalog, never union-merge it), plus the gate in section 2.
   - Ready checks, each alone through `verdict`: the PR 1 brief's list, and the guard mutation shards because `mutate_guard.py` changes.
   - Only CI proves these: the macOS Reply judge, Prose judge and Decision watch suites (nightly), and guard shards that a lane lint reads as unknown (debt `guard-lane-lint-unknown`).
- **Collisions** (REST file lists):
  - PR 4263 (scoped override, live today) touches `report_guard.py`, `test_sendmessage_state.py`, `mutate_guard.py` and `guard_core.py`.
  - PR 4313 (one SubagentStart hook) touches `docs/catalog.md` and `settings.json`. This PR does not touch `settings.json`.
  - Older drafts touch the same files: 3328, 3270, 3244, 2851, 3581, 3575, 3924.
- **Stays out:**
  - step `judge-limits-drawn-down-to-measure`;
  - step `hook-changes-live` (PR 4310, a Mac build): it is only the merge gate;
  - local_time's limits (93a);
  - the two mods;
  - `tree=True` for the model call. That is a risk: on Windows a grandchild that holds a pipe can wait past any margin (`_nowindow.py:65-71`).

**7-8. Questions for the owner:** none. 92b, 93a and 94b are settled for this PR, and the deadline form keeps main's behaviour.

For you to settle: the P4 reading, and `noted` against an uncounted decision word for the 94b line.

Files:
- C:\Users\ShivamSemwal\Clones\claude-settings\hooks\call_judge.py
- C:\Users\ShivamSemwal\Clones\claude-settings\lint\report_guard.py
- C:\Users\ShivamSemwal\Clones\claude-settings\hooks\feedback_guard.py
- C:\Users\ShivamSemwal\Clones\claude-settings\hooks\sendmessage_state.py
- C:\Users\ShivamSemwal\Clones\claude-settings\hooks\decision_watch.py
- C:\Users\ShivamSemwal\Clones\claude-settings\hooks\limits.py
- C:\Users\ShivamSemwal\Clones\claude-settings\hooks\mutate_guard.py
- C:\Users\ShivamSemwal\Clones\claude-settings\testing\cost_probe.py
- C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\hook-changes-live-pc-probe-result.md
