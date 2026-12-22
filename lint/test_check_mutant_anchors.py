#!/usr/bin/env python3
"""Cases for lint/check_mutant_anchors.py. Standard library only.

    python3 lint/test_check_mutant_anchors.py

findings(mutations, targets, hooks) gives one `FAIL ...` line per mutant whose anchor is stale, ambiguous or aimed at an unknown
target. Each case builds its own guard folder, target file and table in a run folder, so no case reads the real hooks/ tree. The
real table is checked by the census step itself. MUTANT_ANCHORS_UNDER_TEST overrides the module path, for a mutant copy.

The sweep table, MUTATIONS of janitor/mutate_sweep.py, is read through main(). Each sweep case patches that table and the map of its
target files, and empties the guard table, so only the sweep rows of the case are judged.

Each fail case also holds a clean mutant in the same table, and checks that the clean one is absent before it checks the bad line,
so a line that names the wrong mutant cannot pass.
"""
import contextlib
import importlib.util
import io
import itertools
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)
sys.path.insert(0, os.path.join(HERE, "..", "janitor"))
import mutate_sweep  # noqa: E402  the sweep MUTATIONS table and SOURCES (target name -> file); each sweep case patches them

MODULE = os.environ.get("MUTANT_ANCHORS_UNDER_TEST") or os.path.join(HERE, "check_mutant_anchors.py")
REQUIRED = "a case name"  # the census reads only the anchor, so the required field is any text
FULL_SIZE = 1000  # about the size of the real mutant table, so the loop runs over a table of that length
RUN_FOLDER = None  # made in setUpModule, so an import leaks no folder

# A guard module holds the anchors that the anchor-quote, comment-opener and line-break cases read. `dup` appears twice on purpose.
GUARD_TEXT = (
    "def decide(x):\n"
    "    return x > 1\n"
    'url = "http://x // y"\n'
    "note = \"don't\"\n"
    'label = "# not a comment"\n'
    'block = """\n'
    "first\n"
    "second\n"
    '"""\n'
    "dup = 0\n"
    "dup = 0\n"
)
GUARD_B_SHARED = "SHARED_RULE = 'sibling'\n"  # a guard module beside guard.py, read by guard-family targets only
WATCH_TEXT = "WATCH_LIMIT = 5\nlabel = 'x'\nother = 'x'\n"  # `= 'x'` occurs twice

# A sweep target file. `suffix = 'a'` occurs twice on purpose; the two lines together occur once.
SWEEP_TEXT = (
    "def unlock(stale):\n"
    "    return not stale\n"
    "suffix = 'a'\n"
    "suffix = 'a'\n"
)
CLEAN_OLD = "return not stale"  # once in SWEEP_TEXT
STALE_OLD = "return never_written()"  # in no sweep target file
DOUBLED_OLD = "suffix = 'a'"  # twice in SWEEP_TEXT
WIDENED_OLD = "suffix = 'a'\nsuffix = 'a'"  # once in SWEEP_TEXT: the form a guard mutant takes to be found once
TABLE_FILE = "janitor/mutate_sweep.py"  # the file a sweep finding names: the table the row sits in
CLEAN_LABEL = "sweep clean: anchor present once"
STALE_LABEL = "sweep stale: anchor removed by a merge"
DOUBLED_LABEL = "sweep doubled: anchor in two places"
WIDENED_LABEL = "sweep widened: anchor spans both lines, present once"
SWAP_A_LABEL = "sweep swap A: fixture-only row"
SWAP_B_LABEL = "sweep swap B: fixture-only row"
UNKNOWN_TARGET = "nosuch"  # a sweep row's target that SOURCES does not hold
UNKNOWN_LABEL = "sweep unknown target: names no source"
CLEAN_THREE_LABEL = "sweep clean three: def line present once"
MALFORMED_SWEEP_LABEL = "sweep malformed: two fields"
UNLABELLED_INDEX = 1  # the 0-based index of the empty row in its sweep table
MALFORMED_GUARD_LABEL = "guard malformed: two fields"
GUARD_TABLE_FILE = "hooks/mutate_guard.py"  # the file a guard finding names: the table the row sits in
NO_CASE = "no such case 7c1e"  # a required case name that no suite of the fixture holds
NO_CASE_LABEL = "guard no case: named case removed"
NO_CASE_SWEEP_LABEL = "sweep no case: named case removed"
UNREADABLE_LABEL = "guard unparsable suite: row names a case"
READABLE_LABEL = "guard readable suite beside it: named case absent"


def sweep_row(label, old, target="sweep", required=REQUIRED):
    """One row of a sweep table, in mutate_sweep.mutation_parts' order: (label, target, old, new, required)."""
    return (label, target, old, "", required)


