#!/usr/bin/env python3
"""Resume and merged-tree cases of `merge --lane-lint` (decision merge-split-by-family): classes MergedLintTree, LintResumesPassedJobs,
LintResumesPushedMerge and CarriedVerdictLine, moved out of merge/test_lane_lint.py. Their bodies are unchanged.

Run: python3 merge/test_merge_lane_resume.py
One class: python3 merge/test_merge_lane_resume.py MergedLintTree

The fixtures stay in merge/test_lane_lint.py, the one home, and are read here as `tl.<name>`; no TestCase there is bound by name, so this
file collects only the classes below.
LintResumesPassedJobs (class LintResumesPassedJobs) covers the saved PASS of a job: a rerun at the same key skips it, and every other key or state that is
not a pass runs the job again. The key is the head sha, the base name and tip ci-job reads, the job name, the PR body, the TREE_CITES env that the
ste-lint step reads, and the tool's files: merge.py, and every file the checks job runs from the tool's tree (the family cases name them). Most cases
first run scope_and_save, whose rerun must run no job. Saved results are pruned: after passes under new tool keys, few remain, and a .part file left
by a crash or a kill is gone after the next save.
Cost per case: at most four stub starts; a tool-copy case copies the repo's tree once, and a family case once per file (unmeasured); the prune cases
make TOOL_KEYS lints (unmeasured).
Cost of the process: that of test_lane_lint.py, with its import-time setup.
"""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import types
import unittest
import unittest.mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import merge  # noqa: E402  merge/merge.py: the tool under test, the same module object test_lane_lint.py patches
import test_merge as tm  # noqa: E402  the git half's fixture and fakes (merge/test_merge.py): importing it runs none of its cases
import test_lane_lint as tl  # noqa: E402  the lane lint's fixtures and bases (merge/test_lane_lint.py), one home: importing it runs none of its cases; it also sets the lint, hooks and testing paths
import cpu_wait  # noqa: E402  the one stand-in for the CPU wait (testing/cpu_wait.py)
import disk_floor  # noqa: E402  the one stand-in for the disk floor (testing/disk_floor.py)


def setUpModule():
    tm.install_model_guard()  # the test base of test_merge: a join here runs the prose judge, and no case starts `claude -p`
    cpu_wait.start_quiet()  # the lint's CPU wait returns at once here: a live wait reads this host's load and has no time cap
    disk_floor.start_clear()  # the lane lint and the ready checks refuse a full disk first: a live floor reads this host's drives, so the module stands it in


class ModelGuard(tm.ModelGuard):
    """Inherits the test base's model guard case (test_merge.py), so this file's setUpModule is checked by it."""


