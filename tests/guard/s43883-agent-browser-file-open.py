# section 43883
FAMILY = "agent-browser-file-open"
#
# Rule agent-browser-file-open. A call by an agent (a payload with a non-empty agent_id) that opens a file: URL through the
# desktop app's built-in browser is refused. The calls are mcp__Claude_Browser__navigate and mcp__Claude_Browser__preview_start,
# which take the URL in `url`, and mcp__Claude_Browser__browser_batch, whose items named navigate or preview_start are judged by
# their input `url`. The app asks the person before it opens some files, and that card has no timeout. No one watches an agent,
# so one such call stalled for 12 hours. The refusal names `shoot --file <path>`, the way to see a local HTML file (bin/shoot),
# and never names the forbidden target. The scheme is read case-insensitively, and leading spaces do not hide it.
# The same three names under mcp__remote-devices__ (a cloud session linked to the computer) are refused the same way.
# A batch item may name its tool by the bare name or by the full mcp__Claude_Browser__ name.
# An owner override lifts the refusal.
# The allows are as load-bearing as the refusals: a false alarm here stops an agent's check of a localhost page.
BROWSER_NAVIGATE = "mcp__Claude_Browser__navigate"
BROWSER_PREVIEW = "mcp__Claude_Browser__preview_start"
BROWSER_BATCH = "mcp__Claude_Browser__browser_batch"
REMOTE_NAVIGATE = "mcp__remote-devices__Claude_Browser__navigate"
REMOTE_PREVIEW = "mcp__remote-devices__Claude_Browser__preview_start"
REMOTE_BATCH = "mcp__remote-devices__Claude_Browser__browser_batch"
AGENT_BROWSER_RULE = "agent-browser-file-open"
# The remedy the refusal must carry: the local HTML file is shown by bin/shoot --file.
ABFO_REMEDY = ("shoot --file",)
# The refusal never names the forbidden target or the action it refused: a file: URL, or the tool it judged.
ABFO_NO_TARGET = ("file:", "navigate", "preview_start", "browser_batch")
# The incident's shape, with a placeholder for the owner's home folder: a file: URL inside an agent's .claude worktree.
FILE_URL = ("file:///Users/example/project/.claude/worktrees/agent-af44ec7ffb6db277d/docs/design/scene-state/"
            "scene-state-blind-1.html#c=house&s=sure")


def browser_payload(tool, tool_input, agent_id=AGENT_ID_VALUE):
    """The PreToolUse payload of one desktop-app browser call, as the hook receives it. An agent's payload carries agent_id
    beside tool_name and tool_input. The main session's payload carries none: pass agent_id=None to build that one."""
    body = {"tool_name": tool, "tool_input": tool_input, "cwd": NOGIT}
    if agent_id is not None:
        body["agent_id"] = agent_id
    return json.dumps(body)


def browser_refuse(name, tool, tool_input, agent_id=AGENT_ID_VALUE):
    """A browser call that the guard refuses under its rule. The reason carries the remedy and names no target."""
    add("agent-browser-file-open: " + name, "deny", rule=AGENT_BROWSER_RULE, tool=tool,
        raw=browser_payload(tool, tool_input, agent_id), carries=ABFO_REMEDY, lacks=ABFO_NO_TARGET)


def browser_allow(name, tool, tool_input, agent_id=AGENT_ID_VALUE):
    """A browser call the guard lets through silently. This rule refuses none of them."""
    add("agent-browser-file-open: " + name, "allow", tool=tool,
        raw=browser_payload(tool, tool_input, agent_id), silent=True)


# Refused: an agent's file: URL through each built-in tool, with the scheme read in any case and after leading spaces. The
# first is the incident's call.
browser_refuse("navigate to the file: URL of the incident is refused", BROWSER_NAVIGATE, {"url": FILE_URL})
browser_refuse("navigate to FILE:///tmp/x.html, an upper-case scheme, is refused", BROWSER_NAVIGATE,
               {"url": "FILE:///tmp/x.html"})
browser_refuse("navigate to file:/tmp/x.html, a single slash, is refused", BROWSER_NAVIGATE, {"url": "file:/tmp/x.html"})
browser_refuse("navigate to a file: URL after leading spaces is refused", BROWSER_NAVIGATE,
               {"url": "   file:///tmp/x.html"})
