#!/usr/bin/env python3
"""Cases for lint/check_cut_lists.py: a list cut by hand, printed or joined into a message, fails the check.

Run: python3 lint/test_check_cut_lists.py -v

Exit codes: 0 no flag, 1 a flag, 2 a file that cannot be read. A flag prints `path:line: cause`.
Flags (only a slice from the start of a list is the cut: a plain upper bound, a name or an int, such as rows[:20]
or rows[:LIMIT], with no lower bound or step):
- its result is an argument of join() or print(), or it is the iterable of a for whose body prints;
- a string literal, not a docstring, holds a hand-written "and N more" (N a placeholder or a number).
Green: the helper (hooks/cut_list.py); a window (parts[1:3]), an end trim (ids[:-1]) or a computed bound; a slice
inside an f-string or a % format, which cuts one string; a slice that only feeds logic; a line whose real comment
says `# cut-ok: <reason>`. A marker with no reason is a flag. The check reads Python with ast, so a comment opener
inside a string is not a marker. merge/merge.py is EXEMPT: a folder walk skips it and prints `exempt:`, and a named file is still read.
"""
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)

CHECK = os.path.join(HERE, "check_cut_lists.py")
ROOT = os.path.dirname(HERE)
FOLDER = _test_temp.run_folder()


def check(source, name):
    """Run the check on `source` written as `name` in this run's folder: (exit code, output)."""
    path = os.path.join(FOLDER, name)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(source)
    proc = subprocess.run([sys.executable, CHECK, path], capture_output=True, text=True)
    return proc.returncode, proc.stdout + proc.stderr


