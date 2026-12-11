#!/usr/bin/env python3
"""clear_rule.clears, called directly: the job-level rules of the failed-run clear (the module docstring of clear_rule.py).

Run: python3 actions/ci-alarm/test_clear_rule.py. Stdlib unittest. Each case builds its workflow text in memory; no file is read or written.
"""
import contextlib
import json
import os
import pathlib
import sys
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import clear_rule  # noqa: E402  the one home of the failed-run clear, beside this file
sys.path.insert(0, os.path.join(HERE, "..", "..", "merge"))
import merge  # noqa: E402  the merge tool's Host: RedMainJudge checks the home against its real base_state

PUSH = "push"
RUNS_ON = "runs-on: ubuntu-latest"
STEPS = ["steps:", "  - run: echo ok"]


def job(name, conclusion):
    return {"name": name, "status": "completed", "conclusion": conclusion}


def workflow(*jobs):
    """A workflow file text: a header, then one block per job, given as (key, body lines). Each body line sits four spaces in, under its key."""
    lines = ["name: checks", "on: [push, schedule]", "jobs:"]
    for key, body in jobs:
        lines.append(f"  {key}:")
        lines.extend(f"    {line}" for line in body)
    return "\n".join(lines) + "\n"


def extra_workflow(*body):
    """A workflow text with `checks` and one job `extra`, whose body lines (the job's own if:, name: and comments) come first."""
    return workflow(("checks", [RUNS_ON, *STEPS]), ("extra", [RUNS_ON, *body, *STEPS]))


def runs(extra_name="extra"):
    """The red run and the newer push run as (R, N). The red run is a schedule run that failed on `checks`. The job `extra_name` was skipped
    there, and the newer push run skipped it too."""
    return [job("checks", "failure"), job(extra_name, "skipped")], [job("checks", "success"), job(extra_name, "skipped")]


class ClearRuleJobs(unittest.TestCase):
    R, N = runs()

    def test_a_multi_line_if_whose_continuation_names_the_push_event_keeps_the_job_needed(self):
        # The if: is one plain scalar over two lines, `... == 'pull_request'` then `|| ... == 'push'`, so it may run in a push run and stays
        # needed. Named failure: only the first line is read, so the job reads as pull_request-only and is left out.
        text = workflow(("checks", [RUNS_ON, *STEPS]),
                        ("extra", [RUNS_ON, "if: github.event_name == 'pull_request'", "  || github.event_name == 'push'", *STEPS]))
        self.assertFalse(clear_rule.clears(self.R, self.N, PUSH, text),
                         "a job whose if: may run in a push run must stay needed, so its skip in the push run blocks the clear")

    def test_a_single_line_if_naming_the_other_event_leaves_the_job_out(self):
        # Control for the case above: the same job with a one-line if: names pull_request only, so no push run runs it and the clear goes on.
        text = workflow(("checks", [RUNS_ON, *STEPS]),
                        ("extra", [RUNS_ON, "if: github.event_name == 'pull_request'", *STEPS]))
        self.assertTrue(clear_rule.clears(self.R, self.N, PUSH, text),
                        "a one-line if: that names only pull_request leaves the job out, so the skipped job does not block the clear")

    def test_a_windows_shard_with_the_daily_only_if_stays_needed_for_the_clear(self):
        # Ruling (owner, 21:19 CST Nov 24 2026): a Windows shard's job-level if is daily only (a schedule and a dispatch), with no `==`
        # clause. The clear reads it as needed, so a skipped shard in a push run blocks the clear: a Linux push never clears a red daily
        # shard. Control, green on the old code by design (the reader keeps a job whose if has no `==` clause); its guard is the mutant
        # run in the commit, not this case's red.
        name = "checks-windows-guard-2"
        text = workflow(("checks", [RUNS_ON, *STEPS]),
                        (name, [RUNS_ON, "if: ${{ (github.event_name != 'pull_request' && github.event_name != 'push') && "
                                "needs.scope.outputs.records_only_skip != 'true' }}", *STEPS]))
        R, N = runs(name)
        self.assertFalse(clear_rule.clears(R, N, PUSH, text),
                         "a daily-only shard skipped in a push run must stay needed, so the push run does not clear the red daily")

    def test_a_job_name_shared_by_two_jobs_keeps_the_job_needed(self):
        # `pq` has no name:, so its name is its key. `other` is named pq and its if: names pull_request only. The name maps to two jobs,
        # so it maps to no job and pq stays needed. Named failure: a name: match beats a key match, so `other` decides and pq is left out.
        r = [job("checks", "failure"), job("pq", "success")]
        n = [job("checks", "success"), job("pq", "skipped")]
        text = workflow(("checks", [RUNS_ON, *STEPS]),
                        ("pq", [RUNS_ON, *STEPS]),
                        ("other", ["name: pq", RUNS_ON, "if: ${{ github.event_name == 'pull_request' }}", *STEPS]))
        self.assertFalse(clear_rule.clears(r, n, PUSH, text),
                         "an ambiguous job name maps to no job, so the job named pq stays needed and its skip blocks the clear")

    def test_a_job_matched_by_its_own_key_with_an_other_event_if_is_left_out(self):
        # Control for the case above: no other job is named pq, so the key matches the one job, whose if: names pull_request only.
        r = [job("checks", "failure"), job("pq", "success")]
        n = [job("checks", "success"), job("pq", "skipped")]
        text = workflow(("checks", [RUNS_ON, *STEPS]),
                        ("pq", [RUNS_ON, "if: ${{ github.event_name == 'pull_request' }}", *STEPS]))
        self.assertTrue(clear_rule.clears(r, n, PUSH, text),
                        "a key match with a pull_request-only if: leaves the job out, so the skip does not block the clear")


