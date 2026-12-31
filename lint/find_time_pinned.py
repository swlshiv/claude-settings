#!/usr/bin/env python3
"""List the tests and check tools whose verdict depends on wall-clock speed. Read-only. Standard library only.

    python3 lint/find_time_pinned.py <root> [--json] [--check [--base REF]]

Decision test-strategy-reset, point 2: no test or check tool waits on a fixed sleep or a wall-clock bound.
This tool lists the ones that do. It fixes none, and it writes nothing. Each finding has one category:
- sleep: a real wait in a test file or a check tool. Not a poll interval: a `sleep` in a Python loop that has both a
  condition and a cap is a wait-cap. A condition is a while-test term other than a bare `True` and a
  clock comparison, or an `if` in the body that returns or breaks and tests something
  other than a clock. A cap is a clock compared in the while test or in such an `if`, or, when the while
  test holds the condition, in an `if` that only raises or fails, or
  `range(<literal>)` in a `for`. A bare sleep, `while True` with no exit, a condition with no cap, a cap
  with no condition and a sleep after the loop stay sleep.
- elapsed-assert: an assert that reads a wall-clock reading or a difference of two. See "No fixed wait" below. Also
  a fixed upper bound on a value named for milliseconds (`ms`, `*_ms`, `*Ms`) in Python and Swift (in Python
  unless the value is a written number or a field of an imported or literal settings object), and in Python a
  clock put in place of `time.time`, `time.monotonic` or `time.perf_counter` that adds to the real one.
- test-cap: a per-test or per-suite time limit.
- wait-cap: a fixed time bound on a wait for a condition or a child process, or the poll interval of such
  a capped wait loop (a hang guard).
  Kept apart because it may be fine. The plan decides case by case. A JS do-while or Swift repeat-while whose
  closing test compares a clock is one, on the line of its `while`; so is a `while` or `for` whose head test
  compares a clock with the file's own number. `--json` marks `own_bound` on a wait-cap whose bound is a number
  the file writes (a literal, a name, class constant or parameter default bound to one, or a clock plus one). A
  shared bound, a poll interval, a runner config's limit and `UIWait.swift` are not marked. Two Swift shapes are
  wait-caps too. A timer, `asyncAfter(deadline: .now() + N)`, whose callback only fails a waiter (XCTFail and the like,
  `resume(throwing:)`, or a call passed `false` alone). And an upper bound on a time read through `min`: a name set
  from `min(...)` of a clock difference, or from a function of the file that reads a clock difference and returns a
  `.min()`. The second is on the assert's line and is always `own_bound`, its budget shared or not.
- ui-wait: a UI wait whose bound is not exactly `UIWait.hang`, the one shared hang bound. `waitForExistence(timeout:)`
  and `waitForNonExistence(timeout:)` are UI waits in any Swift file. `wait(for:timeout:)`, `XCTWaiter().wait` and
  `fulfillment(of:timeout:)` are UI waits in a file whose code names `XCUI...` or that lies under a folder whose name
  ends `UITests`, else wait-cap. A bound that is a parameter of the enclosing `func` or `init` whose default is `UIWait.hang`
  alone is none. A ui-wait is not listed as wait-cap. The file UIWait.swift holds none. `--check` does not fail on it.
- retry: a rerun of a failed test (decision test-practices, P6). See "Test retries" below.
- fixed-number: a number written in code, outside the tests, that is neither an outsider's limit nor the owner's
  (decision outsider-fixed-numbers). Only `--check --base REF` reads it. See "Fixed numbers" below.

Scanned: test files, shell tests and check tools. Of test files, Python is `test_*.py`, `*_test.py`, `conftest.py` or any `.py` under a
`tests` or `test` folder. JS and TS (`.js .mjs .cjs .jsx .ts .tsx .mts .cts`) is a `.test.` or
`.spec.` name, a `test_` or `test-` name, or any file under `__tests__`, `tests` or `test`. Swift is
`*Tests.swift`, `*Test.swift` or any file under a folder whose name ends `Tests`. A shell test is a `.sh`,
`.bash` or `.zsh` file named `test_*`, `*_test` or `*-selftest`, or under a `tests` or `test` folder. A check tool is a
script whose base name, split at `-`, `_` and `.`, holds a word of CHECK_WORDS: a `.py`, shell, JS or TS file, or a file
with no extension whose `#!` line names python, sh, bash, zsh or node. Top-level docs/, a vendor/ or node_modules/
folder at any depth, `*.min.js` and the paths in SKIP of check_retired_names.py hold no check tool. Blind spot, by design: PowerShell and YAML are never read, so a sleep there is not listed.

A `sleep` child process is a sleep: in Python, a call other than `Popen` or an assert whose first argument is a list
or tuple that starts with "sleep", or a `sleep` command in a string or f-string handed to `os.system` or with
`shell=True`; in JS, such a string
in `execSync`, or "sleep" as the program of `spawnSync` or `execFileSync`.

Shell: a `sleep` with an argument, in command position, not ended by `&` and in no `( )` or `{ }` group ended by `&`.
It is a wait-cap in a `while`, `until` or
`for` loop with both a condition (a test that is no counter or clock comparison) and a cap (such a comparison, or a
`for` over literal words or a literal range). An `exit` or `return` after `||` with no status or `$?` hands an error
on, so it is no condition. A `$( )` is read as commands, also inside double quotes. Blind spots: other text inside
quotes, and text inside backticks and here-documents, is never read as commands, and a loop around a `$( )` does not
reach a sleep inside it.

No fixed wait. These shapes are not listed as sleep or elapsed-assert. A wait-cap stays a wait-cap or a ui-wait.
- Virtual clock. JS and TS: a `sleep(` or `setTimeout` between an `installClock()` that runs outside every function and
  the next such `uninstallClock()`, or anywhere in the block of a `beforeEach` that calls `installClock`. Python:
  `asyncio.sleep` in a file that makes a virtual event loop (a class on an `...EventLoop` whose `time()` returns a stored
  number), also a loop class imported from a module file beside the test file. A file that also calls `asyncio.run` keeps
  its sleeps. So does a sleep in an `IsolatedAsyncioTestCase` class or under `pytest.mark.asyncio`: each runs on a loop
  of its own.
- Capped poll in JS, TS and Swift: the Python rule. The innermost loop around the sleep has a condition and a cap.
  Beyond the Python rule: a loop with no test (`for (;;)`, `while true`) that returns or breaks on its condition is
  capped by an `if` that throws or fails at a clock; in Swift, a `for` over any range is capped, and so is `tries < 20`
  beside another term of the while test when the body adds to `tries`; a function of the same Swift file that returns
  one number that is a duration reads a clock.
- A timer is a cap only when failing is all it does, else its wait is a sleep. A raced arm (below) is the exception.
- A Swift alarm task beside a loop (`let t = Task { ... }`, cancelled by a `defer`, never awaited): its sleep is a
  wait-cap when each statement after it fails the case (`XCTFail`, `Issue.record`, `throw`, `resume(throwing:)`) or
  sets the flag or deadline that ends the loop. An `if`, `guard` or `do` holds to the same rule.
- A JS `setTimeout` is a wait-cap when each statement of its callback rejects the promise, throws, calls `fail` or
  `assert.fail`, or ends the process with an error; clearing a timer or a listener beside that is allowed. In a
  `new Promise`, a listener must also resolve it.
- A cap raced against the work, JS and TS: a `new Promise` timer arm of `Promise.race([...])` beside an arm that is work
  is a wait-cap.
- Exact equality on data (`assertEqual`, `==`, `toBe`, `assert.equal`, `XCTAssertEqual` with no `accuracy:`): a value
  check, unless it compares a difference of two clock readings or a name that holds one, or an ordering compare that
  reads a clock. In JS and Swift a name filled
  from a clock that holds no date (`process.hrtime`, `performance.now`, `systemUptime`) stays listed too.
- Swift `.timeIntervalSince` between two dates neither of which reads a clock (`Date()`, `.now`, a name that holds one).
- A floor: an assert that elapsed time is at least a bound. Load only lengthens it (decision test-practices P5). A
  ceiling beside it, or a negated floor, stays listed. In Python also `r.end >= epoch`, where `r` comes from a call
  that was handed the instant `epoch`, or a value bound with it.
- A time stamp: in Python, `time.time() - age` where a call in the file passes `age` a fixed number
  and none passes it a clock reading.
- A bracket: `before <= stamp <= after` (in JS and Swift `a <= s && s <= b`) where both bounds are bare clock readings
  and the stamp reads no clock. A Python chain may hold offsets that only widen it (`start - 60 <= at <= end + 60`).
  In Python, and in Swift with `XCTAssert...`, two asserts may make one bracket: a lower one on the first of two bare
  readings and an upper one on the second, with offsets that only widen.

A stand-in's own sleep: every `sleep` that this tool lists counts, a stand-in's included, unless its own line carries
`time-pinned-ok: <reason>`. The reason says what ends the stand-in (a kill, a cancel, a virtual clock), or why a longer
or late sleep cannot change the verdict. A stand-in with neither reason is mended to wait on an event. This tool checks
only that the reason is not blank; the reviewer judges it.

Known limits: a wait inside program text that a test runs, such as `python3 -c "..."` or a here-document given to a
shell, is not read. A call that passes its own number to a helper whose bound defaults to `UIWait.hang`, such as
`appears(x, timeout: 5)`, is not seen. A Swift task group that races a timer against the work has no one small pattern, so it stays listed
and takes a keep mark in its repo. A `Promise.race` whose timer is meant to win, such as a test that the work is still
pending, reads as a cap, so its wait is a wait-cap. A Swift date held in a property that no `let` or `var` value fills from a clock, or
appended to a list, is not known to hold a clock, so an interval on it is not listed. Nor is a
Swift duration held in a field of a struct that a helper gives back, or a JS clock that adds to the real one.

Reading code, rule building-scanner-respects-strings: Python goes through `ast`, so a pattern
inside a comment or a string is never a call. This tool runs from `~/.claude/lint` against any
clone with no node install, so JS, TS and Swift cannot use the TypeScript or Swift parsers. Each
language family gets one single-pass masker instead. It returns text of the same length and the
same newlines, with every comment and every string or template body blanked. Patterns then run on
the masked text, so a comment opener inside a string, a multi-line template literal and a lone quote
cannot move a result. The JS masker keeps a stack for `${ ... }` holes (they are code), and treats
a `/` as a regex start by the token before it. A `'` or `"` opens a string only when the string
closes on the same line, so JSX text such as `<p>Don't</p>` stays text. The Swift masker nests
`/* */`, reads multi-line and `#"..."#` raw strings, and blanks an interpolation hole whole.

Blind spots of the patterns: a delay held in a variable (`setTimeout(r, ms)`) is not a literal, so
it is not listed. A clock name is tainted by a `const`/`let`/`var` (JS) or `let`/`var` (Swift)
declaration only, and it holds inside the `{...}` block of that declaration. Python taint stays in its
own function, so a nested def that asserts on a name its outer function tainted is missed. A function
value (an arrow or function expression, a closure, a lambda or def) taints its name only when its
return value reads a clock; a Swift `func` or a JS `function` declaration taints nothing. A clock handed
to a call is an input, which decision test-strategy-reset endorses, so it taints nothing. In an assert
it still counts when it is an operand of `-` or the receiver or argument of `.timeIntervalSince` or
`.duration(to:`: that is a measured duration. An assert's message argument is not read. Clock reads inside a Swift interpolation
hole are masked.

Test retries, read apart from the files above, also from YAML:
- A runner config (a playwright, vitest, jest, wdio or cypress `*.config.*` or `*.conf.*` file, `vitest.workspace.*`,
  a `*config.*` JS file that imports from one, or nextest.toml): `retries` or `retry` set to anything but 0 or false.
- A test file, or a JS file that uses vitest: `retry` in an object that is an argument of `it`, `test` or `describe`,
  also with a type argument (`it<Ctx>`).
- JS that is read and runner configs: `retryTimes(` above 0, and `retries` in a `describe.configure(` call.
  Every other JS and TS file: `jest.retryTimes(` above 0. Python tests: a `pytest.mark.flaky` or `flaky.flaky` mark.
- An .xctestplan: `testRepetitionMode` set to `retryOnFailure`.
- A Python or JS file that is no test, starts a process and names a runner in a list item or an argument: the
  switches below, read from the string items of one list or one call.
- Workflows and actions under .github/, Makefiles, `*.mk`, pytest ini files, package.json and shell scripts, comments
  cut: `-retry-tests-on-failure`, `-test-iterations` above 1 without `-run-tests-until-failure` (that is a stress run),
  `--reruns` above 0, `--retries` above 0 on a line that names playwright, nextest, vitest, jest, mocha or pytest, `--retry`
  above 0 on one that names vitest, and each of the three on a package script that runs tests (`npm run e2e --`). A
  command that downloads or installs is no test, whatever package it names: it is taken out of the line, and the
  rest is judged together. A test command repeated after `||`, and
  the action `nick-fields/retry` round a test command, are retries. Under .github/, the lines of a folded block are one
  command. `addopts` may be a list or run over several lines.
  A shell test's quoted strings and here-documents are fixtures.
A network retry, a rerun of a CI job and a retry in product code are none. Blind spots, left out: a shell loop round a
test, `if ! npm test; then npm test; fi`, `npm test || { ...; npm test; }`, `npm test || (sleep 5 && npm test)`, a switch held in a variable
(`ARGS="--retries=2"`, then `npx playwright test $ARGS`), `gotestsum --rerun-fails`, `NEXTEST_RETRIES`, fastlane `number_of_retries`, `retry:` in a config that imports
only `vite`, `@mark.flaky` from an imported `mark`, a switch inside one longer Python or JS string that is no list
item and no argument, and a runner started through a helper in another file.

Keep marker: a comment on the finding's own line, `# time-pinned-ok: <reason>` (Python, shell) or
`// time-pinned-ok: <reason>` (JS, TS, Swift), keeps that finding out of the listing. It keeps every
category except an elapsed-assert and a retry, which stay listed: a timed test uses a synthetic clock, a flaky
test is mended or deleted, and the marker stands in for neither. The reason must not be blank. A marker on
another line, or marker text inside a string, keeps nothing. It is read from real comments only: Python from tokenizer comment tokens, JS and Swift from
the `//` comment spans the masker blanks (a block comment is not a marker). A kept finding is counted,
never listed.

Paths are relative to <root>. Output is one `<path>:<line>: <category>: <source line>` per finding
(one per line and category), then `UNREAD <path>: <reason>` per file that could not be read, then a
summary. The summary ends `; kept N` when N > 0 findings were kept by the marker. `--json` holds listed
findings only, and its counts leave kept findings out. A file that cannot be read or parsed is unread,
never clean.
Exit 0: nothing listed, nothing unread (kept findings alone leave it 0). Exit 1: findings listed. Exit 2:
the root cannot be read, or nothing listed but some file unread, so the result is unknown.
With `--check` the listing is the same, but the exit is 1 only when a sleep, an elapsed-assert or a retry is listed,
2 when only an unread file remains, and 0 when nothing else is listed: a wait-cap or a test-cap is a hang
guard the owner keeps (item 345), so it never fails the check. Its summary counts hang guards apart and leaves
them out of the time-pinned total and the file count. A ui-wait is a warning: it never fails the check, and the
summaries name `ui-wait` as a count of its own, only when one is listed.
With `--check --base REF` the check fails only on a sleep or an elapsed-assert that sits on a line the branch adds
since its merge base with REF, so the old ones stay until a change touches their line. Each new one prints as the
usual row, then a line that starts with `remedy`; the summary counts the rest as `N old`. This mode reads only the files the branch touches (a whole-tree read took 22 to 30 s on a small diff), so `N old`, the hang guard count and the unread count cover those files alone; the verdict reads only added lines, so it is the same. Added lines come from
check_comment_narration.added_lines, the one home of the diff reader (a moved line is not added). A hang guard is never
listed in this mode. A ref or a diff that cannot be read prints a line that starts with `unknown` and exits 2. An unread
file fails (exit 2) only when the branch touches it. The `.git` folder must be at or above <root>. Limit: a statement
that spans lines counts as added when its first line is added.
Python only: an `.elapsed` attribute in an assert is an elapsed-assert, also inside a helper call under a bound
(`to_ms(r.elapsed) < 100`, `assertLess(to_ms(r.elapsed), 100)`). An exact `==` or `assertEqual` on it is a value
check, so it is not listed. JS and Swift list no `.elapsed` read, only a clock call or a name that holds one.
A file over 8 MiB is not scanned and is listed unread.
Fixed numbers (`--check --base REF` only): the non-test `.py` files and `bin/` Python scripts the branch touches are read through `ast`. A
fixed-number is an added line that binds a number literal (or a sum, product or the like of literals, both arms of a
conditional, or a literal default in an `os.environ.get(...)` or `os.getenv(...)` read, cast or not) to a name of any
case with a time or size word in it (timeout, poll, interval, ttl, age, wait, delay, sleep, limit, cap, max, size, bytes,
lines, tokens, chars, seconds, minutes, hours, days, or a last word s or ms), as a plain, attribute (`self.x`) or local
name or as a function default (`def f(timeout=30)`). It also lists `timeout=<number literal>` passed to a call, and a bare
number as the first argument of `.wait(`, `.settimeout(` or `sleep(`. The number belongs in hooks/limits.json, read as
`limits.limit("<id>")`. A line that reads it so holds no literal, so it passes. A line whose own comment holds
`time-pinned-ok: <reason>` passes (a number that only changes what a person reads). Test files are never judged by this
category. The listing and `--check` without `--base` read no source file, so an old number never fails; a changed line
does. YAML, JSON and shell constants are out of step one. Limit: a number reached through another name or a helper
(`n = 30; timeout = n`) is not read.
The summary and the `--json` counts name `retry` only when one is listed.
Cost: one `git ls-files` (or one folder walk outside a git tree), one read of each scanned file, one first-line
read, once per run, of each file with no extension, and one more read of each file read for a retry, every Python and
JS file among them. It is parsed only when its text holds a retry word, and a script only when it holds a retry switch.
`--base` reads a touched Python check tool once more for fixed numbers. A Python test file that sleeps on the event
loop and calls an imported name also reads that module file beside it. No process starts per file and none stays
running.
"""
import argparse
import ast
import functools
import io
import json
import os
import re
import sys
import tokenize
import warnings
from bisect import bisect_right

sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "hooks"))
import _nowindow  # noqa: E402  the one home of a no-window child start (hooks/_nowindow.py)

MAX_BYTES = 8 * 1024 * 1024
CATEGORIES = ("sleep", "elapsed-assert", "test-cap", "wait-cap")  # the listing's categories; fixed-number (FIXED) is read only under --base
UI_WAIT = "ui-wait"  # listed, and graded by the fixed-wait group; not in CHECK_FAILS, so --check refuses none
CHECK_FAILS = ("sleep", "elapsed-assert", "retry")  # the categories --check fails on, besides an unread file
OWN_CAP = "own-cap"  # a scan's mark on a wait-cap line: its bound is a number the file writes. Never a finding
FIXED = "fixed-number"  # fails only under --check --base, on an added line of a non-test .py file
NEW_FAILS = CHECK_FAILS + (FIXED,)  # the categories --check --base fails on
WALK_SKIP = {".git", "node_modules", ".build", "DerivedData", "venv", ".venv"}
JS_EXTS = (".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx", ".mts", ".cts")
TEXT_MAX = 120
REMEDY = {
    "sleep": "remedy: wait on the event, or inject a fake clock; a real wait needs `time-pinned-ok: <reason>` in a comment on that line",
    "elapsed-assert": "remedy: inject a synthetic clock and assert on it; time-pinned-ok does not keep an elapsed-assert",
    "retry": "remedy: find the cause of the flake, or delete the test with its reason (decision test-practices, P6); time-pinned-ok does not keep a retry",
    UI_WAIT: "remedy: wait with the shared hang bound, `timeout: UIWait.hang`; a check that a thing stays absent waits on an event instead",
    FIXED: "remedy: a time limit on a subprocess goes, and the run stops on a hang with _nowindow.run_until_hang; read an outsider's number from hooks/limits.json with limits.limit(\"<id>\"); a number that only changes what a person reads needs `time-pinned-ok: <reason>` in a comment on that line; any other number goes",
}


# ---- which files are tests -------------------------------------------------------------------------

def kind_of(rel):
    """The language family of a test file, or None for a file this tool never reads."""
    parts = rel.split("/")
    base, folders = parts[-1], parts[:-1]
    if base.endswith(".py"):
        if (base.startswith("test_") or base.endswith("_test.py") or base == "conftest.py"
                or {"tests", "test"} & set(folders)):
            return "python"
    elif base.endswith(JS_EXTS):
        if (".test." in base or ".spec." in base or base.startswith(("test_", "test-"))
                or {"__tests__", "tests", "test"} & set(folders)):
            return "js"
    elif base.endswith(".swift"):
        if base.endswith(("Tests.swift", "Test.swift")) or any(f.endswith("Tests") for f in folders):
            return "swift"
    return None


def source_kind(rel):
    """"python-source" for a non-test .py file or a bin/ file with no extension, which only the fixed-number category reads, else None.
    A bin/ file is judged only when its first line names Python (is_python_script)."""
    if (rel.endswith(".py") or is_bin_script(rel)) and kind_of(rel) is None:
        return "python-source"
    return None


def is_bin_script(rel):
    """A file directly in bin/ with no extension: a Python or a shell script, told apart by is_python_script."""
    return rel.startswith("bin/") and "." not in rel[len("bin/"):] and "/" not in rel[len("bin/"):]


def is_python_script(path):
    """True when the first line is a shebang that names Python. A file that cannot be read is True too, so scan_file reports it unread."""
    try:
        with open(path, "rb") as f:
            first = f.readline(200)
    except OSError:
        return True
    return first.startswith(b"#!") and b"python" in first


def list_files(root):
    """(files, unlisted folders). Tracked files when root is a git tree, else every file outside WALK_SKIP.
    The files are None when git fails. A folder the walk cannot list is returned, never skipped silently."""
    dotgit = os.path.join(root, ".git")
    if os.path.isfile(dotgit) or os.path.exists(os.path.join(dotgit, "HEAD")):  # an empty `.git` folder is no repo
        proc = _nowindow.run(["git", "-C", root, "ls-files", "-z"], capture_output=True)
        if proc.returncode != 0:
            return None, []  # a walk would add untracked files, so the result is unknown
        return sorted(p for p in proc.stdout.decode("utf-8", "replace").split("\0") if p), []
    out, unlisted = [], []

    def note(err):
        unlisted.append({"path": os.path.relpath(err.filename or root, root).replace(os.sep, "/"),
                         "reason": f"cannot be listed: {err.strerror or err}"})

    for dirpath, dirnames, filenames in os.walk(root, onerror=note):
        dirnames[:] = [d for d in dirnames if d not in WALK_SKIP]
        for name in filenames:
            out.append(os.path.relpath(os.path.join(dirpath, name), root).replace(os.sep, "/"))
    return sorted(out), unlisted


# ---- numbers and brackets, shared by the JS and Swift scanners -------------------------------------

_NUM = re.compile(r"(?:0[xX][0-9a-fA-F_]+|0[bB][01_]+|(?:\d[\d_]*\.?[\d_]*|\.\d[\d_]*)(?:[eE][+-]?\d+)?)n?")
_NUMEXPR = re.compile(r"[\d_.\s*+/()-]+")  # 60 * 1000 is a fixed bound as much as 60000 is


def is_num(text, positive=False):
    """True when text is a number literal, or arithmetic on literals only. `positive` demands a value over 0."""
    s = text.strip()
    if not s:
        return False
    if _NUM.fullmatch(s):
        if not positive:
            return True
        try:
            body = s.rstrip("n").replace("_", "")
            return (int(body, 0) if body[:2].lower() in ("0x", "0b") else float(body)) > 0
        except ValueError:
            return False
    return bool(_NUMEXPR.fullmatch(s)) and (not positive or re.search(r"[1-9]", s) is not None)


_BRACKET = re.compile(r"[()\[\]{}]")
_ARG_TOKEN = re.compile(r"[()\[\]{},]")


def find_close(m, i):
    """Index of the bracket that closes the one at m[i], or -1. m is masked, so no string holds a bracket."""
    depth = 0
    for tok in _BRACKET.finditer(m, i):
        depth += 1 if tok.group() in "([{" else -1
        if depth == 0:
            return tok.start()
        if depth < 0:
            return -1
    return -1


def bracket_pairs(m):
    """({open: close}, {open: its top-level commas}) of every bracket of the masked m, paired in one pass as
    find_close pairs them. A reader of many brackets asks this, so an unclosed one is not scanned to the end each time."""
    closes, commas, open_at = {}, {}, []
    for tok in _ARG_TOKEN.finditer(m):
        if tok.group() in "([{":
            open_at.append(tok.start())
        elif open_at:
            if tok.group() == ",":
                commas.setdefault(open_at[-1], []).append(tok.start())
            else:
                closes[open_at.pop()] = tok.start()
    return closes, commas


def split_args(m, a, b):
    """Spans of the top-level arguments in m[a:b]. A trailing comma adds no empty argument."""
    spans, depth, start = [], 0, a
    for tok in _ARG_TOKEN.finditer(m, a, b):
        ch = tok.group()
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif depth == 0:
            spans.append((start, tok.start()))
            start = tok.end()
    spans.append((start, b))
    if len(spans) > 1 and not m[spans[-1][0]:spans[-1][1]].strip():
        spans.pop()
    return spans


_CONTINUES_AFTER = set("+-*/%&|=<>?:.")
_CONTINUES_BEFORE = set(".?:+-*/%&|=<>")


def scan_expr(m, i):
    """End of the expression that starts at m[i]: a `;` or `,` or closing bracket at depth 0, or a newline
    that no operator continues, else the end of text."""
    depth, n, j = 0, len(m), i
    while j < n:
        c = m[j]
        if c in "([{":
            depth += 1
        elif c in ")]}":
            if depth == 0:
                return j
            depth -= 1
        elif depth == 0:
            if c in ";,":
                return j
            if c == "\n":
                k = j - 1
                while k >= i and m[k] in " \t\r":
                    k -= 1
                q = j + 1
                while q < n and m[q] in " \t\r\n":
                    q += 1
                started = k >= i
                if started and m[k] not in _CONTINUES_AFTER and (q >= n or m[q] not in _CONTINUES_BEFORE):
                    return j
        j += 1
    return n


_IDENT = re.compile(r"[A-Za-z_$][\w$]*")
_ANNOT = re.compile(r"\s*(?::[^=;\n]*)?")
_ASSIGN = re.compile(r"\s*=(?![=>])")
_COMMA = re.compile(r"\s*,\s*")


def declarations(m, decl_re):
    """(name, keyword position, initializer start, initializer end) per declarator that `decl_re` introduces."""
    found = []
    for kw in decl_re.finditer(m):
        pos = kw.end()
        while True:
            ident = _IDENT.match(m, pos)
            if not ident:
                break
            p = _ANNOT.match(m, ident.end()).end()
            eq = _ASSIGN.match(m, p)
            if eq:
                end = scan_expr(m, eq.end())
                found.append((ident.group(), kw.start(), eq.end(), end))
                p = end
            nxt = _COMMA.match(m, p)
            if not nxt:
                break
            pos = nxt.end()
    return found


