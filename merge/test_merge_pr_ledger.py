#!/usr/bin/env python3
"""PR list and release cases of the merge tool (decision merge-split-by-family): `merge --reviewed` over one and several repos, and
`merge --release-check`, moved out of merge/test_merge.py. Their bodies are unchanged. The code is in merge/merge_pr_ledger.py; `reviewed_roots` is in merge/merge.py.

Run: python3 merge/test_merge_pr_ledger.py
One class: python3 merge/test_merge_pr_ledger.py ReleaseCheck

The fixtures stay in merge/test_merge.py, the one home. A TestCase there is read here as `tm.<name>` and never bound by name, so this
file collects only the classes below. Helpers and constants come from test_merge by name. setUpModule installs test_merge's model guard,
so a case here cannot start `claude -p`.
"""
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import types
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_merge as tm  # noqa: E402  the fixtures (merge/test_merge.py): bases and helpers, one home
from test_merge import (  # noqa: E402
    CONFIG, GH_REST_LIB, PullsHost, REPLACES_BODY, REPLACES_SOURCE, REVIEW_CI_LINE, REVIEW_FAILED_THREE, REVIEW_FOOTER,
    REVIEW_GRANT_TEXT, REVIEW_HEAD, REVIEW_MARKER, REVIEW_OLD_HEAD, REVIEW_PASS, SOURCE_HEAD, UNPARSED_CID, batch_pull, batch_run,
    build_repos, copy_repos, fix_verifier_line, green, hex_head, install_gh_shim, install_model_guard, job_link, lint_of, list_line,
    merge, parse_text, put, put_base_config, put_shim, record, record_of, record_state, record_text, review_comment, review_fn,
    run_folder, running, sh,
)


def setUpModule():
    install_model_guard()


class ModelGuard(tm.ModelGuard):
    """Inherits the test base's model guard case (test_merge.py), so this file's setUpModule is checked by it."""


def no_record_numbers(out):
    """The pull request numbers named on the `no record:` line."""
    return {int(m) for l in out.splitlines() if l.startswith("no record:") for m in re.findall(r"#(\d+)", l)}