class ClearRuleScanner(unittest.TestCase):
    """The job-level if: and name: reads of clear_rule.parse_jobs, and the rule that uses them. Each case asserts the read first, then the
    rule, so a red names the read that broke."""
    R, N = runs()

    def assert_read(self, text, want_if, want_name=None):
        got = clear_rule.parse_jobs(text)["extra"]
        self.assertEqual(got["if"], want_if, "the job-level if: of extra is read wrong")
        if want_name is not None:
            self.assertEqual(got["name"], want_name, "the name: of extra is read wrong")

    def test_an_opener_inside_a_quoted_string_does_not_cut_a_real_pull_request_test(self):
        # `#`, `//` and `/*` sit inside quotes. The if: is one && chain with a real pull_request test, so the job is left out.
        # Named failure: a comment cut at the opener truncates the if:, the read fails, and the job reads as needed.
        for opener in ("#", "//", "/*"):
            with self.subTest(opener=opener):
                want = f"github.head_ref != 'a {opener} b' && github.event_name == 'pull_request'"
                text = extra_workflow(f"if: {want}")
                self.assert_read(text, want)
                self.assertTrue(clear_rule.clears(self.R, self.N, PUSH, text),
                                "a real && pull_request test leaves the job out, so its skip in the push run does not block the clear")

    def test_an_opener_inside_a_quoted_string_keeps_the_job_when_a_real_or_follows(self):
        # The || after the quoted opener is a real OR, so the job may run in a push run and stays needed.
        # Named failure: a comment cut at the opener truncates the if:, the read fails, and the || is lost.
        for opener in ("#", "//", "/*"):
            with self.subTest(opener=opener):
                want = f"github.event_name == 'pull_request' && github.head_ref != 'a {opener} b' || github.event_name == 'push'"
                text = extra_workflow(f"if: {want}")
                self.assert_read(text, want)
                self.assertFalse(clear_rule.clears(self.R, self.N, PUSH, text),
                                 "a real || means the job may run in a push run, so it stays needed and its skip blocks the clear")

    def test_an_event_test_inside_a_quoted_literal_is_not_the_test(self):
        # The literal reads `github.event_name == 'pull_request'` but is only text inside a string, so the if: has no test and the job is kept.
        # Named failure: an event test searched for anywhere in the if: finds the literal, so the job is left out.
        for want in ("github.head_ref == 'github.event_name == ''pull_request'''",
                     "github.head_ref == 'x && github.event_name == ''pull_request'''"):
            with self.subTest(want=want):
                text = extra_workflow(f"if: {want}")
                self.assert_read(text, want)
                self.assertFalse(clear_rule.clears(self.R, self.N, PUSH, text),
                                 "an event test inside a quoted literal is not a test, so the job stays needed")

    def test_a_real_pull_request_test_beside_a_quoted_push_literal_leaves_the_job_out(self):
        # Control for the case above: the real pull_request test leaves the job out, whatever the literal says.
        want = "github.event_name == 'pull_request' && github.head_ref == 'github.event_name == ''push'''"
        text = extra_workflow(f"if: {want}")
        self.assert_read(text, want)
        self.assertTrue(clear_rule.clears(self.R, self.N, PUSH, text),
                        "a real && pull_request test leaves the job out, so its skip in the push run does not block the clear")

    def test_a_lone_quote_in_a_name_maps_the_job_and_leaves_it_out_on_its_test(self):
        # `Don't` is the job's name:, and its if: names pull_request only, so the job maps by name and is left out.
        # Named failure: a name with an unbalanced quote reads as no name, the job maps to nothing, and it stays needed.
        R, N = runs("Don't")
        want = "github.event_name == 'pull_request'"
        text = extra_workflow("name: Don't", f"if: {want}")
        self.assert_read(text, want, want_name="Don't")
        self.assertTrue(clear_rule.clears(R, N, PUSH, text),
                        "a job named Don't with a pull_request-only if: is left out, so its skip does not block the clear")

    def test_a_lone_quote_in_a_name_keeps_the_job_when_its_if_has_a_real_or(self):
        R, N = runs("Don't")
        want = "github.event_name == 'pull_request' || github.event_name == 'push'"
        text = extra_workflow("name: Don't", f"if: {want}")
        self.assert_read(text, want, want_name="Don't")
        self.assertFalse(clear_rule.clears(R, N, PUSH, text),
                         "a real || means the job may run in a push run, so it stays needed and its skip blocks the clear")

    def test_a_hash_inside_a_quoted_job_name_is_text_and_the_name_reads_whole(self):
        # `#` sits inside the quotes of name:, so it is text, not a comment: the name reads as `lint # docs`, and the if: reads too.
        # Named failure: a comment cut at the opener leaves `'lint` as the name, so the job maps to no name and its read fails.
        want = "github.event_name == 'pull_request'"
        text = extra_workflow("name: 'lint # docs'", f"if: {want}")
        self.assert_read(text, want, want_name="lint # docs")

    def test_a_lone_quote_in_plain_text_does_not_change_the_if_read(self):
        # A comment line and a trailing comment, each with a lone quote, around a pull_request-only if:. Both are text, so the if: reads as the test.
        # Named failure: a comment read as part of the if: makes it unreadable, so the job stays needed.
        want = "github.event_name == 'pull_request'"
        for body in (["# Don't run this on push", f"if: {want}"],
                     [f"if: {want} # Don't"]):
            with self.subTest(body=body[-1]):
                text = extra_workflow(*body)
                self.assert_read(text, want)
                self.assertTrue(clear_rule.clears(self.R, self.N, PUSH, text),
                                "a pull_request-only if: leaves the job out, so its skip does not block the clear")

    def test_a_block_scalar_if_whose_lines_join_to_a_real_or_keeps_the_job(self):
        # `>-` folds the body lines into one expression, so the || on the second line is a real OR and the job stays needed.
        # Named failure: only the first body line is read, so the job reads as pull_request-only and is left out.
        want = "github.event_name == 'pull_request' || github.event_name == 'push'"
        text = extra_workflow("if: >-", "  github.event_name == 'pull_request'", "  || github.event_name == 'push'")
        self.assert_read(text, want)
        self.assertFalse(clear_rule.clears(self.R, self.N, PUSH, text),
                         "a real || means the job may run in a push run, so it stays needed and its skip blocks the clear")

    def test_a_block_scalar_if_whose_pull_request_test_is_on_a_later_line_leaves_the_job_out(self):
        # The real pull_request test is the second line's && conjunct, so the job is left out.
        # Named failure: only the first body line is read, so the test is missed and the job stays needed.
        want = "github.ref != 'x' && github.event_name == 'pull_request'"
        text = extra_workflow("if: >-", "  github.ref != 'x'", "  && github.event_name == 'pull_request'")
        self.assert_read(text, want)
        self.assertTrue(clear_rule.clears(self.R, self.N, PUSH, text),
                        "a real && pull_request test leaves the job out, so its skip in the push run does not block the clear")

    def test_a_block_scalar_keeps_a_quoted_opener_before_a_real_or(self):
        # In a block scalar `#` is text, and the || after the quoted opener is a real OR, so the job stays needed.
        # Named failure: only the first body line is read, so the || is missed and the job reads as pull_request-only.
        want = "github.event_name == 'pull_request' && github.head_ref != ' #' || github.event_name == 'push'"
        text = extra_workflow("if: >-", "  github.event_name == 'pull_request' && github.head_ref != ' #'", "  || github.event_name == 'push'")
        self.assert_read(text, want)
        self.assertFalse(clear_rule.clears(self.R, self.N, PUSH, text),
                         "a real || means the job may run in a push run, so it stays needed and its skip blocks the clear")

    def test_a_pull_request_test_in_a_parenthesized_and_group_leaves_the_job_out(self):
        # `(A && github.event_name == 'pull_request')` is a conjunct of the whole if:, so the job runs only in a pull_request run.
        # Named failure: the group reads as one opaque conjunct, so the job stays needed and the push run's skip blocks the clear.
        want = "(!cancelled() && github.event_name == 'pull_request') && github.head_ref != 'x'"
        text = extra_workflow(f"if: {want}")
        self.assert_read(text, want)
        self.assertTrue(clear_rule.clears(self.R, self.N, PUSH, text),
                        "a pull_request test inside a parenthesized && group is a conjunct of the whole, so the job is left out and the push run clears")

    def test_an_or_inside_a_parenthesized_group_keeps_the_job_needed(self):
        # `(A || github.event_name == 'pull_request')` may be true in a push run, so the job stays needed and its skip blocks the clear.
        # Named failure: a fix that reads each event test inside a group as a conjunct, whatever the operator, leaves the job out.
        want = "(!cancelled() || github.event_name == 'pull_request') && github.head_ref != 'x'"
        text = extra_workflow(f"if: {want}")
        self.assert_read(text, want)
        self.assertFalse(clear_rule.clears(self.R, self.N, PUSH, text),
                         "an || inside a parenthesized group may run in a push run, so the job stays needed and its skip blocks the clear")


class ClearRuleNightly(unittest.TestCase):
    """R61 part 3: how a skipped nightly is classified. Controls: each holds on the rule as it stands, since a job whose `!=`
    if can run in the newer run is kept needed, and its skip there blocks the clear. They pin the classification the gate
    relies on: a skipped nightly never supersedes a red one."""
    MAC_IF = "if: ${{ github.event_name != 'push' }}"
    SKIP_IF = "if: ${{ github.event_name == 'schedule' }}"

    def test_a_skipped_nightly_behind_a_green_skip_does_not_clear_a_red_macos_nightly(self):
        # The red nightly failed checks-macos. The newer scheduled run's gate read skip: its checks-macos and checks were skipped,
        # and only the gate passed. Named failure: the skipped jobs read as passed, and the skipped run clears the red one.
        r = [job("checks-macos", "failure"), job("nightly-skip", "success"), job("checks", "success")]
        n = [job("nightly-skip", "success"), job("checks-macos", "skipped"), job("checks", "skipped")]
        text = workflow(("nightly-skip", ["runs-on: ubuntu-latest", self.SKIP_IF, *STEPS]),
                        ("checks", [RUNS_ON, *STEPS]),
                        ("checks-macos", ["runs-on: macos-latest", self.MAC_IF, *STEPS]))
        self.assertFalse(clear_rule.clears(r, n, "schedule", text),
                         "a skipped nightly cleared a red macOS nightly: its skipped jobs must not read as passed")

    def test_a_green_push_run_with_the_macos_job_skipped_does_not_clear_a_red_macos_nightly(self):
        # The push run skips checks-macos at job level (its != 'push' if). That job may run in a PR or a schedule run, so it stays
        # needed here, and its skip in the push run blocks the clear. Named failure: the push guard leaves the job out.
        r = [job("checks-macos", "failure"), job("checks", "success")]
        n = [job("checks", "success"), job("checks-macos", "skipped")]
        text = workflow(("checks", [RUNS_ON, *STEPS]), ("checks-macos", ["runs-on: macos-latest", self.MAC_IF, *STEPS]))
        self.assertFalse(clear_rule.clears(r, n, PUSH, text),
                         "a green push run cleared a red macOS nightly: the != push job was left out, so its skip read as passed")

    def test_a_push_run_whose_only_running_job_is_push_skip_does_not_clear_a_red_macos_nightly(self):
        # The red nightly failed checks-macos. The newer push run's push-skip job said skip, so push-skip is the one job that ran,
        # and it passed; checks-macos, checks and nightly-skip were skipped. The run reads green, but the red job did not pass.
        # Named failure: the green push-skip job reads as a passed run, and the push run clears the red nightly.
        push_skip_if = "if: ${{ github.event_name == 'push' }}"
        r = [job("checks-macos", "failure"), job("checks", "success"), job("nightly-skip", "success")]
        n = [job("push-skip", "success"), job("checks-macos", "skipped"), job("checks", "skipped"), job("nightly-skip", "skipped")]
        text = workflow(("nightly-skip", ["runs-on: ubuntu-latest", self.SKIP_IF, *STEPS]),
                        ("push-skip", ["runs-on: ubuntu-latest", push_skip_if, *STEPS]),
                        ("checks", [RUNS_ON, *STEPS]),
                        ("checks-macos", ["runs-on: macos-latest", self.MAC_IF, *STEPS]))
        self.assertFalse(clear_rule.clears(r, n, PUSH, text),
                         "a push run with only push-skip running cleared a red macOS nightly: the skipped red job read as passed")


