# section 43931
FAMILY = "agent-handoff-brief"
# An agent writes its parent session's handoff only when its brief names that handoff file. The agent shares the
# parent's session_id, so the payload carries the parent's session and its own agent_id. Its brief is the Agent spawn's
# prompt in the parent's transcript, tied to the agent by the launch result's agentId, and the first user record of the
# agent's own transcript under <parent>/subagents/. Each fixture writes both places, so the guard reads either. The handoff
# text is hs_text() under the installed prompt HS_CFG (section 38287): every handoff rule passes it, so a refusal in this
# family is this rule's alone. The main-session row shows the same write allowed.
AB_RULE = "agent-handoff-brief"                 # the rule id the deny rows name. RULE_FAILS needs one on every deny row, so this
                                                # is a named choice: the builder's refusal prints this id, or this one constant changes
AB_AGENT = "e91c4a7d2b5f0836"                   # the agent's id on its payload and in its launch result
AB_DIR = os.path.join(ROOT, "ab-brief")         # the parent transcripts and the agent files beside them
AB_NAMED_T = os.path.join(AB_DIR, "named", "session.jsonl")   # the parent transcript whose spawn names the handoff
AB_PLAIN_T = os.path.join(AB_DIR, "plain", "session.jsonl")   # the parent transcript whose spawn names no handoff
AB_SPAWN_T = os.path.join(AB_DIR, "spawn-only", "session.jsonl")  # its agent has no transcript of its own: the spawn's prompt is the brief
AB_OTHER = os.path.join(ROOT, "ab-notes.md")    # another file, not a session handoff
AB_HANDOFF = hs_handoff(HS_CFG)                 # the parent session's handoff under the installed prompt
AB_BRIEF_NAMED = "Prior work: none. Rewrite the session handoff at %s whole, keeping every section." % AB_HANDOFF
AB_BRIEF_PLAIN = "Prior work: none. Read the repo and list its tests."
# A workflow agent's own transcript sits in a run folder under the parent's agent transcript folder, not beside it. Its parent
# transcript has no spawn for it, so the brief must come from that folder or the guard reads no brief and allows.
AB_WF_T = os.path.join(AB_DIR, "wf", "session.jsonl")          # the parent transcript of the two workflow agents
AB_WF_AGENT = "5b1e0d3c9a7f2b64"                                # a workflow agent whose brief names no handoff
AB_WF_OK_AGENT = "9c4f2a8e1d6b3075"                             # a workflow agent whose brief names the handoff


def ab_brief_transcript(path, brief, own=True):
    """The parent transcript: the Agent spawn with `brief` as its prompt, then its launch result naming AB_AGENT. The
    agent's own transcript holds the same brief as its first user record, unless `own` is False and it has none."""
    spawn = {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "t1", "name": "Agent",
                                                            "input": {"description": "brief", "prompt": brief}}]}}
    launch = {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "t1",
                                                        "content": "Async agent launched. agentId: " + AB_AGENT}]},
              "toolUseResult": {"isAsync": True, "agentId": AB_AGENT}}
    write(path, json.dumps(spawn) + "\n" + json.dumps(launch) + "\n")
    if not own:
        return
    agent_file = os.path.join(os.path.dirname(path), "session", "subagents", "agent-%s.jsonl" % AB_AGENT)
    write(agent_file, json.dumps({"type": "user", "message": {"content": [{"type": "text", "text": brief}]}}) + "\n")


def _build_ab():
    ab_brief_transcript(AB_NAMED_T, AB_BRIEF_NAMED)
    ab_brief_transcript(AB_PLAIN_T, AB_BRIEF_PLAIN)
    ab_brief_transcript(AB_SPAWN_T, AB_BRIEF_PLAIN, own=False)
    ab_brief_transcript(AB_SID_T, AB_BRIEF_SID)
    write(AB_HANDOFF, hs_text())                # on disk, so an Edit of it is an edit of the handoff
    for agent, brief in ((AB_WF_AGENT, AB_BRIEF_PLAIN), (AB_WF_OK_AGENT, AB_BRIEF_NAMED)):
        run = os.path.join(AB_DIR, "wf", "session", "subagents", "workflows", "run1", "agent-%s.jsonl" % agent)
        write(run, json.dumps({"type": "user", "message": {"content": [{"type": "text", "text": brief}]}}) + "\n")


