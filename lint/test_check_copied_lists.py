#!/usr/bin/env python3
"""Cases for the copied-list check, lint/check_copied_lists.py (rule building-one-home-per-capability: each thing has one
home, and every other copy points at it). Run: `python3 lint/test_check_copied_lists.py`.

Each case drives the check's CLI as a child process. A case that needs another JSON_KEPT table runs the same file in a child
that loads it and sets the table first (PATCHED_CHECK), so no case reads the real row. Fixtures are git repos in this run's folder: a base
commit, then a head commit that adds or changes files. Fixture lists are built from the stems `cpl-flag-`, `own-flag-` and
`cpl-own-`, so no real repo list can match one.

Pinned for the builder (the cases build to these):
- Range: `python3 lint/check_copied_lists.py --root DIR --base REF` judges the lists the head of DIR adds or changes against
  REF. Exit 0 passes. Exit 1 refuses, one line per copy. Exit 2 is unknown.
- Tree: `python3 lint/check_copied_lists.py --root DIR --all` lists every copy on the tree, not only the range's. Exit 1 when
  it lists one or more, else 0. Its last line is `copied-lists: total <n>`.
- A copy is a list, a set, a tuple, a dict with string keys, or a JSON array whose strings are mostly held by a list in
  another file. Refusal line, one per copy:
  `<path>:<line>: copied-lists: <k> of <n> strings are held by <home>. Fix: import or read the home.`
  `<line>` is the line of the list's opener in the head. `<home>` is `<home-path>:<home-line>`.
- Stated copy: `# copy-of: <home-path>: <reason>` on the line above the list's opener. Refused, as `<path>:<line>:
  copied-lists:` with `copy-of` and `reason` in the line, when the reason is empty. Refused with `copy-of`, the home path and
  `no longer holds` in the line, when the named home no longer holds the list.
- Unknown, exit 2, never a pass: `unknown: base <REF> not in this clone` for a ref the clone does not hold, and
  `unknown: <path>` for an added file that is not UTF-8 text.
- A string in a comment or a docstring is not a list. `#`, `//`, `/*` and a lone apostrophe inside a string, and a list that
  spans lines, do not change the reading.
- Test files: a test path obeys the same rule. A test that imports its home, or carries a stated copy, passes.

Fixed numbers, and why none is pinned here:
- A copy holds 12 of 12 of its home's strings; a pass holds 2 of 12 shared words; the home of the tree case holds 20. Those
  sit far from any floor on the list size or any share, so no case pins a floor or the 80% share. The builder picks both and
  says why in the check.
- TIMEOUT is a hang guard. Each case runs in well under a second.
"""
import contextlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.realpath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import _test_git  # noqa: E402,F401  test-run signing opt-out (lint/_test_git.py)
import _test_temp  # noqa: E402  the one home of the run folder and its sweep (lint/_test_temp.py)

CHECK = os.path.join(REPO, "lint", "check_copied_lists.py")
TIMEOUT = 120  # hang guard: each case runs in well under a second
RUN = ""  # this run's folder: made in setUpModule, removed in tearDownModule
ISOLATED = None  # CLAUDE_CONFIG_DIR points under RUN for the whole run, so no case reads the real ~/.claude

HOME = "hooks/home_flags.py"
TWELVE = ["cpl-flag-%02d" % n for n in range(1, 13)]  # the home's strings; a copy of them holds 12 of 12
TWENTY = TWELVE + ["cpl-own-%02d" % n for n in range(1, 9)]  # a home with 8 strings of its own: TWELVE is 12 of its 20
SHARED_HOME = ["--json", "--quiet"] + ["cpl-flag-%02d" % n for n in range(1, 11)]
SHARED_OWN = ["--json", "--quiet"] + ["own-flag-%02d" % n for n in range(1, 11)]  # 2 of 12 shared with SHARED_HOME
SPECIAL = ["cpl#01", "cpl//02", "cpl/*03", "cpl'04"]  # comment openers and a lone apostrophe, all inside strings
SCAN = SPECIAL + ["cpl-flag-%02d" % n for n in range(5, 13)]  # 12 strings, the SPECIAL ones included
# A home of 12 strings whose three longest are each split over two adjacent literals, inside their first 24 characters. Raw text
# spells 9 of the 12 (a home needs 10), and the three longest keys, which may_hold asks for first, are all split.
SPLIT_TWELVE = ["cpl-flag-%02d" % n for n in range(1, 10)] + ["cpl-split-value-one-%02d-tail" % n for n in range(10, 13)]
assert all(len(s) > 24 for s in SPLIT_TWELVE[9:]), "the split strings are longer than their 24-character keys"
SPLIT_HOME = "UV_FLAGS = [%s]\n" % ", ".join(
    '"%s" "%s"' % (s[:10], s[10:]) if len(s) > 24 else '"%s"' % s for s in SPLIT_TWELVE)
MARK = "# copy-of: hooks/home_flags.py: the merge guard keeps this copy until the import lands\n"
WORKFLOW_PATH = ".github/workflows/checks.yml"
WORKFLOW = "name: checks\non: push\njobs:\n  checks:\n    runs-on: ubuntu-latest\n    steps:\n" + "".join(
    "      - name: Suite %02d\n        run: python3 lint/test_suite_%02d.py\n" % (n, n) for n in range(1, 13))
SUITE_NAMES = ["Suite %02d" % n for n in range(1, 13)]
SUITE_RUNS = ["python3 lint/test_suite_%02d.py" % n for n in range(1, 13)]
# Twelve unnamed steps: each is its `uses: <ref>` line, the step name MAIN_STEPS spells for a step with no name.
WORKFLOW_UNNAMED = "name: checks\non: push\njobs:\n  checks:\n    runs-on: ubuntu-latest\n    steps:\n" + "".join(
    "      - uses: example/action-%02d@v1\n" % n for n in range(1, 13))
USES_REFS = ["uses: example/action-%02d@v1" % n for n in range(1, 13)]


def body_workflow(runs):
    """A workflow with one step whose `run: |` body holds each of `runs` on a line of its own."""
    return ("name: checks\non: push\njobs:\n  checks:\n    runs-on: ubuntu-latest\n    steps:\n"
            "      - name: Suites\n        run: |\n" + "".join("          %s\n" % run for run in runs))


# One step whose run body spans twelve lines: each line is one run command, as LINUX_SUITES spells them.
WORKFLOW_BODY = body_workflow(SUITE_RUNS)
# A block scalar is literal, so a `#` inside double quotes is no comment and each line is read whole.
HASH_RUNS = ['python3 lint/test_suite_%02d.py --label "step # %02d"' % (n, n) for n in range(1, 13)]
# A lone apostrophe inside double quotes is text, and the `#` after it is still inside the quotes.
LONE_RUNS = ["python3 lint/test_suite_%02d.py --label \"don't # %02d\"" % (n, n) for n in range(1, 13)]
# An escaped apostrophe is text, and the `#` after it starts a comment: the command ends before the `#`. A bare apostrophe is
# no control here: on two run body lines it pairs with the next line's, so the shell reads the comment as quoted.
COMMENT_RUNS = ["python3 lint/test_suite_%02d.py don\\'t # %02d" % (n, n) for n in range(1, 13)]
CUT_RUNS = ["python3 lint/test_suite_%02d.py don\\'t" % n for n in range(1, 13)]
# A comment-only line is no command: the copy holds the twelve commands and this line, so the reader holds 12 of 13.
NOTE_LINE = "# a note for the reader"
NOTE_RUNS = SUITE_RUNS + [NOTE_LINE]
# A `#` inside single quotes stays; the `#` after the quote starts a comment, so the command is the quoted part only.
QUOTED_RUNS = ["echo 'step %02d # y' # z" % n for n in range(1, 13)]
QUOTED_KEPT = ["echo 'step %02d # y'" % n for n in range(1, 13)]
# A lone apostrophe with no pair leaves the shell scan unread, so each line is read by the YAML rule and the `#` cuts its line.
LONE_QUOTE_RUNS = SUITE_RUNS[:11] + ["echo don't # x"]
LONE_QUOTE_KEPT = SUITE_RUNS[:11] + ["echo don't"]
# A heredoc body is text, so its `#` line is a command line, not a comment.
HEREDOC_RUNS = ["cat <<EOF > notes.txt", "# heading kept by the heredoc", "EOF"] + SUITE_RUNS[:9]
# A quoted string that spans two lines is one body: the `#` on its second line is inside the quote, so the line stays whole.
MULTILINE_RUNS = ['echo "first line', 'second # not a comment"'] + SUITE_RUNS[:10]
READ_AT_RUN = (
    "import ast\n"
    "\n"
    "def read_home(path):\n"
    "    tree = ast.parse(open(path, encoding='utf-8').read())\n"
    "    return ast.literal_eval(tree.body[0].value)\n"
    "\n"
    "UV_FLAGS = read_home('hooks/home_flags.py')\n"
)


def setUpModule():
    global RUN, ISOLATED
    RUN = _test_temp.run_folder()
    ISOLATED = contextlib.ExitStack()
    ISOLATED.enter_context(_test_temp.isolated_config(RUN))


def tearDownModule():
    ISOLATED.close()
    shutil.rmtree(RUN, ignore_errors=True)


def git(cwd, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=cwd, check=True,
                   capture_output=True, text=True, timeout=TIMEOUT)


def head_sha(cwd):
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=cwd, capture_output=True, text=True, check=True,
                          timeout=TIMEOUT).stdout.strip()