class DailyRedClear(unittest.TestCase):
    """Owner page item 880 (11:53 CST Nov 15): a push starts no Windows or mutation job, since their job-level if is
    `github.event_name != 'push'`, and the daily scheduled run runs them. A red daily is cleared only by a run that passed every such
    job. A green dispatch run does. A Linux-only push run does not, and neither does a push run whose suite jobs were all skipped.
    The rule is unchanged (clear_rule.py is the one home), so these cases hold on the rule as it stands and pin the new job shape."""
    DAILY_IF = "if: ${{ github.event_name != 'push' }}"  # the job-level if of a Windows or mutation job from item 880
    TEXT = workflow(("checks", [RUNS_ON, *STEPS]),
                    ("checks-windows-merge-3", ["runs-on: windows-latest", DAILY_IF, *STEPS]),
                    ("checks-mutate-guard", ["runs-on: ubuntu-latest", DAILY_IF, *STEPS]))
    R = [job("checks", "success"), job("checks-windows-merge-3", "failure"), job("checks-mutate-guard", "success")]

    def test_a_linux_only_green_push_run_does_not_clear_a_red_daily(self):
        # Named failure: the != push Windows job is left out of the push run's need, so its skip there reads as passed.
        n = [job("checks", "success"), job("checks-windows-merge-3", "skipped"), job("checks-mutate-guard", "skipped")]
        self.assertFalse(clear_rule.clears(self.R, n, PUSH, self.TEXT),
                         "a Linux-only green push run cleared a red daily: its skipped Windows job read as passed")

    def test_a_linux_only_green_push_run_does_not_clear_a_red_mutation_job(self):
        # Named failure: the != push mutation job is left out of the push run's need, so its skip there reads as passed.
        r = [job("checks", "success"), job("checks-windows-merge-3", "success"), job("checks-mutate-guard", "failure")]
        n = [job("checks", "success"), job("checks-windows-merge-3", "skipped"), job("checks-mutate-guard", "skipped")]
        self.assertFalse(clear_rule.clears(r, n, PUSH, self.TEXT),
                         "a Linux-only green push run cleared a red mutation job: its skipped mutation job read as passed")

    def test_a_proven_push_run_with_every_suite_job_skipped_does_not_clear_a_red_daily(self):
        # Named failure: push-skip and scope read as the verdict, and the skipped suite jobs read as passed.
        n = [job("push-skip", "success"), job("scope", "skipped"), job("checks", "skipped"),
             job("checks-windows-merge-3", "skipped"), job("checks-mutate-guard", "skipped")]
        self.assertFalse(clear_rule.clears(self.R, n, PUSH, self.TEXT),
                         "a proven push run with its suite jobs skipped cleared a red daily: skipped is no pass")

    def test_a_green_push_run_that_skips_the_windows_and_mutation_jobs_does_not_clear_a_linux_red_daily(self):
        # The red job is a Linux job, so step one (red_stays) finds nothing: the rule reads the workflow and decides. The Windows and
        # mutation jobs are not red in the daily, and their != push guard keeps them needed, so the push run's skip of them blocks the clear.
        # Named failure: a rule that leaves a != push job out of the need reads the skip as passed, and the Linux-only push run clears the daily.
        r = [job("checks", "failure"), job("checks-windows-merge-3", "success"), job("checks-mutate-guard", "success")]
        n = [job("checks", "success"), job("checks-windows-merge-3", "skipped"), job("checks-mutate-guard", "skipped")]
        self.assertFalse(clear_rule.clears(r, n, PUSH, self.TEXT),
                         "a Linux-only green push run cleared a red Linux job of the daily: its skipped != push jobs were left out of the need")

    def test_a_green_dispatch_run_with_every_job_of_the_daily_clears_it(self):
        # Control: a dispatch runs every job, so every job the daily needed passed in it, and the red daily is lifted.
        n = [job("checks", "success"), job("checks-windows-merge-3", "success"), job("checks-mutate-guard", "success")]
        self.assertTrue(clear_rule.clears(self.R, n, "workflow_dispatch", self.TEXT),
                        "a green dispatch run with every job of the red daily passed did not clear it")


class EmptyRun(unittest.TestCase):
    """clear_rule.empty_without_evidence: a green run of the push group that ran no suite job and carries no evidence is no verdict."""
    EMPTY = [job("push-skip", "success"), job("scope", "success"), job("checks", "skipped"), job("checks-macos", "skipped")]
    EVIDENCE = [job("push-skip", "success"), job("scope", "skipped"), job("checks", "skipped"), job("checks-macos", "skipped")]

    def test_a_push_run_with_every_suite_job_skipped_and_scope_run_is_empty(self):
        self.assertTrue(clear_rule.empty_without_evidence(self.EMPTY, PUSH))

    def test_a_push_run_whose_push_skip_succeeded_and_scope_was_skipped_carries_evidence(self):
        self.assertFalse(clear_rule.empty_without_evidence(self.EVIDENCE, PUSH))

    def test_a_dispatch_run_never_carries_evidence_even_with_jobs_shaped_like_it(self):
        self.assertTrue(clear_rule.empty_without_evidence(self.EVIDENCE, "workflow_dispatch"))

    def test_a_dispatch_run_with_no_suite_job_is_empty(self):
        self.assertTrue(clear_rule.empty_without_evidence([job("scope", "success"), job("checks", "skipped")], "workflow_dispatch"))

    def test_one_suite_job_that_succeeded_makes_the_run_not_empty(self):
        self.assertFalse(clear_rule.empty_without_evidence([*self.EMPTY[:3], job("checks-macos", "success")], PUSH))

    def test_a_matrix_job_that_succeeded_makes_the_run_not_empty(self):
        self.assertFalse(clear_rule.empty_without_evidence([*self.EMPTY, job("checks-windows (shard 1)", "success")], PUSH))

    def test_a_suite_job_that_was_cancelled_or_is_still_going_is_not_a_suite_that_ran(self):
        self.assertTrue(clear_rule.empty_without_evidence([*self.EMPTY[:2], job("checks", "cancelled")], PUSH))
        self.assertTrue(clear_rule.empty_without_evidence([*self.EMPTY[:2], {"name": "checks", "status": "in_progress", "conclusion": None}], PUSH))

    def test_the_nightly_skip_job_is_bookkeeping_and_makes_no_suite_that_ran(self):
        # nightly-skip has no job-level if, so it concludes success on every push run of checks.yml.
        # Named failure: it reads as a suite job that succeeded, and an empty push run reads as a verdict.
        shape = [job("nightly-skip", "success"), job("push-skip", "success"), job("scope", "success"), job("checks", "skipped")]
        self.assertTrue(clear_rule.empty_without_evidence(shape, PUSH))

    def test_a_push_skip_that_ran_with_scope_success_has_no_evidence(self):
        self.assertTrue(clear_rule.empty_without_evidence([job("push-skip", "success"), job("scope", "success")], PUSH))

    def test_a_scope_skipped_with_no_push_skip_job_has_no_evidence(self):
        self.assertTrue(clear_rule.empty_without_evidence([job("scope", "skipped"), job("checks", "skipped")], PUSH))

    def test_a_push_skip_that_failed_is_no_evidence(self):
        self.assertTrue(clear_rule.empty_without_evidence([job("push-skip", "failure"), job("scope", "skipped")], PUSH))

    def test_a_run_with_no_jobs_is_empty_without_evidence(self):
        self.assertTrue(clear_rule.empty_without_evidence([], PUSH))

    def test_the_bookkeeping_names_are_exact_not_prefixes(self):
        self.assertFalse(clear_rule.empty_without_evidence([*self.EMPTY[:2], job("scope-check", "success")], PUSH))

    def test_the_rule_judges_the_push_group_of_events_json_and_not_the_schedule(self):
        with open(clear_rule.EVENTS_FILE, encoding="utf-8") as f:
            events = json.load(f)
        self.assertEqual(clear_rule.rule_events(), sorted(e for e, g in events.items() if g == events["push"]))
        self.assertNotIn("schedule", clear_rule.rule_events())


WF_CHECKS = ".github/workflows/checks.yml"
WF_LINKS = ".github/workflows/links.yml"
FLOWS = {WF_CHECKS, WF_LINKS}
CHECKS_TEXT = workflow(("checks", [RUNS_ON, *STEPS]))  # the file at every head: no job has an if:, so no job of a red run is left out
TIME_FMT = "%Y-%m-%dT%H:%M:%SZ"
START = datetime(2026, 11, 24, 10, 0, tzinfo=timezone.utc)  # a fixed start: a job's minutes come from its rows, never from the clock


def page_run(rid, conclusion, event=PUSH, name="checks", path=WF_CHECKS, status="completed", attempt=1):
    """A run as the runs API lists it. Its head is its id as 40 hex digits, so each run has its own commit."""
    return {"id": rid, "name": name, "path": path, "event": event, "status": status, "conclusion": conclusion,
            "run_attempt": attempt, "head_sha": f"{rid:040x}", "html_url": f"https://example.invalid/runs/{rid}"}


def job_row(name, conclusion, status="completed", minutes=None, runner_id=None, steps=None):
    """A job as the jobs API lists it. `minutes` sets its start and end, the two times a cap is judged on. `runner_id` and `steps` are the two
    fields job_started reads: a job that ran has a runner, and a job a cancel replaced has runner 0 and no steps."""
    row = {"name": name, "status": status, "conclusion": conclusion, "html_url": f"https://example.invalid/jobs/{name}"}
    if minutes is not None:
        row["started_at"] = START.strftime(TIME_FMT)
        row["completed_at"] = (START + timedelta(minutes=minutes)).strftime(TIME_FMT)
    if runner_id is not None:
        row["runner_id"] = runner_id
    if steps is not None:
        row["steps"] = steps
    return row


