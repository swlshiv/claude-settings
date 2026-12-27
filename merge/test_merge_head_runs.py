#!/usr/bin/env python3
"""Head run cases of the merge tool (decision merge-split-by-family): superseded runs, a cancelled proof, a live head green over a failed
proof and a repo with no required checks, moved out of merge/test_merge.py. Their bodies are unchanged, but for a `tm.` qualifier on a TestCase of that file.

Run: python3 merge/test_merge_head_runs.py
One class: python3 merge/test_merge_head_runs.py NoneRequiredChecks

The fixtures stay in merge/test_merge.py, the one home. A TestCase there is read here as `tm.<name>` and never bound by name, so this
file collects only the classes below. Helpers and constants come from test_merge by name. setUpModule stands in what test_merge's own
setUpModule stands in, so a case here cannot start `claude -p`.
"""
import contextlib
import io
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_merge as tm  # noqa: E402  the fixtures (merge/test_merge.py): bases and helpers, one home
from test_merge import (  # noqa: E402
    CI_RUN, CONFIG, MAIN_WORKFLOW, MERGE_CALL, NEW_RUN, OLD_RUN, REQUIRED_CHECK, ScopedRepo, complete_config, cpu_wait,
    disk_floor, gh_case_setup, install_model_guard, job_link, lint_comment, main_job, main_run, merge, push_base, put_base_config,
    sh,
)


def setUpModule():
    install_model_guard()
    cpu_wait.start_quiet()  # the stand-ins test_merge's setUpModule stands in, for the same reasons
    disk_floor.start_clear()


class ModelGuard(tm.ModelGuard):
    """Inherits the test base's model guard case (test_merge.py), so this file's setUpModule is checked by it."""


MID_RUN = 41368432350  # a run of the same workflow between OLD_RUN and NEW_RUN


