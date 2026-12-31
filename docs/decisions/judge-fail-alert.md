# A failed judge call shows the owner one shared alert

Question: how does the owner learn that a `claude -p` judge call in a hook timed out or failed?

## The ruling

Kind: build
Plan: docs/decisions/judge-fail-alert.md#what-it-means (all)
Home: hooks/decision_watch.py

Owner, 2026-12-16 23:32 CST, typed in the lane's chat, three answers:

- "Build all seven": an on-screen `systemMessage` alert at all seven judge failure points, the fail-closed ones too.
- "ideally it's just a uniform check/protector /warn yanno like build one and all share that error code ?": one shared mechanism, not one alert per hook.
- "yea exactly that way if/when more judges are added they'll get the same mechanically no gaps?": a new judge joins with no hand step, and a check fails a judge that does not.

owner, 2026-12-20 12:47 CST: chose to add the shared alert to the three prompt-time asks in `hooks/local_time.py` (model ask, scope read, override ask).

owner, 2026-12-21 23:18 CST: chose that the alert also tells Claude to name a failed judge call in its reply to the owner.

owner, 2026-12-31 01:32 CST, relayed by lane inform-tell-back: "why not? don'tw e haev a loud thing that fials when for example claude -p commands start failing?" A failed mail doorbell gets the same alert (step failed-mail-doorbell-warns).

On a failure turn, `hooks/local_time.py` prints one JSON object, not plain text. Its `systemMessage` holds the shared alert. Its `additionalContext` holds the judge line, then the text it would print. On any other turn its output is plain text, unchanged. On-screen display of `systemMessage` for `UserPromptSubmit` is unmeasured. The alert names the row `local_time`, not which ask failed. An answer the caller cannot use (a model not in the list, a model the owner's words do not name, an odd list of roles) counts as an `error`, the same as a shape mismatch. The hook now prints its output when the run ends, so an app kill before then may drop the time line: unmeasured.

## What it means

- One home: `hooks/decision_watch.py`. The judge model call records one failure code (timeout or error). One shared function adds the alert to the hook's single stdout JSON as `systemMessage`, after any `systemMessage` the hook already prints, and adds the judge line to `hookSpecificOutput.additionalContext`.
- Every judge hook routes its final output through that function (`hooks/decision_watch.py` `with_judge_alert`, `emit_judge_alert`). No hook writes its own alert text.
- The judge line reads `Judge call failed: <judge> <outcome> (<cause>).`, then the ask in `JUDGE_ALERT_ASK`. The ask tells Claude to report the failure in its reply to the owner, once. The line goes first in `additionalContext`. The causes stay when the line and the held text fit the field cap (`limits.field_cap("additionalContext")`), and drop when they do not. Over the cap the hook cuts nothing, but Claude gets a file path and a preview of the held text, not the text. If the cap cannot be read, the causes stay.
- The hook event is the one the hook's own output names. With none, it is the event the failed call's label names: `Stop` or `UserPromptSubmit`, else `PreToolUse` (`_label_event`). With neither, the alert is the `systemMessage` alone.
- A coverage test reads every hook and lint module with `ast` and fails on any module that calls the judge model entry and is not in the shared contract test's table. The table also holds `hooks/guard_handoff.py`, which the coverage test found. A module outside the table is allowed only on the test's named exemption list, with its reason on the entry: `lint/prove_route_judge.py`, an on-demand script that is not a hook and prints its failure to its own reader.
- The alert names each failed judge and its outcome, and for an `error` its cause. On a non-zero exit, `_run_model` joins stderr with the error from the CLI's stdout envelope (`result` text and `api_error_status`), scrubs it and keeps the first 200 characters. An `is_error` envelope at exit 0 is a failed call, and its scrubbed cause is not shortened. The alert reads `<judge> error (model exited 1: API 400: ...)`. Owner, 2026-12-17 12:28 CST, typed in this session: put the CLI's JSON error text into the judge-failure reason, so the alert names the cause. This replaces the earlier line that the alert names only judge and outcome.
- The alert runs only in the hook process that already runs, on the failure. Cost: no process, timer, log, file or time limit. Per failed call: a string join and a cap read (rule `outcomes-mechanize-rules`; decision `time-limits-end-hangs-only`).
- The `_run_model` call passes `tree=True` to `_nowindow.run`. `_nowindow.run` applies it on Windows only (`os.name == "nt"`, `hooks/_nowindow.py` `run`): there the whole child tree ends on the call's time limit. On macOS and Linux the call kills the child alone, as before. A POSIX tree kill is not built here.

## Which events carry the line

| Event | Carries the line | Where |
| --- | --- | --- |
| `UserPromptSubmit` | Yes | `hooks/local_time.py`: the three prompt-time asks |
| `SubagentStart` | No | `local_time.py --agent` prints its text with no alert path |
| `PreToolUse` | Yes | `call_judge.py`, `guard_core.py`, `guard_handoff.py`. `prose_judge.py` and `sendmessage_state.py` send the line alone. A refused call reached the reply in a measured run (see Measured) |
| `Stop` | Yes, in the object | `reply_judge.py` is `asyncRewake`, which drops exit 0 output, so it also saves the alert with its notes for the next prompt. A synchronous Stop reached the reply in a measured run (see Measured). `feedback_guard.py` withholds the line, and keeps `systemMessage`, when its turn-state write fails |
| `Stop`, report guard repeat with no block reason | No: alert on screen only | `lint/report_guard.py` `_stop_hook`: a `stop_hook_active` Stop that blocks nothing drops the event, then emits |
| `decision_watch.py` `main()` | No | No `Stop` wiring. Its test row is exempt, with the reason on the row |

## The mail doorbell

`hooks/decision_watch.py` `doorbell_alert` is the one text: `Mail doorbell failed: <why>. No new mail wakes this session.`, then `JUDGE_ALERT_ASK`.

- `mail wait` prints it after its `not started` line: `MAILBOX_REPO` unset, no address, a lock that cannot be taken, or an unreadable mailbox. A live waiter that holds the lock is no failure and prints none. A bad option is the caller's to fix and prints none.
- The git-mail mod shows it when its checks fail for 5 minutes: one transcript line, and one prompt so the reply names it. Once per run of failures. Exit 3 is no failure. The mod holds a copy of the text, because it must show when Python is what failed (rule `verification-recovery-independent-of-state`); `mods/git-mail/git-mail.test.mjs` keeps it equal.
- Cost: none on a good check. A failed `mail wait` loads `decision_watch` in its own process. The mod adds no process, timer or file. Its prompt costs a model turn when the alert fires.

## Left out

- A hook that the app kills at its own limit prints nothing. A later call could only say that some judge was killed earlier, with no session, so no alert is built for it.

## Measured

`~/.claude/guard.log`, 2026-12-05 to 2026-12-16: 39,129 judge calls gave a verdict, 1 ended in error, 0 timed out.

Measured 2026-12-22, Haiku, CLI 2.1.351, one run each, with a stub hook printing the same text (not the built hook): the line reached the reply on a synchronous Stop and on a refused PreToolUse call. `stop_hook_active` was True on the continued turn.

Owner's screenshots, 2026-12-21: the app folds hook notices under `received 2 notices`. Whether the owner reads a folded `systemMessage`: unmeasured.