browser_refuse("preview_start of a file: URL is refused", BROWSER_PREVIEW, {"url": "file:///tmp/x.html"})
# Refused: a batch is judged item by item. A file: navigate in the second item refuses the whole call, and so does a
# preview_start item that names a file: URL, and an item named by the full tool name.
browser_refuse("browser_batch whose second item navigates to a file: URL is refused", BROWSER_BATCH, {"actions": [
    {"name": "navigate", "input": {"url": "http://localhost:4173/x.html"}},
    {"name": "navigate", "input": {"url": "file:///tmp/x.html"}}]})
browser_refuse("browser_batch whose item is a preview_start of a file: URL is refused", BROWSER_BATCH, {"actions": [
    {"name": "preview_start", "input": {"url": "file:///tmp/x.html"}}]})
browser_refuse("browser_batch whose item is the full name mcp__Claude_Browser__navigate with a file: URL is refused",
               BROWSER_BATCH, {"actions": [
                   {"name": "mcp__Claude_Browser__navigate", "input": {"url": "file:///tmp/x.html"}}]})
# Refused: the built-in browser's three names under mcp__remote-devices__, which a cloud session linked to the computer
# calls. Each is judged as its built-in name is.
browser_refuse("remote-devices navigate to a file: URL is refused", REMOTE_NAVIGATE, {"url": FILE_URL})
browser_refuse("remote-devices preview_start of a file: URL is refused", REMOTE_PREVIEW, {"url": "file:///tmp/x.html"})
browser_refuse("remote-devices browser_batch whose item navigates to a file: URL is refused", REMOTE_BATCH, {"actions": [
    {"name": "navigate", "input": {"url": "file:///tmp/x.html"}}]})

# Allowed: the main session carries no agent_id, so the same file: URL opens as before. An empty agent_id is no agent.
browser_allow("the same file: navigate with no agent_id is allowed (the main session)", BROWSER_NAVIGATE,
              {"url": FILE_URL}, agent_id=None)
browser_allow("the file: navigate with an empty agent_id is allowed", BROWSER_NAVIGATE, {"url": FILE_URL}, agent_id="")
browser_allow("the remote-devices file: navigate with no agent_id is allowed (the main session)", REMOTE_NAVIGATE,
              {"url": FILE_URL}, agent_id=None)
browser_allow("the remote-devices file: preview_start with no agent_id is allowed (the main session)", REMOTE_PREVIEW,
              {"url": "file:///tmp/x.html"}, agent_id=None)
browser_allow("the remote-devices file: browser_batch with no agent_id is allowed (the main session)", REMOTE_BATCH,
              {"actions": [{"name": "navigate", "input": {"url": "file:///tmp/x.html"}}]}, agent_id=None)
# Allowed: a localhost page, an https page and the back action. None of them is a file: URL.
browser_allow("an agent's navigate to http://localhost:4173/x.html is allowed", BROWSER_NAVIGATE,
              {"url": "http://localhost:4173/x.html"})
browser_allow("an agent's navigate to https://localhost:4173/x.html is allowed", BROWSER_NAVIGATE,
              {"url": "https://localhost:4173/x.html"})
browser_allow("an agent's navigate to https://example.com is allowed", BROWSER_NAVIGATE, {"url": "https://example.com"})
browser_allow("an agent's navigate to an https URL that carries file: in its query is allowed", BROWSER_NAVIGATE,
              {"url": "https://example.com/view?src=file:///tmp/x.html"})
browser_allow("an agent's navigate with url back is allowed", BROWSER_NAVIGATE, {"url": "back"})
browser_allow("an agent's preview_start with name and no url is allowed", BROWSER_PREVIEW, {"name": "web"})
# Allowed: a batch of https items, and an empty batch.
browser_allow("an agent's browser_batch of https items only is allowed", BROWSER_BATCH, {"actions": [
    {"name": "navigate", "input": {"url": "https://example.com"}},
    {"name": "navigate", "input": {"url": "https://example.org"}}]})
browser_allow("an agent's browser_batch with no actions is allowed", BROWSER_BATCH, {"actions": []})
# The remote-devices names are not in settings.json's allow list, so an agent's call to them is refused by agent-no-mcp-tools
# today. This rule passes an https page through, so that other rule keeps its verdict: the control names it, not this rule.
for _name, _tool, _input in (
        ("navigate", REMOTE_NAVIGATE, {"url": "https://example.com"}),
        ("preview_start", REMOTE_PREVIEW, {"url": "https://example.com"}),
        ("browser_batch", REMOTE_BATCH, {"actions": [{"name": "navigate", "input": {"url": "https://example.com"}}]})):
    add("agent-browser-file-open: an agent's remote-devices %s of https://example.com keeps today's verdict" % _name,
        "deny", rule="agent-no-mcp-tools", tool=_tool, raw=browser_payload(_tool, _input))