def block_ranges(m, positions):
    """{position: (start, end)} of the innermost `{...}` around each position, or the whole text when none.
    A clock name is only a clock inside the block that declares it, so a short name such as `run` in
    one test never taints the same name in another."""
    tokens = [(t.start(), t.group()) for t in re.finditer(r"[{}]", m)]
    close_of, stack = {}, []
    for pos, ch in tokens:
        if ch == "{":
            stack.append(pos)
        elif stack:
            close_of[stack.pop()] = pos
    ranges, stack, j = {}, [], 0
    for pos in sorted(set(positions)):
        while j < len(tokens) and tokens[j][0] < pos:
            if tokens[j][1] == "{":
                stack.append(tokens[j][0])
            elif stack:
                stack.pop()
            j += 1
        ranges[pos] = (stack[-1] + 1, close_of.get(stack[-1], len(m))) if stack else (0, len(m))
    return ranges


_KEYWORDS = {"if", "while", "for", "switch", "catch", "return", "typeof", "await", "in", "of", "void", "delete",
             "new", "case", "else", "do", "yield", "throw", "guard", "let", "var", "try", "func"}
_PAREN_OR_BRACE = re.compile(r"[()\[\]{}]")


def open_brackets(m, a, p):
    """(bracket, callee or None, position) per bracket still open at p, in a value that starts at a. The
    callee is the called name before a `(`, or "" when a call result is called."""
    stack = []
    for tok in _PAREN_OR_BRACE.finditer(m, a, p):
        ch = tok.group()
        if ch in "([{":
            callee = None
            if ch == "(":
                before = m[max(0, tok.start() - 80):tok.start()].rstrip()
                word = re.search(r"[\w$]+$", before)
                if before.endswith((")", "]")):
                    callee = ""
                elif word and word.group() not in _KEYWORDS:
                    callee = word.group()
            stack.append((ch, callee, tok.start()))
        elif stack:
            stack.pop()
    return stack


_READ = re.compile(r"(?<![\w$.])[A-Za-z_$][\w$]*(?![\w$])")
_DURATION_ARG = re.compile(r"\.\s*(?:timeIntervalSince\s*\(|duration\s*\(\s*to\s*:)\s*$")
_DURATION_MEMBER = re.compile(r"\s*(?:\?\s*)?\.\s*(?:timeIntervalSince(?:Now)?\b|duration\s*\(\s*to\s*:)")
_POSTFIX = re.compile(r"\s*(?:\?\s*)?\.\s*[A-Za-z_$][\w$]*|!(?!=)")
_MINUS_AFTER = re.compile(r"\s*-(?![-=>])")


def find_open(m, i):
    """Index of the bracket that opens the one that closes at m[i], or -1."""
    depth = 0
    for k in range(i, -1, -1):
        c = m[k]
        if c in ")]}":
            depth += 1
        elif c in "([{":
            depth -= 1
            if depth == 0:
                return k
    return -1


def measured(m, s, e):
    """True when the value read at m[s:e] is an operand of a binary `-`, or the receiver or argument of
    `.timeIntervalSince` or `.duration(to:`. That is a measured duration even inside another call's
    arguments, where a bare clock is only an input."""
    if _DURATION_ARG.search(m, max(0, s - 80), s):
        return True
    j = e
    if m[j - 1] in "([":  # a clock pattern that ends inside its own call
        j = find_close(m, j - 1) + 1
        if j == 0:
            return False
    while True:
        if _DURATION_MEMBER.match(m, j):
            return True
        if j < len(m) and m[j] in "([":
            j = find_close(m, j) + 1
            if j == 0:
                return False
            continue
        member = _POSTFIX.match(m, j)
        if not member:
            break
        j = member.end()
    if _MINUS_AFTER.match(m, j):
        return True
    before = m[max(0, s - 80):s].rstrip()
    if not before.endswith("-"):
        return False
    left = before[:-1].rstrip()
    word = re.search(r"[\w$]+$", left)
    return bool(left) and (left[-1] in ")]" or (word is not None and word.group() not in _KEYWORDS))


_FUNCTION_START = re.compile(r"=>|(?<![\w$])function(?![\w$])")


def counts(m, a, s, e, pass_through, durations):
    """True when a clock or tainted name read at m[s:e], in a value that starts at a, is a reading of that
    value. Inside the arguments of a call that is not a pass-through it is an input. With `durations` (an
    asserted value) it still counts as a measured duration, but never inside a function or block handed
    to that call (a wait condition)."""
    stack = open_brackets(m, a, s)
    foreign = [k for k, (ch, callee, pos) in enumerate(stack) if callee is not None and callee not in pass_through]
    if not foreign:
        return True
    if not durations:
        return False
    inner = foreign[-1]
    if any(ch == "{" for ch, callee, pos in stack[inner + 1:]) or _FUNCTION_START.search(m, stack[inner][2], s):
        return False
    return measured(m, s, e)


def reads_clock(m, a, b, clock_re, tainted, pass_through, durations):
    """True when the value m[a:b] reads a clock or a name inside the block of a tainted declaration of it.
    An object key or a call label (`at:` after `{`, `,` or `(`) is not a read. A clock handed to a call that
    is not a pass-through is an injected input, which decision test-strategy-reset endorses. With
    `durations`, a measured duration in such a call's arguments still counts (see `counts`)."""
    if any(counts(m, a, hit.start(), hit.end(), pass_through, durations) for hit in clock_re.finditer(m, a, b)):
        return True
    for hit in _READ.finditer(m, a, b):
        for scope_start, scope_end, decl_pos in tainted.get(hit.group(), ()):
            if scope_start <= hit.start() < scope_end and decl_pos < hit.start():
                label = m[hit.end():b].lstrip().startswith(":") and m[a:hit.start()].rstrip()[-1:] in ("{", ",", "(")
                if not label and counts(m, a, hit.start(), hit.end(), pass_through, durations):
                    return True
    return False


def clock_taint(m, decl_re, clock_re, pass_through, function_returns):
    """{name: [(block start, block end, declaration position)]} for names whose value reads a clock or a
    tainted name, repeated until nothing changes. For a function value, the value is what it returns."""
    decls = declarations(m, decl_re)
    ranges = block_ranges(m, [d[1] for d in decls])
    values = []
    for name, pos, start, end in decls:
        returned = function_returns(m, start, end)
        values.append([(start, end)] if returned is None else returned)
    tainted, done, changed = {}, set(), True
    while changed:
        changed = False
        for idx, (name, pos, start, end) in enumerate(decls):
            if idx not in done and any(reads_clock(m, a, b, clock_re, tainted, pass_through, False)
                                       for a, b in values[idx]):
                tainted.setdefault(name, []).append(ranges[pos] + (pos,))
                done.add(idx)
                changed = True
    return tainted


_RETURN = re.compile(r"(?<![\w$.])return(?![\w$])")


def block_returns(m, open_idx, opens_function):
    """Spans of the values that the `return`s of the block at m[open_idx] give back, leaving out each
    `return` of a function nested inside it."""
    close = find_close(m, open_idx)
    if close < 0:
        return []
    spans = []
    for r in _RETURN.finditer(m, open_idx + 1, close):
        stack = []
        for tok in re.compile(r"[{}]").finditer(m, open_idx + 1, r.start()):
            if tok.group() == "{":
                stack.append(tok.start())
            elif stack:
                stack.pop()
        if not any(opens_function(m, o) for o in stack):
            spans.append((r.end(), scan_expr(m, r.end())))
    return spans


# ---- shapes that JS, TS and Swift share: conditions, durations, capped loops -------------------------

_COND_TOKEN = re.compile(r"[()\[\]{}]|&&|\|\||,")
_COMPARE = re.compile(r"=>|->|<<|>>>|>>|===|!==|==|!=|<=|>=|<|>|[()\[\]{}]")
_LITERAL_CAP = re.compile(r"\s*(?:[A-Za-z_$][\w$]*\s*<=?\s*\d[\d_]*|\d[\d_]*\s*>=?\s*[A-Za-z_$][\w$]*)\s*")
_ERROR_NAME = re.compile(r"fail|error|abort|(^|_)err($|_)")
_CONSTANT = re.compile(r"[A-Z][A-Z0-9_]*")
_SINCE = re.compile(r"\.\s*timeIntervalSince(Now)?\b|\.\s*duration\s*\(\s*to\s*:|\bclock\s*\.\s*measure\b")
_MINUS = re.compile(r"-")
_DOT_NOW = re.compile(r"\.\s*now\b")
_OFFSET = re.compile(r"[-+]|addingTimeInterval|advanced\s*\(")
_MONOTONIC = re.compile(r"process\s*\.\s*hrtime|performance\s*\.\s*now|\.\s*systemUptime|mach_absolute_time|DispatchTime\s*\.\s*now")


def last_before(m, i):
    """The index of the last character before i that is no space, or -1. It copies no text."""
    i -= 1
    while i >= 0 and m[i].isspace():
        i -= 1
    return i


def trimmed(m, a, b):
    while a < b and m[a].isspace():
        a += 1
    while b > a and m[b - 1].isspace():
        b -= 1
    return a, b


def split_top(m, a, b, separators):
    """Spans of m[a:b] split at the separators that sit inside no bracket."""
    spans, depth, start = [], 0, a
    for tok in _COND_TOKEN.finditer(m, a, b):
        ch = tok.group()
        if ch in ("(", "[", "{"):
            depth += 1
        elif ch in (")", "]", "}"):
            depth -= 1
        elif depth == 0 and ch in separators:
            spans.append((start, tok.start()))
            start = tok.end()
    spans.append((start, b))
    return spans


def unwrap(m, a, b):
    """(start, end, negated) of a condition without its `!`s and outer parentheses."""
    negated = False
    while True:
        a, b = trimmed(m, a, b)
        if m.startswith("!", a) and not m.startswith("!=", a):
            a, negated = a + 1, not negated
        elif a < b and m[a] == "(" and find_close(m, a) == b - 1:
            a, b = a + 1, b - 1
        else:
            return a, b, negated


def comparisons(m, a, b):
    """(position, operator) of each comparison in m[a:b] that sits inside no bracket."""
    found, depth = [], 0
    for tok in _COMPARE.finditer(m, a, b):
        op = tok.group()
        if op in "([{":
            depth += 1
        elif op in ")]}":
            depth -= 1
        elif depth == 0 and op not in ("=>", "->", "<<", ">>", ">>>"):
            found.append((tok.start(), op))
    return found


class Lang:
    """The clock reads of one masked JS or Swift text: what reads a clock, and what holds a duration. `helper_re`
    matches a call of a function of the file that returns a duration as one number."""

    def __init__(self, m, decl_re, clock_re, pass_through, function_returns, helper_re=None):
        self.m, self.clock_re, self.pass_through, self.helper_re = m, clock_re, pass_through, helper_re
        self.tainted = clock_taint(m, decl_re, clock_re, pass_through, function_returns)
        self.durations, self.later = {}, {}
        self.readings = {}  # names filled straight from a clock that holds no date: an exact check of one is no data check
        decls = declarations(m, decl_re) if clock_re.search(m) else []
        ranges = block_ranges(m, [d[1] for d in decls])
        returns = [function_returns(m, start, end) for _, _, start, end in decls]
        changed, done = True, set()
        while changed:
            changed = False
            for index, (name, pos, start, end) in enumerate(decls):
                if index in done:
                    continue
                values = [(start, end)] if returns[index] is None else returns[index]
                if ranges[pos] + (pos,) not in self.readings.get(name, ()) and any(_MONOTONIC.search(m, a, b) for a, b in values):
                    self.readings.setdefault(name, []).append(ranges[pos] + (pos,))
                kinds = [self.duration(a, b) for a, b in values]
                if any(kinds):
                    scope = ranges[pos] + (pos,)
                    self.durations.setdefault(name, []).append(scope)
                    if "other" not in kinds:
                        self.later.setdefault(name, []).append(scope)
                    done.add(index)
                    changed = True

    def reads(self, a, b):
        return reads_clock(self.m, a, b, self.clock_re, self.tainted, self.pass_through, True)

    def names_in(self, names, a, b):
        for hit in _READ.finditer(self.m, a, b):
            if any(s <= hit.start() < e and pos < hit.start() for s, e, pos in names.get(hit.group(), ())):
                return True
        return False

    def operand(self, i, step):
        """The span of the operand next to the `-` at i, read back (step -1) or forward (step 1)."""
        m, depth, j, seen = self.m, 0, i + step, False
        opening, closing = ("([{", ")]}") if step > 0 else (")]}", "([{")
        while 0 <= j < len(m):
            c = m[j]
            if c in opening:
                depth += 1
            elif c in closing:
                if depth == 0:
                    break
                depth -= 1
            elif depth == 0 and c in ",;:?=<>&|+-\n" and (step < 0 or seen):
                break
            seen = seen or not c.isspace()
            j += step
        return (j + 1, i) if step < 0 else (i + 1, j)

    def now(self, a, b):
        """True when m[a:b] calls a clock itself, not only through a name."""
        return self.clock_re.search(self.m, a, b) is not None or _DOT_NOW.search(self.m, a, b) is not None

    def duration(self, a, b):
        """None, "later" (now minus an earlier reading) or "other" (such as the time left to a deadline) for the
        duration that m[a:b] reads."""
        m, kinds = self.m, []
        if not self.reads(a, b):
            return None
        if self.helper_re and self.helper_re.search(m, a, b):
            kinds.append("later")
        if self.names_in(self.durations, a, b):
            kinds.append("later" if self.names_in(self.later, a, b) else "other")
        for hit in _SINCE.finditer(m, a, b):
            since = "timeIntervalSince" in hit.group()
            paren = m.find("(", hit.end(), b) if since and not hit.group(1) else -1
            receiver = self.operand(hit.start(), -1)
            backward = bool(hit.group(1)) if since else False
            if paren >= 0:
                backward = self.now(paren, find_close(m, paren) + 1) and not self.now(*receiver)
            kinds.append("other" if backward else "later")
        for hit in _MINUS.finditer(m, a, b):
            i = hit.start()
            at = last_before(m, i)
            before = m[at] if at >= 0 else ""
            if m[i + 1:i + 2] in ("-", "=", ">") or m[i - 1:i] == "-" or not (before.isalnum() or before in "_$)]!"):
                continue
            left, right = self.operand(i, -1), self.operand(i, 1)
            text = m[right[0]:right[1]].strip()
            # an UPPER_CASE name that holds a clock reading is no constant
            constant = is_num(text) or (_CONSTANT.fullmatch(text) and not self.reads(*right))
            if constant or not (self.reads(*left) or self.reads(*right)):
                continue
            kinds.append("other" if self.now(*right) and not self.now(*left) else "later")
        return "other" if "other" in kinds else (kinds[0] if kinds else None)

    def exact(self, a, b):
        """True when an exact check of m[a:b] bounds a clock."""
        return self.reads(a, b) and (self.duration(a, b) is not None or self.names_in(self.readings, a, b)
                                     or self.ordered(a, b))

    def ordered(self, a, b):
        """True when m[a:b] holds an ordering compare that reads a clock, such as `now() < deadline` checked to
        equal true."""
        for arg in split_args(self.m, a, b):
            for term in split_top(self.m, *arg, ("&&", "||")):
                x, y, _ = unwrap(self.m, *term)
                ops = comparisons(self.m, x, y)
                equal = [(at, op) for at, op in ops if op in ("==", "===", "!=", "!==")]
                if equal:
                    edges = [x] + [e for at, op in equal for e in (at, at + len(op))] + [y]
                    if any(self.ordered(c, d) for c, d in zip(edges[::2], edges[1::2])):
                        return True
                elif ops and self.reads(x, y):
                    return True
        return False

    def floor(self, greater, lesser):
        """True when `greater >= lesser` says that elapsed time is at least a bound."""
        return self.duration(*greater) == "later" and not self.reads(*lesser)

    def condition(self, a, b, negated=False):
        """True when the asserted condition m[a:b] bounds a clock."""
        a, b, flipped = unwrap(self.m, a, b)
        negated = negated != flipped
        ors = split_top(self.m, a, b, ("||",))
        if len(ors) > 1:
            return any(self.condition(x, y, negated) for x, y in ors)
        parts = split_top(self.m, a, b, ("&&",))
        if len(parts) > 1:
            if not negated:
                parts = self.without_brackets(parts)
            return any(self.condition(x, y, negated) for x, y in parts)
        ops = comparisons(self.m, a, b)
        if len(ops) != 1:
            return self.reads(a, b)
        at, op = ops[0]
        left, right = (a, at), (at + len(op), b)
        if op in ("==", "==="):
            return self.exact(a, b)
        if op[0] in "<>" and self.floor(*((left, right) if (op[0] == ">") != negated else (right, left))):
            return False
        return self.reads(a, b)

    def without_brackets(self, parts):
        """The `&&` terms without each pair `a <= s`, `s <= b` whose ends are bare clock readings and whose `s`
        reads no clock. A clock in `s`, or an offset in an end, makes the pair a bound on time."""
        def sides(span):
            a, b, negated = unwrap(self.m, *span)
            ops = comparisons(self.m, a, b)
            if negated or len(ops) != 1 or ops[0][1] not in ("<", "<=", ">", ">="):
                return None
            at, op = ops[0]
            left, right = (a, at), (at + len(op), b)
            return (left, right) if op[0] == "<" else (right, left)  # (lower, upper)

        read = [sides(p) for p in parts]
        dropped = set()
        for i, first in enumerate(read):
            for j, second in enumerate(read):
                if (first and second and i != j
                        and self.m[first[1][0]:first[1][1]].strip() == self.m[second[0][0]:second[0][1]].strip()
                        and not self.reads(*first[1])
                        and all(self.reads(*end) and not _OFFSET.search(self.m, *end) for end in (first[0], second[1]))):
                    dropped |= {i, j}
        return [p for i, p in enumerate(parts) if i not in dropped]

    def clock_term(self, a, b):
        a, b, _ = unwrap(self.m, a, b)
        return (any(op in ("<", "<=", ">", ">=") for _, op in comparisons(self.m, a, b))
                and (self.reads(a, b) or self.now(a, b)))

    def error_flag(self, a, b):
        a, b, _ = unwrap(self.m, a, b)
        head = re.sub(r"^(?:await|try[?!]?)\s+", "", self.m[a:b]).split("(")[0].strip()
        name = head.split(".")[-1]
        return bool(re.fullmatch(r"[\w$.?!\s]*", head) and _ERROR_NAME.search(name.lower()))


class Loop:
    """One `for`, `while`, `repeat` or `do` loop: the span of its body, the terms of its tests, whether its header
    counts to a bound, whether it has no test at all (`for (;;)`, `while true`), where the `while` of a test that
    closes the loop stands, and where the keyword of a test that opens it stands."""

    def __init__(self, body, terms, counted=False, endless=False, closing=None, head=None):
        self.body, self.terms, self.counted, self.endless = body, terms, counted, endless
        self.closing, self.head = closing, head


def test_loop(m, body, terms, closing=None, head=None):
    """The Loop of a `while` test."""
    return Loop(body, terms, endless=all(m[a:b].strip() == "true" for a, b in terms), closing=closing, head=head)


def block_at(m, i, end):
    """The span of the `{...}` or the single statement at or after m[i]."""
    while i < end and m[i].isspace():
        i += 1
    if m.startswith("{", i):
        close = find_close(m, i)
        return (i + 1, close if close >= 0 else end)
    return (i, scan_expr(m, i))


def header_brace(m, i):
    """The `{` that ends a Swift control header that starts at m[i], or -1."""
    depth = 0
    for tok in _PAREN_OR_BRACE.finditer(m, i):
        ch = tok.group()
        if ch == "{" and depth == 0:
            return tok.start()
        depth += 1 if ch in "([" else -1 if ch in ")]" else 0
        if depth < 0:
            break
    return -1


def js_loops(m):
    loops, tails = [], set()
    for kw in re.finditer(r"(?<![\w$.])(for|while|do)(?![\w$])(?:\s+await(?![\w$]))?\s*", m):
        word, i = kw.group(1), kw.end()
        if word == "do":
            body = block_at(m, i, len(m))
            tail = re.compile(r"[\s;]*\}?\s*while\s*\(").match(m, body[1])
            if tail:
                close = find_close(m, tail.end() - 1)
                at = m.index("while", body[1])
                tails.add(at)
                loops.append(test_loop(m, body, split_top(m, tail.end(), close, ("&&", "||")), at))
            continue
        close = find_close(m, i) if m.startswith("(", i) else -1
        if close < 0 or kw.start() in tails:
            continue
        body = block_at(m, close + 1, len(m))
        if word == "while":
            loops.append(test_loop(m, body, split_top(m, i + 1, close, ("&&", "||")), head=kw.start()))
            continue
        parts = m[i + 1:close].split(";")
        if len(parts) != 3:
            loops.append(Loop(body, []))
            continue
        start = i + 1 + len(parts[0]) + 1
        terms = split_top(m, start, start + len(parts[1]), ("&&", "||"))
        counted = [t for t in terms if _LITERAL_CAP.fullmatch(m, *t)]
        var = re.compile(r"\s*(?:(?:let|var|const)\s+)?([A-Za-z_$][\w$]*)").match(parts[0])
        counter = re.compile(r"(?<![\w$.])%s(?![\w$])" % re.escape(var.group(1))) if var else None
        rest = [t for t in terms if t not in counted and m[t[0]:t[1]].strip()  # `i < n` is the count, no condition
                and not (counter and counter.search(m, *t) and comparisons(m, *trimmed(m, *t)))]
        loops.append(Loop(body, rest, bool(counted), endless=not parts[1].strip(), head=kw.start()))
    return loops


_SWIFT_COUNT = re.compile(r"\bin\s+(?:\(\s*)?(?:-?\d[\d_]*\s*\.\.[.<]\s*-?\d[\d_]*"
                          r"|stride\s*\(\s*from\s*:\s*-?\d[\d_]*\s*,\s*(?:to|through)\s*:\s*-?\d[\d_]*\s*,)")


_SWIFT_IN_WORD = re.compile(r"(?<![\w$])in(?![\w$])")
_SWIFT_COUNT_TERM = re.compile(r"\s*([A-Za-z_]\w*)\s*<=?\s*\d[\d_]*\s*")


def holds_range(m, i, end):
    """True when a `for` header walks a range, `a..<b` or `a...b`, whatever computes its bounds. A range inside a
    bracket, such as `items[1...]`, is not the walk."""
    head = _SWIFT_IN_WORD.search(m, i, end)
    depth = 0
    for tok in re.compile(r"[()\[\]{}]|\.\.[.<]").finditer(m, head.end() if head else end, end):
        if tok.group() in "([{":
            depth += 1
        elif tok.group() in ")]}":
            depth -= 1
        elif depth == 0:
            return True
    return False


def swift_loops(m):
    loops, tails = [], set()
    for kw in re.finditer(r"(?<![\w$.])(for|while|repeat)(?![\w$:])\s*", m):
        word, i = kw.group(1), kw.end()
        brace = header_brace(m, i)
        if brace < 0 or kw.start() in tails:
            continue
        if word == "repeat":
            body = block_at(m, brace, len(m))
            tail = re.compile(r"\}?\s*while\s+").match(m, body[1])
            if tail:
                at = m.index("while", body[1])
                tails.add(at)
                loops.append(test_loop(m, body, split_top(m, tail.end(), scan_expr(m, tail.end()), ("&&", "||", ",")), at))
            continue
        body = block_at(m, brace, len(m))
        if word == "while":
            loops.append(test_loop(m, body, split_top(m, i, brace, ("&&", "||", ",")), head=kw.start()))
            continue
        where = re.compile(r"\bwhere\s+").search(m, i, brace)
        terms = split_top(m, where.end(), brace, ("&&", "||")) if where else []
        counted = _SWIFT_COUNT.search(m, i, brace) is not None or holds_range(m, i, where.start() if where else brace)
        loops.append(Loop(body, terms, counted))
    return loops


def enclosing_braces(m, a, p):
    """The `{`s opened after a and still open at p."""
    stack = []
    for tok in re.compile(r"[{}]").finditer(m, a, p):
        if tok.group() == "{":
            stack.append(tok.start())
        elif stack:
            stack.pop()
    return stack


def is_switch(m, o):
    k = o - 1
    while k >= 0 and m[k] not in "\n;{}":
        k -= 1
    return re.search(r"(?<![\w$.])switch(?![\w$])", m[k + 1:o]) is not None


class Polls:
    """Which positions sit in a capped poll: the same rule as is_hang_guard_poll has for Python."""

    def __init__(self, lang, find_loops, opens_function, language):
        self.lang, self.find_loops, self.opens_function, self.language = lang, find_loops, opens_function, language
        self.loops = None

    def runs_in(self, start, p):
        """True when p runs as part of the statements at start: no function body lies between them. The executor of
        a `new Promise` runs at once, so it is no boundary."""
        m = self.lang.m
        return not any(self.opens_function(m, o) and not re.search(r"new\s+Promise\b[^;{}]*$", m[max(0, o - 120):o])
                       for o in enclosing_braces(m, start, p))

    def branches(self, a, b):
        """(position, test terms, branch span) of each `if` (and Swift `guard`) in m[a:b]."""
        m = self.lang.m
        for kw in re.compile(r"(?<![\w$.])(if|guard)(?![\w$])\s*").finditer(m, a, b):
            i = kw.end()
            if self.language == "js":
                close = find_close(m, i) if m.startswith("(", i) else -1
                if close < 0:
                    continue
                yield kw.start(), split_top(m, i + 1, close, ("&&", "||")), block_at(m, close + 1, b)
                continue
            brace = header_brace(m, i)
            if brace < 0:
                continue
            test_end = brace
            if kw.group(1) == "guard":
                other = re.compile(r"\belse\s*$").search(m, i, brace)
                test_end = other.start() if other else brace
            yield kw.start(), split_top(m, i, test_end, ("&&", "||", ",")), block_at(m, brace, b)

    def leaves(self, loop, branch):
        """True when the branch returns, or breaks out of this loop."""
        m = self.lang.m
        for hit in re.compile(r"(?<![\w$.])(return|break)(?![\w$])").finditer(m, *branch):
            if not self.runs_in(loop.body[0], hit.start()):
                continue
            if hit.group(1) == "return" or not self.inside_other(loop, hit.start()):
                return True
        return False

    def inside_other(self, loop, p):
        """True when a `break` at p leaves a nested loop or a switch, not this loop."""
        m = self.lang.m
        return (any(other is not loop and loop.body[0] <= other.body[0] <= p < other.body[1] for other in self.loops)
                or any(is_switch(m, o) for o in enclosing_braces(m, loop.body[0], p)))

    def capped(self, p):
        if self.loops is None:
            self.loops = self.find_loops(self.lang.m)
        holders = [l for l in self.loops if l.body[0] <= p < l.body[1]]
        if not holders:
            return False
        loop = max(holders, key=lambda l: l.body[0])
        if not self.runs_in(loop.body[0], p):
            return False
        lang, m = self.lang, self.lang.m
        own = [t for t in loop.terms if m[t[0]:t[1]].strip() and m[t[0]:t[1]].strip() != "true"]
        counts = []  # Swift: `tries < 20` beside another term, with `tries += 1` in the body, is a count cap
        if self.language == "swift":
            for t in own:
                got = _SWIFT_COUNT_TERM.fullmatch(m, *t)
                if got and re.compile(r"(?<![\w.])%s\s*\+=" % got.group(1)).search(m, *loop.body):
                    counts.append(t)
        own = [t for t in own if t not in counts]
        held = any(not lang.clock_term(*t) for t in own)
        condition, cap = held, loop.counted or bool(counts) or any(lang.clock_term(*t) for t in own)
        stops = False
        for at, terms, branch in self.branches(*loop.body):
            if not self.runs_in(loop.body[0], at):
                continue
            clock = any(lang.clock_term(*t) for t in terms)
            if self.leaves(loop, branch):
                condition = condition or any(not (lang.clock_term(*t) or lang.error_flag(*t)
                                                  or m[t[0]:t[1]].strip() == "true") for t in terms)
                cap = cap or clock
            elif clock and re.compile(r"(?<![\w$])(?:throw|XCTFail|fail)(?![\w$])|Issue\s*\.\s*record").search(m, *branch):
                stops = True
        return condition and (cap or ((held or loop.endless) and stops))


