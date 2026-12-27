#!/usr/bin/env python3
"""Tests for the replaced-queue-run rule: after a successful enqueue and in a confirm of a queue-merged pull request, the merge tool
cancels each unfinished `checks` run whose event is merge_group, whose queue branch no longer exists, and whose head is not on its base.
One such run is kept: the queue dropped it for its own red, so the base commit its branch names is on its base (it was the front entry) and a job
of it failed. It finishes, to list every other failure (owner, 01:28 CST Dec 24, 2026: "oh wait this is perfect i didnt even know this is possible yes do this").

Run: python3 merge/test_queue_runs.py

MODULE INTERFACE THE CASES EXPECT (merge/queue_runs.py, the builder writes it; no product file is changed here)

  cancel_replaced(host, say, errors) -> None
      host      the merge tool's host, or a fake. It reads and writes only through the five methods below.
      say       called with one printed line at a time (the cases pass list.append).
      errors    a tuple of the exception classes a failed host call raises (the caller passes merge.Stop and OSError). The module
                catches only these. Any other exception is a bug and escapes.
      returns   None. Nothing the caller reads as a verdict. A refused cancel never raises out of the module.
      env       CLAUDE_CODE_REMOTE == "true" (a Claude Code cloud session): the module returns at once, with no host call.
                The module reads the variable itself, as merge.enqueue_step does; a case sets or strips it.

  host.unfinished_runs() -> list of rows, the `checks` runs not yet completed (read FIRST)
      each row: {"databaseId": int, "name": str, "event": str, "headBranch": str, "status": str, "headSha": str}
      headSha is the run's head commit (the REST field head_sha). The module keys on it, never on the sha suffix of the branch name.
      raises one of `errors` when the list read fails.

  host.queue_branches() -> list of str, the live branch names under gh-readonly-queue/ (read SECOND)
      a queue branch is named gh-readonly-queue/<base>/pr-<n>-<sha>; the module takes the PR number <n> from that name.
      raises one of `errors` when the list read fails.
      Read only when a run is a candidate (case 8 pins the no-candidate read count).

  host.on_base(base, sha) -> bool, one call per candidate (read THIRD: after queue_branches, before any cancel)
      base is the <base> part of the candidate's queue branch name; sha is its headSha. True when sha is on base, else False.
      The GitHub read is the compare `{sha}...{base}`: status "ahead" or "identical" means sha is an ancestor of base.
      A merged group's run has its commit on base, so it is kept: that run is the proof the base's tree passed (decision push-skip-on-proven-tree).
      raises one of `errors` when the read fails.

  host.has_failed_job(databaseId) -> bool (the jobs read, every page)
      True when a job of the run concluded failure, or a step of a job still running did: the queue can drop an entry before its
      failing job has ended. A cancelled or skipped job is not failed. No check run is read. raises one of `errors` when the read fails.

  A candidate is kept when its branch's sha is on its base (host.on_base(base, sha)) and has_failed_job(databaseId) is True. A failed
  read of either cancels nothing. Both reads, like every base read, come before the first cancel.

  host.cancel_run(databaseId) -> (ok: bool, why: str), one call per replaced run (after every read)
      (False, why) is a refusal. Raising one of `errors` is also a refusal.

  A run is replaced (a candidate) only when all of these hold:
      event == "merge_group", name == "checks", status != "completed",
      headBranch names a gh-readonly-queue/<base>/pr-<n>- branch, headBranch is not in queue_branches(), and on_base(base, headSha) is False.
      A run of another event, a run on the default branch (headBranch main, not a queue branch), a run whose queue branch is live,
      and a run whose head is on its base are never cancelled.

  PRINTED LINES (one line per event; cases match on the run id, #<n> and the word unknown, not on the whole text)
      cancelled:    merge: cancelled run <databaseId> of #<n>: its queue branch <branch> is gone
      refused:      merge: run <databaseId> of #<n> not cancelled: <why>
      failed read:  merge: unknown: <the unfinished runs, the live queue branches or a base read> could not be read, so no run is cancelled: <text>
      A failed read prints that one line and cancels nothing. Nothing else is printed for it. A run kept on its base prints nothing.

  COST (case 8 pins the fake's count; cases 14 to 16 pin the real host's gh count, which decision run-cancel records):
      fake: 1 unfinished-runs read; 1 queue_branches read when a run is a candidate; per candidate 1 on_base read of its head and 1 more read
      (its jobs, or whether its branch's sha is on its base), and a third only for one that passes the second; 1 write per replaced run.
      real host: one runs read per status (5), one matching-refs read when a run is a candidate, two reads per candidate as above (three for a
      front one with a failed job), one POST per replaced run.
      A call with no candidate reads the runs only: 1 fake read, 5 gh reads. A cloud session makes none.
  No file is written, no timer is started, no process is kept.

THE REAL HOST, CASES 14 TO 16. merge.Host.gh is the one home of every Host gh call, and GhStub answers it. GhStub is new here: CostHost in
merge/test_idle_prs.py answers other routes, and importing that module would load test_merge. GhStub answers `actions/runs`, filtered by
its event and status (GitHub's filters); `git/matching-refs/heads/gh-readonly-queue`; `compare/{sha}...{base}`, with "ahead" for a sha in
base_shas and "diverged" otherwise; and `actions/runs/{id}/jobs`, in pages of per_page. Any other route is recorded in `unexpected`, and each case asserts that list is empty.

WHAT IT PROVES. Eighteen cases. Cases 1 to 8 and 13 run cancel_replaced through a scripted fake host (QueueHost below) with no gh call.
Cases 9 and 10 run the real merge.Host.queue_branches, with its GitHub reads scripted (SweepHost below). Cases 11 and 12 run the two call
sites, merge.enqueue_step and merge.confirm_merged, with the same host. Cases 14 to 16 run the real merge.Host with GhStub. One each:
  1 a merge_group checks run on a gone queue branch is cancelled, one line names it; a completed run on a gone branch is not
  2 a merge_group checks run whose queue branch is live is left alone; a run on the default branch is not picked; a run whose head is on its base is kept
  3 a pull_request run, a push run (on a gone queue branch and on main) and a merge_group run of another workflow are never picked, whatever their branch
  4 a failed unfinished-runs read, queue-branches read, base read, jobs read or front read cancels nothing; each prints one line that says unknown
  5 the reads run in order (unfinished runs, then queue branches); one base read per candidate; every base read comes before a cancel
  6 a cloud session (CLAUDE_CODE_REMOTE=true) makes no host call; the same fixture locally cancels its replaced run
  7 a refused cancel (a returned refusal, and a raised one) prints one line each and the sweep goes on to the next run; the return is None
  8 the host call count is the cost: 6 reads (runs, branches, two per candidate) and one write per replaced run; with no candidate, exactly the runs read and no write
  9 merge.Host.queue_branches raises Stop on an empty branch list, and answers a listed branch
  10 through the real queue_branches, an empty branch list cancels nothing and prints one unknown line
  11 enqueue_step and confirm_merged each call the sweep once; a run whose head is on its base is kept at both sites
  12 a sweep whose read raises (the runs or a base read), or whose cancel is refused (returned or raised), leaves each call site's verdict unchanged
  13 a replaced run is judged against the base its own queue branch names, not against main
  14 the real unfinished_runs reads each of the five statuses, and the sweep cancels a replaced run under each
  15 the real host makes the recorded gh reads: 16 for five replaced runs (5 runs reads, 1 branches read, two per run) and 5 cancel writes; with no candidate, 5 reads
  16 through the real host, a run whose head is on its base is kept and a run whose head is not is cancelled (headSha is read from the REST row)
  17 a front run with a failed job is kept; a run built on a red entry and a front run with no failed job are cancelled
  18 through the real host, a failed step of a running job and a failed job on the second page keep a front run

NOT PINNED HERE. The exact wording of the printed lines (regex on run id, #n and unknown only). A second page of runs. The reads a
failed-read run skips after its failure. The success path of confirm_merged: its verdict is read where its base fetch is refused,
the first git step after the sweep; the steps after it need a live clone. The fields of a compare reply beyond `status`.

While merge/queue_runs.py is absent, a do-nothing stand-in is used. A missing module is the only import error caught, so a built
module with its own import error still fails loudly. With the stand-in every case fails by an assert, never by an import error.

Each case asserts its control (the run that must be cancelled, or the one unknown line) beside its must-not assert, so a must-not
assert is never a pass on a stand-in that does nothing. Each failure message names one cause. The fake host keeps no file and starts no process,
so the run-folder standard does not apply. The clock is not read.
"""
import contextlib
import io
import json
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

