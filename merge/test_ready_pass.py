"""Suite for the ready pass's open-PR clash read: the clash is read before any ci-job run.

Cases run merge.run_ready_checks, the draft step's entry, with merge.ci_job_run, the clash read and the debt read stubbed.
Why a new suite: merge/test_merge.py cannot run on the machine that writes these cases, and a push to a branch starts no checks run,
so this small suite is the one that runs alone and shows its red here. It shares no fixture with test_merge.py. The seam is
merge.ci_job_run, not ReadyChecksRun's helper (merge/test_merge_ready_pass.py), because that file takes minutes to run.

Cases:
- ClashReadFirst.test_a_counted_clash_refuses_before_any_ci_job_run: a clash that fails or reads unknown refuses with 0 ci-job calls.
  The printed rows name the clash, one `not run NAME` line per ready check, and the debt-close lint's own verdict.
- ClashReadFirst.test_a_clash_on_a_queued_close_prints_no_debt_retire_line: part="checks" prints no `debt retire` line.
- ClashReadFirst.test_a_clash_runs_no_retire_test_of_a_head_that_closes_a_debt: a closed or unreadable debt close prints `not run`.
- ClashReadFirst.test_a_failing_debt_beside_a_clash_is_named_in_the_refusal.
- ClashReadFirst.test_a_covered_row_prints_its_verdict_beside_a_clash (control).
- ClashReadFirst.test_a_clean_clash_read_runs_every_ready_check (control): a clean clash read runs each ready check once.
- ClashReadFirst.test_a_failing_no_suite_check_starts_no_suite_and_prints_not_run_lines (red on the old code): a no-suite check that
  fails stops the pass before any suite check starts; each suite check and `debt retire` print one `not run` line.
- ClashReadFirst.test_a_stopped_pass_whose_only_row_is_the_clash_refuses_and_prints_no_pass_line (red on the branch head): a first run that
  reads fail or unknown with a held suite and no row left prints no pass line and refuses.
- ClashReadFirst.test_when_the_no_suite_checks_pass_the_suites_run (control): with every no-suite check passing, the suites run.
- ClashReadFirst.test_cheap_lints_rows_keep_their_order_after_a_failing_no_suite_check (pin): pre_ready_rows with no pre, the call
  bin/cheap-lints makes, runs every row in the order given and never passes --cheap-first.
- ClashReadFirst.test_fast_checks_keeps_its_order_after_a_failing_no_suite_check (pin): merge --fast-checks runs its suites after a
  failing no-suite check, as before, and still runs debt retire.
- CrossJobHold: with two jobs, no held step of either job starts before the first phase of both jobs has passed, so a cheap
  miss in one job stops the held suites of both; a first-phase miss in the second job starts no held step and prints one `not run`
  line per held step and for `debt retire`; ci-job starts once per job, and once more per job with held steps, and none more on a miss.
- DiskFloorFirst (red on the old code, two cases): a full disk refuses the ready checks before the CPU wait and before any ci-job
  run; a clear disk waits once for the CPU as ready-checks and runs every check (the control).
- StepsFollowCiJob.test_the_steps_run_follow_the_suites_ci_job_holds_not_the_names (red on the old code): merge passes --hold-suites on
  the first run and starts the steps in the order ci-job's suites give, in either direction, so no name decides a step's phase.
- ReadyLinePattern (red on the old code, three cases): the pass line and the skipped pass line, built with the real merge.readyChecks,
  give their sha through merge.ready_line_pattern; a check name added after the bracket names is held too.
Temp files: each case's folder sits under this run's folder (lint/_test_temp.py); CLAUDE_CONFIG_DIR points into it, so no case
reads or writes the real ~/.claude.
"""
import contextlib
import io
import json
import os
from collections import Counter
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
sys.path.insert(0, os.path.join(ROOT, "testing"))
import cpu_wait  # noqa: E402  the one stand-in for the CPU wait (testing/cpu_wait.py): run_ready_checks and --fast-checks reach it
import disk_floor  # noqa: E402  the one stand-in for the disk floor (testing/disk_floor.py): run_ready_checks reads the drives first

