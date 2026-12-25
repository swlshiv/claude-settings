#!/usr/bin/env python3
"""Pins for the Windows rest split and the Windows full shards on a ready pull request (R62, step ci-linux-windows-once).

The Windows rest suites run in the parallel jobs of WINDOWS_REST_JOBS, and all-jobs-passed and
ci-done need every one of them. Since the Nov 24 cut (owner, 21:19 CST Nov 24 2026) the held Windows shards start on a schedule
and a dispatch only: a ready pull request starts none of them, and its base jobs run the Windows slice. No held shard is dropped,
and each rest command runs in one job.

    python3 lint/test_windows_rest_split.py
"""
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_windows_split import (CHECKS, RECORDS_ONLY_CONDITION, SPEC_JOBS, SUITE_CONDITIONED_JOBS, all_jobs, eval_if,  # noqa: E402  the one home of the checks.yml reader
                                condition_problem, job_if_without_records, spec_conditioned, suite_names)
from all_jobs_passed_rules import needs_of  # noqa: E402  the one home of the needs reader
from test_windows_split import CHECKS_JOB, SUITE_FLAG, WINDOWS_GUARD_JOBS, WINDOWS_MERGE_JOBS, WINDOWS_MERGE_PARTS, eval_with  # noqa: E402  the one home of the merge and rest flags, the shard families, the merge part jobs and the flag evaluator
from test_windows_split import WINDOWS_REST_JOBS  # noqa: E402  the one home of the rest job family
from test_windows_split import PLACED_SHARDS, rest_flag  # noqa: E402  the one home of the shards placed in named jobs and of a step's flag
from test_windows_split import FULL_OFF_READY_PR, GUARD_JOB, GUARD_SLICE, SHARD_CMD, SLICE, WINDOWS_SHARDED_CMDS, key, shard_base  # noqa: E402  the one home of the step keys, the slice commands, the shard bases and the sharded family steps
from test_windows_split import PUSH_OFF_SHARDS, QUEUE_SHARDS, short_run_off  # noqa: E402  the one home of the daily-only and queue shard lists
from workflow_steps import job_block  # noqa: E402  the one home of the job parser

REST_PREFIX = "checks-windows-rest"
ALL_JOBS_PASSED = "all-jobs-passed"
CI_DONE = "ci-done"
# The Windows full shards that must stay in checks.yml: every shard past the first of the guard and merge families (SHARD_COUNTS).
# The held-shard case fails if one is dropped, which would leave its untagged cases unrun.
HELD_SHARDS = WINDOWS_GUARD_JOBS[1:] + WINDOWS_MERGE_JOBS[1:]
# The held shards that start on the daily alone. A queue shard (QUEUE_SHARDS) is held too, and starts like its base job.
DAILY_ONLY_SHARDS = PUSH_OFF_SHARDS
SKIP_EVENTS = ("push", "pull_request", "schedule", "workflow_dispatch")
# The Windows hook suites that take four minutes or more. One that runs whole shares a job with no other of them; the shards of
# one (PLACED_SHARDS) sit in different jobs, and may share a job with another suite's shard.
# copy-of: .github/workflows/checks.yml: which suites are long is a choice the workflow does not state, and the check refuses a name that it lacks
LONG_WINDOWS_SUITES = (
    "python lint/test_report_guard.py",
    "python hooks/test_session_start.py",
    "python lint/test_verdict.py",
    "python hooks/test_feedback_inbox.py",
    "python hooks/test_lease.py",
)
# The compile queue's suites that must run on Windows, where the Job Object CPU path is. Each runs in exactly one checks-windows-rest job.
# A later suite is one more line here. Exact run strings, so a python3 run in the ubuntu checks-hooks job does not count.
COMPILE_QUEUE_WINDOWS_SUITES = (
    "python hooks/test_compile_queue_cpu.py",
    "python hooks/test_lease.py",
)


def is_placed_shard(st):
    """True when step `st` runs a shard of a PLACED_SHARDS suite: it sets that suite's shard variable."""
    row = PLACED_SHARDS.get(st.get("run"))
    return row is not None and isinstance(st.get("env"), dict) and row[0] in st["env"]


