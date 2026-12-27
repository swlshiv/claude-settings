#!/usr/bin/env python3
"""Review cases of the merge tool (decision merge-split-by-family): the flags of `merge --reviewed` and `merge <pr> --review-record`,
the review log the tool writes and judges, and the merge flow end to end, moved out of merge/test_merge.py. Their bodies are unchanged.

Run: python3 merge/test_merge_review_rounds.py
One class: python3 merge/test_merge_review_rounds.py ReviewArgs

ReviewEnv and the record helpers stay in merge/test_merge.py, the one home. A TestCase there is read here as `tm.<name>` and never bound
by name, so this file collects only the classes below. setUpModule stands in what test_merge's own setUpModule stands in, so a case here
cannot start `claude -p` and the ready checks read no live CPU load or disk.
"""
import inspect
import io
import os
import pathlib
import re
import subprocess
import sys
import unittest
import unittest.mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_merge as tm  # noqa: E402  the fixtures (merge/test_merge.py): bases and helpers, one home
from test_merge import cpu_wait, disk_floor, merge  # noqa: E402


def setUpModule():
    tm.install_model_guard()  # the test base of test_merge: a join here runs the prose judge, and no case starts `claude -p`
    cpu_wait.start_quiet()  # the lint's CPU wait returns at once here: a live wait reads this host's load and has no time cap
    disk_floor.start_clear()  # the lane lint and the ready checks refuse a full disk first: a live floor reads this host's drives, so the module stands it in


class ModelGuard(tm.ModelGuard):
    """Inherits the test base's model guard case (test_merge.py), so this file's setUpModule is checked by it."""


def pr_files_of(test, host):
    """`host.pr_files(n, changed)`, or a failed case that says merge.Host has none, or that its second parameter is not the count. The fakes
    have one; the real Host is the one under test."""
    fn = getattr(host, "pr_files", None)
    if fn is None:
        test.fail("merge.Host.pr_files is not defined")
    test.assertIn("changed", inspect.signature(fn).parameters, "merge.Host.pr_files must take changed, the pull request's changed_files count")
    return fn


class ReviewArgs(tm.ReviewEnv):
    """The flags, as argparse reads them. --reviewed and --role each stand alone. --review-record needs a PR number and a --head, and takes no
    --confirm or --unlock. Each refusal has a control: the same flag with good values exits 0, so a parser that never learned the flag fails here too."""

    def test_reviewed_stands_alone(self):
        for argv in (("--reviewed", "--confirm"), ("--reviewed", "7"), ("--role", "coordinator", "--reviewed")):
            with self.subTest(argv=argv):
                self.assert_usage_error(*argv)
        rc, out, err = self.run_args("--reviewed", host=tm.PullsHost([], {}))
        self.assertEqual(rc, 0, out + err)

    def test_review_record_needs_a_pr_number(self):
        self.assert_usage_error("--review-record", *self.flags())
        rc, out, err = self.run_args("7", "--review-record", *self.flags())
        self.assertEqual(rc, 0, out + err)

    def test_review_record_takes_no_confirm_or_unlock(self):
        for extra in (("--confirm",), ("--unlock",)):
            with self.subTest(extra=extra):
                self.assert_usage_error("7", "--review-record", *self.flags(), *extra)
        rc, out, err = self.run_args("7", "--review-record", *self.flags())
        self.assertEqual(rc, 0, out + err)

    def test_review_record_needs_a_head(self):
        _out, err = self.assert_usage_error("7", "--review-record", *tm.REVIEW_FLAGS)
        self.assertIn("needs --head", err)
        rc, out, err = self.run_args("7", "--review-record", *self.flags())
        self.assertEqual(rc, 0, out + err)

    def test_head_must_be_a_full_lowercase_sha(self):
        for head in (tm.REVIEW_HEAD[:39], tm.REVIEW_HEAD.upper(), tm.REVIEW_HEAD + "0"):
            with self.subTest(head=head):
                _out, err = self.assert_usage_error("7", "--review-record", *tm.REVIEW_FLAGS, "--head", head)
                self.assertIn("40-hex", err)
        rc, out, err = self.run_args("7", "--review-record", *self.flags())
        self.assertEqual(rc, 0, out + err)

    def test_head_needs_review_record(self):
        _out, err = self.assert_usage_error("7", "--head", tm.REVIEW_HEAD)
        self.assertIn("go with --review-record", err)
        messages = [line.split(": error: ", 1)[1] for line in err.splitlines() if ": error: " in line]
        self.assertTrue(any("go with --review-record" in m and "--head" in m for m in messages), "the usage line does not name --head with --review-record:\n" + err)
        self.assertFalse(any("--guard" in m for m in messages), "the usage line still names --guard, which --review-record no longer takes:\n" + err)
        _out, err = self.assert_usage_error("7", "--post")
        self.assertIn("--review-record", err, "--post alone is refused, but the refusal does not name --review-record")
        rc, out, err = self.run_args("7")
        self.assertEqual(rc, 0, out + err)

    def test_guard_is_an_unknown_argument(self):
        # The one review path has no guard field, so --guard is refused as an unknown argument, with either value. The refusal comes first:
        # the sibling, the same record without --guard, is the control that exits 0.
        for value in ("no", "yes"):
            with self.subTest(value=value):
                rc, out, err = self.run_args("7", "--review-record", *self.flags(), "--guard", value)
                self.assertEqual(rc, 2, f"--guard {value} exited {rc}, not 2: {out + err}")
                self.assertIn("unrecognized arguments", err, f"--guard {value} was not refused as an unknown argument: {err}")
        rc, out, err = self.run_args("7", "--review-record", *self.flags())
        self.assertEqual(rc, 0, "the sibling record without --guard did not print:\n" + out + err)

    def test_preview_and_confirm_take_no_review_record(self):
        # Q1 a, pinned: the review flags add no refusal to the preview or the confirm, so a pull request with no record runs as before.
        # This case guards against a refusal added later.
        rc, out, err = self.run_args("7")
        self.assertEqual(rc, 0, out + err)
        rc, out, err = self.run_args("7", "--confirm")
        self.assertEqual(rc, 0, out + err)
        self.assertTrue(getattr(self.host, "merged", False), out + err)

    def test_run_goes_with_touches_and_nothing_else(self):
        """--run is refused unless it goes with --touches. The refusal names its pairing, by id or by URL. The batch blame pairing is gone
        with the batch flags, so --blame is an unknown argument."""
        url = f"https://github.com/swlshiv/claude-settings/actions/runs/{tm.TOUCH_RUN}"
        # Setup first: the allowed pairing reads the run, so a refusal below cannot come from a fixture that reads nothing.
        rc, out, err = self.run_args("--touches", "--run", tm.TOUCH_RUN, host=tm.incident_host(logs={tm.TOUCH_RUN: [tm.failed_case(tm.TOUCH_CASE_A)]}))
        self.assertEqual(rc, 0, "setup: --touches --run ID did not run:\n" + out + err)
        for argv, cause in (
            (("--run", tm.TOUCH_RUN), "--run goes with --touches"),
            (("--run", url), "--run goes with --touches"),
            (("--case", tm.TOUCH_CASE_A), "--case and --file go with --touches"),
            (("--file", tm.TOUCH_GUARD), "--case and --file go with --touches"),
        ):
            with self.subTest(argv=argv):
                rc, out, err = self.run_args(*argv, host=tm.incident_host())
                self.assertIn(cause, err, "the refusal does not name its pairing %r: %s" % (cause, out + err))
                self.assertEqual(rc, 2, "%s exited %s, not 2: %s" % (" ".join(argv), rc, out + err))
                self.assertNotIn("Traceback", err, out + err)

    def test_the_usage_text_no_longer_says_every_record_must_be_sonnet(self):
        """The module docstring's --review-record usage no longer says MODEL must be sonnet on every record. The first round takes its row's model, so
        only the fix verifier is held to sonnet on every record (decision agent-model-cap, the round rows)."""
        text = " ".join((merge.__doc__ or "").split())
        self.assertNotIn("must be sonnet on every record", text, "the usage text still says MODEL must be sonnet on every record")

    def test_the_usage_text_names_the_fix_verifier_as_the_one_record_line_that_must_be_sonnet(self):
        text = " ".join((merge.__doc__ or "").split())
        self.assertRegex(text, re.compile(r"fix verifier[^.;]*must be sonnet|must be sonnet[^.;]*fix verifier", re.IGNORECASE),
                         "the usage text does not name the fix verifier as the one record line that must be sonnet")

    def test_the_usage_text_says_round_one_takes_its_rows_model_or_unknown(self):
        sentences = re.split(r"(?<=\.)\s", " ".join((merge.__doc__ or "").split()))
        self.assertTrue(any("first round" in s and "row" in s and "unknown" in s for s in sentences),
                        "the usage text does not say round 1 takes its row's model or unknown")

def flow_row(test, out, n=7):
    """-> (branch, sha9, state) of pull request n's `merge --reviewed` line. The state is the words before the first colon of the line's rest."""
    _, branch, sha9, rest = tm.list_line(test, out, n).split(" ", 3)
    return branch, sha9, rest.split(":", 1)[0]

class MergeFlow(tm.CloudSession):
    """The merge flow end to end on the gh shim: the tool posts a lane's review record with --post, the lane marks its draft ready,
    the batch reads the record with --reviewed, and --confirm merges the pull request at the head the record names. The fixture is GhHalf's,
    but its helpers are called unbound, so GhHalf's own cases do not run a second time. One stand-in: the REST route of merge.Host.ready
    (route pr-ready-gh-api-cloud) is answered here, and the host's mark is kept in self.marked."""

    def setUp(self):
        super().setUp()
        tm.gh_case_setup(self)
        self.marked = []
        head = self.head()
        self.set(draft=True, echo_posts=True, full_name=merge.LANE_MERGE_REPO, open_prs=[["feat", head, "main", 7]], pull_files=self.feat_files(head),
                 issue_comments=[tm.lint_comment(501, head)])  # the lane-lint PASS at the live head, seeded: --lane-lint is not run here

    def feat_files(self, head):
        """The files `head` changes against main, from the fixture's own diff, in the files route's shape."""
        tm.sh(self.co, "git", "fetch", "-q", "origin")
        status = {"A": "added", "M": "modified", "D": "removed"}
        counts = {}
        for line in tm.sh(self.co, "git", "diff", "--numstat", "origin/main", head).splitlines():
            add, dele, path = line.split("\t")
            counts[path] = (int(add), int(dele))
        files = []
        for line in tm.sh(self.co, "git", "diff", "--name-status", "origin/main", head).splitlines():
            code, path = line.split("\t", 1)
            files.append({"filename": path, "status": status[code], "additions": counts[path][0], "deletions": counts[path][1]})
        return files

    def set(self, **kw):
        return tm.GhHalf.set(self, **kw)

    def gh_state(self, key):
        return tm.GhHalf.gh_state(self, key)

    def calls(self):
        return tm.GhHalf.calls(self)

    def gh_host(self):
        host = tm.GhHalf.gh_host(self)
        host.ready = self.mark_ready  # the stand-in named in the class docstring
        return host

    def mark_ready(self, n):
        self.marked.append(n)
        self.set(draft=False)
        return True, ""

    def call(self, *argv):
        """-> (rc, stdout, stderr) of merge on the gh host, as a cloud session: the --role call needs the cloud env, and the role file stays in this case's config dir."""
        out, err = io.StringIO(), io.StringIO()
        with self.cloud():
            try:
                rc = self.run_merge(*argv, host=self.gh_host(), stdout=out, stderr=err)[0]
            except SystemExit as e:  # a usage error exits from argparse: read as its code, as run_args reads it
                rc = e.code
        return rc, out.getvalue(), err.getvalue()

    def posts(self):
        """The bodies of the comments the gh shim took on pull request 7, oldest first: each REST POST issues/7/comments."""
        return [p["body"] for p in self.gh_state("posted") or [] if p["n"] == 7]

    def lane_posts(self, body):
        """A post by hand, with the footer GitHub adds. Only the older-head case posts this way: a lane's record goes through --post."""
        self.gh_host().post_comment(7, body + tm.REVIEW_FOOTER)

    def test_a_lane_merges_at_the_head_its_logged_record_names(self):
        head = self.head()
        pathlib.Path(self.state, "calls.log").unlink(missing_ok=True)
        rc, plain, err = self.call("7", "--review-record", *tm.REVIEW_FLAGS, "--head", head)
        self.assertEqual(rc, 0, "--review-record was refused: " + plain + err)
        plain_reads = self.calls().count("GET issues/comments")
        pathlib.Path(self.state, "calls.log").unlink(missing_ok=True)

        rc, record, err = self.call("7", "--review-record", *tm.REVIEW_FLAGS, "--head", head, "--post")
        posts = self.posts()
        self.assertEqual(len(posts), 1, f"--review-record --post posted {len(posts)} comments on #7, want 1 (rc {rc}):\n{record}{err}")
        self.assertEqual(posts[0].rstrip("\n"), tm.posted_body(self, record).rstrip("\n"), "the posted comment is not the printed record:\n" + record)
        self.assertEqual(rc, 0, "--review-record --post was refused: " + record + err)
        self.assertLessEqual(self.calls().count("GET issues/comments") - plain_reads, 1, "--post reads the comments more than one time more than a plain run")

        rc, out, err = self.call("--role", "lane", "--step", "feat", "7", "--ready")
        self.assertEqual(rc, 0, "the lane's --ready was refused: " + out + err)
        self.assertEqual(self.marked, [7], "the lane's --ready did not mark #7 ready: " + out + err)

        rc, out, err = self.call("--reviewed")
        self.assertEqual(rc, 0, "--reviewed was refused: " + out + err)
        branch, sha9, state = flow_row(self, out)
        self.assertEqual((branch, sha9), ("feat", head[:9]), "the #7 row names another branch or head:\n" + out)
        self.assertEqual(state, "done", "the logged record did not read as done:\n" + out)

        rc, out, err = self.call("7", "--confirm", "--head", head)
        self.assertEqual(rc, 0, "--confirm was refused after a done record: " + out + err)
        merged = [f.get("sha") for f in self.gh_state("merge_fields") or []]
        self.assertEqual(len(merged), 1, "--confirm did not merge #7 once: " + out + err)
        self.assertIn(head, (merged[0], self.rev(merged[0] + "^")), "the merge carried neither the logged head nor a claim commit on it: " + out + err)
        self.assertEqual(self.claims("main"), 1, "the merge did not claim exactly one record number: " + out + err)

    def test_a_second_post_of_the_same_record_skips_the_post(self):
        head = self.head()
        rc, record, err = self.call("7", "--review-record", *tm.REVIEW_FLAGS, "--head", head, "--post")
        self.assertEqual(len(self.posts()), 1, f"precondition: the first --post did not post the record once (rc {rc}):\n{record}{err}")
        rc, out, err = self.call("7", "--review-record", *tm.REVIEW_FLAGS, "--head", head, "--post")
        self.assertEqual(rc, 0, "the second --review-record --post was refused, not skipped:\n" + out + err)
        self.assertEqual(len(self.posts()), 1, "the second --review-record --post posted the identical record again")

    def test_a_different_record_at_the_same_head_is_posted(self):
        head = self.head()
        earlier = tm.record_text(head=head, rounds=("Round 1: reviewer, sonnet, FAIL",))
        self.set(issue_comments=[tm.lint_comment(501, head), tm.review_comment(502, 7, earlier)])
        rc, out, err = self.call("7", "--review-record", "--head", head,
                                 "--round", "1:reviewer:sonnet:FAIL", "--round", "2:reviewer:sonnet:PASS", "--post")
        self.assertEqual(rc, 0, "--review-record --post exited nonzero for a record that adds a round:\n" + out + err)
        posts = self.posts()
        self.assertEqual(len(posts), 1, f"--review-record --post posted {len(posts)} comments for a record that differs from the one at the head, want 1:\n{out}{err}")
        self.assertEqual(posts[0].rstrip("\n"), tm.posted_body(self, out).rstrip("\n"), "the posted comment is not the printed record:\n" + out)

    def test_a_refused_post_stops_and_prints_the_record(self):
        head = self.head()
        self.set(post_fail=tm.rest_err(403, "Resource not accessible by integration"))
        rc, out, err = self.call("7", "--review-record", *tm.REVIEW_FLAGS, "--head", head, "--post")
        self.assertEqual(rc, 1, "a refused post did not stop the run with exit 1:\n" + out + err)
        self.assertEqual(tm.parse_text(self, tm.posted_body(self, out))["head"], head, "the refused post did not print the record:\n" + out)
        self.assertIn("failed", err, "the refused post named no failure:\n" + err)
        self.assertEqual(self.posts(), [], "a refused post kept a comment")

    def test_a_pull_request_with_no_record_is_not_done(self):
        head = self.head()
        rc, out, err = self.call("--reviewed")
        self.assertEqual(rc, 0, "--reviewed was refused: " + out + err)
        branch, sha9, state = flow_row(self, out)
        self.assertEqual((branch, sha9), ("feat", head[:9]), "the #7 row names another branch or head:\n" + out)
        self.assertEqual(state, "no record", "a pull request with no record did not read as no record:\n" + out)

    def test_a_record_for_an_older_head_is_not_done(self):
        head = self.head()
        self.lane_posts(tm.record_text(head=tm.REVIEW_OLD_HEAD))
        rc, out, err = self.call("--reviewed")
        self.assertEqual(rc, 0, "--reviewed was refused: " + out + err)
        branch, sha9, state = flow_row(self, out)
        self.assertEqual((branch, sha9), ("feat", head[:9]), "the #7 row names another branch or head:\n" + out)
        self.assertEqual(state, "stale", "a record for an older head did not read as stale:\n" + out)

class ReviewRecordWrite(tm.ReviewEnv):  # glossary-ok: a class name moved from test_merge.py
    """`merge <pr> --review-record` prints the record for the pull request's live head. Without --post it posts nothing and pushes nothing:
    the lane posts it by hand, or --post posts it."""

    def test_the_record_is_printed_and_nothing_is_pushed(self):
        before, locked = self.refs(), self.lock_ref()
        rc, out, err = self.run_args("7", "--review-record", *self.flags())
        self.assertEqual(rc, 0, out + err)
        body = tm.posted_body(self, out)
        rec = tm.parse_text(self, body)
        self.assertEqual((rec["n"], rec["head"], rec["kind"], rec["net"]), (7, self.head(), "normal", "not owed"))
        self.assertEqual(tm.reprint(self, rec).splitlines(), body.splitlines())
        self.assertEqual(self.refs(), before, "the write pushed")
        self.assertEqual(self.lock_ref(), locked, "the write took the lock")
        self.assertEqual(self.host.posted, [], "a run without --post posted a comment")

    def test_the_printed_head_is_the_reviewed_head_when_the_live_head_matches(self):
        self.host.head_override = "f" * 40
        rc, out, err = self.run_args("7", "--review-record", *tm.REVIEW_FLAGS, "--head", "f" * 40)
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(tm.parse_text(self, tm.posted_body(self, out))["head"], "f" * 40)

    def test_a_push_after_the_review_stops_with_exit_one(self):
        # The rounds were read on the old head. A push moves the live head, so the old rounds never print as the current record.
        old = self.head()
        self.host.head_override = "f" * 40
        rc, out, err = self.run_args("7", "--review-record", *tm.REVIEW_FLAGS, "--head", old)
        self.assertEqual(rc, 1, out + err)
        self.assertNotIn(tm.REVIEW_MARKER, out)
        self.assertIn("f" * 9, err)
        self.assertIn(old[:9], err)

    def test_the_net_value_is_the_one_given(self):
        rc, out, err = self.run_args("7", "--review-record", *self.flags(), "--net-value", "negative")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(tm.parse_text(self, tm.posted_body(self, out))["net"], "negative")

    def test_a_bad_round_exits_two_and_prints_no_record(self):
        for rnd in ("1:reviewer:sonnet:MAYBE", "4:reviewer:sonnet:PASS", "1:reviewer:PASS", "x:reviewer:sonnet:PASS", "1:qa:sonnet:PASS"):
            with self.subTest(round=rnd):
                out, _err = self.assert_usage_error("7", "--review-record", "--head", self.head(), "--round", rnd)
                self.assertNotIn(tm.REVIEW_MARKER, out)

class ReviewFixFlag(tm.ReviewEnv):
    """`--fix-check REVIEWED_HEAD:reviewer:MODEL:VERDICT` goes with --review-record and prints the fix check line after the rounds. A usage
    error prints no record. Each refusal sits beside the good value, which must exit 0, so a parser that never learned the flag fails here too."""

    def fix_value(self, head=tm.REVIEW_OLD_HEAD, role="reviewer", model=merge.REVIEW_FIX_GUARD_MODEL, verdict="PASS"):
        return f"{head}:{role}:{model}:{verdict}"

    def earlier_host(self):
        """The pull request at the live head, with one earlier record that reviewed the fix base and has no fix line: the base the good values name."""
        return self.record_host(tm.review_comment(1, 7, tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=tm.REVIEW_PASS)), head=self.head())

    def test_the_printed_record_carries_the_fix_line_after_the_rounds(self):
        rc, out, err = self.run_args("7", "--review-record", *self.flags(), "--fix-check", self.fix_value(), host=self.earlier_host())
        self.assertEqual(rc, 0, "merge refused --fix-check:\n" + out + err)
        # the header is the marker, PR and Head lines; this record has no Kind or Grant line, so the rounds start at line 3
        self.assertEqual(tm.posted_body(self, out).splitlines()[3:], ["Round 1: reviewer, sonnet, PASS", tm.fix_verifier_line(), "Net value: not owed", tm.REVIEW_CI_LINE])

    def test_the_printed_fix_line_parses_back_to_the_flag_value(self):
        rc, out, err = self.run_args("7", "--review-record", *self.flags(), "--fix-check", self.fix_value(), host=self.earlier_host())
        self.assertEqual(rc, 0, "merge refused --fix-check:\n" + out + err)
        self.assertEqual(tm.parse_text(self, tm.posted_body(self, out)).get("fix"), tm.REVIEW_FIX_PASS)

    def test_without_the_flag_the_record_prints_no_fix_line(self):
        # control: the same record without --fix-check prints no fix line
        rc, out, err = self.run_args("7", "--review-record", *self.flags())
        self.assertEqual(rc, 0, out + err)
        self.assertFalse([l for l in tm.posted_body(self, out).splitlines() if l.startswith("Fix check")])

    def test_a_malformed_fix_value_exits_two_and_prints_no_record(self):
        rc, out, err = self.run_args("7", "--review-record", *self.flags(), "--fix-check", self.fix_value(), host=self.earlier_host())
        self.assertEqual(rc, 0, "the well-formed --fix-check is refused:\n" + out + err)
        for bad in (self.fix_value(role="design-reviewer"), self.fix_value(verdict="PARTIAL"), self.fix_value(verdict="MAYBE"),
                    self.fix_value(head=tm.REVIEW_OLD_HEAD[:39]), f"{tm.REVIEW_OLD_HEAD}:reviewer:PASS"):
            with self.subTest(bad=bad):
                out, _err = self.assert_usage_error("7", "--review-record", *self.flags(), "--fix-check", bad)
                self.assertNotIn(tm.REVIEW_MARKER, out)

    def test_a_fix_whose_reviewed_head_is_the_live_head_exits_two(self):
        # the fix diff would be empty, so parse_review refuses the record, and the flag refuses it the same way the rounds do
        rc, out, err = self.run_args("7", "--review-record", *self.flags(), "--fix-check", self.fix_value(), host=self.earlier_host())
        self.assertEqual(rc, 0, "the well-formed --fix-check is refused:\n" + out + err)
        out, _err = self.assert_usage_error("7", "--review-record", *self.flags(), "--fix-check", self.fix_value(head=self.head()))
        self.assertNotIn(tm.REVIEW_MARKER, out)

    def test_fix_check_needs_review_record(self):
        self.assert_usage_error("7", "--fix-check", self.fix_value())
        rc, out, err = self.run_args("7")
        self.assertEqual(rc, 0, out + err)

    def test_a_fix_check_naming_a_model_other_than_sonnet_is_refused(self):
        # A fix check runs sonnet (agent-model-cap, the reviewer row; owner item 444 a, the fix check on every pull request). The merge tool refuses the
        # record that names another model: exit 2, no record, and an error that names the fix check and sonnet. Each refusal has the sonnet
        # value beside it on the same earlier host, so a base refusal cannot pass for the model refusal.
        rc, out, err = self.run_args("7", "--review-record", *self.flags(), "--fix-check", self.fix_value(model="sonnet"), host=self.earlier_host())
        self.assertEqual(rc, 0, "the sonnet fix verifier, the control beside the refusals, was refused:\n" + out + err)
        for model in ("haiku", "claude-haiku-5-5", "opus", "claude-opus-5-5", "fable"):
            with self.subTest(model=model):
                rc, out, err = self.run_args("7", "--review-record", *self.flags(), "--fix-check", self.fix_value(model=model),
                                             host=self.earlier_host())
                self.assertEqual(rc, 2, f"a fix verifier naming {model} was not refused:\n" + out + err)
                self.assertNotIn(tm.REVIEW_MARKER, out, f"a fix verifier naming {model} was refused but still printed a record")
                self.assertNotIn("Traceback", err)
                self.assertIsNotNone(re.search(r"fix verifier", err, re.I), f"the refusal of {model} does not name the fix verifier:\n" + err)
                self.assertIn("sonnet", err, f"the refusal of {model} does not name sonnet:\n" + err)

    def test_a_fix_check_naming_sonnet_prints_the_record(self):
        # control for the refusal above: sonnet prints the record with its fix line. Owner item 444 a (decision pr-review-record) refuses a longer
        # id such as claude-sonnet-5-5, so it is not a control here.
        for model in ("sonnet",):
            with self.subTest(model=model):
                rc, out, err = self.run_args("7", "--review-record", *self.flags(), "--fix-check", self.fix_value(model=model),
                                             host=self.earlier_host())
                self.assertEqual(rc, 0, f"a fix check naming {model} was refused:\n" + out + err)
                self.assertEqual(tm.parse_text(self, tm.posted_body(self, out)).get("fix"), (tm.REVIEW_OLD_HEAD, "reviewer", model, "PASS"))

