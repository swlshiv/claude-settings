#!/usr/bin/env python3
"""Fails when a change adds or edits a list whose strings are mostly held by a list in another file, or a module constant
whose value another file already holds.

    python3 lint/check_copied_lists.py --base origin/main [--root DIR]    judge the lists the range adds or changes
    python3 lint/check_copied_lists.py --all [--root DIR]                 list every copy on the tree, then `copied-lists: total <n>`

Rule: building-one-home-per-capability (each thing has one home, and every other copy points at it). The owner banned a
retyped list on Dec 12, 2026 (14:12 CST), and ruled that a copy which must stay is a named exception with a check that keeps
it in line (15:39 CST). Decision: copied-lists-fail.

A list is a Python list, set, tuple, or dict (its string keys), a JSON array, or the step names (`uses: <ref>` for a step with no name) or the run commands (each line of a multi-line run body) of a
GitHub workflow in .github/workflows/ (each one list over the whole file). Its strings are its distinct, non-empty str items.
No string is cut by its length: a cut at 3 characters hides 99 copies, and 5 of the 6 read are real, such as the `.md`, `.txt`
extension set that two files each spell. A list is a copy when another file holds a list with at least SHARE percent of its
strings (`k of n strings are held by`), and that other list is the home. A list counts only when it holds FLOOR strings or more,
and so does a home.

Which of two lists is the home. Two lists that hold each other, both test or both not: the one that rank_key puts first, the file
added to git first, a file the range leaves alone, then the path. The add order is the position of each file's first adding commit
in one `git log`, so two files that one commit added tie, and a file git has no commit for (a new one) is the newest. A list that
holds another, and is not held by it, is the home of the smaller one. A test and a product list: the product list is the home,
except that with --base a test is the home of a new product list (one the base file held no list of, at SHARE percent) when the
range leaves the test file alone, so a new product list that an older test holds is a copy, and a test that pins an older product
list is the copy. With --all no list is new, so a test is the home of a product list only when it holds it and is not held by it.
When the home is a test, the line ends `Fix: move the list to one non-test file, and import it in both.`, so no line tells a reader
to import from a test. A non-test home is named before a test one that holds more.

Judged: with --base, a list with a line the range adds (moved lines excepted, lint/diff_moves.py) whose strings the base
file did not already hold as a list, so a reflow or a move is no new copy. A range that deletes the `# copy-of:` marker above a
list edits it too (freed_openers), and the list is judged though its strings are the base's. With --all, every list.

Pointing at the home passes: an import, or a read of the home at run time, has no list in it. A copy that must stay says so
on the line above the list's opener, in a Python comment:

    # copy-of: <home-path>: <reason>

It is refused when the reason is empty, and when no list of the named file holds every string of the copy: a marked copy is
equal to its home or a subset of it, so a string it has that the home lacks is drift.
With --base, a marker is judged when the range touches the marked list and also when it touches the named home, though the range
leaves the copy alone (all_markers: one `git grep` for `copy-of:`, no parse), since a copy drifts when its home changes. A stated
copy is never the home of the file it names. A marker must stand on the line right above the list or the constant: a marker whose
next line opens neither, a comment or a blank line between them, is refused, so the copy is never left unchecked in silence
(detached_markers, over every marker with --all, and with --base over the markers in a touched file or naming a touched home).
A workflow has no marker: fix a copy there by reading the home. A JSON list that must stay has a row in JSON_KEPT, keyed
`<file>#<json path>`, naming the test (`<file>::<case>`) that keeps it equal to its home. A row whose JSON file or case is gone
is refused, with --base when the range touches the JSON file or the test file, and always with --all.

Readers: Python by `ast` (comments by `tokenize`); JSON by `json` (the decoder's array hook gives each array's place); a
workflow by lint/workflow_steps.py, the one home of the step reader; the changed lines by lint/check_comment_narration.py
`added_lines`. A string in a comment or a docstring is no list. Not read: JavaScript, shell, Swift and YAML outside
.github/workflows/; two lists in one file (a list pairs only with a list of another file); a string joined by `+` or split in
two literals, and a list built by `+`, `*` or a spread (only the literal strings in it count); a dict's values (its keys
count); two files whose markers name each other (each is a stated copy of the other, so no list is the home).

Values: a module constant is `NAME = <str, int or float literal>` at the top of a non-test Python file (an annotated one too, and
each name of a chain `A = B = "x"`). A name counts by its last binding at module level, as the module holds it at run time. It
is a copy when the change adds or edits its lines (moved lines excepted; the line above counts only when it is the constant's own
marker, `touched_constants`; a deleted marker above it counts as an edit) and another non-test file holds the same value, in one
of two ways: under the same NAME, when the name has MIN_WORDS words (MIN_NUMBER_WORDS for a number), or under any name, when the
value is a string of LONG characters or more. The home is picked as for lists (rank_key). A value is judged whenever its line is
touched, also when the base held the same pair: a copy that starts failing as things touch it is the point (owner, 15:49 CST Dec
12, 2026). The marker is the one of lists, on the line above the constant, and it passes only while the named file, not the
constant's own, holds a constant of the same type and value (a marker that names its own file is refused). A test file is not
judged, and is never a home: a test that retypes a value goes red when the home changes. A `_test_*` helper is a test file here
and for lists (is_test). Not read: tuple unpacking
(`A, B = ...`), a constant below module level, a negative number, a bool, None, bytes, JavaScript, shell.

Exit 0 clean. Exit 1 on a copy or a bad marker, one line each:
    <path>:<line>: copied-lists: <k> of <n> strings are held by <home-path>:<home-line>. Fix: import or read the home.<second way>
    <path>:<line>: copied-values: <NAME> = <value> is also held by <home-path>:<home-line>[ as <NAME>]. Fix: import or read the home.<second way>
With --all the last two lines are `copied-values: total <n>` and `copied-lists: total <n>`.
The second way (second_way), on a copied list and a copied value alike: a Python copy is told to put `# copy-of: <home-path>: <reason>` on the line above the list, a JSON copy to
add a JSON_KEPT row, a workflow copy nothing, each only where a pointer cannot work and a check or test keeps the two equal.
Exit 2 is unknown, never a pass: `unknown: base <REF> not in this clone`, and `unknown: <path>: ...` for a changed file that is
not UTF-8 text, does not parse, or that git shows only as binary or untracked. A refusal beside an unknown exits 1.

SHARE and FLOOR are the two fixed numbers. The comment on each says what the next value up and down does on this tree. No path is
skipped: docs, mods, fixtures and lock files change no copy of the first sweep (before the `_test_` helper rule).

Cost: no hook, no log, no timer, no process left running. With --base: one `git diff`, one `git diff -G copy-of:` for the deleted markers, one `git merge-base`, one `git ls-files`, one `git grep` for the markers, a
read of the text of each tracked .py, .json and workflow file, a parse of the files that spell enough of the judged strings to hold
a home (may_hold; a file that spells a string another way, such as an escape, counts as spelling it), and one `git log` over the
files of the lists that hold each other. A file whose text does not hold a key is read once more with each pair of adjacent string literals joined (`joined`), one regex pass over its text. Values add, with --base, a parse of the constants of each changed non-test .py file and of
each other non-test .py file whose text spells a judged name or a piece of a judged long string (value_homes, from the texts already
read), and no process. With --all: a parse of every tracked file, the constants of every non-test .py file, and the same `git log`.
Measured on this tree, Dec 12, 2026, on a busy machine, with a run of the check on each of the last 100 first-parent merges of
main: median 2.7 s, longest 24.3 s. `--all` on this head took 23 s. On 43 of the 100 merges of an earlier run, a run that parses
every tracked file read the same as the run that skips files by their text, in 336 s against 42 s.
"""
import argparse
import ast
import bisect
import functools
import io
import json
import json.decoder
import json.scanner
import os
import re
import sys
import tokenize
import warnings
from collections import defaultdict

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "hooks"))
sys.path.insert(0, HERE)
import _nowindow  # noqa: E402  the one home of a no-window child start (hooks/_nowindow.py)
import guard_paths  # noqa: E402  the one home of what a test path is (hooks/guard_paths.py)
import check_comment_narration as narration  # noqa: E402  the one home of the git reader and the added-line reader
import workflow_steps  # noqa: E402  the one home of the workflow step reader

