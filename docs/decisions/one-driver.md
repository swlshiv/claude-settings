# Who drives a simulator, a Chrome tab or the screen

## The ruling

Grant: owner, 2026-12-26 13:48 CST, "There you go, much better, i've set you in ultracode. Proceed.", answering "Build these guardrails first, then you open all tools to helpers?". The guardrails that question named include "one holder per simulator, Chrome or screen, checked on every action".

- One holder drives each iOS simulator (by UDID), each claude-in-chrome tab (by tabId) and the screen (computer-use, one per machine). Rule `one-driver` refuses an input action on a target that another live holder has. It refuses the main session too.
- A holder is the session and the `agent_id`, empty for the main loop. The main loop's hold never blocks its own session's agents, so a session hands its device to an agent. The agent's input then takes the hold. An agent's hold blocks every other holder, its own session included.
- Only an input action takes a hold and is checked: the simulator `control` actions in `SIM_INPUT_ACTIONS`, the Chrome tools in `CHROME_INPUT_TOOLS` (each item of a `browser_batch` too), and the computer-use calls in `SCREEN_INPUT_TOOLS`. All three lists are in `hooks/shared_names.py`. A read takes no hold and is never refused, the simulator `screenshot`, `inspect` and `attach` included.
- A `computer_batch` or `app_batch` whose every item is in `SCREEN_READ_ACTIONS` is a read. A batch with one input item, or with no items, is input.
- `release_full_control` and `app_release` (`SCREEN_RELEASE_TOOLS`) take no hold and are never refused by this rule. Each drops the caller's own screen hold, and leaves another holder's in place.
- An agent's simulator input with no `device` or `udid`, or with one that is no UDID (a device name, `booted`), is refused: it names the UDID. The session's own call passes.
- A hold ends at the agent's SubagentStop, or 600 s after its last input. A stop that the guard refuses keeps the hold. Nothing handles `TaskStop`.
- The judgment is `hooks/guard_holder.py`. The guard runs it after every other rule, so a call another rule refuses records no hold. The session's own Chrome and computer-use calls meet this rule alone.
- While rule `agent-no-mcp-tools` stands (decision `agent-no-remote-tools`), it refuses an agent's simulator, Chrome and computer-use calls first, since no allow entry covers them. So until the opening change, the holds are the sessions' own.
- The owner's typed override lifts it (`owner-override`).

Lane picks the owner may reverse:

- The 600 s. The owner has not ruled the number.
- Counted as input: `mouse_move`, `switch_display`, `write_clipboard`, `teach_batch`, `teach_step`, `app_focus`, `app_bring_to_current_space` and the Chrome `resize_window`.
- Counted as reads: the Chrome `computer` actions `screenshot`, `zoom` and `wait`, and the same three and `cursor_position` in a screen batch.

## The mistake it stops

Two sessions or agents tap, type or click the same device, tab or screen, and each reads the other's state as its own. No recorded incident: the rule stands on the grant.

## Cost

- State: one file under `<config>/state/` and its lock file beside it, not pinned by name. Each input call takes the lock and reads the file. A holder's own hold is rewritten only when it is old enough, and a read and a refused call write no hold. The case `one-driver: a read writes no hold, and a hold is rewritten at most about once a minute` (tests/guard/s44400-one-driver.py) pins the writes.
- An agent's SubagentStop takes the lock and reads the file only when the file exists, and writes only when it drops a hold.
- Processes: at most one guard start per call to a Chrome or computer-use tool that the matcher names, in every session, a Chrome `computer` screenshot included. The simulator tool was matched already. The time of a start is unmeasured. In `lint/test_settings_matcher.py`, class `ActingToolMatcher` pins the driving names, and class `McpGuardStarts` pins that an unlisted MCP tool starts none.

## Gaps

- A hold may expire as much as 60 s early, since its time is the last write.
- A state file that cannot be read or parsed holds nothing, and the next input rewrites it. A lock that cannot be taken lets the call through.
- The session's own call that names a simulator by device name or `booted` counts as a target apart from its UDID.
- A Chrome call with no `tabId` takes no hold. `select_browser` is not judged.
- A call that an override of another rule lifted takes no hold and is not checked.
- Not held: built-in browser pane tabs, raw `simctl`, a browser driven from the shell, the cloud `remote-devices` computer tools. The pane is left out because its calls are frequent, a hold would start a process for each in every session, no clash is recorded, and each agent can open its own tab.

Kind: process
Home: hooks/guard_holder.py
Home: hooks/shared_names.py
Home: settings.json