class ReviewFixBase(tm.ReviewEnv):
    """`--fix-check BASE:...` with --review-record refuses unless BASE is the head of an earlier record on the pull request. That record must parse,
    and have no fix check line or a passing one (owner, page item 741: a fix check after a passing one is accepted). The newest record must parse
    too, since an unreadable one may hold a FAILed fix check. An older record's head starts the fix check only when the new record posts that
    record's rounds as they are. The earlier records come from review_comments, which PullsHost serves from its comment list, oldest first. A
    refusal exits 2 and prints no record."""

    EARLIER_HEAD = "1e" * 20  # a head that an earlier record reviewed, and that is not the newest record's
    OTHER_HEAD = "2e" * 20  # a head that no record reviewed
    MID_HEAD = "3e" * 20  # a head that a middle record reviewed, between the oldest record and the newest
    LATER_HEAD = "4e" * 20  # the head of a later review log, which FAILed a round or a fix verifier, and is not the base

    def review_with_base(self, base, host, flags=tm.REVIEW_FLAGS, verdict="PASS"):
        return self.run_args("7", "--review-record", "--head", tm.REVIEW_HEAD, *flags, "--fix-check", f"{base}:reviewer:{merge.REVIEW_FIX_GUARD_MODEL}:{verdict}", host=host)

    def two_rounds(self, first="PASS"):
        return ("--round", f"1:reviewer:sonnet:{first}", "--round", "2:reviewer:sonnet:PASS")

    def test_a_failed_fix_verifier_in_a_log_with_a_later_round_is_refused(self):
        # A FAIL fix verifier from A, in one log with a newer round, reads as the last word and shuts out any later PASS one. The refusal names both logs to post.
        for first in ("PASS", "FAIL"):
            with self.subTest(round_one=first):
                host = self.record_host(tm.review_comment(1, 7, tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=(f"Round 1: reviewer, sonnet, {first}",))))
                rc, out, err = self.review_with_base(tm.REVIEW_OLD_HEAD, host, flags=self.two_rounds(first), verdict="FAIL")
                self.assert_refused(rc, out, err)
                self.assertIn(tm.REVIEW_OLD_HEAD[:9], err, "the refusal does not name the head the failed fix check read from:\n" + err)
                self.assertIn("no Fix check line", err, "the refusal does not name the new round's log with no Fix check line:\n" + err)
        with self.subTest("the newer round's log is already posted"):
            host = self.record_host(tm.review_comment(1, 7, tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=tm.REVIEW_FAILED_THREE[:1])),
                                    tm.review_comment(2, 7, tm.record_text(head=self.MID_HEAD, rounds=tm.ROUNDS_PASSED_TWO)))
            rc, out, err = self.review_with_base(tm.REVIEW_OLD_HEAD, host, flags=self.two_rounds("FAIL"), verdict="FAIL")
            self.assert_refused(rc, out, err)
            self.assertIn("post nothing more", err.lower(), "the refusal does not say that the posted newer round answers the failed one:\n" + err)

    def test_the_logs_that_keep_a_failed_fix_verifier_before_its_next_round_are_accepted(self):
        first = tm.review_comment(1, 7, tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=tm.REVIEW_PASS))
        failed = tm.review_comment(2, 7, tm.record_text(head=self.MID_HEAD, rounds=tm.REVIEW_PASS, fix=(tm.fix_verifier_line("FAIL"),)))
        second = tm.review_comment(3, 7, tm.record_text(head=self.EARLIER_HEAD, rounds=tm.ROUNDS_PASSED_TWO))
        with self.subTest("the failed fix check in a log of its own, with no newer round"):
            rc, out, err = self.review_with_base(tm.REVIEW_OLD_HEAD, self.record_host(first), verdict="FAIL")
            self.assertEqual(rc, 0, "a FAIL fix check with no newer round was refused:\n" + out + err)
        with self.subTest("the next round's log with no Fix check line"):
            rc, out, err = self.run_args("7", "--review-record", "--head", tm.REVIEW_HEAD, *self.two_rounds("FAIL"), host=self.record_host(first, failed))
            self.assertEqual(rc, 0, "round 2 with no Fix check line was refused:\n" + out + err)
        with self.subTest("a passing fix check after the next round"):
            rc, out, err = self.review_with_base(self.EARLIER_HEAD, self.record_host(first, failed, second), flags=self.two_rounds("FAIL"))
            self.assertEqual(rc, 0, "a PASS fix check after round 2 was refused:\n" + out + err)
        with self.subTest("a log with no Round line sits between the round and the failed one"):
            passed = tm.review_comment(2, 7, tm.record_text(head=self.MID_HEAD, rounds=(), fix=(tm.fix_verifier_line(),)))
            rc, out, err = self.review_with_base(self.MID_HEAD, self.record_host(first, passed, commits={tm.REVIEW_HEAD: []}), verdict="FAIL")
            self.assertEqual(rc, 0, "a FAIL fix check with no newer round, after a log with no Round line, was refused:\n" + out + err)

    def assert_refused(self, rc, out, err):
        self.assertEqual(rc, 2, "the fix check was not refused:\n" + out + err)
        self.assertNotIn(tm.REVIEW_MARKER, out, "a refused fix check still printed a record")
        self.assertNotIn("Traceback", err)

    def test_a_base_equal_to_the_newest_earlier_record_head_prints_the_record(self):
        # control: the fix diff starts from the head the newest earlier record reviewed, and that record has no fix line
        host = self.record_host(tm.review_comment(1, 7, tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=tm.REVIEW_PASS)))
        rc, out, err = self.review_with_base(tm.REVIEW_OLD_HEAD, host)
        self.assertEqual(rc, 0, "a base that is the newest record's head was refused:\n" + out + err)
        self.assertEqual(tm.parse_text(self, tm.posted_body(self, out)).get("fix"), tm.REVIEW_FIX_PASS)

    def test_a_base_no_record_names_is_refused_beside_an_older_record_head(self):
        # the start must be a head that a parseable record names, so a head no record reviewed is refused with an older record beside the newest one.
        # The head that the older record names is taken in, by the case below.
        older = tm.review_comment(1, 7, tm.record_text(head=self.EARLIER_HEAD, rounds=tm.REVIEW_PASS))
        newest = tm.review_comment(2, 7, tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=tm.REVIEW_PASS))
        rc, out, err = self.review_with_base(self.OTHER_HEAD, self.record_host(older, newest))
        self.assert_refused(rc, out, err)

    def test_a_base_an_older_record_names_is_accepted_when_the_newest_record_names_another_head(self):
        # The start may be any head that a parseable record on this pull request names, not only the newest record's (the --fix-check rule in the
        # review-record decision). The control is the newest record's own head, which stays accepted beside it. A hand-written body and a tool-made one both count.
        for label, body in (("hand-written", tm.record_text(head=self.EARLIER_HEAD, rounds=tm.REVIEW_PASS)),
                            ("tool-made, with its footer", tm.record_text(head=self.EARLIER_HEAD, rounds=tm.REVIEW_PASS) + tm.REVIEW_FOOTER)):
            with self.subTest(body=label):
                older = tm.review_comment(1, 7, body)
                newest = tm.review_comment(2, 7, tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=tm.REVIEW_PASS))
                self.assertEqual(tm.parse_text(self, body)["head"], self.EARLIER_HEAD, "fixture: the older record does not name the earlier head")
                rc, out, err = self.review_with_base(tm.REVIEW_OLD_HEAD, self.record_host(older, newest))
                self.assertEqual(rc, 0, "control: a fix check from the newest record's own head was refused:\n" + out + err)
                rc, out, err = self.review_with_base(self.EARLIER_HEAD, self.record_host(older, newest))
                self.assertEqual(rc, 0, f"a fix check from the head that an older {label} record names was refused:\n" + out + err)
                self.assertEqual(tm.parse_text(self, tm.posted_body(self, out)).get("fix"), (self.EARLIER_HEAD, "reviewer", merge.REVIEW_FIX_GUARD_MODEL, "PASS"),
                                 "the printed record does not carry the fix check from the older head")

    def test_a_base_an_older_record_names_is_accepted_among_three_earlier_records_and_an_unnamed_head_is_refused(self):
        # Full size: three earlier records, each on its own head. The newest head is the control. The oldest and the middle head are accepted,
        # and a head that no record names is refused.
        comments = (tm.review_comment(1, 7, tm.record_text(head=self.EARLIER_HEAD, rounds=tm.REVIEW_PASS)),
                    tm.review_comment(2, 7, tm.record_text(head=self.MID_HEAD, rounds=tm.REVIEW_PASS)),
                    tm.review_comment(3, 7, tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=tm.REVIEW_PASS)))
        rc, out, err = self.review_with_base(tm.REVIEW_OLD_HEAD, self.record_host(*comments))
        self.assertEqual(rc, 0, "control: a fix check from the newest record's own head was refused:\n" + out + err)
        for label, base in (("the oldest record's head", self.EARLIER_HEAD), ("the middle record's head", self.MID_HEAD)):
            with self.subTest(base=label):
                rc, out, err = self.review_with_base(base, self.record_host(*comments))
                self.assertEqual(rc, 0, f"a fix check from {label}, which an earlier record names, was refused:\n" + out + err)
        rc, out, err = self.review_with_base(self.OTHER_HEAD, self.record_host(*comments))
        self.assert_refused(rc, out, err)

    def test_a_base_named_only_by_a_record_on_another_pull_request_is_refused(self):
        # Scope: a record of pull request 8 is no earlier record of pull request 7, so the head it names is no start here. The control is this
        # pull request's newest head, which stays accepted.
        other = tm.review_comment(1, 8, tm.record_text(n=8, head=self.EARLIER_HEAD, rounds=tm.REVIEW_PASS))
        mine = tm.review_comment(2, 7, tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=tm.REVIEW_PASS))
        rc, out, err = self.review_with_base(tm.REVIEW_OLD_HEAD, self.record_host(other, mine))
        self.assertEqual(rc, 0, "control: a fix check from this pull request's newest head was refused:\n" + out + err)
        rc, out, err = self.review_with_base(self.EARLIER_HEAD, self.record_host(other, mine))
        self.assert_refused(rc, out, err)

    def test_a_base_named_only_by_a_review_log_posted_on_another_pull_request_thread_is_refused(self):
        # Scope: a log of pull request 8 posted on pull request 7's thread is listed under 7 and names the base. The filter that reads a log for another
        # pull request as no earlier log here drops it, so the base starts nothing. The control is this pull request's newest head.
        def comments():
            return (tm.review_comment(1, 7, tm.record_text(n=8, head=self.EARLIER_HEAD, rounds=tm.REVIEW_PASS)),
                    tm.review_comment(2, 7, tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=tm.REVIEW_PASS)))
        listed = self.record_host(*comments()).review_comments("1970-01-01T00:00:00Z").get(7, [])
        self.assertIn(tm.record_text(n=8, head=self.EARLIER_HEAD, rounds=tm.REVIEW_PASS), listed,
                      "fixture: the log of pull request 8 is not listed under 7, so the filter is not what the case tests")
        rc, out, err = self.review_with_base(tm.REVIEW_OLD_HEAD, self.record_host(*comments()))
        self.assertEqual(rc, 0, "control: a fix verifier from this pull request's newest head was refused:\n" + out + err)
        rc, out, err = self.review_with_base(self.EARLIER_HEAD, self.record_host(*comments()))
        self.assert_refused_for_start(rc, out, err)

    def test_a_base_an_older_record_names_is_accepted_only_when_the_new_record_carries_its_rounds(self):
        # The older record names the base and holds a FAIL entry, then a PASS entry. A new record that repeats both entries as the older record
        # holds them starts a fix check from that head. One that turns the FAIL entry into a PASS rewrites an entry the older record carries, so it
        # is refused. One that holds a single PASS entry is a restart, and the restart refusal stops it first.
        two_rounds = ("Round 1: reviewer, sonnet, FAIL", "Round 2: reviewer, sonnet, PASS")
        comments = (tm.review_comment(1, 7, tm.record_text(head=self.EARLIER_HEAD, rounds=two_rounds)),
                    tm.review_comment(2, 7, tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=tm.REVIEW_PASS)))
        carried = ("--round", "1:reviewer:sonnet:FAIL", "--round", "2:reviewer:sonnet:PASS")
        rewritten = ("--round", "1:reviewer:sonnet:PASS", "--round", "2:reviewer:sonnet:PASS")
        rc, out, err = self.review_with_base(tm.REVIEW_OLD_HEAD, self.record_host(*comments), flags=carried)
        self.assertEqual(rc, 0, "control: a record that carries the rounds, from the newest head, was refused:\n" + out + err)
        rc, out, err = self.review_with_base(self.EARLIER_HEAD, self.record_host(*comments), flags=carried)
        self.assertEqual(rc, 0, "a record that carries the older record's rounds, from that record's head, was refused:\n" + out + err)
        rc, out, err = self.review_with_base(self.EARLIER_HEAD, self.record_host(*comments), flags=rewritten)
        self.assert_refused(rc, out, err)
        rc, out, err = self.review_with_base(self.EARLIER_HEAD, self.record_host(*comments), flags=tm.REVIEW_FLAGS)
        self.assert_refused(rc, out, err)
        self.assertIn("restarts the review", err, "the refusal of a record that posts round 1 alone is not the restart refusal:\n" + err)

    def test_a_base_an_older_record_names_is_refused_when_a_newer_fix_verifier_failed_from_it(self):
        # control: the newer record's fix check FAILed from the head the older record names, so that head starts no fix check. A fix check after a
        # FAIL gets the fresh full review (the fix-verifier rule of the review-record decision), not a fix verifier from the same start
        older = tm.review_comment(1, 7, tm.record_text(head=self.EARLIER_HEAD, rounds=tm.REVIEW_PASS))
        newest = tm.review_comment(2, 7, tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=tm.REVIEW_PASS, fix=(tm.fix_verifier_line(verdict="FAIL", head=self.EARLIER_HEAD),)))
        rc, out, err = self.review_with_base(self.EARLIER_HEAD, self.record_host(older, newest))
        self.assert_refused(rc, out, err)

    def assert_refused_for_start(self, rc, out, err):
        """assert_refused, and the refusal names the start, so another refusal cannot pass for it."""
        self.assert_refused(rc, out, err)
        self.assertIn("the reviewed head must be the Head of", err, "the refusal is not the start refusal:\n" + err)

    def test_a_base_no_review_log_names_says_to_post_that_log_first(self):
        # a lane whose fix moved the head can still post the log of the head the reviewer read, and the refusal says how. The control is a base a
        # log does name, refused for a FAILed fix verifier from it, which must not carry that line
        remedy = "--review-record --head " + self.EARLIER_HEAD  # glossary-ok: the flag's name
        named = tm.review_comment(1, 7, tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=tm.REVIEW_PASS))
        for label, comments in (("another head's log", (named,)), ("no log at all", ())):
            with self.subTest(label=label):
                rc, out, err = self.review_with_base(self.EARLIER_HEAD, self.record_host(*comments))
                self.assert_refused_for_start(rc, out, err)
                self.assertIn(remedy, err, "the refusal does not say how to post the missing log:\n" + err)
                self.assertIn("above the top round of every log already there", err, "the refusal hides that a restarting log is refused:\n" + err)
        failed = tm.review_comment(2, 7, tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=tm.REVIEW_PASS, fix=(tm.fix_verifier_line(verdict="FAIL", head=self.EARLIER_HEAD),)))
        first = tm.review_comment(1, 7, tm.record_text(head=self.EARLIER_HEAD, rounds=tm.REVIEW_PASS))
        rc, out, err = self.review_with_base(self.EARLIER_HEAD, self.record_host(first, failed))
        self.assert_refused_for_start(rc, out, err)
        self.assertNotIn(remedy, err, "a log names this head, yet the refusal says to post it:\n" + err)

    def test_a_base_an_older_review_log_names_is_refused_when_a_later_review_log_fails_a_round_on_another_head(self):
        # A later round that FAILed on another head starts no fix verifier from an older head, as a later FAILed fix verifier does. The control is the
        # newest head itself, with the same FAILed round, which starts the fix verifier beside it.
        failed = ("Round 1: reviewer, sonnet, FAIL",)
        carried = ("--round", "1:reviewer:sonnet:FAIL")
        older = tm.review_comment(1, 7, tm.record_text(head=self.EARLIER_HEAD, rounds=failed))
        newest = tm.review_comment(2, 7, tm.record_text(head=self.LATER_HEAD, rounds=failed))
        rc, out, err = self.review_with_base(self.LATER_HEAD, self.record_host(older, newest), flags=carried)
        self.assertEqual(rc, 0, "control: a fix verifier from the newest head, after its failed round, was refused:\n" + out + err)
        rc, out, err = self.review_with_base(self.EARLIER_HEAD, self.record_host(older, newest), flags=carried)
        self.assert_refused_for_start(rc, out, err)

    def test_a_base_an_older_review_log_names_is_refused_when_a_later_fix_verifier_failed_from_another_head(self):
        # A FAILed fix verifier that started at another head blocks the older head too. The control is the same newest log with no fix line, which
        # leaves the older head its start.
        older = tm.review_comment(1, 7, tm.record_text(head=self.EARLIER_HEAD, rounds=tm.REVIEW_PASS))
        no_fix = tm.review_comment(2, 7, tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=tm.REVIEW_PASS))
        failed = tm.fix_verifier_line(verdict="FAIL", head=self.LATER_HEAD)
        newest = tm.review_comment(2, 7, tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=tm.REVIEW_PASS, fix=(failed,)))
        rc, out, err = self.review_with_base(self.EARLIER_HEAD, self.record_host(older, no_fix))
        self.assertEqual(rc, 0, "control: a fix verifier from the older head was refused with no later fix line:\n" + out + err)
        rc, out, err = self.review_with_base(self.EARLIER_HEAD, self.record_host(older, newest))
        self.assert_refused_for_start(rc, out, err)

    def test_a_base_an_older_review_log_names_is_refused_when_an_unreadable_review_log_lies_between_them(self):
        # An unreadable log between the named log and the newest may hold a FAILed fix verifier from the base, so the base starts none. The control is
        # the same pull request with a readable middle log that holds no fix line. Scope: the middle text does not parse, and the newest log parses
        # and names the other head, so the refusal comes from the middle log alone.
        middle_text = tm.record_text(head=self.MID_HEAD, rounds=tm.REVIEW_PASS, kind="bogus")
        self.assertIsNone(tm.review_fn(self, "parse_review")(middle_text), "fixture: the middle log parses, so the case tests nothing")
        newest_text = tm.record_text(head=self.LATER_HEAD, rounds=tm.REVIEW_PASS)
        self.assertEqual(tm.parse_text(self, newest_text)["head"], self.LATER_HEAD, "fixture: the newest log does not name its head")
        older = tm.review_comment(1, 7, tm.record_text(head=self.EARLIER_HEAD, rounds=tm.REVIEW_PASS))
        newest = tm.review_comment(3, 7, newest_text)
        readable = tm.review_comment(2, 7, tm.record_text(head=self.MID_HEAD, rounds=tm.REVIEW_PASS))
        rc, out, err = self.review_with_base(self.EARLIER_HEAD, self.record_host(older, readable, newest))
        self.assertEqual(rc, 0, "control: a fix verifier from the older head was refused with a readable middle log:\n" + out + err)
        rc, out, err = self.review_with_base(self.EARLIER_HEAD, self.record_host(older, tm.review_comment(2, 7, middle_text), newest))
        self.assert_refused_for_start(rc, out, err)

    def test_a_base_an_older_review_log_names_is_refused_when_another_earlier_log_naming_it_is_not_carried(self):
        # Each earlier record that names the base must have its entries carried, not only the newest one that names it. The first names the base with a
        # FAIL entry, the second with a PASS entry, and the newest names another head. The new record carries a PASS entry, which the second record
        # holds. So the FAIL entry in the first record alone refuses the start. The control gives the first record a PASS entry too.
        second = tm.review_comment(2, 7, tm.record_text(head=self.EARLIER_HEAD, rounds=tm.REVIEW_PASS))
        newest = tm.review_comment(3, 7, tm.record_text(head=self.LATER_HEAD, rounds=tm.REVIEW_PASS))
        same_first = tm.review_comment(1, 7, tm.record_text(head=self.EARLIER_HEAD, rounds=tm.REVIEW_PASS))
        failed_first = tm.review_comment(1, 7, tm.record_text(head=self.EARLIER_HEAD, rounds=("Round 1: reviewer, sonnet, FAIL",)))
        rc, out, err = self.review_with_base(self.EARLIER_HEAD, self.record_host(same_first, second, newest))
        self.assertEqual(rc, 0, "control: a fix verifier from the older head was refused with both earlier logs at round 1 PASS:\n" + out + err)
        rc, out, err = self.review_with_base(self.EARLIER_HEAD, self.record_host(failed_first, second, newest))
        self.assert_refused_for_start(rc, out, err)

    def test_a_newest_earlier_record_with_a_passing_fix_line_accepts_its_head_as_the_base(self):
        # owner, page item 741: the newest record's fix check passed, so a further fix check from its head is accepted; the new head is a plain commit
        fixed = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=tm.REVIEW_PASS, fix=(tm.fix_verifier_line(head=self.EARLIER_HEAD),))
        host = self.record_host(tm.review_comment(1, 7, fixed), commits={tm.REVIEW_HEAD: [tm.REVIEW_OLD_HEAD]})
        rc, out, err = self.review_with_base(tm.REVIEW_OLD_HEAD, host)
        self.assertEqual(rc, 0, "a further fix check after a passing fix check was refused:\n" + out + err)
        self.assertEqual(tm.record_state(self, tm.posted_body(self, out)), "done", "the record printed after a passing fix check does not read done")
        # control: after a FAILED fix check the same base is still refused
        failed = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=tm.REVIEW_PASS, fix=(tm.fix_verifier_line(verdict="FAIL", head=self.EARLIER_HEAD),))
        rc, out, err = self.review_with_base(tm.REVIEW_OLD_HEAD, self.record_host(tm.review_comment(1, 7, failed), commits={tm.REVIEW_HEAD: [tm.REVIEW_OLD_HEAD]}))
        self.assert_refused(rc, out, err)

    def test_no_earlier_record_on_the_pull_request_refuses_the_fix_check(self):
        # with no record on this pull request there is no reviewed head to start the fix diff from
        other_pr = tm.review_comment(1, 8, tm.record_text(n=8, head=tm.REVIEW_OLD_HEAD, rounds=tm.REVIEW_PASS))
        for label, comments in (("no record at all", []), ("a record on another pull request", [other_pr])):
            with self.subTest(label=label):
                rc, out, err = self.review_with_base(tm.REVIEW_OLD_HEAD, self.record_host(*comments))
                self.assert_refused(rc, out, err)

    def test_an_older_fix_line_does_not_block_a_base_on_a_newer_record_without_one(self):
        # only the newest earlier record decides, so a fix line on an older record does not refuse a base the newest record names
        older = tm.review_comment(1, 7, tm.record_text(head=self.EARLIER_HEAD, rounds=tm.REVIEW_PASS, fix=(tm.fix_verifier_line(head=self.OTHER_HEAD),)))
        newest = tm.review_comment(2, 7, tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=tm.REVIEW_PASS))
        rc, out, err = self.review_with_base(tm.REVIEW_OLD_HEAD, self.record_host(older, newest))
        self.assertEqual(rc, 0, "a base on the newest record, which has no fix line, was refused:\n" + out + err)
        self.assertEqual(tm.parse_text(self, tm.posted_body(self, out)).get("fix"), tm.REVIEW_FIX_PASS)

    def test_a_failed_comments_read_refuses_the_fix_check_with_no_record(self):
        # without the earlier records there is no base to check the fix check against, so the read failure stops the run before any record prints
        host = tm.PullsHost([tm.batch_pull(7, tm.REVIEW_HEAD)], {}, comments_error="reading issue comments from GitHub failed")
        rc, out, err = self.review_with_base(tm.REVIEW_OLD_HEAD, host)
        self.assertEqual(rc, 1, "a failed comments read did not stop the run:\n" + out + err)
        self.assertNotIn(tm.REVIEW_MARKER, out, "a failed comments read still printed a record")

    def test_a_malformed_newest_earlier_record_refuses_the_base(self):
        # the newest record does not parse, so the tool cannot read whether it holds a FAILed fix check on that head: the base is refused even when an older record names it
        older = tm.review_comment(1, 7, tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=tm.REVIEW_PASS))
        malformed = tm.review_comment(2, 7, tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=tm.REVIEW_PASS, kind="bogus"))
        rc, out, err = self.review_with_base(tm.REVIEW_OLD_HEAD, self.record_host(older, malformed))
        self.assert_refused(rc, out, err)

    def replacement_host(self, tree, body=tm.REPLACES_BODY, source=()):
        """Pull request 7 at REVIEW_HEAD, whose tree is `tree`, with its body given. `source` holds the comments of the source, #6, which are served
        from #6's own list (per_issue), as GitHub serves them. Its source head SOURCE_HEAD holds SOURCE_TREE. Both heads are root commits."""
        return self.record_host(bodies={7: body}, commits={tm.REVIEW_HEAD: [], tm.SOURCE_HEAD: []}, trees={tm.REVIEW_HEAD: tree, tm.SOURCE_HEAD: tm.SOURCE_TREE},
                                per_issue={tm.REPLACES_SOURCE: list(source)})

    def source_record(self):
        """The record of the source pull request, #6, at SOURCE_HEAD and passing, on the source's own issue."""
        return tm.review_comment(1, tm.REPLACES_SOURCE, tm.record_text(n=tm.REPLACES_SOURCE, head=tm.SOURCE_HEAD, rounds=tm.REVIEW_PASS))

    def test_replacement_7a_a_same_tree_source_log_is_the_earlier_log_for_the_fix_verifier(self):
        # The tree compared is the replacement's live head's (the record's Head). Its tree equals the source head's, so #6's newest log is the
        # earlier log, and a fix check that starts from SOURCE_HEAD is accepted.
        rc, out, err = self.review_with_base(tm.SOURCE_HEAD, self.replacement_host(tm.SOURCE_TREE, source=[self.source_record()]))
        self.assertEqual(rc, 0, "a replacement whose tree matches its source's was refused the fix check from the source head:\n" + out + err)
        self.assertEqual(tm.parse_text(self, tm.posted_body(self, out)).get("fix"), (tm.SOURCE_HEAD, "reviewer", merge.REVIEW_FIX_GUARD_MODEL, "PASS"))

    def test_replacement_7b_a_different_tree_from_the_source_is_still_refused(self):
        # the same record and fix check as 7a, with the replacement's tree changed: the source's log is not the earlier log, so the fix check is refused
        rc, out, err = self.review_with_base(tm.SOURCE_HEAD, self.replacement_host(tm.OTHER_TREE, source=[self.source_record()]))
        self.assert_refused(rc, out, err)

    def test_replacement_7c_a_same_tree_without_a_replaces_line_is_still_refused(self):
        # the same tree and record as 7a, with no line that names #6: a shared tree alone carries nothing
        for label, body in (("no body", ""), ("a body that names #6 without Replaces", "Fixes #6\n")):
            with self.subTest(label=label):
                rc, out, err = self.review_with_base(tm.SOURCE_HEAD, self.replacement_host(tm.SOURCE_TREE, body=body, source=[self.source_record()]))
                self.assert_refused(rc, out, err)

    def test_round3_1c_a_fix_verifier_whose_source_tree_cannot_be_read_is_still_refused(self):
        # The replacement has no log of its own, and the source's tree read fails (the source head is not in the commit reads). The carry is unknown,
        # so the fix check is refused: a failed read never takes the source's log.
        host = self.record_host(bodies={7: tm.REPLACES_BODY}, commits={tm.REVIEW_HEAD: []}, trees={tm.REVIEW_HEAD: tm.SOURCE_TREE},
                                per_issue={tm.REPLACES_SOURCE: [self.source_record()]})
        rc, out, err = self.review_with_base(tm.SOURCE_HEAD, host)
        self.assert_refused(rc, out, err)
        self.assertIn("is unknown", err, "the refusal does not name the unread carry:\n" + err)

