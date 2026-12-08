# start-lane starts a session from installed code, so a woken turn can start a lane

## The ruling

The start-lane mod (`mods/start-lane`, tool `start_lane`) gives every session that loads the mod one tool, not the Coordinator alone, that starts a session by calling the desktop app's `start_session` tool through `$.mcp.call`, from installed code. The Coordinator calls `start_lane` in place of `start_session` to start a lane. A subagent that calls it gets `{ deny: "start_lane: a subagent may not start sessions" }` and no start is made: the `tool.run` hook reads `agentId` on the event, which a subagent's call carries and the main loop's does not (per host types, unmeasured live).

- Inputs: The same as `start_session`, except `use_worktree`, which the tool does not advertise: title, prompt, background, context, branch_name, source_branch, model, effort, name, permission_mode, wake_when_done. Any other key is dropped, `use_worktree` included. The start always sets `use_worktree` true: a lane gets its own worktree (rule `parallelism-each-own-checkout`). In the `tool.run` hook the tool's arguments sit on the event `e` itself, beside the envelope keys `tool`, `tool_use_id`, `consent`, `agentId` and `requestMeta`; there is no `e.input` (measured 19:05 CST Dec 7, 2026, with a probe mod). The twelve-key list is the filter, and none of the twelve is an envelope key.
- Initiation: Always `user_asked`. It is not an input, and no input can change it.
- Result: A started session returns the app's text, as it came, as `{ result: <string> }`. An error returns `{ deny: <text> }`, which the model reads as an error result. Whether the audit and the session board count it as a failed call is unmeasured, as is whether PostToolUse fires for a mod's tool at all. An error is a result the app marks `isError`, a result text that begins "Not started:", or a thrown error (text "start_lane: the call threw: <message>. A session may have started; check the session list before you call again.").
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

Covered by name: the post-call start audit (`start-checks-after-call`), the started session's model check (`hooks/start_check.py`), and the session-board usage brake at 90% and started-session count (`session-board-mod-limits`) read a `start_lane` call as they read a `start_session` call. `hooks/start_session_audit.py` and `hooks/start_check.py` import `START_LANE_TOOL` (`hooks/shared_names.py`). Three places copy the name as text: `mods/session-board/hooks/lib.mjs` (`SESSION_START_TOOLS`), the PostToolUse matcher in `settings.json`, and the `tool.run` matcher in `mods/start-lane/hooks/register.mjs`. `START_LANE_TOOL` itself copies the name `mods/start-lane` registers. `agents/general-purpose.md`, `agents/claude.md`, `agents/designer.md` and `agents/design-reviewer.md` withhold `mcp__start-lane__*` as they withhold `mcp__ccd_session__*`.

Not covered:

- The machine load brake (`machine-load-brake`) and the model floor read a start only at PreToolUse. No PreToolUse matcher lists `start_session` (decision `start-session-not-pretooluse`), and none lists `start_lane`: a hook on it may raise a card or prompt, unmeasured. A full machine is flagged in the started session, as for `start_session`.
- Role scope: the tool is offered to every session that loads the mod, not to the Coordinator alone. The four agents above are withheld, and a subagent's call is denied by the hook. Any other session can call it. The harm: a non-agent session that is not the Coordinator can start a session on a turn the owner's message did not open, because the app's turn-origin gate is lifted for installed code. The owner has not yet accepted this scope. Whether a mod can read the session's role is unmeasured. At 19:26 CST Dec 7, 2026 a mod read its own session's transcript file with `$.fs.read($.session.info().transcriptPath)`. The first lines were session bookkeeping records; the file holds the session's earlier lines, so the Coordinator's own role-tag call, if it lands there, could be read (the repo's own role proof reads the session's own log: decision `session-tiers`, `merge-role-proof`). A role check built on that read is unbuilt and unproven: it is unmeasured whether the Coordinator's transcript carries a reliable role marker, and the read costs a file read per check. `$.session.messages()` is untried. `$.session.info()` carries no tags or title, and the `claude-code-remote` server is not connected inside a mod (measured 19:56 CST Dec 6, 2026: "no connected MCP tool get_session").
- The app's lineage reason (a session started by another session cannot start one) may or may not apply to a start made by installed code. Unmeasured.
- The host's handling of `{ deny }` returned from `tool.run` is unmeasured: the shape the audit (`hooks/start_session_audit.py`) and the session board (`mods/session-board/hooks/lib.mjs`, `answered`) receive for a refused or failed start. Both read a `deny` key, an `isError` or an `is_error` as no start.
- `permission_mode` passes through unchanged. The harm: a session starts under a looser mode than the caller's. No app cap is measured when installed code skips the gate, so none is known to hold.

## Why

The Coordinator is woken by peer messages and agent ends. Most of its turns were not opened by the owner, so its start was refused on those turns, and a lane waited for the owner to type.

Cost, per `outcomes-mechanize-rules`: no new process. The mod runs inside the session process that already loads mods. It writes no file and sets no timer. One `$.mcp.call` per `start_lane` call, so once per lane the Coordinator starts (unmeasured). The widened PostToolUse matcher (`settings.json`) adds one python start of `hooks/start_session_audit.py` per `start_lane` call, if PostToolUse fires for a mod tool (unmeasured).

Kind: build
Plan: docs/decisions/start-lane-mod.md#the-ruling (all)
Home: mods/start-lane/hooks/register.mjs
