# Who drives a simulator, a Chrome tab or the screen

## The ruling

- One holder drives each iOS simulator (by UDID), each claude-in-chrome tab (by tabId) and the screen (computer-use, one per machine). Rule `one-driver` refuses an input action on a target that another live holder has. Grant: owner, 2026-12-26 13:48 CST, "There you go, much better, i've set you in ultracode. Proceed.", answering "Build these guardrails first, then you open all tools to helpers?". The guardrails that question named include "one holder per simulator, Chrome or screen, checked on every action". The lane picks below may be reversed by the owner.
- A holder is the session and the `agent_id`, empty for the main loop. The main loop's hold never blocks its own session's agents, so a session hands its device to an agent. An agent's hold blocks every other holder, its own session included.
- Only an input action takes a hold and is checked: the simulator `control` actions in `SIM_INPUT_ACTIONS`, the Chrome tools in `CHROME_INPUT_TOOLS` (not the `computer` actions `screenshot`, `zoom` and `wait`, and each item of a `browser_batch`), and the computer-use calls in `SCREEN_INPUT_TOOLS`. All three lists are in `hooks/shared_names.py`. A read takes no hold and is never refused.
- An agent's simulator input with no `device` is refused: it names the UDID. The session's own unnamed call passes.
- A hold ends at the agent's SubagentStop, or 600 s after its last input. A `TaskStop` ends nothing by itself.
- The judgment is `hooks/guard_holder.py`. The guard runs it after every other rule, so a call another rule refuses records no hold. The session's own Chrome and computer-use calls meet this rule alone.
- The owner's typed override lifts it (`owner-override`).

## The mistake it stops

Two sessions or agents tap, type or click on the same device, tab or screen, and each reads the other's state as its own. No recorded incident: the rule stands on the grant.

## Cost

- State: one file, `<config>/state/one-driver.json`, and its lock file beside it (`hooks/file_lock.py`). A holder's own hold is rewritten only when it is 60 s old. A new or taken hold writes at once, and SubagentStop writes when it drops one. A read and a refused call write no hold. The case `one-driver: a read writes no hold, and a hold is rewritten at most about once a minute` (tests/guard/s44400-one-driver.py) pins it.
- Processes: one guard start per Chrome or computer-use input call, in every session, since the matcher now names those tools. The simulator tool was matched already. The time of one start is not measured. Class `McpGuardStarts` in `lint/test_settings_matcher.py` pins that an unlisted MCP tool starts none.

## Gaps

- A hold may end up to 60 s early, since its time is the last write.
- A state file that cannot be read or parsed holds nothing, and the next input rewrites it.
- A simulator named by device name and by UDID counts as two targets.
- A Chrome call with no `tabId` takes no hold. `select_browser` is not judged.
- A call that an override of another rule lifted takes no hold and is not checked.
- Not held: built-in browser pane tabs (frequent calls, a process start each in every session, no recorded clash, each agent can open its own tab), raw `simctl`, a browser driven from the shell, the cloud `remote-devices` computer tools.

Kind: process
Home: hooks/guard_holder.py
Home: settings.json
