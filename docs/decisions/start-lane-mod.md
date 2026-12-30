# start-lane starts a session from installed code, so a woken turn can start a lane

## How it works

- Over Remote Control (you drive from your phone), a session that another session started cannot start a session. A session you opened yourself can.
- From the phone, ask a session you opened yourself (such as the Coordinator) to start things. `start_lane` does not get past this.
- Detaching a session does not remove its child mark. The app's stored record keeps `spawnedFrom` and `startChain` after `lineageDetached` (read from the record, one session).
- Unexplained: one owner report says a computer-sent message to a child lane was refused too (Evidence).
- Proof: the controlled test (Evidence, 21:11-21:13 CST Dec 21, 2026).

## The ruling

Owner ruling, 16:41 CST Dec 10, 2026 (ruling `own-4481-start-lane-open-to-any-session`), typed in chat to the remote-control-start lane. Asked whether to keep the tool open to every non-agent session or build a Coordinator-only check, the owner answered: "it's intentional to be allowed for any session, not a coordinator, anything, goes hand in hand with my 'Hats' rules." The hats rule (`roles-pick-mode-from-request`, root CLAUDE.md) lets a session wear several roles.

Scope: the start-lane mod (`mods/start-lane`, tool `start_lane`) is offered to every session that loads the mod, by intent, not only the Coordinator. The tool starts a session by calling the desktop app's `start_session` tool through `$.mcp.call`, from installed code. The Coordinator calls `start_lane` in place of `start_session` to start a lane. An agent may not call it: an agent's call gets `{ deny: "start_lane: an agent may not start sessions" }` and no start is made, because the `tool.run` hook reads `agentId` on the event, which an agent's call carries and the main loop's does not (per host types, unmeasured live).

- Inputs: The same as `start_session`, except `use_worktree`, which the tool does not advertise: title, prompt, background, context, branch_name, source_branch, model, effort, name, permission_mode, wake_when_done. Any other key is dropped, `use_worktree` included. The start always sets `use_worktree` true: a lane gets its own worktree (rule `parallelism-each-own-checkout`). In the `tool.run` hook the tool's arguments sit on the event `e` itself, beside the envelope keys `tool`, `tool_use_id`, `consent`, `agentId` and `requestMeta`; there is no `e.input` (measured 19:05 CST Dec 7, 2026, with a probe mod). The twelve-key list is the filter, and none of the twelve is an envelope key.
- Initiation: Always `user_asked`. It is not an input, and no input can change it.
- Result: A started session returns the app's text, as it came, as `{ result: <string> }`. An error returns `{ deny: <text> }`, which the model reads as an error result. Whether the audit and the session board count it as a failed call is unmeasured, as is whether PostToolUse fires for a mod's tool at all. An error is a result the app marks `isError`, a result text that begins "Not started:", or a thrown error (text "start_lane: the call threw: <message>. A session may have started; check the session list before you call again.").
- One call: The tool never retries on a refusal, and never retries after an error, because an error can follow a start. It never throws.
- Cost, as this lane reads the scope above; the ruling covers the scope only. Any session that loads the mod can start a session on a turn the owner's message did not open, because the app's turn-origin refusal does not reach a start made by installed code. That cause was measured twice (a probe, 18:09 CST Dec 6, 2026; a probe, 13:43 CST Dec 20, 2026). Under Remote Control, a start by a session that another session started is refused even on a turn the owner's message opened (Evidence, 19:27 CST Dec 21, 2026). Every such start is labelled `user_asked`.

## Owner pick

18:1x CST Dec 6, 2026 (the minute is not on record): "Build the mod in the repo."

## Cause

The app refuses a start on a turn the owner's own message did not open (the turn-origin refusal, measured). Remote Control changes its wording: "The user is working over Remote Control, and this turn didn't begin with a message from them". Remote Control also has a second refusal. It stops a session that another session started from starting a session, even on a turn the owner's message opened. The app's own text gives the reason: "this session was started by another session or forked from one" (measured 19:27 CST Dec 21, 2026, a `start_lane` call). The controlled test (21:11-21:13 CST Dec 21, 2026) also refused a session another session started; its text is not recorded. So Remote Control is a cause too.

## Evidence