RUN_FOLDER = _test_temp.run_folder()  # one run folder for the module; every case's folder is made in it
CHECKS = ["check invariants", "lint:records page"]  # two jobs: `checks` and `lint`
SUITE = "check invariants"  # a suite check: its step runs a test file
NO_SUITE = "Rules and records move together"  # a no-suite check: its step runs no test file
ONE_JOB = [SUITE, NO_SUITE]  # one job, `checks`, with the suite listed ahead of the no-suite check
READY_PREFIX = merge.READY_PASS_FMT.split(" (")[0]  # "merge: the ready checks"
NOT_RUN_LINE = "not run %s: a cheaper ready check failed first"  # the line each check the cheap-first stop did not run prints
CLASH_NOT_RUN = "not run %s: it needs a ci-job run here, and the open-PR clash must clear first"  # the line each uncovered check prints behind a clash
HELD_LINE = "%-15s %s: held until the cheaper ready checks of every job have passed"  # the line a suite step --hold-suites leaves prints
LINT_SUITE = "lint:Retired names, one word per meaning"  # job lint's suite: a lint test file, which ci-job holds
LINT_NO_SUITE = "lint:records page"  # job lint's no-suite check (CHECKS names it too)
CROSS = [SUITE, NO_SUITE, LINT_SUITE, LINT_NO_SUITE]  # two jobs, checks and lint, each with one suite and one no-suite check
CROSS_SUITES = ("check invariants", "Retired names, one word per meaning")  # the bare names ci-job holds in CROSS
CROSS_FIRST = ("Rules and records move together", "records page")  # the bare names of CROSS that run in the first phase
PAIR = ["Rules and records move together", "Retired names, one word per meaning"]  # one job, one no-suite and one lint test-file name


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


def fake_ci_job_run(calls, started=None, suites=(), fails=(), held_state=None):
    """Stands for merge.ci_job_run: records each call's argv and each step it starts (started). A step in `fails` FAILs, the rest PASS.
    With --cheap-first, the steps not in `suites` run first, and a suite step does not start once a no-suite step has failed: it prints
    one `not run` line instead, as bin/ci-job does. With --hold-suites as well, a suite step that no failure stopped starts none: it prints
    one `held` line, and the caller runs it in a later call. Without the options the steps run in the order given.
    held_state: the state a run reads when it printed a held line and no step failed, with no FAIL line to name it."""
    def run(wt, *args, raw=None, **_kw):
        calls.append(list(args))
        names = steps_of(args)
        cheap_first = "--cheap-first" in args
        hold = "--hold-suites" in args
        order = [s for s in names if s not in suites] + [s for s in names if s in suites] if cheap_first else names
        lines, failed, held_printed = [], False, False
        for s in order:
            if cheap_first and s in suites and failed:
                lines.append(NOT_RUN_LINE % s)
                continue
            if hold and s in suites:
                lines.append(HELD_LINE % ("held", s))
                held_printed = True
                continue
            if started is not None:
                started.append(s)
            failed = failed or s in fails
            lines.append(("FAIL %s: broke" if s in fails else "PASS %s") % s)
        if raw is not None:
            raw.extend(lines)
        if failed:
            return "fail", [l for l in lines if l.startswith("FAIL")], [], False
        if held_state and held_printed:
            return held_state, [], [], False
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

    def run_with(self, action, pre=None, clash=("pass", "open-PR clash", ""), checks=CHECKS, suites=(), fails=(), held_state=None,
                 debt=("pass", "debt retire", ""), closes=()):
        """Runs action(wt, checks, pre) on the repo with the ci-job run, the clash read and the debt read stubbed. suites, fails and held_state
        are the fake's (fake_ci_job_run). debt is the debt-close lint's row. closes is what the debt read of the head answers: the closed debts,
        or "unread" for a read that cannot run. -> a namespace: result (what action returned), refusal (the Stop it raised, or None), calls (ci-job
        argv lists), started (the steps the fake started, in order), clash_calls, debt_calls, printed (every say line)."""
        calls, clash_calls, debt_calls, printed, started = [], [], [], [], []

        def clash_stub(*_a, **_k):
            clash_calls.append(1)
            return clash

        def debt_stub(*_a, **_k):
            debt_calls.append(1)
            return debt

        unread = type("Unknown", (Exception,), {})

        def closes_stub(*_a, **_k):
            if closes == "unread":
                raise unread("no history")
            return list(closes)

        def say_spy(*lines):
            printed.extend(lines)

        result, refusal = None, None
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(merge, "ci_job_run", fake_ci_job_run(calls, started, suites, fails, held_state)))
            stack.enter_context(mock.patch.object(merge._rp, "clash_verdict", clash_stub))
            stack.enter_context(mock.patch.object(merge._rp, "debt_verdict", debt_stub))
            stack.enter_context(mock.patch.object(merge, "say", say_spy))
            stack.enter_context(mock.patch.object(merge, "load_debt_retire", lambda: types.SimpleNamespace(Unknown=unread, closes=closes_stub)))
            try:
                result = action(self.wt, checks, pre)
            except merge.Stop as e:
                refusal = e
        return types.SimpleNamespace(result=result, refusal=refusal, calls=calls, started=started, clash_calls=clash_calls,
                                     debt_calls=debt_calls, printed=printed)

    def run_pass(self, pre=None, clash=("pass", "open-PR clash", ""), checks=CHECKS, suites=(), fails=(), held_state=None, covered=None,
                 part=None, **reads):
        """merge.run_ready_checks, the draft step's entry, on the repo (run_with, which takes `reads`)."""
        return self.run_with(lambda wt, names, pre_: merge.run_ready_checks(wt, 7, "main", names, pre=pre_, covered=covered, part=part),
                             pre, clash, checks, suites, fails, held_state, **reads)

    def fast_checks_action(self, wt, names, _pre, host=None):
        """merge --fast-checks on the repo: the dry merge is the repo itself, and its drop is a no-op. Its refusal text goes to stderr, kept out of the run.
        `host` is the merge tool's host (none by default): a case that names one reads what fast_checks asks of it."""
        with mock.patch.object(merge._rp, "open_merge_worktree", return_value=(None, wt)), mock.patch.object(merge, "drop_worktree"), \
                contextlib.redirect_stderr(io.StringIO()):
            return merge.fast_checks(wt, {"merge": {"readyChecks": names}}, 7, host, {"base": "main", "head": "h1", "body": ""})


