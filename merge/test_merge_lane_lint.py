#!/usr/bin/env python3
"""Lane lint cases of the merge tool (decision merge-split-by-family): the classes that run `merge --lane-lint`, or pass it to a
refusal, moved out of merge/test_merge.py.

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
import cpu_wait  # noqa: E402  the one stand-in for the CPU wait (testing/cpu_wait.py)
import disk_floor  # noqa: E402  the one stand-in for the disk floor (testing/disk_floor.py)
from test_merge import (  # noqa: E402
    CONFIG, LINT_STATES, READY_RAN_LINE, MAILAUDIT_CHECK, PullsHost, RepoDirRuns, ScopedRepo, batch_pull, check_run_reads, checkout_key,
    draft_row, green, hex_head, lint_body, put_base_config, record_of, second_checkout, sh,
)


def setUpModule():
    tm.install_model_guard()  # the test base of test_merge: a lane lint that reaches the prose judge's model call must not start `claude -p`
    cpu_wait.start_quiet()  # the ready checks wait on CPU: a live wait reads this host's load and has no time cap
    disk_floor.start_clear()  # and refuse a full disk first: a live floor reads this host's drives


class ModelGuard(tm.ModelGuard):
    """Inherits the test base's model guard case (test_merge.py), so this file's setUpModule is checked by it."""


class NoneLaneLint(ScopedRepo, tm.CloudSession):
    """`merge --lane-lint <pr>` under merge.requiredChecks "none" (decision private-repos-no-ci: a repo with no CI names no check). The config is
    written to origin's main, so the lint reads "none" as a run in production does. A lane head with no check run has no touched job, so the
    lint reads no draft run and the local lint decides. A case scripts the head's check runs (FakeHost.draft_rows, read by the real judge) and the
    local lint's answer (merge.ci_job_run, LINT_STATES)."""

    def lane_head(self, required, rows, ready=None):
        """Write the base's config with requiredChecks `required`, then script the lane head's check runs as `rows` ([] is a head with no check run).
        `ready` is the base's merge.readyChecks, when given. -> the head's sha, read after the base's merge into the lane (head_takes_base)."""
        block = dict(CONFIG["merge"], requiredChecks=required, **({"readyChecks": ready} if ready else {}))
        put_base_config(self, json.dumps(dict(CONFIG, merge=block)))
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

    @contextlib.contextmanager
    def lint_and_ready_answer(self, ready="PASS", lint_ran=()):
        """merge.ci_job_run answers the lint run (`--lint`) with a PASS that prints one line for each step in `lint_ran`, and a ready-check run
        (`--step NAME`) with `ready` for each step it names: PASS, FAIL, unknown, or "skip" (the scope skip: an unknown line with ci-job's skip words), in bin/ci-job's own line form. Yields the steps each
        ready-check run named, one list per run."""
        runs = []

        def answer(wt, *args, raw=None, **kw):
            lint = "--lint" in args
            named = [args[i + 1] for i, a in enumerate(args) if a == "--step"]
            verdict = "PASS" if lint else ready
            if not lint:
                runs.append(named)
            detail = "stub step"
            if verdict == "skip":
                verdict, detail = "unknown", "--step named it, but it did not run (skipped): CI's scope job skips it for this diff (.github/scripts/ci-scope.sh)"
            lines = ["%-15s %s: %s" % (verdict, name, detail) for name in (lint_ran if lint else named)]
            if raw is not None:
                raw.extend(lines)
            state = {"PASS": "pass", "FAIL": "fail", "unknown": "unknown"}[verdict]
            return state, [] if state == "pass" else lines, [], state == "unknown"
        with unittest.mock.patch.object(merge, "ci_job_run", side_effect=answer), unittest.mock.patch.object(tempfile, "tempdir", self.run_dir):
            yield runs

    def ready_lane(self, rows=("Unit tests",)):
        """A READY pull request 7 under requiredChecks "none" whose base declares `rows` as its ready checks. -> the head."""
        self.host.draft = False
        return self.lane_head("none", [], ready=list(rows))

    def lane_lint_run(self, *extra):
        """`merge --lane-lint 7` as a local run, with CLAUDE_CODE_REMOTE unset. -> (rc, stdout and stderr together)."""
        rc, out, err = self.run_main("--lane-lint", "7", *extra, CLAUDE_CODE_REMOTE=None)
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

    def test_a_ready_lane_head_whose_touched_job_was_skipped_names_the_return_to_draft_remedy(self):  # red on the old code: the unknown line names no remedy
        self.host.draft = False
        self.lane_head(["checks"], [draft_row("touched", "skipped")])
        rc, text = self.lane_lint_run()
        self.assertEqual(rc, 1, text)
        self.assertIn("was skipped", text, "scope: the unknown line does not name the skipped touched job: " + text)
        self.assertIn(merge.DRAFT_ROUTES, text, "the unknown line on a ready pull request names no return to draft (DRAFT_ROUTES): " + text)

    def test_a_draft_lane_head_whose_touched_job_was_skipped_prints_no_return_to_draft_remedy(self):  # control: green on the old code
        self.host.draft = True
        self.lane_head(["checks"], [draft_row("touched", "skipped")])
        rc, text = self.lane_lint_run()
        self.assertEqual(rc, 1, text)
        self.assertIn("was skipped", text, "scope: the unknown line does not name the skipped touched job: " + text)
        self.assertNotIn(merge.DRAFT_ROUTES, text, "the unknown line on a draft pull request names a return to draft it is already in: " + text)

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


    def test_under_none_a_failing_ready_check_posts_no_pass_and_ends_with_the_lint_remedy(self):
        self.ready_lane()
        with self.lint_and_ready_answer(ready="FAIL") as runs:
            rc, text = self.lane_lint_run()
        self.assertEqual(self.host.posted, [], "a lane lint posted a PASS while the ready check `Unit tests` fails: " + text)
        self.assertEqual(rc, 1, "a failing ready check did not fail the lane lint: " + text)
        self.assertIn(["Unit tests"], runs, "the lane lint ran no ready check: " + text)
        self.assertIn("Unit tests", text, "the refusal does not name the failing row: " + text)
        self.assertIn(merge.LANE_LINT_REMEDY, text, "the refusal does not end with the lane lint remedy: " + text)
        self.assertNotIn("stays a draft", text, "the lane lint refusal speaks of a draft: " + text)

    def test_under_none_an_unknown_ready_check_posts_no_pass_and_no_flag_lifts_it(self):
        self.ready_lane()
        for label, extra in (("plain", ()), ("--lint-unknown-ok", ("--lint-unknown-ok", "the tool is missing"))):
            with self.subTest(label), self.lint_and_ready_answer(ready="unknown"):
                rc, text = self.lane_lint_run(*extra)
                self.assertEqual(self.host.posted, [], "a lane lint posted a PASS while a ready check reads unknown: " + text)
                self.assertEqual(rc, 1, "an unknown ready check did not stop the lane lint: " + text)

    def test_under_none_passing_ready_checks_are_said_in_the_comment_and_never_as_a_ready_pass(self):
        head = self.ready_lane()
        with self.lint_and_ready_answer() as runs:
            rc, text = self.lane_lint_run()
        self.assertEqual(rc, 0, text)
        self.assertEqual(runs, [["Unit tests"]], "the lane lint did not run the ready checks once: " + text)
        self.assertEqual(self.host.posted, [(7, lint_body(head, ready=True))], "the PASS comment does not say %r: %s" % (READY_RAN_LINE, text))
        self.assertNotIn(merge.READY_PASS_FMT.split("{")[0], text,
                         "the lane lint printed a ready pass line, which the ready-mark guard reads as a whole ready pass: " + text)

    def test_under_none_a_ready_check_the_lint_step_run_passed_is_not_run_again(self):
        head = self.ready_lane(("Code check", "Unit tests"))
        with self.lint_and_ready_answer(lint_ran=("Code check",)) as runs:
            rc, text = self.lane_lint_run()
        self.assertEqual(rc, 0, text)
        self.assertEqual(runs, [["Unit tests"]], "want one ready-check run, without the step --lint already ran: " + text)
        self.assertEqual(self.host.posted, [(7, lint_body(head, ready=True))], text)

    def test_under_none_a_step_the_lint_passed_counts_as_the_pass_a_scope_skipped_ready_check_needs(self):
        head = self.ready_lane(("Code check", "Unit tests"))
        with self.lint_and_ready_answer(ready="skip", lint_ran=("Code check",)) as runs:
            rc, text = self.lane_lint_run()
        self.assertEqual(runs, [["Unit tests"]], "premise: want one ready-check run of the skipped step alone: " + text)
        self.assertEqual(self.host.posted, [(7, lint_body(head, ready=True))], "one ready check passed in the lint run and the other is skipped by scope, and no PASS was posted: " + text)
        self.assertEqual(rc, 0, text)

    def test_under_none_a_draft_lint_runs_no_ready_check_and_says_they_are_owed(self):
        self.ready_lane()
        self.host.draft = True
        head = self.head("feat")
        with self.lint_and_ready_answer(ready="FAIL") as runs:
            rc, text = self.lane_lint_run()
        self.assertEqual(runs, [], "the lane lint of a draft ran a ready check, which `--ready` runs: " + text)
        self.assertEqual(rc, 0, text)
        self.assertEqual(self.host.posted, [(7, lint_body(head))], "want a PASS that does not say the ready checks ran: " + text)
        owed = [l for l in text.splitlines() if "owed" in l.lower() and "merge 7 --ready" in l]
        self.assertEqual(len(owed), 1, "want one line that says the ready checks are owed at `merge 7 --ready`: " + text)

    def test_a_named_check_list_or_first_proof_runs_no_ready_check_in_the_lane_lint(self):  # control: green on the old code
        for required, rows, ready in (("first-proof", [], ["Unit tests"]), (["checks"], [draft_row("touched")], ["Unit tests"]), ("none", [], None)):
            head = self.lane_head(required, rows, ready=ready)
            for draft in (False, True):
                with self.subTest(required=required, draft=draft):
                    self.host.posted, self.host.draft = [], draft
                    with self.lint_and_ready_answer(ready="FAIL") as runs:
                        rc, text = self.lane_lint_run()
                    self.assertEqual(rc, 0, text)
                    self.assertEqual(runs, [], "a repo that owes no ready check ran one in its lane lint: " + text)
                    self.assertNotIn("owed", text, "a repo that owes no ready line says one is owed: " + text)
                    self.assertEqual(self.host.posted, [(7, lint_body(head))], text)

    @contextlib.contextmanager
    def ci_job_prints(self, lines):
        """merge.CI_JOB is a stand-in that prints `lines` and exits 0, so the lint reads them through the real ci_job_run. Yields a
        function that gives the number of its runs."""
        script, log = os.path.join(self.run_dir, "ci-job-prints.py"), os.path.join(self.run_dir, "ci-job-runs.log")
        if os.path.exists(log):
            os.remove(log)
        with open(script, "w", encoding="utf-8") as f:
            f.write("open(%r, 'a').write('run\\n')\nprint(%r)\n" % (log, "\n".join(lines)))

        def runs():
            with open(log, encoding="utf-8") as f:
                return len(f.read().splitlines())
        with unittest.mock.patch.object(merge, "CI_JOB", script), unittest.mock.patch.object(tempfile, "tempdir", self.run_dir):
            yield runs

    def unrun_in(self, text):
        return [line.strip() for line in text.splitlines() if line.strip().startswith("not run: ")]

    def test_a_pass_and_a_cached_pass_name_what_the_lint_did_not_run_and_show_its_warnings(self):
        self.lane_head("none", [])
        unrun = ["not run: build: Unit tests", 'not run: docs: ste-lint: add "docs" to merge.lintJobs']
        warning = "::warning title=slugs (report only)::the added slug is too long"
        with self.ci_job_prints([*unrun, warning]) as runs:
            first, second = self.lane_lint_run(), self.lane_lint_run()
        self.assertEqual(runs(), 1, "the second lint ran ci-job again, so it read no saved pass: " + second[1])
        self.assertIn("PASS (cached)", second[1])
        for label, (rc, text) in (("first", first), ("cached", second)):
            with self.subTest(label):
                self.assertEqual(rc, 0, text)
                self.assertEqual(self.unrun_in(text), unrun[::-1], "the %s PASS does not name what did not run, the fix line first:\n%s" % (label, text))
                self.assertIn(warning, text, "the %s PASS does not show the warning" % label)
                self.assertGreater(text.find(unrun[1]), text.find("PASS: lint of"), "the unrun lines are not under the PASS:\n" + text)

    def test_more_than_twelve_unrun_lines_print_twelve_and_the_count_of_the_rest(self):
        """A line that names the fix, add "<job>" to merge.lintJobs, prints first and takes no place of the twelve. A line for another
        workflow prints right after those and takes no place either."""
        self.lane_head("none", [])
        unrun = ["not run: build: step %02d" % n for n in range(1, 16)]
        fixes = ['not run: %s: ste-lint: add "%s" to merge.lintJobs' % (job, job) for job in ("cites", "docs")]
        others = ["not run: %s: another workflow %s; --lint reads none of its steps" % pair
                  for pair in (("duo-ui.yml", "that runs on a pull request"), ("x.yml", "whose triggers cannot be read"))]
        with self.ci_job_prints([*unrun, *fixes, *others]):  # bin/ci-job prints the other workflows last
            rc, text = self.lane_lint_run()
        self.assertEqual(rc, 0, text)
        self.assertEqual(self.unrun_in(text), fixes + others + unrun[:12], text)
        self.assertIn("and 3 more", text)

    def test_a_pass_with_nothing_unrun_names_nothing(self):  # control: green on the old code
        self.lane_head("none", [])
        with self.ci_job_prints(["PASS            Python lint: ok"]):
            rc, text = self.lane_lint_run()
        self.assertEqual(rc, 0, text)
        self.assertEqual(self.unrun_in(text), [], text)
        self.assertNotIn(" more", text.split("PASS: lint of")[1], text)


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


if __name__ == "__main__":
    unittest.main()