class ReviewedList(tm.ReviewEnv):
    """`merge --reviewed` over scripted reads. PullsHost serves the open pulls, the check runs of each head and the repo-wide comments. The
    record parse, the newest-record rule and the states are the real code. Output: one line per open pull request whose newest record parses,
    then one `no record:` line for the rest."""

    def listing(self, pulls, comments=(), check_rows=None, **reads):
        host = PullsHost(pulls, check_rows or {}, comments=comments, **reads)
        rc, out, err = self.run_args("--reviewed", host=host)
        return host, rc, out, err

    def test_the_newest_record_decides_the_line(self):
        comments = [review_comment(1, 7, record_text(rounds=("Round 1: reviewer, sonnet, FAIL",))), review_comment(2, 7, record_text(rounds=REVIEW_PASS)),
                    lint_of(7, REVIEW_HEAD)]
        host, rc, out, err = self.listing([batch_pull(7, REVIEW_HEAD)], comments)
        self.assertEqual(rc, 0, out + err)
        self.assertRegex(list_line(self, out, 7), rf"^#7 feat7 {REVIEW_HEAD[:9]} done: ")

    def test_under_none_with_ready_checks_a_done_record_needs_a_pass_that_says_they_ran(self):
        put_base_config(self, json.dumps(dict(CONFIG, merge=dict(CONFIG["merge"], requiredChecks="none", readyChecks=["Unit tests"]))), takes_head=False)
        record = review_comment(1, 7, record_text(rounds=REVIEW_PASS))
        for ran, state in ((False, "no lint"), (True, "done")):
            with self.subTest(ran=ran):
                _host, rc, out, err = self.listing([batch_pull(7, REVIEW_HEAD)], [record, tm.lint_comment(2, REVIEW_HEAD, ready=ran)])
                self.assertEqual(rc, 0, out + err)
                self.assertRegex(list_line(self, out, 7), rf"^#7 feat7 {REVIEW_HEAD[:9]} {state}: ")
        for ran in (False, True):  # a draft's PASS without the line is the lane's lint: its ready rows run at --ready
            with self.subTest(draft=True, ran=ran):
                _host, rc, out, err = self.listing([batch_pull(7, REVIEW_HEAD, draft=True)], [record, tm.lint_comment(2, REVIEW_HEAD, ready=ran)])
                self.assertEqual(rc, 0, out + err)
                line = list_line(self, out, 7)
                self.assertRegex(line, rf"^#7 feat7 {REVIEW_HEAD[:9]} ready: ")
                self.assertEqual("ready rows owed" in line, not ran, line)

    def test_a_record_for_an_older_head_is_stale(self):
        comments = [review_comment(1, 7, record_text(rounds=REVIEW_PASS, head=REVIEW_OLD_HEAD))]
        host, rc, out, err = self.listing([batch_pull(7, REVIEW_HEAD)], comments)
        self.assertEqual(rc, 0, out + err)
        self.assertRegex(list_line(self, out, 7), rf"^#7 feat7 {REVIEW_HEAD[:9]} stale: ")

    # A PR with no record gets its own line with `next: none ... RED`, because the PR ledger gives every open PR one
    # next act (decision pr-ledger). The `no record:` line is still printed for the same PR.
    def test_a_pr_with_no_record_is_named_on_the_no_record_line(self):
        comments = [review_comment(1, 7, record_text(rounds=REVIEW_PASS))]
        host, rc, out, err = self.listing([batch_pull(7, REVIEW_HEAD), batch_pull(8, REVIEW_OLD_HEAD)], comments)
        self.assertEqual(rc, 0, out + err)
        self.assertIn(8, no_record_numbers(out), out)
        self.assertRegex(list_line(self, out, 8), r"^#8 feat8 \w{9} no record: .*; next: none, owner triage, age .*, RED; CI not read$")
        list_line(self, out, 7)

    def test_a_comment_without_the_marker_is_not_a_record(self):
        comments = [review_comment(1, 7, record_text(rounds=REVIEW_PASS)), review_comment(2, 7, "LGTM"), lint_of(7, REVIEW_HEAD)]
        host, rc, out, err = self.listing([batch_pull(7, REVIEW_HEAD)], comments)
        self.assertEqual(rc, 0, out + err)
        self.assertRegex(list_line(self, out, 7), r"done: ")

    def test_a_record_on_a_pr_that_is_not_open_is_not_listed(self):
        host, rc, out, err = self.listing([batch_pull(7, REVIEW_HEAD)], [review_comment(1, 99, record_text(n=99, rounds=REVIEW_PASS))])
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(no_record_numbers(out), {7}, out)
        self.assertNotIn("#99", out)  # "#99", not "99": an age in hours printed by the real clock can hold 99

    def test_a_draft_is_listed_with_no_ci_read(self):
        host, rc, out, err = self.listing([batch_pull(9, REVIEW_HEAD, draft=True)], [review_comment(1, 9, record_text(n=9, rounds=REVIEW_PASS)), lint_of(9, REVIEW_HEAD)])
        self.assertEqual(rc, 0, out + err)
        self.assertRegex(list_line(self, out, 9), rf"^#9 feat9 {REVIEW_HEAD[:9]} ready: .*; next: merge --ready.*; CI draft, no run$")
        self.assertEqual([rel for rel, _ in host.list_calls if rel.startswith("commits/")], [], "a draft's head was read")

    def test_a_ready_pr_gets_its_live_ci_state(self):
        comments = [review_comment(1, 7, record_text(rounds=REVIEW_PASS))]
        runs = ((batch_run("checks", "completed", "success"), "CI green$"),
                (batch_run("checks", "in_progress"), "CI pending"),
                (batch_run("checks", "completed", "failure"), "CI red"))
        for run, want in runs:
            with self.subTest(want=want):
                host, rc, out, err = self.listing([batch_pull(7, REVIEW_HEAD)], comments, {REVIEW_HEAD: [run]})
                self.assertEqual(rc, 0, out + err)
                self.assertRegex(list_line(self, out, 7), want)
                self.assertIn(f"commits/{REVIEW_HEAD}/check-runs", [rel for rel, _ in host.list_calls])

    def test_the_list_reads_are_the_open_pulls_then_the_comments_once(self):
        pulls = [batch_pull(7, REVIEW_HEAD, created_at="2026-10-01T00:00:00Z"),
                 batch_pull(9, REVIEW_OLD_HEAD, draft=True, created_at="2026-10-05T00:00:00Z")]
        host, rc, out, err = self.listing(pulls, [review_comment(1, 7, record_text(rounds=REVIEW_PASS))],
                                          {REVIEW_HEAD: [batch_run("checks", "completed", "success")]})
        self.assertEqual(rc, 0, out + err)
        self.assertEqual([rel for rel, _ in host.list_calls if not rel.startswith("commits/")], ["pulls", "issues/comments"])
        reads = [f for rel, f in host.list_calls if rel == "issues/comments"]
        self.assertEqual(len(reads), 1)
        self.assertEqual((reads[0].get("since"), reads[0].get("sort"), reads[0].get("direction")),
                         ("2026-10-01T00:00:00Z", "created", "asc"), "since the oldest open pull request, oldest first")

    def test_a_failed_pulls_read_exits_one_and_lists_nothing(self):
        host, rc, out, err = self.listing([], pulls_error="reading pulls from GitHub failed")
        self.assertEqual(rc, 1, out + err)
        self.assertEqual(out.strip(), "", out)

    def test_a_failed_comments_read_exits_one_and_lists_nothing(self):
        host, rc, out, err = self.listing([batch_pull(7, REVIEW_HEAD)], comments_error="reading issue comments from GitHub failed")
        self.assertEqual(rc, 1, out + err)
        self.assertEqual(out.strip(), "", out)

    def run_list_reads(self, check_rows, runs):
        """-> {head: gh run list reads} of one `merge --reviewed` over two ready pull requests, 7 at REVIEW_HEAD and 8 at REVIEW_OLD_HEAD. Each has a
        passing record and no lane lint, and each head holds `check_rows` and the workflow runs `runs`. Both pull requests must be listed."""
        heads = (REVIEW_HEAD, REVIEW_OLD_HEAD)
        comments = [review_comment(1, 7, record_text(n=7, head=REVIEW_HEAD, rounds=REVIEW_PASS)),
                    review_comment(2, 8, record_text(n=8, head=REVIEW_OLD_HEAD, rounds=REVIEW_PASS))]
        host = PullsHost([batch_pull(7, REVIEW_HEAD), batch_pull(8, REVIEW_OLD_HEAD)], {sha: list(check_rows) for sha in heads},
                         comments=comments, workflow_runs={sha: runs for sha in heads})
        rc, out, err = self.run_args("--reviewed", host=host)
        self.assertEqual(rc, 0, out + err)
        list_line(self, out, 7)
        list_line(self, out, 8)
        return {sha: host.run_reads.count(sha) for sha in heads}

    def test_a_head_whose_check_rows_link_two_runs_reads_the_run_list_once(self):
        """A draft run (101, its rollup job skipped) and a ready run (202, its rollup job passed) on each head: the check rows link two runs, so
        superseded needs the run list. Each head's run list is one read. Today rollup_green, head_state's checks and run_state each reach Host.runs,
        which keeps no memo, so each head reads it three times."""
        rows = [{**batch_run(merge.ROLLUP_JOB, "completed", "skipped"), "details_url": job_link(101, 1)},
                {**batch_run(merge.ROLLUP_JOB, "completed", "success"), "details_url": job_link(202, 1)}]
        runs = [{"name": "checks", "status": "completed", "conclusion": "skipped", "databaseId": 101, "workflowDatabaseId": 1},
                {"name": "checks", "status": "completed", "conclusion": "success", "databaseId": 202, "workflowDatabaseId": 1}]
        reads = self.run_list_reads(rows, runs)
        self.assertGreater(min(reads.values()), 0, "a head's run list was never read: %s" % reads)  # scope first
        self.assertEqual(reads, {REVIEW_HEAD: 1, REVIEW_OLD_HEAD: 1}, "gh run list was read more than once for a head: %s" % reads)

    def test_a_head_whose_check_rows_link_one_run_reads_the_run_list_once(self):
        """The control for the case above: one run on each head, so superseded needs no run list, and the head's one read is the only one."""
        rows = [{**batch_run(merge.ROLLUP_JOB, "completed", "success"), "details_url": job_link(202, 1)}]
        runs = [{"name": "checks", "status": "completed", "conclusion": "success", "databaseId": 202, "workflowDatabaseId": 1}]
        reads = self.run_list_reads(rows, runs)
        self.assertGreater(min(reads.values()), 0, "a head's run list was never read: %s" % reads)  # scope first
        self.assertEqual(reads, {REVIEW_HEAD: 1, REVIEW_OLD_HEAD: 1}, "gh run list was read more than once for a head: %s" % reads)

    def test_review_comments_reads_one_list_from_since_oldest_first(self):
        if getattr(merge.Host, "review_comments", None) is None:
            self.fail("merge.Host.review_comments is not defined")
        a, b, c = record_text(rounds=REVIEW_PASS), record_text(n=8, rounds=REVIEW_PASS), record_text(rounds=REVIEW_FAILED_THREE)
        host = PullsHost([batch_pull(7, REVIEW_HEAD), batch_pull(8, REVIEW_OLD_HEAD)], {},
                         comments=[review_comment(1, 7, a), review_comment(2, 8, b), review_comment(3, 7, c)])
        self.assertEqual(host.review_comments("2026-10-01T00:00:00Z"), {7: [a, c], 8: [b]})
        reads = [f for rel, f in host.list_calls if rel == "issues/comments"]
        self.assertEqual(len(reads), 1)
        self.assertEqual(reads[0].get("since"), "2026-10-01T00:00:00Z")

    def test_one_ready_pr_with_a_record_costs_six_gh_calls(self):
        # decision pr-review-record, the cost: the pull list, the comments, then for the head its check runs, its statuses, main's ruleset (one read of
        # rules/branches/main when no ruleset applies) and the branch protection, which is read second (ruling c, 19:49 CST Nov 11)
        # The lint comment is what keeps the join from reading the head's rollup: without it the count is eight (the case below)
        comments = [review_comment(1, 7, record_text(rounds=REVIEW_PASS)), lint_of(7, REVIEW_HEAD)]
        host, rc, out, err = self.listing([batch_pull(7, REVIEW_HEAD)], comments, {REVIEW_HEAD: [batch_run("checks", "completed", "success")]},
                                          count_gh=True)
        self.assertEqual(rc, 0, out + err)
        self.assertRegex(list_line(self, out, 7), r"CI green$")
        self.assertEqual(host.gh_calls[:4], ["pulls", "issues/comments", f"commits/{REVIEW_HEAD}/check-runs", f"commits/{REVIEW_HEAD}/status"])
        self.assertEqual(host.gh_calls[4], "rules/branches/main", "the ruleset read comes before the classic protection")
        self.assertEqual(host.gh_calls[5:], ["branches/main/protection/required_status_checks"])

    def test_a_ready_pr_with_a_record_and_no_lint_comment_reads_its_head_checks_once(self):
        # The same fixture without the lint comment: the join reads the head's rollup (rollup_green: its check runs, then its statuses), and head_state
        # takes those rows as read, with no second read. Then the ruleset and the protection, once each. Six calls (the brief for PR 1 of the GitHub
        # API budget, item 4: each head's checks are read once per run).
        comments = [review_comment(1, 7, record_text(rounds=REVIEW_PASS))]
        host, rc, out, err = self.listing([batch_pull(7, REVIEW_HEAD)], comments, {REVIEW_HEAD: [batch_run("checks", "completed", "success")]},
                                          count_gh=True)
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(host.gh_calls, ["pulls", "issues/comments", f"commits/{REVIEW_HEAD}/check-runs", f"commits/{REVIEW_HEAD}/status",
                                         "rules/branches/main", "branches/main/protection/required_status_checks"],
                         "a ready pull request's head checks are read twice (the rollup, then head_state), or the ruleset or protection is read more than once")

    def test_three_ready_prs_read_each_head_once_and_the_protection_once_per_run(self):
        # Ruling (the brief for PR 1 of the GitHub API budget, item 4): the check runs and the statuses of each head are read once per pull request, and the
        # branch protection and the ruleset of the base once per run, not once per pull request (decision pr-review-record, the cost).
        shas = {7: REVIEW_HEAD, 8: REVIEW_OLD_HEAD, 9: "5" * 40}
        pulls = [batch_pull(n, sha) for n, sha in shas.items()]
        comments = [review_comment(n, n, record_text(n=n, head=sha, rounds=REVIEW_PASS)) for n, sha in shas.items()]
        rows = {sha: [batch_run("checks", "completed", "success")] for sha in shas.values()}
        host, rc, out, err = self.listing(pulls, comments, rows, count_gh=True)
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(len(host.gh_calls), 2 + 2 * len(shas) + 2, f"the reads are not the one set per run: {host.gh_calls}")  # scope: the calls, before each route
        for n, sha in shas.items():
            for route in ("check-runs", "status"):
                with self.subTest(pr=n, route=route):
                    self.assertEqual(host.gh_calls.count(f"commits/{sha}/{route}"), 1,
                                     f"#{n}: the head's {route} was read {host.gh_calls.count(f'commits/{sha}/{route}')} times, want once")
        self.assertEqual(host.gh_calls.count("branches/main/protection/required_status_checks"), 1,
                         "the base's branch protection was read once per pull request, not once per run")
        self.assertEqual(host.gh_calls.count("rules/branches/main"), 1, "the base's ruleset was read once per pull request, not once per run")

    def test_a_draft_with_a_record_reads_no_head_checks(self):
        host, rc, out, err = self.listing([batch_pull(9, REVIEW_HEAD, draft=True)], [review_comment(1, 9, record_text(n=9, rounds=REVIEW_PASS))],
                                          count_gh=True)
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(host.gh_calls, ["pulls", "issues/comments"])

    def test_a_ready_pr_with_no_record_reads_no_head_checks(self):
        host, rc, out, err = self.listing([batch_pull(8, REVIEW_HEAD)], [], count_gh=True)
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(host.gh_calls, ["pulls", "issues/comments"])

    def test_a_newest_record_with_the_attribution_footer_lists_as_done(self):
        # The older record is open, so the newer one must be the record the list reads. Its footer is trailing text: the line is done, not bad.
        older = record_text(rounds=("Round 1: reviewer, sonnet, FAIL",))
        newest = record_text(rounds=REVIEW_PASS).rstrip("\n") + REVIEW_FOOTER
        host, rc, out, err = self.listing([batch_pull(7, REVIEW_HEAD)], [review_comment(1, 7, older), review_comment(2, 7, newest), lint_of(7, REVIEW_HEAD)])
        self.assertEqual(rc, 0, out + err)
        self.assertRegex(list_line(self, out, 7), rf"^#7 feat7 {REVIEW_HEAD[:9]} done: ")
    # A done record with no lane-lint comment: the lint is skipped only when the all-jobs-passed rollup is green on the live head (rollup_green, the
    # one home of that read, as lint_check uses it). The head's check runs are the one thing these cases vary.

    def rollup_line(self, rows):
        """-> (host, pull request 7's line) for a done record with no lane-lint comment, the check runs of each head given as `rows`."""
        comments = [review_comment(1, 7, record_text(rounds=REVIEW_PASS))]
        host, rc, out, err = self.listing([batch_pull(7, REVIEW_HEAD)], comments, rows)
        self.assertEqual(rc, 0, out + err)
        return host, list_line(self, out, 7)

    def test_a_done_record_with_a_green_rollup_on_the_live_head_reads_lint_skipped_not_no_lint(self):
        # Red on the code before the change: the line reads `no lint` and names `merge --lane-lint 7`, though lint_check skips the lint on this rollup.
        _, line = self.rollup_line({REVIEW_HEAD: [batch_run("all-jobs-passed", "completed", "success")]})
        self.assertRegex(line, rf"^#7 feat7 {REVIEW_HEAD[:9]} done: ", "a green rollup on the live head must leave the record done: " + line)
        self.assertIn("lint skipped", line, "a green all-jobs-passed on the live head does not read as lint skipped: " + line)
        self.assertNotIn("no lint", line, "a green all-jobs-passed on the live head still reads no lint: " + line)

    def test_the_green_rollup_skip_is_read_through_rollup_green(self):
        # Red on the code before the change: reviewed_read never asks rollup_green, so it cannot share the join's one reader of the rollup.
        calls = []
        def rollup_says_green(h, n, head):
            calls.append((n, head))
            return True
        with unittest.mock.patch.object(merge, "rollup_green", rollup_says_green):
            _, line = self.rollup_line({})
        self.assertIn((7, REVIEW_HEAD), calls, "reviewed_read did not ask rollup_green about pull request 7 at its live head")
        self.assertIn("lint skipped", line, "rollup_green said the rollup was green, and the line still does not read lint skipped: " + line)

    def test_a_done_record_with_no_rollup_on_the_live_head_still_reads_no_lint(self):  # control: green on the code before the change
        _, line = self.rollup_line({})
        self.assertIn("no lint", line, "a done record with no rollup must still read no lint: " + line)
        self.assertNotIn("lint skipped", line, line)

    def test_a_done_record_with_a_red_rollup_on_the_live_head_still_reads_no_lint(self):  # control: green on the code before the change
        _, line = self.rollup_line({REVIEW_HEAD: [batch_run("all-jobs-passed", "completed", "failure")]})
        self.assertIn("no lint", line, "a red rollup on the live head must still read no lint: " + line)
        self.assertNotIn("lint skipped", line, line)

    def test_a_done_record_with_a_pending_rollup_on_the_live_head_still_reads_no_lint(self):  # control: green on the code before the change
        _, line = self.rollup_line({REVIEW_HEAD: [batch_run("all-jobs-passed", "in_progress")]})
        self.assertIn("no lint", line, "a pending rollup on the live head must still read no lint: " + line)
        self.assertNotIn("lint skipped", line, line)

    def test_a_done_record_with_a_green_rollup_on_another_head_still_reads_no_lint(self):  # control: green on the code before the change
        _, line = self.rollup_line({REVIEW_OLD_HEAD: [batch_run("all-jobs-passed", "completed", "success")]})
        self.assertIn("no lint", line, "a green rollup on another head must not clear the live head: " + line)
        self.assertNotIn("lint skipped", line, line)

    MID_HEAD = "3e" * 20  # the head of a record that a later fix verifier starts from

    def chain_listing(self, *bodies):
        """The `--reviewed` listing of the stored chain `bodies`, oldest first, at REVIEW_HEAD with its lane lint PASS, so a done record reads done."""
        comments = [review_comment(i, 7, body) for i, body in enumerate(bodies, 1)] + [lint_of(7, REVIEW_HEAD)]
        return self.listing([batch_pull(7, REVIEW_HEAD)], comments)

    def test_a_fix_verifier_only_record_does_not_read_done_over_an_earlier_design_line_fail(self):
        # A stored chain: an earlier record whose last design reviewer line is FAIL or PARTIAL, then a record with no round line whose fix verifier
        # PASSes at that record's head. The newest record reads done on its own (scope), so the earlier design hold must keep the line from done.
        newest = record_text(head=REVIEW_HEAD, rounds=(), fix=(fix_verifier_line(head=REVIEW_OLD_HEAD, verdict="PASS"),))
        self.assertEqual(record_state(self, newest, head=REVIEW_HEAD), "done", "scope: the newest record alone must read done")
        for verdict in ("FAIL", "PARTIAL"):
            with self.subTest(verdict=verdict):
                earlier = record_text(head=REVIEW_OLD_HEAD, rounds=("Round 1: reviewer, sonnet, PASS", f"Round 1: design-reviewer, opus, {verdict}"))
                self.assertEqual(record_state(self, earlier, head=REVIEW_OLD_HEAD), "open", "scope: the earlier record must read open on its own")
                host, rc, out, err = self.chain_listing(earlier, newest)
                self.assertEqual(rc, 0, out + err)
                self.assertNotRegex(list_line(self, out, 7), rf"^#7 feat7 {REVIEW_HEAD[:9]} done: ",
                                    f"the newest record read done over an earlier design reviewer {verdict}, so the design hold was dropped")

    def test_a_fix_verifier_only_record_reads_done_over_an_earlier_design_line_pass_or_none(self):
        # Control for the chain above: the earlier record's last design reviewer line is PASS, or it holds none, so the newest record reads done.
        newest = record_text(head=REVIEW_HEAD, rounds=(), fix=(fix_verifier_line(head=REVIEW_OLD_HEAD, verdict="PASS"),))
        cases = (("PASS", ("Round 1: reviewer, sonnet, PASS", "Round 1: design-reviewer, opus, PASS")),
                 ("absent", ("Round 1: reviewer, sonnet, PASS",)))
        for label, rounds in cases:
            with self.subTest(design_line=label):
                earlier = record_text(head=REVIEW_OLD_HEAD, rounds=rounds)
                host, rc, out, err = self.chain_listing(earlier, newest)
                self.assertEqual(rc, 0, out + err)
                self.assertRegex(list_line(self, out, 7), rf"^#7 feat7 {REVIEW_HEAD[:9]} done: ")

    def test_a_design_line_fail_holds_through_two_fix_verifier_only_records(self):
        # The hold passes each record with no design reviewer line, not only the one before the newest. The middle record is a fix verifier on the
        # earlier head, and the newest is a fix verifier on the middle head. Alone, each of the two reads done (scope).
        earlier = record_text(head=REVIEW_OLD_HEAD, rounds=("Round 1: reviewer, sonnet, PASS", "Round 1: design-reviewer, opus, FAIL"))
        middle = record_text(head=self.MID_HEAD, rounds=(), fix=(fix_verifier_line(head=REVIEW_OLD_HEAD, verdict="PASS"),))
        newest = record_text(head=REVIEW_HEAD, rounds=(), fix=(fix_verifier_line(head=self.MID_HEAD, verdict="PASS"),))
        self.assertEqual(record_state(self, middle, head=self.MID_HEAD), "done", "scope: the middle record alone must read done")
        self.assertEqual(record_state(self, newest, head=REVIEW_HEAD), "done", "scope: the newest record alone must read done")
        host, rc, out, err = self.chain_listing(earlier, middle, newest)
        self.assertEqual(rc, 0, out + err)
        self.assertNotRegex(list_line(self, out, 7), rf"^#7 feat7 {REVIEW_HEAD[:9]} done: ",
                            "the newest record read done over an earlier design reviewer FAIL, through a fix verifier-only record")

    def test_a_later_design_line_pass_ends_the_hold_through_fix_verifier_only_records(self):
        # Control for the chain above: a full record at the middle head whose design reviewer PASSes ends the hold, so the newest reads done.
        earlier = record_text(head=REVIEW_OLD_HEAD, rounds=("Round 1: reviewer, sonnet, PASS", "Round 1: design-reviewer, opus, FAIL"))
        passed = record_text(head=self.MID_HEAD, rounds=("Round 1: reviewer, sonnet, PASS", "Round 1: design-reviewer, opus, PASS"))
        newest = record_text(head=REVIEW_HEAD, rounds=(), fix=(fix_verifier_line(head=self.MID_HEAD, verdict="PASS"),))
        self.assertEqual(record_state(self, passed, head=self.MID_HEAD), "done", "scope: the middle record alone must read done")
        host, rc, out, err = self.chain_listing(earlier, passed, newest)
        self.assertEqual(rc, 0, out + err)
        self.assertRegex(list_line(self, out, 7), rf"^#7 feat7 {REVIEW_HEAD[:9]} done: ")

    # A comment that opens with the review-record marker but does not parse is named, not ignored: the line names its id and the cause (the
    # offending line, or the field that is missing). The newest comment is the one that counts, so each case holds it alone.
    def unparsed_listing(self, body):
        """`merge --reviewed` over one open pull request whose only comment is `body`."""
        host, rc, out, err = self.listing([batch_pull(7, REVIEW_HEAD)], [review_comment(UNPARSED_CID, 7, body)])
        self.assertEqual(rc, 0, out + err)
        return out

    def assert_unparsed_case(self, body, causes):
        """`body` does not parse (scope), and the output names its comment by id and holds one of `causes` (each a word the cause must carry)."""
        self.assertIsNone(review_fn(self, "parse_review")(body), "fixture: the body parses, so the case tests nothing")
        out = self.unparsed_listing(body)
        self.assertIn(str(UNPARSED_CID), out, "merge --reviewed does not name the unparsed comment by its id:\n" + out)
        self.assertTrue(any(cause in out for cause in causes), f"merge --reviewed does not name the cause (one of {causes!r}):\n" + out)

    def test_unparsed_record_text_after_the_ci_line_is_named_by_reviewed(self):
        self.assert_unparsed_case(record_text(rounds=REVIEW_PASS) + "Thanks for the review.\n", ("Thanks for the review.", "CI line"))

    def test_unparsed_record_text_before_the_ci_line_is_named_by_reviewed(self):
        body = record_text(rounds=REVIEW_PASS).replace(REVIEW_CI_LINE, "Reviewed by hand, see the thread.\n" + REVIEW_CI_LINE)
        self.assert_unparsed_case(body, ("Reviewed by hand, see the thread.", "CI line"))

    def test_unparsed_record_with_a_kind_line_that_does_not_parse_is_named_by_reviewed(self):
        # a Kind value no record holds: the cause names the Kind line. A record with no Kind line is a normal change, so it parses.
        self.assert_unparsed_case(record_text(kind="bogus", rounds=REVIEW_PASS), ("Kind",))

    def test_unparsed_record_with_only_its_marker_is_named_by_reviewed(self):
        # the empty state: the marker and no field after it, so the first field, PR, is the missing one
        self.assert_unparsed_case(REVIEW_MARKER + "\n", ("PR:", "missing"))

    def test_unparsed_record_at_full_size_is_named_by_reviewed(self):
        # the full-size state: three failed rounds and a granted fourth, a Grant line, and text after the CI line. Without that text it parses (scope).
        full = record_text(rounds=(*REVIEW_FAILED_THREE, "Round 4: reviewer, opus, PASS"), grant=(f"Grant: {REVIEW_GRANT_TEXT}",), net="zero")
        parse_text(self, full)
        self.assert_unparsed_case(full + "Thanks for the review.\n", ("Thanks for the review.", "CI line"))

    # Each case below holds valid header lines, so the cause it names is the line that breaks.
    def test_unparsed_record_bad_round_line_is_named_by_reviewed(self):
        # a Round line whose verdict is none of PASS, FAIL or PARTIAL: the cause names that line
        self.assert_unparsed_case(record_text(rounds=("Round 1: reviewer, sonnet, MAYBE",)), ("Round 1: reviewer, sonnet, MAYBE",))

    def test_unparsed_record_stray_line_mid_record_is_named_by_reviewed(self):
        # a line between the rounds and Net value: the cause names that line
        self.assert_unparsed_case(record_text(rounds=(*REVIEW_PASS, "Thanks for the review.")), ("Thanks for the review.",))

    def test_unparsed_record_control_rule_above_pr_line_names_the_pr_line_by_reviewed(self):
        # Control: a rule right under the marker cuts the record before its PR line, so the cause names the PR line as missing
        body = REVIEW_MARKER + "\n---\n" + record_text(rounds=REVIEW_PASS).split("\n", 1)[1]
        self.assert_unparsed_case(body, ("the PR: line is missing",))

    def test_unparsed_record_control_well_formed_reads_done_by_reviewed(self):
        # Control: the same comment id holds a record that parses, which reads done, so the naming above concerns the broken text alone.
        parse_text(self, record_text(rounds=REVIEW_PASS))
        host, rc, out, err = self.listing([batch_pull(7, REVIEW_HEAD)], [review_comment(UNPARSED_CID, 7, record_text(rounds=REVIEW_PASS)), lint_of(7, REVIEW_HEAD)])
        self.assertEqual(rc, 0, out + err)
        self.assertRegex(list_line(self, out, 7), rf"^#7 feat7 {REVIEW_HEAD[:9]} done: ")

    def test_unparsed_record_control_marker_less_comment_is_not_named_by_reviewed(self):
        # Control: a comment that does not open with the marker is no record. The pull request reads no record, and the id is not named.
        body = record_text(rounds=REVIEW_PASS).replace(REVIEW_MARKER + "\n", "", 1) + "Thanks for the review.\n"
        host, rc, out, err = self.listing([batch_pull(7, REVIEW_HEAD)], [review_comment(UNPARSED_CID, 7, body)])
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(no_record_numbers(out), {7}, out)
        self.assertNotIn(str(UNPARSED_CID), out, "merge --reviewed named a comment that carries no review-record marker:\n" + out)

