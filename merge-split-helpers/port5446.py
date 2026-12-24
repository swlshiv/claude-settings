"""Carry one branch's edits of moved blocks to the family files.
usage: port5446.py THEIRS   (run with the merge of THEIRS in progress, both conflicts unresolved)
Each moved block: base text and their text get the qualifiers the move gave (`tm.` or `_m.`), then a three-way merge runs with our file."""
import ast
import io
import os
import re
import subprocess
import sys
import tokenize

THEIRS = sys.argv[1]
OURS = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
BASE = subprocess.run(["git", "merge-base", OURS, THEIRS], capture_output=True, text=True, check=True).stdout.strip()


def show(rev, path):
    return subprocess.run(["git", "show", f"{rev}:{path}"], capture_output=True, text=True, check=True).stdout


def blocks(src):
    """name -> (first line, last line) of each top-level class, def and single-name assignment."""
    out = {}
    for n in ast.parse(src).body:
        names = [n.name] if isinstance(n, (ast.ClassDef, ast.FunctionDef)) else \
            [t.id for t in getattr(n, "targets", []) if isinstance(t, ast.Name)] if isinstance(n, ast.Assign) else []
        first = min([n.lineno] + [d.lineno for d in getattr(n, "decorator_list", [])])
        for x in names:
            out[x] = (first, n.end_lineno)
    return out


def qualify(text, names, prefix):
    """`text` with `prefix.` before each bare NAME of `names`: not after a dot, not a keyword argument's name."""
    toks = list(tokenize.generate_tokens(io.StringIO(text).readline))
    lines = text.split("\n")
    depth, marks = 0, []
    fstart = getattr(tokenize, "FSTRING_START", None)
    for i, t in enumerate(toks):
        if t.type == tokenize.OP and t.string in "([{":
            depth += 1
        elif t.type == tokenize.OP and t.string in ")]}":
            depth -= 1
        if t.type == tokenize.NAME and t.string in names:
            prev = next((p for p in reversed(toks[:i]) if p.type not in (tokenize.NL, tokenize.COMMENT)), None)
            nxt = toks[i + 1]
            if prev and prev.string in (".", "def", "class"):
                continue
            if depth and nxt.string == "=" and prev and prev.string in ("(", ","):
                continue
            marks.append(t.start)
    for r, c in sorted(marks, reverse=True):
        lines[r - 1] = lines[r - 1][:c] + prefix + "." + lines[r - 1][c:]
    return "\n".join(lines), fstart


def port(old, new, prefix):
    ours = open(new, encoding="utf-8").read()
    names = set(re.findall(r"(?<![\w.])%s\.([A-Za-z_]\w*)" % prefix, ours))
    if prefix == "_m":
        names |= set(os.environ.get("EXTRA", "").split())
    own = blocks(ours)
    src_b, src_t = show(BASE, old), show(THEIRS, old)
    bb, bt = blocks(src_b), blocks(src_t)
    base_out, their_out = ours.split("\n"), ours.split("\n")
    stats = []
    for name, (a, z) in sorted(own.items(), key=lambda kv: -kv[1][0]):
        if name not in bb:
            continue
        b = qualify("\n".join(src_b.split("\n")[bb[name][0] - 1:bb[name][1]]) + "\n", names, prefix)[0].rstrip("\n")
        if name in bt:
            t = qualify("\n".join(src_t.split("\n")[bt[name][0] - 1:bt[name][1]]) + "\n", names, prefix)[0].rstrip("\n")
        else:
            t = ""
        if b != t:
            stats.append((name, "deleted" if not t else "changed"))
        base_out[a - 1:z] = b.split("\n")
        their_out[a - 1:z] = t.split("\n") if t else []
    S = "/private/tmp/claude-501/s/940648382709/scratchpad/"
    open(S + "port.base", "w", encoding="utf-8").write("\n".join(base_out))
    open(S + "port.their", "w", encoding="utf-8").write("\n".join(their_out))
    r = subprocess.run(["git", "merge-file", "-p", new, S + "port.base", S + "port.their"], capture_output=True, text=True)
    print(new, "conflicts", r.returncode, "blocks", stats)
    open(new, "w", encoding="utf-8").write(r.stdout)


def drop_moved(path):
    """Remove each conflict block whose our side is empty."""
    L = open(path, encoding="utf-8").read().split("\n")
    out, i = [], 0
    while i < len(L):
        if L[i].startswith("<<<<<<< "):
            mid = next(j for j in range(i, len(L)) if L[j] == "=======")
            left = [n for n in blocks("\n".join(L[i + 1:mid])) if n in blocks(show(THEIRS, path))]
            assert not left and (mid == i + 1 or blocks("\n".join(L[i + 1:mid]))), (path, i + 1, "our side holds names that they keep", left)
            if mid > i + 1:
                print("their side deletes", sorted(blocks("\n".join(L[i + 1:mid]))))
            end = next(j for j in range(mid, len(L)) if L[j].startswith(">>>>>>> "))
            side = L[mid + 1:end]
            moved = {n for new in ("merge/merge_args.py", "merge/merge_confirm.py", "merge/test_merge_review_rounds.py") for n in blocks(show("HEAD", new))}
            for n, (x, y) in sorted(blocks("\n".join(side)).items(), key=lambda kv: kv[1]):
                if n not in moved:
                    print("their side adds", n)
                    out += side[x - 1:y] + [""]
            i = next(j for j in range(i, len(L)) if L[j].startswith(">>>>>>> ")) + 1
            continue
        out.append(L[i])
        i += 1
    open(path, "w", encoding="utf-8").write("\n".join(out))
    print("dropped the moved blocks of", path)


port("merge/merge.py", "merge/merge_args.py", "_m")
port("merge/merge.py", "merge/merge_confirm.py", "_m")
port("merge/test_merge.py", "merge/test_merge_review_rounds.py", "tm")
drop_moved("merge/merge.py")
drop_moved("merge/test_merge.py")
