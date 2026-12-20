# start-lane starts a session from installed code, so a woken turn can start a lane

## The ruling

Owner ruling, 16:41 CST Dec 10, 2026 (ruling `own-4481-start-lane-open-to-any-session`), typed in chat to the remote-control-start lane. Asked whether to keep the tool open to every non-agent session or build a Coordinator-only check, the owner answered: "it's intentional to be allowed for any session, not a coordinator, anything, goes hand in hand with my 'Hats' rules." The hats rule (`roles-pick-mode-from-request`, root CLAUDE.md) lets a session wear several roles.

Scope: the start-lane mod (`mods/start-lane`, tool `start_lane`) is offered to every session that loads the mod, by intent, not only the Coordinator. The tool starts a session by calling the desktop app's `start_session` tool through `$.mcp.call`, from installed code. The Coordinator calls `start_lane` in place of `start_session` to start a lane. An agent may not call it: an agent's call gets `{ deny: "start_lane: an agent may not start sessions" }` and no start is made, because the `tool.run` hook reads `agentId` on the event, which an agent's call carries and the main loop's does not (per host types, unmeasured live).

- Inputs: The same as `start_session`, except `use_worktree`, which the tool does not advertise: title, prompt, background, context, branch_name, source_branch, model, effort, name, permission_mode, wake_when_done. Any other key is dropped, `use_worktree` included. The start always sets `use_worktree` true: a lane gets its own worktree (rule `parallelism-each-own-checkout`). In the `tool.run` hook the tool's arguments sit on the event `e` itself, beside the envelope keys `tool`, `tool_use_id`, `consent`, `agentId` and `requestMeta`; there is no `e.input` (measured 19:05 CST Dec 7, 2026, with a probe mod). The twelve-key list is the filter, and none of the twelve is an envelope key.
- Initiation: Always `user_asked`. It is not an input, and no input can change it.
- Result: A started session returns the app's text, as it came, as `{ result: <string> }`. An error returns `{ deny: <text> }`, which the model reads as an error result. Whether the audit and the session board count it as a failed call is unmeasured, as is whether PostToolUse fires for a mod's tool at all. An error is a result the app marks `isError`, a result text that begins "Not started:", or a thrown error (text "start_lane: the call threw: <message>. A session may have started; check the session list before you call again.").
- One call: The tool never retries on a refusal, and never retries after an error, because an error can follow a start. It never throws.
- Cost, as this lane reads the scope above; the ruling covers the scope only. Any session that loads the mod can start a session on a turn the owner's message did not open, because the app's turn-origin gate does not stop a start made by installed code. That cause was measured twice (one probe, 18:09 CST Dec 6, 2026; one lane call, 13:43 CST Dec 20, 2026). Every such start is labelled `user_asked`.

## Owner pick

18:1x CST Dec 6, 2026 (the minute is not on record): "Build the mod in the repo."

## Cause

The app refuses a start on a turn the owner's own message did not open (the turn-origin gate, measured). Remote Control only changes the wording of the refusal: "The user is working over Remote Control, and this turn didn't begin with a message from them". It is not the cause.

## Evidence

- 18:09 CST Dec 6, 2026: a throwaway probe mod made one start through `$.mcp.call` on a turn that another session's message had opened. The app started the session. One run.
- 16:35 CST Dec 6, 2026: the Coordinator's own `start_session` was refused on a turn a peer opened.
- 2 of 2 starts passed on turns the owner typed (16:38 and 17:02 CST Dec 6, 2026).
- 13:43 CST Dec 20, 2026: a throwaway probe, "start-lane live probe (throwaway)", made one `start_lane` call from a lane session, not the Coordinator. The turn was opened by a background command's end, not by a message. The owner had typed in that lane's chat about a minute before, but not on that turn. The start went through: no refusal, no card. The started session was model sonnet, effort low. The app reported `remoteControlActive: true` for it. Whether the app's check counted the call as over Remote Control is unknown. The probe was archived. One run.

Unmeasured: the Coordinator's `start_lane` call, and the Remote Control case.

The 18:09 CST Dec 6 probe's control came from another session at another time. The two probes are two data points for the mod route.

## What this relies on

The route uses a gap in the app: the app lets a start made by installed code through the gate that stops the model's own start. A later app version may close it. Then `start_lane` returns the refusal text and the Coordinator starts nothing until the owner types a turn. Nothing in this repo detects that change.

Covered by name: the post-call start audit (`start-checks-after-call`), the started session's model check (`hooks/start_check.py`), and the session-board usage brake at 90% and started-session count (`session-board-mod-limits`) read a `start_lane` call as they read a `start_session` call. `hooks/start_session_audit.py` and `hooks/start_check.py` import `START_LANE_TOOL` (`hooks/shared_names.py`). Three places copy the name as text: `mods/session-board/hooks/lib.mjs` (`SESSION_START_TOOLS`), the PostToolUse matcher in `settings.json`, and the `tool.run` matcher in `mods/start-lane/hooks/register.mjs`. `START_LANE_TOOL` itself copies the name `mods/start-lane` registers. `agents/general-purpose.md`, `agents/claude.md`, `agents/designer.md` and `agents/design-reviewer.md` withhold `mcp__start-lane__*` as they withhold `mcp__ccd_session__*`.

Not covered:

- The machine load brake (`machine-load-brake`) and the model floor read a start only at PreToolUse. No PreToolUse matcher lists `start_session` (decision `start-session-not-pretooluse`), and none lists `start_lane`: a hook on it may raise a card or prompt, unmeasured. A full machine is flagged in the started session, as for `start_session`.
- The app's lineage reason (a session started by another session cannot start one) may or may not apply to a start made by installed code. Unmeasured.
- The host's handling of `{ deny }` returned from `tool.run` is unmeasured: the shape the audit (`hooks/start_session_audit.py`) and the session board (`mods/session-board/hooks/lib.mjs`, `answered`) receive for a refused or failed start. Both read a `deny` key, an `isError` or an `is_error` as no start.
- `permission_mode` passes through unchanged. The harm: a session starts under a looser mode than the caller's. Measured 13:43 CST Dec 20, 2026: a start with no `permission_mode` argument ran in `bypassPermissions`. The caller's own mode is not known, and no app cap is measured when installed code skips the gate, so whether the app caps a start to the caller's mode is unmeasured.

## Why

The Coordinator is woken by peer messages and agent ends. Most of its turns were not opened by the owner, so its start was refused on those turns, and a lane waited for the owner to type.

Cost, per `outcomes-mechanize-rules`: no new process. The mod runs inside the session process that already loads mods. It writes no file and sets no timer. One `$.mcp.call` per `start_lane` call, from whichever session makes it (call rate unmeasured). The widened PostToolUse matcher (`settings.json`) adds one python start of `hooks/start_session_audit.py` per `start_lane` call, if PostToolUse fires for a mod tool (unmeasured).

Kind: build
Plan: docs/decisions/start-lane-mod.md#the-ruling (all)
Home: mods/start-lane/hooks/register.mjs
