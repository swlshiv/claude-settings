# section 44200
FAMILY = "page-call-unread"
#
# Rule page-call-unread (ruling own-tool-name-translator): a page database call whose method or input shape the checks
# cannot read is refused, and every other page rule reads the call of any server. Reads and unrelated tools are never
# refused. settings.json lists exact tool names, so no live hook reaches the renamed-server, plugin-server, UUID-server,
# mcp__ArtifactData and made-up-method calls below: each is fed to the guard directly. Items, slug and holder are s25354's.

PC_KNOWN = "mcp__claude-artifacts__"
PC_PLUGIN = "mcp__plugin_x_claude-artifacts__"
PC_UUID = "mcp__0f3a9c1e-5b7d-4e2a-9c11-7a2d4f6b8e90__"
PC_SLUG = PQ_URL.rsplit("/", 1)[1]


def pc(name, expected, tool, rule="page-call-unread", **tool_input):
    add("page call: " + name, expected, rule if expected == "deny" else None, tool=tool, cwd=PQ_REPO, session=PQ_HOLDER,
        **tool_input)


def pc_op(path="answers/a-1", op="set", data=None, **extra):
    return dict(op=op, path=path, data={"note": "x"} if data is None else data, **extra)


def pc_write(name, expected, ops, server=PC_KNOWN, **extra):
    pc(name, expected, server + "db_write", slug=PC_SLUG, ops=ops, **extra)


# 1. A made-up method.
pc("a made-up db_upsert on claude-artifacts is refused", "deny", PC_KNOWN + "db_upsert", slug=PC_SLUG, ops=[pc_op()])
pc("a made-up db_upsert on a UUID server with a slug is refused", "deny", PC_UUID + "db_upsert", slug=PC_SLUG,
   ops=[pc_op()])
for pc_action in ("upsert", None):
    pc_kw = {} if pc_action is None else {"action": pc_action}
    pc("an ArtifactData call with action %s is refused" % pc_action, "deny", "ArtifactData", url=PQ_URL,
       collection="answers", doc_id="a-1", data={"note": "x"}, **pc_kw)

# 2. A bad waiting item is refused by its own rule under any server name. The known server's row is the control.
for pc_label, pc_server in (("claude-artifacts", PC_KNOWN), ("a plugin-scoped server", PC_PLUGIN), ("a UUID server", PC_UUID)):
    pc("a bad item sent by db_write through %s is refused by port-question" % pc_label, "deny", pc_server + "db_write",
       rule="port-question", slug=PC_SLUG, ops=[pc_op("items/suspense-cards", data=pq_item())])
pc("a bad item sent by mcp__ArtifactData is refused by port-question", "deny", "mcp__ArtifactData", rule="port-question",
   action="set", url=PQ_URL, collection="items", doc_id="suspense-cards", data=pq_item())

# 3. A shape the checks cannot read.
pc_write("ops as a JSON string is refused", "deny", json.dumps([pc_op()]))
pc_write("an op entry that is a string is refused", "deny", [json.dumps(pc_op())])
pc_write("data as a JSON string is refused on a set", "deny", [pc_op(data=json.dumps({"note": "x"}))])
pc_write("data that is a list is refused on a merge", "deny", [pc_op(op="merge", data=["x"])])
pc_write("data that is a string is refused on an update", "deny", [pc_op(op="update", data="x")])
pc_write("the op upsert is refused", "deny", [pc_op(op="upsert")])
pc_write("a path that is a number is refused", "deny", [pc_op(path=5)])
# The empty string: iterating it finds no bad entry, so only the list check refuses it.
pc("files as a string is refused", "deny", PC_KNOWN + "db_write_files", slug=PC_SLUG, files="")
pc("a db_str_replace whose field is a number is refused", "deny", PC_KNOWN + "db_str_replace", slug=PC_SLUG,
   path="answers/a-1", field=5, old_str="a", new_str="b")
pc("a db_str_replace with a list as new_str is refused", "deny", PC_KNOWN + "db_str_replace", slug=PC_SLUG,
   path="answers/a-1", field="note", old_str="a", new_str=["b"])
pc("an ArtifactData batch whose writes is a string is refused", "deny", "ArtifactData", action="batch", url=PQ_URL,
   writes="[]")