class NoneRequiredChecks(ScopedRepo, tm.Env):
    """merge.requiredChecks "none": the base names no required check, so the head reads from the checks and runs it has. Each case
    runs through the fake gh, as GhHalf does. Borrows GhHalf's helpers, as SilentWait does, so GhHalf's tests do not run twice."""
    set, calls, gh_host, go = tm.GhHalf.set, tm.GhHalf.calls, tm.GhHalf.gh_host, tm.GhHalf.go
    proven_parent = tm.GhHalf.proven_parent

    def setUp(self):  # the fake-gh setup of GhHalf.setUp, without its tests
        tm.Env.setUp(self)
        gh_case_setup(self)

    def none_host(self):
        return self.gh_host(required="none")

    def test_a_head_with_no_check_and_no_run_reads_green(self):
        self.set(checks_seq=[[]])
        host = self.none_host()
        head = host.pr(7)["head"]
        self.assertEqual((host.checks(7, warn=False, sha=head), host.runs(head)), ({}, []), "the fixture's head holds a check or a run")
        self.assertEqual(host.head_state(7), "green")

    def test_a_red_check_row_on_the_head_reads_green_under_none(self):
        # Under none the tool reads no CI run at all (decision private-repos-no-ci), so a failed check row holds nothing.
        self.set(checks_seq=[[("checks", "fail", "https://x/y")]])
        host = self.none_host()
        self.assertTrue(host.checks(7, warn=False, sha=host.pr(7)["head"]), "scope: the head reads no check row")
        self.assertEqual(host.head_state(7), "green")

    def test_confirm_does_not_stop_on_required_checks_when_none_is_set(self):
        self.set(checks_seq=[[]])
        rc, out = self.run_merge("7", "--confirm", host=self.none_host())
        self.assertEqual(rc, 0, out)
        self.assertIn(MERGE_CALL, self.calls())
        self.assertNotIn("branches/main/protection", self.calls(), "under requiredChecks none, the confirm read the base's branch protection")

    def test_a_pending_run_with_no_workflow_folder_does_not_hold_the_merge_under_none(self):
        # Under none the tool reads no CI run at all (decision private-repos-no-ci), so a run still pending holds nothing.
        self.set(checks_seq=[[]], runs_seq=[[("docs", "in_progress", "")]])
        host = self.none_host()
        self.assertTrue(host.run_state(host.pr(7)["head"])[1], "scope: the head's run does not read pending")
        rc, out = self.go(required="none")
        self.assertEqual(rc, 0, out)
        self.assertIn(MERGE_CALL, self.calls())
        self.assertEqual(self.paused, [], "the pending run waited before the merge")

    def test_an_old_red_run_on_the_head_does_not_refuse_the_merge_under_none(self):
        # Under none the tool reads no CI run at all (decision private-repos-no-ci), so a red run left on the head
        # from before its workflows were disabled holds nothing.
        self.set(checks_seq=[[]], runs_seq=[[("checks", "completed", "failure")]])
        host = self.none_host()
        self.assertTrue(host.run_state(host.pr(7)["head"])[0], "scope: the head's run does not read red")
        rc, out = self.go(required="none")
        self.assertEqual(rc, 0, out)
        self.assertIn(MERGE_CALL, self.calls())

    def test_an_old_red_run_on_the_head_still_refuses_under_a_listed_check(self):  # control: green on the old code
        self.set(checks_seq=[[("checks", "pass", "")]], runs_seq=[[("checks", "completed", "failure")]])
        rc, out = self.go(required=["checks"])
        self.assertEqual(rc, 1, out)
        self.assertIn("not green", out)
        self.assertNotIn(MERGE_CALL, self.calls())

    def test_a_red_main_run_does_not_refuse_the_merge_under_none(self):
        # Under none the tool reads no CI run at all (decision private-repos-no-ci), main's runs included.
        push_base(self, {".github/workflows/checks.yml": MAIN_WORKFLOW})  # only a workflow file on main is judged
        self.set(checks_seq=[[]], base_runs=[main_run(901, "failure")], base_jobs={"901": [main_job("scope", "success"), main_job("checks", "failure", 20)]})
        rc, out = self.go(required="none")
        self.assertEqual(rc, 0, out)
        self.assertIn(MERGE_CALL, self.calls())

    def test_head_read_under_first_proof_with_a_green_check_and_no_rollup_reads_pending(self):
        """The guard's read (Host.head_read) waits for the all-jobs-passed rollup under first-proof, as confirm does: a green check that is not the
        rollup is no proof of the head, so the head reads pending, not green."""
        self.set(checks_seq=[[("checks", "pass", "")]])
        host = self.gh_host(required="first-proof")
        host.cwd = self.co
        verdict, detail = host.head_read(7)
        self.assertEqual(verdict, "pending", detail)

    def test_head_read_under_first_proof_with_no_check_and_no_run_reads_pending(self):  # control: no check and no run reads pending already
        self.set(checks_seq=[[]])
        host = self.gh_host(required="first-proof")
        host.cwd = self.co
        verdict, detail = host.head_read(7)
        self.assertEqual(verdict, "pending", detail)

    def test_head_read_under_first_proof_with_a_red_rollup_reads_red(self):  # control: a red check already reads red
        self.set(checks_seq=[[("all-jobs-passed", "fail", ""), ("checks", "pass", "")]])
        host = self.gh_host(required="first-proof")
        host.cwd = self.co
        verdict, detail = host.head_read(7)
        self.assertEqual(verdict, "red", detail)

    def test_head_read_under_first_proof_with_a_green_rollup_reads_green(self):  # control: a green rollup already reads green
        self.set(checks_seq=[[("all-jobs-passed", "pass", ""), ("checks", "pass", "")]])
        host = self.gh_host(required="first-proof")
        host.cwd = self.co
        verdict, detail = host.head_read(7)
        self.assertEqual(verdict, "green", detail)

    def test_head_read_under_none_reads_green_with_no_ci_read(self):  # control: green on the old code, which reads no run under none
        self.set(checks_seq=[[("checks", "fail", "")]], runs_seq=[[("checks", "completed", "failure")]])
        host = self.gh_host(required="none")
        host.cwd = self.co
        verdict, detail = host.head_read(7)
        self.assertEqual(verdict, "green", detail)
        self.assertEqual([line for line in self.calls().splitlines() if "check-runs" in line or "actions/runs" in line], [],
                         "under none head_read read a CI run")

    def test_a_red_main_run_does_not_refuse_the_merge_under_a_listed_check(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main. It was a refusal under a listed check."""
        push_base(self, {".github/workflows/checks.yml": MAIN_WORKFLOW})
        self.proven_parent()  # the head is a clean merge of main: its proof is read on the parent the fake gh must know
        self.set(base_runs=[main_run(901, "failure")], base_jobs={"901": [main_job("scope", "success"), main_job("checks", "failure", 20)]})
        rc, out = self.go(required=["checks"])
        self.assertEqual(rc, 0, out)
        self.assertIn("main is RED", out)
        self.assertIn(MERGE_CALL, self.calls())

    def run_main_with_gh_host(self, *args, required="protection"):
        """merge.main with no host argument, so main reads the required checks from the config of the base, as in production. The gh host of
        this case stands in for the Host main builds. -> (rc, stdout and stderr together)."""
        host = self.gh_host(required=required)
        out, err = io.StringIO(), io.StringIO()
        cwd = os.getcwd()
        os.chdir(self.co)
        try:
            class StandInHost(type):  # main's `isinstance(h, Host)` gate needs a type: the stand-in builds `host` and answers as its own instance
                def __call__(cls, **kw):
                    return host
                def __instancecheck__(cls, obj):
                    return obj is host
            with unittest.mock.patch.object(merge, "Host", StandInHost("Host", (), {})), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = merge.main(list(args), lock=self.lock)
        finally:
            os.chdir(cwd)
        return rc, out.getvalue() + err.getvalue()

    def test_a_setup_pr_whose_head_stamp_says_none_merges_with_no_flag(self):
        # A setup PR (decision private-repos-no-ci) whose own head stamp says "none" lints and merges from that
        # stamp, with no flag. Main still pins protection, and that protection requires a check the head does not run.
        put_base_config(self, json.dumps(dict(CONFIG, merge=dict(CONFIG["merge"], requiredChecks="protection"))))
        self.on("feat", {".github/stamp.json": json.dumps(dict(CONFIG, merge=dict(CONFIG["merge"], requiredChecks="none")))})
        self.set(contexts=["checks"], checks_seq=[[]], issue_comments=[lint_comment(501, self.head("feat"))])  # under none the join needs a lane-lint comment that names the head (step pushdown-runs-child-lane-lint)
        self.assertEqual(self.gh_host(required="protection").required_names(), ["checks"], "scope: main's protection does not require checks")
        rc, out = self.run_main_with_gh_host("7", "--confirm")
        self.assertEqual(rc, 0, out)
        self.assertIn(MERGE_CALL, self.calls())

    def test_a_setup_pr_whose_head_stamp_sets_a_bad_deadline_is_refused(self):
        # The head's stamp is the one main reads, so its deadline is validated too: the only reader of merge.deadlineMinutes is the config check.
        put_base_config(self, json.dumps(dict(CONFIG, merge=dict(CONFIG["merge"], requiredChecks="protection"))))
        self.on("feat", {".github/stamp.json": json.dumps(dict(CONFIG, merge=dict(CONFIG["merge"], requiredChecks="none", deadlineMinutes=0)))})
        self.set(contexts=["checks"], checks_seq=[[]])
        rc, out = self.run_main_with_gh_host("7", "--confirm")
        self.assertEqual(rc, 1, out)
        self.assertIn("deadlineMinutes", out)
        self.assertNotIn(MERGE_CALL, self.calls())

    def test_a_head_stamp_that_is_not_none_does_not_replace_the_base_stamp(self):
        # Only a setup PR's own head stamp that says "none" counts (decision private-repos-no-ci). A head stamp
        # that names other checks is not the config, so main's stamp decides, and it names checks.
        put_base_config(self, complete_config())
        self.on("feat", {".github/stamp.json": json.dumps(dict(CONFIG, merge=dict(CONFIG["merge"], requiredChecks=["gate"])))})
        head = sh(self.other, "git", "rev-parse", "feat")
        self.assertEqual(json.loads(sh(self.other, "git", "show", f"{head}:.github/stamp.json"))["merge"]["requiredChecks"], ["gate"], "scope: the head's stamp does not name gate")
        self.assertEqual(json.loads(sh(self.other, "git", "show", "origin/main:.github/stamp.json"))["merge"]["requiredChecks"], ["checks"], "scope: main's stamp does not name checks")
        cfg = merge.load_config(self.co, "main", merge.DEFAULT_CONFIG, head=head, branch="feat")
        self.assertEqual(cfg["merge"]["requiredChecks"], ["checks"], "a head stamp with requiredChecks ['gate'] replaced main's stamp")

    def base_fields_stamp(self):
        """Main's stamp, with each merge field that a setup head's stamp must not replace set off its default, so a case sees each one come from main."""
        return json.dumps(dict(CONFIG, merge=dict(CONFIG["merge"], requiredChecks="protection", method="squash", deleteBranch=False,
                                                  standingGrant=False, afterMerge=["make release"],
                                                  ignoreChecks=[{"name": "lint", "reason": "a known flake"}],
                                                  keepBranches=["release"], readyChecks=["check invariants"])))

    def assert_base_fields(self, m, source):
        """-> each merge field that main's stamp sets (base_fields_stamp) reads as main sets it. `source` names the stamp that must not replace it."""
        kept = (("standingGrant", False), ("afterMerge", ["make release"]), ("ignoreChecks", [{"name": "lint", "reason": "a known flake"}]),
                ("keepBranches", ["release"]), ("readyChecks", ["check invariants"]), ("deleteBranch", False), ("method", "squash"))
        for field, want in kept:
            with self.subTest(field=field):
                self.assertEqual(m.get(field), want, f"the {source} replaced main's merge.{field}")

    def head_setup_config(self, head_merge):
        """Put main's base_fields_stamp on origin, then commit `head_merge` as the feat branch's stamp. -> the head sha, read from the other clone."""
        put_base_config(self, self.base_fields_stamp())
        self.on("feat", {".github/stamp.json": json.dumps(dict(CONFIG, merge=head_merge))})
        return sh(self.other, "git", "rev-parse", "feat")

    def test_a_setup_head_none_stamp_still_sets_required_checks(self):  # control: green on the old code
        head = self.head_setup_config({"requiredChecks": "none"})
        cfg = merge.load_config(self.co, "main", merge.DEFAULT_CONFIG, head=head, branch="feat")
        self.assertEqual(cfg["merge"]["requiredChecks"], "none", "a setup head's none stamp did not set requiredChecks")

    def test_a_setup_head_none_stamp_keeps_each_field_of_main_merge_block(self):
        # A PR never loosens its own gate (decision private-repos-no-ci). The head's stamp sets requiredChecks
        # only, so every other merge field is main's.
        head = self.head_setup_config({"requiredChecks": "none"})
        self.assertEqual(json.loads(sh(self.other, "git", "show", f"{head}:.github/stamp.json"))["merge"], {"requiredChecks": "none"}, "scope: the head's stamp sets more than requiredChecks")
        self.assertIs(json.loads(sh(self.other, "git", "show", "origin/main:.github/stamp.json"))["merge"]["standingGrant"], False, "scope: main's stamp does not set standingGrant false")
        cfg = merge.load_config(self.co, "main", merge.DEFAULT_CONFIG, head=head, branch="feat")
        self.assertEqual(cfg["merge"]["requiredChecks"], "none", "scope: the head's none stamp was not the config")
        self.assert_base_fields(cfg["merge"], "head's none stamp")

    def test_a_setup_head_none_stamp_sets_no_base_field_of_its_own(self):
        # A PR never loosens its own gate (decision private-repos-no-ci). The head sets values for the base's
        # fields too, and none of them reaches the config: only requiredChecks comes from the head.
        head = self.head_setup_config({"requiredChecks": "none", "method": "rebase", "deleteBranch": True, "standingGrant": True,
                                       "afterMerge": ["make nothing"], "keepBranches": ["other"]})
        self.assertEqual(json.loads(sh(self.other, "git", "show", f"{head}:.github/stamp.json"))["merge"]["method"], "rebase", "scope: the head's stamp does not set method")
        cfg = merge.load_config(self.co, "main", merge.DEFAULT_CONFIG, head=head, branch="feat")
        self.assertEqual(cfg["merge"]["requiredChecks"], "none", "scope: the head's none stamp was not the config")
        self.assert_base_fields(cfg["merge"], "head's own stamp")

    def requiredChecks_at(self, ref):
        """-> requiredChecks as the stamp at `ref` (a commit, or origin/main) says it, read from the other clone."""
        return json.loads(sh(self.other, "git", "show", f"{ref}:.github/stamp.json"))["merge"].get("requiredChecks")

    def test_a_none_head_stamp_the_pr_did_not_change_yields_to_main(self):
        # A PR never loosens its own gate (decision private-repos-no-ci). The base said "none" when the PR was cut,
        # and the PR left it there. Main says "protection" now, so main's stamp decides.
        put_base_config(self, json.dumps(dict(CONFIG, merge=dict(CONFIG["merge"], requiredChecks="none"))))
        self.on("feat", {"docs/notes.md": "a note\n"})  # the PR's own change: its stamp still says none
        put_base_config(self, json.dumps(dict(CONFIG, merge=dict(CONFIG["merge"], requiredChecks="protection"))), takes_head=False)
        head = sh(self.other, "git", "rev-parse", "feat")
        base = sh(self.other, "git", "merge-base", head, "origin/main")
        self.assertEqual(self.requiredChecks_at(base), "none", "scope: the merge base does not say none")
        self.assertEqual(self.requiredChecks_at(head), "none", "scope: the head does not say none")
        self.assertEqual(self.requiredChecks_at("origin/main"), "protection", "scope: main does not say protection")
        cfg = merge.load_config(self.co, "main", merge.DEFAULT_CONFIG, head=head, branch="feat")
        self.assertEqual(cfg["merge"]["requiredChecks"], "protection", "the head's none stamp, which the PR did not change, replaced main's stamp")

    def test_a_none_head_stamp_the_pr_changed_still_counts_over_a_protection_base(self):  # control: green on the old code
        put_base_config(self, json.dumps(dict(CONFIG, merge=dict(CONFIG["merge"], requiredChecks="protection"))))
        self.on("feat", {".github/stamp.json": json.dumps(dict(CONFIG, merge=dict(CONFIG["merge"], requiredChecks="none")))})  # the PR changes it
        head = sh(self.other, "git", "rev-parse", "feat")
        base = sh(self.other, "git", "merge-base", head, "origin/main")
        self.assertEqual(self.requiredChecks_at(base), "protection", "scope: the merge base does not say protection")
        self.assertEqual(self.requiredChecks_at(head), "none", "scope: the head does not say none")
        cfg = merge.load_config(self.co, "main", merge.DEFAULT_CONFIG, head=head, branch="feat")
        self.assertEqual(cfg["merge"]["requiredChecks"], "none", "a none stamp the PR changed did not set requiredChecks")

    def test_head_read_does_not_take_an_unchanged_none_stamp_over_main(self):
        # The guard reads the head through head_read, which takes the same stamp rule as load_config. The base said "none" when the PR was cut
        # and says "protection" now, so the head reads as its checks and runs say: none, so pending.
        put_base_config(self, json.dumps(dict(CONFIG, merge=dict(CONFIG["merge"], requiredChecks="none"))))
        self.on("feat", {"docs/notes.md": "a note\n"})
        put_base_config(self, json.dumps(dict(CONFIG, merge=dict(CONFIG["merge"], requiredChecks="protection"))), takes_head=False)
        self.set(checks_seq=[[]])
        sh(self.co, "git", "fetch", "-q", "origin")  # head_read reads the stamp in the checkout gh runs in: the head must be there
        head = sh(self.other, "git", "rev-parse", "feat")
        self.assertEqual(self.requiredChecks_at(head), "none", "scope: the head does not say none")
        self.assertEqual(self.requiredChecks_at("origin/main"), "protection", "scope: main does not say protection")
        cwd = os.getcwd()
        os.chdir(self.co)
        try:
            verdict, detail = self.gh_host().head_read(7)
        finally:
            os.chdir(cwd)
        self.assertEqual(verdict, "pending", f"the head's unchanged none stamp read the head green over main's protection ({detail!r})")

    def test_a_blocked_pull_request_under_none_refuses_and_names_the_branch_protection(self):
        # GitHub reads the pull request BLOCKED: the base's branch protection still requires a check that this head does not report.
        # Under none the tool reads no protection, so the refusal must name the cause itself: the branch protection, and the setting
        # that names no check.
        put_base_config(self, json.dumps(dict(CONFIG, merge=dict(CONFIG["merge"], requiredChecks="none"))))
        self.set(contexts=["gate"], pr_raw={"mergeable_state": "blocked"}, issue_comments=[lint_comment(501, self.head("feat"))])  # the protection requires gate; the head reports only checks; none owes a lane-lint PASS (step pushdown-runs-child-lane-lint)
        host = self.none_host()
        self.assertEqual(host.pr(7)["merge_state"], "BLOCKED", "scope: the pull request does not read BLOCKED")
        rc, out = self.run_merge("7", "--confirm", host=host)
        self.assertEqual(rc, 1, out)
        self.assertNotIn(MERGE_CALL, self.calls(), "the merge call was sent for a BLOCKED pull request")
        self.assertRegex(out, "branch protection", "the refusal does not name the branch protection as the cause:\n" + out)
        self.assertIn("requiredChecks", out, "the refusal does not name the setting that reads no check:\n" + out)


class SupersededRuns(tm.Env):
    """A cancelled run of a workflow is superseded when a newer run of that same workflow (a larger run id) is on the head. Host.checks
    drops that run's check rows, so every caller judges the head by the newer run. A failed or cancelled run's fail or timeout row drops
    too when the newest run of its workflow that has a row of that check name passed or is pending. Never dropped: a row with no run link,
    a commit status, a fail or timeout row whose newest same-name run is red or skipped, or is not listed by the runs read, a fail or
    timeout row with no newer run of its workflow that has that check name, a cancelled run with no newer run of its workflow, and every
    row when the runs read fails or lists no such run.
    Fixtures run through checks() then classify, and through head_read and head_state, with the fake's runs_seq as the workflow runs.
    Not a GhHalf subclass: the GhHalf tests must not run twice."""
    set, calls, gh_host, go = tm.GhHalf.set, tm.GhHalf.calls, tm.GhHalf.gh_host, tm.GhHalf.go

    def setUp(self):
        super().setUp()
        gh_case_setup(self)

    def head_rows(self, rows, runs):
        """The head's check rows, the same on every read, and its workflow runs. A row is (name, bucket, link) or (name, bucket, link, "status").
        A run is (name, status, conclusion, run id). The newest run comes first, as gh lists it."""
        self.set(checks_seq=[list(rows)], runs_seq=[list(runs)])

    def superseded_head(self):
        """A head whose old run was cancelled by concurrency. Its fan-in job ran (always()) and failed.
        The newer run passed every job. The three forms: a failed fan-in job, a job cancelled in the old run beside a pass, and a job cancelled
        in the old run beside a skip in the newer run."""
        self.head_rows(
            [("all-jobs-passed", "fail", job_link(OLD_RUN, 101)), ("lint", "cancel", job_link(OLD_RUN, 102)),
             ("e2e", "cancel", job_link(OLD_RUN, 103)), ("lint", "pass", job_link(NEW_RUN, 201)),
             ("e2e", "skipping", job_link(NEW_RUN, 202)), ("all-jobs-passed", "pass", job_link(NEW_RUN, 203)),
             ("scope", "pass", job_link(NEW_RUN, 204))],
            [("checks", "completed", "success", NEW_RUN), ("checks", "completed", "cancelled", OLD_RUN)])

    def judged(self, names):
        """checks() then classify, as the wait and the preview take them: (red, pending)."""
        red, pending, _ = merge.Host.classify(self.gh_host().checks(7, warn=False), names)
        return red, pending

    def test_a_failed_fan_in_job_of_a_cancelled_older_run_under_a_green_newer_run_is_green(self):
        self.superseded_head()
        self.assertEqual(self.judged(["all-jobs-passed"]), ([], []))
        rc, out = self.go(required=["all-jobs-passed"])
        self.assertEqual(rc, 0, out)
        self.assertIn(MERGE_CALL, self.calls())

    def test_a_cancel_in_the_older_run_beside_a_skip_in_the_newer_run_is_not_red(self):
        self.head_rows(
            [("e2e", "cancel", job_link(OLD_RUN, 103)), ("e2e", "skipping", job_link(NEW_RUN, 202)), ("all-jobs-passed", "pass", job_link(NEW_RUN, 203))],
            [("checks", "completed", "success", NEW_RUN), ("checks", "completed", "cancelled", OLD_RUN)])
        self.assertEqual(self.judged(["all-jobs-passed"]), ([], []))
        rc, out = self.go(required=["all-jobs-passed"])
        self.assertEqual(rc, 0, out)
        self.assertIn(MERGE_CALL, self.calls())

    def test_a_red_newest_run_beside_a_cancelled_older_run_is_refused(self):
        self.head_rows(
            [("lint", "fail", job_link(NEW_RUN, 201)), ("unit", "cancel", job_link(OLD_RUN, 101)), ("unit", "pass", job_link(NEW_RUN, 202))],
            [("checks", "completed", "failure", NEW_RUN), ("checks", "completed", "cancelled", OLD_RUN)])
        red, _ = self.judged(["lint", "unit"])
        self.assertTrue(any(r.startswith("lint: fail") for r in red), red)
        rc, out = self.go(required=["lint", "unit"])
        self.assertEqual(rc, 1, out)
        self.assertIn("a check is red: lint: fail", out)
        self.assertNotIn(MERGE_CALL, self.calls())

    def test_a_cancelled_newest_run_beside_a_green_older_run_is_refused(self):
        # No newer run of its workflow exists, so the newest run is never superseded. Its cancelled job is one the older run does not report.
        self.head_rows(
            [("lint", "cancel", job_link(NEW_RUN, 201)), ("unit", "pass", job_link(OLD_RUN, 101))],
            [("checks", "completed", "cancelled", NEW_RUN), ("checks", "completed", "success", OLD_RUN)])
        red, _ = self.judged(["lint", "unit"])
        self.assertTrue(any(r.startswith("lint: cancel") for r in red), red)
        rc, out = self.go(required=["lint", "unit"])
        self.assertEqual(rc, 1, out)
        self.assertNotIn(MERGE_CALL, self.calls())

    def test_a_pending_newest_run_beside_a_cancelled_older_run_is_pending(self):
        self.head_rows(
            [("lint", "pending", job_link(NEW_RUN, 201)), ("unit", "cancel", job_link(OLD_RUN, 101))],
            [("checks", "in_progress", "", NEW_RUN), ("checks", "completed", "cancelled", OLD_RUN)])
        verdict, detail = self.gh_host().head_read(7)
        self.assertEqual(verdict, "pending", detail)
        self.assertIn("lint", detail)
        self.assertNotIn("unit", detail)
        self.assertEqual(self.gh_host(required=["lint"]).head_state(7), "pending: lint")

    def test_an_older_failed_run_beside_a_newer_green_run_is_green(self):
        # A failed run is superseded like a cancelled one: the newer run of its workflow passed the same check, so the old red row drops.
        self.head_rows(
            [("lint", "fail", job_link(OLD_RUN, 101)), ("lint", "pass", job_link(NEW_RUN, 201))],
            [("checks", "completed", "success", NEW_RUN), ("checks", "completed", "failure", OLD_RUN)])
        self.assertEqual(self.judged(["lint"]), ([], []))
        rc, out = self.go(required=["lint"])
        self.assertEqual(rc, 0, out)
        self.assertIn(MERGE_CALL, self.calls())

    def test_two_failed_runs_of_milestone_proof_beside_a_newer_green_run_are_green(self):
        # The incident: "milestone-proof (suite)" failed in two older runs, and the newest run passed it.
        name = "milestone-proof (suite)"
        self.head_rows(
            [(name, "fail", job_link(OLD_RUN, 101)), (name, "fail", job_link(MID_RUN, 151)), (name, "pass", job_link(NEW_RUN, 201))],
            [("checks", "completed", "success", NEW_RUN), ("checks", "completed", "failure", MID_RUN), ("checks", "completed", "failure", OLD_RUN)])
        self.assertEqual(self.judged([name]), ([], []))
        rc, out = self.go(required=[name])
        self.assertEqual(rc, 0, out)
        self.assertIn(MERGE_CALL, self.calls())

    def test_a_failed_newest_run_is_refused_when_an_older_run_passed_the_check(self):
        # The newest run decides. A pass in a run between two failures does not clear the newest run's failure.
        self.head_rows(
            [("lint", "fail", job_link(OLD_RUN, 101)), ("lint", "pass", job_link(MID_RUN, 151)), ("lint", "fail", job_link(NEW_RUN, 201))],
            [("checks", "completed", "failure", NEW_RUN), ("checks", "completed", "success", MID_RUN), ("checks", "completed", "failure", OLD_RUN)])
        red, _ = self.judged(["lint"])
        self.assertTrue(any(r.startswith("lint: fail") for r in red), red)
        rc, out = self.go(required=["lint"])
        self.assertEqual(rc, 1, out)
        self.assertIn("a check is red: lint: fail", out)
        self.assertNotIn(MERGE_CALL, self.calls())

    def test_a_newest_run_failed_row_beside_its_own_pass_of_the_same_name_is_refused(self):
        # The newest run's pass row must not clear that run's own failure. Only the older run's red row may drop.
        self.head_rows(
            [("test", "fail", job_link(OLD_RUN, 101)), ("test", "pass", job_link(NEW_RUN, 201)), ("test", "fail", job_link(NEW_RUN, 202))],
            [("checks", "completed", "failure", NEW_RUN), ("checks", "completed", "failure", OLD_RUN)])
        self.assertEqual([r["databaseId"] for r in self.gh_host().runs(self.head())], [NEW_RUN, OLD_RUN], "the runs read's list")  # scope first
        red, _ = self.judged(["test"])
        self.assertTrue(any(r.startswith("test: fail") for r in red), red)
        rc, out = self.go(required=["test"])
        self.assertEqual(rc, 1, out)
        self.assertIn("a check is red: test: fail", out)
        self.assertNotIn(MERGE_CALL, self.calls())

    def test_an_older_failed_run_beside_a_newer_pending_run_is_pending(self):
        # The newer run holds the wait, so the older run's failure is not red.
        self.head_rows(
            [("lint", "fail", job_link(OLD_RUN, 101)), ("lint", "pending", job_link(NEW_RUN, 201))],
            [("checks", "in_progress", "", NEW_RUN), ("checks", "completed", "failure", OLD_RUN)])
        red, _ = self.judged(["lint"])
        self.assertEqual(red, [], "the older run's failure is not red beside the newer run's pending row")
        verdict, detail = self.gh_host().head_read(7)
        self.assertEqual(verdict, "pending", detail)
        self.assertIn("lint", detail)
        self.assertEqual(self.gh_host(required=["lint"]).head_state(7), "pending: lint")

    def test_a_check_with_only_failed_runs_is_refused(self):
        # Two failed runs and no green run: neither run's failure is superseded.
        self.head_rows(
            [("lint", "fail", job_link(OLD_RUN, 101)), ("lint", "fail", job_link(NEW_RUN, 201))],
            [("checks", "completed", "failure", NEW_RUN), ("checks", "completed", "failure", OLD_RUN)])
        red, _ = self.judged(["lint"])
        self.assertTrue(any(r.startswith("lint: fail") for r in red), red)
        rc, out = self.go(required=["lint"])
        self.assertEqual(rc, 1, out)
        self.assertIn("a check is red: lint: fail", out)
        self.assertNotIn(MERGE_CALL, self.calls())

    def test_a_failed_run_of_another_workflow_with_the_same_check_name_stays_red(self):
        # Workflows 7 and 8 both name their run "checks". The newer run is workflow 8's, so it does not supersede workflow 7's failed run.
        self.head_rows(
            [("lint", "fail", job_link(OLD_RUN, 101)), ("lint", "pass", job_link(NEW_RUN, 201)), ("unit", "pass", job_link(NEW_RUN, 202))],
            [("checks", "completed", "success", NEW_RUN, 8), ("checks", "completed", "failure", OLD_RUN, 7)])
        red, _ = self.judged(["lint", "unit"])
        self.assertTrue(any(r.startswith("lint: fail") for r in red), red)
        rc, out = self.go(required=["lint", "unit"])
        self.assertEqual(rc, 1, out)
        self.assertIn("a check is red: lint: fail", out)
        self.assertNotIn(MERGE_CALL, self.calls())

    def test_a_failed_run_with_no_newer_row_of_its_check_name_is_refused(self):
        # The newer run must carry a passing or pending row of the name, and the runs read must list that run. Each shape is refused.
        two_runs = [("checks", "completed", "success", NEW_RUN), ("checks", "completed", "failure", OLD_RUN)]
        cases = {
            "the newer run has no row of the name": ([("lint", "fail", job_link(OLD_RUN, 101)), ("unit", "pass", job_link(NEW_RUN, 202))], two_runs, [NEW_RUN, OLD_RUN]),
            "the newer run skipped the name": ([("lint", "fail", job_link(OLD_RUN, 101)), ("lint", "skipping", job_link(NEW_RUN, 201)),
                                                ("unit", "pass", job_link(NEW_RUN, 202))], two_runs, [NEW_RUN, OLD_RUN]),
            "the runs read does not list the newer run": ([("lint", "fail", job_link(OLD_RUN, 101)), ("lint", "pass", job_link(NEW_RUN, 201))],
                                                          [("checks", "completed", "failure", OLD_RUN)], [OLD_RUN]),
        }
        for label, (rows, runs, listed) in cases.items():
            with self.subTest(label):
                self.head_rows(rows, runs)
                self.assertEqual([r["databaseId"] for r in self.gh_host().runs(self.head())], listed, "the runs read's list")  # scope first
                red, _ = self.judged(["lint", "unit"])
                self.assertTrue(any(r.startswith("lint: fail") for r in red), red)
                verdict, detail = self.gh_host().head_read(7)
                self.assertEqual(verdict, "red", detail)
                rc, out = self.go(required=["lint", "unit"])
                self.assertEqual(rc, 1, out)
                self.assertNotIn(MERGE_CALL, self.calls())

    def test_a_green_check_on_another_open_head_does_not_clear_a_red_run_here(self):
        # The other head's pass is its own. This head's runs list only its failed run, so nothing newer on this head clears the red row.
        other = "c" * 40
        self.set(open_prs=[["lane", other, "main"]], other_rows={other: [("lint", "pass", job_link(NEW_RUN, 201))]})
        self.head_rows([("lint", "fail", job_link(OLD_RUN, 101))], [("checks", "completed", "failure", OLD_RUN)])
        self.assertEqual(self.gh_host().checks(7, warn=False, sha=other), {"lint": [("pass", job_link(NEW_RUN, 201))]})  # scope first
        self.assertEqual([r["databaseId"] for r in self.gh_host().runs(self.head())], [OLD_RUN], "the runs read's list")
        red, _ = self.judged(["lint"])
        self.assertTrue(any(r.startswith("lint: fail") for r in red), red)
        verdict, detail = self.gh_host().head_read(7)
        self.assertEqual(verdict, "red", detail)

    def test_two_workflows_on_one_head_do_not_hide_each_other(self):
        # checks: its cancelled run is superseded by its newer run. ci: its cancelled run has no newer ci run, though a newer checks run exists.
        # The ci run stays red, and the checks run's cancel is dropped.
        self.head_rows(
            [("lint", "cancel", job_link(OLD_RUN, 101)), ("lint", "pass", job_link(NEW_RUN, 201)), ("unit", "pass", job_link(NEW_RUN, 202)),
             ("ci-audit", "cancel", job_link(CI_RUN, 301))],
            [("checks", "completed", "success", NEW_RUN), ("ci", "completed", "cancelled", CI_RUN), ("checks", "completed", "cancelled", OLD_RUN)])
        red, _ = self.judged(["lint", "unit", "ci-audit"])
        self.assertTrue(any(r.startswith("ci-audit: cancel") for r in red), red)
        self.assertFalse(any(r.startswith("lint:") for r in red), red)
        verdict, detail = self.gh_host().head_read(7)
        self.assertEqual(verdict, "red", detail)
        self.assertIn("workflow ci: cancelled", detail)

    def test_a_check_run_with_no_run_link_and_a_status_beside_a_superseded_run_are_kept(self):
        self.head_rows(
            [("lint", "cancel", job_link(OLD_RUN, 101)), ("lint", "pass", job_link(NEW_RUN, 201)),
             ("deploy", "fail", ""), ("legacy", "fail", "https://x/s", "status")],
            [("checks", "completed", "success", NEW_RUN), ("checks", "completed", "cancelled", OLD_RUN)])
        got = self.gh_host().checks(7, warn=False)
        self.assertEqual(got["deploy"], [("fail", "")])
        self.assertEqual(got["legacy"], [("fail", "https://x/s")])
        red, _ = self.judged(["lint", "deploy", "legacy"])
        self.assertTrue(any(r.startswith("deploy: fail") for r in red), red)
        self.assertTrue(any(r.startswith("legacy: fail") for r in red), red)
        self.assertFalse(any(r.startswith("lint:") for r in red), red)

    def test_head_read_and_head_state_show_the_newer_green_run_green(self):
        # The guard reads the head with head_read, and the preview with head_state. Both judge this head green.
        self.superseded_head()
        self.assertEqual(self.gh_host(required=["all-jobs-passed"]).head_read(7), ("green", ""))
        self.assertEqual(self.gh_host(required=["all-jobs-passed"]).head_state(7), "green")

    def test_a_failed_or_missing_runs_read_drops_nothing(self):
        self.superseded_head()
        for runs in ([], [("checks", "completed", "success", NEW_RUN)]):  # no run listed, then the old run not listed
            with self.subTest(listed=[r[3] for r in runs]):
                self.set(runs_seq=[list(runs)])
                red, _ = self.judged(["all-jobs-passed"])
                self.assertTrue(any(r.startswith("all-jobs-passed: fail") for r in red), red)
                self.assertEqual(self.gh_host().head_read(7)[0], "red")
        self.set(runs_seq=[[("checks", "completed", "success", NEW_RUN), ("checks", "completed", "cancelled", OLD_RUN)]],
                 runs_fail="failed to get runs: HTTP 500: Internal Server Error (https://api.github.com/repos/o/r/actions/runs)")
        verdict, detail = self.gh_host().head_read(7)
        self.assertIn(verdict, ("red", "unknown"), detail)
        self.assertNotEqual(verdict, "green")
        rc, out = self.go(required=["all-jobs-passed"])
        self.assertNotEqual(rc, 0, out)
        self.assertNotIn(MERGE_CALL, self.calls())

    def test_a_fail_row_of_a_cancelled_older_run_with_no_row_in_the_newer_run_is_refused(self):
        # The newer run of the workflow reports no row for lint. A newer run that does not report a job does not clear the old run's failure.
        self.head_rows(
            [("lint", "fail", job_link(OLD_RUN, 101)), ("unit", "pass", job_link(NEW_RUN, 202))],
            [("checks", "completed", "success", NEW_RUN), ("checks", "completed", "cancelled", OLD_RUN)])
        red, _ = self.judged(["lint", "unit"])
        self.assertTrue(any(r.startswith("lint: fail") for r in red), red)
        verdict, detail = self.gh_host().head_read(7)
        self.assertEqual(verdict, "red", detail)
        rc, out = self.go(required=["unit"])
        self.assertEqual(rc, 1, out)
        self.assertIn("a check is red: lint: fail", out)
        self.assertNotIn(MERGE_CALL, self.calls())

    def test_a_fail_row_of_a_cancelled_older_run_beside_a_skip_in_the_newer_run_is_refused(self):
        self.head_rows(
            [("lint", "fail", job_link(OLD_RUN, 101)), ("lint", "skipping", job_link(NEW_RUN, 201)), ("unit", "pass", job_link(NEW_RUN, 202))],
            [("checks", "completed", "success", NEW_RUN), ("checks", "completed", "cancelled", OLD_RUN)])
        red, _ = self.judged(["lint", "unit"])
        self.assertTrue(any(r.startswith("lint: fail") for r in red), red)
        rc, out = self.go(required=["lint", "unit"])
        self.assertEqual(rc, 1, out)
        self.assertIn("a check is red: lint: fail", out)
        self.assertNotIn(MERGE_CALL, self.calls())

    def test_a_fail_row_of_a_cancelled_older_run_beside_a_pending_row_of_the_newer_run_is_pending(self):
        self.head_rows(
            [("lint", "fail", job_link(OLD_RUN, 101)), ("lint", "pending", job_link(NEW_RUN, 201))],
            [("checks", "in_progress", "", NEW_RUN), ("checks", "completed", "cancelled", OLD_RUN)])
        verdict, detail = self.gh_host().head_read(7)
        self.assertEqual(verdict, "pending", detail)
        self.assertEqual(self.gh_host(required=["lint"]).head_state(7), "pending: lint")
        self.assertNotIn(MERGE_CALL, self.calls())

    def test_a_skip_or_cancel_row_of_a_cancelled_older_run_still_drops_beside_a_newer_skip(self):
        self.head_rows(
            [("lint", "skipping", job_link(OLD_RUN, 101)), ("lint", "skipping", job_link(NEW_RUN, 201)),
             ("e2e", "cancel", job_link(OLD_RUN, 102)), ("e2e", "skipping", job_link(NEW_RUN, 202)),
             ("unit", "pass", job_link(NEW_RUN, 203))],
            [("checks", "completed", "success", NEW_RUN), ("checks", "completed", "cancelled", OLD_RUN)])
        self.assertEqual(self.judged(["lint", "e2e", "unit"]), ([], []))
        rc, out = self.go(required=["unit"])
        self.assertEqual(rc, 0, out)
        self.assertIn(MERGE_CALL, self.calls())

    def test_two_workflows_sharing_a_name_do_not_supersede_each_other(self):
        # Workflow 7 and workflow 8 are both named checks. The newer run is workflow 8's, so it does not supersede workflow 7's cancelled run,
        # and that run's failed job stays red beside the newer run's pass.
        self.head_rows(
            [("lint", "fail", job_link(OLD_RUN, 101)), ("lint", "pass", job_link(NEW_RUN, 201)), ("unit", "pass", job_link(NEW_RUN, 202))],
            [("checks", "completed", "success", NEW_RUN, 8), ("checks", "completed", "cancelled", OLD_RUN, 7)])
        red, _ = self.judged(["lint", "unit"])
        self.assertTrue(any(r.startswith("lint: fail") for r in red), red)
        rc, out = self.go(required=["lint", "unit"])
        self.assertEqual(rc, 1, out)
        self.assertIn("a check is red: lint: fail", out)
        self.assertNotIn(MERGE_CALL, self.calls())

    def test_the_fake_gives_a_heads_runs_the_same_on_both_routes(self):
        # The fake answers `gh run list --commit` and the REST runs route with the same runs, so a builder may read either.
        self.set(runs_seq=[[("checks", "completed", "success", NEW_RUN, 7), ("ci", "completed", "cancelled", CI_RUN, 8), ("checks", "in_progress", "", OLD_RUN, 7)]])
        sha, host = self.head(), self.gh_host()
        c1, out1 = host.gh(["run", "list", "--commit", sha, "--limit", "100", "--json", "databaseId,name,status,conclusion,workflowDatabaseId"], self.co)
        c2, out2 = host.gh(["api", f"repos/{{owner}}/{{repo}}/actions/runs?head_sha={sha}", "-X", "GET"])
        self.assertEqual((c1, c2), (0, 0), out1 + out2)
        listed = [(r["databaseId"], r["name"], r["status"], r["conclusion"] or None, r["workflowDatabaseId"]) for r in json.loads(out1)]
        rest = [(r["id"], r["name"], r["status"], r["conclusion"], r["workflow_id"]) for r in json.loads(out2)["workflow_runs"]]
        self.assertEqual(rest, listed)
        self.assertEqual(listed[0], (NEW_RUN, "checks", "completed", "success", 7))
        c3, out3 = host.gh(["run", "list", "--commit", sha, "--json", "noSuchField"], self.co)
        self.assertNotEqual(c3, 0, out3)  # an unknown field is gh's refusal
        self.set(runs_fail="failed to get runs: HTTP 500")
        c4, _ = host.gh(["api", f"repos/{{owner}}/{{repo}}/actions/runs?head_sha={sha}", "-X", "GET"])
        self.assertNotEqual(c4, 0)


class CancelledProofReadsLiveHead(tm.Env):
    """A proven head whose runs were cancelled with no failed job reads like a pending one, so the live head's own green run is the proof. A failed job
    under it merges too when that run ran its checks job (decision merge-needs-current-base). The shape: the tool's clean merge of main on a lane commit, whose runs the lane's next push cancelled (concurrency
    cancel-in-progress), and whose own run is green. The fake gh serves each head's rows and runs, so classify, judge_runs and head_state read the
    state strings the real code reads. Not a GhHalf subclass: the GhHalf tests must not run twice."""
    set, calls, gh_host, go, proven_parent = tm.GhHalf.set, tm.GhHalf.calls, tm.GhHalf.gh_host, tm.GhHalf.go, tm.GhHalf.proven_parent

    def setUp(self):
        super().setUp()
        gh_case_setup(self)

    def merged_over_lane_commit(self, proven_rows, proven_runs, live_rows, live_runs, base_files=None):
        """The live head is git's clean merge of main above the lane commit, the proven head. The proven head answers `proven_rows` and `proven_runs`,
        and the live head answers `live_rows` and `live_runs` on every read. `base_files`: more files main gains in the same push (one push, so the
        head keeps one merge). -> (proven, live)."""
        self.leave_no_pending_record()  # a pending record's claim would sit above the proven head and end the walk there
        push_base(self, {"elsewhere.txt": "main moved\n", **(base_files or {})})  # main gains a commit the head lacks; push_base then merges main into the head (head_takes_base)
        proven = self.proven_parent(rows=proven_rows)  # the head is git's clean merge of main, so its first parent is the lane commit
        self.set(sha_runs={proven: proven_runs}, checks_seq=[live_rows], runs_seq=[live_runs])
        live = self.head()
        sh(self.co, "git", "fetch", "-q", "origin")  # the proof walk reads the commits in the checkout the tool runs in
        self.assertNotEqual(proven, live, "fixture: the live head is the proven head")
        self.assertEqual(merge.proven_head(self.co, live, "main", lambda: True), proven, "fixture: the proof walk does not stop at the lane commit")
        return proven, live

    def assert_refused_unmerged(self, rc, out, before):
        self.assertEqual(rc, 1, out)
        self.assertNotIn(MERGE_CALL, self.calls(), "the merge call was sent:\n" + out)
        self.assertEqual(self.refs(), before, "pushed on a refused merge:\n" + out)

    def refused_under_a_red_live_run(self, proven_rows, proven_runs):
        """Control: a red own run of the live head is never covered by a failed proof under it, whichever row failed under the proof."""
        proven, live = self.merged_over_lane_commit(
            proven_rows=proven_rows, proven_runs=proven_runs,
            live_rows=[("checks", "fail", job_link(NEW_RUN, 201))],
            live_runs=[("checks", "completed", "failure", NEW_RUN)])
        self.assertTrue(self.gh_host().head_state(7, live).startswith("red: "), "scope: the live head is not red")
        before = self.refs()
        rc, out = self.go()
        self.assert_refused_unmerged(rc, out, before)
        self.assertEqual(self.paused, [], "waited on the live head's red run instead of refusing:\n" + out)

    def head_state_in_checkout(self, host, n, sha):
        """head_state read in the checkout the run reads its caps from (run_once changes into it), so a scope read sees the same workflow files."""
        prior = os.getcwd()
        os.chdir(self.co)
        try:
            return host.head_state(n, sha)
        finally:
            os.chdir(prior)

    def test_a_cancelled_proof_with_no_failed_job_merges_on_the_live_heads_green_run(self):
        proven, live = self.merged_over_lane_commit(
            proven_rows=[("checks", "cancel", job_link(OLD_RUN, 101)), ("lint", "cancel", job_link(OLD_RUN, 102))],
            proven_runs=[("checks", "completed", "cancelled", OLD_RUN)],
            live_rows=[("checks", "pass", job_link(NEW_RUN, 201))],
            live_runs=[("checks", "completed", "success", NEW_RUN)])
        host = self.gh_host()
        # scope first: the proven head reads red by its cancels alone, and the live head reads green
        state = host.head_state(7, proven)
        self.assertTrue(state.startswith("red: ") and "cancel" in state and "fail" not in state, "scope: the proven head is not red by cancels alone: " + state)
        self.assertEqual(host.head_state(7, live), "green", "scope: the live head is not green")
        rc, out = self.go()
        self.assertEqual(rc, 0, "a cancelled proof with no failed job did not merge on the live head's own green run:\n" + out)
        self.assertIn(MERGE_CALL, self.calls(), "the merge call was not sent:\n" + out)
        self.assertEqual(self.paused, [], "waited instead of merging on the live head's own green run:\n" + out)

    def test_a_cancelled_run_beside_a_skipped_one_with_no_failure_merges_on_the_live_heads_green_run(self):
        # A cancelled run and a skipped run of one workflow, neither failed: the proof reads like a pending one, as in the case above.
        proven, live = self.merged_over_lane_commit(
            proven_rows=[("checks", "cancel", job_link(NEW_RUN, 101)), ("checks", "skipping", job_link(OLD_RUN, 202))],
            proven_runs=[("checks", "completed", "cancelled", NEW_RUN), ("checks", "completed", "skipped", OLD_RUN)],
            live_rows=[("checks", "pass", job_link(NEW_RUN + 1, 201))],
            live_runs=[("checks", "completed", "success", NEW_RUN + 1)])
        host = self.gh_host()
        # scope first: the proven head is red by a cancel and a skip, with no failed job, and the live head reads green
        state = host.head_state(7, proven)
        self.assertTrue(state.startswith("red: ") and "cancel" in state and "fail" not in state, "scope: the proven head is not red by cancels alone: " + state)
        self.assertEqual(host.head_state(7, live), "green", "scope: the live head is not green")
        rc, out = self.go()
        self.assertEqual(rc, 0, "a cancelled run beside a skipped one, with no failure, did not merge on the live head's own green run:\n" + out)
        self.assertIn(MERGE_CALL, self.calls(), "the merge call was not sent:\n" + out)
        self.assertEqual(self.paused, [], "waited instead of merging on the live head's own green run:\n" + out)

    def test_a_failed_job_under_a_cancelled_proof_merges_on_a_live_run_that_ran_its_checks(self):
        # Owner, typed in the consultant's chat, 20:31 CST Nov 25, 2026: "Q-A (a) approved, knowing it reverses R1 (10:49 Nov 23) for the case of a red older
        # lane commit under a green, fully run live head." Decision merge-needs-current-base. Re-pointed from the refusal this test expected: the proven
        # head's failed job no longer refuses when the live head's own green run ran its checks job.
        proven, live = self.merged_over_lane_commit(
            proven_rows=[("checks", "cancel", job_link(OLD_RUN, 101)), ("lint", "fail", job_link(OLD_RUN, 102))],
            proven_runs=[("checks", "completed", "cancelled", OLD_RUN)],
            live_rows=[("checks", "pass", job_link(NEW_RUN, 201))],
            live_runs=[("checks", "completed", "success", NEW_RUN)])
        host = self.gh_host()
        self.assertIn("lint: fail", host.head_state(7, proven), "scope: the proven head does not read its failed job")
        self.assertEqual(host.head_state(7, live), "green", "scope: the live head is not green")
        rc, out = self.go()
        self.assertEqual(rc, 0, "a red older lane commit under a green, fully run live head did not merge:\n" + out)
        self.assertIn(MERGE_CALL, self.calls(), "the merge call was not sent:\n" + out)
        self.assertEqual(self.paused, [], "waited instead of merging on the live head's own green run:\n" + out)

    def test_a_cancelled_proof_under_a_pending_live_run_refuses_control(self):
        # Control, passes on today's code and after the fix: the live head's own run is pending, so nothing is proven, and the refusal does not wait.
        proven, live = self.merged_over_lane_commit(
            proven_rows=[("checks", "cancel", job_link(OLD_RUN, 101))],
            proven_runs=[("checks", "completed", "cancelled", OLD_RUN)],
            live_rows=[("checks", "pending", "")],
            live_runs=[("checks", "in_progress", "")])
        host = self.gh_host()
        self.assertTrue(host.head_state(7, live).startswith("pending: "), "scope: the live head is not pending")
        before = self.refs()
        rc, out = self.go()
        self.assert_refused_unmerged(rc, out, before)
        self.assertEqual(self.paused, [], "waited on the live head's pending run instead of refusing:\n" + out)

    def test_a_cancelled_proof_under_a_red_live_run_refuses_control(self):
        # Control, passes on today's code and after the fix: a red own run of the live head is never covered by the proof under it.
        proven, live = self.merged_over_lane_commit(
            proven_rows=[("checks", "cancel", job_link(OLD_RUN, 101))],
            proven_runs=[("checks", "completed", "cancelled", OLD_RUN)],
            live_rows=[("checks", "fail", job_link(NEW_RUN, 201))],
            live_runs=[("checks", "completed", "failure", NEW_RUN)])
        host = self.gh_host()
        self.assertTrue(host.head_state(7, live).startswith("red: "), "scope: the live head is not red")
        before = self.refs()
        rc, out = self.go()
        self.assert_refused_unmerged(rc, out, before)

    def test_a_cancelled_proof_under_an_unread_live_run_refuses_control(self):
        # Control, passes on today's code and after the fix: an unread own run of the live head is never a green proof. The checks read fails from the
        # second read of a route on (checks_broken), so the proven head's read answers and the live head's read does not.
        proven, live = self.merged_over_lane_commit(
            proven_rows=[("checks", "cancel", job_link(OLD_RUN, 101))],
            proven_runs=[("checks", "completed", "cancelled", OLD_RUN)],
            live_rows=[("checks", "pass", job_link(NEW_RUN, 201))],
            live_runs=[("checks", "completed", "success", NEW_RUN)])
        self.set(n_runs=0, n_status=0, checks_broken=True, broken_from=1)
        host = self.gh_host()
        self.assertTrue(host.head_state(7, proven).startswith("red: "), "scope: the proven head was not read")
        self.assertTrue(host.head_state(7, live).startswith("unknown ("), "scope: the live head's read did not fail")
        self.set(n_runs=0, n_status=0)  # the run reads the proven head first, then the live head, as the scope reads did
        before = self.refs()
        rc, out = self.go()
        self.assert_refused_unmerged(rc, out, before)

    def test_a_cancelled_proof_with_no_run_of_the_live_head_refuses_control(self):
        # Control, passes on today's code and after the fix: a cancelled run alone is never proof, and a live head with no run of its own has none.
        proven, live = self.merged_over_lane_commit(
            proven_rows=[("checks", "cancel", job_link(OLD_RUN, 101))],
            proven_runs=[("checks", "completed", "cancelled", OLD_RUN)],
            live_rows=[],
            live_runs=[])
        host = self.gh_host()
        self.assertTrue(host.head_state(7, live).startswith("pending: "), "scope: the live head has a run of its own: " + host.head_state(7, live))
        before = self.refs()
        rc, out = self.go()
        self.assert_refused_unmerged(rc, out, before)
        self.assertEqual(self.paused, [], "waited on a run the live head does not have instead of refusing:\n" + out)

    def test_a_cancelled_own_run_of_the_live_head_under_a_green_proof_refuses_control(self):
        # Control, passes on today's code and after the fix: the ruling names a cancelled proof, not a cancelled run of the live head itself. A green
        # proof under a cancelled own run is refused, as it is today.
        proven, live = self.merged_over_lane_commit(
            proven_rows=[("checks", "pass", job_link(OLD_RUN, 101))],
            proven_runs=[("checks", "completed", "success", OLD_RUN)],
            live_rows=[("checks", "cancel", job_link(NEW_RUN, 201))],
            live_runs=[("checks", "completed", "cancelled", NEW_RUN)])
        host = self.gh_host()
        self.assertEqual(host.head_state(7, proven), "green", "scope: the proven head is not green")
        self.assertTrue(host.head_state(7, live).startswith("red: "), "scope: the live head's cancelled run does not read red")
        before = self.refs()
        rc, out = self.go()
        self.assert_refused_unmerged(rc, out, before)

    # ---- a failed row under a cancel-only proof: the live head's own green run that ran its checks job is the proof (owner, 20:31 CST Nov 25, 2026)

    def test_a_failed_row_named_like_a_cancel_entry_beside_cancelled_rows_merges_on_a_live_run_that_ran_its_checks(self):
        """Owner, typed 20:31 CST Nov 25, 2026: "Q-A (a) approved, knowing it reverses R1 (10:49 Nov 23) for the case of a red older lane commit under a green,
        fully run live head." Decision merge-needs-current-base. Re-pointed from the refusal this test expected: the live head's checks job passed."""
        # The failed job is named "deploy: cancel", so its entry holds the cancel text but is a failure: the cancel shape must match the whole entry.
        proven, live = self.merged_over_lane_commit(
            proven_rows=[("deploy: cancel", "fail", job_link(OLD_RUN, 103)), ("checks", "cancel", job_link(OLD_RUN, 101))],
            proven_runs=[("checks", "completed", "cancelled", OLD_RUN)],
            live_rows=[("checks", "pass", job_link(NEW_RUN, 201))],
            live_runs=[("checks", "completed", "success", NEW_RUN)])
        host = self.gh_host()
        state = host.head_state(7, proven)  # scope first: the proven head reads its failed job, and the live head reads green
        self.assertTrue(state.startswith("red: ") and "deploy: cancel: fail" in state, "scope: the proven head does not read its failed job: " + state)
        self.assertEqual(host.head_state(7, live), "green", "scope: the live head is not green")
        rc, out = self.go()
        self.assertEqual(rc, 0, "a failed row named like a cancel entry under a green, fully run live head did not merge:\n" + out)
        self.assertIn(MERGE_CALL, self.calls(), "the merge call was not sent:\n" + out)
        self.assertEqual(self.paused, [], "waited instead of merging on the live head's own green run:\n" + out)
        self.assertIn("deploy: cancel: fail", out, "the merge does not name the failed job of the proven head, so it was not read as a failure:\n" + out)

    def test_a_failed_row_named_like_a_cancel_entry_under_a_red_live_run_refuses_control(self):
        # Control, passes on today's code and after the fix: the live head's own run is red, so the failed proof under it is not covered.
        self.refused_under_a_red_live_run(
            proven_rows=[("deploy: cancel", "fail", job_link(OLD_RUN, 103)), ("checks", "cancel", job_link(OLD_RUN, 101))],
            proven_runs=[("checks", "completed", "cancelled", OLD_RUN)])

    def test_an_earlier_failed_attempt_of_a_cancelled_proof_refuses(self):
        # The latest rows of the proven commit are cancel-only: the next push cancelled the re-run of `checks`. Its first attempt failed, and only the
        # every-attempt read (filter=all, sha_attempts) holds that row. A failed job still refuses, so the live head's green run does not prove the commit.
        proven, live = self.merged_over_lane_commit(
            proven_rows=[("checks", "cancel", job_link(OLD_RUN, 101))],
            proven_runs=[("checks", "completed", "cancelled", OLD_RUN)],
            live_rows=[("checks", "pass", job_link(NEW_RUN, 201))],
            live_runs=[("checks", "completed", "success", NEW_RUN)])
        self.set(sha_attempts={proven: [("checks", "fail", job_link(OLD_RUN, 100)), ("checks", "cancel", job_link(OLD_RUN, 101))]})
        host = self.gh_host()
        state = host.head_state(7, proven)  # scope first: the latest rows of the proven head are cancel-only, and the live head reads green
        self.assertTrue(state.startswith("red: ") and "cancel" in state and "fail" not in state, "scope: the latest rows of the proven head are not cancel-only: " + state)
        self.assertEqual(host.head_state(7, live), "green", "scope: the live head is not green")
        before = self.refs()
        rc, out = self.go()
        self.assert_refused_unmerged(rc, out, before)
        self.assertIn("checks: fail", out, "the refusal does not name the failed earlier attempt of the proven head:\n" + out)

    def test_every_attempt_of_a_cancelled_proof_cancelled_or_passed_merges_control(self):
        # Control, passes on today's code and after the fix: every attempt of the proven commit was cancelled or passed, so the live head's green run is the proof.
        proven, live = self.merged_over_lane_commit(
            proven_rows=[("checks", "cancel", job_link(OLD_RUN, 101))],
            proven_runs=[("checks", "completed", "cancelled", OLD_RUN)],
            live_rows=[("checks", "pass", job_link(NEW_RUN, 201))],
            live_runs=[("checks", "completed", "success", NEW_RUN)])
        self.set(sha_attempts={proven: [("checks", "pass", job_link(OLD_RUN, 100)), ("checks", "cancel", job_link(OLD_RUN, 101))]})
        host = self.gh_host()
        self.assertTrue(host.head_state(7, proven).startswith("red: "), "scope: the proven head is not read as cancelled")
        self.assertEqual(host.head_state(7, live), "green", "scope: the live head is not green")
        rc, out = self.go()
        self.assertEqual(rc, 0, "a cancelled proof whose every attempt was cancelled or passed did not merge on the live head's own green run:\n" + out)
        self.assertIn(MERGE_CALL, self.calls(), "the merge call was not sent:\n" + out)
        self.assertEqual(self.paused, [], "waited instead of merging on the live head's own green run:\n" + out)

    def test_a_timed_out_run_beside_cancelled_rows_merges_on_a_live_run_that_ran_its_checks(self):
        # Owner, typed in the consultant's chat, 20:31 CST Nov 25, 2026: "Q-A (a) approved, knowing it reverses R1 (10:49 Nov 23) for the case of a red older
        # lane commit under a green, fully run live head." Decision merge-needs-current-base. Re-pointed from the refusal this test expected.
        proven, live = self.merged_over_lane_commit(
            proven_rows=[("checks", "cancel", job_link(OLD_RUN, 101)), ("lint", "cancel", job_link(OLD_RUN, 102))],
            proven_runs=[("checks", "completed", "timed_out", OLD_RUN)],
            live_rows=[("checks", "pass", job_link(NEW_RUN, 201))],
            live_runs=[("checks", "completed", "success", NEW_RUN)])
        host = self.gh_host()
        state = host.head_state(7, proven)  # scope first: the proven head reads its timed-out run, and the live head reads green
        self.assertTrue(state.startswith("red: ") and "workflow checks: timed_out" in state, "scope: the proven head does not read its timed-out run: " + state)
        self.assertEqual(host.head_state(7, live), "green", "scope: the live head is not green")
        rc, out = self.go()
        self.assertEqual(rc, 0, "a timed-out older run under a green, fully run live head did not merge:\n" + out)
        self.assertIn(MERGE_CALL, self.calls(), "the merge call was not sent:\n" + out)
        self.assertEqual(self.paused, [], "waited instead of merging on the live head's own green run:\n" + out)

    def test_a_startup_failure_run_beside_cancelled_rows_merges_on_a_live_run_that_ran_its_checks(self):
        # Owner, typed in the consultant's chat, 20:31 CST Nov 25, 2026: "Q-A (a) approved, knowing it reverses R1 (10:49 Nov 23) for the case of a red older
        # lane commit under a green, fully run live head." Decision merge-needs-current-base. Re-pointed from the refusal this test expected.
        proven, live = self.merged_over_lane_commit(
            proven_rows=[("checks", "cancel", job_link(OLD_RUN, 101)), ("lint", "cancel", job_link(OLD_RUN, 102))],
            proven_runs=[("checks", "completed", "startup_failure", OLD_RUN)],
            live_rows=[("checks", "pass", job_link(NEW_RUN, 201))],
            live_runs=[("checks", "completed", "success", NEW_RUN)])
        host = self.gh_host()
        state = host.head_state(7, proven)  # scope first: the proven head reads its startup failure, and the live head reads green
        self.assertTrue(state.startswith("red: ") and "workflow checks: startup_failure" in state, "scope: the proven head does not read its startup failure: " + state)
        self.assertEqual(host.head_state(7, live), "green", "scope: the live head is not green")
        rc, out = self.go()
        self.assertEqual(rc, 0, "a startup-failed older run under a green, fully run live head did not merge:\n" + out)
        self.assertIn(MERGE_CALL, self.calls(), "the merge call was not sent:\n" + out)
        self.assertEqual(self.paused, [], "waited instead of merging on the live head's own green run:\n" + out)

    def test_a_cancelled_row_and_a_failed_row_of_one_check_name_merges_on_a_live_run_that_ran_its_checks(self):
        """Owner, typed 20:31 CST Nov 25, 2026: "Q-A (a) approved, knowing it reverses R1 (10:49 Nov 23) for the case of a red older lane commit under a green,
        fully run live head." Decision merge-needs-current-base. Re-pointed from the refusal this test expected: the live head's checks job passed."""
        proven, live = self.merged_over_lane_commit(
            proven_rows=[("checks", "cancel", job_link(OLD_RUN, 101)), ("checks", "fail", job_link(OLD_RUN, 102))],
            proven_runs=[("checks", "completed", "cancelled", OLD_RUN)],
            live_rows=[("checks", "pass", job_link(NEW_RUN, 201))],
            live_runs=[("checks", "completed", "success", NEW_RUN)])
        host = self.gh_host()
        state = host.head_state(7, proven)  # scope first: the proven head reads its failed row, and the live head reads green
        self.assertTrue(state.startswith("red: ") and "checks: fail" in state, "scope: the proven head does not read its failed row: " + state)
        self.assertEqual(host.head_state(7, live), "green", "scope: the live head is not green")
        rc, out = self.go()
        self.assertEqual(rc, 0, "a cancelled row and a failed row of one check name under a green, fully run live head did not merge:\n" + out)
        self.assertIn(MERGE_CALL, self.calls(), "the merge call was not sent:\n" + out)
        self.assertEqual(self.paused, [], "waited instead of merging on the live head's own green run:\n" + out)
        self.assertIn("checks: fail", out, "the merge does not name the failed row of the proven head, so it was not read as a failure:\n" + out)

    def test_a_cancelled_row_and_a_failed_row_of_one_check_name_under_a_red_live_run_refuses_control(self):
        # Control, passes on today's code and after the fix: the live head's own run is red, so the failed proof under it is not covered.
        self.refused_under_a_red_live_run(
            proven_rows=[("checks", "cancel", job_link(OLD_RUN, 101)), ("checks", "fail", job_link(OLD_RUN, 102))],
            proven_runs=[("checks", "completed", "cancelled", OLD_RUN)])

    def test_a_failed_row_on_page_two_of_a_48_row_proof_merges_on_a_live_run_that_ran_its_checks(self):
        """Owner, typed 20:31 CST Nov 25, 2026: "Q-A (a) approved, knowing it reverses R1 (10:49 Nov 23) for the case of a red older lane commit under a green,
        fully run live head." Decision merge-needs-current-base. Re-pointed from the refusal this test expected: the live head's checks job passed."""
        # The fake's page_cap of 40 reads the 48 rows in two pages; the one failed row, job48, is the last row, on page 2.
        rows = [(f"job{k:02d}", "cancel", job_link(OLD_RUN, 100 + k)) for k in range(1, 48)] + [("job48", "fail", job_link(OLD_RUN, 148))]
        self.set(page_cap=40)
        proven, live = self.merged_over_lane_commit(
            proven_rows=rows,
            proven_runs=[("checks", "completed", "cancelled", OLD_RUN)],
            live_rows=[("checks", "pass", job_link(NEW_RUN, 201))],
            live_runs=[("checks", "completed", "success", NEW_RUN)])
        host = self.gh_host()
        got = host.checks(7, warn=False, sha=proven)  # scope first: the read returns every row of both pages
        self.assertEqual(sum(len(v) for v in got.values()), 48, "scope: the proven head's read did not return its 48 rows")
        state = host.head_state(7, proven)
        self.assertTrue(state.startswith("red: ") and "job48: fail" in state, "scope: the proven head does not read its failed row on page 2: " + state)
        self.assertEqual(host.head_state(7, live), "green", "scope: the live head is not green")
        rc, out = self.go()
        self.assertEqual(rc, 0, "a failed row on page two of a 48-row proof under a green, fully run live head did not merge:\n" + out)
        self.assertIn(MERGE_CALL, self.calls(), "the merge call was not sent:\n" + out)
        self.assertEqual(self.paused, [], "waited instead of merging on the live head's own green run:\n" + out)
        self.assertIn("job48: fail", out, "the merge does not name the page-two failed row of the proven head, so page two was not read:\n" + out)

    def test_a_failed_row_on_page_two_of_a_48_row_proof_under_a_red_live_run_refuses_control(self):
        # Control, passes on today's code and after the fix: the live head's own run is red, so the failed proof under it is not covered.
        rows = [(f"job{k:02d}", "cancel", job_link(OLD_RUN, 100 + k)) for k in range(1, 48)] + [("job48", "fail", job_link(OLD_RUN, 148))]
        self.set(page_cap=40)
        self.refused_under_a_red_live_run(
            proven_rows=rows, proven_runs=[("checks", "completed", "cancelled", OLD_RUN)])

    def test_a_job_cancelled_at_its_time_cap_merges_on_a_live_run_that_ran_its_checks(self):
        # Owner, typed in the consultant's chat, 20:31 CST Nov 25, 2026: "Q-A (a) approved, knowing it reverses R1 (10:49 Nov 23) for the case of a red older
        # lane commit under a green, fully run live head." Decision merge-needs-current-base. Re-pointed from the refusal this test expected.
        # The cap is read from the workflow file on main: job `checks`, timeout-minutes 50. The cancelled job ran 60 minutes, its full cap and more, so
        # its cancel reads "timed out at its cap", which reads red (checks() says so: "a cancelled check that ran its full cap ... reads red").
        capped = "\n".join(["name: checks", "on: push", "jobs:", "  checks:", "    runs-on: ubuntu-latest", "    timeout-minutes: 50", "    steps:", "      - run: echo ok"]) + "\n"
        proven, live = self.merged_over_lane_commit(
            proven_rows=[("checks", "cancel", job_link(OLD_RUN, 101))],
            proven_runs=[("checks", "completed", "cancelled", OLD_RUN)],
            live_rows=[("checks", "pass", job_link(NEW_RUN, 201))],
            live_runs=[("checks", "completed", "success", NEW_RUN)],
            base_files={".github/workflows/checks.yml": capped})
        self.set(check_times={"checks": ["2026-11-25T10:00:00Z", "2026-11-25T11:00:00Z"]})  # the job's start and end: 60 minutes
        host = self.gh_host()
        state = self.head_state_in_checkout(host, 7, proven)  # scope first: the cap is read, so the proven head's cancel reads timed out, and the live head reads green
        self.assertIn("timed out at its 50-minute cap", state, "scope: the cancelled job at its cap does not read as timed out: " + state)
        self.assertEqual(self.head_state_in_checkout(host, 7, live), "green", "scope: the live head is not green")
        rc, out = self.go()
        self.assertEqual(rc, 0, "a timed-out older job at its cap under a green, fully run live head did not merge:\n" + out)
        self.assertIn(MERGE_CALL, self.calls(), "the merge call was not sent:\n" + out)
        self.assertEqual(self.paused, [], "waited instead of merging on the live head's own green run:\n" + out)


class LiveHeadGreenOverFailedProof(tm.Env):
    """Owner, typed in the consultant's chat, 20:31 CST Nov 25, 2026: "Q-A (a) approved, knowing it reverses R1 (10:49 Nov 23) for the case of a red older
    lane commit under a green, fully run live head." Decision merge-needs-current-base. A proven head that failed a job is no barrier when the live head's
    own run is green and ran its checks job. checks.yml's `checks` job is gated on records_only_skip, so on a records-only run it reads skipping, and that run
    did not run the jobs its paths reach: it refuses, even with a green rollup. The read is the check rows Host already reads (no new Host read). The helpers
    are borrowed from CancelledProofReadsLiveHead and GhHalf, so their tests do not run twice."""
    set, calls, gh_host, go, proven_parent = tm.GhHalf.set, tm.GhHalf.calls, tm.GhHalf.gh_host, tm.GhHalf.go, tm.GhHalf.proven_parent
    merged_over_lane_commit = CancelledProofReadsLiveHead.merged_over_lane_commit
    assert_refused_unmerged = CancelledProofReadsLiveHead.assert_refused_unmerged

    def setUp(self):
        super().setUp()
        gh_case_setup(self)

    def confirm(self):
        """The --confirm run with the rollup as the one required check, as on the real repo (decision same-check-kinds)."""
        return self.go(required=(REQUIRED_CHECK,))

    def failed_proof(self):
        """The proven head: its checks job failed, so its rollup failed with it."""
        return [("checks", "fail", job_link(OLD_RUN, 101)), (REQUIRED_CHECK, "fail", job_link(OLD_RUN, 102))]

    def ran_live(self):
        """The live head's run, green: its scope job passed, its checks job ran and passed, and its rollup passed."""
        return [(REQUIRED_CHECK, "pass", job_link(NEW_RUN, 203)), ("checks", "pass", job_link(NEW_RUN, 201)), ("scope", "pass", job_link(NEW_RUN, 200))]

    def test_a_failed_proof_under_a_live_run_that_ran_its_checks_merges(self):
        proven, live = self.merged_over_lane_commit(
            proven_rows=self.failed_proof(), proven_runs=[("checks", "completed", "failure", OLD_RUN)],
            live_rows=self.ran_live(), live_runs=[("checks", "completed", "success", NEW_RUN)])
        host = self.gh_host(required=(REQUIRED_CHECK,))
        # scope first: the proven head is red by its failed checks job, and the live head's checks job ran and reads green
        self.assertIn("checks: fail", host.head_state(7, proven), "scope: the proven head does not read its failed checks job: " + host.head_state(7, proven))
        self.assertEqual(host.checks(7, warn=False, sha=live)["checks"][0][0], "pass", "scope: the live head's checks job did not run")
        self.assertEqual(host.head_state(7, live), "green", "scope: the live head is not green")
        rc, out = self.confirm()
        self.assertEqual(rc, 0, "a failed proof under a live run that ran its checks did not merge:\n" + out)
        self.assertIn(MERGE_CALL, self.calls(), "the merge call was not sent:\n" + out)
        self.assertEqual(self.paused, [], "waited instead of merging on the live head's own green run:\n" + out)

    def test_a_failed_proof_under_a_records_only_live_run_refuses_control(self):
        # Control, passes on today's code and after the fix: a records-only run skips the checks job, so the jobs its paths reach did not run. Its rollup
        # reads green (scope-skips passes it on records_only_skip), and that green is no proof.
        proven, live = self.merged_over_lane_commit(
            proven_rows=self.failed_proof(), proven_runs=[("checks", "completed", "failure", OLD_RUN)],
            live_rows=[(REQUIRED_CHECK, "pass", job_link(NEW_RUN, 203)), ("checks", "skipping", job_link(NEW_RUN, 201)), ("scope", "pass", job_link(NEW_RUN, 200))],
            live_runs=[("checks", "completed", "success", NEW_RUN)])
        host = self.gh_host(required=(REQUIRED_CHECK,))
        self.assertEqual(host.checks(7, warn=False, sha=live)["checks"][0][0], "skipping", "scope: the live head's checks job ran")
        self.assertEqual(host.head_state(7, live), "green", "scope: the live head is not green")
        before = self.refs()
        rc, out = self.confirm()
        self.assert_refused_unmerged(rc, out, before)
        self.assertIn("checks: fail", out, "the refusal does not name the proven head's failed checks job:\n" + out)

    def test_a_failed_proof_under_a_live_run_whose_rollup_is_skipped_refuses_control(self):
        # Control, passes on today's code and after the fix: a skipped rollup and a skipped checks job are a run that ran nothing, not a green proof.
        proven, live = self.merged_over_lane_commit(
            proven_rows=self.failed_proof(), proven_runs=[("checks", "completed", "failure", OLD_RUN)],
            live_rows=[(REQUIRED_CHECK, "skipping", job_link(NEW_RUN, 203)), ("checks", "skipping", job_link(NEW_RUN, 201)), ("scope", "pass", job_link(NEW_RUN, 200))],
            live_runs=[("checks", "completed", "success", NEW_RUN)])
        host = self.gh_host(required=(REQUIRED_CHECK,))
        self.assertEqual(host.checks(7, warn=False, sha=live)["checks"][0][0], "skipping", "scope: the live head's checks job ran")
        before = self.refs()
        rc, out = self.confirm()
        self.assert_refused_unmerged(rc, out, before)

    def test_a_failed_proof_under_a_red_live_run_refuses_control(self):
        # Control, passes on today's code and after the fix: a red own run of the live head is never covered by the failed proof under it.
        proven, live = self.merged_over_lane_commit(
            proven_rows=self.failed_proof(), proven_runs=[("checks", "completed", "failure", OLD_RUN)],
            live_rows=[(REQUIRED_CHECK, "fail", job_link(NEW_RUN, 203)), ("checks", "fail", job_link(NEW_RUN, 201)), ("scope", "pass", job_link(NEW_RUN, 200))],
            live_runs=[("checks", "completed", "failure", NEW_RUN)])
        host = self.gh_host(required=(REQUIRED_CHECK,))
        self.assertTrue(host.head_state(7, live).startswith("red: "), "scope: the live head is not red: " + host.head_state(7, live))
        before = self.refs()
        rc, out = self.confirm()
        self.assert_refused_unmerged(rc, out, before)

    def test_a_failed_proof_under_a_pending_live_run_refuses_control(self):
        # Control, passes on today's code and after the fix: a pending own run of the live head is no proof, and the refusal does not wait for it.
        proven, live = self.merged_over_lane_commit(
            proven_rows=self.failed_proof(), proven_runs=[("checks", "completed", "failure", OLD_RUN)],
            live_rows=[(REQUIRED_CHECK, "pending", ""), ("checks", "pending", ""), ("scope", "pass", job_link(NEW_RUN, 200))],
            live_runs=[("checks", "in_progress", "")])
        host = self.gh_host(required=(REQUIRED_CHECK,))
        self.assertTrue(host.head_state(7, live).startswith("pending: "), "scope: the live head is not pending: " + host.head_state(7, live))
        before = self.refs()
        rc, out = self.confirm()
        self.assert_refused_unmerged(rc, out, before)
        self.assertEqual(self.paused, [], "waited on the live head's pending run instead of refusing:\n" + out)

    def test_a_failed_read_of_the_live_runs_checks_under_a_failed_proof_refuses_control(self):
        # Control, passes on today's code and after the fix: the live head's check rows did not read, so the run is unknown and the proof is not read as green.
        # The checks read fails from the second read of a round on (checks_broken), so the proven head's read answers and the live head's read does not.
        proven, live = self.merged_over_lane_commit(
            proven_rows=self.failed_proof(), proven_runs=[("checks", "completed", "failure", OLD_RUN)],
            live_rows=self.ran_live(), live_runs=[("checks", "completed", "success", NEW_RUN)])
        self.set(n_runs=0, n_status=0, checks_broken=True, broken_from=1)
        host = self.gh_host(required=(REQUIRED_CHECK,))
        self.assertTrue(host.head_state(7, proven).startswith("red: "), "scope: the proven head was not read")
        self.assertTrue(host.head_state(7, live).startswith("unknown ("), "scope: the live head's read did not fail")
        self.set(n_runs=0, n_status=0)  # the run reads the proven head first, then the live head, as the scope reads did
        before = self.refs()
        rc, out = self.confirm()
        self.assert_refused_unmerged(rc, out, before)
        self.assertEqual(self.paused, [], "waited on an unread live run instead of refusing:\n" + out)


if __name__ == "__main__":
    unittest.main()
