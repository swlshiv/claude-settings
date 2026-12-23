#!/usr/bin/env python3
"""One-home check: a stream's UTF-8 switch lives in hooks/utf8_streams.py and nowhere else.

    python3 lint/check_one_utf8_home.py [--root DIR]     # DIR defaults to this script's repo

Exit 0 PASS, 1 FAIL, 2 UNKNOWN. The first line is `check_one_utf8_home: PASS|FAIL|UNKNOWN: ...`. A file that
cannot be read or parsed is UNKNOWN, never a pass. Cases: lint/test_one_utf8_home.py.

Incident: bin/red-run crashed on Windows' cp1252 pipe because five bin tools each carried their own
`reconfigure(encoding=...)` and red-run carried none (decision `one-utf8-stream-function`).

Scope: every git-tracked Python file (.py, or extensionless with a python shebang), in any folder. Test files (test_*, *_test.py,
conftest.py) are not product.
Rule 1: no call `<stream>.reconfigure(...)` that passes `encoding=`, `errors=` or a `**` splat. The helper's own file is the one
exception. Its name comes from the helper module, never from a copy here.
Rule 2: every bin file, and every other file with a top-level `__main__` guard, calls the helper, so a tool that prints a child's or a file's text cannot forget it.
Exception to rule 2: a comment line `# utf8-home: <reason>` in the file. A file that runs with no repo beside it (a
standalone shim that imports no repo code, a tool a test copies alone) needs it. A marker with no reason excuses nothing. Rule 1 has no exception.
Ceilings, not scanned: a reconfigure through a variable's alias, and a stream wrapped by `io.TextIOWrapper`.
"""
import ast
import io
import os
import re
import sys
import tokenize

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "hooks"))
import _nowindow  # noqa: E402  the one home of a no-window child start (hooks/_nowindow.py)
import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)

ROOT = os.path.abspath(os.path.join(HERE, ".."))
HELPER_FN = utf8_streams.force_utf8_streams.__name__
HELPER_NAMES = (HELPER_FN, "_" + HELPER_FN)  # hooks/guard_core.py re-exports the helper as `_force_utf8_streams`, its old private name (decision `one-utf8-stream-function`)
HELPER_FILE = "hooks/" + os.path.basename(utf8_streams.__file__).replace(".pyc", ".py")
SHEBANG = re.compile(rb"^#!.*python")
MARKER = re.compile(r"^#\s*utf8-home:[ \t]*\S")


def is_test(rel):
    base = os.path.basename(rel)
    return base.startswith("test_") or base.endswith("_test.py") or base == "conftest.py"


def product_kind(rel, head):
    """'bin' for a bin entry point, 'py' for other product Python, else None. A 'py' file is an entry point too when it has a `__main__` guard: scan() makes it 'bin'."""
    top = rel.split("/", 1)[0]
    if is_test(rel) or rel == HELPER_FILE:
        return None
    extensionless = "." not in os.path.basename(rel) and SHEBANG.match(head)
    if rel.endswith(".py") or extensionless:
        return "bin" if top == "bin" else "py"
    return None


def has_marker(data):
    """True when a comment that starts its line holds the marker. Text inside a string is not a comment."""
    tokens = tokenize.tokenize(io.BytesIO(data).readline)
    return any(t.type == tokenize.COMMENT and not t.line[:t.start[1]].strip() and MARKER.match(t.string) for t in tokens)


def is_main_guard(node):
    """True for a top-level `if __name__ == "__main__":`."""
    t = node.test if isinstance(node, ast.If) else None
    return (isinstance(t, ast.Compare) and isinstance(t.left, ast.Name) and t.left.id == "__name__"
            and len(t.comparators) == 1 and isinstance(t.comparators[0], ast.Constant) and t.comparators[0].value == "__main__")


def scan(rel, kind, data):
    """Offence lines for one file, or (None, why) when it cannot be parsed."""
    try:
        tree = ast.parse(data.decode("utf-8"), filename=rel)
    except (SyntaxError, ValueError, UnicodeDecodeError) as exc:
        return None, "%s: not parsed: %s" % (rel, exc)
    hits, calls_helper = [], False
    if kind == "py" and any(is_main_guard(n) for n in tree.body):
        kind = "bin"
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        fn = node.func
        name = fn.attr if isinstance(fn, ast.Attribute) else fn.id if isinstance(fn, ast.Name) else None
        if name in HELPER_NAMES:
            calls_helper = True
        if name == "reconfigure" and any(k.arg in ("encoding", "errors", None) for k in node.keywords):
            hits.append("%s:%d: own reconfigure(encoding/errors); call %s from %s" % (rel, node.lineno, HELPER_FN, HELPER_FILE))
    if kind == "bin" and not calls_helper and not has_marker(data):
        hits.append("%s: entry point never calls %s from %s" % (rel, HELPER_FN, HELPER_FILE))
    return hits, None


def scan_repo(root):
    listed = _nowindow.run(["git", "-C", root, "ls-files"], capture_output=True, text=True, encoding="utf-8")
    if listed.returncode != 0:
        return None, [], "git could not list %s: %s" % (root, listed.stderr.strip())
    hits, unknown, scanned = [], [], 0
    for rel in listed.stdout.splitlines():
        path = os.path.join(root, rel)
        try:
            with open(path, "rb") as f:
                data = f.read()
        except OSError as exc:
            if rel.endswith(".py") or "." not in os.path.basename(rel):
                unknown.append("%s: not read: %s" % (rel, exc))
            continue
        kind = product_kind(rel, data[:80])
        if kind is None:
            continue
        found, why = scan(rel, kind, data)
        scanned += 1
        if why:
            unknown.append(why)
        else:
            hits.extend(found)
    return scanned, hits, unknown if unknown else None


def main(argv):
    root = ROOT
    if argv[:1] == ["--root"] and len(argv) == 2:
        root = os.path.abspath(argv[1])
    elif argv:
        print("check_one_utf8_home: UNKNOWN: usage: check_one_utf8_home.py [--root DIR]")
        return 2
    scanned, hits, unknown = scan_repo(root)
    if scanned is None:
        print("check_one_utf8_home: UNKNOWN: " + unknown)
        return 2
    if hits:
        print("\n".join(["check_one_utf8_home: FAIL: %d offence(s)" % len(hits)] + hits))
        return 1
    if unknown:
        print("\n".join(["check_one_utf8_home: UNKNOWN: %d files could not be read" % len(unknown)] + unknown))
        return 2
    if not scanned:
        print("check_one_utf8_home: UNKNOWN: no product file found under %s" % root)
        return 2
    print("check_one_utf8_home: PASS: %d product files read, every UTF-8 switch goes through %s" % (scanned, HELPER_FN))
    return 0


if __name__ == "__main__":
    utf8_streams.force_utf8_streams()
    sys.exit(main(sys.argv[1:]))