def setUpModule():
    global RUN_FOLDER
    RUN_FOLDER = _test_temp.run_folder()


def tearDownModule():
    shutil.rmtree(RUN_FOLDER, ignore_errors=True)  # test-temp-standard: teardown removes the run folder


def load_module(path):
    spec = importlib.util.spec_from_file_location("check_mutant_anchors", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


census = load_module(MODULE)


def mutant(label, old, target="guard", required=REQUIRED):
    return (label, old, "", target, required)


class CensusFindings(unittest.TestCase):
    def setUp(self):
        self.tree = tempfile.mkdtemp(prefix="mac_", dir=RUN_FOLDER)
        self.addCleanup(shutil.rmtree, self.tree, True)
        self.serial = itertools.count()  # numbers each suite a case writes, so no two cases share a suite path (the census caches by path)
        self.hooks = os.path.join(self.tree, "hooks")
        self.guard = self.put("hooks/guard.py", GUARD_TEXT)
        self.watch = self.put("hooks/config_watch.py", WATCH_TEXT)
        # The one suite every target's required case names are read from: it holds REQUIRED and no other name. Each suite path is
        # absolute, so a reader that joins it to a folder still reads this file.
        self.suite = self.put("suites/case_names.py", "CASE = 'a case name'\n")
        self.targets = {
            "guard": (self.guard, self.suite, None, None),
            "audit": (self.guard, self.suite, None, None),
            "watch": (self.watch, self.suite, None, None),
            "plain": (self.guard, self.suite, None, None),  # a non-guard-family target: a guard row named here reads this file alone
        }
        # The guard table is empty and the sweep table holds no row unless a case sets one, so no case reads the real tables.
        self.sweep_file = self.put("janitor/sweep.py", SWEEP_TEXT)
        for patcher in (mock.patch.object(census.mutate_guard, "MUTATIONS", []),
                        mock.patch.object(mutate_sweep, "MUTATIONS", []),
                        mock.patch.object(mutate_sweep, "SOURCES", dict(mutate_sweep.SOURCES, sweep=self.sweep_file)),
                        mock.patch.object(mutate_sweep, "SUITE_FOR_TARGET",
                                          dict(mutate_sweep.SUITE_FOR_TARGET, sweep=self.suite))):
            patcher.start()
            self.addCleanup(patcher.stop)

    def run_main(self, sweep_rows, guard_rows=()):
        """The census's main() with `sweep_rows` as the sweep table and `guard_rows` as the guard table -> (exit code, stdout).
        Guard rows are judged against this case's own targets, so no row reads the real hooks/ tree. A census that raises fails
        the case by assert, naming the exception, so a crash is never the red."""
        out = io.StringIO()
        with mock.patch.object(mutate_sweep, "MUTATIONS", sweep_rows), \
                mock.patch.object(census.mutate_guard, "MUTATIONS", list(guard_rows)), \
                mock.patch.object(census.mutate_guard, "TARGETS", self.targets), \
                contextlib.redirect_stdout(out):
            try:
                code = census.main()
            except Exception as error:
                self.fail("census raised %s (%s) instead of printing its FAIL lines" % (type(error).__name__, error))
        return code, out.getvalue()

    def lines_naming(self, out, label):
        return [line for line in out.splitlines() if label in line]

    def put(self, rel, text):
        path = os.path.join(self.tree, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        return path

    def findings(self, table):
        return census.findings(table, self.targets, self.hooks)

    def case_reads(self, suite_text, required):
        """-> 'held', 'absent' or 'unread': how the census reads the case name `required` in a suite holding `suite_text`. A row whose
        anchor is the guard's `return x > 1` reaches the case check through findings(), so the reader is the census's own."""
        path = self.put("suites/read_%d.py" % next(self.serial), suite_text)
        self.targets["plain"] = (self.guard, path, None, None)
        unread = set()
        lines = census.findings([mutant("scan probe", "return x > 1", "plain", required)], self.targets, self.hooks, unread)
        if path in unread:
            return "unread"
        return "absent" if any("no case named" in line for line in lines) else "held"

    def test_an_empty_table_has_no_findings(self):
        self.assertEqual(self.findings([]), [])

    def test_a_full_size_table_of_once_anchored_mutants_has_no_findings(self):
        self.put("hooks/guard.py", GUARD_TEXT + "".join("marker_%d = %d\n" % (i, i) for i in range(FULL_SIZE)))
        table = [mutant("marker %d" % i, "marker_%d = %d\n" % (i, i)) for i in range(FULL_SIZE)]
        self.assertEqual(self.findings(table), [])

    def test_an_anchor_present_once_passes_in_guard_and_watch(self):
        table = [mutant("guard: anchor present once", "return x > 1"),
                 mutant("watch: anchor present once", "WATCH_LIMIT = 5", "watch")]
        self.assertEqual(self.findings(table), [])

    def test_an_anchor_with_comment_openers_quotes_and_a_line_break_is_found_once(self):
        anchors = [
            'url = "http://x // y"',
            "note = \"don't\"",
            'label = "# not a comment"',
            'block = """\nfirst\nsecond\n"""',
        ]
        for old in anchors:
            with self.subTest(anchor=old):
                self.assertEqual(self.findings([mutant("guard: %s" % old, old)]), [])

    def test_a_guard_anchor_gone_fails_naming_the_mutant_and_its_folder(self):
        table = [mutant("guard clean: anchor present once", "return x > 1"),
                 mutant("guard gone: anchor removed by a merge", "return x < 9")]
        lines = self.findings(table)
        self.assertFalse(any("guard clean" in line for line in lines), "a clean mutant is reported: %r" % lines)
        self.assertEqual(len(lines), 1, "want one finding, got %r" % lines)
        self.assertTrue(lines[0].startswith("FAIL stale anchor"), lines[0])
        self.assertIn("guard gone: anchor removed by a merge", lines[0])
        self.assertIn(self.hooks, lines[0])

    def test_a_watch_anchor_gone_fails_naming_the_mutant_and_its_file(self):
        table = [mutant("watch clean: anchor present once", "WATCH_LIMIT = 5", "watch"),
                 mutant("watch gone: anchor removed by a merge", "WATCH_LIMIT = 9", "watch")]
        lines = self.findings(table)
        self.assertFalse(any("watch clean" in line for line in lines), "a clean mutant is reported: %r" % lines)
        self.assertEqual(len(lines), 1, "want one finding, got %r" % lines)
        self.assertTrue(lines[0].startswith("FAIL stale anchor, text found 0 times"), lines[0])
        self.assertIn("watch gone: anchor removed by a merge", lines[0])
        self.assertIn(self.watch, lines[0])

    def test_a_guard_anchor_twice_in_one_module_fails_as_ambiguous(self):
        table = [mutant("guard clean: anchor present once", "return x > 1"),
                 mutant("guard twice: anchor in two places", "dup = 0")]
        lines = self.findings(table)
        self.assertFalse(any("guard clean" in line for line in lines), "a clean mutant is reported: %r" % lines)
        self.assertEqual(len(lines), 1, "want one finding, got %r" % lines)
        self.assertTrue(lines[0].startswith("FAIL ambiguous anchor"), lines[0])
        self.assertIn("matches 2 times", lines[0])
        self.assertIn("guard twice: anchor in two places", lines[0])

    def test_a_guard_anchor_once_in_each_of_two_modules_fails_as_ambiguous(self):
        self.put("hooks/guard_b.py", "return x > 1\n")
        table = [mutant("guard clean: anchor present once", "url = \"http://x // y\""),
                 mutant("guard two modules: anchor in guard.py and guard_b.py", "return x > 1")]
        lines = self.findings(table)
        self.assertFalse(any("guard clean" in line for line in lines), "a clean mutant is reported: %r" % lines)
        self.assertEqual(len(lines), 1, "want one finding, got %r" % lines)
        self.assertTrue(lines[0].startswith("FAIL ambiguous anchor"), lines[0])
        self.assertIn("guard_b.py", lines[0])
        self.assertIn("guard two modules: anchor in guard.py and guard_b.py", lines[0])

    def test_a_watch_anchor_twice_in_its_file_fails_naming_the_count(self):
        table = [mutant("watch clean: anchor present once", "WATCH_LIMIT = 5", "watch"),
                 mutant("watch twice: anchor in two places", "= 'x'", "watch")]
        lines = self.findings(table)
        self.assertFalse(any("watch clean" in line for line in lines), "a clean mutant is reported: %r" % lines)
        self.assertEqual(len(lines), 1, "want one finding, got %r" % lines)
        self.assertTrue(lines[0].startswith("FAIL ambiguous anchor, text found 2 times"), lines[0])
        self.assertIn(self.watch, lines[0])
        self.assertIn("watch twice: anchor in two places", lines[0])

    def test_a_guard_family_anchor_in_a_sibling_guard_module_passes(self):
        self.put("hooks/guard_b.py", GUARD_B_SHARED)
        table = [mutant("guard sibling: anchor in guard_b.py only", "SHARED_RULE = 'sibling'", "guard"),
                 mutant("audit sibling: anchor in guard_b.py only", "SHARED_RULE = 'sibling'", "audit")]
        self.assertEqual(self.findings(table), [])

    def test_a_watch_anchor_in_a_sibling_module_is_stale(self):
        self.put("hooks/guard_b.py", GUARD_B_SHARED)
        table = [mutant("watch clean: anchor present once", "WATCH_LIMIT = 5", "watch"),
                 mutant("watch sibling: anchor in guard_b.py only", "SHARED_RULE = 'sibling'", "watch")]
        lines = self.findings(table)
        self.assertFalse(any("watch clean" in line for line in lines), "a clean mutant is reported: %r" % lines)
        self.assertEqual(len(lines), 1, "want one finding, got %r" % lines)
        self.assertTrue(lines[0].startswith("FAIL stale anchor, text found 0 times"), lines[0])
        self.assertIn(self.watch, lines[0])

    def test_an_unknown_target_fails_naming_the_target(self):
        table = [mutant("guard clean: anchor present once", "return x > 1"),
                 mutant("unknown target: names a target no table holds", "return x > 1", "nosuch")]
        lines = self.findings(table)
        self.assertFalse(any("guard clean" in line for line in lines), "a clean mutant is reported: %r" % lines)
        self.assertEqual(len(lines), 1, "want one finding, got %r" % lines)
        self.assertTrue(lines[0].startswith("FAIL unknown mutation target 'nosuch'"), lines[0])
        self.assertIn("unknown target: names a target no table holds", lines[0])

    def test_a_guard_row_whose_named_case_no_suite_holds_fails_naming_the_mutant(self):
        # The anchor sits once in the guard module, so the one finding can only be the case name the row names.
        table = [mutant("guard clean: case name present", "return x > 1"),
                 mutant(NO_CASE_LABEL, 'url = "http://x // y"', required=NO_CASE)]
        lines = self.findings(table)
        self.assertFalse(any("guard clean" in line for line in lines), "a clean mutant is reported: %r" % lines)
        self.assertEqual(len(lines), 1, "want one finding for the row whose named case is gone, got %r" % lines)
        self.assertTrue(lines[0].startswith("FAIL "), lines[0])
        self.assertIn(NO_CASE_LABEL, lines[0])

    def test_a_sweep_row_whose_anchor_matches_nothing_fails_naming_its_label_and_the_table(self):
        self.assertEqual(SWEEP_TEXT.count(STALE_OLD), 0, "fixture: the stale anchor must be absent from the sweep file")
        code, out = self.run_main([sweep_row(CLEAN_LABEL, CLEAN_OLD), sweep_row(STALE_LABEL, STALE_OLD)])
        self.assertEqual(self.lines_naming(out, CLEAN_LABEL), [], "a clean sweep row is reported: %s" % out)
        lines = self.lines_naming(out, STALE_LABEL)
        self.assertEqual(len(lines), 1, "want one finding for the stale sweep row, got:\n%s" % out)
        self.assertIn("stale", lines[0], lines[0])
        self.assertIn(TABLE_FILE, lines[0], lines[0])
        self.assertEqual(code, 1, out)

    def test_b_sweep_row_whose_anchor_matches_twice_fails_as_ambiguous(self):
        self.assertEqual(SWEEP_TEXT.count(DOUBLED_OLD), 2, "fixture: the doubled anchor must sit twice in the sweep file")
        code, out = self.run_main([sweep_row(CLEAN_LABEL, CLEAN_OLD), sweep_row(DOUBLED_LABEL, DOUBLED_OLD)])
        self.assertEqual(self.lines_naming(out, CLEAN_LABEL), [], "a clean sweep row is reported: %s" % out)
        lines = self.lines_naming(out, DOUBLED_LABEL)
        self.assertEqual(len(lines), 1, "want one finding for the doubled sweep row, got:\n%s" % out)
        self.assertIn("ambiguous", lines[0], lines[0])
        self.assertIn(TABLE_FILE, lines[0], lines[0])
        self.assertEqual(code, 1, out)

    def test_b_control_a_sweep_anchor_widened_to_one_match_has_no_finding(self):
        self.assertEqual(SWEEP_TEXT.count(WIDENED_OLD), 1, "fixture: the widened anchor must sit once in the sweep file")
        code, out = self.run_main([sweep_row(WIDENED_LABEL, WIDENED_OLD)])
        self.assertEqual([line for line in out.splitlines() if line.startswith("FAIL")], [], out)
        self.assertEqual(code, 0, out)

    def test_c_the_census_reads_the_sweep_table_it_is_given_not_a_copy_of_its_labels(self):
        code_a, out_a = self.run_main([sweep_row(SWAP_A_LABEL, STALE_OLD)])
        lines_a = self.lines_naming(out_a, SWAP_A_LABEL)
        self.assertEqual(len(lines_a), 1, "table A's row gives no finding: %s" % out_a)
        self.assertIn(TABLE_FILE, lines_a[0], lines_a[0])
        code_b, out_b = self.run_main([sweep_row(SWAP_B_LABEL, STALE_OLD)])
        self.assertEqual(self.lines_naming(out_b, SWAP_A_LABEL), [], "table A's label survives the swap to table B: %s" % out_b)
        self.assertEqual(len(self.lines_naming(out_b, SWAP_B_LABEL)), 1, "table B's row gives no finding: %s" % out_b)

    def test_sweep_control_an_empty_sweep_table_has_no_findings(self):
        code, out = self.run_main([])
        self.assertEqual([line for line in out.splitlines() if line.startswith("FAIL")], [], out)
        self.assertEqual(code, 0, out)

    def test_sweep_control_a_full_size_table_of_once_anchored_rows_has_no_findings(self):
        self.put("janitor/sweep.py", SWEEP_TEXT + "".join("sweep_marker_%d = %d\n" % (i, i) for i in range(FULL_SIZE)))
        rows = [sweep_row("sweep marker %d" % i, "sweep_marker_%d = %d\n" % (i, i)) for i in range(FULL_SIZE)]
        code, out = self.run_main(rows)
        self.assertEqual([line for line in out.splitlines() if line.startswith("FAIL")], [], out)
        self.assertEqual(code, 0, out)

    def test_an_unknown_sweep_target_fails_with_the_unknown_target_line(self):
        code, out = self.run_main([sweep_row(CLEAN_LABEL, CLEAN_OLD), sweep_row(UNKNOWN_LABEL, CLEAN_OLD, UNKNOWN_TARGET)])
        self.assertEqual(self.lines_naming(out, CLEAN_LABEL), [], "a clean sweep row is reported: %s" % out)
        want = "FAIL unknown mutation target 'nosuch' in %s: %s" % (TABLE_FILE, UNKNOWN_LABEL)
        self.assertEqual(self.lines_naming(out, UNKNOWN_LABEL), [want], out)
        self.assertEqual(code, 1, out)

    def test_a_sweep_row_whose_named_case_no_suite_holds_fails_naming_its_label_and_the_table(self):
        code, out = self.run_main([sweep_row(CLEAN_LABEL, CLEAN_OLD),
                                   sweep_row(NO_CASE_SWEEP_LABEL, "def unlock(stale):", required=NO_CASE)])
        self.assertEqual(self.lines_naming(out, CLEAN_LABEL), [], "a clean sweep row is reported: %s" % out)
        lines = self.lines_naming(out, NO_CASE_SWEEP_LABEL)
        self.assertEqual(len(lines), 1, "want one finding for the sweep row whose named case is gone, got:\n%s" % out)
        self.assertTrue(lines[0].startswith("FAIL "), lines[0])
        self.assertIn(TABLE_FILE, lines[0], lines[0])
        self.assertEqual(code, 1, out)

    def test_the_pass_line_counts_the_guard_rows_and_the_sweep_rows(self):
        guard_rows = [mutant("guard clean: anchor present once", "return x > 1", "plain"),
                      mutant("guard clean two: anchor present once", 'url = "http://x // y"', "plain")]
        sweep_rows = [sweep_row(CLEAN_LABEL, CLEAN_OLD), sweep_row(WIDENED_LABEL, WIDENED_OLD),
                      sweep_row(CLEAN_THREE_LABEL, "def unlock(stale):")]
        code, out = self.run_main(sweep_rows, guard_rows)
        self.assertEqual([line for line in out.splitlines() if line.startswith("FAIL")], [], out)
        self.assertEqual(code, 0, out)
        self.assertIn("PASS mutant anchor census: 5 mutants", out.splitlines(), out)

    def test_a_malformed_sweep_row_fails_naming_its_label_and_the_table_with_no_traceback(self):
        code, out = self.run_main([sweep_row(CLEAN_LABEL, CLEAN_OLD), (MALFORMED_SWEEP_LABEL, "sweep")])
        self.assertEqual(self.lines_naming(out, CLEAN_LABEL), [], "a clean sweep row is reported: %s" % out)
        lines = self.lines_naming(out, MALFORMED_SWEEP_LABEL)
        self.assertEqual(len(lines), 1, "want one FAIL line for the malformed sweep row, got:\n%s" % out)
        self.assertTrue(lines[0].startswith("FAIL "), lines[0])
        self.assertIn(TABLE_FILE, lines[0], lines[0])
        self.assertNotIn("Traceback", out, out)
        self.assertEqual(code, 1, out)

    def test_a_sweep_row_with_no_label_fails_naming_its_row_index(self):
        code, out = self.run_main([sweep_row(CLEAN_LABEL, CLEAN_OLD), ()])
        self.assertEqual(self.lines_naming(out, CLEAN_LABEL), [], "a clean sweep row is reported: %s" % out)
        fails = [line for line in out.splitlines() if line.startswith("FAIL")]
        self.assertEqual(len(fails), 1, "want one FAIL line for the unlabelled sweep row, got:\n%s" % out)
        self.assertIn("row %d" % UNLABELLED_INDEX, fails[0], fails[0])
        self.assertIn(TABLE_FILE, fails[0], fails[0])
        self.assertNotIn("Traceback", out, out)
        self.assertEqual(code, 1, out)

    def test_a_malformed_guard_row_fails_naming_its_label_and_the_table_with_no_traceback(self):
        guard_rows = [mutant("guard clean: anchor present once", "return x > 1", "plain"), (MALFORMED_GUARD_LABEL, "return x > 1")]
        code, out = self.run_main([], guard_rows)
        self.assertEqual(self.lines_naming(out, "guard clean"), [], "a clean guard row is reported: %s" % out)
        lines = self.lines_naming(out, MALFORMED_GUARD_LABEL)
        self.assertEqual(len(lines), 1, "want one FAIL line for the malformed guard row, got:\n%s" % out)
        self.assertTrue(lines[0].startswith("FAIL "), lines[0])
        self.assertIn(GUARD_TABLE_FILE, lines[0], lines[0])
        self.assertNotIn("Traceback", out, out)
        self.assertEqual(code, 1, out)

    def test_a_failing_run_closes_with_the_bad_count_and_the_total_mutants(self):
        guard_rows = [mutant("guard clean: anchor present once", "return x > 1", "plain"), (MALFORMED_GUARD_LABEL, "return x > 1")]
        sweep_rows = [sweep_row(CLEAN_LABEL, CLEAN_OLD), sweep_row(CLEAN_THREE_LABEL, "def unlock(stale):"),
                      sweep_row(STALE_LABEL, STALE_OLD)]
        code, out = self.run_main(sweep_rows, guard_rows)
        self.assertEqual(out.splitlines()[-1:], ["mutant anchor census failed: 2 of 5 mutants have a bad row or anchor"], out)
        self.assertEqual(code, 1, out)

    def test_an_unparsable_suite_prints_unknown_and_checks_no_row_of_it(self):
        # The run goes on past the unreadable suite: the row of a readable suite beside it still prints its FAIL.
        broken = self.put("suites/broken.py", "def broken(:\n")
        self.targets["plain"] = (self.guard, broken, None, None)  # a non-guard target reads its anchor in its own file, not the real hooks
        code, out = self.run_main([], [mutant(UNREADABLE_LABEL, "return x > 1", "plain", required="a case name"),
                                       mutant(READABLE_LABEL, "WATCH_LIMIT = 5", "watch", required=NO_CASE)])
        self.assertNotIn("Traceback", out, out)
        self.assertIn("UNKNOWN case names not checked, suite cannot be read: %s" % broken, out.splitlines(), out)
        self.assertEqual(self.lines_naming(out, UNREADABLE_LABEL), [], "a row of an unreadable suite is checked: %s" % out)
        self.assertEqual(len(self.lines_naming(out, READABLE_LABEL)), 1, "the row of a readable suite lost its FAIL: %s" % out)
        self.assertEqual(code, 1, out)

    def test_an_unreadable_suite_never_prints_the_pass_line(self):
        # The module docstring: a suite that cannot be read leaves its rows unchecked and the run never reads clean.
        missing = os.path.join(self.tree, "suites", "absent.py")
        for kind, path in (("missing", missing), ("unparsable", self.put("suites/broken.py", "def broken(:\n"))):
            with self.subTest(suite=kind):
                self.targets["plain"] = (self.guard, path, None, None)
                code, out = self.run_main([], [mutant(UNREADABLE_LABEL, "return x > 1", "plain", required="a case name")])
                self.assertNotIn("PASS mutant anchor census", out, "a suite that cannot be read prints a clean read: %s" % out)

    def test_an_unread_suite_with_no_bad_row_exits_two_as_unknown(self):
        # UNKNOWN exits 2, as the other lint checks read it: a run whose only fault is an unread suite is not clean and not failed.
        missing = os.path.join(self.tree, "suites", "absent.py")
        self.targets["plain"] = (self.guard, missing, None, None)
        code, out = self.run_main([], [mutant(UNREADABLE_LABEL, "return x > 1", "plain", required="a case name")])
        self.assertEqual(code, 2, "an unread suite with no bad row must exit 2 as UNKNOWN: %s" % out)

    def test_a_name_in_a_hash_comment_is_no_case(self):
        self.assertEqual(self.case_reads("# 'a case name'\nCASE = 1\n", REQUIRED), "absent")

    def test_a_hash_inside_a_string_is_text_and_its_name_is_a_case(self):
        self.assertEqual(self.case_reads('CASE = "# a case name"\n', "# a case name"), "held")

    def test_a_name_holding_a_lone_quote_is_a_case(self):
        self.assertEqual(self.case_reads("NOTE = \"don't\"\nCASE = \"don't push\"\n", "don't push"), "held")

    def test_a_name_on_a_line_of_a_multi_line_string_is_a_case(self):
        self.assertEqual(self.case_reads('CASE = """first\nsecond\n"""\n', "second"), "held")

    def test_a_percent_template_names_each_string_its_slot_takes(self):
        suite = 'WORDS = ("fast", "slow")\nPUSH = "push to: %s" % word\n'
        self.assertEqual(self.case_reads(suite, "push to: fast"), "held")
        self.assertEqual(self.case_reads(suite, "push to: nope"), "absent")

    def test_an_fstring_names_each_string_its_slot_takes(self):
        suite = 'WORDS = ("fast", "slow")\nPUSH = f"push to: {word}"\n'
        self.assertEqual(self.case_reads(suite, "push to: fast"), "held")
        self.assertEqual(self.case_reads(suite, "push to: nope"), "absent")

    def test_a_plus_chain_names_each_string_its_slot_takes(self):
        suite = 'WORDS = ("fast", "slow")\nPUSH = "push to: " + word\n'
        self.assertEqual(self.case_reads(suite, "push to: fast"), "held")
        self.assertEqual(self.case_reads(suite, "push to: nope"), "absent")

    # Limits, pinned as read today. A slot's text that no suite string holds is read by its 3-character slices, so a name
    # built from slices of other strings counts as held.
    def test_limit_a_middle_slot_is_read_by_the_slices_of_a_suite_string(self):
        suite = 'WORDS = ("fast", "sloth")\nPUSH = "push to: %s, done" % word\n'
        self.assertEqual(self.case_reads(suite, "push to: slot, done"), "held")
        self.assertEqual(self.case_reads(suite, "push to: nope, done"), "absent")

    def test_limit_a_trailing_slot_is_read_by_the_slices_of_a_suite_string(self):
        suite = 'WORDS = ("fast", "sloth")\nPUSH = "push to: %s" % word\n'
        self.assertEqual(self.case_reads(suite, "push to: slot"), "held")
        self.assertEqual(self.case_reads(suite, "push to: nope"), "absent")

    def test_limit_a_name_only_a_module_docstring_holds_is_held(self):
        # A docstring is a string constant of the suite, so its text counts here. lint/test_rule_audit.py holds a docstring-only name red.
        self.assertEqual(self.case_reads('"""a case name"""\nCASE = 1\n', REQUIRED), "held")


FOLDER_SUITE = "CASE = %r\n" % REQUIRED  # the one line a folder case's copy adds to hooks/test_guard.py: the name a probe row requires


def probe_rows(label, old, required=REQUIRED):
    """A folder file of one row, in the table's shape, whose anchor is `old`, whose target is a guard module and whose required case
    name is `required`."""
    return "ROWS = [\n    (%r, %r, 'x', 'guard', %r),\n]\n" % (label, old, required)


class FolderRowsAreCensused(unittest.TestCase):
    """The census reads the list the harness runs, folder rows included. Each case runs the real census script in a copy of
    the tree, under the run folder, with one probe file in hooks/mutants/. The copy holds hooks/, janitor/ and testing/ flat,
    and their test files only with suite=True. The census imports janitor/mutate_sweep.py, so the copy needs janitor/."""

    def tree(self, name, suite=False):
        """A copy of the census and its folders. `suite` also copies the suites the census reads, so the copy reads clean: the test
        files of each folder, the guard sections in tests/guard/, and REQUIRED held in hooks/test_guard.py. Without it the copy has no
        test files, so a row whose suite it lacks reads UNKNOWN and no case name is checked."""
        root = os.path.join(RUN_FOLDER, name)
        os.makedirs(os.path.join(root, "lint"))
        shutil.copyfile(os.path.join(os.path.dirname(HERE), "lint", "check_mutant_anchors.py"),
                        os.path.join(root, "lint", "check_mutant_anchors.py"))
        repo = os.path.dirname(HERE)
        shutil.copyfile(os.path.join(repo, "lint", "rule_audit.py"), os.path.join(root, "lint", "rule_audit.py"))  # suite_files imports it
        for folder in ("hooks", "janitor", "testing"):
            dest = os.path.join(root, folder)
            os.makedirs(dest)
            for entry in os.listdir(os.path.join(repo, folder)):
                source = os.path.join(repo, folder, entry)
                if entry.endswith(".py") and os.path.isfile(source) and (suite or not entry.startswith("test_")):
                    shutil.copyfile(source, os.path.join(dest, entry))
        os.makedirs(os.path.join(root, "bin"))
        shutil.copyfile(os.path.join(repo, "bin", "sim-lease"), os.path.join(root, "bin", "sim-lease"))
        if suite:
            shutil.copytree(os.path.join(repo, "tests", "guard"), os.path.join(root, "tests", "guard"),
                            ignore=shutil.ignore_patterns("__pycache__"))  # the section files hooks/test_guard.py's SECTION_DIR names
            with open(os.path.join(root, "hooks", "test_guard.py"), "a", encoding="utf-8") as handle:
                handle.write("\n" + FOLDER_SUITE)  # REQUIRED, beside the real names, so a probe row can name it
        return root

    def probe(self, root, name, text):
        folder = os.path.join(root, "hooks", "mutants")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, name), "w", encoding="utf-8") as handle:
            handle.write(text)

    def census(self, root):
        script = os.path.join(root, "lint", "check_mutant_anchors.py")
        return subprocess.run([sys.executable, script], cwd=root, capture_output=True, text=True, timeout=600)

    def test_a_folder_row_with_a_stale_anchor_fails_the_census(self):
        root = self.tree("stale")
        self.probe(root, "aa-stale.py", probe_rows("census probe: stale anchor", "NO SUCH ANCHOR TEXT 4f1c"))
        proc = self.census(root)
        self.assertEqual(proc.returncode, 1, "the census passed a folder row whose anchor is in no guard module:\n" + proc.stdout)
        self.assertIn("census probe: stale anchor", proc.stdout)

    def test_a_folder_row_with_an_ambiguous_anchor_fails_the_census(self):
        root = self.tree("ambiguous")
        for name in ("guard_probe_a.py", "guard_probe_b.py"):
            with open(os.path.join(root, "hooks", name), "w", encoding="utf-8") as handle:
                handle.write("PROBE_TWICE = 1\n")
        self.probe(root, "aa-twice.py", probe_rows("census probe: ambiguous anchor", "PROBE_TWICE = 1"))
        proc = self.census(root)
        self.assertEqual(proc.returncode, 1, "the census passed a folder row whose anchor sits in two guard modules:\n" + proc.stdout)
        self.assertIn("census probe: ambiguous anchor", proc.stdout)

    def test_a_folder_row_with_a_valid_anchor_passes_the_census(self):
        # With every suite present the copy reads clean, so the PASS line is the census's verdict on the probe. The probe file holds
        # its own anchor text too. A census that scanned folder files would find it twice and fail.
        root = self.tree("valid", suite=True)
        self.probe(root, "aa-valid.py", probe_rows("census probe: valid anchor", "    question_form.use_hooks_home(_HERE)"))
        proc = self.census(root)
        self.assertEqual(proc.returncode, 0, "the census failed a valid folder row:\n" + proc.stdout)
        self.assertIn("PASS mutant anchor census", proc.stdout)

    def test_a_folder_row_whose_named_case_the_fixture_suite_holds_passes_the_name_check(self):
        # The copy's suite is read, so no UNKNOWN names it, and the probe's own FAIL is absent. Its anchor is valid, so the only
        # line the name check could print for it is that FAIL.
        root = self.tree("held", suite=True)
        self.probe(root, "aa-held.py", probe_rows("census probe: case held", "    question_form.use_hooks_home(_HERE)"))
        proc = self.census(root)
        unknown = [line for line in proc.stdout.splitlines() if line.startswith("UNKNOWN") and "test_guard.py" in line]
        self.assertEqual(unknown, [], "the fixture suite was not read:\n" + proc.stdout)
        failed = [line for line in proc.stdout.splitlines() if line.startswith("FAIL") and "census probe: case held" in line]
        self.assertEqual(failed, [], "a name the fixture suite holds is reported missing:\n" + proc.stdout)

    def test_a_folder_row_whose_named_case_the_fixture_suite_lacks_fails_the_name_check(self):
        root = self.tree("absent", suite=True)
        self.probe(root, "aa-absent.py", probe_rows("census probe: case absent", "    question_form.use_hooks_home(_HERE)", required=NO_CASE))
        proc = self.census(root)
        failed = [line for line in proc.stdout.splitlines() if line.startswith("FAIL") and "census probe: case absent" in line]
        self.assertEqual(len(failed), 1, "want one FAIL naming the probe's missing case, got:\n" + proc.stdout)
        self.assertIn("no case named %r" % NO_CASE, failed[0])


if __name__ == "__main__":
    unittest.main()
