#!/usr/bin/env python3
"""Mutation test cases of `merge --lane-lint` (decision merge-split-by-family): classes MutateReportReader, MutateLoadCap, MutateLegVerdictDir,
BatchHeadMutation and LaneLintMutation (the test_mutation_test_* cases of LaneLint), moved out of merge/test_lane_lint.py. Their bodies are unchanged.
CloudLaneLint holds the cases of a cloud session, which runs no lane lint where CI can prove the head.

Run: python3 merge/test_merge_lane_mutate.py
One class: python3 merge/test_merge_lane_mutate.py LaneLintMutation

The fixtures stay in merge/test_lane_lint.py, the one home, and are read here as `tl.<name>`; no TestCase there is bound by name, so this
file collects only the classes below.
The mutation test cases (test_mutation_test_*, in class LaneLintMutation) run the mutate step of checks-mutate-guard after the lint, on a lane whose
diff touches hooks/mutate_*.py (a .mjs counts). Each case is one lane lint: the lane commits a logging stub as the file the head's mutate
command runs, and timed_lint fakes the wall clock, so no case waits on real minutes. Cost per lint: one stub ci-job start, one head worktree,
and one mutate stub start where the step runs (the untouched controls start none). The lint_with_report cases and the tally form run_mutants
prints cost the same per lint. The wrong-cause loop runs six lints. A stub exits 0, or 1 where a case says so: a table is judged by its counts
at any exit code, and a tally at exit 1 fails. Measured: the 30 mutation cases took 16.1 s in one run, with the module's import, before the shard
cases were added; their time and lint-run count are unmeasured since. The shard cases (test_mutation_test_shard_*) run checks-mutate-guard's shard
jobs: a clean lint starts three mutate stubs (unmeasured), and a stop or a FAIL starts fewer.
The progress cases (test_mutation_test_progress_*) check the lines a shard run prints: a start and an end line per shard, and heartbeat
lines while a shard runs (merge.MUTATE_HEARTBEAT_SECONDS, patched small or huge). Their slow shards sleep inside the mutate stub: 1 s in the
heartbeat case (shard 2/3 of two runs), 0.6 s in the timeout case. Their clean runs use the fake clock. Measured: unmeasured.
The closed-stdout cases (test_mutation_test_progress_broken_pipe_*, _value_error_*) make merge.say raise on every shard line; the join case
(test_mutation_test_progress_heartbeat_thread_is_gone_*) holds a heartbeat line until the call joins its thread. Their cost: one lint each, two for the
closed-stdout pair (a control run and the raising run); unmeasured.
BatchHeadMutation (class BatchHeadMutation) lints a touched lane's head, `--lane-lint <pr>`, through the gh shim,
in a cloud session with the old batch lease or with none; the shim's comment list holds a PASS record. Cost per case: one ci-job stub
start, and one mutate stub start where the run starts. Its times are unmeasured since the batch-build cases were removed.
Cost of the process: that of test_lane_lint.py, with its import-time setup.
"""
import contextlib
import io
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import unittest
import unittest.mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import merge  # noqa: E402  merge/merge.py: the tool under test, the same module object test_lane_lint.py patches
import test_merge as tm  # noqa: E402  the git half's fixture and fakes (merge/test_merge.py): importing it runs none of its cases
import test_lane_lint as tl  # noqa: E402  the lane lint's fixtures and bases (merge/test_lane_lint.py), one home: importing it runs none of its cases; it also sets the lint, hooks and testing paths
import cpu_wait  # noqa: E402  the one stand-in for the CPU wait (testing/cpu_wait.py)
import disk_floor  # noqa: E402  the one stand-in for the disk floor (testing/disk_floor.py)
import _nowindow  # noqa: E402  the one home of the hang stop's default (HANG_SECONDS_DEFAULT, hooks/_nowindow.py)
from test_merge import lint_comment  # noqa: E402  the lint comment's one form, in test_merge.py (decision lanes-run-no-full-ci-job)


import guard_load_brake  # noqa: E402  hooks/guard_load_brake.py
BUSY_READING = getattr(guard_load_brake, "busy_reading", None)  # kept before setUpModule stands it in


def setUpModule():
    tm.install_model_guard()  # the test base of test_merge: a join here runs the prose judge, and no case starts `claude -p`
    cpu_wait.start_quiet()  # the lint's CPU wait returns at once here: a live wait reads this host's load and has no time cap
    disk_floor.start_clear()  # the lane lint and the ready checks refuse a full disk first: a live floor reads this host's drives, so the module stands it in


class ModelGuard(tm.ModelGuard):
    """Inherits the test base's model guard case (test_merge.py), so this file's setUpModule is checked by it."""


class MutateReportReader(unittest.TestCase):
    """merge.mutate_report_counts reads the per-file table that format_report prints. Its columns are file, mutants, killed,
    crashed, timeout, survived, rate and silent suites, so the reader takes its counts by column, not by position of a four-count row."""

    def test_the_reader_takes_killed_survived_and_unknown_from_a_table_with_a_timeout_column(self):
        out = tl.mutate_report(12, 6, 1, 3, timeout=2)
        counts = merge.mutate_report_counts(out)
        self.assertIsNotNone(counts, "the reader finds no report in a table with a timeout column, so the lint reads the run as unread:\n" + out)
        # unknown is the crashed count plus the timeout count: a timed-out mutant is one the lint could not read, so it still fails the lint.
        self.assertEqual(counts[:3], (6, 3, 3),
                         "the reader takes the wrong columns of the table (want killed 6, survived 3, unknown 1 crashed + 2 timeout):\n" + out)


class MutateLoadCap(unittest.TestCase):
    """The time limit of each shard run, at each load the reader gives. Why: no job of checks.yml holds a time cap, so no shard run has a
    limit, and a run ends only at the hang stop. merge.sh is stubbed, so no mutation run starts, and the clock is synthetic, so no verdict
    reads the host's time."""

    def setUp(self):
        self.wt = tempfile.mkdtemp(prefix="mutate-load-", dir=tl.RUN_FOLDER)  # this run's folder: its teardown removes the tree
        self.addCleanup(shutil.rmtree, self.wt, True)
        os.makedirs(os.path.join(self.wt, ".github", "workflows"))
        self.jobs = tl.shard_jobs()
        with open(os.path.join(self.wt, ".github", "workflows", "checks.yml"), "w", encoding="utf-8") as f:
            f.write(tl.sharded_workflow(self.jobs))

    def run_check(self, load, timeout_first=False, walls=None, partial=b""):
        """mutate_run_check on the sharded workflow. `load` is one reading (None: no reading), or a list that the reader gives in turn; self.reader
        is that mock, so a case counts its calls. `walls` gives the seconds each merge.sh call takes, shard by shard (none when omitted). The first
        call exits 124, the hang stop's code, with `partial` as its output, when `timeout_first` says so. -> (failures, the timeout of each
        merge.sh call, the printed text)."""
        timeouts, clock = [], tl.WallClock()
        self.calls = []  # the keyword arguments of each merge.sh call, in order
        walls = walls or [0] * len(tl.SHARD_JOBS)

        def sh_stub(args, *rest, **kwargs):
            n = len(timeouts)
            self.calls.append(kwargs)
            timeouts.append(kwargs.get("timeout"))
            if timeout_first and n == 0:
                return 124, partial.decode("utf-8", errors="replace") if isinstance(partial, bytes) else partial
            clock.advance(walls[n])  # the run took this long: mutate_run_check reads its wall time from the clock
            return 0, tl.mutate_report(694, 694, 0, 0)

        self.reader = unittest.mock.Mock(side_effect=load) if isinstance(load, list) else unittest.mock.Mock(return_value=load)
        printed = io.StringIO()
        with unittest.mock.patch.object(merge, "sh", sh_stub), \
                unittest.mock.patch.object(merge, "mutate_load_per_cpu", self.reader, create=True), \
                unittest.mock.patch("time.monotonic", clock.now), contextlib.redirect_stdout(printed):
            _, failures = merge.mutate_run_check(self.wt)
        return failures, timeouts, printed.getvalue()







    def test_each_shard_run_is_a_tree_run_so_a_timeout_ends_its_tree(self):
        """Each shard run starts with tree=True: on Windows a shard that outlives its cap ends its whole process tree, not its leader alone."""
        self.run_check(1.0)
        self.assertEqual(len(self.calls), len(tl.SHARD_JOBS), "mutate_run_check made %d merge.sh calls for %d shard jobs" % (len(self.calls), len(tl.SHARD_JOBS)))
        untree = [i for i, kw in enumerate(self.calls) if kw.get("tree") is not True]
        self.assertEqual(untree, [], "mutate_run_check starts shard run(s) %s with no tree=True, so a timeout leaves their children running on Windows" % untree)

    def test_a_quoted_or_commented_shard_job_key_still_runs_every_shard(self):
        job = tl.SHARD_JOBS[1]
        path = os.path.join(self.wt, ".github", "workflows", "checks.yml")
        plain = tl.sharded_workflow(self.jobs)
        for case, key in (("a quoted key", '"%s":' % job), ("a commented key", "%s:  # the second shard" % job)):
            with self.subTest(case=case):
                self.assertIn("  %s:\n" % job, plain)
                with open(path, "w", encoding="utf-8") as f:
                    f.write(plain.replace("  %s:\n" % job, "  %s\n" % key))
                try:
                    failures, timeouts, _ = self.run_check(1.0)
                except merge.Stop as e:
                    self.fail("the shard job with %s was not read: %s" % (case, e))
                self.assertEqual((len(timeouts), failures), (len(tl.SHARD_JOBS), []), "not every shard ran clean")

    def test_shard_start_line_names_no_cap(self):
        _, _, printed = self.run_check(2.5)
        self.assertNotRegex(printed, r"\bcap\b|\bload\b", "a shard's start line names a cap or a load, which no shard run is held to: " + printed)

    def test_shard_the_hang_stop_ends_fails_as_a_stop_not_a_mutant_verdict(self):
        failures, _, _ = self.run_check(6.0, timeout_first=True)
        stops = [f for f in failures if re.search(r"(?i)\bhang\b|\b124\b", f)]
        self.assertEqual(len(stops), 1, "no failure says the shard the hang stop ended stopped on a hang: %s" % failures)
        self.assertNotIn("survived", " | ".join(failures), "a hung shard is reported as a survived mutant: " + " | ".join(failures))

    def test_shard_runs_have_no_time_limit_at_any_load(self):
        """No shard run has a time limit at any load, and a shard run of two hours passes: no cap bounds it."""
        for load in (0.5, 1.0, 2.5, 6.0, None):
            with self.subTest(load=load):
                _, timeouts, _ = self.run_check(load)
                self.assertEqual(timeouts, [None] * len(tl.SHARD_JOBS), "at load %s per CPU a shard run has a time limit %s, which decision time-limits-end-hangs-only removes" % (load, timeouts))
        failures, _, _ = self.run_check(2.5, walls=[2 * 3600] * len(tl.SHARD_JOBS))
        self.assertEqual(failures, [], "a shard run of two hours was refused, though no cap bounds it: %s" % failures)




    def test_load_per_cpu_is_the_5_minute_average_over_the_cpu_count(self):
        with unittest.mock.patch.object(os, "getloadavg", return_value=(1, 8, 15)), unittest.mock.patch.object(os, "cpu_count", return_value=4):
            self.assertEqual(merge.mutate_load_per_cpu(), 2.0, "the load per CPU is not the 5-minute average over the CPU count")

    def test_load_per_cpu_is_none_when_the_load_average_cannot_be_read(self):
        for error in (OSError("no load average"), AttributeError("no getloadavg")):  # AttributeError: a platform with no load average to read
            with self.subTest(error=type(error).__name__), unittest.mock.patch.object(os, "getloadavg", side_effect=error):
                self.assertIsNone(merge.mutate_load_per_cpu(), "the reader gave a load when the load average raised %s" % type(error).__name__)




    def test_cut_off_shard_that_printed_a_survivor_is_no_survived_failure(self):
        """Why: a shard cut off at its cap judged no mutant survived, so a survivor line it printed before the cut-off is no survived verdict."""
        survivor = b"SURVIVED    hooks/guard.py: flipped the guard\n"  # mutate_shared's per-mutant line
        failures, _, _ = self.run_check(6.0, timeout_first=True, partial=survivor)
        stops = [f for f in failures if re.search(r"(?i)\bhang\b|\b124\b", f)]
        self.assertEqual(len(stops), 1, "a hung shard that printed a survivor gave no stop line: %s" % failures)
        self.assertNotRegex(" | ".join(failures), r"\d+ mutants? survived", "a cut-off shard that printed a survivor is reported as survived mutants: %s" % failures)


