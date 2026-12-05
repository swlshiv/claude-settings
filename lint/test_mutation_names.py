#!/usr/bin/env python3
"""Cases for .github/scripts/mutation-names.py, the lane draft run's check that each mutation row's required name is a case line.

    python3 lint/test_mutation_names.py -v

The script takes one verdict log as its argument and never reads VERDICT_LOG. bin/verdict writes one
`=== verdict run <time>: <cmd>` header per suite run, and the suite is the file named in <cmd>. A section is the lines
under one header. Each row of hooks/mutate_guard.py's MUTATIONS (and the folder rows, read through touched-tests.py's
home()) whose suite has a section is judged:
  ok       a line that starts `ok `, `PASS`, `PASS:` or `FAIL`, and holds the row's required name as a substring, is in the section;
  FAIL     no such line is in the section. The FAIL line names the row's label, its suite and its required name;
  unknown  the suite has no section, the row is platform-only on this OS, the suite is hooks/test_guard.py, or the name
           appears only on SKIP lines.
The script prints `PASS mutation names: N rows judged, U unknown` and exits 0, or the FAIL lines and a count line and exits 1.

No row is copied here. Each case copies hooks/, testing/ and .github/scripts/ into a scratch tree of its own, and edits one
row of the copied mutate_guard.py (an edit that must match the source once). The printed names are the real rows' names, with
the same edit applied where a case needs the probe printed.
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
HOOKS = os.path.join(ROOT, "hooks")
SCRIPT = os.path.join(ROOT, ".github", "scripts", "mutation-names.py")
CALL_JUDGE_SUITE = "hooks/test_call_judge.py"  # the suite the calljudge rows run, as the verdict header names it
GUARD_SUITE = "hooks/test_guard.py"
WINDOWS = sys.platform.startswith("win")
THIS_OS = "windows" if WINDOWS else "posix"  # a row's only_on value that matches this run's platform
OTHER_OS = "posix" if WINDOWS else "windows"
REPLAY_LABEL = "call judge: the agent id is not passed"  # the calljudge row whose required name the replay case edits
STALE = "agent: one-act override, an agent's call leaves the deny"  # the name a row carried before the fix
PROBE = "agent: a probe name that no suite prints"
PERCENT = "agent: 50% of an agent's call leaves the deny"  # a name with a percent sign
QUOTED = "agent: an agent's 'quoted' call leaves the deny"  # a name with single quotes
PASS_LINE = re.compile(r"^PASS mutation names: (\d+) rows judged, (\d+) unknown$")
COUNT_ZERO = re.compile(r"^PASS mutation names: 0 rows judged, \d+ unknown$")

sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "testing"))
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)
import tracked_tree  # noqa: E402  copies tracked folders into a scratch tree; rm_tree removes the run folder (testing/tracked_tree.py)
sys.path.insert(0, HOOKS)
import mutate_guard  # noqa: E402  the real rows; they are read, never edited (the copies are edited)

RUN_FOLDER = None  # set by setUpModule


def setUpModule():
    global RUN_FOLDER
    RUN_FOLDER = _test_temp.run_folder()


def tearDownModule():
    if RUN_FOLDER and os.path.isdir(RUN_FOLDER):
        tracked_tree.rm_tree(RUN_FOLDER)


def real_rows(target):
    """(label, required) of each row of the real MUTATIONS whose target is `target`, in table order."""
    out = []
    for entry in mutate_guard.MUTATIONS:
        label, _old, _new, tgt, required, _only_on = mutate_guard.mutation_parts(entry)
        if tgt == target:
            out.append((label, required))
    return out


def call_row(prefix):
    """(label, required) of the one calljudge row whose label starts with `prefix`."""
    hits = [row for row in real_rows("calljudge") if row[0].startswith(prefix)]
    if len(hits) != 1:
        raise AssertionError("fixture: %d calljudge rows start with %r, want one" % (len(hits), prefix))
    return hits[0]


def call_names():
    """The real calljudge rows' required names, in table order."""
    return [required for _label, required in real_rows("calljudge")]