lazy_fixture([AB_DIR], _build_ab)

add("agent-handoff-brief: an agent's Write to its parent's handoff, whose brief names no handoff, is refused, naming the handoff",
    "deny", AB_RULE, tool="Write", cwd=NOGIT, session=HS_SID, config=HS_CFG, agent_id=AB_AGENT,
    transcript=AB_PLAIN_T, carries=(AB_HANDOFF,), file_path=AB_HANDOFF, content=hs_text())
add("agent-handoff-brief: an agent with no transcript of its own, whose parent's spawn names no handoff, is refused on its Edit, naming the handoff",
    "deny", AB_RULE, tool="Edit", cwd=NOGIT, session=HS_SID, config=HS_CFG, agent_id=AB_AGENT,
    transcript=AB_SPAWN_T, carries=(AB_HANDOFF,), file_path=AB_HANDOFF,
    old_string="# Handoff", new_string="# Handoff (edited by the agent)")
add("agent-handoff-brief: the main session's Write to its handoff passes, silently",
    "allow", tool="Write", cwd=NOGIT, session=HS_SID, config=HS_CFG, silent=True,
    transcript=AB_PLAIN_T, file_path=AB_HANDOFF, content=hs_text())
add("agent-handoff-brief: an agent whose brief names the handoff writes it and passes, silently",
    "allow", tool="Write", cwd=NOGIT, session=HS_SID, config=HS_CFG, agent_id=AB_AGENT, silent=True,
    transcript=AB_NAMED_T, file_path=AB_HANDOFF, content=hs_text())
add("agent-handoff-brief: an agent's Write to another file passes, silently",
    "allow", tool="Write", cwd=NOGIT, session=HS_SID, config=HS_CFG, agent_id=AB_AGENT, silent=True,
    transcript=AB_PLAIN_T, file_path=AB_OTHER, content="notes\n")

# The shell judge passes the payload on, so an agent's Bash write of its parent's handoff meets the same brief rule as its
# Write. The text is a whole handoff (HBW_PY writes it with python3 -c), so no section rule is what refuses it.
add("agent-handoff-brief: an agent's Bash write of its parent's handoff, whose brief names no handoff, is refused, naming the handoff",
    "deny", AB_RULE, tool="Bash", cwd=NOGIT, session=HS_SID, config=HS_CFG, agent_id=AB_AGENT,
    transcript=AB_PLAIN_T, carries=(AB_HANDOFF,), command=HBW_PY % (AB_HANDOFF, hs_text()))
add("agent-handoff-brief: an agent's Bash write of its parent's handoff, whose brief names it, passes, silently",
    "allow", tool="Bash", cwd=NOGIT, session=HS_SID, config=HS_CFG, agent_id=AB_AGENT, silent=True,
    transcript=AB_NAMED_T, command=HBW_PY % (AB_HANDOFF, hs_text()))

# A workflow agent's brief comes from its run folder: the parent has no spawn for it, so with that folder unread the guard
# reads no brief and allows. The refused row therefore fails if the folder is not read; the control names the handoff.
add("agent-handoff-brief: a workflow agent whose run-folder brief names no handoff is refused, naming the handoff",
    "deny", AB_RULE, tool="Write", cwd=NOGIT, session=HS_SID, config=HS_CFG, agent_id=AB_WF_AGENT,
    transcript=AB_WF_T, carries=(AB_HANDOFF,), file_path=AB_HANDOFF, content=hs_text())
add("agent-handoff-brief: a workflow agent whose run-folder brief names the handoff writes it and passes, silently",
    "allow", tool="Write", cwd=NOGIT, session=HS_SID, config=HS_CFG, agent_id=AB_WF_OK_AGENT, silent=True,
    transcript=AB_WF_T, file_path=AB_HANDOFF, content=hs_text())

