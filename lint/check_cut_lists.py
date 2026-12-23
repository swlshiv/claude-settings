#!/usr/bin/env python3
"""Fails when Python code cuts a list by hand for a reader. Stdlib only.

    python3 lint/check_cut_lists.py [PATH ...]
        # a PATH is a .py file or a folder walked for .py files and extensionless python scripts; with none, the repo this file sits in

A tool that prints part of a list hides the rest, and a reader takes the part for the whole. A list cut for print
goes through hooks/cut_list.py, whose last line is the list's total. This check flags, with `path:line: cause`:
- a slice with an upper bound (rows[:20], rows[:LIMIT], rows[:args.limit], rows[:n + 1]) whose result reaches the text a
  reader sees: an argument of print(), of a join by a text separator (", ", "; ", "\\n": a literal with a space or a
  newline, or ""), or of map(), list(), sorted() and the like on the way there; the iterable of a for whose body prints an
  item of the loop; a comprehension in such an argument; a branch of a conditional or a sum with a list of constants
  (`rows[:5] + ["..."]`) on the way; or a name that keeps the slice (`n = cut`, `n += cut`, `n.extend(cut)`,
  `a, b = cut, rest`), used in one of those places on a later line and up to a plain assignment that every path passes
  and whose value does not read the name;
- a string literal, not a docstring, that holds a hand-written "and N more", "... N more" or "+N more" (N a number or a placeholder).
  Prose of that shape ("needs +1 more reviewer") is flagged too and takes the marker.
A name is followed inside one function (or the module) only: a nested function or lambda is another scope.
A slice that feeds logic, or cuts one string inside an f-string or a `%` format, is not flagged. Nor is a join that
builds a path, an argv, a slug or a key (os.path.join, shlex.join, "-".join, ",".join): its separator is no text separator.
Nor is `"".join(<piece> for x in cut)` when the piece holds no string literal: it fuses a piece of each item (initials, kept characters, a helper's text).
A line with a real comment `# cut-ok: <reason>` is not flagged: the reason says why the reader is not misled. A marker
with no reason is flagged. Comments come from the tokenizer, so a `#` inside a string is no marker.

Exit codes: 0 no flag, 1 a flag, 2 a file that cannot be read.
"""
import ast
import io
import os
import re
import sys
import tokenize

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "hooks"))
sys.path.insert(0, HERE)
import cut_list  # noqa: E402  the one home of a cut list's total line (hooks/cut_list.py)
import find_copies  # noqa: E402  the one home of the folders a tree walk skips (lint/find_copies.py, SKIP_DIRS)

MARKER = re.compile(r"#\s*cut-ok:(.*)$")
# "and 5 more", "and %d more", "and {n} more", "and {len(x) - 5} more" (an f-string's placeholder is read as `{}`).
AND_MORE = re.compile(r"(?:\band\s+|\.\.\.\s*|\+\s*)(?:\d+|%[ds]|\{[^}]*\})\s+more\b")
ROOT = os.path.dirname(HERE)
# A folder walk skips these files and says so. Each holds cut lists that move to cut_list.render in a later change;
# take its entry out then (the debt `cut-lists-lack-totals` closes). A file named on the command line is always read.
EXEMPT = {"merge/merge.py": "its hand-cut lists are a debt (cut-lists-lack-totals) and move to cut_list.render in a change to that file"}
# .claude holds other sessions' worktrees, never repository content.
SKIP_FOLDERS = find_copies.SKIP_DIRS | {".claude"}
TEST_FOLDERS = {"tests"}
# A join by one of these builds a command line, not a list for a reader.
PHRASE_SEPARATORS = {" ", " && "}
# Nodes a cut slice may pass through on its way into a join() or print() argument.
PASSES = (ast.Starred, ast.comprehension, ast.ListComp, ast.GeneratorExp, ast.SetComp)
COMPS = (ast.ListComp, ast.GeneratorExp, ast.SetComp)
# A call to one of these hands its list argument on, so the cut still reaches the join or print around it.
PASS_CALLS = {"map", "filter", "list", "tuple", "set", "sorted", "reversed", "enumerate", "zip", "iter", "str", "repr"}
SCOPES = (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)


def plain_bound(node):
    """True for the upper bound of a cut: a count, a name, an attribute (args.limit) or a sum of those (n + 1)."""
    if isinstance(node, (ast.Name, ast.Attribute)):
        return True
    if isinstance(node, ast.Constant):
        return isinstance(node.value, int) and not isinstance(node.value, bool)
    return isinstance(node, ast.BinOp) and plain_bound(node.left) and plain_bound(node.right)


