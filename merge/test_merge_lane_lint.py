#!/usr/bin/env python3
"""Lane lint cases of the merge tool (decision merge-split-by-family): the classes that run `merge --lane-lint`, or pass it to a
refusal, moved out of merge/test_merge.py. Their bodies are unchanged.

Run: python3 merge/test_merge_lane_lint.py
One class: python3 merge/test_merge_lane_lint.py NoneLaneLint

The fixtures stay in merge/test_merge.py, the one home. A TestCase there is read here as `tm.<name>` and never bound by name, so this
file collects only the classes below. Helpers and constants come from test_merge by name.
Cost: the same process as test_merge.py, with its import-time setup.
"""
import contextlib
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import merge  # noqa: E402  merge/merge.py: the tool under test, the same module object test_merge.py patches
import test_merge as tm  # noqa: E402  the fixtures (merge/test_merge.py): bases and helpers, one home
from test_merge import (  # noqa: E402
    CONFIG, LINT_STATES, MAILAUDIT_CHECK, OLD_PARSER_ERRORS, PullsHost, REPLACES_BODY, REPLACES_SOURCE, REQUIRED_CHECK,
    REVIEW_HEAD, REVIEW_OLD_HEAD, REVIEW_PASS, ReleaseHost, RepoDirRuns, ScopedRepo, SOURCE_HEAD, TOUCH_CASE_A, TOUCH_CASE_B,
    TOUCH_FIX, TOUCH_GUARD, TOUCH_NONE, TOUCH_RUN, TOUCH_UNKNOWN, TouchesHost, batch_pull, check_run_reads, checkout_key,
    cost_host, draft_row, failed_case, fix_verifier_line, green, hex_head, incident_host, lint_body, put, put_base_config,
    record, record_of, record_state, record_text, review_comment, run_jobs, second_checkout, sh, touch_file, touch_head,
    touch_pull, unit_failed_line,
)


class NoneLaneLint(ScopedRepo, tm.CloudSession):
    """`merge --lane-lint <pr>` under merge.requiredChecks "none" (decision private-repos-no-ci: a repo with no CI names no check). The config is
    written to origin's main, so the lint reads "none" as a run in production does. A lane head with no check run has no touched job, so the
    lint reads no draft run and the local lint decides. A case scripts the head's check runs (FakeHost.draft_rows, read by the real judge) and the
    local lint's answer (merge.ci_job_run, LINT_STATES)."""

    def lane_head(self, required, rows):
        """Write the base's config with requiredChecks `required`, then script the lane head's check runs as `rows` ([] is a head with no check run).
        -> the head's sha, read after the base's merge into the lane (head_takes_base)."""
        put_base_config(self, json.dumps(dict(CONFIG, merge=dict(CONFIG["merge"], requiredChecks=required))))
        head = self.head("feat")
        self.host.draft_rows = {head: rows}
        return head

    @contextlib.contextmanager
    def local_lint_answers(self, state):
        """merge.ci_job_run answers the local lint with LINT_STATES[state]. The lint tree lives in this run's folder. Yields each call's arguments."""
        calls = []

        def answer(wt, *args, **kw):
            calls.append(args)
            return LINT_STATES[state]
        with unittest.mock.patch.object(merge, "ci_job_run", side_effect=answer), \
                unittest.mock.patch.object(tempfile, "tempdir", self.run_dir):
            yield calls

    def lane_lint_run(self):
        """`merge --lane-lint 7` as a local run, with CLAUDE_CODE_REMOTE unset. -> (rc, stdout and stderr together)."""
        rc, out, err = self.run_main("--lane-lint", "7", CLAUDE_CODE_REMOTE=None)
        return rc, out + err

    def test_a_lane_head_with_no_check_run_under_none_takes_the_lint_and_posts_its_pass(self):
        head = self.lane_head("none", [])
        self.assertFalse(merge.is_integration_pr(self.host.pr(7)), "precondition: pull request 7 is an integration PR, so the lane path does not run")
        with self.local_lint_answers("pass") as calls:
            rc, text = self.lane_lint_run()
        self.assertEqual(check_run_reads(self.host.draft_reads), [], "under requiredChecks none, the lane lint read the check runs of the head for a touched job")
        self.assertEqual(len(calls), 1, "the local lint ran %d times, want once: %s" % (len(calls), text))
        self.assertEqual(rc, 0, text)
        self.assertEqual(len([line for line in text.splitlines() if line.startswith("PASS:")]), 1, text)
        self.assertEqual(self.host.posted, [(7, lint_body(head))], "the lane lint did not post its PASS comment on #7 at the head")

    def test_a_lane_head_whose_touched_job_passed_under_none_takes_the_lint_and_posts_its_pass(self):  # control: green on the old code
        head = self.lane_head("none", [draft_row("touched")])
        with self.local_lint_answers("pass") as calls:
            rc, text = self.lane_lint_run()
        self.assertEqual(len(calls), 1, "the local lint ran %d times, want once: %s" % (len(calls), text))
        self.assertEqual(rc, 0, text)
        self.assertEqual(self.host.posted, [(7, lint_body(head))], "the lane lint did not post its PASS comment on #7 at the head")

    def test_a_lane_head_with_no_check_run_under_first_proof_reads_no_draft_run_and_posts_its_pass(self):
        """The lane lint's draft-run read is skipped for a repo with CI on its base, as under none (decision merge-needs-current-base): the one
        proof of the head is the lane's own lint, so a draft run that the lint does not wait on is never read."""
        head = self.lane_head("first-proof", [])
        with self.local_lint_answers("pass") as calls:
            rc, text = self.lane_lint_run()
        self.assertEqual(check_run_reads(self.host.draft_reads), [], "under first-proof the lane lint read the check runs of the head for a touched job")
        self.assertEqual(len(calls), 1, "the local lint ran %d times, want once: %s" % (len(calls), text))
        self.assertEqual(rc, 0, text)
        self.assertEqual(self.host.posted, [(7, lint_body(head))], "the lane lint did not post its PASS comment on #7 at the head")

    def test_a_lane_head_with_no_check_run_under_a_named_check_list_still_stops_unknown_on_the_touched_job(self):  # control: green on the old code
        self.lane_head(["checks"], [])
        rc, text = self.lane_lint_run()
        self.assertEqual(rc, 1, text)
        self.assertIn("is unknown, not a pass", text, "a named check list let a head with no touched job through without the unknown refusal: " + text)
        self.assertIn("no `touched` job", text, "the unknown refusal does not name the missing touched job: " + text)
        self.assertEqual(self.host.posted, [], "an unknown lint posted a PASS comment")

    def test_a_setup_lane_head_whose_stamp_says_none_takes_the_lint_with_no_draft_run(self):
        # A setup PR (decision private-repos-no-ci) whose own head stamp says "none" lints from that stamp. Main still
        # pins protection, so the lint reads the base's stamp and would wait on a draft run of lane-touched-tests that this head never has.
        self.lane_head("protection", [])
        self.on("feat", {".github/stamp.json": json.dumps(dict(CONFIG, merge=dict(CONFIG["merge"], requiredChecks="none")))})
        self.host.draft_rows = {self.head("feat"): []}
        self.assertFalse(merge.is_integration_pr(self.host.pr(7)), "precondition: pull request 7 is an integration PR, so the lane path does not run")
        with self.local_lint_answers("pass"):
            rc, text = self.lane_lint_run()
        self.assertEqual(check_run_reads(self.host.draft_reads), [], "the lane lint read the check runs of the head, so it read the base's stamp, not the head's: " + text)
        self.assertEqual(rc, 0, text)

    def test_a_failing_lint_step_under_none_with_no_check_run_still_fails_and_names_the_step(self):
        self.lane_head("none", [])
        with self.local_lint_answers("fail") as calls:
            rc, text = self.lane_lint_run()
        self.assertEqual(len(calls), 1, "under requiredChecks none, a head with no check run never reached its local steps, so the failing step did not FAIL: " + text)
        self.assertEqual(rc, 1, text)
        self.assertIn("FAIL: lint-marker", text, text)
        self.assertEqual(len([line for line in text.splitlines() if line.startswith("PASS:")]), 0, text)
        self.assertEqual(self.host.posted, [], "a failing lint posted a PASS comment")

    def test_a_failing_lint_step_under_none_with_a_passing_touched_job_still_fails_and_names_the_step(self):  # control: green on the old code
        self.lane_head("none", [draft_row("touched")])
        with self.local_lint_answers("fail") as calls:
            rc, text = self.lane_lint_run()
        self.assertEqual(len(calls), 1, "the local lint ran %d times, want once: %s" % (len(calls), text))
        self.assertEqual(rc, 1, text)
        self.assertIn("FAIL: lint-marker", text, text)
        self.assertEqual(self.host.posted, [], "a failing lint posted a PASS comment")


