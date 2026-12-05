# The start checks run in the started session

## The ruling

Every started session runs two checks on itself. Both are in `hooks/start_check.py`, one hook file for two events. `settings.json` wires it on SessionStart with matcher `startup`, so the load check runs on no other source (`hooks/start_check.py` `main`). It also wires it on UserPromptSubmit with no matcher, so the model check runs on every prompt of every session.

1. The load check flags. It does not stop. `start_check.py` `main` prints one line: SessionStart `additionalContext`. It has no `continue` and no `stopReason`. The check is the full-machine load brake (decision `machine-load-brake`, the machine-load brake). The coordinator picked a flag over a stop (08:40 CST, 2026-11-15). The owner has not ruled; owner confirmation is open.
2. The model check blocks one prompt. On a started session's first prompt, it blocks a run above Sonnet unless a model was named (rule `roles-sonnet-is-the-ceiling`; decision `agent-model-cap`). See "The first-prompt block". Owner ask, 2026-12-04 22:27-22:29 CST: lanes run Sonnet unless a model was named, with no after-the-call switch.

The flag text tells the session what to do. It addresses a session tagged `cs-build:lane`, read with `get_session` and passing no session_id: that session does no work and tells its parent it started in this state. A session that is not a lane (the owner's own) goes on.

Decision `start-session-not-pretooluse` (start_session is not judged at PreToolUse) left the load brake lost from the caller's side. This record moves the brake to the started session, as a flag. It does not move the handoff check.

## Why the started session

A PreToolUse hook that covers `mcp__ccd_session__start_session` makes the desktop app show its start card on every start. The public bug is anthropics/claude-code#103832, the open issue on that card.

A SessionStart hook is not a PreToolUse hook, and it does not list the start tool. Whether the app shows a card for it is unmeasured. The owner's test covered PreToolUse matchers only.

## What it checks

The load check acts on source `startup` only. A resume, compact, clear or fork prints nothing.

1. No model in the load check. `start_check.py` `flag_text` reads no model. The model is checked on the first prompt (see "The first-prompt block"). A Haiku start is never blocked and is not flagged (see "Why no check flags a Haiku start").
2. The full-machine load brake. Local sessions only. `guard_load_brake.py` `read_load` reads the load once. `guard_load_brake.py` `load_full` names each reading over the full line: memory over 95% (`hooks/guard_load_brake.py: LOAD_FULL_MEMORY = 95.0`), or disk free under the smaller of 5% and 5 GB. A cloud session skips this check.
3. A run prints one flag at most.
4. It fails open. A failed import of `guard`, a bad payload, a payload that is not an object, or any error prints nothing and exits 0. A broken check lets a start through with no flag, and a prompt through with no block. That is the choice: a session must still start.

## The first-prompt block

1. At SessionStart, `record_model` writes one state file for a started session: `<config dir>/state/start-check/<session_id>.json`. It holds the session's `model` and its caller's id. A started session is one whose transcript's line 1 is a `derived-from` record with a source whose `via` is "launch"; that source's `id` is the caller's session id (`caller_of`). An owner session has no such line and writes nothing. A missing model logs one unknown line and writes nothing.
2. Each prompt imports `guard` and `override`, then looks for the state file. With no file, the prompt passes.
3. A started session's first prompt reads and deletes the file, so no later prompt is judged. When the recorded family is above Sonnet (Opus, Fable), the hook blocks the prompt unless the caller's `start_session` call named that family (`named_in_start_call`, read from the caller's transcript), or the owner's typed words in the caller name it (`guard.owner_names_family`). A named Sonnet does not lift an Opus run. A family at or below Sonnet, Haiku included, passes.
4. The block reason tells the session to do no work. It tells the caller to stop the session and restart it with `model` set to sonnet, or to the blocked family only when the owner named it.
5. `owner_names_family` is the one reader of an owner-typed model word, for any family in `MODEL_FAMILIES`. `owner_names_model` calls it for the Haiku floor.

## Departs from main

Departs from: main stops no `start_session` at full. The load brake does not reach that tool (`machine-load-brake`; since PR 3501). Main still refuses Agent, Task and Workflow starts at full. This hook flags every local startup at full load. Main blocks no started session's first prompt above Sonnet. This check does.

It flags rather than stops, because the hook cannot tell a lane from an owner session. `start_check.py` `flag_text` reads only the source and the load, so it reads no lane tag. The flag text tells the session to read its own tags with `get_session`. The lane check is that session's own read. `machine-load-brake`, lane sessions, says: "A `parent_session_id` alone makes no lane: triage and the batch runner carry one."

Coordinator pick, 08:40 CST Nov 15: a flag, not a stop. This is not an owner ruling. Owner confirmation: open.

## Why no check flags a Haiku start

Owner, 2026-11-18 19:03 CST: "if i say haiku it should work, there shouldnt be any guards on a FLOOR". The spawn guard checks the owner's last typed turn for the model word (`guard.py` `owner_names_model`) on Agent, Task, Workflow and create_session calls. No guard reads the model of a `start_session` call (decision `start-session-not-pretooluse`). The first-prompt block reads the caller's start model and the owner's typed words through the caller's id (`start_check.py` `first_prompt_block`). It blocks only a family above Sonnet, so it never blocks a Haiku start. The PostToolUse audit (`start_session_audit.py`) can read the owner's model name, because its payload carries `transcript_path`. It still flags no Haiku start, with or without the owner's model name, because it stops a start only for an unread handoff (consultant pick, same time). Neither flags a Haiku start.

## What stays with the audit

Handoff-unread does not move. The handoff check reads the caller's handoff flag (`reread_check.py` `unread_handoff`). That is the caller's state. `start_check.py` `flag_text` does not read it. It stays flag-only in the PostToolUse audit, `start_session_audit.py`. The caller's next call on a listed tool is still refused until it reads the handoff (`guard.py` `judge`).

## What a flag and a block lose

A model can ignore the flag. The text says what to do, but nothing enforces it. The PostToolUse audit has the same gap. A session started on a full machine can keep working.

The block refuses one prompt. The state file is deleted at that prompt, so the next prompt passes. A blocked session that is not restarted runs above Sonnet from its second prompt. Owner confirmation of the one-prompt block: open.

## Unknown

All seven are unmeasured. No command settles them here.

1. Whether the desktop app delivers SessionStart `additionalContext` to a `start_session` session. If not, the flag never reaches the model.
2. Whether a `start_session` session runs its startup SessionStart hook at all. If not, the load brake does not run there, no state file is written there, and its first prompt passes.
3. Cloud delivery. The generated cloud settings step of `install.sh` drops startup entries from the cloud `settings.json`. The startup loop in the refresh hook's child runs them instead. There the JSON line shares stdout with plain-text startup hooks such as daily_note and session_start.sh. Whether a cloud session receives the flag is unmeasured. The cloud tests run the hook directly, not through `install.sh`.
4. Lane tag at first read. `session-tiers` sets the lane tag on `create_session` calls. Whether a `start_session` session already carries `cs-build:lane` at its first `get_session` is unmeasured. If the tag is set after the start, the session reads no tag and goes on.
5. Whether a started session's transcript has line 1 at SessionStart. If not, no caller is found, no state file is written, and the first prompt passes. Fails open.
6. Whether the caller's `start_session` result is written before the started session's first prompt. If not, `named_in_start_call` reads the latest start call in the caller's transcript instead. Fails open.
7. Whether a startup SessionStart payload carries `model`. If not, `record_model` logs one unknown line and writes no file, and the first prompt passes.

## Cost

Per `outcomes-mechanize-rules` (the rule that each hook states its cost):

- Process starts. SessionStart: one hook process per startup, from the harness: unmeasured. UserPromptSubmit: one hook process per prompt of every session, from the harness: unmeasured. `hooks/test_start_check.py` class `CostProof` shows the SessionStart path starts no child: `test_a_braked_startup_starts_no_process_and_writes_no_file`, `test_a_model_floor_flag_starts_no_process_and_writes_no_file` (the name is kept; it pins a Haiku startup's silence) and `test_an_unflagged_startup_reads_the_load_and_starts_no_process`. Class `HarnessControls` shows the import starts none: `test_control_importing_guard_starts_no_process`. The prompt path's cost is unmeasured.
- Reads. SessionStart: the payload. A local startup also reads the load: one memory counter and one `statfs`. A cloud startup reads no load. UserPromptSubmit: each prompt imports `guard` and `override`, then checks for the state file. A prompt with a state file also reads the caller's transcript line 1 (at most 64 KiB), and for a family above Sonnet, up to 20 `start_session` calls read back from the caller's transcript, and the owner's last typed turn. The number of reads is unmeasured: `test_an_unflagged_startup_reads_the_load_and_starts_no_process` shows a read, not a count.
- Files written. A state file per started session, written at its SessionStart and deleted at its first prompt; the number of such files is unmeasured. A started session's SessionStart also prunes the folder: a file older than 2 days goes, and no test pins that age. So a file whose session never prompted is removed by the next started start after 2 days. An owner session writes none.
- Crash line: `hooks/test_start_check.py` pins only the silence on a failed guard import, in `test_guard_import_failure_on_a_haiku_startup_fails_open`. `log_unknown` writes a guard.log line when a started model is missing or names no known family; no test pins that line's count. The guard-crash line that `hooks/guard.py` may append to the guard log, after a retry of up to 5 s (`_LOAD_WAIT_SECONDS`), is unmeasured.
- Timer, watcher or log: none. `hooks/test_start_check.py` shows `start_check.py` `main` writes no log line on success. The unknown-model line above is the only log write.
- How often. SessionStart: once per startup, not on resume, compact, clear or fork. UserPromptSubmit: once per prompt of every session.

## Tests

- `hooks/test_start_check.py` runs the hook as a subprocess (`test_start_check.py` `run_hook`), with the load reading and process starts patched. Its classes: `StartupLoadBrake`, `BrakeOnlyAtStartup`, `CloudSession`, `HaikuAtStartup`, `OwnersWordForHaiku`, `StartSessionAudit`, `FailOpen`, `CostProof` and `HarnessControls`. It passes on this branch.
- `lint/test_start_check_wiring.py` pins the `settings.json` wiring: one SessionStart command, matcher `startup`. It is red on this branch, four tests: `settings.json` also wires the hook on UserPromptSubmit. It stays red until a builder re-points it to both wirings.

## Related

- Decision `start-session-not-pretooluse` (start_session is not judged at PreToolUse): why no PreToolUse hook covers the start tool. Its load and floor bullets point here.
- Decision `agent-model-cap`: its start_session rows point here.
- Debt `start-session-load-unbraked` (the load debt: a full-machine start is flagged, and it stays open).
- Debt `start-session-checks-after` (the checks-after debt: a start is flagged after it starts).

Kind: build
Plan: docs/decisions/start-checks-after-call.md#the-ruling (macos)
Plan: docs/decisions/start-checks-after-call.md#the-ruling (windows)
Plan: docs/decisions/start-checks-after-call.md#the-ruling (linux)