def is_cut(node):
    """True for the first N of a list: a slice with a plain upper bound and no lower bound or step.
    A window (parts[1:3], tokens[i:i + 4]), an end trim (ids[:-1]) and a bound that is a call (items[:max(0, n)],
    text[:m.start()]) show part of a structure or cut one string, not the first of many."""
    if not (isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Slice)):
        return False
    cut = node.slice
    return cut.lower is None and cut.step is None and cut.upper is not None and plain_bound(cut.upper)


def prints(call):
    """True when the call is print(...) or a join by a text separator: the places a cut list becomes text a reader sees."""
    func = call.func
    if isinstance(func, ast.Name):
        return func.id == "print"
    # A join by a str literal with a space or a newline (", ", "; ", "\\n"), or by "" (lines that end in newlines), is a
    # list of items for a reader. The receiver of os.path.join and shlex.join is no literal, and "-", "," and "/" hold no
    # space: a path, an argv, a slug, a key.
    if not (isinstance(func, ast.Attribute) and func.attr == "join" and len(call.args) == 1 and not call.keywords):
        return False
    sep = func.value
    if not (isinstance(sep, ast.Constant) and isinstance(sep.value, str)):
        return False
    return sep.value not in PHRASE_SEPARATORS and (sep.value == "" or any(c.isspace() for c in sep.value))


def hands_on(child, parent):
    """True when PARENT passes the list CHILD on to what holds it: a call to map(), list(), sorted() and the like, a
    branch of a conditional (`rows[:5] if n else rows`), or a sum with a list of constants (`rows[:5] + ["..."]`)."""
    if isinstance(parent, ast.Call):
        return isinstance(parent.func, ast.Name) and parent.func.id in PASS_CALLS and child in parent.args
    if isinstance(parent, ast.IfExp):
        return child is not parent.test
    if isinstance(parent, ast.BinOp) and isinstance(parent.op, ast.Add):
        other = parent.right if child is parent.left else parent.left
        return isinstance(other, ast.List) and bool(other.elts) and all(isinstance(e, ast.Constant) for e in other.elts)
    return False


def climb(node, parents):
    """(child, parent): the node after it has gone up through every parent that hands it on (see hands_on)."""
    child, parent = node, parents.get(id(node))
    while parent is not None and hands_on(child, parent):
        child, parent = parent, parents.get(id(parent))
    return child, parent


def fuses(call, arg):
    """True for `"".join(<piece> for x in cut)` where the piece holds no string literal (`w[0]`, `ch`, `fmt(r)`): the
    join fuses what each item gives (initials, kept characters, a helper's text) into one run. A piece that adds
    literal text of its own (`f"{r}, "`, `r + "|"`, `f"- {r}\\n"`) builds a line or a delimited item by hand."""
    if not (isinstance(call.func.value, ast.Constant) and call.func.value.value == "" and isinstance(arg, COMPS)):
        return False
    return not any(isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value for n in ast.walk(arg.elt))


def feeds_text(node, parents):
    """True when the cut slice reaches a join() or print() argument, passing only through PASSES and what hands_on passes."""
    child, parent = node, parents.get(id(node))
    while parent is not None:
        if isinstance(parent, ast.comprehension) and parent.iter is not child:
            return False  # a condition of the loop: logic
        if isinstance(parent, COMPS) and parent.elt is child:
            return False  # a slice of each element cuts one string, not the list
        if isinstance(parent, ast.Call) and prints(parent):
            return child in parent.args and not (isinstance(parent.func, ast.Attribute) and fuses(parent, child))
        if not (isinstance(parent, PASSES) or hands_on(child, parent)):
            return False
        child, parent = parent, parents.get(id(parent))
    return False


def loop_prints(loop):
    """True when a print in the loop body shows an item of the loop: its arguments name the loop's target, or a name
    assigned from it in the body (`line = fmt(row)`, then `print(line)`)."""
    names = {n.id for n in ast.walk(loop.target) if isinstance(n, ast.Name)}
    assigns = [n for stmt in loop.body for n in ast.walk(stmt) if isinstance(n, (ast.Assign, ast.AnnAssign, ast.AugAssign))
               and n.value is not None]
    grew = True
    while grew:
        grew = False
        for assign in assigns:
            if any(isinstance(m, ast.Name) and m.id in names for m in ast.walk(assign.value)):
                for target in (assign.targets if isinstance(assign, ast.Assign) else [assign.target]):
                    for m in ast.walk(target):
                        if isinstance(m, ast.Name) and m.id not in names:
                            names.add(m.id)
                            grew = True
    return any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "print"
               and any(isinstance(m, ast.Name) and m.id in names for arg in n.args for m in ast.walk(arg))
               for stmt in loop.body for n in ast.walk(stmt))