_WRAPPED = re.compile(r"(?:(?:(?:Duration)?\s*\.\s*(?:seconds|milliseconds|microseconds|nanoseconds)|TimeInterval)"
                      r"\s*\(|Date\s*\(\s*timeIntervalSinceNow\s*:)(.*)\)", re.S)
_ADDED = re.compile(r"(?:\+|addingTimeInterval\s*\(|advanced\s*\(\s*by\s*:)\s*(\.?[\w$.]+(?:\s*\([^()]*\))?)")
_NAMED = re.compile(r"(?:(?:self|Self|this)\s*\.\s*)?([A-Za-z_$][\w$]*)")
_MEMBER = re.compile(r"([A-Z]\w*)\s*\.\s*([A-Za-z_]\w*)")
_JS_AFTER_PARAMS = re.compile(r"\s*(?::\s*[\w$.<>\[\]| ]+?)?\s*(=>|\{)")
_JS_ONE_PARAM = re.compile(r"(?<![\w$.])([A-Za-z_$][\w$]*)\s*=>")
_JS_PARAM = re.compile(r"\s*(?:\.\.\.)?\s*([A-Za-z_$][\w$]*)\s*\??\s*(?::[^=]*)?(?:=(.*))?", re.S)
_JS_PATTERN_NAME = re.compile(r"([A-Za-z_$][\w$]*)\s*(?:=\s*([^,}\]]+?))?\s*(?=[,}\]])")


def js_params(m):
    """(body start, body end, {parameter name: its default, or None}) of each function, method and arrow of the
    masked m."""
    found, closes = [], bracket_pairs(m)[0]

    def add(body_at, params):
        a, b = block_at(m, body_at, len(m))
        found.append((a, b, params))

    for hit in re.finditer(r"\(", m):
        close = closes.get(hit.start(), -1)
        after = _JS_AFTER_PARAMS.match(m, close + 1) if close >= 0 else None
        if not after:
            continue
        word = re.search(r"[\w$]+\s*$", m[max(0, hit.start() - 40):hit.start()])
        if after.group(1) == "{" and word and word.group().strip() in _JS_CONTROL:
            continue
        params = {}
        for a, b in split_args(m, hit.end(), close):
            if m[a:b].lstrip().startswith(("{", "[")):
                params.update((n.group(1), n.group(2)) for n in _JS_PATTERN_NAME.finditer(m, a, b))
                continue
            param = _JS_PARAM.fullmatch(m, a, b)
            if param:
                params[param.group(1)] = (param.group(2) or "").strip() or None
        add(after.start(1) if after.group(1) == "{" else after.end(), params)
    for hit in _JS_ONE_PARAM.finditer(m):
        add(hit.end(), {hit.group(1): None})
    return found


class Bounds:
    """Whether a wait's bound in a masked JS or Swift text is a number the file writes: a literal, a name the file
    binds to one, or a deadline that adds one to a clock. A name defined elsewhere is a shared bound. `funcs` are
    the functions, or a call that reads them: their parameters shadow an outer name and their defaults bind one."""

    def __init__(self, lang, decl_re, funcs=()):
        self.lang, self.decl_re, self.funcs, self.decls = lang, decl_re, funcs, None

    def written(self, expr, use, deadline=False, seen=()):
        """`deadline` says that expr is the clock reading a compare runs up to, so `start + N` needs no clock call."""
        expr = expr.strip()
        if is_num(expr, True):
            return True
        wrapped = _WRAPPED.fullmatch(expr)
        if wrapped:
            return self.written(wrapped.group(1), use, deadline, seen)
        named, member = _NAMED.fullmatch(expr), _MEMBER.fullmatch(expr)
        if named or member:
            name = named.group(1) if named else member.group(2)
            key = name if named else expr
            if key in seen:
                return False
            value = self.value(name, use) if named else self.member(member.group(1), name)
            return value is not None and self.written(value, use, deadline, seen + (key,))
        added = _ADDED.findall(expr)
        return (bool(added) and (deadline or bool(self.lang.clock_re.search(expr) or _DOT_NOW.search(expr)))
                and all(self.written(x, use, False, seen) for x in added))

    def declared(self):
        if self.decls is None:
            found = declarations(self.lang.m, self.decl_re)
            ranges = block_ranges(self.lang.m, [d[1] for d in found])
            self.decls = [(n, ranges[pos], pos, a, b) for n, pos, a, b in found]
        return self.decls

    def value(self, name, use):
        """The text bound to `name` as seen from `use`, or None."""
        if callable(self.funcs):  # read once, and only for a file that bounds a wait by a name
            self.funcs = self.funcs()
        around = max((f for f in self.funcs if f[0] <= use < f[1] and name in f[2]), default=None,
                     key=lambda f: f[0])
        seen = [d for d in self.declared() if d[0] == name and d[1][0] <= use < d[1][1]]
        best = max(seen, key=lambda d: (d[1][0], d[2] < use, d[2])) if seen else None
        if around and (best is None or best[1][0] < around[0] - 1):
            return around[2][name]
        return None if best is None else self.lang.m[best[3]:best[4]]

    def member(self, type_name, name):
        """The text that the type `type_name` of this file binds to its member `name`, or None."""
        m = self.lang.m
        head = r"(?<![\w$.])(?:struct|class|enum|extension|actor)\s+%s(?![\w$])[^{}]*\{" % re.escape(type_name)
        for hit in re.finditer(head, m):
            close = find_close(m, hit.end() - 1)
            for n, block, _, a, b in self.declared():
                if n == name and hit.end() - 1 <= block[0] <= hit.end() and block[1] >= close:
                    return m[a:b]
        return None

    def own_compare(self, a, b, use):
        """True when the ordering compare m[a:b] of a clock runs up to a number the file writes. The side that
        calls the clock is the reading, so only the other side is its bound."""
        m = self.lang.m
        a, b, _ = unwrap(m, a, b)
        at, op = next((at, op) for at, op in comparisons(m, a, b) if op in ("<", "<=", ">", ">="))
        sides = [(a, at), (at + len(op), b)]
        bounds = [side for side in sides if not self.lang.now(*side)]
        one = len(bounds) == 1
        return any(self.written(m[x:y], use, one and self.lang.reads(x, y)) for x, y in (bounds or sides))

    def clock_caps(self, hits, loops, judged=True):
        """List a loop whose test compares a clock as a wait-cap on the line of its `while` or `for`: always when
        the test closes the loop, and when it opens the loop only for the file's own number. `judged` is False in
        the file that writes the shared bound."""
        for loop in loops:
            pos = loop.closing if loop.closing is not None else loop.head
            terms = [t for t in loop.terms if self.lang.clock_term(*t)] if pos is not None else []
            if not terms:
                continue
            own = judged and any(self.own_compare(*term, pos) for term in terms)
            if own or loop.closing is not None:
                hits.add(pos, "wait-cap")
            if own:
                hits.add(pos, OWN_CAP)


def asserted_range(m, open_idx, close):
    """(start, end) of an assert call's arguments without a trailing message: a last argument that is a
    string or template literal, after at least one other argument, is the message."""
    spans = split_args(m, open_idx + 1, close)
    if len(spans) > 1 and m[spans[-1][0]:spans[-1][1]].lstrip()[:1] in ("'", '"', "`"):
        return open_idx + 1, spans[-2][1]
    return open_idx + 1, close


class Hits:
    """One finding per (line, category). Lines come from a masked text, whose newlines match the source."""

    def __init__(self, m):
        self.starts = [0] + [x.end() for x in re.finditer("\n", m)]
        self.found = set()

    def add(self, pos, category):
        self.found.add((bisect_right(self.starts, pos), category))


# ---- the keep marker ---------------------------------------------------------------------------------

KEEP_MARKER = {"python": re.compile(r"#\s*time-pinned-ok:(.*)", re.S),
               "js": re.compile(r"//\s*time-pinned-ok:(.*)", re.S)}
KEEP_MARKER["swift"] = KEEP_MARKER["js"]


def kept_lines(text, comments, marker):
    """The lines of text whose own comment holds the keep marker with a reason. `comments` is a list of
    (start, end) spans of real comments (never string text), so the marker is read from comments only."""
    starts = [0] + [x.end() for x in re.finditer("\n", text)]
    kept = set()
    for a, b in comments:
        got = marker.search(text[a:b])
        if got and got.group(1).strip():
            kept.add(bisect_right(starts, a))
    return kept


# ---- Python, through ast -----------------------------------------------------------------------------

PY_CLOCKS = {"time.time", "time.monotonic", "time.perf_counter", "time.process_time", "time.time_ns",
             "time.monotonic_ns", "time.perf_counter_ns", "datetime.now", "datetime.datetime.now",
             "datetime.utcnow", "datetime.datetime.utcnow"}
PY_SLEEPS = {"time.sleep", "asyncio.sleep"}
PY_MARK_CAP = {"pytest.mark.timeout"}
PY_DECORATOR_CAP = {"timeout", "timeout_decorator.timeout"}
PY_SIGNAL_CAP = {"signal.alarm", "signal.setitimer"}
# A clock handed to any other call (`decisions = sweep(now=time.time())`) is an input, not a measured
# duration, so the call's result is not tainted. In an assert, a difference there still counts
# (`assert to_ms(time.time() - t0) < 100`). These calls only reshape a number, so they pass it on.
PY_PASS_THROUGH = {"round", "int", "float", "abs", "max", "min", "sum", "divmod", "math.floor", "math.ceil"}


def dotted(node):
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
        return ".".join(reversed(parts))
    return None


def py_number(node):
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        node = node.operand
    return (isinstance(node, ast.Constant) and isinstance(node.value, (int, float))
            and not isinstance(node.value, bool))


def command_text(node):
    """The text of a string or f-string argument, each hole read as one shell variable; None for any other node."""
    if isinstance(node, ast.Constant):
        return node.value if isinstance(node.value, str) else None
    if isinstance(node, ast.JoinedStr):
        return "".join(part.value if isinstance(part, ast.Constant) else "${X}" for part in node.values)
    return None


def target_names(t):
    if isinstance(t, ast.Name):
        return [t.id]
    if isinstance(t, (ast.Tuple, ast.List)):
        return [n for e in t.elts for n in target_names(e)]
    if isinstance(t, ast.Starred):
        return target_names(t.value)
    return []


# A Python file with none of these holds no sleep, clock, `.elapsed` or time limit, so it is only parsed.
_PY_NEEDLE = re.compile(r"sleep|time|now|elapsed|alarm|itimer|perf_counter|monotonic", re.I)
_PY_MS = re.compile(r"(?:(?<![A-Za-z0-9])ms|_MS|[a-z0-9]Ms)(?![A-Za-z0-9_])")  # a name for milliseconds


def index_tree(tree):
    """(every node of tree in `ast.walk` order, {id(node): its children}). Each node's children are read once here,
    and every later step of a scan reads them from this index."""
    order, children, fields, node_type = [tree], {}, {}, ast.AST
    for node in order:  # the list grows while it is read
        names = fields.get(node.__class__)
        if names is None:  # a context or an operator is a leaf that no step visits: it is read off its parent
            names = fields[node.__class__] = tuple(f for f in node._fields if f not in ("ctx", "op", "ops"))
        kids = []
        for name in names:
            value = getattr(node, name, None)
            if value.__class__ is list:
                kids += [v for v in value if isinstance(v, node_type)]
            elif isinstance(value, node_type):
                kids.append(value)
        children[id(node)] = kids
        order += kids
    return order, children


def walk_scope(root):
    """Every node of root's own scope, not entering a nested function, so a name stays in its own scope."""
    todo = [root]
    while todo:
        node = todo.pop()
        yield node
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            todo.append(child)


# The positional arguments a unittest assert compares. The one after them is its message.
PY_COMPARED = {"assertTrue": 1, "assertFalse": 1, "assertIsNone": 1, "assertIsNotNone": 1,
               **{n: 2 for n in ("assertEqual", "assertNotEqual", "assertLess", "assertLessEqual", "assertGreater",
                                 "assertGreaterEqual", "assertIs", "assertIsNot", "assertIn", "assertNotIn",
                                 "assertIsInstance", "assertNotIsInstance", "assertCountEqual", "assertRegex",
                                 "assertNotRegex", "assertListEqual", "assertDictEqual", "assertSetEqual",
                                 "assertTupleEqual", "assertSequenceEqual", "assertMultiLineEqual")}}


PY_EXACT = {"assertEqual"}  # an assert of one exact value, never a bound on a clock
PY_ORDERED = {"assertLess", "assertLessEqual", "assertGreater", "assertGreaterEqual"}


def assert_parts(call, name):
    """The nodes of an assert call that hold the asserted value: no message argument, no `msg=`."""
    count = PY_COMPARED.get(name)
    args = call.args if count is None else call.args[:count]
    return [call.func] + args + [k.value for k in call.keywords if k.arg != "msg"]


PY_OFFSET_CALLS = {"datetime.timedelta", "timedelta"}


def virtual_loop_classes(tree):
    """The classes of tree that are an event loop with a virtual clock: a base whose name ends `EventLoop` (or another
    such class) and a `time()` that returns a stored value and calls nothing."""
    found = set()
    for node in tree.body:
        if not isinstance(node, ast.ClassDef):
            continue
        bases = [dotted(b) or "" for b in node.bases]
        if not any(b in found or b.endswith("EventLoop") for b in bases):
            continue
        for fn in node.body:
            if isinstance(fn, ast.FunctionDef) and fn.name == "time":
                returns = [r.value for r in walk_scope(fn) if isinstance(r, ast.Return) and r.value is not None]
                if returns and not any(isinstance(n, ast.Call) for r in returns for n in ast.walk(r)):
                    found.add(node.name)
    return found


def uses_virtual_loop(tree, calls, imports, names_of, folder):
    """True when the file makes a virtual event loop: it calls a virtual loop class, or passes one as `loop_factory`.
    A class of an imported module is read from the module file in `folder`. A file that also calls `asyncio.run` runs
    some sleeps on the real loop, so it counts as none."""
    if any("asyncio.run" in names_of(c) for c in calls):
        return False
    local, modules = virtual_loop_classes(tree), {}

    def classes_of(module):
        if module not in modules:
            modules[module] = set()
            try:
                with open(os.path.join(folder, *module.split(".")) + ".py", encoding="utf-8-sig") as f:
                    modules[module] = virtual_loop_classes(ast.parse(f.read()))
            except (OSError, ValueError, SyntaxError):
                pass  # no such module beside the test: its sleeps stay listed
        return modules[module]

    for call in calls:
        for node in [call.func] + [k.value for k in call.keywords if k.arg == "loop_factory"]:
            name = dotted(node)
            if name is None:
                continue
            if name in local:
                return True
            first, _, rest = name.partition(".")
            if folder and first in imports:
                module, _, cls = (imports[first] + ("." + rest if rest else "")).rpartition(".")
                if module and cls in classes_of(module):
                    return True
    return False


PY_REAL_CLOCKS = ("time.time", "time.monotonic", "time.perf_counter")


def mixed_clocks(order):
    """The lines that put a clock in place of a real one which adds to what the real one reads, so a test's verdict
    mixes real speed in. A clock that only returns a stored number is not one."""
    real = set(PY_REAL_CLOCKS)
    for node in order:
        if isinstance(node, ast.Assign) and dotted(node.value) in PY_REAL_CLOCKS:
            real.update(t.id for t in node.targets if isinstance(t, ast.Name))
    defs = {n.name: n for n in order if isinstance(n, ast.FunctionDef)}

    def adds(node, clocks):
        return (isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub))
                and any(isinstance(side, ast.Call) and dotted(side.func) in clocks for side in (node.left, node.right)))

    def mixes(value):
        if isinstance(value, ast.Lambda):
            return adds(value.body, real)
        if isinstance(value, ast.Name) and value.id in defs:
            return any(isinstance(n, ast.Return) and adds(n.value, real) for n in ast.walk(defs[value.id]))
        if isinstance(value, ast.Call) and isinstance(value.func, ast.Name) and value.func.id in defs:
            if not any(dotted(a) in real for a in value.args):
                return False
            fn = defs[value.func.id]
            clocks = real | {p.arg for p, a in zip(fn.args.args, value.args) if dotted(a) in real}
            return any(adds(n.value if isinstance(n, ast.Return) else n.body, clocks)
                       for n in ast.walk(fn) if isinstance(n, (ast.Return, ast.Lambda)))
        return False

    found = set()
    for node in order:
        new = None
        if isinstance(node, ast.Assign) and any(dotted(t) in PY_REAL_CLOCKS for t in node.targets):
            new = node.value
        elif isinstance(node, ast.Call) and node.args:
            name = dotted(node.func) or ""
            first = node.args[0]
            if name.endswith("patch") and isinstance(first, ast.Constant) and first.value in PY_REAL_CLOCKS:
                new = node.args[1] if len(node.args) > 1 else None
            elif (name.endswith(("patch.object", "setattr")) and len(node.args) > 2
                  and isinstance(node.args[1], ast.Constant)
                  and "%s.%s" % (dotted(first), node.args[1].value) in PY_REAL_CLOCKS):
                new = node.args[2]
        if new is not None and mixes(new):
            found.add((node.lineno, "elapsed-assert"))
    return found


def ms_named(node):
    """True for a value named for milliseconds: `ms`, `took_ms`, `tookMs`, `row.ms` or `row["ms"]`, also inside
    `max(...)`, `int(...)` and the like."""
    if isinstance(node, ast.Call) and dotted(node.func) in PY_PASS_THROUGH:
        return any(ms_named(a) for a in node.args)
    if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant) and isinstance(node.slice.value, str):
        return _MS_NAME.search(node.slice.value) is not None
    name = target_name(node)
    return name is not None and _MS_NAME.search(name) is not None


def fixed_bound(node):
    """A budget: a number, an UPPER_CASE constant, a value named for milliseconds, or arithmetic on those."""
    if isinstance(node, ast.BinOp):
        return fixed_bound(node.left) and fixed_bound(node.right)
    return py_number(node) or (target_name(node) or "").isupper() or ms_named(node)


def ms_budgets(order):
    """The lines of the asserts that put a fixed upper bound on a value named for milliseconds that may come from a
    clock. It reads no clock only when it is a written number, or a field of an imported settings object or of one
    written with numbers."""
    given, assigned, imported = set(), {}, set()  # given: names a call, a loop or a parameter gave
    for node in order:
        if isinstance(node, (ast.Assign, ast.AnnAssign, ast.NamedExpr, ast.AugAssign)) and node.value is not None:
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for t in targets:
                assigned.setdefault(dotted(t), []).append(node.value)
            if isinstance(node.value, (ast.Call, ast.Await)):
                given.update(dotted(x) for t in targets for x in (t.elts if isinstance(t, ast.Tuple) else [t]))
        elif isinstance(node, (ast.For, ast.AsyncFor, ast.comprehension)):
            given.update(dotted(x) for x in ast.walk(node.target))
        elif isinstance(node, (ast.With, ast.AsyncWith)):
            given.update(dotted(i.optional_vars) for i in node.items if i.optional_vars)
        elif isinstance(node, ast.arg):
            given.add(node.arg)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            imported.update(a.asname or a.name.split(".")[0] for a in node.names)
    given.discard(None)

    def literal(value):
        return isinstance(value, ast.Dict) and all(map(py_number, value.values))

    def settled(value, seen=()):
        """True when `value` is a written number, or a field of an imported or literal settings object."""
        if py_number(value):
            return True
        if isinstance(value, ast.BinOp):
            return settled(value.left, seen) and settled(value.right, seen)
        if isinstance(value, ast.Name):
            values = assigned.get(value.id)
            return (value.id not in given and value.id not in seen and bool(values)
                    and all(settled(v, seen + (value.id,)) for v in values))
        if not isinstance(value, (ast.Attribute, ast.Subscript)):
            return False
        root = value
        while isinstance(root, (ast.Attribute, ast.Subscript)):
            root = root.value
        if not isinstance(root, ast.Name) or root.id in given:
            return False
        values = assigned.get(root.id)
        return all(map(literal, values)) if values else root.id in imported

    def measured(node):
        if isinstance(node, ast.Call):
            return any(measured(a) for a in node.args if ms_named(a))
        if isinstance(node, ast.Name) and node.id not in assigned:
            return True
        return not settled(node)

    def budget(value, bound):
        return ms_named(value) and fixed_bound(bound) and measured(value)

    def under(left, op, right):
        if isinstance(op, (ast.Lt, ast.LtE)):
            return budget(left, right)
        return isinstance(op, (ast.Gt, ast.GtE)) and budget(right, left)

    def bounds(test):
        if isinstance(test, ast.BoolOp):
            return any(bounds(v) for v in test.values)
        if not isinstance(test, ast.Compare):
            return False
        sides = [test.left] + test.comparators
        return any(under(*pair) for pair in zip(sides, test.ops, sides[1:]))

    found = set()
    for node in order:
        hit = False
        if isinstance(node, ast.Assert):
            hit = bounds(node.test)
        elif isinstance(node, ast.Call):
            name = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
            if name == "assertTrue" and node.args:
                hit = bounds(node.args[0])
            elif name in PY_ORDERED and len(node.args) > 1:
                op = ast.Lt() if name.startswith("assertLess") else ast.Gt()
                hit = under(node.args[0], op, node.args[1])
        if hit:
            found.add((node.lineno, "elapsed-assert"))
    return found


def number_param_loads(order, walk, is_clock):
    """The ids of the reads of each parameter that some call of its def in the file passes a fixed number and no call
    passes a clock reading, so `time.time() - seconds` in it is a time stamp and no duration."""
    def fixed(node):
        if isinstance(node, ast.BinOp):
            return fixed(node.left) and fixed(node.right)
        return node is not None and (py_number(node) or (isinstance(node, ast.Name) and node.id.isupper()))

    calls, clock_names = {}, set()
    for node in order:
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            calls.setdefault(node.func.id, []).append(node)
        elif isinstance(node, ast.Assign) and any(is_clock(n) for n in walk(node.value)):
            clock_names.update(name for t in node.targets for name in target_names(t))
    found = set()
    for fn in order:
        if not isinstance(fn, ast.FunctionDef) or fn.name not in calls:
            continue
        defaults = dict(default_pairs(fn.args))
        for i, arg in enumerate(fn.args.posonlyargs + fn.args.args):
            passed = [c.args[i] if i < len(c.args) else
                      next((k.value for k in c.keywords if k.arg == arg.arg), defaults.get(arg.arg))
                      for c in calls[fn.name]]
            if not any(fixed(v) for v in passed) or any(
                    is_clock(n) or (isinstance(n, ast.Name) and n.id in clock_names)
                    for v in passed if v is not None for n in walk(v)):
                continue
            reads = [n for n in walk(fn) if isinstance(n, ast.Name) and n.id == arg.arg]
            if all(isinstance(n.ctx, ast.Load) for n in reads):
                found.update(id(n) for n in reads)
    return found