class ReleaseHost(PullsHost):
    """A PullsHost for `merge --release-check`. A number in `closed` answers `pulls/<n>` as a closed pull request (the open list leaves it out),
    a number in `broken` fails that read, `gh_missing` makes every pull request read raise what a missing gh raises, and any other number that is
    not open answers 404, as GitHub does for a pull request that does not exist."""

    def __init__(self, pulls, closed=(), broken=(), gh_missing=False, **reads):
        super().__init__(pulls, {}, **reads)
        self.closed, self.broken, self.gh_missing = list(closed), set(broken), gh_missing

    def pr(self, n):
        if self.gh_missing:
            raise FileNotFoundError(2, "No such file or directory", "gh")  # subprocess's error when gh is not on PATH
        return super().pr(n)

    def pull_reply(self, n):
        if n in self.broken:
            return 1, "gh: could not read the pull request"
        for d in self.closed:
            if d["number"] == n:
                return 0, json.dumps({**d, "state": "closed", "merged": False, "mergeable": None, "mergeable_state": "unknown", "body": "",
                                      "changed_files": 1})
        return super().pull_reply(n)

class ReleaseCheck(tm.ReviewEnv):
    """`merge --release-check N [N ...] [--lint N@SHA:VERDICT ...]`: one line per pull request given, in the order given: `#N PASS`, or `#N FAIL: `
    and its reasons joined by `; `. A PASS whose lint is UNKNOWN-AT-CAP reads `#N PASS (lint unknown at cap)`. Six checks, each a reason when it fails:
    the pull request is open; its newest review record is done at the live head (review_state, as `--reviewed` reads it); the newest record is
    unedited; its lint verdict is PASS or UNKNOWN-AT-CAP for the live head (missing, FAIL, or a SHA that is not the live head is a reason); the merge
    result is clean (git merge-tree); and a base that is not the default branch has its open pull request in the call, and that one passes.
    Exit 0 only when every line is a PASS. A case's pull requests sit at the feature branch's real commit, so the merge-tree check can read them."""

    SHA_RULE = r"(?i)\bsha\b|40[- ]hex"  # a usage error for a lint in the wrong form names the sha rule

    @staticmethod
    def error_line(err):
        """The error lines of a usage error. The usage block names every flag, so `--head SHA` in it would match SHA_RULE on any refusal."""
        return "\n".join(line for line in err.splitlines() if "error:" in line)

    def live(self, n, base="main", head=None):
        """Pull request n, open, at the feature branch's real head unless `head` is given."""
        return batch_pull(n, head or self.head("feat"), base=base)

    def review(self, n, head=None, updated=None, **kw):
        """The review record comment of pull request n: done at the live head unless `head` is given, unedited unless `updated` is. `kw` goes to record_text."""
        return review_comment(n, n, record_text(n=n, head=head or self.head(), **kw), updated=updated)

    def lints(self, numbers, verdict="PASS", heads=None):
        """The --lint flags that give each pull request number the verdict, bound to its head: `heads` maps a number to the sha it is bound to,
        and a number it does not name is bound to the feature branch's head."""
        heads, feat = heads or {}, self.head("feat")
        return [flag for n in numbers for flag in ("--lint", f"{n}@{heads.get(n, feat)}:{verdict}")]

    def assert_lint_refused(self, lint):
        """A usage error for `--lint lint`: rc 2, and stderr names the sha rule."""
        _, err = self.assert_usage_error("--release-check", "7", "--lint", lint)
        self.assertRegex(self.error_line(err), self.SHA_RULE, f"the refusal of --lint {lint} does not name the sha rule: " + err)

    def release(self, numbers, lint=None, pulls=None, comments=None, closed=(), broken=(), gh_missing=False, extra=(), **reads):
        """-> (rc, lines, err, host) of `merge --release-check numbers`. Each pull request is open, reviewed and lint-passed unless the argument
        says otherwise: `pulls`, `comments` and `lint` (the --lint flags) replace the defaults. The default lint is bound to each pull request's head.
        `extra` holds more flags for the run, such as --config."""
        numbers = list(numbers)
        pulls = [self.live(n) for n in numbers] if pulls is None else pulls
        comments = [self.review(n) for n in numbers] if comments is None else comments
        heads = {p["number"]: p["head"]["sha"] for p in [*pulls, *closed]}
        lint = self.lints(numbers, heads=heads) if lint is None else lint
        host = ReleaseHost(pulls, closed=closed, broken=broken, gh_missing=gh_missing, comments=list(comments), **reads)
        rc, out, err = self.run_args("--release-check", *map(str, numbers), *lint, *extra, host=host)
        self.assertIn(rc, (0, 1), f"merge refused the --release-check line (rc {rc}):\n{err}")  # the flag is accepted before any line is read
        return rc, out.splitlines(), err, host

    def line_of(self, lines, n):
        """The one line pull request n has in `lines`."""
        found = [l for l in lines if l.startswith(f"#{n} ")]
        self.assertEqual(len(found), 1, f"want one line for #{n}:\n" + "\n".join(lines))
        return found[0]

    def assert_fails_alone(self, line, n, pattern):
        """`line` is `#n FAIL: ` with one reason, and that reason matches `pattern`."""
        self.assertTrue(line.startswith(f"#{n} FAIL: "), line)
        reason = line[len(f"#{n} FAIL: "):]
        self.assertNotIn("; ", reason, "more than one reason on one line: " + line)
        self.assertRegex(reason, pattern, line)

    def stacked(self):
        """feat7 at the feature head, and feat8 one commit on it: the stacked pair. -> feat8's real sha."""
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "push", "-q", "origin", "origin/feat:refs/heads/feat7")
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", "feat8", "origin/feat7")
        put(os.path.join(o, "stacked.txt"), "stacked\n")
        sh(o, "git", "add", "-A"); sh(o, "git", "commit", "-q", "-m", "feat8"); sh(o, "git", "push", "-q", "origin", "feat8")
        sh(self.co, "git", "fetch", "-q", "origin")
        return sh(self.co, "git", "rev-parse", "origin/feat8")

    # The baseline, the output shape and the exit code

    def test_all_six_checks_green_give_one_pass_line_and_write_nothing(self):
        before, locked = self.refs(), self.lock_ref()
        rc, lines, err, _ = self.release([7])
        self.assertEqual((rc, lines), (0, ["#7 PASS"]), err)
        self.assertEqual(self.refs(), before, "the check pushed")
        self.assertEqual(self.lock_ref(), locked, "the check took the merge lock")

    def test_one_line_per_pr_in_the_order_given(self):
        rc, lines, err, _ = self.release([9, 7, 8])
        self.assertEqual(lines, ["#9 PASS", "#7 PASS", "#8 PASS"], err)
        self.assertEqual(rc, 0, err)

    def test_every_pr_of_a_full_list_gets_its_line(self):
        numbers = list(range(25, 0, -1))
        rc, lines, err, _ = self.release(numbers)
        self.assertEqual(lines, [f"#{n} PASS" for n in numbers], err)
        self.assertEqual(rc, 0, err)

    def test_a_repeated_release_check_flag_adds_its_numbers_to_the_list(self):
        pulls, comments = [self.live(5), self.live(6)], [self.review(5), self.review(6)]
        rc, out, err = self.run_args("--release-check", "5", "6", *self.lints([5, 6]), host=ReleaseHost(pulls, comments=comments))  # control: one flag
        self.assertEqual((rc, out.splitlines()), (0, ["#5 PASS", "#6 PASS"]), err)
        rc, out, err = self.run_args("--release-check", "5", "--release-check", "6", *self.lints([5, 6]),
                                     host=ReleaseHost(pulls, comments=comments))
        self.assertEqual(out.splitlines(), ["#5 PASS", "#6 PASS"],
                         "a repeated --release-check flag replaces the numbers the flag before it gave: " + out + err)
        self.assertEqual(rc, 0, err)

    def test_a_duplicate_number_gets_one_line_at_its_first_position(self):
        # One --lint per number: a second verdict for the same number is a usage error, which is not what this case reads.
        _, lines, err, _ = self.release([5, 5], pulls=[self.live(5)], comments=[self.review(5)], lint=self.lints([5]))
        self.assertEqual(lines, ["#5 PASS"], err)
        rc, lines, err, _ = self.release([5, 7, 5], pulls=[self.live(5), self.live(7)], comments=[self.review(5), self.review(7)],
                                         lint=self.lints([5, 7]))
        self.assertEqual((rc, lines), (0, ["#5 PASS", "#7 PASS"]), err)

    def test_no_open_pr_still_gives_each_number_a_fail_line(self):
        rc, lines, err, _ = self.release([7, 8], pulls=[])
        self.assertEqual(rc, 1, err)
        self.assertEqual([l.split(":", 1)[0] for l in lines], ["#7 FAIL", "#8 FAIL"], err)

    def test_exit_is_0_only_when_every_line_is_pass(self):
        rc, lines, err, _ = self.release([7, 8], lint=[*self.lints([7]), *self.lints([8], "UNKNOWN-AT-CAP")])
        self.assertEqual((rc, lines), (0, ["#7 PASS", "#8 PASS (lint unknown at cap)"]), err)
        rc, lines, err, _ = self.release([7, 8], lint=[*self.lints([7]), *self.lints([8], "FAIL")])
        self.assertEqual(rc, 1, err)
        self.assertEqual(lines[0], "#7 PASS", err)
        self.assertTrue(lines[1].startswith("#8 FAIL: "), err)

    def test_two_failing_checks_share_one_line_joined_by_semicolons(self):
        _, lines, err, _ = self.release([8], pulls=[self.live(8)], comments=[], lint=[])
        line = self.line_of(lines, 8)
        self.assertIn("no review record", line, err)
        self.assertIn("lint", line, err)
        self.assertEqual(line.count("; "), 1, "the reasons are not joined by one '; ': " + line)

    # A pull request with no record beside one with a record

    def test_incident_a_pr_with_no_record_beside_a_done_one_prints_no_record(self):
        rc, lines, err, _ = self.release([7, 8], comments=[self.review(7)])
        self.assertEqual(lines, ["#7 PASS", "#8 FAIL: no review record"], err)
        self.assertEqual(rc, 1, err)

    # Check 1: the pull request is open

    def test_check_1_a_closed_pr_fails_alone_and_an_open_one_passes(self):
        _, lines, err, _ = self.release([7], pulls=[], closed=[self.live(7)])
        self.assert_fails_alone(self.line_of(lines, 7), 7, r"open|closed|merged")
        _, lines, err, _ = self.release([7])
        self.assertEqual(lines, ["#7 PASS"], err)

    def test_check_1_a_pr_that_does_not_exist_gets_a_fail_unknown_line(self):
        rc, lines, err, _ = self.release([7, 99], pulls=[self.live(7)], comments=[self.review(7)])
        self.assertEqual(lines[0], "#7 PASS", err)
        self.assertRegex(self.line_of(lines, 99), r"^#99 FAIL: unknown", err)
        self.assertEqual(rc, 1, err)

    def test_a_pr_whose_read_fails_gets_a_fail_unknown_line(self):
        rc, lines, err, _ = self.release([7, 8], broken=[8])
        self.assertEqual(lines[0], "#7 PASS", err)
        self.assertRegex(self.line_of(lines, 8), r"^#8 FAIL: unknown", err)
        self.assertEqual(rc, 1, err)

    def test_a_failed_comment_read_gives_every_pr_a_fail_unknown_line(self):
        rc, lines, err, _ = self.release([7, 8], comments_error="reading issue comments from GitHub failed")
        self.assertEqual(len(lines), 2, err)
        for n in (7, 8):
            self.assert_fails_alone(self.line_of(lines, n), n, r"unknown")
        self.assertEqual(rc, 1, err)

    # Reads that fail: every number still gets its line, and its reason names the cause

    def test_a_missing_gh_gives_every_pr_a_fail_unknown_line_and_no_traceback(self):
        try:
            rc, lines, err, _ = self.release([7, 8], gh_missing=True)
        except Exception as e:  # the check raised: no line printed for any pull request
            self.fail(f"release-check raised {type(e).__name__} instead of a line for each pull request: {e}")
        for n in (7, 8):
            self.assertRegex(self.line_of(lines, n), rf"^#{n} FAIL: unknown \(.+\)$", err)
        self.assertEqual(rc, 1, err)

    def assert_unknown_line_each(self, lines, numbers, err):
        """One line per distinct number, in order of first appearance, each `#N FAIL: unknown (...)`, and no other line."""
        want = list(dict.fromkeys(numbers))
        self.assertEqual(len(lines), len(want), f"want one line for each of {want}, got {len(lines)}:\n" + "\n".join(lines) + "\n" + err)
        for n, line in zip(want, lines):
            self.assertRegex(line, rf"^#{n} FAIL: unknown \(.+\)$", err)

    def release_past_sh(self, numbers, stub):
        """-> (rc, lines, err) of `merge --release-check numbers` with merge.sh patched. `stub(args)` raises, or returns (code, text) for a call
        it names, and returns None for every other call, which runs the real sh. The pull requests and review records are read before the patch."""
        head = self.head("feat")
        pulls = [self.live(n, head=head) for n in dict.fromkeys(numbers)]
        comments = [self.review(n, head=head) for n in dict.fromkeys(numbers)]
        real_sh = merge.sh

        def patched(args, *a, **kw):
            answer = stub(args)
            return real_sh(args, *a, **kw) if answer is None else answer

        with unittest.mock.patch.object(merge, "sh", side_effect=patched):
            rc, lines, err, _ = self.release(numbers, pulls=pulls, comments=comments, lint=self.lints(dict.fromkeys(numbers)))
        return rc, lines, err

    @staticmethod
    def no_checkout(args):
        """The stub of a folder that is not a git checkout: `git rev-parse --show-toplevel` fails there, and every other call runs."""
        if args[:1] == ["git"] and "rev-parse" in args and "--show-toplevel" in args:
            return 128, "fatal: not a git repository (or any of the parent directories): .git"
        return None

    def test_outside_a_git_checkout_every_pr_gets_a_fail_unknown_line(self):
        _, lines, err, _ = self.release([7, 8, 7], lint=self.lints([7, 8]))  # control: in a checkout, one PASS line per distinct number
        self.assertEqual(lines, ["#7 PASS", "#8 PASS"], err)
        rc, lines, err = self.release_past_sh([7, 8, 7], self.no_checkout)
        self.assertEqual(rc, 1, err)
        self.assert_unknown_line_each(lines, [7, 8, 7], err)

    def test_outside_a_git_checkout_a_full_list_gets_a_fail_unknown_line_each(self):
        numbers = list(range(25, 0, -1))
        _, lines, err, _ = self.release(numbers)  # control: the full list passes in a checkout
        self.assertEqual(lines, [f"#{n} PASS" for n in numbers], err)
        rc, lines, err = self.release_past_sh(numbers, self.no_checkout)
        self.assertEqual(rc, 1, err)
        self.assert_unknown_line_each(lines, numbers, err)

    def test_missing_git_every_pr_gets_a_fail_unknown_line_and_no_traceback(self):
        _, lines, err, _ = self.release([7, 8, 7], lint=self.lints([7, 8]))  # control: in a checkout, one PASS line per distinct number
        self.assertEqual(lines, ["#7 PASS", "#8 PASS"], err)

        def no_git(args):
            if args[:1] == ["git"]:
                raise FileNotFoundError(2, "No such file or directory", "git")  # subprocess's error when git is not on PATH
            return None

        try:
            rc, lines, err = self.release_past_sh([7, 8, 7], no_git)
        except Exception as e:  # the check raised: no line printed for any pull request
            self.fail(f"release-check raised {type(e).__name__} instead of a line for each pull request: {e}")
        self.assertEqual(rc, 1, err)
        self.assert_unknown_line_each(lines, [7, 8, 7], err)

    def test_a_git_fetch_that_times_out_gives_every_pr_a_fail_unknown_line(self):
        self.assert_git_timeout_gives_unknown("fetch")

    def test_a_git_merge_tree_that_times_out_gives_every_pr_a_fail_unknown_line(self):
        self.assert_git_timeout_gives_unknown("merge-tree")

    def assert_git_timeout_gives_unknown(self, name):
        """The one git call `name` times out, every other git call runs. Each pull request still gets a FAIL unknown line."""
        real_git = merge.git

        def slow(cwd, *a, input=None):
            if a[:1] == (name,):
                raise subprocess.TimeoutExpired(cmd=["git", *a], timeout=60)
            return real_git(cwd, *a, input=input)

        with unittest.mock.patch.object(merge, "git", side_effect=slow):
            try:
                rc, lines, err, _ = self.release([7, 8])
            except Exception as e:
                self.fail(f"a timed-out git {name} raised {type(e).__name__} instead of a line for each pull request: {e}")
        for n in (7, 8):
            self.assertRegex(self.line_of(lines, n), rf"^#{n} FAIL: unknown \(.+\)$", err)
        self.assertEqual(rc, 1, err)

    def test_a_head_the_clone_cannot_fetch_names_the_reason_git_gave(self):
        head = "f" * 40  # no commit of the repo has this sha, and origin has no refs/pull/7/head to fetch
        rc, lines, err, _ = self.release([7], pulls=[self.live(7, head=head)], comments=[self.review(7, head=head)])
        line = self.line_of(lines, 7)
        self.assertRegex(line, r"^#7 FAIL: unknown \(", err)
        self.assertIn("couldn't find remote ref refs/pull/7/head", line, "the reason drops git's own fetch output: " + line)
        self.assertEqual(rc, 1, err)

    # Check 2: the newest record is done at the live head

    def test_check_2_a_record_not_done_at_the_live_head_fails_with_its_state_why(self):
        bad = {
            "stale": (self.review(7, head=REVIEW_OLD_HEAD), "#7 FAIL: the record is for head 0f0f0f0f0"),  # REVIEW_OLD_HEAD's first 9 characters
            "open": (self.review(7, rounds=("Round 1: reviewer, sonnet, FAIL",)), "#7 FAIL: round 1 is not passed"),
            "negative": (self.review(7, net="negative"), "#7 FAIL: net value is negative, so this head does not land: land the part that works "
                                                         "and put the rest in a new pull request with its own three rounds"),
            "bad": (self.review(7, rounds=("Round 1: reviewer, sonnet, MAYBE",)), "#7 FAIL: the newest record does not parse"),
        }
        for state, (comment, want) in bad.items():
            with self.subTest(state=state):
                reads = self.one_commit_reads() if state == "stale" else {}  # a stale record's clean-merge walk reads the live head
                _, lines, err, host = self.release([7], comments=[comment], **reads)
                if state == "stale":
                    self.assertIn(self.head("feat"), host.commit_reads, "the stale record's walk did not read the live head, so the case tests nothing")
                self.assertEqual(lines, [want], err)
        _, lines, err, _ = self.release([7], comments=[self.review(7)])
        self.assertEqual(lines, ["#7 PASS"], err)

    def one_commit_reads(self):
        """-> the commit reads of `release` for a live head that is one commit on a parent with another tree. The clean-merge walk of a stale
        record reads that head, finds no merge and stops there, so its line keeps the state alone, with no unknown suffix."""
        live, parent = self.head("feat"), "ab" * 20
        return {"commits": {live: [parent], parent: []}, "trees": {live: "cd" * 20, parent: "ef" * 20}}

    def test_check_2_b_a_stale_record_whose_walk_cannot_read_the_head_names_the_unknown_walk(self):
        # Control: the walk's commit read fails, so the stale line keeps its state and adds the unknown why, the one the walk gives.
        rc, lines, err, _ = self.release([7], comments=[self.review(7, head=REVIEW_OLD_HEAD)])
        line = self.line_of(lines, 7)
        self.assertTrue(line.startswith("#7 FAIL: the record is for head 0f0f0f0f0; "), line)
        self.assertIn(f"; {merge.REVIEW_SURVIVAL_UNKNOWN} (", line, "the stale line lacks the unknown walk's why: " + line)
        self.assertEqual(rc, 1, err)

    def test_check_2_a_record_that_names_another_pr_does_not_count_for_this_one(self):
        stray = review_comment(9, 7, record_text(n=8, head=self.head()))  # on #7's thread, but it names #8
        rc, lines, err, _ = self.release([7, 8], comments=[stray, self.review(8)])
        self.assert_fails_alone(self.line_of(lines, 7), 7, r"record")
        self.assertEqual(self.line_of(lines, 8), "#8 PASS", err)
        self.assertEqual(rc, 1, err)

    def test_check_2_a_stacked_pr_whose_head_merges_its_own_base_after_review_fails_stale(self):
        # The review is done at fx.fixed. The head merges feat, the base of #8, which is no clean merge of main, so the record reads stale and #8 fails
        # alone. Control: at its reviewed head #8 passes, with its base pull request #7 (head feat-base) in the call and passing.
        fx = self.real_commits()
        reads = dict(commits=fx.parents, trees=fx.trees, compares={**fx.on_main, **fx.on_stack})

        def pulls(head8):
            return [batch_pull(7, fx.feat, head_ref="feat-base"), batch_pull(8, head8, base="feat-base", head_ref="feat8")]

        comments = [self.review(7, head=fx.feat), self.review(8, head=fx.fixed)]
        rc, lines, err, _ = self.release([8, 7], pulls=pulls(fx.fixed), comments=comments, **reads)
        self.assertEqual((rc, lines), (0, ["#8 PASS", "#7 PASS"]), "control: the stacked pull request at its reviewed head does not pass:\n" + err)
        rc, lines, err, _ = self.release([8, 7], pulls=pulls(fx.stacked), comments=comments, **reads)
        self.assertFalse(self.line_of(lines, 8).startswith("#8 PASS"),
                         "a stacked pull request whose head merges its own base after review passed the release check:\n" + err)
        self.assert_fails_alone(self.line_of(lines, 8), 8, rf"the record is for head {fx.fixed[:9]}")
        self.assertEqual(self.line_of(lines, 7), "#7 PASS", err)
        self.assertEqual(rc, 1, err)

    def test_check_2_a_fix_verifier_only_record_after_an_earlier_design_fail_fails_the_release_check(self):
        # Catches: release_check reading the newest record alone, so a record with no round line reads done over the design reviewer FAIL of an
        # earlier record, which review_state holds open. Control: the same pair with the design reviewer PASS passes, so the FAIL is the one reason.
        fix = fix_verifier_line(head=REVIEW_OLD_HEAD, verdict="PASS")
        newest = record_text(head=self.head(), rounds=(), fix=(fix,))
        self.assertEqual(record_state(self, newest, head=self.head()), "done", "scope: the newest record alone must read done at the live head")
        for design in ("PASS", "FAIL"):
            with self.subTest(design=design):
                earlier = record_text(head=REVIEW_OLD_HEAD, rounds=("Round 1: reviewer, sonnet, PASS", f"Round 1: design-reviewer, opus, {design}"))
                rc, lines, err, _ = self.release([7], comments=[review_comment(1, 7, earlier), review_comment(2, 7, newest)])
                if design == "PASS":
                    self.assertEqual((rc, lines), (0, ["#7 PASS"]), err)
                else:
                    self.assert_fails_alone(self.line_of(lines, 7), 7, r"design reviewer")
                    self.assertEqual(rc, 1, err)

    # Check 3: the newest record is unedited

    def test_check_3_an_edited_newest_record_fails_alone_and_an_unedited_one_passes(self):
        _, lines, err, _ = self.release([7], comments=[self.review(7, updated="2026-10-03T00:00:00Z")])
        self.assert_fails_alone(self.line_of(lines, 7), 7, r"edit")
        _, lines, err, _ = self.release([7])
        self.assertEqual(lines, ["#7 PASS"], err)

    def test_check_3_only_the_newest_record_is_read_for_an_edit(self):
        older = self.review(7, rounds=("Round 1: reviewer, sonnet, FAIL",), updated="2026-10-03T00:00:00Z")
        newest = review_comment(8, 7, record_text(n=7, head=self.head(), rounds=REVIEW_PASS), created="2026-10-04T00:00:00Z")
        _, lines, err, _ = self.release([7], comments=[older, newest])
        self.assertEqual(lines, ["#7 PASS"], err)

    # Check 4: the lint verdict, bound to the live head

    def test_check_4_a_missing_or_failed_lint_fails_alone(self):
        for name, lint in (("missing", []), ("FAIL", self.lints([7], "FAIL"))):
            with self.subTest(lint=name):
                _, lines, err, _ = self.release([7], lint=lint)
                self.assert_fails_alone(self.line_of(lines, 7), 7, r"lint")

    def test_check_4_a_pass_or_unknown_at_cap_passes(self):
        for verdict, want in (("PASS", "#7 PASS"), ("UNKNOWN-AT-CAP", "#7 PASS (lint unknown at cap)")):
            with self.subTest(lint=verdict):
                _, lines, err, _ = self.release([7], lint=self.lints([7], verdict))
                self.assertEqual(lines, [want], err)

    def test_check_4_the_unknown_at_cap_suffix_is_for_a_pass_only(self):
        _, lines, err, _ = self.release([7, 8], comments=[self.review(7)], lint=self.lints([7, 8], "UNKNOWN-AT-CAP"))
        self.assertEqual(self.line_of(lines, 7), "#7 PASS (lint unknown at cap)", err)
        self.assertEqual(self.line_of(lines, 8), "#8 FAIL: no review record", err)  # 8 fails its review check: no suffix on a FAIL line

    def test_check_4_a_lint_for_another_head_fails_alone_and_names_both_shas(self):
        live, other = self.head("feat"), REVIEW_OLD_HEAD  # the feature branch's head, and a sha that is not it
        rc, out, err = self.run_args("--release-check", "7", "--lint", f"7@{other}:PASS", host=ReleaseHost([self.live(7)], comments=[self.review(7)]))
        self.assertEqual(rc, 1, out + err)
        line = self.line_of(out.splitlines(), 7)
        self.assert_fails_alone(line, 7, r"live head")
        self.assertIn(other[:9], line, "the reason does not name the lint's head: " + line)
        self.assertIn(live[:9], line, "the reason does not name the live head: " + line)

    def test_check_4_a_lint_for_the_live_head_passes_and_prints_exactly_pr_pass(self):
        live = self.head("feat")
        rc, out, err = self.run_args("--release-check", "7", "--lint", f"7@{live}:PASS", host=ReleaseHost([self.live(7)], comments=[self.review(7)]))
        self.assertEqual((rc, out), (0, "#7 PASS\n"), err)

    def test_check_4_the_bare_lint_form_is_a_usage_error(self):
        # A verdict with no sha is bound to no head, so it is refused. The host has the pull request, so a parser that takes the form runs the checks.
        rc, out, err = self.run_args("--release-check", "7", "--lint", "7:PASS", host=ReleaseHost([self.live(7)], comments=[self.review(7)]))
        self.assertEqual((rc, out), (2, ""), err)
        self.assertRegex(self.error_line(err), self.SHA_RULE, "the refusal of the bare form does not name the sha rule: " + err)

    def test_check_4_a_lint_for_a_number_not_in_the_call_is_ignored(self):
        _, lines, err, _ = self.release([7], lint=[*self.lints([7]), *self.lints([9], "FAIL")])
        self.assertEqual(lines, ["#7 PASS"], err)

    # Check 5: the merge result is clean

    def test_check_5_a_clean_merge_passes_and_a_conflict_with_main_fails_alone(self):
        _, lines, err, _ = self.release([7])
        self.assertEqual(lines, ["#7 PASS"], err)
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", "main", "origin/main")
        put(os.path.join(o, "docs/decisions/second.md"), record("rival", "rival"))  # the feature branch adds this file with other text
        sh(o, "git", "add", "-A"); sh(o, "git", "commit", "-q", "-m", "main adds the same file"); sh(o, "git", "push", "-q", "origin", "main")
        sh(self.co, "git", "fetch", "-q", "origin")
        _, lines, err, _ = self.release([7])
        self.assert_fails_alone(self.line_of(lines, 7), 7, r"conflict|clean")

    def test_check_5_a_merge_that_cannot_run_fails_unknown(self):
        head = "f" * 40  # no commit of the repo has this sha
        _, lines, err, _ = self.release([7], pulls=[self.live(7, head=head)], comments=[self.review(7, head=head)])
        self.assert_fails_alone(self.line_of(lines, 7), 7, r"unknown")

    # Check 6: the stack

    def test_check_6_a_stacked_pr_passes_with_its_base_pr_in_the_call(self):
        feat8 = self.stacked()
        pulls = [self.live(7), self.live(8, base="feat7", head=feat8)]
        rc, lines, err, _ = self.release([8, 7], pulls=pulls, comments=[self.review(7), self.review(8, head=feat8)])
        self.assertEqual((rc, lines), (0, ["#8 PASS", "#7 PASS"]), err)

    def test_check_6_a_stacked_pr_fails_naming_its_base_when_the_base_pr_is_not_in_the_call(self):
        feat8 = self.stacked()
        pulls = [self.live(7), self.live(8, base="feat7", head=feat8)]
        _, lines, err, _ = self.release([8], pulls=pulls, comments=[self.review(7), self.review(8, head=feat8)])
        self.assert_fails_alone(self.line_of(lines, 8), 8, r"feat7")

    def test_check_6_a_stacked_pr_fails_naming_its_base_when_no_open_pr_has_that_base(self):
        feat8 = self.stacked()
        _, lines, err, _ = self.release([8], pulls=[self.live(8, base="feat7", head=feat8)], comments=[self.review(8, head=feat8)])
        self.assert_fails_alone(self.line_of(lines, 8), 8, r"feat7")

    def test_check_6_a_stacked_pr_fails_when_its_base_pr_fails(self):
        feat8 = self.stacked()
        pulls = [self.live(7), self.live(8, base="feat7", head=feat8)]
        _, lines, err, _ = self.release([8, 7], pulls=pulls, comments=[self.review(8, head=feat8)])  # no record for #7
        self.assertEqual(self.line_of(lines, 7), "#7 FAIL: no review record", err)
        self.assert_fails_alone(self.line_of(lines, 8), 8, r"#7|feat7")

    def test_check_6_a_closed_pr_on_the_base_head_does_not_fail_a_stacked_pr_whose_open_base_passes(self):
        # Two pull requests share the head branch feat7: #6 is closed and comes first in the call, #7 is open and passes.
        feat8 = self.stacked()
        feat = self.head("feat")
        closed6 = {**batch_pull(6, feat), "head": {"ref": "feat7", "sha": feat}}
        _, lines, err, _ = self.release([5, 7], pulls=[self.live(5, base="feat7", head=feat8), self.live(7)],
                                        comments=[self.review(5, head=feat8), self.review(7)])  # control: no closed pull request on that head
        self.assertEqual(lines, ["#5 PASS", "#7 PASS"], err)
        _, lines, err, _ = self.release([5, 6, 7], pulls=[self.live(5, base="feat7", head=feat8), self.live(7)], closed=[closed6],
                                        comments=[self.review(5, head=feat8), self.review(7)])
        self.assertEqual(self.line_of(lines, 6), "#6 FAIL: the pull request is closed, not open", err)
        self.assertEqual(self.line_of(lines, 7), "#7 PASS", err)
        self.assertEqual(self.line_of(lines, 5), "#5 PASS", err)

    def test_check_6_a_stack_cycle_fails_both_prs_each_naming_the_other_and_ends(self):
        feat8 = self.stacked()
        pulls = [self.live(7, base="feat8"), self.live(8, base="feat7", head=feat8)]  # #7 is based on #8's head, and #8 on #7's
        rc, lines, err, _ = self.release([7, 8], pulls=pulls, comments=[self.review(7), self.review(8, head=feat8)])
        self.assert_fails_alone(self.line_of(lines, 7), 7, r"#8")
        self.assert_fails_alone(self.line_of(lines, 8), 8, r"#7")
        self.assertEqual(rc, 1, err)

    # The usage: the flags, the lint verdicts and the numbers

    def test_lint_takes_a_full_sha_and_a_verdict_and_nothing_else(self):
        live = self.head("feat")
        for bad in (f"7@{live}:pass", f"7@{live}:MAYBE", f"7@{live}", f"7@{live}:", f"7{live}:PASS"):
            with self.subTest(lint=bad):
                self.assert_lint_refused(bad)
        _, lines, err, _ = self.release([7], lint=self.lints([7]))
        self.assertEqual(lines, ["#7 PASS"], err)

    def test_a_short_or_upper_case_sha_is_a_usage_error_that_names_the_sha(self):
        live = self.head("feat")
        for bad in (live[:7], live[:39], live.upper()):
            with self.subTest(sha=bad):
                self.assert_lint_refused(f"7@{bad}:PASS")
        _, lines, err, _ = self.release([7], lint=self.lints([7]))  # control: the full lower-case sha passes
        self.assertEqual(lines, ["#7 PASS"], err)

    def test_two_lint_flags_for_one_pr_are_a_usage_error(self):
        live = self.head("feat")
        _, err = self.assert_usage_error("--release-check", "7", "--lint", f"7@{live}:PASS", "--lint", f"7@{live}:FAIL")
        self.assertIn("more than one verdict", err, "the refusal does not say why: " + err)

    def test_release_check_stands_alone(self):
        for argv in (("--release-check", "7", "--confirm"), ("--release-check", "7", "--reviewed"), ("--release-check", "7", "--lane-lint"),
                     ("--release-check", "7", "--review-record", "--head", REVIEW_HEAD), ("--release-check", "7", "--role", "coordinator"),
                     ("--release-check", "7", "--unlock"), ("--release-check", "7", "--idle-lanes"), ("--release-check", "7", "--root", self.co),
                     ("7", "--release-check", "7"), ("--release-check",)):
            with self.subTest(argv=argv):
                self.assert_usage_error(*argv)
        rc, lines, err, _ = self.release([7])
        self.assertEqual(rc, 0, err)

    def test_lint_goes_with_release_check(self):
        # On main, argparse reads --lint as an abbreviation of --lint-unknown-ok, which is refused for another reason. The refusal must name --release-check.
        live = self.head("feat")
        for argv in (("--reviewed", "--lint", f"7@{live}:PASS"), ("7", "--lint", f"7@{live}:PASS")):
            with self.subTest(argv=argv):
                _out, err = self.assert_usage_error(*argv)
                # The usage block names every flag, --release-check too, so only the error line can say what the refusal is for.
                self.assertRegex(err, r"error: [^\n]*--release-check", "the refusal does not name --release-check: " + err)

    def test_a_pr_number_that_is_not_a_number_is_a_usage_error(self):
        rc, out, err = self.run_args("--release-check", "seven", "--lint", f"7@{self.head('feat')}:PASS")
        self.assertEqual(rc, 2, out + err)
        self.assertNotIn("unrecognized arguments", err, err)

    # A clean merge of main after the reviewed head (decision pr-review-record). --release-check reads the record as --reviewed does.

    def release_at(self, fx, head, record_head):
        """-> (rc, lines, err) of --release-check on pull request 7 at `head`, its one record for `record_head`, and the commits, trees and
        compares of fx. The lint is PASS on `head`."""
        rc, lines, err, _ = self.release([7], lint=self.lints([7], heads={7: head}), pulls=[self.live(7, head=head)],
                                         comments=[self.review(7, head=record_head)], commits=fx.parents, trees=fx.trees, compares=fx.on_main)
        return rc, lines, err

    def test_a_clean_merge_of_main_after_the_reviewed_head_passes_the_release_check(self):
        # Catches: --release-check reading the record by review_state alone, so the reviewed head plus a clean merge of main FAILs as stale, while
        # --reviewed reads the same record as done.
        fx = self.real_commits()
        self.base_tip(fx.main2)
        r = subprocess.run(["git", "merge-tree", "--write-tree", fx.main2, fx.clean], cwd=self.co, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, "fixture: git's merge of main2 and the clean merge is not clean:\n" + r.stdout + r.stderr)
        rc, lines, err = self.release_at(fx, fx.clean, fx.fixed)
        self.assertEqual((rc, lines), (0, ["#7 PASS"]), err)

    def test_b_the_reviewed_head_passes_the_release_check_on_the_same_base(self):
        # Control: the release check gives PASS for the record at its own head, on the base the case above uses, so that case's FAIL is the clean merge's alone.
        fx = self.real_commits()
        self.base_tip(fx.main2)
        rc, lines, err = self.release_at(fx, fx.fixed, fx.fixed)
        self.assertEqual((rc, lines), (0, ["#7 PASS"]), err)

    def test_c_a_plain_commit_after_the_reviewed_head_still_fails_the_release_check(self):
        # Control: a plain commit is no clean merge, so its record stays stale, and the line FAILs for that one reason.
        fx = self.real_commits()
        self.base_tip(fx.main2)
        rc, lines, err = self.release_at(fx, fx.plain, fx.fixed)
        self.assertEqual(rc, 1, err)
        self.assert_fails_alone(self.line_of(lines, 7), 7, rf"the record is for head {fx.fixed[:9]}")

    def two_bases(self, fx):
        """Pull request 7 on main, at fx.clean with its record done at fx.fixed, and pull request 8 on feat-base, at fx.stacked. -> the two pull requests.
        Call base_tip first: main must hold main2, or git's merge of fx.clean into main is not clean."""
        return [batch_pull(7, fx.clean), batch_pull(8, fx.stacked, base="feat-base", head_ref="feat8")]

    def test_d_a_pr_on_main_is_judged_on_main_whatever_base_the_other_pr_names(self):
        # Control: read last, #7 is judged on main, its own base, and its clean merge of main reads PASS. The case reads #8 last, so release_check
        # judges #7 on feat-base, the base #8 names, and the clean merge of main reads stale.
        fx = self.real_commits()
        self.base_tip(fx.main2)
        pulls, comments = self.two_bases(fx), [self.review(7, head=fx.fixed)]
        reads = dict(commits=fx.parents, trees=fx.trees, compares=fx.on_main)
        _, lines, err, _ = self.release([8, 7], pulls=pulls, comments=comments, **reads)
        self.assertEqual(self.line_of(lines, 7), "#7 PASS", "control: #7 does not pass when it is read last:\n" + err)
        _, lines, err, _ = self.release([7, 8], pulls=pulls, comments=comments, **reads)
        self.assertEqual(self.line_of(lines, 7), "#7 PASS", "release_check judges #7 on feat-base, the base of #8 read last, so the clean merge of main reads stale:\n" + err)

    def test_e_reviewed_and_release_check_read_the_same_pr_the_same_way(self):
        # Control: merge --reviewed reads #7 done at its clean merge of main. The case is release_check on the same two pull requests, with #7 first.
        fx = self.real_commits()
        self.base_tip(fx.main2)
        self.reviewed_line(self.reviewed_host(fx, fx.clean, more=self.two_bases(fx)[1:]), fx.clean, "done",
                           "control: merge --reviewed does not read #7 at its clean merge of main as done")
        _, lines, err, _ = self.release([7, 8], pulls=self.two_bases(fx), comments=[self.review(7, head=fx.fixed)],
                                        commits=fx.parents, trees=fx.trees, compares=fx.on_main)
        self.assertEqual(self.line_of(lines, 7), "#7 PASS", "merge --reviewed reads #7 done, and --release-check reads the same pull request as failing:\n" + err)

    def claim_only_release(self, fx, claim, lint_head, record_head, lint=None, extra=()):
        """-> (rc, lines, err) of --release-check on pull request 7 at the claim commit `claim`: its lint PASS on `lint_head`, its one record for
        `record_head`, and the commits, trees and compares of fx. `lint` replaces the lint flags; `extra` goes to the run, as release does."""
        flags = self.lints([7], heads={7: lint_head}) if lint is None else lint
        rc, lines, err, _ = self.release([7], lint=flags, pulls=[self.live(7, head=claim)], comments=[self.review(7, head=record_head)],
                                         commits=fx.parents, trees=fx.trees, compares=fx.on_main, extra=extra)
        return rc, lines, err

    def test_g_a_claim_only_head_carries_the_lint_of_the_reviewed_head_it_stacks_on(self):
        # Catches: --release-check reading the lint only at the live head, so the PASS on the reviewed head that a one-parent claim commit carries
        # reads as a lint that ran on another sha. lint_check carries it; release_check must carry it the same way.
        fx = self.real_commits()
        self.base_tip(fx.main2)
        claim = self.claim_over(fx.fixed, {"docs/decisions/second.md": record("D-002", "second")})
        self.facts(fx, [claim])
        rc, lines, err = self.claim_only_release(fx, claim, lint_head=fx.fixed, record_head=claim)  # the record is done at the live head
        self.assertEqual((rc, lines), (0, ["#7 PASS"]), err)

    def test_h_a_record_done_at_the_reviewed_head_survives_a_claim_only_head(self):
        # Catches: the clean-merge walk of the record refusing a one-parent claim commit, so the record done at the reviewed head reads stale on the claim head.
        fx = self.real_commits()
        self.base_tip(fx.main2)
        claim = self.claim_over(fx.fixed, {"docs/decisions/second.md": record("D-002", "second")})
        self.facts(fx, [claim])
        rc, lines, err = self.claim_only_release(fx, claim, lint_head=claim, record_head=fx.fixed)  # the lint is PASS on the live head
        self.assertEqual((rc, lines), (0, ["#7 PASS"]), err)

    def test_i_a_claim_shaped_commit_that_writes_a_code_file_carries_no_lint(self):  # control: green on the old code
        # A commit with a Record-claim trailer that writes a file no stamp kind holds is no claim: the lint on the head it stacks on is not carried.
        fx = self.real_commits()
        self.base_tip(fx.main2)
        claim = self.claim_over(fx.fixed, {"a.txt": "claimed\n"})
        self.facts(fx, [claim])
        rc, lines, err = self.claim_only_release(fx, claim, lint_head=fx.fixed, record_head=claim)
        self.assertEqual(rc, 1, err)
        self.assert_fails_alone(self.line_of(lines, 7), 7, r"^the lint ran on ")

    ALT_CONFIG = ".github/alt-stamp.json"  # a second stamp config on origin's main, beside the default .github/stamp.json

    def config_folder_claim(self):
        """-> (fx, claim). origin's main gets ALT_CONFIG, the default config with its one kind moved to docs/alt, and the default config stays as
        it is, so it names no docs/alt. `claim` is a claim commit over the lint-passed head that writes docs/alt/second.md."""
        fx = self.real_commits()
        alt = dict(CONFIG, kinds=[dict(CONFIG["kinds"][0], folder="docs/alt")])
        base = self.git_commit(fx.main2, {self.ALT_CONFIG: json.dumps(alt)})
        self.base_tip(base)
        self.facts(fx, [base])
        claim = self.claim_over(fx.fixed, {"docs/alt/second.md": record("D-002", "second")})
        self.facts(fx, [claim])
        return fx, claim

    def test_j_release_check_config_file_names_the_folder_the_claim_carry_reads(self):
        # Catches: --release-check reading the claim carry under the default config, since main hands release_check no config (cfgrel is None).
        # The claim in docs/alt is refused, though --config names docs/alt, and the lint result on the head it stacks on carries under that config.
        fx, claim = self.config_folder_claim()
        self.assertNotIn("docs/alt", sh(self.co, "git", "show", "origin/main:.github/stamp.json"),
                         "scope: the default config names docs/alt, so the case below proves nothing about --config")
        rc, lines, err = self.claim_only_release(fx, claim, lint_head=fx.fixed, record_head=claim, extra=("--config", self.ALT_CONFIG))
        self.assertEqual(lines, ["#7 PASS"], "--config names docs/alt, but the claim's lint carry read another config: " + err)
        self.assertEqual(rc, 0, err)

    def test_k_without_config_the_default_names_no_folder_so_the_claim_is_refused(self):
        # Control for the case above: the same origin and claim, with no --config. The default config names no docs/alt, so the lint is not carried.
        fx, claim = self.config_folder_claim()
        rc, lines, err = self.claim_only_release(fx, claim, lint_head=fx.fixed, record_head=claim)
        self.assertEqual(rc, 1, err)
        self.assert_fails_alone(self.line_of(lines, 7), 7, r"^the lint ran on ")

    def replacement_release(self, tree_of_source, updated=None, record=None):
        """`--release-check 7` where #7 is a replacement of #6 (its body names `Replaces #6`), at the feature head, and #6's record and lint sit at
        SOURCE_HEAD, whose tree is `tree_of_source`. `updated` is the record's updated_at, None when it was never edited; `record` is a comment
        that replaces the passing record. -> (rc, lines, err) of the run. The lint is a --lint flag, as the check reads it."""
        sh(self.co, "git", "fetch", "-q", "origin")
        feat = self.head("feat")
        tree = sh(self.co, "git", "rev-parse", f"{feat}^{{tree}}")
        source = record or review_comment(1, REPLACES_SOURCE, record_text(n=REPLACES_SOURCE, head=SOURCE_HEAD, rounds=REVIEW_PASS), updated=updated)
        rc, lines, err, _ = self.release([7], lint=["--lint", f"7@{SOURCE_HEAD}:PASS"], comments=[], bodies={7: REPLACES_BODY},
                                         commits={feat: [], SOURCE_HEAD: []}, trees={feat: tree, SOURCE_HEAD: tree_of_source(tree)},
                                         per_issue={REPLACES_SOURCE: [source]})
        return rc, lines, err

    def replacement_release_real(self, fx, source=None, live=None, lint_head=None):
        """`--release-check 7` where #7 is a replacement of #6 (its body names `Replaces #6`), at `live` (the feature head unless named), and #6's record
        sits at `source` (fx.H unless named), with the lint PASS bound to `lint_head` (the source unless named). The parents and trees of the live head
        come from git (facts); the rest of `fx` goes to the host, so the carry reads real trees and merge-tree reads real objects. No fetch here: a case
        that needs the remote's newer main leaves the checkout stale, and the read under test must fetch it. -> (rc, lines, err) of the run."""
        feat = self.head("feat") if live is None else live
        source = fx.H if source is None else source
        lint_head = source if lint_head is None else lint_head
        self.facts(fx, [feat])
        record = review_comment(1, REPLACES_SOURCE, record_text(n=REPLACES_SOURCE, head=source, rounds=REVIEW_PASS))
        rc, lines, err, _ = self.release([7], lint=["--lint", f"7@{lint_head}:PASS"], comments=[], bodies={7: REPLACES_BODY},
                                         pulls=[self.live(7, head=feat)], commits=fx.parents, trees=fx.trees, per_issue={REPLACES_SOURCE: [record]})
        return rc, lines, err

    def test_replacement_release_a_same_tree_source_record_and_lint_carry_to_the_release_check(self):
        rc, lines, err = self.replacement_release(lambda tree: tree)
        line = self.line_of(lines, 7)
        self.assertNotIn("no review record", line, "the source's record did not carry to #7 by tree:\n" + err)
        self.assertNotIn("the lint ran on ", line, "the source's lane-lint PASS did not carry to #7 by tree:\n" + line)
        self.assertEqual((rc, line), (0, "#7 PASS"), err)

    def test_replacement_release_b_a_different_tree_source_is_not_carried_to_the_release_check(self):  # control: green on the old code
        fx = self.merge_carry_fixture()
        feat = self.head("feat")
        self.facts(fx, [feat])
        rc_m, merged = self.git_merged(fx.H, self.main_tip())
        self.assertEqual(rc_m, 0, "fixture: git's merge of the source's head and main is not clean")
        self.assertNotEqual(fx.trees[feat], fx.trees[fx.H], "fixture: the feature head holds the source's own tree")
        self.assertNotEqual(fx.trees[feat], merged, "fixture: the feature head holds git's merge of the source and main, so it would carry")
        rc, lines, err = self.replacement_release_real(fx)
        self.assertEqual(rc, 1, err)
        self.assertIn("no review record", self.line_of(lines, 7), "a source whose tree differs carried its record to #7")

    def test_replacement_release_c_a_source_head_the_checkout_lacks_reads_unknown_never_none_or_done(self):  # pin: green on the builder tip
        fx = self.merge_carry_fixture()
        feat = self.head("feat")
        self.facts(fx, [feat])
        missing = "5e" * 20  # a head no clone holds, so the one fetch cannot bring it
        fx.parents[missing], fx.trees[missing] = [], fx.trees[fx.H]
        self.assertFalse(self.has_commit(self.co, missing), "fixture: the checkout holds the source head that the case says it lacks")
        self.assertNotEqual(fx.trees[missing], fx.trees[feat], "fixture: the missing source's tree is the feature head's, so the trees do not differ")
        rc, lines, err = self.replacement_release_real(fx, source=missing)
        self.assertEqual(rc, 1, err)
        line = self.line_of(lines, 7)
        self.assertTrue(line.startswith("#7 FAIL: "), "the release check did not refuse #7 on a source head it cannot read: " + line)
        self.assertIn("carries by tree is unknown", line, "a source head the checkout lacks did not read unknown: " + line)
        self.assertNotIn("no review record", line, "a source head the checkout lacks read none, which is a refusal that claims no record: " + line)

    def test_replacement_release_d_a_clean_merge_through_the_carry_passes_the_release_check(self):
        fx = self.merge_carry_fixture()
        rc, lines, err = self.replacement_release_real(fx, live=fx.L, lint_head=fx.L)
        self.assertEqual((rc, self.line_of(lines, 7)), (0, "#7 PASS"), err)

    def test_replacement_release_e_a_clean_merge_with_the_remotes_newer_main_passes_the_release_check(self):
        fx = self.merge_carry_fixture()
        _M2, L = self.stale_tip_fixture(fx)
        rc, lines, err = self.replacement_release_real(fx, live=L, lint_head=L)
        self.assertEqual((rc, self.line_of(lines, 7)), (0, "#7 PASS"), err)

    def test_replacement_release_f_a_failed_fetch_of_main_reads_the_release_line_unknown_never_none_or_pass(self):
        fx = self.merge_carry_fixture()
        self.remote_main_gone()
        rc, lines, err = self.replacement_release_real(fx, live=fx.L, lint_head=fx.L)
        line = self.line_of(lines, 7)
        self.assertEqual(rc, 1, err)
        self.assertTrue(line.startswith("#7 FAIL: "), "the release check did not refuse #7 when main's fetch failed: " + line)
        self.assertIn("carries by tree is unknown", line, "a failed fetch of main did not read the release line unknown: " + line)
        self.assertNotIn("no review record", line, "a failed fetch of main read none: " + line)

    def test_round3_2_a_carried_record_that_is_negative_failed_or_open_refuses_the_release_check(self):
        # A carry changes the head test only, so the source's verdict is the release check's reason: a negative net value, a failed fix check, or open.
        failed_fix = fix_verifier_line(verdict="FAIL", head="1e" * 20)
        cases = (("negative", record_text(n=REPLACES_SOURCE, head=SOURCE_HEAD, rounds=REVIEW_PASS, net="negative"), "net value is negative"),
                 ("a failed fix check", record_text(n=REPLACES_SOURCE, head=SOURCE_HEAD, rounds=REVIEW_PASS, fix=(failed_fix,)), "the fix verifier failed"),
                 ("open", record_text(n=REPLACES_SOURCE, head=SOURCE_HEAD, rounds=("Round 1: reviewer, sonnet, FAIL",)), "is not passed"))
        for label, text, reason in cases:
            with self.subTest(label=label):
                rc, lines, err = self.replacement_release(lambda tree: tree, record=review_comment(1, REPLACES_SOURCE, text))
                line = self.line_of(lines, 7)
                self.assertTrue(line.startswith("#7 FAIL: carried from #6 by tree; "), "the carried verdict did not refuse the release check: " + line)
                self.assertIn(reason, line, "the refusal does not name the carried verdict")
                self.assertEqual(rc, 1, err)

    def test_round3_4_a_same_tree_lint_with_no_named_source_refuses_the_release_check(self):
        # The lint is a PASS on a head with the feature head's tree, but #7 names no source, so no lint carries by tree (lint_carried's source_passed).
        sh(self.co, "git", "fetch", "-q", "origin")
        feat = self.head("feat")
        tree = sh(self.co, "git", "rev-parse", f"{feat}^{{tree}}")
        rc, lines, err, _ = self.release([7], lint=["--lint", f"7@{SOURCE_HEAD}:PASS"], comments=[self.review(7)],
                                         commits={feat: [], SOURCE_HEAD: []}, trees={feat: tree, SOURCE_HEAD: tree})
        self.assert_fails_alone(self.line_of(lines, 7), 7, r"^the lint ran on ")
        self.assertEqual(rc, 1, err)

    def test_round2_case3_a_carried_record_edited_after_posting_fails_the_release_check(self):
        # The source's record was edited after it was posted (updated_at later than created_at). Its carry to #7 reads it as edited, so the one
        # reason is the edit. Control: the same carry with the record unedited passes (test_replacement_release_a), so the edit is the only cause.
        rc, lines, err = self.replacement_release(lambda tree: tree, updated="2026-10-09T00:00:00Z")
        line = self.line_of(lines, 7)  # the line first: a missing refusal shows as the line it printed
        self.assert_fails_alone(line, 7, r"^the newest review record was edited after it was posted$")
        self.assertEqual(rc, 1, err)