def if_with_condition(raw, value, event, flag, draft=False):
    """eval_if of a step's raw if: with records_only_skip set to `value` and every other scope output set to `flag`. None is no
    if:, which GitHub reads as success(). eval_if sets every scope output to one value, so records_only_skip is pinned first."""
    pinned = (raw if raw is not None else "success()").replace("needs.scope.outputs.records_only_skip", repr(value))
    return eval_if(pinned, event, flag, draft=draft)


def pull_request_lint_steps():
    """The `name:` of each pull-request lint step of `checks`: the values of LINT_STEPS in lint/test_ci_scope.py, the one home of that list.
    Read at the call, so this file's import does not load test_ci_scope, which applies the test-run git opt-out to os.environ when it loads."""
    from test_ci_scope import LINT_STEPS
    return {step for steps in LINT_STEPS.values() for step in steps}


def open_events(name, st):
    """The events run step `st` of job `name` runs on with the records-only condition open, read after the Nov 24 cut (owner, 21:19 CST
    Nov 24 2026). The guard job's Windows slice runs on a ready pull request alone; the merge job's also runs on a merge queue run. A base job's full suite step, its sharded family steps
    (the prose judge and the main-run cases) and its whole-file steps (FULL_OFF_READY_PR), run on a push, a schedule and a dispatch, never on a ready pull request. A pull-request lint step of `checks` runs on a pull request alone: it reads base..HEAD
    through the base ref, which a push has none of. Every other step keeps all four events: a shard job past the first gates its start at
    the job level, which the held-shard case pins."""
    if name in (GUARD_JOB, "checks-windows-merge", *WINDOWS_MERGE_PARTS, *QUEUE_SHARDS):
        k = key(st)
        if k in (SLICE, GUARD_SLICE):
            return ("pull_request",)
        if k in (SHARD_CMD.get(shard_base(name) or name), *WINDOWS_SHARDED_CMDS) or k in FULL_OFF_READY_PR.get(name, ()):
            return ("push", "schedule", "workflow_dispatch")
    if name == CHECKS_JOB and st.get("name") in pull_request_lint_steps():
        return ("pull_request",)
    return SKIP_EVENTS