Unread = narration.Unread

# SHARE and FLOOR are the check's two fixed numbers. Each was swept on this tree on Dec 12, 2026 with `--all`, and the lists a step adds or drops were read by hand from a random sample.
#
# SHARE, the percent of a list's strings that another file's list must hold. At 75, 18 lists more read as copies, 6 of 8 and 9 of 12
# lists; 2 of 10 sampled are real (the shell names of `FG_INTERPRETERS` in hooks/guard_stream.py), the rest share a vocabulary by chance:
# modal verbs (`_MODALS` in lint/_clause.py), environment variable names (the `env.update` call of hooks/test_daily_note.py). At 85, 49 lists drop out; 6 of 10 sampled are real,
# a copy that drifted by one string, such as a 5 of 6 list of merge options (the `argv` of a review log test at the time of the sweep, against
# `MERGE_OPTIONS` in hooks/merge_options.py). 80 is the highest value that still reads a 5 of 6 copy as one; the step below it adds mostly chance overlap.
SHARE = 80
# FLOOR, the fewest strings a list holds to be judged, as a copy or as a home. At 5, the lists judged grow from 1437 to 3382 and 367 more
# read as copies; 3 of 12 sampled are real (the `npm`, `pnpm`, `uv` runners of `ENV_LOADER_COMMANDS` in hooks/guard_env.py) and the rest are payload field
# names that unrelated tests each spell (the `tool_input` of hooks/test_question_form_letters_frozen.py). At 7, 142 copies drop out; 7 of 12
# sampled are real, such as the commit value flags that `_MESSAGE_ELSEWHERE` in hooks/guard_merge.py and `VALUE_FLAGS` in hooks/guard_write.py each spell. 6 is the smallest size
# whose lists are mostly real copies.
FLOOR = 6
# JSON has no comment, so a JSON list that must repeat its home has no marker. It has a row here instead: the key is
# `<file>#<json path>` (object keys joined by dots, an array position as `[n]`), and the value is `<test file>::<case>`, the test
# that keeps the list equal to its home. `<case>` is a function, or `Class.method`, of that file, matched exactly. A row whose JSON file or case is gone
# is refused (kept_rows), so an excuse does not outlive its test. A Python or workflow list never has a row: it has the copy-of marker.
JSON_KEPT = {
    # the ready list names steps of .github/workflows/checks.yml; the case reads both files, so a renamed step fails it
    ".github/stamp.json#merge.readyChecks":
        "lint/test_checks_step_scope.py::ReadyListMatchesCi.test_each_ready_check_names_a_step_of_its_job",
}
OWN_KEPT = frozenset(JSON_KEPT)  # the rows of claude-settings itself: their tests are in no other repo
# MIN_WORDS, MIN_NUMBER_WORDS and LONG are the value rule's three fixed numbers. Each was swept on this tree on Dec 12, 2026 over the 1529
# constants of the 201 non-test Python files, the hits were read by hand, and the replay of the last 100 merges of main was read.
# MIN_WORDS and MIN_NUMBER_WORDS were fit on the 15 same-name groups of that tree, not on a second one.
#
# MIN_WORDS, the words a name holds to be judged by its name alone. At 1, 2 hits more, ABSENT and UNREADABLE, both chance: a one-word
# name is a common word that two files each use for their own state. At 3, 6 real hits drop out (RECORDS_PAGE, STEP_DIR, STANDING_ROLE).
MIN_WORDS = 2
# MIN_NUMBER_WORDS, the same for a number. At 2, 3 hits more, GIT_TIMEOUT twice and TOOL_TIMEOUT, all chance: each file picks its own
# bound and two land on the same one. READY_PAGE_CLEANUP_SECONDS, 4 words, is the one real number hit; 3 and 4 keep it, 5 drops it.
MIN_NUMBER_WORDS = 3
# LONG, the characters of a string that is judged under any name. At 20, 8 hits, all real. The band 12 to 19 adds 10: 7 real (the
# `.github/stamp.json` path, `MUTATE_VERDICT_DIR`, `agent-model-cap.md`, `all-jobs-passed`) and 3 a copy of a name this repo does not
# own or another check covers (a strftime format, a model id, `CLAUDE_CONFIG_DIR`). At 10 or 11, 10 hits more, half chance: `origin/main`
# under 4 names, `unreadable`. The replay of 100 merges refuses 2 at 20 and 3 at 12, all real. 12 is the smallest value whose added hits are mostly real.
LONG = 12
MARKER = re.compile(r"#\s*copy-of:\s*([^\s:]*)[ \t]*(?::[ \t]*(.*))?$")
ADJACENT = re.compile(r"""["']\s*["']""")
WORKFLOWS = ".github/workflows/"
TEST_HOME_FIX = "move the list to one non-test file, and import it in both."  # the only home is a test: the fix never says to import from one

# The second way out is right only where a pointer cannot work and a check or test keeps the two equal; an exception with no such check is refused.
SECOND_WAY = " Or, only where a pointer cannot work and a check or test keeps the two equal, "


def second_way(lst, home):
    """The second way out, named in the refusal line of a copied list (`lst` a Lst) and of a copied value (`lst` a Const): the marker
    line for a Python copy, the JSON_KEPT row for a JSON one, none for a workflow (it takes no comment and no row, so its fix is to
    read the home)."""
    kind = kind_of(lst.path)
    if kind == "python":
        return SECOND_WAY + "put `# copy-of: %s: <reason>` on the line above the list." % home.path
    if kind == "json":
        return SECOND_WAY + "add a JSON_KEPT row that names the test."
    return ""


