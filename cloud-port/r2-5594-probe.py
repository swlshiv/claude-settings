import sys, os, json, types
sys.path.insert(0, os.getcwd() + "/hooks")
import guard_merge as g
D = os.path.dirname(os.path.abspath(__file__))
T = "session_01TARGET"
def mk(pulls, compare):
    class H:
        def __init__(s, repo): s.repo = repo
        def api(s, rel):
            if rel == "": return 0, json.dumps({"default_branch": "main"})
            if rel.startswith("compare/"):
                st = compare.get((s.repo, rel.split("...")[1]))
                return (0, json.dumps({"status": st})) if st else (1, "gh: Not Found (HTTP 404)")
            return 1, "gh: Not Found (HTTP 404)"
        def pages(s, rel, fields=None):
            if rel != "pulls": return []
            rows = list(pulls.get(s.repo, []))
            if fields.get("head"): rows = [r for r in rows if fields["head"] == r["owner"] + ":" + r["head"]["ref"]]
            if fields.get("state") == "open": rows = [r for r in rows if r["state"] == "open"]
            return rows
    return types.SimpleNamespace(Host=H, is_net=lambda c, o: False)
def pr(ref, state="open", owner="o"):
    return {"owner": owner, "number": 7, "state": state, "draft": False, "head": {"ref": ref, "sha": "a"*40},
            "base": {"ref": "main", "repo": {"default_branch": "main"}}}
n = [0]
def use(name, inp, out):
    n[0] += 1; i = "u%d" % n[0]
    return [("assistant", {"type": "tool_use", "id": i, "name": name, "input": inp}),
            ("user", {"type": "tool_result", "tool_use_id": i, "content": out})]
def rec(branches, sources=("o/r",), tags=None):
    ccr = {"id": T}
    if tags is not None: ccr["tags"] = tags
    ccr["external_metadata"] = {"current_branches": branches}
    ccr["session_context"] = {"sources": [{"git_repository": {"url": "https://github.com/" + s}} for s in sources]}
    return use("mcp__claude-code-remote__get_session", {}, json.dumps({"ccr": ccr}))
start = use("mcp__claude-code-remote__create_session", {"prompt": "Lane brief: s. Topic: t.", "source_url": "https://github.com/o/r"}, json.dumps({"id": T}))
def run(label, blocks, pulls=None, compare=None, lease=None, tool="mcp__claude-code-remote__archive_session"):
    n[0] += 1
    path = os.path.join(D, "t%d.jsonl" % n[0])
    with open(path, "w") as h:
        for role, b in blocks: h.write(json.dumps({"message": {"role": role, "content": [b]}}) + "\n")
    g.merge_module = lambda: mk(pulls or {}, compare or {})
    g._lease_work = lambda target, cwd: (lease or [], False)
    hit = g.archive_hit(tool, {"session_id": T}, path, None, "")
    print(label, "->", hit[0] if hit else "ALLOW")
P = {"o/r": [pr("claude/foo")]}
S = {("o/r", "claude/foo"): "ahead"}
run("1 start call, record main, open PR claude/foo", start + rec({"": "main"}), P, S)
run("2 lease held, record main, open PR claude/foo", rec({"": "main"}), P, S, lease=[("s", "o/r", "")])
run("3 lease held, record names merged branch, claude/foo stranded", rec({"": "lane/m"}), None, {("o/r","claude/foo"): "ahead", ("o/r","lane/m"): "behind"}, lease=[("s","o/r","")])
run("4 same name two repos, unpushed in o/r, contained in o/q", rec({"o/r": "claude/x", "o/q": "claude/x"}, ("o/r","o/q")), None, {("o/q","claude/x"): "identical"})
desk = use("mcp__ccd_session_mgmt__get_session", {}, json.dumps({"sessionId": T, "parentSessionId": "local_x", "prState": "OPEN", "prNumber": 3, "branch": "lane/q"}))
run("5 desktop record OPEN PR lane, cloud archive tool", desk)
run("5b same, desktop tool", desk, tool="mcp__ccd_session_mgmt__archive_session")
run("6 start call, record main, fork PR whose head ref is main", start + rec({"": "main"}), {"o/r": [pr("main", owner="forker")]})
run("7 branch gone, only archive/ copy", rec({"": "lane/q"}), None, {("o/r","archive/lane/q"): "behind"})
run("8 closed unmerged PR, branch holds later commits", rec({"": "lane/q"}), {"o/r":[pr("lane/q","closed")]}, {("o/r","lane/q"): "ahead"})
