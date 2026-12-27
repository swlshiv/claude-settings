"""The guard's one-driver family: one holder per iOS simulator, Chrome tab and screen (decision one-driver).

guard.py is the only entry point. It calls `hold_check` after every other rule has let the call through, so a call
another rule refuses records no hold, and `release` at SubagentStop. hooks/stall_watch.py calls `release_main` at the
main loop's Stop, so this module imports guard_core only inside the functions that judge a call.

Rule index:
  one-driver           deny. An input action on a simulator (by UDID), a claude-in-chrome tab (by tabId) or the screen
                       (computer-use) that another live holder drives, and an agent's simulator input whose device is
                       missing or no UDID. A holder is the session and the agent_id, empty for the main loop. The main loop's hold
                       never blocks its own session's agents. A hold ends on an event, never on time: SubagentStop, the
                       main loop's Stop, or, at a conflict, a holder that is surely gone (`_gone`). A read takes no
                       hold and is never refused, a screen batch of reads alone included. A screen release drops the
                       caller's own screen hold and is never refused. An unreadable state allows. An override lifts it
                       and moves the hold to the caller.
"""
# INSTALL_ID = "uninstalled"

import json
import os
import time

from shared_names import (
    AGENT_BATCH_TOOL, CHROME_INPUT_TOOLS, CHROME_PREFIX, CHROME_READ_ACTIONS, SCREEN_BATCH_TOOLS, SCREEN_INPUT_TOOLS,
    SCREEN_READ_ACTIONS, SCREEN_RELEASE_TOOLS, SIM_INPUT_ACTIONS, UDID_RE, config_dir,
)

HELD_REASON = (
    "Another holder drives this %s. Use your own simulator or Chrome tab, or wait. Its hold ends when that holder stops: "
    "its agent ends, or its session's turn ends. A screenshot and other reads still pass. (decision one-driver)"
)
UNNAMED_REASON = (
    "An agent names the simulator it drives: pass `device` with its UDID, not its name or `booted`. (decision "
    "one-driver, one holder per simulator)"
)


TERMINAL_API_ERRORS = ("rate_limit", "authentication_failed")  # the `error` of the harness's API error record


def _chrome_items(short: str, tool_input: dict):
    """(tool short name, input) of each call a Chrome tool makes: a batch makes one per item."""
    if short != AGENT_BATCH_TOOL:
        return [(short, tool_input)]
    actions = tool_input.get("actions")
    return [(str(item.get("name", "")).rpartition("__")[2], item.get("input"))
            for item in (actions if isinstance(actions, list) else []) if isinstance(item, dict)]


def targets(tool: str, tool_input: dict) -> dict:
    """{state key: plain name} of what this call drives: empty for a read, and for a call that names no target."""
    from guard_simulator import SIM_MCP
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
    return os.path.join(config_dir(), "state", name)


def _read() -> dict:
    """The holds, {key: [session, agent, wall-clock time taken, transcript path]}. A state that cannot be read or parsed
    holds nothing."""
    try:
        with open(_state_path("one-driver.json"), encoding="utf-8") as handle:
            data = json.load(handle)
        return {key: hold for key, hold in data.items()
                if isinstance(hold, list) and len(hold) == 4 and isinstance(hold[2], (int, float))}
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
    """Run judge() with the state lock held and return its result. A lock that cannot be taken gives None."""
    import file_lock
    try:
        lock = file_lock.wait_lock(_state_path("one-driver.lock"))
    except OSError:
        return None
    try:
        return judge()
    finally:
        os.close(lock)