- 18:09 CST Dec 6, 2026: a throwaway probe mod made one start through `$.mcp.call` on a turn that another session's message had opened. The app started the session. One run.
- 16:35 CST Dec 6, 2026: the Coordinator's own `start_session` was refused on a turn a peer opened.
- 2 of 2 starts passed on turns the owner typed (16:38 and 17:02 CST Dec 6, 2026).
- 13:43 CST Dec 20, 2026: a throwaway probe, "start-lane live probe (throwaway)", made one `start_lane` call from a lane session, not the Coordinator. The turn was opened by a background command's end, not by a message. The owner had typed in that lane's chat about a minute before, but not on that turn. The start went through: no refusal, no card. The started session was model sonnet, effort low. The app reported `remoteControlActive: true` for it. Whether the app's check counted the call as over Remote Control is unknown. The record does not say whether that session was started by another session. The probe was archived. One run.
- 19:27 CST Dec 21, 2026: an owner message opened the turn, over Remote Control. The owner sent this message from their phone. A lane session, itself started by another session, called `start_lane`. The app refused it: "Not started: The user is working over Remote Control, and this session was started by another session or forked from one, so it can't start sessions that way." No session started. The turn-origin refusal does not explain this refusal, because the owner's message opened the turn.
- 19:28 CST Dec 21, 2026: a later owner turn started a session, local_a17ffe6d ("RC probe 2"), with no refusal. The device that sent that message is not confirmed.
- 19:29 CST Dec 21, 2026: the next owner turn was refused, with the same text. Owner's report (19:30 CST Dec 21, 2026): that message was sent from the owner's computer, and it was a message to a child lane. Cause unexplained.
- 19:52 CST Dec 21, 2026, owner's report, not measured by us: the owner asked the claude-settings Coordinator from their phone to start a test session, and the Coordinator did it. The Coordinator shows no parent session. The refused start was the lane, which had a parent. The tool used is not measured.
- Controlled test, 21:11-21:13 CST Dec 21, 2026 (owner-run, from the phone): the owner opened session A on the Mac and asked A to start a session. A started session B. The owner then asked B to start another session. B was refused. The tool used is not recorded. The owner did not report a result for asking B from the computer, so none is claimed.
- owner, 2026-12-21 21:13 CST: B could not start a session, as predicted. The finding is recorded here so the cause stays on record.
- The refusal follows the caller, not the turn. A session another session started is refused on an owner turn (19:27 CST Dec 21, 2026; controlled test). A session the owner opened is not refused by that check (controlled test). Only the 19:29 CST computer-sent report falls outside this, and its cause is unexplained.

Unmeasured: the tool the Coordinator used under Remote Control (19:52 CST Dec 21, 2026); the tool used in the controlled test (not recorded); a later woken turn after an owner message under Remote Control (not tried, so as not to work round the app's limit).

The 18:09 CST Dec 6 probe's control came from another session at another time. The two probes are two data points for the mod route.

## What this relies on

The route uses a gap in the app: the app lets a start made by installed code past the refusal that stops the model's own start. The gap does not cover Remote Control's refusal of a session another session started (`start_lane` at 19:27 and 19:29 CST Dec 21, 2026). A later app version may close it. Then `start_lane` returns the refusal text and the Coordinator starts nothing until the owner types a turn. Nothing in this repo detects that change.

Covered by name: the post-call start audit (`start-checks-after-call`), the started session's model check (`hooks/start_check.py`), and the session-board usage brake at its session line (85% by default; `/brake usage` or the `brake_lines` option sets it), load brake at full and started-session count (`session-board-mod-limits`) read a `start_lane` call as they read a `start_session` call. `hooks/start_session_audit.py` and `hooks/start_check.py` import `START_LANE_TOOL` (`hooks/shared_names.py`). Three places copy the name as text: `mods/session-board/hooks/lib.mjs` (`LOCAL_START_TOOLS`), the PostToolUse matcher in `settings.json`, and the `tool.run` matcher in `mods/start-lane/hooks/register.mjs`. `START_LANE_TOOL` itself copies the name `mods/start-lane` registers. `agents/general-purpose.md`, `agents/claude.md`, `agents/designer.md` and `agents/design-reviewer.md` withhold `mcp__start-lane__*` as they withhold `mcp__ccd_session__*`.

Not covered:

- The model floor reads a start only at PreToolUse. No PreToolUse matcher lists `start_session` (decision `start-session-not-pretooluse`), and none lists `start_lane`: a hook on it may raise a card or prompt, unmeasured. The machine load brake reads `start_lane` in the session-board mod, not in this mod (decision `machine-load-brake`). The mod's own `start_session` call raises a second `tool.call`, with `next.origin.plugin` `start-lane` (measured Dec 22, 2026, `claude -p` with Haiku and a stub `ccd_session` server; unmeasured in the app). The session-board mod checks one `start_lane` once (decision `session-board-mod-limits`).
- The app's lineage reason (a session started by another session cannot start one) applied to a start made by installed code under Remote Control: the refusals of `start_lane` at 19:27 and 19:29 CST Dec 21, 2026. The controlled test (21:11-21:13 CST Dec 21, 2026) refused a session another session started, but its tool is not recorded, so it is not shown to be installed code. Outside Remote Control it is unmeasured.
- The host's handling of `{ deny }` returned from `tool.run` is unmeasured: the shape the audit (`hooks/start_session_audit.py`) and the session board (`mods/session-board/hooks/lib.mjs`, `answered`) receive for a refused or failed start. Both read a `deny` key, an `isError` or an `is_error` as no start.
- `permission_mode` passes through unchanged. The harm: a session starts under a looser mode than the caller's. Measured 13:43 CST Dec 20, 2026: a start with no `permission_mode` argument ran in `bypassPermissions`. The caller's own mode is not known, and no app cap is measured when installed code skips the gate, so whether the app caps a start to the caller's mode is unmeasured.

## Why

The Coordinator is woken by peer messages and agent ends. Most of its turns were not opened by the owner, so its start was refused on those turns, and a lane waited for the owner to type.

Cost, per `outcomes-mechanize-rules`: no new process. The mod runs inside the session process that already loads mods. It writes no file and sets no timer. One `$.mcp.call` per `start_lane` call, from whichever session makes it (call rate unmeasured). The widened PostToolUse matcher (`settings.json`) adds one python start of `hooks/start_session_audit.py` per `start_lane` call, if PostToolUse fires for a mod tool (unmeasured).

Kind: build
Plan: docs/decisions/start-lane-mod.md#the-ruling (all)
Home: mods/start-lane/hooks/register.mjs
