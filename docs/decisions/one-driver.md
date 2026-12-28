# Who drives a simulator, a Chrome tab or the screen

## The ruling

Grant: owner, 2026-12-26 13:48 CST, "There you go, much better, i've set you in ultracode. Proceed.", answering "Build these guardrails first, then you open all tools to helpers?". The guardrails that question named include "one holder per simulator, Chrome or screen, checked on every action".

- One holder drives each iOS simulator (by UDID), each claude-in-chrome tab (by tabId) and the screen (computer-use, one per machine). Rule `one-driver` refuses an input action on a target that another live holder has. It refuses the main session too.
- A holder is the session and the `agent_id`, empty for the main loop. The main loop's hold never blocks its own session's agents, so a session hands its device to an agent. The agent's input then takes the hold. An agent's hold blocks every other holder, its own session included.
- Only an input action takes a hold and is checked: the simulator `control` actions in `SIM_INPUT_ACTIONS`, the Chrome tools in `CHROME_INPUT_TOOLS` (each item of a `browser_batch` too), and the computer-use calls in `SCREEN_INPUT_TOOLS`. All three lists are in `hooks/shared_names.py`. A read takes no hold and is never refused, the simulator `screenshot`, `inspect` and `attach` included.
- A `computer_batch` or `app_batch` whose every item is in `SCREEN_READ_ACTIONS` is a read. A batch with one input item, or with no items, is input.
- `release_full_control` and `app_release` (`SCREEN_RELEASE_TOOLS`) take no hold and are never refused by this rule. Each drops the caller's own screen hold, and leaves another holder's in place.
- An agent's simulator input with no `device` or `udid`, or with one that is no UDID (a device name, `booted`), is refused: it names the UDID. The session's own call passes.
- A hold ends on an event, never on time (decision `time-limits-end-hangs-only`: a number the repo picks for itself is not a fixed limit). A hold records the session, the `agent_id`, the wall-clock time it was taken and the payload's `transcript_path`. A holder's further input writes nothing.
- A hold ends at its agent's SubagentStop. A stop that the guard refuses keeps the hold.
- The main loop's Stop drops that session's main-loop holds, a blocked Stop's next run too. Its agents' holds stay. It runs inside `hooks/stall_watch.py --stop`, and a fault there changes no output.
- At a conflict only, a hold is dead, and the caller takes the target, when one of these is sure. Anything that cannot be read keeps the hold.
  - An agent's hold: the last record of its transcript is the harness's interrupt note (`override.INTERRUPT_NOTE`), as after `TaskStop` or Esc, or a terminal API error: `isApiErrorMessage` true and `error` `rate_limit` or `authentication_failed` (`TERMINAL_API_ERRORS`). Both the Agent and the Workflow transcript places are read.
  - A holder of another session: no session record has its id, or each record with it reads confirmed not live. A sessions folder that cannot be listed, or a record file that cannot be read or parsed, keeps the hold.
  - Any holder: every live record of its session started after the hold was taken, so the hold belongs to an earlier process (app restart or resume).
  - A main-loop holder of another session whose live records say `idle`. Never an agent's hold.
- The judgment is `hooks/guard_holder.py`. The guard runs it after every other rule, so a call another rule refuses records no hold. The session's own Chrome and computer-use calls meet this rule alone.
- While rule `agent-no-mcp-tools` stands (decision `agent-no-remote-tools`), it refuses an agent's simulator, Chrome and computer-use calls first, since no allow entry covers them. So until the opening change, the holds are the sessions' own.
- The refusal promises no time. The owner's typed override lifts it (`owner-override`) and moves the hold to the caller, so the old holder is refused next.

Lane picks the owner may reverse:

- Counted as input: `mouse_move`, `switch_display`, `write_clipboard`, `teach_batch`, `teach_step`, `app_focus`, `app_bring_to_current_space` and the Chrome `resize_window`.
- Counted as reads: the Chrome `computer` actions `screenshot`, `zoom` and `wait`, and the same three and `cursor_position` in a screen batch.

## The mistake it stops

Two sessions or agents tap, type or click the same device, tab or screen, and each reads the other's state as its own. No recorded incident: the rule stands on the grant.

## Cost

- State: one file under `<config>/state/` and its lock file beside it, not pinned by name. Each input call takes the lock and reads the file. It writes only when the holder changes. A read and a refused call write no hold. The case `one-driver: a read writes no hold, and a holder's further input writes nothing` (tests/guard/s44400-one-driver.py) pins the writes.
- An agent's SubagentStop and the main loop's Stop take the lock and read the file only when the file exists, and write only when they drop a hold. The case `one-driver: the main loop's Stop writes nothing with no hold, and a broken state changes no output` pins the Stop.
- At a conflict: a tail read of an agent holder's transcript, then the session records and a process start-time read for each record of the holder's session. The time is unmeasured. The Stop adds no hook entry and no process; its added time is unmeasured.
- Processes: at most one guard start per call to a Chrome or computer-use tool that the matcher names, in every session, a Chrome `computer` screenshot included. The simulator tool was matched already. The time of a start is unmeasured. In `lint/test_settings_matcher.py`, class `ActingToolMatcher` pins the driving names, and class `McpGuardStarts` pins that an unlisted MCP tool starts none.

## Gaps

- A holder that ends its turn to wait for pending work loses its main-loop hold.
- After an Esc of the main loop while background work keeps the session `busy`, the hold stays until the next turn end.
- Whether a session's status turns `idle` after Esc is unmeasured.
- Whether a stopped workflow's agents end on the interrupt note is unmeasured.
- An API error with any other `error` value keeps the hold, `server_error` included, since an agent can go on after a lost connection or a sleep. An agent which does die on such an error keeps its hold.
- Whether SubagentStop fires after an API error is unmeasured.
- A separate config folder has its own hold file, so its holds and another folder's do not see each other.
- A session that writes no session record reads as gone to another session. Which kinds of session write none is unmeasured.
- A hold that outlives its process (no turn end before a restart) is not rewritten by the next input, so another session may still take it.
- A state file that cannot be read or parsed holds nothing, and the next input rewrites it. A lock that cannot be taken lets the call through.
- The session's own call that names a simulator by device name or `booted` counts as a target apart from its UDID.
- A Chrome call with no `tabId` takes no hold. `select_browser` is not judged.
- A call that an override of another rule lifted takes no hold and is not checked.
- Not held: built-in browser pane tabs, raw `simctl`, a browser driven from the shell, the cloud `remote-devices` computer tools. The pane is left out because its calls are frequent, a hold would start a process for each in every session, no clash is recorded, and each agent can open its own tab.

Kind: process
Home: hooks/guard_holder.py
Home: hooks/stall_watch.py
Home: hooks/shared_names.py
Home: settings.json