class BatchHeadMutation(tl.LaneFixture):
    """Every lane lint of a touched head runs the mutation test (ruling own-eliminate-batch-runner: no pre-join mode). A held lease/batch-runner and
    a PASS comment that names the live head skip nothing. Each case's scope comes first: the lint ran once, at the head the case names, and the
    lane's diff holds what the case claims."""

    def touched_lane(self):
        """Lane PR 7's one commit touches a mutation test file: it adds the mutate script and the workflow of the real job. -> the lane's head."""
        body, script = tl.real_mutate_job()
        return self.push_lane({script: tl.mutate_script(self.mutate_log, out=tl.mutate_report(694, 694, 0, 0)), tl.WORKFLOW_REL: tl.workflow_of(body)})

    def fresh_run(self):
        """Clear the stubs' logs, and fetch origin, so the sha the batch pushed is in this clone."""
        for path in (self.log, self.mutate_log):
            if os.path.exists(path):
                os.remove(path)
        tm.sh(self.co, "git", "fetch", "-q", "origin")

    def diff_files(self, head):
        """The files `head` changes against origin/main."""
        return tm.sh(self.co, "git", "diff", "--name-only", "origin/main", head).splitlines()

    def assert_lint_ran_at(self, head, text):
        """The scope of a pre-join case: the lint ran once, in the lint's merge commit of `head` into main."""
        runs = self.lint_calls()
        self.assertEqual(len(runs), 1, "the lint ran %d times, want once: %s" % (len(runs), text))
        self.assert_lint_merge(runs[0]["head"], head, "main")  # the lint tree is the merge of main and the head

    def lint_pr(self, comments, lease="batch-runner"):
        """`merge --lane-lint 7` in a cloud session, through the real Host on the gh shim, with `comments` as the repo's issue comments. `lease` is
        the hat lease the session holds; None holds none. -> (rc, stdout and stderr)."""
        tm.install_gh_shim(self)
        tm.GhHalf.set(self, issue_comments=comments, checks_seq=[[("touched", "pass", "")]])  # the draft's touched job passed: a PR-number lint reads the head's draft run first
        if lease is not None:
            self.take_lease(lease)
        out, err = io.StringIO(), io.StringIO()
        with self.cloud():
            try:
                rc = self.run_merge("--lane-lint", "7", host=merge.Host(), stdout=out, stderr=err)[0]
            except SystemExit as e:
                rc = e.code
        return rc, out.getvalue() + err.getvalue()

    def assert_touches_mutate_file(self, head):
        """Scope first: the lane's diff against main holds a mutation test file, so the run is the one the case is about."""
        self.assertTrue(any(f.startswith("hooks/mutate_") for f in self.diff_files(head)), "precondition: the lane's diff holds no mutation test file")

    def assert_run_starts_once_at(self, head, text):
        """The lint ran once at `head`, and the mutation test run started once there."""
        self.assert_lint_ran_at(head, text)
        calls = self.mutation_test_calls()
        self.assertEqual(len(calls), 1, "the mutation test run started %d times, want once: %s" % (len(calls), text))
        self.assert_lint_merge(calls[0]["head"], head, "main")  # the mutation tree is the lint's merge commit of main and the head

    def test_a_lint_under_the_old_batch_lease_of_a_head_with_a_pass_starts_the_mutation_test_run_once(self):
        self.use_ci_job(tl.PASSING, 0)
        head = self.touched_lane()
        self.fresh_run()
        self.assert_touches_mutate_file(head)
        rc, text = self.lint_pr([lint_comment(501, head)])
        self.assert_run_starts_once_at(head, text)
        self.assertEqual(rc, 0, text)

    def test_a_lint_with_no_lease_of_a_head_with_a_pass_starts_the_mutation_test_run_once(self):
        self.use_ci_job(tl.PASSING, 0)
        head = self.touched_lane()
        self.fresh_run()
        self.assert_touches_mutate_file(head)
        rc, text = self.lint_pr([lint_comment(501, head)], lease=None)
        self.assert_run_starts_once_at(head, text)
        self.assertEqual(rc, 0, text)


class MutateLegVerdictDir(unittest.TestCase):
    """mutate_run_check hands every shard one folder for the saved verdicts (MUTATE_VERDICT_DIR). The folder sits outside the lint
    tree, which drop_worktree removes when the lint ends, and it is the same on each call, so a rerun of a shard that timed out reads
    what the first run saved. Cost per case: two mutate_run_check calls on the head's eight shard jobs, with the mutate command stubbed."""

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="mutate-leg-dir-", dir=tl.RUN_FOLDER)
        self.addCleanup(shutil.rmtree, self.root, True)
        self.wt = os.path.join(self.root, "lint-tree")
        os.makedirs(os.path.join(self.wt, ".github", "workflows"))
        with open(os.path.join(self.wt, *tl.WORKFLOW_REL.split("/")), "w", encoding="utf-8", newline="\n") as f:
            f.write(tl.sharded_workflow(tl.shard_jobs()))

    def mutate_legs(self):
        """One mutate_run_check call on the lint tree, with each mutate shard answered as a clean run. Return the env of each shard, in order."""
        legs = []
        real_sh = merge.sh

        def sh_recording_legs(args, *rest, **kwargs):
            if tl.mutation_test_run(args):
                legs.append(dict(kwargs.get("env") or {}))
                return 0, tl.mutate_report(694, 694, 0, 0)
            return real_sh(args, *rest, **kwargs)

        with unittest.mock.patch.object(merge, "sh", sh_recording_legs), contextlib.redirect_stdout(io.StringIO()):
            merge.mutate_run_check(self.wt)
        return legs

    def test_each_shard_leg_gets_one_verdict_folder_outside_the_lint_tree_and_the_same_on_a_rerun(self):
        first, second = self.mutate_legs(), self.mutate_legs()
        self.assertEqual(len(first), 8, "precondition: the head's eight shard legs did not all start, got %d" % len(first))
        folders = [leg.get(tl.VERDICT_DIR_ENV) for leg in first + second]
        self.assertTrue(all(folders), "a shard leg got no %s in its env: %r" % (tl.VERDICT_DIR_ENV, folders))
        self.assertEqual(len(set(folders)), 1,
                         "the shard legs and the rerun did not share one verdict folder: %r" % folders)
        folder, tree = os.path.abspath(folders[0]), os.path.abspath(self.wt)
        self.assertNotEqual(os.path.commonpath([folder, tree]), tree,
                            "the verdict folder %s sits inside the lint tree, which drop_worktree removes" % folder)