def feeds_printing_loop(node, parents):
    """True when the node is the iterable of a for whose body prints an item of the loop, directly or through what
    hands_on passes (`for i, r in enumerate(rows[:5])`, `for r in sorted(shown)`)."""
    child, parent = climb(node, parents)
    return isinstance(parent, ast.For) and parent.iter is child and loop_prints(parent)


def scope_of(node, parents):
    """The function (or module) a node sits in."""
    parent = parents.get(id(node))
    while parent is not None and not isinstance(parent, SCOPES):
        parent = parents.get(id(parent))
    return parent


def scope_nodes(scope):
    """Each node of one scope: the walk stops at a nested function or lambda, whose names are its own."""
    stack = list(ast.iter_child_nodes(scope))
    while stack:
        node = stack.pop()
        yield node
        if not isinstance(node, SCOPES):
            stack.extend(ast.iter_child_nodes(node))


def kept_in(cut, parents):
    """(statement, names): the statement that keeps the cut slice, and the names it keeps it under, or None. It reads
    `n = cut`, `n: T = cut`, `n += cut`, `n.extend(cut)` and `a, b = cut, rest`, through what hands_on passes."""
    child, parent = climb(cut, parents)
    if isinstance(parent, (ast.Assign, ast.AnnAssign)) and parent.value is child:
        targets = parent.targets if isinstance(parent, ast.Assign) else [parent.target]
        return parent, {t.id for t in targets if isinstance(t, ast.Name)}
    if isinstance(parent, ast.AugAssign) and parent.value is child and isinstance(parent.op, ast.Add) \
            and isinstance(parent.target, ast.Name):
        return parent, {parent.target.id}
    if isinstance(parent, ast.Call) and isinstance(parent.func, ast.Attribute) and parent.func.attr == "extend" \
            and isinstance(parent.func.value, ast.Name) and child in parent.args:
        statement = parents.get(id(parent))
        if isinstance(statement, ast.Expr):
            return statement, {parent.func.value.id}
    if isinstance(parent, ast.Tuple):
        statement = parents.get(id(parent))
        if isinstance(statement, ast.Assign) and statement.value is parent:
            names = {t.elts[parent.elts.index(child)].id for t in statement.targets
                     if isinstance(t, (ast.Tuple, ast.List)) and len(t.elts) == len(parent.elts)
                     and isinstance(t.elts[parent.elts.index(child)], ast.Name)}
            return statement, names
    return None, set()


def rebinds(statement, name, parents):
    """The end position (line, column) of the first statement after STATEMENT that gives NAME a new value on every path from it, or None. It
    is a plain assignment that sits after STATEMENT, or after a statement that holds it, in one block of the same scope,
    and whose value does not read NAME: a value that reads the name (`shown = [fmt(r) for r in shown]`) still carries
    the cut. A rebinding in a branch the keep is not in does not count: another path reaches the use with the cut."""
    node = statement
    while node is not None:
        parent = parents.get(id(node))
        if parent is None:
            return None
        for field in ("body", "orelse", "finalbody"):
            block = getattr(parent, field, None)
            if not (isinstance(block, list) and node in block):
                continue
            for later in block[block.index(node) + 1:]:
                if isinstance(later, (ast.Assign, ast.AnnAssign)) and later.value is not None \
                        and not any(isinstance(n, ast.Name) and n.id == name for n in ast.walk(later.value)):
                    targets = later.targets if isinstance(later, ast.Assign) else [later.target]
                    if any(isinstance(n, ast.Name) and n.id == name and isinstance(n.ctx, ast.Store)
                           for t in targets for n in ast.walk(t)):
                        return later.end_lineno, later.end_col_offset
        if isinstance(parent, SCOPES):
            return None
        node = parent
    return None


def kept_cuts(tree, parents):
    """{id of a cut slice: the cut} for each cut that a name keeps and that name later feeds text or a printing loop in its
    scope, after the cut (by position, so on its own line too) and up to a rebinding that ends the follow (see rebinds)."""
    kept = {}
    for cut in ast.walk(tree):
        statement, names = kept_in(cut, parents) if is_cut(cut) else (None, set())
        if not names:
            continue
        scope = scope_of(statement, parents)
        for name in names:
            end = rebinds(statement, name, parents) or (float("inf"), 0)
            for use in scope_nodes(scope):
                if isinstance(use, ast.Name) and use.id == name and isinstance(use.ctx, ast.Load) \
                        and (statement.end_lineno, statement.end_col_offset) < (use.lineno, use.col_offset) <= end:
                    if feeds_text(use, parents) or feeds_printing_loop(use, parents):
                        kept[id(cut)] = cut
    return kept