def make_tree(only_on=None, required=None):
    """A scratch tree with hooks/, testing/ and .github/scripts/ as the repo tracks them. With `required`, the replay row's
    required name in the copied mutate_guard.py becomes that text, and with `only_on`, the row gets that platform."""
    root = tempfile.mkdtemp(dir=RUN_FOLDER)
    tracked_tree.copy_tracked(root, "hooks", "testing", ".github/scripts")
    if required is not None:
        label, real = call_row(REPLAY_LABEL)
        path = os.path.join(root, "hooks", "mutate_guard.py")
        with open(path, encoding="utf-8") as f:
            text = f.read()
        old = '"calljudge", "%s"' % real
        if text.count(old) != 1:
            raise AssertionError("fixture: %r is in the copy %d times, want once, so the edit probes nothing" % (old, text.count(old)))
        tail = ', "%s"' % only_on if only_on else ""
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text.replace(old, '"calljudge", "%s"%s' % (required, tail), 1))
    return root


def section(suite, lines):
    """One verdict section: the header bin/verdict writes for `suite`, then `lines`."""
    return "=== verdict run 2026-12-05 12:00:00: python3 %s\n" % suite + "".join(line + "\n" for line in lines)


def printed(names, form="ok   %s"):
    """One case line per name, each name inside a longer line: a required name is a substring of the line."""
    return [("%s (0.1s)" % (form % name)) for name in names]


def swapped(names, old, new):
    return [new if name == old else name for name in names]