class MergedLintTree(tl.LaneFixture):
    """The lint runs in the tree the head merges into main, not the head's own copy: a head branched before main fixed a file lints main's fix
    (decision lanes-run-no-full-ci-job). The lint's HEAD is a commit on that merge, never the head itself: for a pull request whose head lacks
    main's tip, HEAD is L (first parent main's tip, second the head or an unpushed merge commit of the head and the tip), and the tree is the
    merged tree. A pass pushes nothing, so the pull request's branch stays at the head it linted. A head that holds the tip, a ref or commit
    target and an integration pull request lint HEAD the same way. The lint's copy of a
    file is read through CiJobStub's `watch`. The controls (a head edit main did not make, a failed base fetch) are green on the old code as well."""

    SHARED = "shared/fixture.txt"  # a file the cases edit on main and on the lane head
    FORK_REPO = "fork-owner/repo"  # the repository a pull request's head lives in when it comes from a fork
    commit_on = tl.CrossMeasure.commit_on  # the one home of a pushed commit on a branch: CrossMeasure's
    own_writes = tl.CrossMeasure.own_writes  # the head's pushed commit: CrossMeasure's
    clash = tl.CrossMeasure.clash  # the merge-tree precondition, read in the second clone: CrossMeasure's
    listing = tl.CrossMeasure.listing  # a scripted pull request row: CrossMeasure's
    pr_writes = tl.CrossMeasure.pr_writes  # a sibling pull request with its own commit: CrossMeasure's
    integration_body = tl.CrossMeasure.integration_body  # the batch integration PR's body: CrossMeasure's
    assert_integration_scope = tl.CrossMeasure.assert_integration_scope  # CrossMeasure's
    stacked_pr_on_release = tl.LaneLint.stacked_pr_on_release  # a PR based on release: LaneLint's
    merge_release_into_feat = tl.LaneLint.merge_release_into_feat  # LaneLint's
    contains = tl.LaneLint.contains  # LaneLint's ancestor read

    def shared_file(self, path, text):
        """Main gains `path` with `text`, and the lane head merges main in. Head and main then hold `text` as their merge base, so a later
        edit on either side merges rather than conflicts."""
        self.commit_on("main", {path: text}, "origin/main")
        self.merge_into_feat("origin/main")

    def main_edits(self, path, text):
        """Main moves `path` to `text` after the head branched."""
        self.commit_on("main", {path: text}, "origin/main")

    def main_deletes(self, path):
        """Main deletes `path` after the head branched."""
        o = self.other
        tm.sh(o, "git", "fetch", "-q", "origin")
        tm.sh(o, "git", "checkout", "-q", "-B", "main", "origin/main")
        tm.sh(o, "git", "rm", "-q", path)
        tm.sh(o, "git", "commit", "-q", "-m", "main deletes " + path)
        tm.sh(o, "git", "push", "-q", "origin", "main")

    def file_on(self, ref, path):
        """-> the text of `path` on origin's branch `ref`, newlines kept. Env.show strips its output, and the lint's copy keeps them."""
        tm.sh(self.co, "git", "fetch", "-q", "origin")
        return subprocess.run(["git", "-C", self.co, "show", f"origin/{ref}:{path}"], capture_output=True, text=True, check=True).stdout

    def fault_git(self, needle, reply):
        """Every git call of the run whose argv holds `needle` returns `reply` (rc, text) instead; the others run for real.
        -> the list the faulted calls are appended to, read after the run."""
        faulted = []
        real_sh = merge.sh

        def sh(args, *rest, **kwargs):
            if any(needle in str(a) for a in args):
                faulted.append(list(args))
                return reply
            return real_sh(args, *rest, **kwargs)

        patch = unittest.mock.patch.object(merge, "sh", sh)
        patch.start()
        self.addCleanup(patch.stop)
        return faulted

    def main_fix_after_branch(self):
        """Main fixes SHARED after the head branched. -> the head's sha. The head keeps its old copy, and it merges clean with main."""
        self.shared_file(self.SHARED, "old\n")
        self.main_edits(self.SHARED, "fixed\n")
        head = self.head("feat")
        self.assertEqual(self.file_on("feat", self.SHARED), "old\n", "precondition: the head does not hold the copy it branched with, so the case probes nothing")
        self.assertEqual(self.file_on("main", self.SHARED), "fixed\n", "precondition: main does not hold its fix, so the case probes nothing")
        self.assertEqual(self.clash(head, "origin/main"), "clean", "precondition: the head does not merge clean with main, so the case probes nothing")
        return head

    def test_a_fix_main_made_after_the_head_branched_is_what_the_lint_reads(self):
        self.main_fix_after_branch()
        self.use_ci_job(tl.PASSING, 0, watch=(self.SHARED,))
        rc, text = self.lint_run("--lane-lint", "7", lacks_tip=True)
        self.assertEqual(rc, 0, text)
        self.assertEqual(self.lint_calls()[0]["files"][self.SHARED], "fixed\n",
                         "the lint read the head's old copy of the file, not main's fix: " + text)

    def test_a_ref_target_lints_the_fix_main_made_after_the_head_branched(self):
        head = self.main_fix_after_branch()
        self.use_ci_job(tl.PASSING, 0, watch=(self.SHARED,))
        rc, text = self.lint_run("--lane-lint", head, head=head)
        self.assertEqual(rc, 0, text)
        self.assertEqual(self.lint_calls()[0]["files"][self.SHARED], "fixed\n",
                         "the ref target's lint read the head's old copy, not main's fix: " + text)

    def test_a_head_edit_main_did_not_make_is_what_the_lint_reads(self):  # control: green on the old code
        self.shared_file(self.SHARED, "old\n")
        self.own_writes({self.SHARED: "lane\n"})
        self.assertEqual(self.file_on("main", self.SHARED), "old\n", "precondition: main changed the file, so the case probes nothing")
        self.assertEqual(self.file_on("feat", self.SHARED), "lane\n", "precondition: the head does not hold its edit, so the case probes nothing")
        self.use_ci_job(tl.PASSING, 0, watch=(self.SHARED,))
        rc, text = self.lint_run("--lane-lint", "7")
        self.assertEqual(rc, 0, text)
        self.assertEqual(self.lint_calls()[0]["files"][self.SHARED], "lane\n",
                         "the lint did not read the head's own edit: " + text)

    def test_an_edit_on_each_side_on_different_lines_is_the_merge_the_lint_reads(self):
        self.shared_file(self.SHARED, "a\nb\nc\n")
        self.own_writes({self.SHARED: "A\nb\nc\n"})
        self.main_edits(self.SHARED, "a\nb\nC\n")
        self.assertEqual(self.file_on("feat", self.SHARED), "A\nb\nc\n", "precondition: the head does not hold its edit, so the case probes nothing")
        self.assertEqual(self.file_on("main", self.SHARED), "a\nb\nC\n", "precondition: main does not hold its edit, so the case probes nothing")
        self.assertEqual(self.clash(self.head("feat"), "origin/main"), "clean", "precondition: the two edits conflict, so the case probes nothing")
        self.use_ci_job(tl.PASSING, 0, watch=(self.SHARED,))
        rc, text = self.lint_run("--lane-lint", "7", lacks_tip=True)
        self.assertEqual(rc, 0, text)
        self.assertEqual(self.lint_calls()[0]["files"][self.SHARED], "A\nb\nC\n",
                         "the lint did not read the merge of both edits: " + text)

    def assert_unknown_stop(self, needle):
        """The git call `needle` of making the merge commit fails. The lint stops UNKNOWN, naming the head and the base, and no
        --lint-unknown-ok reason lifts it: no step runs, and no PASS line prints."""
        head = self.main_fix_after_branch()  # the merged tree differs from the head's, so the merge commit must be made and checked out
        faulted = self.fault_git(needle, (1, "error: %s failed" % needle))
        self.use_ci_job(tl.PASSING, 0)
        rc, text = self.run_lane("--lane-lint", "7")
        self.assertTrue(faulted, "scope: no %s ran, so the fault probes nothing" % needle)
        self.assertEqual(rc, 1, "a %s that failed passed the lane: %s" % (needle, text))
        self.assertEqual(tl.pass_lines(text), [], "a %s that failed printed a PASS line: %s" % (needle, text))
        self.assertRegex(text, r"(?i)unknown", "a %s that failed does not stop as unknown: %s" % (needle, text))
        self.assertIn(head[:9], text, "the refusal does not name the head: " + text)
        self.assertRegex(text, r"\bmain\b", "the refusal does not name the base: " + text)
        self.assertEqual(self.lint_calls(), [], "the lint ran past a %s that failed: %s" % (needle, text))
        rc, text = self.run_lane("--lane-lint", "7", "--lint-unknown-ok", "a reason the lint must not take")
        self.assertEqual(rc, 1, "--lint-unknown-ok lifted a %s that failed: %s" % (needle, text))
        self.assertEqual(tl.pass_lines(text), [], "--lint-unknown-ok printed a PASS line for a %s that failed: %s" % (needle, text))
        self.assertEqual(self.lint_calls(), [], "the lint ran past a %s that failed, with a reason: %s" % (needle, text))

    def test_a_commit_tree_that_fails_stops_unknown_naming_the_head_and_base_and_no_reason_lifts_it(self):
        self.assert_unknown_stop("commit-tree")

    def test_a_checkout_that_fails_stops_unknown_naming_the_head_and_base_and_no_reason_lifts_it(self):
        self.assert_unknown_stop("checkout")

    def test_the_lint_tree_is_clean_and_its_first_parent_is_the_base_tip(self):
        self.main_fix_after_branch()
        self.use_ci_job(tl.PASSING, 0)
        rc, text = self.run_lane("--lane-lint", "7")
        self.assertEqual(rc, 0, text)
        runs = self.lint_calls()
        self.assertEqual(len(runs), 1, "the lint ran %d times, want once: %s" % (len(runs), text))
        self.assertEqual(runs[0]["status"], "", "the lint tree is not clean, so a step that diffs against HEAD reads more than the lane's changes: " + text)
        self.assertEqual(runs[0]["first_parent"], self.head("main"), "the lint's first parent is not the base tip: " + text)

    def test_a_file_main_deleted_is_absent_from_the_copy_the_lint_reads_and_is_not_refused(self):
        self.shared_file(tl.FLOOR_CHECK, tl.LINT_TREE_FILE_TEXT)  # a file the lint tree's refusal checks: main deletes it, the head keeps it
        self.main_deletes(tl.FLOOR_CHECK)
        head = self.head("feat")
        self.assertEqual(self.file_on("feat", tl.FLOOR_CHECK), tl.LINT_TREE_FILE_TEXT, "precondition: the head does not hold the file main deleted, so the case probes nothing")
        self.assertEqual(self.listed("origin/main", tl.FLOOR_CHECK), "", "precondition: main still holds the file, so the case probes nothing")
        self.assertEqual(self.clash(head, "origin/main"), "clean", "precondition: the head does not merge clean with main, so the case probes nothing")
        self.use_ci_job(tl.PASSING, 0, watch=(tl.FLOOR_CHECK,))
        rc, text = self.run_lane("--lane-lint", "7")
        self.assertEqual(rc, 0, "a file main deleted refused the lint as missing from its tree: " + text)
        runs = self.lint_calls()
        self.assertEqual(len(runs), 1, "the lint ran %d times, want once: %s" % (len(runs), text))
        self.assertIsNone(runs[0]["files"][tl.FLOOR_CHECK], "the lint read the head's copy of a file main deleted: " + text)

    def test_the_lint_hands_ci_job_the_head_as_its_head_sha(self):
        """ci-job reads head.sha from its tree's HEAD, which is L, a commit on the merge. Nothing is pushed, so the lint hands ci-job the head
        the branch holds in CI_JOB_HEAD_SHA, and the silent undo check reads the lane's own commits."""
        head = self.main_fix_after_branch()
        self.use_ci_job(tl.PASSING, 0)
        rc, text = self.run_lane("--lane-lint", "7")
        self.assertEqual(rc, 0, text)
        run = self.lint_calls()[0]
        self.assertEqual(run["head_sha_env"], head,
                         "ci-job was not given the head as CI_JOB_HEAD_SHA (it got %r): %s" % (run["head_sha_env"], text))

    def test_the_lint_hands_ci_job_the_pr_body_as_pr_body(self):
        """The aligned probe (Rules and records move together) reads PR_BODY, else an event file the lint has none of. The lint hands ci-job the body
        its own PR read holds, so a body with the `Rules checked:` line reaches the probe."""
        self.main_fix_after_branch()
        self.host.body = tl.lane_body(tl.OWN, "Rules checked: some-record \u2014 no change")
        self.use_ci_job(tl.PASSING, 0)
        rc, text = self.lint_run("--lane-lint", "7", lacks_tip=True)
        self.assertEqual(rc, 0, text)
        run = self.lint_calls()[0]
        self.assertEqual(run["pr_body_env"], self.host.body,
                         "ci-job was not given the PR body as PR_BODY (it got %r), so the aligned probe cannot read the Rules checked line: %s" % (run["pr_body_env"], text))

    def test_an_empty_pr_body_is_handed_over_as_present_and_empty(self):
        """The probe tells an unset PR_BODY (read the event file) from an empty one (a body with no line), so an empty body is still set."""
        self.main_fix_after_branch()
        self.host.body = ""
        self.use_ci_job(tl.PASSING, 0)
        rc, text = self.lint_run("--lane-lint", "7", lacks_tip=True)
        self.assertEqual(rc, 0, text)
        self.assertEqual(self.lint_calls()[0]["pr_body_env"], "", "an empty PR body did not reach ci-job as an empty PR_BODY: " + text)

    def test_a_pr_body_in_the_callers_environment_never_reaches_ci_job(self):
        """A PR_BODY left in the shell names some other PR: the lint's own PR read replaces it, and a ref target (no PR) gets none."""
        self.main_fix_after_branch()
        self.host.body = tl.lane_body(tl.OWN, "this PR's body")
        self.use_ci_job(tl.PASSING, 0)
        with unittest.mock.patch.dict(os.environ, {"PR_BODY": "another PR's body"}):
            rc, text = self.lint_run("--lane-lint", "7", lacks_tip=True)
        self.assertEqual(rc, 0, text)
        self.assertEqual(self.lint_calls()[0]["pr_body_env"], self.host.body, "the caller's PR_BODY reached ci-job beside the PR's own body: " + text)
        os.remove(self.log)
        # the pushed merge is now origin's feat, a head that holds the tip: the ref target lints it as a merge of the tip and it, never pushed
        self.forget_saved_passes()
        with unittest.mock.patch.dict(os.environ, {"PR_BODY": "another PR's body"}):
            rc, text = self.lint_run("--lane-lint", "feat")
        self.assertEqual(rc, 0, text)
        self.assertIsNone(self.lint_calls()[0]["pr_body_env"], "a ref target's lint was given the caller's PR_BODY: " + text)

    def test_the_merge_commit_keeps_the_base_tip_the_merge_read_when_main_moves_before_it_is_made(self):
        """A fetch between the merge read and the commit moves origin/<base>. cross_measure fetches every head when a sibling PR is named, and
        a sibling's open-PR read runs first here, so main moves in that window. The merge commit keeps the tip the merge read."""
        head = self.main_fix_after_branch()
        old_main = self.head("main")
        self.host.pulls = {}
        self.pr_writes(8, {"lane-eight.txt": "lane 8\n"}, tl.lane_body(tl.OTHER))
        moved = []
        real_open_pulls = self.host.open_pulls

        def open_pulls_after_main_moves():
            if not moved:
                moved.append(True)
                self.main_edits("race/moved.txt", "main moved after the merge read\n")
            return real_open_pulls()

        self.host.open_pulls = open_pulls_after_main_moves
        self.use_ci_job(tl.PASSING, 0)
        rc, text = self.run_lane("--lane-lint", "7", "--with", "8")
        self.assertTrue(moved, "scope: main did not move during the lint, so the race probes nothing: " + text)
        self.assertEqual(rc, 0, text)
        runs = self.lint_calls()
        self.assertEqual(len(runs), 1, "the lint ran %d times, want once: %s" % (len(runs), text))
        self.assertEqual(self.head("feat"), head, "origin's branch moved off the head: " + text)
        self.assert_lint_tree_merges(runs[0]["head"], head, "main", tip=old_main, text=text)

    def test_a_stacked_pr_lint_gives_ci_job_its_head_and_a_clean_merge_on_its_base(self):
        _, release = self.stacked_pr_on_release()
        head = self.merge_release_into_feat()
        self.assertTrue(self.contains(head, release), "precondition: the head does not hold its base's head, so the case probes nothing")
        self.use_ci_job(tl.PASSING, 0)
        rc, text = self.lint_run("--lane-lint", "7", base="release", head=head)
        self.assertEqual(rc, 0, text)
        run = self.lint_calls()[0]
        self.assertEqual(run["head_sha_env"], head,
                         "the stacked PR's ci-job was not given the pushed head as CI_JOB_HEAD_SHA (it got %r): %s" % (run["head_sha_env"], text))
        self.assertEqual(run["status"], "", "the stacked PR's lint tree is not clean: " + text)
        self.assertEqual(run["first_parent"], release, "the stacked PR's merge commit is not on its base tip: " + text)

    def test_an_integration_pr_lint_gives_ci_job_its_head_and_a_clean_merge_on_main(self):
        head = self.commit_on(merge.integration_branch(tl.INTEGRATION_NAME), {"integration/batch.txt": "integration 7\n"}, "origin/main")
        self.host.branch, self.host.body = merge.integration_branch(tl.INTEGRATION_NAME), self.integration_body()
        self.assert_integration_scope()
        self.use_ci_job(tl.PASSING, 0)
        rc, text = self.lint_run("--lane-lint", "7", head=head)
        self.assertEqual(rc, 0, text)
        run = self.lint_calls()[0]
        self.assertEqual(run["head_sha_env"], head,
                         "the integration PR's ci-job was not given the pushed head as CI_JOB_HEAD_SHA (it got %r): %s" % (run["head_sha_env"], text))
        self.assertEqual(run["status"], "", "the integration PR's lint tree is not clean: " + text)
        self.assertEqual(run["first_parent"], self.head("main"), "the integration PR's merge commit is not on the base tip: " + text)

    def test_a_failed_fetch_of_main_stops_unknown_and_never_passes_with_or_without_a_reason(self):  # control: green on the old code
        self.own_writes({"own-a.txt": "lane 7\n"})
        faulted = self.fault_git("refs/heads/main:refs/remotes/origin/main", (128, "fatal: unable to access the remote"))
        self.use_ci_job(tl.PASSING, 0)
        rc, text = self.run_lane("--lane-lint", "7")
        self.assertTrue(faulted, "scope: the base fetch did not run, so the fault probes nothing")
        self.assertEqual(rc, 1, "a failed fetch of main passed the lane: " + text)
        self.assertEqual(tl.pass_lines(text), [], "a failed fetch of main printed a PASS line: " + text)
        self.assertRegex(text, r"(?i)unknown", "a failed fetch of main does not stop as unknown: " + text)
        self.assertEqual(self.lint_calls(), [], "the lint ran past a failed fetch of main: " + text)
        rc, text = self.run_lane("--lane-lint", "7", "--lint-unknown-ok", "a reason the lint must not take")
        self.assertEqual(rc, 1, "--lint-unknown-ok lifted a failed fetch of main: " + text)
        self.assertEqual(tl.pass_lines(text), [], "--lint-unknown-ok printed a PASS line for a failed fetch of main: " + text)
        self.assertEqual(self.lint_calls(), [], "the lint ran past a failed fetch of main, with a reason: " + text)

    assert_conflict_line_names = tl.CrossMeasure.assert_conflict_line_names  # the conflict line names the base: CrossMeasure's

    def behind_main(self):
        """Main moves one commit past the head, which does not hold it, and the two merge clean. -> (the head, origin/main's new tip)."""
        old = self.head("feat")
        self.main_edits("elsewhere.txt", "main moved past the head\n")
        tip = self.head("main")
        self.assertFalse(self.contains(old, tip), "precondition: the head holds origin/main's new tip, so the case probes nothing")
        self.assertEqual(self.clash(old, tip), "clean", "precondition: the head and origin/main conflict, so the case probes nothing")
        return old, tip

    def lint_once(self, *argv, at_head=True):
        """-> (rc, text, the lint's one run). The lint ran once, as `checks --lint --base origin/main`, detached, and its tree is gone afterwards."""
        if os.path.exists(self.log):
            os.remove(self.log)
        rc, text = self.run_lane(*argv, at_head=at_head)
        runs = self.lint_calls()
        self.assertEqual(len(runs), 1, "the lint ran %d times, want once: %s" % (len(runs), text))
        run = runs[0]
        self.assertEqual(run["argv"], ["checks", "--lint", "--base", "origin/main"], "the lint ran with other arguments: " + text)
        self.assertTrue(run["detached"], "the lint ran on a branch, not a detached tree")
        self.assertFalse(os.path.exists(run["cwd"]), "the lint tree is still on disk: " + text)
        self.assertEqual(self.worktrees(), 1, "a worktree is still listed after the lint: " + text)
        return rc, text, run

    def assert_push_free(self, old, text):
        """The run left origin's branch at `old`, and posted no lane-lint comment."""
        self.assertEqual(self.head("feat"), old, "the run moved origin's branch off the old head: " + text)
        self.assertEqual(self.host.posted, [], "the run posted a lane-lint comment: " + text)

    def assert_comments_name(self, head, text):
        """Every lane-lint comment on pull request 7 names `head`."""
        for n, body in self.host.posted:
            if int(n) == 7:
                self.assertIn(f"Head: {head}", body.splitlines(), "a lane-lint comment names a head other than %s: %s" % (head[:9], text))

    def lint_behind_main_pass(self):
        """Main moves past the head, and the lint of the head passes once. -> (the head, origin/main's new tip, the lint's text, its one run)."""
        old, tip = self.behind_main()
        self.use_ci_job(tl.PASSING, 0)
        rc, text, run = self.lint_once("--lane-lint", "7")
        self.assertEqual(rc, 0, text)
        self.assertEqual(len(tl.pass_lines(text)), 1, "the lint did not print one PASS line: " + text)
        return old, tip, text, run

    def test_a_behind_main_pass_pushes_nothing_and_leaves_origins_branch_on_the_head(self):
        old, _, text, _ = self.lint_behind_main_pass()
        self.assertEqual(self.head("feat"), old, "the PASS moved origin's branch off the head it lints: " + text)

    def test_a_behind_main_pass_names_the_main_tip_or_the_merged_tree_it_read(self):
        _, tip, text, run = self.lint_behind_main_pass()
        tree = tm.sh(self.co, "git", "rev-parse", run["head"] + "^{tree}")
        line = tl.pass_lines(text)[0]
        self.assertTrue(tip[:9] in line or tree[:9] in line,
                        "the PASS line names neither origin/main's tip %s nor the merged tree %s it read: %s" % (tip[:9], tree[:9], text))

    def test_a_behind_main_pass_names_the_head_it_checked_and_pushes_no_merge_commit(self):
        old, tip, text, run = self.lint_behind_main_pass()
        self.assertEqual(self.head("feat"), old, "the PASS pushed a merge commit: " + text)
        self.assert_lint_tree_merges(run["head"], old, "main", tip=tip, text=text)
        self.assertIn(old[:9], tl.pass_lines(text)[0], "the PASS line does not name the head it checked: " + text)

    def test_the_comment_and_ci_job_name_the_head_the_branch_holds(self):
        old, tip, text, run = self.lint_behind_main_pass()
        self.assertEqual(len(self.host.posted), 1, "the PASS posted %d comments, want one: %s" % (len(self.host.posted), text))
        n, body = self.host.posted[0]
        self.assertEqual(int(n), 7, "the comment went to #%s, not #7" % n)
        self.assertIn(f"Head: {old}", body.splitlines(), "the lane-lint comment does not name the head the branch holds, so the join cannot match it: " + body)
        self.assertEqual(run["head_sha_env"], old, "ci-job was not given the head as CI_JOB_HEAD_SHA: " + text)
        self.assert_lint_tree_merges(run["head"], old, "main", tip=tip, text=text)

    def test_a_lint_fail_behind_main_pushes_nothing(self):
        old, tip = self.behind_main()
        self.use_ci_job(tl.FAILING, 1)
        rc, text, run = self.lint_once("--lane-lint", "7")
        self.assertEqual(rc, 1, text)
        self.assertEqual(tl.pass_lines(text), [], text)
        self.assert_push_free(old, text)
        self.assert_lint_tree_merges(run["head"], old, "main", tip=tip, text=text)

    def test_a_lint_unknown_behind_main_pushes_nothing(self):
        old, tip = self.behind_main()
        self.use_ci_job(tl.UNKNOWN, 2)
        rc, text, run = self.lint_once("--lane-lint", "7")
        self.assertEqual(rc, 1, text)
        self.assertEqual(tl.pass_lines(text), [], text)
        self.assert_push_free(old, text)
        self.assert_lint_tree_merges(run["head"], old, "main", tip=tip, text=text)

    def test_a_lifted_lint_unknown_behind_main_pushes_nothing(self):
        old, tip = self.behind_main()
        self.use_ci_job(tl.UNKNOWN, 2)
        rc, text, run = self.lint_once("--lane-lint", "7", "--lint-unknown-ok", "shellcheck is not installed on this machine")
        self.assertEqual(rc, 0, text)
        self.assertEqual(tl.pass_lines(text), [], "a lifted unknown printed a PASS line: " + text)
        self.assert_push_free(old, text)
        self.assert_lint_tree_merges(run["head"], old, "main", tip=tip, text=text)

    def test_a_branch_moved_during_the_lint_is_not_overwritten(self):
        old, _ = self.behind_main()
        self.use_ci_job(tl.PASSING, 0)
        real_lint = merge.ci_job_run
        moved = []

        def move_then_lint(*args, **kwargs):
            if not moved:
                moved.append(self.push_lane({"moved.txt": "pushed during the lint\n"}))
            return real_lint(*args, **kwargs)

        with unittest.mock.patch.object(merge, "ci_job_run", move_then_lint):
            rc, text = self.run_lane("--lane-lint", "7")
        self.assertTrue(moved, "scope: the lint did not run, so the move probes nothing: " + text)
        self.assertEqual(rc, 0, "the lint refused the head after origin's branch moved during the lint: " + text)
        self.assertEqual(self.head("feat"), moved[0], "the lint moved origin's branch off the commit pushed during the lint: " + text)
        passes = tl.pass_lines(text)
        self.assertEqual(len(passes), 1, "the lint printed %d PASS lines, want one: %s" % (len(passes), text))
        self.assertIn(old[:9], passes[0], "the PASS line does not name the head the lint read: " + text)
        self.assertNotIn(moved[0][:9], passes[0], "the PASS line names the commit pushed during the lint: " + text)
        self.assertEqual(len(self.host.posted), 1, "the PASS posted %d lane-lint comments, want one: %s" % (len(self.host.posted), text))
        self.assert_comments_name(old, text)

    def test_a_conflicting_merge_stops_and_pushes_nothing(self):
        old = self.head("feat")
        self.main_edits("docs/decisions/second.md", "main wrote its own second record\n")
        tip = self.head("main")
        self.assertEqual(self.clash(old, tip), "conflict", "precondition: the head and origin/main do not conflict, so the case probes nothing")
        self.use_ci_job(tl.PASSING, 0)
        rc, text = self.run_lane("--lane-lint", "7")
        self.assertEqual(rc, 1, "a head that conflicts with origin/main passed the lint: " + text)
        self.assert_conflict_line_names(text, "main", "the refusal")
        self.assertEqual(tl.pass_lines(text), [], text)
        self.assertEqual(self.lint_calls(), [], "the lint ran beside a conflict with main: " + text)
        self.assert_push_free(old, text)

    def test_a_head_holding_the_tip_pushes_nothing_and_names_the_head(self):
        head = self.head("feat")
        self.assertTrue(self.contains(head, self.head("main")), "precondition: the head lacks origin/main's tip, so the case probes nothing")
        self.use_ci_job(tl.PASSING, 0)
        rc, text, _ = self.lint_once("--lane-lint", "7")
        self.assertEqual(rc, 0, text)
        self.assertEqual(self.head("feat"), head, "a head that holds the tip moved origin's branch: " + text)
        self.assertEqual(len(self.host.posted), 1, "the PASS posted %d comments, want one: %s" % (len(self.host.posted), text))
        self.assertIn(f"Head: {head}", self.host.posted[0][1].splitlines(), "the comment does not name the head: " + text)

    def test_a_commit_target_behind_main_pushes_nothing(self):
        old, _ = self.behind_main()
        self.use_ci_job(tl.PASSING, 0)
        rc, text, _ = self.lint_once("--lane-lint", old)
        self.assertEqual(rc, 0, text)
        self.assert_push_free(old, text)

    def test_an_integration_pr_behind_main_pushes_nothing(self):
        self.behind_main()
        batch = merge.integration_branch(tl.INTEGRATION_NAME)
        head = self.commit_on(batch, {"integration/batch.txt": "integration 7\n"}, "origin/feat")
        self.host.branch, self.host.body = batch, self.integration_body()
        self.assert_integration_scope()
        self.assertFalse(self.contains(head, self.head("main")), "precondition: the integration head holds origin/main's new tip, so the case probes nothing")
        self.use_ci_job(tl.PASSING, 0)
        rc, text, _ = self.lint_once("--lane-lint", "7")
        self.assertEqual(rc, 0, text)
        self.assertEqual(self.head(batch), head, "the integration PR's lint pushed over its head: " + text)
        self.assert_comments_name(head, text)

    def test_an_integration_pr_the_checkout_holds_behind_main_pushes_nothing(self):
        """The batch runner's position: the checkout holds the integration head, so the ancestry clause allows the push and only the integration
        clause of lane_lint's push condition keeps it back. Red on merge.py with `not is_integration_pr(info)` deleted (a scratch copy)."""
        head = self.integration_head_behind_main()
        self.use_ci_job(tl.PASSING, 0)
        rc, text, _ = self.lint_once("--lane-lint", "7", at_head=False)
        self.assertEqual(self.head(merge.integration_branch(tl.INTEGRATION_NAME)), head, "the integration PR's lint pushed over the head its checkout holds: " + text)
        self.assertEqual(rc, 0, text)
        self.assert_comments_name(head, text)

    def test_a_stacked_pr_on_release_behind_its_base_pushes_nothing(self):
        head, release = self.stacked_pr_on_release()
        self.assertFalse(self.contains(head, release), "precondition: the head holds its base's new tip, so the case probes nothing")
        self.use_ci_job(tl.PASSING, 0)
        rc, text = self.run_lane("--lane-lint", "7")
        self.assertEqual(rc, 1, text)
        self.assertEqual(self.lint_calls(), [], "the lint ran past the stack check: " + text)
        self.assert_push_free(head, text)

    def test_a_record_claim_head_behind_main_pushes_nothing(self):
        claim = self.push_lane({"docs/decisions/d907.md": tm.record("D-907", "d907")}, trailer="Record-claim: D-907")
        self.assertEqual(self.log1("%(trailers:key=Record-claim,valueonly)", "origin/feat").strip(), "D-907",
                         "precondition: the head holds no Record-claim, so the case probes nothing")
        old, _ = self.behind_main()
        self.assertEqual(old, claim, "precondition: the head moved when main did, so the case probes nothing")
        self.use_ci_job(tl.PASSING, 0)
        rc, text = self.run_lane("--lane-lint", "7")
        self.assertEqual(self.head("feat"), claim, "a head with a Record-claim was pushed over: " + text)
        self.assert_comments_name(claim, text)

    def saved_pass_count(self):
        """How many saved PASS files the clone of the lane checkout holds (merge.saved_pass_write's folder)."""
        folder = os.path.join(self.co, tm.sh(self.co, "git", "rev-parse", "--git-common-dir"), merge.SAVED_PASS_FOLDER)
        return len([name for name in os.listdir(folder) if name.endswith(".json")]) if os.path.isdir(folder) else 0

    def push_free_lint_first(self):
        """The first lint of the head behind main, from a checkout that holds origin/main and not the head. It pushes nothing and saves its PASS.
        -> (the head, origin/main's tip)."""
        old, tip = self.behind_main()
        self.check_out(tip)
        self.use_ci_job(tl.PASSING, 0)
        if os.path.exists(self.log):
            os.remove(self.log)
        rc, text = self.run_lane("--lane-lint", "7", at_head=False)
        runs = self.lint_calls()
        self.assertEqual(rc, 0, "precondition: the first lint did not pass: " + text)
        self.assertIn("main-in not pushed (checkout does not hold the head)", text, "precondition: the first lint did not stop its push for this reason, so the case probes nothing: " + text)
        self.assertEqual(self.head("feat"), old, "precondition: the first lint pushed, so the case probes nothing: " + text)
        self.assertEqual(len(runs), 1, "precondition: the first lint did not run ci-job once: " + text)
        self.assertEqual(runs[0]["head_sha_env"], old, "precondition: the first lint did not hand ci-job the head: " + text)
        self.assertGreater(self.saved_pass_count(), 0, "precondition: the first lint saved no PASS, so the case probes nothing: " + text)
        return old, tip

    def pushing_lint_after(self):
        """The second lint of the same head, from the lane checkout.
        -> (rc, text, the CI_JOB_HEAD_SHA of each ci-job run it made)."""
        if os.path.exists(self.role_file):
            os.remove(self.role_file)
        if os.path.exists(self.log):
            os.remove(self.log)
        rc, text = self.run_lane("--lane-lint", "7")
        return rc, text, [run["head_sha_env"] for run in self.lint_calls()]

    def assert_next_lint_push_free(self, old, reads, text):
        """The lint after a saved pass moves nothing: origin's branch stays at `old`, and every ci-job run read the head."""
        self.assertEqual(self.head("feat"), old, "the next lint moved origin's branch off the head: " + text)
        self.assertEqual([sha for sha in reads if sha != old], [], "a ci-job run read a commit other than the head: " + text)

    def test_a_pass_saved_by_a_lint_from_a_checkout_without_the_head_leaves_the_next_lint_push_free(self):
        old, _ = self.push_free_lint_first()
        rc, text, reads = self.pushing_lint_after()
        self.assertEqual(rc, 0, text)
        self.assert_next_lint_push_free(old, reads, text)

    def test_a_saved_pass_serves_the_next_lint_that_pushes_nothing(self):  # the control: the save still skips the job for a rerun that pushes nothing
        old, _ = self.push_free_lint_first()
        if os.path.exists(self.log):
            os.remove(self.log)
        rc, text = self.run_lane("--lane-lint", "7", at_head=False)
        self.assertEqual(rc, 0, text)
        self.assertEqual(self.lint_calls(), [], "the rerun at the same key ran the job again: " + text)
        self.assertIn("PASS (cached)", text, "the rerun did not read the saved PASS: " + text)
        self.assertEqual(self.head("feat"), old, "the rerun pushed: " + text)

    def test_the_draft_run_is_read_for_the_pre_merge_head(self):
        old, _ = self.behind_main()
        asked = []
        real_draft_run = self.host.draft_run_state

        def record_draft_run(sha):
            asked.append(sha)
            return real_draft_run(sha)

        self.host.draft_run_state = record_draft_run
        self.use_ci_job(tl.PASSING, 0)
        rc, text, _ = self.lint_once("--lane-lint", "7")
        self.assertEqual(rc, 0, text)
        self.assertEqual(asked, [old], "the draft run was read for %s, not the pre-merge head %s: %s" % ([s[:9] for s in asked], old[:9], text))

    def test_a_behind_main_lane_whose_mutation_test_fails_pushes_nothing(self):
        body, script = tl.real_mutate_job()
        self.use_ci_job(tl.PASSING, 0)
        _, tip = self.behind_main()
        old = self.push_lane({script: tl.mutate_script(self.mutate_log, out=tl.real_tally(693, survived=1)), tl.WORKFLOW_REL: tl.workflow_of(body)})
        self.assertFalse(self.contains(old, tip), "precondition: the lane holds origin/main's new tip, so the case probes nothing")
        rc, text, run = self.lint_once("--lane-lint", "7")
        self.assertEqual(rc, 1, text)
        self.assertRegex(text, r"(?i)mutation", "the refusal does not name the mutation test: " + text)
        self.assertEqual(tl.pass_lines(text), [], text)
        self.assertEqual(len(self.mutation_test_calls()), 1, "scope: the mutation test did not run once: " + text)
        self.assert_push_free(old, text)
        self.assert_lint_tree_merges(run["head"], old, "main", tip=tip, text=text)

    def test_a_behind_main_lane_whose_mutation_test_passes_leaves_origins_branch_on_its_head(self):  # the control: the mutation test is the last gate before the PASS
        body, script = tl.real_mutate_job()
        self.use_ci_job(tl.PASSING, 0)
        _, tip = self.behind_main()
        old = self.push_lane({script: tl.mutate_script(self.mutate_log, out=tl.real_tally(694)), tl.WORKFLOW_REL: tl.workflow_of(body)})
        rc, text, run = self.lint_once("--lane-lint", "7")
        self.assertEqual(rc, 0, text)
        self.assertEqual(len(self.mutation_test_calls()), 1, "scope: the mutation test did not run once: " + text)
        self.assertEqual(self.head("feat"), old, "a passing lint moved origin's branch off its head: " + text)
        self.assert_lint_tree_merges(run["head"], old, "main", tip=tip, text=text)

    def checkout_holds(self, sha):
        """True when the lane checkout's HEAD holds commit `sha`."""
        return subprocess.run(["git", "-C", self.co, "merge-base", "--is-ancestor", sha, "HEAD"], capture_output=True).returncode == 0

    def integration_head_behind_main(self):
        """A batch integration PR (PR 7) whose head is one commit above feat, while main moves past feat. The caller's checkout holds that head:
        the batch runner's position at its pre-join lint, so the ancestry clause allows a push and only the integration clause keeps it back.
        -> the integration head's sha."""
        self.behind_main()
        batch = merge.integration_branch(tl.INTEGRATION_NAME)
        head = self.commit_on(batch, {"integration/batch.txt": "integration 7\n"}, "origin/feat")
        self.host.branch, self.host.body = batch, self.integration_body()
        self.assert_integration_scope()
        self.assertFalse(self.contains(head, self.head("main")), "precondition: the integration head holds origin/main's new tip, so the case probes nothing")
        self.check_out(head)
        self.assertTrue(self.checkout_holds(head), "precondition: the checkout does not hold the integration head, so the case probes nothing")
        return head

    def behind_main_head_outside_checkout(self):
        """Main moves past the head, and the lane checkout is at origin/main: another lane's history, which the head is not in. -> (the head, origin/main's new tip)."""
        old, tip = self.behind_main()
        self.check_out(tip)
        self.assertFalse(self.checkout_holds(old), "precondition: the checkout holds the head, so the case probes nothing")
        return old, tip

    def assert_pass_says_main_in_not_pushed(self, text, reason):
        """A PASS whose push of the merge into main was skipped says so on its one PASS line: the words `main-in not pushed`, then the reason class.
        -> that PASS line."""
        lines = tl.pass_lines(text)
        self.assertEqual(len(lines), 1, "the lint did not print one PASS line: " + text)
        self.assertIn("main-in not pushed", lines[0], "the PASS line does not say the merge into main was not pushed: " + text)
        self.assertIn(reason, lines[0], "the PASS line does not give the reason %r for the skipped push: %s" % (reason, text))
        return lines[0]

    def assert_lints_as_today(self, old, rc, text):
        """A pull request that gets no merge lints as it does without one: rc 0, a PASS line naming its head, origin's branch left at that head,
        and any comment on it naming that head."""
        self.assertEqual(self.head("feat"), old, "the run moved origin's branch off the head: " + text)
        self.assertEqual(rc, 0, text)
        lines = tl.pass_lines(text)
        self.assertEqual(len(lines), 1, text)
        self.assertIn(old[:9], lines[0], "the PASS line does not name the head: " + text)
        self.assert_comments_name(old, text)

    def test_an_unreadable_ancestry_behind_main_pushes_nothing(self):
        old, _ = self.behind_main()
        self.use_ci_job(tl.PASSING, 0)
        with unittest.mock.patch.object(merge, "ancestor", return_value=None) as seam:
            rc, text = self.run_lane("--lane-lint", "7")
        self.assertTrue(seam.called, "scope: the ancestry read did not run, so the case probes nothing: " + text)
        self.assertEqual(self.head("feat"), old, "an unreadable ancestry moved origin's branch: " + text)
        self.assert_comments_name(old, text)

    def test_a_closed_pr_behind_main_gets_no_merge_and_no_push(self):
        old, _ = self.behind_main()
        self.host.pr_state = "CLOSED"
        self.use_ci_job(tl.PASSING, 0)
        rc, text, _ = self.lint_once("--lane-lint", "7")
        self.assert_lints_as_today(old, rc, text)

    def test_a_fork_pr_behind_main_gets_no_merge_and_no_push(self):
        old, _ = self.behind_main()
        self.host.head_repo = self.FORK_REPO
        self.use_ci_job(tl.PASSING, 0)
        rc, text, _ = self.lint_once("--lane-lint", "7")
        self.assert_lints_as_today(old, rc, text)

    def test_a_same_repo_open_pr_behind_main_leaves_origins_branch_on_its_head(self):  # the fork check reads the repositories, not the lane
        _, tip = self.behind_main()
        old = self.head("feat")
        self.use_ci_job(tl.PASSING, 0)
        rc, text, run = self.lint_once("--lane-lint", "7")
        self.assertEqual(rc, 0, text)
        self.assertEqual(self.head("feat"), old, "a same-repo open PR behind main moved origin's branch: " + text)
        self.assert_lint_tree_merges(run["head"], old, "main", tip=tip, text=text)

    def test_a_pr_whose_head_is_not_in_the_checkout_pushes_nothing_and_names_its_head(self):
        old, _ = self.behind_main_head_outside_checkout()
        self.use_ci_job(tl.PASSING, 0)
        rc, text, _ = self.lint_once("--lane-lint", "7", at_head=False)
        self.assertEqual(self.head("feat"), old, "a PR whose head is not in the checkout moved origin's branch: " + text)
        self.assertEqual(rc, 0, text)
        lines = tl.pass_lines(text)
        self.assertEqual(len(lines), 1, text)
        self.assertIn(old[:9], lines[0], "the PASS line does not name the head: " + text)
        self.assertEqual(len(self.host.posted), 1, "the PASS posted %d comments, want one: %s" % (len(self.host.posted), text))
        self.assertIn(f"Head: {old}", self.host.posted[0][1].splitlines(), "the lane-lint comment does not name the head: " + text)

    def test_a_pass_with_the_head_outside_the_checkout_says_main_in_not_pushed_and_why(self):
        old, _ = self.behind_main_head_outside_checkout()
        self.use_ci_job(tl.PASSING, 0)
        rc, text, _ = self.lint_once("--lane-lint", "7", at_head=False)
        self.assertEqual(rc, 0, text)
        line = self.assert_pass_says_main_in_not_pushed(text, "checkout does not hold the head")
        self.assertIn(old[:9], line, "the PASS line does not name the head: " + text)

    def test_an_integration_pr_pass_behind_main_says_main_in_not_pushed_and_why(self):
        head = self.integration_head_behind_main()
        self.use_ci_job(tl.PASSING, 0)
        rc, text, _ = self.lint_once("--lane-lint", "7", at_head=False)
        self.assertEqual(rc, 0, text)
        line = self.assert_pass_says_main_in_not_pushed(text, "integration PR")
        self.assertIn(head[:9], line, "the PASS line does not name the integration head: " + text)

    def test_a_pr_whose_head_is_the_checkout_head_leaves_origins_branch_on_its_head(self):  # the lane's own checkout
        old, tip = self.behind_main()
        self.check_out(old)
        self.assertTrue(self.checkout_holds(old), "precondition: the checkout does not hold the head, so the case probes nothing")
        self.use_ci_job(tl.PASSING, 0)
        rc, text, run = self.lint_once("--lane-lint", "7", at_head=False)
        self.assertEqual(rc, 0, text)
        self.assertEqual(self.head("feat"), old, "the lane's own checkout moved origin's branch off its head: " + text)
        self.assert_lint_tree_merges(run["head"], old, "main", tip=tip, text=text)

    def test_a_pr_whose_head_is_below_the_checkout_head_leaves_origins_branch_on_its_head(self):  # the checkout holds a commit on top of the head
        old, tip = self.behind_main()
        self.check_out(old)
        tm.sh(self.co, "git", "-c", "user.name=test", "-c", "user.email=test@invalid", "commit", "-q", "--allow-empty", "-m", "a local commit on the head")
        self.assertTrue(self.checkout_holds(old), "precondition: the checkout does not hold the head, so the case probes nothing")
        self.use_ci_job(tl.PASSING, 0)
        rc, text, run = self.lint_once("--lane-lint", "7", at_head=False)
        self.assertEqual(rc, 0, text)
        self.assertEqual(self.head("feat"), old, "a checkout above the head moved origin's branch off the head: " + text)
        self.assert_lint_tree_merges(run["head"], old, "main", tip=tip, text=text)

    def test_an_info_without_the_repository_fields_pushes_nothing(self):
        old, _ = self.behind_main()
        real_pr = self.host.pr

        def pr_without_repositories(n):
            info = real_pr(n)
            info.pop("head_repo", None)
            info.pop("base_repo", None)
            return info

        self.host.pr = pr_without_repositories
        self.assertNotIn("head_repo", pr_without_repositories(7), "precondition: the info holds head_repo, so the case probes nothing")
        self.use_ci_job(tl.PASSING, 0)
        rc, text = self.run_lane("--lane-lint", "7")
        self.assert_lints_as_today(old, rc, text)

    def test_a_pass_whose_default_branch_cannot_be_read_still_passes_and_pushes_nothing(self):
        old, _ = self.behind_main()
        self.check_out(old)  # the caller's checkout holds the head: the one gate that reads the default branch
        self.assertTrue(self.checkout_holds(old), "precondition: the checkout does not hold the head, so the lint never reads the default branch and the case probes nothing")
        tm.sh(self.co, "git", "config", "remote.origin.followRemoteHEAD", "never")  # a fetch must not recreate origin/HEAD under the case
        tm.sh(self.co, "git", "remote", "set-head", "origin", "-d")  # no origin/HEAD: default_branch falls back to the gh read
        self.assertNotEqual(subprocess.run(["git", "-C", self.co, "rev-parse", "--verify", "-q", "refs/remotes/origin/HEAD"], capture_output=True).returncode, 0,
                            "precondition: origin/HEAD is still set, so default_branch never reads gh and the case probes nothing")
        faulted = self.fault_git("repos/{owner}/{repo}", (1, "gh: Not Found (HTTP 404)"))  # the gh read fails: host_default_branch raises Stop
        self.use_ci_job(tl.PASSING, 0)
        rc, text = self.run_lane("--lane-lint", "7", at_head=False)
        self.assertTrue(faulted, "scope: the default branch read did not run, so the case probes nothing: " + text)
        self.assertEqual(rc, 0, "a lint whose default branch cannot be read stopped instead of passing: " + text)
        self.assertEqual(self.head("feat"), old, "a lint whose default branch cannot be read pushed over the head: " + text)
        runs = self.lint_calls()
        self.assertEqual(len(runs), 1, "the lint ran %d times, want once: %s" % (len(runs), text))
        self.assert_lint_merge(runs[0]["head"], old, "main")
        lines = tl.pass_lines(text)
        self.assertEqual(len(lines), 1, "the lint printed %d PASS lines, want one: %s" % (len(lines), text))
        self.assertIn(old[:9], lines[0], "the PASS line does not name the head: " + text)
        self.assertEqual(len(self.host.posted), 1, "the PASS posted %d comments, want one: %s" % (len(self.host.posted), text))
        self.assertIn(f"Head: {old}", self.host.posted[0][1].splitlines(), "the lane-lint comment does not name the head: " + text)


