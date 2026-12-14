#!/usr/bin/env python3
"""Tests for the replaced-queue-run rule: after a successful enqueue and in a confirm of a queue-merged pull request, the merge tool
cancels each unfinished `checks` run whose event is merge_group and whose queue branch no longer exists.

Run: python3 merge/test_queue_runs.py

MODULE INTERFACE THE CASES EXPECT (merge/queue_runs.py, the builder writes it; no product file is changed here)

  cancel_replaced(host, say, errors) -> None
      host      the merge tool's host, or a fake. It reads and writes only through the three methods below.
      say       called with one printed line at a time (the cases pass list.append).
      errors    a tuple of the exception classes a failed host call raises (the caller passes merge.Stop and OSError). The module
                catches only these. Any other exception is a bug and escapes.
      returns   None. Nothing the caller reads as a verdict. A refused cancel never raises out of the module.
      env       CLAUDE_CODE_REMOTE == "true" (a Claude Code cloud session): the module returns at once, with no host call.
                The module reads the variable itself, as merge.enqueue_step does; a case sets or strips it.

  host.unfinished_runs() -> list of rows, the `checks` runs not yet completed (read FIRST)
      each row: {"databaseId": int, "name": str, "event": str, "headBranch": str, "status": str}
      raises one of `errors` when the list read fails.

  host.queue_branches() -> list of str, the live branch names under gh-readonly-queue/ (read SECOND)
      a queue branch is named gh-readonly-queue/<base>/pr-<n>-<sha>; the module takes the PR number <n> from that name.
      raises one of `errors` when the list read fails.
      The module may skip this read when no run is a candidate (case 8 pins 1 or 2 reads with no candidate).

  host.cancel_run(databaseId) -> (ok: bool, why: str), one call per replaced run
      (False, why) is a refusal. Raising one of `errors` is also a refusal.

  A run is replaced (a candidate) only when all of these hold:
      event == "merge_group", name == "checks", status != "completed",
      headBranch names a gh-readonly-queue/<base>/pr-<n>- branch, and headBranch is not in queue_branches().
      A run of another event, a run on the default branch (headBranch main, not a queue branch), or a run whose queue branch is live is never cancelled.

  PRINTED LINES (one line per event; cases match on the run id, #<n> and the word unknown, not on the whole text)
      cancelled:    merge: cancelled run <databaseId> of #<n>: its queue branch <branch> is gone
      refused:      merge: run <databaseId> of #<n> not cancelled: <why>
      failed read:  merge: unknown: <the unfinished runs or the live queue branches> could not be read, so no run is cancelled: <text>
      A failed read prints that one line and cancels nothing. Nothing else is printed for it.

  COST (the call count the case 8 pins): 2 reads per call site, 1 write per replaced run. A cloud session makes none.
  No file is written, no timer is started, no process is kept.

WHAT IT PROVES. Twelve cases. Cases 1 to 8 run cancel_replaced through a scripted fake host (QueueHost below) with no gh call. Cases 9
and 10 run the real merge.Host.queue_branches, with its GitHub reads scripted (SweepHost below). Cases 11 and 12 run the two call sites,
merge.enqueue_step and merge.confirm_merged, with the same host. One each:
  1 a merge_group checks run on a gone queue branch is cancelled, one line names it; a completed run on a gone branch is not
  2 a merge_group checks run whose queue branch is live is left alone; a run on the default branch is not picked
  3 a pull_request run, a push run (on a gone queue branch and on main) and a merge_group run of another workflow are never picked, whatever their branch
  4 a failed unfinished-runs read cancels nothing, and a failed queue-branches read cancels nothing; each prints one line that says unknown
  5 the unfinished-runs read happens before the queue-branches read
  6 a cloud session (CLAUDE_CODE_REMOTE=true) makes no host call; the same fixture locally cancels its replaced run
  7 a refused cancel (a returned refusal, and a raised one) prints one line each and the sweep goes on to the next run; the return is None
  8 the host call count is the cost: 2 reads and one write per replaced run; with no candidate, 1 or 2 reads and no write
  9 merge.Host.queue_branches raises Stop on an empty branch list, and answers a listed branch
  10 through the real queue_branches, an empty branch list cancels nothing and prints one unknown line
  11 enqueue_step and confirm_merged each call the sweep once
  12 a sweep whose read raises, or whose cancel is refused (returned or raised), leaves each call site's verdict unchanged

NOT PINNED HERE. The exact wording of the printed lines (regex on run id, #n and unknown only). A second page of runs. The reads a
failed-read run skips after its failure. The success path of confirm_merged: its verdict is read where its base fetch is refused,
the first git step after the sweep; the steps after it need a live clone.

While merge/queue_runs.py is absent, a do-nothing stand-in is used. A missing module is the only import error caught, so a built
module with its own import error still fails loudly. With the stand-in every case fails by an assert, never by an import error.

Each case asserts its control (the run that must be cancelled, or the one unknown line) beside its must-not assert, so a must-not
assert is never a pass on a stand-in that does nothing. Each failure message names one cause. The fake host keeps no file and starts no process,
so the run-folder standard does not apply. The clock is not read.
"""
import contextlib
import io
import os
import re
import sys
import unittest
import unittest.mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


