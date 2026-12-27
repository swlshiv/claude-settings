"""The guard's one-driver family: one holder per iOS simulator, Chrome tab and screen (decision one-driver).

guard.py is the only entry point. It calls `hold_check` after every other rule has let the call through, so a call
another rule refuses records no hold, and `release` at SubagentStop.

Rule index:
  one-driver           deny. An input action on a simulator (by UDID), a claude-in-chrome tab (by tabId) or the screen
                       (computer-use) that another live holder drives, and an agent's simulator input whose device is
                       missing or no UDID. A holder is the session and the agent_id, empty for the main loop. The main loop's hold
                       never blocks its own session's agents. A hold ends at SubagentStop, or 600 s after the last
                       input. A read takes no hold and is never refused, a screen batch of reads alone included. A screen release
                       drops the caller's own screen hold and is never refused. An unreadable state allows. An override lifts it.
"""
# INSTALL_ID = "uninstalled"

import json
import os

import guard_core
from guard_simulator import SIM_MCP
from shared_names import (
    AGENT_BATCH_TOOL, CHROME_INPUT_TOOLS, CHROME_PREFIX, CHROME_READ_ACTIONS, SCREEN_BATCH_TOOLS, SCREEN_INPUT_TOOLS,
    SCREEN_READ_ACTIONS, SCREEN_RELEASE_TOOLS, SIM_INPUT_ACTIONS, UDID_RE,
)

HOLD_SECONDS = 600  # time-pinned-ok: the case one-driver `age` pins it on both sides
# A holder's own hold is rewritten only when it is this old, so a run of input calls writes about once a minute.
REWRITE_SECONDS = 60  # time-pinned-ok: only how often a holder's own state is rewritten; it refuses nothing

HELD_REASON = (
    "Another holder drives this %s. Use your own simulator or Chrome tab, or wait. Its hold ends when that agent ends, "
    "or 10 minutes after its last input. A screenshot and other reads still pass. (decision one-driver)"
)
UNNAMED_REASON = (
    "An agent names the simulator it drives: pass `device` with its UDID, not its name or `booted`. (decision "
    "one-driver, one holder per simulator)"
)


def _chrome_items(short: str, tool_input: dict):
    """(tool short name, input) of each call a Chrome tool makes: a batch makes one per item."""
    if short != AGENT_BATCH_TOOL:
        return [(short, tool_input)]
    actions = tool_input.get("actions")
    return [(str(item.get("name", "")).rpartition("__")[2], item.get("input"))
            for item in (actions if isinstance(actions, list) else []) if isinstance(item, dict)]


def targets(tool: str, tool_input: dict) -> dict:
    """{state key: plain name} of what this call drives: empty for a read, and for a call that names no target."""
    if tool == SIM_MCP:
        if tool_input.get("action") not in SIM_INPUT_ACTIONS:
            return {}
        return {"sim:" + name.upper(): "simulator" for name in map(tool_input.get, ("device", "udid"))
                if isinstance(name, str) and name}
    server, _, short = tool.rpartition("__")
    if server + "__" == CHROME_PREFIX:
        found = {}
        for name, given in _chrome_items(short, tool_input):
            if name not in CHROME_INPUT_TOOLS or not isinstance(given, dict):
                continue
            if name == "computer" and given.get("action") in CHROME_READ_ACTIONS:
                continue
            tab = given.get("tabId")
            if isinstance(tab, (int, str)) and str(tab):
                found["chrome:%s" % tab] = "Chrome tab"
        return found
    if tool not in SCREEN_INPUT_TOOLS or (tool in SCREEN_BATCH_TOOLS and _reads_only(tool_input.get("actions"))):
        return {}
    return {"screen": "screen"}


def _reads_only(actions) -> bool:
    """True for a screen batch whose every item reads. A batch with no items counts as input."""
    return isinstance(actions, list) and bool(actions) and all(
        isinstance(item, dict) and item.get("action") in SCREEN_READ_ACTIONS for item in actions)


def _state_path(name: str) -> str:
    return os.path.join(guard_core.config_dir(), "state", name)


def _read(now: float) -> dict:
    """The live holds, {key: [session, agent, stamp]}. A state that cannot be read or parsed holds nothing."""
    try:
        with open(_state_path("one-driver.json"), encoding="utf-8") as handle:
            data = json.load(handle)
        return {key: hold for key, hold in data.items() if now - hold[2] < HOLD_SECONDS}
    except Exception:
        return {}


def _write(holds: dict) -> None:
    path = _state_path("one-driver.json")
    scratch = "%s.%d.tmp" % (path, os.getpid())
    try:
        with open(scratch, "w", encoding="utf-8") as handle:
            json.dump(holds, handle)
        os.replace(scratch, path)
    except OSError:
        if os.path.exists(scratch):
            os.remove(scratch)


def _locked(judge):
    """Run judge(now) with the state lock held and return its result. A lock that cannot be taken gives None."""
    import file_lock
    import local_time
    try:
        lock = file_lock.wait_lock(_state_path("one-driver.lock"))
    except OSError:
        return None
    try:
        return judge(local_time.clock().timestamp())
    finally:
        os.close(lock)


def _holder(payload) -> tuple:
    return str(payload.get("session_id") or ""), str(payload.get("agent_id") or "")


def hold_check(payload) -> None:
    """Refuse an input action on a target another holder has, else record this holder's hold."""
    tool = payload.get("tool_name") or ""
    tool_input = payload.get("tool_input")
    session, agent = _holder(payload)
    if not session or not isinstance(tool_input, dict):
        return
    if tool in SCREEN_RELEASE_TOOLS:
        _drop(session, agent, "screen")
        return
    # A device name or `booted` would be a second key for a device that another holder drives.
    if agent and tool == SIM_MCP and tool_input.get("action") in SIM_INPUT_ACTIONS:
        names = [v for v in map(tool_input.get, ("device", "udid")) if v]
        if not names or not all(isinstance(v, str) and UDID_RE.fullmatch(v) for v in names):
            guard_core.refuse(tool, "deny", "one-driver", UNNAMED_REASON, str(tool_input.get("action")))
    wanted = targets(tool, tool_input)
    if not wanted:
        return

    def take(now):
        holds = _read(now)
        for key in wanted:
            hold = holds.get(key)
            # The main loop's hold passes to its own session's agents: a parent hands its device to a child.
            if hold and hold[:2] != [session, agent] and not (agent and hold[:2] == [session, ""]):
                return key
        stale = [key for key in wanted
                 if key not in holds or holds[key][:2] != [session, agent] or now - holds[key][2] >= REWRITE_SECONDS]
        if stale:
            holds.update({key: [session, agent, now] for key in stale})
            _write(holds)
        return None

    held = _locked(take)
    if held:   # refused with the lock given back
        guard_core.refuse(tool, "deny", "one-driver", HELD_REASON % wanted[held], held)


def release(payload) -> None:
    """Drop every hold of the agent that stops."""
    session, agent = _holder(payload)
    if agent:
        _drop(session, agent)


def _drop(session: str, agent: str, only: str = "") -> None:
    """Drop the holder's holds, or its hold on `only` alone. No state file means no hold, and nothing is written."""
    if not os.path.isfile(_state_path("one-driver.json")):
        return

    def drop(now):
        holds = _read(now)
        kept = {key: hold for key, hold in holds.items() if hold[:2] != [session, agent]}
        if only:
            kept.update((key, hold) for key, hold in holds.items() if key != only)
        if len(kept) != len(holds):
            _write(kept)

    _locked(drop)