class Row(str):
    """A refusal line for a copy, with its parts as fields: where the copy is, where its home is, and `names`, the strings
    of the list or the one value."""

    def __new__(cls, text, path, line, home, home_line, names):
        self = super().__new__(cls, text)
        self.path, self.line, self.home, self.home_line, self.names = path, line, home, home_line, frozenset(names)
        return self


class Lst:
    """One list: where its opener is, the last line it spans, and its distinct strings."""

    def __init__(self, path, line, end, strings, key=None, call=False):
        self.path, self.line, self.end, self.strings = path, line, end, frozenset(strings)
        self.key = key  # a JSON array's `<file>#<json path>`, the key of its JSON_KEPT row
        self.call = call  # the argument vector of a program: a call, no list of facts


class Const:
    """One module constant: where it stands, its name and its literal value."""

    def __init__(self, path, line, end, name, value):
        self.path, self.line, self.end, self.name, self.value = path, line, end, name, value
        self.key = (type(value).__name__, value)  # 10 and 10.0 are two values


@functools.lru_cache(maxsize=None)
def is_test(path):
    """A test path by the shared reader, or a `_test_*` helper. The shared reader (hooks/guard_paths.py) leaves a helper out, and
    widening it would change which files a builder may not edit, so this check adds the prefix itself. The two readers of product code
    (REPLAY_PROFILES in hooks/mutate_guard.py, lint/check_python_floor.py) both skip a helper too. A helper is a fixture, which is no home."""
    return guard_paths.is_test_rel(path) or os.path.basename(path).startswith("_test_")


def kind_of(path):
    """The reader of a path: 'python', 'json', 'workflow', or None for a file this check does not read."""
    if path.endswith(".py"):
        return "python"
    if path.endswith(".json"):
        return "json"
    if path.startswith(WORKFLOWS) and path.endswith((".yml", ".yaml")):
        return "workflow"
    return None


@functools.lru_cache(maxsize=1)
def parse_python(path, text):
    """The tree of a Python file, kept for the one call after it: lists and constants read the same file in a row."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # a file's own SyntaxWarning (an invalid escape) is not this check's output
            return ast.parse(text)
    except (SyntaxError, ValueError, RecursionError) as e:
        raise Unread("%s: does not parse: %s" % (path, e))


# The programs a list may start with, and the callables that start a program. `run` and `call` are too common a name to
# count unless `subprocess` or `_nowindow` owns them.
PROGRAMS = frozenset(("ffmpeg", "ffprobe", "git", "gh", "python", "python3", "node", "npm", "npx", "xcodebuild", "xcrun",
                      "swift", "bash", "sh", "pwsh", "powershell", "docker", "curl", "rsync", "ssh", "osascript",
                      "codesign", "launchctl", "magick", "brew", "pip", "uv", "cargo", "sips", "plutil"))
SPAWNS = frozenset(("Popen", "check_output", "check_call", "run_until_hang", "spawn", "spawnSync", "execFile",
                    "execFileSync", "Process", "create_subprocess_exec", "execv", "execve", "execvp", "execvpe"))
SPAWN_OWNERS = frozenset(("subprocess", "_nowindow"))


def starts_program(items):
    """True when `items`, the values of a list in order (None for one that is no literal), start with a program's name and
    hold an option word."""
    head = items[0] if items else None
    return (isinstance(head, str) and head.replace("\\", "/").rsplit("/", 1)[-1].removesuffix(".exe") in PROGRAMS
            and any(isinstance(i, str) and len(i) > 1 and i.startswith("-") for i in items[1:]))


def called_name(func):
    return func.attr if isinstance(func, ast.Attribute) else func.id if isinstance(func, ast.Name) else ""


def spawn_argument(call, helpers):
    """The expression `call` hands to a program as its argument vector, or None. `helpers` is {name: (parameter,
    position)} of the file's own functions that hand a parameter on."""
    name, func = called_name(call.func), call.func
    owned = isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name) and func.value.id in SPAWN_OWNERS
    param, position = helpers.get(name, (None, 0))
    if param is None and not (name in SPAWNS or (owned and name in ("run", "call"))):
        return None
    for keyword in call.keywords:
        if keyword.arg == (param or "args"):
            return keyword.value
    return call.args[position] if len(call.args) > position else None


def argv_parts(expr):
    """The nodes that make up an argument vector: `expr`, and each operand, star and branch of it."""
    yield expr
    if isinstance(expr, (ast.List, ast.Tuple)):
        for element in expr.elts:
            if isinstance(element, ast.Starred):
                yield from argv_parts(element.value)
    elif isinstance(expr, ast.BinOp):
        yield from argv_parts(expr.left)
        yield from argv_parts(expr.right)
    elif isinstance(expr, ast.IfExp):
        yield from argv_parts(expr.body)
        yield from argv_parts(expr.orelse)


def scope_nodes(scope):
    """Each node of a module or a function, without the functions and classes inside it."""
    stack = list(ast.iter_child_nodes(scope))
    while stack:
        node = stack.pop()
        yield node
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            stack.extend(ast.iter_child_nodes(node))


def argv_nodes(tree):
    """The ids of the list nodes of a module that are an argument vector: handed to a spawn, directly, through a function
    of this file, or through a name of the same scope that is built up first."""
    scopes = [tree] + [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    bodies = [(scope, list(scope_nodes(scope))) for scope in scopes]
    helpers, out = {}, set()
    while True:
        before = len(helpers)
        for scope, nodes in bodies:
            handed = [a for n in nodes if isinstance(n, ast.Call) for a in [spawn_argument(n, helpers)] if a is not None]
            parts = [part for a in handed for part in argv_parts(a)]
            names = {p.id for p in parts if isinstance(p, ast.Name)}
            for node in nodes:
                if isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
                    targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                    if node.value is not None and any(isinstance(t, ast.Name) and t.id in names for t in targets):
                        parts.extend(argv_parts(node.value))
                elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.args
                      and node.func.attr in ("extend", "append", "insert") and isinstance(node.func.value, ast.Name)
                      and node.func.value.id in names):
                    parts.extend(argv_parts(node.args[-1]))
            out.update(id(p) for p in parts if isinstance(p, (ast.List, ast.Tuple)))
            if scope is not tree:
                params = [a.arg for a in scope.args.posonlyargs + scope.args.args]
                skip = 1 if params[:1] in (["self"], ["cls"]) else 0
                spread = [scope.args.vararg.arg] if scope.args.vararg else []
                for part in parts:
                    if isinstance(part, ast.Name) and part.id in params[skip:]:
                        helpers[scope.name] = (part.id, params.index(part.id) - skip)
                    elif isinstance(part, ast.Name) and part.id in spread:
                        out.update(id(a) for _, other in bodies for n in other if isinstance(n, ast.Call)
                                   and called_name(n.func) == scope.name for a in n.args
                                   if isinstance(a, (ast.List, ast.Tuple)))
        if len(helpers) == before:
            return out