def _interrupted(transcript, agent: str) -> bool:
    """True when the last record of the agent's transcript says the harness ended it: the interrupt note (TaskStop or
    Esc), or a terminal API error. An agent goes on after any other API error."""
    if not isinstance(transcript, str) or not transcript:
        return False
    import override
    import own_session
    path = own_session.agent_transcript_path(transcript, agent)
    if not os.path.isfile(path):
        name = os.path.basename(path)
        path = next((found for found in own_session.workflow_agent_transcripts(transcript)
                     if os.path.basename(found) == name), "")
    last = next(override._records_backward(path), None)
    if not isinstance(last, dict):
        return False
    if last.get("isApiErrorMessage") is True and last.get("error") in TERMINAL_API_ERRORS:
        return True
    return (last.get("type") == "user"
            and override._assistant_text(last).startswith(override.INTERRUPT_NOTE))  # the text blocks of any record


def _gone(hold: list, caller: str) -> bool:
    """True when the holder of `hold` is surely gone, so a conflict drops the hold. `caller` is the session that asks.
    Whatever cannot be read keeps the hold."""
    session, agent, taken, transcript = hold
    if agent and _interrupted(transcript, agent):
        return True
    import git_reads
    records = git_reads.session_records(strict=True)
    if records is None:
        return False
    judged = [(record, git_reads.session_is_live(record)) for record in records if record.get("sessionId") == session]
    if any(live is None for _record, live in judged):
        return False
    running = [record for record, live in judged if live]
    other = session != caller
    if not running:
        return other
    if all(record["startedAt"] / 1000 > taken for record in running):
        return True  # the hold belongs to an earlier process of the session: an app restart or a resume
    return other and not agent and all(record.get("status") == "idle" for record in running)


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
    from guard_simulator import SIM_MCP
    # A device name or `booted` would be a second key for a device that another holder drives.
    if agent and tool == SIM_MCP and tool_input.get("action") in SIM_INPUT_ACTIONS:
        names = [v for v in map(tool_input.get, ("device", "udid")) if v]
        if not names or not all(isinstance(v, str) and UDID_RE.fullmatch(v) for v in names):
            import guard_core
            guard_core.refuse(tool, "deny", "one-driver", UNNAMED_REASON, str(tool_input.get("action")))
    wanted = targets(tool, tool_input)
    if not wanted:
        return
    transcript = payload.get("transcript_path")

    def keep(holds, keys):
        holds.update({key: [session, agent, time.time(), transcript] for key in keys})
        _write(holds)

    def take():
        holds = _read()
        for key in wanted:
            hold = holds.get(key)
            # The main loop's hold passes to its own session's agents: a parent hands its device to a child.
            if (hold and hold[:2] != [session, agent] and not (agent and hold[:2] == [session, ""])
                    and not _gone(hold, session)):
                return key
        # A holder's further input writes nothing.
        new = [key for key in wanted if key not in holds or holds[key][:2] != [session, agent]]
        if new:
            keep(holds, new)
        return None

    held = _locked(take)
    if held:   # refused with the lock given back
        import guard_core
        # A lifted refusal moves the hold to the caller, so its next call passes and the old holder is refused.
        guard_core.refuse(tool, "deny", "one-driver", HELD_REASON % wanted[held], held,
                          on_lift=lambda: _locked(lambda: keep(_read(), wanted)))


def release(payload) -> None:
    """Drop every hold of the agent that stops."""
    session, agent = _holder(payload)
    if agent:
        _drop(session, agent)


def release_main(payload) -> None:
    """Drop the main loop's holds at its Stop. Its agents' holds stay."""
    session = str(payload.get("session_id") or "")
    if session:
        _drop(session, "")


def _drop(session: str, agent: str, only: str = "") -> None:
    """Drop the holder's holds, or its hold on `only` alone. No state file means no hold, and nothing is written."""
    if not os.path.isfile(_state_path("one-driver.json")):
        return

    def drop():
        holds = _read()
        kept = {key: hold for key, hold in holds.items() if hold[:2] != [session, agent]}
        if only:
            kept.update((key, hold) for key, hold in holds.items() if key != only)
        if len(kept) != len(holds):
            _write(kept)

    _locked(drop)