def check(root, log_text):
    """Run the tree's script on a verdict log holding `log_text`. -> the CompletedProcess. The child gets no VERDICT_LOG."""
    case = tempfile.mkdtemp(dir=RUN_FOLDER)
    log = os.path.join(case, "verdict.log")
    with open(log, "w", encoding="utf-8", newline="\n") as f:
        f.write(log_text)
    env = {k: v for k, v in os.environ.items() if k != "VERDICT_LOG"}
    return subprocess.run([sys.executable, os.path.join(root, ".github", "scripts", "mutation-names.py"), log],
                          cwd=root, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")


def last_line(stdout):
    lines = [line for line in stdout.splitlines() if line.strip()]
    return lines[-1] if lines else ""


def fail_lines(stdout):
    return [line for line in stdout.splitlines() if line.startswith("FAIL")]


def unknown_count(stdout):
    m = PASS_LINE.match(last_line(stdout))
    return int(m.group(2)) if m else None


def names_row(lines, label, suite, name):
    """The FAIL lines that name the row's label, its suite and its required name, together."""
    return [line for line in lines if label in line and suite in line and name in line]


class ScriptCase(unittest.TestCase):
    """Base for the cases that run the script. A missing script is the first failure, named as such."""

    def run_script(self, root, log_text):
        self.assertTrue(os.path.isfile(SCRIPT), "the names check is absent: %s does not exist" % SCRIPT)
        return check(root, log_text)


class NameRule(ScriptCase):
    """The rule on one call judge section: a required name printed in its own suite's section is ok, and a name that no line
    of its section holds is FAIL, naming the row."""

    def setUp(self):
        self.label, self.real = call_row(REPLAY_LABEL)

    def test_the_real_names_all_printed_in_the_calljudge_section_pass(self):
        r = self.run_script(make_tree(), section(CALL_JUDGE_SUITE, printed(call_names())))
        self.assertEqual(r.returncode, 0, "every real calljudge name is printed, yet the check exited %s:\n%s%s" % (r.returncode, r.stdout, r.stderr))
        self.assertEqual(fail_lines(r.stdout), [], "a FAIL line for a row whose name is printed: %s" % fail_lines(r.stdout))
        self.assertIsNotNone(unknown_count(r.stdout), "no PASS count line: %r" % last_line(r.stdout))

    def test_each_printed_form_of_a_case_line_counts_for_its_row(self):
        names = swapped(call_names(), self.real, PROBE)
        others = [name for name in names if name != PROBE]
        for form in ("ok   %s", "PASS %s", "PASS: %s"):
            with self.subTest(form=form):
                r = self.run_script(make_tree(required=PROBE), section(CALL_JUDGE_SUITE, printed(others) + printed([PROBE], form)))
                self.assertEqual(r.returncode, 0, "the probe printed as %r, yet the check exited %s:\n%s" % (form, r.returncode, r.stdout))
                self.assertEqual(names_row(fail_lines(r.stdout), self.label, CALL_JUDGE_SUITE, PROBE), [],
                                 "the probe printed as %r still reads FAIL for its row" % form)

    def test_a_failed_case_line_still_counts_as_the_name_being_printed(self):
        names = swapped(call_names(), self.real, PROBE)
        others = [name for name in names if name != PROBE]
        r = self.run_script(make_tree(required=PROBE), section(CALL_JUDGE_SUITE, printed(others) + printed([PROBE], "FAIL %s")))
        self.assertEqual(names_row(fail_lines(r.stdout), self.label, CALL_JUDGE_SUITE, PROBE), [],
                         "a FAIL case line naming the probe reads as the name not printed: %s" % fail_lines(r.stdout))
        self.assertEqual(r.returncode, 0, "a FAIL case line for a row's name is a case that ran, yet the check exited %s:\n%s" % (r.returncode, r.stdout))

    def test_a_name_in_no_line_of_its_section_fails_naming_its_label_suite_and_name(self):
        r = self.run_script(make_tree(required=PROBE), section(CALL_JUDGE_SUITE, printed(call_names())))
        self.assertEqual(r.returncode, 1, "a required name no line prints exited %s, not 1:\n%s%s" % (r.returncode, r.stdout, r.stderr))
        named = names_row(fail_lines(r.stdout), self.label, CALL_JUDGE_SUITE, PROBE)
        self.assertEqual(len(named), 1, "want one FAIL line naming the row's label, suite and name, got %s" % fail_lines(r.stdout))
        self.assertNotEqual(last_line(r.stdout), "", "the FAIL run prints no count line")
        self.assertIsNone(PASS_LINE.match(last_line(r.stdout)), "a FAIL run ends on the PASS line: %r" % last_line(r.stdout))

    def test_a_name_printed_only_in_another_suites_section_fails_for_its_own_suite(self):
        log = section(CALL_JUDGE_SUITE, printed(call_names())) + section(GUARD_SUITE, printed([PROBE], "PASS %s"))
        r = self.run_script(make_tree(required=PROBE), log)
        self.assertEqual(r.returncode, 1, "a name printed only in test_guard's section passed the calljudge row, exit %s:\n%s" % (r.returncode, r.stdout))
        self.assertEqual(len(names_row(fail_lines(r.stdout), self.label, CALL_JUDGE_SUITE, PROBE)), 1,
                         "want the calljudge row's FAIL naming its own suite, got %s" % fail_lines(r.stdout))
        self.assertEqual([line for line in fail_lines(r.stdout) if GUARD_SUITE in line], [],
                         "a test_guard row reads FAIL, but test_guard rows are unknown: %s" % fail_lines(r.stdout))

    def test_the_replay_stale_name_fails_and_the_fixed_name_passes(self):
        """The replay of the stale name: the calljudge suite prints the fixed name, and a row that still requires the stale
        one reads FAIL. Its control, with the fixed name in the row, reads ok on the same log."""
        log = section(CALL_JUDGE_SUITE, printed(call_names()))
        stale = self.run_script(make_tree(required=STALE), log)
        self.assertEqual(stale.returncode, 1, "a row requiring the stale name passed on the fixed name's line, exit %s:\n%s" % (stale.returncode, stale.stdout))
        self.assertEqual(len(names_row(fail_lines(stale.stdout), self.label, CALL_JUDGE_SUITE, STALE)), 1,
                         "want one FAIL naming the row's label, suite and stale name, got %s" % fail_lines(stale.stdout))
        fixed = self.run_script(make_tree(), log)
        self.assertEqual(fixed.returncode, 0, "the same log with the fixed name in the row exited %s, not 0:\n%s" % (fixed.returncode, fixed.stdout))
        self.assertEqual(names_row(fail_lines(fixed.stdout), self.label, CALL_JUDGE_SUITE, self.real), [],
                         "the fixed name's row reads FAIL: %s" % fail_lines(fixed.stdout))


class NameUnknown(ScriptCase):
    """The three unknown reads: no section, a platform-only row, a name on SKIP lines only. An unknown is never FAIL, never ok."""

    def setUp(self):
        self.label, self.real = call_row(REPLAY_LABEL)

    def test_a_suite_with_no_section_reads_unknown_and_never_fails(self):
        r = self.run_script(make_tree(), section(CALL_JUDGE_SUITE, printed(call_names())))
        self.assertEqual(r.returncode, 0, "the only section's rows all pass, yet a suite with no section failed the check, exit %s:\n%s" % (r.returncode, r.stdout))
        self.assertEqual(fail_lines(r.stdout), [], "a row of a suite with no section reads FAIL: %s" % fail_lines(r.stdout))
        self.assertGreater(unknown_count(r.stdout) or 0, 0, "the rows of the absent suites are not counted as unknown: %r" % last_line(r.stdout))

    def test_a_row_platform_only_on_another_os_reads_unknown_and_on_this_os_fails(self):
        log = section(CALL_JUDGE_SUITE, printed(call_names()))
        other = self.run_script(make_tree(required=PROBE, only_on=OTHER_OS), log)
        self.assertEqual(names_row(fail_lines(other.stdout), self.label, CALL_JUDGE_SUITE, PROBE), [],
                         "a row platform-only on the other OS reads FAIL on this one: %s" % fail_lines(other.stdout))
        self.assertEqual(other.returncode, 0, "a platform-only row on the other OS failed the check, exit %s:\n%s" % (other.returncode, other.stdout))
        this = self.run_script(make_tree(required=PROBE, only_on=THIS_OS), log)
        self.assertEqual(this.returncode, 1, "the same row on this OS, name unprinted, passed the check, exit %s:\n%s" % (this.returncode, this.stdout))
        self.assertEqual(len(names_row(fail_lines(this.stdout), self.label, CALL_JUDGE_SUITE, PROBE)), 1,
                         "the row on this OS does not read FAIL naming itself: %s" % fail_lines(this.stdout))

    def test_a_name_only_on_skip_lines_reads_unknown_and_an_ok_line_reads_judged(self):
        """Paired reads on one tree: the SKIP-only probe is unknown, and the same probe printed as ok is judged. The unknown
        count rises by exactly one for the SKIP-only log."""
        names = swapped(call_names(), self.real, PROBE)
        others = [name for name in names if name != PROBE]
        tree = make_tree(required=PROBE)
        skip = self.run_script(tree, section(CALL_JUDGE_SUITE, printed(others) + ["SKIP   %s" % PROBE]))
        ok = self.run_script(tree, section(CALL_JUDGE_SUITE, printed(others) + printed([PROBE])))
        self.assertEqual(skip.returncode, 0, "a name only on SKIP lines failed the check, exit %s:\n%s" % (skip.returncode, skip.stdout))
        self.assertEqual(ok.returncode, 0, "the probe printed as ok failed the check, exit %s:\n%s" % (ok.returncode, ok.stdout))
        self.assertIsNotNone(unknown_count(skip.stdout), "no PASS count line: %r" % last_line(skip.stdout))
        self.assertEqual(unknown_count(skip.stdout), unknown_count(ok.stdout) + 1,
                         "the SKIP-only row is not one more unknown than the ok row: %r against %r" % (last_line(skip.stdout), last_line(ok.stdout)))

    def test_the_guard_suite_reads_unknown_even_when_its_names_are_absent(self):
        log = section(CALL_JUDGE_SUITE, printed(call_names())) + section(GUARD_SUITE, printed(["PASS unrelated case"], "PASS %s"))
        r = self.run_script(make_tree(), log)
        self.assertEqual(r.returncode, 0, "test_guard's rows, none of whose names print, failed the check, exit %s:\n%s" % (r.returncode, r.stdout))
        self.assertEqual([line for line in fail_lines(r.stdout) if GUARD_SUITE in line], [],
                         "a test_guard row reads FAIL, but test_guard rows are unknown: %s" % fail_lines(r.stdout))


class NameShape(ScriptCase):
    """The shape of the log and of its parse: empty, a header with no suite file, names with % and quotes, leading spaces. None crashes."""

    def setUp(self):
        self.real = call_row(REPLAY_LABEL)[1]

    def test_a_log_with_no_section_passes_with_zero_rows_judged(self):
        r = self.run_script(make_tree(), "")
        self.assertEqual(r.returncode, 0, "an empty log exited %s, not 0:\n%s%s" % (r.returncode, r.stdout, r.stderr))
        self.assertIsNotNone(COUNT_ZERO.match(last_line(r.stdout)), "an empty log does not print 0 rows judged: %r" % last_line(r.stdout))

    def test_a_header_with_no_suite_file_is_skipped_without_a_crash(self):
        log = "=== verdict run 2026-12-05 12:00:00: bash -c 'echo hi'\n" + "ok   something\n" + section(CALL_JUDGE_SUITE, printed(call_names()))
        r = self.run_script(make_tree(), log)
        self.assertNotIn("Traceback", r.stderr, "a header with no suite file crashed the check:\n%s" % r.stderr)
        self.assertEqual(r.returncode, 0, "a header with no suite file failed the check, exit %s:\n%s" % (r.returncode, r.stdout))

    def test_a_required_name_with_a_percent_sign_is_judged_without_a_crash(self):
        names = swapped(call_names(), self.real, PERCENT)
        r = self.run_script(make_tree(required=PERCENT), section(CALL_JUDGE_SUITE, printed(names)))
        self.assertNotIn("Traceback", r.stderr, "a name with a percent sign crashed the check:\n%s" % r.stderr)
        self.assertEqual(r.returncode, 0, "a printed name with a percent sign failed the check, exit %s:\n%s" % (r.returncode, r.stdout))
        self.assertEqual(fail_lines(r.stdout), [], "a printed name with a percent sign reads FAIL: %s" % fail_lines(r.stdout))

    def test_a_required_name_with_a_quote_is_judged_without_a_crash(self):
        names = swapped(call_names(), self.real, QUOTED)
        r = self.run_script(make_tree(required=QUOTED), section(CALL_JUDGE_SUITE, printed(names)))
        self.assertNotIn("Traceback", r.stderr, "a name with a quote crashed the check:\n%s" % r.stderr)
        self.assertEqual(r.returncode, 0, "a printed name with a quote failed the check, exit %s:\n%s" % (r.returncode, r.stdout))
        self.assertEqual(fail_lines(r.stdout), [], "a printed name with a quote reads FAIL: %s" % fail_lines(r.stdout))

    def test_a_case_line_with_leading_spaces_does_not_crash_and_still_prints_a_verdict(self):
        lines = ["   ok   %s (0.1s)" % name for name in call_names()]
        r = self.run_script(make_tree(), section(CALL_JUDGE_SUITE, lines))
        self.assertNotIn("Traceback", r.stderr, "a case line with leading spaces crashed the check:\n%s" % r.stderr)
        self.assertIn(r.returncode, (0, 1), "a case line with leading spaces exited %s" % r.returncode)
        self.assertTrue(last_line(r.stdout).startswith(("PASS mutation names", "FAIL")) or fail_lines(r.stdout),
                        "a case line with leading spaces printed no verdict: %r" % last_line(r.stdout))


class NameControls(unittest.TestCase):
    """Green on the old code. They read the real rows the replay edits, so the cases above probe what they name."""

    def test_the_replay_row_names_its_required_text_once_in_the_source(self):
        label, real = call_row(REPLAY_LABEL)
        with open(os.path.join(HOOKS, "mutate_guard.py"), encoding="utf-8") as f:
            source = f.read()
        self.assertEqual(source.count('"calljudge", "%s"' % real), 1,
                         "the replay row's required name is not written once in hooks/mutate_guard.py, so the edit probes nothing")

    def test_the_calljudge_rows_run_the_suite_the_headers_name(self):
        self.assertTrue(os.path.isfile(os.path.join(ROOT, CALL_JUDGE_SUITE)),
                        "the suite the calljudge headers name is not a file: %s" % CALL_JUDGE_SUITE)
        self.assertEqual(os.path.basename(mutate_guard.CALL_JUDGE_SUITE), os.path.basename(CALL_JUDGE_SUITE),
                         "the calljudge rows' suite is not the one the cases name")


if __name__ == "__main__":
    unittest.main()