class _NotBuilt:
    """Stands in while merge/queue_runs.py is absent. Every function does nothing, so each case fails on its own assert."""

    @staticmethod
    def cancel_replaced(host, say, errors):
        return None


try:
    import queue_runs
except ModuleNotFoundError as e:  # only the missing module is caught: a built module with its own import error still fails
    if e.name != "queue_runs":
        raise
    queue_runs = _NotBuilt

import merge  # noqa: E402  the merge tool: merge.Host (queue_branches), the two call sites and merge.Stop

READ_CALLS = ("unfinished_runs", "queue_branches")


class QueueStop(Exception):
    """A failed host read, or a refused cancel that raises, as the fake host raises it. The caller's `errors` tuple names it."""


ERRORS = (QueueStop,)


def queue_branch(pr, sha="3f2a9c1"):
    """The queue branch GitHub names a merge group with: gh-readonly-queue/<base>/pr-<n>-<sha>."""
    return "gh-readonly-queue/main/pr-%d-%s" % (pr, sha)


def row(run_id, event="merge_group", branch=None, status="in_progress", name="checks", pr=7):
    """One unfinished run as host.unfinished_runs() lists it. The branch defaults to the queue branch of pr."""
    if branch is None:
        branch = queue_branch(pr)
    return {"databaseId": run_id, "name": name, "event": event, "headBranch": branch, "status": status}


class QueueHost:
    """The fake GitHub half of cancel_replaced. Scripted; no gh call. Every host call is logged in order.

    runs: the rows unfinished_runs() answers. branches: the names queue_branches() answers.
    runs_fail, branches_fail: the text a read raises as QueueStop (None: the read answers).
    refuse: {run_id: (False, why)} returns a refusal for that cancel; {run_id: "text"} raises QueueStop for it.
    Any run without an entry in refuse is cancelled, and its id lands in `cancelled`.
    """

    def __init__(self, runs=(), branches=(), runs_fail=None, branches_fail=None, refuse=None):
        self.runs = [dict(r) for r in runs]
        self.branches = list(branches)
        self.runs_fail = runs_fail
        self.branches_fail = branches_fail
        self.refuse = dict(refuse or {})
        self.calls = []  # "unfinished_runs", "queue_branches", or ("cancel_run", databaseId), in call order
        self.cancelled = []

    def unfinished_runs(self):
        self.calls.append("unfinished_runs")
        if self.runs_fail is not None:
            raise QueueStop(self.runs_fail)
        return [dict(r) for r in self.runs]

    def queue_branches(self):
        self.calls.append("queue_branches")
        if self.branches_fail is not None:
            raise QueueStop(self.branches_fail)
        return list(self.branches)

    def cancel_run(self, run_id):
        self.calls.append(("cancel_run", run_id))
        answer = self.refuse.get(run_id)
        if answer is None:
            self.cancelled.append(run_id)
            return True, ""
        if isinstance(answer, str):
            raise QueueStop(answer)
        return answer

    def reads(self):
        return [c for c in self.calls if c in READ_CALLS]

    def writes(self):
        return [c for c in self.calls if isinstance(c, tuple)]


