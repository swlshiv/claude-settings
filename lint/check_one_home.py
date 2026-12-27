#!/usr/bin/env python3
"""One-home check: a stream's UTF-8 switch, the signal-0 process probe and the cloud-session read each live in one home.

    python3 lint/check_one_home.py [--root DIR]     # DIR defaults to this script's repo

Exit 0 PASS, 1 FAIL, 2 UNKNOWN. The first line is `check_one_home: PASS|FAIL|UNKNOWN: ...`. A file that
cannot be read or parsed is UNKNOWN, never a pass. Cases: lint/test_one_home.py.

Incident: bin/red-run crashed on Windows' cp1252 pipe because five bin tools each carried their own
`reconfigure(encoding=...)` and red-run carried none (decision `one-utf8-stream-function`). "Is this process running" and "is this a cloud session" were each built many times,
each copy with its own faults (decision `tool-names-one-table`).

Scope: every git-tracked Python file (.py, or extensionless with a python shebang), in any folder. Test files (test_*, *_test.py,
conftest.py) are not product.
Rule 1: no call `<stream>.reconfigure(...)` that passes `encoding=`, `errors=` or a `**` splat. The helper's own file is the one
exception. Its name comes from the helper module, never from a copy here.
Rule 2: every bin file, and every other file with a top-level `__main__` guard, calls the helper, so a tool that prints a child's or a file's text cannot forget it.
Exception to rule 2: a comment line `# utf8-home: <reason>` in the file. A file that runs with no repo beside it (a
standalone shim that imports no repo code, a tool a test copies alone) needs it. A marker with no reason excuses nothing. Rule 1 has no exception.
Rule 3: no `os.kill(x, 0)` (the signal a literal 0) outside hooks/_nowindow.py, whose `pid_running` answers it.
Rule 4: no read of CLAUDE_CODE_REMOTE outside hooks/shared_names.py, whose `is_cloud` answers it: a subscript or a `.get` on any mapping
with that literal key, `os.getenv`, and `in os.environ`. A write and a removal are no read. A bare string in a tuple is no read.
Rules 3 and 4 leave out tests/ and testing/ too: a case fakes a system there.
Exception to rules 3 and 4: a comment `# system-home: <reason>` at the end of the call's first line, or alone on the line above it. A
marker with no reason excuses nothing.
Not caught: shell and JavaScript files, a reconfigure or a call through an alias, a signal or a variable name held in a variable, an `in`
on any mapping but `os.environ`, and a stream wrapped by `io.TextIOWrapper`.
"""
import ast
import io
import os
import re
import sys
import tokenize

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "hooks"))
import _nowindow  # noqa: E402  the one home of a no-window child start and of the process probe (hooks/_nowindow.py)
import shared_names  # noqa: E402  the one home of the cloud-session read (hooks/shared_names.py)
import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)

ROOT = os.path.abspath(os.path.join(HERE, ".."))
HELPER_FN = utf8_streams.force_utf8_streams.__name__
HELPER_NAMES = (HELPER_FN, "_" + HELPER_FN)  # hooks/guard_core.py re-exports the helper as `_force_utf8_streams`, its old private name (decision `one-utf8-stream-function`)


def home_file(module):
    return "hooks/" + os.path.basename(module.__file__).replace(".pyc", ".py")


HELPER_FILE = home_file(utf8_streams)
# The raw calls: what the refusal calls each, its home file and the home's function.
PROBE = ("os.kill(pid, 0)", home_file(_nowindow), _nowindow.pid_running.__name__)
CLOUD_VAR = "CLAUDE_CODE_REMOTE"
CLOUD = ("read of " + CLOUD_VAR, home_file(shared_names), shared_names.is_cloud.__name__)
TEST_FOLDERS = ("tests/", "testing/")
SYSTEM_MARKER = re.compile(r"^#\s*system-home:[ \t]*\S")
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


def comments(data):
    """(line number, text, True when it starts its line) of each comment. Text inside a string is not a comment."""
    return [(t.start[0], t.string, not t.line[:t.start[1]].strip())
            for t in tokenize.tokenize(io.BytesIO(data).readline) if t.type == tokenize.COMMENT]


def has_marker(data):
    """True when a comment that starts its line holds the UTF-8 marker."""
    return any(alone and MARKER.match(text) for _, text, alone in comments(data))


def is_name(node, value):
    return isinstance(node, ast.Constant) and node.value == value


def is_os_name(node, attr):
    return isinstance(node, ast.Attribute) and node.attr == attr and isinstance(node.value, ast.Name) and node.value.id == "os"


def raw_call(node):
    """PROBE or CLOUD when the node is that raw call, else None."""
    if isinstance(node, ast.Call):
        fn, args = node.func, node.args
        if is_os_name(fn, "kill") and len(args) == 2 and is_name(args[1], 0) and type(args[1].value) is int:
            return PROBE
        reader = (isinstance(fn, ast.Attribute) and fn.attr == "get") or is_os_name(fn, "getenv")
        return CLOUD if reader and args and is_name(args[0], CLOUD_VAR) else None
    if isinstance(node, ast.Subscript):
        return CLOUD if isinstance(node.ctx, ast.Load) and is_name(node.slice, CLOUD_VAR) else None
    if isinstance(node, ast.Compare) and is_name(node.left, CLOUD_VAR):
        return CLOUD if isinstance(node.ops[0], (ast.In, ast.NotIn)) and is_os_name(node.comparators[0], "environ") else None
    return None


def raw_call_hits(rel, tree, data):
    """Offence lines of rules 3 and 4."""
    if rel.startswith(TEST_FOLDERS):
        return []
    found = [(node.lineno, call) for node in ast.walk(tree) for call in [raw_call(node)] if call and rel != call[1]]
    if not found:
        return []
    marked = [(line, alone) for line, text, alone in comments(data) if SYSTEM_MARKER.match(text)]
    excused = {line for line, _ in marked} | {line + 1 for line, alone in marked if alone}
    return ["%s:%d: own %s; call %s from %s, or put `# system-home: <reason>` alone on the line above" % (rel, line, what, fn, home)
            for line, (what, home, fn) in sorted(found) if line not in excused]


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
    return hits + raw_call_hits(rel, tree, data), None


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
        print("check_one_home: UNKNOWN: usage: check_one_home.py [--root DIR]")
        return 2
    scanned, hits, unknown = scan_repo(root)
    if scanned is None:
        print("check_one_home: UNKNOWN: " + unknown)
        return 2
    if hits:
        print("\n".join(["check_one_home: FAIL: %d offence(s)" % len(hits)] + hits))
        return 1
    if unknown:
        print("\n".join(["check_one_home: UNKNOWN: %d files could not be read" % len(unknown)] + unknown))
        return 2
    if not scanned:
        print("check_one_home: UNKNOWN: no product file found under %s" % root)
        return 2
    print("check_one_home: PASS: %d product files read, every UTF-8 switch goes through %s and no raw call is outside its home" % (scanned, HELPER_FN))
    return 0


if __name__ == "__main__":
    utf8_streams.force_utf8_streams()
    sys.exit(main(sys.argv[1:]))