# An agent whose brief cannot be read has no brief that names the handoff, so the rule allows its write and logs one noted
# row. The row carries AB_UNREAD_AGENT as its agent id, so the check counts its own rows in the guard.log that HS_CFG shares.
AB_UNREAD_NAME = "agent-handoff-brief: an agent whose brief cannot be read writes its parent handoff, and is allowed"
AB_NOTED_LABEL = "agent-handoff-brief: an agent whose brief cannot be read logs one noted row for the rule"
AB_UNREAD_AGENT = "3f8b6d2a0c9e5147"                           # the unread-brief agent's id: field seven of its log rows
AB_UNREAD_T = os.path.join(AB_DIR, "none", "session.jsonl")     # no such file: no own transcript and no spawn, so no brief
add(AB_UNREAD_NAME,
    "allow", tool="Write", cwd=NOGIT, session=HS_SID, config=HS_CFG, agent_id=AB_UNREAD_AGENT, silent=True,
    transcript=AB_UNREAD_T, file_path=AB_HANDOFF, content=hs_text())


def _ab_unread_rows():
    """This rule's noted rows that the unread-brief agent wrote to the guard.log of the handoff config."""
    path = os.path.join(HS_CFG, "guard.log")
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as handle:
        rows = [line.split("\t") for line in handle.read().splitlines() if line.strip()]
    return [row for row in rows if len(row) == 7 and row[2] == "noted" and row[3] == AB_RULE and row[6] == AB_UNREAD_AGENT]


def ab_case_noted_row_for_unread_brief():
    """The unread-brief case is allowed with no reason, and its run adds exactly one noted row for the rule."""
    case = next(c for c in CASES if c["name"] == AB_UNREAD_NAME)
    before = len(_ab_unread_rows())
    got, reason = decide(case)
    if got != "allow" or reason:
        return False, "scope: want an allow with no reason, got %s %s" % (got, reason[:110])
    added = len(_ab_unread_rows()) - before
    if added != 1:
        return False, "want one noted %s row from the unread brief, got %d" % (AB_RULE, added)
    return True, "allowed with no reason, and one noted %s row" % AB_RULE


LOG_FAMILY[AB_NOTED_LABEL] = FAMILY
LOG_CHECKS = LOG_CHECKS + ((AB_NOTED_LABEL, ab_case_noted_row_for_unread_brief),)

# An agent whose brief names no handoff may write another session's handoff: this rule keys on the file's own session id,
# so the write is not its to refuse. The handoff is whole, so the section rule passes it as well.
AB_OTHER_HANDOFF = hs_handoff(HS_CFG, HS_OTHER)                 # another session's handoff, in the same config folder
add("agent-handoff-brief: an agent writes another session handoff, and this rule does not refuse it",
    "allow", tool="Write", cwd=NOGIT, session=HS_SID, config=HS_CFG, agent_id=AB_AGENT, silent=True,
    transcript=AB_PLAIN_T, file_path=AB_OTHER_HANDOFF, content=hs_text())

# A brief that names the session id but not its `<id>.md` file does not name this session's handoff, so the judge refuses
# the agent's write. The row is the one the regex's `\.md` decides: dropping it allows the write.
AB_SID_T = os.path.join(AB_DIR, "sid-only", "session.jsonl")   # the parent transcript whose spawn names the session id, not its .md file
AB_BRIEF_SID = "Prior work: none. Rewrite the handoff of session %s whole, keeping every section." % HS_SID
add("agent-handoff-brief: an agent whose brief names its session id without the .md file is refused, naming the handoff",
    "deny", AB_RULE, tool="Write", cwd=NOGIT, session=HS_SID, config=HS_CFG, agent_id=AB_AGENT,
    transcript=AB_SID_T, carries=(AB_HANDOFF,), file_path=AB_HANDOFF, content=hs_text())
