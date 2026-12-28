#!/usr/bin/env python3
"""No-window check: the one home of the rules that find a start that shows a console window.

    python3 lint/check_no_window_spawn.py [--root DIR] [--scope child|settings]    # DIR defaults to this script's repo

Exit 0 PASS, 1 FAIL, 2 UNKNOWN. The first line of output is `check_no_window_spawn: PASS|FAIL|UNKNOWN: ...`. A FAIL
then lists the offences per directory, per file, then each line as `path:line: reason`. A read that could not run (no
git listing, a file that does not parse or decode, a bad call, no product file found in scope settings) is UNKNOWN,
never a pass, under CI or not. The scanner's fixture cases are lint/test_no_window_spawn.py, which imports the scanner
from here. Files are the tracked ones, read from `git ls-files`.

Incident: owner report that console windows keep popping into the foreground on Windows when helper
programs (hooks, mods, tools) start a child process.

Scope `settings` (the default; claude-settings itself): every git-tracked product file. Python: .py under hooks,
janitor, merge, lint, bin, mods, actions, testing, skills, and extensionless files there whose first line is a python
shebang (bin/merge, bin/verdict, bin/ste-changed). JavaScript: .js, .mjs, .cjs under mods and actions. Test files are not
product: test_*, *_test.py, conftest.py, *.test.mjs, *.test.js. Plus PowerShell, VBA and Python-string text over every
tracked file of those kinds. Scope `child` (a repo that calls actions/hidden-starts): PowerShell, VBA and Python-string
text only, over every tracked file of those kinds; a child has no hooks/ or mods/ layout. In scope `settings` the
Python-string scan skips test files, mutation tests and files under a tests/ folder: they hold fixture text of these rules and the
guard's cases.

Python (ast; tokenize reads the markers). A call of subprocess.run, Popen, call, check_call or
check_output is an offence. The one allowed route is the shared helper hooks/_nowindow.py. That file
is the only one that calls subprocess directly, and its wrappers add CREATE_NO_WINDOW. A raw call that
passes creationflags=CREATE_NO_WINDOW still fails: one home for the flag. The helper contract is pinned
by hooks/test_nowindow.py.

JavaScript (own lexer: strings, template literals with ${} nesting, regex literals, line and block
comments). A call of spawn, exec, execFile, spawnSync, execSync or execFileSync is an offence unless its
argument tokens hold `windowsHide: true` inline. The call must be bound to child_process by an import or
a require in the same file, so a local exec() is not a call.

Exception: a marker comment with a reason, `nowindow: <reason>`, in a comment (`#` in Python and PowerShell, `//` or
`/* */` in JavaScript, `'` in VBA) on the start's line; for Python and JavaScript also the line above. The word
stands alone (`my-nowindow:` is no marker) and an empty reason excuses nothing. A marker inside a string is text, not a
marker.

PowerShell (.ps1, .psm1):
  - Invoke-CimMethod of Win32_Process Create whose ProcessStartupInformation is not a Win32_ProcessStartup with
    ShowWindow 0 (the `$var` it names is looked up in the earlier assignments of the file; a later `$var.ShowWindow = N`
    counts when the object came from -CimClass or [wmiclass], the last one wins);
  - Invoke-WmiMethod (iwmi) of Win32_Process Create whose third -ArgumentList item is no such startup;
  - Start-Process, and its aliases `start` and `saps` where a command stands, with neither -WindowStyle Hidden nor
    -NoNewWindow (a parameter name may be shortened, its value may follow a backtick-newline, and a splatted `@table`
    counts when the table sets WindowStyle Hidden or NoNewWindow);
  - `cmd /c start ...` without the /b switch.
VBA (.bas, .cls, .frm): Shell(...) whose window style is not vbHide or 0: a minimized, normal, maximized or numeric
  style, a style the scan cannot read (a variable), and no style at all (Shell then runs the program minimized).
Python strings (.py): PowerShell launch text in a string, in a file that calls powershell. The string is read as
  PowerShell with the rules above, except that `start` and `saps` are not read as aliases there (the word is as likely
  prose). A file calls powershell when one of its strings is the powershell or pwsh program, alone or at the front of
  a command line, as an argv element. Docstrings and other bare strings are prose, and comments are not read.
  Adjacent string literals are one text, so a start and its startup may sit in different literals. A start whose
  parts sit in different variables is read part by part.
Other files, a string in a .ps1 or VBA file, a comment, and a here-string are text, never a start.

Not read (named so the gap is known; each needs a case of its own before it counts):
  - Python starts in a file with no powershell text (a subprocess call of cmd or an exe, whose PowerShell text sits
    in another file), and subprocess without a creation flag, in scope `child`;
  - VBA WMI Create, Application.Shell, and VBA starts other than the Shell function;
  - .sh, .cmd, .bat and .vbs files, and any file kind not listed above;
  - os.startfile, `& exe`, [Diagnostics.Process]::Start, and a PowerShell start built from joined or computed pieces;
  - `start` and `saps` aliases inside a Python string;
  - a PowerShell start inside a `-Command "..."` argument string, or behind `cmd /c powershell ...` in one string (the
    file gate wants powershell at the front of a string); Invoke-Item (ii); WScript.Shell Run;
  - a UTF-16 .ps1 file: it reads as clean, because no UTF-8 text matches;
  - false alarms the kit has too: a file with a powershell string plus prose that holds `Start-Process`, and an argv
    list whose items spell a hidden start one item at a time;
  - a `nowindow:` text inside a PowerShell string handed to powershell is a live comment there, so it excuses;
  - Python: os.system, os.popen, subprocess.getoutput and getstatusoutput; a subprocess name referenced but not
    called; JavaScript: a windowsHide value that is not the literal true, and an options object held in a variable
    (that one fails: the literal must be inline).

The ruling is decision spawns-use-no-window. Source of the PowerShell, VBA and Python-string rules: the owner's
excel-ui-kit hidden-starts check, with its `foreground:` marker spelled `nowindow:`.
"""
import ast
import bisect
import io
import os
import re
import subprocess
import sys
import tokenize

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "hooks"))
try:
    import _nowindow  # noqa: E402  the one home of a no-window child start (hooks/_nowindow.py)