@contextlib.contextmanager
def caps_read_as(caps):
    """Host.buckets reads each job's cap from the checkout's workflow files. Here the checkout's caps are `caps`, the same dict the home takes."""
    with mock.patch.object(merge, "workflow_dir", return_value=pathlib.Path(HERE)), mock.patch.object(merge, "job_caps", return_value=caps):
        yield


class ScriptedHost(merge.Host):
    """The real Host.base_state and Host.red_jobs over scripted REST: `page` is the runs list the API returns, `jobs` maps a run id to its job rows,
    and every workflow file reads as CHECKS_TEXT. Nothing is fetched."""
    def __init__(self, page, jobs):
        self.required, self.ignore, self.cwd, self.warned = "protection", {}, HERE, set()
        self.base_facts = None
        self.page, self.jobs = page, jobs

    def api(self, rel, *extra, method="GET", fields=None, **kw):
        if rel == "actions/runs":
            return 0, json.dumps({"workflow_runs": self.page})
        if rel.startswith("contents/"):
            return 0, CHECKS_TEXT
        raise AssertionError(f"the scripted host has no read for {rel}")

    def pages(self, rel, key=None, fields=None, **kw):
        return self.jobs[int(rel.split("/")[2])]


def base_judgment(page, jobs, caps=None):
    """base_state's verdict and red runs on a scripted host: (verdict, [(run id, red job names)]). This is the oracle the home is checked against."""
    host = ScriptedHost(page, jobs)
    with caps_read_as(caps or {}):
        verdict, _detail = host.base_state("main", FLOWS)
    facts = host.base_facts or {"red_ids": [], "red_jobs": []}
    return verdict, [(rid, list(names)) for rid, names in zip(facts["red_ids"], facts["red_jobs"])]