class ClashReadFirst(ReadyPassCase):
    def clash_pass(self, verdict="fail", **kw):
        """A draft-step pass whose clash read answers `verdict`. -> (the run, its `not run` lines, its `debt retire` lines)."""
        run = self.run_pass(pre=(self.wt, None, {"head": "h1", "body": ""}), clash=(verdict, "open-PR clash", "two open PRs touch the same file"), **kw)
        self.assertEqual(run.calls, [], "a %s clash ran %d ci-job call(s) before it refused" % (verdict, len(run.calls)))
        self.assertTrue(any(l.startswith(verdict + " open-PR clash") for l in run.printed), "the clash row is not printed: %r" % run.printed)
        return run, [l for l in run.printed if l.startswith("not run ")], [l for l in run.printed if "debt retire" in l]

    def test_a_counted_clash_refuses_before_any_ci_job_run(self):
        for verdict, expected, said in (("fail", merge.LintFail, "FAILs"), ("unknown", merge.Stop, "is unknown, not a pass")):
            with self.subTest(verdict=verdict):
                run, not_run, debt = self.clash_pass(verdict)
                self.assertEqual(len(run.clash_calls), 1, "the clash read did not run once: %d call(s)" % len(run.clash_calls))
                self.assertEqual(not_run, [CLASH_NOT_RUN % name for name in CHECKS], "the not-run lines are not one per ready check")
                self.assertEqual((len(run.debt_calls), debt), (1, ["pass debt retire"]),
                                 "the debt-close lint of a head that closes nothing did not run and print its verdict")
                self.assertIs(type(run.refusal), expected, "the refusal type changed for a %s clash: %r" % (verdict, run.refusal))
                self.assertIn("%s: %s open-PR clash." % (said, verdict), str(run.refusal), "the refusal does not name the clash row alone")

    def test_a_clash_on_a_queued_close_prints_no_debt_retire_line(self):
        run, not_run, debt = self.clash_pass(part="checks")
        self.assertEqual(not_run[:len(CHECKS)], [CLASH_NOT_RUN % name for name in CHECKS], "scope: the checks' not-run lines are not printed")
        self.assertEqual((run.debt_calls, debt), ([], []), "the merge queue judges the close, but the clash output names `debt retire`")

    def test_a_clash_runs_no_retire_test_of_a_head_that_closes_a_debt(self):
        for closes, line in ((["a-debt"], "not run debt retire: this head closes a debt, so its Retire test would run here, and the open-PR clash must clear first"),
                             ("unread", "not run debt retire: whether this head closes a debt could not be read, and the open-PR clash must clear first")):
            with self.subTest(closes=closes):
                run, _not_run, debt = self.clash_pass(closes=closes)
                self.assertEqual(run.debt_calls, [], "a Retire test ran behind a counted clash")
                self.assertEqual(debt, [line], "the debt line does not say why no Retire test ran")

    def test_a_failing_debt_beside_a_clash_is_named_in_the_refusal(self):
        run, _not_run, _debt = self.clash_pass("unknown", debt=("fail", "debt retire", "a-debt [prose]: no proof"))
        self.assertEqual(len(run.debt_calls), 1, "the debt-close lint did not run beside the clash")
        self.assertIs(type(run.refusal), merge.LintFail, "a failed debt close beside an unread clash is no fail refusal: %r" % run.refusal)
        self.assertIn("unknown open-PR clash, fail debt retire.", str(run.refusal), "the refusal does not name both bad rows")

    def test_a_covered_row_prints_its_verdict_beside_a_clash(self):  # the control
        run, not_run, _debt = self.clash_pass(covered={SUITE: ("pass", "https://example.invalid/run/1")})
        self.assertIn("pass %s: read from the draft run on GitHub https://example.invalid/run/1" % SUITE, run.printed, "the covered row's verdict is not printed")
        self.assertEqual([l for l in not_run if SUITE in l], [], "a covered row also prints as not run: %r" % not_run)
        self.assertIsInstance(run.refusal, merge.Stop, "a clash beside a covered row did not refuse")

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

    def test_a_stopped_pass_whose_only_row_is_the_clash_refuses_and_prints_no_pass_line(self):  # the lone-clash branch of run_ready_checks
        pre = (self.wt, None, {"head": "h1", "body": ""})
        for state in ("fail", "unknown"):
            with self.subTest(state=state):
                run = self.run_pass(pre=pre, checks=[SUITE], suites=(SUITE,), held_state=state)
                self.assertEqual(run.started, [], "scope: the held suite started: %r" % run.started)
                passed = [l for l in run.printed if l.startswith(READY_PREFIX) and " pass on " in l]
                self.assertEqual(passed, [], "a first run that read %s, with no row left but the clash, printed a pass line: %r" % (state, run.printed))
                self.assertIsInstance(run.refusal, merge.Stop, "a first run that read %s, with no row left but the clash, did not refuse: %r" % (state, run.refusal))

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

    def test_fast_checks_on_a_busy_mac_waits_as_ready_checks_and_runs_every_row_without_the_draft_run(self):  # the fast-checks path with load word "ci" waits once as ready-checks, runs every row here, and reads no row from the host's draft run
        host_reads = []

        def read(sha, groups):  # a draft run that covers a row: a read of it would skip that row
            host_reads.append(sha)
            return {"check invariants": ("pass", "https://x/2")}
        host = mock.Mock(draft_ready_rows=read)
        events = []
        busy = merge.ReadyLoad("ci", 9.0, 4.0, "normal")
        with cpu_wait.patched(cpu_wait.Recorder(events)), mock.patch.object(merge._rp, "ready_load_word", return_value=busy), \
                mock.patch.object(merge, "refuse_full_disk", lambda *_a, **_k: None):
            run = self.run_with(lambda wt, names, pre: self.fast_checks_action(wt, names, pre, host=host), checks=CHECKS)
        self.assertIn("check invariants", CHECKS, "premise: the row the draft run covers is not one of the checks")
        self.assertEqual(events, [("wait", "ready-checks")], "--fast-checks on a busy Mac did not wait once for the CPU as ready-checks: %r" % events)
        self.assertEqual(sorted(run.started), sorted(["check invariants", "records page"]), "--fast-checks on a busy Mac did not run every row: %r" % run.started)
        self.assertEqual(host_reads, [], "--fast-checks read the draft run on a busy Mac, not every row here: %r" % host_reads)