class LintResumesPassedJobs(tl.LaneFixture):
    """A job that passes is saved, and a rerun at the same key skips it. The key is the head sha, the base name and tip ci-job reads, the job name,
    the PR body ci-job reads as PR_BODY, the TREE_CITES env the ste-lint step reads, and the bytes of the tool's files: merge.py, and every file the
    checks job runs from the tool's tree (the family cases, one per folder: lint/, actions/, hooks/, bin/, and skills/ for the one file bin/ste-changed's
    LINT_FILES names outside those folders). Most cases first run scope_and_save, where head A passes and is saved, and its rerun must run no job. On
    origin/main that scope fails, since nothing is saved, so the claims after it are read only where the key hits. The prune and .part cases lint their
    own tool versions. A tool edit made while the job runs saves under the key read before the job.
    Cost per case: at most four stub starts and one fixture pair; a tool-copy case also copies the repo's tree once, and a family case once per file
    (unmeasured); the prune cases make TOOL_KEYS lints (unmeasured). The job name is not varied: `merge --lane-lint` runs one job."""

    DATE_A = "@1700000000 +0000"  # GIT_AUTHOR_DATE and GIT_COMMITTER_DATE of a run's merge commit: two runs of one head then make two commits
    DATE_B = "@1700000600 +0000"
    TOOL_KEYS = 5  # passes under a new tool key each, for the prune case
    KEEP_MAX = 3  # the most saved results after them: a small count, and at least 2, which the other-head case needs
    EDIT = b"\n# an edit the tool's key must see\n"  # appended to a copy of a file the tool reads
    STALE = 1600000000  # a fixed, old mtime for a planted .part file

    def lint_at(self, when, *extra, module=None, at_head=False):
        """One `--lane-lint 7` run with the merge commit's dates set to `when`. `module` runs a loaded copy of merge.py instead of this process's.
        `at_head`: the checkout is first detached at the pull request head, as a lane's own lint runs it (a head behind main pushes its merge then).
        -> (rc, stdout and stderr together)."""
        with unittest.mock.patch.dict(os.environ, {"GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when}):
            if module is None:
                return self.run_lane("--lane-lint", "7", *extra, at_head=at_head)
            return self.run_copy(module, "--lane-lint", "7", *extra)

    def run_copy(self, module, *argv):
        """`argv` through `module`, a loaded copy of merge.py, in the lane checkout as a local run, with this case's host and lock. -> (rc, output)."""
        out, err = io.StringIO(), io.StringIO()
        prior = os.getcwd()
        os.chdir(self.co)
        try:
            with unittest.mock.patch.dict(os.environ), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                os.environ.pop("CLAUDE_CODE_REMOTE", None)
                rc = module.main(list(argv), host=self.host, lock=self.lock)
        finally:
            os.chdir(prior)
        return rc, out.getvalue() + err.getvalue()

    def tool_copy(self, extra=b"", edited=("merge", "merge.py")):
        """merge.py loaded from a copy of this repo's tree, with `extra` bytes appended to the copy's file at `edited` (path parts under the tree;
        merge.py by default), and CI_JOB set to this case's stub. The copy is a second version of the same tool. -> the loaded module."""
        tree = self.merge_tree_copy()
        path = os.path.join(tree, *edited)
        if extra:
            with open(path, "ab") as f:
                f.write(extra)
        module = self.load_merge_from(tree)
        self.assertTrue(self.under(module.__file__, tree), "merge.py did not load from the copy: %s" % module.__file__)
        module.CI_JOB = self.stub
        return module

    @contextlib.contextmanager
    def ci_job_under_a_time_limit(self):
        """merge's sh gives the stub ci-job's call a numeric time limit, and a call that has one is cut as a run past it would be, so no
        case waits for a clock. The stub's run is the one a limit would cut: yields the limits the ci-job call was given, so a case reads
        whether the lint set one at all."""
        real_sh = merge.sh
        limits = []

        def sh_limited(args, *rest, **kwargs):
            if len(args) > 1 and args[1] == self.stub and kwargs.get("timeout") is not None:
                limits.append(kwargs.get("timeout"))
                raise subprocess.TimeoutExpired(args, kwargs.get("timeout"))
            return real_sh(args, *rest, **kwargs)

        with unittest.mock.patch.object(merge, "sh", sh_limited):
            yield limits

    def ran(self):
        """How many times the stub ci-job ran the lint."""
        return len(self.lint_calls())

    @staticmethod
    def cached(text):
        """The lines that say a job's PASS was reused."""
        return [line for line in text.splitlines() if "PASS (cached)" in line]

    def store_files(self):
        """Every file under the config dir and under the clone's git dir, except the object store and FETCH_HEAD: where a saved result may sit.
        A lint tree is gone when its run ends, so a file found here outlives the run. -> a set of paths."""
        found = set()
        for top in (self.cfg, os.path.join(self.co, ".git")):
            for folder, dirs, files in os.walk(top):
                dirs[:] = [d for d in dirs if d not in ("objects", "worktrees")]
                found.update(os.path.join(folder, name) for name in files if name != "FETCH_HEAD")
        return found

    def scope_and_save(self):
        """The scope every case reads first. Head A lints PASS and is saved (run 1). Then it lints again at the same key (run 2), which must run no
        job. -> (head A, the paths run 1 saved, run 2's rc, run 2's output)."""
        self.use_ci_job(tl.PASSING, 0)
        head = self.head("feat")
        before = self.store_files()
        rc1, out1 = self.lint_at(self.DATE_A)
        self.assertEqual(rc1, 0, "precondition: the first lint of the head did not pass: " + out1)
        saved = self.store_files() - before
        ran = self.ran()
        rc2, out2 = self.lint_at(self.DATE_B)
        self.assertEqual(self.ran(), ran, "precondition: no saved result, the rerun at the same key ran the job again: " + out2)
        return head, saved, rc2, out2

    def push_second_lane_commit(self):
        """One more lane commit on feat, so the lane has a head no earlier run linted. -> the new head."""
        return self.push_lane({"lane-second.txt": "second commit on the lane\n"})

    @staticmethod
    def garbage(path):
        """The saved result's file holds bytes that are no result."""
        with open(path, "wb") as f:
            f.write(b"\x00\xff not a result {")

    @staticmethod
    def emptied(path):
        """The saved result's file is empty."""
        with open(path, "wb"):
            pass

    @staticmethod
    def unreadable(path):
        """A folder stands where the saved result's file was. open() fails on it for root too, where chmod 000 would not."""
        os.remove(path)
        os.mkdir(path)

    def corrupt_saved_result(self, damage):
        """Run 1 saves head A's result, `damage` replaces that one file, and the rerun must run the job: a result it cannot read is a miss."""
        _, saved, _, _ = self.scope_and_save()
        self.assertEqual(len(saved), 1, "a PASS saved %d new files, want the one result: %s" % (len(saved), sorted(saved)))
        (path,) = saved
        damage(path)
        ran = self.ran()
        rc, out = self.lint_at(self.DATE_B)
        self.assertEqual(self.ran(), ran + 1, "a corrupt saved result was read as a hit, so the job did not run: " + out)
        self.assertEqual(rc, 0, "a corrupt saved result refused a lint that passes: " + out)
        self.assertNotIn("Traceback", out, "the lint crashed on a corrupt saved result: " + out)
        self.assertEqual(self.cached(out), [], "a corrupt saved result printed a cached pass: " + out)

    def saved_files(self):
        """Every file under the saved PASS folder of the lane checkout's clone, however deep, .part files included. [] when the folder is gone."""
        git_dir = os.path.join(self.co, tm.sh(self.co, "git", "rev-parse", "--git-common-dir"))
        found = []
        for folder, _, files in os.walk(os.path.join(git_dir, merge.SAVED_PASS_FOLDER)):
            found.extend(os.path.join(folder, name) for name in files)
        return found

    def stray_part_files(self):
        """Every .part file under the clone's git dir and the config dir. A save writes one, then moves it into place."""
        return sorted(p for p in self.store_files() if p.endswith(".part"))

    def merged_tree(self, base_sha, head):
        """The tree git makes of base_sha and head: the merged tree a lint's key reads (merge_reason's tree). Read in the second clone, which holds both."""
        tm.sh(self.other, "git", "fetch", "-q", "origin")
        return tm.sh(self.other, "git", "merge-tree", "--write-tree", base_sha, head).split()[0]

    def assert_tool_reads(self, module, pattern, reader=("bin", "ci-job")):
        """Scope: the copy's `reader` file (path parts under the tree, bin/ci-job by default) matches `pattern`, so the file a case edits is one the checks job reads."""
        with open(os.path.join(os.path.dirname(module.__file__), "..", *reader), encoding="utf-8") as f:
            self.assertRegex(f.read(), pattern, "scope: the copy's %s does not read the file the case edits" % "/".join(reader))

    def assert_edited_tool_misses(self, module, edited):
        """The lint run by `module`, a tool copy with the file `edited` changed, must miss the saved result and run the job."""
        ran = self.ran()
        rc, out = self.lint_at(self.DATE_B, module=module)
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.ran(), ran + 1, "an edit to %s read the saved result, so the job did not run: %s" % (edited, out))
        self.assertEqual(self.cached(out), [], "an edit to %s printed a cached pass: %s" % (edited, out))

    def assert_family_edits_miss(self, files):
        """Each (path, extra, reader, pattern) in `files`, the files of one folder the checks job runs: a tool copy with `extra` appended to `path`
        (under the tree). Scope first: the copy's `reader` matches `pattern`. Then the subject: the lint must miss the saved result of scope_and_save
        and run the job. Each file is a subTest. The saved result must still exist before each lint, so a miss is a key miss and not a pruned file;
        that holds for at most SAVED_PASS_KEEP files, since the save prunes the result after that many."""
        _, saved, _, _ = self.scope_and_save()
        self.assertEqual(len(saved), 1, "scope: a PASS saved %d new files, want the one result: %s" % (len(saved), sorted(saved)))
        self.assertLessEqual(len(files), merge.SAVED_PASS_KEEP, "scope: a family of %d files outlives the saved result's prune" % len(files))
        (result,) = saved
        for rel, extra, reader, pattern in files:
            with self.subTest(file=rel):
                module = self.tool_copy(extra=extra, edited=tuple(rel.split("/")))
                self.assert_tool_reads(module, pattern, reader)
                path = os.path.join(os.path.dirname(module.__file__), "..", *rel.split("/"))
                if rel.endswith(".json"):
                    with open(path, encoding="utf-8") as f:
                        json.loads(f.read())  # scope: the edit keeps the file a JSON document, so the lint reads the file it means
                self.assertTrue(os.path.exists(result), "scope: the saved result was pruned before the lint of %s, so a miss would prove nothing" % rel)
                self.assert_edited_tool_misses(module, rel)

    def pass_under_new_tool_keys(self, count):
        """`count` lints of one head, each by a copy of merge.py with one comment line more than the copy before. Each copy has a new tool key, so each
        lint must run the job and save its PASS. A copy is loaded and linted before the next line is added, since saved_pass_path reads the file
        when it is called. -> the last copy's module."""
        tree = self.merge_tree_copy()
        path = os.path.join(tree, "merge", "merge.py")
        with open(path, "rb") as f:
            original = f.read()
        module = None
        for i in range(count):
            with open(path, "wb") as f:
                f.write(original + (b"# tool copy %d\n" % i))
            module = self.load_merge_from(tree)
            module.CI_JOB = self.stub
            ran = self.ran()
            rc, out = self.lint_at(self.DATE_A, module=module)
            self.assertEqual(rc, 0, out)
            self.assertEqual(self.ran(), ran + 1, "copy %d of the tool read a saved result, so its job did not run: %s" % (i, out))
        return module

    def test_a_pass_saves_one_small_file_in_the_config_dir_or_the_clone_git_dir(self):
        self.use_ci_job(tl.PASSING, 0)
        before = self.store_files()
        rc, out = self.lint_at(self.DATE_A)
        self.assertEqual(rc, 0, out)
        saved = self.store_files() - before
        self.assertEqual(len(saved), 1, "a PASS saved %d new files, want one: %s" % (len(saved), sorted(saved)))
        (path,) = saved
        size = os.path.getsize(path)
        self.assertLess(size, 4096, "the saved result of a PASS is %d bytes, not a small file: %s" % (size, path))

    def test_a_rerun_at_the_same_key_skips_the_passed_job_and_prints_pass_cached(self):
        _, _, rc, out = self.scope_and_save()
        self.assertEqual(rc, 0, out)
        cached = self.cached(out)
        self.assertTrue(cached, "the rerun printed no 'PASS (cached)' line: " + out)
        self.assertIn("checks", cached[0], "the cached line does not name the job: " + out)

    def test_a_cached_pass_still_posts_the_lane_lint_comment_for_its_head(self):  # control: the join reads this comment, so a hit must keep it
        self.use_ci_job(tl.PASSING, 0)
        head = self.head("feat")
        rc1, out1 = self.lint_at(self.DATE_A)
        self.assertEqual(rc1, 0, out1)
        posted = len(self.host.posted)
        rc2, out2 = self.lint_at(self.DATE_B)
        self.assertEqual(rc2, 0, out2)
        self.assertGreater(len(self.host.posted), posted, "the rerun posted no lane-lint comment: " + out2)
        n, body = self.host.posted[-1]
        self.assertEqual(n, 7, "the comment went to #%s, not #7" % n)
        self.assertIn("Head: " + head, body, "the comment does not name the head the lint read: " + body)
        self.assertIn("Result: PASS", body, "the comment is not a PASS: " + body)

    def test_a_saved_pass_for_one_head_survives_a_pass_saved_for_another_head(self):
        head_a, _, _, _ = self.scope_and_save()
        head_b = self.push_second_lane_commit()
        self.assertNotEqual(head_b, head_a, "scope: the push did not move the head")
        ran = self.ran()
        rc, out = self.lint_at(self.DATE_B)
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.ran(), ran + 1, "precondition: head B did not run the job: " + out)
        o = self.other
        tm.sh(o, "git", "fetch", "-q", "origin")
        tm.sh(o, "git", "push", "-q", "-f", "origin", "%s:refs/heads/feat" % head_a)
        self.assertEqual(self.head("feat"), head_a, "scope: the lane's branch did not return to head A")
        ran = self.ran()
        rc, out = self.lint_at(self.DATE_A)
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.ran(), ran, "head A's saved pass was lost when head B was saved: its rerun ran the job again: " + out)

    def test_a_failed_job_is_run_again_and_a_later_pass_is_saved(self):
        self.scope_and_save()
        self.push_second_lane_commit()
        self.write_stub(tl.FAILING, 1)
        rc, out = self.lint_at(self.DATE_A)
        self.assertEqual(rc, 1, "precondition: the failing job did not refuse the lint: " + out)
        self.write_stub(tl.PASSING, 0)
        ran = self.ran()
        rc, out = self.lint_at(self.DATE_B)
        self.assertEqual(self.ran(), ran + 1, "a rerun after a failed job did not run the job: " + out)
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.cached(out), [], "a rerun after a failed job printed a cached pass: " + out)
        ran = self.ran()
        rc, out = self.lint_at(self.DATE_A)
        self.assertEqual(self.ran(), ran, "the pass that followed a failed job was not saved: its rerun ran the job again: " + out)

    def test_a_job_that_outruns_the_old_bound_is_not_cut_and_its_pass_is_saved(self):
        """A ci-job run past 5400 s, the old bound, still reads PASS: the lint gives the run no time limit (ruling own-lint-bound-c-4115-first)."""
        self.scope_and_save()
        self.push_second_lane_commit()
        with self.ci_job_under_a_time_limit() as limits:
            rc, out = self.lint_at(self.DATE_A)
        self.assertEqual(limits, [], "the lint gave its ci-job run a time limit of %r s, so a run past the bound is cut: %s" % (limits, out))
        self.assertEqual(rc, 0, "a ci-job run that outran the old bound did not read PASS (rc %r): %s" % (rc, out))
        ran = self.ran()
        rc, out = self.lint_at(self.DATE_A)
        self.assertEqual(self.ran(), ran, "the pass that outran the old bound was not saved: its rerun ran the job again: " + out)

    def test_a_tool_with_no_limits_file_still_runs_its_lint_and_reads_no_bound(self):
        """merge reads no limits row. A copy of the tool whose hooks/limits.json is gone still runs the lane lint's ci-job and is not
        refused for a bound it cannot read (the one unread-bound stop, LINT_BOUND_UNREAD, is gone with the row)."""
        self.use_ci_job(tl.PASSING, 0)
        tree = self.merge_tree_copy()
        os.remove(os.path.join(tree, "hooks", "limits.json"))
        with unittest.mock.patch.dict(sys.modules):  # the copy's hooks/limits.py is imported fresh, so it reads the copy's folder, not this process's
            sys.modules.pop("limits", None)
            module = self.load_merge_from(tree)
            module.CI_JOB = self.stub
            ran = self.ran()
            rc, out = self.lint_at(self.DATE_A, module=module)
        self.assertNotIn("could not be read", out, "a copy of the tool with no limits file refused its lint for an unread bound: " + out)
        self.assertEqual(self.ran(), ran + 1, "a copy of the tool with no limits file did not run its ci-job: " + out)
        self.assertEqual(rc, 0, "a copy of the tool with no limits file did not pass its lint: " + out)

    def test_a_job_that_gave_no_verdict_is_run_again_and_a_later_pass_is_saved(self):
        self.scope_and_save()
        self.push_second_lane_commit()
        self.write_stub([], 2)  # ci-job exits 2 and prints no step: the job gave no verdict
        rc, out = self.lint_at(self.DATE_A)
        self.assertEqual(rc, 1, "precondition: a job with no verdict did not refuse the lint: " + out)
        self.write_stub(tl.PASSING, 0)
        ran = self.ran()
        rc, out = self.lint_at(self.DATE_B)
        self.assertEqual(self.ran(), ran + 1, "a rerun after a job with no verdict did not run the job: " + out)
        self.assertEqual(rc, 0, out)
        ran = self.ran()
        rc, out = self.lint_at(self.DATE_A)
        self.assertEqual(self.ran(), ran, "the pass that followed a job with no verdict was not saved: its rerun ran the job again: " + out)

    def test_a_job_lifted_by_an_unknown_reason_is_not_saved_as_a_pass(self):
        self.scope_and_save()
        self.push_second_lane_commit()
        self.write_stub(tl.UNKNOWN, 2)
        rc, out = self.lint_at(self.DATE_A, "--lint-unknown-ok", "shellcheck is not on this box")
        self.assertEqual(rc, 0, "precondition: the unknown reason did not lift the unknown: " + out)
        self.assertIn("is unknown, not a pass", out, "precondition: the lifted run does not say it is unknown: " + out)
        self.assertEqual(tl.pass_lines(out), [], "precondition: the lifted run printed a PASS line: " + out)
        self.write_stub(tl.PASSING, 0)
        ran = self.ran()
        rc, out = self.lint_at(self.DATE_B)
        self.assertEqual(self.ran(), ran + 1, "the lifted unknown was saved as a pass: its rerun skipped the job: " + out)
        self.assertEqual(rc, 0, out)

    def test_a_lint_stopped_before_its_job_saves_nothing_and_its_rerun_runs_the_job(self):
        self.scope_and_save()
        self.push_second_lane_commit()
        full = types.SimpleNamespace(total=int(tl.DISK_GIB * tl.GIB), used=int((tl.DISK_GIB - tl.REFUSE_GIB) * tl.GIB), free=int(tl.REFUSE_GIB * tl.GIB))
        ran = self.ran()
        with unittest.mock.patch.object(merge, "refuse_full_disk", tl.REAL_REFUSE_FULL_DISK), \
                unittest.mock.patch.object(shutil, "disk_usage", return_value=full):
            rc, out = self.lint_at(self.DATE_A)
        self.assertEqual(rc, 1, "precondition: the full disk did not stop the lint: " + out)
        self.assertEqual(self.ran(), ran, "precondition: the lint ran its job on a full disk: " + out)
        ran = self.ran()
        rc, out = self.lint_at(self.DATE_B)
        self.assertEqual(self.ran(), ran + 1, "a lint stopped before its job left a saved result: the rerun skipped the job: " + out)
        self.assertEqual(rc, 0, out)

    def test_a_new_head_sha_misses_the_saved_result_and_runs_the_job(self):
        head_a, _, _, _ = self.scope_and_save()
        head_b = self.push_second_lane_commit()
        self.assertNotEqual(head_b, head_a, "scope: the push did not move the head")
        ran = self.ran()
        rc, out = self.lint_at(self.DATE_B)
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.ran(), ran + 1, "a new head sha read head A's saved result, so the job did not run: " + out)
        self.assertEqual(self.cached(out), [], "a new head sha printed a cached pass: " + out)

    def test_a_new_base_sha_misses_the_saved_result_and_runs_the_job(self):
        self.scope_and_save()
        base_before = self.head("main")
        self.push_main({"main-second.txt": "main moved after the lane was linted\n"})
        self.assertNotEqual(self.head("main"), base_before, "scope: the push did not move main")
        ran = self.ran()
        rc, out = self.lint_at(self.DATE_B)
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.ran(), ran + 1, "a new base sha read the saved result of the old base, so the job did not run: " + out)
        self.assertEqual(self.cached(out), [], "a new base sha printed a cached pass: " + out)

    def test_an_edited_pr_body_at_the_same_head_misses_the_saved_result_and_runs_the_job(self):
        """The lint hands ci-job the pull request's body as PR_BODY, and the aligned probe reads it. The saved result is keyed without the body,
        so an edit to the body must run the job again, and the job must read the edited body."""
        self.host.body = tl.lane_body(tl.OWN, "the body before the edit")
        self.scope_and_save()
        self.host.body = tl.lane_body(tl.OWN, "the body after the edit")
        ran = self.ran()
        rc, out = self.lint_at(self.DATE_B)
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.ran(), ran + 1, "an edited PR body at the same head, base and tool read the saved result, so the job did not run: " + out)
        self.assertEqual(self.lint_calls()[-1]["pr_body_env"], self.host.body, "the job did not read the edited PR body: " + out)

    def test_an_unedited_copy_of_the_tool_finds_the_saved_result_outside_its_tree(self):
        self.scope_and_save()
        module = self.tool_copy()
        ran = self.ran()
        rc, out = self.lint_at(self.DATE_B, module=module)
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.ran(), ran, "an unedited copy of the tool missed the saved result, so the job ran again: " + out)
        self.assertTrue(self.cached(out), "an unedited copy of the tool printed no 'PASS (cached)' line: " + out)

    def test_a_copy_of_the_tool_with_one_byte_more_misses_the_saved_result_and_runs_the_job(self):
        self.scope_and_save()
        module = self.tool_copy(extra=b"\n")
        original = os.path.join(tl.REPO, "merge", "merge.py")
        copied = os.path.join(os.path.dirname(os.path.dirname(module.__file__)), "merge", "merge.py")
        self.assertEqual(os.path.getsize(copied), os.path.getsize(original) + 1, "scope: the copy is not one byte longer than merge.py")
        ran = self.ran()
        rc, out = self.lint_at(self.DATE_B, module=module)
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.ran(), ran + 1, "a copy of the tool with one byte more read the saved result, so the job did not run: " + out)
        self.assertEqual(self.cached(out), [], "a copy of the tool with one byte more printed a cached pass: " + out)

    def test_a_garbage_saved_result_is_a_miss_and_the_job_runs_again(self):
        self.corrupt_saved_result(self.garbage)

    def test_an_empty_saved_result_is_a_miss_and_the_job_runs_again(self):
        self.corrupt_saved_result(self.emptied)

    def test_a_saved_result_that_cannot_be_read_is_a_miss_and_the_job_runs_again(self):
        self.corrupt_saved_result(self.unreadable)

    def test_a_new_base_name_with_the_same_merged_tree_misses_the_saved_result_and_runs_the_job(self):
        self.scope_and_save()
        self.push_stable_branch()  # release sits at main's tip: the same merged tree under another base name
        self.host.base = "release"
        self.assertEqual(self.head("release"), self.head("main"), "scope: release is not at main's tip")
        ran = self.ran()
        rc, out = self.lint_at(self.DATE_B)
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.ran(), ran + 1, "a lint against release read the saved result of main, so the job did not run: " + out)
        self.assertEqual(self.cached(out), [], "a lint against release printed a cached pass: " + out)
        self.assertEqual(self.lint_calls()[-1]["argv"], ["checks", "--lint", "--base", "origin/release"], "the job did not run against origin/release: " + out)

    def test_a_new_base_tip_with_the_same_merged_tree_misses_the_saved_result_and_runs_the_job(self):
        head, _, _, _ = self.scope_and_save()
        tip_before = self.head("main")
        self.push_main({}, allow_empty=True)  # main moves one commit that changes no file
        tip_after = self.head("main")
        self.assertNotEqual(tip_after, tip_before, "scope: the empty commit did not move main")
        self.assertEqual(self.merged_tree(tip_after, head), self.merged_tree(tip_before, head), "scope: the new tip merges to another tree")
        ran = self.ran()
        rc, out = self.lint_at(self.DATE_B)
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.ran(), ran + 1, "a new base tip with the same merged tree read the saved result of the old tip, so the job did not run: " + out)
        self.assertEqual(self.cached(out), [], "a new base tip with the same merged tree printed a cached pass: " + out)
        self.assert_lint_merge(self.lint_calls()[-1]["head"], head, "main")

    def test_building_the_key_runs_no_import_walk(self):
        # Named failure: tool_key parses every file the linter imports on each lint, though lint/ and hooks/ are hashed whole.
        with unittest.mock.patch.object(merge.pin_files, "imports", wraps=merge.pin_files.imports) as walk:
            self.assertIsNotNone(merge.tool_key(), "scope: no key was built")
        self.assertEqual(walk.call_count, 0, "building the key parsed %d files in an import walk" % walk.call_count)

    def test_an_edit_to_bin_ci_job_misses_the_saved_result_and_runs_the_job(self):
        self.scope_and_save()
        module = self.tool_copy(extra=self.EDIT, edited=("bin", "ci-job"))
        self.assert_edited_tool_misses(module, "bin/ci-job")

    def test_an_edit_to_bin_ste_changed_misses_the_saved_result_and_runs_the_job(self):
        self.scope_and_save()
        module = self.tool_copy(extra=self.EDIT, edited=("bin", "ste-changed"))
        self.assert_tool_reads(module, r'"ste-changed"')
        self.assert_edited_tool_misses(module, "bin/ste-changed")

    def test_an_edit_to_a_hooks_module_that_ci_job_imports_misses_the_saved_result_and_runs_the_job(self):
        self.scope_and_save()
        module = self.tool_copy(extra=self.EDIT, edited=("hooks", "action_pin.py"))
        self.assert_tool_reads(module, r"(?m)^from action_pin import ")
        self.assert_edited_tool_misses(module, "hooks/action_pin.py")

    def test_an_edit_to_a_lint_module_that_ci_job_imports_misses_the_saved_result_and_runs_the_job(self):
        self.scope_and_save()
        module = self.tool_copy(extra=self.EDIT, edited=("lint", "workflow_steps.py"))
        self.assert_tool_reads(module, r"(?m)^from workflow_steps import ")
        self.assert_edited_tool_misses(module, "lint/workflow_steps.py")

    def test_an_edit_to_a_lint_file_the_checks_job_runs_misses_the_saved_result_and_runs_the_job(self):
        """The lint folder: bin/ste-changed runs these from the tool's tree (its LINT_FILES list). One case per folder, each file a subTest."""
        self.assert_family_edits_miss([
            ("lint/ste_lint.py", self.EDIT, ("bin", "ste-changed"), r'"lint/ste_lint\.py"'),
            ("lint/stale_cites.py", self.EDIT, ("bin", "ste-changed"), r'"lint/stale_cites\.py"'),
            ("lint/layout.json", b"\n ", ("bin", "ste-changed"), r'"lint/layout\.json"'),
        ])

    def test_an_edit_to_an_action_file_the_checks_job_runs_misses_the_saved_result_and_runs_the_job(self):
        """The actions folder: the ste-lint step is run.sh, which bin/ste-changed runs; the code-check step is code_check.py, which bin/ci-job runs."""
        self.assert_family_edits_miss([
            ("actions/ste-lint/run.sh", self.EDIT, ("bin", "ste-changed"), r'"actions/ste-lint/run\.sh"'),
            ("actions/code-check/code_check.py", self.EDIT, ("bin", "ci-job"), r'os\.path\.join\("actions", "code-check", "code_check\.py"\)'),
        ])

    def test_an_edit_to_a_hooks_file_the_checks_job_runs_misses_the_saved_result_and_runs_the_job(self):
        """The hooks folder: bin/ste-changed imports git_reads; bin/ci-job runs mutate_guard as the suite selector; guard_pointer is imported
        inside a function, which the top-level scan of the key does not read."""
        self.assert_family_edits_miss([
            ("hooks/git_reads.py", self.EDIT, ("bin", "ste-changed"), r"(?m)^import git_reads\b"),
            ("hooks/mutate_guard.py", self.EDIT, ("bin", "ci-job"), r'"hooks", "mutate_guard\.py"'),
            ("hooks/guard_pointer.py", self.EDIT, ("bin", "ci-job"), r"(?m)^\s+from guard_pointer import "),
        ])

    def test_an_edit_to_bin_verdict_misses_the_saved_result_and_runs_the_job(self):
        """The bin folder: bin/ci-job runs bin/verdict once per step, by path."""
        self.assert_family_edits_miss([
            ("bin/verdict", self.EDIT, ("bin", "ci-job"), r'os\.path\.join\(BIN, "verdict"\)'),
        ])

    def test_an_edit_to_py_facts_that_ste_changed_names_misses_the_saved_result_and_runs_the_job(self):
        """The skills file bin/ste-changed's LINT_FILES names outside the hashed folders: the lint loads it by path, so an edit to it is a new key."""
        self.assert_family_edits_miss([
            ("skills/plain-english-map/scripts/lib/py-facts.py", self.EDIT, ("bin", "ste-changed"), r'"skills/plain-english-map/scripts/lib/py-facts\.py"'),
        ])

    def test_a_tool_edit_while_the_job_runs_saves_the_pass_under_the_key_read_before_the_job(self):
        """The tool key is read once, before the job, and the PASS is saved under that key. The edit is made as the lint's job starts, so the edited
        tool misses the saved PASS and runs the job, and the unedited tool still finds it."""
        self.use_ci_job(tl.PASSING, 0)
        module = self.tool_copy()
        path = os.path.join(os.path.dirname(module.__file__), "..", "bin", "ci-job")
        with open(path, "rb") as f:
            original = f.read()
        lint_job = module.ci_job_run

        def edit_as_the_job_starts(*args, **kwargs):
            if "--lint" in args:  # the lint's own run, not a plan or a draft step's ready check
                with open(path, "ab") as f:
                    f.write(self.EDIT)
            return lint_job(*args, **kwargs)

        with unittest.mock.patch.object(module, "ci_job_run", edit_as_the_job_starts):
            rc, out = self.lint_at(self.DATE_A, module=module)
        self.assertEqual(rc, 0, out)
        with open(path, "rb") as f:
            self.assertTrue(f.read().endswith(self.EDIT), "scope: the edit did not land in the tool's bin/ci-job while the job ran")
        self.assertEqual(self.ran(), 1, "scope: the first lint did not run its job once: " + out)
        saved = self.saved_files()
        self.assertEqual(len(saved), 1, "scope: a PASS saved %d files, want the one result: %s" % (len(saved), sorted(saved)))
        ran = self.ran()
        rc, out = self.lint_at(self.DATE_B, module=module)
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.ran(), ran + 1, "a PASS saved while the tool changed under its job was read under the edited tool's key, so the job did not run: " + out)
        with open(path, "wb") as f:
            f.write(original)  # the tool as the job started with
        ran = self.ran()
        rc, out = self.lint_at(self.DATE_B, module=module)
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.ran(), ran, "the unedited tool missed the PASS saved under its key, so the job ran again: " + out)
        self.assertTrue(self.cached(out), "the unedited tool printed no 'PASS (cached)' line: " + out)

    def test_a_pass_saved_with_tree_cites_unset_is_not_reused_with_tree_cites_set_and_runs_the_job(self):
        """actions/ste-lint/run.sh runs tree mode when TREE_CITES is true, so a PASS saved while it was unset is not the PASS of a run with it set."""
        self.use_ci_job(tl.PASSING, 0)
        with unittest.mock.patch.dict(os.environ):
            os.environ.pop("TREE_CITES", None)
            self.scope_and_save()  # run 1 saves with TREE_CITES unset, and its rerun at the same key hits
            with open(os.path.join(tl.REPO, "actions", "ste-lint", "run.sh"), encoding="utf-8") as f:
                self.assertRegex(f.read(), r"\$\{TREE_CITES:-false\}", "scope: actions/ste-lint/run.sh does not read TREE_CITES")
            ran = self.ran()
            os.environ["TREE_CITES"] = "true"
            rc, out = self.lint_at(self.DATE_B)
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.ran(), ran + 1, "a PASS saved with TREE_CITES unset was reused with TREE_CITES=true, so the job did not run: " + out)
        self.assertEqual(self.cached(out), [], "a PASS saved with TREE_CITES unset printed a cached pass with TREE_CITES=true: " + out)

    def test_a_pass_under_a_new_tool_key_keeps_a_small_count_of_saved_results(self):
        self.use_ci_job(tl.PASSING, 0)
        self.pass_under_new_tool_keys(self.TOOL_KEYS)
        kept = self.saved_files()
        self.assertTrue(kept, "scope: no saved result is in the saved PASS folder after the passes")
        self.assertLessEqual(len(kept), self.KEEP_MAX, "the saved results were not pruned: %d remain after %d passes under new tool keys, and at most %d may: %s"
                             % (len(kept), self.TOOL_KEYS, self.KEEP_MAX, sorted(kept)))

    def test_the_newest_saved_result_survives_the_prune_and_its_rerun_skips_the_job(self):  # control: a prune must keep the newest save
        self.use_ci_job(tl.PASSING, 0)
        module = self.pass_under_new_tool_keys(self.TOOL_KEYS)
        ran = self.ran()
        rc, out = self.lint_at(self.DATE_B, module=module)
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.ran(), ran, "the newest saved result was pruned, so its rerun ran the job again: " + out)
        self.assertTrue(self.cached(out), "the rerun of the newest tool printed no 'PASS (cached)' line: " + out)

    def test_a_crash_while_a_pass_is_saved_leaves_no_part_file(self):
        self.use_ci_job(tl.PASSING, 0)
        real_replace = os.replace
        fired = []

        def crash_on_part(src, dst, *args, **kwargs):
            if str(src).endswith(".part"):
                fired.append(str(src))
                raise SystemExit(143)  # a SIGTERM reaches a save as SystemExit (merge.release_on_signals)
            return real_replace(src, dst, *args, **kwargs)

        with unittest.mock.patch.object(os, "replace", crash_on_part):
            rc, out = self.lint_at(self.DATE_A)
        self.assertEqual(len(fired), 1, "scope: the save did not reach its crash point: " + out)
        self.assertEqual(self.stray_part_files(), [], "a crash while a pass was saved left a .part file")

    def test_a_part_file_left_by_a_killed_run_is_removed_by_the_next_save(self):
        _, saved, _, _ = self.scope_and_save()
        self.assertEqual(len(saved), 1, "scope: a PASS saved %d files, want the one result: %s" % (len(saved), sorted(saved)))
        (result,) = saved
        child = subprocess.Popen([sys.executable, "-c", "pass"])
        child.wait()  # reaped: no live process holds its pid
        stale = "%s.%d.part" % (result, child.pid)  # the name saved_pass_write gives a save's temp file
        with open(stale, "wb") as f:
            f.write(b'{"verdict": "pa')  # half of a save
        os.utime(stale, (self.STALE, self.STALE))
        self.push_second_lane_commit()
        ran = self.ran()
        rc, out = self.lint_at(self.DATE_B)
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.ran(), ran + 1, "scope: the next save did not run its job: " + out)
        self.assertFalse(os.path.exists(stale), "the next save left the .part file of a killed run: " + stale)