class RedMainJudge(unittest.TestCase):
    """The red-main judgment moves from merge.py base_state into clear_rule.judge_main (decision no-merge-onto-red-main). Each case runs one page
    through base_state on the real Host (ScriptedHost) and through the home; the verdict and the red runs must agree. A missing home is an
    assert, so each case is red on the old code for the one cause: there is no home yet."""

    def judge_home(self):
        judge = getattr(clear_rule, "judge_main", None)
        self.assertTrue(callable(judge), "clear_rule has no judge_main: base_state still judges main in merge.py")
        return judge

    def judge_fixed(self, page, jobs, caps=None):
        """The home's (verdict, [(run id, red job names)]) for a page, read from clear_rule alone. The fixed cases pin their answer by hand, never base_state."""
        verdict, red = self.judge_home()(page, FLOWS, set(), caps or {}, lambda r: jobs.get(r["id"]), lambda r: CHECKS_TEXT)
        return verdict, [(rid, list(names)) for rid, names in red]

    def assert_same_judgment(self, page, jobs, caps=None):
        judge = self.judge_home()
        verdict, red = judge(page, FLOWS, set(), caps or {}, lambda r: jobs.get(r["id"]), lambda r: CHECKS_TEXT)
        self.assertEqual((verdict, [(rid, list(names)) for rid, names in red]), base_judgment(page, jobs, caps),
                         "judge_main gives a different verdict or red runs than base_state on the same page")

    def test_a_newest_completed_run_that_passed_judges_as_base_state_does(self):
        self.assert_same_judgment([page_run(2, "success")], {2: [job_row("scope", "success"), job_row("checks", "success")]})

    def test_a_red_job_in_the_newest_run_judges_as_base_state_does(self):
        self.assert_same_judgment([page_run(2, "failure")], {2: [job_row("scope", "success"), job_row("checks", "failure")]})

    def test_a_failed_run_with_no_red_job_judges_as_base_state_does(self):
        self.assert_same_judgment([page_run(2, "failure")], {2: [job_row("scope", "success")]})

    def test_an_unfinished_first_attempt_is_passed_over_for_the_older_run(self):
        self.assert_same_judgment([page_run(3, None, status="in_progress"), page_run(2, "success")],
                                  {3: [job_row("checks", None, status="in_progress")], 2: [job_row("checks", "success")]})

    def test_a_re_run_in_flight_judges_as_base_state_does(self):
        self.assert_same_judgment([page_run(3, None, status="in_progress", attempt=2), page_run(2, "success")],
                                  {3: [job_row("checks", None, status="in_progress")], 2: [job_row("checks", "success")]})

    def test_a_cancelled_run_with_no_red_job_judges_as_base_state_does(self):
        self.assert_same_judgment([page_run(3, "cancelled"), page_run(2, "success")],
                                  {3: [job_row("scope", "success"), job_row("checks", "cancelled")],
                                   2: [job_row("scope", "success"), job_row("checks", "success")]})

    def test_a_cancelled_run_cleared_by_a_newer_run_of_another_group_judges_as_base_state_does(self):
        self.assert_same_judgment([page_run(4, "success", event="schedule"), page_run(3, "cancelled")],
                                  {4: [job_row("scope", "success"), job_row("checks", "success")],
                                   3: [job_row("scope", "success"), job_row("checks", "cancelled")]})

    def test_an_empty_push_run_is_passed_over_for_the_older_red_run(self):
        self.assert_same_judgment([page_run(3, "success"), page_run(2, "failure")],
                                  {3: [job_row("scope", "success")], 2: [job_row("scope", "success"), job_row("checks", "failure")]})

    def test_a_push_run_proven_by_push_skip_counts_green_over_an_older_red_run(self):
        self.assert_same_judgment([page_run(3, "success"), page_run(2, "failure")],
                                  {3: [job_row("push-skip", "success"), job_row("scope", "skipped"), job_row("checks", "skipped")],
                                   2: [job_row("checks", "failure")]})

    def test_a_red_run_of_one_workflow_file_is_not_hidden_by_a_newer_green_run_of_another(self):
        self.assert_same_judgment([page_run(4, "success", name="links", path=WF_LINKS), page_run(3, "failure"), page_run(2, "success")],
                                  {4: [job_row("checks", "success")],
                                   3: [job_row("scope", "success"), job_row("checks", "failure")],
                                   2: [job_row("scope", "success"), job_row("checks", "success")]})

    def test_a_newer_push_run_that_skipped_the_red_schedule_job_does_not_clear_it(self):
        self.assert_same_judgment([page_run(3, "success", event=PUSH), page_run(2, "failure", event="schedule")],
                                  {3: [job_row("scope", "success"), job_row("checks", "skipped")],
                                   2: [job_row("scope", "success"), job_row("checks", "failure")]})

    def test_a_newer_push_run_that_passed_the_red_schedule_jobs_clears_it(self):
        self.assert_same_judgment([page_run(3, "success", event=PUSH), page_run(2, "failure", event="schedule")],
                                  {3: [job_row("scope", "success"), job_row("checks", "success")],
                                   2: [job_row("scope", "success"), job_row("checks", "failure")]})

    def test_an_empty_page_judges_as_base_state_does(self):
        self.assert_same_judgment([], {})

    def test_a_full_page_of_green_runs_judges_as_base_state_does(self):
        page = [page_run(rid, "success") for rid in range(merge.MAIN_RUNS_READ, 0, -1)]
        self.assert_same_judgment(page, {rid: [job_row("scope", "success"), job_row("checks", "success")] for rid in range(1, merge.MAIN_RUNS_READ + 1)})

    def test_a_cancelled_run_whose_job_hit_its_cap_judges_as_base_state_does_with_the_cap(self):
        jobs = {2: [job_row("scope", "success"), job_row("checks-macos", "cancelled", minutes=30)]}
        self.assert_same_judgment([page_run(2, "cancelled")], jobs, caps={"checks-macos": 20})

    def test_the_same_cancelled_run_with_no_cap_judges_as_base_state_does(self):
        jobs = {2: [job_row("scope", "success"), job_row("checks-macos", "cancelled", minutes=30)]}
        self.assert_same_judgment([page_run(2, "cancelled")], jobs)

    def test_the_red_job_names_are_the_names_host_red_jobs_gives(self):
        judge_names = getattr(clear_rule, "red_job_names", None)
        self.assertTrue(callable(judge_names), "clear_rule has no red_job_names: Host.red_jobs still decides which jobs are red in merge.py")
        rows = [job_row("passes", "success"), job_row("neutral", "neutral"), job_row("skipped", "skipped"), job_row("fails", "failure"),
                job_row("timed-out", "timed_out"), job_row("cancelled", "cancelled"), job_row("cap", "cancelled", minutes=30),
                job_row("running", None, status="in_progress")]
        caps = {"cap": 20}
        with caps_read_as(caps):
            _got, _red, want = ScriptedHost([], {}).red_jobs(rows)
        self.assertEqual(judge_names(rows, caps), want, "red_job_names and Host.red_jobs name different red jobs")

    def test_fixed_a_newest_run_that_passed_judges_green_with_no_red_run(self):
        self.assertEqual(self.judge_fixed([page_run(2, "success")], {2: [job_row("scope", "success"), job_row("checks", "success")]}),
                         ("green", []), "a newest run that passed is not green with no red run")

    def test_fixed_a_red_job_in_the_newest_run_judges_red_with_that_job_named(self):
        self.assertEqual(self.judge_fixed([page_run(2, "failure")], {2: [job_row("scope", "success"), job_row("checks", "failure")]}),
                         ("red", [(2, ["checks"])]), "a red job in the newest run is not red, named by that job")

    def test_fixed_a_cancelled_run_with_no_red_job_judges_unknown_with_no_red_run(self):
        self.assertEqual(self.judge_fixed([page_run(2, "cancelled")], {2: [job_row("scope", "success"), job_row("checks", "cancelled")]}),
                         ("unknown", []), "a cancelled run with no red job is not unknown with no red run")

    def test_fixed_a_re_run_in_flight_above_an_older_green_run_judges_unknown(self):
        self.assertEqual(self.judge_fixed([page_run(3, None, status="in_progress", attempt=2), page_run(2, "success")],
                                          {3: [job_row("checks", None, status="in_progress")], 2: [job_row("checks", "success")]}),
                         ("unknown", []), "a re-run in flight above a green run does not make main unknown")

    def test_fixed_an_empty_green_push_run_above_an_older_red_push_run_leaves_that_red_run_standing(self):
        self.assertEqual(self.judge_fixed([page_run(3, "success"), page_run(2, "failure")],
                                          {3: [job_row("scope", "success")], 2: [job_row("scope", "success"), job_row("checks", "failure")]}),
                         ("red", [(2, ["checks"])]), "an empty green push run hides the older red push run")

    # Superseded runs (decision test-strategy-reset, line 28, as rewritten by the replaced-runs lane). A push run cancelled before any job
    # started is superseded when a newer run of its file and group is on the page, in any status. The judge steps over it, as it steps over
    # an empty run. Shape assumed by these cases, unmeasured on GitHub: a replaced run has no job rows; a job that started has started_at.
    def test_the_superseded_test_has_one_home_in_clear_rule(self):
        """One home for "superseded": the judge, push-skip's base walk and `merge --main-run` all ask clear_rule.superseded_run. The test fails until that home exists."""
        self.assertTrue(callable(getattr(clear_rule, "superseded_run", None)),
                        "clear_rule has no superseded_run: each reader still judges a cancelled run alone")

    def test_fixed_a_cancelled_run_with_no_job_that_a_newer_run_replaced_passes_over_to_the_green_run_below(self):
        page = [page_run(4, None, status="in_progress"), page_run(3, "cancelled"), page_run(2, "cancelled"), page_run(1, "success")]
        jobs = {3: [], 2: [], 1: [job_row("scope", "success"), job_row("checks", "success")]}
        self.assertEqual(self.judge_fixed(page, jobs), ("green", []),
                         "a cancelled run with no job, replaced by a newer run of its group, is passed over: the green run below is the verdict")

    def test_control_a_cancelled_run_with_no_job_and_no_newer_run_judges_unknown(self):
        """Control, unknown on the old code: a cancel with no newer run is a human cancel, never superseded."""
        jobs = {2: [], 1: [job_row("scope", "success"), job_row("checks", "success")]}
        self.assertEqual(self.judge_fixed([page_run(2, "cancelled"), page_run(1, "success")], jobs), ("unknown", []),
                         "a cancelled run with no newer run is judged unknown, not passed over")

    def test_control_a_replaced_run_whose_replacement_is_a_cancel_with_no_job_is_not_proven(self):
        """Control, unknown on the old code: the newest cancel has no newer run, so it stays unknown and the green run below proves nothing."""
        jobs = {3: [], 2: [], 1: [job_row("scope", "success"), job_row("checks", "success")]}
        self.assertEqual(self.judge_fixed([page_run(3, "cancelled"), page_run(2, "cancelled"), page_run(1, "success")], jobs), ("unknown", []),
                         "a run replaced by a cancelled run that no run replaced is proven by the green run below it")

    def test_control_a_cancel_after_a_job_started_stays_unknown_though_a_newer_run_is_in_flight(self):
        """Control, unknown on the old code: a job that started makes the cancel a real cancel, not a replaced run."""
        jobs = {3: [job_row("scope", "success"), job_row("checks", "cancelled", minutes=2)], 1: [job_row("scope", "success"), job_row("checks", "success")]}
        self.assertEqual(self.judge_fixed([page_run(4, None, status="in_progress"), page_run(3, "cancelled"), page_run(1, "success")], jobs),
                         ("unknown", []), "a cancelled run whose job started is passed over as if it were replaced")

    def test_fixed_a_superseded_cancel_over_an_older_red_run_reads_red(self):
        """Red on the old code: the newest run of a group is its verdict, so the cancel hides the red run below it. Once the cancel is passed over, the red run blocks main (decision no-merge-onto-red-main)."""
        jobs = {3: [], 2: [job_row("scope", "success"), job_row("checks", "failure")], 1: [job_row("scope", "success"), job_row("checks", "success")]}
        self.assertEqual(self.judge_fixed([page_run(4, None, status="in_progress"), page_run(3, "cancelled"), page_run(2, "failure"),
                                           page_run(1, "success")], jobs),
                         ("red", [(2, ["checks"])]), "a replaced run over a red run hides the red run")

    def test_control_a_failed_jobs_read_of_a_superseded_candidate_is_unknown(self):
        """Control, unknown on the old code: a read that fails stays unknown and refuses; it never becomes a skipped run."""
        jobs = {1: [job_row("scope", "success"), job_row("checks", "success")]}  # run 3 has no entry, so its jobs read fails
        self.assertEqual(self.judge_fixed([page_run(4, None, status="in_progress"), page_run(3, "cancelled"), page_run(1, "success")], jobs),
                         ("unknown", []), "a failed jobs read of a cancelled run gives a green verdict below it")

    def test_fixed_a_cancelled_run_whose_runner_took_a_job_and_died_at_setup_is_not_replaced(self):
        """A job that had a runner and no steps ran: its cancelled run is a real cancel, so the verdict is unknown, not the green run below."""
        jobs = {3: [job_row("checks", "cancelled", minutes=2, runner_id=4242, steps=[])], 1: [job_row("scope", "success"), job_row("checks", "success")]}
        self.assertEqual(self.judge_fixed([page_run(4, None, status="in_progress"), page_run(3, "cancelled"), page_run(1, "success")], jobs), ("unknown", []),
                         "a cancelled run whose job has a runner is passed over as replaced")

    def test_fixed_a_cancelled_schedule_run_with_a_newer_schedule_run_above_it_is_not_replaced(self):
        """A schedule run keeps its own group, so a newer schedule run does not replace it: a cancel with no job started is a real cancel, unknown."""
        jobs = {2: [], 1: [job_row("scope", "success"), job_row("checks", "success")]}
        page = [page_run(3, None, event="schedule", status="in_progress"), page_run(2, "cancelled", event="schedule"), page_run(1, "success", event="schedule")]
        self.assertEqual(self.judge_fixed(page, jobs), ("unknown", []), "a cancelled schedule run is passed over for a newer schedule run above it")

    def test_fixed_a_cancelled_dispatch_run_with_a_newer_push_run_above_it_is_not_replaced(self):
        """A dispatch run and a push run share a group in events.json, so only the event rule keeps a dispatch run from being replaced. The scope comes first."""
        self.assertEqual(clear_rule.base_events()["workflow_dispatch"], clear_rule.base_events()["push"],
                         "the dispatch run and the push run must share a group, or the case proves nothing")
        jobs = {2: [], 1: [job_row("scope", "success"), job_row("checks", "success")]}
        page = [page_run(3, None, event="push", status="in_progress"), page_run(2, "cancelled", event="workflow_dispatch"), page_run(1, "success", event="push")]
        self.assertEqual(self.judge_fixed(page, jobs), ("unknown", []), "a cancelled dispatch run is passed over for a newer push run above it")

    def test_fixed_a_breaking_merge_blames_every_commit_in_its_span_including_a_replaced_run(self):
        """The span of a breaking merge runs from the commit of the green run below it up to the red run's commit, so a run replaced inside it is named too."""
        page = [page_run(3, "failure", attempt=2), page_run(2, "cancelled"), page_run(1, "success")]
        jobs = {3: [job_row("scope", "success"), job_row("checks", "failure")], 2: [], 1: [job_row("scope", "success"), job_row("checks", "success")]}
        blamed = clear_rule.judge(page, FLOWS, set(), {}, lambda r: jobs.get(r["id"]), lambda r: CHECKS_TEXT).blamed
        self.assertCountEqual(blamed, [page[0]["head_sha"], page[1]["head_sha"]],
                              "the blame names the red run's commit alone, not the commit of the replaced run in its span")

    def test_control_a_breaking_merge_blames_only_its_own_commit_when_the_green_run_is_next(self):
        page = [page_run(3, "failure", attempt=2), page_run(2, "success")]
        jobs = {3: [job_row("scope", "success"), job_row("checks", "failure")], 2: [job_row("scope", "success"), job_row("checks", "success")]}
        blamed = clear_rule.judge(page, FLOWS, set(), {}, lambda r: jobs.get(r["id"]), lambda r: CHECKS_TEXT).blamed
        self.assertEqual(blamed, [page[0]["head_sha"]], "the blame names a commit beyond the red run's own, with the green run next to it")

    def test_fixed_a_replaced_run_above_the_breaking_run_is_not_blamed(self):
        """Red on the old code: run 4 was replaced by run 5 and sits above breaking run 3, so it is outside 3's span (green run 2 up to run 3). The blame
        names run 3's commit alone; the walk from the newest red run 5 names run 4's commit too."""
        page = [page_run(5, "failure", attempt=2), page_run(4, "cancelled"), page_run(3, "failure", attempt=2), page_run(2, "success")]
        jobs = {5: [job_row("scope", "success"), job_row("checks", "failure")], 4: [], 3: [job_row("scope", "success"), job_row("checks", "failure")],
                2: [job_row("scope", "success"), job_row("checks", "success")]}
        blamed = clear_rule.judge(page, FLOWS, set(), {}, lambda r: jobs.get(r["id"]), lambda r: CHECKS_TEXT).blamed
        self.assertEqual(blamed, [page[2]["head_sha"]], "the blame names a commit above the breaking run: a replaced run newer than it is outside its span")

    def test_control_a_replaced_run_below_the_breaking_run_stays_blamed_under_a_newer_red_run(self):
        """Control, green on the old code: run 2 was replaced by run 3 and sits between green run 1 and breaking run 3, so its commit stays in the span,
        though a newer red run 5 sits above the breaking run."""
        page = [page_run(5, "failure", attempt=2), page_run(3, "failure", attempt=2), page_run(2, "cancelled"), page_run(1, "success")]
        jobs = {5: [job_row("scope", "success"), job_row("checks", "failure")], 3: [job_row("scope", "success"), job_row("checks", "failure")],
                2: [], 1: [job_row("scope", "success"), job_row("checks", "success")]}
        blamed = clear_rule.judge(page, FLOWS, set(), {}, lambda r: jobs.get(r["id"]), lambda r: CHECKS_TEXT).blamed
        self.assertEqual(blamed, [page[1]["head_sha"], page[2]["head_sha"]], "a replaced run between the green run and the breaking run is not blamed")

    def test_control_the_scripted_host_reads_a_red_job_red_through_base_state(self):
        """Control, green on the old code: the cases above compare with base_state, so base_state must show a red job red on this host."""
        verdict, red = base_judgment([page_run(2, "failure")], {2: [job_row("checks", "failure")]})
        self.assertEqual(verdict, "red")
        self.assertEqual(red, [(2, ["checks"])])