def python_lists(path, text):
    """Every list, set, tuple and dict display of a Python file, with the str constants it holds directly."""
    tree = parse_python(path, text)
    out, argv = [], argv_nodes(tree)
    for node in ast.walk(tree):
        if isinstance(node, (ast.List, ast.Set, ast.Tuple)):
            items = node.elts
        elif isinstance(node, ast.Dict):
            items = node.keys  # a ** spread has a None key
        else:
            continue
        strings = {i.value for i in items if isinstance(i, ast.Constant) and isinstance(i.value, str) and i.value}
        if len(strings) >= FLOOR:
            call = id(node) in argv or (isinstance(node, (ast.List, ast.Tuple)) and starts_program(
                [i.value if isinstance(i, ast.Constant) else None for i in items]))
            out.append(Lst(path, node.lineno, node.end_lineno, strings, call=call))
    return out


def python_constants(path, text):
    """Every module-level `NAME = <literal>` of a Python file, where NAME is upper case and the literal is a non-empty str, an int
    or a float. An annotated one counts, and so does each name of a chain (`A = B = "x"`). A name counts by its last binding at
    module level, as the module holds it at run time: a name bound again to another literal reads that one, and a name whose last
    binding is no such literal (a call, an `+=`) is no constant. A tuple target, a bool, None, bytes and a negative number (a
    unary minus) do not count."""
    last = {}
    for node in parse_python(path, text).body:
        if isinstance(node, ast.Assign):
            targets, value = node.targets, node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            targets, value = [node.target], node.value
        elif isinstance(node, ast.AugAssign):
            targets, value = [node.target], None
        else:
            continue
        literal = (isinstance(value, ast.Constant) and isinstance(value.value, (str, int, float))
                   and not isinstance(value.value, bool) and value.value != "")
        for target in targets:
            if isinstance(target, ast.Name) and target.id.isupper():
                last.pop(target.id, None)  # the order is that of the last binding
                last[target.id] = Const(path, node.lineno, node.end_lineno, target.id, value.value) if literal else None
    return [c for c in last.values() if c]


def python_comments(text):
    """{line: comment text} for each comment that stands alone on its line."""
    out = {}
    try:
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            if tok.type == tokenize.COMMENT and not tok.line[:tok.start[1]].strip():
                out[tok.start[0]] = tok.string
    except (tokenize.TokenError, IndentationError, SyntaxError):
        pass
    return out


def json_lists(path, text):
    """Every JSON array. The decoder's own array reader runs inside a hook that records where each array opens and ends, so
    the line numbers come from `json` and no second JSON reader exists. The pure-Python scanner is the one that calls the hook."""
    seen = []
    decoder = json.JSONDecoder()

    def parse_array(s_and_end, scan_once, *rest):
        values, stop = json.decoder.JSONArray(s_and_end, scan_once, *rest)
        seen.append((s_and_end[1] - 1, stop - 1, values))
        return values, stop

    decoder.parse_array = parse_array
    decoder.scan_once = json.scanner.py_make_scanner(decoder)
    try:
        document = decoder.decode(text)
    except (ValueError, RecursionError) as e:
        raise Unread("%s: does not parse: %s" % (path, e))
    where = {}
    json_paths(document, "", where)
    newlines = [m.start() for m in re.finditer("\n", text)]
    out = []
    for start, end, values in seen:
        strings = {v for v in values if isinstance(v, str) and v}
        if len(strings) >= FLOOR:
            out.append(Lst(path, bisect.bisect_left(newlines, start) + 1, bisect.bisect_left(newlines, end) + 1, strings,
                           "%s#%s" % (path, where.get(id(values), "")), call=starts_program(values)))
    return out


def json_paths(value, here, found):
    """Fill `found` with {id of each array: its path}: object keys joined by dots, an array position as `[n]`."""
    if isinstance(value, dict):
        for key, child in value.items():
            json_paths(child, "%s.%s" % (here, key) if here else key, found)
    elif isinstance(value, list):
        found[id(value)] = here
        for n, child in enumerate(value):
            json_paths(child, "%s[%d]" % (here, n), found)


def unquoted(value):
    """`value` without one pair of quotes around the whole of it."""
    return value[1:-1] if len(value) > 1 and value[0] == value[-1] and value[0] in "'\"" else value


def workflow_value(raw):
    """A step's `name:` or `uses:` value without its inline comment or its quotes."""
    return unquoted(workflow_steps.drop_comment(raw or "").strip())


def run_lines(body):
    """The command lines of a `run:` body, each without its shell comment and its quotes. The body is shell text, so a `#` inside
    quotes (`echo "a # b"`) is no comment: the shell scan of lint/check_comment_narration.py finds the comments. A body that scan
    cannot read (an unclosed quote) falls back to the YAML rule of `workflow_steps.drop_comment`, line by line."""
    try:
        src = "\n" + body  # the lead newline makes a `#!` first line a comment, as the YAML rule read it
        spans = narration.shell_comment_spans("run body", src)
    except narration.Unread:
        return [v for v in (workflow_value(line) for line in body.split("\n")) if v]
    for start, end in reversed(spans):
        src = src[:start] + src[end:]
    return [v for v in (unquoted(line.strip()) for line in src.split("\n")) if v]


def workflow_lists(path, text):
    """Two lists for a workflow: the names of all its steps (`uses: <ref>` for a step with no name) and the lines of the run bodies of all its `run:` steps."""
    text = text.replace("\r\n", "\n")  # a CRLF file reads as an LF one; each line keeps its number
    _, _, jobs = text.partition("\njobs:\n")
    base = len(text) - len(jobs)
    names, runs, pos = [], [], 0
    newlines = [m.start() for m in re.finditer("\n", text)]
    for job in workflow_steps.job_re(r"[\w-]+").finditer(jobs):
        for step in workflow_steps.step_blocks(job.group(1)):
            at = text.find(step, max(pos, base))
            if at < 0:
                continue
            pos = at
            line = bisect.bisect_left(newlines, at) + 1
            name = workflow_value(workflow_steps.step_key(step, "name"))
            uses = workflow_value(workflow_steps.step_key(step, "uses"))
            if not name and uses:
                name = "uses: " + uses  # an unnamed step is its `uses:` line, as lint/test_checks_step_scope.py `identity` names it
            if name:
                names.append((name, line))
            for run in run_lines((workflow_steps.run_body(step) or "").rstrip("\n")):  # each line of a multi-line run body is a command, as lint/test_windows_split.py LINUX_SUITES spells them
                runs.append((run, line))
    out = []
    for members in (names, runs):
        if len({s for s, _ in members}) >= FLOOR:
            out.append(Lst(path, members[0][1], members[-1][1], {s for s, _ in members}))
    return out


def read_lists(path, text):
    return {"python": python_lists, "json": json_lists, "workflow": workflow_lists}[kind_of(path)](path, text)


def read_text(root, path):
    """The file's text, or raises Unread when it is not UTF-8 text."""
    try:
        with open(os.path.join(root, path), "rb") as f:
            return f.read().decode("utf-8")
    except UnicodeDecodeError:
        raise Unread("%s: not UTF-8 text" % path)
    except OSError as e:
        raise Unread("%s: cannot read: %s" % (path, e))