pc("an ArtifactData batch with a string as a write is refused", "deny", "ArtifactData", action="batch", url=PQ_URL,
   writes=["answers/a-1"])

# 4. A path that names no collection and document.
for pc_path in ("/items/x", "items//x", "items/", "items"):
    pc_write("the path %s is refused" % pc_path, "deny", [pc_op(pc_path, data=PQ_GOOD)])
pc("a db_delete of the path items is refused", "deny", PC_KNOWN + "db_delete", slug=PC_SLUG, path="items")

# 5. A missing slug, and a key that belongs to the other call family.
pc("a db_write with no slug on claude-artifacts is refused", "deny", PC_KNOWN + "db_write", ops=[pc_op()])
pc("a db_write with an empty slug on a UUID server is refused", "deny", PC_UUID + "db_write", slug="", ops=[pc_op()])
pc_write("a db_write with a stray action get is refused", "deny", [pc_op()], action="get")
pc_write("a db_write with a stray url is refused", "deny", [pc_op()], url=PQ_URL)

# Controls: a read, whatever its input, on a known and a renamed server.
# copy-of: hooks/shared_names.py: a pin, so a read that leaves PAGE_DB_READS turns its case red
for pc_read in ("get", "list", "query", "profiles", "rules_get", "usage", "whoami"):
    for pc_label, pc_server in (("claude-artifacts", PC_KNOWN), ("a UUID server", PC_UUID)):
        pc("db_%s with odd input on %s is allowed" % (pc_read, pc_label), "allow", pc_server + "db_" + pc_read,
           slug=PC_SLUG, path="//", ops="x", action="upsert", url=5)
# Controls: a tool that is no page database call.
pc("a postgres db_write with sql and no slug is allowed", "allow", "mcp__postgres__db_write", sql="delete from t")
pc("a postgres db_upsert with no slug is allowed", "allow", "mcp__postgres__db_upsert", sql="x")
pc("publish_files is allowed", "allow", PC_KNOWN + "publish_files", slug=PC_SLUG, files="x")
pc("an ArtifactComments list is allowed", "allow", "ArtifactComments", action="list", url=PQ_URL)
# Controls: the desktop actions in good form.


def pc_desktop(action, **fields):
    pc("the ArtifactData %s in good form is allowed" % action, "allow", "ArtifactData", action=action, url=PQ_URL,
       collection="answers", **fields)


pc_desktop("get", doc_id="a-1")
pc_desktop("list")
pc_desktop("query")
pc_desktop("profiles")
# The desktop tool shares one read list with the db_ methods, so a read known there is never refused here.
for pc_read in ("rules_get", "usage", "whoami"):
    pc_desktop(pc_read)
pc_desktop("set", doc_id="a-1", data={"note": "x"})
pc_desktop("update", doc_id="a-1", data={"note": "x"})
pc_desktop("str_replace", doc_id="a-1", field="note", old_str="x", new_str="y")
pc_desktop("delete", doc_id="a-1")
pc("the ArtifactData batch in good form is allowed", "allow", "ArtifactData", action="batch", url=PQ_URL,
   writes=[dict(op="set", collection="answers", doc_id="a-1", data={"note": "x"})])
# Controls: each write method in good form, and the shapes the rule never refuses.
pc_write("a good db_write with an unknown extra top-level key is allowed", "allow", [pc_op()], note="x")
pc_write("a good db_write on a UUID server is allowed", "allow", [pc_op()], server=PC_UUID)
pc_write("an empty ops list is allowed", "allow", [])
pc_write("a delete op with no data is allowed", "allow", [dict(op="delete", path="answers/a-1")])
pc_write("a path with three segments is allowed", "allow", [pc_op("answers/a/b")])
pc("a good db_write_files is allowed", "allow", PC_KNOWN + "db_write_files", slug=PC_SLUG,
   files=[dict(op="set", path="answers/a-1", file_path=os.path.join(ROOT, "pc-doc.json"))])
pc("a good db_str_replace is allowed", "allow", PC_KNOWN + "db_str_replace", slug=PC_SLUG, path="answers/a-1",
   field="note", old_str="x", new_str="y")
pc("a good db_delete is allowed", "allow", PC_KNOWN + "db_delete", slug=PC_SLUG, path="answers/a-1")