def put(root, files):
    for name, body in files.items():
        path = os.path.join(root, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if isinstance(body, bytes):
            with open(path, "wb") as fh:
                fh.write(body)
        else:
            with open(path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(body)


def make_repo(name, base, head=None, gone=()):
    """A git repo in this run's folder. `base` is committed first. `head`, the files written or changed on top, and `gone`, the
    paths removed, are committed second when either is given. Returns (root, base sha)."""
    root = os.path.join(RUN, name)
    os.makedirs(root)
    git(root, "init", "-q", "-b", "main")
    put(root, base)
    git(root, "add", "-A")
    git(root, "commit", "-q", "--allow-empty", "-m", "base")
    base_sha = head_sha(root)
    if head or gone:
        put(root, head or {})
        for path in gone:
            git(root, "rm", "-q", path)
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "head")
    return root, base_sha


def run_check(root, *args, kept=None):
    """(exit code, output) of one run of the check in `root`. `kept` replaces JSON_KEPT with that table for this run only."""
    if kept is None:
        cmd = [sys.executable, CHECK, "--root", root, *args]
    else:
        cmd = [sys.executable, "-c", PATCHED_CHECK, CHECK, json.dumps(kept), "--root", root, *args]
    done = subprocess.run(cmd, cwd=root, capture_output=True, text=True, timeout=TIMEOUT)
    return done.returncode, done.stdout + done.stderr


def check_range(root, base, kept=None):
    return run_check(root, "--base", base, kept=kept)


def last_line(out):
    return out.strip().splitlines()[-1]


def line_of(text, needle):
    """1-based number of the first line of `text` that holds `needle`. A fixture that lacks it is a bug in this file."""
    for number, line in enumerate(text.splitlines(), 1):
        if needle in line:
            return number
    raise AssertionError("fixture has no line holding %r" % needle)


def py_list(name, items, opener="[", closer="]"):
    return "%s = %s%s%s\n" % (name, opener, ", ".join('"%s"' % item for item in items), closer)


def py_list_of(name, items):
    """A list whose items are repr'd, so a `"` or an apostrophe inside an item keeps the file valid Python."""
    return "%s = [%s]\n" % (name, ", ".join(repr(item) for item in items))


def py_dict(name, items):
    return "%s = {%s}\n" % (name, ", ".join('"%s": 1' % item for item in items))


def dict_block(name, items):
    """A dict display over lines: its opener is line 1 and each key sits on a line of its own."""
    return "%s = {\n%s\n}\n" % (name, ",\n".join('    "%s": 1' % item for item in items))


def call_block(items):
    """A list passed to subprocess.run over lines: the opener is the call's line, and each item sits on a line of its own."""
    return "x = subprocess.run([\n%s\n])\n" % ",\n".join('    "%s"' % item for item in items)


def json_array(items):
    return '{"uv_flags": [%s]}\n' % ", ".join('"%s"' % item for item in items)


def expect_file(expected, lead=""):
    return ("import unittest\n\n\nclass Expect(unittest.TestCase):\n    def test_flags(self):\n%s"
            "        self.assertEqual(flags(), %s)\n" % (lead, expected))


def expected_literal():
    return "[%s]" % ", ".join('"%s"' % item for item in TWELVE)


# Runs the check in a child whose JSON_KEPT is argv[2], so a case sets its own row and the real one is never read.
PATCHED_CHECK = (
    "import importlib.util, json, sys\n"
    "spec = importlib.util.spec_from_file_location('check_copied_lists_patched', sys.argv[1])\n"
    "mod = importlib.util.module_from_spec(spec)\n"
    "spec.loader.exec_module(mod)\n"
    "mod.JSON_KEPT.clear()\n"
    "mod.JSON_KEPT.update(json.loads(sys.argv[2]))\n"
    "sys.exit(mod.main(sys.argv[3:]))\n"
)
KEPT_FILE = "config/kept.json"  # a JSON file that holds one array under `uv_flags`, the copy a JSON_KEPT row excuses
KEPT_TEST = "lint/test_kept.py"  # the row's test file: class Keep, with test_other and (when present) test_equal
KEPT_TABLE = {KEPT_FILE + "#uv_flags": KEPT_TEST + "::Keep.test_equal"}


def kept_test(with_equal=True):
    lines = ["import unittest", "", "", "class Keep(unittest.TestCase):", "    def test_other(self):", "        self.assertTrue(True)"]
    if with_equal:
        lines += ["", "    def test_equal(self):", "        self.assertTrue(True)"]
    return "\n".join(lines) + "\n"


def json_block(key, items):
    """A JSON object holding one array under `key`: the array opens on line 2, and each item sits on its own line."""
    return '{\n  "%s": [\n%s\n  ]\n}\n' % (key, ",\n".join('    "%s"' % item for item in items))


def python_second_way(home):
    """The end of a refusal for a Python copy: the second way out, with the marker line that names `home`."""
    return (" Or, only where a pointer cannot work and a check or test keeps the two equal, "
            "put `# copy-of: %s: <reason>` on the line above the list." % home)


# The end of a refusal for a JSON copy. A workflow copy takes no second way: its refusal ends at the fix alone.
JSON_SECOND_WAY = (" Or, only where a pointer cannot work and a check or test keeps the two equal, "
                   "add a JSON_KEPT row that names the test.")


def refusals_of(out, prefix):
    """Every line of `out` that starts with `prefix`: the refusals of one copy. Each must end the same way; the caller asserts
    that at least one exists."""
    return [line for line in out.splitlines() if line.startswith(prefix)]


class RetypedCopies(unittest.TestCase):
    """Behaviour 1 and 2: a range that adds a copy of a home's strings is refused, for each kind of list, and when the home is
    a workflow's step names or run commands."""

    def test_retyped_copy_is_refused_for_each_kind(self):
        # Each kind is a copy of a plain home, and of a home whose three longest strings are each split over two literals:
        # a home found only through its joined text is still a home.
        homes = [("plain", py_list("UV_FLAGS", TWELVE), TWELVE), ("split", SPLIT_HOME, SPLIT_TWELVE)]
        for home_kind, home_text, items in homes:
            kinds = [
                ("list", "hooks/copy_flags.py", py_list("UV_FLAGS", items)),
                ("set", "hooks/copy_flags.py", py_list("UV_FLAGS", items, "{", "}")),
                ("tuple", "hooks/copy_flags.py", py_list("UV_FLAGS", items, "(", ")")),
                ("dict keys", "hooks/copy_flags.py", py_dict("UV_FLAGS", items)),
                ("JSON array", "config/copy_flags.json", json_array(items)),
            ]
            for index, (kind, path, text) in enumerate(kinds):
                with self.subTest(home=home_kind, kind=kind):
                    root, base = make_repo("kind-%s-%d" % (home_kind, index), base={HOME: home_text}, head={path: text})
                    rc, out = check_range(root, base)
                    self.assertEqual(rc, 1, out)
                    self.assertIn("%s:1: copied-lists:" % path, out)
                    self.assertIn("held by %s:1" % HOME, out)
                    self.assertIn("import or read the home", out)
                    # A Python copy ends with the marker sentence that names its home; a JSON copy with the JSON_KEPT sentence.
                    ending = "Fix: import or read the home." + (
                        JSON_SECOND_WAY if path.endswith(".json") else python_second_way(HOME))
                    lines = refusals_of(out, "%s:1: copied-lists:" % path)
                    self.assertTrue(lines, out)
                    for line in lines:
                        self.assertTrue(line.endswith(ending), "the refusal does not end with its second way: %r" % line)

    def test_copy_of_workflow_step_names_is_refused(self):
        # A CRLF workflow reads as its LF text, so a CRLF home and a CRLF copy are refused as the LF ones are.
        crlf = WORKFLOW.replace("\n", "\r\n").encode("utf-8")
        copy = py_list("STEP_NAMES", SUITE_NAMES)
        # A Python copy of a workflow ends with the marker sentence naming the workflow; a workflow copy ends at its fix.
        py_end = "Fix: import or read the home." + python_second_way(WORKFLOW_PATH)
        shapes = [
            ("LF home", {WORKFLOW_PATH: WORKFLOW}, {"lint/test_windows_split.py": copy}, "lint/test_windows_split.py:1: copied-lists:",
             py_end),
            ("CRLF home", {WORKFLOW_PATH: crlf}, {"lint/test_windows_split.py": copy}, "lint/test_windows_split.py:1: copied-lists:",
             py_end),
            ("CRLF copy", {WORKFLOW_PATH: WORKFLOW}, {".github/workflows/checks_copy.yml": crlf},
             ".github/workflows/checks_copy.yml:%d: copied-lists:" % line_of(WORKFLOW, "Suite 01"),
             "Fix: import or read the home."),
            ("unnamed uses steps", {WORKFLOW_PATH: WORKFLOW_UNNAMED},
             {"lint/test_windows_split.py": py_list("MAIN_STEPS", USES_REFS)}, "lint/test_windows_split.py:1: copied-lists:", py_end),
        ]
        for kind, base_files, head, expect, ending in shapes:
            with self.subTest(kind=kind):
                root, base = make_repo("names-" + kind.replace(" ", "-"), base=base_files, head=head)
                rc, out = check_range(root, base)
                self.assertEqual(rc, 1, out)
                self.assertIn(expect, out)
                self.assertIn("held by %s" % WORKFLOW_PATH, out)
                self.assertIn("import or read the home", out)
                lines = refusals_of(out, expect)
                self.assertTrue(lines, out)
                for line in lines:
                    self.assertTrue(line.endswith(ending), "the refusal does not end with its second way: %r" % line)

    def test_copy_of_workflow_run_commands_is_refused(self):
        # A one-line run and each line of a multi-line run body are run commands, so a copy of either is refused. Each row is one
        # shape of run body, its copy's strings, and the count the refusal prints: a comment-only line is no command; a `#` inside
        # double quotes stays and a comment after an escaped apostrophe goes; a `#` inside single quotes stays and the comment
        # after the quote goes; a lone apostrophe with no pair falls back and the `#` cuts the line; a heredoc's `#` line and a
        # quoted string's `#` on its second line stay whole.
        shapes = [("one-line run steps", WORKFLOW, SUITE_RUNS, "12 of 12"),
                  ("multi-line run body", WORKFLOW_BODY, SUITE_RUNS, "12 of 12"),
                  ("run body with a # inside double quotes", body_workflow(HASH_RUNS), HASH_RUNS, "12 of 12"),
                  ("run body with a lone apostrophe inside double quotes beside a #", body_workflow(LONE_RUNS), LONE_RUNS, "12 of 12"),
                  ("run body with an escaped apostrophe before a comment", body_workflow(COMMENT_RUNS), CUT_RUNS, "12 of 12"),
                  ("run body with a comment-only line", body_workflow(NOTE_RUNS), NOTE_RUNS, "12 of 13"),
                  ("run body with a # inside single quotes", body_workflow(QUOTED_RUNS), QUOTED_KEPT, "12 of 12"),
                  ("run body with a lone apostrophe and no pair", body_workflow(LONE_QUOTE_RUNS), LONE_QUOTE_KEPT, "12 of 12"),
                  ("run body that is a heredoc", body_workflow(HEREDOC_RUNS), HEREDOC_RUNS, "12 of 12"),
                  ("run body with a quoted string over two lines", body_workflow(MULTILINE_RUNS), MULTILINE_RUNS, "12 of 12")]
        for index, (kind, workflow, runs, held) in enumerate(shapes):
            with self.subTest(kind=kind):
                root, base = make_repo("runs-%d" % index, base={WORKFLOW_PATH: workflow},
                                       head={"lint/test_windows_split.py": py_list_of("LINUX_SUITES", runs)})
                rc, out = check_range(root, base)
                self.assertEqual(rc, 1, out)
                lines = refusals_of(out, "lint/test_windows_split.py:1: copied-lists:")
                self.assertEqual(len(lines), 1, out)  # one copy, one refusal line
                self.assertTrue(lines[0].startswith("lint/test_windows_split.py:1: copied-lists: %s strings are held by %s:"
                                                    % (held, WORKFLOW_PATH)), out)
                self.assertTrue(lines[0].endswith("Fix: import or read the home." + python_second_way(WORKFLOW_PATH)), out)


class PointingLists(unittest.TestCase):
    """Behaviour 3: a list that points at its home passes. Each pass sits beside a retyped copy that is refused, so a checker
    that reads nothing cannot pass the case."""

    def test_import_passes_and_the_retyped_copy_beside_it_is_refused(self):
        head = {
            "hooks/copy_pointing.py": "from home_flags import UV_FLAGS\n",
            "hooks/copy_flags.py": py_list("UV_FLAGS", TWELVE),
        }
        root, base = make_repo("import", base={HOME: py_list("UV_FLAGS", TWELVE)}, head=head)
        rc, out = check_range(root, base)
        self.assertEqual(rc, 1, out)
        self.assertIn("hooks/copy_flags.py:1: copied-lists:", out)
        self.assertNotIn("hooks/copy_pointing.py", out)

    def test_run_time_read_passes_and_the_retyped_copy_beside_it_is_refused(self):
        head = {"hooks/copy_read.py": READ_AT_RUN, "hooks/copy_flags.py": py_list("UV_FLAGS", TWELVE)}
        root, base = make_repo("read", base={HOME: py_list("UV_FLAGS", TWELVE)}, head=head)
        rc, out = check_range(root, base)
        self.assertEqual(rc, 1, out)
        self.assertIn("hooks/copy_flags.py:1: copied-lists:", out)
        self.assertNotIn("hooks/copy_read.py", out)

    def test_two_lists_sharing_a_few_words_pass_and_a_retyped_copy_is_refused(self):
        head = {
            "hooks/copy_own.py": py_list("OWN_FLAGS", SHARED_OWN),
            "hooks/copy_retyped.py": py_list("UV_FLAGS", SHARED_HOME),
        }
        root, base = make_repo("shared", base={HOME: py_list("UV_FLAGS", SHARED_HOME)}, head=head)
        rc, out = check_range(root, base)
        self.assertEqual(rc, 1, out)
        self.assertIn("hooks/copy_retyped.py:1: copied-lists:", out)
        self.assertNotIn("hooks/copy_own.py", out)


class StatedCopies(unittest.TestCase):
    """Behaviour 4: a copy marked `# copy-of: <home>: <reason>` passes when one list of its home holds every string of it: an
    equal copy or a subset. The marker is the only difference from a refused copy."""

    def test_stated_copy_with_a_reason_passes_and_the_bare_copy_beside_it_is_refused(self):
        # The dict and call shapes span lines, so their opener is not their first item: the marker sits above the opener.
        shapes = [
            ("list", py_list("UV_FLAGS", TWELVE)),
            ("dict display", dict_block("UV_FLAGS", TWELVE)),
            ("subprocess call", call_block(TWELVE)),
            ("subset of its home", py_list("UV_FLAGS", TWELVE[:10])),
        ]
        for kind, body in shapes:
            with self.subTest(kind=kind):
                head = {"hooks/copy_marked.py": MARK + body, "hooks/copy_bare.py": body}
                root, base = make_repo("marked-" + kind.replace(" ", "-"), base={HOME: py_list("UV_FLAGS", TWELVE)}, head=head)
                rc, out = check_range(root, base)
                self.assertEqual(rc, 1, out)
                self.assertIn("hooks/copy_bare.py:1: copied-lists:", out)
                self.assertEqual([line for line in out.splitlines() if line.startswith("hooks/copy_marked.py:")], [], out)

    def test_marker_without_a_reason_is_refused(self):
        head = {"hooks/copy_flags.py": "# copy-of: hooks/home_flags.py\n" + py_list("UV_FLAGS", TWELVE)}
        root, base = make_repo("noreason", base={HOME: py_list("UV_FLAGS", TWELVE)}, head=head)
        rc, out = check_range(root, base)
        self.assertEqual(rc, 1, out)
        self.assertIn("hooks/copy_flags.py:2: copied-lists:", out)
        self.assertIn("copy-of", out)
        self.assertIn("reason", out)

    def test_marker_whose_home_no_longer_holds_the_list_is_refused(self):
        # The home holds none of the copy's strings, or all but one: the marker is refused in both, and the line counts the strings held.
        shapes = [
            ("home renamed", ["renamed-%02d" % n for n in range(1, 13)], "0 of 12"),
            ("home lacks one string", TWELVE[:11] + ["renamed-12"], "11 of 12"),
        ]
        for kind, home_strings, held in shapes:
            with self.subTest(kind=kind):
                base = {HOME: py_list("UV_FLAGS", TWELVE)}
                head = {
                    HOME: py_list("UV_FLAGS", home_strings),
                    "hooks/copy_flags.py": MARK + py_list("UV_FLAGS", TWELVE),
                }
                root, base_sha = make_repo("gone-" + kind.replace(" ", "-"), base=base, head=head)
                rc, out = check_range(root, base_sha)
                self.assertEqual(rc, 1, out)
                self.assertIn("hooks/copy_flags.py:2: copied-lists:", out)
                self.assertIn("copy-of", out)
                self.assertIn("no longer holds", out)
                self.assertIn(held, out)
                self.assertIn(HOME, out)

    def test_home_losing_a_string_refuses_the_marked_copy_the_range_never_touches(self):
        # The range changes only the home, which drops one string the marked copy holds. The copy's own file is unchanged.
        base = {HOME: py_list("UV_FLAGS", TWELVE), "hooks/copy_flags.py": MARK + py_list("UV_FLAGS", TWELVE)}
        head = {HOME: py_list("UV_FLAGS", TWELVE[:11] + ["renamed-12"])}
        root, base_sha = make_repo("home-loses", base=base, head=head)
        rc, out = check_range(root, base_sha)
        self.assertEqual(rc, 1, out)
        self.assertIn("hooks/copy_flags.py:2: copied-lists:", out)
        self.assertIn("no longer holds", out)
        self.assertIn("11 of 12", out)

    def test_marker_naming_its_own_file_is_refused(self):
        # A list marked as a copy of its own file: that file is no home, so the marker is refused even though it holds the list.
        head = {"hooks/copy_self.py": "# copy-of: hooks/copy_self.py: names itself\n" + py_list("UV_FLAGS", TWELVE)}
        root, base = make_repo("self-named", base={HOME: py_list("UV_FLAGS", TWELVE)}, head=head)
        rc, out = check_range(root, base)
        self.assertEqual(rc, 1, out)
        self.assertIn("hooks/copy_self.py:2: copied-lists:", out)
        self.assertIn("copy-of names its own file", out)

    def test_two_files_whose_markers_name_each_other_pass(self):
        # Each list is a stated copy of the other, so neither is the home and the pair passes. The record names this as a limit:
        # the check does not choose a home between two files that each claim to copy the other.
        head = {
            "hooks/marks_a.py": "# copy-of: hooks/marks_b.py: the reader keeps its own copy\n" + py_list("UV_FLAGS", TWELVE),
            "hooks/marks_b.py": "# copy-of: hooks/marks_a.py: the reader keeps its own copy\n" + py_list("UV_FLAGS", TWELVE),
        }
        root, base = make_repo("mutual-markers", base={"lint/unrelated.py": "VALUE = 1\n"}, head=head)
        rc, out = check_range(root, base)
        self.assertEqual(rc, 0, out)
        self.assertIn("none copied", out)

    def test_marker_not_right_above_its_list_is_refused_with_the_words_and_the_one_right_above_passes(self):
        # A marker counts only on the line right above its list. A comment or a blank line between them, or a marker that ends the
        # file with no list under it, is no marker: the copy is refused, and the refusal says to put the marker right above. A
        # marker right above its list, with a note above the marker, passes beside the refused copy.
        gaps = {
            "comment between": MARK + "# a note for the reader\n",
            "blank line between": MARK + "\n",
            "marker at the end of the file": None,
        }
        control = "# a note for the reader\n" + MARK + py_list("UV_FLAGS", TWELVE)
        for kind, above in gaps.items():
            with self.subTest(kind=kind):
                if above is None:
                    gap = py_list("UV_FLAGS", TWELVE) + MARK
                else:
                    gap = above + py_list("UV_FLAGS", TWELVE)
                head = {"hooks/copy_gap.py": gap, "hooks/copy_marked.py": control}
                root, base = make_repo("list-gap-" + kind.replace(" ", "-"), base={HOME: py_list("UV_FLAGS", TWELVE)}, head=head)
                rc, out = check_range(root, base)
                self.assertEqual(rc, 1, out)
                self.assertEqual(refusals_of(out, "hooks/copy_marked.py:"), [], out)
                gap_rows = refusals_of(out, "hooks/copy_gap.py:")
                self.assertTrue(any("right above" in row for row in gap_rows), out)


class TestFiles(unittest.TestCase):
    """Test files obey the same rule. An expected value that repeats a home is refused unless the test imports the home or
    carries a stated copy."""

    def test_test_file_copy_is_refused_and_the_import_and_stated_copy_beside_it_pass(self):
        literal = expect_file(expected_literal())
        head = {
            "lint/test_expect_literal.py": literal,
            "lint/test_expect_import.py": "from home_flags import UV_FLAGS\n" + expect_file("UV_FLAGS"),
            "lint/test_expect_marked.py": expect_file(expected_literal(),
                                                    lead="        # copy-of: hooks/home_flags.py: pins the flag order\n"),
        }
        root, base = make_repo("testfiles", base={HOME: py_list("UV_FLAGS", TWELVE)}, head=head)
        rc, out = check_range(root, base)
        self.assertEqual(rc, 1, out)
        self.assertIn("lint/test_expect_literal.py:%d: copied-lists:" % line_of(literal, "cpl-flag-01"), out)
        self.assertNotIn("lint/test_expect_import.py", out)
        self.assertNotIn("lint/test_expect_marked.py", out)

    def test_product_list_and_an_older_test_follow_the_test_home_rule(self):
        # Each row is one shape: the base and head files, the path refused (None when the row passes), the text its line
        # holds, the paths that must not be refused, and whether the run is `--all` (True) or a range (False). Rows 1 and 2: a new
        # product list that an older test holds, equal or inside a bigger list, is refused with the test as its home. Row 3: a product
        # list that grows beside an older pin test the change leaves alone passes. Row 4: a product list and its pin test both new
        # flag the test only. Row 5: a new product list passes when the change edits its older test. Row 6: a new list in a product
        # file that already holds another list is refused. Row 7: the base file's list shares 2 of 12 strings, under SHARE, so the
        # new list is still new and its older test is its home. Row 8: `--all` keeps two files whose markers name each other apart.
        # Row 9: a product list whose only other holder is a `_test_*` helper passes, since a helper is no home.
        pin = "lint/test_pinned.py"
        helper = "lint/_test_pinned.py"
        product = "hooks/copy_flags.py"
        test_home = "move the list to one non-test file, and import it in both."
        other_list = ["own-flag-%02d" % n for n in range(1, 13)]  # no string of TWELVE
        shared_list = ["cpl-flag-01", "cpl-flag-02"] + ["own-flag-%02d" % n for n in range(1, 11)]  # 2 of 12 strings of TWELVE
        mark_a, mark_b = "hooks/marks_a.py", "hooks/marks_b.py"
        shapes = [
            ("older test holds it equal", {pin: py_list("PINNED", TWELVE)}, {product: py_list("UV_FLAGS", TWELVE)},
             product, "12 of 12 strings are held by %s:1. Fix: %s%s" % (pin, test_home, python_second_way(pin)), [pin], False),
            ("older test holds it inside a bigger list", {pin: py_list("PINNED", TWENTY)},
             {product: py_list("UV_FLAGS", TWELVE)}, product,
             "12 of 12 strings are held by %s:1. Fix: %s%s" % (pin, test_home, python_second_way(pin)), [pin], False),
            ("product list grows beside an older pin test", {product: py_list("UV_FLAGS", TWELVE), pin: py_list("PINNED", TWELVE)},
             {product: py_list("UV_FLAGS", TWELVE + ["cpl-flag-13"])}, None, None, [product, pin], False),
            ("product list and its pin test both new", {"lint/unrelated.py": "VALUE = 1\n"},
             {product: py_list("UV_FLAGS", TWELVE), pin: py_list("PINNED", TWELVE)},
             pin, "12 of 12 strings are held by %s:1. Fix: import or read the home.%s" % (product, python_second_way(product)),
             [product], False),
            ("new product list beside an older test the change edits", {pin: py_list("PINNED", TWELVE)},
             {product: py_list("UV_FLAGS", TWELVE), pin: py_list("PINNED", TWELVE) + "VALUE = 2\n"}, None, None, [product, pin], False),
            ("new list beside another list of its product file", {pin: py_list("PINNED", TWELVE), product: py_list("OTHER", other_list)},
             {product: py_list("OTHER", other_list) + py_list("UV_FLAGS", TWELVE)},
             product, "12 of 12 strings are held by %s:1. Fix: %s%s" % (pin, test_home, python_second_way(pin)), [pin], False),
            ("new list beside a list of its file that shares 2 of 12", {pin: py_list("PINNED", TWELVE), product: py_list("MIXED", shared_list)},
             {product: py_list("MIXED", shared_list) + py_list("UV_FLAGS", TWELVE)},
             product, "12 of 12 strings are held by %s:1. Fix: %s%s" % (pin, test_home, python_second_way(pin)), [pin], False),
            ("markers name each other, in --all",
             {mark_a: "# copy-of: %s: the reader keeps its own copy\n" % mark_b + py_list("UV_FLAGS", TWELVE),
              mark_b: "# copy-of: %s: the reader keeps its own copy\n" % mark_a + py_list("UV_FLAGS", TWELVE)},
             None, None, None, [mark_a, mark_b], True),
            ("product list whose only other holder is a _test_ helper", {helper: py_list("PINNED", TWELVE)},
             {product: py_list("UV_FLAGS", TWELVE)}, None, None, [product], False),
        ]
        for kind, base_files, head, flag, text, clear, tree in shapes:
            with self.subTest(kind=kind):
                root, base = make_repo("table-" + kind.replace(" ", "-"), base=base_files, head=head)
                if tree:
                    rc, out = run_check(root, "--all", kept={})  # no row: the real stamp.json row names a case this tree does not hold
                    self.assertEqual(rc, 0, out)
                    self.assertEqual(last_line(out), "copied-lists: total 0", out)
                    continue
                rc, out = check_range(root, base)
                lines = out.splitlines()
                for path in clear:
                    self.assertEqual([line for line in lines if line.startswith(path + ":")], [], out)
                if flag is None:
                    self.assertEqual(rc, 0, out)
                    self.assertIn("none copied", out)
                else:
                    self.assertEqual(rc, 1, out)
                    flagged = [line for line in lines if line.startswith(flag + ":")]
                    self.assertEqual(len(flagged), 1, out)
                    self.assertIn(text, flagged[0])


class OnlyAdded(unittest.TestCase):
    """Behaviour 6: only what the range adds or changes is judged. A copy the range leaves alone passes; a copy it changes is
    judged; `--all` lists every copy on the tree and ends with the total."""

    def test_untouched_copy_is_not_judged(self):
        base = {HOME: py_list("UV_FLAGS", TWELVE), "hooks/copy_flags.py": py_list("UV_FLAGS", TWELVE)}
        root, base_sha = make_repo("untouched", base=base, head={"lint/unrelated.py": "VALUE = 1\n"})
        rc, out = check_range(root, base_sha)
        self.assertEqual(rc, 0, out)

    def test_changed_copy_is_judged(self):
        # Each row is one change to a copy: the base files, the head files, the paths the head deletes, and the refusal line
        # that must print (None when the row passes). A deleted copy-of marker edits the list or constant under it, so that copy
        # is judged though the range adds no line to it; a marker deleted with its copy judges nothing.
        marked = {HOME: py_list("UV_FLAGS", TWELVE), "hooks/copy_flags.py": MARK + py_list("UV_FLAGS", TWELVE)}
        rows = [
            ("list grows", {HOME: py_list("UV_FLAGS", TWELVE), "hooks/copy_flags.py": py_list("UV_FLAGS", TWELVE)},
             {"hooks/copy_flags.py": py_list("UV_FLAGS", TWELVE + ["cpl-flag-13"])}, (), "hooks/copy_flags.py:1: copied-lists:"),
            ("marker deleted above a list", marked, {"hooks/copy_flags.py": py_list("UV_FLAGS", TWELVE)}, (),
             "hooks/copy_flags.py:1: copied-lists:"),
            ("marker deleted above a constant", {VALUE_HOME_PATH: VALUE_HOME, "hooks/copy_marked.py": VALUE_MARK + BRANCH_LINE},
             {"hooks/copy_marked.py": BRANCH_LINE}, (), "hooks/copy_marked.py:1: copied-values:"),
            ("marker replaced by a comment", marked,
             {"hooks/copy_flags.py": "# keeps the list in step\n" + py_list("UV_FLAGS", TWELVE)}, (), "hooks/copy_flags.py:2: copied-lists:"),
            ("marker deleted with its list", marked, {}, ("hooks/copy_flags.py",), None),
        ]
        for kind, base, head, gone, want in rows:
            with self.subTest(kind=kind):
                root, base_sha = make_repo("changed-" + kind.replace(" ", "-"), base=base, head=head, gone=gone)
                rc, out = check_range(root, base_sha, kept={})
                refusals = [row for row in out.splitlines() if re.match(r"^\S+:\d+: copied-(lists|values): ", row)]
                if want is None:
                    self.assertEqual(rc, 0, out)
                    self.assertEqual(refusals, [], out)
                else:
                    self.assertEqual(rc, 1, out)
                    self.assertTrue(any(row.startswith(want) for row in refusals), out)

    def test_all_lists_every_copy_and_ends_with_the_total(self):
        # The home holds 20 strings and the copy 12, so only the copy is held by the other list: a symmetric pair would
        # make the tree mode name both, and no reading would choose the copy.
        base = {HOME: py_list("UV_FLAGS", TWENTY), "hooks/copy_flags.py": py_list("UV_FLAGS", TWELVE),
                "lint/unrelated.py": "VALUE = 1\n"}
        root, _ = make_repo("tree", base=base)
        rc, out = run_check(root, "--all", kept={})  # no row: the real stamp.json row names a case this tree does not hold
        self.assertEqual(rc, 1, out)
        self.assertIn("hooks/copy_flags.py:1: copied-lists:", out)
        self.assertNotIn("hooks/home_flags.py:1: copied-lists:", out)
        self.assertEqual(out.strip().splitlines()[-2:], ["copied-values: total 0", "copied-lists: total 1"], out)

    def test_all_on_a_tree_without_copies_totals_zero(self):
        root, _ = make_repo("clean", base={HOME: py_list("UV_FLAGS", TWENTY), "lint/unrelated.py": "VALUE = 1\n"})
        rc, out = run_check(root, "--all", kept={})  # no row: the real stamp.json row names a case this tree does not hold
        self.assertEqual(rc, 0, out)
        self.assertEqual(out.strip().splitlines()[-2:], ["copied-values: total 0", "copied-lists: total 0"], out)


class Scanning(unittest.TestCase):
    """Behaviour 7: a string in a comment or a docstring is not a list; a comment opener, a lone apostrophe or a line break
    inside a real list's string does not hide the copy."""

    def test_strings_in_a_docstring_or_comment_are_not_lists_and_a_real_list_beside_them_is_refused(self):
        doc = ('"""The flags, as the docs show them. Do not paste this list anywhere, don\'t.\n\n'
               '    UV_FLAGS = [%s]\n"""\n'
               '# UV_FLAGS = [%s]  # an example a reader pastes, not a list\n'
               'VALUE = 1\n' % (", ".join('"%s"' % item for item in TWELVE),
                                ", ".join('"%s"' % item for item in TWELVE)))
        head = {"lint/doc_example.py": doc, "lint/copy_real.py": py_list("UV_FLAGS", TWELVE)}
        root, base = make_repo("doc", base={HOME: py_list("UV_FLAGS", TWELVE)}, head=head)
        rc, out = check_range(root, base)
        self.assertEqual(rc, 1, out)
        self.assertIn("lint/copy_real.py:1: copied-lists:", out)
        self.assertNotIn("lint/doc_example.py", out)

    def test_comment_openers_and_a_lone_apostrophe_inside_strings_do_not_hide_a_copy(self):
        head = {"lint/copy_special.py": "# don't edit by hand: the merge guard reads these\n" + py_list("UV_FLAGS", SCAN)}
        root, base = make_repo("special", base={HOME: py_list("UV_FLAGS", SCAN)}, head=head)
        rc, out = check_range(root, base)
        self.assertEqual(rc, 1, out)
        self.assertIn("lint/copy_special.py:2: copied-lists:", out)
        self.assertIn("held by %s:1" % HOME, out)

    def test_a_copy_that_spans_lines_is_refused(self):
        body = "UV_FLAGS = [\n" + "".join('    "%s",\n' % item for item in SCAN) + "]\n"
        root, base = make_repo("multi", base={HOME: py_list("UV_FLAGS", SCAN)}, head={"lint/copy_multi.py": body})
        rc, out = check_range(root, base)
        self.assertEqual(rc, 1, out)
        self.assertIn("lint/copy_multi.py:1: copied-lists:", out)
        self.assertIn("held by %s:1" % HOME, out)


def unknown_rows(out, path):
    """The `unknown:` lines of `out` that name `path`."""
    return [row for row in out.splitlines() if row.startswith("unknown: %s:" % path)]


class Unknown(unittest.TestCase):
    """Behaviour 8: a base the clone lacks, or an added file that is not text, is unknown (exit 2), never a pass."""

    def test_missing_base_is_unknown(self):
        root, _ = make_repo("nobase", base={HOME: py_list("UV_FLAGS", TWELVE)},
                            head={"hooks/copy_flags.py": py_list("UV_FLAGS", TWELVE)})
        rc, out = check_range(root, "no-such-base")
        self.assertEqual(rc, 2, out)
        self.assertIn("unknown: base no-such-base not in this clone", out)

    def test_undecodable_added_file_is_unknown(self):
        root, base_sha = make_repo("bytes", base={HOME: py_list("UV_FLAGS", TWELVE)},
                                   head={"lint/copy_bytes.py": b"X = '\xff'\n"})
        rc, out = check_range(root, base_sha)
        self.assertEqual(rc, 2, out)
        self.assertIn("unknown: lint/copy_bytes.py", out)

    def test_unparsable_file_two_readers_read_is_one_unknown_line(self):
        # The list reader and the value reader both read this unparsable tracked file: it is named once, not once per reader.
        base = {HOME: py_list("UV_FLAGS", TWELVE),
                "hooks/old_broken.py": py_list("UV_FLAGS", TWELVE) + 'DEFAULT_BRANCH = "x"\nUV = [\n'}
        head = {"lint/new.py": 'DEFAULT_BRANCH = "trunk-main-line"\n', "hooks/copy_flags.py": py_list("UV_FLAGS", TWELVE)}
        root, base_sha = make_repo("unknown-twice", base=base, head=head)
        rc, out = check_range(root, base_sha, kept={})
        self.assertEqual(len(unknown_rows(out, "hooks/old_broken.py")), 1, out)

    def test_unparsable_file_on_an_all_run_is_one_unknown_line(self):
        base = {HOME: py_list("UV_FLAGS", TWELVE),
                "hooks/old_broken.py": py_list("UV_FLAGS", TWELVE) + 'DEFAULT_BRANCH = "x"\nUV = [\n'}
        root, _ = make_repo("unknown-all", base=base)
        rc, out = run_check(root, "--all", kept={})
        self.assertEqual(len(unknown_rows(out, "hooks/old_broken.py")), 1, out)

    def test_changed_unparsable_file_is_one_unknown_line(self):
        root, base_sha = make_repo("unknown-changed", base={HOME: py_list("UV_FLAGS", TWELVE)},
                                   head={"lint/broken_new.py": "UV = [\n"})
        rc, out = check_range(root, base_sha, kept={})
        self.assertEqual(rc, 2, out)
        self.assertEqual(len(unknown_rows(out, "lint/broken_new.py")), 1, out)


class JsonKeptRow(unittest.TestCase):
    """Behaviour 1: a JSON_KEPT row whose case exists excuses its array. The same array under any other key is judged."""

    def test_row_whose_case_exists_passes(self):
        # The row names a method of a class, a method of a class nested in one, or a module function: each is a case the file holds.
        kinds = [
            ("class method", kept_test(), "Keep.test_equal"),
            ("nested class", "class Outer:\n    class Inner:\n        def test_equal(self):\n            pass\n", "Outer.Inner.test_equal"),
            ("module function", "def test_equal():\n    pass\n", "test_equal"),
        ]
        for kind, test_text, case in kinds:
            with self.subTest(kind=kind):
                head = {KEPT_FILE: json_block("uv_flags", TWELVE), KEPT_TEST: test_text}
                root, base = make_repo("kept-pass-" + kind.replace(" ", "-"), base={HOME: py_list("UV_FLAGS", TWELVE)}, head=head)
                rc, out = check_range(root, base, kept={KEPT_FILE + "#uv_flags": KEPT_TEST + "::" + case})
                self.assertEqual(rc, 0, out)
                self.assertIn("none copied", out)

    def test_the_child_table_row_excuses_its_rows_array(self):
        # kept=None: the real JSON_KEPT is what is judged. The rule map's claude-md-cites rows repeat a Python list of groups.
        table = json.dumps({"actions": {"claude-md-cites": {"child": {"rows": TWELVE}}}}, indent=2) + "\n"
        head = {"lint/rule_mechanisms.json": table,
                "lint/test_rule_audit.py": "class ChildTableRunTests:\n    def test_this_repo_has_the_table_filled(self):\n        pass\n"}
        root, base = make_repo("kept-child-rows", base={HOME: py_list("UV_FLAGS", TWELVE)}, head=head)
        rc, out = check_range(root, base)
        self.assertEqual(rc, 0, out)
        self.assertIn("none copied", out)

    def test_same_array_under_another_key_is_refused(self):
        head = {KEPT_FILE: json_block("other_flags", TWELVE), KEPT_TEST: kept_test()}
        root, base = make_repo("kept-other", base={HOME: py_list("UV_FLAGS", TWELVE)}, head=head)
        rc, out = check_range(root, base, kept=KEPT_TABLE)
        self.assertEqual(rc, 1, out)
        self.assertIn("%s:2: copied-lists:" % KEPT_FILE, out)
        self.assertIn("held by %s:1" % HOME, out)


class JsonKeptCaseGone(unittest.TestCase):
    """Behaviour 2: a row whose case is gone is refused, whether its test file is still there without the case or is gone, and a
    row whose JSON file is gone is refused even when its test keeps the case. The refusal line names JSON_KEPT and the row's key."""

    def test_case_gone_from_a_test_file_that_exists_is_refused(self):
        # The file has no test_equal at all; or it has only a method of that name, which a bare module-function row does not match.
        kinds = [
            ("no test_equal", kept_test(with_equal=False), KEPT_TEST + "::Keep.test_equal"),
            ("method only, row names a module function", kept_test(), KEPT_TEST + "::test_equal"),
        ]
        for i, (kind, test_text, case) in enumerate(kinds):
            with self.subTest(kind=kind):
                head = {KEPT_FILE: json_block("uv_flags", TWELVE), KEPT_TEST: test_text}
                root, base = make_repo("gone-file-%d" % i, base={HOME: py_list("UV_FLAGS", TWELVE)}, head=head)
                rc, out = check_range(root, base, kept={KEPT_FILE + "#uv_flags": case})
                self.assertEqual(rc, 1, out)
                lines = [line for line in out.splitlines() if "JSON_KEPT" in line]
                self.assertEqual(len(lines), 1, out)
                self.assertIn("%s#uv_flags" % KEPT_FILE, lines[0])
                self.assertIn("does not exist", lines[0])

    def test_case_whose_test_file_is_gone_is_refused(self):
        # The JSON file stays with no test file, or the range deletes the JSON file alone, or it deletes both: the row is refused
        # in each. The JSON file gone while its test keeps the case is the row the existence check names.
        def assert_refused(root, base):
            rc, out = check_range(root, base, kept=KEPT_TABLE)
            self.assertEqual(rc, 1, out)
            lines = [line for line in out.splitlines() if "JSON_KEPT" in line]
            self.assertEqual(len(lines), 1, out)
            self.assertIn("%s#uv_flags" % KEPT_FILE, lines[0])
            self.assertIn("does not exist", lines[0])

        with self.subTest(json="stays"):
            head = {KEPT_FILE: json_block("uv_flags", TWELVE)}  # KEPT_TEST is never written
            root, base = make_repo("gone-missing", base={HOME: py_list("UV_FLAGS", TWELVE)}, head=head)
            assert_refused(root, base)
        with self.subTest(json="deleted with its test file"):
            base_files = {HOME: py_list("UV_FLAGS", TWELVE), KEPT_FILE: json_block("uv_flags", TWELVE), KEPT_TEST: kept_test()}
            root, base = make_repo("gone-both", base=base_files, gone=(KEPT_FILE, KEPT_TEST))
            assert_refused(root, base)
        with self.subTest(json="deleted, its test file keeps the case"):
            base_files = {HOME: py_list("UV_FLAGS", TWELVE), KEPT_FILE: json_block("uv_flags", TWELVE), KEPT_TEST: kept_test()}
            root, base = make_repo("gone-json", base=base_files, gone=(KEPT_FILE,))
            assert_refused(root, base)


# A docstring whose last line is the marker form: the list below it is no stated copy.
DOC_SHOWN = '"""Shows the form a marker takes:\n# copy-of: hooks/home_flags.py: the reason"""\n'


class TouchedHome(unittest.TestCase):
    """A marker is judged when the range touches its named home, though the range leaves the copy alone. A marker whose home the
    range does not touch is not read, and a docstring that shows the marker form is not a marker."""

    def test_home_gaining_a_string_passes_the_untouched_copy(self):
        base = {HOME: py_list("UV_FLAGS", TWELVE), "hooks/copy_flags.py": MARK + py_list("UV_FLAGS", TWELVE)}
        root, base_sha = make_repo("home-gains", base=base, head={HOME: py_list("UV_FLAGS", TWELVE + ["cpl-flag-13"])})
        rc, out = check_range(root, base_sha)
        self.assertEqual(rc, 0, out)
        self.assertIn("none copied", out)

    def test_docstring_showing_the_marker_form_is_not_judged(self):
        # The range touches the home the docstring names, and the home now shares 9 of 12 strings with the list under the docstring:
        # below SHARE, so the list is no copy. Only the docstring line could make it a stated copy.
        base = {HOME: py_list("UV_FLAGS", TWELVE), "lint/doc_shown.py": DOC_SHOWN + py_list("UV_FLAGS", TWELVE)}
        head = {HOME: py_list("UV_FLAGS", TWELVE[:9] + ["cpl-new-%02d" % n for n in range(1, 4)])}
        root, base_sha = make_repo("doc-shown", base=base, head=head)
        rc, out = check_range(root, base_sha)
        self.assertEqual(rc, 0, out)
        self.assertNotIn("lint/doc_shown.py", out)

    def test_marker_whose_home_the_range_does_not_touch_is_not_read(self):
        base = {HOME: py_list("UV_FLAGS", TWELVE),
                "hooks/copy_drift.py": MARK + py_list("UV_FLAGS", TWELVE[:11] + ["own-flag-99"])}
        root, base_sha = make_repo("untouched-home", base=base, head={"lint/unrelated.py": "VALUE = 1\n"})
        rc, out = check_range(root, base_sha)
        self.assertEqual(rc, 0, out)
        self.assertNotIn("copy-of", out)


class JsonKeptScope(unittest.TestCase):
    """Behaviour 3: a range reads a row only when it touches the row's JSON file or its test file. A range that deletes only the
    test file reads the row and refuses it. A range that touches neither reads no row, even a stale one."""

    def test_range_that_deletes_only_the_test_file_is_refused(self):
        base = {KEPT_FILE: json_block("uv_flags", TWELVE), KEPT_TEST: kept_test()}
        root, base_sha = make_repo("scope-delete", base=base, gone=(KEPT_TEST,))
        rc, out = check_range(root, base_sha, kept=KEPT_TABLE)
        self.assertEqual(rc, 1, out)
        lines = [line for line in out.splitlines() if "JSON_KEPT" in line]
        self.assertEqual(len(lines), 1, out)
        self.assertIn("%s#uv_flags" % KEPT_FILE, lines[0])

    def test_range_touching_neither_file_reads_no_row(self):
        base = {KEPT_FILE: json_block("uv_flags", TWELVE), KEPT_TEST: kept_test(with_equal=False)}  # a stale row
        root, base_sha = make_repo("scope-neither", base=base, head={"lint/unrelated.py": "VALUE = 1\n"})
        rc_all, out_all = run_check(root, "--all", kept=KEPT_TABLE)  # scope first: the tree holds the stale row
        self.assertEqual(rc_all, 1, out_all)
        self.assertIn("JSON_KEPT", out_all)
        rc, out = check_range(root, base_sha, kept=KEPT_TABLE)
        self.assertEqual(rc, 0, out)
        self.assertNotIn("JSON_KEPT", out)


class JsonKeptTree(unittest.TestCase):
    """Behaviour 4: --all lists a row whose case is gone as one refusal line, and the total counts it."""

    def test_all_lists_a_missing_case_row_and_counts_it(self):
        base = {KEPT_FILE: json_block("uv_flags", TWELVE), KEPT_TEST: kept_test(with_equal=False)}
        root, _ = make_repo("tree-kept", base=base)
        rc, out = run_check(root, "--all", kept=KEPT_TABLE)
        self.assertEqual(rc, 1, out)
        lines = [line for line in out.splitlines() if "JSON_KEPT" in line]
        self.assertEqual(len(lines), 1, out)
        self.assertIn("%s#uv_flags" % KEPT_FILE, lines[0])
        self.assertEqual(last_line(out), "copied-lists: total 1", out)


NEST_FILE = "config/nest.json"  # `groups` holds two arrays: groups[0] is too short to judge, groups[1] is a copy of TWELVE


def nested_json(groups):
    """A JSON object whose `groups` array holds one array per entry of `groups`; each item sits on its own line."""
    inner = ",\n".join("    [\n%s\n    ]" % ",\n".join('      "%s"' % item for item in items) for items in groups)
    return '{\n  "groups": [\n%s\n  ]\n}\n' % inner


class JsonKeptNested(unittest.TestCase):
    """Behaviour 5: an array nested in an array is keyed by its position as `[n]`, so a row keyed `groups[1]` excuses it and a
    row keyed with a dot in place of the brackets does not."""

    def test_nested_array_is_excused_by_its_bracket_path(self):
        text = nested_json([["own-flag-01", "own-flag-02"], TWELVE])
        opener = line_of(text, '"cpl-flag-01"') - 1  # groups[1] opens on the line above its first item
        head = {NEST_FILE: text, KEPT_TEST: kept_test()}
        root, base = make_repo("nested", base={HOME: py_list("UV_FLAGS", TWELVE)}, head=head)
        case = KEPT_TEST + "::Keep.test_equal"
        with self.subTest(key="groups[1]"):
            rc, out = check_range(root, base, kept={NEST_FILE + "#groups[1]": case})
            self.assertEqual(rc, 0, out)
        with self.subTest(key="groups.1"):
            rc, out = check_range(root, base, kept={NEST_FILE + "#groups.1": case})
            self.assertEqual(rc, 1, out)
            self.assertIn("%s:%d: copied-lists:" % (NEST_FILE, opener), out)


# Module constants. VALUE_HOME is the one home every value case reads: a non-test module with one constant of each kind. A case adds
# its own copy beside it and changes nothing else, so each case's refusal, or its pass, comes from its copy alone.
VALUE_HOME_PATH = "lint/home_consts.py"
AT_LONG = "cpl-flag-abc"  # 12 characters: refused under any name
BELOW_LONG = "merge-lanes"  # 11 characters: passes under another name
BRANCH_LINE = 'DEFAULT_BRANCH = "trunk-main"\n'  # 2 words, a 10-character string
assert len(AT_LONG) == 12 and len(BELOW_LONG) == 11, "the length floors these cases pin"
VALUE_HOME = (
    'PAGE = "page-short"\n'  # 1 word, a string
    'GIT_TIMEOUT = 300\n'  # 2 words, a number
    'GIT_TIMEOUT_LIMIT = 300\n'  # 3 words, a number
    + BRANCH_LINE +
    'FLAG_TEXT = "%s"\n' % AT_LONG +
    'HOME_ROLE = "%s"\n' % BELOW_LONG +
    'DEBUG_MODE_FLAG = True\n'
    'EMPTY_MODE_NAME = None\n'
    'NEG_LIMIT_VALUE = -5\n'
    'LONG_TEXT = "cpl-long-part-one cpl-long-part-two"\n'
    'SPECIAL_TEXT = "cpl#01 // cpl/*03 don\'t edit"\n'
    'CHAIN_ONE = CHAIN_TWO = "page-chain"\n'  # a chain: each name of it is a constant
    'REBOUND_TEXT = "cpl-old-bound-one"\n'  # a name bound twice: only the last binding is the home's value
    'REBOUND_TEXT = "cpl-new-bound-two"\n'
    'AUG_TEXT = "cpl-aug-bound-one"\n'  # a name last bound by += is no constant
    'AUG_TEXT += "-tail"\n'
    'CALL_TEXT = "cpl-call-bound-one"\n'  # a name last bound by a call is no constant
    'CALL_TEXT = str("cpl-call-bound-two")\n'
    'SPLIT_TEXT = "cpl-split-" "value-one-two-three"\n'  # one value over two literals, split inside its first 24 characters
)


def const_text(name, value):
    return "%s = %r\n" % (name, value)


def value_line(path, line, name, value, home_path, home_line, as_name=None):
    """The refusal line of a constant that holds `value` as the home does: `as_name` is the home's name when it differs. The fix
    ends with the same second way out as a copied list: the python_second_way ending of a Python copy, naming `home_path`."""
    return "%s:%d: copied-values: %s = %r is also held by %s:%d%s. Fix: import or read the home.%s" % (
        path, line, name, value, home_path, home_line, " as " + as_name if as_name else "", python_second_way(home_path))


def value_refusals(out):
    """The refusal lines of the values check in `out`: a path, a line and `copied-values:`. The totals lines are left out."""
    return [row for row in out.splitlines() if re.match(r"^\S+:\d+: copied-values: ", row)]


class ValuesRefused(unittest.TestCase):
    """Behaviour 1 and 2: a constant a range adds is refused when a home holds its value under the same name, when the name says
    enough (2 words for a string, 3 for a number), or, for a string of 12 characters or more, under any name (`as NAME`). The line
    names the copy's file and line, the home and its line, and the fix, which ends with the second way out and its real home path.
    Every name of a chain (`A = B = "x"`) is a home, and a name bound twice reads its last binding, so its line is the last one."""

    def test_copy_is_refused_under_the_same_name_or_a_long_string_under_any_name(self):
        # The optional sixth field is the home line's text when `home_name = ` does not find it (a name bound twice).
        rows = [
            ("same name, short string", "DEFAULT_BRANCH", "trunk-main", "DEFAULT_BRANCH", None),
            ("same name, 3-word number", "GIT_TIMEOUT_LIMIT", 300, "GIT_TIMEOUT_LIMIT", None),
            ("12 characters, another name", "OTHER_TEXT", AT_LONG, "FLAG_TEXT", "FLAG_TEXT"),
            ("second name of a chain, same name", "CHAIN_TWO", "page-chain", "CHAIN_TWO", None),
            ("bound twice, the last value", "OTHER_BOUND", "cpl-new-bound-two", "REBOUND_TEXT", "REBOUND_TEXT",
             'REBOUND_TEXT = "cpl-new-bound-two"'),
            ("split over two literals, another name", "OTHER_SPLIT", "cpl-split-value-one-two-three", "SPLIT_TEXT", "SPLIT_TEXT"),
        ]
        for row in rows:
            kind, name, value, home_name, as_name = row[:5]
            needle = row[5] if len(row) > 5 else home_name + " = "
            with self.subTest(kind=kind):
                head = {"hooks/copy_consts.py": "import os\n" + const_text(name, value)}
                root, base = make_repo("refused-" + kind.replace(" ", "-").replace(",", ""), base={VALUE_HOME_PATH: VALUE_HOME},
                                       head=head)
                rc, out = check_range(root, base, kept={})
                self.assertEqual(rc, 1, out)
                want = value_line("hooks/copy_consts.py", 2, name, value, VALUE_HOME_PATH, line_of(VALUE_HOME, needle), as_name)
                self.assertEqual(value_refusals(out), [want], out)
                self.assertIn("`# copy-of: %s: <reason>`" % VALUE_HOME_PATH, out)  # the second way names the real home path


class ValuesOneHome(unittest.TestCase):
    """Behaviour 16: three files hold one pair. The home is the oldest file, the one the base holds; each other copy is refused once
    and names it. The copies sort before the home, so the path does not pick it. `--all` has an empty range, so only the age of
    each file picks the home there."""

    def test_each_copy_is_refused_once_and_names_the_oldest_home(self):
        base = {VALUE_HOME_PATH: BRANCH_LINE}
        head = {"hooks/copy_b.py": BRANCH_LINE, "hooks/copy_c.py": BRANCH_LINE}
        root, base_sha = make_repo("three", base=base, head=head)
        want = [value_line(path, 1, "DEFAULT_BRANCH", "trunk-main", VALUE_HOME_PATH, 1) for path in ("hooks/copy_b.py", "hooks/copy_c.py")]
        rc, out = check_range(root, base_sha, kept={})
        self.assertEqual(rc, 1, out)
        self.assertEqual(value_refusals(out), want, out)
        rc, out = run_check(root, "--all", kept={})
        self.assertEqual(rc, 1, out)
        self.assertEqual(value_refusals(out), want, out)


CONTROL_PATH = "hooks/copy_control.py"  # a copy the rules do refuse, added beside each pass row to show the check read the range
CONTROL_TEXT = "cpl-flag-abc"  # the control's value is not the pass rows' value, so a move in a row cannot pair with the control's line
VALUE_MARK = "# copy-of: %s: keeps the branch name in step\n" % VALUE_HOME_PATH


def with_control(head):
    """`head` plus the refused control copy: a 12-character string under another name, refused as FLAG_TEXT."""
    head = dict(head)
    head[CONTROL_PATH] = "import os\nOTHER_TEXT = %r\n" % CONTROL_TEXT
    return head


class ValuesPassing(unittest.TestCase):
    """Behaviour 3, 4, 5, 6, 10 and 11: a constant the rules do not judge passes. Each pass row sits beside a refused control, and the
    case asserts the control's refusal first, so a check that reads nothing cannot pass a row. A refusal of a row's own copy adds a
    line to the refusals, and the exact list of refusals catches it."""

    def assert_only_the_control_refused(self, root, base_sha):
        rc, out = check_range(root, base_sha, kept={})
        control = value_line(CONTROL_PATH, 2, "OTHER_TEXT", CONTROL_TEXT, VALUE_HOME_PATH, line_of(VALUE_HOME, "FLAG_TEXT = "),
                             "FLAG_TEXT")
        self.assertEqual(rc, 1, out)
        self.assertEqual(value_refusals(out), [control], out)

    def test_short_and_numeric_copies_pass_beside_a_refused_control(self):
        rows = [
            ("one word, same name", 'PAGE = "page-short"\n', "hooks/copy_page.py"),
            ("two words, a number, same name", "GIT_TIMEOUT = 300\n", "hooks/copy_timeout.py"),
            ("11 characters, another name", 'OTHER_ROLE = "%s"\n' % BELOW_LONG, "hooks/copy_roles.py"),
        ]
        for kind, text, path in rows:
            with self.subTest(kind=kind):
                root, base_sha = make_repo("pass-" + path.split("/")[-1].replace(".py", ""), base={VALUE_HOME_PATH: VALUE_HOME},
                                           head=with_control({path: "import os\n" + text}))
                self.assert_only_the_control_refused(root, base_sha)

    def test_test_file_constant_passes_beside_a_refused_control(self):
        # A test file or a `_test_*` helper is neither judged nor a home: its DEFAULT_BRANCH holds the product's value and is not named.
        for path in ("lint/test_copy.py", "lint/_test_copy.py"):
            with self.subTest(path=path):
                root, base_sha = make_repo("pass-" + path.split("/")[-1][:-3], base={VALUE_HOME_PATH: VALUE_HOME},
                                           head=with_control({path: "import os\n" + BRANCH_LINE}))
                self.assert_only_the_control_refused(root, base_sha)

    def test_product_constant_held_only_by_a_test_passes_beside_a_refused_control(self):
        # The only other holder is a test file or a `_test_*` helper, and neither is a home, so the product constant is not refused.
        for holder in ("lint/test_held.py", "lint/_test_held.py"):
            with self.subTest(holder=holder):
                base = {VALUE_HOME_PATH: VALUE_HOME, holder: 'HELD_TEXT = "cpl-held-by-test"\n'}
                root, base_sha = make_repo("pass-held-by-" + holder.split("/")[-1][:-3], base=base,
                                           head=with_control({"lint/product_held.py": 'PRODUCT_HELD = "cpl-held-by-test"\n'}))
                self.assert_only_the_control_refused(root, base_sha)

    def test_marker_with_a_reason_and_an_equal_value_passes_beside_a_refused_control(self):
        root, base_sha = make_repo("pass-marked", base={VALUE_HOME_PATH: VALUE_HOME},
                                   head=with_control({"hooks/copy_marked.py": VALUE_MARK + BRANCH_LINE}))
        self.assert_only_the_control_refused(root, base_sha)

    def test_moved_constant_is_not_judged(self):
        # The copy moves from one file to another with its text: the added line is a move, so the range adds no copy.
        base = {VALUE_HOME_PATH: VALUE_HOME, "hooks/old_copy.py": "X = 1\n" + BRANCH_LINE}
        head = with_control({"hooks/old_copy.py": "X = 1\n", "hooks/new_copy.py": BRANCH_LINE})
        root, base_sha = make_repo("pass-moved", base=base, head=head)
        self.assert_only_the_control_refused(root, base_sha)

    def test_forms_the_check_does_not_read_pass_beside_a_refused_control(self):
        # A bool, None, a negative number, a tuple unpack and a constant inside a function are not module constants read here.
        # The copies of REBOUND_TEXT's old value, and of the values of AUG_TEXT and CALL_TEXT, pass too: a name bound twice
        # holds its last value, and a name last bound by += or by a call is no constant.
        unread = (
            "DEBUG_MODE_FLAG = True\n"
            "EMPTY_MODE_NAME = None\n"
            "NEG_LIMIT_VALUE = -5\n"
            'FIRST_TEXT, SECOND_TEXT = "cpl-flag-abc", "merge-lanes"\n'
            'OLD_BOUND_TEXT = "cpl-old-bound-one"\n'
            'AUG_COPY_TEXT = "cpl-aug-bound-one"\n'
            'CALL_COPY_TEXT = "cpl-call-bound-one"\n'
            "def read_nested():\n"
            '    NESTED_OTHER = "%s"\n' % AT_LONG
        )
        root, base_sha = make_repo("pass-unread", base={VALUE_HOME_PATH: VALUE_HOME},
                                   head=with_control({"hooks/copy_unread.py": unread}))
        self.assert_only_the_control_refused(root, base_sha)


class ValuesStated(unittest.TestCase):
    """Behaviour 7, 8 and 9: a copy-of marker that fails its check is refused, with the line that says why. A home that changes
    refuses the marked copy the range never touched. An edited line of a pair the base already held is judged."""

    def test_marker_that_fails_its_check_is_refused_with_the_reason(self):
        copy_at = lambda marker, body: marker + body  # the copy's constant is on line 2 when a marker is on line 1
        rows = [
            ("no reason", VALUE_HOME, copy_at("# copy-of: %s\n" % VALUE_HOME_PATH, BRANCH_LINE),
             "hooks/copy_m.py:2: copied-values: the copy-of marker on line 1 gives no reason. Fix: write it as "
             "`# copy-of: <home-path>: <reason>`, or import the home."),
            ("names its own file", VALUE_HOME, copy_at("# copy-of: hooks/copy_m.py: because\n", BRANCH_LINE),
             "hooks/copy_m.py:2: copied-values: copy-of names its own file, which is no home. Fix: name the file that holds the value, "
             "or import the home."),
            ("home holds another value", 'DEFAULT_BRANCH = "trunk-lane"\n', copy_at("# copy-of: %s: because\n" % VALUE_HOME_PATH, BRANCH_LINE),
             "hooks/copy_m.py:2: copied-values: copy-of names %s, which no longer holds 'trunk-main'. Fix: name the file that holds it, "
             "or import the home." % VALUE_HOME_PATH),
            ("home holds the number as a float", "GIT_TIMEOUT_LIMIT = 10.0\n",
             copy_at("# copy-of: %s: because\n" % VALUE_HOME_PATH, "GIT_TIMEOUT_LIMIT = 10\n"),
             "hooks/copy_m.py:2: copied-values: copy-of names %s, which no longer holds 10. Fix: name the file that holds it, "
             "or import the home." % VALUE_HOME_PATH),
        ]
        for kind, home, head_text, want in rows:
            with self.subTest(kind=kind):
                root, base_sha = make_repo("marker-" + kind.replace(" ", "-"), base={VALUE_HOME_PATH: home},
                                           head={"hooks/copy_m.py": head_text})
                rc, out = check_range(root, base_sha, kept={})
                self.assertEqual(rc, 1, out)
                self.assertEqual(value_refusals(out), [want], out)

    def test_home_change_refuses_the_marked_copy_the_range_never_touches(self):
        base = {VALUE_HOME_PATH: BRANCH_LINE, "hooks/copy_marked.py": VALUE_MARK + BRANCH_LINE}
        head = {VALUE_HOME_PATH: 'DEFAULT_BRANCH = "trunk-lane"\n'}
        root, base_sha = make_repo("home-changes", base=base, head=head)
        rc, out = check_range(root, base_sha, kept={})
        self.assertEqual(rc, 1, out)
        self.assertEqual(value_refusals(out), [
            "hooks/copy_marked.py:2: copied-values: copy-of names %s, which no longer holds 'trunk-main'. Fix: name the file that holds "
            "it, or import the home." % VALUE_HOME_PATH], out)

    def test_edited_line_of_a_pair_the_base_held_is_refused(self):
        # The base holds the pair. An edit to the copy's line, or a copy-of marker added above it, judges the copy, though the
        # value stays. A line added above the copy with no marker judges nothing: the copy is not edited.
        base = {VALUE_HOME_PATH: BRANCH_LINE, "hooks/copy_pair.py": BRANCH_LINE}
        marker_no_reason = "# copy-of: %s\n" % VALUE_HOME_PATH
        rows = [
            ("edited line", 'DEFAULT_BRANCH = "trunk-main"  # kept in step\n',
             value_line("hooks/copy_pair.py", 1, "DEFAULT_BRANCH", "trunk-main", VALUE_HOME_PATH, 1)),
            ("unrelated line above", "# an unrelated note\n" + BRANCH_LINE, None),
            ("marker without a reason added above", marker_no_reason + BRANCH_LINE,
             "hooks/copy_pair.py:2: copied-values: the copy-of marker on line 1 gives no reason. Fix: write it as "
             "`# copy-of: <home-path>: <reason>`, or import the home."),
        ]
        for kind, text, want in rows:
            with self.subTest(kind=kind):
                root, base_sha = make_repo("pair-" + kind.replace(" ", "-"), base=base, head={"hooks/copy_pair.py": text})
                rc, out = check_range(root, base_sha, kept={})
                if want is None:
                    self.assertEqual(rc, 0, out)
                    self.assertEqual(value_refusals(out), [], out)
                else:
                    self.assertEqual(rc, 1, out)
                    self.assertEqual(value_refusals(out), [want], out)

    def test_marker_not_right_above_its_constant_is_refused_with_the_words_and_the_one_right_above_passes(self):
        # Same rule as a list: the marker counts only on the line right above its constant. Each gap is refused, and the refusal
        # says to put the marker right above. A marker right above its constant, with a note above the marker, passes beside it.
        gaps = {
            "comment between": VALUE_MARK + "# a note for the reader\n" + BRANCH_LINE,
            "blank line between": VALUE_MARK + "\n" + BRANCH_LINE,
            "marker at the end of the file": BRANCH_LINE + VALUE_MARK,
        }
        control = "# a note for the reader\n" + VALUE_MARK + BRANCH_LINE
        for kind, text in gaps.items():
            with self.subTest(kind=kind):
                head = {"hooks/copy_gap.py": text, "hooks/copy_marked.py": control}
                root, base_sha = make_repo("const-gap-" + kind.replace(" ", "-"), base={VALUE_HOME_PATH: VALUE_HOME}, head=head)
                rc, out = check_range(root, base_sha, kept={})
                self.assertEqual(rc, 1, out)
                self.assertEqual(refusals_of(out, "hooks/copy_marked.py:"), [], out)
                gap_rows = refusals_of(out, "hooks/copy_gap.py:")
                self.assertTrue(any("right above" in row for row in gap_rows), out)

    def test_marker_naming_a_json_or_a_test_file_as_the_home_says_what_a_home_must_be(self):
        # A home of a constant is a non-test Python file. A marker that names a JSON file or a test file is refused, and the
        # refusal says what a home must be, not that the named file no longer holds the value.
        base = {VALUE_HOME_PATH: VALUE_HOME, KEPT_FILE: '{"branch": "trunk-main"}\n', "lint/test_home.py": BRANCH_LINE}
        for kind, home in (("json home", KEPT_FILE), ("test file home", "lint/test_home.py")):
            with self.subTest(kind=kind):
                head = {"hooks/copy_home.py": "# copy-of: %s: keeps the branch name in step\n" % home + BRANCH_LINE}
                root, base_sha = make_repo("const-home-" + kind.replace(" ", "-"), base=base, head=head)
                rc, out = check_range(root, base_sha, kept={})
                self.assertEqual(rc, 1, out)
                home_rows = refusals_of(out, "hooks/copy_home.py:")
                self.assertEqual(len(home_rows), 1, out)
                self.assertNotIn("no longer holds", home_rows[0], out)
                self.assertIn("must be", home_rows[0], out)


class ValuesScanning(unittest.TestCase):
    """Behaviour 15: a comment opener, a lone apostrophe, `#` or `//` inside a string, and a string wrapped over lines are read right.
    A marker-shaped text inside a string is no marker."""

    def test_strings_with_comment_openers_and_quotes_are_read_right(self):
        special = "cpl#01 // cpl/*03 don't edit"  # the home's value; a copy under another name is refused as SPECIAL_TEXT
        root, base_sha = make_repo("values-special", base={VALUE_HOME_PATH: VALUE_HOME},
                                   head={"hooks/copy_special.py": "OTHER_TEXT = %r\n" % special})
        rc, out = check_range(root, base_sha, kept={})
        self.assertEqual(rc, 1, out)
        self.assertEqual(value_refusals(out), [value_line("hooks/copy_special.py", 1, "OTHER_TEXT", special, VALUE_HOME_PATH,
                                                          line_of(VALUE_HOME, "SPECIAL_TEXT = "), "SPECIAL_TEXT")], out)
        # A lone apostrophe in a comment above the copy is no marker, so the copy below is refused.
        root, base_sha = make_repo("apostrophe", base={VALUE_HOME_PATH: VALUE_HOME},
                                   head={"hooks/copy_apos.py": "# don't edit by hand: the copy is read\n" + BRANCH_LINE})
        rc, out = check_range(root, base_sha, kept={})
        self.assertEqual(rc, 1, out)
        self.assertEqual(value_refusals(out), [value_line("hooks/copy_apos.py", 2, "DEFAULT_BRANCH", "trunk-main", VALUE_HOME_PATH, 4)],
                         out)

    def test_string_wrapped_over_lines_is_read_as_one_value(self):
        wrapped = 'OTHER_TEXT = (\n    "cpl-long-part-one "\n    "cpl-long-part-two"\n)\n'
        root, base_sha = make_repo("wrapped", base={VALUE_HOME_PATH: VALUE_HOME}, head={"hooks/copy_wrapped.py": wrapped})
        rc, out = check_range(root, base_sha, kept={})
        self.assertEqual(rc, 1, out)
        self.assertEqual(value_refusals(out), [value_line("hooks/copy_wrapped.py", 1, "OTHER_TEXT", "cpl-long-part-one cpl-long-part-two",
                                                          VALUE_HOME_PATH, line_of(VALUE_HOME, "LONG_TEXT = "), "LONG_TEXT")], out)

    def test_marker_text_inside_a_string_is_no_marker(self):
        # The line above the copy is a string, not a comment, so it excuses nothing: the copy is refused as a same-name copy.
        head = {"hooks/copy_note.py": '"# copy-of: %s: the reason sits in a string"\n%s' % (VALUE_HOME_PATH, BRANCH_LINE)}
        root, base_sha = make_repo("marker-in-string", base={VALUE_HOME_PATH: VALUE_HOME}, head=head)
        rc, out = check_range(root, base_sha, kept={})
        self.assertEqual(rc, 1, out)
        self.assertEqual(value_refusals(out), [value_line("hooks/copy_note.py", 2, "DEFAULT_BRANCH", "trunk-main", VALUE_HOME_PATH,
                                                          line_of(VALUE_HOME, "DEFAULT_BRANCH = "))], out)


class ValuesTotals(unittest.TestCase):
    """Behaviour 12 and 13: `--all` ends with the values total, then the lists total, and exits 1 when either counts a refusal. A
    clean `--base` run prints both judged lines last. Each case passes `kept={}`, so the real JSON_KEPT table adds no row."""

    def test_all_counts_a_values_refusal_alone(self):
        root, _ = make_repo("totals-values", base={VALUE_HOME_PATH: BRANCH_LINE}, head={"hooks/copy_b.py": BRANCH_LINE})
        rc, out = run_check(root, "--all", kept={})
        self.assertEqual(rc, 1, out)
        self.assertEqual(value_refusals(out), [value_line("hooks/copy_b.py", 1, "DEFAULT_BRANCH", "trunk-main", VALUE_HOME_PATH, 1)],
                         out)
        self.assertEqual(out.strip().splitlines()[-2:], ["copied-values: total 1", "copied-lists: total 0"], out)

    def test_all_counts_a_lists_refusal_alone(self):
        base = {HOME: py_list("UV_FLAGS", TWENTY), "hooks/copy_flags.py": py_list("UV_FLAGS", TWELVE)}
        root, _ = make_repo("totals-lists", base=base)
        rc, out = run_check(root, "--all", kept={})
        self.assertEqual(rc, 1, out)
        self.assertEqual(out.strip().splitlines()[-2:], ["copied-values: total 0", "copied-lists: total 1"], out)

    def test_clean_base_run_ends_with_both_judged_lines(self):
        root, base_sha = make_repo("totals-clean", base={HOME: py_list("UV_FLAGS", TWENTY)},
                                   head={"lint/unrelated.py": "import os\n"})
        rc, out = check_range(root, base_sha, kept={})
        self.assertEqual(rc, 0, out)
        self.assertEqual(out.strip().splitlines()[-2:], ["copied-lists: judged 0 lists in 1 changed files, none copied",
                                                         "copied-values: judged 0 constants, none copied"], out)


class ScanAll(unittest.TestCase):
    """`scan_all(root)` gives the rows `--all` prints, for a caller that reads another repo. The rows of JSON_KEPT are this
    repo's own, so another repo's `.github/stamp.json` answers none of them."""

    READY_LIST = {".github/stamp.json": '{"merge": {"readyChecks": ["Unit tests"]}}\n'}

    def load(self):
        spec = importlib.util.spec_from_file_location("check_copied_lists_under_test", CHECK)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_scan_all_returns_the_rows_and_prints_none(self):
        root, _ = make_repo("scan-all", base={HOME: py_list("UV_FLAGS", TWELVE), "lint/zz_copy.py": py_list("UV_FLAGS", TWELVE)})
        scan = getattr(self.load(), "scan_all", None)
        self.assertIsNotNone(scan, "check_copied_lists has no scan_all")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rows = scan(root)
        self.assertEqual(out.getvalue(), "")
        self.assertIn("lint/zz_copy.py:1: copied-lists:", str(rows))
        # A child's row leaves out each argument vector (calls=False). A helper that joins its argument with `+` hands it
        # on, so the literal given to it is one. An argument added after the head by `extend` or `+=` is a list still.
        literal = py_list("cmd", TWELVE).split(" = ")[1].strip()
        for name, build, found in (("joined by +", 'cmd = args + ["-v"]', 0),
                                   ("added by extend", 'cmd = ["row-tool"]\n    cmd.extend(args)', 1),
                                   ("added by +=", 'cmd = ["row-tool"]\n    cmd += args', 1)):
            with self.subTest(name):
                text = ("import subprocess\n\n\ndef tool(args):\n    %s\n    subprocess.run(cmd)\n\n\n"
                        "def go():\n    tool(%s)\n" % (build, literal))
                root, _ = make_repo("helper-%s" % name.replace(" ", "-").replace("+", "plus").replace("=", "is"),
                                    base={"lint/one.py": text, "lint/two.py": text})
                rows = scan(root, calls=False)[0]
                self.assertEqual(len(rows), found, "%s: %r" % (name, rows))

    def test_all_on_another_repo_reads_no_row_of_this_one(self):
        root, _ = make_repo("other-stamp", base=self.READY_LIST)
        rc, out = run_check(root, "--all")
        self.assertEqual((rc, "JSON_KEPT" in out, last_line(out)), (0, False, "copied-lists: total 0"), out)

    def test_this_repo_still_refuses_its_own_row_whose_case_is_gone(self):
        module = self.load()
        key = ".github/stamp.json#merge.readyChecks"
        module.JSON_KEPT[key] = "lint/test_checks_step_scope.py::ReadyListMatchesCi.test_gone"
        rows, unknown = module.kept_rows(REPO)
        self.assertEqual((len(rows), unknown), (1, []), rows)
        self.assertIn(key, rows[0])

    def test_all_still_refuses_a_workflow_event_value_and_a_copy_in_a_fixtures_folder(self):
        # The child's probe leaves these out; the check this repo's own CI runs keeps them.
        event = 'MILESTONE_EVENT = "workflow_dispatch"\n'
        argv = 'CMD = ["ffmpeg", "-v", "error", "-i", "in.mp4", "-f", "rawvideo", "pipe:1"]\n'
        root, _ = make_repo("keeps-all", base={"server/a.py": event, HOME: py_list("UV_FLAGS", TWELVE), "server/run_a.py": argv},
                            head={"server/b.py": event, "server/fixtures/copy.py": py_list("UV_FLAGS", TWELVE),
                                  "server/run_b.py": argv})
        rc, out = run_check(root, "--all", kept={})
        self.assertEqual(rc, 1, out)
        self.assertIn("server/b.py:1: copied-values:", out)
        self.assertIn("server/fixtures/copy.py:1: copied-lists:", out)
        self.assertIn("server/run_b.py:1: copied-lists:", out)


if __name__ == "__main__":
    unittest.main()