class WindowsRestSplit(unittest.TestCase):
    def setUp(self):
        with open(CHECKS, encoding="utf-8") as f:
            self.text = f.read()
        self.jobs = all_jobs(self.text)
        self.rest = sorted(name for name in self.jobs if name.startswith(REST_PREFIX))

    def test_the_windows_rest_jobs_are_exactly_the_listed_ones(self):
        # Named failure: a listed rest job is not in checks.yml, so its suites still wait in another job, or a rest job is in no list,
        # so the pins that read the list skip it.
        missing = sorted(set(WINDOWS_REST_JOBS) - set(self.rest))
        self.assertEqual(missing, [], f"these listed Windows rest jobs are not in checks.yml: {missing}")
        unlisted = sorted(set(self.rest) - set(WINDOWS_REST_JOBS))
        self.assertEqual(unlisted, [], f"these Windows rest jobs are not in WINDOWS_REST_FLAGS: {unlisted}")

    # Named failure: a whole suite of four minutes or more shares a job with another long suite, or two shards of one suite share a
    # job, so the merge queue waits for their sum.
    def test_the_long_windows_hook_suites_run_in_different_jobs(self):
        held = {name: [st for st in self.jobs[name]["steps"] if st.get("run") in LONG_WINDOWS_SUITES] for name in self.rest}
        absent = [cmd for cmd in LONG_WINDOWS_SUITES if not any(cmd == st["run"] for steps in held.values() for st in steps)]
        self.assertEqual(absent, [], f"these long suites run in no Windows rest job: {absent}")
        for name, steps in held.items():
            runs = [st["run"] for st in steps]
            with self.subTest(job=name):
                if not all(is_placed_shard(st) for st in steps):
                    self.assertLessEqual(len(runs), 1, f"{name} holds a whole long suite beside another long suite: {runs}")
                self.assertEqual(len(runs), len(set(runs)), f"{name} holds two shards of one long suite: {runs}")

    def test_each_rest_command_runs_in_one_windows_rest_job(self):
        steps = [st for name in self.rest for st in self.jobs[name]["steps"] if "run" in st]
        runs = [st["run"] for st in steps]
        # A repeat is a PLACED_SHARDS suite's alone, with every step of it a shard; placed_shard_problems holds its jobs and values.
        repeated = sorted({run for run in runs if runs.count(run) > 1
                           and not all(is_placed_shard(st) for st in steps if st["run"] == run)})
        self.assertEqual(repeated, [], f"these Windows rest commands run in more than one job: {repeated}")

    # The compile queue serves Windows as well as the Linux runners, so its suites must run in a Windows rest job. Named failure: a queue
    # suite runs in no checks-windows-rest job, or in more than one. The scope is asserted first: only Windows rest jobs are read, so a
    # match in checks-hooks cannot pass this test.
    def test_each_compile_queue_suite_runs_in_one_windows_rest_job(self):
        self.assertTrue(self.rest, "there are no checks-windows-rest jobs to hold the compile queue suites")
        for name in self.rest:
            self.assertEqual(self.jobs[name]["os"], "windows-latest", f"{name} is not a Windows job, so its suites do not run on Windows")
        for cmd in COMPILE_QUEUE_WINDOWS_SUITES:
            with self.subTest(command=cmd):
                homes = [name for name in self.rest if any(st.get("run") == cmd for st in self.jobs[name]["steps"])]
                if not homes:
                    self.fail(f"{cmd} runs in no checks-windows-rest job, so it does not run on Windows")
                self.assertEqual(len(homes), 1, f"{cmd} runs in {homes}, want exactly one checks-windows-rest job")

    def test_all_jobs_passed_and_ci_done_need_every_windows_rest_job(self):
        for fan_in in (ALL_JOBS_PASSED, CI_DONE):
            needs = needs_of(job_block(self.text, fan_in)) or []
            for name in self.rest:
                self.assertIn(name, needs, f"{fan_in} does not need {name}, so that job's result is not in the verdict")

    def test_every_held_windows_full_shard_is_still_in_checks_yml(self):
        for name in HELD_SHARDS:
            self.assertIn(name, self.jobs, f"{name} is missing: the Windows full shards are held, not dropped")

    # The Nov 24 cut (owner, 21:19 CST Nov 24 2026): the held shards start on a schedule and a dispatch, and a ready pull request starts
    # none of them. Named failure: a held shard still starts on a ready pull request, so the daily-only shape is not in checks.yml.
    def test_each_held_windows_full_shard_runs_on_the_daily_and_not_on_a_ready_pull_request(self):
        for name in HELD_SHARDS:
            expr = self.jobs.get(name, {}).get("if")
            self.assertIsNotNone(expr, f"{name} has no job-level if, so it cannot be held to the daily shape")
            body = job_if_without_records(short_run_off(expr))
            for event in ("schedule", "workflow_dispatch"):
                self.assertTrue(eval_if(body, event, "true", draft=False), f"{name} does not run on a {event}: if {expr}")
            if name in DAILY_ONLY_SHARDS:
                self.assertFalse(eval_if(body, "pull_request", "true", draft=False), f"{name} starts on a ready pull request: if {expr}")

    def test_a_draft_pull_request_runs_no_held_windows_full_shard(self):
        for name in DAILY_ONLY_SHARDS:
            expr = self.jobs.get(name, {}).get("if")
            self.assertIsNotNone(expr, f"{name} has no job-level if, so it would run on a draft pull request")
            self.assertFalse(eval_if(job_if_without_records(expr), "pull_request", "true", draft=True),
                             f"{name} runs on a draft pull request: if {expr}")