class SupersededJobStarted(unittest.TestCase):
    """job_started, the one home of "a job ran" that superseded_run asks. A job a cancel replaced has runner 0 and no steps; a job with a runner ran, though it has no steps."""

    def test_a_job_with_a_runner_and_no_steps_is_started(self):
        self.assertTrue(clear_rule.job_started(job_row("checks", "cancelled", minutes=2, runner_id=4242, steps=[])),
                        "a job with runner 4242 and no steps is judged not started, so the run it is in reads as replaced")

    def test_control_a_job_with_runner_zero_and_no_steps_is_not_started(self):
        """Control: a job a cancel replaced keeps the cancel time as started_at, but has runner 0 and no steps, so it did not start."""
        self.assertFalse(clear_rule.job_started(job_row("checks", "cancelled", minutes=2, runner_id=0, steps=[])),
                         "a job with runner 0 and no steps is judged started, so the run it is in reads as a real cancel")


CAP_TEXT = workflow(("scope-guard", [RUNS_ON, "timeout-minutes: 37", *STEPS]))  # the workflow file at every head of the cap cases: scope-guard capped at 37


def wake_run(rid, conclusion, attempt=1, status="completed"):
    """A run as alarm_runs gives it: the fields alarm_wakes reads (its url, not html_url)."""
    return {"id": rid, "name": "checks", "path": WF_CHECKS, "event": PUSH, "status": status, "conclusion": conclusion,
            "run_attempt": attempt, "head_sha": f"{rid:040x}", "url": f"https://example.invalid/runs/{rid}"}


def cap_pass(runs, jobs, text=CAP_TEXT, branch="main"):
    """alarm_wakes over `runs`. `jobs` maps (run id, attempt) to the job rows of that attempt, attempt None for the newest; a key with no rows reads
    as a failed read. Returns (wakes, notes, the jobs reads made, the workflow-file reads made)."""
    reads, text_reads = [], []

    def jobs_read(run_id, attempt=None):
        reads.append((run_id, attempt))
        return jobs.get((run_id, attempt))

    def text_of(run):
        text_reads.append(run["id"])
        return text

    wakes, notes = clear_rule.alarm_wakes(runs, branch, jobs_read, text_of)
    return wakes, notes, reads, text_reads


class CapEnds(unittest.TestCase):
    """cap_ends, the one reader of the cap ends of one attempt's jobs (decision no-merge-onto-red-main, the CI alarm bullet; owner page items 549 a and 588 a).
    A cap end is a cancelled job that ran its whole cap, and a job with no cap has GitHub's CAP_DEFAULT. Each case pins one end: (name, cap, minutes run)."""

    def test_a_cancelled_job_that_ran_past_its_cap_is_a_cap_end(self):
        self.assertEqual(clear_rule.cap_ends([job_row("scope-guard", "cancelled", minutes=40)], {"scope-guard": 37}), [("scope-guard", 37, 40)],
                         "a job cancelled at 40 minutes under a 37-minute cap is not read as a cap end")

    def test_a_cancelled_job_at_exactly_its_cap_is_a_cap_end(self):
        self.assertEqual(clear_rule.cap_ends([job_row("scope-guard", "cancelled", minutes=37)], {"scope-guard": 37}), [("scope-guard", 37, 37)],
                         "a job cancelled at its whole cap, 37 of 37 minutes, is not read as a cap end")

    def test_a_cancelled_job_under_its_cap_is_no_cap_end(self):
        self.assertEqual(clear_rule.cap_ends([job_row("scope-guard", "cancelled", minutes=2)], {"scope-guard": 37}), [],
                         "a job cancelled at 2 minutes under a 37-minute cap is read as a cap end")

    def test_a_job_with_no_cap_is_capped_at_github_360_minutes(self):
        self.assertEqual(clear_rule.cap_ends([job_row("scope-guard", "cancelled", minutes=360)], {}), [("scope-guard", 360, 360)],
                         "a job with no cap cancelled at 360 minutes is not read as a cap end under GitHub's default")

    def test_a_job_with_no_cap_cancelled_at_359_minutes_is_no_cap_end(self):
        self.assertEqual(clear_rule.cap_ends([job_row("scope-guard", "cancelled", minutes=359)], {}), [],
                         "a job with no cap cancelled at 359 minutes is read as a cap end, so the default is below 360")

    def test_a_job_that_never_started_is_no_cap_end_whatever_its_cap(self):
        self.assertEqual(clear_rule.cap_ends([job_row("scope-guard", "cancelled")], {"scope-guard": 37}), [],
                         "a cancelled job with no start time is read as a cap end, so a job that never ran would wake the batch runner")

    def test_a_job_still_running_is_no_cap_end_even_when_cancelled(self):
        self.assertEqual(clear_rule.cap_ends([job_row("scope-guard", "cancelled", status="in_progress", minutes=40)], {"scope-guard": 37}), [],
                         "a job that is not completed is read as a cap end")

    def test_a_failed_or_passed_or_skipped_job_is_no_cap_end_at_any_length(self):
        jobs = [job_row("a", "failure", minutes=40), job_row("b", "success", minutes=40), job_row("c", "skipped", minutes=40)]
        self.assertEqual(clear_rule.cap_ends(jobs, {"a": 37, "b": 37, "c": 37}), [],
                         "a job that failed, passed or was skipped is read as a cap end: only a cancel stopped by its cap is one")

    def test_a_matrix_job_takes_the_cap_of_its_expression_key(self):
        """The cap of a matrix job's key applies to its expanded name, through JobCaps.get: `name: run (${{ matrix.os }})` expands to `run (windows-latest)`,
        and a plain key with no name: (`scope`) is named `scope (ubuntu-latest)` by the API, the matrix suffix dropped before the key is read."""
        rows = [
            ("expression key", clear_rule.job_caps([workflow(("checks", ["name: run (${{ matrix.os }})", "timeout-minutes: 30", *STEPS]))]),
             "run (windows-latest)", 30),
            ("plain key", clear_rule.job_caps([workflow(("scope", ["timeout-minutes: 37", *STEPS]))]), "scope (ubuntu-latest)", 37),
        ]
        for label, caps, name, cap in rows:
            with self.subTest(label):
                self.assertEqual(clear_rule.cap_ends([job_row(name, "cancelled", minutes=40)], caps), [(name, cap, 40)],
                                 f"the {label} matrix job is not capped at the {cap} minutes its key names")