def sweep(host):
    """Run cancel_replaced once. -> (its return value, the printed lines)."""
    lines = []
    result = queue_runs.cancel_replaced(host, lines.append, ERRORS)
    return result, lines


def lines_naming(lines, run_id):
    """The printed lines that name run_id as a whole number, so 9101 never matches 91010."""
    return [ln for ln in lines if re.search(r"\b%d\b" % run_id, ln)]


def unknown_lines(lines):
    return [ln for ln in lines if re.search(r"\bunknown\b", ln)]


class QueueCase(unittest.TestCase):
    def setUp(self):
        env = unittest.mock.patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("CLAUDE_CODE_REMOTE", None)  # a local session, unless a case sets it

    def assert_one_line(self, lines, run_id, pr):
        """Exactly one printed line names run_id, and it names pull request #pr."""
        named = lines_naming(lines, run_id)
        self.assertEqual(len(named), 1, "run %d: want one printed line naming it, got %r" % (run_id, lines))
        self.assertIn("#%d" % pr, named[0], "run %d: its printed line does not name #%d: %r" % (run_id, pr, named[0]))


class ReplacedRunCase(QueueCase):
    def test_1_merge_group_run_on_a_gone_branch_is_cancelled(self):
        # Control first: run 9101's queue branch is gone, so it is cancelled. Row: a completed run on a gone branch is not picked.
        host = QueueHost(runs=[row(9101, pr=7), row(9102, pr=8, status="completed")], branches=[])
        _, lines = sweep(host)
        self.assertIn(9101, host.cancelled, "a merge_group checks run on a gone queue branch was not cancelled: cancelled %r" % host.cancelled)
        self.assertNotIn(9102, host.cancelled, "a completed run on a gone queue branch was cancelled: only unfinished runs are picked")
        self.assert_one_line(lines, 9101, 7)

    def test_2_merge_group_run_whose_branch_exists_is_left_alone(self):
        # Control first: run 9202's queue branch is gone, so it is cancelled. Rows: a live queue branch, and the default branch.
        live = queue_branch(7, "aaa1111")
        host = QueueHost(runs=[row(9201, pr=7, branch=live), row(9202, pr=8), row(9203, pr=9, branch="main")], branches=[live])
        sweep(host)
        self.assertIn(9202, host.cancelled, "control: a merge_group checks run on a gone queue branch was not cancelled: cancelled %r" % host.cancelled)
        self.assertNotIn(9201, host.cancelled, "a merge_group run whose queue branch is live was cancelled")
        self.assertNotIn(9203, host.cancelled, "a merge_group run on the default branch (main, not a queue branch) was cancelled")

    def test_3_pull_request_and_push_runs_are_never_picked(self):
        # Control first: run 9301 is a merge_group run on a gone branch. The other rows sit on gone queue branches, or on main, and
        # the event (and the checks workflow) alone keeps them. Row 9305 is a merge_group run of another workflow.
        host = QueueHost(runs=[row(9301, pr=7), row(9302, event="pull_request", pr=8), row(9303, event="push", pr=9),
                               row(9304, event="push", branch="main"), row(9305, name="lint", pr=10)], branches=[])
        sweep(host)
        self.assertIn(9301, host.cancelled, "control: a merge_group checks run on a gone queue branch was not cancelled: cancelled %r" % host.cancelled)
        self.assertNotIn(9302, host.cancelled, "a pull_request run on a gone queue branch was cancelled: its event is not merge_group")
        self.assertNotIn(9303, host.cancelled, "a push run on a gone queue branch was cancelled: its event is not merge_group")
        self.assertNotIn(9304, host.cancelled, "a push run on the default branch was cancelled")
        self.assertNotIn(9305, host.cancelled, "a merge_group run of another workflow (not checks) was cancelled")

    def test_4_a_failed_read_cancels_nothing_and_prints_one_unknown_line(self):
        # Each read fails in its own subtest. Control: the one printed line says unknown, which a do-nothing module never prints.
        for read, failing in (("unfinished runs", {"runs_fail": "HTTP 502"}), ("queue branches", {"branches_fail": "HTTP 502"})):
            with self.subTest(failed_read=read):
                host = QueueHost(runs=[row(9401, pr=7)], branches=[], **failing)
                _, lines = sweep(host)
                self.assertEqual(len(lines), 1, "a failed %s read: want one printed line, got %r" % (read, lines))
                self.assertEqual(len(unknown_lines(lines)), 1, "a failed %s read: the one printed line does not say unknown: %r" % (read, lines))
                self.assertEqual(host.cancelled, [], "a failed %s read still cancelled %r" % (read, host.cancelled))

    def test_5_the_runs_read_comes_before_the_branches_read(self):
        # Control: the fixture has one candidate, so both reads happen, and the first two reads name the runs, then the branches.
        host = QueueHost(runs=[row(9501, pr=7)], branches=[])
        sweep(host)
        self.assertEqual(host.reads()[:2], ["unfinished_runs", "queue_branches"],
                         "the reads ran in the wrong order: want the unfinished runs first, the live queue branches second, got %r" % host.reads())

    def test_6_a_cloud_session_makes_no_call(self):
        # Control: the same fixture, locally, cancels its replaced run. Then a cloud session makes no host call at all.
        local = QueueHost(runs=[row(9601, pr=7)], branches=[])
        sweep(local)
        self.assertEqual(local.cancelled, [9601], "control: a local session did not cancel the replaced run: cancelled %r" % local.cancelled)
        os.environ["CLAUDE_CODE_REMOTE"] = "true"
        cloud = QueueHost(runs=[row(9601, pr=7)], branches=[])
        sweep(cloud)
        self.assertEqual(cloud.calls, [], "a cloud session made host calls: %r" % cloud.calls)

    def test_7_a_refused_cancel_prints_one_line_and_the_sweep_goes_on(self):
        # Three replaced runs: 9701 is refused by a returned (False, why), 9702 by a raised error, 9703 goes through.
        # Control: 9703 is cancelled, so the sweep went on past two refusals. Each refusal prints one line that names its run and PR.
        host = QueueHost(runs=[row(9701, pr=7), row(9702, pr=8), row(9703, pr=9)], branches=[],
                         refuse={9701: (False, "HTTP 409: the run has finished"), 9702: "HTTP 422: not cancellable"})
        result, lines = sweep(host)
        self.assertIn(9703, host.cancelled, "the run after two refused cancels was not cancelled: the sweep did not go on, cancelled %r" % host.cancelled)
        self.assert_one_line(lines, 9701, 7)
        self.assert_one_line(lines, 9702, 8)
        self.assert_one_line(lines, 9703, 9)
        self.assertIsNone(result, "cancel_replaced returned %r: it must return None, so a refused cancel cannot change the caller's verdict" % (result,))

    def test_8_the_host_call_count_is_the_cost(self):
        # Full fixture: 2 candidates cancelled, 1 live queue branch, 1 pull_request run. Cost: 2 reads, 1 write per replaced run.
        # Empty subtest: no candidate, so 1 or 2 reads and no write.
        live = queue_branch(12, "bbb2222")
        host = QueueHost(runs=[row(9801, pr=7), row(9802, pr=8), row(9803, pr=12, branch=live), row(9804, event="pull_request", pr=13)],
                         branches=[live])
        sweep(host)
        self.assertEqual(len(host.reads()), 2, "a call with two candidates made %d reads, want 2: %r" % (len(host.reads()), host.calls))
        self.assertEqual(len(host.writes()), 2, "a call with two replaced runs made %d writes, want 2: %r" % (len(host.writes()), host.calls))
        self.assertEqual(sorted(host.cancelled), [9801, 9802], "the replaced runs cancelled were %r, want [9801, 9802]" % host.cancelled)
        with self.subTest(case="no candidate"):
            empty = QueueHost(runs=[], branches=[])
            sweep(empty)
            self.assertTrue(1 <= len(empty.reads()) <= 2, "no candidate made %d reads, want 1 or 2: %r" % (len(empty.reads()), empty.calls))
            self.assertEqual(empty.writes(), [], "no candidate made writes: %r" % empty.writes())


