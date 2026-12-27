# Mutant rows for the agent-mcp-kind rule (hooks/guard_agent_tools.py, decision agent-no-remote-tools): an agent's MCP
# call passes only as a read or a listed act, and the session's own call passes.
# Row shape: (label, old text, new text, target, required case name), read by hooks/mutate_shared.py folder_files.

ROWS = [
    ('agent-mcp-kind: the session\'s own call is judged too',
     '    if not call.payload.get("agent_id"):\n        return\n    tool = call.payload.get("tool_name") or ""',
     '    tool = call.payload.get("tool_name") or ""',
     'guard', "the session's own mcp__an-unlisted-server__delete_thing call is allowed"),
    ('agent-mcp-kind: the refusal is never printed',
     'reason = judgment(tool, call.payload.get("tool_input"))',
     'reason = ""',
     'guard', "an agent's mcp__an-unlisted-server__delete_thing call is refused"),
    ('agent-mcp-kind: a read verb with `and` or `or` after it counts as a read',
     ' and not re.search(AGENT_READ_COMPOUND, short)',
     '',
     'guard', "an agent's mcp__an-unlisted-server__read_and_archive call is refused"),
    ('agent-mcp-kind: a refused action of a listed tool passes',
     'if tool_input.get("action") in AGENT_REFUSED_ACTIONS.get(tool, ()):',
     'if False:',
     'guard', "control set_clipboard is refused"),
    ('agent-mcp-kind: a browser batch passes whatever its items name',
     'return all(not name or name in acts or _is_read(name) for name in names)',
     'return True',
     'guard', "browser_batch holding a file_upload is refused"),
    ('agent-mcp-kind: the session\'s call to a newly matched tool meets every rule',
     'if tool in AGENT_ONLY_MATCHED_TOOLS and not payload.get("agent_id"):',
     'if False:',
     'guard', "the session's mcp__ccd_session_mgmt__stop_session passes while its handoff is unread"),
    ('agent-mcp-kind: the session\'s terminal call meets the shell rules',
     'if tool in AGENT_ONLY_MATCHED_TOOLS and not payload.get("agent_id"):',
     'if tool in AGENT_ONLY_MATCHED_TOOLS and tool != TERMINAL_RUN_TOOL and not payload.get("agent_id"):',
     'guard', "the session's stash in a terminal is allowed"),
]