def scan_python(text, folder=None):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # an odd escape in a string is a warning, not a reason to skip the file
        tree = ast.parse(text)
    budgets = _PY_MS.search(text)
    if not (_PY_NEEDLE.search(text) or budgets):
        return set(), set()
    order, children = index_tree(tree)
    imports = {}
    for node in order:
        if isinstance(node, ast.Import):
            for a in node.names:
                imports[a.asname or a.name.split(".")[0]] = a.name if a.asname else a.name.split(".")[0]
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            for a in node.names:
                imports[a.asname or a.name] = node.module + "." + a.name

    def walk(node):
        """`node` and every node under it."""
        todo = [node]
        while todo:
            node = todo.pop()
            yield node
            todo.extend(children[id(node)])

    called = {}

    def names_of(call):
        names = called.get(id(call))
        if names is None:
            d = dotted(call.func)
            if d is None:
                names = frozenset()
            else:
                first, _, rest = d.partition(".")
                names = frozenset((d, imports[first] + ("." + rest if rest else "") if first in imports else d))
            called[id(call)] = names
        return names

    def is_clock(node):
        return isinstance(node, ast.Call) and bool(names_of(node) & PY_CLOCKS)

    def is_elapsed(node):
        return isinstance(node, ast.Attribute) and node.attr == "elapsed" and isinstance(node.ctx, ast.Load)

    # With no clock call and no `.elapsed` in the file, no value reads a clock, so no name is tainted and no
    # duration exists. Each reader below says no at once.
    clocked = any(is_clock(n) or is_elapsed(n) for n in order)

    duration_names = set()  # names that hold a difference of two clock readings: the scope being read
    later_names = set()  # of those, the ones that hold time since an earlier reading, so a floor on one is safe
    number_params = set()  # ids of the reads of a parameter that only ever holds a fixed number
    duration_defs, duration_parts = {}, {}  # a def's return: {name: kind}, and {name: {tuple position: kind}}
    part_counts, pair_names = {}, {}  # {def: length of its returned tuple}, {name in the scope being read: that def}

    def offset(node, tainted):
        """A fixed amount of time: a number, a `timedelta(...)`, an UPPER_CASE constant, or arithmetic on those. An
        UPPER_CASE name that holds a clock reading, here or at module level, is no constant."""
        if py_number(node) or id(node) in number_params or (
                isinstance(node, ast.Name) and node.id.isupper()
                and node.id not in tainted and node.id not in module_tainted):
            return True
        if isinstance(node, ast.UnaryOp):
            return offset(node.operand, tainted)
        if isinstance(node, ast.BinOp):
            return offset(node.left, tainted) and offset(node.right, tainted)
        return isinstance(node, ast.Call) and bool(names_of(node) & PY_OFFSET_CALLS)

    def duration(node, tainted, elapsed=True, inputs=True):
        """None, "later" (now minus an earlier reading, or a result's `.elapsed`) or "other" (such as the time left
        to a deadline) for the duration that node reads. `elapsed` False leaves `.elapsed` out: an exact check of it
        bounds no clock. `inputs` False leaves out the arguments of a call that is no pass-through: a result that is
        only handed a duration, such as a record built from one, holds none under a name."""
        if not clocked or isinstance(node, ast.Lambda):
            return None
        if isinstance(node, ast.Name):
            if isinstance(node.ctx, ast.Load) and node.id in duration_names:
                return "later" if node.id in later_names else "other"
            return None
        if elapsed and is_elapsed(node):
            return "later"
        if isinstance(node, ast.Call) and dotted(node.func) in duration_defs:
            return duration_defs[dotted(node.func)]
        if isinstance(node, ast.Subscript):
            pair = node.value
            fn = pair_names.get(pair.id) if isinstance(pair, ast.Name) else (
                dotted(pair.func) if isinstance(pair, ast.Call) else None)
            if fn in duration_parts:
                return part_kind(fn, node.slice)
        if (isinstance(node, ast.BinOp) and isinstance(node.op, ast.Sub) and not offset(node.right, tainted)
                and (holds_clock(node.left, tainted, True) or holds_clock(node.right, tainted, True))):
            now = [any(is_clock(n) for n in walk(side)) for side in (node.left, node.right)]
            return "other" if now[1] and not now[0] else "later"
        parts = children[id(node)]
        if isinstance(node, ast.Call) and not inputs and not names_of(node) & PY_PASS_THROUGH:
            parts = [node.func]
        kinds = [duration(c, tainted, elapsed, inputs) for c in parts]
        return next((k for k in kinds if k == "other"), next((k for k in kinds if k), None))

    def part_kind(fn, index):
        """The kind of fn's returned tuple at `[index]`. An index that is no literal may reach any part."""
        parts = duration_parts[fn]
        sign = 1
        if isinstance(index, ast.UnaryOp) and isinstance(index.op, ast.USub):
            index, sign = index.operand, -1
        if isinstance(index, ast.Constant) and isinstance(index.value, int):
            i = sign * index.value
            return parts.get(i + part_counts[fn] if i < 0 else i)
        return "other" if "other" in parts.values() else "later"

    fed = {}  # {name: the names handed to the call it was assigned from}: the scope being read

    def floor(greater, lesser, tainted):
        """True when `greater >= lesser` says that elapsed time is at least a bound, or that a value made by a call
        that was handed an instant is not before that instant."""
        if duration(greater, tainted) == "later" and not holds_clock(lesser, tainted, True):
            return True
        root = greater
        while isinstance(root, (ast.Attribute, ast.Subscript)):
            root = root.value
        return (isinstance(root, ast.Name) and isinstance(lesser, ast.Name) and lesser.id in fed.get(root.id, ())
                and holds_clock(lesser, tainted) and not holds_clock(greater, tainted, True))

    def split_offsets(node, tainted):
        """(the clock reading, [(sign, offset)]) of `reading + a - b`; the reading is None when node is not one."""
        terms, todo = [], [(1, node)]
        while todo:
            sign, part = todo.pop()
            if isinstance(part, ast.BinOp) and isinstance(part.op, (ast.Add, ast.Sub)):
                todo += [(sign, part.left), (-sign if isinstance(part.op, ast.Sub) else sign, part.right)]
            else:
                terms.append((sign, part))
        readings = [t for t in terms if not offset(t[1], tainted)]
        if len(readings) != 1 or readings[0][0] < 0 or not holds_clock(readings[0][1], tainted) or any(
                isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Add, ast.Sub)) for n in walk(readings[0][1])):
            return None, []
        return readings[0][1], [(s, ast.dump(t)) for s, t in terms if t is not readings[0][1]]

    def widens(low, high):
        """True when the offsets of a lower and an upper bound can only widen the range between the two readings."""
        high = list(high)
        rest = []
        for term in low:
            if term in high:
                high.remove(term)
            else:
                rest.append(term)
        return all(sign < 0 for sign, _ in rest) and all(sign > 0 for sign, _ in high)

    def bracket(node, tainted):
        """`before <= stamp <= after`: both ends clock readings, with offsets that only widen, the stamp none."""
        ascending = all(isinstance(o, (ast.Lt, ast.LtE)) for o in node.ops)
        if len(node.ops) != 2 or not (ascending or all(isinstance(o, (ast.Gt, ast.GtE)) for o in node.ops)):
            return False
        low, high = (node.left, node.comparators[1]) if ascending else (node.comparators[1], node.left)
        (low, low_terms), (high, high_terms) = split_offsets(low, tainted), split_offsets(high, tainted)
        if isinstance(low, ast.Name) and isinstance(high, ast.Name) and low.id == high.id:
            return False  # a window on one reading is a bound on time
        return (low is not None and high is not None and widens(low_terms, high_terms)
                and not holds_clock(node.comparators[0], tainted, True))

    def split_brackets(nodes, tainted):
        """The ids of the asserts that pair into one bracket: `x >= before + a` and `x <= after + b`, where `before`
        and `after` are bare clock readings taken in that order and the offsets only widen."""
        def reading(value):
            while isinstance(value, ast.Call) and dotted(value.func) in PY_PASS_THROUGH and len(value.args) == 1:
                value = value.args[0]
            return is_clock(value)

        taken = {t.id: n.lineno for n in nodes if isinstance(n, ast.Assign) and reading(n.value)
                 for t in n.targets if isinstance(t, ast.Name)}
        if len(taken) < 2:
            return set()
        lows, highs = [], []
        for n in nodes:
            if isinstance(n, ast.Assert) and isinstance(n.test, ast.Compare) and len(n.test.ops) == 1:
                op, value, bound = n.test.ops[0], n.test.left, n.test.comparators[0]
                up = isinstance(op, (ast.Gt, ast.GtE))
                if not up and not isinstance(op, (ast.Lt, ast.LtE)):
                    continue
            elif isinstance(n, ast.Call) and getattr(n.func, "attr", "") in PY_ORDERED and len(n.args) > 1:
                up, value, bound = n.func.attr.startswith("assertGreater"), n.args[0], n.args[1]
            else:
                continue
            core, terms = split_offsets(bound, tainted)
            if isinstance(core, ast.Name) and core.id in taken and not holds_clock(value, tainted, True):
                (lows if up else highs).append((id(n), ast.dump(value), taken[core.id], terms))
        return {i for low in lows for high in highs
                if low[1] == high[1] and low[2] < high[2] and widens(low[3], high[3]) for i in (low[0], high[0])}

    def exact_read(node, tainted):
        """True when an exact check of node bounds a clock: it compares a duration, or holds an ordering compare."""
        if duration(node, tainted, False):
            return True
        return any(isinstance(n, ast.Compare) and any(isinstance(o, (ast.Lt, ast.LtE, ast.Gt, ast.GtE)) for o in n.ops)
                   and holds_clock(n, tainted, True) for n in walk(node))

    def holds_clock(node, tainted, durations=False, elapsed=True, bound=False, negated=False):
        """True when node reads a clock call or a tainted name. The arguments of a call count only when that
        call is a pass-through, or, with `durations` (an asserted value), when they hold a difference with a
        clock in it. A lambda reads what it returns. An `.elapsed` attribute is a measured duration, except
        under an exact `==` (`elapsed` False): that checks one value and bounds no clock. Under an ordering
        compare (`bound`), an `.elapsed` inside a helper call's arguments is a bound on a duration too."""
        if not clocked:
            return False
        if isinstance(node, ast.Lambda):
            return holds_clock(node.body, tainted, durations, elapsed, bound, negated)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            return holds_clock(node.operand, tainted, durations, elapsed, bound, not negated)
        if isinstance(node, ast.Compare):
            sides = [node.left] + node.comparators
            ordered = any(isinstance(o, (ast.Lt, ast.LtE, ast.Gt, ast.GtE)) for o in node.ops)
            exact = all(isinstance(o, ast.Eq) for o in node.ops)
            if durations and exact:
                return any(exact_read(c, tainted) for c in sides)
            if durations and ordered:
                if not negated and bracket(node, tainted):
                    return False
                kept_pairs = []
                for left, op, right in zip(sides, node.ops, sides[1:]):
                    if isinstance(op, (ast.Lt, ast.LtE, ast.Gt, ast.GtE)):
                        up = isinstance(op, (ast.Gt, ast.GtE)) != negated
                        if floor(left if up else right, right if up else left, tainted):
                            continue
                    kept_pairs += [left, right]
                sides = kept_pairs
            return any(holds_clock(c, tainted, durations, ordered or (elapsed and not exact), bound or ordered, negated)
                       for c in sides)
        if isinstance(node, ast.Call):
            if is_clock(node):
                return True
            args = node.args + [k.value for k in node.keywords]
            if names_of(node) & PY_PASS_THROUGH:
                return any(holds_clock(p, tainted, durations, elapsed, bound, negated) for p in [node.func] + args)
            return holds_clock(node.func, tainted, durations, elapsed, bound, negated) or (
                durations and any(holds_difference(p, tainted, elapsed, bound) for p in args))
        if isinstance(node, ast.Name):
            return isinstance(node.ctx, ast.Load) and node.id in tainted
        if elapsed and is_elapsed(node):
            return True  # a result's measured duration, such as `run_child().elapsed`
        return any(holds_clock(c, tainted, durations, elapsed, bound, negated) for c in children[id(node)])

    def holds_difference(node, tainted, elapsed=True, bound=False):
        """True when node, an input to a call, holds `a - b` with a clock or a tainted name in a or b, or,
        under a bound, an `.elapsed` attribute: a measured duration, not an injected clock. A lambda's body
        is not searched."""
        if isinstance(node, ast.Lambda):
            return False
        if bound and elapsed and is_elapsed(node):
            return True
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Sub) and (
                holds_clock(node.left, tainted, True, elapsed) or holds_clock(node.right, tainted, True, elapsed)):
            return True
        return any(holds_difference(c, tainted, elapsed, bound) for c in children[id(node)])

    infos, scopes, returned = {}, {}, {}

    def scope_nodes(root):
        """The nodes of root's own scope, not entering a nested function, in walk_scope's order."""
        nodes = scopes.get(id(root))
        if nodes is None:
            nodes, todo = [], [root]
            while todo:
                node = todo.pop()
                nodes.append(node)
                todo.extend(c for c in children[id(node)] if not isinstance(c, (ast.FunctionDef, ast.AsyncFunctionDef)))
            scopes[id(root)] = nodes
        return nodes

    def returns_of(fn):
        values = returned.get(id(fn))
        if values is None:
            values = returned[id(fn)] = [r.value for r in scope_nodes(fn)
                                         if isinstance(r, ast.Return) and r.value is not None]
        return values

    def bound_names(root, nodes):
        """The names root's own scope binds: its parameters, stores, defs, classes, imports and `except as`."""
        names = set()
        if isinstance(root, (ast.FunctionDef, ast.AsyncFunctionDef)):
            a = root.args
            names.update(x.arg for x in a.posonlyargs + a.args + a.kwonlyargs + [a.vararg, a.kwarg] if x)
        for n in nodes:
            if isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Load):
                names.add(n.id)
            elif isinstance(n, ast.ClassDef):
                names.add(n.name)
            elif isinstance(n, (ast.Import, ast.ImportFrom)):
                names.update((x.asname or x.name.split(".")[0]) for x in n.names)
            elif isinstance(n, ast.ExceptHandler) and n.name:
                names.add(n.name)
            for child in children[id(n)]:
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    names.add(child.name)
        return names

    def scope_info(root, outer):
        """(tainted, helpers, kids) of root's own scope. `outer` holds the helper names the enclosing scopes
        offer: a def whose returned value reads a clock. A name that root rebinds is not one. The clock-tainted
        names are repeated until nothing changes. A def in the scope taints its name when a value it returns
        reads a clock, and a def that is not a method is a helper for every scope inside this one."""
        key = (id(root), outer)
        if key in infos:
            return infos[key]
        nodes = scope_nodes(root)
        helpers = set(outer - bound_names(root, nodes)) if outer else set()
        tainted = set(helpers)
        assigns = []
        kids = []
        for n in nodes:
            if isinstance(n, ast.Assign):
                assigns.append(([x for t in n.targets for x in target_names(t)], n.value))
            elif isinstance(n, ast.AnnAssign) and n.value is not None:
                assigns.append((target_names(n.target), n.value))
            elif isinstance(n, (ast.AugAssign, ast.NamedExpr)):
                assigns.append((target_names(n.target), n.value))
            for child in children[id(n)]:
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    kids.append((child, isinstance(n, ast.ClassDef)))
        pending = list(kids) if clocked else []
        changed = True
        while changed:  # a def may call a sibling def that a later pass shows to return a clock
            changed = False
            for entry in list(pending):
                kid, method = entry
                inner = scope_info(kid, frozenset(helpers))[0]
                if any(holds_clock(value, inner) for value in returns_of(kid)):
                    tainted.add(kid.name)
                    if not method:
                        helpers.add(kid.name)
                    pending.remove(entry)
                    changed = True
        changed = True
        while changed:
            changed = False
            for targets, value in assigns:
                if not set(targets) <= tainted and holds_clock(value, tainted):
                    tainted.update(targets)
                    changed = True
        infos[key] = (tainted, helpers, [k for k, _ in kids])
        return infos[key]

    outers = {}

    def collect_outers(root, outer):
        """Record the helper names each scope inherits, so a lookup by scope reads the same taint visit() does."""
        outers[id(root)] = outer
        _, helpers, kids = scope_info(root, outer)
        for kid in kids:
            collect_outers(kid, frozenset(helpers))

    collect_outers(tree, frozenset())
    module_tainted = scope_info(tree, frozenset())[0]

    parents = {}
    for n in order:
        for child in children[id(n)]:
            parents[id(child)] = n

    def terms_of(test):
        """The terms of a loop or if test, with `and` and `or` flattened."""
        if isinstance(test, ast.BoolOp):
            return [t for v in test.values for t in terms_of(v)]
        return [test]

    def own_nodes(stmts):
        """Every node under stmts, not entering a nested function, lambda or class."""
        todo = list(stmts)
        while todo:
            node = todo.pop()
            yield node
            for child in children[id(node)]:
                if not isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
                    todo.append(child)

    def exits(ifnode, in_inner_loop=False):
        """True when the if's own branch ends the wait normally: a `return`, or a `break` of the wait loop. A
        raise or a fail only stops a hang, so it is no exit. A `break` inside a nested loop leaves that loop, so
        the walk reads that loop's body for a `return` only. Its `else` is read in full. in_inner_loop is True
        when the if itself sits in a loop nested in the wait loop: then a `break` in its branch is no exit."""
        def leaves(stmts, in_inner_loop):
            for n in stmts:
                if isinstance(n, ast.Return) or (isinstance(n, ast.Break) and not in_inner_loop):
                    return True
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
                    continue
                if isinstance(n, (ast.While, ast.For, ast.AsyncFor)):
                    if leaves(n.body, True) or leaves(n.orelse, in_inner_loop):
                        return True
                    continue
                for field in ("body", "orelse", "finalbody"):
                    if leaves(getattr(n, field, None) or [], in_inner_loop):
                        return True
                if isinstance(n, ast.Try) and any(leaves(h.body, in_inner_loop) for h in n.handlers):
                    return True
                if hasattr(ast, "Match") and isinstance(n, ast.Match) and any(leaves(c.body, in_inner_loop) for c in n.cases):
                    return True
            return False
        return leaves(ifnode.body, in_inner_loop)

    def stops(ifnode):
        """True when the if's own branch raises or fails the test: it ends a hang, not the wait."""
        for n in own_nodes(ifnode.body):
            if isinstance(n, ast.Raise):
                return True
            if isinstance(n, ast.Call) and (n.func.attr if isinstance(n.func, ast.Attribute)
                                            else getattr(n.func, "id", "")) == "fail":
                return True
        return False

    def poll_loop_of(start):
        """The nearest loop whose body holds start in its own scope, or None. A loop's `else` is not its body."""
        child, node = start, parents.get(id(start))
        while node is not None and not isinstance(
                node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
            if isinstance(node, (ast.While, ast.For, ast.AsyncFor)) and child in node.body:
                return node
            child, node = node, parents.get(id(node))
        return None

    def is_hang_guard_poll(call):
        """A sleep in a loop that has both a condition and a clock or count cap is a hang guard, not a fixed
        wait (decision test-practices P5). A condition is a while-test term that is neither `True` nor a clock
        comparison, or an if in the body that returns or breaks and tests something other than a clock or an error flag (a
        name with fail, error or abort in it: it aborts the loop, so a sleep that only paces work is a sleep). A cap
        is a clock comparison in the while test or in such an if, or `range(<literal>)` in a for. An if in a
        nested loop ends the wait only by a `return`. An if that only raises or fails is never the condition.
        Its clock comparison is a cap only when the while test holds the condition. So a `while True` poll that
        breaks on its condition and only fails at its deadline is listed as sleep, though it is a real poll: a
        known limit."""
        loop = poll_loop_of(call)
        if loop is None:
            return False
        root = parents.get(id(loop))
        while root is not None and not isinstance(root, (ast.FunctionDef, ast.AsyncFunctionDef)):
            root = parents.get(id(root))
        root = root if root is not None else tree
        tainted = scope_info(root, outers.get(id(root), frozenset()))[0]

        def clock_term(t):
            return isinstance(t, ast.Compare) and holds_clock(t, tainted)

        def always_true(t):
            return isinstance(t, ast.Constant) and bool(t.value)

        def error_flag(t):
            """A bare name, attribute or call named for a failure. Breaking on it aborts the loop; it is not the
            state the loop waits for."""
            if isinstance(t, ast.Call):
                t = t.func
            name = t.attr if isinstance(t, ast.Attribute) else getattr(t, "id", "")
            return bool(re.search(r"fail|error|abort|(^|_)err($|_)", name.lower()))

        all_ifs = [n for n in own_nodes(loop.body) if isinstance(n, ast.If)]
        ifs = [n for n in all_ifs if exits(n, poll_loop_of(n) is not loop)]
        has_cond = any(not all(clock_term(t) or always_true(t) or error_flag(t) for t in terms_of(i.test))
                       for i in ifs)
        cap = any(clock_term(t) for i in ifs for t in terms_of(i.test))
        if isinstance(loop, ast.While):
            terms = terms_of(loop.test)
            while_cond = any(not (clock_term(t) or always_true(t)) for t in terms)
            has_cond = has_cond or while_cond
            cap = cap or any(clock_term(t) for t in terms)
            if while_cond:
                cap = cap or any(clock_term(t) for i in all_ifs if i not in ifs and stops(i)
                                 for t in terms_of(i.test))
        else:
            it = loop.iter
            cap = cap or (isinstance(it, ast.Call) and isinstance(it.func, ast.Name) and it.func.id == "range"
                          and bool(it.args) and not it.keywords and all(py_number(a) for a in it.args))
        return has_cond and cap

    def marked_asyncio(node):
        return any((dotted(d.func if isinstance(d, ast.Call) else d) or "").endswith("mark.asyncio") for d in node)

    def own_loop(call):
        """True when the call runs on a loop that the test framework makes, not the file's virtual loop."""
        node = parents.get(id(call))
        while node is not None:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                if marked_asyncio(node.decorator_list) or node in isolated:
                    return True
            node = parents.get(id(node))
        return any(isinstance(n, ast.Assign) and any(dotted(t) == "pytestmark" for t in n.targets)
                   and marked_asyncio(getattr(n.value, "elts", [n.value])) for n in tree.body)

    isolated, isolated_names = set(), {"IsolatedAsyncioTestCase"}
    for node in (n for n in order if isinstance(n, ast.ClassDef)):
        if any((dotted(b) or "").split(".")[-1] in isolated_names for b in node.bases):
            isolated.add(node)
            isolated_names.add(node.name)

    found, found_loops = set(), set()
    virtual = None  # read once, and only for a file that sleeps on the event loop
    calls = [n for n in order if isinstance(n, ast.Call)]
    bound_to_number = set()

    def function_of(node):
        node = parents.get(id(node))
        while node is not None and not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            node = parents.get(id(node))
        return node if node is not None else tree

    def own_number(expr, root, deadline, numbers, attrs, seen=()):
        """True when a loop's clock bound is a number the file writes. `deadline` says that expr is the reading the
        compare runs up to, so `start + N` counts. `numbers` and `attrs` are number_scopes' answer for the loop: a
        parameter counts when its default is a number, and `self.X` or `C.X` when the class binds X to one."""
        if fixed_value(expr):
            return not (isinstance(expr, ast.Constant) and expr.value == 0)
        if isinstance(expr, ast.BinOp) and isinstance(expr.op, ast.Add):
            tainted = scope_info(root, outers.get(id(root), frozenset()))[0]
            return any(own_number(x, root, False, numbers, attrs, seen)
                       and holds_clock(y, tainted if deadline else set())
                       for x, y in ((expr.left, expr.right), (expr.right, expr.left)))
        if attribute_text(expr) in attrs:
            return True
        if not isinstance(expr, ast.Name) or expr.id in seen:
            return False
        args = getattr(root, "args", None)
        if args and any(isinstance(a, ast.arg) and a.arg == expr.id for a in ast.walk(args)):
            return expr.id in numbers
        for scope in (root, tree):
            values = [n.value for n in scope_nodes(scope) if isinstance(n, (ast.Assign, ast.AnnAssign)) and n.value
                      and any(isinstance(t, ast.Name) and t.id == expr.id
                              for t in (n.targets if isinstance(n, ast.Assign) else [n.target]))]
            if values:
                return all(own_number(v, scope, deadline, numbers, attrs, seen + (expr.id,)) for v in values)
        return False

    wanted = any(isinstance(n, ast.While) for n in order) or any(
        k.arg == "timeout" and isinstance(k.value, (ast.Name, ast.Attribute)) for c in calls for k in c.keywords)
    for node, numbers, attrs in number_scopes(tree) if wanted else ():
        if isinstance(node, ast.Call):
            bound_to_number.update(id(k.value) for k in node.keywords if k.arg == "timeout" and (
                (isinstance(k.value, ast.Name) and k.value.id in numbers) or attribute_text(k.value) in attrs))
            continue
        root = function_of(node)
        tainted = scope_info(root, outers.get(id(root), frozenset()))[0]
        for term in terms_of(node.test):
            if not (isinstance(term, ast.Compare) and len(term.ops) == 1
                    and isinstance(term.ops[0], (ast.Lt, ast.LtE, ast.Gt, ast.GtE)) and holds_clock(term, tainted)):
                continue
            sides = [term.left, term.comparators[0]]
            bounds = [side for side in sides if not holds_clock(side, set())]
            if any(own_number(side, root, len(bounds) == 1 and holds_clock(side, tainted), numbers, attrs)
                   for side in (bounds or sides)):
                found_loops.add(node.lineno)
    decorator_calls = {id(d) for n in order
                       if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                       for d in n.decorator_list if isinstance(d, ast.Call)}
    for call in calls:
        names = names_of(call)
        first = call.args[0] if call.args else None
        # `["sleep", X]` handed to any call but Popen, which starts a stand-in process and waits for nothing, or an
        # assert, which compares the list and runs nothing
        callee = getattr(call.func, "attr", getattr(call.func, "id", ""))
        if (callee != "Popen" and not callee.startswith("assert") and isinstance(first, (ast.List, ast.Tuple)) and first.elts
                and isinstance(first.elts[0], ast.Constant) and first.elts[0].value == "sleep"):
            found.add((call.lineno, "wait-cap" if is_hang_guard_poll(call) else "sleep"))
        command = command_text(first)
        if (command is not None
                and (names & {"os.system"} or any(k.arg == "shell" and isinstance(k.value, ast.Constant)
                                                  and k.value.value is True for k in call.keywords))):
            for category in shell_string_sleeps(command):
                found.add((call.lineno, "wait-cap" if is_hang_guard_poll(call) else category))
        if names & PY_SLEEPS:
            if not (isinstance(first, ast.Constant) and not isinstance(first.value, bool)
                    and isinstance(first.value, (int, float)) and first.value == 0):
                # sleep(0) is a yield, not a wait. A poll interval of a capped wait loop is a hang guard.
                if "asyncio.sleep" in names and virtual is None:
                    virtual = uses_virtual_loop(tree, calls, imports, names_of, folder)
                if is_hang_guard_poll(call):
                    found.add((call.lineno, "wait-cap"))
                elif not ("asyncio.sleep" in names and virtual and not own_loop(call)):
                    found.add((call.lineno, "sleep"))
        capped = bool(names & PY_MARK_CAP) or (id(call) in decorator_calls and bool(names & PY_DECORATOR_CAP))
        if names & PY_SIGNAL_CAP and not (
                names & {"signal.alarm"} and isinstance(first, ast.Constant) and first.value == 0):
            capped = True  # signal.alarm(0) cancels a limit, so it is not one
        if capped:
            found.add((call.lineno, "test-cap"))
        else:
            for k in call.keywords:
                if k.arg == "timeout" and (fixed_value(k.value) or id(k.value) in bound_to_number):
                    found.add((call.lineno, "wait-cap"))
                    if not (isinstance(k.value, ast.Constant) and k.value.value == 0):  # 0 waits for nothing
                        found.add((call.lineno, OWN_CAP))

    def note_durations(root, tainted):
        """Fill duration_names and later_names for root's own scope, repeated until nothing changes."""
        duration_names.clear()
        later_names.clear()
        pair_names.clear()
        assigns = []
        for n in scope_nodes(root):
            if isinstance(n, ast.Assign):
                assigns += [(t, n.value) for t in n.targets]
            elif isinstance(n, (ast.AnnAssign, ast.AugAssign, ast.NamedExpr)) and n.value is not None:
                assigns.append((n.target, n.value))

        def pairs(target, value):
            if isinstance(target, (ast.Tuple, ast.List)):
                if isinstance(value, (ast.Tuple, ast.List)) and len(value.elts) == len(target.elts):
                    return [p for t, v in zip(target.elts, value.elts) for p in pairs(t, v)]
                parts = duration_parts.get(dotted(value.func)) if isinstance(value, ast.Call) else None
                if parts is not None:
                    return [(name, kind) for i, t in enumerate(target.elts) if (kind := parts.get(i))
                            for name in target_names(t)]
            kind = duration(value, tainted, inputs=False)
            return [(name, kind) for name in target_names(target)] if kind else []

        for target, value in assigns:
            if isinstance(target, ast.Name) and isinstance(value, ast.Call) and dotted(value.func) in duration_parts:
                pair_names[target.id] = dotted(value.func)
        changed = True
        while changed:
            changed = False
            for target, value in assigns:
                for name, kind in pairs(target, value):
                    if name not in duration_names:
                        duration_names.add(name)
                        later_names.update([name] if kind == "later" else [])
                        changed = True

    measures = {}  # {id(scope): (it subtracts or reads `.elapsed`, the names it calls)}

    def may_measure(root):
        """False when root's scope can hold no duration: it subtracts nothing, reads no `.elapsed` and calls no
        def that returns one."""
        if id(root) not in measures:
            nodes = scope_nodes(root)
            measures[id(root)] = (
                any(is_elapsed(n) or (isinstance(n, ast.BinOp) and isinstance(n.op, ast.Sub)) for n in nodes),
                {dotted(n.func) for n in nodes if isinstance(n, ast.Call)})
        own, names = measures[id(root)]
        return own or not names.isdisjoint(duration_defs) or not names.isdisjoint(duration_parts)

    def note_duration_defs():
        """The defs that return a duration, repeated once per def so a def that calls another is read."""
        defs = [n for n in order if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
        for _ in range(2):
            for fn in defs:
                returns = returns_of(fn)
                if not returns or not may_measure(fn):
                    continue
                tainted = scope_info(fn, outers.get(id(fn), frozenset()))[0]
                note_durations(fn, tainted)
                for r in returns:
                    if isinstance(r, ast.Tuple):
                        parts = {i: k for i, e in enumerate(r.elts) if (k := duration(e, tainted, inputs=False))}
                        if parts:
                            duration_parts[fn.name] = parts
                            part_counts[fn.name] = len(r.elts)
                    elif duration(r, tainted, inputs=False):
                        duration_defs[fn.name] = duration(r, tainted, inputs=False)

    def visit(root, outer):
        tainted, helpers, kids = scope_info(root, outer)
        nodes = scope_nodes(root)
        if any(isinstance(n, ast.Assert) or (isinstance(n, ast.Call) and getattr(
                n.func, "attr", getattr(n.func, "id", "")).startswith("assert")) for n in nodes):
            note_durations(root, tainted)
        fed.clear()
        beside = {}  # {name: the names bound with it, as in `epoch, text = ahead(2)`}
        for n in sorted((x for x in nodes if isinstance(x, ast.Assign)), key=lambda x: x.lineno):
            if isinstance(n.value, ast.Call):
                handed = {a.id for arg in n.value.args + [k.value for k in n.value.keywords] for a in walk(arg)
                          if isinstance(a, ast.Name)}
                handed = handed.union(*(beside.get(name, ()) for name in handed))
                for t in n.targets:
                    names = target_names(t)
                    for name in names:
                        fed[name], beside[name] = handed, names
        paired = split_brackets(nodes, tainted)
        for n in nodes:
            if id(n) in paired:
                continue
            if isinstance(n, ast.Assert) and holds_clock(n.test, tainted, True):
                found.add((n.lineno, "elapsed-assert"))
            elif isinstance(n, ast.Call):
                name = n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")
                if not name.startswith("assert"):
                    continue
                if name in PY_ORDERED and len(n.args) > 1:
                    up = name.startswith("assertGreater")
                    if floor(n.args[0 if up else 1], n.args[1 if up else 0], tainted):
                        continue
                if name in PY_EXACT:
                    read = any(exact_read(x, tainted) for x in assert_parts(n, name)[1:])
                else:
                    read = any(holds_clock(x, tainted, True, True, name in PY_ORDERED, name == "assertFalse")
                               for x in assert_parts(n, name))
                if read:
                    found.add((n.lineno, "elapsed-assert"))
        for kid in kids:
            visit(kid, frozenset(helpers))

    if clocked:
        number_params.update(number_param_loads(order, walk, is_clock))
        note_duration_defs()
        visit(tree, frozenset())
    found |= mixed_clocks(order)
    if budgets:
        found |= ms_budgets(order)
    found |= {(line, category) for line in found_loops for category in ("wait-cap", OWN_CAP)}
    return found, python_kept(text) if found else set()


def python_kept(text):
    """Lines whose real comment (a tokenizer COMMENT token, never string text) holds the keep marker."""
    kept = set()
    try:
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            if tok.type == tokenize.COMMENT:
                got = KEEP_MARKER["python"].search(tok.string)
                if got and got.group(1).strip():
                    kept.add(tok.start[0])
    except (tokenize.TokenError, SyntaxError):
        pass  # the lines read so far still count; any line not read lists, which is the safe side
    return kept


# ---- fixed numbers in source files (Python, through ast) -------------------------------------------

# A time or size word in a name of any case (`FOO_TIMEOUT`, `self.poll_interval`, `maxBytes`). S and MS count only as the
# last word of a name with more than one word (`POLL_S`, `wait_ms`), so a bare `s` or `ms` stays clean.
FIXED_WORDS = {"TIMEOUT", "POLL", "INTERVAL", "TTL", "AGE", "WAIT", "DELAY", "SLEEP", "LIMIT", "CAP", "MAX", "SIZE",
               "BYTES", "LINES", "TOKENS", "CHARS", "SECONDS", "MINUTES", "HOURS", "DAYS"}
FIXED_LAST_WORDS = {"S", "MS"}
FIXED_OPS = (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Pow, ast.Mod)
FIXED_CALLS = {"wait", "settimeout", "sleep"}  # a bare number as the first argument of one of these is a fixed time
ENV_READS = {"get", "getenv"}  # `os.environ.get("X", "30")`, `os.getenv("X", "30")`: the default is a literal


def fixed_name(name):
    """True for a name with a time or size word, such as FOO_TIMEOUT, max_bytes, self.poll_interval or POLL_S."""
    words = [w for w in re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name).upper().split("_") if w]
    if len(words) > 1 and words[-1] in FIXED_LAST_WORDS:
        return True
    return any(w in FIXED_WORDS or (w.endswith("S") and w[:-1] in FIXED_WORDS) for w in words)


def fixed_value(node):
    """True for a number literal, or a sum, product or the like of number literals (`10 * 60`), so a sum is no way round."""
    if py_number(node):
        return True
    if isinstance(node, ast.BinOp) and isinstance(node.op, FIXED_OPS):
        return fixed_value(node.left) and fixed_value(node.right)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        return fixed_value(node.operand)
    return False


def numeric_text(node):
    """True for a string literal that reads as a number (`"30"`): an env default is text until it is cast."""
    if not (isinstance(node, ast.Constant) and isinstance(node.value, str)):
        return False
    try:
        float(node.value)
    except ValueError:
        return False
    return True


def holds_literal(node):
    """True when the value is a fixed number: a literal, both arms of a conditional, a literal default in an env read,
    or one of those cast by int() or float(). A call to limits.limit(...) holds none, so it is clean."""
    if fixed_value(node):
        return True
    if isinstance(node, ast.IfExp):
        return holds_literal(node.body) and holds_literal(node.orelse)
    if isinstance(node, ast.Call):
        name = target_name(node.func)
        if name in ("int", "float") and len(node.args) == 1:
            return holds_literal(node.args[0])
        if name in ENV_READS and len(node.args) >= 2:
            return fixed_value(node.args[1]) or numeric_text(node.args[1])
    return False


def target_name(t):
    """The name an assignment target sets or a call names: a bare name, or the attribute of `self.X`; else None."""
    if isinstance(t, ast.Name):
        return t.id
    if isinstance(t, ast.Attribute):
        return t.attr
    return None


def default_pairs(args):
    """(argument name, default node) for each default in a function signature, positional and keyword-only."""
    pos = args.posonlyargs + args.args
    pairs = list(zip([a.arg for a in pos[len(pos) - len(args.defaults):]], args.defaults))
    pairs += [(a.arg, d) for a, d in zip(args.kwonlyargs, args.kw_defaults) if d is not None]
    return pairs


SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)