class RepoDirFlag(RepoDirRuns, tm.Env):
    """merge takes its checkout from -C PATH or --repo-dir PATH, not only from the process directory. Every read of the named checkout (its
    root, the host's gh calls, the lock, the stamp config) and the merge itself land there. The process stands in self.co, a checkout with its
    own origin; the named one is self.b_co, with its own origin and its own stamp config."""

    def setUp(self):
        super().setUp()
        self.b_co, self.b_other = second_checkout(os.path.join(self.t, "mailaudit"))
        self.plain = os.path.join(self.t, "plain")  # a folder that is no checkout
        os.makedirs(self.plain)
        self.assertNotEqual(self.co, self.b_co, "fixture: the process directory is the named checkout")
        self.assertNotEqual(self.head("feat"), sh(self.b_co, "git", "ls-remote", "origin", "refs/heads/feat").split("\t")[0],
                            "fixture: both checkouts' feat heads are the same")

    def test_without_the_flag_the_process_directory_is_the_checkout_read(self):
        """A control: with no flag, the process directory names the checkout, and the lock and the stamp config come from it."""
        rc, out, seen = self.run_from(self.b_co, ["7"])
        self.assertEqual(rc, 0, out)
        self.assertEqual([checkout_key(p) for p in seen["locks"]], [checkout_key(self.b_co)],
                         "without the flag, the lock is not at the process directory's checkout")
        self.assertEqual(seen["hosts"][0].required, [MAILAUDIT_CHECK], "without the flag, the stamp config is not the process directory's")

    def test_the_named_checkout_is_the_one_the_host_the_lock_and_the_config_read(self):
        for argv in self.spellings("7"):
            with self.subTest(spelling=argv[0]):
                rc, out, seen = self.run_from(self.co, argv)
                self.assertTrue(seen["hosts"], "merge built no host, so it did not read the named checkout (rc %r): %s" % (rc, out))
                cwd = seen["hosts"][0].built_with.get("cwd")
                self.assertEqual(checkout_key(cwd), checkout_key(self.b_co), "the host's gh reads ran in %r, not the named checkout" % (cwd,))
                self.assertEqual([checkout_key(p) for p in seen["locks"]], [checkout_key(self.b_co)],
                                 "the merge lock was taken in %r, not the named checkout" % (seen["locks"],))
                self.assertEqual(seen["hosts"][0].required, [MAILAUDIT_CHECK],
                                 "the stamp config was read from another checkout: %r" % (seen["hosts"][0].required,))

    def assert_merged_in_named(self, rc, out):
        self.assertEqual(rc, 0, "the confirm did not merge: " + out)
        self.assertIn("merge #7", self.main_subjects(self.b_co), "the merge did not land in the named checkout")
        self.assertNotIn("merge #7", self.main_subjects(self.co), "the merge landed in the process directory's checkout")

    def test_a_confirm_with_repo_dir_merges_in_the_named_checkout(self):
        self.assert_merged_in_named(*self.confirm_from(self.co, ["--repo-dir", self.b_co, "7", "--confirm"])[:2])

    def test_a_confirm_with_repo_dir_equals_merges_in_the_named_checkout(self):
        self.assert_merged_in_named(*self.confirm_from(self.co, ["--repo-dir=" + self.b_co, "7", "--confirm"])[:2])

    def test_a_confirm_with_c_merges_in_the_named_checkout(self):
        self.assert_merged_in_named(*self.confirm_from(self.co, ["-C", self.b_co, "7", "--confirm"])[:2])

    def test_audit_prs_with_c_is_accepted_and_reads_the_named_checkout(self):
        """`--audit-prs -C <checkout>` reads that checkout, so -C is no second mode and is accepted (the stands-alone check refused it). audit_prs is
        stood in for, as release_check is above. The Host main builds for the audit must carry the named checkout, so an accepted -C that is
        ignored fails here."""
        audited = []
        labels_seen = []

        def fake(h, labels=False):
            audited.append(h)
            labels_seen.append(labels)
            return ["no open pull requests."], []

        for argv in self.spellings("--audit-prs"):
            with self.subTest(spelling=argv[0]):
                audited.clear()
                labels_seen.clear()
                with unittest.mock.patch.object(merge, "audit_prs", fake):
                    rc, out, seen = self.run_from(self.co, argv)
                self.assertNotIn("stands alone", out, "--audit-prs refused -C as a second mode: " + out)  # scope first
                self.assertEqual(rc, 0, "--audit-prs with -C did not run (rc %r): %s" % (rc, out))
                self.assertEqual(len(audited), 1, "the audit did not read a host (%d calls): %s" % (len(audited), out))
                self.assertEqual(checkout_key(audited[0].built_with.get("cwd")), checkout_key(self.b_co),
                                 "the audit's host was not built in the -C checkout: %r" % (audited[0].built_with,))
                self.assertEqual(labels_seen, [False], "no --labels was passed, but the audit got labels %r" % (labels_seen,))

    def test_audit_prs_with_a_pull_request_number_still_stands_alone(self):
        """A control for the case above: --audit-prs beside a pull request number is still a usage error that names the mode."""
        rc, out, seen = self.run_from(self.co, ["--audit-prs", "7"])
        self.assertEqual(rc, 2, "--audit-prs beside a pull request number was not a usage error (rc %r): %s" % (rc, out))  # scope first
        self.assertIn("--audit-prs stands alone", out, "the refusal does not name --audit-prs: " + out)

    def test_c_alone_with_reviewed_reads_the_named_checkout(self):
        """A control for the --root refusal: -C with --reviewed and no --root is not refused, and main takes the named checkout as the root it
        reads (the lock root). The host is scripted, as PullsHost does for --reviewed, so the process directory would show as self.co."""
        head = hex_head("7")
        host = PullsHost([batch_pull(7, head)], {head: green()}, comments=[record_of(7, head)])
        rc, out, seen = self.run_from(self.co, ["--reviewed", "-C", self.b_co], host=host)
        self.assertEqual(rc, 0, "-C alone with --reviewed was refused or failed:\n" + out)
        self.assertEqual([checkout_key(p) for p in seen["locks"]], [checkout_key(self.b_co)],
                         "--reviewed read the process directory's checkout, not the -C one: %r" % (seen["locks"],))
        self.assertTrue(any(line.startswith("#7 ") for line in out.splitlines()), "--reviewed printed no line for #7:\n" + out)

    def release_check_stand_in(self):
        """-> (calls, fake). `fake` stands in for merge.release_check and keeps the (root, host, numbers) main gives it. It answers one PASS line,
        so the case reads only what main hands the check: the real check's reads run in that root and through that host."""
        calls = []

        def fake(root, h, numbers, lints, root_why=None, cfgrel=None):  # cfgrel: the config file main passes as the sixth argument; the case does not read it
            calls.append((root, h, list(numbers)))
            return ["#7 PASS"], True

        return calls, fake

    def test_release_check_with_c_reads_the_named_checkout_or_refuses_it(self):
        """`merge -C <other> --release-check 7` names the checkout the check reads: release_check gets that checkout as its root, and a host built
        in it. Or -C is refused with a usage error that names -C and --release-check, and nothing is read. Before the fix, -C was parsed and the
        process directory's checkout was read."""
        for argv in self.spellings("--release-check", "7"):
            with self.subTest(spelling=argv[0]):
                calls, fake = self.release_check_stand_in()
                with unittest.mock.patch.object(merge, "release_check", fake):
                    rc, out, seen = self.run_from(self.co, argv)
                if rc == 2:  # refused by a usage error: the refusal names the flag and its mode, and nothing was read
                    error = "\n".join(line for line in out.splitlines() if "error:" in line)
                    self.assertTrue(re.search(r"-C|--repo-dir", error) and "--release-check" in error,
                                    "the refusal does not name -C and --release-check: " + out)
                    self.assertEqual(seen["hosts"], [], "merge built a host before it refused -C")
                    self.assertEqual(calls, [], "merge read a checkout before it refused -C")
                    continue
                self.assertEqual(len(calls), 1, "release_check did not run once (rc %r): %s" % (rc, out))  # scope first: the check ran
                root, h, _ = calls[0]
                self.assertEqual(checkout_key(root), checkout_key(self.b_co),
                                 "release-check read the process directory's checkout, not the -C one: %r" % (root,))
                self.assertEqual(checkout_key(getattr(h, "built_with", {}).get("cwd")), checkout_key(self.b_co),
                                 "release-check's host reads ran in %r, not the -C checkout" % (getattr(h, "built_with", {}).get("cwd"),))

    def test_release_check_without_c_reads_the_process_directory(self):
        """A control for the case above: with no -C, release_check's root is the process directory's checkout. The process directory is the
        second checkout here, so a root fixed at self.co would fail."""
        calls, fake = self.release_check_stand_in()
        with unittest.mock.patch.object(merge, "release_check", fake):
            rc, out, seen = self.run_from(self.b_co, ["--release-check", "7"])
        self.assertEqual(len(calls), 1, "release_check did not run with no -C (rc %r): %s" % (rc, out))
        self.assertEqual(checkout_key(calls[0][0]), checkout_key(self.b_co),
                         "without -C, release-check read %r, not the process directory" % (calls[0][0],))

    def test_a_path_that_is_no_checkout_stops_before_any_read(self):
        probe = subprocess.run(["git", "-C", self.plain, "rev-parse", "--show-toplevel"], capture_output=True)
        self.assertNotEqual(probe.returncode, 0, "fixture: the plain folder sits inside a checkout")
        rc, out, seen = self.run_from(self.co, ["-C", self.plain, "7"])
        self.assertEqual(rc, 1, "merge did not stop at a path that is no checkout (rc %r): %s" % (rc, out))
        self.assertIn("not in a git checkout", out, "merge stopped without naming the checkout problem: " + out)
        self.assertEqual(seen["hosts"], [], "merge read a host before it checked the named path")
        self.assertEqual(seen["locks"], [], "merge took a lock before it checked the named path")

    def test_a_missing_path_stops_with_a_merge_line_and_no_traceback(self):
        """-C names a folder that does not exist. merge stops with a `merge:` line and exit 1; a traceback is a crash, not a stop."""
        missing = os.path.join(self.t, "no-such-checkout")
        self.assertFalse(os.path.exists(missing), "fixture: the named folder exists")
        for argv in (["-C", missing, "7"], ["-C", missing, "7", "--lane-lint"]):
            with self.subTest(argv=argv):
                try:
                    rc, out, seen = self.run_from(self.co, argv)
                except Exception as err:
                    self.fail("merge raised %s at a missing -C path instead of stopping: %s" % (type(err).__name__, err))
                self.assertEqual(rc, 1, "merge did not exit 1 at a missing -C path (rc %r): %s" % (rc, out))
                self.assertNotIn("Traceback", out, "merge printed a traceback at a missing -C path: " + out)
                self.assertTrue(any(line.startswith("merge:") for line in out.splitlines()),
                                "merge stopped at a missing -C path without a `merge:` line: " + out)

    def test_a_repeated_flag_takes_its_last_value(self):
        rc, out, seen = self.run_from(self.co, ["--repo-dir", self.co, "--repo-dir", self.b_co, "7"])
        self.assertTrue(seen["locks"], "merge stopped before any read: " + out)
        self.assertEqual([checkout_key(p) for p in seen["locks"]], [checkout_key(self.b_co)], "merge read the first -C value, not the last")

    def test_an_abbreviation_of_the_flag_is_a_parse_error(self):
        """A control: `--repo` is refused on the old parser and on the new one. The prefix cases below are the red ones."""
        rc, out, seen = self.run_from(self.co, ["--repo", self.b_co, "7"])
        self.assertEqual(rc, 2, out)
        self.assertEqual(seen["hosts"], [], "merge read a host after a usage error")

    def test_a_prefix_of_an_existing_flag_is_a_parse_error(self):
        """argparse takes a prefix of a flag as that flag unless allow_abbrev is off: `--sess` is --session, `--confir` is --confirm."""
        for argv in (["--sess", "lane", "7"], ["--confir", "7"]):
            with self.subTest(argv=argv):
                rc, out, seen = self.run_from(self.co, argv)
                self.assertEqual(rc, 2, "a prefix of a flag was taken as the flag, not refused: " + out)
                self.assertEqual(seen["hosts"], [], "a prefix of a flag read a pull request")

    def test_the_gh_lock_runs_its_calls_in_the_checkout_it_is_given(self):
        """Outside the cloud the lock is GitHub's. Its `gh api` calls name the repo by {owner}/{repo}, which gh reads from the directory it
        runs in, so default_lock(root) must run them in root, or the lock lands in another repo."""
        lock = merge.default_lock(self.b_co)
        self.assertIsInstance(lock, merge.GhLock, "fixture: outside the cloud the lock is GitHub's")
        lock.pause = lambda s: None  # a retry is a no-op: a case never sleeps
        ran = []
        real_sh = merge.sh

        def record(args, *rest, **kwargs):
            if args and args[0] == "gh":
                ran.append(kwargs.get("cwd"))
                return 1, '{"message": "Not Found"}'
            return real_sh(args, *rest, **kwargs)

        with unittest.mock.patch.object(merge, "sh", record):
            lock.read("main")
        self.assertTrue(ran, "the lock read made no gh call")
        self.assertEqual(ran, [self.b_co] * len(ran), "the lock's gh calls ran in %r, not the checkout it was given" % (ran,))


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