def read_tree(root, paths, texts=None):
    """(lists, unknown) over `paths`; `texts` holds the text of a path read before. A tracked file that is gone from the disk is
    no list; one that cannot be read is named."""
    lists, unknown = [], []
    for path in paths:
        if not os.path.exists(os.path.join(root, path)):
            continue
        try:
            lists += read_lists(path, (texts or {}).get(path) or read_text(root, path))
        except Unread as e:
            unknown.append("unknown: %s" % e)
    return lists, unknown


def tracked(root):
    return [p for p in narration.git("ls-files", "-z", cwd=root).split("\0") if p and kind_of(p)]


def joined(text):
    """The text with each pair of adjacent string literals read as one (`"ab" "cd"` as `abcd`), as Python reads them, so a string that
    a file wraps in two literals is found. It widens a file filter and never a verdict: the file is parsed to judge it."""
    return ADJACENT.sub("", text)


def raw_key(string):
    """The first 24 characters of a string as a file spells them, or None when a quote, a backslash, a control or a non-ASCII
    character in them can be spelled another way (an escape, a JSON \\u). A string cut at 24 reads the same when a file wraps it; a string that a file spells as two literals inside
    those 24 characters is found through `joined`."""
    head = string[:24]
    return None if re.search(r"""[\\'"\x00-\x1f\x7f-\U0010ffff]""", head) else head


def may_hold(root, paths, candidates, keep):
    """({path: text}, paths) for the files that may hold a list with SHARE percent of some candidate's strings: a file that
    spells enough of its strings (raw_key), a file `keep` names, and a file that cannot be read (read_tree names it). A file
    this leaves out spells fewer strings than a home needs, so it holds no home. It reads only the text of each file, so a
    range with no list to judge parses nothing but its own files. A home that holds `need` of n strings holds one of any
    n - need + 1 of them, so a file is first asked for the longest n - need + 1 keys, and only then for all of them."""
    wants = []
    for lst in candidates:
        keys = sorted((raw_key(s) for s in lst.strings), key=lambda k: -len(k or ""))
        need = (SHARE * len(keys) + 99) // 100
        wants.append((need, keys[:len(keys) - need + 1], keys))
    texts, out = {}, []
    for path in paths:
        try:
            text = texts[path] = read_text(root, path)
        except Unread:
            out.append(path)
            continue
        memo, whole = {}, []

        def spelled(key):
            if key is None:
                return True
            if key not in memo:
                if key in text:
                    memo[key] = True
                else:
                    if not whole:
                        whole.append(joined(text))
                    memo[key] = key in whole[0]
            return memo[key]

        if path in keep or any(any(spelled(k) for k in few) and sum(1 for k in keys if spelled(k)) >= need
                               for need, few, keys in wants):
            out.append(path)
    return texts, out


def add_order(root, paths):
    """{path: n}, n the position of the path's first adding commit in `git log` (newest first, so a bigger n is older).
    A path git has no adding commit for is left out and reads as the newest."""
    order, n = {}, -1
    if not paths:
        return order
    out = narration.git("--literal-pathspecs", "log", "--no-renames", "--diff-filter=A", "--format=@%H", "--name-only", "--",
                        *sorted(paths), cwd=root)
    for row in out.split("\n"):
        if row.startswith("@"):
            n += 1
        elif row:
            order[row] = n
    return order


def place_rank(path, order, in_range):
    """The sort key that puts the home first between two files that hold the same thing: see rank_key in the docstring."""
    return (is_test(path), -order.get(path, -1), path in in_range, path)


def judge(root, lists, candidates, in_range, comments_of, unchanged=(), fresh=None):
    """The refusal lines for `candidates` (Lst objects). `in_range` is the set of paths the range changes; `comments_of(path)`
    is that file's {line: comment}; `unchanged` holds the id of each candidate whose strings the base file already held, which
    only a marker judges. `fresh` holds the id of each candidate the base file held no list of (see run_range), or is None on the
    whole tree."""
    usable = [l for l in lists if len(l.strings) >= FLOOR]
    where = defaultdict(list)
    for index, lst in enumerate(usable):
        for s in lst.strings:
            where[s].append(index)
    pairs, out, needed = {}, [], set()
    for lst in candidates:
        if len(lst.strings) < FLOOR:
            continue
        # A list that holds `need` of the n strings holds one of the n - need + 1 rarest, so only those are looked up.
        need = (SHARE * len(lst.strings) + 99) // 100
        rarest = sorted(lst.strings, key=lambda s: len(where[s]))[:len(lst.strings) - need + 1]
        found = []
        for j in {j for s in rarest for j in where[s]}:
            other = usable[j]
            k = len(lst.strings & other.strings)
            if other.path != lst.path and k >= need:
                mutual = k * 100 >= SHARE * len(other.strings)
                found.append((other, k, mutual))
                if mutual and is_test(other.path) == is_test(lst.path):
                    needed.update((lst.path, other.path))
        pairs[id(lst)] = found
    order = add_order(root, needed)

    def rank_key(path):
        return place_rank(path, order, in_range)

    def is_home(lst, other, mutual):
        if is_test(other.path) and not is_test(lst.path):
            if not guard_paths.is_test_rel(other.path):
                return False  # a `_test_*` helper is a fixture, which is no home of a product list
            # A test list holds a product list. In a range, the test is the home only of a new product list, and only when the
            # range leaves its file alone, so a test that pins an older product list is the copy, never the product list. On
            # the whole tree (`fresh` is None) no list is new, so a test is the home only of a product list it holds and
            # that does not hold it.
            return (id(lst) in fresh and other.path not in in_range) if fresh is not None else not mutual
        return rank_key(other.path) < rank_key(lst.path) if mutual else True

    for lst in candidates:
        if len(lst.strings) < FLOOR:
            continue
        if lst.key in JSON_KEPT:
            continue  # kept_rows judges the row
        marker = MARKER.match(comments_of(lst.path).get(lst.line - 1, "").strip())
        if marker:
            out += stated_copy(lst, marker, usable)
            continue
        if id(lst) in unchanged:
            continue
        homes = [(k, other) for other, k, mutual in pairs[id(lst)]
                 if not states_copy_of(other, lst.path, comments_of) and is_home(lst, other, mutual)]
        if homes:
            k, home = min(homes, key=lambda h: (is_test(h[1].path), -h[0], rank_key(h[1].path), h[1].line))
            fix = (TEST_HOME_FIX if is_test(home.path) else "import or read the home.") + second_way(lst, home)
            text = ("%s:%d: copied-lists: %d of %d strings are held by %s:%d. Fix: %s"
                    % (lst.path, lst.line, k, len(lst.strings), home.path, home.line, fix))
            out.append((lst.path, lst.line, Row(text, lst.path, lst.line, home.path, home.line, lst.strings)))
    return [text for _, _, text in sorted(out)]


def states_copy_of(lst, home_path, comments_of):
    """True when `lst` carries a `# copy-of:` marker that names `home_path`: a stated copy is never the home of the file it names."""
    marker = MARKER.match(comments_of(lst.path).get(lst.line - 1, "").strip())
    return bool(marker) and marker.group(1) == home_path


