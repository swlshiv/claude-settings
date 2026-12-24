"""Move top-level names between merge tool files, by scope. Run from the root of the target worktree.

  mover.py code  SRC DST HANDLE AFTER_NAME DOC_FILE COMMENT names,.. [--via a,b]
  mover.py tests SRC DST ALIAS HEAD_FILE names,..
  mover.py methods SRC DST ALIAS CLASS NEWCLASS BASE PREFIX DOC
"""
import ast, builtins, glob, re, sys

BUILTIN = set(dir(builtins)) | {"__file__", "__name__", "__doc__"}


def read(p):
    return open(p, encoding="utf-8").read()


def write(p, s):
    open(p, "w", encoding="utf-8").write(s)


def names_bound(node):
    """Names that a function, lambda, class or comprehension scope binds, nested scopes left out."""
    out, glob_ = set(), set()
    if isinstance(node, (ast.FunctionDef, ast.Lambda)):
        a = node.args
        out |= {x.arg for x in a.posonlyargs + a.args + a.kwonlyargs + [y for y in (a.vararg, a.kwarg) if y]}
    body = node.body if isinstance(node, (ast.FunctionDef, ast.ClassDef)) else [node.body] if isinstance(node, ast.Lambda) else list(node.generators)

    def walk(n, comp):
        if isinstance(n, (ast.FunctionDef, ast.ClassDef)):
            out.add(n.name)
            for d in n.decorator_list:
                walk(d, comp)
            return
        if isinstance(n, ast.Lambda):
            return
        if isinstance(n, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            for c in ast.walk(n):
                if isinstance(c, ast.NamedExpr):
                    out.add(c.target.id)
            return
        if isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)):
            out.add(n.id)
        elif isinstance(n, ast.ExceptHandler) and n.name:
            out.add(n.name)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            out.update((x.asname or x.name).split(".")[0] for x in n.names)
        elif isinstance(n, (ast.Global, ast.Nonlocal)):
            glob_.update(n.names)
        elif isinstance(n, (ast.MatchAs, ast.MatchStar)) and n.name:
            out.add(n.name)
        for c in ast.iter_child_nodes(n):
            walk(c, comp)
    if isinstance(node, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
        for g in node.generators:
            for c in ast.walk(g.target):
                if isinstance(c, ast.Name):
                    out.add(c.id)
        return out
    for b in body:
        walk(b, False)
    if glob_:
        pass
    return out - glob_


SCOPES = (ast.FunctionDef, ast.Lambda, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)


def free_names(tree):
    """[(Name node, inside a def body)] for each load of a module-level name."""
    out = []

    def go(n, stack, cls, deep):
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load):
            if not any(n.id in s for s in stack) and n.id not in cls:
                out.append((n, deep))
            return
        if isinstance(n, ast.FunctionDef):
            for d in n.decorator_list + n.args.defaults + [x for x in n.args.kw_defaults if x] + ([n.returns] if n.returns else []):
                go(d, stack, cls, deep)
            s = stack + [names_bound(n)]
            for b in n.body:
                go(b, s, set(), True)
            return
        if isinstance(n, ast.Lambda):
            for d in n.args.defaults + [x for x in n.args.kw_defaults if x]:
                go(d, stack, cls, deep)
            go(n.body, stack + [names_bound(n)], set(), True)
            return
        if isinstance(n, ast.ClassDef):
            for d in n.decorator_list + n.bases + [k.value for k in n.keywords]:
                go(d, stack, cls, deep)
            c = names_bound(n)
            for b in n.body:
                go(b, stack, c, deep)
            return
        if isinstance(n, SCOPES[2:]):
            go(n.generators[0].iter, stack, cls, deep)
            s = stack + [names_bound(n)]
            for i, g in enumerate(n.generators):
                if i:
                    go(g.iter, s, set(), deep)
                for f in g.ifs:
                    go(f, s, set(), deep)
            for part in ([n.key, n.value] if isinstance(n, ast.DictComp) else [n.elt]):
                go(part, s, set(), deep)
            return
        for c in ast.iter_child_nodes(n):
            go(c, stack, cls, deep)
    top = tree.body if isinstance(tree, ast.Module) else [tree]
    for b in top:
        go(b, [], set(), False)
    return out


def targets(node):
    if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
        return [node.name]
    if isinstance(node, ast.Assign):
        return [x.id for t in node.targets for x in (t.elts if isinstance(t, ast.Tuple) else [t]) if isinstance(x, ast.Name)]
    if isinstance(node, (ast.Import, ast.ImportFrom)):
        return [(x.asname or x.name).split(".")[0] for x in node.names]
    return []


def span(node, lines):
    """1-based (start, end) with decorators and the comment lines directly above."""
    a = min([node.lineno] + [d.lineno for d in getattr(node, "decorator_list", [])])
    while a > 1 and lines[a - 2].lstrip().startswith("#") and not lines[a - 2].lstrip().startswith("# ----"):
        a -= 1
    return a, node.end_lineno


