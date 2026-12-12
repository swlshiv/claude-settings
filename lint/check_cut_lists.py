#!/usr/bin/env python3
"""Fails when Python code cuts a list by hand for a reader. Stdlib only.

    python3 lint/check_cut_lists.py [PATH ...]
        # a PATH is a .py file or a folder walked for .py files; with none, the repo this file sits in

A tool that prints part of a list hides the rest, and a reader takes the part for the whole. A list cut for print
goes through hooks/cut_list.py, whose last line is the list's total. This check flags, with `path:line: cause`:
- a slice with an upper bound (rows[:20], rows[:LIMIT]) whose result is an argument of join() or print(), or is
  the iterable of a for whose body prints, or feeds a comprehension that sits in such an argument;
- a string literal, not a docstring, that holds a hand-written "and N more" (N a number or a placeholder).
A slice that feeds logic, or cuts one string inside an f-string or a `%` format, is not flagged.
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
AND_MORE = re.compile(r"\band\s+(?:\d+|%[ds]|\{[^}]*\})\s+more\b")
ROOT = os.path.dirname(HERE)
# A folder walk skips these files and says so. Each holds cut lists that move to cut_list.render in a later change;
# take its entry out then. A file named on the command line is always read.
HELD = {"merge/merge.py": "another branch changes this file; its hand-cut lists move to cut_list.render when it lands"}
SKIP_FOLDERS = {".git", "node_modules", "__pycache__", ".claude", ".venv", "venv"}
TEST_FOLDERS = {"tests", "testing"}
# A join by one of these builds a phrase, a command line or a path: the first N of its parts is a name, not a list cut.
PHRASE_SEPARATORS = {" ", "/", "\\", ".", " && "}
# Nodes a cut slice may pass through on its way into a join() or print() argument.
PASSES = (ast.Starred, ast.comprehension, ast.ListComp, ast.GeneratorExp, ast.SetComp)
COMPS = (ast.ListComp, ast.GeneratorExp, ast.SetComp)


def is_cut(node):
    """True for the first N of a list: a slice with a plain upper bound (a name or a count) and no lower bound or step.
    A window (parts[1:3], tokens[i:i + 4]) or an end trim (ids[:-1]) shows part of a structure, not the first of many."""
    if not (isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Slice)):
        return False
    cut = node.slice
    if cut.lower is not None or cut.step is not None:
        return False
    return isinstance(cut.upper, ast.Name) or (isinstance(cut.upper, ast.Constant) and isinstance(cut.upper.value, int))


def prints(call):
    """True when the call is print(...) or a .join(...): the places a cut list becomes text a reader sees."""
    func = call.func
    if isinstance(func, ast.Name):
        return func.id == "print"
    # str.join takes one argument; os.path.join and shlex.join name a path or a command, not a list for a reader.
    if not (isinstance(func, ast.Attribute) and func.attr == "join" and len(call.args) == 1 and not call.keywords):
        return False
    return not is_phrase_separator(func.value)


def is_phrase_separator(node):
    """True for the separator of a join that builds a phrase, a command or a path, not a list of items."""
    if isinstance(node, ast.Constant):
        return node.value in PHRASE_SEPARATORS
    return isinstance(node, ast.Attribute) and node.attr == "sep"


def feeds_text(node, parents):
    """True when the cut slice reaches a join() or print() argument, passing only through PASSES."""
    child, parent = node, parents.get(id(node))
    while parent is not None:
        if isinstance(parent, ast.comprehension) and parent.iter is not child:
            return False  # a condition of the loop: logic
        if isinstance(parent, COMPS) and parent.elt is child:
            return False  # a slice of each element cuts one string, not the list
        if isinstance(parent, ast.Call):
            return prints(parent) and (child in parent.args)
        if not isinstance(parent, PASSES):
            return False
        child, parent = parent, parents.get(id(parent))
    return False


def loop_prints(loop):
    return any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "print"
               for stmt in loop.body for n in ast.walk(stmt))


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
    for node in ast.walk(tree):
        cause = None
        if is_cut(node) and feeds_text(node, parents):
            cause = "a list cut by hand for print or join; use cut_list.render, whose last line is the total"
        elif isinstance(node, ast.For) and is_cut(node.iter) and loop_prints(node):
            node, cause = node.iter, "a for over a list cut by hand prints it; use cut_list.render, whose last line is the total"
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


def python_files(paths):
    """Each .py file under the paths. A folder walk skips a test file (its text is a fixture, not output a reader
    sees); a file named on the command line is always read."""
    for path in paths:
        if os.path.isdir(path):
            for folder, names, files in os.walk(path):
                names[:] = sorted(n for n in names if n not in SKIP_FOLDERS and n not in TEST_FOLDERS)
                for name in sorted(files):
                    held = os.path.relpath(os.path.join(folder, name), ROOT).replace(os.sep, "/")
                    if held in HELD:
                        print("held: %s (%s)" % (held, HELD[held]))
                        continue
                    if name.endswith(".py") and not name.startswith("test_"):
                        yield os.path.join(folder, name)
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