import merge  # noqa: E402  the merge tool: merge.Host (queue_branches, unfinished_runs), the two call sites and merge.Stop

OK = "HTTP/2.0 200 OK\nContent-Type: application/json\n\n"  # a `gh api -i` reply: the header block, then the body
STATUSES = ("requested", "waiting", "pending", "queued", "in_progress")  # literal, not merge.UNFINISHED_STATUSES: case 14 fails when one is dropped
READ_CALLS = ("unfinished_runs", "queue_branches")  # the fake's read names; a base read is logged as ("on_base", base, sha)


class QueueStop(Exception):
    """A failed host read, or a refused cancel that raises, as the fake host raises it. The caller's `errors` tuple names it."""


ERRORS = (QueueStop,)
REAL_ERRORS = (merge.Stop, OSError)  # what the real host raises on a failed read or a refused call


def queue_branch(pr, sha="3f2a9c1"):
    """The queue branch GitHub names a merge group with: gh-readonly-queue/<base>/pr-<n>-<sha>."""
    return "gh-readonly-queue/main/pr-%d-%s" % (pr, sha)


LIVE_OTHER = queue_branch(999, "aaa1111")  # a live queue branch no replaced run here is on: the real queue_branches stops on an empty list


def head_of(run_id):
    """The head commit of run `run_id`, as its row names it (REST head_sha). It never equals the sha suffix of a queue branch."""
    return "%040x" % run_id