class SweepHost(merge.Host):
    """The real merge.Host, with what reaches GitHub scripted, so queue_branches runs as the merge tool runs it. No gh call.
    runs: the rows unfinished_runs answers. refs: the live queue branch names (gh-readonly-queue/...), as the matching-refs read lists them.
    runs_fail: the text a runs read raises as Stop (None: it answers). refuse: {run_id: (False, why)} returns a refusal; {run_id: "text"} raises Stop.
    A run without an entry in refuse is cancelled, and its id lands in `cancelled`.
    """

    def __init__(self, runs=(), refs=(), runs_fail=None, refuse=None):
        super().__init__(repo="owner/repo")
        self.runs = [dict(r) for r in runs]
        self.refs = list(refs)
        self.runs_fail = runs_fail
        self.refuse = dict(refuse or {})
        self.cancelled = []

    def unfinished_runs(self):
        if self.runs_fail is not None:
            raise merge.Stop(self.runs_fail)
        return [dict(r) for r in self.runs]

    def pages(self, rel, key=None, fields=None, bulk=False, memo=True):
        """The one read queue_branches makes: the matching refs of gh-readonly-queue, one page."""
        assert rel == "git/matching-refs/heads/gh-readonly-queue", "queue_branches read %r, want the matching refs" % rel
        return [{"ref": "refs/heads/" + name} for name in self.refs]

    def cancel_run(self, run_id):
        answer = self.refuse.get(run_id)
        if answer is None:
            self.cancelled.append(run_id)
            return True, ""
        if isinstance(answer, str):
            raise merge.Stop(answer)
        return answer

    def enqueue(self, n, sha):
        return True, ""


