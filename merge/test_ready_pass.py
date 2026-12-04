"""Suite for the ready pass's open-PR clash read: the clash is read before any ci-job run.

Cases run merge.run_ready_checks, the draft step's entry, with merge.ci_job_run, the clash read and the debt read stubbed.
Why a new suite: merge/test_merge.py cannot run on the machine that writes these cases, and a push to a branch starts no checks run,
so this small suite is the one that runs alone and shows its red here. It shares no fixture with test_merge.py. The seam is
merge.ci_job_run, not ReadyChecksRun's helper, because that helper lives in the file this machine must not run.

Cases:
- ClashReadFirst.test_a_counted_clash_refuses_before_any_ci_job_run (red on the old code): a clash that fails or reads unknown refuses
  with 0 ci-job calls. The printed rows name the clash and one `not run NAME` line per ready check and for `debt retire`.
- ClashReadFirst.test_a_clean_clash_read_runs_every_ready_check (control): a clean clash read runs each ready check once.
- ClashReadFirst.test_a_failing_no_suite_check_starts_no_suite_and_prints_not_run_lines (red on the old code): a no-suite check that
  fails stops the pass before any suite check starts; each suite check and `debt retire` print one `not run` line.
- ClashReadFirst.test_when_the_no_suite_checks_pass_the_suites_run (control): with every no-suite check passing, the suites run.
- ClashReadFirst.test_cheap_lints_rows_keep_their_order_after_a_failing_no_suite_check (pin): pre_ready_rows with no pre, the call
  bin/cheap-lints makes, runs every row in the order given and never passes --cheap-first.
- ClashReadFirst.test_fast_checks_keeps_its_order_after_a_failing_no_suite_check (pin): merge --fast-checks runs its suites after a
  failing no-suite check, as before, and still runs debt retire.
Temp files: each case's folder sits under this run's folder (lint/_test_temp.py); CLAUDE_CONFIG_DIR points into it, so no case
reads or writes the real ~/.claude.
"""
import contextlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
import unittest.mock as mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import merge  # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "lint"))
import _test_git  # noqa: E402,F401  test-run signing opt-out (lint/_test_git.py)
import _test_temp  # noqa: E402  test-temp-standard: this suite's folders come from the run folder (lint/_test_temp.py)

RUN_FOLDER = _test_temp.run_folder()  # one run folder for the module; every case's folder is made in it
CHECKS = ["check invariants", "lint:records page"]  # two jobs: `checks` and `lint`
SUITE = "check invariants"  # a suite check: its step runs a test file
NO_SUITE = "Rules and records move together"  # a no-suite check: its step runs no test file
ONE_JOB = [SUITE, NO_SUITE]  # one job, `checks`, with the suite listed ahead of the no-suite check
READY_PREFIX = merge.READY_PASS_FMT.split(" (")[0]  # "merge: the ready checks"
NOT_RUN_LINE = "not run %s: a cheaper ready check failed first"  # the line each check the cheap-first stop did not run prints


def git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)


def make_repo(folder):
    """A one-commit repo on main, the tree a ready pass reads (run_ready_checks prints its HEAD)."""
    wt = tempfile.mkdtemp(dir=folder)
    git(wt, "init", "-q")
    git(wt, "checkout", "-q", "-B", "main")
    with open(os.path.join(wt, "a.txt"), "w", encoding="utf-8") as f:
        f.write("a\n")
    git(wt, "add", "-A")
    git(wt, "-c", "user.name=test", "-c", "user.email=test@example.invalid", "commit", "-qm", "a")
    return wt


def steps_of(call):
    return [call[i + 1] for i, a in enumerate(call) if a == "--step"]


def fake_ci_job_run(calls, started=None, suites=(), fails=()):
    """Stands for merge.ci_job_run: records each call's argv and each step it starts (started). A step in `fails` FAILs, the rest PASS.
    With --cheap-first, the steps not in `suites` run first, and a suite step does not start once a no-suite step has failed: it prints
    one `not run` line instead, as bin/ci-job does. Without the option the steps run in the order given."""
    def run(wt, *args, raw=None, **_kw):
        calls.append(list(args))
        names = steps_of(args)
        cheap_first = "--cheap-first" in args
        order = [s for s in names if s not in suites] + [s for s in names if s in suites] if cheap_first else names
        lines, failed = [], False
        for s in order:
            if cheap_first and s in suites and failed:
                lines.append(NOT_RUN_LINE % s)
                continue
            if started is not None:
                started.append(s)
            failed = failed or s in fails
            lines.append(("FAIL %s: broke" if s in fails else "PASS %s") % s)
        if raw is not None:
            raw.extend(lines)
        if failed:
            return "fail", [l for l in lines if l.startswith("FAIL")], [], False
        return "pass", [], [], False
    return run