class CrossJobHold(ReadyPassCase):
    """Two jobs, each with a suite and a no-suite check (CROSS). The ready pass holds every job's suites until the no-suite checks of both jobs passed."""

    def cross_pass(self, checks=CROSS, fails=()):
        return self.run_pass(pre=(self.wt, None, {"head": "h1", "body": ""}), checks=checks, suites=CROSS_SUITES, fails=fails)

    def test_no_held_step_of_either_job_starts_before_the_first_phase_of_both_jobs_has_passed(self):
        run = self.cross_pass()
        self.assertIsNone(run.refusal, "a pass whose checks all passed refused: %s" % run.refusal)  # scope: the pass ran to its end
        self.assertEqual(sorted(run.started[:2]), sorted(CROSS_FIRST), "a held step started before the first phase of both jobs passed: %r" % run.started)
        self.assertEqual(sorted(run.started[2:]), sorted(CROSS_SUITES), "the held steps did not all start after the first phase: %r" % run.started)

    def test_a_first_phase_miss_in_the_second_job_starts_no_held_step_and_prints_one_not_run_line_each(self):
        run = self.cross_pass(fails=("records page",))
        self.assertIn("records page", run.started, "scope: the second job's no-suite check did not run: %r" % run.started)
        self.assertEqual(sorted(run.started), sorted(CROSS_FIRST), "a held step started behind the miss: %r" % run.started)
        for name in (SUITE, LINT_SUITE, "debt retire"):
            self.assertIn(NOT_RUN_LINE % name, run.printed, "no `not run` line for %r: %r" % (name, run.printed))
        self.assertEqual(run.debt_calls, [], "the debt retire check ran after a first-phase miss")
        self.assertIs(type(run.refusal), merge.LintFail, "the pass did not refuse with a LintFail: %r" % run.refusal)

    def test_ci_job_starts_once_per_job_and_once_more_per_job_with_held_steps(self):
        for label, checks, fails, want in (
                ("a pass of both jobs", CROSS, (), {"checks": 2, "lint": 2}),
                ("a first-phase miss in the second job", CROSS, ("records page",), {"checks": 1, "lint": 1}),
                ("a job with no held step", [NO_SUITE, LINT_SUITE, LINT_NO_SUITE], (), {"checks": 1, "lint": 2})):
            with self.subTest(label):
                run = self.cross_pass(checks=checks, fails=fails)
                self.assertEqual([c for c in run.calls if "--scoped" not in c], [], "scope: a call was not a head run, so it is no ci-job start of a check: %r" % run.calls)
                self.assertEqual(dict(Counter(c[0] for c in run.calls)), want, "ci-job starts per job: %r" % run.calls)


