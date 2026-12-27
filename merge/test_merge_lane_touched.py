#!/usr/bin/env python3
"""Touched-test cases of `merge --lane-lint` (decision merge-split-by-family): class TouchedTests, moved out of merge/test_lane_lint.py.

Run: python3 merge/test_merge_lane_touched.py
One class: python3 merge/test_merge_lane_touched.py TouchedTests

The fixtures stay in merge/test_lane_lint.py, the one home, and are read here as `tl.<name>`; no TestCase there is bound by name, so this
file collects only the classes below.
Cost: the same process as test_lane_lint.py, with its import-time setup.
"""
import importlib.util
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import unittest.mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import merge  # noqa: E402  merge/merge.py: the tool under test, the same module object test_lane_lint.py patches
import test_merge as tm  # noqa: E402  the git half's fixture and fakes (merge/test_merge.py): importing it runs none of its cases
import test_lane_lint as tl  # noqa: E402  the lane lint's fixtures and bases (merge/test_lane_lint.py), one home: importing it runs none of its cases; it also sets the lint, hooks and testing paths
import cpu_wait  # noqa: E402  the one stand-in for the CPU wait (testing/cpu_wait.py)
import disk_floor  # noqa: E402  the one stand-in for the disk floor (testing/disk_floor.py)
import _nowindow  # noqa: E402


def setUpModule():
    tm.install_model_guard()  # the test base of test_merge: a join here runs the prose judge, and no case starts `claude -p`
    cpu_wait.start_quiet()  # the lint's CPU wait returns at once here: a live wait reads this host's load and has no time cap
    disk_floor.start_clear()  # the lane lint and the ready checks refuse a full disk first: a live floor reads this host's drives, so the module stands it in


class ModelGuard(tm.ModelGuard):
    """Inherits the test base's model guard case (test_merge.py), so this file's setUpModule is checked by it."""


SELECTOR = os.path.join(tl.REPO, ".github", "scripts", "touched-tests.py")  # read at test time: its tables give the skip reasons, and the lint tree loads it
# The selector execs hooks/mutate_guard.py for its loader scanner, and that file imports these at top level (testing/ by its ../testing path).
SELECTOR_HOME = tuple(sorted(merge.pin_files.import_closure(tl.REPO, ["hooks/mutate_guard.py"], ["hooks", "testing"])))  # derived by the one import walk, never typed
LOAD_4 ="def load():\n    return 4\n"  # main's lint/load.py
LOAD_8 = "def load():\n    return 8\n"  # lane-b's change to it
BUDGET = "from load import load\nassert load() + 3 <= 10, 'the budget is over: load() + 3 > 10'\n"  # lane-a's test: holds on LOAD_4, fails on LOAD_8


def selector_table(name):
    """The table `name` of the selector, loaded by importlib from its file (the filename has a hyphen, so no import statement names it)."""
    spec = importlib.util.spec_from_file_location("touched_tests_under_test", SELECTOR)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return getattr(module, name)


def logged_test(log, path, tail=""):
    """A test file at `path`. When it runs it appends one tab-separated line to `log`: its path, the interpreter that runs it as the
    interpreter reports itself (sys.executable, $BASH, process.execPath), and its cwd. Then it runs `tail`, code in the file's own language."""
    if path.endswith(".py"):
        return ("import os, sys\n"
                "with open(%r, 'a', encoding='utf-8') as f:\n"
                "    f.write('\\t'.join([%s, sys.executable, os.getcwd()]) + '\\n')\n" % (log, json.dumps(path))) + tail
    if path.endswith(".sh"):
        return ("#!/bin/bash\n"
                "printf '%%s\\t%%s\\t%%s\\n' %s \"$BASH\" \"$(pwd -P)\" >> %s\n" % (shlex.quote(path), shlex.quote(log))) + tail
    if path.endswith(".mjs"):
        return ("import fs from 'node:fs';\n"
                "fs.appendFileSync(%s, [%s, process.execPath, process.cwd()].join('\\t') + '\\n');\n" % (json.dumps(log), json.dumps(path))) + tail
    return "# a .ps1 test: this suite never runs one on Linux\n"


OLD_MODULE = "def value():\n    return 2\n"  # lib/old.py on main: a module whose test a lane deletes with it
OLD_CHECK = "from old import value\nassert value() == 2, 'the old module changed'\n"  # lib/test_old.py on main: passes


def pwsh_absent():
    """A patch under which shutil.which finds no pwsh, whatever this machine has installed. Every other name is looked up as usual."""
    real = shutil.which

    def which(name, *args, **kwargs):
        return None if name == "pwsh" else real(name, *args, **kwargs)
    return unittest.mock.patch.object(shutil, "which", which)


def names_count(line, n, word):
    """True when `line` names the count `n` beside `word`, as `1 run`, `run 1` or `1 tests run`, in either order and never across a comma."""
    return bool(re.search(r"\b%d\b[^,;]*\b%s\b" % (n, word), line) or re.search(r"\b%s\b[^,;]*\b%d\b" % (word, n), line))


def pass_has_counts(line, run, skipped):
    """True when a PASS line names `run` tests run and `skipped` skipped."""
    return names_count(line, run, "run") and names_count(line, skipped, "skipped")


