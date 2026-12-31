# The start checks run in the started session

## The ruling

Every started session runs two checks on itself. Both are in `hooks/start_check.py`, one hook file for two events. `settings.json` wires it on SessionStart with matcher `startup`, so the load check runs on no other source (`hooks/start_check.py` `main`). It also wires it on UserPromptSubmit with no matcher, so the model check sees every prompt of every session (`first_prompt_block`).

1. The load check flags. It does not stop. `start_check.py` `main` prints one line: SessionStart `additionalContext`. It has no `continue` and no `stopReason`. The check is the full-machine load brake (decision `machine-load-brake`, the machine-load brake). The session-board mod does the stop, before the start (decision `machine-load-brake`, a session start; ruling `own-overloaded-start-is-stopped`). This flag is its fallback.
2. The model check blocks the first prompt of a started session whose model is above Sonnet, and holds the block on later prompts. Rule `roles-sonnet-is-the-ceiling` (Sonnet is the ceiling) and decision `agent-model-cap` (the model per role) set the line. Owner ask, 2026-12-04 22:27-22:29 CST: lanes run Sonnet unless a model was named, with no after-the-call switch. The block's details are session picks (see "The first-prompt block").

The flag text tells the session what to do. It addresses a lane: a session whose first message gives a task that opens with a `Lane brief:` line, after any Grant line. A brief line quoted later in the message makes no lane (`LANE_AND_OWNER` in `hooks/start_check.py`; in `hooks/test_start_check.py`, `assert_flag_facts` pins the place and `test_the_brief_line_it_names_opens_every_lane_brief` the marker). That session does no work and tells its parent it started in this state. A session that is not a lane (the owner's own) goes on.

Decision `start-session-not-pretooluse` (start_session is not judged at PreToolUse) left the load brake lost from the caller's side. This record puts a flag in the started session. The stop before the start is the session-board mod's (decision `machine-load-brake`). This record does not move the handoff check.

## Why the started session

A PreToolUse hook that covers `mcp__ccd_session__start_session` makes the desktop app show its start card on every start. The public bug is anthropics/claude-code#103832, the open issue on that card.

A SessionStart hook is not a PreToolUse hook, and it does not list the start tool. Whether the app shows a card for it is unmeasured. The owner's test covered PreToolUse matchers only.

## What it checks

The load check acts on source `startup` only. A resume, compact, clear or fork prints nothing.

1. No model in the load check. `start_check.py` `flag_text` reads no model. The model is checked on the first prompt (see "The first-prompt block"). A Haiku start is never blocked and is not flagged (see "Why no check flags a Haiku start").
2. The full-machine load brake. Local sessions only. `guard_load_brake.py` `read_load` reads the load once. `guard_load_brake.py` `load_full` names each reading over the full line: memory over 90% (row `memory-full` of `hooks/limits.json`, read by `hooks/guard_load_brake.py` `memory_point`), or critical memory pressure on a Mac, or disk free under the smaller of 15% and 5 GB. A cloud session skips this check.
3. A run prints one flag at most.
4. It fails open. A failed import of `guard`, a bad payload, a payload that is not an object, or any error prints nothing and exits 0. A broken check lets a start through with no flag, and a prompt through with no block. That is the choice: a session must still start.

## The first-prompt block

Session pick under rule `parallelism-keep-going` (keep working on what does not wait for an answer). The steps below are the session's own design, not owner rulings. The owner's ask is under "The ruling".

1. At SessionStart, `record_model` writes one state file for a started session: `<config dir>/state/start-check/<session_id>.json`. It holds the session's `model` and its caller's id. A started session is one whose transcript's line 1 is a `derived-from` record with a source whose `via` is "launch"; that source's `id` is the caller's session id (`caller_of`). An owner session has no such line and writes nothing. A missing model logs one unknown line and writes nothing.
2. A prompt with no state file exits before `guard` or `override` is imported.
3. A file for a model at or below Sonnet, Haiku included, is deleted, and the prompt passes. A model that names no known family is deleted, logs one unknown line, and passes.
4. A file for a model above Sonnet (Opus, Fable) is matched to its start call. `find_start_call` reads the caller's transcript back for `start_session` calls whose `prompt`, trimmed of whitespace and not empty, is contained in this prompt, at most 20 calls. Of calls with that prompt, one whose result names the started id wins. With none, the latest is taken. With no match, or no caller transcript, the file is deleted, one unknown line is logged, and the prompt passes.
5. The file is deleted and the prompt passes when the matched call's `model` is the same family. The prompt also passes when the owner's last typed turn before that call names the family (`owner_turn_before`, read by `guard.owner_names_family`). It also passes when the caller holds a live model of that family (`owner_names_family` reads `held_model` on the caller's session id). That hold is a path beside the typed turn. A turn typed after the call does not count (`test_an_owner_grant_typed_after_the_start_call_does_not_lift_the_block`). A named Sonnet does not lift an Opus run.
6. Otherwise the prompt is blocked, unless an owner override under the started session's id lifts it (`override_lifts`, read by `override._take_override`). A block marks the file `blocked` and keeps it. The mark is written before the override is read, so a one-act override that lifts the first prompt still leaves the next prompt blocked. `BLOCK_REASON` tells the session to do no work. It tells the caller to stop the session and restart it with `model` set to sonnet, or to the blocked family only when the owner named it.
7. A marked file blocks each later prompt until an override lifts that prompt. A timed override lifts every prompt until it ends. A one-act override lifts one prompt. A lifted prompt leaves the file marked, so the next prompt is blocked again unless an override lifts it. A restart starts a new session with its own file.
8. `owner_names_family` is the one reader of an owner-typed model word, for any family in `MODEL_FAMILIES`. `owner_names_model` calls it for the Haiku floor.

## Quiet child reports

Owner, about 12:27 CST Dec 20, 2026, in the messaging lane's chat, relayed by that lane (ruling `own-quiet-child-reports`): "Yes, if it tests OK" to "May marked 'nothing for you to do' reports stop waking the parent session?" (page item 1200, option a). The test passed at 12:51 CST: 13 child wake notes in a row were blocked by a user-level UserPromptSubmit hook and none gave the parent a model turn. Measured before: 96 of 100 wakes, Dec 19 14:30 to Dec 20 00:01 CST, led to no action, at a median of 271k tokens of context.

- Parent half, `hooks/start_check.py` `quiet_note_reason`. It runs on every UserPromptSubmit, after the model check. A prompt that is only the app's side-session note (reminder blocks, "Linked sessions now" blocks, `side-sessions-event` frames) is blocked when every quoted report opens with `QUIET_REPORT_MARK` (`hooks/shared_names.py`). A report that opens with `HOOK_BLOCK_PREFIX` and then the mark counts: a blocked turn still wakes the parent's own parent with that wording. A blocked prompt's own multi-line note also counts: its report is `HOOK_BLOCK_PREFIX`, the `QUIET_REPORT_REASON` line, then the whole prompt. Inside that prompt, a single-quoted report is allowed only after `Original prompt:`. The hook prints `decision` block, `suppressOriginalPrompt` true and a one-line reason that opens with the mark. Left alone: owner text in the prompt, an unmarked report, a note of another shape (failed, stopped, archived, waiting on the user), a note that does not parse, and any error.
- Child half, rule `output-quiet-report-mark` in the output style. The Stop guard (`lint/report_guard.py` `quiet_mark_problem`) refuses the mark on a turn that landed something, a reply with a broken word, a question or an Input Needed item, and a reply of more than one non-blank line. It cannot add the mark, and it cannot judge whether the parent has something to do.
- Not tested in the app: how the chat looks with `suppressOriginalPrompt` set, and that an unmarked report still wakes the parent after blocked ones. The post-merge live proof covers the second. If it fails, revert.
- What this hides: the child's progress lines in the parent, and the app's "none of your sessions is working" notice, so a stalled child shows only in the sidebar or at the parent's next turn. Debt `lane-idle-shows` is still open. A blocked report is dropped in the parent and stays in the child's transcript.
- Cost: no process start, no file written, no log. Per prompt of every session: a substring test. A prompt that holds the app's turn-end wording also gets regex passes over the prompt, in the process that already runs. The Stop guard adds a regex read of the reply.

## The flag and the stop

The session-board mod refuses a `start_session` or `start_lane` call at full (decision `machine-load-brake`). This hook still flags every local startup at full load, for a start the mod did not judge. It blocks the first prompt of a started session whose model is above Sonnet.

This hook flags rather than stops, because the hook cannot tell a lane from an owner session. `flag_text` reads only the source and the load, so it reads no brief. The flag text tells the session to look for the brief line in its own first message. The lane check is that session's own read. No session tag decides (decision `lease`). The tag read went before slice 7 of plan `docs/plans/step-lease-readers.md`, because `start_session` takes no tags, so a session started that way had none to read. A `parent_session_id` alone makes no lane either: triage carries one.

## Why no check flags a Haiku start

Owner, 2026-11-18 19:03 CST: "if i say haiku it should work, there shouldnt be any guards on a FLOOR". The spawn guard checks the owner's last typed turn for the model word (`hooks/guard_lane_start.py` `owner_names_model`) on Agent, Task, Workflow and create_session calls. No guard reads the model of a `start_session` call (decision `start-session-not-pretooluse`). The first-prompt block blocks only a family above Sonnet, so it never blocks a Haiku start. `start_session_audit.py` has no Haiku reason (consultant pick, 2026-11-18 19:03 CST), so a Haiku start passes.

## What stays with the audit

Naming no model is no reason (ruling `own-drop-no-model-start-flag`, in decision `start-session-not-pretooluse`). The first-prompt block judges the started session's real model.

The PostToolUse audit, `start_session_audit.py` (`reasons`), is flag-only. After a `start_session` call, it flags a start for one of three reasons:

- It is a lane start that names Opus or Fable with no owner grant.
- The calling session had not read its handoff.
- It is a cloud lane start in claude-settings whose brief gives no lane branch.

Its remedy tells the caller to stop the new session with the interrupt or archive tool. It never refuses.

The handoff-unread reason does not move. The handoff check reads the caller's handoff flag (`reread_check.py` `unread_handoff`). That is the caller's state. `start_check.py` `flag_text` does not read it. It stays flag-only in the PostToolUse audit. The caller's next call on a listed tool is still refused until it reads the handoff (`guard.py` `judge`).

## What a flag and a block lose

- A model can ignore the flag. The text says what to do, but nothing enforces it. The PostToolUse audit has the same gap. A session started on a full machine that the mod did not refuse can keep working.
- The block stops prompts, not work already running. The hook runs on prompt submit only.
- The held block is a session pick. The owner has not ruled on it.

## Unknown

All nine are unmeasured. No command settles them here.

1. Whether the desktop app delivers SessionStart `additionalContext` to a `start_session` session. If not, the flag never reaches the model.
2. Whether a `start_session` session runs its startup SessionStart hook at all. If not, the load brake does not run there, no state file is written there, and its first prompt passes.
3. Cloud delivery. The generated cloud settings step of `install.sh` drops startup entries from the cloud `settings.json`. The startup loop in the refresh hook's child runs them instead. There the JSON line shares stdout with plain-text startup hooks such as daily_note and session_start.sh. Whether a cloud session receives the flag is unmeasured. The cloud tests run the hook directly, not through `install.sh`.
4. How many started lanes carry the brief line. A `start_session` prompt written by hand may leave out the `Lane brief:` line. That session reads no line and goes on.
5. Whether a started session's transcript has line 1 at SessionStart. If not, no caller is found, no state file is written, and the first prompt passes. Fails open.
6. Whether the caller's `start_session` result is written before the started session's first prompt. If not, `find_start_call` takes the latest call with the same prompt text.
7. Whether a startup SessionStart payload carries `model`. If not, `record_model` logs one unknown line and writes no file, and the first prompt passes.
8. Whether `find_transcript` finds the caller's transcript at the started session's first prompt. If not, the first prompt passes and logs one unknown line.
9. The exact form of the `prompt` that UserPromptSubmit carries for a started session's seed message is unmeasured. The host may wrap the caller's start call `prompt` (worktree reminder, background block, "Task:", a trailing notes line), or pass it bare. `find_start_call` matches on containment: the call's trimmed `prompt` is contained in the first prompt, so either form matches. If no call is contained, the first prompt passes and one unknown line is logged.

## Cost

Per `outcomes-mechanize-rules` (the rule that each hook states its cost):

- Process starts. SessionStart: one hook process per startup, from the harness: unmeasured. UserPromptSubmit: one hook process per prompt of every session, from the harness: unmeasured. `hooks/test_start_check.py` class `CostProof` shows the SessionStart path starts no child: `test_a_braked_startup_starts_no_process_and_writes_no_file`, `test_a_model_floor_flag_starts_no_process_and_writes_no_file` (the name is kept; it pins a Haiku startup's silence), `test_an_unflagged_startup_reads_the_load_and_starts_no_process`, and `test_a_started_session_start_writes_one_state_file_and_starts_no_process`. Class `HarnessControls` shows the import starts none: `test_control_importing_guard_starts_no_process`. `test_a_prompt_with_no_state_file_starts_no_import_of_guard` shows a prompt with no state file imports no `guard`. The prompt path's process cost is unmeasured.
- Reads. SessionStart: the payload. The started session also reads its own transcript's line 1, at most 64 KiB (`caller_of`, `LINE_ONE_MAX`). A local startup also reads the load: one memory counter (two on a Mac) and one `statfs`. A cloud startup reads no load. UserPromptSubmit: each prompt checks for the state file. A prompt with a state file imports `override` and reads the file. A file for a model above Sonnet also imports `swlshiv_precompaction` for `find_transcript`, reads the caller's transcript back for up to 20 `start_session` calls, reads the owner's turn before the matched call, and reads the caller's held model. It reads the override file when no pass applies. The number of reads is unmeasured: `test_an_unflagged_startup_reads_the_load_and_starts_no_process` shows a read, not a count.
- Files written. A state file per started session, written at its SessionStart. A block rewrites it marked. The file is deleted when a prompt passes without an override, and when a prompt finds no call or no known family. An override leaves it. A started session's SessionStart also prunes the folder: a file older than 2 days goes, by file age, and no test pins that age. So a file whose session never prompted is removed at the next start of a started session after 2 days. An owner session writes none. The number of such files is unmeasured.
- Crash line: `hooks/test_start_check.py` pins the silence on a failed guard import, in `test_guard_import_failure_on_a_haiku_startup_fails_open`. `log_unknown` writes a guard.log line when a started model is missing, names no known family, or has no matching start call. The prune race also writes a guard.log line (`test_a_prune_race_keeps_the_model_record_and_logs_it`). No test pins those lines' count. The guard-crash line that `hooks/guard.py` may append to the guard log, after a retry of up to 5 s (`_LOAD_WAIT_SECONDS`), is unmeasured.
- Timer, watcher or log: none. `main` writes no log line on success. Its only log lines are the unknown lines and the prune-race line above. No test pins that silence.
- How often. SessionStart: once per startup, not on resume, compact, clear or fork. UserPromptSubmit: once per prompt of every session.

## Tests

- `hooks/test_start_check.py` runs the hook as a subprocess (`run_hook`), with the load reading and process starts patched. Its classes: `StartupLoadBrake`, `BrakeOnlyAtStartup`, `CloudSession`, `HaikuAtStartup`, `OwnersWordForHaiku`, `StartSessionAudit`, `StartedSessionFirstPrompt`, `FailOpen`, `CostProof` and `HarnessControls`. It passes on this branch.
- `hooks/test_start_check_quiet.py` pins the parent half (red: marked notes blocked; controls: mixed, unmarked, failed, owner text, malformed). `lint/test_report_guard_quiet_mark.py` pins the child half's refusals and its clean passes.
- `lint/test_start_check_wiring.py` pins the `settings.json` wiring: one SessionStart command with matcher `startup`, and one UserPromptSubmit command with no matcher. It passes on this branch.

## Related

- Decision `start-session-not-pretooluse` (start_session is not judged at PreToolUse): why no PreToolUse hook covers the start tool. Its load and floor bullets point here.
- Decision `agent-model-cap`: its start_session rows point here.
- Debt `start-session-load-unbraked` (the load debt: the mod's refusal of a full-machine start has no live check in the desktop app, and it stays open).
- Debt `start-session-checks-after` (the checks-after debt: a start is flagged after it starts).

Kind: build
Plan: docs/decisions/start-checks-after-call.md#the-ruling (macos)
Plan: docs/decisions/start-checks-after-call.md#the-ruling (windows)
Plan: docs/decisions/start-checks-after-call.md#the-ruling (linux)