except ImportError:  # actions/hidden-starts runs this file in a tree that may lack hooks/
    _nowindow = subprocess

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
HELPER = "hooks/_nowindow.py"
PY_DIRS = ("hooks", "janitor", "merge", "lint", "bin", "mods", "actions", "testing", "skills")
JS_DIRS = ("mods", "actions")
PY_FNS = ("run", "Popen", "call", "check_call", "check_output")
JS_FNS = ("spawn", "exec", "execFile", "spawnSync", "execSync", "execFileSync")
CP_NAMES = ("child_process", "node:child_process")
SCOPES = ("child", "settings")
PS_EXTENSIONS = (".ps1", ".psm1")
VBA_EXTENSIONS = (".bas", ".cls", ".frm")
PY_EXTENSIONS = (".py",)
# `nowindow:` then a reason, in a comment. The word must stand alone so `my-nowindow:` is no marker.
OPT_IN = re.compile(r"(?<![\w-])nowindow:[ \t]*(?!\s|$)\S")
IDENT = re.compile(r"[A-Za-z_$][A-Za-z0-9_$]*")
NUMBER = re.compile(r"[0-9][A-Za-z0-9_.]*")
JS_KEYWORDS_BEFORE_EXPR = ("return", "typeof", "instanceof", "in", "of", "new", "delete", "void",
                           "throw", "case", "do", "else", "yield", "await")
P, I = "punct", "id"

FIX_OR_OPT_IN = "or write `nowindow: <reason>` in a comment on the line if it must show"
REASON_CIM = ("Invoke-CimMethod Win32_Process Create has no hidden startup (a Win32_ProcessStartup with ShowWindow 0); "
              + FIX_OR_OPT_IN)
REASON_START = "Start-Process shows a window (add -WindowStyle Hidden or -NoNewWindow); " + FIX_OR_OPT_IN
REASON_WMI = ("Invoke-WmiMethod Win32_Process Create has no hidden startup (a third argument with ShowWindow 0); "
              + FIX_OR_OPT_IN)
REASON_CMD_START = "cmd /c start opens a window (add /b, or use a hidden Start-Process); " + FIX_OR_OPT_IN
REASON_SHELL = "Shell shows a window (give it vbHide as the window style); " + FIX_OR_OPT_IN


def is_test(base):
    return base.startswith("test_") or base.endswith(("_test.py", "conftest.py", ".test.mjs", ".test.js"))


def in_test_folder(rel):
    """True for a file under a tests/ folder (claude-settings' tests/guard holds the guard's cases, whose strings are
    commands the guard judges, not starts)."""
    return "tests" in rel.split("/")[:-1]


def is_mutation_test(rel):
    """True for a mutation test or a mutant row file (hooks/guard_paths.py, the one home of the list): they hold the guard's command
    texts as data, a PowerShell start among them. Read at call time, since the import is heavy and a tree with no hooks/ has none."""
    try:
        from guard_paths import is_mutation_test_rel
    except ImportError:
        return False
    return is_mutation_test_rel(rel)


def product_kind(rel, head):
    """Return "py", "js" or None. head(rel) gives the first bytes; read only for an extensionless file."""
    top, base = rel.split("/", 1)[0], rel.rsplit("/", 1)[-1]
    if is_test(base):
        return None
    if top in PY_DIRS:
        if base.endswith(".py"):
            return "py"
        if "." not in base:
            first = head(rel).split(b"\n", 1)[0]
            if first.startswith(b"#!") and b"python" in first:
                return "py"
    if top in JS_DIRS and base.endswith((".js", ".mjs", ".cjs")):
        return "js"
    return None


def comment_opts_in(comment):
    """True when a comment holds `nowindow:` and a reason. A block comment's closer is not a reason."""
    text = comment.rstrip()
    for closer in ("*/", "#>"):
        if text.endswith(closer):
            text = text[:-len(closer)].rstrip()
    return bool(OPT_IN.search(text))


def marker_lines(comments):
    """Lines where a comment holds `nowindow:` followed by a non-empty reason."""
    return {line for line, text in comments if comment_opts_in(text)}


def excused(ok_lines, line):
    return line in ok_lines or (line - 1) in ok_lines


