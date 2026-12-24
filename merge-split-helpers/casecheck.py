"""casecheck.py BASE: compare each class with test methods in merge/test_*.py at BASE with HEAD: body text (tm./tl./m. qualifiers dropped), count, and duplicates."""
import ast, re, subprocess, sys, collections
g = lambda *a: subprocess.run(["git", *a], capture_output=True, text=True, check=True).stdout


def load(rev):
    out = collections.defaultdict(list)
    for p in g("ls-tree", "--name-only", rev, "merge/").split():
        if not re.match(r"merge/test_.*\.py$", p):
            continue
        tree = ast.parse(g("show", f"{rev}:{p}"))
        for c in tree.body:
            if isinstance(c, ast.ClassDef):
                for f in c.body:
                    if isinstance(f, (ast.FunctionDef, ast.Assign)):
                        n = f.name if isinstance(f, ast.FunctionDef) else ast.unparse(f.targets[0])
                        out[f"{c.name}.{n}"].append((p, re.sub(r"\b(tm|tl|merge|m)\.", "", ast.unparse(f))))
    return out


a, b = load(sys.argv[1]), load("HEAD")
ca = sum(len(v) for k, v in a.items() if ".test" in k); cb = sum(len(v) for k, v in b.items() if ".test" in k)
print("test methods", ca, "->", cb)
for k in sorted(set(a) | set(b)):
    x, y = sorted(t for _, t in a.get(k, [])), sorted(t for _, t in b.get(k, []))
    if len(x) != len(y):
        print("COUNT", k, [p for p, _ in a.get(k, [])], "->", [p for p, _ in b.get(k, [])])
    elif x != y:
        print("BODY", k, [p for p, _ in b[k]])
        for s, t in zip(x, y):
            if s != t:
                d = [(i, j) for i, j in zip(s.splitlines(), t.splitlines()) if i != j][:2]
                print("   ", str(d)[:400])