class AlarmWakes(unittest.TestCase):
    """alarm_wakes, the cap pass of the CI alarm (decision no-merge-onto-red-main, the CI alarm bullet; owner page items 549 a and 588 a, ruling R53).
    It names each attempt with a cap end, and the reasons an attempt could not be judged. Each case scripts the jobs reads and the workflow file."""

    def test_a_cancelled_run_whose_job_ran_its_cap_wakes_its_attempt(self):
        wakes, notes, _reads, _texts = cap_pass([wake_run(40, "cancelled")], {(40, None): [job_row("scope-guard", "cancelled", minutes=40)]})
        self.assertEqual(notes, [])
        self.assertEqual([(w.key, w.sha) for w in wakes], [("cap:40:1", f"{40:040x}")], "a cap end in a cancelled run wakes no attempt under its own key")
        self.assertEqual(wakes[0].text.splitlines(), ["CI job hit its time cap on main: scope-guard", "", "- checks (cancelled): https://example.invalid/runs/40",
                                                      "  cap end: job scope-guard ran 40 min, cap 37 min, run 40 attempt 1"],
                         "the wake text does not name the job, its cap, its minutes and the run")

    def test_a_cap_end_in_a_failed_run_wakes_its_attempt(self):
        wakes, _notes, _reads, _texts = cap_pass([wake_run(41, "failure")], {(41, None): [job_row("scope-guard", "cancelled", minutes=40)]})
        self.assertEqual([w.key for w in wakes], ["cap:41:1"], "a cap end in a failed run wakes nothing")

    def test_a_cap_end_under_a_newer_green_run_still_wakes(self):
        """Every cap end in the page counts, cleared or not (owner page item 549 a): the green newer run does not hide the cancelled older run's cap end."""
        runs = [wake_run(43, "success"), wake_run(42, "cancelled")]
        wakes, _notes, _reads, _texts = cap_pass(runs, {(43, None): [job_row("checks", "success")], (42, None): [job_row("scope-guard", "cancelled", minutes=40)]})
        self.assertEqual([w.key for w in wakes], ["cap:42:1"], "a cap end under a newer green run wakes nothing")

    def test_a_green_run_is_not_read_and_wakes_nothing(self):
        wakes, notes, reads, texts = cap_pass([wake_run(44, "success")], {})
        self.assertEqual((wakes, notes, reads, texts), ([], [], [], []), "a green first attempt is read for a cap end, so every green run costs a jobs read")

    def test_a_first_attempt_still_going_is_not_read(self):
        wakes, notes, reads, _texts = cap_pass([wake_run(45, None, status="in_progress")], {})
        self.assertEqual((wakes, notes, reads), ([], [], []), "a first attempt still in progress is read for a cap end")

    def test_a_cancelled_run_under_its_cap_wakes_nothing(self):
        wakes, notes, _reads, texts = cap_pass([wake_run(46, "cancelled")], {(46, None): [job_row("scope-guard", "cancelled", minutes=2)]})
        self.assertEqual((wakes, notes), ([], []), "a cancel under its cap wakes its attempt")
        self.assertEqual(texts, [46], "a job that ran a full minute is not read against its cap: the workflow file is read once for it")

    def test_a_cancel_under_a_full_minute_reads_no_workflow_file(self):
        wakes, notes, _reads, texts = cap_pass([wake_run(65, "cancelled")], {(65, None): [job_row("scope-guard", "cancelled", minutes=0.5)]})
        self.assertEqual((wakes, notes, texts), ([], [], []), "a job cancelled under a full minute reads the workflow file for its cap")

    def test_an_earlier_attempt_with_a_cap_end_wakes_under_its_own_key(self):
        jobs = {(47, None): [job_row("scope-guard", "success", minutes=5)], (47, 1): [job_row("scope-guard", "cancelled", minutes=40)]}
        wakes, notes, reads, _texts = cap_pass([wake_run(47, "success", attempt=2)], jobs)
        self.assertEqual((notes, [w.key for w in wakes]), ([], ["cap:47:1"]), "a cap end in attempt 1 of a re-run does not wake attempt 1")
        self.assertEqual(reads, [(47, 1)], "a green re-run read more than its earlier attempts: its newest attempt is green and is not read")

    def test_each_attempt_of_a_cancelled_rerun_wakes_under_its_own_key(self):
        jobs = {(48, None): [job_row("scope-guard", "cancelled", minutes=40)], (48, 1): [job_row("scope-guard", "cancelled", minutes=40)]}
        wakes, _notes, _reads, texts = cap_pass([wake_run(48, "cancelled", attempt=2)], jobs)
        self.assertEqual(sorted(w.key for w in wakes), ["cap:48:1", "cap:48:2"], "a cancelled re-run wakes one attempt, not each attempt with a cap end")
        self.assertEqual(texts, [48], "the workflow file of one head was read once per attempt, not once for the run")

    def test_a_job_with_no_cap_of_its_own_takes_the_360_default_not_the_cap_of_the_job_its_name_matches(self):
        """`lint (docs)` is the name of job `docs`, which has no timeout-minutes; its check run is named `lint (docs)`. A lookup that drops the
        ` (docs)` suffix finds job `lint`, capped at 30. The exact name wins, so the cap is GitHub's 360: no wake at 40 minutes, a wake at 400."""
        text = workflow(("lint", [RUNS_ON, "timeout-minutes: 30", *STEPS]), ("docs", ["name: lint (docs)", RUNS_ON, *STEPS]))
        wakes, notes, _reads, _texts = cap_pass([wake_run(55, "cancelled")], {(55, None): [job_row("lint (docs)", "cancelled", minutes=40)]}, text=text)
        self.assertEqual((wakes, notes), ([], []), "a cancel of lint (docs) at 40 minutes wakes under lint's 30-minute cap, not under GitHub's 360 default")
        wakes, notes, _reads, _texts = cap_pass([wake_run(56, "cancelled")], {(56, None): [job_row("lint (docs)", "cancelled", minutes=400)]}, text=text)
        self.assertEqual(notes, [], "a cancel of lint (docs) at 400 minutes is a note, so its cap is not read")
        self.assertEqual([w.key for w in wakes], ["cap:56:1"], "a cancel of lint (docs) at 400 minutes, past GitHub's 360 default, does not wake")
        self.assertIn("  cap end: job lint (docs) ran 400 min, cap 360 min, run 56 attempt 1", wakes[0].text.splitlines(),
                      "the wake does not name the 360-minute default as the cap of lint (docs)")

    def test_a_failed_jobs_read_is_a_note_and_wakes_nothing(self):
        wakes, notes, _reads, _texts = cap_pass([wake_run(49, "cancelled")], {})
        self.assertEqual([w.key for w in wakes], [], "a failed jobs read woke an attempt")
        self.assertEqual(notes, ["the jobs of run 49 attempt 1 could not be read, so its cap ends are not judged"],
                         "a failed jobs read is not named as a note, so the alarm reports it as unknown")

    def test_an_unreadable_workflow_file_is_a_note_and_wakes_nothing(self):
        wakes, notes, _reads, _texts = cap_pass([wake_run(50, "cancelled")], {(50, None): [job_row("scope-guard", "cancelled", minutes=40)]}, text=None)
        self.assertEqual((wakes, notes), ([], ["the workflow file of run 50 could not be read, so its cap ends are not judged"]),
                         "an unreadable workflow file wakes an attempt, or is not named as a note")

    def test_the_title_names_the_first_cap_job_in_list_order_and_the_branch(self):
        jobs = {(51, None): [job_row("scope-guard", "cancelled", minutes=40), job_row("build-guard", "cancelled", minutes=50)]}
        text = workflow(("scope-guard", [RUNS_ON, "timeout-minutes: 37", *STEPS]), ("build-guard", [RUNS_ON, "timeout-minutes: 37", *STEPS]))
        wakes, _notes, _reads, _texts = cap_pass([wake_run(51, "cancelled")], jobs, text=text, branch="batch-103")
        self.assertEqual(wakes[0].text.splitlines()[0], "CI job hit its time cap on batch-103: scope-guard",
                         "the title does not name the first cap job of the run's list on the run's branch")
        self.assertIn("  cap end: job build-guard ran 50 min, cap 37 min, run 51 attempt 1", wakes[0].text.splitlines(),
                      "the wake text does not name the second cap job of the run")


