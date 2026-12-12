#!/usr/bin/env python3
"""Fails when Python code cuts a list by hand for a reader. Stdlib only.

    python3 lint/check_cut_lists.py [PATH ...]
        # a PATH is a .py file or a folder walked for .py files and extensionless python scripts; with none, the repo this file sits in

A tool that prints part of a list hides the rest, and a reader takes the part for the whole. A list cut for print
goes through hooks/cut_list.py, whose last line is the list's total. This check flags, with `path:line: cause`:
- a slice with an upper bound (rows[:20], rows[:LIMIT], rows[:args.limit], rows[:n + 1]) whose result reaches the text a
  reader sees: an argument of print(), of a join by a text separator (", ", "; ", "\\n": a literal with a space or a
  newline, or ""), or of map(), list(), sorted() and the like on the way there; the iterable of a for whose body prints; a
  comprehension in such an argument; or a name the slice was assigned to, used in one of those places;
- a string literal, not a docstring, that holds a hand-written "and N more", "... N more" or "+N more" (N a number or a placeholder).
  Prose of that shape ("needs +1 more reviewer") is flagged too and takes the marker.
A name is followed inside one function (or the module) only: a nested function or lambda is another scope.
A slice that feeds logic, or cuts one string inside an f-string or a `%` format, is not flagged. Nor is a join that
builds a path, an argv, a slug or a key (os.path.join, shlex.join, "-".join, ",".join): its separator is no text separator.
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
import cut_list  # noqa: E402  the one home of a cut list's total line (hooks/cut_list.py)

MARKER = re.compile(r"#\s*cut-ok:(.*)$")
# "and 5 more", "and %d more", "and {n} more", "and {len(x) - 5} more" (an f-string's placeholder is read as `{}`).
AND_MORE = re.compile(r"(?:\band\s+|\.\.\.\s*|\+\s*)(?:\d+|%[ds]|\{[^}]*\})\s+more\b")
ROOT = os.path.dirname(HERE)
# A folder walk skips these files and says so. Each holds cut lists that move to cut_list.render in a later change;
# take its entry out then. A file named on the command line is always read.
EXEMPT = {"merge/merge.py": "another branch changes this file; its hand-cut lists move to cut_list.render when it lands"}
SKIP_FOLDERS = {".git", "node_modules", "__pycache__", ".claude", ".venv", "venv"}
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


def feeds_text(node, parents):
    """True when the cut slice reaches a join() or print() argument, passing only through PASSES and PASS_CALLS."""
    child, parent = node, parents.get(id(node))
    while parent is not None:
        if isinstance(parent, ast.comprehension) and parent.iter is not child:
            return False  # a condition of the loop: logic
        if isinstance(parent, COMPS) and parent.elt is child:
            return False  # a slice of each element cuts one string, not the list
        if isinstance(parent, ast.Call):
            if prints(parent):
                return child in parent.args
            if not (isinstance(parent.func, ast.Name) and parent.func.id in PASS_CALLS and child in parent.args):
                return False
        elif not isinstance(parent, PASSES):
            return False
        child, parent = parent, parents.get(id(parent))
    return False


def loop_prints(loop):
    return any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "print"
               for stmt in loop.body for n in ast.walk(stmt))


def feeds_printing_loop(node, parents):
    """True when the node is the iterable of a for whose body prints, directly or through PASS_CALLS
    (`for i, r in enumerate(rows[:5])`, `for r in sorted(shown)`)."""
    child, parent = node, parents.get(id(node))
    while isinstance(parent, ast.Call) and isinstance(parent.func, ast.Name) and parent.func.id in PASS_CALLS \
            and child in parent.args:
        child, parent = parent, parents.get(id(parent))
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


def assigned_to(cut, parents):
    """The assignment that takes the cut slice as its value, directly or through PASS_CALLS (`shown = sorted(rows[:20])`)."""
    child, parent = cut, parents.get(id(cut))
    while isinstance(parent, ast.Call) and isinstance(parent.func, ast.Name) and parent.func.id in PASS_CALLS \
            and child in parent.args:
        child, parent = parent, parents.get(id(parent))
    if isinstance(parent, (ast.Assign, ast.AnnAssign)) and parent.value is child:
        return parent
    return None


def kept_cuts(tree, parents):
    """{id of a cut slice: the cut} for each `name = rows[:N]` whose name later feeds text or a printing loop in its scope."""
    kept = {}
    for cut in ast.walk(tree):
        node = assigned_to(cut, parents) if is_cut(cut) else None
        if node is None:
            continue
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        names = {t.id for t in targets if isinstance(t, ast.Name)}
        for use in scope_nodes(scope_of(node, parents)):
            if isinstance(use, ast.Name) and use.id in names and isinstance(use.ctx, ast.Load):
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
    for line in cut_list.render(flags, len(flags)):
        print(line)
    return 2 if unread else (1 if flags else 0)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