class LaneLintMutation(tl.LaneFixture):
    """The mutation test run of a lane lint: the lint starts it only for a lane that touches a mutation test file, and judges its report."""

    def closed_stdout_run(self, make_exc):
        """Run the lane lint on the sharded head with merge.say raising make_exc() on every shard progress line, as a closed or broken stdout
        does. -> (rc, stdout, stderr, attempts): attempts are the lines the raise was tried on, oldest first. An error that leaves the lint
        fails the case with its cause; it is not a crash of the test."""
        attempts, real_say = [], merge.say

        def say_raising(*lines):
            if lines and lines[0].startswith(tl.PROGRESS_START):
                attempts.append(lines[0])
                raise make_exc()
            return real_say(*lines)

        error = None
        with tl.heartbeat_every(tl.HEARTBEAT_FAST), unittest.mock.patch.object(merge, "say", say_raising):
            try:
                rc, out, err = self.lane_streams("--lane-lint", "7")
            except AssertionError:
                raise
            except Exception as e:
                error = e
        if error is not None:  # raised here, outside the except: one failure, with no chained traceback
            self.fail("the lint let %s out of a shard progress line, so the run ended in a traceback, not its verdict: %s" % (type(error).__name__, error))
        return rc, out, err, attempts

    def assert_closed_stdout_changes_no_verdict(self, make_exc):
        """Why: a shard progress line that cannot be written must not change the lint's verdict. The run with the raise gives the exit code and the
        PASS lines of the run without it, and tries each shard's start, running and end line in order. Shard 2/8 sleeps 1 s, so its heartbeat fires."""
        self.use_ci_job(tl.PASSING, 0)
        self.push_sharded_lane(tl.shard_jobs(), sleeps={"2/8": 1})
        with tl.heartbeat_every(tl.HEARTBEAT_FAST):
            rc_plain, out_plain, err_plain = self.lane_streams("--lane-lint", "7")
        self.assertEqual(rc_plain, 0, "precondition: the unpatched sharded run does not pass: " + out_plain + err_plain)
        rc, out, err, attempts = self.closed_stdout_run(make_exc)
        self.assertTrue(attempts, "precondition: no shard progress line reached the raise, so the case probes nothing: " + out + err)
        self.assertEqual(rc, rc_plain, "a closed stdout changed the exit code: %d, want %d: %s" % (rc, rc_plain, out + err))
        self.assertEqual(tl.masked_verdict(out), tl.masked_verdict(out_plain), "a closed stdout changed the verdict line: " + out)
        tried = tl.shard_events("\n".join(attempts))
        self.assertEqual([ev for ev in tried if ev[2] != "running"], [(n, 8, kind) for n in range(1, 9) for kind in ("start", "end")],
                         "the lint did not try a start and an end line for each shard, in order: " + "\n".join(attempts))
        self.assertIn((2, 8, "running"), tried, "the heartbeat of shard 2/8 was not tried: " + "\n".join(attempts))
        self.assertNotIn("Traceback", out + err, "the lint printed a traceback: " + out + err)

    def push_renamed_lane(self, old, new):
        """One commit on feat from origin/main that moves `old` to `new` with git mv, pushed from the second clone. -> the pushed head."""
        o = self.other
        tm.sh(o, "git", "fetch", "-q", "origin")
        tm.sh(o, "git", "checkout", "-q", "-B", "feat", "origin/main")
        tm.sh(o, "git", "mv", old, new)
        tm.sh(o, "git", "commit", "-q", "-m", "lane: move %s to %s" % (old, new))
        tm.sh(o, "git", "push", "-q", "-f", "origin", "feat")
        return tm.sh(o, "git", "rev-parse", "HEAD")

    def push_orphan_lane(self, files):
        """One commit on feat with no common ancestor with origin/main: main's whole tree, with `files` (path -> text) written over it. So the
        lane's history is unrelated to main's, and merge-tree cannot read the pair. -> the pushed head."""
        o = self.other
        tm.sh(o, "git", "fetch", "-q", "origin")
        tm.sh(o, "git", "checkout", "-q", "-B", "main", "origin/main")
        tm.sh(o, "git", "checkout", "-q", "--orphan", "feat-orphan")
        for rel, text in files.items():
            tm.put(os.path.join(o, rel), text)
        tm.sh(o, "git", "add", "-A")
        tm.sh(o, "git", "commit", "-q", "-m", "lane without common history: " + ", ".join(sorted(files)))
        tm.sh(o, "git", "push", "-q", "-f", "origin", "feat-orphan:feat")
        return tm.sh(o, "git", "rev-parse", "HEAD")

    def assert_mutation_test_runs_at(self, head, count):
        """The mutate command ran `count` times, each in a detached tree on the lint's merge commit of `head` into main, and every tree is gone afterwards."""
        calls = self.mutation_test_calls()
        self.assertEqual(len(calls), count, "the mutation test run started %d times, want %d" % (len(calls), count))
        for call in calls:
            self.assert_lint_merge(call["head"], head, "main")  # the one home of the merge-commit read
            self.assertTrue(call["detached"], "the mutation test run ran on a branch, not a detached tree")
            self.assertNotEqual(call["cwd"], os.path.realpath(self.co), "the mutation test run ran in the lane checkout")
            self.assertFalse(os.path.exists(call["cwd"]), "the mutate tree is still on disk")
            self.assertFalse(tm.tree_listed(self.co, call["cwd"]), "git still lists the mutate tree")
        self.assertEqual(self.worktrees(), 1, "a worktree is still listed after the lint")

    def assert_one_mutation_test_run(self, head):
        """The mutate command ran once, in a detached tree on the lint's merge commit of `head` into main, and both trees are gone afterwards."""
        self.assert_mutation_test_runs_at(head, 1)

    def push_sharded_lane(self, jobs, shards=None, sleeps=None):
        """The lane's commit: the mutate script, which prints a clean 694-mutant report except for the shards `shards` names
        ({MUTATE_SHARD value: (out, err, rc)}), takes the seconds `sleeps` names ({MUTATE_SHARD value: s}) before each run ends,
        and checks.yml with the shard jobs `jobs` names. -> the lane's head."""
        _, script = tl.real_mutate_job()
        return self.push_lane({script: tl.mutate_script(self.mutate_log, out=tl.mutate_report(694, 694, 0, 0), shards=shards, sleeps=sleeps),
                               tl.WORKFLOW_REL: tl.sharded_workflow(jobs)})

    def test_mutation_test_touched_file_reads_670_unknown_fails_and_names_the_counts_and_time(self):
        body, script = tl.real_mutate_job()
        self.use_ci_job(tl.PASSING, 0)
        report = tl.real_tally(24, unknown=670)
        head = self.push_lane({script: tl.mutate_script(self.mutate_log, out=report), tl.WORKFLOW_REL: tl.workflow_of(body)})
        rc, text = self.timed_lint(1100, "--lane-lint", "7")
        self.assertEqual(rc, 1, "the lint passed a touched mutation test file whose mutation test run read 670 of 694 mutants unknown: " + text)
        self.assertEqual(tl.counts_missing(text, {"killed": 24, "survived": 0, "unknown": 670}), None,
                         "the FAIL output does not name the killed, survived and unknown counts: " + text)
        self.assertIn(tl.tally_of(report), text, "the FAIL output does not show the mutation test run's own tally line: " + text)
        self.assertTrue(tl.wall_time_shown(text, 1100), "the FAIL output does not name the wall time of the mutation test run: " + text)
        self.assert_one_mutation_test_run(head)

    def test_mutation_test_tally_one_unknown_fails_and_names_it_and_the_report_line(self):  # any unknown fails, as CI fails it
        body, script = tl.real_mutate_job()
        self.use_ci_job(tl.PASSING, 0)
        report = tl.real_tally(693, unknown=1)
        head = self.push_lane({script: tl.mutate_script(self.mutate_log, out=report), tl.WORKFLOW_REL: tl.workflow_of(body)})
        rc, text = self.timed_lint(437, "--lane-lint", "7")
        self.assertEqual(rc, 1, "the lint passed a tally with 1 unknown mutant, where CI fails any unknown: " + text)
        self.assertEqual(tl.pass_lines(text), [], "the lint printed a PASS line for a tally with 1 unknown mutant: " + text)
        self.assertEqual(tl.counts_missing(text, {"unknown": 1}), None, "the FAIL output does not name unknown 1: " + text)
        self.assertIn(tl.tally_of(report), text, "the FAIL output does not show the mutation test run's own tally line: " + text)
        self.assert_one_mutation_test_run(head)

    def test_mutation_test_touched_file_clean_run_passes_and_shows_the_wall_time_and_counts(self):
        body, script = tl.real_mutate_job()
        self.use_ci_job(tl.PASSING, 0)
        head = self.push_lane({script: tl.mutate_script(self.mutate_log, out=tl.mutate_report(694, 694, 0, 0)), tl.WORKFLOW_REL: tl.workflow_of(body)})
        rc, text = self.timed_lint(437, "--lane-lint", "7")
        self.assertEqual(rc, 0, text)
        lines = tl.pass_lines(text)
        self.assertEqual(len(lines), 1, text)
        self.assertTrue(tl.wall_time_shown(lines[0], 437), "the PASS line shows no wall time of the mutation test run: " + text)
        self.assertEqual(tl.counts_missing(lines[0], {"killed": 694, "survived": 0, "unknown": 0}), None,
                         "the PASS line does not name the killed, survived and unknown counts: " + text)
        self.assert_one_mutation_test_run(head)

    def test_mutation_test_untouched_lane_never_starts_the_run(self):  # the control: a lane whose diff holds no mutation test file never starts its run
        body, script = tl.real_mutate_job()
        self.use_ci_job(tl.PASSING, 0)
        self.push_main({script: tl.mutate_script(self.mutate_log, out=tl.mutate_report(694, 694, 0, 0))})
        self.push_lane({"hooks/guard.py": "GUARD = 1\n", tl.WORKFLOW_REL: tl.workflow_of(body)}, from_main=True)
        rc, text = self.timed_lint(437, "--lane-lint", "7")
        self.assertEqual(rc, 0, text)
        self.assertEqual(len(tl.pass_lines(text)), 1, text)
        self.assertEqual(len(self.lint_calls()), 1, "the lint did not run once on an untouched lane: " + text)
        self.assertEqual(self.mutation_test_calls(), [], "the mutation test run started on a lane whose diff holds no mutation test file: " + text)

    def test_mutation_test_run_past_a_cap_in_checks_yml_passes(self):
        # The lint reads no time cap from checks.yml: a 5-minute run passes at a head whose checks.yml names a 3-minute cap.
        body, script = tl.real_mutate_job()
        self.use_ci_job(tl.PASSING, 0)
        head = self.push_lane({script: tl.mutate_script(self.mutate_log, out=tl.mutate_report(694, 694, 0, 0)), tl.WORKFLOW_REL: tl.workflow_of(tl.with_cap(body, 3))})
        rc, text = self.timed_lint(300, "--lane-lint", "7")
        self.assertEqual(rc, 0, "the lint refused a 5-min run at a head whose checks.yml names a 3-minute cap, which no run is held to: " + text)
        self.assert_one_mutation_test_run(head)

    def test_mutation_test_command_is_read_from_the_head_checks_yml(self):
        body, script = tl.real_mutate_job()
        self.use_ci_job(tl.PASSING, 0)
        alt = "hooks/mutate_alt.py"
        clean = tl.mutate_script(self.mutate_log, out=tl.mutate_report(694, 694, 0, 0))
        head = self.push_lane({script: clean, alt: clean,
                               tl.WORKFLOW_REL: tl.workflow_of(tl.with_edit(body, r"run: python3 hooks/mutate_guard\.py", "run: python3 " + alt))})
        rc, text = self.timed_lint(437, "--lane-lint", "7")
        self.assertEqual([c["argv"][0] for c in self.mutation_test_calls()], [alt],
                         "the mutation test runs were not the one command checks.yml gives at the head: " + text)
        self.assertEqual(rc, 0, text)
        self.assert_one_mutation_test_run(head)

    def test_mutation_test_crashed_run_with_no_report_fails_the_lint(self):
        body, script = tl.real_mutate_job()
        self.use_ci_job(tl.PASSING, 0)
        trace = 'Traceback (most recent call last):\n  File "hooks/mutate_guard.py", line 9, in <module>\nRuntimeError: boom\n'
        head = self.push_lane({script: tl.mutate_script(self.mutate_log, err=trace, rc=1), tl.WORKFLOW_REL: tl.workflow_of(body)})
        rc, text = self.timed_lint(60, "--lane-lint", "7")
        self.assertEqual(rc, 1, "the lint passed a mutation test run that crashed with no report: " + text)
        self.assertEqual(tl.pass_lines(text), [], "the crashed mutation test run printed a PASS line: " + text)
        self.assert_one_mutation_test_run(head)

    def test_mutation_test_run_that_prints_no_report_is_not_a_pass(self):  # the empty state: exit 0 and no counts to read
        body, script = tl.real_mutate_job()
        self.use_ci_job(tl.PASSING, 0)
        head = self.push_lane({script: tl.mutate_script(self.mutate_log, out="", rc=0), tl.WORKFLOW_REL: tl.workflow_of(body)})
        rc, text = self.timed_lint(437, "--lane-lint", "7")
        self.assertNotEqual(rc, 0, "the lint passed a mutation test run that printed no report, so it read no count: " + text)
        self.assertEqual(tl.pass_lines(text), [], "the lint printed a PASS line for a mutation test run with no report: " + text)
        self.assert_one_mutation_test_run(head)

    def test_mutation_test_sharded_run_with_no_report_shows_the_stdout_tail_in_the_fail(self):  # the eight shard jobs: the usual head
        """Why: with shards, the run that fails is one shard job, so the FAIL must name that job and show the cause its stdout prints."""
        marker = "ERROR ambiguous mutation, anchor text matches 2 places: guard-case-7"
        self.use_ci_job(tl.PASSING, 0)
        head = self.push_sharded_lane(tl.shard_jobs(), shards={"2/8": (marker + "\n", "", 1)})
        rc, text = self.timed_lint(60, "--lane-lint", "7")
        self.assertEqual(rc, 1, "the lint passed a shard whose run exited 1 with no report: " + text)
        self.assertTrue(any(tl.SHARD_JOBS[1] in line and "printed no report" in line for line in text.splitlines()),
                        "the FAIL does not name the shard job whose run printed no report: " + text)
        self.assertTrue(tl.stdout_tail_shown(text, marker),
                        "the FAIL does not show the last stdout line of the run that printed no report, so its cause is not read: " + text)
        self.assert_mutation_test_runs_at(head, 2)

    def test_mutation_test_one_job_run_with_no_report_shows_the_stdout_tail_in_the_fail(self):
        marker = "ERROR ambiguous mutation, anchor text matches 2 places: guard-case-7"
        rc, text, head = self.lint_with_report(marker + "\n", rc=1)
        self.assertEqual(rc, 1, "the lint passed a run that exited 1 with no report: " + text)
        self.assertIn("printed no report that can be read", text, "the FAIL does not name the run that printed no report: " + text)
        self.assertTrue(tl.stdout_tail_shown(text, marker),
                        "the FAIL does not show the last stdout line of the run that printed no report, so its cause is not read: " + text)
        self.assert_one_mutation_test_run(head)

    def test_mutation_test_long_stdout_tail_run_with_no_report_shows_the_last_lines_not_the_first(self):  # the full-size state: 200 stdout lines
        """Why: the cause is the last stdout line. The FAIL shows the last TOUCHED_TAIL_LINES lines, the window a failing test's output uses: not
        the whole stdout, which would bury the cause, and not only the last line, which would drop the lines that explain it."""
        marker = "ERROR ambiguous mutation, anchor text matches 2 places: guard-case-7"
        lines = ["mutate step line %d: reading the next file" % i for i in range(1, 200)] + [marker]
        rc, text, head = self.lint_with_report("".join(line + "\n" for line in lines), rc=1)
        self.assertEqual(rc, 1, "the lint passed a run that exited 1 with no report: " + text)
        tail = merge.TOUCHED_TAIL_LINES
        shown = [n for n, line in enumerate(lines, 1) if tl.stdout_tail_shown(text, line)]
        self.assertEqual(shown, list(range(len(lines) - tail + 1, len(lines) + 1)),
                         "the FAIL shows stdout lines %s of a 200-line run, not its last %d (TOUCHED_TAIL_LINES): %s" % (shown, tail, text))
        self.assert_one_mutation_test_run(head)

    def test_mutation_test_readable_report_run_shows_no_stdout_tail_in_the_fail(self):  # the control: a readable report already names the cause, so no stdout line is added
        marker = "STDOUT-TAIL-MARK: printed after a readable report"
        rc, text, head = self.lint_with_report(tl.mutate_report(694, 693, 0, 1) + marker + "\n", rc=1)
        self.assertEqual(rc, 1, "the lint passed a readable report with 1 survivor: " + text)
        self.assertEqual(tl.counts_missing(text, {"survived": 1}), None, "the FAIL output does not name survived 1: " + text)
        self.assertEqual(tl.pass_lines(text), [], "the lint printed a PASS line for a readable report with 1 survivor: " + text)
        self.assertFalse(tl.stdout_tail_shown(text, marker),
                         "the FAIL shows a stdout line after a readable report, where the report already names the cause: " + text)
        self.assert_one_mutation_test_run(head)

    def test_mutation_test_run_that_hangs_after_printing_shows_the_stdout_tail_in_the_fail(self):  # the hang stop ends it with exit 124 and its output
        """Why: a mutation run that prints its cause and then hangs keeps that cause in the output the hang stop returns with exit 124
        (no time limit: the stop ends a run only on a hang). The FAIL must name the hang and show the line, not say the run printed no stdout."""
        marker = "ERROR early cause: guard-case-7 stopped before its report"
        body, script = tl.real_mutate_job()
        self.use_ci_job(tl.PASSING, 0)
        self.push_lane({script: tl.mutate_script(self.mutate_log, out=tl.mutate_report(694, 694, 0, 0)), tl.WORKFLOW_REL: tl.workflow_of(body)})
        real_sh = merge.sh

        def sh_hanging_after_printing(args, *rest, **kwargs):
            if tl.mutation_test_run(args):
                return _nowindow.HANG_EXIT, marker
            return real_sh(args, *rest, **kwargs)

        with unittest.mock.patch.object(merge, "sh", sh_hanging_after_printing):
            rc, text = self.run_lane("--lane-lint", "7")
        self.assertEqual(rc, 1, "the lint did not FAIL a mutation test run that hung after printing: " + text)
        self.assertIn("hung", text, "the FAIL does not say the mutation run hung, so the hang stop's cause is not named: " + text)
        self.assertTrue(tl.stdout_tail_shown(text, marker),
                        "the FAIL does not show the line the run printed before its hang, so its cause is not read: " + text)
        self.assertNotIn("printed no stdout", text, "the FAIL says the run printed no stdout, though it printed a line before its hang: " + text)

    def test_mutation_test_touched_mjs_file_starts_the_run(self):
        body, script = tl.real_mutate_job()
        self.use_ci_job(tl.PASSING, 0)
        self.push_main({script: tl.mutate_script(self.mutate_log, out=tl.mutate_report(694, 694, 0, 0))})
        head = self.push_lane({"hooks/mutate_js.mjs": "export const stub = 1;\n", tl.WORKFLOW_REL: tl.workflow_of(body)}, from_main=True)
        rc, text = self.timed_lint(437, "--lane-lint", "7")
        self.assertTrue(self.mutation_test_calls(), "a lane touching hooks/mutate_js.mjs did not start the mutation test run: " + text)
        self.assertEqual(rc, 0, text)
        self.assert_one_mutation_test_run(head)

    def test_mutation_test_table_unknown_fails_at_each_count_from_one_to_six(self):  # zero tolerance: any unknown fails, as CI fails it
        for n in range(1, 7):
            with self.subTest(unknown=n):
                rc, text, head = self.lint_with_report(tl.mutate_report(694, 694 - n, n, 0))
                self.assertEqual(rc, 1, "the lint passed a table with %d unknown: %s" % (n, text))
                self.assertEqual(tl.counts_missing(text, {"unknown": n}), None, "the FAIL output does not name unknown %d: %s" % (n, text))
                self.assert_one_mutation_test_run(head)

    def test_mutation_test_tally_wrong_cause_fails_at_each_count_from_one_to_six(self):
        """The tally form is the command's own verdict: any wrong cause fails, and the FAIL names it."""
        for n in range(1, 7):
            with self.subTest(wrong_cause=n):
                rc, text, head = self.lint_with_report(tl.real_tally(694 - n, wrong=n))
                self.assertEqual(rc, 1, "the lint passed a tally with %d wrong cause: %s" % (n, text))
                self.assertEqual(tl.counts_missing(text, {"wrong cause": n}), None,
                                 "the FAIL output does not name wrong cause %d: %s" % (n, text))
                self.assert_one_mutation_test_run(head)

    def test_mutation_test_tally_one_survivor_fails_and_names_it(self):
        rc, text, head = self.lint_with_report(tl.real_tally(689, survived=1, wrong=4))
        self.assertEqual(rc, 1, "the lint passed a tally with 1 survivor: " + text)
        self.assertEqual(tl.counts_missing(text, {"survived": 1}), None, "the FAIL output does not name survived 1: " + text)
        self.assert_one_mutation_test_run(head)

    def test_mutation_test_tally_wrong_cause_at_exit_1_fails_and_names_the_count(self):
        rc, text, head = self.lint_with_report(tl.real_tally(690, wrong=4), rc=1)
        self.assertEqual(rc, 1, "the lint passed a tally with 4 wrong cause at exit 1: " + text)
        self.assertEqual(tl.counts_missing(text, {"wrong cause": 4}), None, "the FAIL output does not name wrong cause 4: " + text)
        self.assert_one_mutation_test_run(head)

    def test_mutation_test_tally_zero_unknown_and_zero_survived_passes_with_time_and_unknown_0(self):  # the control: a clean tally passes
        rc, text, head = self.lint_with_report(tl.real_tally(694))
        self.assertEqual(rc, 0, "the lint refused a clean tally of 694 of 694 killed: " + text)
        lines = tl.pass_lines(text)
        self.assertEqual(len(lines), 1, text)
        self.assertTrue(tl.wall_time_shown(lines[0], 437), "the PASS line shows no wall time of the mutation test run: " + text)
        self.assertIn("unknown 0", lines[0], "the PASS line does not show unknown 0: " + text)
        self.assertEqual(tl.counts_missing(lines[0], {"killed": 694, "survived": 0, "unknown": 0}), None,
                         "the PASS line does not name the tally's counts: " + text)
        self.assert_one_mutation_test_run(head)

    def test_mutation_test_clean_tally_at_exit_1_fails_the_lint(self):  # the bypass: a clean tally that exits 1 leaves CI red, so it is no pass
        rc, text, head = self.lint_with_report(tl.real_tally(694), rc=1)
        self.assertEqual(rc, 1, "the lint passed a clean tally of 694 of 694 killed while the command exited 1, so CI is red: " + text)
        self.assertEqual(tl.pass_lines(text), [], "the lint printed a PASS line for a clean tally at exit 1: " + text)
        self.assert_one_mutation_test_run(head)

    def test_mutation_test_table_unknown_fails_at_exit_1_whatever_the_count(self):  # zero tolerance at any exit code
        for n in (1, 5):
            with self.subTest(unknown=n):
                rc, text, head = self.lint_with_report(tl.mutate_report(694, 694 - n, n, 0), rc=1)
                self.assertEqual(rc, 1, "the lint passed a table with %d unknown at exit 1: %s" % (n, text))
                self.assertEqual(tl.counts_missing(text, {"unknown": n}), None, "the FAIL output does not name unknown %d: %s" % (n, text))
                self.assert_one_mutation_test_run(head)

    def test_mutation_test_tally_one_survivor_fails_at_exit_1_and_names_it(self):  # the control: a survivor fails whatever the exit code
        rc, text, head = self.lint_with_report(tl.real_tally(689, survived=1, wrong=4), rc=1)
        self.assertEqual(rc, 1, "the lint passed a tally with 1 survivor at exit 1: " + text)
        self.assertEqual(tl.counts_missing(text, {"survived": 1}), None, "the FAIL output does not name survived 1: " + text)
        self.assert_one_mutation_test_run(head)

    def test_mutation_test_lint_unknown_ok_lifts_the_unknown_and_a_clean_mutation_run_still_starts(self):  # the control: the lift is unchanged at a hand-off
        body, script = tl.real_mutate_job()
        self.use_ci_job(tl.UNKNOWN, 2)  # liftable: --lint-unknown-ok lifts it, and the clean mutation test run still starts
        head = self.push_lane({script: tl.mutate_script(self.mutate_log, out=tl.mutate_report(694, 694, 0, 0)), tl.WORKFLOW_REL: tl.workflow_of(body)})
        rc, text = self.timed_lint(437, "--lane-lint", "7", "--lint-unknown-ok", "shellcheck is not on this box")
        self.assertEqual(rc, 0, "--lint-unknown-ok did not lift a liftable unknown beside a clean mutation test run: " + text)
        self.assertEqual(tl.pass_lines(text), [], "--lint-unknown-ok printed a PASS line for a lint that reads unknown: " + text)
        self.assertIn("shellcheck is not on this box", text, "--lint-unknown-ok did not print its reason: " + text)
        self.assert_one_mutation_test_run(head)

    def test_mutation_test_lint_unknown_ok_does_not_lift_a_red_mutation_run(self):  # the mutation FAIL stops before the unknown lift
        body, script = tl.real_mutate_job()
        self.use_ci_job(tl.UNKNOWN, 2)  # the lint reads unknown: liftable, so the mutation test run still starts
        head = self.push_lane({script: tl.mutate_script(self.mutate_log, out=tl.real_tally(693, survived=1)), tl.WORKFLOW_REL: tl.workflow_of(body)})
        rc, text = self.timed_lint(437, "--lane-lint", "7", "--lint-unknown-ok", "shellcheck is not on this box")
        self.assertEqual(rc, 1, "--lint-unknown-ok lifted a red mutation test run beside an unknown lint: " + text)
        self.assertEqual(tl.pass_lines(text), [], "--lint-unknown-ok printed a PASS line beside a red mutation test run: " + text)
        self.assertEqual(tl.counts_missing(text, {"survived": 1}), None, "the FAIL output does not name survived 1: " + text)
        self.assert_one_mutation_test_run(head)

    def test_mutation_test_command_that_cannot_start_is_a_fail_line_not_a_traceback(self):  # a missing program: a FAIL line, never a crash or a PASS
        body, script = tl.real_mutate_job()
        self.use_ci_job(tl.PASSING, 0)
        missing = tl.with_edit(body, r"run: python3 hooks/mutate_guard\.py", "run: no-such-python-missing hooks/mutate_guard.py")
        self.push_lane({script: tl.mutate_script(self.mutate_log, out=tl.real_tally(694)), tl.WORKFLOW_REL: tl.workflow_of(missing)})
        try:
            rc, text = self.timed_lint(437, "--lane-lint", "7")
        except Exception as error:  # the start error escaped the lint, which must print a FAIL line instead
            self.fail("the lint raised %s when the mutation test command could not start, where it must print a FAIL line: %s" % (type(error).__name__, error))
        self.assertNotIn("Traceback", text, "the lint printed a traceback when the mutation test command could not start: " + text)
        self.assertEqual(tl.pass_lines(text), [], "the lint printed a PASS line when the mutation test command could not start: " + text)
        self.assertRegex(text, r"FAIL", "the lint printed no FAIL line when the mutation test command could not start: " + text)
        self.assertEqual(rc, 1, "the lint passed a lane whose mutation test command could not start: " + text)

    def test_mutation_test_renamed_file_starts_the_run(self):  # git's rename detection lists only the new path of a moved file
        body, script = tl.real_mutate_job()
        self.use_ci_job(tl.PASSING, 0)
        self.push_main({script: tl.mutate_script(self.mutate_log, out=tl.mutate_report(694, 694, 0, 0)), tl.WORKFLOW_REL: tl.workflow_of(body),
                        "hooks/mutate_shared.py": "SHARED = 1\n" * 40})
        head = self.push_renamed_lane("hooks/mutate_shared.py", "hooks/mutation_shared.py")
        rc, text = self.timed_lint(437, "--lane-lint", "7")
        self.assertEqual(rc, 0, text)
        self.assert_one_mutation_test_run(head)

    def test_mutation_test_shallow_untouched_lane_stops_as_unknown_and_runs_no_lint(self):  # the lane has no merge base with main
        """merge-tree refuses the unrelated history, so the clash check reads unknown: an unknown stop before the lint, never a PASS
        (merge.py's rule for a merge-tree that cannot read). Neither the lint nor the mutation test run starts."""
        body, script = tl.real_mutate_job()
        self.use_ci_job(tl.PASSING, 0)
        self.push_main({script: tl.mutate_script(self.mutate_log, out=tl.mutate_report(694, 694, 0, 0)), tl.WORKFLOW_REL: tl.workflow_of(body)})
        self.push_orphan_lane({"hooks/guard.py": "GUARD = 1\n"})
        rc, text = self.timed_lint(437, "--lane-lint", "7")
        self.assertEqual(rc, 1, "the lint passed a lane with no merge base, whose history merge-tree cannot read: " + text)
        self.assertEqual(tl.pass_lines(text), [], "the lint printed a PASS line for a lane with no merge base: " + text)
        self.assertRegex(text, r"is unknown, not a pass", "the stop for a lane with no merge base does not say unknown: " + text)
        self.assertEqual(self.lint_calls(), [], "the lint ran on a lane with no merge base: " + text)
        self.assertEqual(self.mutation_test_calls(), [], "the mutation test run started on a lane whose diff holds no mutation test file: " + text)

    def test_mutation_test_shallow_touched_lane_stops_as_unknown_and_starts_no_mutation_run(self):  # the lane has no merge base with main and changes the mutate command's script
        """The touched lane stops as unknown at the same clash check, so the mutation test run never starts on unreadable history."""
        body, script = tl.real_mutate_job()
        self.use_ci_job(tl.PASSING, 0)
        clean = tl.mutate_script(self.mutate_log, out=tl.mutate_report(694, 694, 0, 0))
        self.push_main({script: clean, tl.WORKFLOW_REL: tl.workflow_of(body)})
        self.push_orphan_lane({script: clean + "# lane edit\n"})
        rc, text = self.timed_lint(437, "--lane-lint", "7")
        self.assertEqual(rc, 1, "the lint passed a touched lane with no merge base, whose history merge-tree cannot read: " + text)
        self.assertEqual(tl.pass_lines(text), [], "the lint printed a PASS line for a touched lane with no merge base: " + text)
        self.assertRegex(text, r"is unknown, not a pass", "the stop for a touched lane with no merge base does not say unknown: " + text)
        self.assertEqual(self.lint_calls(), [], "the lint ran on a touched lane with no merge base: " + text)
        self.assertEqual(self.mutation_test_calls(), [], "the mutation test run started on a lane with no merge base, whose history was unreadable: " + text)

    def test_mutation_test_run_of_90_minutes_passes(self):
        # No time cap bounds a run: a 90-minute run that prints its report passes. Only a hang stops one.
        body, script = tl.real_mutate_job()
        self.use_ci_job(tl.PASSING, 0)
        head = self.push_lane({script: tl.mutate_script(self.mutate_log, out=tl.mutate_report(694, 694, 0, 0)), tl.WORKFLOW_REL: tl.workflow_of(body)})
        rc, text = self.timed_lint(90 * 60, "--lane-lint", "7")
        self.assertEqual(rc, 0, "the lint refused a 90-minute run that printed its report: " + text)
        self.assertEqual(len(tl.pass_lines(text)), 1, text)
        self.assert_one_mutation_test_run(head)

    def test_mutation_test_run_is_started_with_no_time_limit(self):
        body, script = tl.real_mutate_job()
        self.use_ci_job(tl.PASSING, 0)
        head = self.push_lane({script: tl.mutate_script(self.mutate_log, out=tl.mutate_report(694, 694, 0, 0)), tl.WORKFLOW_REL: tl.workflow_of(body)})
        rc, text = self.timed_lint(437, "--lane-lint", "7")
        self.assertEqual(len(self.mutation_test_kwargs), 1, "the mutation test run started %d times, want once" % len(self.mutation_test_kwargs))
        self.assertIsNone(self.mutation_test_kwargs[0].get("timeout"),
                          "the lint started the mutation test run under a time limit, which decision time-limits-end-hangs-only removes: " + text)
        self.assert_one_mutation_test_run(head)

    def test_mutation_test_run_the_hang_stop_ends_fails_the_lint_and_names_the_hang(self):  # the hang stop ends the run with exit 124: a FAIL that names the hang
        body, script = tl.real_mutate_job()
        self.use_ci_job(tl.PASSING, 0)
        self.push_lane({script: tl.mutate_script(self.mutate_log, out=tl.mutate_report(694, 694, 0, 0)), tl.WORKFLOW_REL: tl.workflow_of(body)})
        real_sh = merge.sh

        def sh_hung(args, *rest, **kwargs):
            if tl.mutation_test_run(args):
                return 124, ""
            return real_sh(args, *rest, **kwargs)

        with unittest.mock.patch.object(merge, "sh", sh_hung):
            rc, text = self.run_lane("--lane-lint", "7")
        self.assertEqual(rc, 1, "the lint did not FAIL a mutation test run that the hang stop ended: " + text)
        self.assertEqual(tl.pass_lines(text), [], "the lint printed a PASS line for a mutation test run that the hang stop ended: " + text)
        self.assertNotIn("Traceback", text, "the lint crashed on a mutation test run that the hang stop ended: " + text)
        self.assertRegex(text, r"(?i)\bhang\b|\b124\b", "the FAIL output does not name the hang stop (its exit 124): " + text)

    def test_mutation_test_base_only_mutate_change_starts_no_run_on_a_normal_clone(self):  # the lane's own diff holds no mutation test file
        body, script = tl.real_mutate_job()
        self.use_ci_job(tl.PASSING, 0)
        self.push_lane({"hooks/guard.py": "GUARD = 1\n", tl.WORKFLOW_REL: tl.workflow_of(body)})
        self.push_main({script: tl.mutate_script(self.mutate_log, out=tl.mutate_report(694, 694, 0, 0)), "hooks/mutate_shared.py": "SHARED = 1\n"})
        rc, text = self.timed_lint(437, "--lane-lint", "7")
        self.assertEqual(rc, 0, text)
        self.assertEqual(len(self.lint_calls()), 1, "the lint did not run once on the lane: " + text)
        self.assertEqual(self.mutation_test_calls(), [], "the mutation test run started on a lane whose own diff holds no mutation test file: " + text)

    def test_mutation_test_touched_lane_on_a_normal_clone_starts_one_run(self):
        body, script = tl.real_mutate_job()
        self.use_ci_job(tl.PASSING, 0)
        head = self.push_lane({script: tl.mutate_script(self.mutate_log, out=tl.mutate_report(694, 694, 0, 0)), tl.WORKFLOW_REL: tl.workflow_of(body)})
        rc, text = self.timed_lint(437, "--lane-lint", "7")
        self.assertEqual(rc, 0, text)
        self.assert_one_mutation_test_run(head)

    def test_mutation_test_shard_jobs_each_start_in_turn_with_no_time_cap(self):
        """Why: the mutation test runs in eight shard jobs. Decision time-limits-end-hangs-only removes every job time cap, so no shard
        job names a cap, and the lint starts each shard's run in turn, with that shard's MUTATE_SHARD and no time cap of its own."""
        jobs = {job: re.sub(r"^    timeout-minutes: \d+\n", "", text, flags=re.M) for job, text in tl.shard_jobs().items()}
        for i, job in enumerate(tl.SHARD_JOBS, 1):
            self.assertIn("      - name: Guard mutation test, shard %d/8\n" % i, jobs[job], "precondition: %s has no step for shard %d/8" % (job, i))
        self.use_ci_job(tl.PASSING, 0)
        head = self.push_sharded_lane(jobs)
        rc, text = self.timed_lint(60, "--lane-lint", "7")
        self.assertEqual(rc, 0, "the lint refused a sharded head whose eight shard runs are clean and carry no cap: " + text)
        self.assertEqual([c["shard"] for c in self.mutation_test_calls()], ["1/8", "2/8", "3/8", "4/8", "5/8", "6/8", "7/8", "8/8"],
                         "the lint did not start the eight shard runs in shard order, one each: " + text)
        self.assertEqual([k.get("timeout") for k in self.mutation_test_kwargs], [None] * 8,
                         "a shard run was started under a time cap, which decision time-limits-end-hangs-only removes: " + text)
        self.assert_mutation_test_runs_at(head, 8)

    def test_mutation_test_one_job_head_with_the_old_step_name_still_runs_once(self):  # the control: the one-job head the lint read before the split still runs once
        body, script = tl.real_mutate_job()
        self.assertIn("      - name: %s\n" % tl.MUTATE_STEP, body, "precondition: the one-job head's step does not carry the old name, so the case probes nothing")
        self.use_ci_job(tl.PASSING, 0)
        head = self.push_lane({script: tl.mutate_script(self.mutate_log, out=tl.mutate_report(694, 694, 0, 0)), tl.WORKFLOW_REL: tl.workflow_of(body)})
        rc, text = self.timed_lint(437, "--lane-lint", "7")
        self.assertEqual(rc, 0, text)
        self.assert_one_mutation_test_run(head)

    def test_mutation_test_shard_job_whose_run_is_not_one_line_stops_the_lint_and_names_that_job(self):  # the first job reads clean, so the stop is the third job's
        jobs = tl.shard_jobs()
        jobs[tl.SHARD_JOBS[2]] = tl.with_edit(jobs[tl.SHARD_JOBS[2]], r"^        run: python3 hooks/mutate_guard\.py$",
                                        "        run: |\n          python3 hooks/mutate_guard.py\n          echo shard 3")
        self.use_ci_job(tl.PASSING, 0)
        self.push_sharded_lane(jobs)
        rc, text = self.timed_lint(60, "--lane-lint", "7")
        self.assertNotEqual(rc, 0, "the lint passed a shard job whose run is not one line: " + text)
        self.assertIn(tl.SHARD_JOBS[2], text, "the stop does not name the shard job whose run is not one line: " + text)

    def test_mutation_test_shard_job_without_a_time_cap_is_not_a_stop_and_its_run_has_no_cap(self):  # the second job has no cap, the first keeps one
        jobs = tl.shard_jobs()
        jobs[tl.SHARD_JOBS[1]] = re.sub(r"^    timeout-minutes: \d+\n", "", jobs[tl.SHARD_JOBS[1]], flags=re.M)
        self.use_ci_job(tl.PASSING, 0)
        self.push_sharded_lane(jobs)
        rc, text = self.timed_lint(60, "--lane-lint", "7")
        self.assertEqual(rc, 0, "the lint stopped on a shard job with no time cap, which decision time-limits-end-hangs-only removes: " + text)
        self.assertIsNone(self.mutation_test_kwargs[1].get("timeout"), "the second shard run was started under a time cap: " + text)

    def test_mutation_test_shard_that_fails_fails_the_lint_names_its_job_and_starts_no_later_shard(self):
        """Why: a FAIL in one shard decides the lint, so the shards after it are not run. Shard 2/8 lets a mutant survive here."""
        self.use_ci_job(tl.PASSING, 0)
        self.push_sharded_lane(tl.shard_jobs(), shards={"2/8": (tl.real_tally(693, survived=1), "", 1)})
        rc, text = self.timed_lint(60, "--lane-lint", "7")
        self.assertEqual(rc, 1, "the lint passed a head whose shard 2/8 run let a mutant survive: " + text)
        self.assertIn(tl.SHARD_JOBS[1], text, "the FAIL does not name the shard job that failed: " + text)
        self.assertEqual([c["shard"] for c in self.mutation_test_calls()], ["1/8", "2/8"],
                         "the lint started a shard after the one that failed, or did not start the one before it: " + text)

    def test_mutation_test_shard_the_hang_stop_ends_fails_the_lint_names_its_job_and_starts_no_later_shard(self):
        """Why: a shard the hang stop ends is a FAIL, and the shards after it are not run, as for a shard that FAILs. Shard 2/8 hangs here."""
        self.use_ci_job(tl.PASSING, 0)
        self.push_sharded_lane(tl.shard_jobs())
        real_sh = merge.sh
        started = []

        def sh_hung_on_shard_2(args, *rest, **kwargs):
            if tl.mutation_test_run(args):
                shard = (kwargs.get("env") or {}).get("MUTATE_SHARD")
                started.append(shard)
                if shard == "2/8":
                    return 124, ""
            return real_sh(args, *rest, **kwargs)

        with unittest.mock.patch.object(merge, "sh", sh_hung_on_shard_2):
            rc, text = self.run_lane("--lane-lint", "7")
        self.assertEqual(rc, 1, "the lint did not FAIL a shard run that the hang stop ended: " + text)
        self.assertEqual(tl.pass_lines(text), [], "the lint printed a PASS line for a shard run that the hang stop ended: " + text)
        self.assertIn(tl.SHARD_JOBS[1], text, "the FAIL does not name the shard job that hung: " + text)
        self.assertRegex(text, r"(?i)\bhang\b|\b124\b", "the FAIL output does not name the hang stop (its exit 124): " + text)
        self.assertEqual(started, ["1/8", "2/8"], "the lint started a shard after the one the hang stop ended, or did not start the one before it: " + text)

    def test_mutation_test_missing_shard_stops_the_lint_and_names_the_missing_shard(self):
        jobs = tl.shard_jobs()
        del jobs[tl.SHARD_JOBS[1]]
        self.assertNotIn("shard 2/8\n", tl.sharded_workflow(jobs), "precondition: the head's checks.yml still holds shard 2/8, so the case probes nothing")
        self.use_ci_job(tl.PASSING, 0)
        self.push_sharded_lane(jobs)
        rc, text = self.timed_lint(60, "--lane-lint", "7")
        self.assertNotEqual(rc, 0, "the lint passed a head whose checks.yml has no shard 2/8: " + text)
        self.assertIn("2/8", text, "the stop does not name the missing shard 2/8: " + text)

    def test_mutation_test_progress_clean_sharded_head_prints_start_and_end_for_each_shard_in_order(self):  # the progress lines of a clean sharded run
        jobs = tl.shard_jobs()
        self.use_ci_job(tl.PASSING, 0)
        head = self.push_sharded_lane(jobs)
        with tl.heartbeat_every(tl.HEARTBEAT_NEVER):
            rc, out, err = self.timed_lint_streams(60, "--lane-lint", "7")
        self.assertEqual(rc, 0, "the lint refused a sharded head whose eight shard runs are clean: " + out + err)
        self.assertEqual(tl.shard_events(out), [(n, 8, kind) for n in range(1, 9) for kind in ("start", "end")],
                         "the progress lines are not a start and an end for shards 1/8 to 8/8, in that order: " + out)
        for n in range(1, 9):
            (end,) = tl.shard_lines(out, n, 8, "end")
            self.assertTrue(tl.wall_time_shown(end, 60), "the end line of shard %d/8 shows no elapsed seconds of its run: %s" % (n, end))
            self.assertIsNone(tl.counts_missing(end, {"killed": 694, "survived": 0, "unknown": 0}),
                              "the end line of shard %d/8 does not show its tally: %s" % (n, end))
        self.assertEqual(tl.progress_passes(out), [], "a progress line of the clean sharded run starts with PASS: " + out)
        self.assertEqual(len(tl.pass_lines(out)), 1, "the clean sharded run does not print one PASS line: " + out)
        self.assert_mutation_test_runs_at(head, 8)

    def test_mutation_test_progress_slow_shard_prints_heartbeats_naming_it_and_changes_no_verdict(self):  # a heartbeat is a progress line: rc and the verdict stay as they were
        self.use_ci_job(tl.PASSING, 0)
        self.push_sharded_lane(tl.shard_jobs(), sleeps={"2/8": 1})
        with tl.heartbeat_every(tl.HEARTBEAT_FAST):
            rc_beat, out_beat, err_beat = self.lane_streams("--lane-lint", "7")
        beats = tl.shard_lines(out_beat, 2, 8, "running")
        self.assertGreaterEqual(len(beats), 2, "the slow shard 2/8 printed %d heartbeat lines in a 1 s run at a %s s interval, want at least 2: %s"
                                % (len(beats), tl.HEARTBEAT_FAST, out_beat))
        self.assertTrue(all(tl.elapsed_shown(b) for b in beats), "a heartbeat line of shard 2/8 shows no elapsed seconds: " + "\n".join(beats))
        with tl.heartbeat_every(tl.HEARTBEAT_NEVER):
            rc_never, out_never, err_never = self.lane_streams("--lane-lint", "7")
        self.assertEqual(rc_never, 0, "the slow clean run did not pass with no heartbeat: " + out_never + err_never)
        self.assertEqual(rc_beat, rc_never, "the heartbeat changed the exit code: %d, want %d" % (rc_beat, rc_never))
        self.assertEqual(len(tl.masked_verdict(out_never)), 1, "the slow clean run prints no one PASS line: " + out_never)
        self.assertEqual(tl.masked_verdict(out_beat), tl.masked_verdict(out_never), "the heartbeat changed the verdict line: " + out_beat)
        self.assertEqual(tl.progress_passes(out_beat + out_never), [], "a progress line starts with PASS: " + out_beat)
        self.assertEqual([ev for ev in tl.shard_events(out_never) if ev[2] == "running"], [],
                         "a run at a %d s heartbeat interval printed heartbeat lines: %s" % (tl.HEARTBEAT_NEVER, out_never))

    def test_mutation_test_progress_failing_shard_prints_its_end_and_starts_no_later_shard(self):  # the FAIL decides the lint: its end line prints, and shard 3/8 does not start
        self.use_ci_job(tl.PASSING, 0)
        self.push_sharded_lane(tl.shard_jobs(), shards={"2/8": (tl.real_tally(693, survived=1), "", 1)})
        with tl.heartbeat_every(tl.HEARTBEAT_NEVER):
            rc, out, err = self.timed_lint_streams(60, "--lane-lint", "7")
        self.assertEqual(rc, 1, "the lint passed a head whose shard 2/8 run let a mutant survive: " + out + err)
        ends = tl.shard_lines(out, 2, 8, "end")
        self.assertEqual(len(ends), 1, "the failing shard 2/8 printed %d end lines, want one: %s" % (len(ends), out))
        self.assertIsNone(tl.counts_missing(ends[0], {"killed": 693, "survived": 1, "unknown": 0}),
                          "the end line of the failing shard 2/8 does not show its tally: " + ends[0])
        self.assertEqual(tl.shard_events(out), [(1, 8, "start"), (1, 8, "end"), (2, 8, "start"), (2, 8, "end")],
                         "the progress lines are not those of shards 1/8 and 2/8 with no later shard: " + out)
        self.assertIn("FAILs: the diff touches a mutation test file, and its", out + err, "the FAIL text lost its opening: " + out + err)
        self.assertIn("job %s: 1 mutant survived" % tl.SHARD_JOBS[1], out + err, "the FAIL text does not name the failing shard's survivor: " + out + err)
        self.assertIn("killed 693, survived 1, unknown 0, fail", out + err, "the FAIL text does not carry the failing run's counts and verdict: " + out + err)
        self.assertEqual([c["shard"] for c in self.mutation_test_calls()], ["1/8", "2/8"],
                         "the lint started a shard after the one that failed, or did not start the one before it: " + out + err)

    def test_mutation_test_progress_hung_shard_prints_start_and_end_and_no_heartbeat_thread_outlives_it(self):  # a shard the hang stop ends is a FAIL, and its heartbeat thread ends with the call
        self.use_ci_job(tl.PASSING, 0)
        self.push_sharded_lane(tl.shard_jobs(), sleeps={"2/8": 0.6})
        self.assertEqual(tl.live_heartbeat_threads(), [], "precondition: a heartbeat thread is alive before the run, so the case probes nothing")
        real_sh = merge.sh

        def sh_hung_on_shard_2(args, *rest, **kwargs):
            if tl.mutation_test_run(args) and (kwargs.get("env") or {}).get("MUTATE_SHARD") == "2/8":
                real_sh(args, *rest, **kwargs)  # the run takes its sleep, while the heartbeats print; then the hang stop ends it
                return 124, ""
            return real_sh(args, *rest, **kwargs)

        with tl.heartbeat_every(tl.HEARTBEAT_FAST), unittest.mock.patch.object(merge, "sh", sh_hung_on_shard_2):
            rc, out, err = self.lane_streams("--lane-lint", "7")
        self.assertEqual(rc, 1, "the lint did not FAIL a shard run that the hang stop ended: " + out + err)
        self.assertEqual(tl.pass_lines(out), [], "the lint printed a PASS line for a shard run that the hang stop ended: " + out)
        self.assertEqual(len(tl.shard_lines(out, 2, 8, "start")), 1, "the hung shard 2/8 printed no start line: " + out)
        self.assertEqual(len(tl.shard_lines(out, 2, 8, "end")), 1, "the hung shard 2/8 printed no end line: " + out)
        for t in tl.live_heartbeat_threads():
            t.join(timeout=2 * tl.HEARTBEAT_FAST)
        self.assertEqual(tl.live_heartbeat_threads(), [], "a heartbeat thread outlived the call that ran its shard: " + out)

    def test_mutation_test_progress_error_out_of_a_shard_run_leaves_no_heartbeat_thread_alive(self):  # an error that is not a start error still leaves the call, and the shard's heartbeat thread ends with it
        self.use_ci_job(tl.PASSING, 0)
        self.push_sharded_lane(tl.shard_jobs(), sleeps={"2/8": 0.6})
        self.assertEqual(tl.live_heartbeat_threads(), [], "precondition: a heartbeat thread is alive before the run, so the case probes nothing")
        real_sh = merge.sh

        def sh_raising_after_shard_2(args, *rest, **kwargs):
            if tl.mutation_test_run(args) and (kwargs.get("env") or {}).get("MUTATE_SHARD") == "2/8":
                real_sh(args, *rest, **kwargs)  # the run takes its sleep, while the heartbeats print; then the error leaves the shard
                raise RuntimeError("shard 2/8 raised after its run")
            return real_sh(args, *rest, **kwargs)

        with tl.heartbeat_every(tl.HEARTBEAT_FAST), unittest.mock.patch.object(merge, "sh", sh_raising_after_shard_2):
            with self.assertRaises(RuntimeError):
                self.lane_streams("--lane-lint", "7")
        for t in tl.live_heartbeat_threads():
            t.join(timeout=2 * tl.HEARTBEAT_FAST)
        self.assertEqual(tl.live_heartbeat_threads(), [], "a heartbeat thread outlived the call that raised out of shard 2/8's run")

    def test_mutation_test_progress_shard_whose_command_cannot_start_prints_did_not_start_and_no_end_line(self):  # a start error: its shard prints did not start and no end line, and the lint FAILs
        self.use_ci_job(tl.PASSING, 0)
        self.push_sharded_lane(tl.shard_jobs())
        real_sh = merge.sh

        def sh_missing_on_shard_2(args, *rest, **kwargs):
            if tl.mutation_test_run(args) and (kwargs.get("env") or {}).get("MUTATE_SHARD") == "2/8":
                raise FileNotFoundError(2, "No such file or directory", args[0])  # the command cannot start: its program is not there
            return real_sh(args, *rest, **kwargs)

        with tl.heartbeat_every(tl.HEARTBEAT_NEVER), unittest.mock.patch.object(merge, "sh", sh_missing_on_shard_2):
            rc, out, err = self.lane_streams("--lane-lint", "7")
        self.assertEqual(len(tl.shard_lines(out, 2, 8, "start")), 1, "shard 2/8 printed no start line, so its run was not reached: " + out + err)
        self.assertIn("mutation test shard 2/8: did not start", out, "shard 2/8, whose command could not start, printed no did-not-start line: " + out + err)
        self.assertEqual(tl.shard_lines(out, 2, 8, "end"), [], "shard 2/8, whose command could not start, printed an end line: " + out + err)
        self.assertEqual(rc, 1, "the lint passed a head whose shard 2/8 command could not start: " + out + err)
        self.assertNotIn("Traceback", out + err, "the lint printed a traceback when shard 2/8's command could not start: " + out + err)
        self.assertEqual(tl.pass_lines(out + err), [], "the lint printed a PASS line for shard 2/8, whose command could not start: " + out + err)
        self.assertRegex(out + err, r"FAIL", "the lint printed no FAIL line for shard 2/8, whose command could not start: " + out + err)

    def test_mutation_test_progress_one_job_head_prints_start_and_end_for_its_one_shard(self):  # a head with no shard step: its one run prints a start and an end too
        body, script = tl.real_mutate_job()
        self.use_ci_job(tl.PASSING, 0)
        head = self.push_lane({script: tl.mutate_script(self.mutate_log, out=tl.mutate_report(694, 694, 0, 0)), tl.WORKFLOW_REL: tl.workflow_of(body)})
        with tl.heartbeat_every(tl.HEARTBEAT_NEVER):
            rc, out, err = self.timed_lint_streams(437, "--lane-lint", "7")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(tl.shard_events(out), [(1, 1, "start"), (1, 1, "end")],
                         "the one-job head's run does not print one start and one end line for shard 1/1: " + out)
        (end,) = tl.shard_lines(out, 1, 1, "end")
        self.assertTrue(tl.wall_time_shown(end, 437), "the end line of the one-job run shows no elapsed seconds of its run: " + end)
        self.assertIsNone(tl.counts_missing(end, {"killed": 694, "survived": 0, "unknown": 0}), "the end line of the one-job run does not show its tally: " + end)
        self.assertEqual(tl.progress_passes(out), [], "a progress line of the one-job run starts with PASS: " + out)
        self.assert_one_mutation_test_run(head)

    def test_mutation_test_progress_broken_pipe_on_a_shard_line_changes_no_verdict(self):  # BrokenPipeError is an OSError, which progress swallows: the run reads as it does unpatched
        self.assert_closed_stdout_changes_no_verdict(lambda: BrokenPipeError(32, "Broken pipe"))

    def test_mutation_test_progress_value_error_on_a_shard_line_changes_no_verdict(self):  # a closed file raises ValueError, which progress must catch too: the lint must not end in a traceback
        self.assert_closed_stdout_changes_no_verdict(lambda: ValueError("I/O operation on closed file."))

    def test_mutation_test_progress_heartbeat_thread_is_gone_before_its_shard_end_line(self):  # the join pin: the call joins the heartbeat thread itself, so no thread outlives its shard
        """Why: the running line of shard 2/8 is held until the call joins its heartbeat thread, or until shard 2/8's end line is about to print.
        A call that does not join prints that held line after the end line, with the thread alive at the end line. The hold is an event, not a
        sleep: no verdict here depends on elapsed time."""
        self.use_ci_job(tl.PASSING, 0)
        self.push_sharded_lane(tl.shard_jobs())
        self.assertEqual(tl.live_heartbeat_threads(), [], "precondition: a heartbeat thread is alive before the run, so the case probes nothing")
        in_flight, released = threading.Event(), threading.Event()  # the held line was reached; the hold is over
        real_say, real_sh, real_join = merge.say, merge.sh, threading.Thread.join
        seen = {}

        def say_holding(*lines):
            line = lines[0] if lines else ""
            if line.startswith("mutation test shard 2/8: running"):
                in_flight.set()
                released.wait(tl.HOLD_CEILING)
            elif line.startswith("mutation test shard 2/8: end"):
                seen["alive_at_end"] = [t.name for t in tl.live_heartbeat_threads()]
                real_say(*lines)
                released.set()
                return
            return real_say(*lines)

        def sh_marking(args, *rest, **kwargs):
            result = real_sh(args, *rest, **kwargs)
            if tl.mutation_test_run(args) and (kwargs.get("env") or {}).get("MUTATE_SHARD") == "2/8":
                seen["in_flight"] = in_flight.wait(tl.HOLD_CEILING)
            return result

        def join_releasing(thread, timeout=None):
            if thread.name == tl.HEARTBEAT_THREAD:
                released.set()
            return real_join(thread, timeout)

        def join_leftovers():
            for t in tl.live_heartbeat_threads():
                t.join(timeout=tl.HOLD_CEILING)
        self.addCleanup(join_leftovers)  # runs after the asserts, so a leftover thread cannot reach the next case
        self.addCleanup(released.set)  # runs first: a held line never outlives the case
        with tl.heartbeat_every(tl.HEARTBEAT_FAST), unittest.mock.patch.object(merge, "say", say_holding), \
                unittest.mock.patch.object(merge, "sh", sh_marking), unittest.mock.patch.object(threading.Thread, "join", join_releasing):
            rc, out, err = self.lane_streams("--lane-lint", "7")
        self.assertTrue(seen.get("in_flight"), "precondition: the heartbeat of shard 2/8 never reached its running line, so the case probes nothing: " + out + err)
        self.assertEqual(seen.get("alive_at_end"), [], "the heartbeat thread of shard 2/8 was alive at its end line: the call did not join it first: %s" % seen.get("alive_at_end"))
        self.assertEqual(rc, 0, "the held run of the clean sharded head did not pass: " + out + err)
        lines = out.splitlines()
        ends = [i for i, ln in enumerate(lines) if ln.startswith("mutation test shard 2/8: end")]
        self.assertTrue(ends, "shard 2/8 printed no end line: " + out)
        after_end = [ln for ln in lines[ends[0] + 1:] if tl.shard_events(ln) == [(2, 8, "running")]]
        self.assertEqual(after_end, [], "a heartbeat line of shard 2/8 printed after its end line: " + out)
        self.assertEqual(tl.live_heartbeat_threads(), [], "a heartbeat thread was alive when the call returned, with no join from the test: " + out)