class ReadyPassCase(unittest.TestCase):
    """Each case: its own folder, CLAUDE_CONFIG_DIR isolated under it, and one repo. run_pass is the one home of the stubs."""

    def setUp(self):
        self.case = tempfile.mkdtemp(dir=RUN_FOLDER)
        self.addCleanup(shutil.rmtree, self.case, True)
        cm = _test_temp.isolated_config(self.case)
        cm.__enter__()
        self.addCleanup(cm.__exit__, None, None, None)
        self.wt = make_repo(self.case)

    def run_with(self, action, pre=None, clash=("pass", "open-PR clash", ""), checks=CHECKS, suites=(), fails=()):
        """Runs action(wt, checks, pre) on the repo with the ci-job run, the clash read and the debt read stubbed. suites and fails are
        the fake's (fake_ci_job_run). -> a namespace: result (what action returned), refusal (the Stop it raised, or None), calls (ci-job
        argv lists), started (the steps the fake started, in order), clash_calls, debt_calls, printed (every say line)."""
        calls, clash_calls, debt_calls, printed, started = [], [], [], [], []

        def clash_stub(*_a, **_k):
            clash_calls.append(1)
            return clash

        def debt_stub(*_a, **_k):
            debt_calls.append(1)
            return ("pass", "debt retire", "")

        def say_spy(*lines):
            printed.extend(lines)

        result, refusal = None, None
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(merge, "ci_job_run", fake_ci_job_run(calls, started, suites, fails)))
            stack.enter_context(mock.patch.object(merge, "clash_verdict", clash_stub))
            stack.enter_context(mock.patch.object(merge, "debt_verdict", debt_stub))
            stack.enter_context(mock.patch.object(merge, "say", say_spy))
            try:
                result = action(self.wt, checks, pre)
            except merge.Stop as e:
                refusal = e
        return types.SimpleNamespace(result=result, refusal=refusal, calls=calls, started=started, clash_calls=clash_calls,
                                     debt_calls=debt_calls, printed=printed)

    def run_pass(self, pre=None, clash=("pass", "open-PR clash", ""), checks=CHECKS, suites=(), fails=()):
        """merge.run_ready_checks, the draft step's entry, on the repo (run_with)."""
        return self.run_with(lambda wt, names, pre_: merge.run_ready_checks(wt, 7, "main", names, pre=pre_), pre, clash, checks, suites, fails)

    def fast_checks_action(self, wt, names, _pre):
        """merge --fast-checks on the repo: the dry merge is the repo itself, and its drop is a no-op. Its refusal text goes to stderr, kept out of the run."""
        with mock.patch.object(merge, "open_merge_worktree", return_value=(None, wt)), mock.patch.object(merge, "drop_worktree"), \
                contextlib.redirect_stderr(io.StringIO()):
            return merge.fast_checks(wt, {"merge": {"readyChecks": names}}, 7, None, {"base": "main", "head": "h1", "body": ""})