class FlagTests(unittest.TestCase):
    """A cut list printed, joined or looped over by hand is red, and names its line."""

    def assertFlagged(self, source, line, name):
        rc, out = check(source, name)
        self.assertEqual(rc, 1, "a hand-cut list is not flagged: exit %d, output %r" % (rc, out))
        self.assertIn(":%d:" % line, out, "the flag does not name line %d: %r" % (line, out))

    def assertRows(self, rows, prefix):
        """Each (case, source, line) row is flagged on its line. A failed row names its case, so a red reads one cause."""
        for i, (case, source, line) in enumerate(rows):
            with self.subTest(case=case):
                self.assertFlagged(source, line, "%s_%02d.py" % (prefix, i))

    # A cut of a list, printed or joined by a text separator, reached by one of the ways the check follows a cut.
    JOIN_ROWS = [
        ("a slice joined by a text separator", 'rows = []\nprint(", ".join(rows[:20]))\n', 2),
        ("a cut through map(str, ...)", 'rows = []\nprint(", ".join(map(str, rows[:20])))\n', 2),
        ("a cut that its own function joins", 'def f(names):\n    top = names[:3]\n    print(", ".join(top))\n', 2),
        ("a cut through sorted()", 'rows = []\nprint(", ".join(sorted(rows[:20])))\n', 2),
        ("one assignment, then a join", 'rows = []\nshown = rows[:20]\nprint(", ".join(shown))\n', 2),
        ("an args.limit bound", 'rows = []\nprint(", ".join(rows[:args.limit]))\n', 2),
        ("an n + 1 bound", 'rows = []\nn = 2\nprint(", ".join(rows[:n + 1]))\n', 3),
        ("a join by the empty string", 'rows = []\nprint("".join(rows[:20]))\n', 2),
        ("a tuple assignment that keeps the cut in its second slot, then a join", 'rows = []\nhead, shown = 1, rows[:20]\nprint(", ".join(shown))\n', 2),
        ("a += that keeps the cut, then a join", 'rows = []\nout = []\nout += rows[:20]\nprint(", ".join(out))\n', 3),
        ("an extend that keeps the cut, then a join", 'rows = []\nout = []\nout.extend(rows[:20])\nprint(", ".join(out))\n', 3),
        ("a conditional branch of the cut, joined", 'rows = []\nn = 1\nprint(", ".join(rows[:5] if n else rows))\n', 3),
        ("a sum of the cut with a list of constants, joined", 'rows = []\nprint(", ".join(rows[:5] + ["..."]))\n', 2),
        ("a comprehension over the cut, joined by a text separator", 'words = []\nprint(", ".join(w[0] for w in words[:3]))\n', 2),
        ("a join by the empty string of lines that end in newlines", 'rows = []\nprint("".join(f"- {r}\\n" for r in rows[:5]))\n', 2),
        ("a name joined before a later rebinding", 'rows = []\nlines = rows[:20]\nprint(", ".join(lines))\nlines = []\n', 2),
        ("a name rebound from itself by a list comprehension, then joined", 'rows = []\nshown = rows[:5]\nshown = [str(r) for r in shown]\nprint(", ".join(shown))\n', 2),
        ("a name rebound from itself by sorted(), then joined", 'rows = []\nshown = rows[:5]\nshown = sorted(shown)\nprint(", ".join(shown))\n', 2),
        ("a name rebound from itself by list(map(str, ...)), then joined", 'rows = []\nshown = rows[:5]\nshown = list(map(str, shown))\nprint(", ".join(shown))\n', 2),
        ("a name rebound from itself by a newline join, then printed on the same line", 'out = []\nout = out[:5]; out = "\\n".join(out); print(out)\n', 2),
        ("a cut in one branch and the whole list in the other, then one join", 'rows = []\nn = 1\nif n:\n    shown = rows[:5]\nelse:\n    shown = rows\nprint(", ".join(shown))\n', 4),
        ("a join by the empty string of f-string pieces that end in a comma and a space", 'rows = []\nprint("".join(f"{r}, " for r in rows[:5]))\n', 2),
        ("a name rebound in one branch only, so the cut still reaches the join", 'rows = []\nn = 1\nshown = rows[:5]\nif n:\n    shown = []\nprint(", ".join(shown))\n', 3),
    ]

    # A hand-written count of the rows left out, in any of the forms the check reads.
    MORE_ROWS = [
        ("and %d more", 'n = 3\nout = "x and %d more" % n\n', 2),
        ("... %d more", 'n = 3\nout = "x ... %d more" % n\n', 2),
        ("+5 more", 'out = "x +5 more"\n', 1),
        ("+%d more", 'n = 3\nout = "x +%d more" % n\n', 2),
    ]

    # A cut loop body that prints, directly or through one assignment.
    LOOP_ROWS = [
        ("a for over a cut, printed", "lines = []\nfor line in lines[:10]:\n    print(line)\n", 2),
        ("one assignment, then a printed loop", "lines = []\nshown = lines[:10]\nfor line in shown:\n    print(line)\n", 2),
        ("a for over enumerate of a cut, printed", "lines = []\nfor i, line in enumerate(lines[:5]):\n    print(i, line)\n", 2),
        ("a for over sorted of a cut, printed", "lines = []\nfor line in sorted(lines[:5]):\n    print(line)\n", 2),
        ("a for over zip of a cut, printed", "lines = []\nnames = []\nfor line, name in zip(lines[:5], names):\n    print(line, name)\n", 3),
        ("one assignment, then enumerate, printed", "lines = []\nshown = lines[:5]\nfor i, line in enumerate(shown):\n    print(i, line)\n", 2),
        ("a tuple assignment that keeps the cut in its second slot, then a printed loop", "rows = []\nhead, shown = 1, rows[:20]\nfor line in shown:\n    print(line)\n", 2),
        ("a for over argv's first two, printed", "argv = []\nfor arg in argv[:2]:\n    print(arg)\n", 2),
        ("a for over argv's first two, printed through a name assigned from the item", "argv = []\nfor arg in argv[:2]:\n    line = arg.upper()\n    print(line)\n", 2),
    ]

    def test_cut_slice_printed_through_join_is_flagged(self):
        self.assertRows(self.JOIN_ROWS, "join")

    def test_hand_written_and_n_more_is_flagged(self):
        self.assertRows(self.MORE_ROWS, "more")

    def test_and_n_more_in_an_fstring_is_flagged(self):
        self.assertFlagged('items = []\nout = f"x and {len(items) - 5} more"\n', 2, "fstring_more.py")

    def test_cut_slice_joined_into_a_message_by_a_named_limit_is_flagged(self):
        self.assertFlagged('items = []\nmsg = "; ".join(items[:LIMIT])\n', 2, "named_limit.py")

    def test_for_loop_that_prints_a_cut_list_is_flagged(self):
        self.assertRows(self.LOOP_ROWS, "loop")

    def test_marker_inside_a_string_is_not_a_marker(self):
        # The comment opener sits inside a string, so the line has no comment and the cut is flagged.
        self.assertFlagged('rows = []\nprint(", ".join(rows[:20])); s = "# cut-ok: not a comment"\n', 2,
                           "marker_in_string.py")

    def test_lone_quote_in_a_comment_does_not_hide_a_flag(self):
        self.assertFlagged("rows = []\n# don't cut this here\nprint(\", \".join(rows[:20]))\n", 3, "lone_quote.py")

    def test_cut_ok_without_a_reason_is_flagged(self):
        self.assertFlagged('rows = []\nprint(", ".join(rows[:2]))  # cut-ok:\n', 2, "cut_ok_bare.py")