# `merge --reviewed --root DIR [--root DIR ...]`: one call reads every repo named. The seam is `hosts`: main takes a mapping
# from each --root string, exactly as given, to that root's Host. A root's header is the `repo` of its host, and its config is read by
# load_config on that root. A test host keeps its own checks, as `host` does.
OPEN_ROUNDS = ("Round 1: reviewer, sonnet, FAIL",)  # a failed round: the pull request is open
REVIEWED_LINE_STARTS = ("#", "no record:", "no open pull requests.", "open batch now: ", "build next batch on the running head: ")  # what --reviewed prints per repo
BATCH_LINE_STARTS = ("open batch now: ", "build next batch on the running head: ")

def root_host(repo, pulls=(), comments=(), check_rows=None, **reads):
    """The fake host of one --root repo: its open pulls, their records and their check runs."""
    return PullsHost(list(pulls), check_rows or {}, comments=list(comments), repo=repo, **reads)

def root_blocks(out):
    """-> [(owner/name, its lines)] in the order the `repo <owner/name>:` headers print. A line belongs to the last header above it. Only the
    lines --reviewed prints are kept, so a notice from load_config is not one of them."""
    found = []
    for line in out.splitlines():
        m = re.fullmatch(r"repo (\S+):", line)
        if m:
            found.append((m.group(1), []))
        elif found and line.startswith(REVIEWED_LINE_STARTS):
            found[-1][1].append(line)
    return found