def run_call(call):
    """-> (what the call returned, or the exception it raised as a tuple, the text it printed). A raise is compared as a value, so a case fails on its assert."""
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            verdict = call()
    except Exception as e:  # any exception is recorded: the case's assert names the change
        verdict = ("raised", type(e).__name__, str(e))
    return verdict, out.getvalue()


SHA = "f00ba42c9d1e7a35b08c6d2e4f1a9b7c3d5e6f70"


def refused_enqueue(why):
    raise AssertionError("the enqueue was refused: " + why)


def fetch_refused(cwd, *args, input=None):
    """merge.git for the confirm site: its first git step after the sweep, the base fetch, is refused, so confirm_merged stops there with that Stop."""
    return 1, "fetch refused by this test"


SITES = {
    "enqueue_step": lambda host: merge.enqueue_step(host, 7, SHA, {}, {}, refused_enqueue),
    "confirm_merged": lambda host: merge.confirm_merged(".", {"merge": {}}, 7, host,
                                                        {"base": "main", "merge_commit": SHA, "head": SHA, "branch": "lane-branch"}),
}


def run_site(site, host):
    """-> (the site's verdict, the text it printed, how many times it called the sweep). The sweep is wrapped, so the case counts its calls."""
    with unittest.mock.patch.object(merge, "cancel_replaced_runs", wraps=merge.cancel_replaced_runs) as spy, \
            unittest.mock.patch.object(merge, "git", fetch_refused):
        verdict, printed = run_call(lambda: SITES[site](host))
    return verdict, printed, spy.call_count