class GreenTests(unittest.TestCase):
    """The helper, a string cut, a slice that only feeds logic, a docstring, and a marked line pass."""

    def assertGreen(self, source, name):
        rc, out = check(source, name)
        self.assertEqual(rc, 0, "a green case is flagged: exit %d, output %r" % (rc, out))

    def test_helper_render_is_green(self):
        self.assertGreen('import cut_list\nrows = []\nprint(*cut_list.render(rows, 20), sep="\\n")\n',
                         "helper.py")

    def test_string_slice_inside_an_fstring_is_green(self):
        self.assertGreen('sha = "abc1234def"\nprint(f"commit {sha[:7]}")\n', "sha_fstring.py")

    def test_string_slice_inside_a_percent_format_is_green(self):
        self.assertGreen('sha = "abc1234def"\nmsg = "commit %s" % sha[:9]\n', "sha_percent.py")

    # A slice that reaches no text a reader sees: logic (a comparison, a sum, a loop over enumerate that prints nothing),
    # a join that fuses one piece of each item, a loop that prints a constant, a name rebound before its join, a use
    # before the cut, and a sum with a list that holds a cut. A module-level name that a def's parameter shares is a
    # different name: the def's join reads its own parameter.
    LOGIC_ROWS = [
        ("a comparison and a sum", 'rows = []\nif rows[:2] == ["a", "b"]:\n    total = sum(len(r) for r in rows[:3])\n'),
        ("enumerate of a cut in a loop that does not print", "rows = []\ntotal = 0\nfor i, r in enumerate(rows[:5]):\n    total += len(r) + i\n"),
        ("a module name a def's parameter shares, joined in the def", 'names = []\ntop = names[:3]\ndef f(top):\n    print(", ".join(top))\n'),
        ("a join that fuses one character of each kept letter", 'title = ""\nprint("".join(ch for ch in title[:40] if ch.isalnum()))\n'),
        ("a join that fuses the first letter of each of three words", 'words = []\nprint("".join(w[0] for w in words[:3]))\n'),
        ("a join by the empty string of a helper-built piece that is a line", 'def line(r):\n    return "- %s\\n" % r\nrows = []\nprint("".join(line(r) for r in rows[:5]))\n'),
        ("a loop over argv's first two that prints a constant", 'argv = []\nfor arg in argv[:2]:\n    print("item")\n'),
        ("a name rebound before the join", 'rows = []\nlines = rows[:20]\nlines = []\nprint(", ".join(lines))\n'),
        ("a straight-line rebind whose value reads other names, not the cut, ends the follow", 'rows = []\nshown = rows[:5]\nshown = [r for r in rows]\nprint(", ".join(shown))\n'),
        ("a use before the cut", 'rows = []\nprint(", ".join(shown))\nshown = rows[:20]\n'),
        ("a sum of a cut and a list that holds a cut, joined", 'a = []\nm = []\ni = 2\nprint(", ".join(a[:i] + [m[:i]]))\n'),
    ]

    def test_slice_that_reaches_no_text_is_green(self):
        for i, (case, source) in enumerate(self.LOGIC_ROWS):
            with self.subTest(case=case):
                self.assertGreen(source, "logic_%02d.py" % i)

    def test_docstring_that_names_the_and_n_more_text_is_green(self):
        self.assertGreen('"""Prints " and %d more" when a list is cut."""\n', "docstring.py")

    def test_cut_ok_with_a_reason_is_green(self):
        self.assertGreen('rows = []\nprint(", ".join(rows[:2]))  # cut-ok: the caller passes a fixed pair\n',
                         "cut_ok.py")

    def test_plain_print_with_no_slice_is_green(self):
        self.assertGreen('print("total: 3")\n', "plain.py")

    def test_window_slice_into_a_join_is_green(self):
        # A window (a lower bound) shows part of a structure, not the first of a list.
        self.assertGreen('parts = []\nprint(", ".join(parts[1:3]))\n', "window.py")

    def test_offset_window_into_a_join_is_green(self):
        self.assertGreen('tokens = []\ni = 0\nprint(", ".join(tokens[i:i + 4]))\n', "offset_window.py")

    def test_end_trim_into_a_join_is_green(self):
        # ids[:-1] drops the last item and keeps the rest, so the bound is a negative unary, not a name or a count.
        self.assertGreen('ids = []\nprint(", ".join(ids[:-1]))\n', "end_trim.py")

    def test_computed_bound_into_a_join_is_green(self):
        # The bound is a call, not a name or an int constant, so the slice is not a plain cut.
        self.assertGreen('items = []\nn = 2\nprint(", ".join(items[:max(0, n)]))\n', "computed_bound.py")

    # A join by a separator with no space and no newline, and not "", builds a path, an argv, a slug or a key.
    SEPARATOR_ROWS = [
        ("os.path.join", "import os\nrows = []\nprint(os.path.join(*rows[:20]))\n"),
        ("shlex.join", "import shlex\nrows = []\nprint(shlex.join(rows[:20]))\n"),
        ('"-".join', 'rows = []\nprint("-".join(rows[:20]))\n'),
        ('",".join', 'rows = []\nprint(",".join(rows[:20]))\n'),
    ]

    def test_join_by_a_separator_with_no_space_or_newline_is_green(self):
        for i, (case, source) in enumerate(self.SEPARATOR_ROWS):
            with self.subTest(case=case):
                self.assertGreen(source, "separator_%02d.py" % i)


