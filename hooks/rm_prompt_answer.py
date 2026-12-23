#!/usr/bin/env python3
"""At a permission request, answers allow for a guarded delete of a safe, bound path (Bash, bypass mode), and refuses an agent's MCP call. Prints nothing otherwise.

An MCP tool (`tool_name` starting `mcp__`) is judged first, before any read of the command. A call by an agent (a
non-empty `agent_id`) gets a deny decision with AGENT_NO_MCP_REASON, with no allow-list read: a prompt only appears when no allow
entry covers the call, and an agent cannot answer it (rule agent-no-mcp-tools in hooks/guard.py, decision
agent-no-remote-tools). A main session's call, an empty `agent_id`, or a call that an active override for that rule
lifts prints nothing, so the normal prompt shows.

Decision rm-on-a-variable-needs-a-guard (an rm on a variable needs a guard).
It answers allow only when all of these hold, and prints nothing otherwise:
- `permission_mode` is "bypassPermissions";
- the command is only simple assignments and `rm` calls, with no pipe, and it binds no name
  that an rm target does not expand;
- each `rm` target is one `${NAME:?}` plus plain folder names;
- NAME is assigned once, before the rm, to a plain literal that guard.py's `_rm_target_bad`
  does not read as /, home, the cwd or a parent of either.
The shell reading (`split_segments`, `segment_tokens`) and the critical-path reading come from
guard.py. Any error gives no output and exit 0.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))

MCP_RULE = "agent-no-mcp-tools"
# Said when guard.py or guard_rule9.py will not import, so AGENT_NO_MCP_REASON is out of reach.
FALLBACK_MCP_REASON = ("An agent's MCP call is refused: the guard that judges it will not import. Ask the main session "
                       "to make the call, or to fix hooks/guard.py.")


def refuse_mcp(message: str) -> dict:
    return {"hookSpecificOutput": {"hookEventName": "PermissionRequest",
                                   "decision": {"behavior": "deny", "message": message}}}


ALLOW = {"hookSpecificOutput": {"hookEventName": "PermissionRequest",
                                "decision": {"behavior": "allow"}}}
# After shlex: no expansion, glob, brace, tilde, quote, space, redirect or `..`.
_PLAIN = r"[\w.#@%+=:,'-]+"
_VALUE = re.compile(r"(?!.*(?:^|/)\.\.(?:/|$))[\w./#@%+=:,-]+")
_TARGET = re.compile(r"\$\{([A-Za-z_]\w*):\?\}((?:/%s)*)" % _PLAIN)
_REFUSED = {"IFS", "PATH"}   # word splitting and command lookup: never bound, never expanded
_FLAG = re.compile(r"-[A-Za-z]+|--")


def allowed(command: str, cwd: str) -> bool:
    ends = []
    segments = guard.split_segments(command, ends)
    if "|" in ends or "||" in ends:
        return False
    bound, used, deletes = {}, set(), 0
    for segment in segments:
        tokens = guard.segment_tokens(segment)
        if tokens is None:
            return False
        if not tokens:
            continue
        if tokens[0] == "rm":
            words = tokens[1:]
            while words and _FLAG.fullmatch(words[0]) and words.pop(0) != "--":
                pass
            if not words:
                return False
            for word in words:
                m = _TARGET.fullmatch(word)
                if not m or m.group(1) not in bound or m.group(1) in _REFUSED or any(
                        p in (".", "..") for p in m.group(2).split("/")[1:]):
                    return False
                if guard._rm_target_bad(bound[m.group(1)] + m.group(2), cwd):
                    return False
                used.add(m.group(1))
            deletes += 1
            continue
        for token in tokens:
            if not guard.ASSIGNMENT.match(token):
                return False
            name, value = token.split("=", 1)
            if (name in bound or name in _REFUSED or not _VALUE.fullmatch(value)
                    or guard._rm_target_bad(value, cwd)):
                return False
            bound[name] = value
    return deletes > 0 and used == set(bound)   # a stray binding (IFS, PATH, T=) can redirect the rm


def mcp_refused(data: dict) -> bool:
    """True for an agent's MCP call that no override for rule agent-no-mcp-tools lifts. A failed override read is no lift,
    as in guard_core.refuse. A lift is logged the way refuse() logs it, through guard_core.record."""
    if not data.get("agent_id"):
        return False
    try:
        import override
        lifted = override.take(data.get("session_id"), data.get("agent_id"), override.now(), MCP_RULE)
        if lifted in override.LIFTS:
            guard.set_log_session(data.get("session_id"))
            guard.record(data["tool_name"], lifted, MCP_RULE, data["tool_name"])
            return False
    except Exception:
        pass
    return True


def main() -> None:
    global guard
    try:
        data = json.load(sys.stdin)
        tool = data.get("tool_name")
        is_mcp = isinstance(tool, str) and tool.startswith("mcp__")
        try:
            import guard  # inside this try, so a broken guard module is no uncaught exit 1
            from guard_rule9 import AGENT_NO_MCP_REASON  # the one refusal text an agent's MCP call gets
        except Exception:
            # Refuse only an agent's MCP call, which cannot answer its own prompt; every other call keeps the normal prompt.
            if is_mcp and data.get("agent_id"):
                print(json.dumps(refuse_mcp(FALLBACK_MCP_REASON)))
            return
        if is_mcp:
            if mcp_refused(data):
                print(json.dumps(refuse_mcp(AGENT_NO_MCP_REASON)))
            return
        command, cwd = data["tool_input"]["command"], data["cwd"]
        if (data.get("permission_mode") == "bypassPermissions" and data.get("tool_name") == "Bash"
                and isinstance(command, str) and isinstance(cwd, str) and cwd
                and allowed(command, cwd)):
            print(json.dumps(ALLOW))
    except Exception:
        return


if __name__ == "__main__":
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    main()