class ClashReadFirst(ReadyPassCase):
    def test_a_counted_clash_refuses_before_any_ci_job_run(self):
        pre = (self.wt, None, {"head": "h1", "body": ""})
        for verdict, expected in (("fail", merge.LintFail), ("unknown", merge.Stop)):
            with self.subTest(verdict=verdict):
                run = self.run_pass(pre=pre, clash=(verdict, "open-PR clash", "two open PRs touch the same file"))
                self.assertEqual(len(run.clash_calls), 1, "the clash read did not run once: %d call(s)" % len(run.clash_calls))
                self.assertEqual(run.calls, [], "a %s clash ran %d ci-job call(s) before it refused" % (verdict, len(run.calls)))
                self.assertTrue(any(l.startswith(verdict + " open-PR clash") for l in run.printed), "the clash row is not printed: %r" % run.printed)
                not_run = [l[len("not run "):].split(": ", 1)[0] for l in run.printed if l.startswith("not run ")]
                self.assertEqual(sorted(not_run), sorted([*CHECKS, "debt retire"]), "the not-run lines are not one per ready check and debt retire: %r" % not_run)
                self.assertIs(type(run.refusal), expected, "the refusal type changed for a %s clash: %r" % (verdict, run.refusal))

    def test_a_clean_clash_read_runs_every_ready_check(self):
        run = self.run_pass(pre=(self.wt, None, {"head": "h1", "body": ""}))
        self.assertIsNone(run.refusal, "a clean clash read refused the pass: %s" % run.refusal)
        self.assertEqual(len(run.calls), 2, "the ready checks did not run one ci-job call per job: %r" % run.calls)
        self.assertEqual(sorted(s for c in run.calls for s in steps_of(c)), sorted(["check invariants", "records page"]), "a ready check did not run: %r" % run.calls)
        self.assertTrue(any(l.startswith(READY_PREFIX) and " pass on " in l for l in run.printed), "no ready-pass line printed: %r" % run.printed)

    def test_a_failing_no_suite_check_starts_no_suite_and_prints_not_run_lines(self):
        pre = (self.wt, None, {"head": "h1", "body": ""})
        run = self.run_pass(pre=pre, checks=ONE_JOB, suites=(SUITE,), fails=(NO_SUITE,))
        self.assertIn(NO_SUITE, run.started, "the no-suite check did not start: %r" % run.started)  # the trigger ran first
        self.assertNotIn(SUITE, run.started, "the suite check started after a no-suite check failed: %r" % run.started)
        for name in (SUITE, "debt retire"):
            self.assertIn(NOT_RUN_LINE % name, run.printed, "no `not run` line for %r: %r" % (name, run.printed))
        self.assertEqual(run.debt_calls, [], "the debt retire check ran after a no-suite check failed")
        self.assertIs(type(run.refusal), merge.LintFail, "the pass did not refuse with a LintFail: %r" % run.refusal)

    def test_when_the_no_suite_checks_pass_the_suites_run(self):  # the control
        pre = (self.wt, None, {"head": "h1", "body": ""})
        run = self.run_pass(pre=pre, checks=ONE_JOB, suites=(SUITE,))
        self.assertIsNone(run.refusal, "a pass whose checks all passed refused: %s" % run.refusal)
        self.assertEqual(sorted(run.started), sorted(ONE_JOB), "a ready check did not run: %r" % run.started)
        self.assertEqual(len(run.debt_calls), 1, "the debt retire check did not run once: %d call(s)" % len(run.debt_calls))
        self.assertEqual([l for l in run.printed if l.startswith("not run ")], [], "a passing pass printed a not-run line: %r" % run.printed)
        self.assertTrue(any(l.startswith(READY_PREFIX) and " pass on " in l for l in run.printed), "no ready-pass line printed: %r" % run.printed)

    def test_cheap_lints_rows_keep_their_order_after_a_failing_no_suite_check(self):  # the pin: bin/cheap-lints calls pre_ready_rows with no pre
        run = self.run_with(lambda wt, names, pre: merge.pre_ready_rows(wt, 0, "main", names, pre, ""), checks=ONE_JOB, suites=(SUITE,),
                            fails=(NO_SUITE,))
        self.assertEqual(run.started, ONE_JOB, "the rows did not run every check, in the order given, after a failing check: %r" % run.started)
        self.assertEqual([c for c in run.calls if "--cheap-first" in c], [], "the rows passed --cheap-first to ci-job: %r" % run.calls)
        self.assertEqual([l for l in run.printed if l.startswith("not run ")], [], "the rows printed a not-run line: %r" % run.printed)

    def test_fast_checks_keeps_its_order_after_a_failing_no_suite_check(self):  # the pin: merge --fast-checks runs its suites as today
        run = self.run_with(self.fast_checks_action, checks=ONE_JOB, suites=(SUITE,), fails=(NO_SUITE,))
        self.assertEqual(run.result, 1, "--fast-checks did not exit 1 on a failing check: %r" % run.result)
        self.assertEqual(run.started, ONE_JOB, "--fast-checks did not run its suite after the failing check, as today: %r" % run.started)
        self.assertEqual(len(run.debt_calls), 1, "--fast-checks did not run debt retire once: %d call(s)" % len(run.debt_calls))
        self.assertEqual([c for c in run.calls if "--cheap-first" in c], [], "--fast-checks passed --cheap-first to ci-job: %r" % run.calls)
        self.assertEqual([l for l in run.printed if l.startswith("not run ")], [], "--fast-checks printed a not-run line: %r" % run.printed)


if __name__ == "__main__":
    unittest.main()
