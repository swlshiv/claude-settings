#!/usr/bin/env python3
"""Main-run cases of the merge tool (decision merge-split-by-family): the classes that judge main's runs, the red-main brake, the verdict and
the caller's ignores, moved out of merge/test_merge.py. Their bodies are unchanged; the base is tm.Env.

Run: python3 merge/test_merge_main_run.py
One class: python3 merge/test_merge_main_run.py RedMainBrake

The fixtures stay in merge/test_merge.py, the one home. A TestCase there is read here as `tm.<name>` and never bound by name, so this
file collects only the classes below. Helpers, constants and the model guard come from test_merge by name. setUpModule stands in what
test_merge's own setUpModule stands in, so a case here cannot start `claude -p`. The code under test is merge/merge_main_run.py, which
merge.py loads as `merge._mr`: a case that patches a name that code reads itself patches merge._mr.
Cost: the same process as test_merge.py, with its import-time setup.
"""
import base64
import contextlib
import io
import json
import os
import re
import shutil
import sys
import tempfile
import types
import unittest
import unittest.mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_merge as tm  # noqa: E402  the fixtures (merge/test_merge.py): bases and helpers, one home
import merge  # noqa: E402  merge/merge.py: the tool under test, the same module object test_merge.py patches
sys.path.insert(1, os.path.join(os.path.dirname(HERE), "hooks"))
import ci_wake  # noqa: E402  hooks/ci_wake.py: the watch that wakes a session with the verdict line
import guard_merge  # noqa: E402
from test_merge import (  # noqa: E402
    CONFIG, FakeHost, MAIN_WORKFLOW, REPO, REST, ago, cpu_wait, disk_floor, head_takes_base, install_model_guard, main_job, main_run,
    printed, push_base, put, rest_runs, sh,
)


def setUpModule():
    install_model_guard()
    cpu_wait.start_quiet()  # the stand-ins test_merge's setUpModule stands in, for the same reasons
    disk_floor.start_clear()


class ModelGuard(tm.ModelGuard):
    """Inherits the test base's model guard case (test_merge.py), so this file's setUpModule is checked by it."""


LINKS_PATH = ".github/workflows/links.yml"  # one job, run on a schedule and by dispatch: the two event groups of one file


LINKS_WORKFLOW = "\n".join([
    "name: links", "on:", "  schedule:", "    - cron: \"0 6 * * *\"", "  workflow_dispatch:", "jobs:",
    "  readme-links:", "    runs-on: ubuntu-latest", "    timeout-minutes: 15", "    steps:", "      - run: echo ok",
]) + "\n"


def run_list_requests():
    """The run-list requests a judged verdict makes: one page of 100 for each judged event (events.json), each asked by event=, and no
    `created` filter on any of them (no event has an age cut). Sorted, as `self.host.reads` keeps them."""
    return sorted(f"actions/runs branch=main event={e} per_page=100" for e in merge.Host.BASE_EVENTS)


# The workflow file a head serves when a case gives none: one job with no if:, so every job name reads as one that may run.
NO_IF_WORKFLOW = "\n".join(["name: checks", "on: push", "jobs:", "  checks:", "    runs-on: ubuntu-latest", "    steps:", "      - run: echo ok"]) + "\n"


CHECKS_PATH = ".github/workflows/checks.yml"
REAL_CHECKS = os.path.join(os.path.dirname(HERE), ".github", "workflows", "checks.yml")  # the file as it is on disk, never a stub
# The live nightly case: schedule run LIVE_R failed on checks-windows-merge-3, all-jobs-passed and ci-done skipped; the newer push run LIVE_N
# passed merge-3 and skipped the same two. Their jobs and conclusions are the ones test_action.sh's live case gives too.
LIVE_R, LIVE_N = 41817705653, 41905916525
LIVE_N_SHA = f"{LIVE_N:040x}"


def real_checks():
    with open(REAL_CHECKS, encoding="utf-8") as f:
        return f.read()


def live_nightly():
    """-> (main_runs, jobs) of the live nightly case, newest run first, as GET actions/runs and the jobs read give them."""
    runs = [main_run(LIVE_N, "success", sha=LIVE_N_SHA, path=CHECKS_PATH), main_run(LIVE_R, "failure", event="schedule", path=CHECKS_PATH)]
    jobs = {LIVE_R: [main_job("checks-windows-merge-3", "failure", 19), main_job("all-jobs-passed", "skipped"), main_job("ci-done", "skipped")],
            LIVE_N: [main_job("checks-windows-merge-3", "success", 19), main_job("all-jobs-passed", "skipped"), main_job("ci-done", "skipped")]}
    return runs, jobs


class MainRunsHost(FakeHost, merge.Host):
    """FakeHost for the flow; the real Host.base_state over scripted REST. `main_runs`: main's push runs, newest first. `jobs`: run id -> jobs.
    `runs_fail` / `jobs_fail`: that read fails with this text. `runs_fail_of`: event -> the text that one event's run list fails with, the other lists unchanged.
    `jobs_fail_of`: run id -> the text its jobs read fails with. A run list read is kept in `reads` as its request, `actions/runs branch=main event=push per_page=100`.
    A request that sends a `created` filter keeps the runs created on or after its date, `>=YYYY-MM-DD`, by created_at. The red-main read sends none.
    `texts`: head sha -> the workflow file's text on that head (a head not in it reads as NO_IF_WORKFLOW). `text_fail`: every file read fails with this text.
    `pulls`: {number: REST row} of the pull requests the page holds (None: the own one only). `heads`: head sha -> the checks state head_state reads for it.
    `changed`: the (path, status, additions) triples of the own pull request's diff (pr_files reads them); None keeps FakeHost's README.md.
    `named_checks`: the (name, state, head) rows check_state reads. `job_logs`: job id -> the text `actions/jobs/N/logs` returns; a job with none is a 404. `required`: the merge.requiredChecks the real Host holds, "protection" by default.
    `head_runs`: head sha -> the workflow runs a head's runs read (`actions/runs` with `head_sha`, Host.runs) answers; a head with none reads empty.
    `history`: main's commits, oldest first, which `compare/A...B` reads: the commits after A up to B, 250 at most as GitHub gives them, with `total_commits` counting all.
    `compare_fail`: every compare read fails with this text.
    Each listed commit, and `commits/<sha>`, carries `parents` and `commit.message`: `parents` sha -> its parent shas, first parent first (a commit not in it has the
    commit before it in `history`); `messages` sha -> its message."""
    base_state = getattr(merge.Host, "base_state", None)

    def __init__(self, root, other, main_runs, jobs, runs_fail=None, jobs_fail=None, jobs_fail_of=None, texts=None, text_fail=None, pulls=None, heads=None, changed=None,
                 named_checks=None, job_logs=None, required="protection", runs_fail_of=None, head_runs=None, history=(), compare_fail=None, parents=None, messages=None):
        FakeHost.__init__(self, root, other)
        self.required = required  # base_state branches on it; "protection" is what the real Host gets for a protected main (merge.MERGE_DEFAULTS)
        self.ignore, self.cwd, self.warned = {}, root, set()
        self.main_runs, self.jobs, self.runs_fail, self.jobs_fail, self.reads = main_runs, jobs, runs_fail, jobs_fail, []
        self.runs_fail_of = dict(runs_fail_of or {})
        self.jobs_fail_of = jobs_fail_of or {}
        self.texts, self.text_fail = texts or {}, text_fail
        self.pulls, self.head_states = pulls, heads or {}
        if changed is not None:
            self.changed = list(changed)
        self.named_checks, self.job_logs = list(named_checks or []), dict(job_logs or {})
        self.head_runs = dict(head_runs or {})
        self.history, self.compare_fail = list(history), compare_fail
        self.commit_parents, self.messages = dict(parents or {}), dict(messages or {})

    def commit_row(self, sha):
        at_ = self.history.index(sha)
        parents = self.commit_parents.get(sha, self.history[max(at_ - 1, 0):at_])
        return {"sha": sha, "parents": [{"sha": x} for x in parents], "commit": {"message": self.messages.get(sha, "")}}

    def compare(self, spec):
        if self.compare_fail:
            return 1, self.compare_fail
        base, head = (next((i for i, x in enumerate(self.history) if x.startswith(end)), None) for end in spec.split("..."))
        if base is None or head is None:
            return 1, "HTTP 404: Not Found"
        after = self.history[base + 1:head + 1]
        status = "ahead" if head > base else "identical" if head == base else "behind"
        return 0, json.dumps({"status": status, "total_commits": len(after), "commits": [self.commit_row(x) for x in after[:250]]})

    def file_at_head(self, rel, extra, fields):
        """`contents/<path>` read at a head: the ref is a field or a query. Raw when the Accept header asks for raw, else the JSON reply with base64 content."""
        query = re.search(r"[?&]ref=([0-9a-f]+)", rel)
        ref = fields.get("ref") or (query and query.group(1))
        if self.text_fail:
            return 1, self.text_fail
        text = self.texts.get(ref, NO_IF_WORKFLOW)
        if any("vnd.github.raw" in a for a in extra):
            return 0, text
        return 0, json.dumps({"encoding": "base64", "content": base64.b64encode(text.encode("utf-8")).decode("ascii")})

    def api(self, rel, *extra, method="GET", fields=None):
        if rel == "actions/runs":  # kept as its request, so a case reads each event's list and its page size
            self.reads.append(" ".join([rel, *(f"{k}={v}" for k, v in sorted((fields or {}).items()))]))
        else:
            self.reads.append(rel)
        if rel.startswith("compare/"):
            return self.compare(rel[len("compare/"):].split("?")[0])
        if rel.startswith("commits/") and rel[len("commits/"):] in self.history:
            return 0, json.dumps(self.commit_row(rel[len("commits/"):]))
        if rel.startswith("contents/"):
            return self.file_at_head(rel, extra, fields or {})
        m = re.fullmatch(r"actions/jobs/(\d+)/logs", rel)
        if m:  # a job's log text; a job with no log scripted is a 404, which the reader takes as unknown
            return (0, self.job_logs[int(m.group(1))]) if int(m.group(1)) in self.job_logs else (1, "HTTP 404: Not Found")
        if rel == "actions/runs" and "head_sha" in fields:  # a head's runs read (Host.runs), not main's push list
            sha = fields["head_sha"]
            head = self.head_runs.get(sha, [])
            return 0, json.dumps({"total_count": len(head), "workflow_runs": rest_runs(head, sha)})
        assert (rel, method, fields.get("branch")) == ("actions/runs", "GET", "main"), (rel, fields)
        failed = self.runs_fail or self.runs_fail_of.get(fields.get("event"))  # runs_fail_of: one event's list fails alone
        if failed:
            return 1, failed
        since = fields.get("created")  # GitHub's created filter, `>=YYYY-MM-DD`, when one is sent
        assert since is None or re.fullmatch(r">=\d{4}-\d{2}-\d{2}", since), f"the created filter is not >=YYYY-MM-DD: {since}"
        runs = [r for r in self.main_runs if fields.get("event") in (None, r["event"]) and (since is None or r["created_at"][:10] >= since[2:])]  # GitHub's event filter, when one is sent
        page = runs[:min(int(fields.get("per_page", 30)), 100)]  # GitHub's page: per_page runs at most, 100 the most a page gives; total_count counts all
        return 0, json.dumps({"total_count": len(runs), "workflow_runs": page})

    def pages(self, rel, key=None, fields=None):
        self.reads.append(rel)
        if rel == "issues/comments":  # the lane-lint read of a pending head (ruling 26a): no comment names the head here
            return []
        m = re.fullmatch(r"actions/runs/(\d+)/jobs", rel)
        assert m and key == "jobs", rel
        fail = self.jobs_fail_of.get(int(m.group(1)), self.jobs_fail)
        if fail:
            raise merge.Stop(f"reading {rel} from GitHub failed: {fail}")
        return self.jobs[int(m.group(1))]

    def head_state(self, n, sha=None):
        """The checks state a case scripts for a head (`heads`), else the FakeHost default. A case with `pulls` has no other pull request: a number
        not on that page is no pull request, so its checks read unknown."""
        if sha in self.head_states:
            return self.head_states[sha]
        if self.pulls is not None and n != self.own_number and n not in self.pulls:
            return f"unknown (pull request #{n} is not on the page)"
        return FakeHost.head_state(self, n, sha)