def prefix(text, rename):
    """`text` with each free Name in `rename` ({name: prefix}) written with its prefix."""
    edits = [(n.lineno, n.col_offset, rename[n.id]) for n, _ in free_names(ast.parse(text)) if n.id in rename]
    rows = [x.encode() for x in text.split("\n")]
    for line, col, pre in sorted(set(edits), reverse=True):
        rows[line - 1] = rows[line - 1][:col] + pre.encode() + rows[line - 1][col:]
    return "\n".join(x.decode() for x in rows)


def cut(src, picked):
    """(moved chunks in order [(gap before, text)], the rest) for the spans in `picked`."""
    lines = src.split("\n")
    chunks, prev = [], None
    for a, b in sorted(picked):
        chunks.append((a - prev - 1 if prev else 0, "\n".join(lines[a - 1:b])))
        prev = b
    drop = {i for a, b in picked for i in range(a, b + 1)}
    out = []
    for i, line in enumerate(lines, 1):
        if i in drop:
            continue
        if not line.strip() and (i - 1 in drop) and out and not out[-1].strip():
            continue  # one side's blank lines go with the cut
        out.append(line)
    return chunks, "\n".join(out)


def check(path):
    tree = ast.parse(read(path))
    have = {t for n in ast.walk(tree) if isinstance(n, ast.stmt) for t in (targets(n) if n in tree.body else [])}
    for n in tree.body:
        for c in ast.walk(n):
            if isinstance(c, (ast.Import, ast.ImportFrom, ast.Assign, ast.FunctionDef)) and n is not c and isinstance(n, (ast.If, ast.For, ast.Try, ast.With)):
                have.update(targets(c))
            if isinstance(c, ast.Name) and isinstance(c.ctx, ast.Store) and isinstance(n, (ast.For, ast.With, ast.If, ast.Try, ast.Assign, ast.AugAssign, ast.AnnAssign)):
                have.add(c.id)
    miss = sorted({n.id for n, _ in free_names(tree)} - have - BUILTIN)
    print("UNBOUND" if miss else "bound ok", path, miss or "")


def code(src_p, dst_p, handle, after, doc_p, comment, names, via):
    src = read(src_p)
    lines, tree = src.split("\n"), ast.parse(src)
    fam = set(names)
    nodes = [n for n in tree.body if set(targets(n)) & fam]
    assert {t for n in nodes for t in targets(n)} == fam, fam ^ {t for n in nodes for t in targets(n)}
    chunks, rest = cut(src, [span(n, lines) for n in nodes])
    top = {t for n in tree.body for t in targets(n)} | {"_m"}
    body = ""
    for gap, text in chunks:
        free = {n.id for n, _ in free_names(ast.parse(text))} - BUILTIN - (fam - set(via))
        lost = free - top
        if lost:
            print("LOOK not a top-level name of the source:", sorted(lost))
        body += "\n" * (1 + min(gap, 1)) + prefix(text, {x: "_m." for x in free}) if body else prefix(text, {x: "_m." for x in free})
    write(dst_p, read(doc_p).rstrip("\n") + '\n_m = globals()["_m"]  # set by merge.py\'s load_family before this file runs; read as a global so that a static check sees it bound\n\n' + body.rstrip("\n") + "\n")
    order = [t for n in nodes for t in targets(n)]
    row = [i for i, l in enumerate(rest.split("\n")) if re.match(re.escape(after) + r" = _\w+\." + re.escape(after) + r"\b", l)]
    assert len(row) == 1, (after, row)
    out = rest.split("\n")
    out[row[0] + 1:row[0] + 1] = ['%s = load_family("%s")  # %s' % (handle, dst_p.split("/")[-1], comment)] + ["%s = %s.%s" % (n, handle, n) for n in order]
    write(src_p, "\n".join(out))
    new = ast.parse("\n".join(out))
    block = row[0] + 2
    early = sorted({(n.id, n.lineno) for n, deep in free_names(new) if not deep and n.id in fam and n.lineno < block})
    print("EARLY load-time reads above the block:", early or "none")
    check(dst_p)
    check(src_p)


def readers(name, skip):
    word = re.compile(r"\b%s\b" % re.escape(name))
    return [p for p in glob.glob("merge/*.py") + glob.glob("lint/*.py") + glob.glob("hooks/*.py") + glob.glob("actions/*/*.py") + glob.glob("testing/*.py")
            if p not in skip and word.search(read(p))]


