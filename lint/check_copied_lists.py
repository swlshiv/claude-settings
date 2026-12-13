#!/usr/bin/env python3
"""Fails when a change adds or edits a list whose strings are mostly held by a list in another file.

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
file did not already hold as a list, so a reflow or a move is no new copy. With --all, every list.

Pointing at the home passes: an import, or a read of the home at run time, has no list in it. A copy that must stay says so
on the line above the list's opener, in a Python comment:

    # copy-of: <home-path>: <reason>

It is refused when the reason is empty, and when no list of the named file holds every string of the copy: a marked copy is
equal to its home or a subset of it, so a string it has that the home lacks is drift.
With --base, a marker is judged when the range touches the marked list and also when it touches the named home, though the range
leaves the copy alone (marked_copies: one `git grep` for `copy-of:`, no parse), since a copy drifts when its home changes. A stated
copy is never the home of the file it names.
A workflow has no marker: fix a copy there by reading the home. A JSON list that must stay has a row in JSON_KEPT, keyed
`<file>#<json path>`, naming the test (`<file>::<case>`) that keeps it equal to its home. A row whose JSON file or case is gone
is refused, with --base when the range touches the JSON file or the test file, and always with --all.

Readers: Python by `ast` (comments by `tokenize`); JSON by `json` (the decoder's array hook gives each array's place); a
workflow by lint/workflow_steps.py, the one home of the step reader; the changed lines by lint/check_comment_narration.py
`added_lines`. A string in a comment or a docstring is no list. Not read: JavaScript, shell, Swift and YAML outside
.github/workflows/; two lists in one file (a list pairs only with a list of another file); a string joined by `+` or split in
two literals, and a list built by `+`, `*` or a spread (only the literal strings in it count); a dict's values (its keys
count); two files whose markers name each other (each is a stated copy of the other, so no list is the home).

Exit 0 clean. Exit 1 on a copy or a bad marker, one line each:
    <path>:<line>: copied-lists: <k> of <n> strings are held by <home-path>:<home-line>. Fix: import or read the home.<second way>
The second way (second_way): a Python copy is told to put `# copy-of: <home-path>: <reason>` on the line above the list, a JSON copy to
add a JSON_KEPT row, a workflow copy nothing, each only where a pointer cannot work and a check or test keeps the two equal.
Exit 2 is unknown, never a pass: `unknown: base <REF> not in this clone`, and `unknown: <path>: ...` for a changed file that is
not UTF-8 text, does not parse, or that git shows only as binary or untracked. A refusal beside an unknown exits 1.

SHARE and FLOOR are the two fixed numbers. The comment on each says what the next value up and down does on this tree. No path is
skipped: docs, mods, fixtures and lock files change no copy found in the sweep of Dec 12, 2026.

Cost: no hook, no log, no timer, no process left running. With --base: one `git diff`, one `git merge-base`, one `git ls-files`, one `git grep` for the markers, a
read of the text of each tracked .py, .json and workflow file, a parse of the files that spell enough of the judged strings to hold
a home (may_hold; a file that spells a string another way, such as an escape, counts as spelling it), and one `git log` over the
files of the lists that hold each other. With --all: a parse of every tracked file, and the same `git log`.
Measured on this tree, Dec 12, 2026, on a busy machine, one run for each of the last 100 first-parent merges of main (89 pass, 11
refuse): median 1.2 s, mean 1.9 s, 90th percentile 3.5 s, longest 15.7 s (a range that adds a 500-line module). `--all`: 12 s to 21 s.
On 43 of the 100 merges of an earlier run, a run that parses every tracked file read the same as the run that skips files by their
text, in 336 s against 42 s.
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
# a copy that drifted by one string, such as a 5 of 6 list of merge options (the `argv` of a review-record case in merge/test_merge.py against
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
MARKER = re.compile(r"#\s*copy-of:\s*([^\s:]*)[ \t]*(?::[ \t]*(.*))?$")
WORKFLOWS = ".github/workflows/"
TEST_HOME_FIX = "move the list to one non-test file, and import it in both."  # the only home is a test: the fix never says to import from one

# The second way out is right only where a pointer cannot work and a check or test keeps the two equal; an exception with no such check is refused.
SECOND_WAY = " Or, only where a pointer cannot work and a check or test keeps the two equal, "


def second_way(lst, home):
    """The second way out, named in the refusal line: the marker line for a Python copy, the JSON_KEPT row for a JSON one, none for a
    workflow (it takes no comment and no row, so its fix is to read the home)."""
    kind = kind_of(lst.path)
    if kind == "python":
        return SECOND_WAY + "put `# copy-of: %s: <reason>` on the line above the list." % home.path
    if kind == "json":
        return SECOND_WAY + "add a JSON_KEPT row that names the test."
    return ""


class Lst:
    """One list: where its opener is, the last line it spans, and its distinct strings."""

    def __init__(self, path, line, end, strings, key=None):
        self.path, self.line, self.end, self.strings = path, line, end, frozenset(strings)
        self.key = key  # a JSON array's `<file>#<json path>`, the key of its JSON_KEPT row


@functools.lru_cache(maxsize=None)
def is_test(path):
    return guard_paths.is_test_rel(path)


def kind_of(path):
    """The reader of a path: 'python', 'json', 'workflow', or None for a file this check does not read."""
    if path.endswith(".py"):
        return "python"
    if path.endswith(".json"):
        return "json"
    if path.startswith(WORKFLOWS) and path.endswith((".yml", ".yaml")):
        return "workflow"
    return None


def python_lists(path, text):
    """Every list, set, tuple and dict display of a Python file, with the str constants it holds directly."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # a file's own SyntaxWarning (an invalid escape) is not this check's output
            tree = ast.parse(text)
    except (SyntaxError, ValueError, RecursionError) as e:
        raise Unread("%s: does not parse: %s" % (path, e))
    out = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.List, ast.Set, ast.Tuple)):
            items = node.elts
        elif isinstance(node, ast.Dict):
            items = node.keys  # a ** spread has a None key
        else:
            continue
        strings = {i.value for i in items if isinstance(i, ast.Constant) and isinstance(i.value, str) and i.value}
        if len(strings) >= FLOOR:
            out.append(Lst(path, node.lineno, node.end_lineno, strings))
    return out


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
                           "%s#%s" % (path, where.get(id(values), ""))))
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


