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

WHAT IT PROVES. cancel_replaced, run through a scripted fake host (QueueHost below) with no gh call. Eight cases, one each:
  1 a merge_group checks run on a gone queue branch is cancelled, one line names it; a completed run on a gone branch is not
  2 a merge_group checks run whose queue branch is live is left alone; a run on the default branch is not picked
  3 a pull_request run, a push run (on a gone queue branch and on main) and a merge_group run of another workflow are never picked, whatever their branch
  4 a failed unfinished-runs read cancels nothing, and a failed queue-branches read cancels nothing; each prints one line that says unknown
  5 the unfinished-runs read happens before the queue-branches read
  6 a cloud session (CLAUDE_CODE_REMOTE=true) makes no host call; the same fixture locally cancels its replaced run
  7 a refused cancel (a returned refusal, and a raised one) prints one line each and the sweep goes on to the next run; the return is None
  8 the host call count is the cost: 2 reads and one write per replaced run; with no candidate, 1 or 2 reads and no write

NOT PINNED HERE. The call sites: enqueue_step (merge/merge.py) and confirm_merged, and that enqueue_step still returns 0 when a
refused cancel prints its line. A call-site case belongs beside the enqueue tests, which another lane edits, so it is not written
here. The exact wording of the printed lines (regex on run id, #n and unknown only). A second page of runs. The reads a
failed-read run skips after its failure.

While merge/queue_runs.py is absent, a do-nothing stand-in is used. A missing module is the only import error caught, so a built
module with its own import error still fails loudly. With the stand-in every case fails by an assert, never by an import error.

Each case asserts its control (the run that must be cancelled, or the one unknown line) beside its must-not assert, so a must-not
assert is never a pass on a stand-in that does nothing. Each failure message names one cause. The fake host keeps no file and starts no process,
so the run-folder standard does not apply. The clock is not read.
"""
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


if __name__ == "__main__":
    unittest.main()