class ReviewRoundOneCompletes(tm.ReviewEnv):
    """--review-record accepts a record that ends at a passing first round, alone or with a fix verifier, on a change, and its printed body
    parses. parse_review still reads a final round in a record posted before the rule."""

    def round_one_argv(self, *rounds, fix=None):
        """The argv of --review-record for a normal change at the live head, with the --round values given in order."""
        argv = ["7", "--review-record", "--head", self.head()]
        argv += [flag for r in rounds for flag in ("--round", r)]
        if fix is not None:
            argv += ["--fix-check", fix]
        return argv

    def test_a_change_whose_round_one_passes_is_accepted_alone_and_with_a_fix_verifier(self):
        # control: the record ends at the first round, with and without a fix verifier, and the printed body parses back
        earlier = self.record_host(tm.review_comment(1, 7, tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=tm.REVIEW_PASS)), head=self.head())
        cases = ((self.round_one_argv("1:reviewer:sonnet:PASS"), None, "alone"),
                 (self.round_one_argv("1:reviewer:sonnet:PASS", fix=f"{tm.REVIEW_OLD_HEAD}:reviewer:{merge.REVIEW_FIX_GUARD_MODEL}:PASS"), earlier, "with a fix check"))
        for argv, host, label in cases:
            with self.subTest(label=label):
                rc, out, err = self.run_args(*argv, host=host)
                self.assertEqual(rc, 0, f"a change whose round 1 passes was refused {label}:\n" + out + err)
                tm.parse_text(self, tm.posted_body(self, out))

    def test_parse_review_still_accepts_a_posted_round_three_record(self):
        # back-compat control: a record posted before the rule holds a final round; it still parses and reads its state
        text = tm.record_text(rounds=tm.REVIEW_FAILED_THREE, net="zero")
        self.assertEqual(tm.parse_text(self, text)["rounds"][-1], (3, "reviewer", "opus", "FAIL"))
        self.assertEqual(tm.record_state(self, text), "done")

class ReviewFixAfterMainMerge(tm.ReviewEnv):
    """A fix check after a merge of main (decision pr-review-record). The newest earlier record holds a fix check, so the rule of ReviewFixBase
    refuses every fix check from its head. A lane that merges main into the fixed head has a new head: a merge commit whose second parent is on main,
    and whose first parent is the fixed head or a commit after it, as git's ancestry reads it. A merge with a commit off main is refused, unless
    that commit is the head of another open pull request: a lane merged into this branch (the lane cases at the end of this class), or it
    descends from the reviewed head, as case p pins. A plain
    commit on the head is accepted after a PASS fix check. The newest record's fix check must have passed: a fix check after a FAIL one
    is refused, whatever the merge. The parents come from the commit read and the on-main test from the compare read, both scripted by PullsHost."""

    PRE_FIX_HEAD = "1e" * 20  # the head the newest record's fix diff started from
    MAIN_TIP = "3f" * 20  # a commit on main, the second parent of the merge
    SIDE = "7c" * 20  # a commit that is not on main
    ON_MAIN = {(MAIN_TIP, "main"): "ahead", ("main", MAIN_TIP): "behind"}  # the compares that say MAIN_TIP is on main
    OFF_MAIN = {(SIDE, "main"): "diverged", ("main", SIDE): "diverged"}
    FAIL_ROUND = ("Round 1: reviewer, sonnet, FAIL",)  # a first round that failed, as a record line
    FAIL_ROUND_VALUE = "1:reviewer:sonnet:FAIL"  # the same round as a --round value

    def newest_record(self, verdict="PASS", rounds=tm.REVIEW_PASS, head=tm.REVIEW_OLD_HEAD, pre=PRE_FIX_HEAD):
        """The newest earlier record: its head is `head`, and its fix check line starts from `pre`. `verdict` and `rounds` set the fix check's
        verdict and the round lines. The defaults are the passed fix of (b) to (e), on made-up shas."""
        return tm.review_comment(1, 7, tm.record_text(head=head, rounds=rounds, fix=(tm.fix_verifier_line(verdict=verdict, head=pre),)))

    def fixed_host(self, parents, compares, verdict="PASS", rounds=tm.REVIEW_PASS, live=tm.REVIEW_HEAD, head=tm.REVIEW_OLD_HEAD, pre=PRE_FIX_HEAD, trees=None):
        """The pull request at `live`, whose commit has `parents`, with the newest record (head `head`, fix from `pre`) and the compares given."""
        return self.record_host(self.newest_record(verdict, rounds, head, pre), head=live, commits={live: parents}, compares=compares, trees=trees)

    def real_fixed_host(self, fx, live, verdict="PASS"):
        """The pull request at `live`, a commit of real_commits, with the newest record (head fx.fixed, fix from fx.pre) and every commit, tree and
        compare of fx. The walk over clean merges reads each commit it passes, so a host with one scripted commit cannot serve it."""
        return self.record_host(self.newest_record(verdict, head=fx.fixed, pre=fx.pre), head=live, commits=fx.parents, trees=fx.trees, compares=fx.on_main)

    def fix_from_fixed_head(self, host, round_value="1:reviewer:sonnet:PASS", fixed=tm.REVIEW_OLD_HEAD, live=tm.REVIEW_HEAD):
        """--review-record of the live head, with a fix check from the newest record's head. `round_value` is the --round of the posted record."""
        return self.run_args("7", "--review-record", "--head", live, *tm.REVIEW_FLAGS[:-1], round_value,
                             "--fix-check", f"{fixed}:reviewer:{merge.REVIEW_FIX_GUARD_MODEL}:PASS", host=host)

    def assert_listed_done(self, earlier, body, why="", live=tm.REVIEW_HEAD):
        """`merge --reviewed` lists pull request 7 at `live` as done, with a why that starts with `why`, once the posted record `body`
        follows the `earlier` record. A done record also needs a lane-lint PASS at `live`, so the comments hold one (lint_of)."""
        listed = tm.PullsHost([tm.batch_pull(7, live)], {}, comments=[earlier, tm.lint_of(7, live), tm.review_comment(2, 7, body)])
        rc, out, err = self.run_args("--reviewed", host=listed)
        self.assertEqual(rc, 0, "merge --reviewed refused the listing:\n" + out + err)
        self.assertRegex(tm.list_line(self, out, 7), rf"^#7 feat7 {live[:9]} done: {re.escape(why)}",
                         "merge --reviewed does not read the new fix record as done, with that why")

    def test_a_fix_verifier_after_a_merge_of_main_is_accepted_and_reads_done(self):
        # The merge is git's own conflict, resolved by hand: a conflicted merge of main, which the fix check accepts. Its parents and tree are git's.
        fx = self.real_commits()
        host = self.fixed_host(fx.parents[fx.conflicted], fx.on_main, live=fx.conflicted, head=fx.fixed, pre=fx.pre, trees=fx.trees)
        rc, out, err = self.fix_from_fixed_head(host, fixed=fx.fixed, live=fx.conflicted)
        self.assertEqual(rc, 0, "a fix check after a merge of main into the fixed head was refused:\n" + out + err)
        body = tm.posted_body(self, out)
        self.assertEqual(tm.parse_text(self, body)["head"], fx.conflicted, "the printed record names the wrong head")
        self.assertEqual(tm.parse_text(self, body)["fix"], (fx.fixed, *tm.REVIEW_FIX_PASS[1:]), "the printed record lacks the fix check")
        self.assert_listed_done(self.newest_record(head=fx.fixed, pre=fx.pre), body, live=fx.conflicted)

    def test_b_a_fix_verifier_after_a_plain_commit_on_a_passing_fix_is_accepted_and_reads_done(self):
        # owner, page item 741: the newest record's fix verifier passed, so a fix verifier over a plain commit on its head is accepted
        host = self.fixed_host([tm.REVIEW_OLD_HEAD], {})
        self.assertEqual(host.commits[tm.REVIEW_HEAD], [tm.REVIEW_OLD_HEAD], "the fixture's head is not one plain commit on the fixed head")
        rc, out, err = self.fix_from_fixed_head(host)
        self.assertEqual(rc, 0, "a fix check after a plain commit on a passing fix check was refused:\n" + out + err)
        self.assertEqual(tm.record_state(self, tm.posted_body(self, out)), "done", "the record printed after a passing fix check does not read done")

    def test_c_a_fix_verifier_after_a_merge_of_a_commit_off_main_is_refused(self):
        # Control: a clean merge of main on the fixed head is accepted. The case differs in its second parent alone, feat, a branch that main does
        # not hold. The scope checks: git's merge of the fixed head and feat is clean, so only the base check can refuse the case.
        fx = self.real_commits()
        rc, out, err = self.fix_from_fixed_head(self.real_fixed_host(fx, fx.clean), fixed=fx.fixed, live=fx.clean)
        self.assertEqual(rc, 0, "control: a fix verifier after a clean merge of main was refused:\n" + out + err)
        self.assertFalse(self.is_ancestor(fx.feat, "origin/main"), "fixture: feat is on main, so the base check does not refuse the case")
        r = subprocess.run(["git", "merge-tree", "--write-tree", fx.fixed, fx.feat], cwd=self.co, capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.split()[:1]), (0, [fx.trees[fx.stacked]]), "fixture: git's merge of the fixed head and feat is not clean")
        rc, out, err = self.fix_from_fixed_head(self.real_fixed_host(fx, fx.stacked), fixed=fx.fixed, live=fx.stacked)
        self.assertEqual(rc, 2, "a fix verifier after a merge of a commit off main was not refused:\n" + out + err)
        self.assertNotIn(tm.REVIEW_MARKER, out, "a refused fix verifier still printed a record")
        self.assertNotIn("Traceback", err)
        self.assertNotIn("is unknown", err, "the refusal is a failed read, not the base check")

    def test_d_a_fix_verifier_after_a_merge_of_main_whose_first_parent_is_a_plain_commit_on_the_fixed_head_is_accepted(self):
        # Control: a clean merge of main two merges past the fixed head is accepted, since the fixed head is an ancestor of it.
        # The case differs in its first parent alone: a plain commit on the fixed head that changes a file. The fixed head is still an ancestor
        # of the live head, so the fix check starts there and is accepted.
        fx = self.real_commits()
        rc, out, err = self.fix_from_fixed_head(self.real_fixed_host(fx, fx.clean2), fixed=fx.fixed, live=fx.clean2)
        self.assertEqual(rc, 0, "control: a fix verifier after two clean merges of main was refused:\n" + out + err)
        self.assertEqual(fx.parents[fx.after_plain], [fx.plain, fx.main], "fixture: the merge is not a merge of the plain commit and main")
        self.assertNotEqual(fx.trees[fx.plain], fx.trees[fx.fixed], "fixture: the plain commit changes no file, so the case tests nothing")
        rc, out, err = self.fix_from_fixed_head(self.real_fixed_host(fx, fx.after_plain), fixed=fx.fixed, live=fx.after_plain)
        self.assertEqual(rc, 0, "a fix verifier after a merge of main whose first parent is a plain commit on the fixed head was refused:\n" + out + err)
        body = tm.posted_body(self, out)
        self.assertEqual(tm.parse_text(self, body)["head"], fx.after_plain, "the printed record names the wrong head")
        self.assertEqual(tm.parse_text(self, body)["fix"], (fx.fixed, *tm.REVIEW_FIX_PASS[1:]), "the printed record does not name the fix check from fx.fixed")

    def test_e_a_fix_verifier_after_a_merge_of_main_is_refused_when_the_newest_fix_verifier_failed(self):
        # Control: the same conflicted merge after a PASS fix verifier is accepted. The case differs in the newest fix verifier's FAIL alone. That
        # record reads open, so the prior-done gate refuses the fix verifier before the merge's parents are read.
        fx = self.real_commits()
        rc, out, err = self.fix_from_fixed_head(self.real_fixed_host(fx, fx.conflicted), fixed=fx.fixed, live=fx.conflicted)
        self.assertEqual(rc, 0, "control: a fix verifier on a conflicted merge of main after a PASS fix verifier was refused:\n" + out + err)
        host = self.real_fixed_host(fx, fx.conflicted, verdict="FAIL")
        self.assertEqual(tm.record_state(self, host.comments[0]["body"], head=fx.fixed), "open", "fixture: the newest record with a FAIL fix verifier does not read open")
        self.assertEqual(fx.parents[fx.conflicted], [fx.fixed, fx.main3], "fixture: the conflicted merge is not a merge of the fixed head and main3")
        rc, out, err = self.fix_from_fixed_head(host, fixed=fx.fixed, live=fx.conflicted)
        self.assertEqual(rc, 2, "a fix verifier after a merge of main was accepted though the newest record's fix verifier is FAIL:\n" + out + err)
        self.assertNotIn(tm.REVIEW_MARKER, out, "a refused fix verifier still printed a record")
        self.assertNotIn("Traceback", err)

    def test_f_a_merge_fix_verifier_posted_over_a_failed_round_reads_the_pr_as_done(self):
        # the posted round failed, so only its fix check PASS makes the pull request done: no fresh full review is owed
        # The merge is git's own conflict, resolved by hand, as in (a).
        fx = self.real_commits()
        earlier = self.newest_record(rounds=self.FAIL_ROUND, head=fx.fixed, pre=fx.pre)
        host = self.fixed_host(fx.parents[fx.conflicted], fx.on_main, rounds=self.FAIL_ROUND, live=fx.conflicted, head=fx.fixed, pre=fx.pre,
                               trees=fx.trees)
        rc, out, err = self.fix_from_fixed_head(host, round_value=self.FAIL_ROUND_VALUE, fixed=fx.fixed, live=fx.conflicted)
        self.assertEqual(rc, 0, "a fix check after a merge of main was refused over a failed round:\n" + out + err)
        body = tm.posted_body(self, out)
        self.assertEqual(tm.parse_text(self, body)["fix"], (fx.fixed, *tm.REVIEW_FIX_PASS[1:]), "the printed record lacks the passed fix check")
        self.assert_listed_done(earlier, body, why="round 1 is FAIL, and the fix verifier passed", live=fx.conflicted)

    def test_g_a_conflicted_merge_of_main_after_a_clean_merge_takes_a_fix_verifier_on_the_reviewed_head(self):
        # A record survives a clean merge of main. A conflicted merge of main after the review takes one more fix check.
        # The merges after the reviewed head F are M1, a clean merge of main, and M2, a merge of main on M1 that conflicts and is resolved
        # by hand. The fix check names F, so the fix diff is F..M2.
        fx = self.real_commits()
        m2 = self.git_commit(fx.clean, {"a.txt": "resolved\n", "c.txt": "c\n"}, fx.main3)
        self.facts(fx, [m2])
        self.assertEqual(fx.parents[m2], [fx.clean, fx.main3], "the fixture's head is not a merge of the clean merge and main3")
        r = subprocess.run(["git", "merge-tree", "--write-tree", fx.clean, fx.main3], cwd=self.co, capture_output=True, text=True)
        self.assertEqual(r.returncode, 1, "fixture: the clean merge and main3 do not conflict in git:\n" + r.stdout + r.stderr)
        host = self.record_host(self.newest_record(head=fx.fixed, pre=fx.pre), head=m2, commits=fx.parents, trees=fx.trees, compares=fx.on_main)
        rc, out, err = self.fix_from_fixed_head(host, fixed=fx.fixed, live=m2)
        self.assertEqual(rc, 0, "a fix check on a conflicted merge of main after a clean merge of main was refused:\n" + out + err)
        body = tm.posted_body(self, out)
        self.assertEqual(tm.parse_text(self, body)["head"], m2, "the printed record names the wrong head")
        self.assertEqual(tm.parse_text(self, body)["fix"], (fx.fixed, *tm.REVIEW_FIX_PASS[1:]), "the printed record lacks the fix check")

    def test_h_a_conflicted_merge_of_main_after_a_plain_commit_on_the_reviewed_head_is_accepted(self):
        # The fix verifier starts at fx.fixed, the reviewed head. It is an ancestor of the live head through the plain commit. The hand resolution keeps every
        # path git's merge keeps, so the conflict is the only edit: a.txt.
        fx = self.real_commits()
        m3 = self.git_commit(fx.plain, {"a.txt": "resolved\n", "b.txt": "b\n", "c.txt": "c\n"}, fx.main3)
        self.facts(fx, [m3])
        self.assertEqual(fx.parents[fx.plain], [fx.fixed], "fixture: the plain commit is not on the reviewed head")
        r = subprocess.run(["git", "merge-tree", "--write-tree", fx.plain, fx.main3], cwd=self.co, capture_output=True, text=True)
        self.assertEqual(r.returncode, 1, "fixture: the plain commit and main3 do not conflict in git:\n" + r.stdout + r.stderr)
        edits = tm.sh(self.co, "git", "diff-tree", "-r", "--name-only", r.stdout.split()[0], fx.trees[m3]).split()
        self.assertEqual(sorted(set(edits) - {"a.txt"}), [], "fixture: the hand resolution edits a path outside git's conflict")
        host = self.record_host(self.newest_record(head=fx.fixed, pre=fx.pre), head=m3, commits=fx.parents, trees=fx.trees, compares=fx.on_main)
        rc, out, err = self.fix_from_fixed_head(host, fixed=fx.fixed, live=m3)
        self.assertEqual(rc, 0, "a fix check after a plain commit on the reviewed head and a conflicted merge of main was refused:\n" + out + err)
        body = tm.posted_body(self, out)
        self.assertEqual(tm.parse_text(self, body)["head"], m3, "the printed record names the wrong head")
        self.assertEqual(tm.parse_text(self, body)["fix"], (fx.fixed, *tm.REVIEW_FIX_PASS[1:]), "the printed record lacks the fix check from the reviewed head")

    def lane_commits(self, fx):
        """Add a lane branch and two merges of it into the fixed head to fx, shaped as a lane's merge into this branch is. `lane` adds a.txt and
        b.txt off seed, so git's merge with fixed conflicts on a.txt alone and merges b.txt cleanly. `lane_merge` resolves a.txt by hand and edits
        nothing else. `lane_edited` adds x.txt, which git's merge does not hold. The lane is pushed as feat8, as a pull request head is in origin.
        -> fx, with lane, lane_merge and lane_edited added, and their parents and trees read from git."""
        lane = self.git_commit(fx.seed, {"a.txt": "lane\n", "b.txt": "lane-b\n"})
        tm.sh(self.co, "git", "push", "-q", "origin", f"{lane}:refs/heads/feat8")
        tm.sh(self.co, "git", "fetch", "-q", "origin")
        lane_merge = self.git_commit(fx.fixed, {"a.txt": "resolved\n", "b.txt": "lane-b\n"}, lane)
        lane_edited = self.git_commit(fx.fixed, {"a.txt": "resolved\n", "b.txt": "lane-b\n", "x.txt": "x\n"}, lane)
        self.facts(fx, [lane, lane_merge, lane_edited])
        fx.lane, fx.lane_merge, fx.lane_edited = lane, lane_merge, lane_edited
        return fx

    def lane_host(self, fx, live, lane_pr=True, verdict="PASS", pr8_head=None, pulls_error=None):
        """The pull request at `live`, with the newest record (head fx.fixed, fix from fx.pre) and the commits, trees and compares of fx. With
        `lane_pr`, another open pull request, 8, has fx.lane as its head, or `pr8_head` when given, as a lane's draft pull request does (decision
        draft-until-reviewed). `pulls_error` fails the open pull request list read."""
        pulls = [tm.batch_pull(7, live)]
        if lane_pr:
            pulls.append(tm.batch_pull(8, pr8_head or fx.lane, draft=True, head_ref="feat8"))
        return tm.PullsHost(pulls, {}, comments=[self.newest_record(verdict, head=fx.fixed, pre=fx.pre)], commits=fx.parents, trees=fx.trees,
                         compares=fx.on_main, pulls_error=pulls_error)

    def test_i_a_fix_verifier_after_a_conflicted_merge_of_an_open_pr_head_is_accepted_and_reads_done(self):
        # A lane's conflicting merge of another open pull request's head into this branch. The second parent is not on main, so the base check
        # alone refuses it. The conflict is resolved by hand at a.txt, as a conflicting merge of main is, so the tree rule passes it.
        fx = self.lane_commits(self.real_commits())
        self.assertEqual(merge.conflicting_files(self.co, fx.fixed, fx.lane), ("conflict", ["a.txt"]), "fixture: fixed and the lane do not conflict on a.txt alone")
        self.assertEqual(fx.parents[fx.lane_merge], [fx.fixed, fx.lane], "fixture: the lane merge is not a merge of the fixed head and the lane")
        self.assertFalse(self.is_ancestor(fx.lane, "origin/main"), "fixture: the lane is on origin's main, so the base check accepts the case")
        host = self.lane_host(fx, fx.lane_merge)
        self.assertIn(fx.lane, [d["head"]["sha"] for d in host.pulls if d["number"] == 8], "fixture: pull request 8 does not have the lane as its head")
        rc, out, err = self.fix_from_fixed_head(host, fixed=fx.fixed, live=fx.lane_merge)
        self.assertEqual(rc, 0, "a fix verifier after a conflicted merge of an open pull request's head was refused:\n" + out + err)
        body = tm.posted_body(self, out)
        self.assertEqual(tm.parse_text(self, body)["head"], fx.lane_merge, "the printed record names the wrong head")
        self.assertEqual(tm.parse_text(self, body)["fix"], (fx.fixed, *tm.REVIEW_FIX_PASS[1:]), "the printed record lacks the fix check")
        self.assertEqual(tm.record_state(self, body, head=fx.lane_merge), "done", "the record printed after the lane merge's fix check does not read done")

    def test_j_a_fix_verifier_on_a_lane_merge_with_an_edit_outside_its_conflict_is_refused(self):
        # The lane merge of case i, with x.txt added, which git's merge does not hold. Pull request 8 is open in both cases, so only the tree rule
        # can refuse this one, as it refuses a conflicting merge of main with an extra edit.
        fx = self.lane_commits(self.real_commits())
        r = subprocess.run(["git", "merge-tree", "--write-tree", fx.fixed, fx.lane], cwd=self.co, capture_output=True, text=True)
        self.assertEqual(r.returncode, 1, "fixture: fixed and the lane do not conflict in git:\n" + r.stdout + r.stderr)
        self.assertEqual(fx.parents[fx.lane_edited], [fx.fixed, fx.lane], "fixture: the edited lane merge is not a merge of the fixed head and the lane")
        edits = tm.sh(self.co, "git", "diff-tree", "-r", "--name-only", r.stdout.split()[0], fx.trees[fx.lane_edited]).split()
        self.assertEqual(sorted(edits), ["a.txt", "x.txt"], "fixture: the edited lane merge does not add one file outside git's conflict")
        host = self.lane_host(fx, fx.lane_edited)
        rc, out, err = self.fix_from_fixed_head(host, fixed=fx.fixed, live=fx.lane_edited)
        self.assertIn(("pulls", {"state": "open"}), host.list_calls, "the open pull request list was not read, so the refusal may be the base check's")
        self.assertEqual(rc, 2, "a fix verifier on a lane merge with an edit outside its conflict was accepted:\n" + out + err)
        self.assertNotIn(tm.REVIEW_MARKER, out, "a refused fix verifier still printed a record")
        self.assertNotIn("Traceback", err)

    def test_k_a_fix_verifier_after_a_conflicted_merge_of_a_commit_no_open_pr_heads_is_refused(self):
        # Control: the lane merge of case i, with no pull request at the lane's head. The only difference from case i is the open list, so the
        # refusal is the one the base check made before the change.
        fx = self.lane_commits(self.real_commits())
        host = self.lane_host(fx, fx.lane_merge, lane_pr=False)
        self.assertNotIn(fx.lane, [d["head"]["sha"] for d in host.pulls], "fixture: the lane is an open pull request's head, so the case tests nothing")
        self.assertFalse(self.is_ancestor(fx.fixed, fx.lane), "fixture: the lane descends from the reviewed head, so the descent read accepts the case and it tests nothing")
        self.assertFalse(self.is_ancestor(fx.lane, "origin/main"), "fixture: the lane is on origin's main, so the base check accepts the case")
        rc, out, err = self.fix_from_fixed_head(host, fixed=fx.fixed, live=fx.lane_merge)
        self.assertEqual(rc, 2, "a fix verifier after a conflicted merge of a commit that no open pull request heads was accepted:\n" + out + err)
        self.assertNotIn(tm.REVIEW_MARKER, out, "a refused fix verifier still printed a record")
        self.assertNotIn("Traceback", err)

    def test_l_a_fix_verifier_after_a_lane_merge_is_refused_when_the_newest_fix_verifier_failed(self):
        # The lane merge of case i after a newest record whose fix verifier FAILed. The open record refuses the fix verifier before the merge's
        # parents are read, so an open pull request at the lane's head does not admit it.
        fx = self.lane_commits(self.real_commits())
        host = self.lane_host(fx, fx.lane_merge, verdict="FAIL")
        self.assertIn(fx.lane, [d["head"]["sha"] for d in host.pulls if d["number"] == 8], "fixture: pull request 8 does not have the lane as its head")
        self.assertEqual(tm.record_state(self, host.comments[0]["body"], head=fx.fixed), "open", "fixture: the newest record with a FAIL fix verifier does not read open")
        rc, out, err = self.fix_from_fixed_head(host, fixed=fx.fixed, live=fx.lane_merge)
        self.assertEqual(rc, 2, "a fix verifier after a lane merge was accepted though the newest record's fix verifier is FAIL:\n" + out + err)
        self.assertNotIn(tm.REVIEW_MARKER, out, "a refused fix verifier still printed a record")
        self.assertNotIn("Traceback", err)

    def test_m_a_fix_verifier_after_a_lane_merge_with_this_prs_own_number_at_the_second_parent_is_refused(self):
        # The lane merge of case i, and the open list also holds this pull request, number 7, at the lane, which is the second parent. The head read
        # names the merge, so only the own-number clause tells this row from another pull request's head. GitHub gives one row to a number, so the
        # two reads must disagree for this state to come up. The base check refuses the merge too, so the open list read is asserted first.
        fx = self.lane_commits(self.real_commits())
        host = self.lane_host(fx, fx.lane_merge, lane_pr=False)
        host.pulls.append(tm.batch_pull(7, fx.lane))
        self.assertEqual(fx.parents[fx.lane_merge], [fx.fixed, fx.lane], "fixture: the lane merge is not a merge of the fixed head and the lane")
        self.assertEqual([d["head"]["sha"] for d in host.pulls if d["number"] == 7], [fx.lane_merge, fx.lane],
                         "fixture: the open list does not hold pull request 7 at the merge and at its second parent")
        rc, out, err = self.fix_from_fixed_head(host, fixed=fx.fixed, live=fx.lane_merge)
        self.assertIn(("pulls", {"state": "open"}), host.list_calls, "the open pull request list was not read, so the refusal may be the base check's")
        self.assertEqual(rc, 2, "a fix verifier whose second parent is this pull request's own head was accepted:\n" + out + err)
        self.assertNotIn(tm.REVIEW_MARKER, out, "a refused fix verifier still printed a record")
        self.assertNotIn("Traceback", err)

    def test_n_a_fix_verifier_after_a_lane_merge_is_refused_when_the_lane_is_an_older_head_of_an_open_pull_request(self):
        # The lane merge of case i, where pull request 8 has moved on: its current head is lane_edited, and the lane is its older head. Drafts count,
        # an older head does not (owner, q3-a). The base check refuses the lane too, so the open list read is asserted first.
        fx = self.lane_commits(self.real_commits())
        host = self.lane_host(fx, fx.lane_merge, pr8_head=fx.lane_edited)
        self.assertEqual(fx.parents[fx.lane_merge], [fx.fixed, fx.lane], "fixture: the lane merge is not a merge of the fixed head and the lane")
        self.assertEqual([d["head"]["sha"] for d in host.pulls if d["number"] == 8], [fx.lane_edited],
                         "fixture: pull request 8 is not open at lane_edited, so the lane is not an older head of it")
        self.assertFalse(self.is_ancestor(fx.lane, "origin/main"), "fixture: the lane is on origin's main, so the base check accepts the case")
        rc, out, err = self.fix_from_fixed_head(host, fixed=fx.fixed, live=fx.lane_merge)
        self.assertIn(("pulls", {"state": "open"}), host.list_calls, "the open pull request list was not read, so the refusal may be the base check's")
        self.assertEqual(rc, 2, "a fix verifier after a lane merge of an older head of an open pull request was accepted:\n" + out + err)
        self.assertNotIn(tm.REVIEW_MARKER, out, "a refused fix verifier still printed a record")
        self.assertNotIn("Traceback", err)

    def test_o_a_fix_verifier_after_a_lane_merge_is_refused_when_the_open_pull_list_cannot_be_read(self):
        # The lane merge of case i, where the open pull request list fails. The fix check cannot tell whether the second parent is another open pull
        # request's head, so it refuses, and the failed read is what it names. A refusal by the base check would print no such text.
        fx = self.lane_commits(self.real_commits())
        host = self.lane_host(fx, fx.lane_merge, pulls_error="gh: the open pull requests could not be read (test)")
        self.assertEqual(fx.parents[fx.lane_merge], [fx.fixed, fx.lane], "fixture: the lane merge is not a merge of the fixed head and the lane")
        rc, out, err = self.fix_from_fixed_head(host, fixed=fx.fixed, live=fx.lane_merge)
        self.assertIn(("pulls", {"state": "open"}), host.list_calls, "the open pull request list was not read for the lane merge")
        self.assertEqual(rc, 1, "a fix verifier after a lane merge whose open pull request list cannot be read was not refused as a failed read:\n" + out + err)
        self.assertIn("the open pull requests could not be read", err, "the refusal does not name the failed open pull request read:\n" + err)
        self.assertNotIn(tm.REVIEW_MARKER, out, "a refused fix verifier still printed a record")
        self.assertNotIn("Traceback", err)

    def branch_cut_from_fixed(self, fx):
        """-> the sha of a merge of the plain commit on the reviewed head and a test branch cut from the reviewed head, as a lane merges its test
        author's branch back. The test branch is fx.test_branch. The merge is git's clean merge of its parents,
        and no pull request heads it: its parents and trees go into fx."""
        test_branch = self.git_commit(fx.fixed, {"t.txt": "t\n"})
        merged = self.git_commit(fx.plain, {"t.txt": "t\n"}, test_branch)
        self.facts(fx, [test_branch, merged])
        fx.test_branch = test_branch
        self.assertEqual(fx.parents[merged], [fx.plain, test_branch], "fixture: the merge is not a merge of the plain commit and the test branch")
        self.assertTrue(self.is_ancestor(fx.fixed, test_branch), "fixture: the test branch is not cut from the reviewed head, so the case tests nothing")
        self.assertFalse(self.is_ancestor(test_branch, "origin/main"), "fixture: the test branch is on main, so the base check accepts the case")
        self.assertEqual(self.git_merged(fx.plain, test_branch), (0, fx.trees[merged]), "fixture: git's merge of the plain commit and the test branch is not the merge's tree")
        return merged

    def test_p_a_fix_verifier_after_a_merge_of_a_branch_cut_from_the_reviewed_head_is_accepted_and_reads_done(self):
        # After a PASS fix check, a merge whose second parent descends from the reviewed head is accepted. The
        # control is the same merge with the test branch as another open pull request's head, which is accepted today. The case has no such pull
        # request, so only the descent read can accept it. The first parent is a plain commit, not the reviewed head, so the descent is read.
        fx = self.real_commits()
        merged = self.branch_cut_from_fixed(fx)
        self.assertNotEqual(fx.parents[merged][0], fx.fixed, "fixture: the first parent is the reviewed head, so the descent is not read")
        rc, out, err = self.fix_from_fixed_head(self.lane_host(fx, merged, pr8_head=fx.test_branch), fixed=fx.fixed, live=merged)
        self.assertEqual(rc, 0, "control: a fix check after the same merge, with the test branch as another open pull request's head, was refused:\n" + out + err)
        rc, out, err = self.fix_from_fixed_head(self.real_fixed_host(fx, merged), fixed=fx.fixed, live=merged)
        self.assertEqual(rc, 0, "a fix check after a merge of a branch cut from the reviewed head was refused:\n" + out + err)
        self.assertNotIn("Traceback", err)
        body = tm.posted_body(self, out)
        self.assertEqual(tm.parse_text(self, body)["head"], merged, "the printed record names the wrong head")
        self.assertEqual(tm.parse_text(self, body)["fix"], (fx.fixed, *tm.REVIEW_FIX_PASS[1:]), "the printed record lacks the fix check")
        self.assertEqual(tm.record_state(self, body, head=merged), "done", "the record printed after the fix check does not read done")

    def test_r_a_fix_verifier_after_a_merge_of_an_unrelated_branch_and_a_test_branch_cut_from_the_reviewed_head_is_refused(self):
        # The first parent is feat, a branch off the seed that does not descend from the reviewed head. The second parent is a test branch cut from
        # the reviewed head, so the merge descends from the head through the second parent alone. The first parent must descend from it too.
        fx = self.real_commits()
        test_branch = self.git_commit(fx.fixed, {"t.txt": "t\n"})
        self.facts(fx, [test_branch])
        self.assertFalse(self.is_ancestor(fx.fixed, fx.feat), "fixture: feat descends from the reviewed head, so the case tests nothing")
        self.assertTrue(self.is_ancestor(fx.fixed, test_branch), "fixture: the test branch is not cut from the reviewed head, so the case tests nothing")
        rc, tree = self.git_merged(fx.feat, test_branch)
        self.assertEqual(rc, 0, "fixture: git's merge of feat and the test branch is not clean")
        merged = self.git_commit(fx.feat, {}, test_branch, tree=tree)
        self.facts(fx, [merged])
        self.assertEqual(fx.parents[merged], [fx.feat, test_branch], "fixture: the merge is not a merge of feat and the test branch")
        rc, out, err = self.fix_from_fixed_head(self.real_fixed_host(fx, merged), fixed=fx.fixed, live=merged)
        self.assertEqual(rc, 2, "a fix check after a merge whose first parent does not descend from the reviewed head was accepted:\n" + out + err)
        self.assertNotIn(tm.REVIEW_MARKER, out, "a refused fix check still printed a record")
        self.assertNotIn("Traceback", err)

    def test_s_a_fix_verifier_after_a_merge_of_an_unrelated_branch_and_the_reviewed_head_itself_is_refused(self):
        # The first parent is feat, which does not descend from the reviewed head. The second parent is the reviewed head itself, so the merge
        # descends from it through the second parent alone. The first parent must descend from it too.
        fx = self.real_commits()
        self.assertFalse(self.is_ancestor(fx.fixed, fx.feat), "fixture: feat descends from the reviewed head, so the case tests nothing")
        rc, tree = self.git_merged(fx.feat, fx.fixed)
        self.assertEqual(rc, 0, "fixture: git's merge of feat and the reviewed head is not clean")
        merged = self.git_commit(fx.feat, {}, fx.fixed, tree=tree)
        self.facts(fx, [merged])
        self.assertEqual(fx.parents[merged], [fx.feat, fx.fixed], "fixture: the merge is not a merge of feat and the reviewed head")
        rc, out, err = self.fix_from_fixed_head(self.real_fixed_host(fx, merged), fixed=fx.fixed, live=merged)
        self.assertEqual(rc, 2, "a fix check after a merge whose first parent does not descend from the reviewed head was accepted:\n" + out + err)
        self.assertNotIn(tm.REVIEW_MARKER, out, "a refused fix check still printed a record")
        self.assertNotIn("Traceback", err)

    def test_q_a_fix_verifier_after_a_merge_of_a_branch_cut_from_the_reviewed_head_is_refused_when_git_cannot_read_the_descent(self):
        # The merge of case p, with git's descent read unknown: merge.ancestor reads None for the reviewed head and the test branch, and every other
        # read is git's own. An unknown descent is no descent, so the fix check is refused and prints no record.
        fx = self.real_commits()
        merged = self.branch_cut_from_fixed(fx)
        real_ancestor = merge.ancestor
        def ancestor_unknown(cwd, tip, base):
            if {tip, base} == {fx.fixed, fx.test_branch}:  # git cannot tell whether the test branch descends from the reviewed head
                return None
            return real_ancestor(cwd, tip, base)
        with unittest.mock.patch.object(merge, "ancestor", ancestor_unknown):
            rc, out, err = self.fix_from_fixed_head(self.real_fixed_host(fx, merged), fixed=fx.fixed, live=merged)
        self.assertEqual(rc, 2, "a fix check whose second parent's descent git cannot read was accepted:\n" + out + err)
        self.assertNotIn(tm.REVIEW_MARKER, out, "a refused fix check still printed a record")
        self.assertNotIn("Traceback", err)