class LintResumesPushedMerge(tl.LaneFixture):
    """A rerun of a lint of a head behind main is served by the job's saved PASS while the head, the merged tree, the base name and the base tip
    are unchanged: the key holds the branch head, not a merge commit. The lint pushes nothing, so origin's branch stays at the head through both
    lints. A new main tip misses the saved PASS: the control. Cost per case: two lint runs and at most two stub starts, and one fixture pair (unmeasured)."""

    DATE_A = LintResumesPassedJobs.DATE_A  # the two dates LintResumesPassedJobs reruns under
    DATE_B = LintResumesPassedJobs.DATE_B
    behind_main = MergedLintTree.behind_main  # the head behind main, and main's new tip: MergedLintTree's
    main_edits = MergedLintTree.main_edits  # main moves a file after the head branched: MergedLintTree's
    commit_on = tl.CrossMeasure.commit_on  # the pushed commit that main_edits makes: CrossMeasure's
    clash = tl.CrossMeasure.clash  # the merge-tree precondition, which behind_main reads: CrossMeasure's
    contains = tl.LaneLint.contains  # the ancestor read, which behind_main reads: LaneLint's
    lint_at = LintResumesPassedJobs.lint_at  # one lint run with the merge commit's dates set: LintResumesPassedJobs's
    ran = LintResumesPassedJobs.ran  # how many times the stub ci-job ran the lint: LintResumesPassedJobs's
    cached = staticmethod(LintResumesPassedJobs.cached)  # the lines that say a job's PASS was reused: LintResumesPassedJobs's

    def first_lint_behind_main(self, when):
        """A head behind main lints once at the dates `when`, and saves its PASS: the first run that each rerun case reruns.
        -> (the head, main's tip that the lint merged)."""
        old, tip = self.behind_main()
        self.use_ci_job(tl.PASSING, 0)
        rc, text = self.lint_at(when, at_head=True)
        self.assertEqual(rc, 0, "the first lint of the head behind main did not pass: " + text)
        self.assertEqual(self.head("feat"), old, "the first lint moved origin's branch off the head: " + text)
        return old, tip

    def test_a_rerun_of_the_same_head_and_tip_hits_the_saved_pass_and_keeps_the_branch_at_the_head(self):
        old, _ = self.first_lint_behind_main(self.DATE_A)
        ran = self.ran()
        rc, text = self.lint_at(self.DATE_B, at_head=True)
        self.assertEqual(rc, 0, text)
        self.assertEqual(self.head("feat"), old, "the rerun moved origin's branch off the head: " + text)
        self.assertEqual(self.ran(), ran, "the rerun ran the job again, though its head, merged tree and base tip are the first run's: " + text)
        self.assertTrue(self.cached(text), "the rerun printed no PASS (cached) for the job: " + text)

    def test_a_new_main_tip_misses_the_saved_pass_and_runs_the_job_again(self):  # the control: a new base tip is a miss
        old, tip = self.first_lint_behind_main(self.DATE_A)
        self.main_edits("later.txt", "main moved again\n")
        self.assertNotEqual(self.head("main"), tip, "precondition: main did not move, so the case probes nothing")
        ran = self.ran()
        rc, text = self.lint_at(self.DATE_A, at_head=True)
        self.assertEqual(rc, 0, text)
        self.assertEqual(self.head("feat"), old, "the lint with a new main tip moved origin's branch off the head: " + text)
        self.assertEqual(self.ran(), ran + 1, "a new main tip was served by the saved pass, so the job did not run: " + text)
        self.assertFalse(self.cached(text), "a new main tip printed PASS (cached): " + text)