class QueueBranchesCase(QueueCase):
    def test_9_host_queue_branches_refuses_an_empty_list(self):
        # Control first: a list that names a queue branch answers it. Then no branch listed: the read raises Stop, and an answer of [] is a failure.
        live = queue_branch(8, "aaa1111")
        self.assertEqual(SweepHost(refs=[live]).queue_branches(), [live], "control: a listed queue branch was not answered")
        answered = []
        try:
            answered = SweepHost(refs=[]).queue_branches()
        except merge.Stop:
            answered = None  # the refusal
        self.assertIsNone(answered, "an empty branch list was answered %r, want a Stop: nothing is cancelled on a list that names no branch" % (answered,))

    def test_10_an_empty_branch_list_cancels_nothing(self):
        # Control: with another queue branch listed, the run of #7 on its gone branch is cancelled through the real queue_branches.
        # Then no branch listed: nothing is cancelled, and one printed line says unknown.
        control = SweepHost(runs=[row(10101, pr=7)], refs=[queue_branch(8, "aaa1111")])
        queue_runs.cancel_replaced(control, [].append, (merge.Stop, OSError))
        self.assertIn(10101, control.cancelled, "control: with a live queue branch listed, the run on a gone branch was not cancelled: %r" % control.cancelled)
        empty = SweepHost(runs=[row(10101, pr=7)], refs=[])
        lines = []
        queue_runs.cancel_replaced(empty, lines.append, (merge.Stop, OSError))
        self.assertEqual(empty.cancelled, [], "an empty branch list cancelled %r: nothing is cancelled on it" % empty.cancelled)
        self.assertEqual(len(unknown_lines(lines)), 1, "an empty branch list printed %r, want one unknown line" % lines)


class CallSiteCase(QueueCase):
    def test_11_each_call_site_calls_the_sweep_once(self):
        # Control: each site reaches the sweep, which cancels the run of #7 on its gone branch. Then the sweep is called once per site.
        for site in SITES:
            with self.subTest(site=site):
                host = SweepHost(runs=[row(11101, pr=7)], refs=[queue_branch(8, "aaa1111")])
                _, _, calls = run_site(site, host)
                self.assertIn(11101, host.cancelled, "control: %s did not reach the sweep: cancelled %r" % (site, host.cancelled))
                self.assertEqual(calls, 1, "%s called the sweep %d times, want 1" % (site, calls))

    def test_12_a_sweep_that_raises_or_is_refused_keeps_each_verdict(self):
        # Control: no fault, so no run to cancel. Then each fault: the runs read raises, a cancel is refused (returned),
        # a cancel raises a refusal. Each fault must print its line (so it reached the sweep) and leave the site's verdict as the control's.
        other = queue_branch(8, "aaa1111")
        faults = {
            "the runs read raises": (dict(runs=[row(12101, pr=7)], refs=[other], runs_fail="HTTP 502"), "unknown"),
            "a cancel is refused": (dict(runs=[row(12101, pr=7)], refs=[other], refuse={12101: (False, "HTTP 409: the run has finished")}), "not cancelled"),
            "a cancel raises a refusal": (dict(runs=[row(12101, pr=7)], refs=[other], refuse={12101: "HTTP 422: not cancellable"}), "not cancelled"),
        }
        for site in SITES:
            control, _, _ = run_site(site, SweepHost())
            with self.subTest(site=site, fault="none (control)"):
                # enqueue_step returns 0; confirm_merged stops at its base fetch, the first step after the sweep, with that Stop.
                if site == "enqueue_step":
                    self.assertEqual(control, 0, "control: enqueue_step with no fault gave %r, want 0" % (control,))
                else:
                    self.assertEqual(control[:2], ("raised", "Stop"), "control: confirm_merged with no fault gave %r, want its base fetch Stop" % (control,))
            for fault, (kwargs, expect) in faults.items():
                with self.subTest(site=site, fault=fault):
                    verdict, printed, _ = run_site(site, SweepHost(**kwargs))
                    self.assertEqual(verdict, control, "%s with %s: the verdict changed from %r to %r: a sweep fault must not change it" % (site, fault, control, verdict))
                    self.assertIn(expect, printed, "%s with %s: the sweep printed no %r line, so the fault did not reach it: %r" % (site, fault, expect, printed))


if __name__ == "__main__":
    unittest.main()
