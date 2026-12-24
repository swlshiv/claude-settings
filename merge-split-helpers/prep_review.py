"""Write the whole diff of the last split as small files for a reviewer that only reads files.
usage: prep_review.py OUTDIR BASE"""
import ast
import difflib
import pathlib
import re
import subprocess
import sys

OUT, BASE = pathlib.Path(sys.argv[1]), sys.argv[2]
OUT.mkdir(parents=True, exist_ok=True)
MOVES = {"merge/merge.py": [("merge/merge_args.py", "_m"), ("merge/merge_confirm.py", "_m")],
         "merge/test_merge.py": [("merge/test_merge_review_rounds.py", "tm")]}


def git(*a):
    return subprocess.run(["git", *a], capture_output=True, text=True, check=True).stdout


def blocks(src):
    lines, out = src.split("\n"), {}
    for n in ast.parse(src).body:
        names = [n.name] if isinstance(n, (ast.ClassDef, ast.FunctionDef)) else \
            [t.id for t in n.targets if isinstance(t, ast.Name)] if isinstance(n, ast.Assign) else []
        first = min([n.lineno] + [d.lineno for d in getattr(n, "decorator_list", [])])
        for x in names:
            out[x] = lines[first - 1:n.end_lineno]
    return out


big = {p for old, news in MOVES.items() for p in [old, *(n for n, _ in news)]}
rest = [p for p in git("diff", "--name-only", f"{BASE}...HEAD").split() if p not in big]
(OUT / "1-other-files.diff").write_text(git("diff", f"{BASE}...HEAD", "--", *rest))
report, new_only = [], []
for old, news in MOVES.items():
    was, stay = blocks(git("show", f"{BASE}:{old}")), blocks(pathlib.Path(old).read_text())
    seen = set()
    for new, q in news:
        for name, body in blocks(pathlib.Path(new).read_text()).items():
            if name not in was:
                new_only.append(f"## {new}: {name} (not in main's {old})\n" + "\n".join(body))
                continue
            seen.add(name)
            plain = [re.sub(rf"(?<![\w.]){q}\.", "", s) for s in body]
            d = list(difflib.unified_diff(was[name], plain, "main", new, lineterm="", n=1))
            report.append(f"## {old} {name} -> {new}: " + ("same apart from the qualifier" if not d else "DIFFERS\n" + "\n".join(d)))
    gone = sorted(set(was) - set(stay) - seen)
    both = sorted(n for n in set(stay) & seen)
    changed = [n for n in was if n in stay and was[n] != stay[n] and n not in seen]
    report.append(f"## {old}: names of main that are in no file now: {gone}")
    report.append(f"## {old}: names defined both here and in a new file (a rebind is one line): " + str([(n, stay[n][:2]) for n in both]))
    for n in changed:
        report.append(f"## {old} {n} stays and changed:\n" + "\n".join(difflib.unified_diff(was[n], stay[n], "main", "head", lineterm="", n=1)))
(OUT / "2-moved-blocks.txt").write_text("\n".join(report) + "\n")
(OUT / "3-new-blocks.txt").write_text("\n\n".join(new_only) + "\n")
for old in MOVES:
    added = [s for s in git("diff", "-U0", f"{BASE}...HEAD", "--", old).split("\n") if s.startswith("+") or s.startswith("@@")]
    keep = [s for i, s in enumerate(added) if s.startswith("+") or (i + 1 < len(added) and added[i + 1].startswith("+"))]
    (OUT / f"4-added-lines-{pathlib.Path(old).name}.txt").write_text("\n".join(keep) + "\n")
for p in sorted(OUT.iterdir()):
    print(p.name, len(p.read_text().split("\n")), "lines")
print("DIFFERS:", sum("DIFFERS" in r for r in report), "same:", sum("same apart" in r for r in report))