class RecordsOnlySkipCondition(unittest.TestCase):
    """The records-only skip's condition, read off checks.yml. The scope job declares the output. Each run step the spec conditions ends in
    the condition, is off when the condition is shut, and runs as today when it is open. A run step the spec does not condition carries no condition."""

    def setUp(self):
        with open(CHECKS, encoding="utf-8") as f:
            self.text = f.read()
        self.jobs = all_jobs(self.text)

    def run_steps(self, name):
        """The `run:` steps of job `name`. A job that is missing, or has no run step, fails here, by name."""
        self.assertIn(name, self.jobs, f"{name} is not a job in checks.yml")
        runs = [st for st in self.jobs[name]["steps"] if "run" in st]
        self.assertTrue(runs, f"{name} has no run step, so the condition has nothing to check")
        return runs

    def conditioned_steps(self):
        """(job, step) for each run step the spec conditions (spec_conditioned): every run step of CONDITIONED_JOBS, and each run step of
        SUITE_CONDITIONED_JOBS that runs a suite. A suite job that runs no suite fails here, by name."""
        out = []
        for name in SPEC_JOBS:
            suites = suite_names(self.text, name)
            if name in SUITE_CONDITIONED_JOBS:
                self.assertTrue(suites, f"{name} runs no suite, so the condition has nothing to check")
            out += [(name, st) for st in self.run_steps(name) if spec_conditioned(name, st, suites)]
        return out

    def unconditioned_steps(self):
        """(job, step) for each run step the spec does not condition: each run step of SUITE_CONDITIONED_JOBS that runs no suite."""
        out = []
        for name in SUITE_CONDITIONED_JOBS:
            suites = suite_names(self.text, name)
            out += [(name, st) for st in self.run_steps(name) if not spec_conditioned(name, st, suites)]
        return out

    def test_the_scope_job_declares_the_records_only_skip_output(self):
        block = job_block(self.text, "scope")
        self.assertIsNotNone(block, "checks.yml has no scope job")
        m = re.search(r"^      records_only_skip:[ \t]*(.*?)[ \t]*$", block, re.M)
        self.assertIsNotNone(m, "the scope job declares no records_only_skip output, so the condition reads an empty value")
        self.assertIn("steps.scope.outputs.records_only_skip", m.group(1),
                      f"the scope job's records_only_skip output reads {m.group(1)!r}, not steps.scope.outputs.records_only_skip")

    def test_each_conditioned_run_step_ends_in_the_condition(self):
        for name, st in self.conditioned_steps():
            label = st.get("name") or st["run"]
            with self.subTest(job=name, step=label):
                problem = condition_problem(name, st)
                self.assertIsNone(problem, problem)

    def test_each_unconditioned_run_step_carries_no_condition(self):
        for name, st in self.unconditioned_steps():
            label = st.get("name") or st["run"]
            with self.subTest(job=name, step=label):
                self.assertNotIn(RECORDS_ONLY_CONDITION, st.get("if") or "",
                                 f"{name} / {label} carries the records-only condition, which the spec does not give this step")

    def test_the_condition_turns_each_conditioned_run_step_off_on_every_event(self):
        for name, st in self.conditioned_steps():
            label = st.get("name") or st["run"]
            with self.subTest(job=name, step=label):
                runs_on = [f"{ev} flags={fl} draft={dr}" for ev in SKIP_EVENTS for fl in ("true", "false") for dr in (False, True)
                           if if_with_condition(st.get("if"), "true", ev, fl, draft=dr)]
                self.assertEqual(runs_on, [], f"{name} / {label} still runs with records_only_skip true: {runs_on}")

    # The control: with the condition open, each step runs on the events open_events gives it. The Nov 24 cut (owner, 21:19 CST Nov 24 2026)
    # moves the base jobs' full shard-1 step off a ready pull request and leaves its Windows slice on that event (the merge slice also runs on a merge queue run). Named failure: a full
    # Windows step runs on a ready pull request, or a slice runs on a push, a schedule or a dispatch.
    def test_each_conditioned_run_step_still_runs_when_the_condition_is_open(self):
        for name, st in self.conditioned_steps():
            label = st.get("name") or st["run"]
            with self.subTest(job=name, step=label):
                runs_on = [ev for ev in SKIP_EVENTS if if_with_condition(st.get("if"), "false", ev, "true")]
                self.assertEqual(sorted(runs_on), sorted(open_events(name, st)),
                                 f"{name} / {label} runs with the condition open on {runs_on}")