def stated_copy(lst, marker, usable):
    """The refusal rows of a list with a `# copy-of:` marker: none when it names a reason and one list of the named file holds every
    string of it, so the copy is equal to its home or a subset of it. Not SHARE: a marked copy is kept in line, so one string it
    has that the home lacks is drift."""
    home_path, reason = marker.group(1), (marker.group(2) or "").strip()
    if not reason:
        return [(lst.path, lst.line, "%s:%d: copied-lists: the copy-of marker on line %d gives no reason. Fix: write it as "
                 "`# copy-of: <home-path>: <reason>`, or import the home." % (lst.path, lst.line, lst.line - 1))]
    if home_path == lst.path:
        return [(lst.path, lst.line, "%s:%d: copied-lists: copy-of names its own file, which is no home. Fix: name the file that holds "
                 "the list, or import the home." % (lst.path, lst.line))]
    if kind_of(home_path) is None:
        return [(lst.path, lst.line, "%s:%d: copied-lists: copy-of names %s, a file this check does not read for lists. Fix: name the "
                 "Python, JSON or workflow file that holds the list, or import the home." % (lst.path, lst.line, home_path))]
    best = max((len(lst.strings & other.strings) for other in usable if other.path == home_path), default=0)
    if best < len(lst.strings):
        return [(lst.path, lst.line, "%s:%d: copied-lists: copy-of names %s, which no longer holds all of this list (%d of %d strings). "
                 "Fix: name the file that holds it, or import the home." % (lst.path, lst.line, home_path, best, len(lst.strings)))]
    return []


def named_enough(const):
    """True when the constant's NAME says what it is for: MIN_WORDS words, MIN_NUMBER_WORDS for a number."""
    words = len([w for w in const.name.split("_") if w])
    return words >= (MIN_WORDS if isinstance(const.value, str) else MIN_NUMBER_WORDS)


def same_thing(const, other):
    """True when `other`, which holds the same value, is a copy relation: the same NAME that says enough, or a long string."""
    return (const.name == other.name and named_enough(const)) or (isinstance(const.value, str) and len(const.value) >= LONG)


def shown(value):
    text = repr(value)
    return text if len(text) <= 40 else (repr(value[:34]) if isinstance(value, str) else text[:37]) + "..."


def stated_value(const, marker, by_path):
    """The refusal rows of a constant with a `# copy-of:` marker: none when it names a reason, names another file, and that file
    holds a constant of the same type and value. A value is exact, not SHARE: one character off is drift."""
    home_path, reason = marker.group(1), (marker.group(2) or "").strip()
    if not reason:
        return [(const.path, const.line, "%s:%d: copied-values: the copy-of marker on line %d gives no reason. Fix: write it as "
                 "`# copy-of: <home-path>: <reason>`, or import the home." % (const.path, const.line, const.line - 1))]
    if home_path == const.path:
        return [(const.path, const.line, "%s:%d: copied-values: copy-of names its own file, which is no home. Fix: name the file that "
                 "holds the value, or import the home." % (const.path, const.line))]
    if kind_of(home_path) != "python" or is_test(home_path):
        return [(const.path, const.line, "%s:%d: copied-values: copy-of names %s, which is no home of a value: the home must be a "
                 "non-test Python file that holds the constant. Fix: name that file, or import the home."
                 % (const.path, const.line, home_path))]
    if const.key not in {h.key for h in by_path.get(home_path, [])}:
        return [(const.path, const.line, "%s:%d: copied-values: copy-of names %s, which no longer holds %s. Fix: name the file that "
                 "holds it, or import the home." % (const.path, const.line, home_path, shown(const.value)))]
    return []


def judge_values(root, by_path, candidates, in_range, comments_of):
    """The refusal rows (path, line, text) for `candidates` (Const objects of non-test files). `by_path` holds the constants of
    every file that may be a home. A test file is neither judged nor a home."""
    where = defaultdict(list)
    for consts in by_path.values():
        for h in consts:
            if not is_test(h.path):
                where[h.key].append(h)
    pairs, needed = {}, set()
    for c in candidates:
        pairs[id(c)] = [h for h in where[c.key] if h.path != c.path and same_thing(c, h)]
        if pairs[id(c)]:
            needed.update([c.path] + [h.path for h in pairs[id(c)]])
    order = add_order(root, needed)
    out = []
    for c in candidates:
        marker = MARKER.match(comments_of(c.path).get(c.line - 1, "").strip())
        if marker:
            out += stated_value(c, marker, by_path)
            continue
        homes = [h for h in pairs[id(c)] if not states_copy_of(h, c.path, comments_of)
                 and place_rank(h.path, order, in_range) < place_rank(c.path, order, in_range)]
        if homes:
            home = min(homes, key=lambda h: (place_rank(h.path, order, in_range), h.line))
            text = ("%s:%d: copied-values: %s = %s is also held by %s:%d%s. Fix: import or read the home.%s"
                    % (c.path, c.line, c.name, shown(c.value), home.path, home.line,
                       "" if home.name == c.name else " as " + home.name, second_way(c, home)))
            out.append((c.path, c.line, Row(text, c.path, c.line, home.path, home.line, [c.value])))
    return out


def probe(value):
    """A piece of a string that a file spells the same way: its longest run of plain characters, cut at 24; None when it has none."""
    runs = re.findall(r"""[^\\'"\x00-\x1f\x7f-\U0010ffff]{6,}""", value)
    return max(runs, key=len)[:24] if runs else None


def wants_text(candidates):
    """A test of a file's text: True when it spells the name of a candidate that is judged by name, or a piece of a long string
    that is judged under any name. A string with no plain run is looked for in every file."""
    names, pieces, every = set(), [], False
    for c in candidates:
        if named_enough(c):
            names.add(c.name)
        if isinstance(c.value, str) and len(c.value) >= LONG:
            piece = probe(c.value)
            if piece is None:
                every = True
            else:
                pieces.append(piece)
    pattern = re.compile(r"\b(?:%s)\b" % "|".join(map(re.escape, sorted(names)))) if names else None

    def wanted(text):
        if every or bool(pattern and pattern.search(text)) or any(p in text for p in pieces):
            return True
        if not pieces:
            return False
        whole = joined(text)  # one join for the file, not one for each piece
        return any(p in whole for p in pieces)

    return wanted


def by_place(row):
    """The sort key of a refusal line: its path, then its line number."""
    path, line, _ = row.split(":", 2)
    return path, int(line)


def case_exists(root, test_file, case):
    """True when `test_file` holds the function `case`, named as `name`, `Class.name` or `Outer.Inner.name` and exactly so; False when the file or the case is gone. Raises Unread
    when the file is there and cannot be read."""
    if not os.path.exists(os.path.join(root, test_file)):
        return False
    text = read_text(root, test_file)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            tree = ast.parse(text)
    except (SyntaxError, ValueError, RecursionError) as e:
        raise Unread("%s: does not parse: %s" % (test_file, e))
    scope = tree
    for name in case.split("."):  # exact: each name is a direct child of the last, a class on the way and a function at the end
        found = [n for n in scope.body if getattr(n, "name", None) == name
                 and isinstance(n, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))]
        if not found:
            return False
        scope = found[0]
    return isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef))


