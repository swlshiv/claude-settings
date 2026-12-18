#!/usr/bin/env python3
"""Refuses a git call whose argument list grows with the repo (decision shared-savings-every-surface, ruling 1c).

A list of revisions, refs or paths that a call spreads (`*heads`) or concatenates (`["git", "log"] + heads`) into a git
command line passes the 32,767-character Windows command line once a clone holds some 800 of them, and git never starts. The
cure is `rev_input` in hooks/git_reads.py plus `--stdin`. A call that is bounded by construction says so on one of its lines:
`# bounded: <why>`.

    python3 lint/check_git_arg_lists.py [--root DIR]

Reads each non-test .py file under hooks, lint, merge, janitor and bin with the language's own parser. A call is a git revision
read when it names `log` or `rev-list` and either its first list argument starts with the string "git" or it calls a function named
git or ending in `_git`. A starred argument is exempt when it is the enclosing function's own `*args` (a forwarder), a fixed flag set or an
ALL-CAPS constant. It reads the direct forms only: a list built in a name and passed on, a caller of a helper not named git or
`*_git`, and the folders actions/ and .github/scripts/ are not read. Exits 0 and prints nothing when clean; exits 1 and prints each site as `check_git_arg_lists: FAIL: path:line: ...`. A file it cannot parse is red.
"""
import ast
import os
import re
import sys

FOLDERS = ("hooks", "lint", "merge", "janitor", "bin")
# The verbs that read a list of revisions and take it on `--stdin`. Other verbs (diff, grep, add) take paths, which `--stdin`
# does not carry, so a spread path list is not this check's.
REV_VERBS = ("log", "rev-list")
BOUNDED = re.compile(r"#\s*bounded:\s*\S.{8,}")


def _is_git_name(func):
    name = func.id if isinstance(func, ast.Name) else func.attr if isinstance(func, ast.Attribute) else ""
    return name == "git" or name.endswith("_git")


def _starts_with_git(node):
    return isinstance(node, ast.List) and node.elts and isinstance(node.elts[0], ast.Constant) and node.elts[0].value == "git"


def _leftmost(node):
    while isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        node = node.left
    return node


def _concat_parts(node):
    """The operands of a chain of `+`, left to right."""
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return _concat_parts(node.left) + _concat_parts(node.right)
    return [node]


def _fixed(node):
    """True for a spread that cannot grow with the repo: a fixed flag set, or an ALL-CAPS module constant."""
    return _constant_list(node) or (isinstance(node, ast.Name) and node.id.isupper())


def _own_varargs(stack):
    for scope in reversed(stack):
        if isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef)):
            return scope.args.vararg.arg if scope.args.vararg else None
    return None


def _constant_list(node):
    """True for a list or tuple of constants, or a conditional between two such lists: a fixed flag set, not repo-sized."""
    if isinstance(node, ast.IfExp):
        return _constant_list(node.body) and _constant_list(node.orelse)
    return isinstance(node, (ast.List, ast.Tuple)) and all(
        isinstance(e, ast.Constant) or (isinstance(e, ast.Starred) and _constant_list(e.value)) for e in node.elts)


def _unbounded_parts(call, stack):
    """The source of each argument of git call `call` that spreads or concatenates a list of unknown length."""
    forwarder = _own_varargs(stack)
    found = []
    after_dashes = False  # a list after `--` holds paths, which `--stdin` does not carry
    for arg in call.args:
        if isinstance(arg, ast.Constant) and arg.value == "--":
            after_dashes = True
        if after_dashes:
            continue
        if isinstance(arg, ast.Starred):
            if not (isinstance(arg.value, ast.Name) and arg.value.id == forwarder) and not _fixed(arg.value):
                found.append("*" + ast.unparse(arg.value))
        elif isinstance(arg, ast.BinOp) and isinstance(arg.op, ast.Add) and _starts_with_git(_leftmost(arg)):
            for part in _concat_parts(arg)[1:]:
                if not isinstance(part, (ast.List, ast.Tuple)):
                    found.append("+ " + ast.unparse(part))
        elif _starts_with_git(arg):
            found += ["*" + ast.unparse(e.value) for e in arg.elts if isinstance(e, ast.Starred)
                      and not (isinstance(e.value, ast.Name) and e.value.id == forwarder) and not _fixed(e.value)]
    return found


def scan_source(text, path="<source>"):
    """The (line, source) of each unbounded git call in `text` with no `# bounded:` comment on its lines."""
    tree = ast.parse(text)
    lines = text.splitlines()
    sites = []

    def visit(node, stack):
        if isinstance(node, ast.Call):
            names_verb = any(isinstance(a, ast.Constant) and a.value in REV_VERBS for a in node.args) or any(
                isinstance(e, ast.Constant) and e.value in REV_VERBS
                for a in node.args if isinstance(_leftmost(a), ast.List) for e in _leftmost(a).elts)
            git_call = _is_git_name(node.func) or any(_starts_with_git(_leftmost(a)) for a in node.args)
            if git_call and names_verb:
                parts = _unbounded_parts(node, stack)
                if parts:
                    span = lines[node.lineno - 1:getattr(node, "end_lineno", node.lineno)]
                    if not any(BOUNDED.search(line) for line in span):
                        sites.append((node.lineno, ", ".join(parts)))
        for child in ast.iter_child_nodes(node):
            visit(child, stack + [node])

    visit(tree, [])
    return sites


def problems(root):
    found = []
    for folder in FOLDERS:
        for base, _dirs, names in os.walk(os.path.join(root, folder)):
            for name in sorted(names):
                if not name.endswith(".py") or name.startswith("test_"):
                    continue
                path = os.path.join(base, name)
                rel = os.path.relpath(path, root).replace(os.sep, "/")
                try:
                    with open(path, encoding="utf-8") as handle:
                        text = handle.read()
                    sites = scan_source(text, rel)
                except (OSError, SyntaxError, UnicodeDecodeError) as err:  # a file it cannot read is red, never green
                    found.append("%s: cannot be read (%s)" % (rel, type(err).__name__))
                    continue
                for line, source in sites:
                    found.append("%s:%d: a git call takes %s as arguments; send it on --stdin through rev_input "
                                 "(hooks/git_reads.py), or add `# bounded: <why>`" % (rel, line, source))
    return found


def main(argv):
    root = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
    if argv[:1] == ["--root"] and len(argv) == 2:
        root = os.path.abspath(argv[1])
    elif argv:
        print("check_git_arg_lists: FAIL: usage: check_git_arg_lists.py [--root DIR]")
        return 1
    found = problems(root)
    for line in found:
        print("check_git_arg_lists: FAIL: " + line)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