class CarriedVerdictLine(tl.LaneFixture):
    """The lane lint's PASS verdict line says how many CI steps a carry held. A step whose saved pass carried from an earlier head prints
    `PASS (carried)`, so a reader can tell a carried PASS from a fresh one. A run with no carried step names none. Whatever the carry, the
    posted comment keeps its marker, PR, Head and Result lines, and the job's PASS for that head is saved, so a rerun of the head reads it.
    Cost per case: one lint run and one stub start, as LintResumesPassedJobs counts them (unmeasured)."""

    lint_at = LintResumesPassedJobs.lint_at  # one lint run with the merge commit's dates set: LintResumesPassedJobs's
    ran = LintResumesPassedJobs.ran  # how many times the stub ci-job ran the lint: LintResumesPassedJobs's
    cached = staticmethod(LintResumesPassedJobs.cached)  # the lines that say a job's PASS was reused: LintResumesPassedJobs's
    DATE = LintResumesPassedJobs.DATE_A  # the merge commit's dates for each run here: LintResumesPassedJobs's
    CARRIED = [("PASS (carried)", "suite check"), ("PASS", "record slugs")]  # one step that a carry held, one fresh step

    def verdict(self, text):
        """The one PASS verdict line of a lint run's output."""
        found = [line for line in text.splitlines() if line.startswith("PASS: lint of ")]
        self.assertEqual(len(found), 1, "expected one PASS verdict line, got %r\n%s" % (found, text))
        return found[0]

    def test_the_verdict_line_names_the_one_step_a_carry_held(self):
        self.use_ci_job(self.CARRIED, 0)
        rc, text = self.lint_at(self.DATE, at_head=True)
        self.assertEqual(rc, 0, text)
        self.assertRegex(self.verdict(text), r"\b1\b[^;]*carried|carried[^;]*\b1\b",
                         "the PASS verdict line does not name the one step a carry held: " + text)

    def test_a_run_with_no_carried_step_names_none(self):  # control: green on the old code, which names no carry at all
        self.use_ci_job(tl.PASSING, 0)
        rc, text = self.lint_at(self.DATE, at_head=True)
        self.assertEqual(rc, 0, text)
        self.assertNotIn("carried", self.verdict(text), "a run that carried no step names one in its PASS verdict line: " + text)

    def test_a_carried_pass_posts_its_head_and_saves_the_job_pass(self):  # control: green on the old code, where a carried pass is a PASS
        self.use_ci_job(self.CARRIED, 0)
        head = self.head("feat")
        rc, text = self.lint_at(self.DATE, at_head=True)
        self.assertEqual(rc, 0, text)
        self.assertTrue(self.host.posted, "the carried PASS posted no lane-lint comment: " + text)
        body = self.host.posted[-1][1].splitlines()
        self.assertIn("Head: %s" % head, body, "the comment does not name the head of the carried PASS:\n" + "\n".join(body))
        self.assertIn("Result: PASS", body, "the comment of the carried PASS does not read PASS:\n" + "\n".join(body))
        ran = self.ran()
        rc, text = self.lint_at(self.DATE, at_head=True)
        self.assertEqual(self.ran(), ran, "the rerun at the same head ran the job again: the carried PASS was not saved: " + text)
        self.assertTrue(self.cached(text), "the rerun at the same head printed no PASS (cached) for the job: " + text)

    COUNTED = r"\b1\b[^;]*carried|carried[^;]*\b1\b"  # the verdict line's count of the carried step, and its word

    def test_a_rerun_at_the_same_head_keeps_the_carried_count_in_the_verdict_line(self):  # control: green on the old code
        self.use_ci_job(self.CARRIED, 0)
        rc, text = self.lint_at(self.DATE, at_head=True)
        self.assertEqual(rc, 0, text)
        self.assertRegex(self.verdict(text), self.COUNTED, "scope: the first PASS verdict line does not name the carry: " + text)
        rc, text = self.lint_at(self.DATE, at_head=True)  # the rerun the saved PASS answers
        self.assertEqual(rc, 0, text)
        self.assertRegex(self.verdict(text), self.COUNTED, "the rerun the saved PASS answers lost the carried count: " + text)
        self.forget_saved_passes()  # the rerun runs the job again, and its carried step prints PASS (carried) again
        self.use_ci_job(self.CARRIED, 0)
        rc, text = self.lint_at(self.DATE, at_head=True)
        self.assertEqual(rc, 0, text)
        self.assertRegex(self.verdict(text), self.COUNTED, "the rerun that runs the job lost the carried count: " + text)


if __name__ == "__main__":
    unittest.main()