CLOUD_CI_WORKFLOW_REL = ".github/workflows/ci.yml"  # not a file of LINT_TREE_FILES, so it changes nothing about the lint tree
JOB_WORKFLOW = "on: pull_request\njobs:\n  %s:\n    runs-on: ubuntu-latest\n    steps:\n      - run: true\n"
COMMENT_WORKFLOW = "on: pull_request\n# %s\njobs:\n  build:\n    # %s:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo %s\n"


class CloudLaneLint(tl.LaneFixture):
    """A cloud session runs no lane lint where CI can prove the head: it stops before the CPU wait, with no lint, no tree and no comment (owner,
    01:04 CST Dec 23 2026, ruling own-cloud-lint-goes-to-ci). CI can prove the head under merge.requiredChecks "first-proof", under a list that
    holds the rollup job, and under the default "protection" when a workflow of the checkout defines that job. Every other value lints, and so does
    a computer under each value. The case test_a_cloud_lane_session_with_no_merge_role_may_run_lane_lint is the control for "protection" with no
    workflow at all."""

    push_sharded_lane = LaneLintMutation.push_sharded_lane  # the lane that touches a mutation test file: one home, LaneLintMutation

    def set_required(self, value):
        tm.put_base_config(self, tl.config_on_main(self, requiredChecks=value))
        self.assertEqual(json.loads(tl.main_config_text(self))["merge"]["requiredChecks"], value, "scope: origin/main's stamp does not hold the value")

    def protection_with(self, workflow):
        self.assertNotIn("requiredChecks", json.loads(tl.main_config_text(self))["merge"], "scope: the stamp is not on the default protection")
        self.push_lane({CLOUD_CI_WORKFLOW_REL: workflow})

    def cloud_run(self, *argv, cloud=True):
        """-> (rc, output, the CPU wait and tree events) of one lane lint."""
        events, real_tree = [], merge.add_lane_lint_worktree

        def tree(*args, **kwargs):
            events.append("tree")
            return real_tree(*args, **kwargs)

        with cpu_wait.patched(cpu_wait.Recorder(events)), unittest.mock.patch.object(merge, "add_lane_lint_worktree", tree):
            rc, out = self.run_lane(*argv, cloud=cloud)
        return rc, out, events

    def assert_nothing_ran(self, rc, out, events):
        self.assertEqual(events, [], "a cloud session waited for the CPU or cut a lint tree, though CI proves this head: " + out)
        self.assertEqual(self.lint_calls(), [], "a cloud session ran ci-job, though CI proves this head: " + out)
        self.assertEqual(self.host.posted, [], "a cloud session posted a lint comment with no lint: " + out)
        self.assertNotEqual(rc, 0, "a cloud run with no lint read as a success: " + out)
        self.assertEqual(tl.pass_lines(out), [], "a cloud run with no lint claimed a PASS: " + out)

    def assert_sent_to_ci(self, *argv):
        rc, out, events = self.cloud_run(*argv)
        self.assert_nothing_ran(rc, out, events)
        text = " ".join(out.split()).lower()
        self.assertIn("a cloud session runs no lane lint", text, "the refusal does not say a cloud session runs no lane lint: " + out)
        self.assertRegex(text, r"ci run\b.*\bverdict", "the refusal does not say the CI run of this head is its verdict: " + out)
        self.assertIn("nothing was run or posted", text, "the refusal does not say nothing was run or posted: " + out)
        return text

    def assert_linted(self, cloud=True):
        rc, out, _ = self.cloud_run("--lane-lint", "7", cloud=cloud)
        self.assertEqual(len(self.lint_calls()), 1, "the lint did not run, though it is the only proof here: " + out)
        self.assertEqual(rc, 0, out)
        self.assertEqual(len(tl.pass_lines(out)), 1, out)

    def test_a_busy_computer_sends_a_pull_request_to_ci_as_a_cloud_session_does(self):
        """Owner, 00:41 CST Dec 31 2026, ruling own-busy-load-sends-work-to-github."""
        self.use_ci_job(tl.PASSING, 0)
        self.set_required("first-proof")
        with unittest.mock.patch.object(guard_load_brake, "busy_reading", BUSY_READING), \
                unittest.mock.patch.object(guard_load_brake, "read_load_per_cpu", lambda: 99.0), \
                unittest.mock.patch.object(guard_load_brake, "cpu_platform", lambda *a: "darwin"):
            rc, out, events = self.cloud_run("--lane-lint", "7", cloud=False)
        self.assert_nothing_ran(rc, out, events)
        self.assertIn("load brake's limit", " ".join(out.split()), out)
        self.assertIn("draft run", out)

    def test_cloud_under_first_proof_sends_a_pull_request_to_ci_and_names_the_next_steps_in_order(self):
        self.use_ci_job(tl.PASSING, 0)
        self.set_required("first-proof")
        text = self.assert_sent_to_ci("--lane-lint", "7")
        read = text.find("draft run")
        self.assertGreaterEqual(read, 0, "the refusal does not say to read the draft run: " + text)
        review = text.find("review", read)
        self.assertGreaterEqual(review, 0, "the refusal does not put the review after the draft run: " + text)
        self.assertGreater(text.find("merge 7 --ready", review), review, "the refusal does not put merge 7 --ready after the review: " + text)
        self.assertIn("conflict", text, "the refusal does not say a pull request that conflicts with its base starts no run: " + text)

    def test_cloud_under_first_proof_is_not_lifted_by_the_unknown_or_touched_tests_flags(self):
        self.use_ci_job(tl.PASSING, 0)
        self.set_required("first-proof")
        self.assert_sent_to_ci("--lane-lint", "7", "--lint-unknown-ok", "shellcheck is not on this box", "--touched-tests")

    def test_cloud_under_first_proof_sends_a_ref_target_to_a_draft_pull_request(self):
        self.use_ci_job(tl.PASSING, 0)
        self.set_required("first-proof")
        text = self.assert_sent_to_ci("--lane-lint", "origin/feat")
        self.assertIn("open a draft pull request", text, "the refusal of a ref does not say to open a draft pull request: " + text)

    def test_cloud_under_first_proof_sends_a_mutation_test_diff_to_ci(self):
        self.use_ci_job(tl.PASSING, 0)
        self.set_required("first-proof")
        self.push_sharded_lane(tl.shard_jobs())
        self.assert_sent_to_ci("--lane-lint", "7")
        self.assertEqual(self.mutation_test_calls(), [], "a cloud session ran the mutation test")

    def test_cloud_under_a_list_that_holds_the_rollup_job_sends_the_head_to_ci(self):
        self.use_ci_job(tl.PASSING, 0)
        self.set_required([merge.ROLLUP_JOB])
        self.assert_sent_to_ci("--lane-lint", "7")

    def test_cloud_under_protection_with_the_rollup_job_defined_sends_the_head_to_ci(self):
        self.use_ci_job(tl.PASSING, 0)
        self.protection_with(JOB_WORKFLOW % merge.ROLLUP_JOB)
        self.assert_sent_to_ci("--lane-lint", "7")

    def assert_unknown(self):
        rc, out, events = self.cloud_run("--lane-lint", "7")
        self.assert_nothing_ran(rc, out, events)
        self.assertRegex(out, r"(?i)\bunknown\b", "a read that failed is not said to be unknown: " + out)
        self.assertNotRegex(out, r"(?i)its verdict", "a read that failed claims the CI run is the verdict: " + out)

    def test_cloud_with_a_config_that_cannot_be_read_says_unknown_and_lints_nothing(self):
        self.use_ci_job(tl.PASSING, 0)
        tm.put_base_config(self, "{not json")
        self.assert_unknown()

    def test_cloud_with_a_workflow_that_cannot_be_read_says_unknown_and_lints_nothing(self):
        self.use_ci_job(tl.PASSING, 0)
        bad = os.path.join(self.co, *CLOUD_CI_WORKFLOW_REL.split("/"))
        os.makedirs(os.path.dirname(bad), exist_ok=True)
        with open(bad, "wb") as f:
            f.write(b"\xff\xfe\xff")  # no UTF-8 text, so no reader can tell whether it defines the rollup job
        self.assert_unknown()

    def test_cloud_under_none_or_a_list_without_the_rollup_job_still_lints(self):
        self.use_ci_job(tl.PASSING, 0)
        for value in ("none", ["build"]):
            with self.subTest(requiredChecks=value):
                self.set_required(value)
                self.forget_saved_passes()
                if os.path.exists(self.log):
                    os.remove(self.log)
                self.assert_linted()

    def test_cloud_under_protection_with_the_job_named_only_in_a_comment_still_lints(self):
        self.use_ci_job(tl.PASSING, 0)
        self.protection_with(COMMENT_WORKFLOW % ((merge.ROLLUP_JOB,) * 3))
        self.assert_linted()

    def test_a_computer_lints_under_every_value(self):
        self.use_ci_job(tl.PASSING, 0)
        self.protection_with(JOB_WORKFLOW % merge.ROLLUP_JOB)
        for value in (None, "first-proof", [merge.ROLLUP_JOB], "none"):
            with self.subTest(requiredChecks=value or "protection"):
                if value is not None:
                    self.set_required(value)
                self.forget_saved_passes()
                if os.path.exists(self.log):
                    os.remove(self.log)
                self.assert_linted(cloud=False)


if __name__ == "__main__":
    unittest.main()
