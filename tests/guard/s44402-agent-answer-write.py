# section 44402
FAMILY = "agent-answer-write"
# Rule agent-answer-write (decision agent-no-remote-tools, "The opening change"; decision relayed-grant-read-from-page). A row
# of the page's `answers` collection reads as the owner's own answer, so a call with a non-empty agent_id that writes
# one (set, update, str_replace, delete) is refused, by ArtifactData or a claude-artifacts db tool, alone or in a batch. The
# session's own writes, an agent's reads of answers, its writes to another collection and its writes to another registered
# artifact pass. s43891 pins the session side and the agent's item write.
# Uses from earlier sections: NOGIT (00442); AGENT_ID_VALUE (29526); PQ_REPO, PQ_HOLDER, PQ_URL (25354); PW_OTHER, PW_SLUG (43891);
# OL_REG_REPO, DB_REG (28192); mcp_copy_guard (43811).
AW_RULE = "agent-answer-write"
AW_DB = "mcp__claude-artifacts__"
AW_SET = dict(op="set", path="answers/a-1", data={"choice": "a"})
AW_ITEM = dict(op="set", collection="meta", doc_id="note", data={"note": "x"})
AW_FILE = os.path.join(ROOT, "aw-answer.json")


def aw_case(name, expected, tool="ArtifactData", session=PQ_HOLDER, agent_id=AGENT_ID_VALUE, cwd=PQ_REPO, guard=None,
            **tool_input):
    """One page call. By default it comes from an agent of the page writer's session, so no page-writer rule answers it."""
    add("agent-answer-write: " + name, expected, AW_RULE if expected == "deny" else None, tool=tool, cwd=cwd,
        session=session, agent_id=agent_id, guard=guard, **tool_input)


def aw_data(name, expected, action, **kw):
    """One ArtifactData call on answers/a-1 of the page."""
    fields = {"set": {"data": {"choice": "a"}}, "update": {"data": {"choice": "a"}},
              "str_replace": {"field": "note", "old_str": "x", "new_str": "y"}, "get": {}, "delete": {}}[action]
    kw = dict(dict(url=PQ_URL, collection="answers", doc_id="a-1"), **dict(fields, **kw))
    aw_case(name, expected, action=action, **kw)


for _action in ("set", "update", "str_replace", "delete"):
    aw_data("an agent's ArtifactData %s of an answer is refused" % _action, "deny", _action)
aw_data("an agent of a session that does not hold lease/triage is refused its answer set", "deny", "set", session=PW_OTHER)
# Any non-empty agent_id counts, whatever its shape.
aw_data("an answer set from an agent_id that fails the AGENT_ID shape is refused", "deny", "set", agent_id="agent:1")
aw_case("an agent's ArtifactData batch that holds one answer write after another write is refused", "deny", action="batch",
        url=PQ_URL, writes=[AW_ITEM, dict(op="set", collection="answers", doc_id="a-1", data={"choice": "a"})])

aw_case("an agent's db_write set of an answer is refused", "deny", tool=AW_DB + "db_write", slug=PW_SLUG, ops=[AW_SET])
for _op in ("merge", "delete"):
    aw_case("an agent's db_write %s of an answer is refused" % _op, "deny", tool=AW_DB + "db_write", slug=PW_SLUG,
            ops=[dict(AW_SET, op=_op)])
aw_case("an agent's db_write that holds one answer op after another op is refused", "deny", tool=AW_DB + "db_write",
        slug=PW_SLUG, ops=[dict(op="set", path="meta/note", data={"note": "x"}), AW_SET])
aw_case("an agent's db_write_files of an answer is refused", "deny", tool=AW_DB + "db_write_files", slug=PW_SLUG,
        files=[dict(op="set", path="answers/a-1", file_path=AW_FILE)])
aw_case("an agent's db_str_replace of an answer is refused", "deny", tool=AW_DB + "db_str_replace", slug=PW_SLUG,
        path="answers/a-1", field="note", old_str="x", new_str="y")
# agent-mcp-kind refuses every db_delete of an agent first. The guard copy whose agent-mcp-kind refuses nothing shows that
# this rule refuses the answer delete by itself.
aw_case("with agent-mcp-kind off, an agent's db_delete of an answer is still refused", "deny", tool=AW_DB + "db_delete",
        slug=PW_SLUG, path="answers/a-1", guard=mcp_copy_guard("nokind"))

# The page named in a link shape that is not the claude.ai one, and an artifact the repo registers nowhere (it may be
# another repo's page).
aw_data("an agent's answer set on the page named by an http link is refused", "deny", "set",
        url=PQ_URL.replace("https:", "http:"))
aw_data("an agent's answer set on an artifact the repo does not register is refused", "deny", "set",
        url="https://claude.ai/artifact/elsewhere")
# A write that names the collection in its path alone.
aw_data("an agent's answer set that names the collection in its doc_id alone is refused", "deny", "set",
        collection=None, doc_id="answers/a-1")

# What stays allowed. A cwd in no checkout identifies no page. The session's own writes (s43891 pins its ArtifactData set
# without the lease).
aw_data("an agent's answer set from a folder in no checkout is allowed", "allow", "set", cwd=NOGIT)
aw_data("the page writer's own delete of an answer is allowed", "allow", "delete", agent_id=None)
aw_case("the page writer's own db_write of an answer is allowed", "allow", tool=AW_DB + "db_write", slug=PW_SLUG,
        ops=[AW_SET], agent_id=None)
# An agent's reads of answers.
aw_data("an agent's ArtifactData get of an answer is allowed", "allow", "get")
aw_case("an agent's db_get of an answer is allowed", "allow", tool=AW_DB + "db_get", slug=PW_SLUG, path="answers/a-1")
for _verb in ("db_list", "db_query"):
    aw_case("an agent's %s of answers is allowed" % _verb, "allow", tool=AW_DB + _verb, slug=PW_SLUG, collection="answers")
# An agent's write to another collection, and to an `answers` collection of an artifact that is not the page.
aw_case("an agent's db_write to another collection of the page is allowed", "allow", tool=AW_DB + "db_write",
        slug=PW_SLUG, ops=[dict(op="set", path="meta/note", data={"note": "answers/a-1"})])
aw_data("an agent's ArtifactData set of answers on another registered artifact is allowed", "allow", "set",
        cwd=OL_REG_REPO, url="https://claude.ai/artifact/" + DB_REG)
aw_case("an agent's db_write of answers on another registered artifact is allowed", "allow", tool=AW_DB + "db_write",
        cwd=OL_REG_REPO, slug=DB_REG, ops=[AW_SET])
