# start-lane

A mod. It adds one tool, `start_lane`, to the session. The tool starts a session by calling the desktop app's `start_session` tool from installed code. The Coordinator calls `start_lane` in place of `start_session` to start a lane. Every session that loads the mod is offered the tool, by intent, not only the Coordinator (owner ruling, 16:41 CST Dec 10, 2026; ruling `own-4481-start-lane-open-to-any-session`).

Why: the app refuses `mcp__ccd_session__start_session` on a turn the owner's own message did not open. A start made by installed code is allowed on such a turn. Record: `docs/decisions/start-lane-mod.md`.

## What it does

- Tool name for the model: `mcp__start-lane__start_lane`. It is not deferred.
- Inputs: the same as `start_session`, except `use_worktree`, which the tool does not advertise: `title`, `prompt`, `background`, `context`, `branch_name`, `source_branch`, `model`, `effort`, `name`, `permission_mode`, `wake_when_done`. Any other key is dropped, `use_worktree` included. In the `tool.run` hook the arguments arrive on the event itself, beside the host's `tool` and `tool_use_id` keys (there is no `e.input`); the twelve-key list drops the host's keys.
- `initiation` is always `user_asked`. It is not an input.
- It makes one `$.mcp.call("ccd_session", "start_session", args)` and returns the app's text as it came as `{ result }`. A refusal (`isError`, or text that begins "Not started:") or a thrown error comes back as `{ deny: text }`, an error result.
- It never retries. It never throws: a thrown error returns `{ deny }` with text that says a session may have started and to check the session list before a second call.
- An agent's call is refused: the `tool.run` hook returns `{ deny }` and no start is made (per host types, unmeasured live). The agents `general-purpose`, `claude`, `designer` and `design-reviewer` withhold the tool.
- Cost, as this lane reads the scope above; the ruling covers the scope only. Any session that loads the mod can start a session on a turn the owner's message did not open, because the app's turn-origin gate does not stop a start made by installed code. That cause was measured once (one probe, 18:09 CST Dec 6, 2026). Every such start is labelled `user_asked`.
- `use_worktree` is always `true`. `permission_mode` passes through unchanged; whether the app caps it is unmeasured.

## Not covered

- The machine load brake and the model floor read a start only at PreToolUse, where no matcher lists `start_session` or `start_lane`. The post-call start audit, the started session's model check, and the session board's usage brake and started-session count do read `start_lane`.
- How the host passes a `{ deny }` result to the audit and the session board is unmeasured. See the record.
- An app version may close the gap this tool uses. Then the start is refused again and the tool returns the refusal text as an error.

## Files

- `hooks/register.mjs`: the tool. It exports `buildStartArgs`, `resultText` and `startLane`, which hold no host call, so a test can load them.