def kept_rows(root, touched_paths=None):
    """(refusal lines, unknown lines) for the JSON_KEPT rows whose JSON file or case is gone. `touched_paths` limits it to the rows whose JSON
    file or test file the range touches (a deleted test is seen too); None reads every row."""
    out, unknown = [], []
    settings = os.path.isfile(os.path.join(root, "lint", "check_copied_lists.py"))  # claude-settings holds this check
    for key, value in sorted(JSON_KEPT.items()):
        if key in OWN_KEPT and not settings:
            continue
        path = key.partition("#")[0]
        test_file, _, case = value.partition("::")
        if touched_paths is not None and path not in touched_paths and test_file not in touched_paths:
            continue
        try:
            if not os.path.exists(os.path.join(root, path)):
                out.append("%s:1: copied-lists: the JSON_KEPT row %s names a JSON file that does not exist. Fix: drop the row."
                           % (path, key))
            elif not case_exists(root, test_file, case):
                out.append("%s:1: copied-lists: the JSON_KEPT row %s names %s, which does not exist. Fix: restore the test, or "
                           "read the home in place of the copy." % (path, key, value))
        except Unread as e:
            unknown.append("unknown: %s" % e)
    return out, unknown


def all_markers(root):
    """[(path, line, home)] of each `# copy-of:` marker line in a tracked .py file. One `git grep` over the tree finds them; no file
    is parsed here. A line that only looks like a marker (a docstring that shows the form) is read again with the file's comments
    by `judge` and `detached_markers`, and ignored there."""
    done = _nowindow.run(["git", "-c", "core.quotepath=off", "grep", "-n", "-F", "-e", "copy-of:", "--", "*.py"], cwd=root,
                         capture_output=True, encoding="utf-8", errors="replace")
    if done.returncode not in (0, 1):
        raise Unread("git grep failed: %s" % (done.stderr.strip() or done.returncode))
    out = []
    for row in done.stdout.splitlines():
        path, _, rest = row.partition(":")
        number, _, text = rest.partition(":")
        marker = MARKER.match(text.strip())
        if marker and number.isdigit():
            out.append((path, int(number), marker.group(1)))
    return out


def marked_copies(markers, touched_paths):
    """[(path, line)] of each marker whose named home the range touches: a copy drifts when its home changes."""
    return [(path, line) for path, line, home in markers if home in touched_paths]


def opens_next(path, text, line):
    """True when a list display opens on the line after `line`, whatever its size, or a module constant stands there."""
    tree = parse_python(path, text)
    if any(isinstance(n, (ast.List, ast.Set, ast.Tuple, ast.Dict)) and n.lineno == line + 1 for n in ast.walk(tree)):
        return True
    return any(c.line == line + 1 for c in python_constants(path, text))


def detached_markers(root, markers):
    """(refusal lines, unknown lines) for each marker of `markers` ((path, line, home) rows) that is a real comment and has no list
    and no constant on the next line. `judge` and `judge_values` find a marker only on the line right above the thing it marks, so a
    comment or a blank line between them leaves the copy unchecked, in silence."""
    out, unknown, by_file = [], [], defaultdict(list)
    for path, line, _ in markers:
        by_file[path].append(line)
    for path, lines in sorted(by_file.items()):
        try:
            text = read_text(root, path)
            comments = python_comments(text)
            for line in sorted(lines):
                if MARKER.match(comments.get(line, "").strip()) and not opens_next(path, text, line):
                    out.append("%s:%d: copied-lists: this copy-of marker has no list and no constant on the next line. Fix: put the "
                               "marker on the line right above the list or the constant." % (path, line))
        except Unread as e:
            unknown.append("unknown: %s" % e)
    return out, unknown


def touched(lists, added):
    """The lists with a line in `added`: from the line above the opener (the marker) to the last line."""
    return [l for l in lists if any(n in added for n in range(l.line - 1, l.end + 1))]


def touched_constants(consts, added, comments_of):
    """The constants with a line in `added`: its own lines, and the line above only when that line is its `# copy-of:` marker. A
    line added above a constant that is no marker is no edit of it."""
    out = []
    for c in consts:
        marked = MARKER.match(comments_of(c.path).get(c.line - 1, "").strip())
        if any(n in added for n in range(c.line - 1 if marked else c.line, c.end + 1)):
            out.append(c)
    return out


HUNK_AT = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")


def freed_openers(root, fork):
    """{path: {line}} of the line that follows a `# copy-of:` marker the range deletes, in the file as the head holds it. A deleted
    marker is an edit of the list or constant it stood above, though no line is added there, so that one is judged as if its line
    were added. A marker counts when it is the last line a hunk deletes (the thing under it stayed), and the opener sits where the
    hunk's new side ends. One `git diff` limited to files with a changed `copy-of:` line."""
    diff = narration.git("diff", "-U0", "-M", "--no-color", "--no-ext-diff", "-G", "copy-of:", fork, "--", "*.py", cwd=root)
    out, path, header, last, at = {}, None, False, None, None

    def close():
        if path and at is not None and last is not None and MARKER.match(last.strip()):
            out.setdefault(path, set()).add(at)

    for row in diff.split("\n"):
        if row.startswith("diff --git "):
            close()
            path, header, last, at = None, True, None, None
        elif header and row.startswith("+++ "):
            path = None if row == "+++ /dev/null" else row[6:].split("\t")[0]
        elif (m := HUNK_AT.match(row)):
            close()
            header, last = False, None
            start, count = int(m.group(1)), 1 if m.group(2) is None else int(m.group(2))
            at = start + count if count else start + 1  # with no new line the hunk's number is the line before the gap
        elif not header and row.startswith("-"):
            last = row[1:]
    close()
    return out


def base_strings(root, fork, path):
    """The string sets of the lists the file held at `fork`; none when the file did not exist or is unreadable there."""
    try:
        return {l.strings for l in read_lists(path, narration.git("show", "%s:%s" % (fork, path), cwd=root))}
    except Unread:
        return set()