def by_repo(test, out, *names):
    """-> {owner/name: its lines}, after asserting that each name has one block."""
    found = dict(root_blocks(out))
    for name in names:
        test.assertIn(name, found, "no block for " + name + ":\n" + out)
    return found

def batch_lines_of(lines):
    return [l for l in lines if l.startswith(BATCH_LINE_STARTS)]

def pr_lines(lines, n):
    return [l for l in lines if l.startswith(f"#{n} ")]

def printed_review_lines(out):
    """Every line --reviewed prints: the headers and the per-repo lines. A failed read prints none of them."""
    return [l for l in out.splitlines() if l.startswith(("repo ",) + REVIEWED_LINE_STARTS)]

class ReviewedRoots(tm.ReviewEnv):
    """`merge --reviewed --root DIR [--root DIR ...]`. Output: one block per root, in the order given. A block is the header `repo <owner/name>:`,
    then that repo's reviewed lines, then at most one batch line after them. A root whose read or config fails prints one line in its place,
    `repo DIR: unknown (reason)`; every other root prints in full; exit 1.
    The two roots are real checkouts (copy_repos), so load_config reads their base. The cwd, self.co, is no root."""

    def setUp(self):
        super().setUp()
        self.alpha, self.bravo = self.checkout("alpha"), self.checkout("bravo")

    def checkout(self, name):
        """A root: a checkout with its own origin and base config, in a folder of its own. -> its path."""
        t = os.path.realpath(tempfile.mkdtemp(prefix=f"test-merge-{name}-", dir=run_folder()))
        self.addCleanup(shutil.rmtree, t, True)
        if not copy_repos(t):
            build_repos(t)
        return os.path.join(t, "co")

    def run_roots(self, *argv, hosts):
        """-> (rc, out, err) of `merge` with `argv` and `hosts`. The parser must know --root, so a refusal of it fails here, named first."""
        rc, out, err = self.run_args(*argv, hosts=hosts)
        self.assertNotIn("unrecognized arguments", err, "the parser refuses --root under --reviewed")
        return rc, out, err

    def roots_with_done(self, alpha_read=None, bravo_read=None):
        """Both roots, each with one done pull request, number 5. A read keyword (`pulls_error` or `comments_error`) fails that root's read."""
        def repo(name, read):
            return root_host(name, pulls=[batch_pull(5, hex_head("5"))], comments=[record_of(5, hex_head("5")), lint_of(5, hex_head("5"))],
                             check_rows={hex_head("5"): green()}, **(read or {}))
        return {self.alpha: repo("o/alpha", alpha_read), self.bravo: repo("o/bravo", bravo_read)}

    def gh_shim_for(self, root, default_branch="main"):
        """The fake gh on PATH, for a real Host of `root`: the repo's default branch is `default_branch`, and its origin and clone are the root's."""
        folder = os.path.dirname(root)
        install_gh_shim(self)
        tm.GhHalf.set(self, other=os.path.join(folder, "other"), bare=os.path.join(folder, "origin.git"), default_branch=default_branch)

    # The fake gh of the per-root cases. It answers for the repo of the folder each call runs in (the cwd of a real Host(cwd=root)), from the
    # state of that folder in roots.json. The routes are GH_REST_LIB's, the one home of the REST shapes; a route no case answers is refused and logged.
    PER_ROOT_GH = "#!/usr/bin/env python3\nimport json, os, re, sys\n" + GH_REST_LIB + r'''
d = os.environ["FAKE_GH_DIR"]; a = sys.argv[1:]

def answer(text, code=0):
    print(text); sys.exit(code)

def unexpected(what):
    open(os.path.join(d, "unexpected.log"), "a").write(what + "\n")
    answer(api_error(404, "fake gh: no answer for " + what), 1)

me = os.path.realpath(os.getcwd())
roots = json.load(open(os.path.join(d, "roots.json")))
if me not in roots:
    unexpected("a call from " + me)
r = roots[me]
if a[:1] != ["api"]:
    unexpected(" ".join(a))
try:
    method, path, params, flags, jq = parse(a[1:])
except Refused as e:
    answer(e.text, e.code)
m = re.match(r"^repos/(\{owner\}/\{repo\}|[^/{}]+/[^/{}]+)(?:/(.*))?$", path)
rel = (m.group(2) or "") if m else None
if rel is None:
    unexpected(path)
if method == "GET" and not rel:
    answer(one({"default_branch": "main", "full_name": r["full_name"]}, jq))
if method == "GET" and rel == "pulls":
    answer(listing(r["pulls"], None, params, flags, jq, 100))
if method == "GET" and rel == "issues/comments":
    answer(listing(r["comments"], None, params, flags, jq, 100))
c = re.fullmatch(r"commits/([0-9a-f]+)/(check-runs|status)", rel)
if method == "GET" and c and c.group(2) == "check-runs":
    rows = r["check_runs"].get(c.group(1), [])
    answer(listing(rows, "check_runs", params, flags, jq, 100, {"total_count": len(rows)}))
if method == "GET" and c:
    answer(listing([], "statuses", params, flags, jq, 100, {"state": "pending", "sha": c.group(1), "total_count": 0}))
if method == "GET" and re.fullmatch(r"branches/[^/]+/protection/required_status_checks", rel):
    if r["contexts"] is None:
        answer(api_error(404, "Branch not protected"), 1)
    answer(one({"contexts": r["contexts"]}, jq))
if method == "GET" and rel == "rules/branches/main":  # no ruleset applies unless the root names rules: GitHub's reply is []
    answer(listing(r.get("rules", []), None, params, flags, jq, 100))
if method == "GET" and rel == "actions/runs":  # a head's runs: none, as the roots name no workflow runs
    answer(one({"total_count": 0, "workflow_runs": []}, jq))
cmp = re.fullmatch(r"compare/([^/]+)\.\.\.([^/]+)", rel)
if method == "GET" and cmp:
    answer(one({"status": r["compares"].get(cmp.group(1) + "..." + cmp.group(2), "diverged")}, jq))
unexpected(method + " " + rel)
'''

    def per_root_gh(self, roots):
        """The fake gh on PATH, answering each call for the folder it runs in (PER_ROOT_GH). `roots` maps a checkout to root_state(...). The
        test's own folder, self.co, which run_merge enters, is always one of them: o/self, with pull request 7."""
        install_gh_shim(self)  # PATH, FAKE_GH_DIR and the GraphQL check; the shim it puts in bin is replaced here
        put_shim(os.path.join(self.t, "bin", "gh"), self.PER_ROOT_GH)
        roots = {self.co: self.root_state("o/self", pulls=[batch_pull(7, hex_head("7"))]), **roots}
        with open(os.path.join(self.state, "roots.json"), "w") as f:
            json.dump({os.path.realpath(k): v for k, v in roots.items()}, f)
        self.addCleanup(self.assert_no_unexpected_route)

    def assert_no_unexpected_route(self):
        log = pathlib.Path(self.state, "unexpected.log")
        if log.exists():
            self.fail("the merge tool asked gh for a route no case answers: " + log.read_text())

    def root_state(self, full_name, pulls=(), comments=(), check_rows=None, contexts=("checks",), compares=None):
        """What gh answers for one repo's folder: its name, its open pulls, the repo's comments, the check runs by head, the required checks
        of its base (None: no branch protection) and the compares, by "first...second"."""
        return {"full_name": full_name, "pulls": list(pulls), "comments": list(comments), "check_runs": check_rows or {},
                "contexts": None if contexts is None else list(contexts), "compares": compares or {}}

    def base_hosts(self, status, busy=False):
        """alpha: a done ready #5 at head 5, a done draft #6 at head 6, and with `busy`, a ready #8 with its CI running and no record. `status`
        is the compare of head 5 with main, as holds_head reads it (head...main); its mirror, main...head 5, is the same fact. None: no compare."""
        head5, head6, head8 = hex_head("5"), hex_head("6"), hex_head("8")
        compares = {} if status is None else {(head5, "main"): status, ("main", head5): {"ahead": "behind", "behind": "ahead", "identical": "identical"}[status]}
        pulls = [batch_pull(5, head5), batch_pull(6, head6, draft=True)]
        rows = {head5: green(), head6: green()}
        if busy:
            pulls.append(batch_pull(8, head8))
            rows[head8] = running()
        comments = [record_of(5, head5), record_of(6, head6), lint_of(5, head5), lint_of(6, head6)]
        return {self.alpha: root_host("o/alpha", pulls=pulls, comments=comments, check_rows=rows, compares=compares)}

    def make_trunk_default(self, root, config=None):
        """Make `trunk` the default branch of `root`: a trunk branch on its origin, with `config` as its stamp.json (CONFIG with defaultBranch
        trunk when None), and the root's origin/HEAD on it. A test host still names main as its base, as every test host does."""
        other = os.path.join(os.path.dirname(root), "other")
        sh(other, "git", "fetch", "-q", "origin")
        sh(other, "git", "checkout", "-q", "-B", "trunk", "origin/main")
        put(os.path.join(other, ".github/stamp.json"), config if config is not None else json.dumps({**CONFIG, "defaultBranch": "trunk"}))
        sh(other, "git", "commit", "-qam", "trunk config")
        sh(other, "git", "push", "-q", "origin", "trunk")
        sh(root, "git", "fetch", "-q", "origin")
        sh(root, "git", "remote", "set-head", "origin", "trunk")

    def held_hosts(self, compares, draft9):
        """alpha: done lanes #5 and #6, both drafts with CI green, and integration #9 (a draft or ready, with no record) at head 9. `compares` is
        the compare table: {(head 5, head 9): "ahead"} says #9 holds #5, as GitHub's compare of head 5 with head 9 reads."""
        heads = {n: hex_head(str(n)) for n in (5, 6, 9)}
        pulls = [batch_pull(5, heads[5], draft=True), batch_pull(6, heads[6], draft=True), batch_pull(9, heads[9], draft=draft9)]
        comments = [record_of(5, heads[5]), record_of(6, heads[6]), lint_of(5, heads[5]), lint_of(6, heads[6])]
        return {self.alpha: root_host("o/alpha", pulls=pulls, comments=comments, check_rows={h: green() for h in heads.values()}, compares=compares)}

    def batch_numbers(self, lines):
        """-> the pull request numbers named on the batch lines of `lines`, in the order printed."""
        return [int(n) for line in batch_lines_of(lines) for n in re.findall(r"#(\d+)", line)]

    def assert_done(self, block, *numbers):
        """Each of `numbers` has one line in `block`, and it reads done. A red on a batch line then cannot come from a PR the record left not done."""
        for n in numbers:
            lines = pr_lines(block, n)
            self.assertEqual(len(lines), 1, f"want one line for #{n}:\n" + "\n".join(block))
            self.assertIn(" done: ", lines[0])

    def assert_one_unknown_beside_a_full_block(self, out, failing, reason, other, failing_first):
        """The printed lines are four. `failing`'s block is one line, `repo <failing as given>: unknown (...)`, at its place in the order given,
        and `other`'s block is whole: its header and its one #5 line, with no batch line (the batch route is gone from --reviewed). Nothing else
        prints. `reason` is a text the reason must hold, or None for any reason that is not empty."""
        lines = printed_review_lines(out)
        self.assertEqual(len(lines), 3, "want one unknown line and one whole block, and nothing else:\n" + out)
        unknown, block = (lines[0], lines[1:]) if failing_first else (lines[2], lines[:2])
        m = re.fullmatch(rf"repo {re.escape(failing)}: unknown \((.+)\)", unknown)
        self.assertTrue(m, f"the failing root's block is not `repo {failing}: unknown (...)`:\n" + out)
        self.assertTrue(m.group(1).strip(), "the unknown line gives no reason:\n" + out)
        if reason is not None:
            self.assertIn(reason, m.group(1), "the unknown line does not give the reason:\n" + out)
        self.assertEqual(block[0], f"repo {other}:", out)
        self.assert_done(block, 5)
        self.assertEqual(self.batch_numbers(block), [], f"{other} names a batch line, which the batch route no longer prints:\n" + out)

    def test_root_needs_reviewed(self):
        # --root goes only with --reviewed: the parser refuses it anywhere else, and the usage error names the flag's refusal.
        for argv in (("--root", self.alpha), ("7", "--root", self.alpha), ("--reviewed", "--root", self.alpha, "--confirm"),
                     ("--reviewed", "--root", self.alpha, "7")):
            with self.subTest(argv=argv):
                self.assert_usage_error(*argv)

    def test_c_with_root_is_a_usage_error_before_any_read(self):
        # -C names the one checkout a run reads, and each --root names its own, so the two together are refused at the parser, before any root
        # is read. The flags' order does not matter: argparse hands both to main the same way.
        for argv in (("-C", self.co, "--root", self.alpha), ("--root", self.alpha, "-C", self.co)):
            with self.subTest(argv=argv):
                hosts = {self.alpha: root_host("o/alpha")}
                rc, out, err = self.run_roots("--reviewed", *argv, hosts=hosts)
                self.assertEqual(rc, 2, "-C with --root is not a usage error (rc %r):\n%s%s" % (rc, out, err))
                self.assertIn("-C does not go with --root", err, "the usage error does not name the refusal:\n" + err)
                self.assertEqual(hosts[self.alpha].list_calls, [], "merge read a root before the usage error:\n" + out)

    def test_root_repeats_under_reviewed(self):
        hosts = {self.alpha: root_host("o/alpha"), self.bravo: root_host("o/bravo")}
        rc, out, err = self.run_roots("--reviewed", "--root", self.alpha, "--root", self.bravo, hosts=hosts)
        self.assertEqual(rc, 0, "two --root values under --reviewed:\n" + out + err)
        self.assertEqual([name for name, _ in root_blocks(out)], ["o/alpha", "o/bravo"], out)

    def test_each_root_is_a_block_headed_by_its_repo_in_the_order_given(self):
        head5, head7 = hex_head("5"), hex_head("7")
        hosts = {self.alpha: root_host("o/alpha", pulls=[batch_pull(7, head7)], comments=[record_of(7, head7, rounds=OPEN_ROUNDS)],
                                       check_rows={head7: green()}),
                 self.bravo: root_host("o/bravo", pulls=[batch_pull(5, head5)], comments=[record_of(5, head5)], check_rows={head5: green()})}
        rc, out, err = self.run_roots("--reviewed", "--root", self.bravo, "--root", self.alpha, hosts=hosts)
        self.assertEqual(rc, 0, out + err)
        self.assertEqual([name for name, _ in root_blocks(out)], ["o/bravo", "o/alpha"], "the headers are not in the order given:\n" + out)
        blocks = by_repo(self, out, "o/alpha", "o/bravo")
        self.assertTrue(pr_lines(blocks["o/bravo"], 5), out)
        self.assertFalse(pr_lines(blocks["o/bravo"], 7), out)
        self.assertTrue(pr_lines(blocks["o/alpha"], 7), out)
        self.assertFalse(pr_lines(blocks["o/alpha"], 5), out)


    def test_a_repo_with_no_done_pr_prints_no_batch_line(self):
        # the number 5 is done in alpha and open in bravo: each block names only its own done pull requests
        head5, head8 = hex_head("5"), hex_head("8")
        hosts = {self.alpha: root_host("o/alpha", pulls=[batch_pull(5, head5)], comments=[record_of(5, head5), lint_of(5, head5)], check_rows={head5: green()}),
                 self.bravo: root_host("o/bravo", pulls=[batch_pull(5, head5), batch_pull(8, head8)],
                                       comments=[record_of(5, head5, rounds=OPEN_ROUNDS), record_of(8, head8, rounds=OPEN_ROUNDS)],
                                       check_rows={head8: green()})}
        rc, out, err = self.run_roots("--reviewed", "--root", self.alpha, "--root", self.bravo, hosts=hosts)
        self.assertEqual(rc, 0, out + err)
        blocks = by_repo(self, out, "o/alpha", "o/bravo")
        self.assertEqual(batch_lines_of(blocks["o/alpha"]), [], "the batch route is gone from --reviewed, so no block names a batch:\n" + out)
        self.assertEqual(batch_lines_of(blocks["o/bravo"]), [], "bravo has no done pull request:\n" + out)


    def test_a_repo_with_no_open_pull_requests_prints_its_empty_line_and_the_others_no_batch_line(self):
        hosts = {self.alpha: root_host("o/alpha"), self.bravo: self.roots_with_done()[self.bravo]}
        rc, out, err = self.run_roots("--reviewed", "--root", self.alpha, "--root", self.bravo, hosts=hosts)
        self.assertEqual(rc, 0, out + err)
        blocks = by_repo(self, out, "o/alpha", "o/bravo")
        self.assertEqual(blocks["o/alpha"], ["no open pull requests."], out)
        self.assertEqual(batch_lines_of(blocks["o/bravo"]), [], "the batch route is gone from --reviewed, so no block names a batch:\n" + out)


    def test_the_reviewed_output_prints_no_batch_route_line(self):
        """`merge --reviewed` no longer prints the batch route. Alpha has a done pull request on its base with a second one's CI running, and
        bravo has a done pull request ready: neither `open batch now: ` nor `build next batch on the running head: ` appears in any block,
        and the reviewed lines still print."""
        head5, head6, head9 = hex_head("5"), hex_head("6"), hex_head("9")
        hosts = {self.alpha: root_host("o/alpha", pulls=[batch_pull(5, head5), batch_pull(6, head6)],
                                       comments=[record_of(5, head5), lint_of(5, head5)], check_rows={head5: green(), head6: running()}),
                 self.bravo: root_host("o/bravo", pulls=[batch_pull(9, head9)], comments=[record_of(9, head9), lint_of(9, head9)],
                                       check_rows={head9: green()})}
        rc, out, err = self.run_roots("--reviewed", "--root", self.alpha, "--root", self.bravo, hosts=hosts)
        self.assertEqual(rc, 0, out + err)
        blocks = by_repo(self, out, "o/alpha", "o/bravo")  # scope first: both blocks print
        self.assertTrue(pr_lines(blocks["o/alpha"], 5), "alpha's done pull request has no reviewed line:\n" + out)
        self.assertNotIn("open batch now: ", out, "--reviewed still prints the removed batch route:\n" + out)
        self.assertNotIn("build next batch on the running head: ", out, "--reviewed still prints the removed batch route:\n" + out)

    def test_a_failed_read_in_one_root_prints_that_root_unknown_and_the_others_in_full(self):
        argv = ("--reviewed", "--root", self.alpha, "--root", self.bravo)
        rc, out, err = self.run_roots(*argv, hosts=self.roots_with_done())
        self.assertEqual(rc, 0, "control, no read fails, so both blocks print:\n" + out + err)
        self.assertEqual(sorted(name for name, _ in root_blocks(out)), ["o/alpha", "o/bravo"], out)
        for side in ("alpha", "bravo"):
            for read in ({"pulls_error": "reading pulls from GitHub failed"}, {"comments_error": "reading issue comments from GitHub failed"}):
                with self.subTest(failing=side, read=read):
                    other = "o/bravo" if side == "alpha" else "o/alpha"
                    rc, out, err = self.run_roots(*argv, hosts=self.roots_with_done(**{side + "_read": read}))
                    self.assertEqual(rc, 1, "a failed read exits 1:\n" + out + err)
                    self.assert_one_unknown_beside_a_full_block(out, getattr(self, side), next(iter(read.values())), other, failing_first=side == "alpha")

    def test_a_broken_config_in_one_root_is_unknown_and_the_others_print_in_full(self):
        # load_config reads each root's own base. A broken config on bravo's base makes bravo one unknown line that names the config; alpha prints in full.
        argv = ("--reviewed", "--root", self.alpha, "--root", self.bravo)
        rc, out, err = self.run_roots(*argv, hosts=self.roots_with_done())
        self.assertEqual(rc, 0, "control, before the break:\n" + out + err)
        by_repo(self, out, "o/alpha", "o/bravo")
        bravo_clones = os.path.dirname(self.bravo)  # the root's own folder holds its origin and its other clone
        put_base_config(types.SimpleNamespace(co=self.bravo, other=os.path.join(bravo_clones, "other"), host=types.SimpleNamespace(branch="feat")),
                        "{not json\n")
        rc, out, err = self.run_roots(*argv, hosts=self.roots_with_done())
        self.assertEqual(rc, 1, out + err)
        self.assert_one_unknown_beside_a_full_block(out, self.bravo, ".github/stamp.json", "o/alpha", failing_first=False)

    def test_no_root_never_prints_a_batch_line(self):
        # the control: without --root the output keeps its lines, so a done pull request gets no batch line, with a batch running or not
        for running_batch in (True, False):
            with self.subTest(running=running_batch):
                pulls, rows = [batch_pull(5, hex_head("5"))], {hex_head("5"): green()}
                if running_batch:
                    pulls.append(batch_pull(6, hex_head("6")))
                    rows[hex_head("6")] = running()
                host = root_host("o/alpha", pulls=pulls, comments=[record_of(5, hex_head("5")), lint_of(5, hex_head("5"))], check_rows=rows)
                rc, out, err = self.run_args("--reviewed", host=host)
                self.assertEqual(rc, 0, out + err)
                self.assertRegex(list_line(self, out, 5), r" done: ")  # the done line is printed before the batch lines are judged
                self.assertEqual(batch_lines_of(out.splitlines()), [], out)


    def test_the_real_host_reads_the_config_of_its_default_branch(self):
        # No host is given, so each root gets a real Host(cwd=root), and gh names trunk as the repo's default branch. The root's config must be
        # read from origin/trunk: its notice names that branch.
        self.gh_shim_for(self.alpha, default_branch="trunk")
        self.make_trunk_default(self.alpha, config=json.dumps({"defaultBranch": "trunk", "merge": {"method": "merge"}}))
        rc, out, err = self.run_roots("--reviewed", "--root", self.alpha, hosts=None)
        self.assertEqual(rc, 0, out + err)
        self.assertIn("repo o/r:", out.splitlines(), out)
        self.assertIn("on origin/trunk", out, "the config was read from main, not from the root's default branch trunk:\n" + out + err)

    def test_the_real_host_header_is_the_repo_full_name_gh_returns(self):
        # The one real-host case with no default-branch change: no host is given, and the header is the full_name the gh shim answers (o/r),
        # not the root's folder.
        self.gh_shim_for(self.alpha)
        rc, out, err = self.run_roots("--reviewed", "--root", self.alpha, hosts=None)
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(printed_review_lines(out), ["repo o/r:", "no open pull requests."], out)

    def test_a_root_notice_never_prints_before_the_blocks(self):
        # Each root's config read prints a notice (CONFIG leaves requiredChecks out). No notice may print before root 2's blocks are known: the
        # probe reads stdout at root 2's first pulls read, when nothing may have printed yet.
        argv = ("--reviewed", "--root", self.alpha, "--root", self.bravo)
        hosts = self.roots_with_done()
        seen, read = [], hosts[self.bravo].pages

        def probe(rel, key=None, fields=None):
            if rel == "pulls" and not seen:
                seen.append(sys.stdout.getvalue())
            return read(rel, key, fields)
        hosts[self.bravo].pages = probe
        rc, out, err = self.run_roots(*argv, hosts=hosts)
        self.assertEqual(rc, 0, out + err)
        self.assertIn("leaves out", out, "the control: no notice printed, so the probe proves nothing:\n" + out)
        self.assertEqual(seen, [""], "a notice printed before root 2's blocks were known:\n" + out)
        notices = sorted(l for l in out.splitlines() if "leaves out" in l)
        # root 2's read fails: the first line is still root 1's header, and no notice is dropped
        rc, out, err = self.run_roots(*argv, hosts=self.roots_with_done(bravo_read={"pulls_error": "reading pulls from GitHub failed"}))
        self.assertEqual(rc, 1, out + err)
        first = out.splitlines()[:1]
        self.assertTrue(first and first[0].startswith("repo "), "a stray line precedes the blocks:\n" + out + err)
        self.assertEqual(sorted(l for l in (out + err).splitlines() if "leaves out" in l), notices, "a notice was dropped:\n" + out + err)

    def test_a_missing_root_prints_unknown_beside_the_good_root_in_full(self):
        # The folder is never created. Today the read of its default branch raises OSError out of merge, so no line prints. The case fails on that
        # escape, named. In both orders the missing root is one `repo DIR: unknown (...)` line at its place, and the good root's block is whole.
        missing = os.path.join(os.path.dirname(self.alpha), "missing")
        self.per_root_gh({self.alpha: self.root_state("o/alpha", pulls=[batch_pull(5, hex_head("5"))],
                                                      comments=[record_of(5, hex_head("5")), lint_of(5, hex_head("5"))], check_rows={hex_head("5"): green()})})
        for failing_first in (True, False):
            order = (missing, self.alpha) if failing_first else (self.alpha, missing)
            with self.subTest(failing_first=failing_first):
                try:
                    rc, out, err = self.run_roots("--reviewed", "--root", order[0], "--root", order[1], hosts=None)
                except OSError as e:
                    self.fail(f"a --root folder that does not exist escapes merge as {type(e).__name__} ({e}), not as `repo {missing}: unknown (...)`")
                self.assertEqual(rc, 1, out + err)
                self.assertNotIn("Traceback", err)
                self.assert_one_unknown_beside_a_full_block(out, missing, None, "o/alpha", failing_first=failing_first)
        self.assertFalse(os.path.exists(missing), "the case must not create the folder it names")

    def test_each_real_host_block_holds_its_own_roots_repo_and_pulls(self):
        # No host is given, so each root gets a real Host(cwd=root), and gh answers for the folder each call runs in. alpha and bravo each name their
        # own repo and hold their own pull request. The folder the test runs in (o/self, #7) reaches neither block: a Host built from the process
        # cwd would read it.
        head5, head9 = hex_head("5"), hex_head("9")
        self.per_root_gh({
            self.alpha: self.root_state("o/alpha", pulls=[batch_pull(5, head5)], comments=[record_of(5, head5), lint_of(5, head5)], check_rows={head5: green()}),
            self.bravo: self.root_state("o/bravo", pulls=[batch_pull(9, head9)], comments=[record_of(9, head9), lint_of(9, head9)], check_rows={head9: green()}),
        })
        rc, out, err = self.run_roots("--reviewed", "--root", self.alpha, "--root", self.bravo, hosts=None)
        self.assertEqual(rc, 0, out + err)
        self.assertNotIn("o/self", out, "a root's Host read the folder the test runs in, not its own root:\n" + out)
        self.assertEqual([name for name, _ in root_blocks(out)], ["o/alpha", "o/bravo"], out)
        blocks = by_repo(self, out, "o/alpha", "o/bravo")
        self.assert_done(blocks["o/alpha"], 5)
        self.assertEqual(pr_lines(blocks["o/alpha"], 9), [], "alpha's block holds bravo's pull request:\n" + out)
        self.assertEqual(batch_lines_of(blocks["o/alpha"]), [], "the batch route is gone from --reviewed, so no block names a batch:\n" + out)
        self.assert_done(blocks["o/bravo"], 9)
        self.assertEqual(pr_lines(blocks["o/bravo"], 5), [], "bravo's block holds alpha's pull request:\n" + out)
        self.assertEqual(batch_lines_of(blocks["o/bravo"]), [], "the batch route is gone from --reviewed, so no block names a batch:\n" + out)


if __name__ == "__main__":
    unittest.main()