def tests(src_p, dst_p, alias, head_p, names):
    src = read(src_p)
    lines, tree = src.split("\n"), ast.parse(src)
    fam = set(names)
    owner = {t: n for n in tree.body for t in targets(n)}
    assert fam <= set(owner), fam - set(owner)
    while True:  # a helper or constant that only moved code reads moves too
        stay = {n.id for t in tree.body if not set(targets(t)) & fam for n, _ in free_names(t)}
        used = {n.id for t in tree.body if set(targets(t)) & fam for n, _ in free_names(t)}
        more = {x for x in used - stay - fam if x in owner and not isinstance(owner[x], (ast.Import, ast.ImportFrom, ast.ClassDef))
                and not (set(targets(owner[x])) - used) and not readers(x, {src_p, dst_p})}
        if not more:
            break
        print("moves too:", sorted(more))
        fam |= more
    nodes = [n for n in tree.body if set(targets(n)) & fam]
    chunks, rest = cut(src, [span(n, lines) for n in nodes])
    finish(src_p, dst_p, alias, head_p, fam, chunks, rest, owner)


def finish(src_p, dst_p, alias, head_p, fam, chunks, rest, owner):
    head = read(head_p) if head_p != "-" else read(dst_p).rsplit('\n\nif __name__ == "__main__":', 1)[0].rstrip("\n") + "\n"
    had = {t for n in ast.parse(head).body for t in targets(n)}
    imports, body = {"import os", "import sys"}, ""
    for gap, text in chunks:
        free = {n.id for n, _ in free_names(ast.parse(text))} - BUILTIN - fam
        ren = {}
        for x in free:
            node = owner.get(x)
            if node is None:
                print("LOOK free name with no top-level home:", x)
            elif x in had:
                pass
            elif isinstance(node, ast.Import) and node.col_offset == 0 and x in sys.stdlib_module_names:
                imports.add(ast.unparse(ast.Import([a for a in node.names if (a.asname or a.name).split(".")[0] == x])))
            else:
                ren[x] = alias + "."
        body += "\n" * (1 + min(gap, 2) if body else 0) + prefix(text, ren)
    std = "\n".join(sorted(imports))
    head = head.replace("# @@IMPORTS@@", std)
    write(dst_p, head.rstrip("\n") + "\n\n\n" + body.strip("\n") + '\n\n\nif __name__ == "__main__":\n    unittest.main()\n')
    write(src_p, rest)
    left = ast.parse(rest)
    loads = {n.id for n, _ in free_names(left)}
    for n in left.body:
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            gone = [t for t in targets(n) if t not in loads and not readers(t, {src_p}) and "F401" not in rest.split("\n")[n.lineno - 1]]
            if gone:
                print("UNUSED import now in", src_p, gone, "line", n.lineno)
            idle = [t for t in targets(n) if t not in loads and t in {x.id for c in chunks for x, _ in free_names(ast.parse(c[1]))}]
            if idle:
                print("idle in source, was read by the moved code:", idle, "line", n.lineno)
    for w in ("__file__", "__name__", "getsource", "globals()"):
        if w in body:
            print("LOOK", w, body.count(w), "times in the moved text")
    check(dst_p)
    check(src_p)


def methods(src_p, dst_p, alias, cls, new, base, pre, doc):
    src = read(src_p)
    lines, tree = src.split("\n"), ast.parse(src)
    owner = {t: n for n in tree.body for t in targets(n)}
    c = owner[cls]
    fam = {m.name for m in c.body if isinstance(m, ast.FunctionDef) and m.name.startswith(pre)}
    own = {t: m for m in c.body for t in targets(m)}
    uses = {t: {a.attr for a in ast.walk(m) if isinstance(a, ast.Attribute) and isinstance(a.value, ast.Name) and a.value.id in ("self", "cls", cls)} | {n.id for n, _ in free_names(m)} for t, m in own.items()}
    others = {a.attr for n in tree.body if n is not c for a in ast.walk(n) if isinstance(a, ast.Attribute)}
    while True:
        want = {x for t in fam for x in uses[t] if x in own} - fam
        free = {x for x in want if not any(x in uses[t] for t in own if t not in fam) and x not in others and not readers(x, {src_p})}
        if not free:
            break
        print("helper methods that move too:", sorted(free))
        fam |= free
    print("BOTH read (stay in %s, the new class lacks them):" % cls, sorted(want))
    nodes = [own[t] for t in fam]
    chunks, rest = cut(src, [span(n, lines) for n in nodes])
    text = "class %s(%s):\n    \"\"\"%s\"\"\"\n\n" % (new, base, doc) + "\n\n".join(t for _, t in chunks)
    finish(src_p, dst_p, alias, "-", {new}, [(2, text)], rest, owner)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "code":
        via = a[9].split(",") if len(a) > 9 else []
        code(a[1], a[2], a[3], a[4], a[5], a[6], a[7].split(","), via if via else (a[8].split(",") if len(a) > 8 else []))
    elif a[0] == "tests":
        tests(a[1], a[2], a[3], a[4], a[5].split(","))
    else:
        methods(*a[1:])
