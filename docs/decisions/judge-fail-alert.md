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

On a failure turn, `hooks/local_time.py` prints one JSON object, not plain text. Its `additionalContext` holds the same text it would print, and its `systemMessage` holds the shared alert. On any other turn its output is plain text, unchanged. On-screen display of `systemMessage` for `UserPromptSubmit` is unmeasured. The alert names the row `local_time`, not which ask failed. An answer the caller cannot use (a model not in the list, a model the owner's words do not name, an odd list of roles) counts as an `error`, the same as a shape mismatch. The hook now prints its output when the run ends, so an app kill before then may drop the time line: unmeasured.

## What it means

- One home: `hooks/decision_watch.py`. The judge model call records one failure code (timeout or error). One shared function adds the alert to the hook's single stdout JSON as `systemMessage`, after any `systemMessage` the hook already prints.
- Every judge hook routes its final output through that function (`hooks/decision_watch.py` `with_judge_alert`, `emit_judge_alert`). No hook writes its own alert text.
- A coverage test reads every hook and lint module with `ast` and fails on any module that calls the judge model entry and is not in the shared contract test's table. The table also holds `hooks/guard_handoff.py`, which the coverage test found. A module outside the table is allowed only on the test's named exemption list, with its reason on the entry: `lint/prove_route_judge.py`, an on-demand script that is not a hook and prints its failure to its own reader.
- The alert names each failed judge and its outcome, and for an `error` its cause. On a non-zero exit, `_run_model` joins stderr with the error from the CLI's stdout envelope (`result` text and `api_error_status`), scrubs it and keeps the first 200 characters. An `is_error` envelope at exit 0 is a failed call, and its scrubbed cause is not shortened. The alert reads `<judge> error (model exited 1: API 400: ...)`. Owner, 2026-12-17 12:28 CST, typed in this session: put the CLI's JSON error text into the judge-failure reason, so the alert names the cause. This replaces the earlier line that the alert names only judge and outcome.
- The alert runs only in the hook process that already runs, on the failure. It adds no process, timer, log or time limit (rule `outcomes-mechanize-rules`; decision `time-limits-end-hangs-only`).
- The `_run_model` call passes `tree=True` to `_nowindow.run`. `_nowindow.run` applies it on Windows only (`os.name == "nt"`, `hooks/_nowindow.py` `run`): there the whole child tree ends on the call's time limit. On macOS and Linux the call kills the child alone, as before. A POSIX tree kill is not built here.

## Left out

- A hook that the app kills at its own limit prints nothing. A later call could only say that some judge was killed earlier, with no session, so no alert is built for it.

## Measured

`~/.claude/guard.log`, 2026-12-05 to 2026-12-16: 39,129 judge calls gave a verdict, 1 ended in error, 0 timed out.