def own_nodes(root):
    """Every node of root's own scope. A nested function, class or lambda is yielded, but not entered."""
    todo = list(ast.iter_child_nodes(root))
    while todo:
        node = todo.pop()
        yield node
        if not isinstance(node, SCOPES):
            todo.extend(ast.iter_child_nodes(node))


def bound_names(node):
    """The names this one node binds in its scope: an assign target, a parameter, an import, a def or an except."""
    if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
        return [node.id]
    if isinstance(node, ast.arg):
        return [node.arg]
    if isinstance(node, (ast.Import, ast.ImportFrom)):
        return [(a.asname or a.name).split(".")[0] for a in node.names]
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.ExceptHandler)) and node.name:
        return [node.name]
    return []


def literal_bindings(tree):
    """{name: the statements that bind it} for each module name whose every module-level binding is a fixed number.
    A name bound any other way (a limits.limit(...) call, an import, a loop) or declared global is left out."""
    literal, binds = {}, {}  # literal: target node -> its statement, or None for a bare annotation
    for node in own_nodes(tree):
        for name in bound_names(node):
            binds.setdefault(name, []).append(node)
        if not isinstance(node, (ast.Assign, ast.AnnAssign)):
            continue
        for target in node.targets if isinstance(node, ast.Assign) else [node.target]:
            pairs = [(target, node.value)]
            if (isinstance(target, ast.Tuple) and isinstance(node.value, ast.Tuple)
                    and len(target.elts) == len(node.value.elts)):
                pairs = list(zip(target.elts, node.value.elts))
            for t, v in pairs:
                if v is None:
                    literal[t] = None
                elif holds_literal(v):
                    literal[t] = node
    declared = {n for g in ast.walk(tree) if isinstance(g, ast.Global) for n in g.names}
    found = {name: [literal[t] for t in nodes if literal[t]] for name, nodes in binds.items()
             if name not in declared and all(t in literal for t in nodes)}
    return {name: stmts for name, stmts in found.items() if stmts}


def timeout_names(node, shadowed=frozenset(), in_class=frozenset()):
    """The name node of each `timeout=NAME` whose NAME no enclosing scope binds itself. A class body's names reach
    only the calls in that body: a method reads past them."""
    if isinstance(node, ast.ClassDef):
        in_class = {n for child in own_nodes(node) for n in bound_names(child)}
    elif isinstance(node, SCOPES):
        shadowed = shadowed | {n for child in own_nodes(node) for n in bound_names(child)}
        in_class = frozenset()
    if isinstance(node, ast.Call):
        for kw in node.keywords:
            if kw.arg == "timeout" and isinstance(kw.value, ast.Name) and kw.value.id not in shadowed | in_class:
                yield kw.value
    for child in ast.iter_child_nodes(node):
        yield from timeout_names(child, shadowed, in_class)


def number_scopes(node, outer=frozenset(), in_class=(frozenset(), frozenset()), classes=None, own=None):
    """(node, names bound to a number there, the attribute texts that hold one) of each call and `while`. A name is
    a number by an assignment or a parameter default. `in_class` is (number names, all names) of the class body
    around a call; a method reads past them. `classes` maps a class name to its number names, `own` is the class
    whose `self` a method reads."""
    if classes is None:
        classes = {c.name: frozenset(literal_bindings(c)) for c in ast.walk(node) if isinstance(c, ast.ClassDef)}
    if isinstance(node, (ast.Module,) + SCOPES):
        bound = {n for child in own_nodes(node) for n in bound_names(child)}
        numbers = set(literal_bindings(node)) if not isinstance(node, ast.Lambda) else set()
        args = getattr(node, "args", None)
        if isinstance(args, ast.arguments):
            rebound = {t.id for n in own_nodes(node) if isinstance(n, ast.Assign) and not holds_literal(n.value)
                       for t in n.targets if isinstance(t, ast.Name)}
            around = (outer - in_class[1]) | in_class[0]  # a default is read in the scope around the def
            numbers |= {name for name, default in default_pairs(args)
                        if (fixed_value(default) or (isinstance(default, ast.Name) and default.id in around))
                        and name not in rebound}
        if isinstance(node, ast.ClassDef):
            in_class, own = (numbers, bound), node.name
        else:
            outer, in_class = (outer - bound) | numbers, (frozenset(), frozenset())
    if isinstance(node, (ast.Call, ast.While)):
        attrs = {"%s.%s" % (cls, name) for cls, names in classes.items() for name in names}
        attrs |= {"%s.%s" % (me, name) for me in ("self", "cls") for name in classes.get(own, ())}
        yield node, (outer - in_class[1]) | in_class[0], attrs
    for child in ast.iter_child_nodes(node):
        yield from number_scopes(child, outer, in_class, classes, own)


def attribute_text(node):
    """`base.name` for an attribute of a bare name, else None."""
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
        return "%s.%s" % (node.value.id, node.attr)
    return None


def scan_fixed_numbers(text):
    """(findings as (line, "fixed-number") pairs, lines whose statement or argument holds the keep marker).
    A finding is an assignment of a number to a name with a time or size word, a function default for such a name, a
    `timeout=<number>` argument, a `timeout=NAME` argument where the module binds NAME to a number and no inner scope
    shadows it, or a bare number as the first argument of `.wait(`, `.settimeout(` or `sleep(`. A value read from
    limits.limit(...) is a call, not a number, so it is never a finding. The keep marker on the statement that binds
    NAME keeps the `timeout=NAME` line too."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # an odd escape in a string is a warning, not a reason to skip the file
        tree = ast.parse(text)
    marked = python_kept(text)
    found, kept = set(), set()

    def add(line, first, last):
        found.add((line, FIXED))
        if any(first <= n <= last for n in marked):
            kept.add(line)

    for node in ast.walk(tree):
        if isinstance(node, (ast.Assign, ast.AnnAssign)) and node.value is not None and holds_literal(node.value):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if any(fixed_name(n) for n in (target_name(t) for t in targets) if n):
                add(node.lineno, node.lineno, node.end_lineno or node.lineno)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            for name, default in default_pairs(node.args):
                if fixed_name(name) and holds_literal(default):
                    add(default.lineno, default.lineno, default.end_lineno or default.lineno)
        elif isinstance(node, ast.Call):
            for kw in node.keywords:
                if kw.arg == "timeout" and fixed_value(kw.value):
                    add(kw.value.lineno, kw.value.lineno, kw.value.end_lineno or kw.value.lineno)
            if target_name(node.func) in FIXED_CALLS and node.args and fixed_value(node.args[0]):
                add(node.args[0].lineno, node.args[0].lineno, node.args[0].end_lineno or node.args[0].lineno)
    bindings = literal_bindings(tree)
    for name in timeout_names(tree):
        for stmt in bindings.get(name.id, ()):
            add(name.lineno, name.lineno, name.end_lineno or name.lineno)
            if any(stmt.lineno <= n <= (stmt.end_lineno or stmt.lineno) for n in marked):
                kept.add(name.lineno)
    return found, kept


# ---- JS and TS: one-pass masker, then patterns -------------------------------------------------------

_RE_PREV = set("(,=:[!&|?{};+-*%<>~^")
_RE_WORDS = {"return", "typeof", "case", "do", "else", "in", "of", "yield", "await", "delete", "void",
             "throw", "new"}


def mask_js(src, comments=None):
    """src with every comment and every string, template or regex body blanked. Same length, same newlines.
    Quote and backtick delimiters stay. A list passed as `comments` gets the (start, end) of each `//` comment."""
    n = len(src)
    out = list(src)
    template_parts = []  # brace depth at each open `${`
    depth = 0
    last, word = "", ""  # last significant code char, and the identifier ending there
    i = 0

    def blank(a, b):
        for k in range(a, b):
            if out[k] not in "\r\n":
                out[k] = " "

    def template(k):
        """Blank template text from k. Returns (next index, True when it stopped at a `${`)."""
        while k < n:
            ch = src[k]
            if ch == "\\":
                blank(k, min(k + 2, n))
                k += 2
            elif ch == "`":
                return k + 1, False
            elif ch == "$" and src[k + 1:k + 2] == "{":
                template_parts.append(depth)
                return k + 2, True
            else:
                blank(k, k + 1)
                k += 1
        return n, False

    def string_end(k, q):
        """Index after the closing quote of the string opened at k, or -1 when the line ends first."""
        k += 1
        while k < n:
            ch = src[k]
            if ch == "\\":
                k += 3 if src[k + 1:k + 3] == "\r\n" else 2
            elif ch == q:
                return k + 1
            elif ch == "\n":
                return -1
            else:
                k += 1
        return -1

    def regex_end(k):
        """(index of the closing slash, index after the flags) of the regex opened at k, or None."""
        k += 1
        in_class = False
        while k < n:
            ch = src[k]
            if ch == "\\":
                k += 2
                continue
            if ch == "\n":
                return None
            if ch == "[":
                in_class = True
            elif ch == "]":
                in_class = False
            elif ch == "/" and not in_class:
                end = k + 1
                while end < n and src[end].isalpha():
                    end += 1
                return k, end
            k += 1
        return None

    while i < n:
        c = src[i]
        if c in " \t\r\n\f\v":
            i += 1
            continue
        d = src[i + 1] if i + 1 < n else ""
        if c == "/" and d == "/":
            j = src.find("\n", i)
            j = n if j < 0 else j
            if comments is not None:
                comments.append((i, j))
            blank(i, j)
            i = j
            continue
        if c == "/" and d == "*":
            j = src.find("*/", i + 2)
            j = n if j < 0 else j + 2
            blank(i, j)
            i = j
            continue
        if c == "`":
            i, in_template_part = template(i + 1)
            last, word = ("{", "") if in_template_part else ("`", "")
            continue
        if c in "'\"":
            j = string_end(i, c)
            if j > 0:
                blank(i + 1, j - 1)
                i = j
            else:
                i += 1  # a lone quote in text such as JSX: not a string
            last, word = c, ""
            continue
        if c == "/":
            span = regex_end(i) if (last == "" or last in _RE_PREV or word in _RE_WORDS) else None
            if span:
                blank(i + 1, span[0])
                i = span[1]
                last, word = ")", ""
            else:
                i += 1
                last, word = "/", ""
            continue
        if c.isalnum() or c in "_$":
            j = i
            while j < n and (src[j].isalnum() or src[j] in "_$"):
                j += 1
            word, last = src[i:j], src[j - 1]
            i = j
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            if template_parts and depth == template_parts[-1]:
                template_parts.pop()
                i, in_template_part = template(i + 1)
                last, word = ("{", "") if in_template_part else ("`", "")
                continue
            depth = max(depth - 1, 0)
        last, word = c, ""
        i += 1
    return "".join(out)


JS_CLOCK = re.compile(r"(?<![\w$])(?:Date\.now|performance\.now)\s*\(|(?<![\w$])process\.hrtime(?:\.bigint)?\s*\("
                      r"|(?<![\w$])new\s+Date\s*\(\s*\)")
JS_PASS_THROUGH = {"round", "floor", "ceil", "trunc", "abs", "max", "min", "Number", "parseInt", "parseFloat",
                   "BigInt", "hrtime"}
JS_DECL = re.compile(r"(?<![\w$.])(?:const|let|var)\s+(?=[A-Za-z_$])")
JS_ASSERT = re.compile(r"(?<![\w$.])(?:expect|assert)(?:\s*\.\s*[A-Za-z_$][\w$]*)*\s*\(")
JS_TEST_HEAD = re.compile(r"(?<![\w$.])(?:it|test|describe)\b")
JS_TEST_MODS = {"only", "skip", "concurrent", "fails", "todo", "sequential", "serial", "failing", "each"}
JS_MOD = re.compile(r"\.\s*([A-Za-z_$][\w$]*)")
JS_TIMEOUT_KEY = re.compile(r"(?<![\w$])timeout\s*:")


_JS_ASYNC = re.compile(r"\s*(?:async(?![\w$])\s*)?")
_JS_FUNCTION = re.compile(r"function(?![\w$])\s*\*?\s*[\w$]*\s*")
_JS_ARROW_AFTER_PARAMS = re.compile(r"\s*(?::[^;{}]*?)?=>")
_JS_ARROW_ONE_PARAM = re.compile(r"[A-Za-z_$][\w$]*\s*=>")
_JS_CONTROL = {"if", "for", "while", "switch", "catch", "with"}


def skip_generics(m, i, end):
    """Index after a `<...>` type parameter list that starts at m[i], and the space after it; else i."""
    if not m.startswith("<", i):
        return i
    depth, k = 0, i
    while k < end:
        if m.startswith("=>", k):
            k += 2
            continue
        if m[k] == "<":
            depth += 1
        elif m[k] == ">":
            depth -= 1
            if depth == 0:
                k += 1
                while k < end and m[k] in " \t\r\n":
                    k += 1
                return k
        k += 1
    return i


def js_opens_function(m, o):
    """True when the `{` at m[o] opens the body of an arrow, a function or a method, not a block or an object."""
    k = o - 1
    while k >= 0 and m[k] in " \t\r\n":
        k -= 1
    if k >= 1 and m[k - 1:k + 1] == "=>":
        return True
    if k < 0 or m[k] != ")":
        return False
    p = find_open(m, k)
    word = re.search(r"[\w$]+\s*$", m[max(0, p - 40):max(p, 0)])
    return not (word and word.group().strip() in _JS_CONTROL)


def js_function_returns(m, start, end):
    """None when the initializer m[start:end] is not an arrow or a function expression. Else the spans of the
    values it returns: its expression body, or each `return` of its block body at that body's own level.
    The parameter list is bracket-matched, so a TS type, a generic or a default call in it parses."""
    i = _JS_ASYNC.match(m, start, end).end()
    fn = _JS_FUNCTION.match(m, i, end)
    if fn:
        i = skip_generics(m, fn.end(), end)
        close = find_close(m, i) if m.startswith("(", i) else -1
        body = m.find("{", close, end) if 0 <= close < end else -1
        return block_returns(m, body, js_opens_function) if body >= 0 else None
    i = skip_generics(m, i, end)
    if m.startswith("(", i):
        close = find_close(m, i)
        arrow = _JS_ARROW_AFTER_PARAMS.match(m, close + 1, end) if 0 <= close < end else None
    else:
        arrow = _JS_ARROW_ONE_PARAM.match(m, i, end)
    if not arrow:
        return None
    j = arrow.end()
    while j < end and m[j] in " \t\r\n":
        j += 1
    if m.startswith("{", j):
        return block_returns(m, j, js_opens_function)
    if js_function_returns(m, j, end) is not None:
        return []  # it returns a function, and calling that is not a clock reading
    return [(j, end)]


def parse_test_head(m, i):
    """Index of the `(` that opens the argument list of an it/test/describe call whose name ends at i."""
    n = len(m)
    while True:
        j = i
        while j < n and m[j] in " \t\r\n":
            j += 1
        if j >= n:
            return None
        if m[j] == ".":
            mod = JS_MOD.match(m, j)
            if not mod or mod.group(1) not in JS_TEST_MODS:
                return None
            i = mod.end()
            if mod.group(1) == "each":  # the table call, or a template table, comes before the test call
                k = i
                while k < n and m[k] in " \t\r\n":
                    k += 1
                if k < n and m[k] == "(":
                    close = find_close(m, k)
                elif k < n and m[k] == "`":
                    close = m.find("`", k + 1)
                else:
                    return None
                if close < 0:
                    return None
                i = close + 1
            continue
        return j if m[j] == "(" else None


JS_EXACT = re.compile(r"assert\s*\.\s*(?:equal|strictEqual|deepEqual|deepStrictEqual)\s*\(")
JS_MATCHER = re.compile(r"\s*(?:\.\s*(?:resolves|rejects)\s*)?(\.\s*not\s*)?\.\s*(toBe|toEqual|toStrictEqual"
                        r"|toBeGreaterThan|toBeGreaterThanOrEqual|toBeLessThan|toBeLessThanOrEqual)\s*\(")


def js_asserted(lang, mm, a, b, close):
    """True when the JS assert whose head is mm, asserted range [a, b) and `)` at close bounds a clock."""
    m = lang.m
    head = mm.group()
    if head.startswith("expect"):
        matcher = JS_MATCHER.match(m, close + 1)
        if matcher:
            negated, name = bool(matcher.group(1)), matcher.group(2)
            end = find_close(m, matcher.end() - 1)
            arg = (matcher.end(), end)
            if "Than" in name:
                up = ("Greater" in name) != negated
                if end >= 0 and lang.floor(*(((a, b), arg) if up else (arg, (a, b)))):
                    return False
                return lang.reads(a, b)
            value = m[arg[0]:arg[1]].strip()
            if value in ("true", "false"):
                return lang.condition(a, b, negated != (value == "false"))
            return lang.exact(a, b)
        return lang.reads(a, b)
    if JS_EXACT.fullmatch(head):
        return lang.exact(a, b)
    if len(split_args(m, a, b)) == 1:
        return lang.condition(a, b)
    return lang.reads(a, b)


def virtual_spans(m):
    """The spans of a JS text whose waits run on the virtual clock: from an `installClock()` that runs outside every
    function to the next such `uninstallClock()`, and the block of a `beforeEach` that calls `installClock`."""
    spans, start = [], None
    for hit in re.finditer(r"(?<![\w$.])(un)?[iI]nstallClock\s*\(", m):
        word = m[hit.start():hit.end()]
        if (not word.startswith(("installClock", "uninstallClock"))
                or m.endswith("function", 0, last_before(m, hit.start()) + 1)):
            continue
        if any(js_opens_function(m, o) for o in enclosing_braces(m, 0, hit.start())):
            continue
        if not hit.group(1):
            start = hit.end() if start is None else start
        elif start is not None:
            spans.append((start, hit.start()))
            start = None
    for hit in re.finditer(r"(?<![\w$.])beforeEach\s*\(", m):
        close = find_close(m, hit.end() - 1)
        if close >= 0 and re.compile(r"(?<![\w$.])installClock(?![\w$])").search(m, hit.end(), close):
            spans.append(block_ranges(m, [hit.start()])[hit.start()])
    return spans


def raced_timer_arms(m):
    """The spans of the `new Promise` timer arms of each `Promise.race([...])` that has another arm that is work."""
    def timer(a, b):
        head = re.compile(r"new\s+Promise(?![\w$])\s*").match(m, a)
        if not head:
            return False
        i = skip_generics(m, head.end(), b)
        return m.startswith("(", i) and find_close(m, i) == b - 1 and re.compile(r"(?<![\w$])setTimeout\s*\(").search(m, i, b) is not None

    found = []
    for race in re.finditer(r"(?<![\w$])Promise\s*\.\s*race\s*\(\s*\[", m):
        close = find_close(m, race.end() - 1)
        if close < 0:
            continue
        arms = [trimmed(m, a, b) for a, b in split_args(m, race.end(), close)]
        timers = [(a, b) for a, b in arms if timer(a, b)]
        if any(a < b and (a, b) not in timers for a, b in arms):
            found += timers
    return found


_JS_LISTEN = re.compile(r"\.\s*(?:on|once|addListener|addEventListener)\s*\(")
_JS_CALLBACK = re.compile(r"(?:async\s+)?(?:(?:\([^()]*\)|[A-Za-z_$][\w$]*)\s*(?::[^=;{}]*)?=>|function\s*[\w$]*\s*\([^()]*\)(?=\s*\{))\s*")
_JS_CLEARS = re.compile(r"(?:clearTimeout|clearInterval|[\w$.?]+\.\s*(?:off|removeListener|removeEventListener|removeAllListeners))\s*\(")


def statements(m, a, b):
    """Trimmed spans of the statements of m[a:b]: each ends at a `;`, or at a line end that nothing continues, outside
    every bracket."""
    found, depth, start = [], 0, a
    for tok in re.compile(r"[()\[\]{};\n]").finditer(m, a, b):
        ch = tok.group()
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif depth == 0:
            if ch == "\n":
                before = m[start:tok.start()].rstrip()
                after = re.compile(r"\s*").match(m, tok.end()).end()
                if not before or before[-1] in "+-*/%&|=<?:.," or re.compile(
                        r"[.?:&|+*/=]|else(?![\w$])|catch(?![\w$])").match(m, after, b):
                    continue
            found.append(trimmed(m, start, tok.start()))
            start = tok.end()
    found.append(trimmed(m, start, b))
    return [(x, y) for x, y in found if x < y]


def whole_call(m, head, a, b):
    """The match of `head`, a pattern that ends at a `(`, when m[a:b] is that one call and nothing else."""
    hit = head.match(m, a, b)
    return hit if hit and find_close(m, hit.end() - 1) == b - 1 else None


def only_fails(m, a, b, reject):
    """True when failing is all the timer callback m[a:b] does: each statement rejects the promise, throws, calls
    `fail` or `assert.fail`, or ends the process with an error. Clearing a timer or a listener beside that is allowed."""
    a, b = trimmed(m, a, b)
    fails = (r"%s|" % re.escape(reject) if reject else "") + r"assert\s*\.\s*fail|fail"
    if re.fullmatch(fails, m[a:b]):
        return True
    head = _JS_CALLBACK.match(m, a, b)
    if not head:
        return False
    a = head.end()
    if m.startswith("{", a) and find_close(m, a) == b - 1:
        a, b = a + 1, b - 1
    call = re.compile(r"(?:(?:return|void)\s+)?(?:(?<![\w$.])(?:%s)|process\s*\.\s*(exit))\s*(?:\?\.)?\s*\(" % fails)
    failed = False
    for x, y in statements(m, a, b):
        hit = whole_call(m, call, x, y)
        code = m[hit.end():y - 1].strip() if hit else ""
        if re.compile(r"throw(?![\w$])").match(m, x, y) or (hit and (not hit.group(1) or (is_num(code) and code != "0"))):
            failed = True
        elif not whole_call(m, _JS_CLEARS, x, y):
            return False
    return failed


def capped_timers(m):
    """The positions of each `setTimeout` that only caps a wait: its callback only fails, and what is awaited can still
    end the wait the good way: in a `new Promise` executor, a listener of the same executor resolves it."""
    promises = []  # (start of the executor, its close, the name of reject, True when a listener resolves)
    for promise in re.finditer(r"(?<![\w$.])new\s+Promise(?![\w$])\s*", m):
        i = skip_generics(m, promise.end(), len(m))
        close = find_close(m, i) if m.startswith("(", i) else -1
        if close < 0:
            continue
        head = re.compile(r"\s*(?:async\s+)?(?:function\s*)?(?:\(([^()]*)\)|([A-Za-z_$][\w$]*))").match(m, i + 1, close)
        if not head:
            continue
        names = [p.split(":")[0].strip() for p in (head.group(1) or head.group(2) or "").split(",") if p.strip()]
        heard = False
        if names:
            resolve = re.compile(r"(?<![\w$.])%s(?![\w$])" % re.escape(names[0]))
            timers = [(t.start(), find_close(m, t.end() - 1))
                      for t in re.compile(r"(?<![\w$.])setTimeout\s*\(").finditer(m, head.end(), close)]
            for hit in _JS_LISTEN.finditer(m, head.end(), close):
                end = find_close(m, hit.end() - 1)
                if end >= 0 and any(not any(s <= use.start() < e for s, e in timers)
                                    for use in resolve.finditer(m, hit.end(), end)):
                    heard = True
                    break
        promises.append((i, close, names[1] if len(names) > 1 else "", heard))

    found = set()
    for timer in re.finditer(r"(?<![\w$.])setTimeout\s*\(", m):
        close = find_close(m, timer.end() - 1)
        if close < 0:
            continue
        around = max((p for p in promises if p[0] < timer.start() < p[1]), default=None)
        heard = around is None or around[3]
        if heard and only_fails(m, *split_args(m, timer.end(), close)[0], around[2] if around else ""):
            found.add(timer.start())
    return found


def js_argument_key(m, pos):
    """True when pos sits in an object literal passed to a call, not in a destructuring or a parameter list."""
    braces = enclosing_braces(m, 0, pos)
    if not braces:
        return False
    brace = braces[-1]
    before, close = m[:brace].rstrip(), find_close(m, brace)
    if close < 0 or not before.endswith(("(", ",")) or not m[close + 1:].lstrip().startswith((")", ",")):
        return False
    depth = 0
    for i in range(brace - 1, -1, -1):
        if m[i] in ")]}":
            depth += 1
        elif m[i] in "([{":
            if depth == 0:
                end = find_close(m, i)
                return m[i] == "(" and end >= 0 and not _JS_AFTER_PARAMS.match(m, end + 1)
            depth -= 1
    return False


def scan_js(text):
    comments = []
    m = mask_js(text, comments)
    hits = Hits(m)
    fake_clock = re.search(r"(?<![\w$])useFakeTimers\s*\(", m) is not None
    claimed = []  # character ranges whose `timeout:` a test-cap finding already holds
    lang = Lang(m, JS_DECL, JS_CLOCK, JS_PASS_THROUGH, js_function_returns)
    polls = Polls(lang, js_loops, js_opens_function, "js")
    virtual = virtual_spans(m)
    capped = capped_timers(m)
    raced = raced_timer_arms(m)
    caps = Bounds(lang, JS_DECL, lambda: js_params(m))
    caps.clock_caps(hits, js_loops(m))

    def cap(pos, expr):
        """List a wait-cap at pos when `expr`, its bound, is a number: written here, or bound to a name."""
        written = caps.written(expr, pos)
        if written or is_num(expr):
            hits.add(pos, "wait-cap")
        if written:
            hits.add(pos, OWN_CAP)

    def wait(pos, on_virtual_clock=False):
        """List a wait at pos. `on_virtual_clock` says that it is one the installed virtual clock drives."""
        if polls.capped(pos):
            hits.add(pos, "wait-cap")
        elif not (on_virtual_clock and any(a <= pos < b for a, b in virtual)):
            hits.add(pos, "sleep")

    def args_of(open_idx):
        close = find_close(m, open_idx)
        return None if close < 0 else (close, split_args(m, open_idx + 1, close))

    if not fake_clock:  # under a fake clock nothing really waits
        for mm in re.finditer(r"(?<![\w$])setTimeout\s*\(", m):
            before = m[max(0, mm.start() - 80):mm.start()]
            if before.endswith("jest."):
                continue
            got = args_of(mm.end() - 1)
            if not got:
                continue
            spans = got[1]
            awaited = re.search(r"(?<![\w$])await\s+(?:[\w$]+\s*\.\s*)*$", before) is not None
            if (awaited and is_num(m[spans[0][0]:spans[0][1]], True)) or (
                    len(spans) >= 2 and is_num(m[spans[-1][0]:spans[-1][1]], True)):
                if mm.start() in capped or any(a <= mm.start() < b for a, b in raced):
                    hits.add(mm.start(), "wait-cap")
                    hits.add(mm.start(), OWN_CAP)
                else:
                    wait(mm.start(), True)
        for mm in re.finditer(r"(?<![\w$])await\s+(sleep|delay|wait|setTimeoutPromise)\s*\(", m):
            got = args_of(mm.end() - 1)
            if got and is_num(m[got[1][0][0]:got[1][0][1]], True):
                wait(mm.start(), mm.group(1) == "sleep")
        for mm in re.finditer(r"(?<![\w$])waitForTimeout\s*\(", m):
            got = args_of(mm.end() - 1)
            if got and is_num(m[got[1][0][0]:got[1][0][1]], True):
                wait(mm.start())
        for mm in re.finditer(r"(?<![\w$])Atomics\s*\.\s*wait\s*\(", m):
            got = args_of(mm.end() - 1)
            if got and is_num(m[got[1][-1][0]:got[1][-1][1]], True):
                wait(mm.start())

    # A `sleep` child waits for real, also under a fake clock. `spawn` is async and starts a stand-in: no hit.
    for mm in re.finditer(r"(?<![\w$])(execSync|spawnSync|execFileSync)\s*\(", m):
        got = args_of(mm.end() - 1)
        if not got:
            continue
        s, e = got[1][0]
        literal = text[s:e].strip()
        if len(literal) < 2 or literal[0] not in "'\"`" or literal[-1] != literal[0]:
            continue
        if (shell_string_sleeps(literal[1:-1]) if mm.group(1) == "execSync" else literal[1:-1] == "sleep"):
            wait(mm.start())

    for mm in JS_ASSERT.finditer(m):
        got = args_of(mm.end() - 1)
        if got:
            a, b = asserted_range(m, mm.end() - 1, got[0])
            if js_asserted(lang, mm, a, b, got[0]):
                hits.add(mm.start(), "elapsed-assert")

    for mm in re.finditer(r"(?<![\w$])jest\s*\.\s*setTimeout\s*\(|(?<![\w$])this\s*\.\s*timeout\s*\(", m):
        hits.add(mm.start(), "test-cap")
    for mm in re.finditer(r"(?<![\w$])vi\s*\.\s*setConfig\s*\(", m):
        got = args_of(mm.end() - 1)
        if got and re.search(r"(?<![\w$])testTimeout(?![\w$])", m[mm.end():got[0]]):
            hits.add(mm.start(), "test-cap")
            claimed.append((mm.end(), got[0]))
    for mm in re.finditer(r"(?<![\w$])testTimeout\s*:", m):
        if not any(a <= mm.start() < b for a, b in claimed):
            hits.add(mm.start(), "test-cap")
    closes = bracket_pairs(m)[0]
    for head in JS_TEST_HEAD.finditer(m):
        open_idx = parse_test_head(m, head.end())
        got = args_of(open_idx) if open_idx in closes else None
        if not got:
            continue
        spans = got[1]
        capped = len(spans) >= 2 and is_num(m[spans[-1][0]:spans[-1][1]])
        for s, e in spans:
            if m[s:e].lstrip().startswith("{"):
                for key in JS_TIMEOUT_KEY.finditer(m, s, e):
                    capped = True
                    claimed.append((key.start(), key.end()))
        if capped:
            hits.add(head.start(), "test-cap")

    for mm in JS_TIMEOUT_KEY.finditer(m):
        if any(a <= mm.start() < b for a, b in claimed):
            continue
        end = re.compile(r"[,})\]\n]").search(m, mm.end())
        cap(mm.start(), m[mm.end():end.start() if end else len(m)])
    for mm in re.finditer(r"(?<=[{,])\s*(timeout)\s*(?=[,}])", m):
        pos = mm.start(1)
        if not any(a <= pos < b for a, b in claimed) and js_argument_key(m, pos) and caps.written("timeout", pos):
            hits.add(pos, "wait-cap")
            hits.add(pos, OWN_CAP)
    for mm in re.finditer(r"(?<![\w$])AbortSignal\s*\.\s*timeout\s*\(", m):
        got = args_of(mm.end() - 1)
        if got:
            cap(mm.start(), m[got[1][0][0]:got[1][0][1]])
    return hits.found, kept_lines(text, comments, KEEP_MARKER["js"])


# ---- Swift: one-pass masker, then patterns -----------------------------------------------------------

SWIFT_CLOCK = re.compile(
    r"(?<![\w$])Date\s*\(\s*\)|(?<![\w$])Date\.now\b|CFAbsoluteTimeGetCurrent\s*\(|DispatchTime\s*\.\s*now\s*\("
    r"|ProcessInfo\s*\.\s*processInfo\s*\.\s*systemUptime|mach_absolute_time\s*\("
    r"|\b(?:Continuous|Suspending)Clock\b|\.timeIntervalSinceNow\b|\.duration\s*\(\s*to\s*:"
    # `.now` reads a clock as a side of an interval; an interval between two dates of neither kind reads none
    r"|\.timeIntervalSince\s*\(\s*[\w.]*\.now\b|\.now\b(?=\s*\.\s*timeIntervalSince)"
    r"|\bclock\s*\.\s*measure\b")
SWIFT_PASS_THROUGH = {"abs", "max", "min", "round", "floor", "ceil", "trunc", "Double", "Int", "Float", "CGFloat",
                      "timeIntervalSince", "distance", "duration", "advanced"}
SWIFT_DECL = re.compile(r"(?<![\w$.])(?:let|var)\s+(?=[A-Za-z_])")
SWIFT_ASSERT = re.compile(r"(?<![\w$])(?:XCTAssert\w*|#expect|#require)\s*\(")


def mask_swift(src, comments=None):
    """src with every comment and every string body blanked, interpolation holes included. Same length,
    same newlines. String delimiters stay. A list passed as `comments` gets the (start, end) of each `//` comment."""
    n = len(src)
    out = list(src)

    def blank(a, b):
        for k in range(a, b):
            if out[k] not in "\r\n":
                out[k] = " "

    def raw_start(k):
        while k < n and src[k] == "#":
            k += 1
        return k < n and src[k] == '"'

    def skip_interpolation(k):
        """Index after the `)` that closes an interpolation whose body starts at k."""
        d = 1
        while k < n and d:
            ch = src[k]
            if ch == "(":
                d += 1
            elif ch == ")":
                d -= 1
            elif ch == '"' or (ch == "#" and raw_start(k)):
                k = string_span(k)[2]
                continue
            k += 1
        return k

    def string_span(k):
        """(body start, body end, index after the string) for the string whose `#`s or quote start at k."""
        hashes = 0
        while src[k] == "#":
            hashes += 1
            k += 1
        triple = src.startswith('"""', k)
        body = k + (3 if triple else 1)
        close = ('"' * (3 if triple else 1)) + "#" * hashes
        esc = "\\" + "#" * hashes
        p = body
        while p < n:
            if src.startswith(esc, p):
                p = skip_interpolation(p + len(esc) + 1) if src.startswith("(", p + len(esc)) else p + len(esc) + 1
                continue
            if src.startswith(close, p):
                return body, p, p + len(close)
            if not triple and src[p] == "\n":
                return body, p, p  # a one-line string that never closes ends with its line
            p += 1
        return body, n, n

    i = 0
    while i < n:
        c = src[i]
        d = src[i + 1] if i + 1 < n else ""
        if c == "/" and d == "/":
            j = src.find("\n", i)
            j = n if j < 0 else j
            if comments is not None:
                comments.append((i, j))
            blank(i, j)
            i = j
        elif c == "/" and d == "*":
            depth, k = 1, i + 2
            while k < n and depth:
                if src.startswith("/*", k):
                    depth += 1
                    k += 2
                elif src.startswith("*/", k):
                    depth -= 1
                    k += 2
                else:
                    k += 1
            blank(i, k)
            i = k
        elif c == '"' or (c == "#" and raw_start(i)):
            start, end, after = string_span(i)
            blank(start, end)
            i = max(after, i + 1)
        else:
            i += 1
    return "".join(out)


