# Brief: PR 1 of step judge-hooks-app-limit: the judge hooks move to the 600 s row

Repo swlshiv/claude-settings, from origin/main at or after cdd7b3497c (PR 4264 merged: row `reply-judge-model-seconds` 45, the reply judge's Stop entry at 50, `hooks/reply_judge.py` reads the row). Branch `judge-hooks-app-limit`, draft PR. Plan `judge-hooks-app-limit-plan.md` and refuter verdict `judge-hooks-app-limit-plan-refuter.md` (revise; taken here), both in this folder: read both whole first. Re-read sections 1 and 6 of the plan against today's main; line numbers moved.

## The owner's words (by Mac mail)

01:38 CST Dec 4, 2026, on question 86: "86e approved and we follow up later". The option he approved, word for word: "every judge hook goes to the app's 600 s now. The judges keep the time each call takes, a timer the plan says they currently throw away, so each limit can later be cut to a measured value. PR 4264's 45 s is replaced, and your local raises come off once this merges. Gain: no judge times out under load, and every limit ends up resting on a measure. Lose: a stuck judge call can hold a turn-end for up to 10 minutes until the measured cuts land." Departs from: judge limits 20-150 s, both on main and on your Mac — the app's 600 s, then drawn down only where a measured call shows a smaller limit is safe. Based on: hang-stop R2 ("no arbitrary time limits, only hangs"); 58b.

Build nothing beyond these words and this brief without a question first.

## What PR 1 builds

1. Hook limits in settings.json: each command hook that makes a model-judge call takes its `timeout` from the `command-hook-timeout` row (600), the way ruling 58b did for the guard (see tests/guard/s43880-hook-timeout-row.py and settings.json's guard entry). Hooks: report_guard (Stop), feedback_guard (Stop), reply_judge (Stop, async), call_judge (PreToolUse), prose_judge (PreToolUse), sendmessage_state (PreToolUse). NOT local_time on UserPromptSubmit: it keeps its present value until the owner answers a question (the app's own default for that event is 30, and his typed prompt would be held).
2. The reply judge's own inner limit reads the `command-hook-timeout` row. Delete the row `reply-judge-model-seconds` and its `MAIN_KINDS` entry (86e: "PR 4264's 45 s is replaced").
3. The inner limits of the judges that FAIL OPEN on a timeout read the row too, with no margin (a timeout and an app kill end the same way for them): prose_judge's model call; both sendmessage_state calls and their join; call_judge's spawn check (`SPAWN_TIMEOUT`). Verify each fails open before you move it; one that answers Unvetted, blocks or refuses on a timeout is fail-closed and stays for PR 2.
4. The fail-closed inner limits stay as they are in this PR: report_guard's past-ruling call, call_judge's question call, feedback_guard's repeat check, local_time's asks. Each stays below every hook limit, so no session, old or new, gets a silent pass from this PR. Their move needs the owner's answer on the margin and is PR 2.
5. Duration fields: `hooks/decision_watch.py` `invoke_model` returns the envelope's `duration_ms` and `duration_api_ms` in the verdict dict (keep its two-value return, so no stub breaks). Each line a judge ALREADY writes carries both: reply_judge `log_finding`; report_guard's past-ruling refusal; the refuse paths of call_judge, prose_judge and sendmessage_state; override.py's grant line. Put them at the front of `matched` (the log cuts that field at its end; a new tab field would change the format `lint/guard_log_report.py` reads). No new log, file, line, process or timer. Named reader: step `judge-limits-drawn-down-to-measure`, through `lint/guard_log_report.py`.
6. Records, rewritten in place: reply-judge-samples-never-refuses (PR 4264's 45 s text becomes the row; cite 86e with its time and the words above, and say it replaces 81b and 77c); outsider-fixed-numbers (the line that parked the other hook timeouts on hang-stop: 86e now rules them); haiku-prompt-hooks, question-reviewer-agent-hook, owner-feedback-inbox where they state a moved number; hooks/limits.json `command-hook-timeout` note; the budget comments that name an old hook limit; docs/map/hooks.md only where a cited value moved. State the cost plainly in the record: one Stop or one tool call can now wait up to 600 s on a stuck judge; cost sentences written as `lint/check_cost_pins.py` reads them. Regenerate the catalog and any stale concept page.

## Not in this PR

The margin and the fail-closed inner limits (PR 2); local_time's limit; the two model-calling mods (decision-watch mod, plain-diff mod: the row names command hooks; the Sim Manager's pick, not an owner ruling); a new line on a passing verdict; `tree=True` for `invoke_model` (PR 2, with the margin).

## Tests (decision test-practices: extend before add; red through `bin/red-run`, red for the named cause; counts and a fake clock, never wall time)

- Extend `timeout_row_case` in tests/guard/s43880-hook-timeout-row.py: its scope becomes every settings.json command hook whose (script, event) has a row in `lint/hook_catalog.model_table` (the allow list is the constant, never a copy), except the UserPromptSubmit entry, excluded by name with the reason in the test's name or docstring. Red on main for the old numbers.
- Re-point the reply judge's limit cases in hooks/test_reply_judge.py and hooks/test_limits.py to the row; a case that the 45 row is gone.
- Re-point the fail-open judges' limit cases (hooks/test_prose_judge.py, hooks/test_sendmessage_state.py, the spawn case in hooks/test_call_judge.py) to the row; controls that the fail-closed limits are unchanged.
- Extend hooks/test_decision_watch.py with an envelope that carries both duration fields; extend each line's existing test so the line carries them.

## Done when

Each new or re-pointed case is red on main and green on the branch. Before any slot ask, each alone through `verdict`: `python3 lint/hook_catalog.py --check`; `python3 lint/check_cost_pins.py`; `python3 lint/check_mutant_anchors.py`; `python lint/check_comment_narration.py --base origin/main`; `python lint/find_time_pinned.py --check --base origin/main .`; `python3 lint/check_red_run.py --base origin/main`; `python bin/ci-job checks --step "<name>" --base origin/main` for "Rules and records move together", "Windows split guard", "No-window spawn check", "Scope detector fixture suite", "Cost line pins"; the guard mutation shards if the diff touches hooks/guard*.py or hooks/mutate_guard.py. Never the whole `cheap-lints`, never a whole heavy suite.
