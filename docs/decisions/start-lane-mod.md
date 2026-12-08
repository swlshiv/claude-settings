# start-lane starts a session from installed code, so a woken turn can start a lane

## The ruling

The start-lane mod (`mods/start-lane`, tool `start_lane`) gives the Coordinator one tool that starts a session by calling the desktop app's `start_session` tool through `$.mcp.call`, from installed code. The Coordinator calls `start_lane` in place of `start_session` to start a lane.

- Inputs: The same as `start_session`: title, prompt, background, context, use_worktree, branch_name, source_branch, model, effort, name, permission_mode, wake_when_done. Any other key is dropped. In the `tool.run` hook the tool's arguments sit on the event `e` itself, beside the envelope keys `tool`, `tool_use_id`, `consent`, `agentId` and `requestMeta`; there is no `e.input` (measured 19:05 CST Dec 7, 2026, with a probe mod). The twelve-key list is the filter, and none of the twelve is an envelope key.
- Initiation: Always `user_asked`. It is not an input, and no input can change it.
- Result: A started session returns the app's text, as it came, as `{ result: <string> }`. An error returns `{ deny: <text> }`, which the model reads as an error result, so the audit and the session board count it as a failed call. An error is a result the app marks `isError`, a result text that begins "Not started:", or a thrown error (text "start_lane: the call threw: <message>. A session may have started; check the session list before you call again.").
- One call: The tool never retries on a refusal, and never retries after an error, because an error can follow a start. It never throws.

## Owner pick

18:1x CST Dec 6, 2026 (the minute is not on record): "Build the mod in the repo."

## Cause

The app refuses a start on a turn the owner's own message did not open (the turn-origin gate, measured). Remote Control only changes the wording of the refusal: "The user is working over Remote Control, and this turn didn't begin with a message from them". It is not the cause.

## Evidence

- 18:09 CST Dec 6, 2026: a throwaway probe mod made one start through `$.mcp.call` on a turn that another session's message had opened. The app started the session. One run.
- 16:35 CST Dec 6, 2026: the Coordinator's own `start_session` was refused on a turn a peer opened.
- 2 of 2 starts passed on turns the owner typed (16:38 and 17:02 CST Dec 6, 2026).

The probe's control came from another session at another time. The result is one data point for the mod route.

## What this relies on

The route uses a gap in the app: the app lets a start made by installed code through the gate that stops the model's own start. A later app version may close it. Then `start_lane` returns the refusal text and the Coordinator starts nothing until the owner types a turn. Nothing in this repo detects that change.

Covered by name: the post-call start audit (`start-checks-after-call`), the started session's model check (`hooks/start_check.py`), and the session-board usage brake at 90% and started-session count (`session-board-mod-limits`) read a `start_lane` call as they read a `start_session` call. Each holds the name as a copy of `START_LANE_TOOL` (`hooks/shared_names.py`), which copies the name `mods/start-lane` registers. `agents/general-purpose.md`, `agents/claude.md`, `agents/designer.md` and `agents/design-reviewer.md` withhold `mcp__start-lane__*` as they withhold `mcp__ccd_session__*`.

Not covered:

- The machine load brake (`machine-load-brake`) and the model floor read a start only at PreToolUse. No PreToolUse matcher lists `start_session` (decision `start-session-not-pretooluse`), and none lists `start_lane`: a hook on it may raise a card or prompt, unmeasured. A full machine is flagged in the started session, as for `start_session`.
- Role scope: the tool registers in every session that loads the shared settings, not in the Coordinator's alone. A mod cannot read the session's role: `$.session.info()` carries no tags or title, and the `cs-build:coordinator` tag is read only through `get_session` on the `claude-code-remote` server, which is unmeasured for a mod's `$.mcp.call`. The four agents above are withheld; any other session that loads the mod can call the tool.
- The app's lineage reason (a session started by another session cannot start one) may or may not apply to a start made by installed code. Unmeasured.
- The host's handling of `{ deny }` returned from `tool.run` is unmeasured: the shape the audit (`hooks/start_session_audit.py`) and the session board (`mods/session-board/hooks/lib.mjs`, `answered`) receive for a refused or failed start. Both read a `deny` key, an `isError` or an `is_error` as no start.
- `permission_mode` passes through unchanged. Whether the app caps it for a start made by installed code is unmeasured. `use_worktree` is always true, whatever the input says.

## Why

The Coordinator is woken by peer messages and agent ends. Most of its turns were not opened by the owner, so its start was refused on those turns, and a lane waited for the owner to type.

Cost, per `outcomes-mechanize-rules`: no new process. The mod runs inside the session process that already loads mods. It writes no file and sets no timer. One `$.mcp.call` per `start_lane` call, so once per lane the Coordinator starts (unmeasured).

Kind: build
Plan: docs/decisions/start-lane-mod.md#the-ruling (all)
Home: mods/start-lane/hooks/register.mjs