class ReviewFixAfterPriorRecord(tm.ReviewEnv):
    """A fix check on a conflicted merge of main, after an earlier fix check (decision pr-review-record). The
    newest earlier record must read done on its own head: it holds a PASS fix check from sonnet, and its net value is not held. The fix check
    starts at that record's head. The fix check takes a conflicted merge only: a merge with an extra edit is refused. An earlier record that reads open
    or held refuses the fix check. Each refusal runs the same conflicted merge after a sonnet PASS record first, which must be admitted (exit 0)."""

    def prior_text(self, fx, *, verdict="PASS", model=merge.REVIEW_FIX_GUARD_MODEL, net="not owed", rounds=tm.REVIEW_PASS, head=None):
        """The record text of the newest earlier record: its head is `head`, fx.fixed by default, and its fix check starts at fx.pre."""
        return tm.record_text(head=head or fx.fixed, rounds=rounds, net=net, fix=(tm.fix_verifier_line(verdict=verdict, head=fx.pre, model=model),))

    def prior_host(self, fx, prior, head, later=()):
        """The pull request at `head`, whose earlier records are `prior`, then each of `later`, oldest first, with the commits, trees and compares of fx."""
        comments = [tm.review_comment(1, 7, prior), *(tm.review_comment(i, 7, body) for i, body in enumerate(later, start=2))]
        return tm.PullsHost([tm.batch_pull(7, head)], {}, comments=comments, commits=fx.parents, trees=fx.trees, compares=fx.on_main)

    def run_fix_after_prior(self, fx, prior, head, base=None, model=merge.REVIEW_FIX_GUARD_MODEL, flags=tm.REVIEW_FLAGS, later=()):
        """-> (rc, out, err) of --review-record on `head`, with a fix check after the `prior` record and the records of `later` after it. The fix
        check starts at `base`, which defaults to the fixed head. `flags` are the record's own flags (the guard and the round), REVIEW_FLAGS by default."""
        return self.run_args("7", "--review-record", "--head", head, *flags, "--fix-check", f"{base or fx.fixed}:reviewer:{model}:PASS",
                             host=self.prior_host(fx, prior, head, later))

    def chained_head(self, fx, base, name):
        """-> the sha of a commit with one parent, `base`, that adds the file `name`: a head a chain case reviews. facts() records its parents and tree."""
        head = self.git_commit(base, {name: f"{name}\n"})
        self.facts(fx, [head])
        self.assertEqual(fx.parents[head], [base], "fixture: the head is not one commit on its base")
        return head

    def assert_refused_after(self, fx, prior, state):
        """The control, then the scope check (the prior reads `state`), then the refusal (exit 2, no record printed)."""
        rc, out, err = self.run_fix_after_prior(fx, self.prior_text(fx), fx.conflicted)
        self.assertEqual(rc, 0, "control: a fix check on a conflicted merge after a sonnet PASS fix check was refused:\n" + out + err)
        self.assertEqual(tm.record_state(self, prior, head=fx.fixed), state, "the fixture's earlier record does not read " + state + ", so the refusal is not the one under test")
        rc, out, err = self.run_fix_after_prior(fx, prior, fx.conflicted)
        self.assertEqual(rc, 2, f"a fix check after an earlier record that reads {state} was accepted:\n" + out + err)
        self.assertNotIn(tm.REVIEW_MARKER, out, "a refused fix check still printed a record")

    def test_an_opus_pass_prior_refuses_the_fix_verifier(self):
        fx = self.real_commits()
        self.assert_refused_after(fx, self.prior_text(fx, model="opus"), "open")

    def test_a_net_negative_pass_prior_refuses_the_fix_verifier(self):
        fx = self.real_commits()
        self.assert_refused_after(fx, self.prior_text(fx, net="negative"), "open")

    def test_an_owner_accepted_negative_prior_is_no_fix_base(self):
        # the owner's line is no line of the form, so this prior parses to None and reads bad: no fix check starts from it
        fx = self.real_commits()
        rc, out, err = self.run_fix_after_prior(fx, self.prior_text(fx), fx.conflicted)  # control: a sonnet PASS prior takes the fix check
        self.assertEqual(rc, 0, "control: a fix check after a sonnet PASS prior was refused:\n" + out + err)
        accepted = tm.record_text(head=fx.fixed, rounds=tm.REVIEW_PASS, net="negative",
                               fix=(tm.fix_verifier_line(verdict="PASS", head=fx.pre), f"Owner accepted: own-7-a, {tm.ACCEPT_AT}"))
        self.assertIsNone(tm.review_fn(self, "parse_review")(accepted), "the owner's line is read as a lift: parse_review reads the prior record")
        rc, out, err = self.run_fix_after_prior(fx, accepted, fx.conflicted)
        self.assertEqual(rc, 2, "a fix check after an earlier record that reads bad was accepted:\n" + out + err)
        self.assertNotIn(tm.REVIEW_MARKER, out, "a refused fix check still printed a record")

    def test_a_design_reviewer_fail_on_the_prior_refuses_the_fix_verifier(self):
        fx = self.real_commits()
        self.assert_refused_after(fx, self.prior_text(fx, rounds=("Round 1: reviewer, sonnet, PASS", "Round 1: design-reviewer, opus, FAIL")), "open")

    def test_a_fix_verifier_on_a_merge_with_an_extra_edit_after_a_pass_prior_is_refused(self):
        # the fix check takes a conflicted merge only (decision pr-review-record): a merge that is neither clean nor conflicted keeps today's rules
        fx = self.real_commits()
        rc, out, err = self.run_fix_after_prior(fx, self.prior_text(fx), fx.conflicted)
        self.assertEqual(rc, 0, "control: a fix check on a conflicted merge after a sonnet PASS fix check was refused:\n" + out + err)
        self.assertEqual(tm.record_state(self, self.prior_text(fx), head=fx.fixed), "done", "the fixture's sonnet PASS record does not read done, so the refusal below is not the one under test")
        rc, out, err = self.run_fix_after_prior(fx, self.prior_text(fx), fx.edited)
        self.assertEqual(rc, 2, "a fix check on a merge with an extra edit, after a sonnet PASS fix check, was accepted:\n" + out + err)
        self.assertNotIn(tm.REVIEW_MARKER, out, "a refused fix check still printed a record")

    def test_a_fix_verifier_on_a_conflicted_merge_with_an_edit_outside_its_conflict_is_refused(self):
        # Control: the conflicted merge, which resolves a.txt by hand and edits nothing else, is accepted. The case also edits p.txt, a file that
        # git merges without a conflict. The scope check: the conflicted files stay a.txt alone, so only the extra edit can refuse the case.
        fx = self.real_commits()
        prior = self.prior_text(fx)
        rc, out, err = self.run_fix_after_prior(fx, prior, fx.conflicted)
        self.assertEqual(rc, 0, "control: a fix verifier on a conflicted merge after a sonnet PASS fix verifier was refused:\n" + out + err)
        edited = self.git_commit(fx.fixed, {"a.txt": "resolved\n", "b.txt": "b\n", "c.txt": "c\n", "p.txt": "edited\n"}, fx.main3)
        self.facts(fx, [edited])
        self.assertEqual(merge.conflicting_files(self.co, fx.fixed, fx.main3), ("conflict", ["a.txt"]), "fixture: fixed and main3 do not conflict on a.txt alone")
        self.assertEqual(fx.parents[edited], [fx.fixed, fx.main3], "fixture: the edited merge is not a merge of the fixed head and main3")
        rc, out, err = self.run_fix_after_prior(fx, prior, edited)
        self.assertEqual(rc, 2, "a fix verifier on a conflicted merge with an edit outside its conflict, after a sonnet PASS fix verifier, was accepted:\n" + out + err)
        self.assertNotIn(tm.REVIEW_MARKER, out, "a refused fix verifier still printed a record")
        self.assertNotIn("Traceback", err)

    def test_a_fix_verifier_chained_from_a_head_that_descends_from_the_reviewed_head_is_accepted(self):
        # The newest earlier record reads done: a sonnet PASS fix check from `pre`, on `fixed`. The head is two plain commits on `fixed`, so it descends
        # from the reviewed head (git merge-base --is-ancestor). The fix check starts at `fixed`, the record's own Head, and the record is accepted. It
        # names the delta fixed..head: the fix check's start and the record's head.
        fx = self.real_commits()
        prior = self.prior_text(fx)
        self.assertEqual(tm.record_state(self, prior, head=fx.fixed), "done", "fixture: the newest earlier record does not read done, so the case tests nothing")
        head = self.chained_head(fx, self.chained_head(fx, fx.fixed, "chain1.txt"), "chain2.txt")
        self.assertTrue(self.is_ancestor(fx.fixed, head), "fixture: the head does not descend from the reviewed head, so the case tests nothing")
        rc, out, err = self.run_fix_after_prior(fx, prior, head, base=fx.fixed)
        self.assertEqual(rc, 0, "a fix check chained from a head that descends from the reviewed head, after a sonnet PASS fix check, was refused:\n" + out + err)
        self.assertNotIn("Traceback", err)
        rec = tm.parse_text(self, tm.posted_body(self, out))
        self.assertEqual((rec["head"], rec["fix"]), (head, (fx.fixed, "reviewer", merge.REVIEW_FIX_GUARD_MODEL, "PASS")),
                         "the printed record does not name the delta fixed..head: its fix check start and its head")

    def test_a_fix_verifier_started_at_a_plain_commit_above_the_reviewed_head_is_refused(self):
        # The head is one plain commit on `plain`, so it descends from `plain` and from the reviewed head. Control: the fix check started at the
        # reviewed head is accepted. `plain` is the Head of no record, so a start there is refused although the head descends from it, with the start refusal's text.
        fx = self.real_commits()
        prior = self.prior_text(fx)
        head = self.chained_head(fx, fx.plain, "chain.txt")
        self.assertTrue(self.is_ancestor(fx.plain, head), "fixture: the head does not descend from plain, so the case tests nothing")
        rc, out, err = self.run_fix_after_prior(fx, prior, head, base=fx.fixed)
        self.assertEqual(rc, 0, "control: a fix check started at the reviewed head was refused:\n" + out + err)
        rc, out, err = self.run_fix_after_prior(fx, prior, head, base=fx.plain)
        self.assertEqual(rc, 2, "a fix check started at plain, a commit above the reviewed head, was accepted:\n" + out + err)
        self.assertIn("the reviewed head must be the Head of", err, "the refusal is not the start refusal:\n" + err)
        self.assertNotIn(tm.REVIEW_MARKER, out, "a refused fix check still printed a record")
        self.assertNotIn("Traceback", err)

    def test_a_plain_head_off_main_with_a_fix_verifier_started_at_the_reviewed_head_is_refused(self):
        # Control: a plain commit on the reviewed head, with the fix check started there, is accepted. The refused head is one commit on main, which
        # holds no commit of `fixed`. The start is the record's own Head, so only the ancestry of the head refuses the case.
        fx = self.real_commits()
        prior = self.prior_text(fx)
        rc, out, err = self.run_fix_after_prior(fx, prior, self.chained_head(fx, fx.fixed, "own.txt"), base=fx.fixed)
        self.assertEqual(rc, 0, "control: a fix check from the newest record's own head was refused:\n" + out + err)
        head = self.chained_head(fx, fx.main, "outside.txt")
        self.assertFalse(self.is_ancestor(fx.fixed, head), "fixture: the head off main holds the reviewed head, so the case tests nothing")
        rc, out, err = self.run_fix_after_prior(fx, prior, head, base=fx.fixed)
        self.assertEqual(rc, 2, "a plain head off main, with the fix check started at the reviewed head, was accepted:\n" + out + err)
        self.assertNotIn(tm.REVIEW_MARKER, out, "a refused fix check still printed a record")
        self.assertNotIn("Traceback", err)

    def test_a_fix_verifier_from_a_base_that_does_not_descend_from_the_reviewed_head_is_refused(self):
        # Control: the same chain from the newest record's own head is accepted. The refused bases are `main`, which is no descendant of `fixed`, and
        # `pre`, an ancestor of it: a check that read ancestry the wrong way round would take `pre`.
        fx = self.real_commits()
        prior = self.prior_text(fx)
        own = self.chained_head(fx, fx.fixed, "own.txt")
        rc, out, err = self.run_fix_after_prior(fx, prior, own, base=fx.fixed)
        self.assertEqual(rc, 0, "control: a fix check from the newest record's own head was refused:\n" + out + err)
        for label, base in (("a commit off main", fx.main), ("an ancestor of the reviewed head", fx.pre)):
            with self.subTest(base=label):
                self.assertFalse(self.is_ancestor(fx.fixed, base), f"fixture: {label} descends from the reviewed head, so the case tests nothing")
                head = self.chained_head(fx, base, "outside.txt")
                rc, out, err = self.run_fix_after_prior(fx, prior, head, base=base)
                self.assertEqual(rc, 2, f"a fix check from {label} was accepted:\n" + out + err)
                self.assertNotIn(tm.REVIEW_MARKER, out, "a refused fix check still printed a record")
                self.assertNotIn("Traceback", err)

    def test_a_fix_verifier_after_a_failed_fix_verifier_is_refused_from_the_reviewed_head_and_from_a_descendant(self):
        # Control: after a sonnet PASS fix check, a fix check from the record's own head is accepted. After a FAIL fix check it is refused from that
        # head (the rule the earlier cases keep) and from `plain`, a descendant of it, which the chain rule must not admit.
        fx = self.real_commits()
        failed = self.prior_text(fx, verdict="FAIL")
        self.assertEqual(tm.record_state(self, failed, head=fx.fixed), "open", "fixture: the record with the FAIL fix check does not read open, so the case tests nothing")
        own = self.chained_head(fx, fx.fixed, "own.txt")
        rc, out, err = self.run_fix_after_prior(fx, self.prior_text(fx), own, base=fx.fixed)
        self.assertEqual(rc, 0, "control: a fix check from the record's own head after a sonnet PASS fix check was refused:\n" + out + err)
        for label, base in (("the reviewed head", fx.fixed), ("a descendant of the reviewed head", fx.plain)):
            with self.subTest(base=label):
                head = self.chained_head(fx, base, "after-fail.txt")
                rc, out, err = self.run_fix_after_prior(fx, failed, head, base=base)
                self.assertEqual(rc, 2, f"a fix check from {label}, after a FAILED fix check, was accepted:\n" + out + err)
                self.assertNotIn(tm.REVIEW_MARKER, out, "a refused fix check still printed a record")
                self.assertNotIn("Traceback", err)

    def test_a_haiku_fix_verifier_is_refused_from_the_reviewed_head_and_from_a_descendant(self):
        # Control: a sonnet fix check from the record's own head is accepted. A haiku fix check is refused at the flag, before any read, from that head
        # and from `plain`, a descendant of it. The refusal names sonnet either way.
        fx = self.real_commits()
        prior = self.prior_text(fx)
        own = self.chained_head(fx, fx.fixed, "own.txt")
        rc, out, err = self.run_fix_after_prior(fx, prior, own, base=fx.fixed)
        self.assertEqual(rc, 0, "control: a sonnet fix check from the record's own head was refused:\n" + out + err)
        for label, base in (("the reviewed head", fx.fixed), ("a descendant of the reviewed head", fx.plain)):
            with self.subTest(base=label):
                head = self.chained_head(fx, base, "haiku.txt")
                rc, out, err = self.run_fix_after_prior(fx, prior, head, base=base, model="haiku")
                self.assertEqual(rc, 2, f"a haiku fix check from {label} was not refused:\n" + out + err)
                self.assertNotIn(tm.REVIEW_MARKER, out, "a refused haiku fix check still printed a record")
                self.assertIn("sonnet", err, "the refusal of a haiku fix check does not name sonnet:\n" + err)

    def test_a_record_that_restarts_the_review_with_no_fix_verifier_is_refused_on_a_descendant_head(self):
        # The restart refusal (same or fewer rounds than an earlier record, and no fix verifier) holds on a head that descends from the reviewed head, as
        # on any other head. The refusal names the restart, so a refusal for another cause cannot pass for it.
        fx = self.real_commits()
        head = self.chained_head(fx, fx.plain, "restart.txt")
        cases = (("the same top round", tm.REVIEW_PASS), ("a lower top round", ("Round 1: reviewer, sonnet, FAIL", "Round 2: reviewer, sonnet, PASS")))
        for label, rounds in cases:
            with self.subTest(case=label):
                prior = self.prior_text(fx, rounds=rounds)
                rc, out, err = self.run_args("7", "--review-record", "--head", head, *tm.REVIEW_FLAGS, host=self.prior_host(fx, prior, head))
                self.assertEqual(rc, 2, f"a record with {label} and no fix check was accepted:\n" + out + err)
                self.assertIn("restarts the review", err, "the refusal is not the restart refusal:\n" + err)
                self.assertNotIn(tm.REVIEW_MARKER, out, "a refused record still printed a record")

    # Start-head cases. The fix verifier starts at the newest record's Head. A merge whose first parent is a lane commit, or a lane chain longer than
    # the walk, is accepted when git reads that Head as an ancestor of the head. The other cases are controls: old and new code agree on them.
    # The empty state (zero lane commits) is test (a) of ReviewFixAfterMainMerge.

    INCIDENT_FLAGS = ("--round", "1:reviewer:sonnet:PASS")  # a guard change whose one round passes

    def round_fix_after(self, fx, prior, head, start=None):
        """--review-record of `head` as a guard change whose round passes, with the fix verifier from `start` (fx.fixed by default). -> (rc, out, err)."""
        return self.run_fix_after_prior(fx, prior, head, base=start, flags=self.INCIDENT_FLAGS)

    def assert_refused_start(self, rc, out, err, why):
        """The refusal of a fix verifier: exit 2, no record printed, no traceback."""
        self.assertEqual(rc, 2, f"{why}:\n" + out + err)
        self.assertNotIn(tm.REVIEW_MARKER, out, "a refused fix verifier still printed a record")
        self.assertNotIn("Traceback", err)

    def test_a_fix_verifier_from_the_newest_head_over_a_lane_commit_on_a_merge_of_main_is_accepted(self):
        # The newest record passes and holds a passing fix verifier. The live head is a merge of main whose first parent is a lane commit after that
        # Head, so the fix verifier's diff covers the lane commit and the merge.
        fx = self.real_commits()
        prior = self.prior_text(fx)
        self.assertEqual(tm.record_state(self, prior, head=fx.fixed), "done", "fixture: the newest record does not read done, so the case tests nothing")
        self.assertEqual(fx.parents[fx.plain], [fx.fixed], "fixture: the lane commit is not one commit on the reviewed head")
        self.assertEqual(fx.parents[fx.after_plain], [fx.plain, fx.main], "fixture: the merge is not a merge of the lane commit and main")
        self.assertTrue(self.is_ancestor(fx.fixed, fx.after_plain), "fixture: the reviewed head is not an ancestor of the merge")
        rc, out, err = self.round_fix_after(fx, prior, fx.after_plain)
        self.assertEqual(rc, 0, "a fix verifier from the newest reviewed head was refused on a merge of main whose first parent is a lane commit after it:\n" + out + err)
        self.assertNotIn("Traceback", err)
        body = tm.parse_text(self, tm.posted_body(self, out))
        self.assertEqual(body["head"], fx.after_plain, "the printed record names the wrong head")
        self.assertEqual(body["fix"], (fx.fixed, "reviewer", merge.REVIEW_FIX_GUARD_MODEL, "PASS"), "the printed record lacks the fix verifier from the reviewed head")

    def test_a_fix_verifier_over_a_lane_chain_longer_than_the_merge_walk_is_accepted(self):
        # Full size: the lane chain holds one commit more than clean_merges_after walks. A read bounded by that walk cannot reach the reviewed head,
        # and git's ancestry does, so the fix verifier is accepted.
        fx = self.real_commits()
        prior = self.prior_text(fx)
        tip = fx.fixed
        for i in range(merge.REVIEW_MERGE_WALK + 1):
            tip = self.chained_head(fx, tip, f"lane{i}.txt")
        merged = self.git_commit(tip, {"b.txt": "b\n"}, fx.main)
        self.facts(fx, [merged])
        self.assertEqual(fx.parents[merged], [tip, fx.main], "fixture: the merge is not a merge of the lane chain and main")
        r = subprocess.run(["git", "merge-tree", "--write-tree", tip, fx.main], cwd=self.co, capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.split()[:1]), (0, [fx.trees[merged]]), "fixture: the merge is not git's clean merge of the lane chain and main")
        self.assertTrue(self.is_ancestor(fx.fixed, merged), "fixture: the reviewed head is not an ancestor of the merge")
        rc, out, err = self.round_fix_after(fx, prior, merged)
        self.assertEqual(rc, 0, f"a fix verifier from the newest reviewed head was refused over a lane chain of {merge.REVIEW_MERGE_WALK + 1} commits:\n" + out + err)
        self.assertNotIn("Traceback", err)
        self.assertEqual(tm.parse_text(self, tm.posted_body(self, out))["head"], merged, "the printed record names the wrong head")

    def test_a_fix_verifier_from_the_newest_head_on_a_plain_lane_commit_is_accepted(self):  # control: a plain commit on the reviewed head
        fx = self.real_commits()
        prior = self.prior_text(fx)
        self.assertEqual(fx.parents[fx.plain], [fx.fixed], "fixture: the lane commit is not one commit on the reviewed head")
        rc, out, err = self.round_fix_after(fx, prior, fx.plain)
        self.assertEqual(rc, 0, "control: a fix verifier from the newest reviewed head on a plain lane commit was refused:\n" + out + err)
        self.assertEqual(tm.parse_text(self, tm.posted_body(self, out))["fix"], (fx.fixed, "reviewer", merge.REVIEW_FIX_GUARD_MODEL, "PASS"), "control: the printed record lacks the fix verifier")

    def test_a_fix_verifier_from_a_real_ancestor_that_no_record_names_as_its_head_is_refused(self):  # control
        fx = self.real_commits()
        prior = self.prior_text(fx)
        self.assertNotEqual(tm.parse_text(self, prior)["head"], fx.plain, "fixture: a record's Head is the lane commit, so the case tests nothing")
        self.assertTrue(self.is_ancestor(fx.plain, fx.after_plain), "fixture: the lane commit is not an ancestor of the merge, so the case tests nothing")
        rc, out, err = self.round_fix_after(fx, prior, fx.after_plain, start=fx.plain)
        self.assert_refused_start(rc, out, err, "a fix verifier from a lane commit that no record names as its Head was not refused")

    def test_a_fix_verifier_from_a_head_that_only_the_newest_fix_verifier_line_names_is_refused(self):  # control
        fx = self.real_commits()
        prior = self.prior_text(fx)
        self.assertIn(fx.pre, prior, "fixture: the newest record's Fix check line does not name the pre head, so the case tests nothing")
        self.assertTrue(self.is_ancestor(fx.pre, fx.after_plain), "fixture: the pre head is not an ancestor of the merge, so the case tests nothing")
        rc, out, err = self.round_fix_after(fx, prior, fx.after_plain, start=fx.pre)
        self.assert_refused_start(rc, out, err, "a fix verifier from a head that only a Fix check line names was not refused")

    def test_a_fix_verifier_from_a_newest_head_that_is_not_an_ancestor_of_the_merge_is_refused(self):  # control: a sibling of the pre head
        fx = self.real_commits()
        sibling = self.git_commit(fx.pre, {"s.txt": "s\n"})
        self.facts(fx, [sibling])
        prior = self.prior_text(fx, head=sibling)
        self.assertEqual(tm.record_state(self, prior, head=sibling), "done", "fixture: the sibling's newest record does not read done, so the refusal is not the one under test")
        self.assertTrue(self.is_ancestor(fx.pre, sibling), "fixture: the sibling is not on the pre head")
        self.assertFalse(self.is_ancestor(sibling, fx.after_plain), "fixture: the sibling is an ancestor of the merge, so the case tests nothing")
        rc, out, err = self.round_fix_after(fx, prior, fx.after_plain, start=sibling)
        self.assert_refused_start(rc, out, err, "a fix verifier from a newest head that is not an ancestor of the merge was not refused")

    def test_a_fix_verifier_from_the_newest_head_on_a_head_that_does_not_descend_from_it_is_refused(self):  # control
        fx = self.real_commits()
        prior = self.prior_text(fx)
        self.assertFalse(self.is_ancestor(fx.fixed, fx.feat), "fixture: the reviewed head is an ancestor of feat, so the case tests nothing")
        rc, out, err = self.round_fix_after(fx, prior, fx.feat)
        self.assert_refused_start(rc, out, err, "a fix verifier on a head that does not descend from the newest reviewed head was not refused")

    def test_a_fix_verifier_from_the_head_an_older_record_names_is_accepted_when_the_newest_record_names_another_head(self):
        # The start is a head that an older record names with a sonnet PASS fix check, while the newest record names another head (the --fix-check rule
        # for --fix-check). The head is a plain commit above that start, so git's ancestry holds. Two controls stay refused: a head no record names,
        # and a head off main that does not descend from the named head.
        fx = self.real_commits()
        older = self.prior_text(fx)
        newest = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=tm.REVIEW_PASS)
        self.assertEqual(tm.record_state(self, older, head=fx.fixed), "done", "fixture: the older record does not read done, so the case tests nothing")
        self.assertEqual(tm.parse_text(self, newest)["head"], tm.REVIEW_OLD_HEAD, "fixture: the newest record does not name the other head")
        head = self.chained_head(fx, fx.fixed, "named.txt")
        self.assertTrue(self.is_ancestor(fx.fixed, head), "fixture: the head does not descend from the older record's head, so the case tests nothing")
        off_main = self.chained_head(fx, fx.main, "outside.txt")
        self.assertFalse(self.is_ancestor(fx.fixed, off_main), "fixture: the head off main holds the named head, so the case tests nothing")
        rc, out, err = self.run_fix_after_prior(fx, older, head, base=fx.plain, later=(newest,))
        self.assert_refused_start(rc, out, err, "a fix verifier from plain, a head no record names, was not refused")
        rc, out, err = self.run_fix_after_prior(fx, older, off_main, base=fx.fixed, later=(newest,))
        self.assert_refused_start(rc, out, err, "a fix verifier from the older head, on a head off main that does not descend from it, was not refused")
        rc, out, err = self.run_fix_after_prior(fx, older, head, base=fx.fixed, later=(newest,))
        self.assertEqual(rc, 0, "a fix verifier from the head an older record names was refused, though the newest record names another head:\n" + out + err)
        self.assertNotIn("Traceback", err)
        self.assertEqual(tm.parse_text(self, tm.posted_body(self, out))["fix"], (fx.fixed, "reviewer", merge.REVIEW_FIX_GUARD_MODEL, "PASS"),
                         "the printed record does not carry the fix check from the older head")

    def test_a_fix_verifier_from_an_older_record_head_is_refused_when_that_records_fix_verifier_failed(self):
        # The control for the case above: an older record whose fix check FAILed names no start, even while the newest record names another head.
        fx = self.real_commits()
        older = self.prior_text(fx, verdict="FAIL")
        newest = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=tm.REVIEW_PASS)
        self.assertEqual(tm.record_state(self, older, head=fx.fixed), "open", "fixture: the older record with a FAIL fix check does not read open, so the case tests nothing")
        head = self.chained_head(fx, fx.fixed, "failed.txt")
        rc, out, err = self.run_fix_after_prior(fx, older, head, base=fx.fixed, later=(newest,))
        self.assert_refused_start(rc, out, err, "a fix verifier from the head of an older record whose fix check FAILED was not refused")