class TouchedTests(tl.LaneFixture):
    """`merge --lane-lint <pr|ref> --touched-tests`: once the lint passes, each test file the batch's diff touches runs in the lint tree.
    Each case builds its own lane branches on origin. A touched test that runs writes its line to self.touched_log, so a case reads
    which tests ran, and in which tree, from that log. Without the flag the lane run is unchanged."""

    contains = tl.LaneLint.contains  # the ancestor read: LaneLint's

    def setUp(self):
        super().setUp()
        self.touched_log = os.path.join(self.t, "touched-runs.log")
        self.pwsh_log = os.path.join(self.t, "pwsh-calls.log")  # the stub pwsh of pwsh_stub_on_path writes its argv here
        with open(SELECTOR, encoding="utf-8") as f:
            selector = f.read()
        home = {}  # the lint tree holds the selector's home files, as a real checkout does
        for path in SELECTOR_HOME:
            with open(os.path.join(tl.REPO, *path.split("/")), encoding="utf-8") as f:
                home[path] = f.read()
        self.push_commit("main", {
            ".github/scripts/touched-tests.py": selector,
            "lint/load.py": LOAD_4,
            "lint/test_stale.py": logged_test(self.touched_log, "lint/test_stale.py", "raise AssertionError('the stale test ran')\n"),
            **home,
        })

    def test_touched_test_run_is_a_tree_run_so_a_timeout_ends_its_tree(self):
        """run_touched_tests runs each touched test with tree=True: on Windows a test that outlives its bound ends its whole process tree."""
        self.push_commit("lane-a", {"lint/test_treepin.py": "pass\n"})
        real_sh, calls = merge.sh, []

        def sh_recording(args, *rest, **kwargs):
            if args[0] == "git":  # the diff and the listing run for real: the case reads only the test's own call
                return real_sh(args, *rest, **kwargs)
            calls.append((list(args), kwargs))
            return 0, ""
        with unittest.mock.patch.object(merge, "sh", sh_recording):
            merge.run_touched_tests(self.other, "main", "lane-a")
        timed = [kw for args, kw in calls if args[-1] == "lint/test_treepin.py"]
        self.assertEqual(len(timed), 1, "run_touched_tests made %d calls for lint/test_treepin.py, want one: %s" % (len(timed), [a for a, _ in calls]))
        self.assertIs(timed[0].get("tree"), True, "run_touched_tests runs a touched test with no tree=True, so a timeout leaves its children running on Windows")

    def touched_test_calls(self, branch, path):
        """run_touched_tests on `branch`, with each sh call recorded but none run except the git reads. -> [(argv, kwargs)] of the calls
        whose last argument is `path`: one per touched test that ran through sh."""
        real_sh, calls = merge.sh, []

        def sh_recording(args, *rest, **kwargs):
            if args[0] == "git":  # the diff and the listing run for real: the cases read only the test's own call
                return real_sh(args, *rest, **kwargs)
            calls.append((list(args), kwargs))
            return 0, ""
        with unittest.mock.patch.object(merge, "sh", sh_recording):
            merge.run_touched_tests(self.other, "main", branch)
        return [(args, kw) for args, kw in calls if args[-1] == path]

    def test_each_touched_test_runs_through_the_tools_own_verdict_with_the_hang_stop(self):
        """A touched test runs through bin/verdict of the tool that runs the lint (never the lane's copy), with the hang stop's default
        as its silence limit (decision hang-stop: the one home is bin/ci-job's hang_default, read as _nowindow.HANG_SECONDS_DEFAULT)."""
        self.push_commit("lane-v", {"lint/test_one.py": logged_test(self.touched_log, "lint/test_one.py")})
        timed = self.touched_test_calls("lane-v", "lint/test_one.py")
        self.assertEqual(len(timed), 1, "lint/test_one.py ran through sh %d times, want once" % len(timed))
        args, kwargs = timed[0]
        verdict = os.path.realpath(os.path.join(tl.REPO, "bin", "verdict"))
        self.assertIn(verdict, [os.path.realpath(a) for a in args],
                      "lint/test_one.py did not run through the tool's own bin/verdict, so no hang stop watches it: %r" % (args,))
        self.assertEqual((kwargs.get("env") or {}).get("VERDICT_HANG_SECONDS"), str(_nowindow.HANG_SECONDS_DEFAULT),
                         "lint/test_one.py ran with VERDICT_HANG_SECONDS %r, not the hang stop's default" % ((kwargs.get("env") or {}).get("VERDICT_HANG_SECONDS"),))
        self.assertIsNone(kwargs.get("timeout"), "lint/test_one.py ran with a time limit of its own: %r" % (kwargs.get("timeout"),))

    def test_a_touched_test_whose_path_names_mutate_gets_the_hang_stop(self):
        """A touched test whose path names `mutate` runs through the tool's verdict with the same hang stop as any test. No time cap or
        skip word applies to a mutation step (owner, 23:30 CST Dec 13, 2026)."""
        self.push_commit("lane-x", {"lint/test_mutate_probe.py": logged_test(self.touched_log, "lint/test_mutate_probe.py")})
        timed = self.touched_test_calls("lane-x", "lint/test_mutate_probe.py")
        self.assertEqual(len(timed), 1, "lint/test_mutate_probe.py ran through sh %d times, want once" % len(timed))
        args, kwargs = timed[0]
        verdict = os.path.realpath(os.path.join(tl.REPO, "bin", "verdict"))
        self.assertIn(verdict, [os.path.realpath(a) for a in args],
                      "lint/test_mutate_probe.py did not run through the tool's own bin/verdict, so no hang stop watches it: %r" % (args,))
        self.assertEqual((kwargs.get("env") or {}).get("VERDICT_HANG_SECONDS"), str(_nowindow.HANG_SECONDS_DEFAULT),
                         "lint/test_mutate_probe.py ran with VERDICT_HANG_SECONDS %r, not the hang stop's default" % ((kwargs.get("env") or {}).get("VERDICT_HANG_SECONDS"),))

    def test_a_bin_ci_job_with_no_skip_word_still_runs_a_mutate_test_with_the_hang_stop(self):
        """The tool needs no skip word from bin/ci-job. A copy of the tool whose bin/ci-job has no HANG_DEFAULT_SKIP line runs a touched
        test whose path names `mutate` with the same hang stop as any test, and reads no unknown."""
        self.push_commit("lane-e", {"lint/test_mutate_plain.py": logged_test(self.touched_log, "lint/test_mutate_plain.py")})
        tree = self.merge_tree_copy()
        ci_job = os.path.join(tree, "bin", "ci-job")
        with open(ci_job, encoding="utf-8") as f:
            text = f.read()
        edited = re.sub(r"^HANG_DEFAULT_SKIP = .*\n", "", text, count=1, flags=re.M)  # no line to remove once the word is gone: the copy is then unchanged
        with open(ci_job, "w", encoding="utf-8") as f:
            f.write(edited)
        module = self.load_merge_from(tree)
        real_sh, calls = module.sh, []

        def sh_recording(args, *rest, **kwargs):
            if args[0] == "git":  # the diff and the listing run for real
                return real_sh(args, *rest, **kwargs)
            calls.append((list(args), kwargs))
            return 0, ""

        with unittest.mock.patch.object(module, "sh", sh_recording):
            ran, skips, fails, unknowns = module.run_touched_tests(self.other, "main", "lane-e")
        self.assertEqual(unknowns, [], "a bin/ci-job with no skip word read its touched tests as unknown: " + "; ".join(unknowns))
        timed = [(args, kw) for args, kw in calls if args[-1] == "lint/test_mutate_plain.py"]
        self.assertEqual(len(timed), 1, "lint/test_mutate_plain.py ran through sh %d times, want once" % len(timed))
        args, kwargs = timed[0]
        verdict = os.path.realpath(os.path.join(tree, "bin", "verdict"))
        self.assertIn(verdict, [os.path.realpath(a) for a in args],
                      "lint/test_mutate_plain.py did not run through the tool's own bin/verdict, so no hang stop watches it: %r" % (args,))
        self.assertEqual((kwargs.get("env") or {}).get("VERDICT_HANG_SECONDS"), str(_nowindow.HANG_SECONDS_DEFAULT),
                         "lint/test_mutate_plain.py ran with VERDICT_HANG_SECONDS %r, not the hang stop's default" % ((kwargs.get("env") or {}).get("VERDICT_HANG_SECONDS"),))
        self.assertIsNone(kwargs.get("timeout"), "lint/test_mutate_plain.py ran with a time limit of its own: %r" % (kwargs.get("timeout"),))

    def push_commit(self, branch, files):
        """Push one commit on `branch`, made from origin/main with `files` ({path: text}) written. -> the pushed sha."""
        o = self.other
        tm.sh(o, "git", "fetch", "-q", "origin")
        tm.sh(o, "git", "checkout", "-q", "-B", branch, "origin/main")
        for path, text in files.items():
            tm.put(os.path.join(o, path), text)
        tm.sh(o, "git", "add", "-A")
        tm.sh(o, "git", "commit", "-q", "-m", branch + ": one commit")
        tm.sh(o, "git", "push", "-q", "origin", branch)
        return tm.sh(o, "git", "rev-parse", "HEAD")

    def push_integration(self, lanes):
        """feat, the batch's integration pull request (7): origin/main with each lane merged in, forced over the fixture's feat. -> its sha."""
        o = self.other
        tm.sh(o, "git", "fetch", "-q", "origin")
        tm.sh(o, "git", "checkout", "-q", "-B", "feat", "origin/main")
        for lane in lanes:
            tm.sh(o, "git", "merge", "-q", "--no-ff", "-m", "merge " + lane, "origin/" + lane)
        tm.sh(o, "git", "push", "-q", "-f", "origin", "feat")
        return tm.sh(o, "git", "rev-parse", "HEAD")

    def batch_69(self):
        """The batch-69 shape. lane-a adds a test that holds while load() reads 4. lane-b makes load() read 8. Each lane alone passes its
        touched tests (lane-b touches none). feat, both lanes merged, fails lane-a's test, and lane-lint alone passes it."""
        self.push_commit("lane-a", {"lint/test_budget.py": logged_test(self.touched_log, "lint/test_budget.py", BUDGET)})
        self.push_commit("lane-b", {"lint/load.py": LOAD_8})
        self.push_integration(["lane-a", "lane-b"])

    def flagged(self, *argv):
        """-> (rc, stdout and stderr together) of merge in the lane checkout, after clearing the touched log and the lint's call log. A usage
        error is its rc and text here: each case asserts what the run did, so an argparse refusal fails the case by its own message."""
        for path in (self.touched_log, self.log):  # self.log is the lint stub's call log (CiJobStub.init_stub)
            if os.path.exists(path):
                os.remove(path)
        self.check_out(self.head("feat"))  # the lane's own checkout, as run_lane makes it
        rc, out, err = self.run_main(*argv, CLAUDE_CODE_REMOTE=None)
        return rc, out + err

    def flagged_or_fail(self, *argv):
        """flagged(), where an exception that escapes merge is the named cause: a traceback is never the answer to a touched test."""
        try:
            return self.flagged(*argv)
        except Exception as e:  # merge's exits are SystemExit, which flagged returns; anything else escaped
            self.fail("merge raised %s instead of refusing or passing: %s" % (type(e).__name__, e))

    def pwsh_stub_on_path(self):
        """A `pwsh` on PATH that appends its argv to self.pwsh_log and exits 0. -> the patch that puts it on PATH."""
        bindir = os.path.join(self.t, "pwsh-bin")
        os.makedirs(bindir)
        stub = os.path.join(bindir, "pwsh")
        tm.put(stub, "#!/bin/sh\nprintf '%%s\\n' \"$*\" >> %s\nexit 0\n" % shlex.quote(self.pwsh_log))
        os.chmod(stub, 0o755)
        return unittest.mock.patch.dict(os.environ, {"PATH": bindir + os.pathsep + os.environ.get("PATH", "")})

    def touched_lines(self):
        """The rows the touched tests wrote in the last run, oldest first: [path, interpreter, cwd] each."""
        if not os.path.exists(self.touched_log):
            return []
        with open(self.touched_log, encoding="utf-8") as f:
            return [line.rstrip("\n").split("\t") for line in f if line.strip()]

    def ran(self, path):
        """The rows the touched test `path` wrote in the last run: one per run."""
        return [row for row in self.touched_lines() if row[0] == path]

    def lint_tree(self):
        """-> the directory of the one lint run of the last run. The touched tests must have run in it."""
        calls = self.lint_calls()
        self.assertEqual(len(calls), 1, "the lint ran %d times, want once" % len(calls))
        return calls[0]["cwd"]

    def test_without_the_flag_the_batch_that_fails_a_touched_test_passes_and_runs_no_test(self):  # the control
        self.batch_69()
        self.use_ci_job(tl.PASSING, 0)
        rc, text = self.lint_run("--lane-lint", "7")
        self.assertEqual(rc, 0, "lane-lint without --touched-tests refused the batch: " + text)
        self.assertEqual(len(tl.pass_lines(text)), 1, text)
        self.assertEqual(self.touched_lines(), [], "a run without --touched-tests ran a test: " + text)
        self.assertEqual([line for line in text.splitlines() if line.startswith("skip ")], [],
                         "a run without --touched-tests printed a skip line: " + text)

    def test_the_flag_refuses_the_batch_that_lane_lint_alone_passes_and_names_the_failing_test(self):
        self.batch_69()
        self.use_ci_job(tl.PASSING, 0)
        rc, text = self.flagged("--lane-lint", "7", "--touched-tests")
        self.assertEqual(rc, 1, "--touched-tests did not refuse the batch whose merged tree fails a touched test (rc %r): %s" % (rc, text))
        self.assertTrue(any("FAIL" in line and "lint/test_budget.py" in line for line in text.splitlines()),
                        "the refusal does not name the failing touched test: " + text)
        self.assertIn("the budget is over", text, "the refusal does not show the failing test's last output: " + text)
        self.assertEqual(tl.pass_lines(text), [], "the refused batch also printed a PASS line: " + text)
        self.assertEqual(self.ran("lint/test_stale.py"), [], "a test no lane touched ran in the batch")
        self.lint_tree()

    def test_the_batch_69_lanes_each_pass_the_flag_alone_and_the_touched_test_runs_once_in_the_lint_tree(self):
        self.batch_69()
        self.use_ci_job(tl.PASSING, 0)
        rc, text = self.flagged("--lane-lint", "lane-a", "--touched-tests")
        self.assertEqual(rc, 0, "lane-a alone was refused with --touched-tests: " + text)
        tree = self.lint_tree()
        runs = self.ran("lint/test_budget.py")
        self.assertEqual(len(runs), 1, "lane-a's touched test ran %d times alone, want once: %s" % (len(runs), text))
        self.assertEqual(runs[0][2], tree, "lane-a's touched test did not run in the lint tree: " + "\t".join(runs[0]))
        lines = tl.pass_lines(text)
        self.assertEqual(len(lines), 1, text)
        self.assertTrue(pass_has_counts(lines[0], 1, 0), "the PASS line does not name 1 run and 0 skipped: " + lines[0])
        rc, text = self.flagged("--lane-lint", "lane-b", "--touched-tests")
        self.assertEqual(rc, 0, "lane-b alone was refused with --touched-tests: " + text)
        self.assertEqual(self.touched_lines(), [], "lane-b touches no test, yet a test ran: " + text)
        lines = tl.pass_lines(text)
        self.assertEqual(len(lines), 1, text)
        self.assertTrue(pass_has_counts(lines[0], 0, 0), "the PASS line does not name 0 run and 0 skipped: " + lines[0])

    def test_touched_tests_without_lane_lint_is_refused_before_any_read_and_the_refusal_names_lane_lint(self):
        self.batch_69()
        self.use_ci_job(tl.PASSING, 0)
        rc, text = self.flagged("7", "--touched-tests")
        self.assertEqual(rc, 2, "--touched-tests without --lane-lint did not refuse with a usage error (rc %r): %s" % (rc, text))
        error_lines = [line for line in text.splitlines() if "error:" in line]  # the usage line always names --lane-lint: only the error line counts
        self.assertTrue(any("--lane-lint" in line for line in error_lines),
                        "the error does not name --lane-lint, the mode --touched-tests goes with: " + text)
        self.assertEqual(self.host.pr_calls, [], "the refused flag read the pull request first")
        self.assertEqual(self.lint_calls(), [], "the refused flag ran the lint")

    def test_a_failed_lint_refuses_and_no_touched_test_runs(self):
        self.push_commit("lane-a", {"lint/test_budget.py": logged_test(self.touched_log, "lint/test_budget.py", BUDGET)})
        self.use_ci_job(tl.FAILING, 1)
        rc, text = self.flagged("--lane-lint", "lane-a", "--touched-tests")
        self.assertEqual(rc, 1, "a lint that FAILs did not refuse under --touched-tests (rc %r): %s" % (rc, text))
        self.assertTrue(any("comment narration" in line and "FAIL" in line for line in text.splitlines()),
                        "the refusal does not name the failed lint step: " + text)
        self.assertEqual(tl.pass_lines(text), [], text)
        self.assertEqual(self.touched_lines(), [], "a touched test ran after the lint FAILed: " + text)

    def test_a_lint_read_unknown_and_lifted_by_a_reason_runs_no_touched_test(self):
        self.push_commit("lane-a", {"lint/test_budget.py": logged_test(self.touched_log, "lint/test_budget.py", BUDGET)})
        self.use_ci_job(tl.UNKNOWN, 2)
        rc, text = self.flagged("--lane-lint", "lane-a", "--touched-tests", "--lint-unknown-ok", "shellcheck is not on this box")
        self.assertEqual(rc, 0, "a lint read unknown and lifted by a reason was refused (rc %r): %s" % (rc, text))
        self.assertEqual(tl.pass_lines(text), [], "an unknown lint read printed a PASS line: " + text)
        self.assertEqual(self.touched_lines(), [], "a touched test ran after the lint read unknown, not pass: " + text)
        self.assertTrue(any("touched" in line and ("not run" in line or "did not run" in line) for line in text.splitlines()),
                        "a lifted unknown lint printed no line saying the touched tests did not run: " + text)

    def test_a_heavy_touched_test_is_skipped_with_its_reason_and_never_run(self):
        heavy = selector_table("HEAVY")
        self.assertIn("merge/test_merge.py", heavy, "the selector's HEAVY table does not name merge/test_merge.py, so the case probes nothing")
        self.push_commit("lane-h", {"merge/test_merge.py": logged_test(self.touched_log, "merge/test_merge.py")})
        self.use_ci_job(tl.PASSING, 0)
        rc, text = self.flagged("--lane-lint", "lane-h", "--touched-tests")
        self.assertEqual(rc, 0, "a batch whose only touched test is HEAVY was refused (rc %r): %s" % (rc, text))
        self.assertIn("skip merge/test_merge.py: " + heavy["merge/test_merge.py"], text,
                      "the HEAVY test was not skipped with its reason: " + text)
        self.assertEqual(self.ran("merge/test_merge.py"), [], "a HEAVY test ran in the lint tree")
        lines = tl.pass_lines(text)
        self.assertEqual(len(lines), 1, text)
        self.assertTrue(pass_has_counts(lines[0], 0, 1), "the PASS line does not name 0 run and 1 skipped: " + lines[0])

    def test_a_needs_setup_touched_test_is_skipped_with_its_reason_and_never_run(self):
        needs = selector_table("NEEDS_SETUP")
        self.assertIn("lint/test_ios_ship.sh", needs, "the selector's NEEDS_SETUP table does not name lint/test_ios_ship.sh, so the case probes nothing")
        self.push_commit("lane-n", {"lint/test_ios_ship.sh": logged_test(self.touched_log, "lint/test_ios_ship.sh")})
        self.use_ci_job(tl.PASSING, 0)
        rc, text = self.flagged("--lane-lint", "lane-n", "--touched-tests")
        self.assertEqual(rc, 0, "a batch whose only touched test needs setup was refused (rc %r): %s" % (rc, text))
        self.assertIn("skip lint/test_ios_ship.sh: " + needs["lint/test_ios_ship.sh"], text,
                      "the NEEDS_SETUP test was not skipped with its reason: " + text)
        self.assertEqual(self.ran("lint/test_ios_ship.sh"), [], "a NEEDS_SETUP test ran in the lint tree")
        lines = tl.pass_lines(text)
        self.assertEqual(len(lines), 1, text)
        self.assertTrue(pass_has_counts(lines[0], 0, 1), "the PASS line does not name 0 run and 1 skipped: " + lines[0])

    def test_a_powershell_touched_test_is_skipped_for_no_pwsh_when_pwsh_is_absent_and_is_neither_a_pass_nor_a_fail(self):
        self.push_commit("lane-p", {"lint/widget.test.ps1": logged_test(self.touched_log, "lint/widget.test.ps1")})
        self.use_ci_job(tl.PASSING, 0)
        with pwsh_absent():
            rc, text = self.flagged("--lane-lint", "lane-p", "--touched-tests")
        self.assertEqual(rc, 0, "a batch whose only touched test is a .ps1 was refused (rc %r): %s" % (rc, text))
        self.assertIn("skip lint/widget.test.ps1: no pwsh on this runner", text, "the .ps1 test was not skipped for no pwsh: " + text)
        self.assertFalse(any("FAIL" in line for line in text.splitlines()), "a skipped .ps1 read as a FAIL: " + text)
        lines = tl.pass_lines(text)
        self.assertEqual(len(lines), 1, text)
        self.assertTrue(pass_has_counts(lines[0], 0, 1), "the PASS line does not name 0 run and 1 skipped: " + lines[0])

    def test_each_touched_test_runs_under_the_interpreter_its_extension_names_in_the_lint_tree(self):
        files = ("lint/test_one.py", "lint/two.test.sh", "lint/three.test.mjs")
        self.push_commit("lane-i", {path: logged_test(self.touched_log, path) for path in files})
        self.use_ci_job(tl.PASSING, 0)
        rc, text = self.flagged("--lane-lint", "lane-i", "--touched-tests")
        self.assertEqual(rc, 0, "a batch of three touched tests was refused (rc %r): %s" % (rc, text))
        tree = self.lint_tree()
        # On Windows, Git Bash reports its own $BASH as /usr/bin/bash (the WSL launcher's is /bin/bash), so that is the form to expect there
        real = {"lint/test_one.py": sys.executable, "lint/two.test.sh": "/usr/bin/bash" if os.name == "nt" else shutil.which("bash"), "lint/three.test.mjs": shutil.which("node")}
        for path in files:
            with self.subTest(test=path):
                runs = self.ran(path)
                self.assertEqual(len(runs), 1, "%s ran %d times, want once: %s" % (path, len(runs), text))
                logged = runs[0][1]
                self.assertEqual(os.path.realpath(logged), os.path.realpath(real[path]),
                                 "%s ran under %r, not the interpreter its extension names, %r" % (path, logged, real[path]))
                self.assertEqual(runs[0][2], tree, "%s did not run in the lint tree: %r" % (path, runs[0][2]))
        lines = tl.pass_lines(text)
        self.assertEqual(len(lines), 1, text)
        self.assertTrue(pass_has_counts(lines[0], 3, 0), "the PASS line does not name 3 run and 0 skipped: " + lines[0])

    def test_a_failing_touched_test_is_a_fail_that_names_each_failing_test_with_its_last_output_and_no_pass_hides_it(self):
        self.push_commit("lane-f", {
            "lint/test_one_fail.py": logged_test(self.touched_log, "lint/test_one_fail.py", "raise AssertionError('marker-py-fail')\n"),
            "lint/two_fail.test.sh": logged_test(self.touched_log, "lint/two_fail.test.sh", "echo marker-sh-fail\nexit 3\n"),
            "lint/three_ok.test.mjs": logged_test(self.touched_log, "lint/three_ok.test.mjs"),
        })
        self.use_ci_job(tl.PASSING, 0)
        rc, text = self.flagged("--lane-lint", "lane-f", "--touched-tests")
        self.assertEqual(rc, 1, "a touched test that exits non-zero did not refuse (rc %r): %s" % (rc, text))
        fails = [line for line in text.splitlines() if "FAIL" in line]
        for path in ("lint/test_one_fail.py", "lint/two_fail.test.sh"):
            self.assertTrue(any(path in line for line in fails), "the refusal does not name the failing test %s: %s" % (path, text))
        self.assertFalse(any("lint/three_ok.test.mjs" in line for line in fails), "a passing test is named as a FAIL: " + text)
        self.assertIn("marker-py-fail", text, "the refusal lacks the last output of the Python test: " + text)
        self.assertIn("marker-sh-fail", text, "the refusal lacks the last output of the bash test: " + text)
        self.assertEqual(tl.pass_lines(text), [], "a refused batch printed a PASS line: " + text)

    def test_a_touched_test_that_hangs_is_unknown_names_the_hang_and_no_reason_lifts_it(self):
        """The tool's own verdict stops a touched test that goes silent: its one HANG line, exit 124. The batch reads unknown, names
        the hang, and no --lint-unknown-ok reason lifts it (decision hang-stop)."""
        self.push_commit("lane-t", {"lint/test_slow.py": logged_test(self.touched_log, "lint/test_slow.py")})
        self.use_ci_job(tl.PASSING, 0)
        real_sh = merge.sh
        hang = "HANG lint/test_slow.py rc=124 no output or CPU for 600s, stopped (601.2s) log=verdict.log"

        def hang_the_touched_test(args, *rest, **kwargs):  # the verdict's stop: the test prints nothing and uses no CPU
            if any(isinstance(a, str) and a.endswith("lint/test_slow.py") for a in args):
                return 124, hang
            return real_sh(args, *rest, **kwargs)

        with unittest.mock.patch.object(merge, "sh", hang_the_touched_test):
            rc, text = self.flagged("--lane-lint", "lane-t", "--touched-tests")
            self.assertEqual(rc, 1, "a hung touched test did not refuse (rc %r): %s" % (rc, text))
            self.assertRegex(text, r"(?i)unknown", "a hung touched test does not read as unknown: " + text)
            self.assertIn("HANG", text, "a hung touched test does not name the hang: " + text)
            self.assertEqual(tl.pass_lines(text), [], "a hung touched test printed a PASS line: " + text)
            rc, text = self.flagged("--lane-lint", "lane-t", "--touched-tests", "--lint-unknown-ok", "the test box is slow")
            self.assertEqual(rc, 1, "a hung touched test was lifted by a reason, and a hang is no flag's to lift (rc %r): %s" % (rc, text))
            self.assertIn("HANG", text, "the refusal after the reason does not name the hang: " + text)
            self.assertEqual(tl.pass_lines(text), [], "a hung touched test printed a PASS line under a reason: " + text)

    def test_a_disk_stop_in_a_touched_test_reads_unknown_and_no_reason_lifts_it(self):  # a disk stop reads as a hang does: unknown, never a FAIL
        self.push_commit("lane-t", {"lint/test_slow.py": logged_test(self.touched_log, "lint/test_slow.py")})
        self.use_ci_job(tl.PASSING, 0)
        real_sh = merge.sh

        def disk_stop_the_touched_test(args, *rest, **kwargs):  # the verdict's disk stop: exit 28 and its one DISK line
            if any(isinstance(a, str) and a.endswith("lint/test_slow.py") for a in args):
                return 28, tl.DISK_TEXT
            return real_sh(args, *rest, **kwargs)

        with unittest.mock.patch.object(merge, "sh", disk_stop_the_touched_test):
            rc, text = self.flagged("--lane-lint", "lane-t", "--touched-tests")
            self.assertEqual(rc, 1, "a disk-stopped touched test did not refuse (rc %r): %s" % (rc, text))
            self.assertNotIn("FAIL lint/test_slow.py", text, "a disk-stopped touched test is named as a FAIL: " + text)
            self.assertIn("are unknown, not a pass", text, "a disk-stopped touched test does not read as unknown: " + text)
            self.assertIn("DISK home", text, "the unknown does not name the disk stop: " + text)
            self.assertEqual(tl.pass_lines(text), [], "a disk-stopped touched test printed a PASS line: " + text)
            rc, text = self.flagged("--lane-lint", "lane-t", "--touched-tests", "--lint-unknown-ok", "the test box is slow")
            self.assertEqual(rc, 1, "a disk-stopped touched test was lifted by a reason (rc %r): %s" % (rc, text))
            self.assertNotIn("--lint-unknown-ok, reason: the test box is slow", text, "a reason was logged beside a disk stop: " + text)
            self.assertEqual(tl.pass_lines(text), [], "a disk-stopped touched test printed a PASS line under a reason: " + text)

    def test_a_long_touched_test_that_keeps_printing_is_never_cut_by_merge(self):
        """merge gives a touched test no time limit of its own. A run that goes on and prints is not cut: the tool's verdict stops only
        a silent run (decision hang-stop), so a limit from merge would cut a long test that is working."""
        self.push_commit("lane-l", {"lint/test_long.py": logged_test(self.touched_log, "lint/test_long.py")})
        self.use_ci_job(tl.PASSING, 0)
        real_sh = merge.sh
        limits = []  # the time limit each touched-test call was given: a limit here cuts the run

        def long_printing_test(args, *rest, **kwargs):  # the run prints as it goes, for as long as it runs: no call waits for a clock
            if any(isinstance(a, str) and a.endswith("lint/test_long.py") for a in args):
                if kwargs.get("timeout") is not None:
                    limits.append(kwargs.get("timeout"))
                    raise subprocess.TimeoutExpired(args, kwargs.get("timeout"))
                return 0, "progress\n" * 40
            return real_sh(args, *rest, **kwargs)

        with unittest.mock.patch.object(merge, "sh", long_printing_test):
            rc, text = self.flagged("--lane-lint", "lane-l", "--touched-tests")
        self.assertEqual(limits, [], "merge gave the touched test a time limit of %r s, which cuts a run that keeps printing" % (limits,))
        self.assertEqual(rc, 0, "a long touched test that keeps printing did not pass (rc %r): %s" % (rc, text))
        lines = tl.pass_lines(text)
        self.assertEqual(len(lines), 1, text)
        self.assertTrue(pass_has_counts(lines[0], 1, 0), "the PASS line does not name 1 run and 0 skipped: " + lines[0])

    def test_an_unloadable_selector_is_unknown_never_a_pass_and_only_a_reason_lifts_it(self):
        self.push_commit("lane-s", {
            ".github/scripts/touched-tests.py": "def broken(:\n",
            "lint/test_budget.py": logged_test(self.touched_log, "lint/test_budget.py", BUDGET),
        })
        self.use_ci_job(tl.PASSING, 0)
        rc, text = self.flagged("--lane-lint", "lane-s", "--touched-tests")
        self.assertEqual(rc, 1, "a selector that cannot be loaded did not refuse (rc %r): %s" % (rc, text))
        self.assertRegex(text, r"(?i)unknown", "a selector that cannot be loaded does not read as unknown: " + text)
        self.assertEqual(tl.pass_lines(text), [], "a selector that cannot be loaded printed a PASS line: " + text)
        self.assertEqual(self.touched_lines(), [], "a test ran with no selector loaded: " + text)
        rc, text = self.flagged("--lane-lint", "lane-s", "--touched-tests", "--lint-unknown-ok", "the selector is being fixed")
        self.assertEqual(rc, 0, "a selector that cannot be loaded was not lifted by a reason (rc %r): %s" % (rc, text))
        self.assertIn("the selector is being fixed", text, "the lifted selector read does not log its reason: " + text)
        self.assertEqual(tl.pass_lines(text), [], "a lifted selector read printed a PASS line: " + text)




    CHILD_WORKFLOW = ("name: checks\non: pull_request\njobs:\n  touched:\n    runs-on: ubuntu-latest\n    steps:\n"
                      "      - uses: swlshiv/claude-settings/actions/touched-tests@stable\n        with:\n          profile: home\n")

    def child_lane(self, test_tail, workflow=CHILD_WORKFLOW, test="tools/test_probe.py", on_main=None, also=None):
        """A child repo: main has no .github/scripts/touched-tests.py, and its workflow names the REPLAY_PROFILES entry `home`. lane-h
        edits `test`, a test of the named profile, which runs `test_tail` after it logs its run. on_main: more files of main.
        also: more files lane-h edits."""
        write = {".github/workflows/lane-touched-tests.yml": workflow} if workflow else {}
        write.update(on_main or {})
        self.push_tree_change("main", write=write, remove=[".github/scripts/touched-tests.py"])
        self.push_commit("lane-h", {test: logged_test(self.touched_log, test, test_tail), **(also or {})})
        self.use_ci_job(tl.PASSING, 0)

    DROPPED = ["ios/AppTests/ProbeTests.swift", "web/sub dir/deep.test.js"]  # tests the profile `home` does not pick

    def test_a_child_names_and_counts_each_edited_test_its_profile_does_not_pick(self):
        key = '  "touched":  # the draft job\n'  # a quoted and commented job key still names the profile
        self.assertIn("  touched:\n", self.CHILD_WORKFLOW)
        self.child_lane("", also={path: "// a test\n" for path in self.DROPPED},
                        workflow=self.CHILD_WORKFLOW.replace("  touched:\n", key))
        rc, text = self.flagged("--lane-lint", "lane-h", "--touched-tests")
        self.assertEqual(rc, 0, text)
        self.assertEqual(len(self.ran("tools/test_probe.py")), 1, text)  # the scope: the picked test still ran
        for path in self.DROPPED:
            self.assertIn(path, text, "the edited test %s was dropped with no line: %s" % (path, text))
        lines = tl.pass_lines(text)
        self.assertEqual(len(lines), 1, text)
        self.assertTrue(pass_has_counts(lines[0], 1, 2), "the PASS line does not name 1 run and 2 skipped: " + lines[0])

    def test_a_child_with_many_unpicked_tests_names_twelve_and_counts_them_all(self):
        dropped = ["ios/AppTests/Probe%02dTests.swift" % n for n in range(1, 16)]
        self.child_lane("", also={path: "// a test\n" for path in dropped})
        rc, text = self.flagged("--lane-lint", "lane-h", "--touched-tests")
        self.assertEqual(rc, 0, text)
        self.assertEqual(len([path for path in dropped if path in text]), 12, "not 12 of the 15 dropped tests are named: " + text)
        self.assertIn("and 3 more", text)
        lines = tl.pass_lines(text)
        self.assertEqual(len(lines), 1, text)
        self.assertTrue(pass_has_counts(lines[0], 1, 15), "the PASS line does not name 1 run and 15 skipped: " + lines[0])

    MAIL_WORKFLOW = CHILD_WORKFLOW.replace("profile: home", "profile: mailaudit")
    LOCKED = {"package.json": '{"name": "probe", "version": "1.0.0"}\n',
              "package-lock.json": '{"name": "probe", "version": "1.0.0", "lockfileVersion": 3, "packages": {}}\n',
              ".gitignore": "node_modules/\n"}
    PRESENT = "if (!fs.existsSync('node_modules/probe/index.js')) throw new Error('the install is missing');\n"
    # fails with no install, then as a check-ignore of a child's own test does when node_modules is a link: "beyond a symbolic link"
    INSTALLED = (PRESENT +
                 "const { execFileSync } = await import('node:child_process');\n"
                 "execFileSync('git', ['check-ignore', '-q', 'node_modules/probe/index.js'], { stdio: 'inherit' });\n")

    def npm_stub_on_path(self, body):
        """An `npm` on PATH that runs the shell `body`. -> the patch that puts it on PATH."""
        bindir = os.path.join(self.t, "npm-bin")
        os.makedirs(bindir, exist_ok=True)
        stub = os.path.join(bindir, "npm")
        tm.put(stub, "#!/bin/sh\n" + body + "\n")
        os.chmod(stub, 0o755)
        return unittest.mock.patch.dict(os.environ, {"PATH": bindir + os.pathsep + os.environ.get("PATH", "")})

    def test_a_child_test_that_fails_on_a_linked_node_modules_passes_on_the_shared_install(self):
        self.child_lane(self.INSTALLED, workflow=self.MAIL_WORKFLOW, test="test/probe.test.mjs", on_main=self.LOCKED)
        with self.npm_stub_on_path("mkdir -p node_modules/probe && : > node_modules/probe/index.js"):
            rc, text = self.flagged("--lane-lint", "lane-h", "--touched-tests")
        self.assertEqual(rc, 0, "a child test that needs a real node_modules folder failed on the shared install: " + text)
        self.assertEqual(len(self.ran("test/probe.test.mjs")), 1, text)

    def test_a_mutation_report_profile_runs_its_test_on_a_node_modules_already_in_the_tree(self):
        workflow = self.MAIL_WORKFLOW.replace("actions/touched-tests@", "actions/mutation-report@")
        self.child_lane(self.PRESENT, workflow=workflow, test="test/probe.test.mjs",  # main tracks the folder: a real one in the tree
                        on_main=dict(self.LOCKED, **{"node_modules/probe/index.js": "// installed\n", ".gitignore": "other/\n"}))
        with self.npm_stub_on_path("echo 'no second install' >&2; exit 1"):
            rc, text = self.flagged("--lane-lint", "lane-h", "--touched-tests")
        self.assertEqual(rc, 0, "a mutation-report profile did not run its test on the tree's own install: " + text)
        self.assertEqual(len(self.ran("test/probe.test.mjs")), 1, text)

    def shared_run_stopped(self, outcome):
        """mutate_shared.run_in_group, the shared path's child run, where the run of tools/test_probe.py ends as `outcome` does. A hang
        is its real answer for one: no HANG line in the output, so the case needs no clock. -> the patch."""
        import mutate_shared
        real = mutate_shared.run_in_group

        def run(command, *rest, **kwargs):
            if any(str(a).endswith("test_probe.py") for a in command):
                return outcome()
            return real(command, *rest, **kwargs)
        return unittest.mock.patch.object(mutate_shared, "run_in_group", run)

    def test_a_hung_child_test_is_lifted_by_no_reason(self):
        self.child_lane("")
        with self.shared_run_stopped(lambda: (-9, "", True)):
            rc, text = self.flagged("--lane-lint", "lane-h", "--touched-tests", "--lint-unknown-ok", "the box is slow")
        self.assertIn("test_probe.py", text, "the hung test is not named: " + text)  # the scope: the patched run was reached
        self.assertEqual(rc, 1, "--lint-unknown-ok lifted a hung child test: " + text)
        self.assertRegex(text, r"(?i)hang", text)
        self.assertEqual(tl.pass_lines(text), [], text)

    def test_a_child_read_that_breaks_after_a_failed_test_keeps_the_fail_and_the_unpicked_lines(self):
        self.child_lane("raise AssertionError('the child test fails')\n",
                        also={"tools/test_zz.py": "# second suite\n", self.DROPPED[0]: "// a test\n"})
        import mutate_shared
        real = mutate_shared.run_in_group

        def run(command, *rest, **kwargs):
            if any(str(a).endswith("test_zz.py") for a in command):
                raise RuntimeError("the reader broke")
            return real(command, *rest, **kwargs)
        with unittest.mock.patch.object(mutate_shared, "run_in_group", run):
            rc, text = self.flagged("--lane-lint", "lane-h", "--touched-tests", "--lint-unknown-ok", "the box lacks it")
        self.assertEqual(len(self.ran("tools/test_probe.py")), 1, text)  # the scope: the failing test ran first
        self.assertIn("the reader broke", text, "the second suite's break was not reached: " + text)
        self.assertEqual(rc, 1, "a reason lifted a failed test, so the FAIL became an unknown: " + text)
        self.assertIn("the child test fails", text)
        self.assertIn(self.DROPPED[0], text, "the unpicked edited test lost its line: " + text)

    def test_a_child_test_that_cannot_start_is_still_lifted_by_a_reason(self):  # control: green on the old code
        self.child_lane("")

        def cannot_start():
            raise OSError("no such interpreter")
        with self.shared_run_stopped(cannot_start):
            rc, text = self.flagged("--lane-lint", "lane-h", "--touched-tests", "--lint-unknown-ok", "the box lacks it")
        self.assertIn("test_probe.py", text, text)
        self.assertEqual(rc, 0, text)

    def test_a_child_with_no_selector_of_its_own_runs_its_edited_test_by_the_shared_one(self):
        self.child_lane("")
        rc, text = self.flagged("--lane-lint", "lane-h", "--touched-tests")
        self.assertEqual(rc, 0, "a child with no selector of its own did not pass its touched test (rc %r): %s" % (rc, text))
        self.assertEqual(len(self.ran("tools/test_probe.py")), 1, text)
        lines = tl.pass_lines(text)
        self.assertEqual(len(lines), 1, text)
        self.assertTrue(pass_has_counts(lines[0], 1, 0), "the PASS line does not name 1 run and 0 skipped: " + lines[0])

    def test_a_child_with_no_selector_of_its_own_fails_on_its_failing_edited_test(self):
        self.child_lane("raise AssertionError('the child test fails')\n")
        rc, text = self.flagged("--lane-lint", "lane-h", "--touched-tests")
        self.assertEqual(rc, 1, text)
        self.assertTrue(any("FAIL" in line and "tools/test_probe.py" in line for line in text.splitlines()),
                        "the refusal does not name the child's failing test: " + text)
        self.assertIn("the child test fails", text)

    def test_a_child_with_no_selector_and_no_profile_stays_unknown(self):  # control: green on the old code
        self.child_lane("", workflow=None)
        rc, text = self.flagged("--lane-lint", "lane-h", "--touched-tests")
        self.assertEqual(rc, 1, text)
        self.assertRegex(text, r"(?i)unknown", text)
        self.assertEqual(tl.pass_lines(text), [], text)

    def push_tree_change(self, branch, write=None, remove=()):
        """Push one commit on `branch`, made from origin/main: each path of `remove` deleted with git rm, each of `write` ({path: text}) written.
        -> the pushed sha."""
        o = self.other
        tm.sh(o, "git", "fetch", "-q", "origin")
        tm.sh(o, "git", "checkout", "-q", "-B", branch, "origin/main")
        for path in remove:
            tm.sh(o, "git", "rm", "-q", path)
        for path, text in (write or {}).items():
            tm.put(os.path.join(o, path), text)
        tm.sh(o, "git", "add", "-A")
        tm.sh(o, "git", "commit", "-q", "-m", branch + ": one commit")
        tm.sh(o, "git", "push", "-q", "origin", branch)
        return tm.sh(o, "git", "rev-parse", "HEAD")

    def push_selector_override(self, lane, def_text):
        """Push `lane` whose selector is the real one plus `def_text`: a definition that overrides one of the selector's functions. The lint
        tree loads the lane's own selector, so the override is what run_touched_tests calls. The lane also touches a test that holds."""
        with open(SELECTOR, encoding="utf-8") as f:
            selector = f.read()
        self.push_commit(lane, {
            ".github/scripts/touched-tests.py": selector + "\n\n" + def_text,
            "lint/test_budget.py": logged_test(self.touched_log, "lint/test_budget.py", BUDGET),
        })

    def assert_unknown_then_lifted(self, lane, cause):
        """The lane's touched-test stage reads unknown: it refuses without a reason, with no PASS line, and a reason lifts it. `cause` names
        the fault in every message. An exception that escapes merge fails the case by name."""
        self.use_ci_job(tl.PASSING, 0)
        rc, text = self.flagged_or_fail("--lane-lint", lane, "--touched-tests")
        self.assertEqual(rc, 1, "%s did not refuse as unknown (rc %r): %s" % (cause, rc, text))
        self.assertRegex(text, r"(?i)unknown", "%s does not read as unknown: %s" % (cause, text))
        self.assertEqual(tl.pass_lines(text), [], "%s printed a PASS line: %s" % (cause, text))
        rc, text = self.flagged_or_fail("--lane-lint", lane, "--touched-tests", "--lint-unknown-ok", "the selector is being fixed")
        self.assertEqual(rc, 0, "%s was not lifted by a reason (rc %r): %s" % (cause, rc, text))
        self.assertIn("the selector is being fixed", text, "%s did not log its lifting reason: %s" % (cause, text))
        self.assertEqual(tl.pass_lines(text), [], "%s printed a PASS line once lifted: %s" % (cause, text))

    def test_a_touched_test_with_a_non_ascii_name_that_fails_refuses_the_batch(self):
        name = "lint/test_ünï.py"  # git quotes this name in `diff --name-only` and `ls-files` unless they run with -z
        self.push_commit("lane-u", {name: logged_test(self.touched_log, name, "raise AssertionError('marker-unicode-fail')\n")})
        self.use_ci_job(tl.PASSING, 0)
        rc, text = self.flagged("--lane-lint", "lane-u", "--touched-tests")
        self.assertEqual(rc, 1, "a failing touched test with a non-ASCII name passed (rc %r): %s" % (rc, text))
        self.assertTrue(any("FAIL" in line and name in line for line in text.splitlines()),
                        "the refusal does not name the non-ASCII touched test %s: %s" % (ascii(name), text))
        self.assertIn("marker-unicode-fail", text, "the refusal lacks the non-ASCII test's last output: " + text)

    def test_a_touched_test_with_a_space_in_its_name_that_fails_refuses_the_batch(self):
        name = "lint/test_two words.py"
        self.push_commit("lane-w", {name: logged_test(self.touched_log, name, "raise AssertionError('marker-space-fail')\n")})
        self.use_ci_job(tl.PASSING, 0)
        rc, text = self.flagged("--lane-lint", "lane-w", "--touched-tests")
        self.assertEqual(rc, 1, "a failing touched test with a space in its name passed (rc %r): %s" % (rc, text))
        self.assertTrue(any("FAIL" in line and name in line for line in text.splitlines()),
                        "the refusal does not name the touched test with a space %s: %s" % (ascii(name), text))

    def test_a_powershell_touched_test_runs_under_pwsh_when_pwsh_is_on_the_path(self):
        self.push_commit("lane-q", {"lint/widget.test.ps1": logged_test(self.touched_log, "lint/widget.test.ps1")})
        self.use_ci_job(tl.PASSING, 0)
        with self.pwsh_stub_on_path():
            rc, text = self.flagged("--lane-lint", "lane-q", "--touched-tests")
        self.assertEqual(rc, 0, "a batch whose only touched test is a .ps1 was refused with pwsh on the PATH (rc %r): %s" % (rc, text))
        self.assertNotIn("skip lint/widget.test.ps1", text, "a .ps1 was skipped although pwsh is on the PATH: " + text)
        calls = []
        if os.path.exists(self.pwsh_log):
            with open(self.pwsh_log, encoding="utf-8") as f:
                calls = f.read().splitlines()
        self.assertTrue(any("lint/widget.test.ps1" in call for call in calls),
                        "pwsh was on the PATH, yet no pwsh run named the .ps1 test: " + text)
        lines = tl.pass_lines(text)
        self.assertEqual(len(lines), 1, text)
        self.assertTrue(pass_has_counts(lines[0], 1, 0), "the PASS line does not name 1 run and 0 skipped: " + lines[0])

    def test_a_missing_interpreter_at_run_time_is_unknown_and_lifted_by_a_reason_not_a_traceback(self):
        self.push_commit("lane-m", {"lint/test_budget.py": logged_test(self.touched_log, "lint/test_budget.py", BUDGET)})
        self.use_ci_job(tl.PASSING, 0)
        real_sh = merge.sh

        def no_interpreter(args, *rest, **kwargs):  # the program is gone between the selection and the run
            if any(isinstance(a, str) and a.endswith("lint/test_budget.py") for a in args):
                raise FileNotFoundError(2, "No such file or directory", args[0])
            return real_sh(args, *rest, **kwargs)

        with unittest.mock.patch.object(merge, "sh", no_interpreter):
            rc, text = self.flagged_or_fail("--lane-lint", "lane-m", "--touched-tests")
            self.assertEqual(rc, 1, "a touched test whose interpreter was missing did not refuse (rc %r): %s" % (rc, text))
            self.assertRegex(text, r"(?i)unknown", "a missing interpreter does not read as unknown: " + text)
            self.assertEqual(tl.pass_lines(text), [], "a missing interpreter printed a PASS line: " + text)
            rc, text = self.flagged_or_fail("--lane-lint", "lane-m", "--touched-tests", "--lint-unknown-ok", "node is not on this box")
            self.assertEqual(rc, 0, "a missing interpreter was not lifted by a reason (rc %r): %s" % (rc, text))
            self.assertIn("node is not on this box", text, "the lifted missing interpreter does not log its reason: " + text)

    def test_a_selector_whose_candidates_raises_is_unknown_not_a_traceback(self):
        self.push_selector_override("lane-c", "def candidates(path, tracked):\n    raise RuntimeError('selector candidates broke')\n")
        self.assert_unknown_then_lifted("lane-c", "a selector whose candidates() raises")

    def test_a_selector_whose_reason_raises_is_unknown_not_a_traceback(self):
        self.push_selector_override("lane-r", "def reason(path, table):\n    raise RuntimeError('selector reason broke')\n")
        self.assert_unknown_then_lifted("lane-r", "a selector whose reason() raises")


    def test_a_lane_that_deletes_a_test_and_its_module_passes_and_runs_no_deleted_path(self):
        """A deleted test path is still a test name, so candidates() returns it, and the run of it fails "can't open file". The deleted path
        is never selected: the lane passes, no test runs, and the PASS line counts 0 run and 0 skipped."""
        self.push_tree_change("main", write={"lib/old.py": OLD_MODULE, "lib/test_old.py": logged_test(self.touched_log, "lib/test_old.py", OLD_CHECK)})
        self.push_tree_change("lane-d", remove=["lib/test_old.py", "lib/old.py"])
        self.use_ci_job(tl.PASSING, 0)
        rc, text = self.flagged("--lane-lint", "lane-d", "--touched-tests")
        self.assertEqual(rc, 0, "a lane that deletes a test and its module was refused, so the deleted test path was selected and run: rc %r: %s" % (rc, text))
        self.assertEqual(self.ran("lib/test_old.py"), [], "the deleted test path ran in the lint tree")
        lines = tl.pass_lines(text)
        self.assertEqual(len(lines), 1, text)
        self.assertTrue(pass_has_counts(lines[0], 0, 0), "the PASS line does not name 0 run and 0 skipped: " + lines[0])

    def test_a_lane_that_renames_a_test_passes_and_runs_only_the_new_path(self):
        """A rename is a deleted path and a new one. The deleted path is never selected: the lane passes, the renamed test runs once in the
        lint tree, and the PASS line counts 1 run and 0 skipped."""
        self.push_tree_change("main", write={"lib/test_moved.py": logged_test(self.touched_log, "lib/test_moved.py")})
        self.push_tree_change("lane-e", remove=["lib/test_moved.py"], write={"lib/test_renamed.py": logged_test(self.touched_log, "lib/test_renamed.py")})
        self.use_ci_job(tl.PASSING, 0)
        rc, text = self.flagged("--lane-lint", "lane-e", "--touched-tests")
        self.assertEqual(rc, 0, "a lane that renames a test was refused, so the deleted path was selected and run: rc %r: %s" % (rc, text))
        self.assertEqual(self.ran("lib/test_moved.py"), [], "the renamed-away test path ran in the lint tree")
        runs = self.ran("lib/test_renamed.py")
        self.assertEqual(len(runs), 1, "the renamed test ran %d times, want once: %s" % (len(runs), text))
        self.assertEqual(runs[0][2], self.lint_tree(), "the renamed test did not run in the lint tree: " + "\t".join(runs[0]))
        lines = tl.pass_lines(text)
        self.assertEqual(len(lines), 1, text)
        self.assertTrue(pass_has_counts(lines[0], 1, 0), "the PASS line does not name 1 run and 0 skipped: " + lines[0])

    MOVED = "lint/test_moved.py"  # a test the batch's head changes and main then renames or deletes
    MOVED_TO = "lint/test_renamed.py"  # where main renames MOVED

    clash = tl.CrossMeasure.clash  # the merge-tree precondition, read in the second clone: CrossMeasure's
    assert_conflict_line_names = tl.CrossMeasure.assert_conflict_line_names  # the conflict line names the base: CrossMeasure's

    def rename_on(self, branch, start, old, new):
        """Move `old` to `new` in one commit on `branch`, cut from `start` in the second clone, and push it. -> the commit's sha."""
        o = self.other
        tm.sh(o, "git", "fetch", "-q", "origin")
        tm.sh(o, "git", "checkout", "-q", "-B", branch, start)
        tm.sh(o, "git", "mv", old, new)
        tm.sh(o, "git", "commit", "-q", "-m", "%s: %s moves to %s" % (branch, old, new))
        tm.sh(o, "git", "push", "-q", "origin", branch)
        return tm.sh(o, "git", "rev-parse", "HEAD")

    def remove_on(self, branch, start, path):
        """Delete `path` in one commit on `branch`, cut from `start` in the second clone, and push it. -> the commit's sha."""
        o = self.other
        tm.sh(o, "git", "fetch", "-q", "origin")
        tm.sh(o, "git", "checkout", "-q", "-B", branch, start)
        tm.sh(o, "git", "rm", "-q", path)
        tm.sh(o, "git", "commit", "-q", "-m", "%s: %s deleted" % (branch, path))
        tm.sh(o, "git", "push", "-q", "origin", branch)
        return tm.sh(o, "git", "rev-parse", "HEAD")

    def batch_changes_moved(self):
        """main gains MOVED, and the batch's head (PR 7, the integration of lane-m) changes it. -> the head's sha."""
        self.push_commit("main", {self.MOVED: logged_test(self.touched_log, self.MOVED, "")})
        self.push_commit("lane-m", {self.MOVED: logged_test(self.touched_log, self.MOVED, "assert True\n")})
        return self.push_integration(["lane-m"])

    def test_a_touched_test_that_main_renames_is_skipped_with_a_line_that_says_why(self):
        head = self.batch_changes_moved()
        self.rename_on("main", "origin/main", self.MOVED, self.MOVED_TO)
        self.assertEqual(self.listed("origin/main", self.MOVED), "", "precondition: main still holds the test, so the case probes nothing")
        self.assertEqual(self.clash(head, "origin/main"), "clean", "precondition: the head does not merge clean with main, so the case probes nothing")
        self.use_ci_job(tl.PASSING, 0)
        rc, text = self.flagged("--lane-lint", "7", "--touched-tests")
        self.assertEqual(rc, 0, "--touched-tests refused a batch whose touched test main renamed: " + text)
        self.assertIn("skip %s: the head changes it, but the merge with main no longer has it" % self.MOVED, text.splitlines(),
                      "the renamed test prints no skip line that says why it is not run: " + text)
        self.assertEqual(self.touched_lines(), [], "a test the merge no longer holds ran: " + text)
        self.assertEqual(len(tl.pass_lines(text)), 1, text)

    def test_a_touched_test_that_main_deletes_fails_the_conflict_and_runs_no_step(self):
        head = self.batch_changes_moved()
        self.remove_on("main", "origin/main", self.MOVED)
        self.assertEqual(self.clash(head, "origin/main"), "conflict", "precondition: the head merges clean with main, so the case probes nothing")
        self.use_ci_job(tl.PASSING, 0)
        rc, text = self.flagged("--lane-lint", "7", "--touched-tests")
        self.assertEqual(rc, 1, "a touched test that main deletes passed the lane: " + text)
        self.assertEqual(tl.pass_lines(text), [], "a touched test that main deletes printed a PASS line: " + text)
        self.assert_conflict_line_names(text, "main", "the refusal")
        self.assertEqual(self.lint_calls(), [], "the lint ran beside a conflict over a touched test: " + text)

    def test_a_touched_test_the_lane_itself_deletes_prints_no_skip_line(self):  # the control
        self.push_commit("main", {self.MOVED: logged_test(self.touched_log, self.MOVED, "")})
        self.remove_on("lane-d", "origin/main", self.MOVED)
        head = self.push_integration(["lane-d"])
        self.assertEqual(self.listed(head, self.MOVED), "", "precondition: the head still holds the test the lane deleted, so the case probes nothing")
        self.assertEqual(self.listed("origin/main", self.MOVED), self.MOVED, "precondition: main lacks the test, so the case probes nothing")
        self.use_ci_job(tl.PASSING, 0)
        rc, text = self.flagged("--lane-lint", "7", "--touched-tests")
        self.assertEqual(rc, 0, "--touched-tests refused a batch whose lane deleted a test: " + text)
        self.assertEqual(len(tl.pass_lines(text)), 1, text)
        self.assertNotRegex(text, r"skip %s:" % re.escape(self.MOVED), "a test the lane itself deleted prints a skip line: " + text)

    def test_a_failing_touched_test_behind_main_pushes_nothing(self):
        old = self.push_lane({"lint/test_budget.py": logged_test(self.touched_log, "lint/test_budget.py", "raise AssertionError('the behind-main touched test failed')\n")})
        tip = self.head("main")
        self.assertFalse(self.contains(old, tip), "precondition: the head holds origin/main's tip, so the case probes nothing")
        self.use_ci_job(tl.PASSING, 0)
        rc, text = self.flagged("--lane-lint", "7", "--touched-tests")
        self.assertEqual(rc, 1, "a failing touched test on a PR behind main did not refuse (rc %r): %s" % (rc, text))
        self.assertTrue(any("FAIL" in line and "lint/test_budget.py" in line for line in text.splitlines()),
                        "the refusal does not name the failing touched test: " + text)
        self.assertEqual(tl.pass_lines(text), [], "the refused PR printed a PASS line: " + text)
        self.assertEqual(self.head("feat"), old, "the refused PR moved origin's branch: " + text)
        self.assertEqual(self.host.posted, [], "the refused PR posted a lane-lint comment: " + text)
        runs = self.lint_calls()
        self.assertEqual(len(runs), 1, "the lint ran %d times, want once: %s" % (len(runs), text))
        self.assert_lint_tree_merges(runs[0]["head"], old, "main", text=text)

    def test_a_touched_test_that_cannot_start_is_unknown_and_lifted_behind_main_pushes_nothing(self):
        old = self.push_lane({"lint/test_budget.py": logged_test(self.touched_log, "lint/test_budget.py", BUDGET)})
        tip = self.head("main")
        self.assertFalse(self.contains(old, tip), "precondition: the head holds origin/main's tip, so the case probes nothing")
        self.use_ci_job(tl.PASSING, 0)
        real_sh = merge.sh

        def fail_to_start_the_touched_test(args, *rest, **kwargs):  # the touched test's interpreter cannot be started: an OSError, which reads as unknown and a reason lifts
            if any(isinstance(a, str) and a.endswith("lint/test_budget.py") for a in args):
                raise OSError("the interpreter could not be started")
            return real_sh(args, *rest, **kwargs)

        with unittest.mock.patch.object(merge, "sh", fail_to_start_the_touched_test):
            rc, text = self.flagged("--lane-lint", "7", "--touched-tests")
            self.assertEqual(rc, 1, "a touched test that cannot start did not refuse without a reason (rc %r): %s" % (rc, text))
            self.assertRegex(text, r"(?i)unknown", "a touched test that cannot start does not read as unknown: " + text)
            self.assertEqual(self.head("feat"), old, "an unknown touched test without a reason moved origin's branch: " + text)
            self.forget_saved_passes()
            rc, text = self.flagged("--lane-lint", "7", "--touched-tests", "--lint-unknown-ok", "the test runner is being fixed")
        self.assertEqual(rc, 0, "the unknown touched test was not lifted by a reason (rc %r): %s" % (rc, text))
        self.assertEqual(tl.pass_lines(text), [], "a lifted unknown touched test printed a PASS line: " + text)
        self.assertEqual(self.head("feat"), old, "a lifted unknown touched test moved origin's branch: " + text)
        self.assertEqual(self.host.posted, [], "a lifted unknown touched test posted a lane-lint comment: " + text)
        self.assertEqual(len(self.lint_calls()), 1, "a lifted unknown touched test did not run the lint once: " + text)
        self.assert_lint_tree_merges(self.lint_calls()[0]["head"], old, "main", tip=tip, text=text)


if __name__ == "__main__":
    unittest.main()