def raw_key(string):
    """The first 24 characters of a string as a file spells them, or None when a quote, a backslash, a control or a non-ASCII
    character in them can be spelled another way (an escape, a JSON \\u). A string cut at 24 reads the same when a file wraps it; a string that a file spells as two literals inside
    those 24 characters is missed."""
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
        memo = {}

        def spelled(key):
            if key is None:
                return True
            if key not in memo:
                memo[key] = key in text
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
        return (is_test(path), -order.get(path, -1), path in in_range, path)

    def is_home(lst, other, mutual):
        if is_test(other.path) and not is_test(lst.path):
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
            out.append((lst.path, lst.line, "%s:%d: copied-lists: %d of %d strings are held by %s:%d. Fix: %s"
                        % (lst.path, lst.line, k, len(lst.strings), home.path, home.line, fix)))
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
    best = max((len(lst.strings & other.strings) for other in usable if other.path == home_path), default=0)
    if best < len(lst.strings):
        return [(lst.path, lst.line, "%s:%d: copied-lists: copy-of names %s, which no longer holds all of this list (%d of %d strings). "
                 "Fix: name the file that holds it, or import the home." % (lst.path, lst.line, home_path, best, len(lst.strings)))]
    return []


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
    for key, value in sorted(JSON_KEPT.items()):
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


def marked_copies(root, touched_paths):
    """[(path, line)] of each `# copy-of:` marker in a tracked .py file whose named home the range touches. One `git grep` over
    the tree finds the markers; no file is parsed here. A line that only looks like a marker (a docstring that shows the form) is
    read again by `judge` with the file's comments, and ignored there."""
    done = _nowindow.run(["git", "-c", "core.quotepath=off", "grep", "-n", "-F", "-e", "copy-of:", "--", "*.py"], cwd=root,
                         capture_output=True, encoding="utf-8", errors="replace")
    if done.returncode not in (0, 1):
        raise Unread("git grep failed: %s" % (done.stderr.strip() or done.returncode))
    out = []
    for row in done.stdout.splitlines():
        path, _, rest = row.partition(":")
        number, _, text = rest.partition(":")
        marker = MARKER.match(text.strip())
        if marker and marker.group(1) in touched_paths and number.isdigit():
            out.append((path, int(number)))
    return out


def touched(lists, added):
    """The lists with a line in `added`: from the line above the opener (the marker) to the last line."""
    return [l for l in lists if any(n in added for n in range(l.line - 1, l.end + 1))]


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
    for path, (lang, added) in sorted(changed.items()):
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
            if lst.strings in old:
                unchanged.add(id(lst))
            need = (SHARE * len(lst.strings) + 99) // 100
            if not any(len(lst.strings & held) >= need for held in old):
                fresh.add(id(lst))
    comments = {}

    def comments_of(path):
        if path not in comments:
            comments[path] = python_comments(texts[path]) if kind_of(path) == "python" and path in texts else {}
        return comments[path]

    # A copy drifts when its home changes, so a marker whose home the range touches is judged although the range left the copy alone.
    try:
        moved = set(narration.git("diff", "--name-only", "--no-renames", fork, cwd=root).split("\n"))
        homed = marked_copies(root, moved)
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

    named = {m.group(1) for l in candidates for m in [MARKER.match(comments_of(l.path).get(l.line - 1, "").strip())] if m}
    seen, maybe = may_hold(root, [p for p in paths if p not in texts], [l for l in candidates if id(l) not in unchanged], named)
    lists, bad = read_tree(root, maybe, seen)
    unknown += bad
    lists += [l for found in mine.values() for l in found]

    failures = judge(root, lists, candidates, set(changed), comments_of, unchanged, fresh)
    kept, bad_rows = kept_rows(root, moved)
    failures = sorted(failures + kept, key=by_place)
    unknown += bad_rows
    for row in failures + unknown:
        print(row)
    if not failures and not unknown:
        print("copied-lists: judged %d lists in %d changed files, none copied" % (len(candidates) - len(unchanged), len(texts)))
    return 1 if failures else 2 if unknown else 0


def run_all(root):
    paths = tracked(root)
    lists, unknown = read_tree(root, paths)
    comments = {}

    def comments_of(path):
        if path not in comments:
            comments[path] = python_comments(read_text(root, path)) if kind_of(path) == "python" else {}
        return comments[path]

    failures = judge(root, lists, lists, set(), comments_of)
    kept, bad_rows = kept_rows(root)
    failures = sorted(failures + kept, key=by_place)
    unknown += bad_rows
    for row in failures + unknown:
        print(row)
    print("copied-lists: total %d" % len(failures))
    return 1 if failures else 2 if unknown else 0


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
    sys.exit(main())