class ReviewRoundModel(tm.ReviewEnv):
    """The --round values against the reviewer row (agent-model-cap): a review after the first round, the last round included, names sonnet, the first
    review names haiku or sonnet, and a design reviewer names opus. Each refusal sits beside its sonnet twin, which must print a record first, so a
    missing flag cannot pass for the refusal."""

    def round_flags(self, *rounds):
        """The review flags for a record with the given --round values, in order, with --head set to the live head of the feature branch."""
        return ("--head", self.head(), *(flag for r in rounds for flag in ("--round", r)))

    def test_a_round_two_or_three_naming_a_model_other_than_sonnet_is_refused(self):
        pairs = (
            (("1:reviewer:sonnet:FAIL", "2:reviewer:sonnet:PASS"), ("1:reviewer:sonnet:FAIL", "2:reviewer:haiku:PASS"), "round 2 on haiku"),
            (("1:reviewer:sonnet:FAIL", "2:reviewer:sonnet:FAIL", "3:reviewer:sonnet:PASS"),
             ("1:reviewer:sonnet:FAIL", "2:reviewer:sonnet:FAIL", "3:reviewer:haiku:PASS"), "round 3 on haiku"),
            (("1:reviewer:sonnet:FAIL", "2:reviewer:sonnet:FAIL", "3:reviewer:sonnet:PASS"),
             ("1:reviewer:sonnet:FAIL", "2:reviewer:sonnet:FAIL", "3:reviewer:opus:PASS"), "round 3 on opus"),
            (("1:reviewer:sonnet:FAIL", "2:reviewer:sonnet:PASS"), ("1:reviewer:sonnet:FAIL", "2:reviewer:opus:PASS"), "round 2 on opus"),
        )
        for good, bad, label in pairs:
            with self.subTest(case=label):
                rc, out, err = self.run_args("7", "--review-record", *self.round_flags(*good))
                self.assertEqual(rc, 0, f"the sonnet control for {label} was refused:\n" + out + err)
                rc, out, err = self.run_args("7", "--review-record", *self.round_flags(*bad))
                self.assertEqual(rc, 2, f"{label} was not refused:\n" + out + err)
                self.assertNotIn(tm.REVIEW_MARKER, out, f"{label} was refused but still printed a record")
                self.assertNotIn("Traceback", err)

    def test_the_rounds_the_row_allows_still_print(self):
        # controls: the first review on haiku or sonnet, a design reviewer on opus in every review, and a later review on sonnet
        cases = (
            ("1:reviewer:haiku:PASS",),
            ("1:reviewer:sonnet:PASS",),
            ("1:reviewer:sonnet:FAIL", "1:design-reviewer:opus:PASS", "2:reviewer:sonnet:FAIL", "2:design-reviewer:opus:PASS",
             "3:reviewer:sonnet:PASS", "3:design-reviewer:opus:PASS"),
            ("1:reviewer:sonnet:FAIL", "2:reviewer:sonnet:FAIL", "3:reviewer:sonnet:PASS"),
        )
        for rounds in cases:
            with self.subTest(rounds=rounds):
                rc, out, err = self.run_args("7", "--review-record", *self.round_flags(*rounds))
                self.assertEqual(rc, 0, "a record the row allows was refused:\n" + out + err)
                tm.parse_text(self, tm.posted_body(self, out))

    def test_a_posted_round_two_on_haiku_still_parses_and_judges_as_its_sonnet_twin(self):
        # History is never re-judged: a later review on haiku, posted before the rule, parses and reads the same state as its sonnet twin.
        haiku = tm.record_text(rounds=("Round 1: reviewer, sonnet, FAIL", "Round 2: reviewer, haiku, PASS"))
        sonnet = tm.record_text(rounds=("Round 1: reviewer, sonnet, FAIL", "Round 2: reviewer, sonnet, PASS"))
        tm.parse_text(self, haiku)
        self.assertEqual(tm.record_state(self, haiku), tm.record_state(self, sonnet), "a posted round 2 on haiku reads a different state from its sonnet twin")

    def test_round_two_on_opus_is_accepted_when_the_record_round_row_names_opus(self):
        # One home (decision agent-model-cap): the --round check reads the round rows of the record the merge tool reads, so a changed row
        # changes this verdict with no code edit. Without a second-round row, the --round check refuses an opus reviewer, so this case
        # passes only because the record's row lifts that refusal.
        config = self.round_row_config(("| reviewer | 2 | opus | high |",))
        with unittest.mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": config}):
            rc, out, err = self.run_args("7", "--review-record", *self.round_flags("1:reviewer:sonnet:FAIL", "2:reviewer:opus:PASS"))
        self.assertEqual(rc, 0, "round 2 on opus was refused under a record whose round 2 row names opus:\n" + out + err)
        self.assertNotIn("Traceback", err)

    def test_a_round_three_on_opus_is_refused_by_a_message_that_names_round_three_and_sonnet(self):
        # Control: the sonnet record of the same rounds prints a record. The opus record is refused by the --round check, whose message names the
        # round and the one model the row allows, so a refusal for another cause cannot pass (decision agent-model-cap, the round rows).
        earlier = ("1:reviewer:sonnet:FAIL", "2:reviewer:sonnet:FAIL")
        rc, out, err = self.run_args("7", "--review-record", *self.round_flags(*earlier, "3:reviewer:sonnet:PASS"))
        self.assertEqual(rc, 0, "the sonnet control for round 3 was refused:\n" + out + err)
        rc, out, err = self.run_args("7", "--review-record", *self.round_flags(*earlier, "3:reviewer:opus:PASS"))
        self.assertEqual(rc, 2, "round 3 on opus was accepted, but the reviewer row runs round 3 on sonnet only:\n" + out + err)
        self.assertIn("--round 3", err, "the refusal of round 3 on opus does not name round 3")
        self.assertIn("sonnet", err, "the refusal of round 3 on opus does not name sonnet")
        self.assertNotIn(tm.REVIEW_MARKER, out, "a refused round 3 on opus still printed a record")
        self.assertNotIn("Traceback", err)

    # The round rows of decision agent-model-cap, as its table writes them. One home: a case that needs other rows passes its own to round_row_config.
    ROUND_ROWS = ("| reviewer | 1 | sonnet | xhigh |", "| reviewer | 2 | sonnet | high |",
                  "| reviewer | 3 | sonnet | xhigh |", "| reviewer | fix verifier | sonnet | xhigh |")

    def round_row_config(self, rows=ROUND_ROWS):
        """-> the CLAUDE_CONFIG_DIR of a pointer checkout whose agent-model-cap record holds a round table of `rows`. The guard and the merge tool
        read that table through this pointer, so a case sets the rows and the reader is the code under test. Temp files live in this test's folder."""
        pointer = os.path.join(self.t, "round-pointer")
        os.makedirs(os.path.join(pointer, "docs", "decisions"), exist_ok=True)
        with open(os.path.join(pointer, "docs", "decisions", "agent-model-cap.md"), "w", encoding="utf-8") as handle:
            handle.write("| Role | Round | Model | Effort |\n|---|---|---|---|\n" + "\n".join(rows) + "\n")
        config = os.path.join(self.t, "round-config")
        os.makedirs(config, exist_ok=True)
        with open(os.path.join(config, "CLAUDE.md"), "w", encoding="utf-8") as handle:
            handle.write("@%s/CLAUDE.md\n" % pointer.replace(os.sep, "/"))
        return config

    def round_one_flags(self, model, verdict="FAIL"):
        """The review flags for a record whose only round is the first round on `model`, at the live head. One first-round row, so no flag names a kind."""
        return ("--head", self.head(), "--round", f"1:reviewer:{model}:{verdict}")

    def round_one_flag_lines(self, err):
        """The stderr lines that name the first round: the flag a first-round model earns against its row (decision agent-model-cap, the round rows)."""
        return [line for line in err.splitlines() if "round 1" in line.lower()]

    def test_a_round_one_on_haiku_is_printed_unchanged_and_flagged_not_refused(self):
        # The one `1` row is sonnet, so haiku sits below its row: the record still prints, unchanged, and exits 0, with a stderr flag that names both.
        config = self.round_row_config()
        with unittest.mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": config}):
            rc, out, err = self.run_args("7", "--review-record", *self.round_one_flags("haiku"))
        self.assertEqual(rc, 0, "round 1 on haiku was refused, but a first-round model below its row is a flag:\n" + out + err)
        self.assertIn("Round 1: reviewer, haiku, FAIL", out.splitlines(), "round 1 on haiku is not printed unchanged:\n" + out)
        flags = self.round_one_flag_lines(err)
        self.assertTrue(flags, "round 1 on haiku is not flagged against the sonnet row:\n" + err)
        self.assertTrue(any("haiku" in line and "sonnet" in line for line in flags),
                        "the round 1 flag does not name the model given (haiku) and the row's model (sonnet):\n" + "\n".join(flags))

    def test_a_round_one_on_sonnet_prints_with_no_flag(self):
        # Control: sonnet is the one `1` row, so the same record with sonnet has no flag.
        config = self.round_row_config()
        with unittest.mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": config}):
            rc, out, err = self.run_args("7", "--review-record", *self.round_one_flags("sonnet", "PASS"))
        self.assertEqual(rc, 0, "round 1 on sonnet was refused:\n" + out + err)
        self.assertIn("Round 1: reviewer, sonnet, PASS", out.splitlines(), "round 1 on sonnet is not printed unchanged:\n" + out)
        self.assertEqual(self.round_one_flag_lines(err), [], "round 1 on sonnet was flagged, though sonnet is the row")

    def test_a_round_one_with_an_unknown_model_is_printed_as_unknown_and_never_filled_in(self):
        # A model the lane does not know reads `unknown`: it is accepted for the first round, and no row model replaces it.
        config = self.round_row_config()
        with unittest.mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": config}):
            rc, out, err = self.run_args("7", "--review-record", *self.round_one_flags("unknown"))
        self.assertEqual(rc, 0, "round 1 on unknown was refused:\n" + out + err)
        self.assertIn("Round 1: reviewer, unknown, FAIL", out.splitlines(), "round 1 on unknown is not printed as unknown:\n" + out)
        tm.parse_text(self, tm.posted_body(self, out))

    def test_parse_review_reads_a_round_row_whose_model_is_unknown(self):
        text = tm.record_text(rounds=("Round 1: reviewer, unknown, FAIL", "Round 2: reviewer, sonnet, PASS"))
        self.assertEqual(tm.parse_text(self, text)["rounds"], [(1, "reviewer", "unknown", "FAIL"), (2, "reviewer", "sonnet", "PASS")],
                         "parse_review does not read a round row whose model is unknown back as written")

    def test_a_round_two_on_unknown_is_refused_with_the_round_named(self):
        # Control: the first round on unknown, then the second round on sonnet, prints a record. The second round on unknown is refused: rounds after the first equal their row.
        config = self.round_row_config()
        with unittest.mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": config}):
            rc, out, err = self.run_args("7", "--review-record", *self.round_flags("1:reviewer:unknown:FAIL", "2:reviewer:sonnet:PASS"))
            self.assertEqual(rc, 0, "the control (round 1 on unknown, round 2 on sonnet) was refused:\n" + out + err)
            rc, out, err = self.run_args("7", "--review-record", *self.round_flags("1:reviewer:unknown:FAIL", "2:reviewer:unknown:PASS"))
        self.assertEqual(rc, 2, "round 2 on unknown was accepted, but rounds 2 and up must equal their row:\n" + out + err)
        self.assertIn("--round 2", err, "the refusal of round 2 on unknown does not name round 2")
        self.assertNotIn(tm.REVIEW_MARKER, out, "a refused round 2 on unknown still printed a record")
        self.assertNotIn("Traceback", err)

    def test_rounds_that_start_at_two_are_refused_and_the_remedy_gives_round_one_its_real_model_or_unknown(self):
        # Control: the same rounds, starting at the first round on haiku, print a record. The second round alone is refused, and the refusal says what the first round needs.
        config = self.round_row_config()
        with unittest.mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": config}):
            rc, out, err = self.run_args("7", "--review-record", *self.round_flags("1:reviewer:haiku:FAIL", "2:reviewer:sonnet:PASS"))
            self.assertEqual(rc, 0, "the control (round 1 on haiku, then round 2) was refused:\n" + out + err)
            rc, out, err = self.run_args("7", "--review-record", *self.round_flags("2:reviewer:sonnet:PASS"))
        self.assertEqual(rc, 2, "a record that starts at round 2 was accepted:\n" + out + err)
        self.assertNotIn(tm.REVIEW_MARKER, out, "a refused record that starts at round 2 still printed a record")
        self.assertIn("round 1", err, "the refusal of rounds that start at 2 does not name round 1:\n" + err)
        self.assertIn("real model", err, "the refusal of rounds that start at 2 does not tell the lane to give round 1 its real model:\n" + err)
        self.assertIn("unknown", err, "the refusal of rounds that start at 2 does not say unknown when the model is not known:\n" + err)
        self.assertNotIn("Traceback", err)

    def test_a_round_four_is_refused_on_every_model_and_the_grant_flag_is_gone(self):
        # There is no fourth round (decision hold-unsafe-after-round-3). Control: the three failed rounds alone print a record.
        three = ("1:reviewer:sonnet:FAIL", "2:reviewer:sonnet:FAIL", "3:reviewer:sonnet:FAIL")
        rc, out, err = self.run_args("7", "--review-record", *self.round_flags(*three))
        self.assertEqual(rc, 0, "the three-round control was refused:\n" + out + err)
        for model in ("haiku", "sonnet", "opus"):
            with self.subTest(model=model):
                rc, out, err = self.run_args("7", "--review-record", *self.round_flags(*three, f"4:reviewer:{model}:PASS"))
                self.assertEqual(rc, 2, f"a round 4 on {model} was accepted:\n" + out + err)
                self.assertIn("there is no round 4", err, f"the refusal of a round 4 on {model} does not say there is no round 4:\n" + err)
                self.assertNotIn(tm.REVIEW_MARKER, out, f"a refused round 4 on {model} still printed a record")
                self.assertNotIn("Traceback", err)
        with self.subTest("--grant"):
            rc, out, err = self.run_args("7", "--review-record", *self.round_flags(*three), "--grant", tm.REVIEW_GRANT_TEXT)
            self.assertEqual(rc, 2, "the --grant flag was accepted:\n" + out + err)
            self.assertIn("unrecognized arguments: --grant", err, "the refusal is not for the unknown flag:\n" + err)
            self.assertNotIn(tm.REVIEW_MARKER, out, "a run with --grant still printed a record")