def row(run_id, event="merge_group", branch=None, status="in_progress", name="checks", pr=7, head=None):
    """One unfinished run as host.unfinished_runs() lists it. The branch defaults to the queue branch of pr; the head to head_of(run_id)."""
    if branch is None:
        branch = queue_branch(pr)
    # copy-of: merge/merge_host.py: the gh run fields unfinished_runs builds for its reader, plus headSha, the head each run is judged by
    return {"databaseId": run_id, "name": name, "event": event, "headBranch": branch, "status": status,
            "headSha": head_of(run_id) if head is None else head}


class QueueHost:
    """The fake GitHub half of cancel_replaced. Scripted; no gh call. Every host call is logged in order.

    runs: the rows unfinished_runs() answers. branches: the names queue_branches() answers.
    runs_fail, branches_fail: the text a read raises as QueueStop (None: the read answers).
    base_shas: {base name: [head shas on that base]}. on_base(base, sha) answers True for a sha listed under its base. Default: none.
    base_fail: {sha: text}. on_base(base, sha) raises QueueStop for that sha.
    refuse: {run_id: (False, why)} returns a refusal for that cancel; {run_id: "text"} raises QueueStop for it.
    Any run without an entry in refuse is cancelled, and its id lands in `cancelled`.
    failed: the run ids has_failed_job answers True for. jobs_fail: the run ids whose jobs read raises QueueStop.
    """

    def __init__(self, runs=(), branches=(), runs_fail=None, branches_fail=None, refuse=None, base_shas=None, base_fail=None,
                 failed=(), jobs_fail=()):
        self.failed, self.jobs_fail = set(failed), set(jobs_fail)
        self.runs = [dict(r) for r in runs]
        self.branches = list(branches)
        self.runs_fail = runs_fail
        self.branches_fail = branches_fail
        self.refuse = dict(refuse or {})
        self.base_shas = {name: list(shas) for name, shas in (base_shas or {}).items()}
        self.base_fail = dict(base_fail or {})
        self.calls = []  # "unfinished_runs", "queue_branches", ("on_base", base, sha) or ("cancel_run", databaseId), in call order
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

    def on_base(self, base, sha):
        self.calls.append(("on_base", base, sha))
        if sha in self.base_fail:
            raise QueueStop(self.base_fail[sha])
        return sha in self.base_shas.get(base, [])

    def has_failed_job(self, run_id):
        self.calls.append(("has_failed_job", run_id))
        if run_id in self.jobs_fail:
            raise QueueStop("HTTP 502")
        return run_id in self.failed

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
        return [c for c in self.calls if c in READ_CALLS or (isinstance(c, tuple) and c[0] in ("on_base", "has_failed_job"))]

    def writes(self):
        return [c for c in self.calls if isinstance(c, tuple) and c[0] == "cancel_run"]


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

    def test_2_runs_that_must_stay_are_left_alone(self):
        # Control first: run 9202's queue branch is gone, so it is cancelled. Rows: a live queue branch, the default branch, and a run on a
        # gone branch whose head is on its base (a merged group's run: decision push-skip-on-proven-tree).
        live = queue_branch(7, "aaa1111")
        host = QueueHost(runs=[row(9201, pr=7, branch=live), row(9202, pr=8), row(9203, pr=9, branch="main"), row(9204, pr=10)],
                         branches=[live], base_shas={"main": [head_of(9204)]})
        sweep(host)
        self.assertIn(9202, host.cancelled, "control: a merge_group checks run on a gone queue branch was not cancelled: cancelled %r" % host.cancelled)
        self.assertNotIn(9201, host.cancelled, "a merge_group run whose queue branch is live was cancelled")
        self.assertNotIn(9203, host.cancelled, "a merge_group run on the default branch (main, not a queue branch) was cancelled")
        self.assertNotIn(9204, host.cancelled, "a merge_group run whose head is on its base (a merged group's run) was cancelled: that run proves the base's tree")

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
        # The base read fails on the second of two replaced runs, after the first run's base read answered: the first is still not cancelled.
        failing = (
            ("unfinished runs", dict(runs=[row(9401, pr=7)], runs_fail="HTTP 502")),
            ("queue branches", dict(runs=[row(9401, pr=7)], branches_fail="HTTP 502")),
            ("base read of the second run", dict(runs=[row(9401, pr=7), row(9402, pr=8)], base_fail={head_of(9402): "HTTP 502"})),
            ("jobs read of the second run", dict(runs=[row(9401, pr=7), row(9402, pr=8, branch=queue_branch(8, "bbb2222"))],
                                                 base_shas={"main": ["bbb2222"]}, jobs_fail=[9402])),
            ("front read of the second run", dict(runs=[row(9401, pr=7), row(9402, pr=8, branch=queue_branch(8, "bbb2222"))],
                                                  base_fail={"bbb2222": "HTTP 502"}, failed=[9402])),
        )
        for read, kwargs in failing:
            with self.subTest(failed_read=read):
                host = QueueHost(branches=[], **kwargs)
                _, lines = sweep(host)
                self.assertEqual(len(lines), 1, "a failed %s read: want one printed line, got %r" % (read, lines))
                self.assertEqual(len(unknown_lines(lines)), 1, "a failed %s read: the one printed line does not say unknown: %r" % (read, lines))
                self.assertEqual(host.cancelled, [], "a failed %s read still cancelled %r" % (read, host.cancelled))

    def test_5_the_reads_run_in_order_and_every_base_read_comes_before_a_cancel(self):
        # Control: two replaced runs, so each is read on its base and then cancelled. The runs read comes first, the live queue branches second.
        host = QueueHost(runs=[row(9501, pr=7), row(9502, pr=8)], branches=[])
        sweep(host)
        self.assertEqual(host.calls[:2], ["unfinished_runs", "queue_branches"],
                         "the reads ran in the wrong order: want the unfinished runs first, the live queue branches second, got %r" % host.calls)
        heads = {head_of(9501), head_of(9502)}
        bases = [i for i, c in enumerate(host.calls) if isinstance(c, tuple) and c[0] == "on_base" and c[2] in heads]
        reads = [i for i, c in enumerate(host.calls) if not (isinstance(c, tuple) and c[0] == "cancel_run")]
        writes = [i for i, c in enumerate(host.calls) if isinstance(c, tuple) and c[0] == "cancel_run"]
        self.assertEqual(len(bases), 2, "control: want one base read per replaced run, got %d: %r" % (len(bases), host.calls))
        self.assertEqual(len(writes), 2, "control: want both replaced runs cancelled, got %d: %r" % (len(writes), host.calls))
        self.assertLess(max(reads), min(writes), "a cancel ran before every read was made: %r" % host.calls)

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
        # Full fixture: 2 replaced runs, 1 live queue branch, 1 pull_request run. Cost: 6 reads (the runs, the branches, two per replaced
        # run) and 2 writes. The second read per candidate is the kept run's (owner, 01:28 CST Dec 24, 2026: "oh wait this is perfect i didnt even know this is possible yes do this"). Empty subtest: no candidate, so the runs read alone and no write.
        with self.subTest(case="no candidate"):  # first: a failure in the full fixture below stops the test, this subtest must run on its own
            empty = QueueHost(runs=[], branches=[])
            sweep(empty)
            self.assertEqual(empty.reads(), ["unfinished_runs"], "no candidate made reads %r, want exactly the unfinished runs read" % (empty.reads(),))
            self.assertEqual(empty.writes(), [], "no candidate made writes: %r" % (empty.writes(),))
        live = queue_branch(12, "bbb2222")
        host = QueueHost(runs=[row(9801, pr=7), row(9802, pr=8), row(9803, pr=12, branch=live), row(9804, event="pull_request", pr=13)],
                         branches=[live])
        sweep(host)
        self.assertEqual(len(host.reads()), 6, "a call with two replaced runs made %d reads, want 6 (runs, branches, two reads each): %r" % (len(host.reads()), host.calls))
        self.assertEqual(len(host.writes()), 2, "a call with two replaced runs made %d writes, want 2: %r" % (len(host.writes()), host.calls))
        self.assertEqual(sorted(host.cancelled), [9801, 9802], "the replaced runs cancelled were %r, want [9801, 9802]" % host.cancelled)

    def test_13_a_replaced_run_is_judged_against_the_base_its_queue_branch_names(self):
        # Control: the run on the release queue has its head on main only, so it is not on its base (release) and is cancelled.
        # Row: the run on the main queue has its head on main, so it is kept. A base read that always asked main would keep the release
        # run; one that always asked release would cancel the main run.
        release = "gh-readonly-queue/release/pr-13-ccc3333"
        host = QueueHost(runs=[row(13101, pr=7), row(13102, branch=release)], branches=[],
                         base_shas={"main": [head_of(13101), head_of(13102)]})
        sweep(host)
        self.assertIn(13102, host.cancelled, "control: a run whose head is on main but not on its release base was not cancelled: the base read did not name release: cancelled %r" % host.cancelled)
        self.assertNotIn(13101, host.cancelled, "a run whose head is on its main base was cancelled: the base read did not name main: cancelled %r" % host.cancelled)