def run_range(root, base):
    try:
        narration.git("rev-parse", "--verify", "--quiet", base + "^{commit}", cwd=root)
    except Unread:
        print("unknown: base %s not in this clone; fetch it with: git fetch origin %s" % (base, re.sub(r"^origin/", "", base)))
        return 2
    try:
        changed = narration.added_lines(base, None, cwd=root, classify=kind_of)
        fork = narration.git("merge-base", base, "HEAD", cwd=root).strip()
        unseen = narration.unseen_files(base, kind_of, cwd=root)
        paths = tracked(root)
    except Unread as e:
        print("unknown: %s (base %s)" % (" ".join(str(e).split()), base))
        return 2
    unknown = ["unknown: %s: %s" % row for row in unseen]
    texts, mine, candidates, unchanged, fresh = {}, {}, [], set(), set()
    by_path, value_candidates = {}, []
    comments = {}

    def comments_of(path):
        if path not in comments:
            comments[path] = python_comments(texts[path]) if kind_of(path) == "python" and path in texts else {}
        return comments[path]

    try:
        freed = freed_openers(root, fork)
    except Unread as e:
        print("unknown: %s (base %s)" % (" ".join(str(e).split()), base))
        return 2
    for path, (lang, added) in sorted(changed.items()):
        added = added | freed.get(path, set())  # a deleted marker edits what stood under it
        if not added:
            continue
        try:
            texts[path] = read_text(root, path)
            mine[path] = read_lists(path, texts[path])
        except Unread as e:
            unknown.append("unknown: %s" % e)
            continue
        old = base_strings(root, fork, path)
        for lst in touched(mine[path], added):
            candidates.append(lst)
            if lst.strings in old and lst.line not in freed.get(path, ()):
                unchanged.add(id(lst))
            need = (SHARE * len(lst.strings) + 99) // 100
            if not any(len(lst.strings & held) >= need for held in old):
                fresh.add(id(lst))
        if kind_of(path) == "python" and not is_test(path):
            by_path[path] = python_constants(path, texts[path])
            value_candidates += touched_constants(by_path[path], added, comments_of)
    # A copy drifts when its home changes, so a marker whose home the range touches is judged although the range left the copy alone.
    try:
        moved = set(narration.git("diff", "--name-only", "--no-renames", fork, cwd=root).split("\n"))
        markers = all_markers(root)
        homed = marked_copies(markers, moved)
    except Unread as e:
        print("unknown: %s (base %s)" % (" ".join(str(e).split()), base))
        return 2
    for path, line in homed:
        if path not in texts:
            try:
                texts[path] = read_text(root, path)
                mine[path] = read_lists(path, texts[path])
            except Unread as e:
                unknown.append("unknown: %s" % e)
                continue
        candidates += [l for l in mine.get(path, []) if l.line - 1 == line and l not in candidates]
        if path in mine and kind_of(path) == "python" and not is_test(path):
            by_path.setdefault(path, python_constants(path, texts[path]))
            value_candidates += [c for c in by_path[path] if c.line - 1 == line and c not in value_candidates]

    named = {m.group(1) for l in candidates for m in [MARKER.match(comments_of(l.path).get(l.line - 1, "").strip())] if m}
    seen, maybe = may_hold(root, [p for p in paths if p not in texts], [l for l in candidates if id(l) not in unchanged], named)
    lists, bad = read_tree(root, maybe, seen)
    unknown += bad
    lists += [l for found in mine.values() for l in found]
    unknown += value_homes(root, by_path, seen, value_candidates, {m.group(1) for c in value_candidates
                                                                      for m in [MARKER.match(comments_of(c.path).get(c.line - 1, "").strip())] if m})

    failures = judge(root, lists, candidates, set(changed), comments_of, unchanged, fresh)
    values = judge_values(root, by_path, value_candidates, set(changed), comments_of)
    kept, bad_rows = kept_rows(root, moved)
    # A marker is read in a file the range touches and where it names a home the range touches: an added gap detaches it too.
    loose, bad_markers = detached_markers(root, [m for m in markers if m[0] in moved or m[2] in moved])
    failures = sorted(failures + kept + loose, key=by_place)
    values = sorted(values, key=lambda row: row[:2])
    unknown += bad_rows + bad_markers
    unknown = list(dict.fromkeys(unknown))  # the list reader and the value reader each name a file they cannot parse: once
    for row in sorted(failures + [r[2] for r in values], key=by_place) + unknown:
        print(row)
    if not failures and not values and not unknown:
        print("copied-lists: judged %d lists in %d changed files, none copied" % (len(candidates) - len(unchanged), len(texts)))
        print("copied-values: judged %d constants, none copied" % len(value_candidates))
    return 1 if failures or values else 2 if unknown else 0


def value_homes(root, by_path, texts, candidates, named):
    """Fill `by_path` with the constants of each non-test Python file that may hold a home of a candidate: a file whose text
    spells a candidate's name or a piece of its long string (`texts` holds the text of every file the list reader looked at), and
    each file a marker names. Returns the unknown lines for a file that cannot be read."""
    unknown = []
    if not candidates:
        return unknown
    wanted = wants_text(candidates)
    for path in sorted(set(texts) | named):
        if path in by_path or kind_of(path) != "python" or is_test(path) or not os.path.exists(os.path.join(root, path)):
            continue
        try:
            text = texts[path] if path in texts else read_text(root, path)
            if path in named or wanted(text):
                by_path[path] = python_constants(path, text)
        except Unread as e:
            unknown.append("unknown: %s" % e)
    return unknown


def scan_all(root, keep=None, calls=True):
    """(rows, unknown lines, number of copied values) on the whole tree of `root`, printing nothing. `keep(path)`, when
    given, limits the files that are judged and that may be a home. `calls` false leaves out each list that is the
    argument vector of a program (`Lst.call`)."""
    paths = [p for p in tracked(root) if keep is None or keep(p)]
    lists, unknown = read_tree(root, paths)
    lists = [lst for lst in lists if calls or not lst.call]
    comments = {}

    def comments_of(path):
        if path not in comments:
            comments[path] = python_comments(read_text(root, path)) if kind_of(path) == "python" else {}
        return comments[path]

    failures = judge(root, lists, lists, set(), comments_of)
    kept, bad_rows = kept_rows(root)
    try:
        loose, bad_markers = detached_markers(root, all_markers(root))
    except Unread as e:
        loose, bad_markers = [], ["unknown: %s" % e]
    failures = sorted(failures + kept + loose, key=by_place)
    unknown += bad_rows + bad_markers
    by_path = {}
    for path in paths:
        if kind_of(path) == "python" and not is_test(path) and os.path.exists(os.path.join(root, path)):
            try:
                by_path[path] = python_constants(path, read_text(root, path))
            except Unread:
                pass  # read_tree named it already
    values = judge_values(root, by_path, [c for consts in by_path.values() for c in consts], set(), comments_of)
    return sorted(failures + [r[2] for r in values], key=by_place), unknown, len(values)


def run_all(root):
    rows, unknown, values = scan_all(root)
    for row in rows + unknown:
        print(row)
    print("copied-values: total %d" % values)
    print("copied-lists: total %d" % (len(rows) - values))
    return 1 if rows else 2 if unknown else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--base", help="ref the range is measured against, such as origin/main")
    ap.add_argument("--all", action="store_true", help="list every copy on the tree, then the total")
    ap.add_argument("--root", default=".", help="the repo to read (default: the current folder)")
    args = ap.parse_args(argv)
    if args.all == bool(args.base):
        ap.error("give --base REF or --all, not both and not neither")
    root = os.path.abspath(args.root)
    return run_all(root) if args.all else run_range(root, args.base)


if __name__ == "__main__":
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main())