class ReviewNoRestart(tm.ReviewEnv):
    """`merge <pr> --review-record` refuses a record whose rounds restart on a pull request that already holds rounds (decision pr-review-record;
    rule roles-review-cap-three). The earlier records are the pull request's review comments, oldest first, as review_comments reads them. A
    record is refused when an earlier record that parses holds rounds and the new record's top round is below the earlier top, or equals it
    below REVIEW_LAST_ROUND without a --fix-check. A record with no round line and a --fix-check is no restart: its fix check passes, or fails and
    goes on at its next round (owner, page item 741, 14:01 CST). A record may open at the last round only after a failed second round, and then
    holds that last round alone. A failed fix check opens no last round, and it stands in for no failed second round.
    A comment that does not parse, or that names another pull request, is skipped. A refusal exits 2 and prints
    nothing on stdout. A record with no round line is refused after an earlier record whose last design reviewer line is FAIL or PARTIAL, or after
    records with no design reviewer line that follow it, since it holds no design reviewer line to clear that hold. A FAIL fix verifier clears no hold,
    so it is accepted beside one. Each accepted case is a control: it prints a record on main and after the change."""

    EARLIER_FIX_FROM = "1e" * 20  # the head a fix check's fix diff started from: a fix check line never names its own record's Head
    THREE_FAILED_ARGV = ("1:reviewer:sonnet:FAIL", "2:reviewer:sonnet:FAIL", "3:reviewer:sonnet:FAIL")  # the --round values of rounds 1-3, all FAIL

    def host_with(self, *bodies):
        """A host whose pull request 7 is at the live head, with the review comments `bodies`, oldest first."""
        return self.record_host(*(tm.review_comment(i, 7, body) for i, body in enumerate(bodies, 1)), head=self.head())

    def review_argv(self, *rounds, fix=None):
        """The argv of `--review-record` for the live head: the --round values in order, then --fix-check when given. No --kind: a normal change."""
        argv = ["7", "--review-record", "--head", self.head()]
        argv += [flag for r in rounds for flag in ("--round", r)]
        if fix is not None:
            argv += ["--fix-check", fix]
        return argv

    def assert_refused(self, rc, out, err):
        self.assertEqual(rc, 2, "the record was not refused, so its rounds restart on a pull request that holds rounds:\n" + out + err)
        self.assertEqual(out, "", "a refused record printed to stdout")
        self.assertNotIn("Traceback", err)
        self.assertIn(merge.REVIEW_CITE, err)
        self.assertRegex(err, re.compile("round", re.I))
        self.assertRegex(err, re.compile("new branch", re.I))
        self.assertRegex(err, re.compile("new PR", re.I))

    def assert_accepted(self, rc, out, err):
        self.assertEqual(rc, 0, "a record the rule allows was refused:\n" + out + err)
        tm.parse_text(self, tm.posted_body(self, out))

    def test_a_fresh_round_one_after_an_earlier_fix_verifier_pass_is_refused(self):
        # the #3060 incident: a record that restarts at the first pass, posted at the new head after a PASS fix verifier on an earlier record
        earlier = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=("Round 1: reviewer, haiku, PASS",), fix=(tm.fix_verifier_line(head=self.EARLIER_FIX_FROM),))
        rc, out, err = self.run_args(*self.review_argv("1:reviewer:haiku:PASS"), host=self.host_with(earlier))
        self.assert_refused(rc, out, err)

    def test_fewer_rounds_than_the_earlier_top_round_are_refused(self):
        earlier = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=("Round 1: reviewer, sonnet, FAIL", "Round 2: reviewer, sonnet, PASS"))
        rc, out, err = self.run_args(*self.review_argv("1:reviewer:sonnet:PASS"), host=self.host_with(earlier))
        self.assert_refused(rc, out, err)

    def test_a_record_with_no_rounds_is_refused_after_an_earlier_record_with_rounds(self):
        earlier = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=tm.REVIEW_PASS)
        rc, out, err = self.run_args(*self.review_argv(), host=self.host_with(earlier))
        self.assert_refused(rc, out, err)

    def test_the_first_record_on_a_pull_request_is_accepted(self):
        rc, out, err = self.run_args(*self.review_argv("1:reviewer:sonnet:PASS"), host=self.host_with())
        self.assert_accepted(rc, out, err)

    def test_rounds_that_go_past_an_earlier_round_one_fail_are_accepted(self):
        # The second round follows a failed first round, with or without a failed fix check between them. A failed fix check opens no last round,
        # and the second round still follows it. The printed second-round PASS reads done.
        round_one = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=("Round 1: reviewer, sonnet, FAIL",))
        failed_fix = tm.record_text(head=self.FIX_HEAD, rounds=(), fix=(tm.fix_verifier_line(head=tm.REVIEW_OLD_HEAD, verdict="FAIL"),))
        for label, between in (("no fix check between", ()), ("a failed fix check between", (failed_fix,))):
            with self.subTest(between=label):
                rc, out, err = self.run_args(*self.review_argv("1:reviewer:sonnet:FAIL", "2:reviewer:sonnet:PASS"),
                                             host=self.chain_host(round_one, *between))
                self.assert_accepted(rc, out, err)
                self.assertEqual(tm.record_state(self, tm.posted_body(self, out), head=self.head()), "done",
                                 f"the printed round 2 PASS does not read done ({label}):\n" + out)

    def test_a_round_three_record_that_lists_the_earlier_rounds_is_accepted(self):
        earlier = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=("Round 1: reviewer, sonnet, FAIL", "Round 2: reviewer, sonnet, FAIL"))
        rc, out, err = self.run_args(*self.review_argv("1:reviewer:sonnet:FAIL", "2:reviewer:sonnet:FAIL", "3:reviewer:sonnet:PASS"),
                                     host=self.host_with(earlier))
        self.assert_accepted(rc, out, err)

    def test_a_fix_verifier_after_the_full_earlier_rounds_is_accepted(self):
        # the earlier record has no Fix check line, so a record that repeats its three rounds and names its head as the fix base is allowed
        earlier = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=tm.REVIEW_FAILED_THREE)
        fix = f"{tm.REVIEW_OLD_HEAD}:reviewer:{merge.REVIEW_FIX_GUARD_MODEL}:PASS"
        rc, out, err = self.run_args(*self.review_argv(*self.THREE_FAILED_ARGV, fix=fix), host=self.host_with(earlier))
        self.assert_accepted(rc, out, err)

    def test_an_unparseable_earlier_comment_is_ignored(self):
        broken = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=tm.REVIEW_FAILED_THREE, kind="bogus")  # three rounds, but the Kind line does not parse
        rc, out, err = self.run_args(*self.review_argv("1:reviewer:sonnet:PASS"), host=self.host_with(broken))
        self.assert_accepted(rc, out, err)

    def test_rounds_one_to_three_are_accepted_after_an_old_log_with_a_round_four(self):
        earlier = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=(*tm.REVIEW_FAILED_THREE, "Round 4: reviewer, opus, PASS"), grant=(f"Grant: {tm.REVIEW_GRANT_TEXT}",))
        tm.parse_text(self, earlier)
        rc, out, err = self.run_args(*self.review_argv(*self.THREE_FAILED_ARGV), host=self.host_with(earlier))
        self.assert_accepted(rc, out, err)

    def test_an_equal_top_below_round_three_with_no_fix_verifier_is_refused(self):
        # Control: the same one-round record after the same earlier record is accepted with a fix verifier that starts at the earlier head,
        # so the refusal below comes from the missing fix verifier alone (decision pr-review-record).
        earlier = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=("Round 1: reviewer, sonnet, FAIL",))
        fix = f"{tm.REVIEW_OLD_HEAD}:reviewer:{merge.REVIEW_FIX_GUARD_MODEL}:PASS"
        rc, out, err = self.run_args(*self.review_argv("1:reviewer:sonnet:PASS", fix=fix), host=self.host_with(earlier))
        self.assert_accepted(rc, out, err)
        rc, out, err = self.run_args(*self.review_argv("1:reviewer:sonnet:PASS"), host=self.host_with(earlier))
        self.assert_refused(rc, out, err)

    def test_a_record_for_another_pr_on_this_pr_is_not_an_earlier_record(self):
        # Control: this pull request's own record with rounds 1 to 3 refuses a fresh round one. The record for pull request 9, posted as a
        # comment here, must parse, so its acceptance below comes from the other-pull-request skip and from nothing else.
        rc, out, err = self.run_args(*self.review_argv("1:reviewer:sonnet:PASS"), host=self.host_with(tm.record_text(rounds=tm.REVIEW_FAILED_THREE)))
        self.assert_refused(rc, out, err)
        other = tm.record_text(n=9, rounds=tm.REVIEW_FAILED_THREE)
        tm.parse_text(self, other)
        rc, out, err = self.run_args(*self.review_argv("1:reviewer:sonnet:PASS"), host=self.host_with(other))
        self.assert_accepted(rc, out, err)

    def test_a_fresh_full_review_at_an_equal_top_of_three_is_accepted(self):
        # Control: a one-round record after the same earlier record is refused, so the acceptance below is the equal-top exception at the
        # last allowed round. A head that moved after the last round owes a fresh full review, which repeats the earlier rounds (decision pr-review-record).
        earlier = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=tm.REVIEW_FAILED_THREE)
        rc, out, err = self.run_args(*self.review_argv("1:reviewer:sonnet:PASS"), host=self.host_with(earlier))
        self.assert_refused(rc, out, err)
        rc, out, err = self.run_args(*self.review_argv(*self.THREE_FAILED_ARGV), host=self.host_with(earlier))
        self.assert_accepted(rc, out, err)

    # the remedies' wording, each searched case-free. The refusal's cause already says "has no fix verifier", so remedy (b) is matched by its own
    # words, a fix verifier on the delta; the old message does not carry them.
    REMEDY_CARRY, REMEDY_FIX, REMEDY_RECUT = r"carr\w* by tree", r"fix verifier on the delta", r"new branch"

    def host_with_trees(self, trees, *bodies):
        """host_with, with the trees of the heads (`trees`: sha -> tree sha). Each head is a root commit, so the commit reads name no parent."""
        return self.record_host(*(tm.review_comment(i, 7, body) for i, body in enumerate(bodies, 1)), head=self.head(), trees=trees,
                                commits={sha: [] for sha in trees})

    def at(self, text, pattern):
        """The offset of the first case-free match of `pattern` in `text`, or -1."""
        m = re.search(pattern, text, re.I)
        return m.start() if m else -1

    def test_replacement_8a_the_restart_refusal_offers_carry_by_tree_before_the_recut_when_the_trees_match(self):
        # the earlier record reviewed REVIEW_OLD_HEAD, and the live head holds the same tree: remedy (a) is carrying by tree, before any re-cut
        earlier = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=tm.REVIEW_FAILED_THREE)
        host = self.host_with_trees({tm.REVIEW_OLD_HEAD: tm.SOURCE_TREE, self.head(): tm.SOURCE_TREE}, earlier)
        rc, out, err = self.run_args(*self.review_argv("1:reviewer:sonnet:PASS"), host=host)
        self.assert_refused(rc, out, err)
        carry, recut = self.at(err, self.REMEDY_CARRY), self.at(err, self.REMEDY_RECUT)
        self.assertGreaterEqual(carry, 0, "the restart refusal does not offer carry by tree when the trees match:\n" + err)
        self.assertLess(carry, recut, "the restart refusal names the new branch before carry by tree:\n" + err)
        self.assertIn("last resort", err, "the restart refusal does not name the new branch as the last resort:\n" + err)

    def test_replacement_8b_the_restart_refusal_offers_a_fix_verifier_before_the_recut_when_the_trees_differ(self):
        # the same earlier record, and a live head with another tree: carry by tree does not apply, and remedy (b) is a fix verifier on the delta
        earlier = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=tm.REVIEW_FAILED_THREE)
        host = self.host_with_trees({tm.REVIEW_OLD_HEAD: tm.SOURCE_TREE, self.head(): tm.OTHER_TREE}, earlier)
        rc, out, err = self.run_args(*self.review_argv("1:reviewer:sonnet:PASS"), host=host)
        self.assert_refused(rc, out, err)
        self.assertEqual(self.at(err, self.REMEDY_CARRY), -1, "the restart refusal offers carry by tree though the trees differ:\n" + err)
        fix, recut = self.at(err, self.REMEDY_FIX), self.at(err, self.REMEDY_RECUT)
        self.assertGreaterEqual(fix, 0, "the restart refusal does not offer a fix verifier on the delta when the trees differ:\n" + err)
        self.assertLess(fix, recut, "the restart refusal names the new branch before the fix verifier:\n" + err)
        self.assertIn("last resort", err, "the restart refusal does not name the new branch as the last resort:\n" + err)

        # The newest earlier record holds the last round alone, so a fix form that reposts it is refused: the refusal prints the full form after a
        # pass there, and that no round is left after a failure there.
        head_b = "3c" * 20
        two = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=tm.REVIEW_FAILED_THREE[:2])
        trees = {tm.REVIEW_OLD_HEAD: tm.SOURCE_TREE, head_b: tm.SOURCE_TREE, self.head(): tm.OTHER_TREE}
        for verdict in ("PASS", "FAIL"):
            with self.subTest(f"round 3 alone, {verdict}"):
                alone = tm.record_text(head=head_b, rounds=(f"Round 3: reviewer, sonnet, {verdict}",))
                host = self.host_with_trees(trees, two, alone)
                rc, out, err = self.run_args(*self.review_argv("1:reviewer:sonnet:PASS"), host=host)
                self.assertEqual((rc, out), (2, ""), "the restarting record was not refused:\n" + out + err)
                self.assertEqual(self.at(err, self.REMEDY_FIX), -1, "the restart refusal prints a fix form it would refuse:\n" + err)
                if verdict == "FAIL":
                    self.assertIn("no round is left", err, "the refusal after a failed round 3 does not say no round is left:\n" + err)
                    continue
                self.assertRegex(err, r"rounds 1-3 in one record with no Fix check line", "the refusal does not print the full form:\n" + err)
                full = ("1:reviewer:sonnet:FAIL", "2:reviewer:sonnet:FAIL", "3:reviewer:sonnet:PASS")
                rc, out, err = self.run_args(*self.review_argv(*full), host=self.host_with_trees(trees, two, alone))
                self.assert_accepted(rc, out, err)

    def test_replacement_8c_after_a_failed_fix_verifier_the_restart_refusal_names_the_next_round_before_a_new_branch(self):
        # the earlier record's fix verifier failed, so no fix verifier can start from it, and the trees differ: the next round comes before the new branch
        failed_fix = tm.fix_verifier_line(verdict="FAIL", head="1e" * 20)
        earlier = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=("Round 1: reviewer, sonnet, FAIL",), fix=(failed_fix,))
        host = self.host_with_trees({tm.REVIEW_OLD_HEAD: tm.SOURCE_TREE, self.head(): tm.OTHER_TREE}, earlier)
        rc, out, err = self.run_args(*self.review_argv("1:reviewer:sonnet:PASS"), host=host)
        self.assert_refused(rc, out, err)
        self.assertEqual(self.at(err, self.REMEDY_CARRY), -1, "the restart refusal offers carry by tree though the trees differ:\n" + err)
        self.assertEqual(self.at(err, self.REMEDY_FIX), -1, "the restart refusal offers a fix verifier after a failed fix verifier:\n" + err)
        self.assertGreaterEqual(self.at(err, "the next round"), 0, "the restart refusal after a failed fix verifier does not name the next round:\n" + err)
        self.assertIn("as round 2", err, "the next round after a failed round 1 is not named as round 2:\n" + err)
        self.assertIn("last resort", err, "the restart refusal does not name the new branch as the last resort:\n" + err)
        self.assertLess(self.at(err, "the next round"), self.at(err, "last resort"), "the new branch is named before the next round:\n" + err)

    def test_replacement_8d_after_rounds_one_to_three_and_a_failed_fix_verifier_no_round_is_left_and_the_new_pull_request_has_its_own_rounds(self):
        # The earlier record holds rounds 1 to 3 and a failed fix verifier, and the trees differ: the last round is spent, so the refusal says no round is
        # left and names a new pull request with its own three rounds. It names neither the next round nor the last resort.
        failed_fix = tm.fix_verifier_line(verdict="FAIL", head="1e" * 20)
        earlier = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=tm.REVIEW_FAILED_THREE, fix=(failed_fix,))
        host = self.host_with_trees({tm.REVIEW_OLD_HEAD: tm.SOURCE_TREE, self.head(): tm.OTHER_TREE}, earlier)
        rc, out, err = self.run_args(*self.review_argv("1:reviewer:sonnet:PASS"), host=host)
        self.assertEqual(rc, 2, "the restart after rounds 1 to 3 was accepted:\n" + out + err)
        self.assertEqual(out, "", "a refused record printed to stdout")
        self.assertNotIn("Traceback", err)
        self.assertGreaterEqual(self.at(err, "no round is left"), 0, "the restart refusal after rounds 1 to 3 does not say no round is left:\n" + err)
        self.assertGreaterEqual(self.at(err, r"a new pull request with its own three rounds"), 0,
                                "the restart refusal after rounds 1 to 3 does not name a new pull request with its own three rounds:\n" + err)
        self.assertEqual(self.at(err, "the next round"), -1,
                         "the restart refusal after rounds 1 to 3 names the next round, which no round is left to take:\n" + err)
        self.assertEqual(self.at(err, "last resort"), -1,
                         "the restart refusal after rounds 1 to 3 names the last resort, which the spent round chain does not give:\n" + err)

    def test_replacement_8e_after_a_failed_fix_verifier_with_no_round_line_the_restart_refusal_names_the_round_the_earlier_records_give(self):
        # The newest earlier record holds only a failed fix verifier and no round line, and the trees differ. The next round stands on the rounds the
        # earlier records hold: the first record's round line sets it, so the refusal names the one after that line, not the one an empty record would give.
        failed_fix = tm.fix_verifier_line(verdict="FAIL", head="1e" * 20)
        first = tm.record_text(head="2d" * 20, rounds=("Round 1: reviewer, sonnet, FAIL",))
        last = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=(), fix=(failed_fix,))
        host = self.host_with_trees({tm.REVIEW_OLD_HEAD: tm.SOURCE_TREE, self.head(): tm.OTHER_TREE}, first, last)
        rc, out, err = self.run_args(*self.review_argv("1:reviewer:sonnet:PASS"), host=host)
        self.assert_refused(rc, out, err)
        self.assertEqual(self.at(err, self.REMEDY_CARRY), -1, "the restart refusal offers carry by tree though the trees differ:\n" + err)
        self.assertEqual(self.at(err, self.REMEDY_FIX), -1, "the restart refusal offers a fix verifier after a failed fix verifier:\n" + err)
        self.assertIn("as round 2", err, "the next round after a round 1 in the earlier records is not named as round 2:\n" + err)
        self.assertIn("last resort", err, "the restart refusal does not name the new branch as the last resort:\n" + err)

    def restart_text(self, steps):
        """-> restart_remedies for a chain whose newest record reviewed REVIEW_OLD_HEAD, a tree the live head does not hold."""
        bodies = tm.fix_chain(steps, head=tm.REVIEW_OLD_HEAD)
        *earlier, last = [tm.parse_text(self, body) for body in bodies]
        host = self.host_with_trees({tm.REVIEW_OLD_HEAD: tm.SOURCE_TREE, self.head(): tm.OTHER_TREE}, *bodies)
        return tm.review_fn(self, "restart_remedies")(host, 7, last, self.head(), tuple(earlier))

    def test_the_restart_remedy_after_a_passed_round_two_and_a_failed_fix_verifier_is_a_new_pull_request_only(self):
        # owner, page item 1334 b
        for label, steps in tm.NEW_PR_CHAINS.items():
            with self.subTest(chain=label):
                text = self.restart_text(steps)
                self.assertNotIn("round 3", text, "the remedy offers round 3, which the rule does not allow:\n" + text)
                self.assertNotIn("last resort", text, "the remedy offers another step before the new pull request:\n" + text)
                self.assertIn("new pull request", text, "the remedy does not name a new pull request:\n" + text)
                self.assertIn("round 1", text, "the remedy does not say the new pull request starts at round 1:\n" + text)

    def test_round_three_after_a_passed_round_two_and_a_failed_fix_verifier_is_refused_in_both_forms(self):
        # owner, page item 1334 b: the last round is refused alone and after the earlier rounds posted again
        for label, steps in tm.NEW_PR_CHAINS.items():
            for form, rounds in (("alone", []), ("after the earlier rounds", tm.round_values(steps))):
                with self.subTest(chain=label, form=form):
                    rc, out, err = self.run_args(*self.review_argv(*rounds, "3:reviewer:sonnet:PASS"),
                                                 host=self.chain_host(*tm.fix_chain(steps, head=tm.REVIEW_OLD_HEAD)))
                    self.assert_refused_with_no_record(rc, out, err)

    def test_each_reader_that_names_round_three_next_names_one_the_review_log_accepts(self):
        # The last round a reader names takes the form the restart remedy describes: the earlier rounds posted again with its line, and no --fix-check.
        for label, steps in {**tm.NEW_PR_CHAINS, **tm.NEXT_ROUND_CHAINS}.items():
            with self.subTest(chain=label):
                bodies = tm.fix_chain(steps, head=tm.REVIEW_OLD_HEAD)
                *earlier, rec = [tm.parse_text(self, body) for body in bodies]
                why = tm.review_fn(self, "review_state")(rec, tm.REVIEW_OLD_HEAD, tuple(earlier))[1]
                named = [reader for reader, says in (
                    ("review_state", "next round is round 3" in why),
                    ("pr_next_round", tm.review_fn(self, "pr_next_round")(rec, tuple(earlier)) == 3),
                    ("restart_remedies", "as round 3" in self.restart_text(steps))) if says]
                if not named:
                    continue
                rc, out, err = self.run_args(*self.review_argv(*tm.round_values(steps), "3:reviewer:sonnet:PASS"), host=self.chain_host(*bodies))
                self.assertEqual(rc, 0, f"{', '.join(named)} name round 3, which --review-record refuses:\n" + out + err)

    def test_round3_1e_a_restart_whose_tree_read_is_unknown_offers_no_carry(self):
        # The earlier record reviewed REVIEW_OLD_HEAD, which has no commit read, so whether this head holds its tree is unknown. Carry by tree is not
        # offered on an unknown tree: the remedy names the unknown, and the fix verifier and the new branch stay as the rule gives them.
        earlier = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=tm.REVIEW_FAILED_THREE)
        host = self.record_host(tm.review_comment(1, 7, earlier), head=self.head(), commits={self.head(): []}, trees={self.head(): tm.SOURCE_TREE})
        rc, out, err = self.run_args(*self.review_argv("1:reviewer:sonnet:PASS"), host=host)
        self.assert_refused(rc, out, err)
        self.assertEqual(self.at(err, self.REMEDY_CARRY), -1, "the restart refusal offers carry by tree on a tree it could not read:\n" + err)
        self.assertIn("is unknown", err, "the restart refusal does not say the tree is unknown:\n" + err)

    FIX_HEAD = "2e" * 20  # the reviewed head of a fix check record, which holds no round line
    FIX_HEAD2 = "3d" * 20  # the head of a second fix check record, whose fix diff starts at FIX_HEAD

    def chain_host(self, *bodies):
        """host_with(*bodies), after each earlier record parses, so a refusal in a case below is the new record's and not a scope miss."""
        for body in bodies:
            tm.parse_text(self, body)
        return self.host_with(*bodies)

    def assert_refused_with_no_record(self, rc, out, err):
        """A refusal that prints no record: exit 2, nothing on stdout, and no traceback. The text of the refusal is the case's own."""
        self.assertEqual(rc, 2, "the record was accepted, but it should be refused:\n" + out + err)
        self.assertEqual(out, "", "a refused record printed to stdout")
        self.assertNotIn("Traceback", err)

    def assert_refused_naming_round_two(self, rc, out, err):
        """A refusal of the last round that names the second round as the round it needs first: nothing printed, the second round named, and no
        new lane, no failed fix verifier standing in for the second round, and no next step that names the last round."""
        self.assert_refused_with_no_record(rc, out, err)
        self.assertIn("round 2", err, "the refusal of round 3 does not name round 2, the round that must fail first:\n" + err)
        self.assertNotIn("new lane", err, "the refusal of round 3 points at a new lane:\n" + err)
        self.assertNotIn("or a failed fix verifier", err, "the refusal of round 3 still lets a failed fix verifier stand in for round 2:\n" + err)
        self.assertNotRegex(err, r"\b(next step|run|write|post)\b[^.\n]*round 3", "the refusal of round 3 names round 3 as the next step:\n" + err)

    def test_round_three_after_round_one_and_failed_fix_verifiers_is_refused(self):
        # A failed first round and one failed fix verifier, or two, with no second round written, do not open the last round. Control: the same
        # pull request with a failed second round opens it.
        round_one = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=("Round 1: reviewer, sonnet, FAIL",))
        fix_one = tm.record_text(head=self.FIX_HEAD, rounds=(), fix=(tm.fix_verifier_line(head=tm.REVIEW_OLD_HEAD, verdict="FAIL"),))
        fix_two = tm.record_text(head=self.FIX_HEAD2, rounds=(), fix=(tm.fix_verifier_line(head=self.FIX_HEAD, verdict="FAIL"),))
        round_two = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=("Round 1: reviewer, sonnet, FAIL", "Round 2: reviewer, sonnet, FAIL"))
        rc, out, err = self.run_args(*self.review_argv("3:reviewer:sonnet:PASS"), host=self.chain_host(round_two))
        self.assert_accepted(rc, out, err)
        for label, chain in (("one failed fix verifier", (round_one, fix_one)), ("two failed fix verifiers", (round_one, fix_one, fix_two))):
            with self.subTest(chain=label):
                rc, out, err = self.run_args(*self.review_argv("3:reviewer:sonnet:PASS"), host=self.chain_host(*chain))
                self.assert_refused_naming_round_two(rc, out, err)

    def test_a_fix_verifier_only_record_that_passes_after_round_one_is_accepted(self):
        # A failed first round, then a record with no round line whose fix verifier PASSes at the first round's reviewed head. It is no restart:
        # it holds no round line, and its fix verifier is the line that passes.
        earlier = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=("Round 1: reviewer, sonnet, FAIL",))
        fix = f"{tm.REVIEW_OLD_HEAD}:reviewer:{merge.REVIEW_FIX_GUARD_MODEL}:PASS"
        rc, out, err = self.run_args(*self.review_argv(fix=fix), host=self.chain_host(earlier))
        self.assert_accepted(rc, out, err)

    def test_round_three_alone_after_a_failed_round_two_is_accepted(self):
        # The control for the refusals below: a third round runs after a failed second round (owner, page item 741, 14:01 CST), and its record holds
        # that round alone.
        earlier = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=("Round 1: reviewer, sonnet, FAIL", "Round 2: reviewer, sonnet, FAIL"))
        rc, out, err = self.run_args(*self.review_argv("3:reviewer:sonnet:PASS"), host=self.chain_host(earlier))
        self.assert_accepted(rc, out, err)

    def test_round_three_alone_after_a_passed_round_two_is_refused(self):
        # A passed second round is done, so no third round follows it (owner, page item 741, 14:01 CST).
        earlier = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=("Round 1: reviewer, sonnet, FAIL", "Round 2: reviewer, sonnet, PASS"))
        rc, out, err = self.run_args(*self.review_argv("3:reviewer:sonnet:PASS"), host=self.chain_host(earlier))
        self.assert_refused_with_no_record(rc, out, err)

    def test_round_three_repeating_a_passed_round_two_is_refused(self):
        # The same refusal for a record that repeats the earlier rounds before its third round, as a full record does. The repeat form after a
        # failed second round is accepted by test_a_round_three_record_that_lists_the_earlier_rounds_is_accepted.
        earlier = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=("Round 1: reviewer, sonnet, FAIL", "Round 2: reviewer, sonnet, PASS"))
        rc, out, err = self.run_args(*self.review_argv("1:reviewer:sonnet:FAIL", "2:reviewer:sonnet:PASS", "3:reviewer:sonnet:PASS"),
                                     host=self.chain_host(earlier))
        self.assert_refused_with_no_record(rc, out, err)

    def test_round_three_alone_on_haiku_is_refused(self):
        # The third round runs sonnet on the round row (decision agent-model-cap). The sonnet twin is test_round_three_alone_after_a_failed_round_two_is_accepted.
        earlier = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=("Round 1: reviewer, sonnet, FAIL", "Round 2: reviewer, sonnet, FAIL"))
        rc, out, err = self.run_args(*self.review_argv("3:reviewer:haiku:PASS"), host=self.chain_host(earlier))
        self.assert_refused_with_no_record(rc, out, err)

    def test_a_first_record_that_skips_round_one_is_refused(self):
        # The control is test_the_first_record_on_a_pull_request_is_accepted: the first round alone is accepted as a first record. The third round
        # alone is not.
        rc, out, err = self.run_args(*self.review_argv("3:reviewer:sonnet:PASS"), host=self.host_with())
        self.assert_refused_with_no_record(rc, out, err)

    def test_round_three_after_an_unparseable_earlier_comment_is_accepted_with_no_type_error(self):
        # Control: the third round after the two FAIL records is accepted. The comment below starts with the record marker, so the repo's comment read
        # keeps it, and its Kind line does not parse: the parser reads it as None. The new record must be accepted beside it with no TypeError.
        round_one = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=("Round 1: reviewer, sonnet, FAIL",))
        round_two = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=("Round 1: reviewer, sonnet, FAIL", "Round 2: reviewer, sonnet, FAIL"))
        unparseable = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=("Round 2: reviewer, sonnet, FAIL",), kind="bogus")
        for body in (round_one, round_two):
            tm.parse_text(self, body)
        self.assertIsNone(tm.review_fn(self, "parse_review")(unparseable), "fixture: the broken comment parses, so it is no unparseable earlier comment")
        rc, out, err = self.run_args(*self.review_argv("3:reviewer:sonnet:PASS"), host=self.chain_host(round_one, round_two))
        self.assert_accepted(rc, out, err)
        try:
            rc, out, err = self.run_args(*self.review_argv("3:reviewer:sonnet:PASS"), host=self.host_with(round_one, unparseable, round_two))
        except TypeError as exc:
            self.fail(f"round 3 after an unparseable earlier comment raised TypeError: {exc}")
        self.assert_accepted(rc, out, err)

    def test_round_three_after_a_passed_fix_verifier_on_a_failed_second_round_is_refused(self):
        # Control: the third round after the failed second round alone is accepted, so the refusal below comes from the passed fix verifier that
        # follows it. The fix verifier holds no round line, and its fix diff starts at the second round's head.
        round_two = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=("Round 1: reviewer, sonnet, FAIL", "Round 2: reviewer, sonnet, FAIL"))
        fix_verifier = tm.record_text(head=self.FIX_HEAD, rounds=(), fix=(tm.fix_verifier_line(head=tm.REVIEW_OLD_HEAD, verdict="PASS"),))
        rc, out, err = self.run_args(*self.review_argv("3:reviewer:sonnet:PASS"), host=self.chain_host(round_two))
        self.assert_accepted(rc, out, err)
        rc, out, err = self.run_args(*self.review_argv("3:reviewer:sonnet:PASS"), host=self.chain_host(round_two, fix_verifier))
        self.assert_refused_with_no_record(rc, out, err)

    def test_round_three_alone_after_a_failed_round_one_and_a_passed_fix_verifier_is_refused(self):
        # A passed fix verifier ends the review, so a third round after it is refused. The control is the same chain with a failed second round in
        # place of the fix verifier, which opens the third round (test_round_three_alone_after_a_failed_round_two_is_accepted).
        round_one = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=("Round 1: reviewer, sonnet, FAIL",))
        fix_verifier = tm.record_text(head=self.FIX_HEAD, rounds=(), fix=(tm.fix_verifier_line(head=tm.REVIEW_OLD_HEAD, verdict="PASS"),))
        round_two = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=("Round 1: reviewer, sonnet, FAIL", "Round 2: reviewer, sonnet, FAIL"))
        rc, out, err = self.run_args(*self.review_argv("3:reviewer:sonnet:PASS"), host=self.chain_host(round_two))
        self.assert_accepted(rc, out, err)
        rc, out, err = self.run_args(*self.review_argv("3:reviewer:sonnet:PASS"), host=self.chain_host(round_one, fix_verifier))
        self.assert_refused_with_no_record(rc, out, err)
        self.assertRegex(err, r"passed|round 2", "the refusal says neither that the review passed nor that round 2 is the round it needs:\n" + err)
        self.assertNotIn("new lane", err, "the refusal points at a new lane, though the fix verifier passed:\n" + err)
        self.assertNotIn("or a failed fix verifier", err, "the refusal still lets a failed fix verifier stand in for round 2:\n" + err)

    def test_a_third_round_after_an_earlier_third_round_is_refused_as_a_second_round_three(self):
        # Control: a third round after an earlier chain of a failed first and second round is accepted, so the refusal below comes from the
        # third round the pull request already holds.
        earlier_two = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=("Round 1: reviewer, sonnet, FAIL", "Round 2: reviewer, sonnet, FAIL"))
        rc, out, err = self.run_args(*self.review_argv("3:reviewer:sonnet:PASS"), host=self.chain_host(earlier_two))
        self.assert_accepted(rc, out, err)
        earlier_three = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=tm.REVIEW_FAILED_THREE)
        rc, out, err = self.run_args(*self.review_argv("3:reviewer:sonnet:PASS"), host=self.chain_host(earlier_three))
        self.assert_refused_with_no_record(rc, out, err)
        self.assertIn("already holds a round 3", err, "the refusal does not name the third round the pull request already holds")

    def test_round_three_alone_after_a_passed_first_round_is_refused(self):
        # Control: a third round after a failed first round and a failed second round is accepted, so the refusal below comes from the passed first
        # round alone. A passed first round ends the review, so its refusal names that pass or the second round.
        failed_one_two = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=("Round 1: reviewer, sonnet, FAIL", "Round 2: reviewer, sonnet, FAIL"))
        rc, out, err = self.run_args(*self.review_argv("3:reviewer:sonnet:PASS"), host=self.chain_host(failed_one_two))
        self.assert_accepted(rc, out, err)
        passed_one = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=tm.REVIEW_PASS)
        rc, out, err = self.run_args(*self.review_argv("3:reviewer:sonnet:PASS"), host=self.chain_host(passed_one))
        self.assert_refused_with_no_record(rc, out, err)
        self.assertRegex(err, r"passed|round 2", "the refusal says neither that round 1 passed nor that round 2 is the round it needs:\n" + err)
        self.assertNotIn("new lane", err, "the refusal points at a new lane:\n" + err)
        self.assertNotIn("or a failed fix verifier", err, "the refusal still lets a failed fix verifier stand in for a failed round:\n" + err)

    def design_only_argv(self):
        """The argv of a record with no round line and one fix verifier that PASSes at REVIEW_OLD_HEAD, the head of the earlier record."""
        return self.review_argv(fix=f"{tm.REVIEW_OLD_HEAD}:reviewer:{merge.REVIEW_FIX_GUARD_MODEL}:PASS")

    def design_line_values(self, text):
        """-> the verdicts of the design reviewer lines of a parsed record, in position order, so a case checks its own fixture."""
        return [v for _, role, _, v in tm.parse_text(self, text)["rounds"] if role == "design-reviewer"]

    def assert_refused_naming_design(self, rc, out, err):
        """A refusal of a record that would clear an earlier design reviewer hold: exit 2, nothing on stdout, no traceback, and the design reviewer named."""
        self.assertEqual(rc, 2, "a record with no round line cleared an earlier design reviewer hold, and was accepted:\n" + out + err)
        self.assertEqual(out, "", "a refused record printed to stdout")
        self.assertNotIn("Traceback", err)
        self.assertIn(merge.REVIEW_CITE, err)
        self.assertRegex(err, r"design[ -]reviewer", "the refusal does not name the design reviewer")

    def test_a_fix_verifier_only_record_after_an_earlier_design_line_fail_is_refused(self):
        # A record with no round line holds no design reviewer line, so it cannot answer the earlier record's design reviewer line. The earlier
        # record reads open on its own (scope), so the refusal is the design line's. A FAIL and a PARTIAL both refuse.
        for verdict in ("FAIL", "PARTIAL"):
            with self.subTest(verdict=verdict):
                earlier = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=("Round 1: reviewer, sonnet, PASS", f"Round 1: design-reviewer, opus, {verdict}"))
                state, why = tm.record_verdict(self, earlier, head=tm.REVIEW_OLD_HEAD)
                self.assertEqual(state, "open", f"scope: an earlier record whose design reviewer line is {verdict} must read open: {why!r}")
                rc, out, err = self.run_args(*self.design_only_argv(), host=self.chain_host(earlier))
                self.assert_refused_naming_design(rc, out, err)

    def test_a_fix_verifier_that_fails_after_an_earlier_design_line_fail_is_accepted(self):
        # The design hold guards against a PASS that ends the review over a design reviewer FAIL. A FAIL fix verifier ends nothing, so the hold refuses only a PASS.
        # Control: the same record with a PASS fix verifier is refused by the hold, so the acceptance below comes from the FAIL alone.
        earlier = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=("Round 1: reviewer, sonnet, FAIL", "Round 1: design-reviewer, opus, FAIL"))
        self.assertEqual(tm.record_verdict(self, earlier, head=tm.REVIEW_OLD_HEAD)[0], "open", "scope: the earlier record must read open on its own")
        fix = f"{tm.REVIEW_OLD_HEAD}:reviewer:{merge.REVIEW_FIX_GUARD_MODEL}"
        rc, out, err = self.run_args(*self.review_argv(fix=f"{fix}:PASS"), host=self.chain_host(earlier))
        self.assert_refused_naming_design(rc, out, err)
        rc, out, err = self.run_args(*self.review_argv(fix=f"{fix}:FAIL"), host=self.chain_host(earlier))
        self.assert_accepted(rc, out, err)

    def test_a_fix_verifier_only_record_after_an_earlier_design_line_pass_is_accepted(self):
        # Control for the refusal above: the earlier record's last design reviewer line is PASS, or the record holds no design reviewer line, so the
        # same record is accepted and prints the record.
        cases = (("PASS", ("Round 1: reviewer, sonnet, PASS", "Round 1: design-reviewer, opus, PASS"), ["PASS"]),
                 ("absent", ("Round 1: reviewer, sonnet, PASS",), []))
        for label, rounds, values in cases:
            with self.subTest(design_line=label):
                earlier = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=rounds)
                self.assertEqual(self.design_line_values(earlier), values, "scope: the earlier record's design reviewer lines")
                rc, out, err = self.run_args(*self.design_only_argv(), host=self.chain_host(earlier))
                self.assert_accepted(rc, out, err)

    def test_the_last_design_line_by_position_decides_a_fix_verifier_only_record(self):
        # The newest earlier record's last design reviewer line decides, by position across its rounds. A later PASS line clears an earlier FAIL,
        # and a later FAIL keeps an earlier PASS from clearing the hold, so no earlier line alone decides.
        cases = (
            (("Round 1: reviewer, sonnet, FAIL", "Round 1: design-reviewer, opus, FAIL", "Round 2: reviewer, sonnet, PASS",
              "Round 2: design-reviewer, opus, PASS"), "PASS"),
            (("Round 1: reviewer, sonnet, PASS", "Round 1: design-reviewer, opus, PASS", "Round 2: reviewer, sonnet, PASS",
              "Round 2: design-reviewer, opus, FAIL"), "FAIL"),
        )
        for rounds, last in cases:
            with self.subTest(last=last):
                earlier = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=rounds)
                self.assertEqual(self.design_line_values(earlier)[-1], last, "scope: the last design reviewer line of the earlier record")
                rc, out, err = self.run_args(*self.design_only_argv(), host=self.chain_host(earlier))
                if last == "PASS":
                    self.assert_accepted(rc, out, err)
                else:
                    self.assert_refused_naming_design(rc, out, err)

    def run_after_a_design_line_chain(self, verdict):
        """-> (rc, out, err) of a record with no round line after an earlier record whose last design reviewer line is `verdict`, through a
        second record with no round line at FIX_HEAD, which holds no design reviewer line. The second's fix verifier PASSes at REVIEW_OLD_HEAD."""
        earlier = tm.record_text(head=tm.REVIEW_OLD_HEAD, rounds=("Round 1: reviewer, sonnet, FAIL", f"Round 1: design-reviewer, opus, {verdict}"))
        second = tm.record_text(head=self.FIX_HEAD, rounds=(), fix=(tm.fix_verifier_line(head=tm.REVIEW_OLD_HEAD, verdict="PASS"),))
        self.assertEqual(tm.record_verdict(self, earlier, head=tm.REVIEW_OLD_HEAD)[0], "open", "scope: the earlier record must read open on its own")
        self.assertEqual(self.design_line_values(second), [], "scope: the second record holds no design reviewer line, so only the walk reaches the earlier one")
        argv = self.review_argv(fix=f"{self.FIX_HEAD}:reviewer:{merge.REVIEW_FIX_GUARD_MODEL}:PASS")
        for body in (earlier, second):
            tm.parse_text(self, body)
        # the second record's fix verifier is the newest one, so the live head is read as a plain commit: listed with no parents
        host = self.record_host(*(tm.review_comment(i, 7, body) for i, body in enumerate((earlier, second), 1)), head=self.head(), commits={self.head(): []})
        return self.run_args(*argv, host=host)

    def test_a_fix_verifier_only_record_after_a_design_line_fail_through_another_is_refused(self):
        # A record with no round line that follows another such record is refused too: the refusal walks back through records with no design
        # reviewer line to the last one that has such a line, as the reader does. The control below changes only the earlier design line.
        rc, out, err = self.run_after_a_design_line_chain("FAIL")
        self.assert_refused_naming_design(rc, out, err)

    def test_a_fix_verifier_only_record_after_a_design_line_pass_through_another_is_accepted(self):
        # Control for the refusal above: the earlier record's last design reviewer line is PASS, so the walk stops there and the same record is accepted.
        rc, out, err = self.run_after_a_design_line_chain("PASS")
        self.assert_accepted(rc, out, err)