_SWIFT_IN = re.compile(r"[()\[\]{}]|(?<![\w$])in(?![\w$])")
_SWIFT_NOT_HEADER = re.compile(r"(?<![\w$])(?:for|let|var|if|while|guard|return|case|switch)(?![\w$])|;")
_SWIFT_CONTROL = re.compile(r"\s*(?:\}\s*)?(?:if|guard|for|while|switch|do|else|repeat|catch|defer)(?![\w$])"
                            r"|.*(?<![\w$])else\s*$", re.S)


def swift_opens_function(m, o):
    """True when the `{` at m[o] opens a closure or a function body, not the block of a control statement."""
    k = o - 1
    while k >= 0 and m[k] not in "\n;{}":
        if m[k] in ")]":  # step over the bracket, and any closure or line break in it
            k = max(find_open(m, k), 0)
        k -= 1
    return not _SWIFT_CONTROL.match(m[k + 1 if k < 0 or m[k] != "}" else k:o])


def swift_function_returns(m, start, end):
    """None when the initializer m[start:end] is not a closure literal that nothing calls on the spot. Else
    the spans of the values it returns: each `return` at its own level, or else its one expression. The
    `params in` header is left out, so a clock type in it reads nothing."""
    open_idx = start
    while open_idx < end and m[open_idx] in " \t\r\n":
        open_idx += 1
    if not (open_idx < end and m[open_idx] == "{"):
        return None
    close = find_close(m, open_idx)
    if close < 0 or m[close + 1:end].strip():
        return None
    body, depth = open_idx + 1, 0
    for tok in _SWIFT_IN.finditer(m, open_idx + 1, close):
        word = tok.group()
        if word in "([{":
            depth += 1
        elif word in ")]}":
            depth -= 1
        elif depth == 0:
            if not _SWIFT_NOT_HEADER.search(m, open_idx + 1, tok.start()):
                body = tok.end()
            break
    spans = block_returns(m, open_idx, swift_opens_function)
    spans = [(a, b) for a, b in spans if a >= body]
    if spans:
        return spans
    s = body
    while s < close and m[s] in " \t\r\n":
        s += 1
    e = scan_expr(m, s)
    if s >= close or m[e:close].strip() or re.match(r"(?:let|var)(?![\w$])", m[s:e]):
        return []
    return [(s, e)]


def swift_asserted(lang, mm, a, b, close):
    """True when the Swift assert whose head is mm, asserted range [a, b) and `)` at close bounds a clock."""
    m = lang.m
    name = mm.group().rstrip("( \t\r\n")
    args = split_args(m, a, b)
    ordered = re.fullmatch(r"XCTAssert(Greater|Less)Than(?:OrEqual)?", name)
    if ordered and len(args) > 1:
        greater, lesser = args[:2] if ordered.group(1) == "Greater" else args[1::-1]
        return not lang.floor(greater, lesser) and lang.reads(a, b)
    if name == "XCTAssertEqual" and not re.compile(r"(?<![\w])accuracy\s*:").search(m, mm.end(), close):
        return lang.exact(a, b)
    if name in ("XCTAssert", "XCTAssertTrue", "XCTAssertFalse", "#expect", "#require") and len(args) == 1:
        return lang.condition(a, b, name == "XCTAssertFalse")
    return lang.reads(a, b)


_SWIFT_FUNC = re.compile(r"(?<![\w$.])func\s+([A-Za-z_]\w*)")
# A helper gives back one number: a struct or a tuple that holds a time would make each of its fields a clock.
_SWIFT_SCALAR = re.compile(r"->\s*(?:Double|Float|Int|Duration|TimeInterval|CFTimeInterval|CFAbsoluteTime)\s*\??\s*$")


def swift_lang(m):
    """The Lang of a Swift text, which also reads a clock through a function of the file that returns a duration."""
    lang = Lang(m, SWIFT_DECL, SWIFT_CLOCK, SWIFT_PASS_THROUGH, swift_function_returns)
    if not SWIFT_CLOCK.search(m):
        return lang
    helpers = set()
    for func in _SWIFT_FUNC.finditer(m):
        brace = header_brace(m, func.end())
        close = find_close(m, brace) if brace >= 0 else -1
        if close >= 0 and _SWIFT_SCALAR.search(m, func.end(), brace) and any(lang.duration(a, b) for a, b in swift_function_returns(m, brace, close + 1) or ()):
            helpers.add(func.group(1))
    if not helpers:
        return lang
    call = r"(?:(?<![\w$.])|(?<=self\.)|(?<=Self\.))(?<!func )(?:%s)\s*\(" % "|".join(sorted(helpers))
    return Lang(m, SWIFT_DECL, re.compile(SWIFT_CLOCK.pattern + "|" + call), SWIFT_PASS_THROUGH,
                swift_function_returns, re.compile(call))


_SWIFT_ALARM = re.compile(r"(?<![\w$.])let\s+([A-Za-z_]\w*)\s*=\s*Task(?:\s*\.\s*detached)?\s*(?:\([^()]*\))?\s*(?=\{)")


_SWIFT_FAILS = re.compile(r"(?:XCTFail|fatalError|preconditionFailure|assertionFailure|Issue\s*\.\s*record)\s*\(")


_SWIFT_NAP = re.compile(r"(?<![\w$.])(?:(?:Task|Thread)\s*\.\s*)?u?sleep\s*\(")
_SWIFT_NAP_LINE = re.compile(r"(?:_\s*=\s*)?(?:try\s*[?!]?\s*)?(?:await\s+)?(?:(?:Task|Thread)\s*\.\s*)?u?sleep\s*\(")
_SWIFT_CLOSURE_HEAD = re.compile(r"\s*(?:@\w+\s+)*(?:\[[^\]]*\]\s*)?(?:@\w+\s+)*in(?![\w$])")


def exit_setters(m, start, brace):
    """A pattern for each assignment that ends the loop whose test is m[start:brace]: a flag that is one way out,
    beside what the loop awaits, or a deadline that the test compares the clock with."""
    terms = [m[a:b].strip() for a, b in split_top(m, start, brace, ("&&", ","))]
    name = r"(?<![\w$.])(?:self\s*\.\s*)?%s\s*=(?!=)\s*"
    found = []
    if len(terms) > 1:
        for term in terms:
            flag = re.fullmatch(r"(!?)\s*(?:self\s*\.\s*)?([A-Za-z_]\w*)", term)
            if flag:
                found.append(name % flag.group(2) + ("true" if flag.group(1) else "false"))
    for term in terms:
        for one, other in re.findall(r"<=?\s*([A-Za-z_]\w*)$|^([A-Za-z_]\w*)\s*>", term):
            found.append(name % (one or other) + r"[\w.]*(?:\(\s*\))?")
    return found


def alarm_only_fails(m, a, b, setters, slept=False):
    """(True when each statement of the alarm task m[a:b] after its sleep fails the case or ends the loop, and does
    nothing else; True when one of them does; True when the sleep is passed). An `if`, `guard` or `do` holds to the same
    rule, so a failure inside one with more work after it is no cap."""
    did = False
    for x, y in statements(m, a, b):
        word = re.compile(r"(if|guard|do)(?![\w$])").match(m, x, y)
        if word:
            blocks, i = [], word.end()
            while i < y:
                brace = header_brace(m, i)
                close = find_close(m, brace) if brace >= 0 else -1
                if close < 0 or close >= y:
                    return False, did, slept
                slept = slept or _SWIFT_NAP.search(m, i, brace) is not None
                blocks.append((brace + 1, close))
                i = close + 1
            after = slept
            for block in blocks:
                ok, more, got = alarm_only_fails(m, *block, setters, slept)
                if not ok:
                    return False, did, slept
                did, after = did or more, after or got
            slept = after
        elif not slept:
            slept = whole_call(m, _SWIFT_NAP_LINE, x, y) is not None
        elif (whole_call(m, _SWIFT_FAILS, x, y) or re.compile(r"throw(?![\w$])").match(m, x, y)
              or re.compile(r"[\w.?!]+\.\s*resume\s*\(\s*throwing\s*:").match(m, x, y)
              or any(re.compile(p).fullmatch(m, x, y) for p in setters)):
            did = True
        elif m[x:y] != "return":
            return False, did, slept
    return True, did, slept


def alarm_spans(m):
    """The bodies of each alarm task beside a loop: `let t = Task { ... }`, cancelled by a `defer`, never awaited, with
    a `while` after it in the same block. Its sleep only caps that loop when failing the case or ending the loop is all
    the task does after it. A task that makes the awaited thing happen is a delay, not a cap."""
    spans = []
    for task in _SWIFT_ALARM.finditer(m):
        close = find_close(m, task.end())
        if close < 0:
            continue
        name = re.escape(task.group(1))
        end = block_ranges(m, [task.start()])[task.start()][1]
        if not re.compile(r"\bdefer\s*\{\s*%s\s*\.\s*cancel\s*\(" % name).search(m, close, end):
            continue
        if re.compile(r"(?<![\w$.])%s\s*\.\s*(?:value|result)\b" % name).search(m, close, end):
            continue
        head = _SWIFT_CLOSURE_HEAD.match(m, task.end() + 1, close)
        body = head.end() if head else task.end() + 1
        for loop in re.compile(r"(?<![\w$.])while(?![\w$])").finditer(m, close, end):
            brace = header_brace(m, loop.end())
            if brace < 0:
                continue
            ok, did, _ = alarm_only_fails(m, body, close, exit_setters(m, loop.end(), brace))
            if ok and did:
                spans.append((task.end(), close))
                break
    return spans


_MS_NAME = re.compile(r"(?:^ms|_ms|_MS|[a-z0-9]Ms)$")
_SWIFT_ORDERED = re.compile(r"XCTAssert(Greater|Less)Than(?:OrEqual)?")


def swift_upper_bounds(m, a, b):
    """(value span, bound span) of each upper bound that the condition m[a:b] states."""
    a, b, negated = unwrap(m, a, b)
    parts = split_top(m, a, b, ("&&",))
    if len(parts) > 1:
        return [bound for x, y in parts for bound in swift_upper_bounds(m, x, y)]
    ops = comparisons(m, a, b)
    if negated or len(ops) != 1 or ops[0][1][0] not in "<>":
        return []
    at, op = ops[0]
    left, right = (a, at), (at + len(op), b)
    return [(left, right) if op[0] == "<" else (right, left)]


def ms_budget(m, value, bound):
    """True when `value <= bound` is a budget in milliseconds: the value is named for them and the bound is fixed, or
    the bound is a named constant in them."""
    value, bound = m[value[0]:value[1]].strip(), m[bound[0]:bound[1]].strip()
    if is_num(value):
        return False
    named = [bool(_MS_NAME.search(t.rsplit(".", 1)[-1])) for t in (value, bound)]
    if bound.rsplit(".", 1)[-1].startswith("now"):
        return False  # `stamp <= nowMs` checks a time stamp, no budget
    constant = re.fullmatch(r"(?:[A-Z]\w*\s*\.\s*)?[A-Za-z_]\w*", bound) and (
        "." in bound or _CONSTANT.fullmatch(bound))
    return (named[0] and (is_num(bound) or named[1] or bool(constant))) or (named[1] and bool(constant))


def swift_bracketed(lang, asserts):
    """The positions of the asserts that pair into one bracket: `value >= f(before) - slack` and
    `value <= f(after) + slack`, where `before` and `after` are bare clock readings in that order."""
    m = lang.m
    readings = {}
    for name, pos, start, end in declarations(m, SWIFT_DECL):
        if SWIFT_CLOCK.match(m[start:end].strip()) and re.fullmatch(
                r"(?:ContinuousClock\s*\.\s*now|SuspendingClock\s*\.\s*now|Date\s*\(\s*\)|Date\.now)", m[start:end].strip()):
            readings[name] = pos
    if len(readings) < 2:
        return set()
    halves = {"lower": [], "upper": []}
    for pos, name, args in asserts:
        ordered = _SWIFT_ORDERED.fullmatch(name)
        if not ordered or len(args) < 2 or lang.reads(*args[0]):
            continue
        side = "lower" if ordered.group(1) == "Greater" else "upper"
        core = m[args[1][0]:args[1][1]].strip()
        slack = re.search(r"\s*([-+])\s*\d[\d_.]*$", core)
        if slack:
            if slack.group(1) != ("-" if side == "lower" else "+"):
                continue
            core = core[:slack.start()]
        for reading, at in readings.items():
            word = r"(?<![\w$.])%s(?![\w$])" % re.escape(reading)
            if re.search(word, core):
                subject = re.sub(r"\[\s*\d+\s*\]", "[]", m[args[0][0]:args[0][1]].strip())
                halves[side].append((pos, subject, re.sub(word, "_", core), at))
    found = set()
    for low in halves["lower"]:
        for high in halves["upper"]:
            if low[1:3] == high[1:3] and low[3] < high[3] and block_ranges(m, [low[0]])[low[0]] == block_ranges(
                    m, [high[0]])[high[0]]:
                found |= {low[0], high[0]}
    return found


_SWIFT_XCUI = re.compile(r"(?<![\w$])XCUI")
_SWIFT_TIMEOUT_ARG = re.compile(r"\s*timeout\s*:(.*)", re.S)


_SWIFT_PARAM = re.compile(r"\s*(?:@\w+\s+)*(?:\w+\s+)?(\w+)\s*:[^=]*(?:=(.*))?", re.S)


_SWIFT_HEAD = re.compile(r"(?<![\w$.])(?:func\s+[A-Za-z_]\w*|init\s*[?!]?(?=\s*[<(]))")
# What no signature holds between its `)` and its body: the next declaration, or the end of the enclosing block
_SWIFT_NO_BODY = re.compile(r"\}|(?<![\w$.])(?:func|init|deinit|subscript|var|let|typealias|associatedtype|case|class"
                            r"|struct|enum|protocol|extension|actor)(?![\w$])")


def is_hang(expr):
    return "".join(expr.split()) == "UIWait.hang"


def hang_defaults(m):
    """(body start, body end, {parameter name: its default, or None}) of each `func` and `init` of the masked m
    that has a body. A protocol's requirement has none."""
    found = []
    for func in _SWIFT_HEAD.finditer(m):
        open_idx = m.find("(", func.end())
        close = find_close(m, open_idx) if open_idx >= 0 else -1
        brace = header_brace(m, close + 1) if close >= 0 else -1
        end = find_close(m, brace) if brace >= 0 else -1
        if end < 0 or _SWIFT_NO_BODY.search(m, close + 1, brace):
            continue
        params = {}
        for a, b in split_args(m, open_idx + 1, close):
            param = _SWIFT_PARAM.fullmatch(m, a, b)
            if param:
                params[param.group(1)] = (param.group(2) or "").strip() or None
        found.append((brace, end, params))
    return found


def forwards_hang(m, funcs, pos, name):
    """True when `name` at pos is a parameter, with the hang bound as default, of the innermost `func` or `init`
    around pos that declares it, and no local of that name hides it."""
    around = [f for f in funcs if f[0] < pos < f[1] and name in f[2]]
    if not around:
        return False
    brace, _, params = max(around)
    binding = re.compile(r"(?<![\w$.])(let|var|for)\s+%s(?![\w$])" % re.escape(name))
    return is_hang(params[name] or "") and not any(hides(m, x, pos) for x in binding.finditer(m, brace, pos))


def hides(m, binding, pos):
    """True when the local that `binding` declares is in scope at pos. An `if`, `while` or `for` binds it for its
    own block, every other statement for the rest of the block around it."""
    at = binding.start()
    head = m[max(m.rfind(c, 0, at) for c in "{};") + 1:at]
    if binding.group(1) == "for" or re.search(r"(?<![\w$.])(?:if|while)(?![\w$])", head):
        brace = header_brace(m, binding.end())
        return brace >= 0 and at <= pos <= find_close(m, brace)
    a, b = block_ranges(m, [at])[at]
    return a <= pos <= b