def docstring_ids(tree):
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            first = node.body[0] if node.body else None
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                found.add(id(first.value))
    return found


def literal_text(node):
    """The text of a str literal or an f-string (each placeholder read as `{}`), else None."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(part.value if isinstance(part, ast.Constant) else "{}" for part in node.values)
    return None


def comments(source):
    """{line: comment text} of each real comment, from the tokenizer, so a `#` inside a string counts for nothing."""
    found = {}
    for token in tokenize.generate_tokens(io.StringIO(source).readline):
        if token.type == tokenize.COMMENT:
            found[token.start[0]] = token.string
    return found


def flags_in(source):
    """[(line, cause)] for one file's source. A SyntaxError or tokenize error is the caller's to catch."""
    tree = ast.parse(source)
    notes = comments(source)
    parents = {id(child): node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}
    docs = docstring_ids(tree)
    found = []
    kept = kept_cuts(tree, parents)
    for node in ast.walk(tree):
        cause = None
        if is_cut(node) and (feeds_text(node, parents) or id(node) in kept):
            cause = "a list cut by hand for print or join; use cut_list.render, whose last line is the total"
        elif is_cut(node) and feeds_printing_loop(node, parents):
            cause = "a for over a list cut by hand prints it; use cut_list.render, whose last line is the total"
        elif id(node) not in docs and not isinstance(parents.get(id(node)), ast.JoinedStr):
            text = literal_text(node)
            if text is not None and AND_MORE.search(text):
                cause = 'a hand-written "and N more"; use cut_list.render, whose last line is the total'
        if cause:
            found.append((node, cause))
    out = []
    for node, cause in found:
        span = range(node.lineno, getattr(node, "end_lineno", node.lineno) + 1)
        marked = [notes[n] for n in span if n in notes and MARKER.search(notes[n])]
        if marked and all(MARKER.search(m).group(1).strip() for m in marked):
            continue
        out.append((node.lineno, cause))
    for line, text in notes.items():
        found_marker = MARKER.search(text)
        if found_marker and not found_marker.group(1).strip():
            out.append((line, "a cut-ok marker with no reason"))
    return sorted(set(out))


def is_python(path, name):
    """True for a .py file, or a file with no extension whose first line is a python shebang (the scripts in bin/).
    A file with no extension that cannot be opened counts: main then reports "cannot read", as for a .py file."""
    if name.endswith(".py"):
        return True
    if "." in name:
        return False
    try:
        with open(path, "rb") as handle:
            first = handle.readline(200)
    except OSError:
        return True
    return first.startswith(b"#!") and b"python" in first


def python_files(paths):
    """Each Python file under the paths, read from the disk (an untracked file counts). A folder walk skips a test
    file and the tests/ folder (their text is a fixture, not output a reader sees); a file named on the command line
    is always read."""
    for path in paths:
        if os.path.isdir(path):
            for folder, names, files in os.walk(path):
                names[:] = sorted(n for n in names if n not in SKIP_FOLDERS and n not in TEST_FOLDERS)
                for name in sorted(files):
                    try:
                        rel = os.path.relpath(os.path.join(folder, name), ROOT).replace(os.sep, "/")
                    except ValueError:  # a path on another Windows drive than ROOT: not in EXEMPT
                        rel = ""
                    if rel in EXEMPT:
                        print("exempt: %s (%s)" % (rel, EXEMPT[rel]))
                        continue
                    full = os.path.join(folder, name)
                    if not name.startswith("test_") and is_python(full, name):
                        yield full
        else:
            yield path


def main(argv):
    paths = argv or [os.path.join(HERE, "..")]
    flags, unread = [], 0
    for path in python_files(paths):
        shown = os.path.normpath(path)
        try:
            with open(path, encoding="utf-8") as handle:
                source = handle.read()
            flags += ["%s:%d: %s" % (shown, line, cause) for line, cause in flags_in(source)]
        except (OSError, UnicodeDecodeError, SyntaxError, ValueError, tokenize.TokenError) as error:
            unread += 1
            print("%s: cannot read (%s)" % (shown, type(error).__name__))
    lines = cut_list.render(flags, len(flags))
    if unread:  # the total counts the files read: "none" would read as a clean tree
        lines[-1] += " in the files read; %d could not be read" % unread
    for line in lines:
        print(line)
    return 2 if unread else (1 if flags else 0)


if __name__ == "__main__":
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main(sys.argv[1:]))