class ReviewFixAfterRoundThree(tm.ReviewEnv):
    """The chain of one change: a failed first round (haiku), a failed second round (sonnet), a passing third round (sonnet, net value
    zero), then a sonnet fix check that PASSes at a later head. A fix check after a passing last round is accepted, as a fix after a merge of main
    is (owner, page item 741, 14:01 CST). Each record is built with record_text() and read back by review_state at its own head."""

    R1, R2, R3 = "96" * 20, "64" * 20, "a9" * 20  # the heads of rounds 1 to 3: 40 hex, distinct from every other head here
    FIX = "ba" * 20  # the live head after the fix diff; the fix check's reviewed head is R3
    FIXED_MODEL = merge.REVIEW_FIX_GUARD_MODEL

    ROUNDS_ONE_TO_THREE = ("Round 1: reviewer, haiku, FAIL", "Round 2: reviewer, sonnet, FAIL", "Round 3: reviewer, sonnet, PASS")
    ROUND_ARGV = ("--round", "1:reviewer:haiku:FAIL", "--round", "2:reviewer:sonnet:FAIL", "--round", "3:reviewer:sonnet:PASS", "--net-value", "zero")

    def round_records(self):
        """The records of the first three rounds, oldest first. The third round's record repeats the first two, as a fresh full review at a head
        that moved after the second round did (decision pr-review-record)."""
        return [tm.record_text(head=self.R1, rounds=("Round 1: reviewer, haiku, FAIL",)),
                tm.record_text(head=self.R2, rounds=("Round 1: reviewer, haiku, FAIL", "Round 2: reviewer, sonnet, FAIL")),
                tm.record_text(head=self.R3, rounds=self.ROUNDS_ONE_TO_THREE, net="zero")]

    def chain_pulls(self, *bodies, head=FIX, commits=None):
        """Pull request 7 at `head`, with the review comments `bodies`, oldest first. The bodies are not parsed here: whether the merge tool reads
        them is what each case measures, so a refusal names the tool's reading and never a fixture's."""
        return self.record_host(*(tm.review_comment(i, 7, body) for i, body in enumerate(bodies, 1)), head=head, commits=commits or {})

    def record_argv(self, head, *extra):
        """The argv of `--review-record` for this change: the head, then `extra`."""
        return ["7", "--review-record", "--head", head, *extra]

    def fix_argv(self, reviewed, verdict="PASS", head=FIX):
        """The argv of a sonnet fix check whose fix diff starts at `reviewed`, written for the head `head`."""
        return self.record_argv(head, "--fix-check", f"{reviewed}:reviewer:{self.FIXED_MODEL}:{verdict}")

    def test_round_three_then_a_fix_verifier_pass_is_accepted_and_reads_done(self):
        r1, r2, r3 = self.round_records()
        rc, out, err = self.run_args(*self.record_argv(self.R3, *self.ROUND_ARGV), host=self.chain_pulls(r1, r2, head=self.R3))
        self.assertEqual(rc, 0, "round 3 after a failed round 2 was refused:\n" + out + err)
        self.assertEqual(tm.record_state(self, tm.posted_body(self, out), head=self.R3), "done", "the printed round 3 does not read done")
        rc, out, err = self.run_args(*self.fix_argv(self.R3), host=self.chain_pulls(r1, r2, r3))
        self.assertEqual(rc, 0, "a fix check PASS after a passing round 3 was refused:\n" + out + err)
        body = tm.posted_body(self, out)
        self.assertEqual(tm.parse_text(self, body)["fix"], (self.R3, "reviewer", self.FIXED_MODEL, "PASS"), "the printed fix check line is not the one given")
        self.assertEqual(tm.record_state(self, body, head=self.FIX), "done", "the printed fix check does not read done at the live head")

    def test_a_fix_verifier_fail_after_a_passing_round_three_is_printed_and_leaves_the_pull_request_open(self):
        rc, out, err = self.run_args(*self.fix_argv(self.R3, verdict="FAIL"), host=self.chain_pulls(*self.round_records()))
        self.assertEqual(rc, 0, "a failed fix check after a passing round 3 was refused:\n" + out + err)
        state, why = tm.record_verdict(self, tm.posted_body(self, out), head=self.FIX)
        self.assertEqual(state, "open", "a failed fix check after a passing round 3 does not leave the pull request open")
        self.assertIn("fix verifier failed", why)

    def test_a_fix_verifier_whose_reviewed_head_is_not_the_newest_record_head_is_refused(self):
        bodies = self.round_records()
        for reviewed in (self.R2, self.R1, "2e" * 20):
            with self.subTest(reviewed=reviewed):
                rc, out, err = self.run_args(*self.fix_argv(reviewed), host=self.chain_pulls(*bodies))
                self.assertEqual(rc, 2, f"a fix check starting at {reviewed[:9]}, not the newest record's head, was not refused:\n" + out + err)
                self.assertEqual(out, "", "a refused fix check printed to stdout")
                self.assertIn("--fix-check", err, "the refusal does not name --fix-check")
                self.assertNotIn("Traceback", err)

    def test_a_second_fix_verifier_chained_after_a_passing_fix_verifier_is_accepted(self):
        first_live = "ca" * 20  # the head the first fix check was written for; the second fix check's fix diff starts here
        first = tm.record_text(head=first_live, rounds=(), fix=(tm.fix_verifier_line(head=self.R3),))
        host = self.chain_pulls(*self.round_records(), first, commits={self.FIX: [first_live]})
        rc, out, err = self.run_args(*self.fix_argv(first_live), host=host)
        self.assertEqual(rc, 0, "a second fix check after a passing fix check was refused:\n" + out + err)
        self.assertEqual(tm.record_state(self, tm.posted_body(self, out), head=self.FIX), "done", "the printed second fix check does not read done")

