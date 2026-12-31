#!/usr/bin/env python3
"""At a permission request, answers allow for a guarded delete of a safe, bound path (Bash, bypass mode), refuses an agent's MCP call, and in auto mode refuses every other prompt. Prints nothing otherwise.

Auto mode shows the owner no permission prompt (decision auto-mode-owner-acts, "No prompt in auto mode"): a request that no
rule below answers gets a deny with AUTO_NO_PROMPT_REASON. The tools of QUESTION_TOOLS are the exception, since they ask the
owner something on purpose. This step reads only the input, so it holds when guard.py will not import.

An MCP tool (`tool_name` starting `mcp__`) is judged first, before any read of the command. A call by an agent (a
non-empty `agent_id`) gets a deny decision with AGENT_NO_MCP_REASON, with no allow-list read: a prompt only appears when no allow
entry covers the call, and an agent cannot answer it (rule agent-no-mcp-tools, which this hook alone enforces; decision
agent-no-remote-tools). A main session's call, an empty `agent_id`, or a call that an active override for that rule
lifts is not answered here, so the normal prompt shows (in auto mode, the refusal).

Decision rm-on-a-variable-needs-a-guard (an rm on a variable needs a guard).
It answers allow only when all of these hold:
- `permission_mode` is "bypassPermissions";
- the command is only simple assignments and `rm` calls, with no pipe, and it binds no name
  that an rm target does not expand;
- each `rm` target is one `${NAME:?}` plus plain folder names;
- NAME is assigned once, before the rm, to a plain literal that guard.py's `_rm_target_bad`
  does not read as /, home, the cwd or a parent of either.
The shell reading (`split_segments`, `segment_tokens`) and the critical-path reading come from
guard.py. An error gives no answer from these rules and exit 0. Input that is no JSON object prints nothing in any mode.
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


AUTO_MODE = "auto"
# The tools whose prompt is the question itself: a refusal would take the owner's answer away.
QUESTION_TOOLS = frozenset({"AskUserQuestion", "EnterPlanMode", "ExitPlanMode"})
AUTO_NO_PROMPT_REASON = (
    "This call needs a permission prompt, and auto mode shows the owner none (decision auto-mode-owner-acts), so it is "
    "refused. Nothing ran. If the form of the call raised the prompt, redo the step in a form that needs none: leave out a "
    "write to a device file or through a symlink, run one plain command per call, and edit files inside the working folder. "
    "If the act itself needs the owner's yes, do not get it done another way: name it under Input Needed and go on with the "
    "rest.")


def refuse(message: str) -> dict:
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


def answer(data: dict):
    """The rule's own answer to this request, or None when no rule covers it."""
    global guard
    tool = data.get("tool_name")
    is_mcp = isinstance(tool, str) and tool.startswith("mcp__")
    try:
        import guard  # inside this try, so a broken guard module is no uncaught exit 1
        from guard_rule9 import AGENT_NO_MCP_REASON  # the one refusal text an agent's MCP call gets
    except Exception:
        # Refuse only an agent's MCP call, which cannot answer its own prompt; no other call is judged here.
        return refuse(FALLBACK_MCP_REASON) if is_mcp and data.get("agent_id") else None
    if is_mcp:
        if not mcp_refused(data):
            return None
        try:
            from guard_rule9 import record_mcp_refusal
            guard.set_log_session(data.get("session_id"))
            record_mcp_refusal(tool)
        except Exception:
            pass  # a log that cannot be written never turns a refusal into a prompt
        return refuse(AGENT_NO_MCP_REASON)
    if tool != "Bash" or data.get("permission_mode") != "bypassPermissions":   # bash-only: reads bash's rm
        return None
    command, cwd = data["tool_input"]["command"], data["cwd"]
    if isinstance(command, str) and isinstance(cwd, str) and cwd and allowed(command, cwd):
        return ALLOW
    return None


def main() -> None:
    try:
        data = json.load(sys.stdin)
        mode, tool = data.get("permission_mode"), data.get("tool_name")
    except Exception:
        return
    try:
        verdict = answer(data)
    except Exception:
        verdict = None
    if verdict is None and mode == AUTO_MODE and not (isinstance(tool, str) and tool in QUESTION_TOOLS):
        verdict = refuse(AUTO_NO_PROMPT_REASON)
    if verdict is not None:
        print(json.dumps(verdict))


if __name__ == "__main__":
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    main()