class StepsFollowCiJob(ReadyPassCase):
    """The ready pass asks bin/ci-job for the phases and runs what ci-job holds. No name decides a step's phase: the fake's suites do."""

    def test_the_steps_run_follow_the_suites_ci_job_holds_not_the_names(self):
        rules, retired = PAIR
        for held in ((retired,), (rules,)):
            with self.subTest(held=held):
                run = self.run_pass(pre=(self.wt, None, {"head": "h1", "body": ""}), checks=PAIR, suites=held)
                first = run.calls[0] if run.calls else []
                self.assertIn("--hold-suites", first, "merge did not pass --hold-suites on the first run: %r" % run.calls)
                want = [n for n in PAIR if n not in held] + [n for n in PAIR if n in held]
                self.assertEqual(run.started, want, "the steps did not start in the order ci-job's suites give: %r" % run.started)


class DiskFloorFirst(ReadyPassCase):
    """run_ready_checks refuses a full disk before its CPU wait and before any ci-job run (owner, 22:05 CST Dec 6 2026: the lane
    lint and the ready checks both refuse at the disk floor first; decision machine-load-brake). The floor is merge.refuse_full_disk,
    stood in here; the CPU wait is cpu_wait's Recorder, so the events list shows whether a wait ran."""

    def run_disk(self, floor):
        """run_pass with the disk floor stood in as `floor`, and the CPU wait recorded into events. -> (the run, events)."""
        events = []
        with cpu_wait.patched(cpu_wait.Recorder(events)), mock.patch.object(merge, "refuse_full_disk", floor):
            run = self.run_pass()
        return run, events

    def test_a_full_disk_refuses_the_ready_checks(self):  # red on the old code: the checks never ask the disk
        def floor(*_a, **_k):
            raise merge.Stop("the disk is full: the stand-in floor")
        run, _events = self.run_disk(floor)
        self.assertIsNotNone(run.refusal, "run_ready_checks ran its checks through a full disk: no refusal, %d ci-job call(s)" % len(run.calls))

    def test_a_full_disk_waits_for_no_cpu_and_starts_no_ci_job(self):  # red on the old code: the CPU wait runs first
        def floor(*_a, **_k):
            raise merge.Stop("the disk is full: the stand-in floor")
        run, events = self.run_disk(floor)
        self.assertEqual(events, [], "the CPU wait ran before the disk floor refused: %r" % events)
        self.assertEqual(run.calls, [], "a ci-job run started at a full disk: %r" % run.calls)

    def test_a_clear_disk_waits_once_for_the_cpu_and_runs_every_check(self):  # the control: the floor passes, the wait is once
        run, events = self.run_disk(lambda *_a, **_k: None)
        self.assertIsNone(run.refusal, "a clear disk refused the ready checks: %s" % run.refusal)
        self.assertEqual(events, [("wait", "ready-checks")], "a clear disk did not wait once for the CPU as ready-checks: %r" % events)
        self.assertTrue(run.calls, "a clear disk ran no ci-job check")