class JobCapsKnows(unittest.TestCase):
    """JobCaps.knows and JobCaps.cap_unread, the two reads the CI alarm makes of a cancelled job's name (decision no-merge-onto-red-main, the CI alarm
    bullet). knows: the workflow files name the job, by id or by name, with a matrix suffix dropped and an expression standing for any text. cap_unread:
    the job's timeout-minutes is an expression, so it has no cap that can be read."""

    def caps(self, *jobs):
        return clear_rule.job_caps([workflow(*jobs)])

    def test_a_job_id_and_its_name_are_known(self):
        caps = self.caps(("checks", ["name: Build linux", "timeout-minutes: 30", *STEPS]))
        self.assertTrue(caps.knows("checks"), "a job id of the files is not known")
        self.assertTrue(caps.knows("Build linux"), "a job name of the files is not known")

    def test_a_check_run_named_with_a_matrix_suffix_is_known_as_its_job(self):
        caps = self.caps(("checks", [RUNS_ON, *STEPS]))
        self.assertTrue(caps.knows("checks (ubuntu-latest)"), "a check run named with a matrix suffix is not known as its job")

    def test_an_expression_name_is_known_for_any_expanded_text(self):
        caps = self.caps(("checks", ["name: run (${{ matrix.os }})", "timeout-minutes: 30", *STEPS]))
        self.assertTrue(caps.knows("run (windows-latest)"), "an expanded matrix name is not known through its expression key")

    def test_a_job_no_workflow_file_names_is_not_known(self):
        caps = self.caps(("checks", [RUNS_ON, *STEPS]))
        self.assertFalse(caps.knows("scope-guard"), "a job no workflow file names is known, so its cap would be read as GitHub's default")

    def test_an_expression_timeout_is_unread_and_has_no_cap(self):
        caps = self.caps(("scope-guard", [RUNS_ON, "timeout-minutes: ${{ inputs.cap }}", *STEPS]))
        self.assertTrue(caps.cap_unread("scope-guard"), "an expression timeout-minutes is not unread")
        self.assertIsNone(caps.get("scope-guard"), "an expression timeout-minutes gives a cap")

    def test_a_plain_timeout_is_read_and_not_unread(self):
        caps = self.caps(("scope-guard", [RUNS_ON, "timeout-minutes: 37", *STEPS]))
        self.assertFalse(caps.cap_unread("scope-guard"), "a plain timeout-minutes is unread")
        self.assertEqual(caps.get("scope-guard"), 37)

    def test_a_job_with_no_timeout_is_neither_unread_nor_capped(self):
        caps = self.caps(("scope-guard", [RUNS_ON, *STEPS]))
        self.assertFalse(caps.cap_unread("scope-guard"), "a job with no timeout-minutes is unread, so GitHub's 360 would be read as a guess")
        self.assertIsNone(caps.get("scope-guard"))


class StartMissing(unittest.TestCase):
    """start_missing: a completed job row with an end time and no start time, so how long it ran cannot be read. A row with neither time is a job a cancel
    stopped before it ran, which holds no cap end and no note (the module docstring)."""

    def test_an_end_with_no_start_is_missing_its_start(self):
        row = {"name": "scope-guard", "status": "completed", "conclusion": "cancelled", "completed_at": "2026-01-02T10:40:00Z"}
        self.assertTrue(clear_rule.start_missing(row), "a completed job with an end time and no start time is not read as missing its start")

    def test_a_job_with_both_times_has_its_start(self):
        self.assertFalse(clear_rule.start_missing(job_row("scope-guard", "cancelled", minutes=40)))

    def test_a_job_with_neither_time_is_not_missing_its_start(self):
        self.assertFalse(clear_rule.start_missing(job_row("scope-guard", "cancelled")),
                         "a job with no times is read as missing its start, so a job cancelled before it ran becomes a note")

    def test_a_job_still_running_is_not_missing_its_start(self):
        row = {"name": "scope-guard", "status": "in_progress", "conclusion": None, "completed_at": "2026-01-02T10:40:00Z"}
        self.assertFalse(clear_rule.start_missing(row))


class AlarmWakesNotes(unittest.TestCase):
    """The notes alarm_wakes gives for an attempt it cannot judge (decision no-merge-onto-red-main, the CI alarm bullet): a job with an expression timeout, a job the
    workflow file does not name, a job with an end and no start, an attempt with no jobs. And the superseded-run exemption: a cancelled push run that a newer run of
    its group replaced, with no job started, gives no note. Each exemption case has a control on the same shape that gives the note."""

    NO_START = {"name": "scope-guard", "status": "completed", "conclusion": "cancelled", "completed_at": "2026-01-02T10:40:00Z"}

    def test_an_expression_timeout_on_a_cancelled_job_is_a_note_and_wakes_nothing(self):
        text = workflow(("scope-guard", [RUNS_ON, "timeout-minutes: ${{ inputs.cap }}", *STEPS]))
        wakes, notes, _reads, _texts = cap_pass([wake_run(60, "cancelled")], {(60, None): [job_row("scope-guard", "cancelled", minutes=400)]}, text=text)
        self.assertEqual(wakes, [], "a cancelled job whose timeout-minutes is an expression wakes an attempt")
        self.assertEqual(notes, ["job scope-guard of run 60 attempt 1 has a timeout-minutes that is no plain number, so its cap is not read"],
                         "a cancelled job whose timeout-minutes is an expression is not a note")

    def test_a_cancelled_job_the_workflow_file_does_not_name_is_a_note_and_wakes_nothing(self):
        text = workflow(("other-job", [RUNS_ON, "timeout-minutes: 37", *STEPS]))
        wakes, notes, _reads, _texts = cap_pass([wake_run(61, "cancelled")], {(61, None): [job_row("scope-guard", "cancelled", minutes=400)]}, text=text)
        self.assertEqual(wakes, [], "a cancelled job the workflow file does not name wakes an attempt, so its 360 default is a guess")
        self.assertEqual(notes, ["job scope-guard of run 61 attempt 1 is not in the workflow file at the run's head, so its cap is not read"])

    def test_a_cancelled_job_with_an_end_and_no_start_is_a_note_and_reads_no_workflow_file(self):
        wakes, notes, _reads, texts = cap_pass([wake_run(62, "cancelled")], {(62, None): [self.NO_START]})
        self.assertEqual((wakes, texts), ([], []), "a job with an end and no start wakes an attempt, or reads the workflow file for a cap it cannot judge")
        self.assertEqual(notes, ["job scope-guard of run 62 attempt 1 was cancelled with no start time, so its cap end is not judged"])

    def test_a_cancelled_job_with_a_start_and_no_end_is_a_note_and_wakes_nothing(self):
        """A job a cancel stopped after it started, with no end time, ran for a time that cannot be read, so its cap end is not judged: a note,
        never a wake and never silence. Control: the same job with neither time is no note (test_a_cancelled_job_with_neither_time_is_no_note)."""
        started = {"name": "scope-guard", "status": "completed", "conclusion": "cancelled", "started_at": START.strftime(TIME_FMT)}
        wakes, notes, _reads, _texts = cap_pass([wake_run(53, "cancelled")], {(53, None): [started]})
        self.assertEqual(wakes, [], "a cancelled job with a start time and no end time wakes an attempt, so its run time is guessed")
        self.assertEqual(len(notes), 1, f"a cancelled job with a start time and no end time gives no note, so its cap end is silently unjudged: {notes}")
        self.assertIn("scope-guard", notes[0], "the note does not name the job")
        self.assertIn("run 53 attempt 1", notes[0], "the note does not name the run and attempt")

    def test_a_cancelled_job_with_neither_time_is_no_note(self):
        """Control for the case above: a job with neither time never ran, so it holds no cap end and no note."""
        wakes, notes, _reads, _texts = cap_pass([wake_run(54, "cancelled")], {(54, None): [job_row("scope-guard", "cancelled")]})
        self.assertEqual((wakes, notes), ([], []), "a cancelled job with neither time gives a wake or a note, so a job a cancel stopped before it ran is judged")

    def test_an_attempt_with_no_jobs_is_a_note(self):
        wakes, notes, _reads, _texts = cap_pass([wake_run(63, "cancelled")], {(63, None): []})
        self.assertEqual(wakes, [])
        self.assertEqual(notes, ["run 63 attempt 1 has no jobs, so its cap ends are not judged"], "an attempt with no jobs is not a note")

    def test_a_cancelled_push_run_replaced_by_a_newer_run_with_no_job_started_gives_no_note(self):
        """The superseded-run exemption: GitHub cancels a pending run that a newer run of its group replaced, so the run proves nothing and is no note."""
        wakes, notes, _reads, texts = cap_pass([wake_run(71, "success"), wake_run(70, "cancelled")], {(70, None): [self.NO_START]})
        self.assertEqual((wakes, notes, texts), ([], [], []), "a cancelled push run a newer run replaced, with no job started, gives a note")

    def test_control_the_same_cancelled_run_with_no_newer_run_is_a_note(self):
        """Control: with no newer run the cancel is a human cancel, so the same job is the note it would be."""
        wakes, notes, _reads, _texts = cap_pass([wake_run(70, "cancelled")], {(70, None): [self.NO_START]})
        self.assertEqual(notes, ["job scope-guard of run 70 attempt 1 was cancelled with no start time, so its cap end is not judged"])

    def test_control_a_newer_run_of_another_workflow_file_does_not_replace_it(self):
        """Control: a newer run of another file is not the group the cancelled run belongs to, so the run is no replaced run and its note stands."""
        other = dict(wake_run(71, "success"), path=".github/workflows/links.yml")
        wakes, notes, _reads, _texts = cap_pass([other, wake_run(70, "cancelled")], {(70, None): [self.NO_START]})
        self.assertEqual(notes, ["job scope-guard of run 70 attempt 1 was cancelled with no start time, so its cap end is not judged"])

    def test_control_a_job_that_started_in_the_replaced_run_is_not_replaced(self):
        """Control: a job that started (it has a runner) makes the run no replaced run, so its note stands."""
        started = dict(self.NO_START, runner_id=4242)
        wakes, notes, _reads, _texts = cap_pass([wake_run(71, "success"), wake_run(70, "cancelled")], {(70, None): [started]})
        self.assertEqual(notes, ["job scope-guard of run 70 attempt 1 was cancelled with no start time, so its cap end is not judged"])


if __name__ == "__main__":
    unittest.main()