class SweepHost(merge.Host):
    """The real merge.Host, with what reaches GitHub scripted, so queue_branches runs as the merge tool runs it. No gh call.
    runs: the rows unfinished_runs answers. refs: the live queue branch names (gh-readonly-queue/...), as the matching-refs read lists them.
    runs_fail: the text a runs read raises as Stop (None: it answers). refuse: {run_id: (False, why)} returns a refusal; {run_id: "text"} raises Stop.
    base_shas: the head shas on the base (on_base answers True for those). base_fail: {sha: text}, a sha whose on_base read raises Stop.
    A run without an entry in refuse is cancelled, and its id lands in `cancelled`. A gh call the case does not script is an AssertionError.
    """

    def __init__(self, runs=(), refs=(), runs_fail=None, refuse=None, base_shas=(), base_fail=None):
        super().__init__(repo="owner/repo")
        self.runs = [dict(r) for r in runs]
        self.refs = list(refs)
        self.runs_fail = runs_fail
        self.refuse = dict(refuse or {})
        self.base_shas = list(base_shas)
        self.base_fail = dict(base_fail or {})
        self.cancelled = []

    def gh(self, args, cwd=None, idempotent=False, landed=None, token=None):
        raise AssertionError("the sweep made a gh call this case does not script: %r" % (args,))

    def unfinished_runs(self):
        if self.runs_fail is not None:
            raise merge.Stop(self.runs_fail)
        return [dict(r) for r in self.runs]

    def pages(self, rel, key=None, fields=None, bulk=False, memo=True):
        """The one read queue_branches makes: the matching refs of gh-readonly-queue, one page."""
        assert rel == "git/matching-refs/heads/gh-readonly-queue", "queue_branches read %r, want the matching refs" % rel
        return [{"ref": "refs/heads/" + name} for name in self.refs]

    def on_base(self, base, sha):
        """The one read per replaced run (the compare, see the header). Answered from base_shas here."""
        if sha in self.base_fail:
            raise merge.Stop(self.base_fail[sha])
        return sha in self.base_shas

    def has_failed_job(self, run_id):
        return False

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