def py_scan(rel, src):
    """Return (offences, unknown). offences: sorted [(line, text)]. src is bytes."""
    if rel == HELPER:
        return [], None
    try:
        tree = ast.parse(src, rel)
        comments = [(t.start[0], t.string) for t in tokenize.tokenize(io.BytesIO(src).readline)
                    if t.type == tokenize.COMMENT]
    except (SyntaxError, tokenize.TokenError, ValueError) as e:
        return [], "UNKNOWN %s: %s" % (rel, e)
    ok_lines = marker_lines(comments)
    mods, fns = set(), {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods.update(a.asname or a.name for a in node.names if a.name == "subprocess")
        elif isinstance(node, ast.ImportFrom) and node.module == "subprocess" and not node.level:
            for a in node.names:
                if a.name in PY_FNS:
                    fns[a.asname or a.name] = a.name
    out = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        f = node.func
        if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id in mods and f.attr in PY_FNS:
            fn = f.attr
        elif isinstance(f, ast.Name) and f.id in fns:
            fn = fns[f.id]
        else:
            continue
        if not excused(ok_lines, node.lineno):
            out.append((node.lineno, "subprocess.%s outside the no-window helper" % fn))
    return sorted(out), None


def lex_js(src):
    """Return (tokens, comments). A token is (kind, text, line); kinds: id, num, punct, str, re.
    Strings, template text and comments are never code tokens; a ${ } inside a template is code.
    A string ends at its quote or at a newline, so a lone quote stays inside its own line."""
    toks, comments, modes = [], [], []
    depth, i, line, n = 0, 0, 1, len(src)
    while i < n:
        if modes and modes[-1] == "tpl":
            start = line
            while i < n:
                c = src[i]
                if c == "\\":
                    line += src.count("\n", i, i + 2)
                    i += 2
                elif c == "`":
                    modes.pop()
                    i += 1
                    toks.append(("str", "`", start))
                    break
                elif src.startswith("${", i):
                    modes.append(("interp", depth))
                    i += 2
                    toks.append(("str", "`", start))
                    break
                else:
                    if c == "\n":
                        line += 1
                    i += 1
            continue
        c = src[i]
        if c == "\n":
            line += 1
            i += 1
        elif c in " \t\r\f\v":
            i += 1
        elif src.startswith("//", i):
            j = src.find("\n", i)
            j = n if j < 0 else j
            comments.append((line, src[i:j]))
            i = j
        elif src.startswith("/*", i):
            j = src.find("*/", i + 2)
            j = n if j < 0 else j + 2
            comments.append((line, src[i:j]))
            line += src.count("\n", i, j)
            i = j
        elif c in "'\"":
            j = i + 1
            while j < n and src[j] not in (c, "\n"):
                j += 2 if src[j] == "\\" else 1
            end = j + 1 if j < n and src[j] == c else j
            toks.append(("str", src[i + 1:min(j, n)], line))
            line += src.count("\n", i, end)
            i = end
        elif c == "`":
            modes.append("tpl")
            i += 1
        elif c == "/" and regex_allowed(toks):
            j, in_class = i + 1, False
            while j < n and src[j] != "\n":
                ch = src[j]
                if ch == "\\":
                    j += 2
                    continue
                if ch == "[":
                    in_class = True
                elif ch == "]":
                    in_class = False
                elif ch == "/" and not in_class:
                    break
                j += 1
            j = min(j + 1, n)
            while j < n and src[j].isalpha():
                j += 1
            toks.append(("re", src[i:j], line))
            line += src.count("\n", i, j)
            i = j
        elif c == "{":
            depth += 1
            toks.append((P, c, line))
            i += 1
        elif c == "}":
            if modes and modes[-1] != "tpl" and modes[-1][1] == depth:
                modes.pop()
            else:
                depth -= 1
                toks.append((P, c, line))
            i += 1
        else:
            m = IDENT.match(src, i)
            if m:
                toks.append((I, m.group(), line))
                i = m.end()
                continue
            m = NUMBER.match(src, i)
            if m:
                toks.append(("num", m.group(), line))
                i = m.end()
                continue
            toks.append((P, c, line))
            i += 1
    return toks, comments


def regex_allowed(toks):
    if not toks:
        return True
    kind, text, _ = toks[-1]
    if kind == P:
        return text not in (")", "]", "}")
    return kind == I and text in JS_KEYWORDS_BEFORE_EXPR


def at(toks, k, kind, text=None):
    if not 0 <= k < len(toks):
        return False
    return toks[k][0] == kind and (text is None or toks[k][1] == text)


def js_child_calls(toks):
    """Return [(index of the function name, function name)] for each child_process call in the file."""
    bare, modules, calls = {}, set(), []

    def destructure(close):
        k = close
        while k > 0 and not at(toks, k, P, "{"):
            k -= 1
        part = []
        for tok in toks[k + 1:close] + [(P, ",", 0)]:
            if tok[0] == P and tok[1] == ",":
                names = [t[1] for t in part]
                if len(names) == 1 and names[0] in JS_FNS:
                    bare[names[0]] = names[0]
                elif len(names) == 3 and names[1] in (":", "as") and names[0] in JS_FNS:
                    bare[names[2]] = names[0]
                part = []
            else:
                part.append(tok)

    cp_at = [k for k, t in enumerate(toks) if t[0] == "str" and t[1] in CP_NAMES]
    for k in cp_at:
        if at(toks, k - 1, P, "(") and at(toks, k - 2, I, "require"):
            if at(toks, k - 3, P, "="):
                if at(toks, k - 4, P, "}"):
                    destructure(k - 4)
                elif at(toks, k - 4, I):
                    modules.add(toks[k - 4][1])
        elif at(toks, k - 1, I, "from"):
            if at(toks, k - 2, P, "}"):
                destructure(k - 2)
            elif at(toks, k - 2, I):
                modules.add(toks[k - 2][1])
    for k, (kind, text, _) in enumerate(toks):
        if kind != I or not at(toks, k + 1, P, "("):
            continue
        if not at(toks, k - 1, P, "."):
            if text in bare:
                calls.append((k, bare[text]))
        elif text in JS_FNS and at(toks, k - 2, I) and toks[k - 2][1] in modules:
            calls.append((k, text))
    for k in cp_at:
        if (at(toks, k + 1, P, ")") and at(toks, k + 2, P, ".") and at(toks, k + 3, I)
                and toks[k + 3][1] in JS_FNS and at(toks, k + 4, P, "(")):
            calls.append((k + 3, toks[k + 3][1]))
    return calls


def close_of(toks, k):
    """Index of the bracket that closes the opening bracket at k."""
    depth = 0
    for j in range(k, len(toks)):
        kind, text, _ = toks[j]
        if kind != P:
            continue
        if text in ("(", "[", "{"):
            depth += 1
        elif text in (")", "]", "}"):
            depth -= 1
            if depth == 0:
                return j
    return len(toks) - 1


def hides_window(toks, lo, hi):
    return any(at(toks, j, I, "windowsHide") and at(toks, j + 1, P, ":") and at(toks, j + 2, I, "true")
               for j in range(lo, hi))


def js_scan(rel, src):
    """Return (offences, unknown). offences: sorted [(line, text)]. src is bytes."""
    try:
        toks, comments = lex_js(src.decode("utf-8"))
    except UnicodeDecodeError as e:
        return [], "UNKNOWN %s: %s" % (rel, e)
    ok_lines = marker_lines(comments)
    out = []
    for k, fn in js_child_calls(toks):
        line = toks[k][2]
        if hides_window(toks, k + 2, close_of(toks, k + 1)) or excused(ok_lines, line):
            continue
        out.append((line, "child_process.%s without windowsHide: true" % fn))
    return sorted(out), None


# ---------------------------------------------------------------------------------------------------------------
# Shared helpers of the PowerShell, VBA and Python-string scans

MASK = "\x00"          # replaces the characters of a string or comment in a masked view
FIELD_MARK = "\x01"          # stands for the value of an f-string field
PS_COMMAND = re.compile(r"(?<![\w$.:\-])(Start-Process|Invoke-CimMethod|Invoke-WmiMethod|iwmi)(?![\w\-])", re.I)
PS_ALIAS = re.compile(r"(?<![\w$.:\-\\/@])(start|saps)(?![\w\-.:])", re.I)     # Start-Process, by its aliases
PS_CMD = re.compile(r"(?<![\w$.:\-@])cmd(?:\.exe)?(?![\w\-.])", re.I)
CMD_START = re.compile(r"cmd(?:\.exe)?[ \t]+(?:/[a-z:]+[ \t]+)*?/[ck][ \t]+[\"']?[ \t]*start(?![\w\-.])", re.I)
CMD_SWITCH = re.compile(r"[ \t]+(?:\"[^\"\n]*\"|/([A-Za-z]+))")
CMD_PATH_ARG = re.compile(r"[ \t]+(?:\"[^\"\n]*\"|\S+)")
STARTUP_SETTABLE = re.compile(r"-CimClass(?![\w])|\[wmiclass\]|CreateInstance", re.I)
ALIAS_PREVIOUS = ";|(){}&="     # what may stand before a command word (or the start of a line)
PS_PROGRAM = re.compile(r"""^["']?(?:[^\s"'<>|]*[\\/])?(?:powershell|pwsh)(?:\.exe)?(?=\s|["']|$)""", re.I)
PS_COMMENT_BEFORE = " \t\n;|(){}"
HERE_STRING_LINE_END = re.compile(r"[ \t]*\n")
HOT_WORDS = re.compile(r"Start-Process|Invoke-CimMethod|Invoke-WmiMethod|\biwmi\b|\bcmd\b|\bstart\b|\bsaps\b", re.I)
SHELL_WORD = re.compile(r"(?<![\w.])(?:VBA\.(?:Interaction\.)?)?Shell(?![\w$%&!#@])", re.I)
SHELL_NOT_CALL_AFTER = {"function", "sub", "property", "declare", "as", "dim", "const", "type", "enum", "new",
                        "get", "let", "private", "public", "friend", "static"}


class Unreadable(Exception):
    """A file the scan could not read; the file is reported UNKNOWN and skipped."""


def normalize(text):
    return text.replace("\r\n", "\n").replace("\r", "\n")


class Lines:
    """Offset to 1-based line number for one text, in O(log n)."""

    def __init__(self, text):
        self.starts = [0] + [m.end() for m in re.finditer("\n", text)]

    def of(self, offset):
        return bisect.bisect_right(self.starts, offset)


# ---------------------------------------------------------------------------------------------------------------
# PowerShell

def lex_ps(text):
    """Return (code, plain, comments) for PowerShell text. All three views share offsets.

    code: strings and comments replaced by MASK (newlines kept), so a bracket or a word inside them is nothing.
    plain: comments blanked, strings kept, to read a quoted value such as -WindowStyle 'Hidden'.
    comments: [(offset, text)], the text of each comment, for the opt-in.
    One pass; each step moves i forward. A comment mark counts only at the start of a token, a block opener only
    outside a string, a here-string only when `@'` or `@"` ends its line, and a backtick escapes the next character."""
    n = len(text)
    code, plain, comments = list(text), list(text), []

    def blank(buf, a, b):
        for k in range(a, b):
            if buf[k] != "\n":
                buf[k] = " " if buf is plain else MASK

    i = 0
    while i < n:
        c = text[i]
        if c == "`":
            i += 2
        elif c == "<" and text.startswith("<#", i):
            close = text.find("#>", i + 2)
            end = n if close < 0 else close + 2
            comments.append((i, text[i + 2:end if close < 0 else close]))
            blank(code, i, end)
            blank(plain, i, end)
            i = end
        elif c == "#" and (i == 0 or text[i - 1] in PS_COMMENT_BEFORE):
            nl = text.find("\n", i)
            end = n if nl < 0 else nl
            comments.append((i, text[i + 1:end]))
            blank(code, i, end)
            blank(plain, i, end)
            i = end
        elif c == "@" and i + 1 < n and text[i + 1] in "'\"" and HERE_STRING_LINE_END.match(text, i + 2):
            quote = text[i + 1]
            close = text.find("\n" + quote + "@", i + 2)
            end = n if close < 0 else close + 3
            blank(code, i, end)
            i = end
        elif c in "'\"":
            j = i + 1
            while j < n:
                d = text[j]
                if c == '"' and d == "`":
                    j += 2
                    continue
                if d == c:
                    if j + 1 < n and text[j + 1] == c:   # a doubled quote is one quote inside the string
                        j += 2
                        continue
                    break
                j += 1
            end = min(j + 1, n)
            blank(code, i, end)
            i = end
        else:
            i += 1
    return "".join(code), "".join(plain), comments


def statement_end(code, a):
    """The offset where the statement that starts at a ends: a newline or `;` outside brackets, a backtick-newline
    continues it, and a closing bracket with no opener ends it (`if (x) { Start-Process y }`)."""
    depth, i, n = 0, a, len(code)
    while i < n:
        c = code[i]
        if c == "`":
            i += 2
            continue
        if c in "([{":
            depth += 1
        elif c in ")]}":
            if depth == 0:
                return i
            depth -= 1
        elif (c == ";" or c == "\n") and depth == 0:
            return i
        i += 1
    return n


def show_window_is_zero(text):
    values = re.findall(r"ShowWindow\s*=\s*(?:\[\w+\]\s*)?(\d+)", text, re.I)
    return bool(values) and all(int(v) == 0 for v in values)


def last_assignment(code, plain, name, before):
    """(start, end) of the last statement `$name = ...` that begins before the offset, or None."""
    pattern = re.compile(r"(?<![\w$])\$%s\s*=(?!=)" % re.escape(name), re.I)
    last = None
    for found in pattern.finditer(plain, 0, before):
        last = found
    return (last.start(), statement_end(code, last.start())) if last else None


def startup_var_is_hidden(code, plain, name, before):
    """True when $name, a Win32_ProcessStartup, has ShowWindow 0 where the start at offset `before` reads it: set in
    the -Property of its New-CimInstance, or by a later `$name.ShowWindow = 0` when the object was made from a class
    object (-CimClass, [wmiclass]), whose properties PowerShell lets a script set. A -ClassName startup throws on a
    later set, so a later value does not count there. The last value set before the start wins."""
    span = last_assignment(code, plain, name, before)
    if not span:
        return False
    made = plain[span[0]:span[1]]
    hidden = show_window_is_zero(made)
    if STARTUP_SETTABLE.search(made):
        later = re.compile(r"(?<![\w$])\$%s\.ShowWindow\s*=\s*(?:\[\w+\]\s*)?(\d+)" % re.escape(name), re.I)
        for m in later.finditer(plain, span[1], before):
            hidden = int(m.group(1)) == 0
    return hidden


def cim_is_hidden(code, plain, a, end):
    """True when the Invoke-CimMethod statement at a hands Create a startup whose ShowWindow is 0."""
    statement = plain[a:end]
    m = re.search(r"ProcessStartupInformation\s*=\s*(?:\$(\w+))?", statement, re.I)
    if not m:
        return False
    if not m.group(1):
        return show_window_is_zero(statement[m.end():])
    return startup_var_is_hidden(code, plain, m.group(1), a)


def top_level_items(code, plain, lo, hi):
    """The comma-separated items of plain[lo:hi], split at the commas outside brackets and strings (read on code)."""
    items, depth, cut = [], 0, lo
    for i in range(lo, hi):
        c = code[i]
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        elif c == "," and depth == 0:
            items.append(plain[cut:i].strip())
            cut = i + 1
    items.append(plain[cut:hi].strip())
    return items


def wmi_is_hidden(code, plain, a, end):
    """True when the Invoke-WmiMethod statement at a hands Create a startup, the third item of -ArgumentList, whose
    ShowWindow is 0. The list may be wrapped in @( ) or ( )."""
    m = re.search(r"(?<![\w$])-Ar\w*[ \t]*:?[ \t]*", code[a:end], re.I)
    if not m:
        return False
    lo, hi = a + m.end(), end
    wrapper = re.match(r"@?\(", code[lo:hi])
    if wrapper:
        stop, depth = lo + len(code[lo:hi].rstrip()) - 1, 0
        for i in range(lo + wrapper.end() - 1, stop + 1):
            depth += (code[i] in "([{") - (code[i] in ")]}")
            if depth == 0:
                if i == stop:
                    lo, hi = lo + wrapper.end(), stop
                break
    items = top_level_items(code, plain, lo, hi)
    if len(items) < 3:
        return False
    name = re.fullmatch(r"\$(\w+)", items[2])
    if name:
        return startup_var_is_hidden(code, plain, name.group(1), a)
    return show_window_is_zero(items[2])


def cmd_start_is_hidden(after):
    """True when the switches that follow `start` in a cmd command include /b (no new window). A quoted title and
    the path after /d are skipped; the first other word ends the switches."""
    pos = 0
    while True:
        m = CMD_SWITCH.match(after, pos)
        if not m:
            return False
        switch = (m.group(1) or "").lower()
        pos = m.end()
        if switch == "b":
            return True
        if switch == "d":
            path = CMD_PATH_ARG.match(after, pos)
            pos = path.end() if path else pos


def splat_is_hidden(code, plain, name, before):
    """True when the hashtable $name, splatted into Start-Process, sets WindowStyle Hidden or NoNewWindow: in the
    table that made it, or by a later `$name.WindowStyle = ...` or `$name['WindowStyle'] = ...`."""
    span = last_assignment(code, plain, name, before)
    if not span:
        return False
    text = plain[span[0]:span[1]] + "\n" + plain[span[1]:before]
    return bool(re.search(r"(?<![\w$])WindowStyle[\"']?\]?\s*=\s*[\"']?Hidden(?![\w])", text, re.I)
                or re.search(r"(?<![\w$])NoNewWindow[\"']?\]?\s*=\s*\$true(?![\w])", text, re.I))


def start_is_hidden(code, plain, a, end):
    """True when the Start-Process statement at a has -WindowStyle Hidden or -NoNewWindow, or splats a hashtable that
    sets one of them. A parameter name may be any unique prefix, as PowerShell reads it: -Wi... is WindowStyle (-Wa is
    Wait, -Wo is WorkingDirectory). A backtick-newline may stand between a parameter and its value."""
    for m in re.finditer(r"(?<![\w$])-([A-Za-z]+)", code[a:end]):
        name = m.group(1).lower()
        if len(name) >= 2 and "nonewwindow".startswith(name):
            return True
        if len(name) >= 2 and "windowstyle".startswith(name):
            tail = plain[a + m.end():end]
            # One blank or backtick-newline at least, then more of either. Each blank run has one owner, so a long
            # run of tabs backtracks in linear time.
            value = re.match(r"(?:[ \t]*:[ \t]*|(?=[ \t`])[ \t]*(?:`[ \t]*\n[ \t]*)*)[\"']?(\w+)", tail)
            if value and value.group(1).lower() == "hidden":
                return True
    for m in re.finditer(r"(?<![\w$@])@(\w+)", code[a:end]):
        if splat_is_hidden(code, plain, m.group(1), a):
            return True
    return False


def alias_candidates(code, aliases):
    """Offsets of the Start-Process aliases (start, saps) that stand where a command stands, and of `cmd ... start`."""
    found = []
    if aliases:
        for m in PS_ALIAS.finditer(code):
            k = m.start() - 1
            while k >= 0 and code[k] in " \t":
                k -= 1
            standing = k < 0 or code[k] == "\n" or code[k] in ALIAS_PREVIOUS
            after = re.match(r"[ \t]*(=(?!=)|\.|:)", code[m.end():])
            if standing and not after:
                found.append((m.start(), "alias"))
    for m in PS_CMD.finditer(code):
        found.append((m.start(), "cmd"))
    return found


def ps_statements(text, aliases=True):
    """Return [(offset, end, reason, opted_in)] for each start in the PowerShell text that shows a window. offset and
    end bound the start's statement in the text; opted_in says a PowerShell comment on a line of the statement holds
    `nowindow: <reason>`. aliases: also read `start` and `saps` as Start-Process (off for a Python string, where
    the word `start` is as likely prose)."""
    text = normalize(text)
    if not HOT_WORDS.search(text):
        return []
    code, plain, comments = lex_ps(text)
    lines = Lines(text)
    opt_lines = {lines.of(off) for off, body in comments if comment_opts_in(body)}
    candidates = [(m.start(), m.group(1).lower()) for m in PS_COMMAND.finditer(code)] + alias_candidates(code, aliases)
    hits = []
    for a, word in sorted(candidates):
        end = statement_end(code, a)
        statement = plain[a:end]
        if word in ("start-process", "alias"):
            reason = REASON_START if not start_is_hidden(code, plain, a, end) else None
        elif word == "cmd":
            m = CMD_START.match(statement)
            reason = REASON_CMD_START if m and not cmd_start_is_hidden(statement[m.end():]) else None
        else:
            creates = (re.search(r"Win32_Process(?![\w])", statement, re.I)
                       and re.search(r"-(?:Method\w*|Name)\s*:?\s*[\"']?Create(?![\w])", statement, re.I))
            if word == "invoke-cimmethod":
                reason = REASON_CIM if creates and not cim_is_hidden(code, plain, a, end) else None
            else:
                reason = REASON_WMI if creates and not wmi_is_hidden(code, plain, a, end) else None
        if reason:
            opted = any(lines.of(a) <= ln <= lines.of(max(a, end - 1)) for ln in opt_lines)
            hits.append((a, end, reason, opted))
    return hits


def ps_scan(text):
    """Return [(line, reason)] for each start in the PowerShell text that shows a window and has no opt-in."""
    lines = Lines(normalize(text))
    return [(lines.of(a), reason) for a, _, reason, opted in ps_statements(text) if not opted]


# ---------------------------------------------------------------------------------------------------------------
# VBA

def vba_logical_lines(text):
    """Return [(first_row, masked_code, comments, last_row)] for each logical line of VBA source. A line that ends in
    ` _` joins the next. A quote inside a string, with `""` as an escaped quote, is no comment mark; `Rem` opens a
    comment at the start of a statement. comments is [(row, text)]."""
    result, parts, comments, first = [], [], [], 0
    rows = text.split("\n")
    for row, line in enumerate(rows, 1):
        masked, comment, i, n = [], None, 0, len(line)
        while i < n:
            c = line[i]
            if c == '"':
                j = i + 1
                while j < n:
                    if line[j] == '"':
                        if j + 1 < n and line[j + 1] == '"':
                            j += 2
                            continue
                        break
                    j += 1
                end = min(j + 1, n)
                masked.append(MASK * (end - i))
                i = end
            elif c == "'":
                comment = line[i + 1:]
                break
            else:
                masked.append(c)
                i += 1
        code = "".join(masked)
        rem = re.match(r"\s*Rem(?:\s|$)", code, re.I)
        if rem and not parts:
            comment, code = line[rem.end():], ""
        if not parts:
            first = row
        parts.append(code.rstrip())
        if comment is not None:
            comments.append((row, comment))
        if re.search(r"(?<=\s)_$", code.rstrip()) and row < len(rows):
            parts[-1] = parts[-1][:-1]
            continue
        result.append((first, " ".join(parts), comments, row))
        parts, comments = [], []
    if parts:
        result.append((first, " ".join(parts), comments, len(rows)))
    return result


def split_arguments(masked):
    """Split at the commas outside brackets."""
    args, depth, cur = [], 0, []
    for c in masked:
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
        if c == "," and depth == 0:
            args.append("".join(cur))
            cur = []
        else:
            cur.append(c)
    args.append("".join(cur))
    return args


def shell_arguments(masked, m):
    """The argument texts of the Shell at match m (call or statement form), or None when it is not a call."""
    before = re.findall(r"[A-Za-z_]\w*", masked[:m.start()])
    if before and before[-1].lower() in SHELL_NOT_CALL_AFTER and not masked[:m.start()].rstrip().endswith((":", "=")):
        return None
    k = m.end()
    while k < len(masked) and masked[k] in " \t":
        k += 1
    if k < len(masked) and masked[k] == "(":
        depth, j = 0, k
        while j < len(masked):
            if masked[j] == "(":
                depth += 1
            elif masked[j] == ")":
                depth -= 1
                if depth == 0:
                    break
            j += 1
        return split_arguments(masked[k + 1:j])
    at_start = re.search(r"(?:^|:|\bThen|\bElse)\s*$", masked[:m.start()], re.I)
    if at_start and k < len(masked) and (masked[k] == MASK or masked[k].isalpha()):
        return split_arguments(re.split(r":", masked[k:])[0])
    return None


def vba_style_is_hidden(args):
    """True when the window-style argument of the call is vbHide or 0."""
    named = [a for a in args if re.match(r"\s*WindowStyle\s*:=", a, re.I)]
    if named:
        style = re.sub(r"^\s*WindowStyle\s*:=", "", named[0], flags=re.I)
    elif len(args) > 1 and ":=" not in args[1]:
        style = args[1]
    else:
        return False
    return bool(re.fullmatch(r"\s*(?:vbAppWinStyle\.)?(?:vbHide|0)\s*", style, re.I))


def vba_scan(text):
    """Return [(line, reason)] for each Shell that shows a window and has no opt-in."""
    hits = []
    for first, masked, comments, _last in vba_logical_lines(normalize(text)):
        for m in SHELL_WORD.finditer(masked):
            args = shell_arguments(masked, m)
            if args is None or vba_style_is_hidden(args):
                continue
            if any(comment_opts_in(body) for _, body in comments):
                continue
            hits.append((first, REASON_SHELL))
    return hits


# ---------------------------------------------------------------------------------------------------------------
# PowerShell text inside a Python file

FSTRING_STARTS = {getattr(tokenize, name) for name in ("FSTRING_START", "TSTRING_START") if hasattr(tokenize, name)}
FSTRING_MIDDLES = {getattr(tokenize, name) for name in ("FSTRING_MIDDLE", "TSTRING_MIDDLE") if hasattr(tokenize, name)}
FSTRING_ENDS = {getattr(tokenize, name) for name in ("FSTRING_END", "TSTRING_END") if hasattr(tokenize, name)}
BLOCK_BREAKS = {tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT}
SIMPLE_ESCAPES = {c: ast.literal_eval('"\\' + c + '"') for c in "ntr\\'\""}  # the escapes this reader decodes, as Python reads them


def unescape(body):
    return re.sub(r"\\(.)", lambda m: SIMPLE_ESCAPES.get(m.group(1), m.group(0)), body, flags=re.S)


def literal_value(token_text):
    """The value of a plain string token, or its source body when Python will not evaluate it."""
    try:
        value = ast.literal_eval(token_text)
        return value if isinstance(value, str) else None
    except (ValueError, SyntaxError):
        m = re.match(r"([A-Za-z]*)('''|\"\"\"|'|\")(.*)\2$", token_text, re.S)
        return m.group(3) if m else token_text


def source_rows(token_text, srow, value):
    """The source row of each character of a plain string token's value, or None when the token holds an escape this
    reader does not decode or its decoding is not `value`. A backslash-newline joins two source rows into one line of
    the value, so counting the newlines of the value would put every later line one row too high."""
    m = re.match(r"([A-Za-z]*)('''|\"\"\"|'|\")(.*)\2$", token_text, re.S)
    if not m or value is None:
        return None
    raw, row, rows, out, i = m.group(3), srow, [], [], 0
    raw_string = "r" in m.group(1).lower()
    while i < len(raw):
        c = raw[i]
        if c == "\\" and not raw_string and i + 1 < len(raw):
            d = raw[i + 1]
            if d == "\n":
                row, i = row + 1, i + 2
                continue
            if d not in SIMPLE_ESCAPES:
                return None
            out.append(SIMPLE_ESCAPES[d])
            rows.append(row)
            i += 2
            continue
        out.append(c)
        rows.append(row)
        if c == "\n":
            row += 1
        i += 1
    return rows if "".join(out) == value else None


def python_strings(text):
    """Return (units, calls_powershell, comment_lines).

    units: [(members, bare)], one per run of adjacent string literals with only comments or line breaks between them.
    A run is bare when it is a whole statement, as a docstring is. members is [(value, srow, erow, rows)], rows the
    source row of each character of value, or None for an f-string.
    Uses the tokenizer, so a comment mark inside a string and a quote inside a comment are read right. An f-string
    field is a FIELD_MARK."""
    items = []                 # ("str", value, srow, erow) or ("tok", type)
    comment_lines = {}         # row -> comment text
    frames = []                # open f-strings: [parts, expression depth, srow, raw]
    for tok in tokenize.generate_tokens(io.StringIO(text).readline):
        kind, s, (sr, _), (er, _) = tok.type, tok.string, tok.start, tok.end
        if kind == tokenize.COMMENT:
            comment_lines[sr] = s.lstrip("#")
            continue
        if kind == tokenize.NL:
            continue
        if kind in FSTRING_STARTS:
            frames.append([[], 0, sr, "r" in s.lower()])
            continue
        if frames:
            frame = frames[-1]
            if kind in FSTRING_ENDS:
                frames.pop()
                if frames and frames[-1][1] > 0:
                    continue             # a string inside a field is code, not a text
                if frames:
                    frames[-1][0].append("".join(frame[0]))
                    continue
                items.append(("str", "".join(frame[0]), frame[2], er, None))
            elif kind in FSTRING_MIDDLES:
                if frame[1] == 0:
                    frame[0].append(s if frame[3] else unescape(s))
            elif kind == tokenize.OP and s == "{":
                if frame[1] == 0:
                    frame[0].append(FIELD_MARK)
                frame[1] += 1
            elif kind == tokenize.OP and s == "}":
                frame[1] -= 1
            continue
        if kind == tokenize.STRING:
            if re.match(r"[A-Za-z]*[bB][A-Za-z]*['\"]", s):
                items.append(("tok", tokenize.OP))     # bytes: not text
                continue
            value = literal_value(s)
            rows = None
            if re.match(r"[A-Za-z]*[fF][A-Za-z]*['\"]", s):
                value = re.sub(r"\{\{|\}\}|\{[^{}]*\}", lambda m: m.group(0)[0] if m.group(0) in ("{{", "}}") else FIELD_MARK,
                               re.match(r"[A-Za-z]*(?:'''|\"\"\"|'|\")(.*)(?:'''|\"\"\"|'|\")$", s, re.S).group(1))
            elif er > sr:
                rows = source_rows(s, sr, value)
            items.append(("str", value if value is not None else "", sr, er, rows))
            continue
        items.append(("tok", kind))
    units, calls = [], False
    i, n = 0, len(items)
    while i < n:
        if items[i][0] != "str":
            i += 1
            continue
        j = i
        while j < n and items[j][0] == "str":
            j += 1
        before = items[i - 1][1] if i > 0 else tokenize.NEWLINE
        after = items[j][1] if j < n else tokenize.NEWLINE
        bare = before in BLOCK_BREAKS and after in (tokenize.NEWLINE, tokenize.ENDMARKER)
        members = [item[1:] for item in items[i:j]]
        units.append((members, bare))
        if not bare and any(PS_PROGRAM.match(v.strip()) for v, *_ in members):
            calls = True
        i = j
    return units, calls, comment_lines


def pytext_scan(text):
    """Return [(line, reason)] for each start in a string handed to powershell by this file. Raises tokenize.TokenError,
    SyntaxError or IndentationError on a text Python cannot tokenize."""
    text = normalize(text)
    # No start word, no start: this return comes before tokenizing, so a .py that Python cannot tokenize and that holds no start
    # word reads clean (it cannot hide a start). One that holds a start word and cannot be tokenized raises, and reads UNKNOWN.
    if not HOT_WORDS.search(text):
        return []
    units, calls, comment_lines = python_strings(text)
    if not calls:
        return []
    hits = []
    opt_rows = {row for row, body in comment_lines.items() if comment_opts_in(body)}
    for members, bare in units:
        if bare:
            continue
        joined, rows = "", []           # rows: the source row of each character of joined
        for value, sr, er, member_rows in members:
            if member_rows is None:
                member_rows, row = [], sr
                for c in value:
                    member_rows.append(row)
                    if er > sr and c == "\n":
                        row += 1
            rows.extend(member_rows)
            joined += value
        for offset, end, reason, opted in ps_statements(joined, aliases=False):
            first, last = rows[offset], rows[max(offset, end - 1)]
            if opted or any(first <= r <= last for r in opt_rows):
                continue
            hits.append((first, reason))
    return hits


def text_kind(rel):
    """"ps", "vba", "py" or None: which text scan reads the file, by its extension."""
    suffix = os.path.splitext(rel)[1].lower()
    if suffix in PS_EXTENSIONS:
        return "ps"
    if suffix in VBA_EXTENSIONS:
        return "vba"
    if suffix in PY_EXTENSIONS:
        return "py"
    return None


def text_scan(kind, raw, rel):
    """[(line, reason)] of the ps, vba or Python-string scan on raw bytes. Raises Unreadable."""
    text = raw.decode("utf-8-sig", errors="replace")
    try:
        if kind == "ps":
            return ps_scan(text)
        if kind == "vba":
            return vba_scan(text)
        return pytext_scan(text)
    except (tokenize.TokenError, SyntaxError, IndentationError) as e:
        raise Unreadable("%s (%s)" % (rel, type(e).__name__))


def scan_repo(root=ROOT, scope="settings"):
    """Return (scanned, found, unknown): files read, {rel: [(line, reason)]}, and read failures. Raises ValueError for a scope not
    in SCOPES, and OSError or CalledProcessError when git cannot list root."""
    if scope not in SCOPES:
        raise ValueError("scope must be one of %s" % ", ".join(SCOPES))

    def head(rel):
        with open(os.path.join(root, rel), "rb") as f:
            return f.read(200)
    listed = _nowindow.run(["git", "ls-files", "-z"], cwd=root, capture_output=True, check=True).stdout
    scanned, found, unknown = [], {}, []
    for rel in listed.decode("utf-8", errors="replace").split("\0"):
        if not rel:
            continue
        try:  # a read that fails is that file's unknown, named as such, not a failure of the git listing
            product = product_kind(rel, head) if scope == "settings" else None
            text = text_kind(rel)
            if text == "py" and scope == "settings" and (is_test(rel.rsplit("/", 1)[-1]) or in_test_folder(rel)
                                                      or is_mutation_test(rel)):
                text = None
            if product is None and text is None:
                continue
            with open(os.path.join(root, rel), "rb") as f:
                src = f.read()
        except OSError as e:
            unknown.append("UNKNOWN %s: %s" % (rel, e))
            continue
        scanned.append(rel)
        hits = []
        if product:
            got, err = (py_scan if product == "py" else js_scan)(rel, src)
            if err:
                unknown.append(err)
                continue
            hits += got
        if text:
            try:
                hits += text_scan(text, src, rel)
            except Unreadable as e:
                unknown.append("UNKNOWN %s: %s" % (rel, e))
                continue
        if hits:
            found[rel] = sorted(set(hits))
    return scanned, found, unknown


def report(found):
    per_dir, per_file = {}, []
    for rel, hits in found.items():
        top = rel.split("/", 1)[0]
        per_dir[top] = per_dir.get(top, 0) + len(hits)
        per_file.append((len(hits), rel))
    lines = ["%d offending call sites in %d files" % (sum(per_dir.values()), len(found)), "per directory:"]
    lines += ["  %-12s %4d" % (d, c) for d, c in sorted(per_dir.items(), key=lambda kv: (-kv[1], kv[0]))]
    lines.append("per file, most first:")
    lines += ["  %4d  %s" % (c, rel) for c, rel in sorted(per_file, key=lambda x: (-x[0], x[1]))]
    lines.append("each offence:")
    for rel in sorted(found):
        lines += ["  %s:%d: %s" % (rel, line, text) for line, text in found[rel]]
    return "\n".join(lines)



USAGE = "usage: check_no_window_spawn.py [--root DIR] [--scope child|settings]"


def main(args):
    root, scope, args = ROOT, "settings", list(args)
    while args:
        word = args.pop(0)
        if word == "--root" and args:
            root = args.pop(0)
        elif word == "--scope" and args and args[0] in SCOPES:
            scope = args.pop(0)
        else:
            print("check_no_window_spawn: UNKNOWN: " + USAGE)
            return 2
    try:
        scanned, found, unknown = scan_repo(root, scope)
    except (subprocess.CalledProcessError, OSError) as why:
        print("check_no_window_spawn: UNKNOWN: git could not list %s: %s" % (root, why))
        return 2
    if found:
        lines = report(found).split("\n")
        print("\n".join(["check_no_window_spawn: FAIL: " + lines[0]] + lines[1:] + unknown))
        return 1
    if unknown:
        print("\n".join(["check_no_window_spawn: UNKNOWN: %d files could not be read" % len(unknown)] + unknown))
        return 2
    if not scanned and scope == "settings":
        print("check_no_window_spawn: UNKNOWN: no product file found under %s" % root)
        return 2
    print("check_no_window_spawn: PASS: %d files read, none starts a console window" % len(scanned))
    return 0


if __name__ == "__main__":
    try:
        import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
        utf8_streams.force_utf8_streams()
    except ImportError:  # a tree with no hooks/ (actions/hidden-starts)
        pass
    sys.exit(main(sys.argv[1:]))