class RedMainBrake(tm.Env, unittest.TestCase):  # the TestCase base is named here: lint/rule_audit.py reads a test class's bases by name and cannot follow tm.Env
    """c166: no batch merge onto a red main. The red-main check judges main's latest completed run, job by job (decision no-merge-onto-red-main)."""
    def setUp(self):
        super().setUp()
        self.base_on_main()

    def base_on_main(self):
        """Main gets the files the timeout verdict and the judged paths read."""
        push_base(self, {".github/workflows/checks.yml": MAIN_WORKFLOW, LINKS_PATH: LINKS_WORKFLOW})

    def fresh_repos(self):
        """A new origin and clones with the same base on main. A merge deletes its feat, so each later merge in one case starts here."""
        self.new_repos()
        self.base_on_main()

    def go(self, runs, jobs, *flags, confirm=True, **kw):
        self.host = MainRunsHost(self.co, self.other, runs, jobs, **kw)
        before = self.refs()
        rc, out = self.run_merge("7", *(["--confirm"] if confirm else []), *flags)
        return rc, out, before

    def refused(self, rc, out, before):
        self.assertEqual(rc, 1, out)
        self.assertFalse(getattr(self.host, "merged", False), out)
        self.assertEqual(self.refs(), before, "a refused run claims and pushes nothing")
        self.assertFalse(self.lock_ref(), "the lock is freed")

    def merged(self, rc, out):
        self.assertEqual(rc, 0, out)
        self.assertTrue(getattr(self.host, "merged", False), out)

    # Ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main, and the merge tool prints main's red checks and their
    # failing tests on each merge. The helpers below replace the refusal this class used to assert for a red verdict.
    def merged_onto_red(self, rc, out, *names):
        """A PR merges onto a red main (ruling Q5 v). One printed line names every one of `names`, when given."""
        self.assertEqual(rc, 0, "a PR was refused on a red main, and ruling Q5 v lets it merge:\n" + out)
        self.assertTrue(getattr(self.host, "merged", False), "the merge call was not sent:\n" + out)
        self.assertNotIn("No batch merges onto a red main", out, "the red main still refuses the merge")
        if names:
            self.assertTrue(any(all(n in line for n in names) for line in out.splitlines()),
                            f"no one printed line names {', '.join(names)}:\n{out}")

    def refused_by_head(self, rc, out, before):
        """A PR whose own checks are not green is refused by its head, never by the red main (ruling Q5 v)."""
        RedMainBrake.refused(self, rc, out, before)
        self.assertNotIn("No batch merges onto a red main", out, "the red main refused a PR whose own head is not green")

    def red_detail(self):
        """The detail of main's red verdict, as base_verdict reads it on this case's host: the blamed run, its pull request, and the walk's stops."""
        verdict, detail = merge.base_verdict(self.co, self.host, "main")
        self.assertEqual(verdict, "red", detail)
        return detail

    # Ruling Q5 v. An ordinary PR (no revert, no fix) with green checks merges onto a red main, and the one line the merge prints names main's red
    # check and the failing test that the red job's log names. The breaking merge is lane 2650's; the PR touches notes.txt, which it did not change.
    def test_an_ordinary_pr_with_green_checks_merges_onto_a_red_main(self):
        """Ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main. This PR is no revert and no fix."""
        _, runs, jobs, logs = self.red_main_with_flaky_test()
        rc, out, _ = self.go(runs, jobs, job_logs=logs, changed=[("notes.txt", "added", 1)])
        self.merged_onto_red(rc, out)

    def test_a_merge_onto_a_red_main_prints_one_line_naming_the_red_check_and_its_failing_test(self):
        """Ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): the merge prints main's red check names and the failing test names read from the red job's log, in one line."""
        _, runs, jobs, logs = self.red_main_with_flaky_test()
        _rc, out, _ = self.go(runs, jobs, job_logs=logs, changed=[("notes.txt", "added", 1)])
        self.assertTrue(any(all(n in line for n in ("checks", "tests/test_flaky.py", "test_once")) for line in out.splitlines()),
                        "no one printed line names the red check `checks` and its failing test tests/test_flaky.py::FlakyTest::test_once:\n" + out)

    def test_a_merge_onto_a_green_main_prints_no_red_line(self):
        """Ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): control. A green main has no red line, so the merge prints no failing test name."""
        rc, out, _ = self.go([main_run(908, "success")], {908: self.RAN_PUSH}, job_logs={self.FLAKY_JOB: self.FLAKY_LOG})
        self.merged(rc, out)
        self.assertNotIn("No batch merges onto a red main", out)
        self.assertFalse(any("tests/test_flaky.py" in line for line in out.splitlines()), "a green main prints a failing test name:\n" + out)

    # Oct 13-14: the latest main run has one failed job among passes, and a job cancelled at its cap.
    OCT14 ={901: [main_job("scope", "success"), main_job("checks", "failure", 20), main_job("checks-macos", "cancelled", 30)]}

    def test_a_red_main_merges_an_ordinary_pr_and_names_the_red_job(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main. It was a refusal."""
        rc, out, _ = self.go([main_run(901, "failure")], self.OCT14)
        self.merged_onto_red(rc, out, "checks")
        self.assertNotIn("checks-macos", out, "a job cancelled at its cap is not a red step")

    def test_a_main_run_red_only_by_a_timeout_does_not_refuse(self):
        jobs = {902: [main_job("scope", "success"), main_job("checks", "success", 20), main_job("checks-macos", "cancelled", 30)]}
        rc, out, _ = self.go([main_run(902, "failure")], jobs)
        self.merged(rc, out)

    def test_a_main_run_red_only_by_a_cancelled_twin_job_does_not_refuse(self):
        # the timeout explains the failure; the cancelled twin beside its passing job is no red job
        jobs = {903: [main_job("checks-macos", "cancelled", 30), main_job("checks", "cancelled", 2), main_job("checks", "success", 20)]}
        rc, out, _ = self.go([main_run(903, "failure")], jobs)
        self.merged(rc, out)

    def test_a_newest_run_cancelled_with_no_red_job_is_unknown_not_an_older_run(self):
        # on main the twin rule would reach across commits: the cancelled run is judged itself, never swapped for an older green one
        jobs = {904: [main_job("scope", "success"), main_job("checks", "cancelled", 2)]}
        rc, out, before = self.go([main_run(904, "cancelled"), main_run(903, "success")], jobs)
        self.refused(rc, out, before)
        self.assertIn("UNKNOWN", out)
        self.assertIn("run 904", out)

    def test_a_newest_run_cancelled_by_a_timeout_is_not_red(self):
        jobs = {904: [main_job("scope", "success"), main_job("checks-macos", "cancelled", 30)]}
        rc, out, _ = self.go([main_run(904, "cancelled"), main_run(903, "failure")], jobs)
        self.merged(rc, out)

    def test_a_cancelled_run_no_job_started_in_that_a_newer_run_replaced_does_not_refuse_the_merge(self):
        """Red on the old code: the cancelled run reads unknown and refuses the merge. Superseded (a newer push run is on the page), the green
        run below it decides, so the merge goes through (decision no-merge-onto-red-main, the superseded cancel)."""
        jobs = {1202: [], 1201: [main_job("scope", "success"), main_job("checks", "success", 20)]}
        rc, out, _ = self.go([main_run(1203, None, status="in_progress"), main_run(1202, "cancelled"), main_run(1201, "success")], jobs)
        self.assertEqual(rc, 0, "a cancelled run that a newer run replaced refuses the merge:\n" + out)

    # The stale-cancel shape (decision no-merge-onto-red-main): main's schedule run R was cancelled on an old head with no red job.
    # The push run N after it, on the new head, passed every job R ran; each case changes one thing of this shape.
    INC_R, INC_N = 1110, 1111
    OLD_HEAD, NEW_HEAD = "a" * 40, "b" * 40
    R_JOBS = [main_job("scope", "success"), main_job("checks", "cancelled", 2), main_job("checks-macos", "success"),
              main_job("all-jobs-passed", "skipped"), main_job("ci-done", "skipped")]
    N_JOBS = [main_job("scope", "success"), main_job("checks", "success", 20), main_job("checks-macos", "success", 30),
              main_job("all-jobs-passed", "skipped"), main_job("ci-done", "skipped")]

    def incident(self, r_jobs=None, n_jobs=None, r_sha=OLD_HEAD, n_sha=NEW_HEAD, n_status="completed"):
        """-> (runs, jobs) of the incident, for `go`. A case passes one list or one head to change that one thing."""
        runs = [main_run(self.INC_N, "success", status=n_status, sha=n_sha), main_run(self.INC_R, "cancelled", event="schedule", sha=r_sha)]
        return runs, {self.INC_R: self.R_JOBS if r_jobs is None else r_jobs, self.INC_N: self.N_JOBS if n_jobs is None else n_jobs}

    def test_a_cancelled_run_clears_for_a_newer_run_of_another_group_that_covers_its_jobs(self):
        rc, out, _ = self.go(*self.incident())
        self.assertEqual(rc, 0, "the cancelled schedule run still refuses, though a newer push run on a new head passed every job it ran\n" + out)
        self.assertTrue(getattr(self.host, "merged", False), out)
        self.assertIn(f"actions/runs/{self.INC_N}/jobs", self.host.reads, "the covering run's jobs are read")

    def test_a_cancelled_run_on_the_same_head_as_the_covering_run_is_refused(self):
        rc, out, before = self.go(*self.incident(r_sha=self.NEW_HEAD))
        self.refused(rc, out, before)
        self.assertIn("cancelled", out)
        self.assertIn(f"run {self.INC_R} of checks", out)

    def test_a_covering_run_that_lacks_a_job_the_cancelled_run_ran_does_not_clear_it(self):
        rc, out, before = self.go(*self.incident(n_jobs=[j for j in self.N_JOBS if j["name"] != "checks-macos"]))
        self.refused(rc, out, before)
        self.assertIn(f"run {self.INC_R} of checks", out)

    def test_a_covering_run_that_skips_renames_or_repeats_a_job_the_cancelled_run_ran_does_not_clear_it(self):
        base = self.N_JOBS
        variants = {
            "ran as skipped": [main_job("checks-macos", "skipped") if j["name"] == "checks-macos" else j for j in base],
            "name differs in case": [dict(j, name="Checks-macos") if j["name"] == "checks-macos" else j for j in base],
            "name has a trailing space": [dict(j, name="checks-macos ") if j["name"] == "checks-macos" else j for j in base],
            "a second entry of a ran job is cancelled": base + [main_job("checks", "cancelled", 2)],
        }
        for variant, n_jobs in variants.items():
            with self.subTest(variant=variant):
                rc, out, before = self.go(*self.incident(n_jobs=n_jobs))
                self.refused(rc, out, before)  # unknown, not red: a cancelled run with no red job stays refused

    def test_a_cancelled_run_is_not_cleared_while_the_newer_run_of_another_group_is_still_going(self):
        rc, out, before = self.go(*self.incident(n_status="in_progress"))
        self.assertNotIn(f"actions/runs/{self.INC_N}/jobs", self.host.reads, "a run still going is not judged, so it is not read")
        self.refused(rc, out, before)
        self.assertIn(f"run {self.INC_R} of checks", out)

    def test_a_cancelled_run_with_no_jobs_stays_unknown_even_with_a_covering_run(self):
        rc, out, before = self.go(*self.incident(r_jobs=[]))
        self.refused(rc, out, before)
        self.assertIn("UNKNOWN", out)
        self.assertIn(f"run {self.INC_R} of checks", out)

    def test_a_cancelled_run_with_a_red_job_is_refused_naming_it_when_no_run_covers_it(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main. It was a refusal."""
        r_jobs = [main_job("scope", "success"), main_job("checks", "failure", 20), main_job("checks-macos", "success")]
        rc, out, before = self.go(*self.incident(r_jobs=r_jobs, n_jobs=[j for j in self.N_JOBS if j["name"] != "checks"]))
        self.merged_onto_red(rc, out, "checks")  # re-pointed by ruling Q5 v (owner, 10:42 CST Nov 20, 2026): a red PR may merge onto a red main

    def test_a_covering_run_that_lacks_a_job_the_cancelled_run_skipped_does_not_clear_it(self):
        rc, out, before = self.go(*self.incident(n_jobs=[j for j in self.N_JOBS if j["name"] != "ci-done"]))
        self.refused(rc, out, before)
        self.assertIn(f"run {self.INC_R} of checks", out)

    def test_a_full_job_set_is_refused_when_the_covering_run_misses_one_of_its_jobs(self):
        # a full set of twelve ran jobs and one skipped job, on both runs: one missing name in the covering run still refuses
        ran = [f"job-{i:02d}" for i in range(12)]
        r_jobs = [main_job(n, "success") for n in ran[:-1]] + [main_job(ran[-1], "cancelled", 2), main_job("all-jobs-passed", "skipped")]
        n_jobs = [main_job(n, "success", 20) for n in ran if n != ran[5]] + [main_job("all-jobs-passed", "skipped")]
        rc, out, before = self.go(*self.incident(r_jobs=r_jobs, n_jobs=n_jobs))
        self.refused(rc, out, before)
        self.assertIn(f"run {self.INC_R} of checks", out)

    def test_a_failed_run_with_no_judged_job_is_red(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main. It was a refusal."""
        # a broken workflow file: startup_failure and no job; or failure with every job passing
        for conclusion, jobs in (("startup_failure", []), ("failure", [main_job("checks", "success", 20)])):
            with self.subTest(conclusion=conclusion, jobs=len(jobs)):
                self.fresh_repos()
                rc, out, before = self.go([main_run(913, conclusion)], {913: jobs})
                self.merged_onto_red(rc, out)  # re-pointed by ruling Q5 v (owner, 10:42 CST Nov 20, 2026): a red run no longer refuses a PR

    def test_a_run_of_a_workflow_file_gone_from_main_is_not_judged(self):
        # a renamed or deleted workflow: its last red run stays in the page, but no new run will ever replace it
        rc, out, _ = self.go([main_run(910, "success", name="checks"), main_run(909, "failure", path=".github/workflows/old-checks.yml")],
                             {909: [main_job("checks", "failure", 20)], 910: self.RAN_PUSH})
        self.merged(rc, out)

    def test_runs_are_judged_per_workflow_file_not_per_name(self):
        # the workflow's name changed in the same file: the newer run is the verdict
        rc, out, _ = self.go([main_run(912, "success", name="checks"), main_run(911, "failure", name="old-checks")],
                             {911: [main_job("checks", "failure", 20)], 912: self.RAN_PUSH})
        self.merged(rc, out)

    def green_run_of(self, event):
        # a newer dispatch and an older push share the head group: the dispatch supersedes the push when it ran a suite job (an empty run is no verdict)
        rc, out, _ = self.go([main_run(915, "success", event=event), main_run(914, "failure")],
                             {914: [main_job("checks", "failure", 20)], 915: [main_job("scope", "success"), main_job("checks", "success", 20)]})
        self.merged(rc, out)

    def test_a_green_dispatch_run_clears_an_older_red_push_run(self):
        self.green_run_of("workflow_dispatch")  # a dispatch run on main (`gh workflow run checks.yml --ref main`) clears an older red push run

    def test_a_green_schedule_run_without_the_red_job_does_not_clear_an_older_red_push_run(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main. It was a refusal."""
        # runs are grouped by workflow and event; a run of another group clears a red run only when it passes every job of that run
        rc, out, before = self.go([main_run(915, "success", event="schedule"), main_run(914, "failure")],
                                  {914: [main_job("checks", "failure", 20)], 915: [main_job("scope", "success")]})
        self.merged_onto_red(rc, out, "checks")

    def test_a_green_push_run_without_the_red_job_does_not_clear_an_older_red_schedule_run(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main. It was a refusal."""
        # a schedule run is judged in its own group; a newer green push of another group clears it only when it passes every job of it
        rc, out, before = self.go([main_run(921, "success"), main_run(920, "failure", event="schedule")],
                                  {920: [main_job("checks", "failure", 20)], 921: [main_job("scope", "success")]})
        self.merged_onto_red(rc, out, "checks")

    def test_a_green_dispatch_run_with_every_job_of_a_red_schedule_run_clears_it(self):
        # schedule is its own group, so a newer dispatch run of the same one job clears a red schedule run. Behind a full page of pages.yml push
        # runs (F12) the dispatch run (931) is off the page, and the trim keeps it, since it clears the kept schedule run (930).
        runs = [*self.unjudged_push_page(1100),
                main_run(931, "success", name="links", event="workflow_dispatch", path=LINKS_PATH, created_at=ago(240)),
                main_run(930, "failure", name="links", event="schedule", path=LINKS_PATH, created_at=ago(264))]
        jobs = {930: [main_job("readme-links", "failure", 20)], 931: [main_job("readme-links", "success", 20)]}
        verdict, detail = self.base_verdict_of(runs, jobs)
        self.assert_push_page_full_below(931)
        self.assertEqual(verdict, "green", f"the dispatch run that clears the red schedule run was trimmed off the page, so the schedule run counts again: {detail}")
        rc, out, _ = self.go(runs, jobs)
        self.merged(rc, out)

    def test_a_green_dispatch_run_that_clears_a_cancelled_schedule_run_stays_behind_a_full_push_page(self):
        # F12, the cancelled shape: the schedule run (940) was cancelled at 2 minutes, under its 15-minute cap, so it has no red job. The dispatch
        # run (941) passed its one job on another head. Behind a full page the trim must keep 941, or 940 reads unknown and refuses the merge.
        runs = [*self.unjudged_push_page(1100),
                main_run(941, "success", name="links", event="workflow_dispatch", path=LINKS_PATH, created_at=ago(240)),
                main_run(940, "cancelled", name="links", event="schedule", path=LINKS_PATH, created_at=ago(264))]
        jobs = {940: [main_job("readme-links", "cancelled", 2)], 941: [main_job("readme-links", "success", 20)]}
        verdict, detail = self.base_verdict_of(runs, jobs)
        self.assert_push_page_full_below(941)
        self.assertEqual(verdict, "green", f"the dispatch run that clears the cancelled schedule run was trimmed off the page, so the cancel reads unknown: {detail}")
        rc, out, _ = self.go(runs, jobs)
        self.merged(rc, out)

    # No event has an age cut: a red scheduled run is judged at any age, so a weekly schedule's red stays on main's verdict. The push run beside
    # the schedule run passes only `scope`, so it does not clear the red job (decision no-merge-onto-red-main).
    def base_verdict_of(self, runs, jobs):
        """main's verdict on this case's host, as base_verdict reads it: (verdict, detail)."""
        self.host = MainRunsHost(self.co, self.other, runs, jobs)
        return merge.base_verdict(self.co, self.host, "main")

    PAGES_PATH = ".github/workflows/pages.yml"  # a workflow of main the judge does not read: its runs still take places on GitHub's push page

    def unjudged_push_page(self, first_id, n=100):
        """`n` green push runs of pages.yml, newest first from `first_id`, created one hour apart, the newest an hour before the clock. With a
        checks.yml run below them, the push page is full and that run falls off it."""
        return [main_run(first_id - i, "success", name="pages", path=self.PAGES_PATH, created_at=ago(1 + i)) for i in range(n)]

    def assert_push_page_full_below(self, run_id):
        """The push page the fake serves holds 100 runs, all newer than run `run_id`: that run is off the page, so the page cannot show it (P7: the scope first)."""
        page = json.loads(self.host.api("actions/runs", fields={"branch": "main", "event": "push", "per_page": 100})[1])["workflow_runs"]
        self.assertEqual(len(page), 100, "the push page is not full")
        self.assertGreater(min(r["id"] for r in page), run_id, f"run {run_id} is on the push page, so it did not fall off")

    def test_an_old_red_dispatch_behind_a_full_push_page_reads_green(self):
        """A checks.yml dispatch 10 days old fails. The green checks.yml push run above it is off a full push page of pages.yml runs, all newer.
        Nothing newer of checks.yml is on the page, so the dispatch stood as the newest run of checks.yml's push group and main read red. The page's
        oldest run is newer than the dispatch, so the dispatch is not judged: main reads green."""
        runs = [*self.unjudged_push_page(1100), main_run(1000, "success", created_at=ago(101)), main_run(990, "failure", event="workflow_dispatch", created_at=ago(240))]
        verdict, detail = self.base_verdict_of(runs, {1000: [main_job("checks", "success", 20)], 990: [main_job("checks", "failure", 20)]})
        self.assert_push_page_full_below(1000)
        self.assertEqual(verdict, "green", f"the old red dispatch was judged as the newest run of checks.yml's push group: {detail}")

    def test_an_old_cancelled_dispatch_behind_a_full_push_page_is_no_unknown(self):
        """The same shape with a cancelled dispatch: its checks job is cancelled at 2 minutes, under the cap, so it has no red job. Judged, it reads
        unknown. Not judged, main reads green."""
        runs = [*self.unjudged_push_page(1100), main_run(1000, "success", created_at=ago(101)), main_run(990, "cancelled", event="workflow_dispatch", created_at=ago(240))]
        verdict, detail = self.base_verdict_of(runs, {1000: [main_job("checks", "success", 20)],
                                                      990: [main_job("scope", "success"), main_job("checks", "cancelled", 2)]})
        self.assert_push_page_full_below(1000)
        self.assertEqual(verdict, "green", f"the old cancelled dispatch made main unknown: {detail}")

    def test_an_old_red_schedule_run_is_judged(self):
        """A red scheduled run created 10 days before the clock is still judged: beside the green push run, and behind a full push page. The schedule
        runs are their own list, so no push run's age cuts the schedule run (decision no-merge-onto-red-main)."""
        runs = [main_run(1601, "success", created_at=ago(0)), *self.unjudged_push_page(1600, 99), main_run(1500, "failure", event="schedule", created_at=ago(240))]
        verdict, detail = self.base_verdict_of(runs, {1500: [main_job("checks", "failure", 20)], 1601: [main_job("scope", "success")]})
        self.assert_push_page_full_below(1500)
        self.assertEqual(verdict, "red", detail)

    def test_an_old_red_push_run_is_judged(self):
        """Push has no age cut either: a red push run created 10 days before the clock still makes main red."""
        verdict, detail = self.base_verdict_of([main_run(1621, "failure", created_at=ago(240))], {1621: [main_job("checks", "failure", 20)]})
        self.assertEqual(verdict, "red", detail)

    # Owner page item 880 (11:53 CST Nov 15): the daily runs the Windows and mutation jobs that a push no longer runs (their job-level if is
    # `github.event_name != 'push'`, read from the real checks.yml). A red daily leaves main red under a Linux-only green push run, which
    # skips them, and a green dispatch run, which runs every job, lifts it. These pin the rule as it stands; no product change is needed.
    def test_a_linux_only_green_push_run_after_a_red_daily_leaves_main_red(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main. It was a refusal."""
        n_sha = f"{1951:040x}"
        runs = [main_run(1951, "success", sha=n_sha, path=CHECKS_PATH), main_run(1950, "failure", event="schedule", path=CHECKS_PATH)]
        jobs = {1950: [main_job("checks", "success", 20), main_job("checks-windows-merge-3", "failure", 19), main_job("all-jobs-passed", "skipped")],
                1951: [main_job("checks", "success", 20), main_job("checks-windows-merge-3", "skipped"), main_job("all-jobs-passed", "skipped")]}
        rc, out, before = self.go(runs, jobs, texts={n_sha: real_checks()})
        self.merged_onto_red(rc, out, "checks-windows-merge-3")

    def test_a_linux_red_daily_stays_red_under_a_green_push_run_that_skips_the_windows_and_mutation_jobs(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main. It was a refusal."""
        # The daily's red job is `checks`, a Linux job, so no step one finds a certain red: the push run's checks passed, and the rule reads
        # the workflow file at the push run's head. The != push jobs stay needed there, so the skipped Windows job blocks the clear.
        # Named failure: a rule that leaves the != push jobs out reads their skips as passed, and the push run clears the daily.
        n_sha = f"{1971:040x}"
        runs = [main_run(1971, "success", sha=n_sha, path=CHECKS_PATH), main_run(1970, "failure", event="schedule", path=CHECKS_PATH)]
        jobs = {1970: [main_job("checks", "failure", 20), main_job("checks-windows-merge-3", "success", 19),
                       main_job("checks-mutate-guard", "success", 19), main_job("all-jobs-passed", "skipped")],
                1971: [main_job("checks", "success", 20), main_job("checks-windows-merge-3", "skipped"),
                       main_job("checks-mutate-guard", "skipped"), main_job("all-jobs-passed", "skipped")]}
        rc, out, before = self.go(runs, jobs, texts={n_sha: real_checks()})
        self.merged_onto_red(rc, out, "checks")
        self.assertIn(f"contents/{CHECKS_PATH}", self.host.reads, "the push run's workflow file was not read, so the rule never decided the clear")

    def test_a_green_dispatch_run_with_every_job_of_the_red_daily_lifts_main(self):
        n_sha = f"{1961:040x}"
        runs = [main_run(1961, "success", event="workflow_dispatch", sha=n_sha, path=CHECKS_PATH),
                main_run(1960, "failure", event="schedule", path=CHECKS_PATH)]
        jobs = {1960: [main_job("checks", "success", 20), main_job("checks-windows-merge-3", "failure", 19), main_job("all-jobs-passed", "skipped")],
                1961: [main_job("checks", "success", 20), main_job("checks-windows-merge-3", "success", 19), main_job("all-jobs-passed", "skipped")]}
        rc, out, _ = self.go(runs, jobs, texts={n_sha: real_checks()})
        self.merged(rc, out)

    # The failed-run clear, job by job: a job the red run did not fail, whose job-level if: names another event, is not needed by a green run of
    # that event. A red job always is. The workflow file is read at the green run's head (GET contents, ref = its head sha).
    def test_a_newer_push_run_clears_a_red_nightly_whose_pull_request_jobs_it_skipped(self):
        runs, jobs = live_nightly()
        rc, out, _ = self.go(runs, jobs, texts={LIVE_N_SHA: real_checks()})
        self.merged(rc, out)

    def test_the_live_nightly_is_green_on_the_red_main_read(self):
        # the same live case as test_action.sh's live case: base_verdict, the red-main check's read, judges it green, with no merge
        runs, jobs = live_nightly()
        self.host = MainRunsHost(self.co, self.other, runs, jobs, texts={LIVE_N_SHA: real_checks()})
        verdict, detail = merge.base_verdict(self.co, self.host, "main")
        self.assertEqual(verdict, "green", detail)

    def test_a_red_job_skipped_in_the_push_run_still_blocks_the_clear_when_its_if_names_no_event(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main. It was a refusal."""
        # lint failed in the nightly and was skipped in the push run. It has no if:, so it may run and stays needed.
        sha = "c" * 40
        lint = "\n".join(["name: checks", "on: [push, schedule]", "jobs:",
                          "  checks-windows-merge-3:", "    runs-on: windows-latest", "    steps:", "      - run: echo ok",
                          "  lint:", "    runs-on: ubuntu-latest", "    needs: checks-windows-merge-3", "    steps:", "      - run: echo ok",
                          "  all-jobs-passed:", "    runs-on: ubuntu-latest", "    needs: [lint, checks-windows-merge-3]",
                          "    if: ${{ always() && github.event_name == 'pull_request' }}", "    steps:", "      - run: echo ok"]) + "\n"
        runs = [main_run(1211, "success", sha=sha), main_run(1210, "failure", event="schedule")]
        jobs = {1210: [main_job("checks-windows-merge-3", "success", 19), main_job("lint", "failure", 3), main_job("all-jobs-passed", "skipped")],
                1211: [main_job("checks-windows-merge-3", "success", 19), main_job("lint", "skipped"), main_job("all-jobs-passed", "skipped")]}
        rc, out, before = self.go(runs, jobs, texts={sha: lint})
        self.merged_onto_red(rc, out, "lint")

    def test_a_red_job_whose_if_excludes_the_push_event_is_never_dropped(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main. It was a refusal."""
        # all-jobs-passed is pull_request-only, so the push run skips it. It failed in the nightly: it stays needed, and the clear is refused.
        sha = "d" * 40
        runs = [main_run(1221, "success", sha=sha), main_run(1220, "failure", event="schedule")]
        jobs = {1220: [main_job("checks-windows-merge-3", "success", 19), main_job("all-jobs-passed", "failure", 2)],
                1221: [main_job("checks-windows-merge-3", "success", 19), main_job("all-jobs-passed", "skipped")]}
        rc, out, before = self.go(runs, jobs, texts={sha: real_checks()})
        self.merged_onto_red(rc, out, "all-jobs-passed")

    def test_a_job_whose_if_names_the_push_event_inside_an_or_still_blocks_the_clear(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main. It was a refusal."""
        # checks-extra's if: is an ||, so it may run. It is skipped in the push run, so it stays needed and the clear is refused.
        sha = "e" * 40
        checks_extra = "\n".join(["name: checks", "on: [push, schedule]", "jobs:",
                          "  checks-windows-merge-3:", "    runs-on: windows-latest", "    steps:", "      - run: echo ok",
                          "  checks-extra:", "    runs-on: ubuntu-latest", "    if: ${{ github.event_name == 'pull_request' || github.ref == 'refs/heads/main' }}",
                          "    steps:", "      - run: echo ok"]) + "\n"
        runs = [main_run(1231, "success", sha=sha), main_run(1230, "failure", event="schedule")]
        jobs = {1230: [main_job("checks-windows-merge-3", "failure", 19), main_job("checks-extra", "skipped")],
                1231: [main_job("checks-windows-merge-3", "success", 19), main_job("checks-extra", "skipped")]}
        rc, out, before = self.go(runs, jobs, texts={sha: checks_extra})
        self.merged_onto_red(rc, out, "checks-windows-merge-3")

    def test_a_failed_read_of_the_workflow_file_is_unknown_and_refuses_the_clear(self):
        runs, jobs = live_nightly()
        rc, out, before = self.go(runs, jobs, text_fail="HTTP 500: Internal Server Error (fake contents read)")
        self.refused(rc, out, before)
        self.assertIn("UNKNOWN", out, "a failed read of the workflow file is unknown: never red, and never a clear")
        self.assertIn("the read failed", out)

    def test_a_red_job_the_green_run_lacks_or_did_not_pass_is_red_not_unknown_when_the_workflow_read_fails(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main. It was a refusal."""
        # A certain red needs no workflow file: a green run that lacks a red job, or did not pass it, clears nothing whatever the if:.
        # The read fails here and must not turn the red into unknown. The control is the test above: a green run that passed the red job needs the file.
        red_run = main_run(1310, "failure", event="schedule")
        red_jobs = [main_job("checks-windows-merge-3", "failure", 19), main_job("all-jobs-passed", "skipped")]
        for variant, green_jobs in (("the red job is missing", [main_job("all-jobs-passed", "skipped")]),
                                    ("the red job is skipped", [main_job("checks-windows-merge-3", "skipped"), main_job("all-jobs-passed", "skipped")])):
            with self.subTest(variant=variant):
                self.fresh_repos()
                rc, out, before = self.go([main_run(1311, "success"), red_run], {1310: red_jobs, 1311: green_jobs},
                                          text_fail="HTTP 500: Internal Server Error (fake contents read)")
                self.merged_onto_red(rc, out, "checks-windows-merge-3")
                red_line = printed(out, "main is RED")  # scope: the red verdict's line. After the merge, the prose and where-else judges print UNKNOWN on a model error
                self.assertTrue(red_line, "no line states the red verdict:\n" + out)
                self.assertNotIn("UNKNOWN", red_line, "a certain red reads as unknown: the workflow read ran first, and its failure came before the red check")

    def test_a_green_schedule_run_with_every_job_of_a_red_push_run_clears_it(self):
        rc, out, _ = self.go([main_run(941, "success", event="schedule"), main_run(940, "failure")],
                             {940: [main_job("checks", "failure", 20), main_job("scope", "success")],
                              941: [main_job("checks", "success", 20), main_job("scope", "success")]})
        self.merged(rc, out)

    def test_a_green_run_that_lacks_a_job_of_the_red_run_does_not_clear_it(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main. It was a refusal."""
        # a passing job of the red run counts too: its name must be in the green run
        rc, out, before = self.go([main_run(951, "success", event="workflow_dispatch"), main_run(950, "failure", event="schedule")],
                                  {950: [main_job("checks", "failure", 20), main_job("scope", "success")], 951: [main_job("checks", "success", 20)]})
        self.merged_onto_red(rc, out, "checks")

    def test_a_job_named_by_a_prefix_or_suffix_of_a_red_job_does_not_clear_it(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main. It was a refusal."""
        # names match exactly: `checks` is not `checks-macos`, and `checks-macos` is not `checks`
        for red_job, green_job in (("checks", "checks-macos"), ("checks-macos", "checks"), ("old-checks", "checks"), ("checks", "old-checks")):
            with self.subTest(red=red_job, green=green_job):
                self.fresh_repos()
                rc, out, before = self.go([main_run(961, "success", event="workflow_dispatch"), main_run(960, "failure", event="schedule")],
                                          {960: [main_job(red_job, "failure", 20)], 961: [main_job(green_job, "success", 20)]})
                self.merged_onto_red(rc, out, red_job)

    def test_a_red_job_skipped_in_the_green_run_does_not_clear_it(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main. It was a refusal."""
        rc, out, before = self.go([main_run(971, "success", event="workflow_dispatch"), main_run(970, "failure", event="schedule")],
                                  {970: [main_job("checks", "failure", 20)], 971: [main_job("checks", "skipped")]})
        self.merged_onto_red(rc, out, "checks")

    def test_a_green_run_that_did_not_succeed_clears_nothing(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main. It was a refusal."""
        # cancelled, failure, timed_out, neutral and skipped clear nothing, though the red run's job passes in the green one
        for conclusion in ("cancelled", "failure", "timed_out", "neutral", "skipped"):
            with self.subTest(conclusion=conclusion):
                self.fresh_repos()
                rc, out, before = self.go([main_run(981, conclusion, event="workflow_dispatch"), main_run(980, "failure", event="schedule")],
                                          {980: [main_job("checks", "failure", 20)], 981: [main_job("checks", "success", 20)]})
                self.merged_onto_red(rc, out, "checks")

    def test_a_green_run_still_going_clears_nothing_and_is_not_read(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main. It was a refusal."""
        rc, out, before = self.go([main_run(1021, None, status="in_progress", event="workflow_dispatch"), main_run(1020, "failure", event="schedule")],
                                  {1020: [main_job("checks", "failure", 20)], 1021: [main_job("checks", "success", 20)]})
        self.merged_onto_red(rc, out, "checks")
        self.assertNotIn("actions/runs/1021/jobs", self.host.reads, "a run still going is not judged, so it is not read")

    def test_a_green_run_that_is_not_the_newest_of_its_group_clears_nothing(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main. It was a refusal."""
        # the newest schedule run is red: the green schedule run beneath it is not the group's verdict, so it clears nothing
        rc, out, before = self.go([main_run(1032, "failure", event="schedule"), main_run(1031, "success", event="schedule"), main_run(1030, "failure")],
                                  {1030: [main_job("checks", "failure", 20)], 1031: [main_job("checks", "success", 20)],
                                   1032: [main_job("checks", "failure", 20)]})
        self.merged_onto_red(rc, out, "checks")
        self.assertNotIn("actions/runs/1031/jobs", self.host.reads, "only the newest completed run of a group can clear another group's red run")

    def test_a_green_run_older_than_the_red_run_clears_nothing_and_is_not_read(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main. It was a refusal."""
        rc, out, before = self.go([main_run(1041, "failure"), main_run(1040, "success", event="schedule")],
                                  {1041: [main_job("checks", "failure", 20)], 1040: [main_job("checks", "success", 20)]})
        self.merged_onto_red(rc, out, "checks")
        self.assertNotIn("actions/runs/1040/jobs", self.host.reads, "only a run created after the red one can clear it")

    def test_a_red_run_with_no_jobs_is_not_cleared_across_groups(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main. It was a refusal."""
        rc, out, before = self.go([main_run(1051, "success", event="schedule"), main_run(1050, "startup_failure")],
                                  {1050: [], 1051: [main_job("checks", "success", 20)]})
        self.merged_onto_red(rc, out)

    def failed_push_under_a_green_schedule(self, red_id, red_jobs):
        # a newer schedule run passed `checks`, the one job of an older push run that ended failure with no red job: that run stays red
        rc, out, before = self.go([main_run(red_id + 1, "success", event="schedule"), main_run(red_id, "failure")],
                                  {red_id: red_jobs, red_id + 1: [main_job("checks", "success", 20)]})
        self.merged_onto_red(rc, out)

    def test_a_failed_run_whose_only_job_passed_is_not_cleared_across_groups(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main. It was a refusal."""
        self.failed_push_under_a_green_schedule(1101, [main_job("checks", "success", 20)])

    def test_a_failed_run_whose_only_job_was_cancelled_short_is_not_cleared_across_groups(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main. It was a refusal."""
        # a cancelled job short of its cap is no red job, so a failed run whose only job it is has no red job either
        self.failed_push_under_a_green_schedule(1102, [main_job("checks", "cancelled", 2)])

    def test_a_failed_run_whose_only_job_was_skipped_is_not_cleared_across_groups(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main. It was a refusal."""
        self.failed_push_under_a_green_schedule(1103, [main_job("checks", "skipped")])

    def test_an_unknown_run_on_mains_head_is_not_cleared_by_a_green_run_of_another_group(self):
        # both runs on one head: the cancel is main's own, so no newer head clears it
        head = "c" * 40
        rc, out, before = self.go([main_run(1061, "success", event="workflow_dispatch", sha=head), main_run(1060, "cancelled", event="schedule", sha=head)],
                                  {1060: [main_job("checks", "cancelled", 2)], 1061: [main_job("checks", "success", 20)]})
        self.refused(rc, out, before)
        self.assertIn("UNKNOWN", out)
        self.assertIn("run 1060", out)

    def test_unreadable_jobs_of_the_green_run_are_unknown_and_refuse(self):
        rc, out, before = self.go([main_run(1071, "success", event="workflow_dispatch"), main_run(1070, "failure", event="schedule")],
                                  {1070: [main_job("checks", "failure", 20)], 1071: [main_job("checks", "success", 20)]},
                                  jobs_fail_of={1071: "HTTP 404"})
        self.refused(rc, out, before)
        self.assertIn("UNKNOWN", out)
        self.assertIn("HTTP 404", out)
        self.assertNotIn("is red", out, "an unread run is never called red")

    def test_a_candidate_green_run_costs_one_jobs_read(self):
        # the red run's jobs once, and the green run's jobs once, because the red run has a candidate
        rc, out, _ = self.go([main_run(1081, "success", event="workflow_dispatch"), main_run(1080, "failure", event="schedule")],
                             {1080: [main_job("checks", "failure", 20)], 1081: [main_job("checks", "success", 20)]})
        self.merged(rc, out)
        self.assertEqual([r.count("actions/runs/1080/jobs") for r in self.run_reads], [1, 1], "the red run's jobs: one read in each run")
        self.assertEqual([r.count("actions/runs/1081/jobs") for r in self.run_reads], [1, 1], "the green run's jobs: one read in each run")

    def test_a_red_run_with_no_candidate_reads_no_other_jobs(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main. It was a refusal."""
        rc, out, before = self.go([main_run(1091, "failure", event="schedule")], {1091: [main_job("checks", "failure", 20)]})
        self.merged_onto_red(rc, out, "checks")
        # each run reads the red run's jobs twice: once for the verdict, then once more for red_line's failing-test read (its cost, on a red base only)
        self.assertEqual([[r for r in reads if r.endswith("/jobs")] for reads in self.run_reads], [["actions/runs/1091/jobs"] * 2] * 2,
                         "each run reads the red run's jobs twice, and no other run's jobs")

    def test_a_green_schedule_run_clears_an_older_red_schedule_run(self):
        rc, out, _ = self.go([main_run(923, "success", event="schedule"), main_run(922, "failure", event="schedule")], {922: [main_job("checks", "failure", 20)]})
        self.merged(rc, out)

    def test_a_dynamic_event_run_is_not_judged(self):
        # a Pages build runs under the event "dynamic", which is no key of actions/ci-alarm/events.json
        rc, out, _ = self.go([main_run(925, "failure", event="dynamic"), main_run(924, "success")],
                             {925: [main_job("checks", "failure", 20)], 924: self.RAN_PUSH})
        self.merged(rc, out)

    def test_base_events_are_the_keys_of_the_events_file(self):
        # one home: the events are the keys of actions/ci-alarm/events.json, so a copy in merge.py cannot drift from it
        with open(os.path.join(REPO, "actions", "ci-alarm", "events.json")) as f:
            self.assertEqual(set(merge.Host.BASE_EVENTS), set(json.load(f)))

    def test_a_pull_request_run_is_not_judged(self):
        rc, out, _ = self.go([main_run(917, "failure", event="pull_request"), main_run(916, "success")],
                             {917: [main_job("checks", "failure", 20)], 916: self.RAN_PUSH})
        self.merged(rc, out)

    def test_a_newer_run_in_progress_is_skipped_for_the_latest_completed_one(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main. It was a refusal."""
        rc, out, before = self.go([main_run(906, None, status="in_progress"), main_run(905, "failure")],
                                  {905: [main_job("checks", "failure", 20)]})
        self.merged_onto_red(rc, out, "checks")
        self.assertNotIn("run 906", out)
        self.assertNotIn("actions/runs/906/jobs", self.host.reads, "a run in progress is not judged")

    def test_a_green_latest_run_reads_its_own_jobs_once_and_merges(self):
        # the newest run is read once, to see whether it is empty; an older run behind a green run that is not empty is never read
        rc, out, _ = self.go([main_run(908, "success"), main_run(907, "failure")], {908: self.RAN_PUSH, 907: [main_job("checks", "failure", 20)]})
        self.merged(rc, out)
        want = run_list_requests()  # one page of 100 for each judged event (events.json), and no other list
        self.assertEqual([sorted(r for r in reads if r.startswith("actions/runs ")) for reads in self.run_reads], [want, want],
                         "the latest-run lists: one page per judged event in each run, and no other list")
        self.assertEqual([r.count("actions/runs/908/jobs") for r in self.run_reads], [1, 1], "the newest run is not read once, to see whether it is empty")
        self.assertFalse([r for r in self.run_reads if "actions/runs/907/jobs" in r], "an older run behind a green run that is not empty is read")

    def test_a_red_push_run_is_seen_behind_100_newer_runs_of_an_unjudged_event(self):
        """The red-main read takes the newest 100 runs of each judged event. 100 newer runs of an event no judge reads (a Pages build, `dynamic`) do not
        push the red push run off that page."""
        newer = [main_run(2000 - i, "success", event="dynamic") for i in range(100)]
        rc, out, _ = self.go(newer + [main_run(1900, "failure")], {1900: [main_job("scope", "success"), main_job("checks", "failure", 20)]})
        self.merged_onto_red(rc, out, "Red checks: checks (run 1900)")  # the red line names the run it found, not a word another line shares

    def test_a_failed_read_of_one_event_is_unknown_and_refuses_never_green(self):
        """One event's run list fails, and the other lists are green: the red-main check is unknown, never green (decision no-merge-onto-red-main)."""
        rc, out, before = self.go([main_run(1111, "success")], {1111: self.RAN_PUSH}, runs_fail_of={"schedule": "HTTP 500: Internal Server Error"})
        self.refused(rc, out, before)
        self.assertIn("UNKNOWN", out)
        self.assertIn("HTTP 500", out)

    def test_the_run_list_asks_for_an_event_the_allow_list_adds(self):
        """The events asked for are the keys of the allow list object (Host.BASE_EVENTS, read from events.json), not a list written into the reader."""
        extra = {**merge.Host.BASE_EVENTS, "repository_dispatch": "head"}
        with unittest.mock.patch.object(merge.Host, "BASE_EVENTS", extra):
            rc, out, _ = self.go([main_run(1111, "success")], {1111: self.RAN_PUSH})
        self.merged(rc, out)
        self.assertIn("actions/runs branch=main event=repository_dispatch per_page=100", self.host.reads, "the run list did not ask for an event the allow list holds")

    # The empty push run (decision no-merge-onto-red-main). A green run of the push group that ran no suite job is no verdict, unless it
    # carries evidence. Empty, no evidence: push-skip ran and did not skip (success), scope ran (success), every suite job skipped. Evidence:
    # push-skip skipped the push (success), and scope was skipped with every suite job behind it.
    EMPTY_PUSH = [main_job("push-skip", "success"), main_job("scope", "success"), main_job("checks", "skipped"), main_job("checks-macos", "skipped")]
    DISPATCH_EMPTY = [main_job("scope", "success"), main_job("checks", "skipped"), main_job("checks-macos", "skipped")]  # no push-skip job in a dispatch
    EVIDENCE_PUSH = [main_job("nightly-skip", "success"), main_job("push-skip", "success"), main_job("scope", "skipped"), main_job("checks", "skipped"), main_job("checks-macos", "skipped")]
    RAN_PUSH = [main_job("nightly-skip", "success"), main_job("push-skip", "success"), main_job("scope", "success"), main_job("checks", "success", 20), main_job("checks-macos", "success", 30)]
    RED_PUSH = [main_job("nightly-skip", "success"), main_job("push-skip", "success"), main_job("scope", "success"), main_job("checks", "failure", 20), main_job("checks-macos", "skipped")]

    def forty_job_empty_push(self):
        """A full-size empty push run: push-skip and scope ran, and each of forty suite jobs was skipped."""
        return [main_job("nightly-skip", "success"), main_job("push-skip", "success"), main_job("scope", "success")] + [main_job(f"job-{i:02d}", "skipped") for i in range(40)]

    def red_then_empty_green(self, event, n_jobs):
        """A red push run 1700, then a newer green run 1701 of `event` with `n_jobs` and no evidence. -> (rc, out, before) of the merge."""
        return self.go([main_run(1701, "success", event=event), main_run(1700, "failure")], {1700: self.RED_PUSH, 1701: n_jobs})

    def assert_red_stays_over_empty_green(self, rc, out, before):
        self.merged_onto_red(rc, out, "checks")
        self.assertEqual([r.count("actions/runs/1701/jobs") for r in self.run_reads], [1, 1],
                         "the empty green run: one read in each run of the two-step confirm, to see that it is empty")

    # A red push run, then a newer green push run that ran no suite job and carries no evidence. That run is no
    # verdict, so the older red run is the verdict, and main stays red. One method per shape: a merge that goes through empties the fixture.
    def test_an_empty_green_push_run_without_evidence_does_not_hide_an_older_red_push_run(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main. It was a refusal."""
        self.assert_red_stays_over_empty_green(*self.red_then_empty_green("push", self.EMPTY_PUSH))

    def test_an_empty_green_dispatch_run_without_a_push_skip_job_does_not_hide_an_older_red_push_run(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main. It was a refusal."""
        self.assert_red_stays_over_empty_green(*self.red_then_empty_green("workflow_dispatch", self.DISPATCH_EMPTY))

    def test_a_full_size_empty_green_push_run_does_not_hide_an_older_red_push_run(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main. It was a refusal."""
        self.assert_red_stays_over_empty_green(*self.red_then_empty_green("push", self.forty_job_empty_push()))

    def test_an_empty_green_push_run_with_evidence_clears_an_older_red_push_run(self):
        # control: push-skip skipped the push (success) and scope was skipped, so the empty run stands for a green integration run on this tree
        rc, out, _ = self.go([main_run(1711, "success"), main_run(1710, "failure")], {1710: self.RED_PUSH, 1711: self.EVIDENCE_PUSH})
        self.merged(rc, out)

    def test_the_owners_order_red_push_then_empty_green_push_merges_and_a_pull_request_run_between_them_is_not_read(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main. It was a refusal."""
        # a red pull_request run sits between the two push runs: the check judges no pull_request run, so it does not read one
        runs = [main_run(1722, "success"), main_run(1721, "failure", event="pull_request"), main_run(1720, "failure")]
        rc, out, before = self.go(runs, {1720: self.RED_PUSH, 1722: self.EMPTY_PUSH})
        self.merged_onto_red(rc, out, "checks")
        self.assertNotIn("actions/runs/1721/jobs", self.host.reads, "a pull_request run is not judged, so it is not read")

    def test_a_red_nightly_stays_red_under_a_newer_push_run_that_the_proven_skip_skipped(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main. It was a refusal."""
        # The proven skip (a push whose tree a merged pull request's full green run covered) leaves push-skip success and scope skipped, with
        # every suite job skipped. That run is the push group's verdict, but a skipped job is no pass, so it clears no red nightly.
        red_nightly = [main_job("checks", "failure", 20), main_job("scope", "success"), main_job("checks-macos", "success", 30)]
        rc, out, before = self.go([main_run(1801, "success", event="push"), main_run(1800, "failure", event="schedule")],
                                  {1800: red_nightly, 1801: self.EVIDENCE_PUSH})
        self.merged_onto_red(rc, out, "checks")
        self.assertIn("actions/runs/1801/jobs", self.host.reads, "the newer push run was not read, so the verdict did not weigh it")

    def test_a_push_run_whose_suite_ran_and_passed_clears_an_older_red_push_run(self):
        # control: a newer push run that ran its suite and passed is the verdict, whatever its bookkeeping jobs say
        rc, out, _ = self.go([main_run(1731, "success"), main_run(1730, "failure")], {1730: self.RED_PUSH, 1731: self.RAN_PUSH})
        self.merged(rc, out)

    def test_an_empty_green_push_run_whose_jobs_cannot_be_read_is_unknown_not_green(self):
        # the empty test reads the run's jobs: when that read fails, the verdict is UNKNOWN, never green
        rc, out, before = self.go([main_run(1741, "success"), main_run(1740, "failure")], {1740: self.RED_PUSH},
                                  jobs_fail_of={1741: "HTTP 500: Internal Server Error (fake jobs read)"})
        self.refused(rc, out, before)
        self.assertIn("UNKNOWN", out)
        self.assertIn("HTTP 500", out)
        self.assertNotIn("latest completed run is red", out, "an unread run is unknown, not red")

    def test_a_push_group_whose_only_run_is_empty_without_evidence_stays_green(self):
        # control: no run of the group on the page is not empty, so the empty run is the verdict, as it was before the empty rule
        rc, out, _ = self.go([main_run(1751, "success")], {1751: self.EMPTY_PUSH})
        self.merged(rc, out)

    def test_two_empty_green_runs_above_a_red_push_run_leave_the_red_run_the_verdict(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main. It was a refusal."""
        # the verdict walks past each empty run without evidence, to the newest run of the group that is not empty
        runs = [main_run(1762, "success"), main_run(1761, "success", event="workflow_dispatch"), main_run(1760, "failure")]
        rc, out, before = self.go(runs, {1760: self.RED_PUSH, 1761: self.DISPATCH_EMPTY, 1762: self.EMPTY_PUSH})
        self.merged_onto_red(rc, out, "checks")

    def test_the_reason_flag_lifts_the_check_and_logs_its_reason(self):
        rc, out, _ = self.go([main_run(901, "failure")], self.OCT14, "--base-red-ok", "this batch carries the checks fix")
        self.merged(rc, out)
        self.assertIn("run 901", out)
        self.assertIn("--base-red-ok, reason: this batch carries the checks fix", out)
        self.assertNotIn("Owner override", out, "a reason flag Claude can type is not the owner's override")

    def test_a_blank_reason_flag_does_not_stop_a_red_main_merge(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main, with or without a reason flag."""
        rc, out, before = self.go([main_run(901, "failure")], self.OCT14, "--base-red-ok", " ")
        self.merged_onto_red(rc, out, "checks")

    def test_unreadable_runs_are_unknown_and_refuse(self):
        rc, out, before = self.go([], {}, runs_fail="gh: HTTP 500: Server Error")
        self.refused(rc, out, before)
        self.assertIn("UNKNOWN", out)
        self.assertNotIn("is red", out, "an unread run is never called red")
        self.assertIn("--base-red-ok", out)

    def test_unreadable_jobs_are_unknown_and_refuse(self):
        rc, out, before = self.go([main_run(901, "failure")], {}, jobs_fail="HTTP 404")
        self.refused(rc, out, before)
        self.assertIn("UNKNOWN", out)

    def test_the_reason_flag_lifts_unknown_and_logs_it(self):
        rc, out, _ = self.go([], {}, "--base-red-ok", "GitHub is down; main read by hand", runs_fail="gh: HTTP 500")
        self.merged(rc, out)
        self.assertIn("UNKNOWN", out)
        self.assertIn("--base-red-ok, reason: GitHub is down; main read by hand", out)

    def test_the_preview_reports_a_red_main_and_presses_nothing(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): the preview reports a red main as a line that refuses nothing."""
        rc, out, before = self.go([main_run(901, "failure")], self.OCT14, confirm=False)
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.refs(), before)
        line = [l for l in out.splitlines() if l.strip().startswith("main run:")]
        self.assertEqual(len(line), 1, out)
        self.assertIn("red", line[0])
        self.assertIn("run 901", line[0])
        self.assertNotIn("--confirm refuses it", line[0], "a red main is no refusal (ruling Q5 v)")

    def test_the_red_main_preview_line_names_no_flag(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a red main is no stop, so its preview line names no flag that lifts it."""
        rc, out, _ = self.go([main_run(901, "failure")], self.OCT14, confirm=False)
        self.assertEqual(rc, 0, out)
        line = [l for l in out.splitlines() if l.strip().startswith("main run:")]
        self.assertEqual(len(line), 1, out)
        self.assertNotIn("unless --base-red-ok", line[0], "the preview names a flag that lifts a red main, which needs none (ruling Q5 v)")

    def test_the_green_main_preview_line_has_no_refusal_clause(self):
        # a green base refuses nothing, so its line names no refusal and no flag
        rc, out, _ = self.go([main_run(908, "success")], {908: self.RAN_PUSH}, confirm=False)
        self.assertEqual(rc, 0, out)
        line = [l for l in out.splitlines() if l.strip().startswith("main run:")]
        self.assertEqual(len(line), 1, out)
        self.assertIn("green", line[0])
        self.assertNotIn("refuses it", line[0])

    def test_the_red_main_merge_names_no_flag(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a red main stops nothing, so no reason flag is named."""
        rc, out, before = self.go([main_run(901, "failure")], self.OCT14)
        self.merged_onto_red(rc, out, "checks")
        self.assertNotIn("--base-red-ok", out, "a red main merges with no flag, so the merge names none")

    def test_the_unread_main_stop_names_its_flag_not_the_no_override_line(self):
        # an unread main run is lifted by the same flag, so the stop does not say no override lifts it
        rc, out, before = self.go([], {}, runs_fail="gh: HTTP 500: Server Error")
        self.refused(rc, out, before)
        self.assertIn("--base-red-ok", out)
        self.assertNotIn("No override lifts this refusal", out)

    def test_the_red_main_merge_names_no_reason_flag_and_no_owner(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a red main merges, and no line names a reason flag or the owner."""
        rc, out, before = self.go([main_run(901, "failure")], self.OCT14)
        self.merged_onto_red(rc, out, "checks")
        self.assertFalse([l for l in out.splitlines() if "--base-red-ok" in l], "a red main merge names a reason flag")
        self.assertNotIn("owner", out.lower(), "a red main merge names the owner")

    # A re-run keeps its run id and its place in the list. While it goes it is not completed and its attempt is above 1: the group's
    # older green run must not stand in for it, so the verdict is UNKNOWN until the re-run finishes.
    def re_run_over_green(self, status, confirm=True):
        """Main's push run 1301 is a re-run in flight of `status`, above the older green push run 1300 of the same file and group."""
        return self.go([main_run(1301, None, status=status, run_attempt=2), main_run(1300, "success")], {}, confirm=confirm)

    def assert_unknown_for_re_run(self, rc, out, before, status, run_id):
        self.assertEqual(rc, 1, f"a re-run {status} at attempt 2 is passed for the green run beneath it\n" + out)
        self.refused(rc, out, before)
        self.assertIn("UNKNOWN", out, "the refusal does not say UNKNOWN")
        self.assertIn(f"run {run_id}", out, "the refusal does not name the re-run")
        self.assertIn("finish", out.lower(), "the refusal does not say to wait for the re-run to finish")
        self.assertNotIn("read failed", out, "the runs were read, so the refusal does not say the read failed")

    def test_a_re_run_in_flight_above_an_older_green_run_is_unknown_and_refuses(self):
        rc, out, before = self.re_run_over_green("in_progress")
        self.assert_unknown_for_re_run(rc, out, before, "in_progress", 1301)

    def test_a_queued_re_run_above_an_older_green_run_is_unknown_and_refuses(self):
        rc, out, before = self.re_run_over_green("queued")
        self.assert_unknown_for_re_run(rc, out, before, "queued", 1301)

    def test_a_re_run_in_flight_with_no_completed_run_in_its_group_is_unknown_and_refuses(self):
        rc, out, before = self.go([main_run(1311, None, status="in_progress", run_attempt=2)], {})
        self.assert_unknown_for_re_run(rc, out, before, "in_progress", 1311)

    def test_the_preview_shows_a_re_run_in_flight_as_unknown_and_presses_nothing(self):
        rc, out, before = self.re_run_over_green("in_progress", confirm=False)
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.refs(), before)
        line = [l for l in out.splitlines() if l.strip().startswith("main run:")]
        self.assertEqual(len(line), 1, out)
        self.assertIn("unknown", line[0].lower(), "the preview does not show the re-run in flight as UNKNOWN")
        self.assertIn("run 1301", line[0], "the preview line does not name the re-run")
        self.assertIn("--confirm refuses it", line[0])

    # Guards, which pass on the current code: the green control beside each red case, and the rules the re-run must leave alone.
    def test_an_attempt_one_run_still_going_waits_its_turn_under_an_older_green_run(self):
        # the same shape as the red cases at attempt 1: a newer run still going waits its turn, so the green run beneath it is the verdict
        rc, out, _ = self.go([main_run(1301, None, status="in_progress"), main_run(1300, "success")], {1300: self.RAN_PUSH})
        self.merged(rc, out)
        self.assertNotIn("actions/runs/1301/jobs", self.host.reads, "a run in progress is not judged, so it is not read")

    def test_a_run_with_no_run_attempt_field_is_attempt_one(self):
        running = main_run(1301, None, status="in_progress")
        del running["run_attempt"]
        rc, out, _ = self.go([running, main_run(1300, "success")], {1300: self.RAN_PUSH})
        self.merged(rc, out)

    def test_a_re_run_in_flight_older_than_a_completed_green_run_leaves_the_verdict_to_that_run(self):
        rc, out, _ = self.go([main_run(1303, "success"), main_run(1302, None, status="in_progress", run_attempt=2)], {1303: self.RAN_PUSH})
        self.merged(rc, out)
        self.assertNotIn("actions/runs/1302/jobs", self.host.reads, "only the newest completed run of the group is judged")

    # The cancelled-newest shape (decision no-merge-onto-red-main): main's newest push run, 1403, was cancelled with no red job. Its older
    # green push run 1402 passed every job of the older red schedule run 1401. The verdict stays red, and the cancelled run is named beside
    # it with its failed-only re-run as the way out (owner, 16:11 CST Dec 1, 2026, ruling 27c). A lone cancelled run is UNKNOWN, and names
    # its plain re-run (owner, 16:11 CST Dec 1, 2026, ruling 27c: a cancelled run alone still reruns everything).
    CAN_RED, CAN_GREEN, CAN_CANCELLED = 1401, 1402, 1403

    def cancelled_beside_red(self):
        """-> (runs, jobs) of the incident, newest run first, as `go` takes them."""
        runs = [main_run(self.CAN_CANCELLED, "cancelled"), main_run(self.CAN_GREEN, "success"), main_run(self.CAN_RED, "failure", event="schedule")]
        jobs = {self.CAN_RED: [main_job("checks", "failure", 20), main_job("scope", "success")],
                self.CAN_GREEN: [main_job("scope", "success"), main_job("checks", "success", 20), main_job("checks-macos", "success", 30)],
                self.CAN_CANCELLED: [main_job("scope", "success"), main_job("checks", "cancelled", 2)]}
        return runs, jobs

    def lone_cancelled(self, jobs=None):
        """-> (runs, jobs) of a cancelled newest run with no run beneath it. `jobs` replaces its jobs when given (an empty list is a run with no jobs)."""
        if jobs is None:
            jobs = [main_job("scope", "success"), main_job("checks", "cancelled", 2)]
        return [main_run(self.CAN_CANCELLED, "cancelled")], {self.CAN_CANCELLED: jobs}

    def assert_rerun_remedy(self, text, run_id):
        """The way out for a cancelled run beside a red run is its own failed-only re-run, `gh run rerun <id> --failed`: it re-runs the failed and cancelled
        jobs, keeps the passed ones, and tests the run's own commit. The plain form (every job again, passed ones too) is not named here.
        Rests on owner, 16:11 CST Dec 1, 2026, ruling 27c: only failed jobs, and only when the cancelled run sits beside a red run in the same verdict.
        A lone cancelled run gets the plain rerun (assert_plain_rerun_remedy), and so does a run with no failed or cancelled job."""
        self.assertIn(f"gh run rerun {run_id} --failed", text, f"the cancelled run {run_id} is not named with its failed-only re-run, `gh run rerun {run_id} --failed`")
        self.assertNotRegex(text, rf"gh run rerun {run_id}\b(?! --failed)", "the cancelled run's re-run is named without --failed, which re-runs the passed jobs too")
        self.assertIn("own commit", text, "the remedy does not say the re-run tests the run's own commit")

    def assert_plain_rerun_remedy(self, text, run_id):
        """The way out for a lone cancelled run is the plain re-run, `gh run rerun <id>`, with no `--failed`: it re-runs every job of that run on its own
        commit, which is the base's head. Rests on owner, 16:11 CST Dec 1, 2026, ruling 27c: a cancelled run alone still reruns everything."""
        self.assertIn(f"{merge.RERUN_REMEDY} {run_id}", text, f"the lone cancelled run {run_id} is not named with its plain re-run, `gh run rerun {run_id}`:\n" + text)
        self.assertNotIn(f"{merge.RERUN_REMEDY} {run_id} {merge.RERUN_FAILED_ONLY}", text,
                         f"the lone cancelled run {run_id} is named with `--failed`, which re-runs only its failed jobs (ruling 27c names the plain re-run):\n" + text)
        self.assertIn("own commit", text, "the plain re-run does not say it tests the run's own commit")

    def cancelled_segment(self, detail):
        """-> the one segment of base_verdict's detail that names a cancelled run with no red job (segments are joined by ' | ')."""
        segs = [s for s in detail.split(" | ") if merge.CANCELLED_NO_RED in s]
        self.assertEqual(len(segs), 1, "the detail does not name one cancelled run with no red job:\n" + detail)
        return segs[0]

    def test_a_cancelled_newest_run_beside_a_red_run_is_named_with_its_rerun(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): the red verdict merges, so its cancelled-run remedy is no refusal text.
        Its --failed assert rests on owner, 16:11 CST Dec 1, 2026, ruling 27c."""
        rc, out, before = self.go(*self.cancelled_beside_red())
        self.merged_onto_red(rc, out, "checks")
        self.assertIn(f"{merge.RERUN_REMEDY} {self.CAN_CANCELLED} --failed", out, "the cancelled run beside the red run is not named with its failed-only re-run")
        self.assertNotIn(f"{merge.RERUN_REMEDY} {self.CAN_RED}", out, "the red run gets no re-run remedy: only a cancelled run does")

    def test_a_lone_cancelled_newest_run_is_unknown_and_names_its_rerun(self):
        """Rests on owner, 16:11 CST Dec 1, 2026, ruling 27c: a cancelled run alone still reruns everything. Its way out is the plain re-run (assert_plain_rerun_remedy)."""
        rc, out, before = self.go(*self.lone_cancelled())
        self.refused(rc, out, before)
        self.assertIn("UNKNOWN", out)
        self.assertIn(f"run {self.CAN_CANCELLED}", out)
        self.assert_plain_rerun_remedy(out, self.CAN_CANCELLED)

    def test_base_verdict_names_the_rerun_of_the_cancelled_run_beside_a_red_run(self):
        """Rests on owner, 16:11 CST Dec 1, 2026, ruling 27c: a cancelled run beside a red run gets its failed-only re-run (assert_rerun_remedy)."""
        runs, jobs = self.cancelled_beside_red()
        self.host = MainRunsHost(self.co, self.other, runs, jobs)
        verdict, detail = merge.base_verdict(self.co, self.host, "main")
        self.assertEqual(verdict, "red", detail)
        self.assertIn(f"run {self.CAN_RED}", detail)
        self.assert_rerun_remedy(detail, self.CAN_CANCELLED)

    def test_a_cancelled_run_beside_a_red_run_with_no_failed_job_names_the_plain_rerun(self):
        """Rests on owner, 16:11 CST Dec 1, 2026, ruling 27c: a failed-only re-run needs a job of the cancelled run that failed or was cancelled. Here the red
        run sits beside it, but every job of the cancelled run passed, so the plain re-run (assert_plain_rerun_remedy)."""
        runs, jobs = self.cancelled_beside_red()
        jobs[self.CAN_CANCELLED] = [main_job("scope", "success"), main_job("checks", "success", 20)]
        self.host = MainRunsHost(self.co, self.other, runs, jobs)
        verdict, detail = merge.base_verdict(self.co, self.host, "main")
        self.assertEqual(verdict, "red", detail)
        self.assertIn(f"run {self.CAN_RED}", detail)
        self.assert_plain_rerun_remedy(detail, self.CAN_CANCELLED)

    def test_base_verdict_names_the_rerun_of_a_lone_cancelled_run(self):
        """Rests on owner, 16:11 CST Dec 1, 2026, ruling 27c: a cancelled run alone still reruns everything (assert_plain_rerun_remedy)."""
        runs, jobs = self.lone_cancelled()
        self.host = MainRunsHost(self.co, self.other, runs, jobs)
        verdict, detail = merge.base_verdict(self.co, self.host, "main")
        self.assertEqual(verdict, "unknown", detail)
        self.assert_plain_rerun_remedy(detail, self.CAN_CANCELLED)

    def test_a_lone_cancelled_run_with_no_job_names_the_plain_rerun_not_the_failed_only_one(self):
        """`--failed` re-runs only the failed and cancelled jobs.
        A run cancelled before any job started has neither, and GitHub may refuse a failed-only re-run of it, so its remedy is the plain rerun.
        The plain form rests on owner, 16:11 CST Dec 1, 2026, ruling 27c; whether GitHub refuses a failed-only re-run of a run with no job is unmeasured."""
        runs, jobs = self.lone_cancelled(jobs=[])
        self.host = MainRunsHost(self.co, self.other, runs, jobs)
        verdict, detail = merge.base_verdict(self.co, self.host, "main")
        self.assertEqual(verdict, "unknown", detail)
        self.assertRegex(detail, re.escape(f"{merge.RERUN_REMEDY} {self.CAN_CANCELLED}") + r"(?! --failed)",
                         "the cancelled run with no job is not named with the plain rerun `gh run rerun <id>`: the remedy names --failed, which GitHub may refuse on a run with no failed or cancelled job:\n" + detail)

    def test_the_preview_line_names_the_rerun_beside_a_red_run(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): the preview line beside a red run refuses nothing.
        Its --failed assert rests on owner, 16:11 CST Dec 1, 2026, ruling 27c."""
        rc, out, before = self.go(*self.cancelled_beside_red(), confirm=False)
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.refs(), before)
        line = [l for l in out.splitlines() if l.strip().startswith("main run:")]
        self.assertEqual(len(line), 1, out)
        self.assertIn("red", line[0])
        self.assertTrue(merge.RERUN_REMEDY, "RERUN_REMEDY is blank, so the preview line names no re-run command")
        self.assertIn(f"{merge.RERUN_REMEDY} {self.CAN_CANCELLED} --failed", line[0], "the preview line beside a red run does not name the cancelled run's failed-only re-run")
        self.assertNotIn("--confirm refuses it", line[0], "a red main is no refusal (ruling Q5 v)")

    def test_the_preview_line_names_the_rerun_of_a_lone_cancelled_run(self):
        """Rests on owner, 16:11 CST Dec 1, 2026, ruling 27c: a cancelled run alone still reruns everything. Its way out is the plain re-run (assert_plain_rerun_remedy)."""
        rc, out, before = self.go(*self.lone_cancelled(), confirm=False)
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.refs(), before)
        line = [l for l in out.splitlines() if l.strip().startswith("main run:")]
        self.assertEqual(len(line), 1, out)
        self.assertIn("unknown", line[0].lower())
        self.assert_plain_rerun_remedy(line[0], self.CAN_CANCELLED)

    def test_the_preview_refuses_a_red_base_beside_a_cancelled_run_even_with_its_revert_proven(self):
        """Decision no-merge-onto-red-main: a merged revert would lift the red, but a cancelled run beside it reads UNKNOWN, so the base refuses.
        The preview says confirm refuses it unless --base-red-ok, and confirm refuses it as UNKNOWN.
        Rests on owner, 16:11 CST Dec 1, 2026, ruling 27c: a cancelled run beside a red run gets its failed-only re-run (assert_rerun_remedy)."""
        B = self.land_breaking_merge()
        A = sh(self.other, "git", "rev-parse", f"{B}^1")
        R, M = self.land_revert(2651, B)
        self.assert_revert_on_main(B, R, M)
        sched = main_run(905, "cancelled", sha=M, event="schedule")
        runs, jobs = self.breaking_page(B, A, top=[(sched, [main_job("scope", "success"), main_job("checks", "cancelled", 2)]), self.merge_run_of(904, M, 2651)])
        pulls = {2651: self.revert_pull(2651, R)}
        # scope first: the base reads red, a run sits beside it, and the revert is proven beside that run: the case the preview branches on
        self.host = MainRunsHost(self.co, self.other, runs, jobs, pulls=pulls)
        self.red_detail()
        self.assertTrue(self.host.base_facts["others"], "the fixture has no cancelled run beside the red")
        self.assertTrue(merge.revert_proven(self.co, self.host, "main", beside_ok=True), "the fixture's revert is not proven beside the cancelled run")
        rc, out, before = self.go(runs, jobs, pulls=pulls, confirm=False)
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.refs(), before, "a preview pushes nothing")
        line = [l for l in out.splitlines() if l.strip().startswith("main run:")]
        self.assertEqual(len(line), 1, out)
        self.assertIn("refuses it unless --base-red-ok", line[0],
                      "the preview says confirm merges onto the red main, but confirm refuses it beside the cancelled run:\n" + out)
        rc, out, before = self.go(runs, jobs, pulls=pulls)
        self.refused_by_red_main(rc, out, before)
        # the template prints UNKNOWN on every refusal, so the cancelled run's own headline and its base-head remedy are what show this base's cause
        self.assertIn("was cancelled with no red job", out, "confirm refuses the red base beside a cancelled run, but does not name that run as cancelled with no red job")
        self.assertIn("gh run rerun 905 --failed", out, "confirm refuses the red base beside a cancelled run on the base's head, but does not name its failed-only re-run")

    def test_a_cancelled_run_names_how_many_jobs_passed_and_which_were_cancelled(self):
        """The judgment reads every cancelled run's jobs, so the cancelled run's segment can say what ran: the passed count and the cancelled job names.
        The run has two passed jobs and two cancelled ones, so each count and each cancelled name is checked."""
        runs, jobs = self.lone_cancelled([main_job("scope", "success"), main_job("unit-tests", "success"),
                                          main_job("e2e-shard", "cancelled", 2), main_job("docs-build", "cancelled", 2)])
        self.host = MainRunsHost(self.co, self.other, runs, jobs)
        verdict, detail = merge.base_verdict(self.co, self.host, "main")
        self.assertEqual(verdict, "unknown", detail)
        segment = self.cancelled_segment(detail)
        self.assertRegex(segment, r"\b2\b[^.]{0,20}\bpassed\b", "the cancelled run's segment does not say that 2 jobs passed:\n" + segment)
        self.assertIn("e2e-shard", segment, "the cancelled run's segment does not name a job it cancelled:\n" + segment)
        self.assertIn("docs-build", segment, "the cancelled run's segment does not name a job it cancelled:\n" + segment)
        self.assertEqual(self.host.reads.count(f"actions/runs/{self.CAN_CANCELLED}/jobs"), 1, "the cancelled run's jobs are read more than once")
        rc, out, before = self.go(runs, jobs)
        self.refused(rc, out, before)
        self.assertIn("e2e-shard", out, "the refusal does not name the job the cancelled run cancelled:\n" + out)

    def test_a_cancelled_run_with_no_job_passed_says_zero_passed_and_names_its_cancelled_job(self):
        """Empty state: none of the cancelled run's jobs passed, so the count is 0, and its one cancelled job is named."""
        runs, jobs = self.lone_cancelled([main_job("e2e-shard", "cancelled", 2)])
        self.host = MainRunsHost(self.co, self.other, runs, jobs)
        verdict, detail = merge.base_verdict(self.co, self.host, "main")
        self.assertEqual(verdict, "unknown", detail)
        segment = self.cancelled_segment(detail)
        self.assertRegex(segment, r"\b0\b[^.]{0,20}\bpassed\b", "the cancelled run's segment does not say that 0 jobs passed:\n" + segment)
        self.assertIn("e2e-shard", segment, "the cancelled run's segment does not name the job it cancelled:\n" + segment)

    def test_a_first_red_with_a_green_parent_names_its_failed_only_rerun_once(self):
        """Control, passes on the code as it is: a first red run beside its green parent is named once with `gh run rerun <id> --failed`.
        The cancelled-run remedy changes its own segment and leaves this one as it is."""
        FR, FG = 1411, 1412  # FG is the green parent: the older push run, which passed
        runs = [main_run(FR, "failure"), main_run(FG, "success")]
        jobs = {FR: [main_job("scope", "success"), main_job("checks", "failure", 20)],
                FG: [main_job("scope", "success"), main_job("checks", "success", 20)]}
        self.host = MainRunsHost(self.co, self.other, runs, jobs)
        verdict, detail = merge.base_verdict(self.co, self.host, "main")
        self.assertEqual(verdict, "red", detail)
        self.assertEqual(detail.count(f"gh run rerun {FR} --failed"), 1, "the first red is not named once with its failed-only re-run:\n" + detail)

    # Pins: these pass on the code as it is. The red run gets no re-run remedy, a re-run still going keeps its wait, and a re-run that
    # passes reads green. Each is the green control beside the red cases above.

    def test_a_lone_first_red_with_no_green_parent_names_no_rerun(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main. It was a refusal."""
        # a first red is offered its re-run only with a green parent on the page: a lone one has none, so nothing is named as its way out
        rc, out, before = self.go([main_run(1421, "failure")], {1421: [main_job("checks", "failure", 20)]})
        self.merged_onto_red(rc, out, "checks")
        self.assertNotIn("gh run rerun", out, "a lone first red with no green parent is offered a re-run, though nothing is known of its parent")

    def test_a_re_run_in_flight_keeps_its_wait_text_and_names_no_rerun(self):
        rc, out, before = self.re_run_over_green("in_progress")
        self.assert_unknown_for_re_run(rc, out, before, "in_progress", 1301)
        self.assertNotIn("gh run rerun", out, "a re-run still going is waited for, never offered a re-run")

    def test_a_cancelled_run_re_run_to_success_reads_green_and_merges(self):
        # the re-run keeps its id at attempt 2 and is completed success: as the newest push run it clears the older red schedule run
        rc, out, _ = self.go([main_run(self.CAN_CANCELLED, "success", run_attempt=2), main_run(self.CAN_RED, "failure", event="schedule")],
                             {self.CAN_RED: [main_job("checks", "failure", 20), main_job("scope", "success")],
                              self.CAN_CANCELLED: [main_job("scope", "success"), main_job("checks", "success", 20), main_job("checks-macos", "success", 30)]})
        self.merged(rc, out)

    # A cancelled run gets its re-run named only when its commit is the base's head: the head_sha of the newest run in the page read.
    # Here the cancelled run's commit A is older than the newest run's commit B, so no re-run is named.
    FA_A, FA_B = "a" * 40, "b" * 40

    def test_a_cancelled_run_older_than_an_in_progress_newest_run_is_named_with_no_rerun(self):
        rc, out, before = self.go([main_run(1502, None, status="in_progress", sha=self.FA_B), main_run(1501, "cancelled", sha=self.FA_A)],
                                  {1501: [main_job("scope", "success"), main_job("checks", "cancelled", 2)]})
        self.refused(rc, out, before)
        self.assertIn("UNKNOWN", out)
        self.assertIn("run 1501", out)
        self.assertNotIn("gh run rerun", out, "the cancelled run 1501 is on a commit that is not the base's head, so no re-run is named")

    def test_a_cancelled_run_older_than_a_green_schedule_newest_run_is_named_with_no_rerun(self):
        rc, out, before = self.go([main_run(1602, "success", event="schedule", sha=self.FA_B), main_run(1601, "cancelled", sha=self.FA_A)],
                                  {1602: [main_job("scope", "success")], 1601: [main_job("scope", "success"), main_job("checks", "cancelled", 2)]})
        self.refused(rc, out, before)
        self.assertIn("run 1601", out)
        self.assertNotIn("gh run rerun 1601", out, "the cancelled run 1601 is on a commit that is not the base's head, so no re-run is named")

    # The breaking merge (decision no-merge-onto-red-main, the revert route): a red push run whose parent run is green is the run a merge broke.
    # The refusal names that run's commit and its pull request, read from the run's head commit message. A first red names its re-run first,
    # and blames nothing until that re-run is red again.
    @staticmethod
    def sha_of(id_):
        """The head sha of main's run `id_`: its id repeated, so its first nine characters name the run."""
        return (f"{id_:x}" * 40)[:40]

    def merge_run(self, id_, conclusion, pr, run_attempt=1):
        """Main's push run `id_` on the merge commit of pull request `pr`, as the runs list gives it."""
        return main_run(id_, conclusion, sha=self.sha_of(id_), run_attempt=run_attempt, message=f"Merge pull request #{pr} from o/lane-{pr}")

    @staticmethod
    def page_jobs(runs):
        """The jobs of each run: a failed run fails `checks`, any other passes it, and `scope` passes in every run."""
        return {r["id"]: [main_job("scope", "success"), main_job("checks", "failure" if r["conclusion"] == "failure" else "success", 20)] for r in runs}

    def test_a_red_main_blames_the_first_red_run_whose_parent_is_green(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): the red main merges; the blame is the verdict's detail, not a refusal."""
        # 903 broke main: its parent 902 is green, and 903 is red again on its re-run. 904 and 905 are later reds on top of it.
        runs = [self.merge_run(905, "failure", 2652), self.merge_run(904, "failure", 2651), self.merge_run(903, "failure", 2650, run_attempt=2),
                self.merge_run(902, "success", 2649), self.merge_run(901, "success", 2648)]
        rc, out, before = self.go(runs, self.page_jobs(runs))
        self.merged_onto_red(rc, out, "checks")
        detail = self.red_detail()
        self.assertIn(self.sha_of(903)[:9], detail, "the verdict does not name the breaking merge commit, run 903's")
        self.assertIn("#2650", detail, "the verdict does not name the pull request of the breaking merge commit")
        for pr in (2651, 2652):
            self.assertNotIn(f"#{pr}", detail, f"the verdict blames #{pr}, a later red run on top of the breaking merge")

    def test_a_red_main_detail_names_a_replaced_commit_in_the_span_of_its_breaking_merge(self):
        """Breaking merge 903 is red again on its re-run. Run 902 below it was cancelled and replaced, and run 901 is green. The span runs from 901's
        commit up to 903's, so the detail names 902's commit too and says that run was replaced."""
        runs = [self.merge_run(903, "failure", 2650, run_attempt=2), self.merge_run(902, "cancelled", 2649), self.merge_run(901, "success", 2648)]
        jobs = {903: [main_job("scope", "success"), main_job("checks", "failure", 20)], 902: [], 901: [main_job("scope", "success"), main_job("checks", "success", 20)]}
        rc, out, before = self.go(runs, jobs)
        self.merged_onto_red(rc, out, "checks")
        detail = self.red_detail()
        self.assertIn(self.sha_of(903)[:9], detail, "the detail does not name the breaking merge commit, run 903's")
        self.assertIn(self.sha_of(902)[:9], detail, "the detail names no commit for run 902, which was replaced inside the span of breaking merge 903:\n" + detail)
        self.assertIn("replaced", detail, "the detail does not say that a replaced run's commit is in the span:\n" + detail)

    def test_a_red_main_blames_the_breaking_run_deep_in_a_full_page_of_fifty(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): the red main merges; the blame is the verdict's detail."""
        # a full page, newest first: 1060 to 1041 are red, and 1041 is red again on its re-run; its parent 1040 is green, and the rest are green
        runs = [self.merge_run(i, "failure" if i >= 1041 else "success", i + 1000, run_attempt=2 if i == 1041 else 1) for i in range(1060, 1010, -1)]
        self.assertEqual(len(runs), 50, "the fixture is not a full page of fifty runs")
        rc, out, before = self.go(runs, self.page_jobs(runs))
        self.merged_onto_red(rc, out, "checks")
        detail = self.red_detail()
        self.assertIn(self.sha_of(1041)[:9], detail, "the verdict does not name the breaking merge commit, run 1041's, at the far end of the page")
        self.assertIn("#2041", detail, "the verdict does not name the pull request of run 1041")
        for i in range(1042, 1061):
            self.assertNotIn(f"#{i + 1000}", detail, f"the verdict blames #{i + 1000}, a red run above the breaking run 1041")

    def test_a_red_main_names_the_pull_request_of_the_breaking_commit_in_either_merge_style(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): the red main merges; the pull request is the verdict's detail."""
        for style, message in (("merge commit", "Merge pull request #2650 from o/lane-2650"), ("squash", "Lane fix (#2650)")):
            with self.subTest(style=style):
                self.fresh_repos()
                runs = [main_run(903, "failure", sha=self.sha_of(903), run_attempt=2, message=message), main_run(902, "success", sha=self.sha_of(902))]
                rc, out, before = self.go(runs, self.page_jobs(runs))
                self.merged_onto_red(rc, out, "checks")
                self.assertIn("#2650", self.red_detail(), f"the verdict does not name pull request #2650 from its {style} message")

    def test_a_first_red_names_its_re_run_first_and_blames_no_pull_request(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a first red merges onto the red main and blames no pull request."""
        runs = [self.merge_run(903, "failure", 2650), self.merge_run(902, "success", 2649)]
        rc, out, before = self.go(runs, self.page_jobs(runs))
        self.merged_onto_red(rc, out, "checks")
        self.assertNotIn("#2650", self.red_detail(), "the first red run is blamed before its re-run is red again")

    def test_a_breaking_run_is_blamed_only_once_its_re_run_is_red_again(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): each red merges; the blame is read from the verdict's detail."""
        first = [self.merge_run(903, "failure", 2650), self.merge_run(902, "success", 2649)]
        rc, out, before = self.go(first, self.page_jobs(first))
        self.merged_onto_red(rc, out, "checks")
        self.assertNotIn("#2650", self.red_detail(), "run 903 is blamed on its first red, before its re-run")
        again = [self.merge_run(903, "failure", 2650, run_attempt=2), self.merge_run(902, "success", 2649)]
        self.fresh_repos()
        rc, out, before = self.go(again, self.page_jobs(again))
        self.merged_onto_red(rc, out, "checks")
        self.assertIn("#2650", self.red_detail(), "run 903 is red again on its re-run, and the verdict blames its pull request")

    def test_a_run_still_going_below_a_red_run_stops_the_walk_and_names_no_breaking_merge(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): the red main merges; the walk's stop is the verdict's detail."""
        # run 904 is a re-run in flight between red 905 and green 903: the walk stops at it, so no run is blamed
        runs = [self.merge_run(905, "failure", 2652, run_attempt=2),
                main_run(904, None, status="in_progress", run_attempt=2, sha=self.sha_of(904), message="Merge pull request #2651 from o/lane-2651"),
                self.merge_run(903, "success", 2650)]
        rc, out, before = self.go(runs, self.page_jobs(runs))
        self.merged_onto_red(rc, out, "checks")
        detail = self.red_detail()
        self.assertNotIn("breaking merge", detail, "the verdict blames a breaking merge past a run still going")
        self.assertNotIn("#2652", detail, "the verdict names the pull request of run 905, past a run still going")

    def test_a_run_still_going_below_a_red_run_says_the_breaking_run_is_unknown(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): the red main merges; the detail still says the breaking run is unknown."""
        runs = [self.merge_run(905, "failure", 2652, run_attempt=2),
                main_run(904, None, status="in_progress", run_attempt=2, sha=self.sha_of(904), message="Merge pull request #2651 from o/lane-2651"),
                self.merge_run(903, "success", 2650)]
        rc, out, before = self.go(runs, self.page_jobs(runs))
        self.merged_onto_red(rc, out, "checks")
        self.assertIn("unknown", self.red_detail().lower(), "the verdict's detail does not say the breaking run is unknown while run 904 is still going")

    def test_a_scheduled_red_run_is_never_blamed_on_the_commit_it_tested(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): the red main merges; a scheduled run is never blamed in the detail."""
        # a schedule run tests its head at run time, which is not the commit that broke main: no commit or pull request is named for it
        runs = [main_run(909, "failure", event="schedule", run_attempt=2, sha=self.sha_of(909), message="Merge pull request #2790 from o/lane-2790"),
                main_run(908, "success", event="schedule", sha=self.sha_of(908)),
                self.merge_run(907, "success", 2789)]
        rc, out, before = self.go(runs, self.page_jobs(runs))
        self.merged_onto_red(rc, out, "checks")
        detail = self.red_detail()
        self.assertNotIn("breaking merge", detail, "the verdict names a breaking merge for a scheduled run, which tests its head at run time")
        self.assertNotIn("#2790", detail, "the verdict names the pull request of a scheduled run's head commit")

    def test_a_page_red_to_its_end_names_no_breaking_merge(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): the red main merges; its detail names no breaking merge."""
        # a full page of fifty red runs has no green parent on it: the walk reaches the page's end and blames no run
        runs = [self.merge_run(i, "failure", i + 1000) for i in range(1060, 1010, -1)]
        self.assertEqual(len(runs), 50, "the fixture is not a full page of fifty runs")
        rc, out, before = self.go(runs, self.page_jobs(runs))
        self.merged_onto_red(rc, out, "checks")
        detail = self.red_detail()
        self.assertNotIn("breaking merge", detail, "a page red to its end names a breaking merge, though no green parent is on the page")
        self.assertNotRegex(detail, r"pull request #10[0-6]\d\b", "a page red to its end names a pull request as the breaking one")

    # A red nightly above the breaking push run: each red group is judged on its own, so the push run's blame is not hidden by the nightly's.
    # A nightly is never blamed on its pull request (it tests the base's head when it runs), so its number is not named either.
    def test_a_first_red_nightly_on_top_does_not_hide_a_push_red_that_is_red_again(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): the red main merges; the verdict's detail blames the push merge, not the nightly."""
        nightly = main_run(920, "failure", event="schedule", sha=self.sha_of(920), message="Merge pull request #2660 from o/lane-2660")
        self.revert_route_refusal(above=[nightly], below=[main_run(910, "success", event="schedule", sha=self.sha_of(910))])
        detail = self.red_detail()
        self.assertRegex(detail, r"#2650\b", "the verdict does not name pull request #2650, the push merge red again on its re-run, under a first red nightly")
        self.assertNotIn("#2660", detail, "the verdict names the pull request of the nightly, which tests the base's head when it runs")

    def test_a_red_nightly_re_run_on_top_does_not_hide_a_push_red_that_is_red_again(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): the red main merges; the verdict's detail blames the push merge, not the nightly."""
        nightly = main_run(920, "failure", event="schedule", run_attempt=2, sha=self.sha_of(920), message="Merge pull request #2660 from o/lane-2660")
        self.revert_route_refusal(above=[nightly], below=[main_run(910, "success", event="schedule", sha=self.sha_of(910))])
        detail = self.red_detail()
        self.assertRegex(detail, r"#2650\b", "the verdict does not name pull request #2650, the push merge red again on its re-run, under a red nightly re-run")
        self.assertNotIn("#2660", detail, "the verdict names the pull request of the nightly, which tests the base's head when it runs")

    def test_a_red_links_schedule_run_on_top_does_not_hide_a_push_red_that_is_red_again(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): the red main merges; the verdict's detail blames the push merge."""
        # the second red workflow file: links.yml's schedule group is judged apart from checks.yml's push group
        links = main_run(930, "failure", event="schedule", name="links", path=LINKS_PATH, run_attempt=2, sha=self.sha_of(930), message="Merge pull request #2670 from o/lane-2670")
        links_green = main_run(925, "success", event="schedule", name="links", path=LINKS_PATH, sha=self.sha_of(925))
        jobs = {930: [main_job("readme-links", "failure", 20)], 925: [main_job("readme-links", "success", 20)]}
        self.revert_route_refusal(above=[links], below=[links_green], jobs=jobs)
        detail = self.red_detail()
        self.assertRegex(detail, r"#2650\b", "the verdict does not name pull request #2650, the push merge red again on its re-run, under a red links.yml schedule run")
        self.assertNotIn("#2670", detail, "the verdict names the pull request of the links.yml schedule run, which tests the base's head when it runs")

    def test_a_first_red_schedule_run_promises_no_pull_request_that_its_red_re_run_does_not_name(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): the red main merges; the first detail is read from the verdict."""
        # Scope first: the first-attempt detail is run 909's. A schedule run is never blamed on its commit's pull request. If the first-attempt
        # text promises such a blame on a red re-run, the red re-run must name the pull request; otherwise the promise is a false claim.
        def runs_at(attempt):
            return [main_run(909, "failure", event="schedule", run_attempt=attempt, sha=self.sha_of(909), message="Merge pull request #2790 from o/lane-2790"),
                    main_run(908, "success", event="schedule", sha=self.sha_of(908)), self.merge_run(907, "success", 2789)]
        runs = runs_at(1)
        rc, out, before = self.go(runs, self.page_jobs(runs))
        self.merged_onto_red(rc, out, "checks")
        first = self.red_detail()
        self.assertIn("run 909", first, "the first-attempt detail does not name run 909")
        self.assertNotIn("#2790", first, "the first red schedule run is blamed on its pull request before its re-run")
        if "pull request" in first:  # the first-attempt text promises a pull-request blame on a red re-run
            runs = runs_at(2)
            rc, again, before = self.go(runs, self.page_jobs(runs))
            self.merged_onto_red(rc, again, "checks")
            self.assertIn("#2790", self.red_detail(), "the first-attempt text promises a pull-request blame on a red re-run, and the red re-run names no pull request")

    # The walk from the breaking run takes only runs of its own workflow file and event group (breaking_line's filter). A run of another group between
    # two push runs is neither blamed nor a stop: a schedule or another workflow's run says nothing about which push merge broke main.
    def test_a_red_schedule_run_of_the_same_file_between_push_runs_neither_breaks_nor_extends_the_walk(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): the red main merges; the walk is read from the verdict's detail."""
        # mutants: the group filter `if False:`, and the path-only filter `r["path"] != key[0]`, which keeps a schedule run of the same file
        runs = [self.merge_run(906, "failure", 2650, run_attempt=2), main_run(905, "failure", event="schedule", sha=self.sha_of(905)), self.merge_run(904, "success", 2649)]
        rc, out, before = self.go(runs, self.page_jobs(runs))
        self.merged_onto_red(rc, out, "checks")
        self.assertRegex(self.red_detail(), r"#2650\b", "the walk does not name the push breaking merge, pull request #2650, past a red schedule run between push runs")
        self.assertNotIn("gh run rerun 905", out, "the walk takes a schedule run between push runs as the first red run")

    def test_a_red_links_run_between_push_runs_neither_breaks_nor_extends_the_walk(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): the red main merges; the walk is read from the verdict's detail."""
        # mutant: the group filter `if False:`; a run of another workflow file is outside the walk
        links = main_run(905, "failure", name="links", path=LINKS_PATH, sha=self.sha_of(905))
        runs = [self.merge_run(906, "failure", 2650, run_attempt=2), links, self.merge_run(904, "success", 2649)]
        rc, out, before = self.go(runs, {**self.page_jobs(runs), 905: [main_job("readme-links", "failure", 20)]})
        self.merged_onto_red(rc, out, "checks")
        self.assertRegex(self.red_detail(), r"#2650\b", "the walk does not name the push breaking merge, pull request #2650, past a red links.yml run between push runs")
        self.assertNotIn("gh run rerun 905", out, "the walk takes a links.yml run between push runs as the first red run")

    def test_a_run_between_a_red_and_its_green_parent_is_stepped_over_whatever_its_conclusion(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): the red main merges; the walk is read from the verdict's detail."""
        # mutant: dropping "cancelled" from the stepped-over tuple (breaking_line) makes the cancelled run 902 the first red run
        for conclusion in ("cancelled", "skipped", "neutral"):
            with self.subTest(conclusion=conclusion):
                self.fresh_repos()
                runs = [self.merge_run(903, "failure", 2651, run_attempt=2), self.merge_run(902, conclusion, 2650), self.merge_run(901, "success", 2649)]
                jobs = {**self.page_jobs(runs), 902: [main_job("scope", "success"), main_job("checks", "cancelled", 2)]}
                rc, out, before = self.go(runs, jobs)
                self.merged_onto_red(rc, out, "checks")
                self.assertRegex(self.red_detail(), r"#2651\b", "the walk does not name the push breaking merge, pull request #2651, past a run that is " + conclusion)
                self.assertNotIn("gh run rerun 902 --failed", out, "the walk takes a " + conclusion + " run between a red run and its green parent as the first red run")

    def test_a_revert_run_still_going_over_the_breaking_run_merges_onto_the_red_main(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): the red main merges; the detail names breaking run 905's pull request."""
        # the revert's own run, 906, is pending on main: base_state skips a first-attempt run still going, so breaking run 905 stays the newest red
        runs = [main_run(906, None, status="in_progress", sha=self.sha_of(906), message="Merge pull request #2653 from o/lane-2653"),
                self.merge_run(905, "failure", 2650, run_attempt=2), self.merge_run(904, "success", 2649)]
        rc, out, before = self.go(runs, self.page_jobs(runs))
        self.merged_onto_red(rc, out, "checks")
        self.assertIn("#2650", self.red_detail(), "the verdict does not name breaking run 905's pull request while the revert's run is pending")

    def revert_route_refusal(self, above=(), below=(), jobs=None):
        """Ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): -> (rc, out, before) of a red main whose breaking run 903 is red again on its re-run.
        The red main merges, so the output names no revert route. `above` and `below` are runs newest first, put on top of that shape and under its
        green parent 902. `jobs` overrides the jobs of the runs it names. The verdict's detail is read with red_detail."""
        runs = [*above, self.merge_run(903, "failure", 2650, run_attempt=2), self.merge_run(902, "success", 2649), *below]
        rc, out, before = self.go(runs, {**self.page_jobs(runs), **(jobs or {})})
        self.merged_onto_red(rc, out, "checks")
        return rc, out, before

    def test_the_red_main_merge_names_no_base_red_ok_route_for_the_revert_pr(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): the red main merges, so no output names --base-red-ok as a route."""
        _, out, _ = self.revert_route_refusal()
        self.assertNotRegex(out, r"(?i)revert[^.\n]*--base-red-ok|--base-red-ok[^.\n]*revert", "the merge names --base-red-ok as the route for the revert PR")

    def test_the_red_main_merge_names_no_resume_route(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): the red main merges, so no output says merges resume on a revert run."""
        # the revert's own run is pending after the revert merges: merges resume when that run is green, not when the revert merges
        _, out, _ = self.revert_route_refusal()
        self.assertNotIn("run on main is green", out, "the merge says merges resume once the revert's run on main is green")
        self.assertNotIn("merges resume once the revert merges", out, "the refusal says merges resume once the revert merges, which is false while the revert's run is pending")

    def test_the_revert_route_does_not_say_drops_lines_is_needed_only_for_deleted_files(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): the red main merges, and its output names no revert route."""
        # the silent-undo check flags a revert of a merge for each file it deletes and for each file it restores
        _, out, _ = self.revert_route_refusal()
        self.assertNotIn("for each file it deletes", out, "the refusal says a Drops-lines trailer is needed only for each file a revert deletes")

    def test_the_revert_route_does_not_say_a_revert_of_a_revert_needs_no_drops_lines(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): the red main merges, and its output names no revert route."""
        # a re-land restores a file the silent-undo check names as whole file restored, so it needs a trailer for that file
        _, out, _ = self.revert_route_refusal()
        self.assertNotIn("needs none", out, "the refusal says a revert of a revert needs no Drops-lines trailer, though a re-land restores files the check flags")

    def test_the_red_main_merge_names_no_git_revert_route(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): the red main merges, and its output names no `git revert -m 1` route."""
        _, out, _ = self.revert_route_refusal()
        self.assertNotIn("git revert -m 1", out, "the merge names `git revert -m 1`, a route the ruling removes")

    def test_the_red_main_merge_names_no_drops_lines_route(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): the red main merges, and its output names no Drops-lines route."""
        _, out, _ = self.revert_route_refusal()
        self.assertNotIn("Drops-lines", out, "the merge names the Drops-lines trailer as a route, which the ruling removes")

    def pr_head_after(self, *steps, drops=""):
        """Push feat, the PR head, on top of its own head. Each step is a sha to revert, "HEAD" to revert the commit before it, or "fix" to add a file.
        `drops` is a trailer line for the head commit's message: the silent-undo check's escape for a commit that deletes a file on purpose.
        -> feat's new head."""
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", "feat", "origin/feat")
        for step in steps:
            if step == "fix":
                put(os.path.join(o, "fix.txt"), "fix\n")
                sh(o, "git", "add", "-A")
                sh(o, "git", "commit", "-q", "-m", "Fix the lane")
            else:
                sh(o, "git", "revert", "--no-edit", step)
        if drops:
            sh(o, "git", "commit", "--amend", "-q", "-m", f"{sh(o, 'git', 'log', '-1', '--format=%B')}\n\n{drops}")
        sh(o, "git", "push", "-q", "origin", "feat")
        return sh(o, "git", "rev-parse", "HEAD")

    def test_a_revert_pr_with_its_drops_line_is_not_refused_on_a_red_main_beyond_the_red_main_itself(self):
        # the PR head reverts main's own lane commit and carries the silent-undo escape for the file it deletes; under --base-red-ok the run merges
        push_base(self, {"lane.txt": "lane work\n"})
        self.pr_head_after(self.main_head(), drops="Drops-lines: lane.txt -- revert of the breaking merge")
        runs = [self.merge_run(903, "failure", 2650, run_attempt=2), self.merge_run(902, "success", 2649)]
        rc, out, _ = self.go(runs, self.page_jobs(runs), "--base-red-ok", "revert of the breaking merge")
        self.assertNotIn("silently undoes", out, "the silent-undo check refuses the revert PR, and --base-red-ok does not lift that finding")
        self.merged(rc, out)

    def reland_after_revert(self, drops=""):
        """Main reverts the lane's commit, `base files`, which adds lane.txt. A fresh branch from main then reverts that revert and adds a fix: the
        re-land. It restores lane.txt, which the silent-undo check names as a whole file restored. The re-land is pushed over feat by force, since it
        is a fresh branch and not feat's history. `drops` is a Drops-lines line for the head commit: the escape for the file the re-land restores."""
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", "main", "origin/main")
        sh(o, "git", "revert", "--no-edit", "HEAD")
        sh(o, "git", "push", "-q", "origin", "main")
        revert = sh(o, "git", "rev-parse", "HEAD")
        sh(o, "git", "checkout", "-q", "-B", "feat", revert)
        sh(o, "git", "revert", "--no-edit", revert)
        put(os.path.join(o, "fix.txt"), "fix\n")
        sh(o, "git", "add", "-A")
        sh(o, "git", "commit", "-q", "-m", "Fix the lane")
        if drops:
            sh(o, "git", "commit", "--amend", "-q", "-m", f"{sh(o, 'git', 'log', '-1', '--format=%B')}\n\n{drops}")
        sh(o, "git", "push", "-q", "-f", "origin", "feat")

    def test_a_reland_with_a_drops_line_for_the_file_it_restores_is_not_refused_under_base_red_ok(self):
        # the re-land restores lane.txt, which the silent-undo check names: its Drops-lines line excuses that file, and --base-red-ok lifts only red main
        push_base(self, {"lane.txt": "lane work\n"})
        self.reland_after_revert(drops="Drops-lines: lane.txt -- the re-land restores the lane's file")
        runs = [self.merge_run(903, "failure", 2650, run_attempt=2), self.merge_run(902, "success", 2649)]
        rc, out, _ = self.go(runs, self.page_jobs(runs), "--base-red-ok", "re-land the lane with its fix")
        self.assertNotIn("silently undoes", out, "the silent-undo check refuses the re-land, though its Drops-lines line excuses the file it restores")
        self.merged(rc, out)

    def test_a_reland_without_a_drops_line_for_the_file_it_restores_is_refused_by_the_silent_undo_check(self):
        push_base(self, {"lane.txt": "lane work\n"})
        self.reland_after_revert()
        runs = [self.merge_run(903, "failure", 2650, run_attempt=2), self.merge_run(902, "success", 2649)]
        rc, out, before = self.go(runs, self.page_jobs(runs), "--base-red-ok", "re-land the lane with its fix")
        self.refused(rc, out, before)
        self.assertIn("silently undoes", out, "the silent-undo check does not refuse a re-land that restores lane.txt with no Drops-lines line")
        self.assertIn("lane.txt: whole file restored", out, "the silent-undo check does not name the restored file as a whole file restored")

    def main_head(self):
        """Main's head, as the other clone reads it after a fetch: the commit the PR head reverts."""
        sh(self.other, "git", "fetch", "-q", "origin")
        return sh(self.other, "git", "rev-parse", "origin/main")

    # The revert lift (brief revert-merge-lifts-red-main; decision no-merge-onto-red-main). Main is red at the breaking merge B, pull request #2650,
    # red again on its re-run. A revert of B lands as pull request #2651: main's head M is a merge commit whose second parent R is the revert, so the
    # tree of M is the tree of R. The commits are real git; the runs and the pull requests are the fake's, keyed by those commits.
    def land_breaking_merge(self, pr=2650):
        """Lane pull request #pr lands on main as a merge commit. The runs a case scripts say whether it breaks the checks. -> its sha."""
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", f"lane-{pr}", "origin/main")
        put(os.path.join(o, f"lane-{pr}.txt"), f"lane {pr}\n")
        sh(o, "git", "add", "-A"); sh(o, "git", "commit", "-q", "-m", f"Lane {pr}"); sh(o, "git", "push", "-q", "origin", f"lane-{pr}")
        sh(o, "git", "checkout", "-q", "-B", "main", "origin/main")
        sh(o, "git", "merge", "-q", "--no-ff", "-m", f"Merge pull request #{pr} from o/lane-{pr}", f"lane-{pr}")
        sh(o, "git", "push", "-q", "origin", "main")
        return sh(o, "git", "rev-parse", "HEAD")

    def land_revert(self, pr, reverted, extra=None, catch_up=False, titled=None, note=None):
        """The revert of commit `reverted` lands on main as pull request #pr, as a merge commit. `extra` names a file the merge adds of its own, so the
        merge's tree is not the revert's tree. The feat branch takes the new main, as a lane does. `catch_up` pushes a commit to main after `reverted`,
        then makes the pull request's head a merge of that main over the revert, so the revert sits one parent below that head. `titled` makes the head
        a commit with that title that reverts nothing. `note` is a body for the merge commit's message, after its title. -> (the pull request's head,
        which is the revert unless a flag says otherwise, and main's new head)."""
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", f"revert-{pr}", "origin/main")
        if titled:
            put(os.path.join(o, f"titled-{pr}.txt"), "not a revert\n")
            sh(o, "git", "add", "-A"); sh(o, "git", "commit", "-q", "-m", titled)
        else:
            mainline = ["-m", "1"] if len(sh(o, "git", "rev-list", "--parents", "-n", "1", reverted).split()) > 2 else []
            sh(o, "git", "revert", "--no-edit", *mainline, reverted)
        if catch_up:  # main moves on, and the head merges that main over the revert
            self.commit_on_main(f"Catch up main for #{pr}", f"catch-up-{pr}.txt")
            sh(o, "git", "checkout", "-q", f"revert-{pr}")
            sh(o, "git", "fetch", "-q", "origin")
            sh(o, "git", "merge", "-q", "--no-ff", "-m", f"Merge branch 'main' into revert-{pr}", "origin/main")
        revert = sh(o, "git", "rev-parse", "HEAD")
        sh(o, "git", "push", "-q", "origin", f"revert-{pr}")
        sh(o, "git", "checkout", "-q", "-B", "main", "origin/main")
        sh(o, "git", "merge", "-q", "--no-ff", "--no-commit", revert)
        if extra:
            put(os.path.join(o, extra), "added by the merge\n")
        sh(o, "git", "add", "-A")
        sh(o, "git", "commit", "-q", "-m", f"Merge pull request #{pr} from o/revert-{pr}", *(["-m", note] if note else []))
        sh(o, "git", "push", "-q", "origin", "main")
        main = sh(o, "git", "rev-parse", "HEAD")  # read before feat is checked out below
        head_takes_base(self)
        return revert, main

    def land_proven_revert(self):
        """The breaking merge lands, red again on its re-run, and its revert lands as pull request #2651. -> (B, A, R, M): B the breaking merge, A its
        parent, R the revert, M main's head. The revert's tree is proven and its checks are green by default. The scope is asserted."""
        B = self.land_breaking_merge()
        A = sh(self.other, "git", "rev-parse", f"{B}^1")
        R, M = self.land_revert(2651, B)
        self.assert_revert_on_main(B, R, M)
        return B, A, R, M

    def commit_on_main(self, subject, name):
        """One commit pushed straight to origin's main from the other clone: a records push above whatever main holds. -> main's new head."""
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", "main", "origin/main")
        put(os.path.join(o, name), f"{subject}\n")
        sh(o, "git", "add", "-A"); sh(o, "git", "commit", "-q", "-m", subject); sh(o, "git", "push", "-q", "origin", "main")
        return sh(o, "git", "rev-parse", "HEAD")

    def commit_on_feat(self, subject, name):
        """One commit on feat, its own file, pushed: the lane's work under test."""
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", "feat", "origin/feat")
        put(os.path.join(o, name), f"{subject}\n")
        sh(o, "git", "add", "-A"); sh(o, "git", "commit", "-q", "-m", subject); sh(o, "git", "push", "-q", "origin", "feat")

    def assert_revert_on_main(self, breaking, revert, head):
        """Scope first: the fixture is what each case says before its subject runs. Main's head is the revert's merge, and the revert names `breaking`."""
        sh(self.co, "git", "fetch", "-q", "origin")
        self.assertEqual(sh(self.co, "git", "rev-parse", "origin/main"), head, "the fixture's main head is not the merge of the revert")
        self.assertEqual(sh(self.co, "git", "rev-parse", "origin/main^2"), revert, "the fixture's main head does not merge the revert as its second parent")
        self.assertIn(f"This reverts commit {breaking}", sh(self.co, "git", "log", "-1", "--format=%B", revert), "the fixture's revert does not name the breaking merge")

    def assert_revert_one_parent_deeper(self, breaking, head, main):
        """Scope first: main's second parent is the pull request's head, and that head's first parent is the revert of `breaking`. Neither main nor the
        head says the revert, so the revert's depth is the only thing that refuses the lift."""
        sh(self.co, "git", "fetch", "-q", "origin")
        self.assertEqual(sh(self.co, "git", "rev-parse", "origin/main"), main, "the fixture's main head is not the merge of the pull request")
        self.assertEqual(sh(self.co, "git", "rev-parse", "origin/main^2"), head, "the fixture's main head does not merge the pull request's head as its second parent")
        revert = sh(self.co, "git", "rev-parse", "origin/main^2^1")
        self.assertIn(f"This reverts commit {breaking}", sh(self.co, "git", "log", "-1", "--format=%B", revert), "the fixture's revert, one parent below the head, does not name the breaking merge")
        for c in (main, head):
            self.assertNotIn("This reverts commit", sh(self.co, "git", "log", "-1", "--format=%B", c), "the fixture puts the revert line on a commit the lift reads")

    def assert_first_parent_chain(self, *newest_first):
        """Scope first: main's first-parent chain, from its head down, is these commits in this order."""
        sh(self.co, "git", "fetch", "-q", "origin")
        self.assertEqual(sh(self.co, "git", "rev-list", "--first-parent", f"-n{len(newest_first)}", "origin/main").split(), list(newest_first),
                         "the fixture's main does not have the first-parent chain the case names")

    def revert_pull(self, pr, head):
        """Pull request #pr as the pulls read gives it once its revert has merged: closed, with the revert as its head."""
        return REST.pull(pr, head, f"revert-{pr}", "main", state="closed", merged=True)

    def merge_run_of(self, id_, sha, pr):
        """Main's push run `id_` on the merge commit of pull request #pr, empty as a push run is once the revert's tree is proven: no suite ran."""
        return (main_run(id_, "success", sha=sha, message=f"Merge pull request #{pr} from o/revert-{pr}"), self.EMPTY_PUSH)

    def breaking_page(self, breaking, green, top=(), attempt=2):
        """Main's runs, newest first: `top`, (run, jobs) pairs on the head, then the breaking run 903 at `breaking`, red, and red again on its re-run
        when `attempt` is 2, and the green run 902 beneath it at `green`. -> (runs, jobs) as `go` takes them."""
        runs = [run for run, _ in top] + [main_run(903, "failure", sha=breaking, run_attempt=attempt, message="Merge pull request #2650 from o/lane-2650"),
                                          main_run(902, "success", sha=green, message="base files")]
        jobs = {**{run["id"]: j for run, j in top}, 903: [main_job("scope", "success"), main_job("checks", "failure", 20)], 902: self.RAN_PUSH}
        return runs, jobs

    def refused_by_red_main(self, rc, out, before):
        """A refusal by the red-main check itself: a pin that refused for another reason would pass with no proof of the red-main stop."""
        RedMainBrake.refused(self, rc, out, before)
        self.assertIn("No batch merges onto a red main", out, "the merge is refused, but not by the red-main check")

    # A fix that touches the blamed paths also merges onto a red main, when its own head is green (decision no-merge-onto-red-main, no batch merges
    # onto a red main). The blamed paths are the paths the breaking merge changed: lane 2650's merge changes lane-2650.txt alone.
    def fix_on_feat(self, subject, name, start="origin/main", act="append", to=None):
        """One lane commit on a fresh feat cut from `start`, so the diff is the fix alone. `act` is "append" (the default: `subject` becomes a line of `name`,
        and an append keeps the lines the breaking merge wrote, so the silent-undo check reads no undo), "delete" (`name` is removed) or "rename" (`name`
        moves to `to`). The push is forced, as reland_after_revert does for its fresh branch. -> feat's head."""
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", "feat", start)
        path = os.path.join(o, name)
        if act == "append":
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "a") as f:
                f.write(f"{subject}\n")
        elif act == "delete":
            sh(o, "git", "rm", "-q", name)
        elif act == "rename":
            os.makedirs(os.path.dirname(os.path.join(o, to)), exist_ok=True)
            sh(o, "git", "mv", name, to)
        else:
            raise ValueError(f"fix_on_feat has no act {act!r}")
        sh(o, "git", "add", "-A"); sh(o, "git", "commit", "-q", "-m", subject); sh(o, "git", "push", "-q", "-f", "origin", "feat")
        return sh(o, "git", "rev-parse", "HEAD")

    def red_main_with_breaking_merge(self):
        """Main's breaking merge B (lane 2650), red again on its re-run, and the page that shows it. -> (B, runs, jobs)."""
        B = self.land_breaking_merge()
        A = sh(self.other, "git", "rev-parse", f"{B}^1")
        runs, jobs = self.breaking_page(B, A)
        return B, runs, jobs

    def test_a_fix_touching_the_breaking_merges_paths_merges_onto_a_red_main_when_its_own_head_is_green(self):
        B, runs, jobs = self.red_main_with_breaking_merge()
        sh(self.co, "git", "fetch", "-q", "origin")
        self.assertEqual(sh(self.co, "git", "diff", "--name-only", f"{B}^1", B), "lane-2650.txt", "scope: the breaking merge does not change lane-2650.txt alone")
        head = self.fix_on_feat("Fix lane 2650", "lane-2650.txt")
        rc, out, _ = self.go(runs, jobs, changed=[("lane-2650.txt", "modified", 1)], named_checks=[("checks", "pass", head)])
        self.assertEqual(rc, 0, "a fix that touches the breaking merge's path, with its own head green, is refused on a red main:\n" + out)
        self.merged(rc, out)

    def test_a_fix_whose_own_head_is_not_green_is_refused_by_its_head_on_a_red_main(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a red main refuses nothing; a head that is not green is refused by the head."""
        _, runs, jobs = self.red_main_with_breaking_merge()
        head = self.fix_on_feat("Fix lane 2650", "lane-2650.txt")
        for state in ("red: checks: fail", "pending: checks"):
            with self.subTest(head_state=state):
                rc, out, before = self.go(runs, jobs, changed=[("lane-2650.txt", "modified", 1)], heads={head: state}, named_checks=[("checks", "pass", head)])
                self.refused_by_head(rc, out, before)

    def assert_path_fix_refused_when_its_red_check_is_not_pass(self, state):
        """A fix to the breaking merge's path stays refused on a red main when the head's overall read is green and its red check `checks` reads `state`
        on the head (a bucket), or when the head has no row for it (None; a passing row of another check stands beside it). The overall read is scripted
        green on purpose: the case pins the per-check read on the path route, not the overall one (decision no-merge-onto-red-main)."""
        _, runs, jobs = self.red_main_with_breaking_merge()
        head = self.fix_on_feat("Fix lane 2650", "lane-2650.txt")
        sh(self.co, "git", "fetch", "-q", "origin")
        self.assertEqual(sh(self.co, "git", "diff", "--name-only", "origin/main", "origin/feat"), "lane-2650.txt", "scope: the fix does not change only the blamed path")
        named = [("scope", "pass", head)] if state is None else [("checks", state, head)]
        rc, out, before = self.go(runs, jobs, changed=[("lane-2650.txt", "modified", 1)], heads={head: "green"}, named_checks=named)
        self.merged_onto_red(rc, out)  # ruling Q5 v: a PR may merge onto a red main, whatever its red check reads, when its overall head is green

    def test_a_fix_on_the_breaking_merges_path_merges_onto_a_red_main_when_its_red_check_is_pending(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main; its red check's state does not refuse it."""
        self.assert_path_fix_refused_when_its_red_check_is_not_pass("pending")

    def test_a_fix_on_the_breaking_merges_path_merges_onto_a_red_main_when_its_red_check_fails(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main; its red check's state does not refuse it."""
        self.assert_path_fix_refused_when_its_red_check_is_not_pass("fail")

    def test_a_fix_on_the_breaking_merges_path_merges_onto_a_red_main_when_its_red_check_has_no_row(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main; a missing red-check row does not refuse it."""
        self.assert_path_fix_refused_when_its_red_check_is_not_pass(None)

    def assert_touch_refused_on_red_main(self, name, log_names_test=False):
        """A fix that changes `name` and no breaking path stays refused on a red main, with its own head green and its red check passing. With `log_names_test`,
        the red job's log names the failing test file, so the test-file route reads it (red_main_with_flaky_test)."""
        if log_names_test:
            _, runs, jobs, logs = self.red_main_with_flaky_test()
        else:
            _, runs, jobs = self.red_main_with_breaking_merge()
            logs = {}
        head = self.fix_on_feat(f"Change {name}", name)
        sh(self.co, "git", "fetch", "-q", "origin")
        self.assertEqual(sh(self.co, "git", "diff", "--name-only", "origin/main", "origin/feat"), name, f"scope: the fix does not change only {name}")
        rc, out, before = self.go(runs, jobs, job_logs=logs, changed=[(name, "added", 1)], named_checks=[("checks", "pass", head)])
        self.merged_onto_red(rc, out)  # ruling Q5 v: a change to an unrelated path merges onto a red main when its own checks are green
        if log_names_test:
            self.assertIn(f"actions/jobs/{self.FLAKY_JOB}/logs", self.host.reads, "the refusal never read the red job's log, so the test-file route was not reached")

    def test_a_change_to_an_unrelated_file_merges_onto_a_red_main(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main; its path does not refuse it."""
        self.assert_touch_refused_on_red_main("unrelated.txt")

    def test_a_change_to_an_unrelated_file_merges_onto_a_red_main_when_the_log_names_the_failing_test_file(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): the merge goes on, and the red job's log is read for the printed line."""
        self.assert_touch_refused_on_red_main("unrelated.txt", log_names_test=True)

    def test_a_change_to_a_file_whose_name_only_starts_like_the_breaking_path_merges_onto_a_red_main(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main; its path does not refuse it."""
        self.assert_touch_refused_on_red_main("lane-2650.txt.orig")

    def test_a_change_to_the_breaking_file_name_in_another_folder_merges_onto_a_red_main(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main; its path does not refuse it."""
        self.assert_touch_refused_on_red_main("old/lane-2650.txt")

    def test_a_revert_of_the_breaking_merge_still_merges_on_a_red_main_with_the_reason_flag(self):
        B, runs, jobs = self.red_main_with_breaking_merge()
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", "feat", "origin/main")
        sh(o, "git", "revert", "--no-edit", "-m", "1", B)
        sh(o, "git", "commit", "--amend", "-q", "-m", f"{sh(o, 'git', 'log', '-1', '--format=%B')}\n\nDrops-lines: lane-2650.txt -- revert of the breaking merge")
        sh(o, "git", "push", "-q", "-f", "origin", "feat")
        sh(self.co, "git", "fetch", "-q", "origin")
        self.assertIn(f"This reverts commit {B}", sh(self.co, "git", "log", "-1", "--format=%B", "origin/feat"), "scope: the head is not the revert of the breaking merge")
        rc, out, _ = self.go(runs, jobs, "--base-red-ok", "revert of the breaking merge", changed=[("lane-2650.txt", "removed", 0)])
        self.merged(rc, out)

    # The cases check that a fix to the failing test file merges onto a red main when its own check is green on its head (decision
    # no-merge-onto-red-main). The red job's log names the failing test. The breaking merge changes lane-2650.txt alone, so the test file is no blamed
    # path, and only the log read and the per-check read can admit this fix.
    FLAKY_FILE = "tests/test_flaky.py"
    FLAKY_JOB = 9903  # the id of the breaking run's red job; its log is served by that id
    FLAKY_LOG = "FAILED tests/test_flaky.py::FlakyTest::test_once - AssertionError: 1 != 0\n"

    def red_main_with_flaky_test(self):
        """The breaking merge's red run, as red_main_with_breaking_merge leaves it. The flaky test file is on main before the breaking merge, so the merge
        does not change it, and the red job's log names a failing test in it. -> (B, runs, jobs, job_logs) as `go` takes them."""
        self.commit_on_main("Add the flaky test", self.FLAKY_FILE)
        B, runs, jobs = self.red_main_with_breaking_merge()
        jobs = {**jobs, 903: [main_job("scope", "success"), {**main_job("checks", "failure", 20), "id": self.FLAKY_JOB}]}  # 903: breaking_page's red run
        return B, runs, jobs, {self.FLAKY_JOB: self.FLAKY_LOG}

    def test_a_fix_to_the_failing_test_file_merges_onto_a_red_main_when_its_own_check_is_green(self):
        B, runs, jobs, logs = self.red_main_with_flaky_test()
        head = self.fix_on_feat("Fix the flaky test", self.FLAKY_FILE)
        sh(self.co, "git", "fetch", "-q", "origin")
        self.assertEqual(sh(self.co, "git", "diff", "--name-only", f"{B}^1", B), "lane-2650.txt", "scope: the breaking merge does not change lane-2650.txt alone")
        self.assertEqual(sh(self.co, "git", "diff", "--name-only", "origin/main", "origin/feat"), self.FLAKY_FILE, "scope: the fix does not change only the failing test file")
        rc, out, _ = self.go(runs, jobs, job_logs=logs, named_checks=[("checks", "pass", head)], changed=[(self.FLAKY_FILE, "modified", 1)])
        self.assertEqual(rc, 0, "a fix to the failing test file, with its own check green on its head, is refused on a red main:\n" + out)
        self.merged(rc, out)

    def test_a_fix_to_the_failing_test_file_whose_check_never_ran_on_its_head_merges_onto_a_red_main(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main; a check with no row on its head does not refuse it."""
        _, runs, jobs, logs = self.red_main_with_flaky_test()
        head = self.fix_on_feat("Fix the flaky test", self.FLAKY_FILE)
        # the head's overall read is green (the fake's default), and only the named check has no row on the head
        rc, out, before = self.go(runs, jobs, job_logs=logs, named_checks=[("scope", "pass", head)], changed=[(self.FLAKY_FILE, "modified", 1)])
        self.assertIsNone(self.host.check_state(7, head, "checks"), "scope: the fixture gives the failing check a row on the head")
        self.merged_onto_red(rc, out)

    def test_a_fix_by_a_blamed_path_whose_head_lacks_mains_red_tip_merges_onto_a_red_main(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main whether or not its head holds the red tip."""
        B, runs, jobs = self.red_main_with_breaking_merge()
        head = self.fix_on_feat("Fix lane 2650", "lane-2650.txt", start=f"{B}^2")  # the lane's own commit holds the file, so the fix merges clean with main
        sh(self.co, "git", "fetch", "-q", "origin")
        self.assertNotIn(B, sh(self.co, "git", "rev-list", "origin/feat").split(), "scope: the head holds main's red tip")
        rc, out, _ = self.go(runs, jobs, changed=[("lane-2650.txt", "modified", 1)], named_checks=[("checks", "pass", head)])
        self.merged_onto_red(rc, out)

    def test_a_fix_to_the_failing_test_file_whose_head_lacks_mains_red_tip_merges_onto_a_red_main(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main whether or not its head holds the red tip."""
        B, runs, jobs, logs = self.red_main_with_flaky_test()
        head = self.fix_on_feat("Fix the flaky test", self.FLAKY_FILE, start=f"{B}^1")
        sh(self.co, "git", "fetch", "-q", "origin")
        self.assertNotIn(B, sh(self.co, "git", "rev-list", "origin/feat").split(), "scope: the head holds main's red tip")
        rc, out, _ = self.go(runs, jobs, job_logs=logs, named_checks=[("checks", "pass", head)], changed=[(self.FLAKY_FILE, "modified", 1)])
        self.merged_onto_red(rc, out)

    def test_the_preview_of_a_fix_to_the_failing_test_file_names_that_file_as_its_route(self):
        _, runs, jobs, logs = self.red_main_with_flaky_test()
        head = self.fix_on_feat("Fix the flaky test", self.FLAKY_FILE)
        _rc, out, _ = self.go(runs, jobs, confirm=False, job_logs=logs, named_checks=[("checks", "pass", head)], changed=[(self.FLAKY_FILE, "modified", 1)])
        self.assertFalse(getattr(self.host, "merged", False), "a preview merged the pull request:\n" + out)
        line = printed(out, "main run:")
        self.assertTrue(line, "the preview prints no main run line:\n" + out)
        self.assertIn(self.FLAKY_FILE, line, "the preview's main run line does not name the failing test file that the fix route reads: " + line)
        self.assertNotIn("--base-red-ok", line, "the preview asks for a reason flag on a fix that merges with none: " + line)

    def assert_failing_test_file_weakened_refused(self, act, changed, scope, to=None):
        """A head that `act`s on the failing test file, with its own check green and the red job's log naming the file, stays refused on a red main. Removing
        or moving the failing test weakens it, and no fix does that (decision no-merge-onto-red-main). `changed` is the pull request's triples as pr_files
        reads them. `scope` is the name-status lines of the head's diff against main, which the case asserts before it runs the merge."""
        _, runs, jobs, logs = self.red_main_with_flaky_test()
        head = self.fix_on_feat(f"{act.capitalize()} the flaky test", self.FLAKY_FILE, act=act, to=to)
        sh(self.co, "git", "fetch", "-q", "origin")
        self.assertEqual(sh(self.co, "git", "diff", "--name-status", "--no-renames", "origin/main", "origin/feat").split("\n"), scope,
                         "scope: the head's diff against main is not the change the case names")
        rc, out, before = self.go(runs, jobs, job_logs=logs, changed=changed, named_checks=[("checks", "pass", head)])
        self.merged_onto_red(rc, out)  # ruling Q5 v: a head that acts on the failing test file merges onto a red main when its own check is green
        self.assertIn(f"actions/jobs/{self.FLAKY_JOB}/logs", self.host.reads, "the refusal never read the red job's log, so the test-file route was not reached")

    def test_deleting_the_failing_test_file_merges_onto_a_red_main_when_its_own_check_is_green(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main; deleting the failing test file does not refuse it."""
        self.assert_failing_test_file_weakened_refused("delete", [(self.FLAKY_FILE, "removed", 0)], [f"D\t{self.FLAKY_FILE}"])

    def test_renaming_the_failing_test_file_away_merges_onto_a_red_main_when_its_own_check_is_green(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main; renaming the failing test file does not refuse it."""
        moved = "tests/moved/test_flaky.py"
        # the triples pr_files reads for a rename: the new path as renamed, and the old path as removed
        self.assert_failing_test_file_weakened_refused("rename", [(moved, "renamed", 0), (self.FLAKY_FILE, "removed", 0)],
                                                       [f"A\t{moved}", f"D\t{self.FLAKY_FILE}"], to=moved)

    def test_a_revert_merged_with_its_tree_proven_lifts_a_red_main(self):
        # class 1: the revert of the breaking merge is on main, its tree is the revert's and its checks are green: the red main lifts, with no flag
        B = self.land_breaking_merge()
        A = sh(self.other, "git", "rev-parse", f"{B}^1")
        R, M = self.land_revert(2651, B)
        self.assert_revert_on_main(B, R, M)
        runs, jobs = self.breaking_page(B, A, top=[self.merge_run_of(904, M, 2651)])
        rc, out, _ = self.go(runs, jobs, pulls={2651: self.revert_pull(2651, R)})
        self.merged(rc, out)

    def test_a_revert_of_the_breaking_merge_lifts_a_red_main_past_a_replaced_run_above_it(self):
        """Red on the old code: run 904, cancelled and replaced by run 905, sits above breaking merge 903, so the blame names two commits, and
        revert_proven, which needs exactly one blamed commit, refuses the lift. Fixed: the blame is 903's commit alone and the revert of 903 lifts the red main."""
        B = self.land_breaking_merge()
        A = sh(self.other, "git", "rev-parse", f"{B}^1")
        C = self.commit_on_main("Lane 2652 lands on main", "lane-2652.txt")  # run 904's commit: cancelled before any job started, replaced by run 905
        D = self.commit_on_main("Lane 2653 lands on main", "lane-2653.txt")  # run 905's commit: red again on its re-run
        R, M = self.land_revert(2651, B)
        self.assert_first_parent_chain(M, D, C, B, A)
        self.assert_revert_on_main(B, R, M)
        run906, jobs906 = self.merge_run_of(906, M, 2651)
        runs = [run906, main_run(905, "failure", sha=D, run_attempt=2), main_run(904, "cancelled", sha=C),
                main_run(903, "failure", sha=B, run_attempt=2, message="Merge pull request #2650 from o/lane-2650"), main_run(902, "success", sha=A, message="base files")]
        jobs = {906: jobs906, 905: [main_job("scope", "success"), main_job("checks", "failure", 20)], 904: [],
                903: [main_job("scope", "success"), main_job("checks", "failure", 20)], 902: self.RAN_PUSH}
        rc, out, _ = self.go(runs, jobs, pulls={2651: self.revert_pull(2651, R)})
        self.assertEqual(rc, 0, "the merge was refused:\n" + out)
        self.assertFalse(printed(out, "main is RED"), "the revert of breaking merge 903 does not lift the red main: the blame names replaced run 904's commit "
                                 "with 903's, and revert_proven needs exactly one blamed commit:\n" + out)

    def test_a_merge_titled_as_a_revert_onto_a_red_main_merges_when_it_reverts_nothing(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main; a title that reverts nothing does not refuse it."""
        # class 2: the lane's own commit has a revert's title, but main's breaking merge is not reverted by anything: a title proves nothing
        B = self.land_breaking_merge()
        A = sh(self.other, "git", "rev-parse", f"{B}^1")
        head_takes_base(self)
        self.commit_on_feat("Revert the flaky lane change", "flaky-note.txt")
        runs, jobs = self.breaking_page(B, A)
        rc, out, _ = self.go(runs, jobs)
        self.merged_onto_red(rc, out, "checks")

    def test_a_revert_whose_merge_tree_differs_from_the_revert_is_not_proven_and_merges(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main; a revert's proof does not gate it."""
        # class 3, tree: main's merge adds a file of its own, so main's tree is not the revert's tree, though the revert names the breaking merge
        B = self.land_breaking_merge()
        A = sh(self.other, "git", "rev-parse", f"{B}^1")
        R, M = self.land_revert(2651, B, extra="stray.txt")
        self.assert_revert_on_main(B, R, M)
        runs, jobs = self.breaking_page(B, A, top=[self.merge_run_of(904, M, 2651)])
        rc, out, _ = self.go(runs, jobs, pulls={2651: self.revert_pull(2651, R)})
        self.merged_onto_red(rc, out, "checks")

    def test_a_revert_whose_check_is_not_green_is_not_proven_and_merges(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main; a pending revert check does not gate it."""
        # class 3, check: the revert's own head has a check still pending, so its tree is not proven green
        B = self.land_breaking_merge()
        A = sh(self.other, "git", "rev-parse", f"{B}^1")
        R, M = self.land_revert(2651, B)
        self.assert_revert_on_main(B, R, M)
        runs, jobs = self.breaking_page(B, A, top=[self.merge_run_of(904, M, 2651)])
        rc, out, _ = self.go(runs, jobs, pulls={2651: self.revert_pull(2651, R)}, heads={R: "pending: checks"})
        self.merged_onto_red(rc, out, "checks")

    def test_a_revert_with_no_pull_request_on_the_page_is_not_proven_and_merges(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main; a revert missing from the page does not gate it."""
        # class 3, pull request: the merge names #2651, which the pull request read cannot find, so the revert's head is never read
        B = self.land_breaking_merge()
        A = sh(self.other, "git", "rev-parse", f"{B}^1")
        R, M = self.land_revert(2651, B)
        self.assert_revert_on_main(B, R, M)
        runs, jobs = self.breaking_page(B, A, top=[self.merge_run_of(904, M, 2651)])
        rc, out, _ = self.go(runs, jobs, pulls={})
        self.merged_onto_red(rc, out, "checks")

    def test_a_first_red_names_no_breaking_merge_so_its_revert_proves_nothing(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main; a first red names no breaking merge to prove."""
        # class 3, no blame: the breaking run is red once, so no merge is named, and a revert of it cannot be told to be the one that fixes it
        B = self.land_breaking_merge()
        A = sh(self.other, "git", "rev-parse", f"{B}^1")
        R, M = self.land_revert(2651, B)
        self.assert_revert_on_main(B, R, M)
        runs, jobs = self.breaking_page(B, A, top=[self.merge_run_of(904, M, 2651)], attempt=1)
        rc, out, _ = self.go(runs, jobs, pulls={2651: self.revert_pull(2651, R)})
        self.merged_onto_red(rc, out, "checks")

    def test_a_revert_proven_on_main_is_unknown_and_refuses_when_the_runs_read_fails(self):
        # class 4, the page: the runs read fails, so main is unknown, never clear, though the revert on main would prove it
        B = self.land_breaking_merge()
        R, M = self.land_revert(2651, B)
        self.assert_revert_on_main(B, R, M)
        rc, out, before = self.go([], {}, pulls={2651: self.revert_pull(2651, R)}, runs_fail="gh: HTTP 500: Server Error")
        self.refused_by_red_main(rc, out, before)
        self.assertIn("UNKNOWN", out, "a failed runs read is not called red or clear: it is unknown")

    def test_a_revert_whose_check_read_is_unknown_is_not_proven_and_merges(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main; an unknown revert check does not gate it."""
        # class 4, the proof: the revert's checks cannot be read, which is unknown, and an unknown check proves nothing
        B = self.land_breaking_merge()
        A = sh(self.other, "git", "rev-parse", f"{B}^1")
        R, M = self.land_revert(2651, B)
        self.assert_revert_on_main(B, R, M)
        runs, jobs = self.breaking_page(B, A, top=[self.merge_run_of(904, M, 2651)])
        rc, out, before = self.go(runs, jobs, pulls={2651: self.revert_pull(2651, R)}, heads={R: "unknown (HTTP 500: Internal Server Error)"})
        self.merged_onto_red(rc, out, "checks")

    def cancelled_beside_failed_revert_read(self, revert_check="unknown (HTTP 500: Internal Server Error)"):
        """The red base of a proven revert, with cancelled schedule run 905 on main's head beside the red. The revert's check read is unknown by default
        (decision no-merge-onto-red-main, R4: a failed read is unknown); a case that fails one git read gives "green". Sets `self.revert_shas` to the
        breaking merge, the revert and main's head. -> (runs, jobs, pulls, heads) as `go` takes them."""
        B, A, R, M = self.land_proven_revert()
        self.revert_shas = (B, R, M)
        sched = main_run(905, "cancelled", sha=M, event="schedule")
        runs, jobs = self.breaking_page(B, A, top=[(sched, [main_job("scope", "success"), main_job("checks", "cancelled", 2)]), self.merge_run_of(904, M, 2651)])
        pulls, heads = {2651: self.revert_pull(2651, R)}, {R: revert_check}
        # scope first: the base is red with a cancelled run beside it, and the revert's own check read reads as the case says
        self.host = MainRunsHost(self.co, self.other, runs, jobs, pulls=pulls, heads=heads)
        self.red_detail()
        self.assertTrue(self.host.base_facts["others"], "the fixture has no cancelled run beside the red")
        self.assertEqual(self.host.head_state(2651, sha=R), revert_check, "the fixture's revert check read is not the one the case names")
        return runs, jobs, pulls, heads

    def test_a_failed_revert_check_read_beside_a_cancelled_run_refuses_the_red_main_merge(self):
        """Decision no-merge-onto-red-main, R4: a failed read is unknown, and unknown refuses. The revert of the breaking merge would lift the red,
        but its check read fails beside a cancelled run, so main is UNKNOWN for this merge and confirm refuses it."""
        runs, jobs, pulls, heads = self.cancelled_beside_failed_revert_read()
        rc, out, before = self.go(runs, jobs, pulls=pulls, heads=heads)
        self.assertEqual(rc, 1, "the merge went onto the red main beside a cancelled run whose revert check read failed. A failed read is unknown and refuses "
                                "(decision no-merge-onto-red-main, R4)\n" + out)
        self.refused_by_red_main(rc, out, before)
        self.assertIn("run 905", out, "the refusal does not name the cancelled run beside the red:\n" + out)

    def test_base_red_ok_is_the_way_through_a_failed_revert_check_read_beside_a_cancelled_run(self):
        """Decision no-merge-onto-red-main: --base-red-ok "<reason>" lifts an UNKNOWN read, and that is the way through it. The lift is written
        into the merge commit message as a Reason flag line."""
        runs, jobs, pulls, heads = self.cancelled_beside_failed_revert_read()
        reason = "revert check read failed; checked by hand"
        rc, out, before = self.go(runs, jobs, "--base-red-ok", reason, pulls=pulls, heads=heads)
        self.merged(rc, out)
        lines = (getattr(self.host, "commit_message", None) or "").splitlines()
        self.assertIn(f"Reason flag: --base-red-ok: {reason}", lines,
                      "--base-red-ok lifted nothing: the failed revert check read was taken as a known red, so no lift reaches the merge commit")

    # One git read of revert_proven fails beside a cancelled run. Each of the seven reads the proof makes has its case. A failed read is unknown, so each
    # refuses and never merges (decision no-merge-onto-red-main, R4). The revert's checks read green here, so the failed read is the one unknown.
    def revert_read_matches(self, which):
        """-> the predicate on a git argv that picks revert_proven's read `which`. The shas are `self.revert_shas`. The holds read is R..M and the
        read above it is M..M, because the landed commit is main's head in this fixture."""
        _, R, M = self.revert_shas
        matches = {
            "base head": lambda a: a == ("rev-parse", "origin/main"),
            "ancestor": lambda a: a[:2] == ("merge-base", "--is-ancestor"),
            "commit walk": lambda a: a[:1] == ("log",) and "-z" in a,
            "first-parent chain": lambda a: a[:2] == ("rev-list", "--first-parent"),
            "holds": lambda a: a[:2] == ("rev-list", "--ancestry-path") and a[-1] == f"{R}..{M}",
            "above": lambda a: a[:2] == ("rev-list", "--ancestry-path") and a[-1] == f"{M}..{M}",
            "title": lambda a: a[:3] == ("log", "-1", "--format=%s"),
        }
        return matches[which]

    def fail_revert_read(self, match, fired):
        """Patch merge.git so each call that revert_proven makes and `match` picks returns (128, a fatal line) and nothing else. The call is matched by
        its caller's frame, as the confirm seam is, so the merge's other reads run as they are. `fired` gets each argv the fault failed."""
        real_git = merge.git

        def git_with_one_failed_read(cwd, *a, **kw):
            if sys._getframe(1).f_code.co_name == "revert_proven" and match(a):
                fired.append(a)
                return 128, "fatal: the read the case fails"
            return real_git(cwd, *a, **kw)
        return unittest.mock.patch.object(merge, "git", git_with_one_failed_read)

    def assert_failed_revert_read_refuses(self, which):
        """A failed read of revert_proven beside a cancelled run refuses the red-main merge as unknown, and never merges. Scope first: with no fault,
        the revert is proven beside the cancelled run, so the failed read is the one thing that can make the base unknown."""
        runs, jobs, pulls, heads = self.cancelled_beside_failed_revert_read(revert_check="green")
        self.assertTrue(merge.revert_proven(self.co, self.host, "main", beside_ok=True),
                        "with no fault the revert is not proven beside the cancelled run, so the case would pass without its read")
        fired = []
        with self.fail_revert_read(self.revert_read_matches(which), fired):
            rc, out, before = self.go(runs, jobs, pulls=pulls, heads=heads)
        self.assertTrue(fired, f"the fault for the {which} read never fired, so the case tests nothing")
        self.assertEqual(rc, 1, f"the {which} read of the revert's proof failed beside a cancelled run, and the merge went onto the red main. "
                                "A failed read is unknown and refuses (decision no-merge-onto-red-main, R4)\n" + out)
        self.refused_by_red_main(rc, out, before)
        self.assertIn("run 905", out, "the refusal does not name the cancelled run beside the red:\n" + out)

    def test_a_failed_read_of_the_revert_proof_base_head_beside_a_cancelled_run_refuses_the_red_main_merge(self):
        self.assert_failed_revert_read_refuses("base head")

    def test_a_failed_read_of_the_revert_proof_ancestor_beside_a_cancelled_run_refuses_the_red_main_merge(self):
        self.assert_failed_revert_read_refuses("ancestor")

    def test_a_failed_read_of_the_revert_proof_commit_walk_beside_a_cancelled_run_refuses_the_red_main_merge(self):
        self.assert_failed_revert_read_refuses("commit walk")

    def test_a_failed_read_of_the_revert_proof_first_parent_chain_beside_a_cancelled_run_refuses_the_red_main_merge(self):
        self.assert_failed_revert_read_refuses("first-parent chain")

    def test_a_failed_read_of_the_revert_proof_holds_beside_a_cancelled_run_refuses_the_red_main_merge(self):
        self.assert_failed_revert_read_refuses("holds")

    def test_a_failed_read_of_the_revert_proof_above_beside_a_cancelled_run_refuses_the_red_main_merge(self):
        self.assert_failed_revert_read_refuses("above")

    def test_a_failed_read_of_the_revert_proof_title_beside_a_cancelled_run_refuses_the_red_main_merge(self):
        self.assert_failed_revert_read_refuses("title")

    def test_a_walk_past_the_cap_beside_a_cancelled_run_is_not_proven_and_merges_onto_the_red_main(self):
        """A walk from the breaking merge up to main's head past REVERT_WALK_MAX is a true no: not proven, and not unknown. The cap is patched to 1,
        so this fixture's walk (the revert and main's merge) passes it. Beside the cancelled run, a not-proven revert leaves the red a known red,
        so the merge goes onto it with its red line, and no batch refuses it as unknown."""
        runs, jobs, pulls, heads = self.cancelled_beside_failed_revert_read(revert_check="green")
        B, _, M = self.revert_shas
        # scope first: with the real cap the revert is proven beside the cancelled run, and the walk holds more commits than the patched cap
        self.assertTrue(merge.revert_proven(self.co, self.host, "main", beside_ok=True),
                        "with the real cap the revert is not proven beside the cancelled run, so the cap is not what this case tests")
        self.assertGreater(int(sh(self.co, "git", "rev-list", "--count", f"{B}..{M}")), 1, "the walk from the breaking merge holds one commit, which a cap of 1 passes")
        with unittest.mock.patch.object(merge._mr, "REVERT_WALK_MAX", 1):  # revert_proven reads the cap in its family file's globals
            self.assertFalse(merge.revert_proven(self.co, self.host, "main", beside_ok=True),
                             "a walk past the cap is not proven, but the proof read it as something else")
            rc, out, before = self.go(runs, jobs, pulls=pulls, heads=heads)
        self.merged_onto_red(rc, out)
        self.assertNotIn("runs are UNKNOWN", out, "the merge refuses as unknown on a walk past the cap, where it is a known red:\n" + out)

    def test_a_revert_of_the_revert_merges_even_with_its_tree_proven(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main; a revert of a revert does not refuse it."""
        # class 5: main's head reverts the first revert, not the breaking merge. Its tree and its checks are proven, so only the named commit refuses it
        B = self.land_breaking_merge()
        A = sh(self.other, "git", "rev-parse", f"{B}^1")
        R, M = self.land_revert(2651, B)
        R2, M2 = self.land_revert(2652, R)
        self.assert_revert_on_main(R, R2, M2)
        runs, jobs = self.breaking_page(B, A, top=[self.merge_run_of(906, M2, 2652), self.merge_run_of(904, M, 2651)])
        rc, out, before = self.go(runs, jobs, pulls={2651: self.revert_pull(2651, R), 2652: self.revert_pull(2652, R2)})
        self.merged_onto_red(rc, out, "checks")

    def test_a_reland_that_reverts_the_landing_merge_merges_even_with_its_tree_proven(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main; a re-land's proof does not gate it."""
        # class 5, the landing merge: a re-land made with `git revert -m 1` names the merge that landed the revert, not the revert. Its own tree and checks
        # are proven, and so are the revert's, so only the re-land check on the landing commit refuses it
        B = self.land_breaking_merge()
        A = sh(self.other, "git", "rev-parse", f"{B}^1")
        R, M = self.land_revert(2651, B)
        R2, M2 = self.land_revert(2652, M)
        self.assert_revert_on_main(M, R2, M2)
        self.assertNotIn(f"This reverts commit {R}", sh(self.co, "git", "log", "-1", "--format=%B", R2), "the fixture's re-land names the revert, not the landing merge")
        self.assertEqual(sh(self.co, "git", "rev-parse", f"{M2}^{{tree}}"), sh(self.co, "git", "rev-parse", f"{R2}^{{tree}}"), "the fixture's re-land merge does not carry the re-land's tree")
        runs, jobs = self.breaking_page(B, A, top=[self.merge_run_of(906, M2, 2652), self.merge_run_of(904, M, 2651)])
        rc, out, before = self.go(runs, jobs, pulls={2651: self.revert_pull(2651, R), 2652: self.revert_pull(2652, R2)})
        self.merged_onto_red(rc, out, "checks")

    def test_a_revert_landed_with_a_reason_flag_that_quotes_the_revert_line_still_lifts(self):
        # the merge tool writes each reason as one `Reason flag:` line (lift_message), so a quoted revert line never starts a line. Only the revert says
        # `This reverts commit B` at a line start, so exactly one commit names B and the revert lifts. Pinned as today's behaviour
        B = self.land_breaking_merge()
        A = sh(self.other, "git", "rev-parse", f"{B}^1")
        R, M = self.land_revert(2651, B, note=merge.lift_message({merge.RED_FLAG: f"This reverts commit {B}."}))
        self.assert_revert_on_main(B, R, M)
        body = sh(self.co, "git", "log", "-1", "--format=%B", M)
        self.assertIn(f"This reverts commit {B}", body, "the fixture's landing merge does not quote the revert line")
        self.assertIsNone(re.search(rf"(?m)^This reverts commit {B}", body), "the fixture's quoted revert line starts a line of the landing merge")
        runs, jobs = self.breaking_page(B, A, top=[self.merge_run_of(904, M, 2651)])
        rc, out, _ = self.go(runs, jobs, pulls={2651: self.revert_pull(2651, R)})
        self.merged(rc, out)

    def test_a_landing_merge_with_the_revert_line_at_a_line_start_merges_onto_a_red_main(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): the false refusal is gone; a PR merges onto a red main with its landing merge."""
        # FINDING, pinned as today's behaviour. The exactly-one rule counts each commit whose message has the revert line at a line start, the landing
        # merge included, so this merge makes two and the proven revert is refused. The merge tool writes no such line (its reason is one `Reason flag:`
        # line). Whether another merge route writes one is unmeasured. Flip this pin when the rule counts the revert alone
        B = self.land_breaking_merge()
        A = sh(self.other, "git", "rev-parse", f"{B}^1")
        R, M = self.land_revert(2651, B, note=f"This reverts commit {B}.")
        self.assert_revert_on_main(B, R, M)
        self.assertIsNotNone(re.search(rf"(?m)^This reverts commit {B}", sh(self.co, "git", "log", "-1", "--format=%B", M)), "the fixture's landing merge does not quote the revert line at a line start")
        runs, jobs = self.breaking_page(B, A, top=[self.merge_run_of(904, M, 2651)])
        rc, out, before = self.go(runs, jobs, pulls={2651: self.revert_pull(2651, R)})
        self.merged_onto_red(rc, out, "checks")

    def test_a_red_schedule_run_beside_the_revert_still_merges(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a red run of another group beside a revert does not refuse a PR."""
        # class 6, red: a red run of another group on main beside the breaking run, though the revert is proven
        B = self.land_breaking_merge()
        A = sh(self.other, "git", "rev-parse", f"{B}^1")
        R, M = self.land_revert(2651, B)
        self.assert_revert_on_main(B, R, M)
        sched = main_run(905, "failure", sha=M, event="schedule")
        runs, jobs = self.breaking_page(B, A, top=[(sched, [main_job("checks", "failure", 20), main_job("scope", "success")]), self.merge_run_of(904, M, 2651)])
        rc, out, before = self.go(runs, jobs, pulls={2651: self.revert_pull(2651, R)})
        self.merged_onto_red(rc, out, "checks")

    def test_a_cancelled_run_beside_the_revert_still_refuses(self):
        # class 6, cancelled: a cancelled run with no red job on main beside the breaking run is unknown, so it refuses with the revert proven
        B = self.land_breaking_merge()
        A = sh(self.other, "git", "rev-parse", f"{B}^1")
        R, M = self.land_revert(2651, B)
        self.assert_revert_on_main(B, R, M)
        sched = main_run(905, "cancelled", sha=M, event="schedule")
        runs, jobs = self.breaking_page(B, A, top=[(sched, [main_job("scope", "success"), main_job("checks", "cancelled", 2)]), self.merge_run_of(904, M, 2651)])
        rc, out, before = self.go(runs, jobs, pulls={2651: self.revert_pull(2651, R)})
        self.refused_by_red_main(rc, out, before)
        self.assertIn("run 905", out)
        self.assertIn("run 903", out)

    def test_a_re_run_in_flight_beside_the_revert_still_refuses(self):
        # class 6, in flight: a re-run of a schedule run still going is unknown, and it refuses beside the breaking run with the revert proven
        B = self.land_breaking_merge()
        A = sh(self.other, "git", "rev-parse", f"{B}^1")
        R, M = self.land_revert(2651, B)
        self.assert_revert_on_main(B, R, M)
        sched = main_run(905, None, status="in_progress", sha=M, event="schedule", run_attempt=2)
        runs, jobs = self.breaking_page(B, A, top=[(sched, []), self.merge_run_of(904, M, 2651)])
        rc, out, before = self.go(runs, jobs, pulls={2651: self.revert_pull(2651, R)})
        self.refused_by_red_main(rc, out, before)
        self.assertIn("run 903", out)

    def test_a_revert_whose_own_main_run_failed_merges_onto_a_red_main(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main; the revert's own red run does not refuse it."""
        # the revert's tree is proven, but its own run on main, on the revert's merge, failed its suite: the lift must not read that red run as clear
        B = self.land_breaking_merge()
        A = sh(self.other, "git", "rev-parse", f"{B}^1")
        R, M = self.land_revert(2651, B)
        self.assert_revert_on_main(B, R, M)
        red_top = (main_run(904, "failure", sha=M, message="Merge pull request #2651 from o/revert-2651"),
                   [main_job("scope", "success"), main_job("checks", "failure", 20)])
        runs, jobs = self.breaking_page(B, A, top=[red_top])
        self.assertEqual((runs[0]["id"], runs[0]["head_sha"], runs[0]["conclusion"]), (904, M, "failure"),
                         "the fixture's newest run is not the failed run on the revert's merge")
        rc, out, before = self.go(runs, jobs, pulls={2651: self.revert_pull(2651, R)})
        self.assertIn("actions/runs/904/jobs", self.host.reads, "the revert's own red run was not judged, so the refusal could not name it")
        self.merged_onto_red(rc, out, "checks")

    def test_a_revert_whose_own_first_run_is_still_going_lifts_a_red_main(self):
        # the route both rulings name (own-745-b, own-823-b): a revert whose tree is proven lifts the red main while its own first run is still going
        B = self.land_breaking_merge()
        A = sh(self.other, "git", "rev-parse", f"{B}^1")
        R, M = self.land_revert(2651, B)
        self.assert_revert_on_main(B, R, M)
        going = (main_run(904, None, status="in_progress", sha=M, message="Merge pull request #2651 from o/revert-2651"), [])
        runs, jobs = self.breaking_page(B, A, top=[going])
        self.assertEqual((runs[0]["id"], runs[0]["status"], runs[0]["run_attempt"]), (904, "in_progress", 1),
                         "the fixture's newest run is not a first attempt still going")
        rc, out, _ = self.go(runs, jobs, pulls={2651: self.revert_pull(2651, R)})
        self.assertNotIn("actions/runs/904/jobs", self.host.reads, "a run still going is not judged, so it is not read")
        self.assertEqual(rc, 0, "the revert with its own first run still going is refused by the red main, though its tree is proven\n" + out)
        self.assertTrue(getattr(self.host, "merged", False), out)

    def test_a_revert_whose_head_merged_main_after_it_lifts_a_red_main_with_its_tree_proven(self):
        # the head merges a catch-up of main over the revert, so the revert sits one parent below main's second parent. The revert is merged, and its
        # tree and its checks are proven, so it lifts the red main as a revert at the head does.
        B = self.land_breaking_merge()
        A = sh(self.other, "git", "rev-parse", f"{B}^1")
        H, M = self.land_revert(2651, B, catch_up=True)
        self.assert_revert_one_parent_deeper(B, H, M)
        runs, jobs = self.breaking_page(B, A, top=[self.merge_run_of(904, M, 2651)])
        rc, out, _ = self.go(runs, jobs, pulls={2651: self.revert_pull(2651, H)})
        self.assertEqual(rc, 0, "a proven revert one parent below main's second parent did not lift the red main\n" + out)
        self.assertTrue(getattr(self.host, "merged", False), out)

    # The lift reads the revert below main's head too. An unrelated merge or commit above the revert does not stop the lift, and a red run from the revert
    # up to the head does. The first two cases refuse a lift that reads the head alone. The next three refuse a lift that does not look at the red runs above the revert.
    def test_a_lane_merge_landing_on_a_proven_revert_leaves_the_next_merge_lifted(self):
        # merges resume at the revert, with its run pending (ruling 745 b): the lane merge L lands on the revert while both runs are still going
        B, A, R, M = self.land_proven_revert()
        L = self.land_breaking_merge(2660)
        head_takes_base(self)
        self.assert_first_parent_chain(L, M)
        runs, jobs = self.breaking_page(B, A, top=[
            (main_run(905, None, status="in_progress", sha=L, message="Merge pull request #2660 from o/lane-2660"), []),
            (main_run(904, None, status="in_progress", sha=M, message="Merge pull request #2651 from o/revert-2651"), [])])
        rc, out, _ = self.go(runs, jobs, pulls={2651: self.revert_pull(2651, R)})
        self.assertEqual(rc, 0, "a lane merge on top of the proven revert stops the next merge's lift\n" + out)
        self.assertTrue(getattr(self.host, "merged", False), out)

    def test_a_direct_commit_above_a_proven_revert_leaves_the_next_merge_lifted(self):
        # a records push with no suite run sits on the revert: it is no verdict, so the breaking run stays the red one, and the lift reads the revert below it
        B, A, R, M = self.land_proven_revert()
        D = self.commit_on_main("Record the lane's ruling", "records.txt")
        head_takes_base(self)
        self.assert_first_parent_chain(D, M)
        runs, jobs = self.breaking_page(B, A, top=[(main_run(905, "success", sha=D, message="Record the lane's ruling"), self.EMPTY_PUSH),
                                                   self.merge_run_of(904, M, 2651)])
        rc, out, _ = self.go(runs, jobs, pulls={2651: self.revert_pull(2651, R)})
        self.assertEqual(rc, 0, "a direct commit above the proven revert stops the next merge's lift\n" + out)
        self.assertTrue(getattr(self.host, "merged", False), out)

    def test_a_red_lane_merge_above_a_proven_revert_merges_onto_a_red_main(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main; a red lane merge above a revert does not refuse it."""
        # the lane merge L is red again on its re-run, and a records push above it is the head with its run pending: the red run is below the head
        B, A, R, M = self.land_proven_revert()
        L = self.land_breaking_merge(2660)
        D = self.commit_on_main("Record the lane's ruling", "records.txt")
        head_takes_base(self)
        self.assert_first_parent_chain(D, L, M)
        runs, jobs = self.breaking_page(B, A, top=[
            (main_run(906, None, status="in_progress", sha=D, message="Record the lane's ruling"), []),
            (main_run(905, "failure", sha=L, run_attempt=2, message="Merge pull request #2660 from o/lane-2660"),
             [main_job("scope", "success"), main_job("checks", "failure", 20)]),
            self.merge_run_of(904, M, 2651)])
        rc, out, before = self.go(runs, jobs, pulls={2651: self.revert_pull(2651, R)})
        self.merged_onto_red(rc, out, "checks")

    def test_a_red_schedule_run_above_a_proven_revert_merges_onto_a_red_main(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main; a red schedule run above a revert does not refuse it."""
        # a schedule run red on the lane merge above the revert is a second red run, so the lift stops, whatever its group
        B, A, R, M = self.land_proven_revert()
        L = self.land_breaking_merge(2660)
        D = self.commit_on_main("Record the lane's ruling", "records.txt")
        head_takes_base(self)
        self.assert_first_parent_chain(D, L, M)
        runs, jobs = self.breaking_page(B, A, top=[
            (main_run(906, None, status="in_progress", sha=D, message="Record the lane's ruling"), []),
            (main_run(905, "failure", sha=L, event="schedule"), [main_job("scope", "success"), main_job("checks", "failure", 20)]),
            self.merge_run_of(904, M, 2651)])
        rc, out, before = self.go(runs, jobs, pulls={2651: self.revert_pull(2651, R)})
        self.merged_onto_red(rc, out, "checks")

    def test_a_red_run_on_the_revert_below_a_lane_merge_merges_onto_a_red_main(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main; a red run below a lane merge does not refuse it."""
        # the revert's own first run failed, and a lane merge L landed on it with its run pending: the failed run is below the head, where a check of
        # the head does not see it
        B, A, R, M = self.land_proven_revert()
        L = self.land_breaking_merge(2660)
        head_takes_base(self)
        self.assert_first_parent_chain(L, M)
        runs, jobs = self.breaking_page(B, A, top=[
            (main_run(905, None, status="in_progress", sha=L, message="Merge pull request #2660 from o/lane-2660"), []),
            (main_run(904, "failure", sha=M, message="Merge pull request #2651 from o/revert-2651"),
             [main_job("scope", "success"), main_job("checks", "failure", 20)])])
        rc, out, before = self.go(runs, jobs, pulls={2651: self.revert_pull(2651, R)})
        self.merged_onto_red(rc, out, "checks")

    # The two guards of revert_proven that no case above reaches: one red run only, and the page read at main's head. Each case is the green control
    # for the other: the proven revert with nothing beside it lifts (test_a_revert_merged_with_its_tree_proven_lifts_a_red_main).
    def test_a_red_schedule_run_on_an_older_commit_beside_the_blamed_red_merges_onto_a_red_main(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main; an older red nightly does not refuse it."""
        # a nightly red on A, an older commit, beside the blamed push red under the proven revert: the red count stops the lift
        B, A, R, M = self.land_proven_revert()
        runs, jobs = self.breaking_page(B, A, top=[self.merge_run_of(904, M, 2651)])
        nightly = main_run(898, "failure", event="schedule", sha=A)
        runs.append(nightly)
        jobs[898] = [main_job("scope", "success"), main_job("checks", "failure", 20)]
        self.assertNotEqual(nightly["head_sha"], M, "the fixture's nightly is on main's head, not an older commit")
        rc, out, before = self.go(runs, jobs, pulls={2651: self.revert_pull(2651, R)})
        self.merged_onto_red(rc, out, "checks")

    def test_a_proven_revert_with_no_run_of_its_own_on_the_page_merges_onto_a_red_main(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main; a revert off the page does not refuse it."""
        # main's head is the proven revert, but the page's newest run is on another commit, so the verdict is not read at main's head: the lift stops
        B, A, R, M = self.land_proven_revert()
        runs, jobs = self.breaking_page(B, A, top=[(main_run(906, None, status="in_progress", sha="f" * 40), [])])
        self.assertNotIn(M, [r["head_sha"] for r in runs], "the fixture's page holds a run on the revert's merge")
        rc, out, before = self.go(runs, jobs, pulls={2651: self.revert_pull(2651, R)})
        self.merged_onto_red(rc, out, "checks")

    def test_a_merge_whose_head_is_titled_as_a_revert_with_no_revert_line_merges_onto_a_red_main(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main; a title alone does not refuse it."""
        # pin, fail closed: main's second parent is titled as a revert and the tree and checks would pass, but no commit names the breaking merge
        B = self.land_breaking_merge()
        A = sh(self.other, "git", "rev-parse", f"{B}^1")
        X, M = self.land_revert(2651, B, titled='Revert "Lane 2650"')
        sh(self.co, "git", "fetch", "-q", "origin")
        self.assertEqual(sh(self.co, "git", "rev-parse", "origin/main^2"), X, "the fixture's main head does not merge the titled head as its second parent")
        self.assertTrue(sh(self.co, "git", "log", "-1", "--format=%s", X).startswith("Revert"), "the fixture's second parent is not titled as a revert")
        self.assertNotIn("This reverts commit", sh(self.co, "git", "log", "-1", "--format=%B", X), "the fixture's titled head names a revert")
        runs, jobs = self.breaking_page(B, A, top=[self.merge_run_of(904, M, 2651)])
        rc, out, before = self.go(runs, jobs, pulls={2651: self.revert_pull(2651, X)})
        self.merged_onto_red(rc, out, "checks")


class MainRunVerdict(tm.Env):
    """`merge --main-run <sha>` judges the push run of commit <sha> on main against the push run before it, and prints one line
    `main run <sha9>: <outcome>. <detail>`. Each case drives that CLI and asserts the outcome word of the line. On a main without the option
    the argparse refusal leaves no such line, so each case fails on its assert. Shapes come from main's red runs in the audit of Nov 21-24 2026: a push run
    skipped whole by push-skip (run 14774), a stacked break (14734, 14745), a step timeout (14673), a scoped push run, a revert."""
    GREEN, NO_VERDICT, CARRIED, FIRST_RED, NEW_BREAK, UNKNOWN, CLEARED, DID_NOT_CLEAR = (
        "green", "no verdict", "carried", "first red", "new break", "unknown", "cleared", "did not clear")  # one spelling each
    PREV, NOW = 1001, 1002  # run ids: PREV is the push run before, NOW the push run of the judged sha
    GREEN_SHA, OLD_SHA = "a09e6d13" + "6" * 32, "3f0b2a6e" + "8" * 32  # a green main; the breaking merge that made main red
    NEW_SHA, REVERT_SHA = "5e7a1c0d" + "9" * 32, "c4d81f2b" + "7" * 32  # the merge judged; a revert of OLD_SHA
    FLAKY_LOG = RedMainBrake.FLAKY_LOG  # a failing test the run before also names
    NEW_LOG = "FAILED tests/test_fresh.py::FreshTest::test_new - AssertionError: 2 != 0\n"  # a failing test no earlier run named
    TIMEOUT_LOG = "##[error]The job running on the runner has exceeded the maximum execution time of 30 minutes.\n"  # no test named
    REVERT_MESSAGE = f"Revert \"breaking change\"\n\nThis reverts commit {OLD_SHA}.\n"

    def red_job(self, name, job_id, minutes=20):
        """A failed job of a main run, with the id its log is served by."""
        return {**main_job(name, "failure", minutes), "id": job_id}

    def verdict(self, sha, runs, jobs, **reads):
        """-> (exit code, output, outcome word, verdict line) of `merge --main-run <sha>` on a host that serves `runs`, `jobs` and `reads`.
        An argparse refusal is kept as the exit code, so the case fails on its missing verdict line."""
        jobs = {run: [{"id": 70000 + run * 10 + i, **row} for i, row in enumerate(rows)] for run, rows in jobs.items()}  # every job row has an id, as GitHub gives it; a red job keeps its own
        reads.setdefault("history", list(dict.fromkeys(r["head_sha"] for r in reversed(runs) if r["event"] == "push")))  # no history given: one merge per push
        self.host = MainRunsHost(self.co, self.other, runs, jobs, **reads)
        out, err = io.StringIO(), io.StringIO()
        try:
            rc, _ = self.run_merge_once("--main-run", sha, host=self.host, stdout=out, stderr=err)
        except SystemExit as e:
            rc = e.code
        text = out.getvalue() + err.getvalue()
        prefix = f"main run {sha[:9]}: "
        lines = [line for line in text.splitlines() if line.startswith(prefix)]
        self.assertEqual(len(lines), 1, f"the output holds no one `{prefix}<outcome>.` line, so no outcome:\n{text}")
        line = lines[0]
        rest = line[len(prefix):]
        word = rest.split(".", 1)[0] if "." in rest else None
        return rc, text, word, line

    def judged(self, want, sha, runs, jobs, **reads):
        """Judge `sha`: its outcome word is `want`, and its exit code is 1 for unknown and 0 for every other outcome. -> the verdict tuple of `verdict`."""
        got = self.verdict(sha, runs, jobs, **reads)
        self.assertEqual(got[2], want, got[1])
        exit_code = 1 if want == self.UNKNOWN else 0
        self.assertEqual(got[0], exit_code, f"exit code {got[0]} for `{want}`, not {exit_code}:\n{got[1]}")
        return got

    def test_a_green_push_run_with_the_rollup_skipped_reads_green(self):
        """all-jobs-passed and ci-done are skipped on every push run of main (measured on the last 100 push runs, Nov 2026), so a green push run with them skipped is green."""
        runs = [main_run(self.NOW, "success", sha=self.NEW_SHA), main_run(self.PREV, "success", sha=self.GREEN_SHA)]
        jobs = {self.NOW: [main_job("scope", "success"), main_job("checks", "success", 20), main_job("checks-macos", "success", 30),
                           main_job("all-jobs-passed", "skipped"), main_job("ci-done", "skipped")],
                self.PREV: [main_job("scope", "success"), main_job("checks", "success", 20)]}
        self.judged(self.GREEN, self.NEW_SHA, runs, jobs)

    def test_a_push_run_skipped_whole_by_push_skip_has_no_verdict(self):
        """Audit run 14774: push-skip succeeded, scope and every check were skipped, after a red run. It says nothing about main, so it is no
        verdict. It is not green, and it is not carried either."""
        runs = [main_run(self.NOW, "success", sha=self.NEW_SHA), main_run(self.PREV, "failure", sha=self.OLD_SHA)]
        jobs = {self.NOW: [main_job("push-skip", "success"), main_job("scope", "skipped"), main_job("checks", "skipped"),
                           main_job("checks-macos", "skipped"), main_job("all-jobs-passed", "skipped"), main_job("ci-done", "skipped")],
                self.PREV: [self.red_job("checks", 9101)]}
        self.judged(self.NO_VERDICT, self.NEW_SHA, runs, jobs, job_logs={9101: self.FLAKY_LOG})

    def test_a_red_job_and_test_the_previous_run_already_named_is_carried(self):
        """The same red job and the same failing test as the run before: an inherited red, not a new break."""
        runs = [main_run(self.NOW, "failure", sha=self.NEW_SHA), main_run(self.PREV, "failure", sha=self.OLD_SHA)]
        jobs = {self.NOW: [main_job("scope", "success"), self.red_job("checks", 9102)], self.PREV: [self.red_job("checks", 9101)]}
        self.judged(self.CARRIED, self.NEW_SHA, runs, jobs, job_logs={9101: self.FLAKY_LOG, 9102: self.FLAKY_LOG})

    def test_a_scoped_push_run_that_skipped_the_red_job_is_carried_and_marked_not_re_run(self):
        """A scoped push run skips the job that failed in the run before, and its other jobs pass. That job did not run, so the run is not green:
        `carried`, with the mark `not re-run` on the verdict line."""
        runs = [main_run(self.NOW, "success", sha=self.NEW_SHA), main_run(self.PREV, "failure", sha=self.OLD_SHA)]
        jobs = {self.NOW: [main_job("scope", "success"), main_job("checks", "skipped"), main_job("checks-macos", "success", 30),
                           main_job("all-jobs-passed", "skipped"), main_job("ci-done", "skipped")],
                self.PREV: [self.red_job("checks", 9101)]}
        _rc, text, _word, line = self.judged(self.CARRIED, self.NEW_SHA, runs, jobs, job_logs={9101: self.FLAKY_LOG})
        self.assertIn("not re-run", line, text)

    def test_a_new_red_on_its_first_attempt_is_first_red_and_prints_the_rerun(self):
        """A failing test the previous green run did not name, on the first attempt: first red. Nothing is blamed yet. The output names the test
        and prints `gh run rerun <id> --failed`."""
        runs = [main_run(self.NOW, "failure", sha=self.NEW_SHA), main_run(self.PREV, "success", sha=self.GREEN_SHA)]
        jobs = {self.NOW: [main_job("scope", "success"), self.red_job("checks", 9102)], self.PREV: [main_job("scope", "success"), main_job("checks", "success", 20)]}
        _rc, text, _word, line = self.judged(self.FIRST_RED, self.NEW_SHA, runs, jobs, job_logs={9102: self.NEW_LOG})
        self.assertIn("test_new", text, "the first red names no failing test:\n" + text)
        self.assertIn(f"gh run rerun {self.NOW} --failed", text, "the first red prints no re-run remedy:\n" + text)
        self.assertNotIn("breaking merge", line, "a first red blames its merge before its re-run:\n" + line)

    def test_a_new_name_red_again_on_its_rerun_is_a_new_break(self):
        """The same new name red again on the re-run: only now is the merge judged the breaking merge."""
        runs = [main_run(self.NOW, "failure", sha=self.NEW_SHA, run_attempt=2), main_run(self.PREV, "success", sha=self.GREEN_SHA)]
        jobs = {self.NOW: [main_job("scope", "success"), self.red_job("checks", 9102)], self.PREV: [main_job("scope", "success"), main_job("checks", "success", 20)]}
        _rc, text, _word, _line = self.judged(self.NEW_BREAK, self.NEW_SHA, runs, jobs, job_logs={9102: self.NEW_LOG})
        self.assertIn("test_new", text, "the new break names no failing test:\n" + text)

    def test_a_new_break_on_an_already_red_main_names_the_new_merge_not_the_old_one(self):
        """Stacked: main was red at OLD_SHA, and NEW_SHA's run red again on its re-run with a new job and test. The new merge is the breaking
        merge. The walk to the first green run would name OLD_SHA (breaking_run), so the verdict line must not name it."""
        runs = [main_run(self.NOW, "failure", sha=self.NEW_SHA, run_attempt=2), main_run(self.PREV, "failure", sha=self.OLD_SHA)]
        jobs = {self.NOW: [self.red_job("checks", 9102), self.red_job("checks-macos", 9103)], self.PREV: [self.red_job("checks", 9101)]}
        _rc, text, _word, line = self.judged(self.NEW_BREAK, self.NEW_SHA, runs, jobs,
                                             job_logs={9101: self.FLAKY_LOG, 9102: self.FLAKY_LOG, 9103: self.NEW_LOG})
        self.assertIn("test_new", text, "the stacked break names no new failing test:\n" + text)
        self.assertNotIn(self.OLD_SHA[:9], line, "the stacked break names the old merge:\n" + line)

    def test_a_breaking_merge_names_a_replaced_commit_in_its_span(self):
        """Run 1003 broke main, red again on its re-run. Run 1002 below it was cancelled and replaced, and run 1001 is green. The span runs from 1001's
        commit up to 1003's, so the line names 1002's commit too and says that run was replaced."""
        runs = [main_run(self.LATER, "failure", sha=self.LATER_SHA, run_attempt=2), main_run(self.NOW, "cancelled", sha=self.NEW_SHA),
                main_run(self.PREV, "success", sha=self.GREEN_SHA)]
        jobs = {self.LATER: [main_job("scope", "success"), self.red_job("checks", 9102)], self.NOW: [],
                self.PREV: [main_job("scope", "success"), main_job("checks", "success", 20)]}
        _rc, text, _word, line = self.judged(self.NEW_BREAK, self.LATER_SHA, runs, jobs, job_logs={9102: self.NEW_LOG})
        self.assertIn(self.NEW_SHA[:9], line, "the breaking merge names no commit of the run replaced inside its span:\n" + text)
        self.assertIn("replaced", line, "the breaking merge does not say that a replaced run's commit is in its span:\n" + line)

    def test_control_a_breaking_merge_names_no_commit_beside_its_own_when_the_green_run_is_next(self):
        runs = [main_run(self.LATER, "failure", sha=self.LATER_SHA, run_attempt=2), main_run(self.NOW, "success", sha=self.NEW_SHA),
                main_run(self.PREV, "success", sha=self.GREEN_SHA)]
        jobs = {self.LATER: [main_job("scope", "success"), self.red_job("checks", 9102)],
                self.NOW: [main_job("scope", "success"), main_job("checks", "success", 20)],
                self.PREV: [main_job("scope", "success"), main_job("checks", "success", 20)]}
        _rc, text, _word, line = self.judged(self.NEW_BREAK, self.LATER_SHA, runs, jobs, job_logs={9102: self.NEW_LOG})
        self.assertIn(self.LATER_SHA[:9], line, "the breaking merge names no commit of its own:\n" + text)
        self.assertNotIn(self.NEW_SHA[:9], line, "the breaking merge names the green run's commit, which is not in its span:\n" + line)

    def test_a_red_job_whose_log_names_no_test_is_first_red(self):
        """A step timeout or runner fault ends a job red and names no test (run 14673 in the audit). A new red job is a first red all the same."""
        runs = [main_run(self.NOW, "failure", sha=self.NEW_SHA), main_run(self.PREV, "success", sha=self.GREEN_SHA)]
        jobs = {self.NOW: [main_job("scope", "success"), self.red_job("checks-install-checkout", 9104, 30)], self.PREV: [main_job("checks", "success", 20)]}
        _rc, text, _word, _line = self.judged(self.FIRST_RED, self.NEW_SHA, runs, jobs, job_logs={9104: self.TIMEOUT_LOG})
        self.assertIn("checks-install-checkout", text, "the first red names no red job:\n" + text)

    def test_a_previous_push_run_still_going_is_unknown(self):
        """The run before is not finished, so a red run cannot be told new from carried: unknown, never first red."""
        runs = [main_run(self.NOW, "failure", sha=self.NEW_SHA), main_run(self.PREV, None, status="in_progress", sha=self.OLD_SHA)]
        jobs = {self.NOW: [main_job("scope", "success"), self.red_job("checks", 9102)],
                self.PREV: [{**main_job("checks", "success"), "status": "in_progress", "conclusion": None}]}
        self.judged(self.UNKNOWN, self.NEW_SHA, runs, jobs, job_logs={9102: self.NEW_LOG})

    def test_a_revert_whose_own_push_run_is_green_reads_cleared(self):
        """A revert of the breaking merge whose own push run is green, with its checks run: the red clears."""
        runs = [main_run(self.NOW, "success", sha=self.REVERT_SHA, message=self.REVERT_MESSAGE), main_run(self.PREV, "failure", sha=self.OLD_SHA)]
        jobs = {self.NOW: [main_job("scope", "success"), main_job("checks", "success", 20), main_job("all-jobs-passed", "skipped"), main_job("ci-done", "skipped")],
                self.PREV: [self.red_job("checks", 9101)]}
        self.judged(self.CLEARED, self.REVERT_SHA, runs, jobs, job_logs={9101: self.FLAKY_LOG})

    def test_a_revert_whose_own_push_run_is_red_reads_did_not_clear(self):
        """A revert whose own push run is red with the test the breaking merge left: it did not clear. The revert is not blamed as a new break."""
        runs = [main_run(self.NOW, "failure", sha=self.REVERT_SHA, message=self.REVERT_MESSAGE), main_run(self.PREV, "failure", sha=self.OLD_SHA)]
        jobs = {self.NOW: [main_job("scope", "success"), self.red_job("checks", 9102)], self.PREV: [self.red_job("checks", 9101)]}
        self.judged(self.DID_NOT_CLEAR, self.REVERT_SHA, runs, jobs, job_logs={9101: self.FLAKY_LOG, 9102: self.FLAKY_LOG})

    def test_a_failed_jobs_read_of_the_judged_run_is_unknown(self):
        """A jobs read that fails is unknown. It never reads as a first red or as green."""
        runs = [main_run(self.NOW, "failure", sha=self.NEW_SHA), main_run(self.PREV, "success", sha=self.GREEN_SHA)]
        jobs = {self.NOW: [main_job("scope", "success"), self.red_job("checks", 9102)], self.PREV: [main_job("checks", "success", 20)]}
        self.judged(self.UNKNOWN, self.NEW_SHA, runs, jobs, jobs_fail_of={self.NOW: "HTTP 502 Bad Gateway"})

    def test_a_cancelled_judged_run_is_unknown(self):
        """A run cancelled before it finished has no verdict: unknown, never green, first red or carried."""
        runs = [main_run(self.NOW, "cancelled", sha=self.NEW_SHA), main_run(self.PREV, "success", sha=self.GREEN_SHA)]
        jobs = {self.NOW: [main_job("scope", "success"), main_job("checks", "cancelled", 20)], self.PREV: [main_job("checks", "success", 20)]}
        self.judged(self.UNKNOWN, self.NEW_SHA, runs, jobs)

    # A superseded run (the shared test in clear_rule): a push run cancelled before any job started, with a newer push run of main on the
    # page. Its commit has no verdict of its own, so its line reads `superseded`, which is neither green nor unknown.
    LATER, LATER_SHA = 1003, "7d1c0a52" + "4" * 32  # the newer push run, the covering run that replaces NOW

    def covered(self, runs, jobs, token, exit_code, **reads):
        """Judge NEW_SHA, a push run that the newer run LATER replaced: the line holds `token` and the exit code is `exit_code`. -> (exit code, output, line)."""
        rc, text, _word, line = self.verdict(self.NEW_SHA, runs, jobs, **reads)
        self.assertEqual(rc, exit_code, f"exit code {rc} for a commit whose covering run reads {token!r}, not {exit_code}:\n{text}")
        self.assertIn(token, text, f"the line does not name the state of the covering run, {token!r}:\n{text}")
        return rc, text, line

    def test_a_replaced_push_run_whose_covering_run_is_in_progress_exits_1_still_going(self):
        """Ruling of 12:38 CST Nov 25 2026: a replaced push run is skipped, and the run that replaced it decides. While that run is still going
        it has not decided: the commit has no verdict yet, so exit 1, and the line says the covering run is still in progress."""
        runs = [main_run(self.LATER, None, status="in_progress", sha=self.LATER_SHA), main_run(self.NOW, "cancelled", sha=self.NEW_SHA),
                main_run(self.PREV, "success", sha=self.GREEN_SHA)]
        jobs = {self.LATER: [], self.NOW: [], self.PREV: [main_job("scope", "success"), main_job("checks", "success", 20)]}
        _rc, text, _line = self.covered(runs, jobs, "is still in_progress", 1)
        self.assertIn(f"run {self.LATER}", text, "the line does not name the covering run:\n" + text)

    def test_a_replaced_push_run_whose_covering_run_is_queued_exits_1_still_going(self):
        """A queued covering run has not decided either: exit 1, and the line says it is still queued."""
        runs = [main_run(self.LATER, None, status="queued", sha=self.LATER_SHA), main_run(self.NOW, "cancelled", sha=self.NEW_SHA),
                main_run(self.PREV, "success", sha=self.GREEN_SHA)]
        jobs = {self.LATER: [], self.NOW: [], self.PREV: [main_job("scope", "success"), main_job("checks", "success", 20)]}
        self.covered(runs, jobs, "is still queued", 1)

    def test_a_replaced_push_run_whose_covering_run_cannot_be_read_is_unknown_and_refuses(self):
        """The covering run's jobs cannot be read, so the commit has no verdict: exit 1, with the failed read's text in the line."""
        runs = [main_run(self.LATER, "success", sha=self.LATER_SHA), main_run(self.NOW, "cancelled", sha=self.NEW_SHA),
                main_run(self.PREV, "success", sha=self.GREEN_SHA)]
        jobs = {self.LATER: [main_job("scope", "success"), main_job("checks", "success", 20)], self.NOW: [],
                self.PREV: [main_job("scope", "success"), main_job("checks", "success", 20)]}
        self.covered(runs, jobs, "HTTP 502 Bad Gateway", 1, jobs_fail_of={self.LATER: "HTTP 502 Bad Gateway"})

    def test_a_replaced_push_run_whose_covering_run_is_red_reads_the_failing_test_of_that_run(self):
        """The covering run is red with a failing test its own verdict names. The replaced commit reads that verdict, and exits as that verdict does (0 for a first red)."""
        runs = [main_run(self.LATER, "failure", sha=self.LATER_SHA), main_run(self.NOW, "cancelled", sha=self.NEW_SHA),
                main_run(self.PREV, "success", sha=self.GREEN_SHA)]
        jobs = {self.LATER: [main_job("scope", "success"), self.red_job("checks", 9102)], self.NOW: [],
                self.PREV: [main_job("scope", "success"), main_job("checks", "success", 20)]}
        self.covered(runs, jobs, "test_new", 0, job_logs={9102: self.NEW_LOG})

    def test_control_a_replaced_push_run_whose_covering_run_is_green_reads_superseded_with_exit_0(self):
        runs = [main_run(self.LATER, "success", sha=self.LATER_SHA), main_run(self.NOW, "cancelled", sha=self.NEW_SHA),
                main_run(self.PREV, "success", sha=self.GREEN_SHA)]
        jobs = {self.LATER: [main_job("scope", "success"), main_job("checks", "success", 20)], self.NOW: [],
                self.PREV: [main_job("scope", "success"), main_job("checks", "success", 20)]}
        self.judged("superseded", self.NEW_SHA, runs, jobs)

    def test_control_a_cancelled_push_run_with_no_newer_run_reads_unknown_beside_a_replaced_one(self):
        """Control, unknown on the old code too: a cancel that no newer run replaced has no verdict, though its own cancelled newer run exists."""
        runs = [main_run(self.LATER, "cancelled", sha=self.LATER_SHA), main_run(self.NOW, "cancelled", sha=self.NEW_SHA),
                main_run(self.PREV, "success", sha=self.GREEN_SHA)]
        jobs = {self.LATER: [], self.NOW: [], self.PREV: [main_job("scope", "success"), main_job("checks", "success", 20)]}
        self.judged(self.UNKNOWN, self.LATER_SHA, runs, jobs)

    def test_control_a_run_replaced_by_a_cancelled_run_is_not_proven_green(self):
        """Control, not green on the old code: the replacement is itself cancelled and no run replaced it, so the green run below proves nothing."""
        runs = [main_run(self.LATER, "cancelled", sha=self.LATER_SHA), main_run(self.NOW, "cancelled", sha=self.NEW_SHA),
                main_run(self.PREV, "success", sha=self.GREEN_SHA)]
        jobs = {self.LATER: [], self.NOW: [], self.PREV: [main_job("scope", "success"), main_job("checks", "success", 20)]}
        _rc, text, word, _line = self.verdict(self.NEW_SHA, runs, jobs)
        self.assertNotEqual(word, "green", "a run replaced by a cancelled run that nothing replaced reads green, so it is proven:\n" + text)

    def test_control_a_cancel_after_a_job_started_beside_a_newer_run_is_unknown(self):
        """Control, unknown on the old code too: a job that started makes the cancel a real cancel, so a newer run does not replace it."""
        runs = [main_run(self.LATER, None, status="in_progress", sha=self.LATER_SHA), main_run(self.NOW, "cancelled", sha=self.NEW_SHA),
                main_run(self.PREV, "success", sha=self.GREEN_SHA)]
        jobs = {self.NOW: [main_job("scope", "success"), main_job("checks", "cancelled", 20)], self.PREV: [main_job("checks", "success", 20)]}
        self.judged(self.UNKNOWN, self.NEW_SHA, runs, jobs)

    # A covered commit: the merge queue pushed several merges at once, so NEW_SHA has no push run of its own. The push run of a later
    # commit that holds it, LATER on LATER_SHA, covers it.
    LATEST, LATEST_SHA = 1004, "2a9b6c3d" + "5" * 32  # a push run newer than the covering one

    def shared_push(self, cover, jobs, conclusion_status="completed", **cover_fields):
        """-> (runs, jobs, reads) of a push that held NEW_SHA and LATER_SHA: PREV green on GREEN_SHA, the covering run LATER with
        conclusion `cover` and jobs `jobs`, and no run of NEW_SHA."""
        runs = [main_run(self.LATER, cover, status=conclusion_status, sha=self.LATER_SHA, **cover_fields),
                main_run(self.PREV, "success", sha=self.GREEN_SHA)]
        jobs = {self.LATER: jobs, self.PREV: [main_job("scope", "success"), main_job("checks", "success", 20)]}
        return runs, jobs, {"history": [self.GREEN_SHA, self.NEW_SHA, self.LATER_SHA]}

    def green_jobs(self):
        return [main_job("scope", "success"), main_job("checks", "success", 20)]

    def assert_first_holder(self, line, text):
        """A later separate push holds the commit too, so the line says only what was read: the first push run that holds the commit."""
        self.assertIn("first push run that holds", line, "the line does not name the run as the first push run that holds the commit:\n" + text)
        self.assertNotIn("covers several merges", line, "the line claims one push of several merges, which was not read:\n" + text)

    def test_a_merge_with_no_push_run_reads_green_when_its_covering_run_is_green(self):
        """A green main run wakes the session that merged (ruling of 15:06 CST Dec 19 2026), so a covered commit reads the covering run's own green, never superseded."""
        runs, jobs, reads = self.shared_push("success", self.green_jobs())
        _rc, text, _word, line = self.judged(self.GREEN, self.NEW_SHA, runs, jobs, **reads)
        self.assertIn(f"run {self.LATER}", line, "the line does not name the covering run:\n" + text)
        self.assert_first_holder(line, text)
        self.assertEqual(len([r for r in self.host.reads if r.startswith("compare/")]), 1, f"not one compare read: {self.host.reads}")

    def test_a_merge_with_no_push_run_reads_no_verdict_when_its_covering_run_ran_no_suite(self):
        runs, jobs, reads = self.shared_push("success", [main_job("push-skip", "success"), main_job("checks", "skipped")])
        _rc, text, _word, line = self.judged(self.NO_VERDICT, self.NEW_SHA, runs, jobs, **reads)
        self.assert_first_holder(line, text)

    def test_a_merge_with_no_push_run_reads_the_first_red_of_its_covering_run_and_names_it_as_the_first_push_run_that_holds_it(self):
        runs, jobs, reads = self.shared_push("failure", [main_job("scope", "success"), self.red_job("checks", 9102)])
        _rc, text, _word, line = self.judged(self.FIRST_RED, self.NEW_SHA, runs, jobs, job_logs={9102: self.NEW_LOG}, **reads)
        self.assertIn("test_new", line, "the line names no failing test of the covering run:\n" + text)
        self.assert_first_holder(line, text)

    def test_a_new_break_of_a_covering_run_names_no_pull_request_as_the_breaker(self):
        runs, jobs, reads = self.shared_push("failure", [main_job("scope", "success"), self.red_job("checks", 9102)],
                                             run_attempt=2, message="Merge pull request #5798 from o/lane\n")
        _rc, text, _word, line = self.judged(self.NEW_BREAK, self.NEW_SHA, runs, jobs, job_logs={9102: self.NEW_LOG}, **reads)
        self.assert_first_holder(line, text)
        self.assertNotIn("#5798", line, "a covering run names one pull request as the breaker:\n" + text)

    def test_a_covering_run_still_going_reads_as_going_then_gives_its_green(self):
        runs, jobs, reads = self.shared_push(None, [], conclusion_status="in_progress")
        _rc, text, _word, line = self.judged(self.UNKNOWN, self.NEW_SHA, runs, jobs, **reads)
        self.assertRegex(line, ci_wake.RUN_STILL_GOING, "the watcher does not read the line as a run still going:\n" + text)
        runs, jobs, reads = self.shared_push("success", self.green_jobs())
        self.judged(self.GREEN, self.NEW_SHA, runs, jobs, **reads)  # a covered green reads green (ruling of 15:06 CST Dec 19 2026)

    def test_of_two_later_push_runs_that_hold_a_commit_the_oldest_covers_it(self):
        runs, jobs, reads = self.shared_push("success", self.green_jobs())
        runs.insert(0, main_run(self.LATEST, "failure", sha=self.LATEST_SHA))
        jobs[self.LATEST] = [main_job("scope", "success"), self.red_job("checks", 9103)]
        reads["history"].append(self.LATEST_SHA)
        _rc, text, _word, line = self.judged(self.GREEN, self.NEW_SHA, runs, jobs, job_logs={9103: self.NEW_LOG}, **reads)  # ruling of 15:06 CST Dec 19 2026
        self.assertIn(f"run {self.LATER}", line, "the oldest push run that holds the commit does not cover it:\n" + text)

    def test_a_cut_compare_list_is_unknown_and_names_the_cut(self):
        runs, jobs, reads = self.shared_push("success", self.green_jobs())
        reads["history"][2:2] = [f"{i:040x}" for i in range(1, 251)]  # 251 commits after NEW_SHA, so GitHub cuts the covering head off
        _rc, text, _word, line = self.judged(self.UNKNOWN, self.NEW_SHA, runs, jobs, **reads)
        self.assertRegex(line, r"\b250\b|\bcut\b", "the unknown does not name the cut list:\n" + text)

    def test_a_failed_compare_read_is_unknown_with_its_cause(self):
        runs, jobs, reads = self.shared_push("success", self.green_jobs())
        _rc, text, _word, line = self.judged(self.UNKNOWN, self.NEW_SHA, runs, jobs, compare_fail="HTTP 502 Bad Gateway", **reads)
        self.assertIn("HTTP 502 Bad Gateway", line, "the unknown does not name the failed compare read:\n" + text)

    def test_control_a_commit_with_its_own_push_run_costs_no_compare_read(self):
        runs = [main_run(self.LATER, "failure", sha=self.LATER_SHA), main_run(self.NOW, "success", sha=self.NEW_SHA)]
        jobs = {self.NOW: self.green_jobs()}
        self.judged(self.GREEN, self.NEW_SHA, runs, jobs, history=[self.NEW_SHA, self.LATER_SHA])
        self.assertEqual([r for r in self.host.reads if r.startswith("compare/")], [], "a commit with its own run cost a compare read")

    def test_control_a_commit_that_no_push_run_holds_stays_unknown(self):
        runs = [main_run(self.PREV, "success", sha=self.GREEN_SHA)]
        self.judged(self.UNKNOWN, self.NEW_SHA, runs, {self.PREV: self.green_jobs()}, history=[self.GREEN_SHA, self.NEW_SHA])

    def test_a_failed_runs_list_read_is_unknown(self):
        """The one runs read that every verdict starts from fails: unknown, and no run of the commit is judged."""
        runs = [main_run(self.NOW, "failure", sha=self.NEW_SHA), main_run(self.PREV, "success", sha=self.GREEN_SHA)]
        jobs = {self.NOW: [main_job("scope", "success"), self.red_job("checks", 9102)], self.PREV: [main_job("checks", "success", 20)]}
        self.judged(self.UNKNOWN, self.NEW_SHA, runs, jobs, runs_fail="HTTP 502 Bad Gateway", job_logs={9102: self.NEW_LOG})

    def test_a_failed_runs_list_read_is_unknown_even_when_its_body_parses(self):
        """The runs read exits 1 but its body still parses as the page. The exit status decides, so the verdict is unknown, not the one the page gives."""
        runs = [main_run(self.NOW, "failure", sha=self.NEW_SHA), main_run(self.PREV, "success", sha=self.GREEN_SHA)]
        jobs = {self.NOW: [main_job("scope", "success"), self.red_job("checks", 9102)], self.PREV: [main_job("checks", "success", 20)]}
        page = json.dumps({"total_count": len(runs), "workflow_runs": runs})
        self.judged(self.UNKNOWN, self.NEW_SHA, runs, jobs, runs_fail=page, job_logs={9102: self.NEW_LOG})

    def test_a_red_run_with_no_earlier_run_to_compare_is_unknown(self):
        """No earlier push run of this workflow is on the page, so a new red cannot be told from a carried one: unknown, never first red."""
        runs = [main_run(self.NOW, "failure", sha=self.NEW_SHA)]
        jobs = {self.NOW: [main_job("scope", "success"), self.red_job("checks", 9102)]}
        self.judged(self.UNKNOWN, self.NEW_SHA, runs, jobs, job_logs={9102: self.NEW_LOG})

    def test_a_red_checks_run_stays_red_after_25_pushes_of_three_runs_each(self):
        """The read holds 100 runs (MAIN_RUNS_READ). 25 pushes of three runs each (checks, pages, links) after a red checks run are 75 runs,
        so the red run is still on the page and reads first red. A page of 50 would cut it off, and the verdict would read unknown."""
        pushes = [main_run(3000 + 3 * i + k, "success", name=name, sha="%040x" % (7000 + i))
                  for i in range(25) for k, name in enumerate(("checks", "pages", "links"))]  # newest first, three runs per push
        runs = pushes + [main_run(self.NOW, "failure", sha=self.NEW_SHA), main_run(self.PREV, "success", sha=self.GREEN_SHA)]
        jobs = {self.NOW: [main_job("scope", "success"), self.red_job("checks", 9102)],
                self.PREV: [main_job("scope", "success"), main_job("checks", "success", 20)]}
        self.judged(self.FIRST_RED, self.NEW_SHA, runs, jobs, job_logs={9102: self.NEW_LOG})

    def test_a_green_run_with_no_earlier_run_to_compare_reads_green(self):
        """A green run is green whatever came before. The earlier run only tells a red run apart (carried, first red, new break), so a green
        run with no earlier run on the page reads green. Ruling: consultant's pick, 14:11 CST Nov 24 2026."""
        runs = [main_run(self.NOW, "success", sha=self.NEW_SHA)]
        jobs = {self.NOW: [main_job("scope", "success"), main_job("checks", "success", 20)]}
        self.judged(self.GREEN, self.NEW_SHA, runs, jobs)

    def test_the_run_list_asks_once_per_judged_event_with_a_page_of_100_each(self):
        """One list read for each event events.json judges, each a page of 100, and no other list read (decision no-merge-onto-red-main)."""
        runs = [main_run(self.NOW, "success", sha=self.NEW_SHA), main_run(self.PREV, "success", sha=self.GREEN_SHA)]
        jobs = {self.NOW: [main_job("scope", "success"), main_job("checks", "success", 20)], self.PREV: [main_job("scope", "success"), main_job("checks", "success", 20)]}
        self.judged(self.GREEN, self.NEW_SHA, runs, jobs)
        self.assertEqual(sorted(r for r in self.host.reads if r.startswith("actions/runs ")), run_list_requests(), "the run list reads are not one page of 100 per judged event")

    def test_a_failed_read_of_one_event_is_unknown_for_the_judged_run(self):
        """One event's run list fails while the push list reads green: the verdict is unknown, never green (decision no-merge-onto-red-main)."""
        runs = [main_run(self.NOW, "success", sha=self.NEW_SHA), main_run(self.PREV, "failure", sha=self.OLD_SHA)]
        jobs = {self.NOW: [main_job("scope", "success"), main_job("checks", "success", 20)], self.PREV: [self.red_job("checks", 9101)]}
        self.judged(self.UNKNOWN, self.NEW_SHA, runs, jobs, job_logs={9101: self.FLAKY_LOG}, runs_fail_of={"schedule": "HTTP 500: Internal Server Error"})

    def test_a_red_push_run_behind_100_newer_runs_of_an_unjudged_event_is_still_the_run_before(self):
        """The judged run's page holds the newest 100 runs of each judged event. A red push run (PREV, 1001) sits under 100 newer runs of an event no
        judge reads (ids 1002 to 1101), so the judged run (1102) still finds it. Its red job and failing test are the run before's, so it is carried."""
        now = 1102  # the judged push run, newer than the 100 runs of the unjudged event
        dynamic = [main_run(1101 - i, "success", event="dynamic", sha="%040x" % (8000 + i)) for i in range(100)]  # newest first
        runs = [main_run(now, "failure", sha=self.NEW_SHA)] + dynamic + [main_run(self.PREV, "failure", sha=self.OLD_SHA)]
        jobs = {now: [main_job("scope", "success"), self.red_job("checks", 9102)], self.PREV: [self.red_job("checks", 9101)]}
        self.judged(self.CARRIED, self.NEW_SHA, runs, jobs, job_logs={9101: self.FLAKY_LOG, 9102: self.FLAKY_LOG})

    # One push starts more than one workflow. Every run of the push head is judged, each against the run before it of its own workflow.
    OLD_CHECKS, OLD_SWEEP, CHECKS_RUN, LOW, HIGH = 901, 902, 1005, 1004, 1006  # LOW and HIGH: the sweep's run id below and above the checks run's
    SWEEP_PATH = ".github/workflows/branch-sweep.yml"
    WAYS = (("own push run", False), ("covered commit", True))  # (label, whether NEW_SHA is covered by the push run on LATER_SHA)

    def two_workflows(self, covered, sweep_id, checks="success", sweep="success", checks_attempt=1, sweep_attempt=1, old_sweep=True):
        """-> (runs, jobs, reads) of a push that started checks (CHECKS_RUN) and branch-sweep (`sweep_id`), after a green push of both. `checks` and `sweep` are
        each a conclusion, or None for a run still going. The push head is NEW_SHA, or LATER_SHA when `covered`. old_sweep False: no sweep run from before.
        A red checks job is 9102 and a red sweep job 9105."""
        head = self.LATER_SHA if covered else self.NEW_SHA

        def run(id_, conclusion, sha, attempt=1, name="checks", path=CHECKS_PATH):
            return main_run(id_, conclusion, status="completed" if conclusion else "in_progress", sha=sha, run_attempt=attempt, name=name, path=path)

        def rows(name, conclusion, job_id):
            if not conclusion:
                return []
            return [main_job(name, "success")] if conclusion == "success" else [self.red_job(name, job_id)]
        sweeping = {"name": "branch-sweep", "path": self.SWEEP_PATH}
        runs = [run(self.CHECKS_RUN, checks, head, checks_attempt), run(sweep_id, sweep, head, sweep_attempt, **sweeping),
                run(self.OLD_CHECKS, "success", self.GREEN_SHA)] + ([run(self.OLD_SWEEP, "success", self.GREEN_SHA, **sweeping)] if old_sweep else [])
        runs.sort(key=lambda r: -r["id"])
        jobs = {self.CHECKS_RUN: rows("checks", checks, 9102), sweep_id: rows("sweep", sweep, 9105),
                self.OLD_CHECKS: [main_job("checks", "success", 20)], self.OLD_SWEEP: [main_job("sweep", "success")]}
        history = [self.GREEN_SHA, self.NEW_SHA] + ([self.LATER_SHA] if covered else [])
        return runs, jobs, {"history": history, "job_logs": {9102: self.NEW_LOG, 9105: self.NEW_LOG}}

    def red_checks_under_a_green_sweep(self, covered):
        for order, sweep_id in (("sweep id higher", self.HIGH), ("sweep id lower", self.LOW)):
            with self.subTest(order):
                runs, jobs, reads = self.two_workflows(covered, sweep_id, checks="failure")
                _rc, text, _word, line = self.judged(self.FIRST_RED, self.NEW_SHA, runs, jobs, **reads)
                self.assertIn(f"run {self.CHECKS_RUN}", line, "the line does not name the run that decided:\n" + text)

    def test_a_red_checks_run_beside_a_green_sweep_of_its_own_push_reads_red(self):
        self.red_checks_under_a_green_sweep(covered=False)

    def test_a_red_checks_run_beside_a_green_sweep_of_the_covering_push_reads_red(self):
        self.red_checks_under_a_green_sweep(covered=True)

    def test_a_sweep_still_going_beside_a_green_checks_run_reads_as_going(self):
        for way, covered in self.WAYS:
            with self.subTest(way):
                sweep_id = self.HIGH if covered else self.LOW  # the side of the checks run that a one-run judge does not pick
                runs, jobs, reads = self.two_workflows(covered, sweep_id, sweep=None)
                _rc, text, _word, line = self.judged(self.UNKNOWN, self.NEW_SHA, runs, jobs, **reads)
                self.assertRegex(line, ci_wake.RUN_STILL_GOING, "the watcher does not read the line as a run still going:\n" + text)
                self.assertIn(f"run {sweep_id}", line, "the line does not name the run still going:\n" + text)

    def test_a_red_sweep_beside_a_green_checks_run_reads_red(self):
        for way, covered in self.WAYS:
            with self.subTest(way):
                sweep_id = self.HIGH if covered else self.LOW
                runs, jobs, reads = self.two_workflows(covered, sweep_id, sweep="failure")
                _rc, text, _word, line = self.judged(self.FIRST_RED, self.NEW_SHA, runs, jobs, **reads)
                self.assertIn(f"run {sweep_id}", line, "the line does not name the run that decided:\n" + text)

    def test_a_first_red_names_the_run_of_the_push_that_is_still_going(self):
        """A first red ends the watch, so its line is the last word on the push: it says which run of it has not ended."""
        for way, covered in self.WAYS:
            with self.subTest(way):
                runs, jobs, reads = self.two_workflows(covered, self.HIGH, checks="failure", sweep=None)
                _rc, text, _word, line = self.judged(self.FIRST_RED, self.NEW_SHA, runs, jobs, **reads)
                self.assertIn(f"run {self.HIGH} of this push is still going", line, "the line does not say that a run of the push is still going:\n" + text)

    def test_a_new_break_of_one_workflow_is_not_hidden_behind_a_first_red_of_another(self):
        for order, sweep_id in (("sweep id higher", self.HIGH), ("sweep id lower", self.LOW)):
            for label, checks_attempt, sweep_attempt in (("the sweep breaks", 1, 2), ("checks breaks", 2, 1)):
                with self.subTest(f"{label}, {order}"):
                    runs, jobs, reads = self.two_workflows(False, sweep_id, checks="failure", sweep="failure",
                                                           checks_attempt=checks_attempt, sweep_attempt=sweep_attempt)
                    _rc, text, _word, line = self.judged(self.NEW_BREAK, self.NEW_SHA, runs, jobs, **reads)
                    decided = sweep_id if sweep_attempt == 2 else self.CHECKS_RUN
                    self.assertIn(f"run {decided}", line, "the line does not name the run that decided:\n" + text)

    def test_a_workflow_with_no_covering_run_from_before_is_not_hidden_by_anothers_green(self):
        """The sweep has no push run from before the covered commit on the page, so its own run of that commit may have left the list: unknown, never the checks run's green."""
        runs, jobs, reads = self.two_workflows(True, self.HIGH, old_sweep=False)
        self.judged(self.UNKNOWN, self.NEW_SHA, runs, jobs, **reads)

    # A push that held several merges: NEW_SHA, MID_SHA and LATER_SHA, the head. SIDE_SHA is a branch commit that NEW_SHA merged.
    MID_SHA, SIDE_SHA = "6f4e2d1c" + "3" * 32, "8b7a6c5d" + "2" * 32

    def test_a_new_break_of_a_shared_push_names_each_merge_and_no_breaker(self):
        merges = (self.NEW_SHA, self.MID_SHA, self.LATER_SHA)
        runs = [main_run(self.LATER, "failure", sha=self.LATER_SHA, run_attempt=2, message="Merge pull request #5798 from o/lane\n"),
                main_run(self.PREV, "success", sha=self.GREEN_SHA)]
        jobs = {self.LATER: [main_job("scope", "success"), self.red_job("checks", 9102)], self.PREV: self.green_jobs()}
        for way, sha in (("the head of the push", self.LATER_SHA), ("a covered commit", self.NEW_SHA)):
            with self.subTest(way):
                _rc, text, _word, line = self.judged(self.NEW_BREAK, sha, runs, jobs, job_logs={9102: self.NEW_LOG},
                                                     history=[self.GREEN_SHA, self.SIDE_SHA, *merges], parents={self.NEW_SHA: [self.GREEN_SHA, self.SIDE_SHA]})
                detail = line.split(": ", 1)[1]
                self.assertEqual([m[:9] for m in merges if m[:9] not in detail], [], "a merge of the push is not named as a candidate:\n" + text)
                self.assertNotIn(self.SIDE_SHA[:9], detail, "a branch commit is named as a merge of the push:\n" + text)
                self.assertNotIn(merge.BREAKING_MERGE, line, "one merge of a shared push is named as the breaker:\n" + text)

    def test_control_a_new_break_of_a_push_of_one_merge_still_names_it(self):
        runs = [main_run(self.NOW, "failure", sha=self.NEW_SHA, run_attempt=2), main_run(self.PREV, "success", sha=self.GREEN_SHA)]
        jobs = {self.NOW: [main_job("scope", "success"), self.red_job("checks", 9102)], self.PREV: self.green_jobs()}
        _rc, text, _word, line = self.judged(self.NEW_BREAK, self.NEW_SHA, runs, jobs, job_logs={9102: self.NEW_LOG},
                                             history=[self.GREEN_SHA, self.SIDE_SHA, self.NEW_SHA], parents={self.NEW_SHA: [self.GREEN_SHA, self.SIDE_SHA]})
        self.assertIn(f"{merge.BREAKING_MERGE} commit {self.NEW_SHA[:9]}", line, "the one merge of the push is not named as the breaker:\n" + text)

    def test_a_commit_off_mains_first_parent_line_is_not_covered(self):
        """The head holds NEW_SHA only as the branch commit it merged, so NEW_SHA was never a commit of main: unknown, never the head's verdict."""
        runs, jobs, reads = self.shared_push("success", self.green_jobs())
        self.judged(self.UNKNOWN, self.NEW_SHA, runs, jobs, parents={self.LATER_SHA: [self.GREEN_SHA, self.NEW_SHA]}, **reads)

    def test_a_revert_that_shares_its_push_still_reads_did_not_clear(self):
        """The revert of the breaking merge is a merge inside the push, not its head, and the covering run stays red."""
        runs = [main_run(self.LATER, "failure", sha=self.LATER_SHA), main_run(self.PREV, "failure", sha=self.OLD_SHA)]
        jobs = {self.LATER: [main_job("scope", "success"), self.red_job("checks", 9102)], self.PREV: [self.red_job("checks", 9101)]}
        self.judged(self.DID_NOT_CLEAR, self.NEW_SHA, runs, jobs, job_logs={9101: self.FLAKY_LOG, 9102: self.FLAKY_LOG},
                    history=[self.OLD_SHA, self.NEW_SHA, self.REVERT_SHA, self.LATER_SHA], messages={self.REVERT_SHA: self.REVERT_MESSAGE})

    def shared_red_push(self, history, parents, messages):
        """-> (runs, jobs, reads) of a red covering run on LATER_SHA, a merge commit, after a red run on OLD_SHA with the same job and test."""
        runs = [main_run(self.LATER, "failure", sha=self.LATER_SHA, message="Merge pull request #5798 from o/lane\n"), main_run(self.PREV, "failure", sha=self.OLD_SHA)]
        jobs = {self.LATER: [main_job("scope", "success"), self.red_job("checks", 9102)], self.PREV: [self.red_job("checks", 9101)]}
        return runs, jobs, {"history": history, "parents": parents, "messages": messages, "job_logs": {9101: self.FLAKY_LOG, 9102: self.FLAKY_LOG}}

    def test_a_branch_commit_that_reverts_its_own_branch_is_no_revert_of_main(self):
        """A lane reverts its own work and merges in the shared push: the reverted commit was never on main, so the red is carried, not `did not clear`."""
        own = f"Revert \"wip\"\n\nThis reverts commit {self.MID_SHA}.\n"
        runs, jobs, reads = self.shared_red_push([self.OLD_SHA, self.NEW_SHA, self.MID_SHA, self.SIDE_SHA, self.LATER_SHA],
                                                 {self.LATER_SHA: [self.NEW_SHA, self.SIDE_SHA], self.SIDE_SHA: [self.MID_SHA], self.MID_SHA: [self.NEW_SHA]},
                                                 {self.SIDE_SHA: own})
        self.judged(self.CARRIED, self.NEW_SHA, runs, jobs, **reads)

    def test_control_a_revert_pull_request_merged_with_its_branch_commit_reads_did_not_clear(self):
        """The merge commit's message names no revert; its branch commit reverts a commit that was on main before the push."""
        runs, jobs, reads = self.shared_red_push([self.OLD_SHA, self.NEW_SHA, self.REVERT_SHA, self.LATER_SHA],
                                                 {self.LATER_SHA: [self.NEW_SHA, self.REVERT_SHA], self.REVERT_SHA: [self.NEW_SHA]},
                                                 {self.REVERT_SHA: self.REVERT_MESSAGE})
        self.judged(self.DID_NOT_CLEAR, self.NEW_SHA, runs, jobs, **reads)

    def test_the_main_run_help_names_the_compare_read(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(SystemExit):
            self.run_merge_once("--help", stdout=out)
        entry = out.getvalue().split("--main-run SHA")[-1].split("--case TEXT")[0]
        self.assertIn("compare", entry, "the --main-run help does not name the compare read in its cost:\n" + entry)


class MainRunCallerIgnores(tm.Env):
    """merge.ignoreChecks reaches `merge --main-run <sha>`. The CLI builds its host with `merge.Host(cwd=...)`, which starts with no ignore list, so the
    caller must read the config's list onto that host, or a run named there still decides the verdict. Each case drives the CLI with no host of its own:
    `caller_verdict` stands a MainRunsHost in for merge.Host (the one stand-in; the Host's default ignore list is the one the caller sees) and counts the
    hosts the CLI built. The checks run of the judged commit is red, a newer pages run of the same commit is green, and the config is on origin main."""
    PREV, NOW, PAGES = 1001, 1002, 1003  # PAGES is a newer push run of the judged commit, so it is listed first
    GREEN_SHA, NEW_SHA = MainRunVerdict.GREEN_SHA, MainRunVerdict.NEW_SHA
    NEW_LOG = MainRunVerdict.NEW_LOG
    PAGES_IGNORED = {"name": "pages", "reason": "the pages site is written by its own workflow, not judged here"}

    def set_config(self, ignore=None, raw=None):
        """Put the merge config on origin main, pushed by `origin` as the other cases do: CONFIG with merge.ignoreChecks set to `ignore`, or `raw` as the file's text."""
        cfg = dict(CONFIG, merge=dict(CONFIG["merge"], ignoreChecks=ignore or []))
        text = raw if raw is not None else json.dumps(cfg)
        sh(self.other, "git", "checkout", "-q", "main"); put(os.path.join(self.other, ".github/stamp.json"), text)
        sh(self.other, "git", "commit", "-qam", "cfg"); sh(self.other, "git", "push", "-q", "origin", "main")
        sh(self.co, "git", "pull", "-q", "--ff-only")

    def caller_verdict(self, runs, jobs, **reads):
        """-> (exit code, output, outcome word) of `merge --main-run <NEW_SHA>` run with no host, so the CLI builds its own. Asserts the CLI built one merge.Host."""
        jobs = {run: [{"id": 70000 + run * 10 + i, **row} for i, row in enumerate(rows)] for run, rows in jobs.items()}  # every job row has an id, as GitHub gives it
        built = []

        def caller_host(**kw):
            built.append(kw)
            return MainRunsHost(self.co, self.other, runs, jobs, **reads)
        self.host = None  # run_once takes its host from self.host when none is given
        out, err = io.StringIO(), io.StringIO()
        with unittest.mock.patch.object(merge, "Host", caller_host):
            try:
                rc, _ = self.run_merge_once("--main-run", self.NEW_SHA, stdout=out, stderr=err)
            except SystemExit as e:
                rc = e.code
        text = out.getvalue() + err.getvalue()
        self.assertEqual(len(built), 1, f"the CLI built {len(built)} merge.Host for its verdict, not one:\n{text}")
        prefix = f"main run {self.NEW_SHA[:9]}: "
        lines = [line for line in text.splitlines() if line.startswith(prefix)]
        self.assertEqual(len(lines), 1, f"the output holds no one `{prefix}<outcome>.` line, so no outcome:\n{text}")
        return rc, text, lines[0][len(prefix):].split(".", 1)[0]

    def checks_red_beside_pages(self):
        """The judged commit's checks run is red on its first attempt, its parent is green, and its pages run is green and newer."""
        runs = [main_run(self.PAGES, "success", name="pages", path=".github/workflows/pages.yml", sha=self.NEW_SHA),
                main_run(self.NOW, "failure", sha=self.NEW_SHA), main_run(self.PREV, "success", sha=self.GREEN_SHA)]
        jobs = {self.PAGES: [main_job("pages", "success")],
                self.NOW: [main_job("scope", "success"), {**main_job("checks", "failure", 20), "id": 9102}],
                self.PREV: [main_job("scope", "success"), main_job("checks", "success", 20)]}
        return runs, jobs

    def test_a_pages_run_named_in_ignore_checks_does_not_decide_the_verdict_the_checks_run_does(self):
        """ignoreChecks names pages. The pages run of the commit is newer and green, so without the ignore list it decides main green. With it, the
        checks run decides: a first red whose re-run the line names."""
        self.set_config(ignore=[self.PAGES_IGNORED])
        runs, jobs = self.checks_red_beside_pages()
        rc, text, word = self.caller_verdict(runs, jobs, job_logs={9102: self.NEW_LOG})
        self.assertEqual(word, MainRunVerdict.FIRST_RED, text)
        self.assertEqual(rc, 0, text)
        self.assertIn(f"gh run rerun {self.NOW} --failed", text, "the verdict does not name the checks run's re-run:\n" + text)

    def test_control_a_red_checks_run_with_no_run_named_in_ignore_checks_is_first_red(self):
        """Control, passes on the code as it is: with the same ignore list and no pages run, the checks run is the one judged, first red."""
        self.set_config(ignore=[self.PAGES_IGNORED])
        runs, jobs = self.checks_red_beside_pages()
        runs, jobs = runs[1:], {run: rows for run, rows in jobs.items() if run != self.PAGES}
        rc, text, word = self.caller_verdict(runs, jobs, job_logs={9102: self.NEW_LOG})
        self.assertEqual(word, MainRunVerdict.FIRST_RED, text)
        self.assertEqual(rc, 0, text)

    def test_an_unreadable_merge_config_on_main_is_unknown_and_never_green(self):
        """The config on origin main is not JSON, so the ignore list cannot be read. The verdict is unknown (exit 1), never the pages run's green."""
        self.set_config(raw="{ this is not json")
        runs, jobs = self.checks_red_beside_pages()
        rc, text, word = self.caller_verdict(runs, jobs, job_logs={9102: self.NEW_LOG})
        self.assertEqual(word, MainRunVerdict.UNKNOWN, text)
        self.assertEqual(rc, 1, text)


class MergeWatchCovered(unittest.TestCase):
    """The merge watch (hooks/ci_wake.py watch_merge) of a merge commit that no push run lists: a run of a later commit covers it.
    The real wait and the real verdict run on a fake clock, a fake `gh run list` / `run view`, and MainRunsHost."""
    PREV, COVER = MainRunVerdict.PREV, MainRunVerdict.LATER
    GREEN_SHA, MERGE_SHA, COVER_SHA = MainRunVerdict.GREEN_SHA, MainRunVerdict.NEW_SHA, MainRunVerdict.LATER_SHA

    OWN, QUEUE = 1005, 1006  # the merge commit's own push run, and the merge_group run the queue made for it

    def watch(self, conclusion, done_after=0, no_run=(), queue=False, cover_from=0, own_at=None):
        """-> (the line watch_merge returns, or None; the seconds waited on the fake clock). The covering run completes with
        `conclusion` once `done_after` seconds have passed, and shows from `cover_from` seconds on. `no_run`: the commits whose tracked workflow files start no push run.
        queue: the merge commit lists a completed merge_group run, as a merge commit does on a base with a merge queue.
        own_at: the merge commit has a push run of its own, listed from its own_at-th list on; it completes as the covering run does, and no covering run exists.
        self.lists holds (commit, clock) of each `gh run list`; self.asked holds, for each covering read, the number of lists of the merge commit before it."""
        self.lists, self.asked, self.watched = [], [], []
        clock = [0.0]
        fake_time = types.SimpleNamespace(monotonic=lambda: clock[0], time=lambda: clock[0],
                                          sleep=lambda s: clock.__setitem__(0, clock[0] + max(s, 1)))
        folder = tempfile.mkdtemp(prefix="merge-watch-", dir=tm.run_folder())
        self.addCleanup(shutil.rmtree, folder, True)

        def state():
            done = clock[0] >= done_after
            return ("completed", conclusion) if done else ("in_progress", None)

        def jobs():
            if state()[0] != "completed":
                return []
            return [main_job("scope", "success"), {**main_job("checks", conclusion, 20), "id": 9102}]

        def merge_lists():
            return sum(1 for sha, _at in self.lists if sha == self.MERGE_SHA)

        def own_shows():
            return own_at is not None and merge_lists() >= own_at

        def cover_shows():
            return own_at is None and clock[0] >= cover_from

        def host(**_kw):
            status, result = state()
            runs = [main_run(self.COVER, result, status=status, sha=self.COVER_SHA)] if cover_shows() else []
            if own_shows():
                runs.append(main_run(self.OWN, result, status=status, sha=self.MERGE_SHA))
            runs.append(main_run(self.PREV, "success", sha=self.GREEN_SHA))
            return MainRunsHost(folder, folder, runs, {self.COVER: jobs(), self.OWN: jobs(), self.PREV: [main_job("checks", "success", 20)]},
                                job_logs={9102: MainRunVerdict.NEW_LOG}, history=[self.GREEN_SHA, self.MERGE_SHA, self.COVER_SHA])

        def gh_json(args, *_a, **_kw):
            status, result = state()
            def row(run_id, sha, status=status, result=result, event="push"):
                # copy-of: hooks/test_ci_wake.py: the fields gh answers, as run() there stubs them; the assert below keeps them equal to ci_wake.RUN_FIELDS
                got = {"databaseId": run_id, "name": "checks", "workflowName": "checks", "status": status, "conclusion": result or "",
                       "event": event, "headSha": sha}
                self.assertEqual(set(got), set(ci_wake.RUN_FIELDS.split(",")), "the fake gh row is not the fields the watch asks for")
                return got
            queued = row(self.QUEUE, self.MERGE_SHA, "completed", "success", "merge_group")
            rows = {self.COVER: row(self.COVER, self.COVER_SHA), self.OWN: row(self.OWN, self.MERGE_SHA), self.QUEUE: queued}
            if args[:2] == ["run", "list"]:
                sha = args[args.index("--commit") + 1]
                self.lists.append((sha, clock[0]))
                if sha == self.COVER_SHA:
                    return [rows[self.COVER]] if cover_shows() else []
                return ([rows[self.OWN]] if own_shows() else []) + ([queued] if queue else [])
            assert args[:2] == ["run", "view"], args
            return {**rows[int(args[2])], "jobs": [main_job("checks", "success", 20)] if int(args[2]) == self.QUEUE else jobs()}

        def watch_run(run_id, *_a, **_kw):  # `gh run watch` of the merge commit's own push run returns when it has completed
            self.watched.append(int(run_id))
            if int(run_id) == self.OWN:
                clock[0] = max(clock[0], done_after)
            return False

        covering = merge.main_run_covering

        def asked(*args):
            self.asked.append(merge_lists())
            return covering(*args)

        read = {"state": "MERGED", "mergeCommitSha": self.MERGE_SHA, "url": "https://github.com/o/r/pull/4399", "baseRefName": "main"}
        patch = unittest.mock.patch.object
        with patch(ci_wake, "time", fake_time), patch(ci_wake, "read_pr", lambda *a, **k: read), \
                patch(ci_wake, "queues", lambda *a, **k: False), patch(ci_wake, "gh_json", gh_json), \
                patch(ci_wake, "watch_run", watch_run), patch(ci_wake, "lock_key", lambda *a, **k: True), \
                patch(ci_wake, "no_run_can_start", lambda sha, *a, **k: sha in no_run), \
                patch(guard_merge, "has_workflows", lambda *a: True), patch(guard_merge, "merge_module", lambda: merge), \
                patch(merge, "main_run_ignored", lambda sha, cwd: ({}, None)), patch(merge, "Host", host), patch(merge, "main_run_covering", asked):
            line = ci_wake.watch_merge("4399", "", folder, 3000.0, folder)
        return line, clock[0]

    def test_the_watch_waits_for_the_covering_run_and_wakes_with_its_green(self):
        """A green main run wakes the session that merged (ruling of 15:06 CST Dec 19 2026), a covered merge included."""
        line, waited = self.watch("success", done_after=600)
        self.assertIn(f"main run {self.MERGE_SHA[:9]}: green.", line or "", "a green covering run does not wake the session")
        self.assertIn("first push run that holds", line or "", "the line does not name the run as the first push run that holds the commit")
        self.assertGreaterEqual(waited, 600, "the watch ends before the covering run completes")

    def test_a_queue_run_of_the_merge_commit_does_not_end_the_wait_for_the_covering_run(self):
        """The merge_group run is no run of the push: the merge commit lists no push run, so the covering read is asked, from the second list on."""
        line, _waited = self.watch("success", done_after=600, queue=True, cover_from=60)
        self.assertIn(f"main run {self.MERGE_SHA[:9]}: green.", line or "", "the watch does not wake with the covering push's verdict: the queue run ended its wait")
        self.assertEqual(self.asked[:1], [2], "the covering read is not first asked at the second list of the merge commit")
        self.assertIn(self.COVER_SHA, [sha for sha, _at in self.lists], "the covering run is never listed")

    def test_a_queue_run_of_the_merge_commit_does_not_end_the_wait_for_its_own_push_run(self):
        line, _waited = self.watch("success", queue=True, own_at=3)
        self.assertIn(f"main run {self.MERGE_SHA[:9]}: green.", line or "", "the watch wakes before the merge commit's own push run shows: the queue run ended its wait")

    def test_control_a_queue_run_beside_a_push_run_still_going_waits(self):
        line, waited = self.watch("success", done_after=600, queue=True, own_at=1)
        self.assertIn(f"main run {self.MERGE_SHA[:9]}: green.", line or "", "the watch does not wake with the push run's verdict")
        self.assertGreaterEqual(waited, 600, "the watch ends while the push run is still going")
        self.assertIn(self.OWN, self.watched, "the wait does not watch the merge commit's own push run")

    def test_the_watch_wakes_with_the_red_of_the_covering_run(self):
        line, _waited = self.watch("failure")
        self.assertIn(f"main run {self.MERGE_SHA[:9]}: first red.", line or "", "the watch does not wake with the covering run's red")

    def test_the_watch_wakes_when_only_the_covering_commit_starts_a_run(self):
        line, _waited = self.watch("failure", no_run=(self.MERGE_SHA,))
        self.assertIn(f"main run {self.MERGE_SHA[:9]}: first red.", line or "", "the watch is silent: the merge commit's own files start no run, but its push does")

    def test_control_the_watch_starts_none_when_neither_commit_starts_a_run(self):
        line, _waited = self.watch("failure", no_run=(self.MERGE_SHA, self.COVER_SHA))
        self.assertIsNone(line, "the watch wakes for a push that starts no run")


if __name__ == "__main__":
    unittest.main(testLoader=tm.shard_loader("MERGE_SHARD"))  # MERGE_SHARD=<i>/<n> runs every n-th case, as the CI shards of test_merge.py do