# Each merge and rest suite step reads its job's own scope flag, the step-level gate the gated
# Windows jobs use. checks-windows quotes it on its checkout:
#   if: ${{ needs.scope.outputs.checks_windows == 'true' || github.event_name != 'pull_request' }}
# So with the flag false a ready pull_request skips the step, and push, schedule and dispatch keep their rules. Each job still runs, so its
# result is success and all-jobs-passed reads it as a pass (lint/test_all_jobs_passed.py).
def suite_steps(job):
    return [st for st in job["steps"] if "run" in st]


def runs_flagged(job, st, values, default):
    """True when step `st` of `job` runs on a ready pull_request, with the scope outputs in `values` and `default` for every other one:
    the job's own if first, then the step's."""
    if job["if"] is not None and not eval_with(job["if"], "pull_request", values, default=default):
        return False
    return st.get("if") is None or eval_with(st["if"], "pull_request", values, default=default)


class MergeAndRestScopeFlags(unittest.TestCase):
    def setUp(self):
        with open(CHECKS, encoding="utf-8") as f:
            self.text = f.read()
        self.jobs = all_jobs(self.text)

    def test_each_merge_and_rest_job_is_in_checks_yml(self):
        for name in SUITE_FLAG:
            self.assertIn(name, self.jobs, f"{name} is not a job in checks.yml, so its flag gates nothing")

    def test_with_its_flag_false_a_ready_pull_request_skips_each_suite_step(self):
        # Named failure: a suite step still runs on a ready pull_request when its job's flag is false, so no flag gates it.
        for name, flag in SUITE_FLAG.items():
            self.assertIn(name, self.jobs, f"{name} is not a job in checks.yml, so its flag gates nothing")
            job = self.jobs[name]
            self.assertTrue(suite_steps(job), f"{name} has no suite step")
            for st in suite_steps(job):
                label = st.get("name") or st["run"]
                with self.subTest(job=name, step=label):
                    flag = rest_flag(name, key(st))
                    # records_only_short_run reads "false" too: at the default "true" it shuts the job, and no step's flag is read.
                    values = {"records_only_skip": "false", "records_only_short_run": "false", flag: "false"}
                    runs = runs_flagged(job, st, values, default="true")
                    self.assertFalse(runs, f"{name} / {label} runs on a ready pull_request with {flag} false: if {st.get('if')}")

    # The Nov 24 cut (owner, 21:19 CST Nov 24 2026): a ready pull_request starts no daily-only shard (checks-windows-merge-2 to -10), so its
    # flag alone runs nothing there. The base job's full suite step and its prose judge step are off on a ready pull_request, and its Windows
    # slice runs with the flag alone. Named failure: a daily-only shard or a full Windows step runs on a ready pull_request with only its flag set.
    def test_with_its_flag_alone_true_a_ready_pull_request_runs_the_slice_and_no_shard(self):
        for name, flag in SUITE_FLAG.items():
            self.assertIn(name, self.jobs, f"{name} is not a job in checks.yml, so its flag gates nothing")
            job = self.jobs[name]
            for st in suite_steps(job):
                label = st.get("name") or st["run"]
                with self.subTest(job=name, step=label):
                    flag = rest_flag(name, key(st))
                    runs = runs_flagged(job, st, {"records_only_skip": "false", flag: "true"}, default="false")
                    full_off = key(st) in FULL_OFF_READY_PR.get(name, ())
                    if shard_base(name) or key(st) in (SHARD_CMD.get(name), *WINDOWS_SHARDED_CMDS) or full_off:
                        self.assertFalse(runs, f"{name} / {label} runs on a ready pull_request with only {flag} true: if {st.get('if')}")
                    else:
                        self.assertTrue(runs, f"{name} / {label} does not run on a ready pull_request with only {flag} true: if {st.get('if')}")


if __name__ == "__main__":
    unittest.main()