def own_bound(body, forwarded):
    """True when the masked arguments `body` pass a `timeout:` that is not the shared hang bound. `forwarded` tells
    whether a bare name is a helper's parameter that defaults to it."""
    for a, b in split_args(body, 0, len(body)):
        arg = _SWIFT_TIMEOUT_ARG.fullmatch(body, a, b)
        if arg:
            bound = arg.group(1).strip()
            return not (is_hang(bound) or (bound.isidentifier() and forwarded(bound)))
    return False


_SWIFT_ASYNC_AFTER = re.compile(r"\.\s*asyncAfter\s*\(")
_SWIFT_DEADLINE = re.compile(r"\s*(?:wallDeadline|deadline)\s*:\s*(?:(?:Dispatch(?:Wall)?Time)?\s*\.\s*now\s*\(\s*\))\s*\+(.*)", re.S)
_SWIFT_INTERVAL = re.compile(r"\.\s*(?:seconds|milliseconds|microseconds|nanoseconds)\s*\((.*)\)", re.S)
_SWIFT_GIVES_UP = re.compile(r"[\w$.?!]+\(\s*(?:returning\s*:\s*)?false\s*\)|[\w$.?!]+\.\s*resume\s*\(\s*throwing\s*:.*\)",
                             re.S)


def swift_fail_timers(m):
    """(position, delay) of each `asyncAfter` whose trailing closure does nothing but fail a waiter."""
    for hit in _SWIFT_ASYNC_AFTER.finditer(m):
        close = find_close(m, hit.end() - 1)
        brace = re.compile(r"\s*\{").match(m, close + 1) if close >= 0 else None
        end = find_close(m, brace.end() - 1) if brace else -1
        args = split_args(m, hit.end(), close) if end >= 0 else []
        delay = _SWIFT_DEADLINE.fullmatch(m, *args[0]) if args else None
        if not delay:
            continue
        head = _SWIFT_CLOSURE_HEAD.match(m, brace.end(), end)
        body = statements(m, head.end() if head else brace.end(), end)
        if body and all(whole_call(m, _SWIFT_FAILS, a, b) or _SWIFT_GIVES_UP.fullmatch(m, a, b) for a, b in body):
            yield hit.end(), delay.group(1).strip()


_SWIFT_SET = re.compile(r"(?<![\w$.])([A-Za-z_]\w*)\s*(?:\[[^\]\n]*\]\s*)?(?::[^=\n{}()]*)?(?<![<>=!+*/&|^-])=(?!=)\s*")
_SWIFT_MIN = re.compile(r"(?:Swift\s*\.\s*)?min\s*\(")
_SWIFT_LAST_MIN = re.compile(r"\.\s*min\s*\(\s*\)")
_SWIFT_SUBTRACTS = re.compile(r"[\w$\])]\s*-(?![->=])")


class MinReads:
    """The times of a masked Swift text that reach a value through a minimum: a name set from `min(...)` of a clock
    difference, and a function of the file that reads a clock difference and returns a `.min()`. `Lang` follows
    neither, so these warn and fail no check."""

    def __init__(self, lang):
        m = self.m = lang.m
        self.call, self.names = None, {}
        if not SWIFT_CLOCK.search(m):
            return
        helpers = set()
        for func in _SWIFT_FUNC.finditer(m):
            brace = header_brace(m, func.end())
            close = find_close(m, brace) if brace >= 0 else -1
            if (close >= 0 and _SWIFT_SCALAR.search(m, func.end(), brace) and SWIFT_CLOCK.search(m, brace, close)
                    and (_SINCE.search(m, brace, close) or _SWIFT_SUBTRACTS.search(m, brace, close))
                    and any(_SWIFT_LAST_MIN.search(m, a, b)
                            for a, b in swift_function_returns(m, brace, close + 1) or ())):
                helpers.add(func.group(1))
        if helpers:
            self.call = re.compile(r"(?:(?<![\w$.])|(?<=self\.)|(?<=Self\.))(?<!func )(?:%s)(?![\w$])\s*[({]"
                                   % "|".join(sorted(helpers)))
        declared = declarations(m, SWIFT_DECL)
        scopes = block_ranges(m, [d[1] for d in declared])
        for hit in _SWIFT_SET.finditer(m):
            name, at = hit.group(1), hit.end()
            least = _SWIFT_MIN.match(m, at)
            if not (self.call and self.call.match(m, at)) and not (least and any(
                    lang.duration(a, b) == "later"
                    for a, b in split_args(m, least.end(), find_close(m, least.end() - 1)))):
                continue
            seen = [scopes[pos] for other, pos, _, _ in declared
                    if other == name and scopes[pos][0] <= hit.start() < scopes[pos][1] and pos <= hit.start(1)]
            scope = max(seen) if seen else block_ranges(m, [hit.start()])[hit.start()]
            self.names.setdefault(name, []).append(scope + (hit.start(),))

    def reads(self, a, b):
        """True when the value m[a:b] holds such a time."""
        if self.call and self.call.search(self.m, a, b):
            return True
        return any(s <= hit.start() < e and pos < hit.start()
                   for hit in _READ.finditer(self.m, a, b) for s, e, pos in self.names.get(hit.group(), ()))


def scan_swift(text, rel=""):
    comments = []
    m = mask_swift(text, comments)
    hits = Hits(m)

    def args_of(open_idx):
        close = find_close(m, open_idx)
        return None if close < 0 else m[open_idx + 1:close]

    def declared(pos):
        return re.search(r"\bfunc\s+$", m[max(0, pos - 20):pos]) is not None

    lang = swift_lang(m)
    polls = Polls(lang, swift_loops, swift_opens_function, "swift")
    alarms = alarm_spans(m)
    judged = os.path.basename(rel) != "UIWait.swift"  # the shared bound's own file writes it
    funcs = hang_defaults(m)
    caps = Bounds(lang, SWIFT_DECL, funcs)
    caps.clock_caps(hits, swift_loops(m), judged)
    for mm in re.finditer(r"(?<![\w.])(?:sleep|usleep)\s*\(|(?<![\w])(?:Thread|Task)\s*\.\s*sleep\s*\(", m):
        if not declared(mm.start()):
            poll, alarm = polls.capped(mm.start()), any(a <= mm.start() < b for a, b in alarms)
            hits.add(mm.start(), "wait-cap" if poll or alarm else "sleep")
            if alarm and not poll:  # the alarm's sleep is the bound, not an interval
                slept = re.sub(r"^\s*\w+\s*:", "", args_of(mm.end() - 1) or "")
                if judged and caps.written(slept, mm.start()):
                    hits.add(mm.start(), OWN_CAP)

    for pos, delay in swift_fail_timers(m):
        hits.add(pos, "wait-cap")
        interval = _SWIFT_INTERVAL.fullmatch(delay)
        if judged and caps.written(interval.group(1) if interval else delay, pos):
            hits.add(pos, OWN_CAP)

    least = MinReads(lang)
    asserts = []  # (match, asserted range, its close)
    for mm in SWIFT_ASSERT.finditer(m):
        close = find_close(m, mm.end() - 1)
        if close >= 0:
            asserts.append((mm, asserted_range(m, mm.end() - 1, close), close))
    heads = [(mm.start(), mm.group().rstrip("( \t\r\n"), split_args(m, a, b)) for mm, (a, b), _ in asserts]
    bracketed = swift_bracketed(lang, heads)
    for (mm, (a, b), close), (pos, name, args) in zip(asserts, heads):
        ordered = _SWIFT_ORDERED.fullmatch(name)
        if ordered and len(args) > 1:
            bounds = [(args[0], args[1]) if ordered.group(1) == "Less" else (args[1], args[0])]
        elif name in ("XCTAssert", "XCTAssertTrue", "#expect", "#require") and len(args) == 1:
            bounds = swift_upper_bounds(m, a, b)
        else:
            bounds = []
        if pos not in bracketed and (swift_asserted(lang, mm, a, b, close)
                                     or any(ms_budget(m, *bound) for bound in bounds)):
            hits.add(pos, "elapsed-assert")
        elif pos not in bracketed and any(least.reads(*value) for value, _ in bounds):
            hits.add(pos, "wait-cap")
            hits.add(pos, OWN_CAP)

    for mm in re.finditer(r"(?<![\w.])measure\s*[({]|(?<![\w])self\s*\.\s*measure\s*[({]|executionTimeAllowance"
                          r"|\.timeLimit\s*\(", m):
        if not declared(mm.start()):
            hits.add(mm.start(), "test-cap")

    ui_file = _SWIFT_XCUI.search(m) is not None or any(p.endswith("UITests") for p in rel.split("/")[:-1])
    for mm in re.finditer(r"(?<![\w])(wait|fulfillment|waitForExpectations|waitForExistence|waitForNonExistence)\s*\(", m):
        name, body = mm.group(1), args_of(mm.end() - 1)
        if body is None or declared(mm.start()) or not re.search(r"(?<![\w])timeout\s*:", body):
            continue
        label = {"wait": r"(?<![\w])for\s*:", "fulfillment": r"(?<![\w])of\s*:"}.get(name)
        if label is None or re.search(label, body):
            # XCUIElement alone has the two existence waits, so they are UI waits in any file
            ui = name in ("waitForExistence", "waitForNonExistence") or (ui_file and name != "waitForExpectations")
            own = judged and ui and own_bound(body, lambda word: forwards_hang(m, funcs, mm.start(), word))
            hits.add(mm.start(), UI_WAIT if own else "wait-cap")
            if not own and judged:
                timeouts = [_SWIFT_TIMEOUT_ARG.fullmatch(body, a, b) for a, b in split_args(body, 0, len(body))]
                if any(t and caps.written(t.group(1), mm.start()) for t in timeouts):
                    hits.add(mm.start(), OWN_CAP)
    return hits.found, kept_lines(text, comments, KEEP_MARKER["swift"])


# ---- shell: a token walk over guard_core's heredoc and quote walks ---------------------------------

SHELL_EXTS = (".sh", ".bash", ".zsh")
# A script whose base name holds one of these words is a check tool: its job is to judge, so a fixed wait in it goes red for no fault.
CHECK_WORDS = frozenset("check checks test tests smoke shoot shot shots screen screens screenshot verify lint audit "
                        "e2e sim selftest probe".split())
CHECK_SKIP_DIRS = {"vendor", "node_modules"}  # other people's code, at any depth
SHEBANGS = {"python": "python", "node": "js", "bash": "shell", "zsh": "shell", "sh": "shell"}
_SH_OP = re.compile(r";;&|&>>|<<<|<<-|;;|;&|&&|\|\||\|&|&>|>>|<<|>&|<&|>\||<>|[;&|<>\n()]")
_SH_REDIRECTS = {"&>>", "<<<", "<<-", "&>", ">>", "<<", ">&", "<&", ">|", "<>", "<", ">"}
_SEQ_LIST = re.compile(r"\$\(\s*seq(?:\s+-?\d+){1,3}\s*\)|\{-?\d+\.\.-?\d+(?:\.\.-?\d+)?\}")
_COUNTER_OPS = {"-lt", "-le", "-gt", "-ge"}
_CLOCK_WORD = re.compile(r"SECONDS|EPOCHREALTIME|\bdate\s+[\"']?\+%s")


def arithmetic_end(text, i):
    """Index after the `))` that closes the `((` at text[i], or -1: then it is two subshells."""
    depth = 0
    for k in range(i, len(text)):
        if text[k] == "(":
            depth += 1
        elif text[k] == ")":
            depth -= 1
            if depth == 1:
                return k + 2 if text[k + 1:k + 2] == ")" else -1
    return -1


def shell_tokens(text, core, comments):
    """One token list for the script and one per `$( )` in it. A token is (is operator, raw text, offset). Comments
    are dropped and their spans appended to `comments`. A quote or a bracket that never closes is a ValueError."""
    lists = []
    n = len(text)

    def never_closed():
        raise ValueError("a quote or a bracket is never closed")

    def quoted(i):
        """Index after the string that opens at text[i]. A `$( )` inside double quotes is shell again."""
        if text[i] != '"':
            width, quote = core.quote_advance(text, i, "")
            i += width
            while quote and i < n:
                width, quote = core.quote_advance(text, i, quote)
                i += width
            return never_closed() if quote else i
        i += 1
        while i < n:
            if text[i] == "\\":
                i += 2
            elif text[i] == '"':
                return i + 1
            elif text.startswith("$(", i) and not text.startswith("$((", i):
                i = run(i + 2, True)
            else:
                i += 1
        return never_closed()

    def closing(i):
        """Index after the `)` that closes the `(` at text[i]."""
        depth = 0
        while i < n:
            if text[i] in "'\"":
                i = quoted(i)
                continue
            depth += {"(": 1, ")": -1}.get(text[i], 0)
            i += 1
            if not depth:
                return i
        return never_closed()

    def run(i, nested):
        tokens, word, depth, test = [], [], 0, False
        start = i

        def flush():
            nonlocal test
            if word:
                raw = "".join(word)
                tokens.append((False, raw, start))
                test = raw == "[[" or (test and raw != "]]")
                del word[:]

        def take(end):
            nonlocal start
            if not word:
                start = i
            word.append(text[i:end])
            return end

        while i < n:
            c = text[i]
            arithmetic = c == "$" and text.startswith("$((", i) or not word and text.startswith("((", i)
            if nested and c == ")" and depth == 0 and not test:
                flush()
                lists.append(tokens)
                return i + 1
            if c in " \t\r":
                flush()
                i += 1
            elif c == "#" and not word:
                end = text.find("\n", i)
                end = n if end < 0 else end
                comments.append((i, end))
                i = end
            elif c == "\\":
                i = i + 2 if text[i + 1:i + 2] == "\n" else take(i + 2)
            elif c in "'\"" or text.startswith("$'", i):
                i = take(quoted(i))
            elif c == "`":
                end = text.find("`", i + 1)
                i = never_closed() if end < 0 else take(end + 1)
            elif arithmetic and arithmetic_end(text, i + (c == "$")) > 0:
                i = take(arithmetic_end(text, i + (c == "$")))
            elif text.startswith("$(", i):
                i = take(run(i + 2, True))
            elif c == "(" and word and word[-1].endswith("="):  # an array literal holds words, not commands
                i = take(closing(i))
            elif test and c in "()<>&|":
                flush()
                i = take(i + 1)
                flush()
            else:
                op = _SH_OP.match(text, i)
                if not op:
                    i = take(i + 1)
                    continue
                if op.group()[0] in "<>" and word and "".join(word).isdigit():
                    del word[:]  # the `2` of `2>`
                flush()
                depth = max(depth + {"(": 1, ")": -1}.get(op.group(), 0), 0)
                tokens.append((True, op.group(), i))
                i = op.end()
        if nested:
            never_closed()
        flush()
        lists.append(tokens)
        return i

    run(0, False)
    return lists


def shell_commands(tokens):
    """[(words as (raw, offset), the operator that ends the command)]. A redirection and its target are dropped."""
    commands, words, skip = [], [], False
    for is_op, raw, pos in tokens:
        if not is_op:
            if not skip:
                words.append((raw, pos))
            skip = False
        elif raw in _SH_REDIRECTS:
            skip = True
        else:
            skip = False
            commands.append((words, raw))
            words = []
    commands.append((words, ""))
    return commands


class Block:
    """One open `if`, `case`, `{ }` or loop. `conds` are the commands that decide whether its body runs, and `exits`
    (loops only) the (guard commands, ends the wait normally) of each `break`, `return` and `exit` in it."""

    def __init__(self, kind, conds=()):
        self.kind, self.in_cond, self.conds, self.exits = kind, kind in ("if", "while"), list(conds), []
        self.literal = False


def counter_test(words):
    """True for a comparison of a counter or a clock."""
    head = words[0]
    if head.startswith("(("):
        return bool(re.search(r"(?<![<>])[<>]=?(?![<>])", head) or _CLOCK_WORD.search(head))
    return head in ("[", "[[", "test") and bool(_COUNTER_OPS & set(words) or _CLOCK_WORD.search(" ".join(words)))


def shell_poll(loop):
    """True when the loop has both a condition and a cap, the same rule as for Python: its sleep is a poll interval."""
    tests = [(g, True) for g in loop.conds] + [(g, normal) for found, normal in loop.exits for g in found]
    cap = loop.literal or any(counter_test(g) for g, _ in tests)
    condition = any(normal and not counter_test(g) and g not in (["true"], [":"], ["false"], ["((1))"])
                    for g, normal in tests)
    return condition and cap


def shell_for(words):
    """The Block of a `for` header. A literal word list or range, or `((...; i < n; ...))`, is a cap."""
    loop = Block("for")
    raw = [w for w, _ in words[1:]]
    items = raw[raw.index("in") + 1:] if "in" in raw else []
    loop.literal = bool(items) and all(_SEQ_LIST.fullmatch(w) or not re.search(r"[$*?\[`]", w) for w in items)
    loop.literal = loop.literal or any(counter_test([w]) for w in raw if w.startswith("(("))
    return loop


def shell_sleeps(commands, core):
    """(offset, loop or None) for each `sleep` in command position that the script waits on."""
    stack, chain, sleeps = [], [], []
    groups, previous = [], ""  # per open `( )` or `{ }`: (sleeps found before it, `case` blocks around it)

    def cases():
        return sum(b.kind == "case" for b in stack)

    for i, (words, end) in enumerate(commands):
        after_or, previous = previous == "||", end
        while words:  # the keywords ahead of the command open, move and close blocks
            first = words[0][0]
            if first in ("if", "while", "until"):
                stack.append(Block("if" if first == "if" else "while"))
            elif first in ("for", "select"):
                stack.append(shell_for(words))
                words = []
                continue
            elif first == "case":
                stack.append(Block("case", [["case"] + [w for w, _ in words[1:2]]]))
                words = []
                continue
            elif first == "{":
                stack.append(Block("group", chain))
                groups.append((len(sleeps), cases()))
            elif first in ("then", "else", "elif", "do"):
                if stack:
                    stack[-1].in_cond = first == "elif"
                    if first == "elif":
                        stack[-1].conds = []
            elif first in ("fi", "done", "esac", "}"):
                if first == "}" and groups:
                    mark = groups.pop()[0]
                    if end == "&":  # a background group, such as a watchdog: the script waits on none of it
                        del sleeps[mark:]
                if stack:
                    stack.pop()
            elif first != "!":
                break
            words = words[1:]
        if words:
            read_command(words, end, after_or, stack, chain, sleeps, core)
            chain = chain + [[w for w, _ in words]] if end in ("&&", "||") else []
        if end == "(":
            groups.append((len(sleeps), cases()))
        elif end == ")" and groups and groups[-1][1] == cases():  # the `)` of a case pattern closes no subshell
            mark = groups.pop()[0]
            if commands[i + 1] == ([], "&"):  # redirections are dropped, so `) >log &` reads the same
                del sleeps[mark:]
    return sleeps


def read_command(words, end, after_or, stack, chain, sleeps, core):
    """Note what one command adds: a test of the block that holds it, a sleep, or a way out of its loop."""
    raw = [w for w, _ in words]
    loops = [k for k, b in enumerate(stack) if b.kind in ("while", "for")]
    holder = next((b for b in reversed(stack) if b.kind != "group"), None)  # `while { a || b; } && c`
    if holder and holder.in_cond:
        holder.conds.append(raw)
    index = core.resolve_command(raw)
    if index is not None:
        name = core.basename(raw[index])
        lookup = "command" in raw[:index] and bool({"-v", "-V"} & set(raw[:index]))
        if name == "sleep" and index + 1 < len(raw) and end != "&" and not lookup:
            sleeps.append((words[index][1], stack[loops[-1]] if loops else None))
        elif name in ("break", "return", "exit") and loops:
            status = raw[index + 1] if index + 1 < len(raw) else "0"
            guards = chain + [g for b in stack[loops[-1] + 1:] for g in b.conds]
            # `|| exit $?`, or a bare one there, only hands the failure on: it is not what the loop waits for
            error = after_or and name != "break" and (index + 1 == len(raw) or status.strip('"') == "$?")
            normal = name == "break" or not status.isdigit() or status == "0"
            stack[loops[-1]].exits.append((guards, normal and not error))


def scan_shell(text):
    import guard_core  # the one home of the heredoc and quote walks; loaded only when a shell text is read
    spans = []
    if guard_core._walk_heredocs(text, spans=spans)[2]:
        raise ValueError("a here-document is never closed")
    lines = text.split("\n")
    for start, end in spans:  # a body is data: blank it, and keep the line numbers
        for k in range(start, min(end + 1, len(lines))):
            lines[k] = ""
    text = "\n".join(lines)
    comments = []
    hits = Hits(text)
    for tokens in shell_tokens(text, guard_core, comments):
        for pos, loop in shell_sleeps(shell_commands(tokens), guard_core):
            hits.add(pos, "wait-cap" if loop and shell_poll(loop) else "sleep")
    return hits.found, kept_lines(text, comments, KEEP_MARKER["python"])


def shell_string_sleeps(command):
    """The categories of the sleeps in a command line handed to a shell. A line that is no shell has none."""
    if "sleep" not in command:
        return set()
    try:
        return {category for _, category in scan_shell(command)[0]}
    except ValueError:
        return set()


# ---- which other files are read: check tools and shell tests ----------------------------------------

def check_tool_name(rel):
    """True for a path whose name or place makes it a check tool or a shell test. finder_kind settles its language."""
    import check_retired_names  # the one home of the vendored paths (SKIP); loaded only for a path that is no test file
    if check_retired_names.skipped(rel):
        return False
    parts = rel.split("/")
    base, folders = parts[-1], parts[:-1]
    stem, ext = os.path.splitext(base)
    if ext and ext not in SHELL_EXTS + JS_EXTS + (".py",):
        return False
    if (ext in SHELL_EXTS or not ext) and {"tests", "test"} & set(folders):
        return True
    if ext in SHELL_EXTS and (stem.startswith("test_") or stem.endswith(("_test", "-selftest"))):
        return True
    if rel.startswith("docs/") or CHECK_SKIP_DIRS & set(folders) or base.endswith(".min.js"):
        return False
    return bool(CHECK_WORDS & set(re.split(r"[-_.]", base)))


def finder_kind(root, rel):
    """The language this tool reads `rel` as for a fixed wait, or None when it does not read it. A file with no
    extension is told by its `#!` line; one that cannot be read comes back as a kind, so scan_file lists it unread."""
    kind = kind_of(rel)
    if kind is not None or not check_tool_name(rel):
        return kind
    ext = os.path.splitext(rel.rsplit("/", 1)[-1])[1]
    if ext:
        return "python" if ext == ".py" else "shell" if ext in SHELL_EXTS else "js"
    return shebang_kind(os.path.join(root, rel))


@functools.lru_cache(maxsize=None)
def shebang_kind(path):
    """The language that the `#!` line of the file at `path` names, else None. A file that cannot be read is "shell",
    so its reader lists it unread. Read once per run; main clears it."""
    try:
        with open(path, "rb") as f:
            first = f.readline(200)
    except OSError:
        return "shell"
    if not first.startswith(b"#!"):
        return None
    words = [w.rsplit("/", 1)[-1] for w in first[2:].decode("ascii", "replace").split()]
    return next((kind for w in words for name, kind in SHEBANGS.items() if re.fullmatch(name + r"[\d.]*", w)), None)


# ---- test retries: runner configs, workflows, Makefiles, scripts ------------------------------------

_RUNNER_NAME = re.compile(r"(?:(?:playwright|vitest|jest|wdio|cypress)[\w.-]*\.(?:config|conf)|vitest\.workspace)\.[cm]?[jt]sx?")
_ANY_CONFIG = re.compile(r"[\w.-]*(?:config|conf)\.[cm]?[jt]sx?")
_RUNNER_IMPORT = re.compile(r"""["'](?:@playwright/test|vitest/config|@jest/types|@wdio/types)["']""")
SWITCH_FILES = {"Makefile", "makefile", "GNUmakefile", "pytest.ini", "setup.cfg", "tox.ini", "pyproject.toml",
                "package.json"}
_ITERATIONS = re.compile(r"""(?<![\w-])-test-iterations(?:\s+|=)["']?(\d+|\$)""")
_RETRY_SWITCH = re.compile(r"(?<![\w-])-retry-tests-on-failure(?![\w-])")
_RERUNS = re.compile(r"""(?<![\w-])--reruns(?:\s+|=)["']?(\d+|\$)""")
_RETRIES = re.compile(r"""(?<![\w-])--retries(?:\s+|=)["']?(\d+|\$)""")
_TEST_RUNNER = re.compile(r"playwright|nextest|vitest|jest|mocha|pytest")  # `--retries` of another tool retries a download
_RETRY = re.compile(r"""(?<![\w-])--retry(?:\s+|=)["']?(\d+|\$)""")  # vitest's spelling; curl has it too
# Flags and a workspace may stand before the script name. `workspace` is never a flag's value: that would let the two
# alternatives read one text in exponentially many ways.
# The count is bounded, or a long line of package-manager words reads quadratically.
def _script_flags(valued, bare=None):
    """The flags before a script name. Each of `valued` takes the next word, even one that reads as a script name;
    each of `bare` takes none."""
    own = "|".join(f for f in (valued, bare) if f)
    return (r"(?:(?:(?:" + valued + r")\s+[^-\s]\S*|" + (r"(?:" + bare + r")|" if bare else "")
            + r"(?!(?:" + own + r")\s)-\S+(?:\s+(?!workspace(?![\w.:-]))[^-\s]\S*)?|workspace\s+[^-\s]\S*)\s+){0,32}")


def _script_call(managers, flags):
    return r"(?:" + managers + r")\s+" + flags + r"(?:run(?:-script)?\s+" + flags + r")?"


# pnpm's `-w` (the workspace root) takes no value; npm's `-w <name>` does.
_SCRIPT_RUN = re.compile(r"(?<![\w.-])(?:"
                         + _script_call("npm|yarn|bun", _script_flags("--prefix|--filter|-w|-C")) + "|"
                         + _script_call("pnpm", _script_flags("--prefix|--filter|-C", "-w")) + ")"
                         r"(?:t|[\w:.-]*(?:test|e2e|spec|playwright|vitest|jest)[\w:.-]*)(?![\w:.-])")
# A command that downloads or installs: its retries are network retries, and a runner it names is a package.
_FETCH = re.compile(r"(?<![\w.-])(?:(?:curl|wget|yt-dlp)(?![\w.-])"
                    r"|(?:pip[\d.]*|\$\{?PIP3?\}?|\$\(PIP3?\)|npm|pnpm|yarn|bun|brew|apt|apt-get|cargo|gem|poetry|uv)[\"']?"  # "$PIP", "${VENV}/bin/pip"
                    r"(?:\s+(?:global(?![\w.:-])|-\S+(?:\s+(?!(?:global|install|add|i|ci|download)(?![\w.:-]))[^-\s]\S*)?)){0,32}"  # bounded as _SCRIPT_FLAGS is
                    r"\s+(?:install|add|i|ci|download)(?![\w.:-]))")
_TEST_COMMAND = re.compile(r"(?<![\w.-])(?:pytest|unittest|playwright\s+test|vitest|jest|mocha|xcodebuild\b.*\stest"
                           r"|(?:swift|go|cargo)\s+(?:test|nextest)|make\s+[\w.-]*test[\w.-]*)(?![\w.-])|"
                           + _SCRIPT_RUN.pattern)
_RETRY_ACTION = re.compile(r"""\buses:\s*["']?nick-fields/retry@""")
_QUOTED = re.compile(r"""'[^']*'|"(?:\\.|[^"\\])*\"""")
_JS_RETRY_KEY = re.compile(r"""(?<![\w$.])(?:retries|retry)\s*(?::|=(?![=>]))|(["'])(?:retries|retry)\1\s*:""")


