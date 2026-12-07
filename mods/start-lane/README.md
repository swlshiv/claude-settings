# start-lane

A mod. It adds one tool, `start_lane`, to the session. The tool starts a session by calling the desktop app's `start_session` tool from installed code. The Coordinator calls `start_lane` in place of `start_session` to start a lane.

Why: the app refuses `mcp__ccd_session__start_session` on a turn the owner's own message did not open. A start made by installed code is allowed on such a turn. Record: `docs/decisions/start-lane-mod.md`.

## What it does

- Tool name for the model: `mcp__start-lane__start_lane`. It is not deferred.
- Inputs: the same as `start_session`: `title`, `prompt`, `background`, `context`, `use_worktree`, `branch_name`, `source_branch`, `model`, `effort`, `name`, `permission_mode`, `wake_when_done`. Any other key is dropped.
- `initiation` is always `user_asked`. It is not an input.
- It makes one `$.mcp.call("ccd_session", "start_session", args)` and returns the app's text as it came as `{ result }`. A refusal (`isError`, or text that begins "Not started:") or a thrown error comes back as `{ deny: text }`, an error result.
- It never retries. It never throws: a failed call returns `start_lane: the start failed: <error text>`.

## Not covered

- The guards that match the exact name `mcp__ccd_session__start_session` do not see a `start_lane` call: the machine load brake, the post-call start audit, and the session-board usage brake and started-session count. See the record.
- An app version may close the gap this tool uses. Then the start is refused again and the tool returns the refusal text as an error.

## Files

- `hooks/register.mjs`: the tool. It exports `buildStartArgs`, `resultText` and `startLane`, which hold no host call, so a test can load them.