class ReviewKindMisfits(unittest.TestCase):
    """merge.kind_misfits(kind, files): the sorted paths that break the kind, over the (path, status, additions) triples of the diff. docs-only:
    each path that is not a doc, a .md under docs/ or the root README.md (merge.is_doc), and the model record, which is a doc the kind still
    excludes. Any other root .md, CLAUDE.md included, is no doc. normal and no kind: none."""

    def test_normal_owes_no_kind_check(self):
        self.assertEqual(tm.review_fn(self, "kind_misfits")("normal", [("hooks/a.py", "modified", 4), ("x.py", "removed", 0)]), [])

    def test_docs_only_names_each_path_that_is_not_a_doc_sorted(self):
        files = [("lint/x.py", "modified", 2), ("docs/a.md", "modified", 1), ("hooks/y.txt", "modified", 0), ("docs/b.md", "removed", 0),
                 ("CLAUDE.md", "modified", 1), ("GLOSSARY.md", "modified", 2), ("README.md", "modified", 0)]
        self.assertEqual(tm.review_fn(self, "kind_misfits")("docs-only", files), ["CLAUDE.md", "GLOSSARY.md", "hooks/y.txt", "lint/x.py"])

    def test_a_clean_diff_and_an_empty_one_name_nothing(self):
        kind_misfits = tm.review_fn(self, "kind_misfits")
        self.assertEqual(kind_misfits("docs-only", [("docs/a.md", "modified", 1), ("docs/b.md", "added", 3)]), [])
        self.assertEqual(kind_misfits("docs-only", []), [])

    def test_the_model_record_is_a_misfit_for_docs_only(self):
        # The model record is a .md under docs/, so is_doc reads it as a doc. Its round rows set each reviewer's model and its review row the done rule,
        # so a docs-only change that edits it breaks the kind. Scope first: the file is at its path, and is_doc reads it as a doc, so only the record's own rule can name it.
        record = "docs/decisions/agent-model-cap.md"
        self.assertTrue(os.path.isfile(os.path.join(os.path.dirname(HERE), *record.split("/"))), f"{record} is not a file of this repo")
        self.assertTrue(tm.review_fn(self, "is_doc")(record), f"{record} is not a doc by is_doc, so the case proves nothing about the model record")
        self.assertEqual(tm.review_fn(self, "kind_misfits")("docs-only", [(record, "modified", 2), ("docs/a.md", "modified", 1)]), [record],
                         f"{record} is the model record, which a docs-only change must not edit: it is a misfit for the kind")

class ReviewKindEnv(tm.ReviewEnv):
    """The docs-only cases' one home: the record's argv at the feature branch's head (the fake host reports it as live), and the refusal's shape."""

    def review_argv(self, kind=None):
        """The argv with --kind only when a kind is given. A docs-only change owes no round; any other change owes the first round."""
        kind_flags = ("--kind", kind) if kind is not None else ()
        rounds = () if kind == "docs-only" else ("--round", "1:reviewer:sonnet:PASS")
        return ("7", "--review-record", "--head", self.head(), *kind_flags, *rounds)

    def assert_refused(self, rc, out, err, *paths, holds="Kind"):
        """A refusal: rc 1, nothing printed on stdout, and stderr names each path and holds `holds`."""
        self.assertEqual(rc, 1, f"a changed path was not refused ({holds}):\n" + out + err)
        self.assertEqual(out, "", "a refused record was printed")
        for path in paths:
            self.assertIn(path, err)
        self.assertIn(holds, err)

class ReviewDocsOnlyDiff(ReviewKindEnv):
    """`--kind docs-only` prints the record only when every changed path is a doc: a .md under docs/, or the root README.md, matched without
    regard to letter case and never stripped (decision docs-only-prs-skip-review). Any other path, a rule, skill or agent file and any other root
    .md included, refuses the record and is named, whatever folder it is in. The refusal is the one check: no guard path list is read."""

    def run_docs(self, *paths):
        """-> (rc, stdout, stderr) of a docs-only record for pull request 7 whose changed paths are `paths`, each modified with no added line."""
        self.host.changed = [(p, "modified", 0) for p in paths]
        return self.run_args(*self.review_argv("docs-only"))

    def assert_docs_refused(self, rc, out, err, *paths):
        """A docs-only record that names a path which is not a doc: rc 1, no record on stdout, the Kind reason on stderr, each path named."""
        self.assertEqual(rc, 1, "docs-only record not refused: a path that is not a doc printed the record\n" + out + err)
        self.assertEqual(out, "", "the refused docs-only record printed on stdout")
        self.assertIn("Kind", err, "the refusal does not hold on Kind\n" + err)
        for path in paths:
            self.assertIn(path, err, f"the refusal does not name {path}")

    def assert_docs_printed(self, rc, out, err):
        """A docs-only record that prints: exit 0, and the record on stdout reads docs-only."""
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(tm.parse_text(self, tm.posted_body(self, out))["kind"], "docs-only", "the printed record is not docs-only")

    def test_a_root_markdown_file_other_than_the_readme_refuses_the_docs_only_record(self):
        # The one root .md that is a doc is README.md (merge.is_doc). CLAUDE.md, a rules file, and GLOSSARY.md are non-docs, so each is named.
        for root in ("CLAUDE.md", "GLOSSARY.md"):
            with self.subTest(path=root):
                rc, out, err = self.run_docs("docs/a.md", root)
                self.assert_docs_refused(rc, out, err, root)
                self.assertNotIn("docs/a.md", err, "the refusal names a doc, which is no offending path")

    def test_a_rule_file_under_a_folder_refuses_the_docs_only_record(self):
        self.assert_docs_refused(*self.run_docs(".claude/CLAUDE.md"), ".claude/CLAUDE.md")

    def test_an_output_style_file_refuses_the_docs_only_record(self):
        self.assert_docs_refused(*self.run_docs("output-styles/x.md"), "output-styles/x.md")

    def test_a_claude_rules_file_refuses_the_docs_only_record(self):
        self.assert_docs_refused(*self.run_docs(".claude/rules/hooks.md"), ".claude/rules/hooks.md")

    def test_a_skill_file_refuses_the_docs_only_record(self):
        self.assert_docs_refused(*self.run_docs("skills/waiting-page/SKILL.md"), "skills/waiting-page/SKILL.md")

    def test_an_agent_file_refuses_the_docs_only_record(self):
        self.assert_docs_refused(*self.run_docs("agents/builder.md"), "agents/builder.md")

    def test_a_readme_in_a_folder_refuses_the_docs_only_record(self):
        # Only the root README.md is a doc. A README in a folder is not under docs/ either.
        self.assert_docs_refused(*self.run_docs("skills/README.md"), "skills/README.md")

    def test_a_leading_space_refuses_the_docs_only_record(self):
        # A space is part of the name, so " docs/a.md" is not under docs/. The old check reads it as a doc, since it ends in .md.
        self.assert_docs_refused(*self.run_docs(" docs/a.md"), " docs/a.md")

    def test_a_trailing_space_refuses_the_docs_only_record(self):
        # Green on the old code too, which refuses it for not ending in .md. It guards a future strip of the path.
        self.assert_docs_refused(*self.run_docs("docs/a.md "), "docs/a.md ")

    def test_a_rename_from_a_non_doc_refuses_the_docs_only_record(self):
        # A rename's old path is a change to that file too, so the non-doc the rename left is named.
        self.host.changed = [("docs/x.md", "renamed", 0), (".claude/CLAUDE.md", "removed", 0)]
        rc, out, err = self.run_args(*self.review_argv("docs-only"))
        self.assert_docs_refused(rc, out, err, ".claude/CLAUDE.md")

    def test_a_markdown_file_under_hooks_is_no_doc(self):
        # Unit level: the refusal names the path, so the kind's own rule is read from merge.kind_misfits. A hooks README is no doc.
        kind_misfits = tm.review_fn(self, "kind_misfits")
        for path in ("hooks/README.md", "hooks/precompact_handoff_prompt.md"):
            with self.subTest(path=path):
                self.assertEqual(kind_misfits("docs-only", [(path, "modified", 0)]), [path], f"{path} is a doc under the docs-only rule")

    def test_an_upper_case_docs_md_prints_the_record(self):
        # Red on the old code, which tests endswith(".md") case-sensitively and refuses DOCS/Notes.MD. The rule ignores letter case.
        rc, out, err = self.run_docs("DOCS/Notes.MD")
        self.assertEqual(rc, 0, "an upper-case doc was refused: the docs-only rule must ignore letter case\n" + out + err)
        self.assertEqual(tm.parse_text(self, tm.posted_body(self, out))["kind"], "docs-only", "the printed record is not docs-only")

    def test_a_docs_md_prints_the_record(self):
        self.assert_docs_printed(*self.run_docs("docs/a.md"))

    def test_the_root_readme_alone_prints_the_record(self):
        self.assert_docs_printed(*self.run_docs("README.md"))

    def test_a_docs_md_beside_a_records_file_prints_the_record(self):
        self.assert_docs_printed(*self.run_docs("docs/decisions/x.md", "docs/records.md"))

    def test_an_empty_diff_prints_the_record(self):
        # The empty state: no changed path, so no path that is not a doc.
        self.assert_docs_printed(*self.run_docs())

class ReviewFiles(ReviewKindEnv):
    """The docs-only kind reads the files through the real Host.pr_files, so a rename counts by both its names and every page of the list is
    read. These cases run merge over PullsHost in count mode: its gh answers the REST routes that the real Host reads."""

    def run_record(self, files, kind="docs-only", files_error=None, changed=None):
        """The record of pull request 7 with `kind` (docs-only by default: the one kind that reads the files list, so every case here reads it)."""
        host = tm.PullsHost([tm.batch_pull(7, tm.REVIEW_HEAD)], {}, count_gh=True, files=files, files_error=files_error, changed_files=changed)
        kind_flags = ("--kind", kind) if kind is not None else ()
        return self.run_args("7", "--review-record", "--head", tm.REVIEW_HEAD, *kind_flags, "--round", "1:reviewer:sonnet:PASS", host=host)

    def test_a_docs_only_rename_out_of_hooks_refuses_by_its_old_name(self):
        self.assert_refused(*self.run_record([tm.pr_file("docs/moved.md", previous="hooks/moved.md", status="renamed")], kind="docs-only"),
                            "hooks/moved.md")

    def test_a_docs_only_move_into_hooks_refuses(self):
        self.assert_refused(*self.run_record([tm.pr_file("hooks/new.py", previous="docs/old.py", status="renamed")], kind="docs-only"), "hooks/new.py")

    def test_a_docs_only_rename_of_md_files_prints_the_record(self):
        rc, out, err = self.run_record([tm.pr_file("docs/new.md", previous="docs/old.md", status="renamed")], kind="docs-only")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(tm.parse_text(self, tm.posted_body(self, out))["kind"], "docs-only")

    def test_a_pr_with_no_files_prints_the_docs_only_record(self):
        rc, out, err = self.run_record([])
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(tm.parse_text(self, tm.posted_body(self, out))["kind"], "docs-only")

    def test_a_docs_only_hit_on_the_last_of_three_pages_refuses(self):
        # 250 files: GitHub pages them 100 to a page, so the non-doc sits on the third page
        files = [tm.pr_file(f"docs/page-{i}.md") for i in range(249)] + [tm.pr_file("hooks/last.py")]
        self.assert_refused(*self.run_record(files, kind="docs-only"), "hooks/last.py")

    def test_a_failed_files_read_exits_one_and_prints_no_record(self):
        rc, out, err = self.run_record([], files_error="gh: Resource not accessible by integration (HTTP 403)")
        self.assertEqual(rc, 1, "a failed files read did not stop the record:\n" + out + err)
        self.assertNotIn(tm.REVIEW_MARKER, out)
        self.assertIn("pulls/7/files", err)

    def test_a_files_list_shorter_than_the_changed_count_refuses_the_record(self):
        # the pull request says two files changed and its list holds one: the record would miss the other, so no record is printed
        rc, out, err = self.run_record([tm.pr_file("README.md")], changed=2)
        self.assertEqual(rc, 1, "a short files list did not stop the record:\n" + out + err)
        self.assertEqual(out, "", "a short files list printed a record")
        self.assertIn("changed files", err)

    def test_a_files_list_with_the_changed_count_prints_the_record(self):
        rc, out, err = self.run_record([tm.pr_file("README.md"), tm.pr_file("docs/a.md")], changed=2)
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(tm.parse_text(self, tm.posted_body(self, out))["kind"], "docs-only")

class ReviewHostFiles(unittest.TestCase):
    """merge.Host.pr_files(n, changed) and Host.pr(n) over the real Host and a scripted gh. pr_files reads pulls/<n>/files page by page, one call per page of 100, as
    (path, status, additions) triples: each filename with its status and the lines it adds, and for a rename also its previous_filename as
    removed with 0 additions. The list must hold `changed` file entries, the pull request's changed_files count, or it is a Stop. GitHub caps
    the list at 3000 entries. A failed read is a Stop."""

    def host(self, files=None, files_error=None, changed_files=None):
        return tm.PullsHost([tm.batch_pull(7, tm.REVIEW_HEAD)], {}, count_gh=True, files=files, files_error=files_error, changed_files=changed_files)

    def test_lists_each_filename_with_its_status_and_additions(self):
        fn = pr_files_of(self, self.host([tm.pr_file("hooks/a.py", additions=3), tm.pr_file("README.md", additions=0)]))
        self.assertEqual(sorted(fn(7, 2)), [("README.md", "modified", 0), ("hooks/a.py", "modified", 3)])

    def test_an_entry_with_no_additions_key_counts_zero(self):
        # the API entry may leave additions out: the path then counts as adding nothing
        fn = pr_files_of(self, self.host([{"filename": "a.py", "status": "modified"}]))
        self.assertEqual(fn(7, 1), [("a.py", "modified", 0)], "a file entry with no additions key must count 0 additions")

    def test_a_rename_lists_its_new_path_and_its_old_path_as_removed(self):
        # one rename is one changed file: the count is 1, and the two tuples are not two entries. The old path adds nothing.
        fn = pr_files_of(self, self.host([tm.pr_file("docs/moved.md", previous="hooks/moved.md", status="renamed", additions=2)]))
        self.assertEqual(sorted(fn(7, 1)), [("docs/moved.md", "renamed", 2), ("hooks/moved.md", "removed", 0)])

    def test_no_files_is_an_empty_list(self):
        self.assertEqual(pr_files_of(self, self.host([]))(7, 0), [])

    def test_every_page_is_read(self):
        # 250 files: GitHub pages them 100 to a page, so the list takes three reads, one per page. A file on the middle page adds 5 lines, and
        # the rename on the last page adds 2, so additions are read from every page. The rename's old path adds nothing.
        names = [f"docs/p{i}.md" for i in range(249)]
        added = {"docs/p150.md": 5}
        host = self.host([tm.pr_file(n, additions=added.get(n, 0)) for n in names]
                         + [tm.pr_file("docs/moved.md", previous="hooks/moved.md", status="renamed", additions=2)])
        want = sorted([(n, "modified", added.get(n, 0)) for n in names] + [("docs/moved.md", "renamed", 2), ("hooks/moved.md", "removed", 0)])
        self.assertEqual(sorted(pr_files_of(self, host)(7, 250)), want, "every filename and every previous_filename, from every page")
        self.assertEqual(host.gh_calls, ["pulls/7/files"] * 3, "one read per page of 100: 250 files are three pages")

    def test_a_short_list_is_a_stop_that_names_the_changed_files(self):
        fn = pr_files_of(self, self.host([tm.pr_file("hooks/a.py")]))
        with self.assertRaises(merge.Stop) as cm:
            fn(7, 2)
        self.assertIn("changed files", str(cm.exception))

    def test_a_rename_is_one_entry_so_a_count_of_two_is_short(self):
        # the rename gives two tuples but one file entry: a count of two names a file the list does not hold, however many tuples it gives
        fn = pr_files_of(self, self.host([tm.pr_file("docs/moved.md", previous="hooks/moved.md", status="renamed")]))
        with self.assertRaises(merge.Stop) as cm:
            fn(7, 2)
        self.assertIn("changed files", str(cm.exception))

    def test_a_list_capped_at_githubs_3000_entries_is_a_stop_under_a_larger_count(self):
        # GitHub stops the list at 3000 entries. A pull request that changed 3001 files cannot be read in full, so the record stops
        fn = pr_files_of(self, self.host([tm.pr_file(f"docs/f{i}.md") for i in range(3000)]))
        with self.assertRaises(merge.Stop) as cm:
            fn(7, 3001)
        self.assertIn("changed files", str(cm.exception))

    def test_a_full_list_of_3000_passes_at_its_count(self):
        fn = pr_files_of(self, self.host([tm.pr_file(f"docs/f{i}.md") for i in range(3000)]))
        self.assertEqual(len(fn(7, 3000)), 3000)

    def test_the_pr_read_carries_its_changed_files_count(self):
        # the count is the read's own field: 5 here, though the list holds 2 entries, so Host.pr does not count the list
        info = self.host([tm.pr_file("a.md"), tm.pr_file("b.md")], changed_files=5).pr(7)
        self.assertEqual(info.get("changed_files"), 5, "merge.Host.pr must return changed_files, the count the pull request read gives")

    def test_a_failed_read_is_a_stop(self):
        fn = pr_files_of(self, self.host(files_error="gh: Resource not accessible by integration (HTTP 403)"))
        with self.assertRaises(merge.Stop):
            fn(7, 1)

class ReviewFileReads(tm.ReviewEnv):
    """`--review-record` makes two gh reads when it takes no --kind: the pull request, then its comments (issues/comments). It reads the files list
    (pulls/7/files, one page up to 100 files) only for --kind docs-only, which checks every path. They are counted at the one seam every call goes
    through (PullsHost in count mode), as ReviewedList (merge/test_merge_pr_ledger.py) counts its reads."""

    def test_the_record_makes_two_gh_reads_without_a_kind_and_three_with_docs_only(self):
        # a PR of 100 files is one page, so its whole list is still one read: three reads for any PR of up to 100 docs
        hundred = [tm.pr_file(f"docs/f{i}.md") for i in range(100)]
        for kind, files, want in ((None, None, ["pulls/7", "issues/comments"]),
                                  ("docs-only", [tm.pr_file("docs/a.md")], ["pulls/7", "pulls/7/files", "issues/comments"]),
                                  ("docs-only", hundred, ["pulls/7", "pulls/7/files", "issues/comments"])):
            with self.subTest(kind=kind, files=len(files) if files else 0):
                host = tm.PullsHost([tm.batch_pull(7, tm.REVIEW_HEAD)], {}, count_gh=True, files=files)
                kind_flags = ("--kind", kind) if kind is not None else ()
                rc, out, err = self.run_args("7", "--review-record", "--head", tm.REVIEW_HEAD, *kind_flags, "--round", "1:reviewer:sonnet:PASS",
                                             host=host)
                self.assertEqual(rc, 0, out + err)  # the record printed, so the reads ran to the end
                self.assertEqual(tm.parse_text(self, tm.posted_body(self, out))["kind"], kind or "normal")
                self.assertEqual(host.gh_calls, want, "the record's gh reads, in order")


class ReviewFixSonnet(tm.ReviewEnv):
    """Every fix check runs on Sonnet, on every change (owner item 444 a). A fix check on another model, such as Haiku, reads open
    on every record, and `--review-record` refuses to write one (exit 2) with a remedy that names sonnet. A Sonnet fix check, whatever its
    letter case, reads as it always has. Records are built with record_text() and read with record_verdict(); the write path runs through
    merge.main, so each case reaches the rule in the real code."""

    OTHER_MODEL = "haiku"  # a fix check model that is not merge.REVIEW_FIX_GUARD_MODEL, so it is refused on every record
    LOOKALIKE_MODEL = "claude-sonnet-5-5"  # contains the sonnet name, so a substring match passes it and only the exact compare refuses it
    REFUSED_MODELS = (OTHER_MODEL, LOOKALIKE_MODEL)  # each is refused on every record
    MODEL_REFUSAL = f"the fix verifier must run on {merge.REVIEW_FIX_GUARD_MODEL}"  # the phrase review_state gives as the why of a model refusal
    ROUND_SETS = (("Round 1: reviewer, sonnet, FAIL",), ("Round 1: reviewer, sonnet, FAIL", "Round 2: reviewer, sonnet, FAIL"),
                  tm.REVIEW_PASS, tm.REVIEW_FAILED_THREE)  # the record shapes a fix verifier can follow, each with net value not owed

    def fix_verdict(self, rounds, fix_model, net="not owed"):
        return tm.record_verdict(self, tm.record_text(rounds=rounds, net=net, fix=(tm.fix_verifier_line(model=fix_model),)))

    def review_flags(self, fix_model):
        """The review flags for a normal change with a failed first review, and a fix check PASS on `fix_model` from the earlier head."""
        return ("--round", "1:reviewer:sonnet:FAIL", "--head", self.head(),
                "--fix-check", f"{tm.REVIEW_OLD_HEAD}:reviewer:{fix_model}:PASS")

    def earlier_host(self):
        """ReviewFixFlag's shared step: the live head, with one earlier record that reviewed the fix base and has no fix line."""
        return ReviewFixFlag.earlier_host(self)

    def test_a_fix_pass_on_another_model_reads_open_not_done(self):
        # The model refusal is asserted in the why, not only the open state. Without the model rule, this PASS reads done,
        # so the state also catches the rule being deleted.
        for model in self.REFUSED_MODELS:
            for rounds in self.ROUND_SETS:
                with self.subTest(model=model, rounds=rounds):
                    state, why = self.fix_verdict(rounds, model)
                    self.assertEqual(state, "open", f"a {model} fix check PASS must not read done: {why!r}")
                    self.assertIn(self.MODEL_REFUSAL, why, f"a {model} fix check PASS is not refused on its model: {why!r}")

    def test_a_sonnet_fix_pass_is_not_refused_by_the_model_rule(self):
        # Pins the model part only, so the state is not asserted here. The haiku verdict is the control: it must carry the model refusal,
        # or the sonnet check proves nothing.
        for rounds in self.ROUND_SETS:
            with self.subTest(rounds=rounds):
                _, haiku_why = self.fix_verdict(rounds, self.OTHER_MODEL)
                self.assertIn(self.MODEL_REFUSAL, haiku_why, "the haiku control lost the model refusal, so this case proves nothing:\n" + haiku_why)
                _, why = self.fix_verdict(rounds, merge.REVIEW_FIX_GUARD_MODEL)
                self.assertNotIn(self.MODEL_REFUSAL, why, f"a sonnet fix check gets the model refusal: {why!r}")

    def test_a_sonnet_fix_pass_reads_done(self):
        # control: the same record on Sonnet reads done, so the open state above comes from the model and not the record
        state, why = self.fix_verdict(("Round 1: reviewer, sonnet, FAIL",), merge.REVIEW_FIX_GUARD_MODEL)
        self.assertEqual(state, "done", f"a Sonnet fix check PASS must read done: {why!r}")

    def remedy_names_sonnet(self, model, text):
        # The refused model's own name holds "sonnet", so it is taken out before the check: only the remedy can satisfy it.
        return merge.REVIEW_FIX_GUARD_MODEL in text.replace(model, "")

    def test_a_fix_verifier_on_another_model_is_refused_and_names_sonnet(self):
        for model in self.REFUSED_MODELS:
            with self.subTest(model=model):
                rc, out, err = self.run_args("7", "--review-record", *self.review_flags(model), host=self.earlier_host())
                self.assertEqual(rc, 2, f"a {model} fix check was written, not refused:\n" + out + err)
                self.assertNotIn("Traceback", err)
                self.assertNotIn(tm.REVIEW_MARKER, out, f"a refused {model} fix check still printed a record")
                self.assertTrue(self.remedy_names_sonnet(model, out + err), "the refusal does not name sonnet as the model to use:\n" + out + err)

    def test_a_sonnet_fix_verifier_prints_the_record(self):
        # control: the same flags on Sonnet are written, with the fix line the record reads back
        rc, out, err = self.run_args("7", "--review-record", *self.review_flags(merge.REVIEW_FIX_GUARD_MODEL), host=self.earlier_host())
        self.assertEqual(rc, 0, "a Sonnet fix check was refused:\n" + out + err)
        self.assertIn(tm.fix_verifier_line(model=merge.REVIEW_FIX_GUARD_MODEL), tm.posted_body(self, out).splitlines())

    # The model in the spelling a person may type. Built from the constant, so the cases follow the model name when it changes.
    MIXED_CASE_MODEL = merge.REVIEW_FIX_GUARD_MODEL.capitalize()

    def test_a_mixed_case_sonnet_fix_pass_reads_like_lowercase(self):
        # Pins letter case only. The state is not asserted: owner item 402 a owes a third review on a change.
        rounds = ("Round 1: reviewer, sonnet, FAIL",)
        lower = self.fix_verdict(rounds, merge.REVIEW_FIX_GUARD_MODEL)  # control: the lowercase model is not refused
        self.assertNotIn(self.MODEL_REFUSAL, lower[1], f"the lowercase control is refused on the model, so the case proves nothing: {lower[1]!r}")
        mixed = self.fix_verdict(rounds, self.MIXED_CASE_MODEL)
        self.assertEqual(mixed, lower, f"a {self.MIXED_CASE_MODEL} fix check PASS reads differently from lowercase")

    def test_a_mixed_case_sonnet_fix_verifier_is_accepted_and_printed(self):
        # control: the letter-case match reads done as the lowercase model does, and the record is printed
        state, why = self.fix_verdict(("Round 1: reviewer, sonnet, FAIL",), self.MIXED_CASE_MODEL)
        self.assertEqual(state, "done", f"a {self.MIXED_CASE_MODEL} fix check PASS must read done: {why!r}")
        rc, out, err = self.run_args("7", "--review-record", *self.review_flags(self.MIXED_CASE_MODEL), host=self.earlier_host())
        self.assertEqual(rc, 0, f"--review-record refused a {self.MIXED_CASE_MODEL} fix check:\n" + out + err)
        self.assertIn(tm.fix_verifier_line(model=self.MIXED_CASE_MODEL), tm.posted_body(self, out).splitlines())


if __name__ == "__main__":
    unittest.main()
