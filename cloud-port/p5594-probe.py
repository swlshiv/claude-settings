import sys, os, json, re, contextlib, types, tempfile
W = os.getcwd()
sys.path.insert(0, W + "/hooks")
import guard_merge as g
D = os.path.dirname(os.path.abspath(__file__))
T = "session_01TARGET"
class Stop(Exception): pass
class Net(Stop): pass
def mk(pulls, compare):
    log = []
    class H:
        def __init__(s, repo): s.repo = repo
        def api(s, rel):
            log.append((s.repo, rel))
            if rel == "": return 0, json.dumps({"default_branch": "main"})
            if rel.startswith("compare/"):
                head = rel.split("...")[1]
                st = compare.get((s.repo, head))
                if st is None: return 1, "gh: Not Found (HTTP 404)"
                return 0, json.dumps({"status": st})
            return 1, "gh: Not Found (HTTP 404)"
        def pages(s, rel, fields=None):
            log.append((s.repo, rel, fields))
            if rel == "pulls":
                rows = [r for r in pulls.get(s.repo, [])]
                if fields.get("head"): rows = [r for r in rows if fields["head"].split(":",1)[1] == r["head"]["ref"]]
                return rows
            return []
    m = types.SimpleNamespace(Host=H, Stop=Stop, NetStop=Net, is_net=lambda c, o: False,
                              shared_deadline=lambda t: contextlib.nullcontext())
    return m, log
def pr(ref, n=7): return {"number": n, "state": "open", "draft": False, "head": {"ref": ref, "sha": "a"*40}, "base": {"ref": "main", "repo": {"default_branch": "main"}}}
n = [0]
def rec(tags, branches, sources=("o/r",)):
    ccr = {"id": T}
    if tags is not None: ccr["tags"] = tags
    if branches is not None: ccr["external_metadata"] = {"current_branches": branches}
    if sources: ccr["session_context"] = {"sources": [{"git_repository": {"url": "https://github.com/" + s}} for s in sources]}
    n[0] += 1; i = "g%d" % n[0]
    return [("assistant", {"type": "tool_use", "id": i, "name": "mcp__claude-code-remote__get_session", "input": {}}),
            ("user", {"type": "tool_result", "tool_use_id": i, "content": json.dumps({"ccr": ccr})})]
def run(label, blocks, pulls=None, compare=None, cwd=""):
    path = os.path.join(D, "t%d.jsonl" % n[0])
    with open(path, "w") as h:
        for role, b in blocks: h.write(json.dumps({"message": {"role": role, "content": [b]}}) + "\n")
    m, log = mk(pulls or {}, compare or {})
    g.merge_module = lambda: m
    hit = g.archive_hit("mcp__claude-code-remote__archive_session", {"session_id": T}, path, None, cwd)
    print(label, "->", hit[0] if hit else "ALLOW", "| gh calls:", len(log))
OPEN = {"o/r": [pr("lane/s")]}
run("B untagged, record on main, open PR lane/s, no lease/start", rec(None, {"": "main"}), OPEN)
run("B2 untagged, record on unpushed claude/x (404), open PR lane/s", rec(None, {"": "claude/x"}), OPEN)
run("B3 untagged, only branch 404 everywhere (unpushed work)", rec(None, {"": "claude/x"}))
run("C older tagged lane record, newer untagged on main, open PR lane/s",
    rec(["cs-build:lane", "cs-step:s", "cs-repo:o/r"], {"": "main"}) + rec(None, {"": "main"}), OPEN)
run("C-control older tagged lane record only", rec(["cs-build:lane", "cs-step:s", "cs-repo:o/r"], {"": "main"}), OPEN)
run("D named branch, no repo known", rec(None, {"": "claude/x"}, sources=()))
run("E empty map with repo source", rec(None, {}))
run("F string current_branches", rec(None, "lane/s"))
run("G null values", rec(None, {"": None}))
run("H two records same transcript, newer drops stranded branch",
    rec(None, {"": "lane/q"}) + rec(None, {"": "main"}), None, {("o/r","lane/q"): "ahead"})

run("I desktop-free cwd none; lease n/a; start call absent; named merged branch", rec(None, {"": "lane/q"}), None, {("o/r","lane/q"): "behind"})
run("J named = default main only, records PR open on lane/s", rec(None, {"o/r": "main"}), OPEN)
run("K branch 404 in the one known repo (other repo not in record)", rec(None, {"": "lane/s"}))