class ReadyLinePattern(unittest.TestCase):
    """merge.ready_line_pattern reads the pass line that the merge guard reads (hooks/guard_merge.py _ready_stood_shas). Its checks field
    holds any text on the line, brackets included: a real check name such as "Workflow supply-chain audit (zizmor)" holds one, and a pass
    line with such a name is read like any other. The lines are built from READY_PASS_FMT and READY_PASS_SKIPPED_FMT with this repo's
    merge.readyChecks, read from .github/stamp.json (never copied here)."""
    SHA = "b7ef443524"

    def real_checks(self):
        with open(os.path.join(ROOT, ".github", "stamp.json"), encoding="utf-8") as handle:
            names = json.load(handle)["merge"]["readyChecks"]
        self.assertTrue(names, "premise: .github/stamp.json lists no merge.readyChecks, so the pass line below proves nothing")
        self.assertTrue(any(")" in name for name in names), "premise: no real check name holds a bracket, so the case below proves nothing")
        return names

    def shas(self, line, fmt):
        return [m.group("sha") for m in merge.ready_line_pattern(fmt).finditer(line)]

    def test_the_pass_line_with_the_real_checks_gives_its_sha(self):
        line = merge.READY_PASS_FMT.format(checks=", ".join(self.real_checks()), sha=self.SHA)
        self.assertEqual(self.shas(line, merge.READY_PASS_FMT), [self.SHA],
                         "the pass line with the real checks gives no sha, so the guard reads no ready run from it")

    def test_the_skipped_pass_line_with_the_real_checks_gives_its_sha(self):
        line = merge.READY_PASS_SKIPPED_FMT.format(checks=", ".join(self.real_checks()), sha=self.SHA, skipped=1)
        self.assertEqual(self.shas(line, merge.READY_PASS_SKIPPED_FMT), [self.SHA],
                         "the skipped pass line with the real checks gives no sha, so the guard reads no ready run from it")

    def test_a_later_check_name_with_any_character_is_held(self):
        names = self.real_checks() + ["Later: check [x] (y) 'z' \"q\" \\ | *"]
        line = merge.READY_PASS_FMT.format(checks=", ".join(names), sha=self.SHA)
        self.assertEqual(self.shas(line, merge.READY_PASS_FMT), [self.SHA],
                         "a check name added after the bracket names gives the pass line no sha")


def setUpModule():
    cpu_wait.start_quiet()  # the ready checks' CPU wait returns at once here: a live wait reads this host's load and has no time cap
    disk_floor.start_clear()  # the ready checks refuse a full disk: a live floor reads this host's drives, so the module stands it in


if __name__ == "__main__":
    unittest.main()