def run_call(call):
    """-> (what the call returned, or the exception it raised as a tuple, the text it printed). A raise is compared as a value, so a case fails on its assert."""
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            verdict = call()
    except Exception as e:  # any exception is recorded: the case's assert names the change
        verdict = ("raised", type(e).__name__, str(e))
    return verdict, out.getvalue()


def run_site(site, host):
    """-> (the site's verdict, the text it printed, how many times it called the sweep). The sweep is wrapped, so the case counts its calls."""
    with unittest.mock.patch.object(merge, "cancel_replaced_runs", wraps=merge.cancel_replaced_runs) as spy, \
            unittest.mock.patch.object(merge, "git", fetch_refused):
        verdict, printed = run_call(lambda: SITES[site](host))
    return verdict, printed, spy.call_count


class CallSiteCase(QueueCase):
    def test_11_each_call_site_calls_the_sweep_once_and_keeps_a_run_on_its_base(self):
        # Control: each site reaches the sweep, which cancels the run of #7 on its gone branch. Row: the run of #8 is on a gone branch too,
        # but its head is on its base, so it is kept. Then the sweep is called once per site.
        for site in SITES:
            with self.subTest(site=site):
                host = SweepHost(runs=[row(11101, pr=7), row(11102, pr=8)], refs=[queue_branch(9, "aaa1111")], base_shas=[head_of(11102)])
                _, _, calls = run_site(site, host)
                self.assertIn(11101, host.cancelled, "control: %s did not reach the sweep: cancelled %r" % (site, host.cancelled))
                self.assertNotIn(11102, host.cancelled, "%s cancelled a run whose head is on its base: cancelled %r" % (site, host.cancelled))
                self.assertEqual(calls, 1, "%s called the sweep %d times, want 1" % (site, calls))

    def test_12_a_sweep_that_raises_or_is_refused_keeps_each_verdict(self):
        # Control: no fault, so no run to cancel. Then each fault: the runs read raises, a base read raises, a cancel is refused (returned),
        # a cancel raises a refusal. Each fault must print its line (so it reached the sweep) and leave the site's verdict as the control's.
        other = queue_branch(8, "aaa1111")
        faults = {
            "the runs read raises": (dict(runs=[row(12101, pr=7)], refs=[other], runs_fail="HTTP 502"), "unknown"),
            "a base read raises": (dict(runs=[row(12101, pr=7)], refs=[other], base_fail={head_of(12101): "HTTP 502"}), "unknown"),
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


def stub_run(run_id, status="in_progress"):
    """One unfinished merge_group checks run, as GET actions/runs answers it (REST shape). Its queue branch is gone unless a case lists it live."""
    # copy-of: lint/test_push_skip.py: the REST run row the runs read returns, as push_run and the queue run builder there build it; importing them would load that suite
    return {"id": run_id, "name": "checks", "event": "merge_group", "head_branch": queue_branch(run_id % 1000), "status": status, "head_sha": head_of(run_id)}


class GhStub(merge.Host):
    """The real merge.Host, with Host.gh (the one home of every gh call) answered here. No subprocess is started.
    runs: the checks runs (stub_run rows), listed only under the event and status filter each carries. refs: the live queue branch names.
    base_shas: the head shas on the base; a compare `{sha}...{base}` answers "ahead" for those and "diverged" for the rest.
    `calls` keeps (method, route, status filter or None) in order; `cancelled` keeps the run ids the cancel POSTs named; `unexpected`
    keeps any route or gh command the stub does not answer, and each case asserts it is empty.
    """

    def __init__(self, runs=(), refs=(), base_shas=(), jobs=None):
        super().__init__(repo="owner/repo")
        self.jobs = jobs or {}
        self.runs = [dict(r) for r in runs]
        self.refs = list(refs)
        self.base_shas = list(base_shas)
        self.calls = []
        self.cancelled = []
        self.unexpected = []

    def gh(self, args, cwd=None, idempotent=False, landed=None, token=None):
        if args[0] != "api":
            self.unexpected.append(args)
            return 1, "unexpected gh command"
        method, route = args[args.index("-X") + 1], re.sub(r"^repos/[^/]+/[^/]+/?", "", args[1])
        fields = {}
        for i, arg in enumerate(args):
            if arg == "-f":
                key, _, value = args[i + 1].partition("=")
                fields[key] = value
        self.calls.append((method, route, fields.get("status")))
        cancel = re.fullmatch(r"actions/runs/(\d+)/cancel", route)
        compare = re.fullmatch(r"compare/([0-9a-f]+)\.\.\..+", route)
        if method == "POST" and cancel:
            self.cancelled.append(int(cancel.group(1)))
            return 0, OK
        listing = re.fullmatch(r"actions/runs/(\d+)/jobs", route)
        if method == "GET" and listing:
            jobs = self.jobs.get(int(listing.group(1)), [])
            size, page = int(fields.get("per_page", 30)), int(fields.get("page", 1))
            more = 'Link: <https://api.github.com/x>; rel="next"\n' if page * size < len(jobs) else ""
            head = OK.replace("\n\n", "\n" + more + "\n")
            return 0, head + json.dumps({"total_count": len(jobs), "jobs": jobs[(page - 1) * size:page * size]})
        if method == "GET" and route == "actions/runs":
            # copy-of: lint/test_push_skip.py: the same REST run row stub_run builds, the shape the runs read returns; the stub filters these rows the way that read does
            rows = [{"id": r["id"], "name": r["name"], "event": r["event"], "head_branch": r["head_branch"],
                     "status": r["status"], "head_sha": r["head_sha"]}
                    for r in self.runs if r["status"] == fields.get("status") and r["event"] == fields.get("event")]
            return 0, OK + json.dumps({"total_count": len(rows), "workflow_runs": rows})
        if method == "GET" and route == "git/matching-refs/heads/gh-readonly-queue":
            return 0, OK + json.dumps([{"ref": "refs/heads/" + name} for name in self.refs])
        if method == "GET" and compare:
            return 0, OK + json.dumps({"status": "ahead" if compare.group(1) in self.base_shas else "diverged"})
        self.unexpected.append((method, route))
        return 1, "unexpected route"


class RealHostCase(QueueCase):
    def test_14_the_real_host_reads_each_status_and_cancels_a_run_under_each(self):
        # One replaced run per status, none on its base. Control: each run is cancelled. The statuses read are the five, each once:
        # a status dropped from merge.UNFINISHED_STATUSES leaves its run moving, and that status is missing from the reads.
        stub = GhStub(runs=[stub_run(14100 + i, status) for i, status in enumerate(STATUSES, start=1)], refs=[LIVE_OTHER])
        queue_runs.cancel_replaced(stub, [].append, REAL_ERRORS)
        self.assertEqual(stub.unexpected, [], "the sweep made gh calls the stub does not answer: %r" % stub.unexpected)
        statuses = [status for method, route, status in stub.calls if route == "actions/runs"]
        self.assertEqual(sorted(statuses), sorted(STATUSES), "the runs reads filtered by %r, want each of the five statuses once" % statuses)
        self.assertEqual(sorted(stub.cancelled), [14101, 14102, 14103, 14104, 14105],
                         "a replaced run was not cancelled: cancelled %r, want one per status" % stub.cancelled)

    def test_15_the_real_host_makes_the_recorded_number_of_gh_reads(self):
        # Five replaced runs, one per status, none on its base. The cost decision run-cancel records: one runs read per status (5),
        # one live-branches read (1), two reads per replaced run (10), and one cancel write per replaced run (5): 16 reads, 5 writes.
        # The second read per candidate is the kept run's (owner, 01:28 CST Dec 24, 2026: "oh wait this is perfect i didnt even know this is possible yes do this").
        # Empty subtest: no replaced run, so the five runs reads alone and no write.
        stub = GhStub(runs=[stub_run(15100 + i, status) for i, status in enumerate(STATUSES, start=1)], refs=[LIVE_OTHER])
        queue_runs.cancel_replaced(stub, [].append, REAL_ERRORS)
        self.assertEqual(stub.unexpected, [], "the sweep made gh calls the stub does not answer: %r" % stub.unexpected)
        gets = [call for call in stub.calls if call[0] == "GET"]
        posts = [call for call in stub.calls if call[0] == "POST"]
        self.assertEqual(len(gets), 16, "five replaced runs made %d GET reads, want 16 (5 runs reads, 1 branches read, two per run): %r" % (len(gets), stub.calls))
        self.assertEqual(len(posts), 5, "five replaced runs made %d cancel writes, want 5: %r" % (len(posts), stub.calls))
        with self.subTest(case="no candidate"):
            empty = GhStub(runs=[], refs=[LIVE_OTHER])
            queue_runs.cancel_replaced(empty, [].append, REAL_ERRORS)
            self.assertEqual(len(empty.calls), 5, "no candidate made %d gh calls, want the 5 runs reads alone: %r" % (len(empty.calls), empty.calls))
            self.assertEqual(empty.cancelled, [], "no candidate cancelled %r" % empty.cancelled)

    def test_16_the_real_host_keeps_a_run_whose_head_is_on_its_base(self):
        # Control: a replaced run whose head is not on its base is cancelled, through the real unfinished_runs (its head_sha is read).
        # Row: a replaced run whose head is on its base (a merged group's run) is kept.
        stub = GhStub(runs=[stub_run(16101), stub_run(16102)], refs=[LIVE_OTHER], base_shas=[head_of(16101)])
        queue_runs.cancel_replaced(stub, [].append, REAL_ERRORS)
        self.assertEqual(stub.unexpected, [], "the sweep made gh calls the stub does not answer: %r" % stub.unexpected)
        self.assertIn(16102, stub.cancelled, "control: a replaced run whose head is not on its base was not cancelled: cancelled %r" % stub.cancelled)
        self.assertNotIn(16101, stub.cancelled, "a replaced run whose head is on its base was cancelled: cancelled %r" % stub.cancelled)


def job_row(conclusion="success", status="completed", steps=()):
    """One job of GET actions/runs/{id}/jobs, cut to the keys a reader of failures needs."""
    return {"name": "a job", "status": status, "conclusion": conclusion,
            "steps": [{"name": "a step", "status": "completed", "conclusion": c} for c in steps]}


class QueueRedCase(QueueCase):
    def test_17_a_front_run_with_a_failed_job_is_kept(self):
        # 17101 and 17102 sit on a base main holds, so each was the front entry. 17103 is built on 17101's group, which main does not hold.
        behind = queue_branch(9, head_of(17101))
        host = QueueHost(runs=[row(17101, pr=7), row(17102, pr=8), row(17103, pr=9, branch=behind)], branches=[],
                         base_shas={"main": ["3f2a9c1"]}, failed=[17101, 17103])
        _, lines = sweep(host)
        self.assertIn(17102, host.cancelled, "control: a replaced front run with no failed job was not cancelled: %r" % host.cancelled)
        self.assertIn(17103, host.cancelled, "a run built on a red entry was kept: it was not the front entry")
        self.assertNotIn(17101, host.cancelled, "the front entry's run with a failed job was cancelled, so its list of failures is lost")
        self.assertEqual(lines_naming(lines, 17101), [], "the kept run was named in a printed line")

    def test_18_the_real_host_reads_a_failed_step_and_a_second_page(self):
        # Every run sits on a base main holds. 18101's failing job has not ended; 18102's failed job is the 101st; 18103 has a cancelled
        # job, a skipped one and a running one with no failed step.
        jobs = {18101: [job_row(None, "in_progress", ("success", "failure", None))],
                18102: [job_row() for _ in range(100)] + [job_row("failure")],
                18103: [job_row("cancelled"), job_row("skipped"), job_row(None, "in_progress", ("success", None))]}
        stub = GhStub(runs=[stub_run(run_id) for run_id in jobs], refs=[LIVE_OTHER], base_shas=["3f2a9c1"], jobs=jobs)
        queue_runs.cancel_replaced(stub, [].append, REAL_ERRORS)
        self.assertEqual(stub.unexpected, [], "the sweep made gh calls the stub does not answer: %r" % stub.unexpected)
        self.assertIn(18103, stub.cancelled, "control: a replaced run with no failed job or step was not cancelled: %r" % stub.cancelled)
        self.assertNotIn(18101, stub.cancelled, "a front run whose failing job had not ended yet was cancelled")
        self.assertNotIn(18102, stub.cancelled, "a failed job on the second page of jobs was not read")


if __name__ == "__main__":
    unittest.main()