CUT = 'rows = []\nprint(", ".join(rows[:20]))\n'


def walk(files, modes=None):
    """Write each {path: source} under a new folder of this run, set the mode of each path in `modes`, and run the check
    on that folder: (exit code, output, folder)."""
    root = tempfile.mkdtemp(dir=FOLDER)
    for rel, source in files.items():
        path = os.path.join(root, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(source)
    for rel, mode in (modes or {}).items():
        os.chmod(os.path.join(root, *rel.split("/")), mode)
    proc = subprocess.run([sys.executable, CHECK, root], capture_output=True, text=True)
    return proc.returncode, proc.stdout + proc.stderr, root


class TreeTests(unittest.TestCase):
    """A folder walk reads each Python file and each extensionless python script, in every folder but tests/, and skips
    a test_ file. Each green row sits in a tree with a control file that the walk does flag, so a green row proves the
    walk ran over its folder."""

    # (case, path in the tree, source, flagged line)
    FLAG_ROWS = [
        ("an extensionless python script in bin/", "bin/tool", "#!/usr/bin/env python3\n" + CUT, 3),
        ("a file in testing/", "testing/helper.py", CUT, 2),
    ]
    # (case, path in the tree, source): the walk does not read these
    GREEN_ROWS = [
        ("a file in tests/", "tests/helper.py", CUT),
        ("an extensionless shell script in bin/", "bin/run", "#!/bin/sh\n" + CUT),
    ]

    def test_a_walk_flags_each_python_file_it_reads(self):
        for case, rel, source, line in self.FLAG_ROWS:
            with self.subTest(case=case):
                rc, out, root = walk({rel: source})
                flagged = os.path.normpath(os.path.join(root, *rel.split("/")))
                self.assertEqual(rc, 1, "a walk does not flag a hand-cut list in %s: exit %d, output %r" % (rel, rc, out))
                self.assertIn("%s:%d:" % (flagged, line), out, "the flag does not name %s line %d: %r" % (rel, line, out))

    def test_a_walk_skips_a_tests_folder_and_a_shell_script(self):
        for case, rel, source in self.GREEN_ROWS:
            with self.subTest(case=case):
                control = "testing/control.py"
                rc, out, root = walk({rel: source, control: CUT})
                control_path = os.path.normpath(os.path.join(root, *control.split("/")))
                self.assertIn("%s:2:" % control_path, out,
                              "control: the walk did not flag %s, so the green row proves nothing: %r" % (control, out))
                target = os.path.normpath(os.path.join(root, *rel.split("/")))
                self.assertNotIn("%s:" % target, out, "a walk flags %s, which it should not read: %r" % (rel, out))


class ExemptTests(unittest.TestCase):
    """merge/merge.py is EXEMPT: a folder walk over merge/ skips it and prints `exempt:`, and a file named on the command
    line is still read. Both run the check on the repo's own merge folder, which the check reads and does not write."""

    def run_check(self, args):
        proc = subprocess.run([sys.executable, CHECK] + args, capture_output=True, text=True, cwd=ROOT)
        return proc.returncode, proc.stdout + proc.stderr

    def test_folder_walk_skips_the_exempt_file_and_says_so(self):
        rc, out = self.run_check(["merge"])
        self.assertIn("exempt: merge/merge.py (", out, "a folder walk does not say merge/merge.py is exempt: %r" % out)
        self.assertNotRegex(out, r"(^|\n)merge/merge\.py:\d+:", "a folder walk flags the exempt file merge/merge.py")

    def test_named_exempt_file_is_still_read(self):
        rc, out = self.run_check([os.path.join(ROOT, "merge", "merge.py")])
        self.assertEqual(rc, 1, "a named exempt file is not read to a flag: exit %d, output %r" % (rc, out[-300:]))
        self.assertRegex(out, r"merge\.py:\d+: ", "a named exempt file prints no flag line: %r" % out[-300:])


class ReadTests(unittest.TestCase):
    def test_unreadable_file_exits_two(self):
        """A file that cannot be read exits 2 and prints "cannot read": one that does not parse, and an extensionless
        python script in a folder that cannot open it (a walk reads a file with no extension to see whether it is python)."""
        rc, out = check("def broken(:\n", "unreadable.py")
        self.assertEqual(rc, 2, "a file that does not parse does not exit 2: exit %d, output %r" % (rc, out))
        self.assertIn("cannot read", out, "a file that does not parse prints no cannot read: %r" % out)
        self.assertIn("none (total: 0) in the files read; 1 could not be read", out,
                      "the total line does not count the files read: %r" % out)
        with self.subTest(case="an extensionless python script that cannot be opened"):
            if os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0):
                self.skipTest("chmod 0 does not stop a read on Windows or as root")
            rc, out, _ = walk({"bin/tool": "#!/usr/bin/env python3\n" + CUT}, modes={"bin/tool": 0})
            self.assertEqual(rc, 2, "an extensionless script that cannot be opened does not exit 2: exit %d, output %r"
                             % (rc, out))
            self.assertIn("cannot read", out, "an extensionless script that cannot be opened prints no cannot read: %r"
                          % out)


if __name__ == "__main__":
    unittest.main()
