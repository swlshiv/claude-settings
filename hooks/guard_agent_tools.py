"""The guard's agent-mcp-kind family: which kind of MCP call an agent may make (decision agent-no-remote-tools).

guard.py is the only entry point for a call its PreToolUse matcher names. The session-board mod calls `mod_ask`
for every other MCP call of an agent. Both read `judgment`, and the lists it reads are in shared_names.py.

Rule index:
  agent-mcp-kind       deny. A call by an agent (the payload carries a non-empty agent_id) to an MCP tool that is neither
                       a read nor an act on shared_names.AGENT_ACTS, or is on AGENT_CARD_TOOLS, judged on the name as sent. Also a read whose
                       short name is on AGENT_REFUSED_READS, and a terminal run that names no absolute cwd. The claude-code-remote
                       outward tools stay with agent-no-remote-tools. The session's own call passes. Judged before
                       agent-no-mcp-tools. An override lifts the guard's refusal. None lifts the mod's (`mod_ask`).
"""
# INSTALL_ID = "uninstalled"

import json
import os
import re

import guard_core
from guard_core import HOOKS_HOME as _HERE
from shared_names import (
    AGENT_ACTS, AGENT_BATCH_TOOL, AGENT_CARD_TOOLS, AGENT_READ_COMPOUND, AGENT_READ_NAMES, AGENT_READ_SHAPE, AGENT_REFUSED_ACTIONS,
    AGENT_REFUSED_READS, REMOTE_OUTWARD_TOOLS, TERMINAL_RUN_TOOL, install_root,
)

AGENT_MCP_REASON = (
    "An agent's MCP call passes only as a read or as an act on the allowed list, and this call is neither. Put the "
    "exact call you need in your report, the tool name and its input, and the session that spawned you makes it. "
    "(decision agent-no-remote-tools, an agent reads and the session makes the other calls)"
)

AGENT_REFUSED_READ_REASON = (
    "An agent may not make this call: its name has the shape of a read, and it returns a credential. Put the need in "
    "your report, and the session that spawned you makes the call if it must be made. "
    "(decision agent-no-remote-tools, an agent reads no secret)"
)
AGENT_CWD_REASON = (
    "An agent's terminal call must name a `cwd` by its absolute path. Without one it runs in the tab's folder while "
    "the guard judges it in the session's folder. Send the call again with `cwd` set to the absolute path of the folder it must run in. "
    "(decision agent-no-remote-tools, terminal commands)"
)


def _is_read(short: str) -> bool:
    if short in AGENT_READ_NAMES:
        return True
    return bool(re.match(AGENT_READ_SHAPE, short)) and not re.search(AGENT_READ_COMPOUND, short)


def _allowed(tool: str, tool_input) -> bool:
    """True when the call is a read or a listed act. A browser batch passes only when each item it names does.
    A tool that raises a card passes as neither."""
    if tool in AGENT_CARD_TOOLS:
        return False
    server, _, short = tool.rpartition("__")
    acts = AGENT_ACTS.get(server[len("mcp__"):], ())
    if short not in acts:
        return _is_read(tool.split("__", 2)[-1])
    if not isinstance(tool_input, dict):
        return True
    if tool_input.get("action") in AGENT_REFUSED_ACTIONS.get(tool, ()):
        return False
    actions = tool_input.get("actions")
    if short != AGENT_BATCH_TOOL or not isinstance(actions, list):
        return True
    names = [str(item.get("name", "")).rpartition("__")[2] for item in actions if isinstance(item, dict)]
    return all(not name or name in acts or _is_read(name) for name in names)


def judgment(tool: str, tool_input) -> str:
    """The refusal reason for an agent's call, else ''. A tool that is no MCP tool, and an outward claude-code-remote
    tool (rule agent-no-remote-tools), are not judged here."""
    if not tool.startswith("mcp__") or tool in REMOTE_OUTWARD_TOOLS:
        return ""
    if tool.rpartition("__")[2] in AGENT_REFUSED_READS:
        return AGENT_REFUSED_READ_REASON
    if tool == TERMINAL_RUN_TOOL:
        cwd = tool_input.get("cwd") if isinstance(tool_input, dict) else None
        if not isinstance(cwd, str) or not os.path.isabs(os.path.expanduser(cwd)):
            return AGENT_CWD_REASON
    return "" if _allowed(tool, tool_input) else AGENT_MCP_REASON


def early_hit(call):
    """Rule agent-mcp-kind on the name as sent. guard.py runs this ahead of agent-no-mcp-tools, so an agent reads this
    remedy. The main session passes. An override lifts it."""
    if not call.payload.get("agent_id"):
        return
    tool = call.payload.get("tool_name") or ""
    tool = call.payload.get("sent_tool") or tool   # a terminal call is read as Bash by now
    reason = judgment(tool, call.payload.get("tool_input"))
    if reason:
        guard_core.refuse(tool, "deny", "agent-mcp-kind", reason, tool)


def _guard_matcher_names() -> tuple:
    """The names of the guard's PreToolUse matcher in settings.json: the install root's copy, then the config folder's.
    An unreadable file gives (), so each call is judged."""
    for folder in (install_root(_HERE), guard_core.config_dir()):
        try:
            with open(os.path.join(folder, "settings.json"), encoding="utf-8-sig") as handle:
                entries = json.load(handle)["hooks"]["PreToolUse"]
            return tuple(name for entry in entries if any("guard.py" in hook.get("command", "") for hook in entry["hooks"])
                         for name in entry["matcher"].split("|"))
        except Exception:
            continue
    return ()


def mod_ask(session_id: str, agent_id: str, tool: str, input_json: str) -> None:
    """The session-board mod's question for an agent's call. A tool the guard matcher names passes here, since the guard
    judges it and an override is spent once. A refusal prints the guard's deny object and exits. No override lifts it:
    this path registers no override veto, and guard_core reads that as vetoed."""
    if tool in _guard_matcher_names():
        return
    reason = judgment(tool, json.loads(input_json))
    if reason:
        guard_core.set_log_session(session_id)
        guard_core.set_override_context(session_id, agent_id)
        guard_core.refuse(tool, "deny", "agent-mcp-kind", reason, tool)