_ZERO_MODES = re.compile(r"\{\s*(?:(?:runMode|openMode)\s*:\s*0\s*(?:,\s*)?)+\}")  # cypress, both modes off
_VITEST_USE = re.compile(r"""["']vitest["']|import\.meta\.vitest""")
_TEST_CALL = re.compile(r"(?<![\w$.])(?:it|test|describe)(?![\w$])")
_CHAIN = re.compile(r"\s*\.\s*([A-Za-z_$][\w$]*)")
_TABLE_CALLS = {"each", "for", "skipIf", "runIf"}  # their own arguments come before the test's
_DESCRIBE_CONFIGURE = re.compile(r"(?<![\w$])describe\s*\.\s*configure\s*\(")
_PLAN_RETRY = re.compile(r'"testRepetitionMode"\s*:\s*"retryOnFailure"')
# A script's switch is read only where the script also starts a process and names a runner.
_SWITCH_MARK = re.compile(r"-retry-tests-on-failure|--reruns|--retries|--retry(?![\w-])|-test-iterations")
_RUNNER_WORD = re.compile(r"(?:\S*/)?(?:xcodebuild|playwright|cargo-nextest|nextest|vitest|jest|mocha|pytest)")
_PY_STARTS = re.compile(r"(?:subprocess|_nowindow)\.\w+|os\.(?:system|popen|exec\w+|spawn\w+)|asyncio\.create_subprocess_\w+")
_JS_STARTS = re.compile(r"""child_process|(?<![\w$])execa(?![\w$])|Bun\.spawn|["']zx["']""")

# Every spelling of a retry holds one of these, so a file without one is not decoded or parsed. A command repeated
# after `||` holds no retry word, so a command file is also read for `||`.
_RETRY_NEEDLE = re.compile(rb"retr|rerun|flaky|test-iterations", re.I)
_COMMAND_NEEDLE = re.compile(rb"retr|rerun|flaky|test-iterations|\|\|", re.I)


def retry_reader(root, rel):
    """How `rel` is read for a test retry: "js", "python", "jsscript", "pyscript", "toml", "xctestplan",
    "switches" or "shell"; None when it is not read."""
    import check_retired_names  # the one home of the vendored paths (SKIP)
    parts = rel.split("/")
    base, folders = parts[-1], parts[:-1]
    ext = os.path.splitext(base)[1]
    if rel.startswith("docs/") or CHECK_SKIP_DIRS & set(folders) or check_retired_names.skipped(rel):
        return None
    if base == "nextest.toml":
        return "toml"
    if ext == ".xctestplan":
        return "xctestplan"
    if base in SWITCH_FILES or ext == ".mk" or (ext in (".yml", ".yaml") and ".github" in folders):
        return "switches"
    if ext in JS_EXTS:
        return "js" if _ANY_CONFIG.fullmatch(base) or _RUNNER_NAME.fullmatch(base) or finder_kind(root, rel) == "js" else "jsscript"
    if ext in SHELL_EXTS:
        return "shell"
    if ext == ".py":
        return "python" if kind_of(rel) == "python" else "pyscript"
    path = os.path.join(root, rel)
    if ext or not os.path.isfile(path):
        return None
    kind = shebang_kind(path)
    return {"shell": "shell", "python": "pyscript", "js": "jsscript"}.get(kind)


def js_retries(rel, text):
    """A retry count in a runner config or a `describe.configure(` call, and a `retryTimes(` call, in any JS that
    is read."""
    base = rel.rsplit("/", 1)[-1]
    m = mask_js(text)
    hits = Hits(m)
    if _RUNNER_NAME.fullmatch(base) or (_ANY_CONFIG.fullmatch(base) and _RUNNER_IMPORT.search(text)):
        spans = [(0, len(text))]
    else:
        spans = [(mm.end() - 1, find_close(m, mm.end() - 1)) for mm in _DESCRIBE_CONFIGURE.finditer(m)]
    for a, b in spans:
        for mm in _JS_RETRY_KEY.finditer(text, a, b if b >= 0 else len(text)):
            if m[mm.start()] != text[mm.start()]:
                continue  # inside a comment or a string
            if retries_on(m, mm):
                hits.add(mm.start(), "retry")
    for mm in re.finditer(r"(?<![\w$])retryTimes\s*\((?!\s*0\s*[,)])", m):
        hits.add(mm.start(), "retry")
    return hits.found


def retries_on(m, key):
    """True when the value after the retry key matched by `key` is anything but 0 or false."""
    value = m[key.end():scan_expr(m, key.end())].strip()
    value = re.sub(r"\s+(?:as|satisfies)\s+[\w.]+$", "", value)
    return value not in ("0", "false") and not _ZERO_MODES.fullmatch(value)


def vitest_retries(rel, text):
    """A `retry` that vitest takes for one test: a key of an object that is itself an argument of `it`, `test` or
    `describe`, in a test file or a file that uses vitest."""
    if kind_of(rel) != "js" and not _VITEST_USE.search(text):
        return set()
    m = mask_js(text)
    hits = Hits(m)
    closes, commas = bracket_pairs(m)

    def args(i):
        """(start, end) of each top-level argument or property inside the bracket at m[i], outer space left out."""
        edges = [i] + commas.get(i, []) + [closes[i]]
        for a, b in zip(edges, edges[1:]):
            a += 1
            while a < b and m[a].isspace():
                a += 1
            while b > a and m[b - 1].isspace():
                b -= 1
            if a < b:
                yield a, b

    for call in _TEST_CALL.finditer(m):
        pos, name = call.end(), ""
        while True:  # `.only`, `.each(rows)`, `.each`table``
            link = _CHAIN.match(m, pos)
            if link:
                pos, name = link.end(), link.group(1)
                continue
            while pos < len(m) and m[pos].isspace():
                pos += 1
            typed = skip_generics(m, pos, min(len(m), pos + 300))  # `it<Ctx>(`; the bound keeps `it < n` cheap
            if typed != pos and m[typed:typed + 1] in ("(", "`"):
                pos = typed
            if name not in _TABLE_CALLS or pos >= len(m) or m[pos] not in "(`":
                break
            end = closes.get(pos, -1) if m[pos] == "(" else m.find("`", pos + 1)
            if end < 0:
                break
            pos, name = end + 1, ""
        if m[pos:pos + 1] != "(" or pos not in closes:
            continue
        for a, b in args(pos):
            if not (m[a] == "{" and m[b - 1] == "}" and a in closes):
                continue
            for start, end in args(a):
                key = _JS_RETRY_KEY.match(text, start, end)  # a comment is blank in m, so start is past it
                if key and retries_on(m, key):
                    hits.add(key.start(), "retry")
    return hits.found


def jest_retries(text):
    """A `jest.retryTimes(` call, in a JS file that is read for nothing else, such as a jest setup file."""
    m = mask_js(text)
    hits = Hits(m)
    for mm in re.finditer(r"(?<![\w$.])jest\s*\.\s*retryTimes\s*\((?!\s*0\s*[,)])", m):
        hits.add(mm.start(), "retry")
    return hits.found


def js_script_retries(text):
    """A retry switch in the string items of an array or a call, in a script that starts a test runner."""
    if not (_SWITCH_MARK.search(text) and _JS_STARTS.search(text)):
        return set()
    m = mask_js(text)
    lines = Hits(m).starts

    def item(a, b):
        while a < b and m[a].isspace():
            a += 1
        while b > a and m[b - 1].isspace():
            b -= 1
        if a == b:
            return None  # `()`, or a trailing comma
        quoted = b - a > 1 and m[a] in "'\"`" and m[b - 1] == m[a]
        value = re.sub(r"\$\{[^}]*\}", "$", text[a + 1:b - 1]) if quoted else "$"
        return value, bisect_right(lines, a)

    # one pass, since a scan from every bracket is quadratic in nested ones
    groups, stack = [], []  # each open bracket: [its character, where its next item starts, its items]
    for mm in _ARG_TOKEN.finditer(m):
        c, at = mm.group(), mm.start()
        if c in "([{":
            stack.append([c, at + 1, []])
        elif stack:
            bracket, start, items = stack[-1]
            got = item(start, at)
            if got:
                items.append(got)
            if c == ",":
                stack[-1][1] = at + 1
            else:
                stack.pop()
                if bracket != "{":
                    groups.append(items)
    return script_switches(groups)


def python_retries(text):
    """A `flaky` mark that reruns: `pytest.mark.flaky`, or `flaky` from the flaky package. A string is never one."""
    if "flaky" not in text:  # either spelling holds the word
        return set()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        tree = ast.parse(text)
    imports = {a.asname or a.name: node.module + "." + a.name for node in ast.walk(tree)
               if isinstance(node, ast.ImportFrom) and node.module for a in node.names}
    found = set()
    for node in ast.walk(tree):
        name = dotted(node) if isinstance(node, (ast.Name, ast.Attribute)) else None
        if name and imports.get(name, name) in ("pytest.mark.flaky", "flaky.flaky"):
            found.add((node.lineno, "retry"))
    return found


def python_script_retries(text):
    """A retry switch in the string items of a list, tuple or call, in a script that starts a test runner."""
    if not _SWITCH_MARK.search(text):
        return set()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        tree = ast.parse(text)
    imports = {a.asname or a.name: node.module + "." + a.name for node in ast.walk(tree)
               if isinstance(node, ast.ImportFrom) and node.module for a in node.names}

    def value(node):
        if isinstance(node, ast.JoinedStr):
            return "".join(value(v) for v in node.values)
        return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else "$"

    starts, groups = False, []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = dotted(node.func) or ""
            starts = starts or bool(_PY_STARTS.fullmatch(imports.get(name, name)))
            groups.append([(value(a), a.lineno) for a in node.args])
        elif isinstance(node, (ast.List, ast.Tuple)):
            groups.append([(value(e), e.lineno) for e in node.elts])
    return script_switches(groups) if starts else set()


def script_switches(groups):
    """The retries among `groups`, each the (text, line) items of one list or call. The runner may be named in
    another group than the switch, so every runner name of the file is put before each group."""
    groups = [g for g in groups if not (g and g[0][0] in ("install", "add", "download"))]
    runners = {w for g in groups if not _FETCH.search(" ".join(v for v, _ in g))
               for v, _ in g for w in v.split() if _RUNNER_WORD.fullmatch(w)}
    if not runners:
        return set()
    found = set()
    for g in groups:
        if switches_retry(" ".join([*sorted(runners), *(v for v, _ in g)])):
            found.update((line, "retry") for v, line in g if _SWITCH_MARK.search(v))
    return found


def switches_retry(command):
    """True for a command line that reruns a failed test with a switch. The parts that download are taken out, and
    the rest is judged together: a cut inside a quoted pattern or a `$(...)` then loses nothing.
    `-run-tests-until-failure` makes iterations a stress run."""
    def above(pattern, least):
        return any(v == "$" or int(v) > least for v in pattern.findall(rest))

    # a `|`, `;` or `&` in a quoted pattern of one word, such as `--grep "curl|wget"`, ends no command
    command = _QUOTED.sub(lambda q: q.group() if any(c.isspace() for c in q.group())
                          else re.sub(r"[|;&]", "_", q.group()), command)
    rest = " ".join(part for part in re.split(r"&&|\|\||;|\|", command) if not _FETCH.search(part))
    script = bool(_SCRIPT_RUN.search(rest))
    return bool(_RETRY_SWITCH.search(rest)
                or above(_RERUNS, 0)
                or ((script or _TEST_RUNNER.search(rest)) and above(_RETRIES, 0))
                or ((script or "vitest" in rest) and above(_RETRY, 0))
                or ("-run-tests-until-failure" not in rest and above(_ITERATIONS, 1)))


def reruns_on_failure(command):
    """True when a test command runs again after its own `||`."""
    def bare(part):  # without a YAML key, a package script's name, a recipe prefix and the quotes around it
        part = re.sub(r"""^\s*(?:-\s+)?(?:["']?[\w:.-]+["']?:\s+)?["'@(-]*""", "", part)
        return part.strip(" \t\"',)")

    sides = [re.split(r"&&|;|(?<!\|)\|(?!\|)", side) for side in command.split("||")]
    return any(_TEST_COMMAND.search(x) and (y == x or y.startswith(x + " "))
               for x, y in ((bare(a[-1]), bare(b[0])) for a, b in zip(sides, sides[1:])))


def action_retries(code):
    """{`uses:` line: the code lines of its step, its `name:` left out} of each retry action whose step runs a test
    command and may run it more than once."""
    found = {}
    for n, line in enumerate(code):
        if not _RETRY_ACTION.search(line):
            continue
        indent = len(line) - len(line.lstrip())
        start = next((k for k in range(n, -1, -1)
                      if code[k].lstrip().startswith("- ") and len(code[k]) - len(code[k].lstrip()) <= indent), n)
        dash = len(code[start]) - len(code[start].lstrip())
        end = next((k for k in range(start + 1, len(code))
                    if code[k].strip() and len(code[k]) - len(code[k].lstrip()) <= dash), len(code))
        step = {k + 1: code[k] for k in range(start, end)
                if code[k].strip() and not re.match(r"\s*(?:-\s+)?name:", code[k])}
        if (any(_TEST_COMMAND.search(c) for c in step.values())
                and not any(re.search(r"""\bmax_attempts:\s*["']?1(?!\d)""", c) for c in step.values())):
            found[n + 1] = sorted(step)
    return found


def folded_lines(lines):
    """The indexes of the lines that a YAML folded block (`>`, `>-`, `>+`) joins to the next line. Lines of one
    paragraph at the block's indent fold; a blank or a deeper line does not (workflow_steps.block_scalar)."""
    def indent(line):
        return len(line) - len(line.lstrip(" "))

    folds = set()
    for n, line in enumerate(lines):
        header = re.match(r"(\s*(?:-\s+)?)[\w.\"'-]+:\s*(?:&[\w.-]+\s+)?>(?:[+-]?\d?|\d[+-]?)\s*(?:#.*)?$", line)
        if not header:
            continue
        base = None
        for k in range(n + 1, len(lines)):
            if not lines[k].strip():
                continue
            if base is None:
                base = indent(lines[k])
            if indent(lines[k]) < base or base <= len(header.group(1)):
                break
            if indent(lines[k]) == base and k + 1 < len(lines) and lines[k + 1].strip() and indent(lines[k + 1]) == base:
                folds.add(k)
    return folds


def line_retries(rel, text, reader, steps):
    """A retry in a file read line by line, comments cut by workflow_steps.uncommented. Backslash-continued lines, and
    the lines of a folded block, are one command, listed at the line that holds the switch. A shell test's quoted strings and here-documents
    are its fixtures, so only its bare words count. `steps` is filled with {line: the code lines of its step} for a
    retry action, whose finding covers its whole step."""
    import workflow_steps  # the one home of the comment cut for workflows, Makefiles and shell
    lines = text.split("\n")
    parts = rel.split("/")
    stem = os.path.splitext(parts[-1])[0]
    fixtures = reader == "shell" and bool({"tests", "test"} & set(parts[:-1]) or stem.startswith("test_")
                                          or stem.endswith(("_test", "-selftest")))
    bodies = list(lines)
    if fixtures:
        import guard_core  # the one home of the here-document walk
        spans = []
        guard_core._walk_heredocs(text, spans=spans)
        for start, end in spans:
            for k in range(start, min(end + 1, len(lines))):
                bodies[k] = ""
    ini = parts[-1] in ("setup.cfg", "tox.ini", "pytest.ini")
    code = []
    for line in bodies:
        line = line.rstrip("\r")
        cut = "" if ini and line.lstrip().startswith(";") else (workflow_steps.uncommented(line) or [""])[0]
        code.append(_QUOTED.sub("''", cut) if fixtures else cut)
    found = set()
    if reader == "toml":
        for n, line in enumerate(code, 1):
            got = re.match(r"\s*retries\s*=\s*(.*?)\s*$", line)
            if got and got.group(1) != "0" and not re.search(r"\bcount\s*=\s*0\b", got.group(1)):
                found.add((n, "retry"))
        return found
    pytest_config = ini or parts[-1] == "pyproject.toml"
    folds = set()
    if reader == "switches" and ".github" in parts[:-1]:
        steps.update(action_retries(code))
        found |= {(n, "retry") for n in steps}
        folds = folded_lines([line.rstrip("\r") for line in lines])
    start = 0
    while start < len(code):
        end = start
        while (code[end].endswith("\\") or end in folds) and end + 1 < len(code):
            end += 1
        addopts = pytest_config and re.match(r"\s*addopts\s*=", code[start])
        if addopts:  # a list, or indented lines under the key
            while end + 1 < len(code) and (code[end + 1][:1].isspace()
                                           or sum(c.count("[") - c.count("]") for c in code[start:end + 1]) > 0):
                end += 1
        command = " ".join(c.rstrip("\\") for c in code[start:end + 1])
        if addopts:
            command = "pytest " + re.sub(r"""["'\[\],]""", " ", command.split("=", 1)[1])
        if switches_retry(command):
            found.update((n + 1, "retry") for n in range(start, end + 1) if _SWITCH_MARK.search(code[n]))
        if reruns_on_failure(command):
            found.update((n + 1, "retry") for n in range(start, end + 1) if "||" in code[n])
        start = end + 1
    return found


def add_retries(root, rel, findings, unread):
    """Append the retries of `rel` to findings, or `rel` to unread. The keep marker never holds a retry back."""
    reader = retry_reader(root, rel)
    if reader is None or any(u["path"] == rel for u in unread):
        return
    try:
        with open(os.path.join(root, rel), "rb") as f:
            data = f.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValueError(f"over {MAX_BYTES} bytes")
        needle = _COMMAND_NEEDLE if reader in ("switches", "shell") else _RETRY_NEEDLE
        if not needle.search(data):  # before the decode: a file with no retry word is clean in any encoding
            return
        text = data.decode("utf-8-sig")
        steps = {}
        if reader == "js":
            found = js_retries(rel, text) | vitest_retries(rel, text)
            if kind_of(rel) is None:  # a check tool is a script too
                found |= js_script_retries(text)
        elif reader == "jsscript":
            found = js_script_retries(text) | jest_retries(text) | vitest_retries(rel, text)
        elif reader == "python":
            found = python_retries(text)
        elif reader == "pyscript":
            found = python_script_retries(text)
        elif reader == "xctestplan":
            found = {(text.count("\n", 0, mm.start()) + 1, "retry") for mm in _PLAN_RETRY.finditer(text)}
        else:
            found = line_retries(rel, text, reader, steps)
    except (OSError, SyntaxError, ValueError, RecursionError, MemoryError) as e:
        unread.append({"path": rel, "reason": f"cannot be read for a retry: {type(e).__name__}: {e}"})
        return
    rows = re.split(r"\r\n|\r|\n", text)
    for line, category in sorted(found):
        finding = {"path": rel, "line": line, "category": category, "lang": reader,
                   "text": rows[line - 1].strip()[:TEXT_MAX]}
        if line in steps:
            finding["step"] = list(steps[line])
        findings.append(finding)


# ---- driver ------------------------------------------------------------------------------------------

def scan_file(root, rel, kind):
    """(listed findings as (line, category) pairs, lines of the file, kept findings) or (None, reason, set()) when
    it cannot be read. A kept finding sits on a line that holds the keep marker with a reason."""
    path = os.path.join(root, rel)
    try:
        if not os.path.isfile(path):
            return None, "not a regular file", set()
        if os.path.getsize(path) > MAX_BYTES:
            return None, f"over {MAX_BYTES} bytes", set()
        with open(path, "rb") as f:
            data = f.read()
    except OSError as e:
        return None, f"cannot be read: {e.strerror or e}", set()
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return None, "not UTF-8", set()
    try:
        scan = {"python": lambda t: scan_python(t, os.path.dirname(path)), "js": scan_js, "swift": lambda t: scan_swift(t, rel),
                "shell": scan_shell, "python-source": scan_fixed_numbers}[kind]
        found, kept = scan(text)
    except SyntaxError as e:
        return None, f"syntax error at line {e.lineno}: {e.msg}", set()
    except (ValueError, RecursionError, MemoryError) as e:
        return None, f"cannot be parsed: {type(e).__name__}: {e}", set()
    base = os.path.basename(rel)
    if kind == "js" and (_RUNNER_NAME.fullmatch(base) or (_ANY_CONFIG.fullmatch(base) and _RUNNER_IMPORT.search(text))):
        found = {f for f in found if f[1] != OWN_CAP}  # a runner's limit is per test or per assert, no wait's bound
    held = {f for f in found if f[0] in kept and f[1] not in ("elapsed-assert", OWN_CAP)}
    return found - held, re.split(r"\r\n|\r|\n", text), held


def read_added(root, base):
    """--check --base: -> (added, None) from check_comment_narration.added_lines, the one home of the added-line reader (loaded only by this mode), or (None, 2) after the `unknown` line when `base` cannot be read."""
    import check_comment_narration as narration
    try:
        return narration.added_lines(base, None, cwd=root, classify=lambda rel: (
            kind_of(rel) or source_kind(rel) or ("tool" if check_tool_name(rel) else None)
            or retry_reader(root, rel))), None
    except narration.Unread as e:
        print(f"unknown: base {base} cannot be read ({' '.join(str(e).split())})")
        return None, 2


def ui_count(findings):
    """The summary's `ui-wait` part, only when there is one."""
    n = sum(f["category"] == UI_WAIT for f in findings)
    return f", {UI_WAIT} {n}" if n else ""


def retry_count(findings):
    """The summary's `retry` part, only when there is one."""
    n = sum(f["category"] == "retry" for f in findings)
    return f", retry {n}" if n else ""


def report_new_only(root, added, findings, unread, counts, kept_total):
    """--check --base: print each sleep or elapsed-assert on an added line, then the summary; the exit code. `added` is read_added's map."""
    for rel in sorted(added):  # only a touched source file is read: an old number never fails
        if source_kind(rel) is None or (is_bin_script(rel) and not is_python_script(os.path.join(root, rel))):
            continue
        found, detail, held = scan_file(root, rel, "python-source")
        if found is None:
            if all(u["path"] != rel for u in unread):  # a check tool was already tried as one
                unread.append({"path": rel, "reason": detail})
            continue
        kept_total += len(held)
        for line, category in sorted(found):
            src = detail[line - 1].strip() if 0 < line <= len(detail) else ""
            findings.append({"path": rel, "line": line, "category": category, "lang": "python", "text": src[:TEXT_MAX]})
    def is_new(f):  # a finding with a step is new when any code line of that step is added
        lines = added.get(f["path"], (None, ()))[1]
        return any(n in lines for n in f.get("step", (f["line"],)))

    new = [f for f in findings if f["category"] in NEW_FAILS and is_new(f)]
    old = sum(1 for f in findings if f["category"] in NEW_FAILS) - len(new)
    for f in new:
        print(f"{f['path']}:{f['line']}: {f['category']}: {f['text']}")
        print(f"    {REMEDY[f['category']]}")
    touched = [u for u in unread if u["path"] in added]
    for u in unread:
        print(f"UNREAD {u['path']}: {u['reason']}" + ("" if u in touched else " (not touched by the branch)"))
    hang = counts["test-cap"] + counts["wait-cap"]
    kept = f"; kept {kept_total}" if kept_total else ""
    print(f"{len(new)} new time-pinned in {len({f['path'] for f in new})} files "
          f"(sleep {sum(f['category'] == 'sleep' for f in new)}, "
          f"elapsed-assert {sum(f['category'] == 'elapsed-assert' for f in new)}, "
          f"fixed-number {sum(f['category'] == FIXED for f in new)}{retry_count(new)}); {old} old (allowed until a change touches the line); "
          f"hang guards {hang} (allowed){ui_count(findings)}; {len(unread)} unread{kept}")
    if new:
        return 1
    return 2 if touched else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("root", help="the repo root, or any folder")
    ap.add_argument("--json", action="store_true", help="print one JSON object")
    ap.add_argument("--check", action="store_true",
                    help="exit non-zero only on a sleep, an elapsed-assert or an unread file")
    ap.add_argument("--base", metavar="REF",
                    help="with --check: fail only on a sleep or an elapsed-assert on a line added since the merge base with REF")
    args = ap.parse_args(argv)
    shebang_kind.cache_clear()
    if args.base is not None and (not args.check or args.json):
        ap.error("--base needs --check and takes no --json")
    root = os.path.abspath(args.root)
    if not os.path.isdir(root):
        print(f"unknown: the folder {root} cannot be read")
        return 2
    files, unread = list_files(root)
    if files is None:
        print(f"unknown: git ls-files failed in {root}")
        return 2
    added = None
    if args.base is not None:  # the verdict reads only added lines, so only the files the branch touches are read
        added, failed = read_added(root, args.base)
        if failed:
            return failed
        files = [rel for rel in files if rel in added]
    findings = []
    kept_total = 0
    for rel in files:
        kind = finder_kind(root, rel)
        if kind is None:
            continue
        found, detail, held = scan_file(root, rel, kind)
        if found is None:
            unread.append({"path": rel, "reason": detail})
            continue
        kept_total += len(held)
        for line, category in sorted(found):
            if category == OWN_CAP:
                continue
            src = detail[line - 1].strip() if 0 < line <= len(detail) else ""
            findings.append({"path": rel, "line": line, "category": category, "lang": kind,
                             "text": src[:TEXT_MAX]})
            if category == "wait-cap" and (line, OWN_CAP) in found:
                findings[-1]["own_bound"] = True
    for rel in files:
        add_retries(root, rel, findings, unread)
    findings.sort(key=lambda f: (f["path"], f["line"]))
    counts = {c: sum(1 for f in findings if f["category"] == c) for c in CATEGORIES}
    if any(f["category"] == UI_WAIT for f in findings):
        counts[UI_WAIT] = sum(f["category"] == UI_WAIT for f in findings)
    if any(f["category"] == "retry" for f in findings):
        counts["retry"] = sum(f["category"] == "retry" for f in findings)
    if args.base is not None:
        return report_new_only(root, added, findings, unread, counts, kept_total)
    if args.json:
        print(json.dumps({"findings": findings, "unread": unread, "counts": counts}, indent=1))
    else:
        for f in findings:
            print(f"{f['path']}:{f['line']}: {f['category']}: {f['text']}")
        for u in unread:
            print(f"UNREAD {u['path']}: {u['reason']}")
        kept = f"; kept {kept_total}" if kept_total else ""
        if args.check:
            # --check allows a hang guard (a wait-cap or a test-cap), so the summary counts it apart.
            pinned = [f for f in findings if f["category"] in CHECK_FAILS]
            nfiles = len({f["path"] for f in pinned})
            print(f"{len(pinned)} time-pinned in {nfiles} files (sleep {counts['sleep']}, "
                  f"elapsed-assert {counts['elapsed-assert']}{retry_count(pinned)}); hang guards "
                  f"{counts['test-cap'] + counts['wait-cap']} (allowed; check each cap sits well above the run); "
                  f"{len(unread)} unread{ui_count(findings)}{kept}")
        else:
            nfiles = len({f["path"] for f in findings})
            print(f"{len(findings)} time-pinned in {nfiles} files (sleep {counts['sleep']}, "
                  f"elapsed-assert {counts['elapsed-assert']}, test-cap {counts['test-cap']}, "
                  f"wait-cap {counts['wait-cap']}{ui_count(findings)}{retry_count(findings)}); {len(unread)} unread{kept}")
    if args.check:
        # A wait-cap or a test-cap is a hang guard the owner keeps (item 345), so it never fails the check.
        if any(f["category"] in CHECK_FAILS for f in findings):
            return 1
        return 2 if unread else 0
    if findings:
        return 1
    return 2 if unread else 0


if __name__ == "__main__":
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main())