class TouchesRead(tm.Env):
    """`merge --touches [--run RUN_ID] [--case TEXT]... [--file PATH]...`: one line per open pull request that touches a named file, or holds a
    named case in a `+` line of its patch (never a `-` line, a context line or the `+++` header). With --run, the run's failed lines name the cases.
    The read lists the open pulls, each one's files and, for --run, the run's failed lines. It takes no lock and merges and posts nothing."""

    def assert_touches_usage(self, *argv, why=None):
        """A usage error (rc 2) from a parser that knows --touches: stderr holds none of OLD_PARSER_ERRORS, which is what a parser without the flag prints.
        `why` leads the failure message with the cause. -> stderr, for a caller that reads the refusal's text."""
        rc, out, err = self.run_args(*argv, host=incident_host())
        self.assertEqual(rc, 2, (why + "\n" if why else "") + out + err)
        for old in OLD_PARSER_ERRORS:
            self.assertNotIn(old, err, f"the parser does not know --touches (it says {old!r}) for argv {argv}")
        self.assertNotIn("Traceback", err, out + err)
        return err

    def test_the_incident_fix_is_named_by_its_file_and_the_unrelated_pull_is_not(self):
        host = incident_host()
        rc, out, err = self.run_args("--touches", "--file", TOUCH_GUARD, host=host)
        self.assertEqual(rc, 0, out + err)
        self.assertIn(2401, host.file_calls, "the read never reached the files of #2401")
        self.assertEqual(out.splitlines(), [touch_head(2390, TOUCH_FIX, "ready") + f"file {TOUCH_GUARD}"], out)

    def test_a_case_on_a_plus_line_names_its_pull_and_the_unrelated_pull_is_not(self):
        head = touch_head(2390, TOUCH_FIX, "ready")
        for argv, want in (
            (("--case", TOUCH_CASE_A), [head + f"case {TOUCH_CASE_A}"]),
            (("--case", TOUCH_CASE_B), [head + f"case {TOUCH_CASE_B}"]),
            (("--file", TOUCH_GUARD, "--case", TOUCH_CASE_A), [head + f"file {TOUCH_GUARD}; case {TOUCH_CASE_A}"]),
        ):
            with self.subTest(argv=argv):
                host = incident_host(plus_lines=True)
                rc, out, err = self.run_args("--touches", *argv, host=host)
                self.assertEqual(rc, 0, out + err)
                self.assertIn(2401, host.file_calls, "the read never reached the files of #2401")
                self.assertEqual(out.splitlines(), want, out)

    def test_a_run_of_the_incident_never_reads_clear_on_its_fix(self):
        # Setup first (P7): the fixture is the incident's shape. Each failing case's name is on a context line of #2390's patch, and its body changed.
        patch = [t for f in incident_host().files[2390] for t in f["patch"].splitlines()]
        for case in (TOUCH_CASE_A, TOUCH_CASE_B):
            self.assertTrue(any(t.startswith(" ") and case in t for t in patch), "setup: no context line of #2390's patch names " + case)
            self.assertFalse(any(t.startswith(("+", "-")) and case in t for t in patch), "setup: a + or - line of #2390's patch names " + case)
        head = touch_head(2390, TOUCH_FIX, "ready")
        rc, out, err = self.run_args("--touches", "--file", TOUCH_GUARD, host=incident_host())  # the control: the file query finds the fix
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(out.splitlines(), [head + f"file {TOUCH_GUARD}"], "setup: the file query did not name #2390:\n" + out)
        host = incident_host(logs={TOUCH_RUN: [failed_case(TOUCH_CASE_A), failed_case(TOUCH_CASE_B)]})
        rc, out, err = self.run_args("--touches", "--run", TOUCH_RUN, host=host)
        self.assertIn(2390, host.file_calls, "the --run read never reached the files of #2390")
        if rc == 0:
            self.assertTrue(any(line.startswith(head) for line in out.splitlines()),
                            "the --run query read clear: exit 0 and no line names #2390, which holds both failing cases:\n" + out)
        else:
            self.assertIn("unknown", out + err, f"the --run query exited {rc} without saying unknown:\n" + out + err)

    def test_a_case_on_a_minus_line_context_or_plus_plus_plus_header_does_not_match(self):
        pull = touch_pull(2430, "guard-tests")
        files = {2430: [touch_file(TOUCH_GUARD, f"+++ {TOUCH_CASE_A}", "@@ -1,2 +1,2 @@", f"-{TOUCH_CASE_B}", f" {TOUCH_CASE_A}", "+kept line")]}
        for case in (TOUCH_CASE_A, TOUCH_CASE_B):
            with self.subTest(case=case):
                host = TouchesHost([pull], files)
                rc, out, err = self.run_args("--touches", "--case", case, host=host)
                self.assertEqual(rc, 0, out + err)
                self.assertIn(2430, host.file_calls, "the read never reached the files of #2430")
                self.assertEqual(out.splitlines(), [TOUCH_NONE], "a case off a `+` line matched:\n" + out)
        host = TouchesHost([pull], files)  # the control: the same patch names a `+` line, so the match itself works
        rc, out, err = self.run_args("--touches", "--case", "kept line", host=host)
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(out.splitlines(), [touch_head(2430, "guard-tests", "ready") + "case kept line"], out)

    def test_an_added_line_that_starts_with_three_pluses_is_matched_by_its_case(self):
        pull = touch_pull(2440, "count-alpha")
        files = {2440: [touch_file("src/count_alpha.c", "@@ -1,1 +1,2 @@", "+++count_alpha_case();")]}  # an added line, not a `+++ ` header: no space after the pluses
        host = TouchesHost([pull], files)
        rc, out, err = self.run_args("--touches", "--case", "count_alpha_case", host=host)
        self.assertIn(2440, host.file_calls, "the read never reached the files of #2440")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(out.splitlines(), [touch_head(2440, "count-alpha", "ready") + "case count_alpha_case"],
                         "an added line that starts with +++ and no space was skipped as a header:\n" + out + err)

    def test_a_real_plus_plus_plus_b_file_header_is_still_skipped(self):
        pull = touch_pull(2441, "header-only")
        files = {2441: [touch_file("src/count_alpha_case.c", "+++ b/src/count_alpha_case.c")]}  # the only `+` line is a file header; its path holds the case
        host = TouchesHost([pull], files)
        rc, out, err = self.run_args("--touches", "--case", "count_alpha_case", host=host)
        self.assertIn(2441, host.file_calls, "the read never reached the files of #2441")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(out.splitlines(), [TOUCH_NONE], "a `+++ b/` file header matched a case:\n" + out + err)

    def test_no_match_prints_the_none_line_and_exits_0(self):
        host = TouchesHost([])  # the empty state: no open pull, so no file is read
        rc, out, err = self.run_args("--touches", "--file", TOUCH_GUARD, host=host)
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(host.file_calls, [], "a file was read with no open pull request")
        self.assertEqual(out.splitlines(), [TOUCH_NONE], out)
        host = TouchesHost([touch_pull(2401, "docs-x")], {2401: [touch_file("docs/x.md", "+a docs line")]})
        rc, out, err = self.run_args("--touches", "--file", TOUCH_GUARD, host=host)
        self.assertEqual(rc, 0, out + err)
        self.assertIn(2401, host.file_calls, "the read never reached the files of #2401")
        self.assertEqual(out.splitlines(), [TOUCH_NONE], out)

    def test_a_draft_is_named_draft_and_a_ready_pull_ready(self):
        pulls = [touch_pull(2402, "wip-guard-tests", draft=True), touch_pull(2390, TOUCH_FIX)]  # out of order
        files = {n: [touch_file(TOUCH_GUARD, f"+    {TOUCH_CASE_A}")] for n in (2390, 2402)}
        rc, out, err = self.run_args("--touches", "--file", TOUCH_GUARD, host=TouchesHost(pulls, files))
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(out.splitlines(), [touch_head(2390, TOUCH_FIX, "ready") + f"file {TOUCH_GUARD}",
                                            touch_head(2402, "wip-guard-tests", "draft") + f"file {TOUCH_GUARD}"], out)

    def test_a_failed_read_prints_nothing_and_says_unknown(self):
        pulls = [touch_pull(2390, TOUCH_FIX), touch_pull(2401, "docs-x")]  # in order: #2390 matches before #2401's read fails
        files = {2390: [touch_file(TOUCH_GUARD, f"+    {TOUCH_CASE_A}")], 2401: [touch_file("docs/x.md", "+a docs line")]}
        for read, host, argv in (
            ("the open pulls", TouchesHost(pulls, files, pulls_error="reading the open pulls failed: HTTP 502"), ("--file", TOUCH_GUARD)),
            ("the files of #2401", TouchesHost(pulls, files, files_error={2401: "reading the files of #2401 failed: HTTP 502"}), ("--file", TOUCH_GUARD)),
            ("the run's failed lines", TouchesHost(pulls, files, logs_error="reading the run's failed lines failed: HTTP 502"), ("--run", TOUCH_RUN)),
        ):
            with self.subTest(read=read):
                rc, out, err = self.run_args("--touches", *argv, host=host)
                self.assertEqual(rc, 1, out + err)
                self.assertEqual(out, "", "a failed read printed a partial result")
                self.assertIn("unknown", out + err, "a failed read did not say unknown")

    def test_a_run_with_no_failing_lines_is_unknown_and_never_clear(self):
        rc, out, err = self.run_args("--touches", "--run", TOUCH_RUN, host=incident_host(logs={TOUCH_RUN: []}))
        self.assertEqual(rc, 1, out + err)
        self.assertIn(TOUCH_UNKNOWN, out + err, "a run with no failing lines printed no unknown line")
        self.assertNotIn(TOUCH_NONE, out + err, "a run with no failing lines read as clear")
        # with --file too, the silent run is still unknown beside the file: the file alone is a query of its own, and it runs
        rc, out, err = self.run_args("--touches", "--run", TOUCH_RUN, "--file", TOUCH_GUARD, host=incident_host(logs={TOUCH_RUN: []}))
        self.assertEqual(rc, 1, out + err)
        self.assertIn("merge: unknown", err, "a silent run beside --file read clear:\n" + out + err)
        rc, out, err = self.run_args("--touches", "--file", TOUCH_GUARD, host=incident_host())
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(out.splitlines(), [touch_head(2390, TOUCH_FIX, "ready") + f"file {TOUCH_GUARD}"], out)

    def test_a_run_url_is_read_as_the_run_id_it_names(self):
        """--run takes an Actions run URL as well as the id: the URL is read as the id it names, so both forms give one answer."""
        logs = {TOUCH_RUN: [failed_case(TOUCH_CASE_A)]}
        url = f"https://github.com/swlshiv/claude-settings/actions/runs/{TOUCH_RUN}"
        by_id = incident_host(logs=logs)  # the control: the id, as the run's own query reads it
        rc, out, err = self.run_args("--touches", "--run", TOUCH_RUN, host=by_id)
        self.assertEqual(by_id.log_calls, [TOUCH_RUN], "setup: the id read did not read run %s: %s" % (TOUCH_RUN, by_id.log_calls))
        self.assertEqual(rc, 0, out + err)
        self.assertIn(touch_head(2390, TOUCH_FIX, "ready"), out, "setup: the id read did not name #2390:\n" + out)
        by_url = incident_host(logs=logs)
        rc, out_url, err_url = self.run_args("--touches", "--run", url, host=by_url)
        self.assertEqual(by_url.log_calls, [TOUCH_RUN], "--run %s read run %s, not the id it names" % (url, by_url.log_calls))
        self.assertEqual(rc, 0, out_url + err_url)
        self.assertEqual(out_url, out, "--run with the URL gave another answer than the id:\n" + out_url)

    def test_it_stands_alone_and_needs_a_selector(self):
        for argv in (("--touches",),
                     ("7", "--touches", "--file", TOUCH_GUARD),
                     ("--touches", "--file", TOUCH_GUARD, "--reviewed"),
                     ("--touches", "--file", TOUCH_GUARD, "--confirm"),
                     ("--touches", "--file", TOUCH_GUARD, "--unlock"),
                     ("--touches", "--file", TOUCH_GUARD, "--role", "coordinator"),
                     ("7", "--touches", "--file", TOUCH_GUARD, "--review-record", "--head", REVIEW_HEAD),
                     ("7", "--touches", "--file", TOUCH_GUARD, "--lane-lint"),
                     ("--touches", "--file", TOUCH_GUARD, "--idle-lanes")):
            with self.subTest(argv=argv):
                self.assert_touches_usage(*argv)
        rc, out, err = self.run_args("--touches", "--file", TOUCH_GUARD, host=incident_host())  # the control: the flag alone is valid
        self.assertEqual(rc, 0, out + err)

    def test_touches_with_release_check_is_refused_like_the_other_flags(self):
        # Setup first: the flag alone reads the one pull that touches the file, so the refusal below cannot come from a fixture that reads nothing.
        rc, out, err = self.run_args("--touches", "--file", TOUCH_GUARD, host=incident_host())
        self.assertEqual(rc, 0, "setup: the --touches read with --file alone did not run:\n" + out + err)
        self.assertEqual(out.splitlines(), [touch_head(2390, TOUCH_FIX, "ready") + f"file {TOUCH_GUARD}"],
                         "setup: the --touches read named the wrong pull:\n" + out)
        err = self.assert_touches_usage("--touches", "--file", TOUCH_GUARD, "--release-check", "5",
                                        why="--touches beside --release-check exited 0, so the release check never ran and no refusal was printed")
        self.assertRegex(err, r"error: [^\n]*stands alone", "the refusal does not say --touches stands alone:\n" + err)

    def test_a_run_query_reads_one_list_page_each_pulls_files_and_the_run_once(self):
        host = cost_host()
        rc, out, err = self.run_args("--touches", "--run", TOUCH_RUN, host=host)
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(host.list_calls, [("pulls", {"state": "open"})], "the open pulls were not read as one list page")
        self.assertEqual(sorted(host.file_calls), [2390, 2401, 2402], "the files were not read once per open pull")
        self.assertEqual(host.log_calls, [TOUCH_RUN], "the run's failed lines were not read once")
        host = cost_host()  # no --run: the failed lines are not read at all
        rc, out, err = self.run_args("--touches", "--file", TOUCH_GUARD, host=host)
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(host.log_calls, [], "a query with no --run read the run's failed lines")
        self.assertEqual(sorted(host.file_calls), [2390, 2401, 2402], "the files were not read once per open pull")

    def test_it_takes_no_lock_and_moves_no_ref_or_file(self):
        before, status = self.refs(), sh(self.co, "git", "status", "--porcelain")
        rc, out, err = self.run_args("--touches", "--run", TOUCH_RUN, host=incident_host(plus_lines=True, logs={TOUCH_RUN: [failed_case(TOUCH_CASE_A)]}))
        self.assertEqual(rc, 0, out + err)
        self.assertFalse(self.lock_ref(), "--touches took the merge lock")
        self.assertEqual(self.refs(), before, "--touches moved a ref")
        self.assertEqual(sh(self.co, "git", "status", "--porcelain"), status, "--touches wrote a file in the checkout")

    def test_a_full_page_of_open_pulls_is_read_in_full(self):
        numbers = range(2301, 2401)  # 100 open pulls, one full page
        pulls = [touch_pull(n, f"feat-{n}") for n in numbers]
        files = {n: [touch_file("docs/x.md", "+a docs line")] for n in numbers}
        files[2301] = [{"filename": "docs/logo.png"}]  # a binary file has no patch
        files[2350] = [touch_file(TOUCH_GUARD, f"+    {TOUCH_CASE_A}")]
        host = TouchesHost(pulls, files)
        rc, out, err = self.run_args("--touches", "--file", TOUCH_GUARD, host=host)
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(sorted(host.file_calls), list(numbers), "the files of an open pull were not read")
        self.assertEqual(out.splitlines(), [touch_head(2350, "feat-2350", "ready") + f"file {TOUCH_GUARD}"], out)
        host = TouchesHost(pulls, files)  # the patch-less file still matches by its path
        rc, out, err = self.run_args("--touches", "--file", "docs/logo.png", host=host)
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(out.splitlines(), [touch_head(2301, "feat-2301", "ready") + "file docs/logo.png"], out)

    def test_a_run_line_with_a_reason_note_names_its_case_without_the_note(self):
        note = "  (the reason does not name rule 'brief-destructive-git': the Bash call was allowed)"  # test_guard's suffix on a line that has a reason
        host = incident_host(plus_lines=True, logs={TOUCH_RUN: [failed_case(TOUCH_CASE_A) + note]})
        rc, out, err = self.run_args("--touches", "--run", TOUCH_RUN, host=host)
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(out.splitlines(), [touch_head(2390, TOUCH_FIX, "ready") + f"case {TOUCH_CASE_A}"],
                         "the note after the case was read as part of the case:\n" + out)

    def test_a_unittest_fail_line_names_its_case_and_the_file_of_its_module(self):
        name = "test_a_brief_orders_the_reset_is_denied"
        module_pull = touch_pull(2430, "guard-tests")  # touches the module's own file, with no case text
        case_pull = touch_pull(2431, "case-tests")  # names the test in a `+` line of another file
        files = {2430: [touch_file("merge/test_merge.py", "+an unrelated line")], 2431: [touch_file("docs/x.md", f"+    {name}")]}
        host = TouchesHost([module_pull, case_pull], files, logs={TOUCH_RUN: [unit_failed_line(name)]})
        rc, out, err = self.run_args("--touches", "--run", TOUCH_RUN, host=host)
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(out.splitlines(), [touch_head(2430, "guard-tests", "ready") + "file merge/test_merge.py",
                                            touch_head(2431, "case-tests", "ready") + f"case {name}"],
                         "the unittest line named no case, or no file from its module:\n" + out)

    def test_a_run_whose_failing_lines_name_no_case_is_unknown_beside_a_file_or_case(self):
        unparsed = ["FAIL: the runner stopped before any case ran"]  # a failing line with no case text: it parses to nothing
        for argv in (("--file", TOUCH_GUARD), ("--case", TOUCH_CASE_A)):
            with self.subTest(argv=argv):
                rc, out, err = self.run_args("--touches", "--run", TOUCH_RUN, *argv, host=incident_host(logs={TOUCH_RUN: unparsed}))
                self.assertEqual(rc, 1, out + err)
                self.assertIn("merge: unknown", err, "the run's unparsed failing lines read clear beside " + argv[0] + ":\n" + out + err)

    def test_a_red_job_that_timed_out_or_was_cancelled_is_unknown_beside_a_file(self):
        for conclusion in ("timed_out", "cancelled"):
            with self.subTest(conclusion=conclusion):
                jobs = {TOUCH_RUN: [{"id": 301, "name": "tests", "conclusion": conclusion}]}  # the real jobs read, over scripted gh
                rc, out, err = self.run_args("--touches", "--run", TOUCH_RUN, "--file", TOUCH_GUARD, host=incident_host(jobs=jobs, count_gh=True))
                self.assertEqual(rc, 1, out + err)
                self.assertIn("merge: unknown", err, f"a {conclusion} red job read clear beside --file:\n" + out + err)

    def touches_run(self, rows, *argv, pulls=None, files=None):
        """`merge --touches --run RUN` beside argv, over the run of `rows` (run_jobs) and the open pulls: the `+`-line pulls of incident_host(plus_lines=True),
        unless `pulls` and `files` name others. These tests are about the job reads and the unknown lines, not the incident's shape, which
        test_a_run_of_the_incident_never_reads_clear_on_its_fix pins. -> (rc, out, err). The scope is read first: the run's jobs were listed, and the
        log of each failed job was read (the rollup job's log is not asked for), so a verdict below is about the log lines and never about a read that did not run."""
        jobs, logs = run_jobs(*rows)
        if pulls is None:
            host = incident_host(plus_lines=True, jobs=jobs, job_logs=logs, count_gh=True)
        else:
            host = TouchesHost(pulls, files, jobs=jobs, job_logs=logs, count_gh=True)
        rc, out, err = self.run_args("--touches", "--run", TOUCH_RUN, *argv, host=host)
        self.assertIn(f"actions/runs/{TOUCH_RUN}/jobs", host.gh_calls, "the run's jobs were not listed")
        for i, name, conclusion, _log in rows:
            if conclusion == "failure" and name != REQUIRED_CHECK:
                self.assertIn(f"actions/jobs/{i}/logs", host.gh_calls, f"the log of failed job {i} was never read")
        return rc, out, err

    def unparsed_beside_parsed_rows(self):
        """Job 1 logs a case no open pull touches, so its case alone reads clear on the tip; job 2's log holds only the exit line, which parses to nothing."""
        other = "brief-destructive-git: a case no open pull request touches"
        return ((201, "tests", "failure", failed_case(other)), (202, "lint", "failure", "Error: Process completed with exit code 1."))

    def test_a_failed_job_that_logs_no_case_beside_a_parsed_one_is_unknown_never_clear(self):
        rc, out, err = self.touches_run(self.unparsed_beside_parsed_rows())
        self.assertEqual(rc, 1, "a failed job that logged no case read clear beside a parsed one:\n" + out + err)
        self.assertIn("merge: unknown", err, "a failed job that logged no case printed no unknown beside a parsed one:\n" + out + err)
        self.assertNotIn(TOUCH_NONE, out + err, "the clear line printed beside a failed job that logged no case")

    def test_a_failed_job_that_logs_no_case_beside_a_parsed_one_keeps_its_matches_on_stdout(self):
        rc, out, err = self.touches_run(self.unparsed_beside_parsed_rows(), "--file", TOUCH_GUARD)
        self.assertEqual(rc, 1, "a failed job that logged no case read clear beside --file:\n" + out + err)
        self.assertIn("merge: unknown", err, "a failed job that logged no case printed no unknown beside --file:\n" + out + err)
        self.assertEqual(out.splitlines(), [touch_head(2390, TOUCH_FIX, "ready") + f"file {TOUCH_GUARD}"],
                         "the matches on stdout changed beside the unknown:\n" + out)

    def test_a_startup_failure_action_required_or_running_job_beside_a_parsed_failure_is_unknown(self):
        for conclusion in ("startup_failure", "action_required", None):
            with self.subTest(conclusion=conclusion):
                rows = ((201, "tests", "failure", failed_case(TOUCH_CASE_A)), (202, "lint", conclusion, ""))
                rc, out, err = self.touches_run(rows)
                self.assertEqual(rc, 1, f"a job with conclusion {conclusion!r} beside a parsed failed job read clear:\n" + out + err)
                self.assertIn("merge: unknown", err, f"a job with conclusion {conclusion!r} printed no unknown beside a parsed failed job:\n" + out + err)
                self.assertNotIn(TOUCH_NONE, out + err, f"the clear line printed beside a job with conclusion {conclusion!r}")
                self.assertEqual(out.splitlines(), [touch_head(2390, TOUCH_FIX, "ready") + f"case {TOUCH_CASE_A}"],
                                 "the matches on stdout changed beside the unknown:\n" + out)

    def test_a_failed_job_with_an_empty_log_beside_a_parsed_failure_is_unknown(self):
        rc, out, err = self.touches_run(((201, "tests", "failure", failed_case(TOUCH_CASE_A)), (202, "lint", "failure", "")))  # HTTP 200, no lines
        self.assertEqual(rc, 1, "a failed job with an empty log read clear beside a parsed failed job:\n" + out + err)
        self.assertIn("merge: unknown", err, "a failed job with an empty log printed no unknown beside a parsed failed job:\n" + out + err)
        self.assertNotIn(TOUCH_NONE, out + err, "the clear line printed beside a failed job with an empty log")
        self.assertEqual(out.splitlines(), [touch_head(2390, TOUCH_FIX, "ready") + f"case {TOUCH_CASE_A}"],
                         "the matches on stdout changed beside the unknown:\n" + out)

    def test_a_failing_line_that_names_no_case_beside_a_parsed_one_in_one_job_is_unknown(self):
        pull7 = touch_pull(7, "wrapper-cases")  # open pull 7 adds the unparsed line's case to hooks/test_wrappers.py
        files = {7: [touch_file("hooks/test_wrappers.py", '+    check("test_wrappers name without bracket")')]}
        one_job = ((201, "tests", "failure", failed_case("case alpha") + "  (note)\nFAIL  name without bracket  (note)"),)  # one log, two failing lines
        rc, out, err = self.touches_run(one_job, pulls=[pull7], files=files)
        self.assertEqual(rc, 1, "a failing line that names no case read clear beside a parsed one in the same job:\n" + out + err)
        self.assertIn("merge: unknown", err, "a failing line that names no case printed no unknown beside a parsed one in the same job:\n" + out + err)
        self.assertNotIn(TOUCH_NONE, out + err, "the clear line printed beside a failing line that names no case")

    def test_a_job_with_only_the_parsed_line_still_gives_its_answer(self):
        pull7 = touch_pull(7, "wrapper-cases")
        files = {7: [touch_file("hooks/test_wrappers.py", '+    check("test_wrappers name without bracket")')]}
        rc, out, err = self.touches_run(((201, "tests", "failure", failed_case("case alpha") + "  (note)"),), pulls=[pull7], files=files)
        self.assertEqual(rc, 0, "a job whose only failing line names a case read as unknown:\n" + out + err)
        self.assertNotIn("merge: unknown", err, "a job whose only failing line names a case printed unknown:\n" + err)
        self.assertEqual(out.splitlines(), [TOUCH_NONE], "the job with only the parsed line did not give its answer:\n" + out)

    def test_a_unittest_summary_line_beside_a_parsed_fail_keeps_the_parsed_answer(self):
        name = "test_a_brief_orders_the_reset_is_denied"
        pull = touch_pull(2431, "case-tests")  # names the test in a `+` line, so the parsed FAIL line has an answer to give
        files = {2431: [touch_file("docs/x.md", f"+    {name}")]}
        rows = ((201, "tests", "failure", unit_failed_line(name) + "\nFAILED (failures=1)"),)  # the summary line parses to no case
        rc, out, err = self.touches_run(rows, pulls=[pull], files=files)
        self.assertEqual(rc, 0, "the unittest summary line beside a parsed FAIL read as unknown:\n" + out + err)
        self.assertNotIn("merge: unknown", err, "the unittest summary line printed unknown beside a parsed FAIL:\n" + err)
        self.assertEqual(out.splitlines(), [touch_head(2431, "case-tests", "ready") + f"case {name}"],
                         "the parsed FAIL line did not keep its answer beside the summary line:\n" + out)

    def test_success_skipped_and_neutral_jobs_beside_a_parsed_failure_read_clear(self):
        for conclusion in ("success", "skipped", "neutral"):
            with self.subTest(conclusion=conclusion):
                rc, out, err = self.touches_run(((201, "tests", "failure", failed_case(TOUCH_CASE_A)), (202, "lint", conclusion, "")))
                self.assertEqual(rc, 0, f"a job with conclusion {conclusion!r} beside a parsed failed job read as unknown:\n" + out + err)
                self.assertNotIn("merge: unknown", err, f"a job with conclusion {conclusion!r} printed unknown beside a parsed failed job:\n" + err)
                self.assertEqual(out.splitlines(), [touch_head(2390, TOUCH_FIX, "ready") + f"case {TOUCH_CASE_A}"], out)

    def test_the_all_jobs_passed_rollup_failing_beside_a_parsed_failure_is_not_read_unknown(self):
        rc, out, err = self.touches_run(((201, "tests", "failure", failed_case(TOUCH_CASE_A)),
                                         (202, REQUIRED_CHECK, "failure", f"{REQUIRED_CHECK}: failure")))  # the rollup fails in every red run, with this one line
        self.assertEqual(rc, 0, "the rollup job's failure read as unknown beside a parsed failed job:\n" + out + err)
        self.assertNotIn("merge: unknown", err, "the rollup job's failure printed unknown beside a parsed failed job:\n" + err)
        self.assertEqual(out.splitlines(), [touch_head(2390, TOUCH_FIX, "ready") + f"case {TOUCH_CASE_A}"], out)

    def test_two_failed_jobs_that_each_log_a_case_read_clear(self):
        rc, out, err = self.touches_run(((201, "tests", "failure", failed_case(TOUCH_CASE_A)), (202, "lint", "failure", failed_case(TOUCH_CASE_B))))
        self.assertEqual(rc, 0, "two failed jobs that each log a case read as unknown:\n" + out + err)
        self.assertNotIn("merge: unknown", err, "two failed jobs that each log a case printed unknown:\n" + err)
        self.assertEqual(out.splitlines(), [touch_head(2390, TOUCH_FIX, "ready") + f"case {TOUCH_CASE_A}; case {TOUCH_CASE_B}"], out)

    def test_a_changed_file_with_no_patch_makes_its_pull_unknown_for_a_case(self):
        pulls = [touch_pull(2390, TOUCH_FIX), touch_pull(2401, "docs-x")]
        files = {2390: [touch_file(TOUCH_GUARD, f"+    {TOUCH_CASE_A}")],  # holds the case in a `+` line: its own match still prints
                 2401: [{"filename": "docs/logo.png"}]}  # a binary file: GitHub gives it no patch
        unknown = touch_head(2401, "docs-x", "ready") + "unknown: file docs/logo.png has no patch to read"
        match = touch_head(2390, TOUCH_FIX, "ready") + f"case {TOUCH_CASE_A}"
        rc, out, err = self.run_args("--touches", "--case", TOUCH_CASE_A, host=TouchesHost(pulls, files))
        self.assertEqual(rc, 1, out + err)
        self.assertIn(unknown, (out + err).splitlines(), "the patch-less file did not make its pull unknown:\n" + out + err)
        self.assertIn(match, (out + err).splitlines(), "the pull that holds the case lost its line beside the unknown one:\n" + out + err)
        self.assertNotIn(TOUCH_NONE, out + err, "a case query read a pull with a patch-less file as clear")
        rc, out, err = self.run_args("--touches", "--file", "docs/logo.png", host=TouchesHost(pulls, files))  # the control: a file query matches by path
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(out.splitlines(), [touch_head(2401, "docs-x", "ready") + "file docs/logo.png"], out)

    def test_an_empty_run_case_or_file_is_a_usage_error(self):
        for argv in (("--run", ""), ("--run", "", "--file", TOUCH_GUARD), ("--case", ""), ("--case", "", "--file", TOUCH_GUARD),
                     ("--file", ""), ("--file", "", "--case", TOUCH_CASE_A)):
            with self.subTest(argv=argv):
                self.assert_touches_usage("--touches", *argv)

    def test_a_file_spelled_with_a_leading_dot_slash_matches_its_path(self):
        rc, out, err = self.run_args("--touches", "--file", "./" + TOUCH_GUARD, host=incident_host())
        self.assertEqual(rc, 0, out + err)
        lines = out.splitlines()
        self.assertEqual(len(lines), 1, "the ./ spelling matched no pull, or more than the fix:\n" + out)
        self.assertTrue(lines[0].startswith(touch_head(2390, TOUCH_FIX, "ready")), "the ./ spelling did not name #2390:\n" + out)
        self.assertRegex(lines[0], rf"file (\./)?{re.escape(TOUCH_GUARD)}$", "the file hit does not name the file")

    def test_an_os_error_from_a_read_is_unknown_with_no_traceback(self):
        no_gh = os.path.join(self.t, "no-gh")  # a PATH with no gh on it: the read's program cannot start
        os.makedirs(no_gh)
        home = os.path.join(self.t, "home")  # an empty HOME: a machine with the gh shim at ~/.claude/bin/gh starts that shim instead, and it exits 127, not with an OSError
        os.makedirs(home)
        with unittest.mock.patch.dict(os.environ, {"PATH": no_gh, "HOME": home}):
            self.assertEqual(merge.resolve_program("gh"), "gh", "the case needs a gh that nothing finds: the lookup found a program, so the read would not fail to start")
            try:
                rc, out, err = self.run_args("--touches", "--file", TOUCH_GUARD, host=merge.Host(pause=lambda s: None))
            except OSError as e:
                self.fail(f"an OSError from a read escaped merge.main instead of printing a `merge: unknown` line: {e!r}")
        self.assertEqual(rc, 1, out + err)
        self.assertIn("merge: unknown", err, out + err)
        self.assertNotIn("Traceback", err, err)

    def test_a_run_query_makes_each_gh_read_once_over_the_real_host(self):
        jobs = {TOUCH_RUN: [{"id": 201, "name": "tests", "conclusion": "failure"}, {"id": 202, "name": "lint", "conclusion": "failure"},
                            {"id": 203, "name": "build", "conclusion": "success"}]}
        job_logs = {"201": failed_case(TOUCH_CASE_A), "202": failed_case(TOUCH_CASE_B)}  # the log of each failed job, one line each
        pulls = [touch_pull(2390, TOUCH_FIX), touch_pull(2401, "docs-x"), touch_pull(2402, "wip-many", draft=True)]
        files = {2390: [touch_file(TOUCH_GUARD, f"+    {TOUCH_CASE_A}")],
                 2401: [touch_file("docs/x.md", "+a docs line")],
                 2402: [touch_file(f"docs/gen/{i:03d}.md", "+a generated line") for i in range(101)]}  # 101 files: two pages of 100
        host = TouchesHost(pulls, files, jobs=jobs, job_logs=job_logs, count_gh=True)
        rc, out, err = self.run_args("--touches", "--run", TOUCH_RUN, host=host)
        self.assertEqual(rc, 0, out + err)
        expected = [f"actions/runs/{TOUCH_RUN}/jobs",  # the run: one jobs read, then one log read per failed job (not the passing one)
                    "actions/jobs/201/logs", "actions/jobs/202/logs",
                    "pulls",  # the open pulls: one page
                    "pulls/2390/files", "pulls/2401/files", "pulls/2402/files", "pulls/2402/files"]  # each pull's files; 2402's two pages
        self.assertEqual(sorted(host.gh_calls), sorted(expected), "the gh calls of a run query differ from one read each:\n" + "\n".join(host.gh_calls))

    def test_the_module_docstring_names_the_flag_and_each_read_it_makes(self):
        lines = (merge.__doc__ or "").splitlines()
        start = next((i for i, line in enumerate(lines) if "merge --touches" in line), None)
        self.assertIsNotNone(start, "merge.py's module docstring does not name `merge --touches`")
        end = start + 1
        while end < len(lines) and lines[end].startswith("  ") and not lines[end].startswith("  merge "):  # the entry's continuation lines, up to the next entry
            end += 1
        entry = "\n".join(lines[start:end])
        for kind in ("pull list", "pulls/N/files", "jobs read", "log read"):
            self.assertIn(kind, entry, f"the `merge --touches` entry of merge.py's docstring does not name the {kind} read")


if __name__ == "__main__":
    unittest.main()
