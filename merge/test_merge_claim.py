#!/usr/bin/env python3
"""Claim cases of the merge tool (decision merge-split-by-family): the record number claim, its guards, its stops and reruns, the two-step confirm
and the claim-only review cases, moved out of merge/test_merge.py. Their bodies are unchanged. The code under test
is merge/merge.py.

Run: python3 merge/test_merge_claim.py
One class: python3 merge/test_merge_claim.py Identity

The fixtures stay in merge/test_merge.py, the one home. A TestCase there is read here as `tm.<name>` and never bound by name, so this
file collects only the classes below. Helpers and constants come from test_merge by name. setUpModule stands in what test_merge's own
setUpModule stands in, so a case here cannot start `claude -p` and the ready checks read no live CPU load or disk.
"""
import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_merge as tm  # noqa: E402  the fixtures (merge/test_merge.py): bases and helpers, one home
from test_merge import (  # noqa: E402
    CITE_HOMES, CONCEPT_PAGE, CONFIG, DEBT_TEXT, RECORDS_ONLY, REVIEW_PASS, SECTION_HEAD_FREE, SECTION_ON_MAIN,
    assert_unknown_stop_keeps_the_claim, audit, claim_pushed_line, concept_page_text, concept_store, cpu_wait, disk_floor,
    fail_section_diff, head_takes_base, install_model_guard, lint_of, list_line, merge, put, put_lf, record, record_text,
    review_comment, section_text, sh, stamp_marker, tempfiles_in_run_folder,  # glossary-ok: the stamp tool in actions/stamp, a name moved unchanged, not a Verified line
)


def setUpModule():
    install_model_guard()
    cpu_wait.start_quiet()  # the stand-ins test_merge's setUpModule stands in, for the same reasons
    disk_floor.start_clear()


class ModelGuard(tm.ModelGuard):
    """Inherits the test base's model guard case (test_merge.py), so this file's setUpModule is checked by it."""


class Guards(tm.Env):
    def main_conflicts(self):
        """A person pushes a commit to main that adds the path feat adds, with other text: the merge of the head and main conflicts there.
        Under rule M3 a clean base move stands, so the base-tip refusals need this one."""
        o = self.other
        sh(o, "git", "fetch", "-q", "origin"); sh(o, "git", "checkout", "-q", "-B", "main", "origin/main")
        put(os.path.join(o, "docs/decisions/second.md"), record("pending", "rival"))
        sh(o, "git", "add", "-A"); sh(o, "git", "commit", "-q", "-m", "main adds the same decision"); sh(o, "git", "push", "-q", "origin", "main")

    def test_moved_head_is_refused_and_nothing_is_claimed(self):
        old = self.head()
        self.competitor_push()
        moved = self.head()
        self.host.head_override = old  # gh still names the old head
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 1)
        self.assertIn("moved", out)
        self.assertEqual(self.head(), moved)
        self.assertEqual(self.claims(), 0)
        self.assertFalse(self.lock_ref())

    def test_refused_push_leaves_origin_alone_and_never_forces(self):
        self.hook(f'git -C "{self.other}" fetch -q origin feat && git -C "{self.other}" checkout -q -B feat origin/feat '
                  f'&& echo r > "{self.other}/rival.txt" && git -C "{self.other}" add -A && git -C "{self.other}" commit -qm rival '
                  f'&& git -C "{self.other}" push -q origin feat\n')
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 1, out)
        self.assertIn("refused", out)
        self.assertEqual(self.claims(), 0)
        self.assertEqual(self.head(), sh(self.other, "git", "rev-parse", "HEAD"))  # the rival commit survives
        self.assertFalse(self.lock_ref())
        self.assertEqual(self.worktrees(), 1)

    def test_protection_refusal_reverts_the_claim(self):
        self.host.refuse = "protected branch: 1 approving review required"
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 1)
        self.assertIn("approving review", out)
        self.assertIn("id: pending", self.show("feat", "docs/decisions/second.md"))
        self.assertEqual(self.worktrees(), 1)

    def test_a_number_the_base_took_during_the_wait_reverts_the_claim(self):
        def base_takes_d2():
            o = self.other
            sh(o, "git", "fetch", "-q", "origin"); sh(o, "git", "checkout", "-q", "-B", "main", "origin/main")
            put(os.path.join(o, "docs/decisions/third.md"), record("D-002", "third"))
            sh(o, "git", "add", "-A"); sh(o, "git", "commit", "-q", "-m", "base takes D-002"); sh(o, "git", "push", "-q", "origin", "main")
        self.host.on_claim = base_takes_d2
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 1)
        self.assertIn("stale", out)
        self.assertIn("id: pending", self.show("feat", "docs/decisions/second.md"))

    def test_a_failed_base_fetch_stops_the_merge_and_never_checks_a_stale_base(self):
        self.host.merged = False
        self.host.on_claim = lambda: sh(self.co, "git", "remote", "set-url", "origin", os.path.join(self.t, "gone.git"))
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 1)
        self.assertIn("cannot fetch origin main", out)
        self.assertFalse(self.host.merged)

    def test_a_head_without_the_base_tip_is_refused_before_any_claim(self):  # merge-needs-current-base
        self.main_conflicts()  # a conflicting base: a clean one merges under M3 (PerLaneMerge clean-behind case)
        self.host.merged = False
        before = self.refs()
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 1, out)
        self.assertIn("does not hold origin/main", out)
        self.assertIn("Merge main into the branch", out)
        self.assertFalse(self.host.merged)
        self.assertEqual(self.host.waits, [])
        self.assertEqual(self.refs(), before)  # no claim push, and the lock ref is gone

    def test_a_base_that_moves_during_the_wait_reverts_the_claim_and_merges_nothing(self):
        self.host.merged = False
        self.host.on_claim = self.main_conflicts  # after the claim: the post-claim proof refuses the conflict, and the claim is reverted
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 1, out)
        self.assertIn("does not merge cleanly with origin/main", out)  # records_proof's words: it reads the merge before holds_base does
        self.assertFalse(self.host.merged)
        self.assertIn("id: pending", self.show("feat", "docs/decisions/second.md"))

    def test_a_head_that_merged_the_moved_base_merges(self):
        self.main_moves()
        o = self.other
        sh(o, "git", "checkout", "-q", "-B", "feat", "origin/feat"); sh(o, "git", "merge", "-q", "--no-edit", "main"); sh(o, "git", "push", "-q", "origin", "feat")
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)
        self.assertTrue(self.host.merged)

    def test_the_preview_names_a_head_without_the_base_tip(self):
        self.main_conflicts()
        rc, out = self.run_merge("7")
        self.assertIn("base:   BEHIND:", out)
        self.assertIn("--confirm refuses it", out)
        sh(self.other, "git", "checkout", "-q", "-B", "feat", "origin/feat"); sh(self.other, "git", "merge", "-q", "--no-edit", "-X", "theirs", "main"); sh(self.other, "git", "push", "-q", "origin", "feat")
        rc, out = self.run_merge("7")
        self.assertIn("base:   holds main's tip", out)

    def test_the_claim_commit_works_with_no_git_identity(self):
        info = self.host.pr(7)
        tmp, wt = merge.open_worktree(self.co, info, "main")
        keep = {k: os.environ.pop(k) for k in ("GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_COMMITTER_NAME", "GIT_COMMITTER_EMAIL")}
        cfg_key = re.compile(r"GIT_CONFIG_(COUNT|KEY_\d+|VALUE_\d+)$")  # append to keys already set, never replace them
        keep_cfg = {k: v for k, v in os.environ.items() if cfg_key.match(k)}
        n = int(os.environ.get("GIT_CONFIG_COUNT", "0"))
        os.environ.update(GIT_CONFIG_COUNT=str(n + 1), **{"GIT_CONFIG_KEY_%d" % n: "user.useConfigOnly", "GIT_CONFIG_VALUE_%d" % n: "true"})
        try:
            trailer = merge.do_claim(wt, ".github/stamp.json", "origin/main")
            self.assertEqual(len(merge.commit_claim(wt, trailer)), 40)
        finally:
            for k in [k for k in os.environ if cfg_key.match(k)]:
                os.environ.pop(k)
            os.environ.update(keep_cfg)
            os.environ.update(keep)
            merge.drop_worktree(self.co, tmp, wt)


class AfterPush(tm.Env):
    """A crash between the claim push and the merge must stop cleanly: claim reverted, lock released."""
    def merge_tree(self):
        out = sh(self.co, "git", "worktree", "list", "--porcelain")
        return [l.split(" ", 1)[1] for l in out.splitlines() if l.startswith("worktree ") and "merge-wt-" in l][0]

    def assert_clean_stop(self, rc, out):
        self.assertEqual(rc, 1, out)
        self.assertNotIn("Traceback", out)
        self.assertEqual(self.show("feat", "docs/decisions/second.md"), record("pending", "second").strip())
        self.assertIn("reverted", out)
        self.assertFalse(self.lock_ref())
        self.assertEqual(self.worktrees(), 1)

    def base_loses(self, text):
        """The base moves during the wait: its .github/stamp.json is removed when text is None, else rewritten to text."""
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", "main", "origin/main")
        if text is None:
            sh(o, "git", "rm", "-q", ".github/stamp.json")
        else:
            put(os.path.join(o, ".github/stamp.json"), text)
        sh(o, "git", "commit", "-qam", "base loses its config")
        sh(o, "git", "push", "-q", "origin", "main")

    def assert_base_lost(self, rc, out):
        self.assert_clean_stop(rc, out)
        lines = [l for l in out.splitlines() if "base lost its config" in l]
        self.assertEqual(len(lines), 1, out)  # one line, from merge
        self.assertTrue(lines[0].startswith("merge: "), lines[0])

    def test_the_tree_config_or_kinds_gone_at_the_base_check_stops_clean(self):
        """The config or the kinds gone at the base check stop clean, with no claim left behind. The tree gone is a read that
        could not run: unknown, and the claim stays (standing-merge-grant). Each row is a fresh fixture, so subTest runs its own setUp."""
        claimed = []
        def tree_gone():
            claimed.append(self.head())  # the claim is on origin when the base check runs
            shutil.rmtree(os.path.dirname(self.merge_tree()))
        cases = (
            ("tree", tree_gone, lambda rc, out: assert_unknown_stop_keeps_the_claim(self, rc, out, claimed[-1] if claimed else None)),
            ("config", lambda: self.base_loses(None), self.assert_base_lost),
            ("kinds", lambda: self.base_loses(json.dumps({k: v for k, v in CONFIG.items() if k != "kinds"})), self.assert_base_lost),
        )
        for name, hook, check in cases:
            with self.subTest(gone=name):
                self.setUp()
                self.host.on_claim = hook
                check(*self.run_merge("7", "--confirm"))

    def test_an_error_in_the_merge_call_reverts_the_claim(self):
        def boom(*a):
            raise RuntimeError("boom")
        self.host.merge = boom
        self.assert_clean_stop(*self.run_merge("7", "--confirm"))

    def test_the_tree_is_locked_while_the_run_waits(self):
        seen = []
        self.host.on_claim = lambda: seen.append(sh(self.co, "git", "worktree", "list", "--porcelain"))
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)
        self.assertIn("locked", seen[0])
        self.assertEqual(self.worktrees(), 1)


class ClaimSurvivesUnknown(tm.Env):
    """A read that could not run after the claim push keeps the claim, on the fake host. Only a proven refusal reverts it (standing-merge-grant)."""

    def unknown_at_the_claim_wait(self, error):
        """The stamp check that reads the base after the claim push raises `error`: the claim is pushed, then the read after it is unknown.
        The check is a record check, which the per-lane merge keeps, so the fault holds on the old and the new code alike. -> (rc, out, the claim's sha)."""
        claimed = []
        self.host.on_claim = lambda: claimed.append(self.head())
        real = merge.node_stamp
        def check_raises(wt, cfgrel, mode, base):
            if claimed and mode == "check":
                raise error
            return real(wt, cfgrel, mode, base)
        with unittest.mock.patch.object(merge, "node_stamp", check_raises), tempfiles_in_run_folder():
            rc, out = self.run_merge("7", "--confirm")
        self.host.on_claim = None  # the rerun runs on its own terms, not on this read
        return rc, out, (claimed[0] if claimed else None)

    def merge_main_onto_feat(self):
        """main moves and the branch merges it, as a healed records page leaves the branch: the head is a merge commit on top of the claim. -> the head."""
        self.main_moves()
        o = self.other
        sh(o, "git", "checkout", "-q", "-B", "feat", "origin/feat"); sh(o, "git", "merge", "-q", "--no-edit", "main"); sh(o, "git", "push", "-q", "origin", "feat")
        return self.head()

    def test_an_unknown_base_check_after_the_claim_push_stops_unknown_and_keeps_the_claim(self):
        claimed = []
        self.host.on_claim = lambda: claimed.append(self.head())
        real = merge.node_stamp
        def check_unknown(wt, cfgrel, mode, base):
            if claimed and mode == "check":  # the base check prove() makes after the claim push
                return 0, "UNKNOWN: the stamp could not read origin/main"
            return real(wt, cfgrel, mode, base)
        with unittest.mock.patch.object(merge, "node_stamp", check_unknown), tempfiles_in_run_folder():  # stamp_stop writes its log to this run's folder
            rc, out = self.run_merge("7", "--confirm")
        assert_unknown_stop_keeps_the_claim(self, rc, out, claimed[0] if claimed else None)
        self.assertFalse(getattr(self.host, "merged", False), "the PUT was made")

    def test_an_undo_history_read_that_fails_after_the_claim_push_stops_unknown_and_keeps_the_claim(self):
        """Confirm runs no Retire check: CI's verdict is the gate. The history read that runs again after the claim push is the silent-undo check's."""
        claimed = []
        self.host.on_claim = lambda: claimed.append(self.head())
        real_undo = merge.undo_check
        def history_unreadable(*a, **k):
            if claimed:  # prove() reads the history again after the claim push
                raise merge.Unread("the history could not be read")
            return real_undo(*a, **k)
        with unittest.mock.patch.object(merge, "undo_check", history_unreadable):
            rc, out = self.run_merge("7", "--confirm")
        assert_unknown_stop_keeps_the_claim(self, rc, out, claimed[0] if claimed else None)
        self.assertIn("could not read the history", out, "the stop does not name the failed history read")
        self.assertFalse(getattr(self.host, "merged", False), "the PUT was made")

    def test_a_holds_base_read_that_fails_after_the_claim_push_stops_unknown_and_keeps_the_claim(self):
        import git_reads  # hooks/git_reads.py: the ancestry read holds_base makes goes through its _nowindow, the one seam every reader of it shares
        claimed = []
        self.host.on_claim = lambda: claimed.append(self.head())
        real_nowindow = git_reads._nowindow
        class ClaimReadFails(object):
            def run(self, args, **kwargs):
                if claimed and "merge-base" in args and args[-1] == claimed[0]:  # holds_base asks whether the claim holds the base tip: git cannot tell
                    return subprocess.CompletedProcess(args, 128, "", "fatal: simulated")
                return real_nowindow.run(args, **kwargs)
            def run_until_hang(self, args, hang=None, **kwargs):  # the ancestry read now runs through the hang stop: the same fault on its seam
                if claimed and "merge-base" in args and args[-1] == claimed[0]:
                    kwargs["stderr"].write(b"fatal: simulated")
                    return 128, "", False
                return real_nowindow.run_until_hang(args, hang, **kwargs)
        with unittest.mock.patch.object(git_reads, "_nowindow", ClaimReadFails()):
            rc, out = self.run_merge("7", "--confirm")
        assert_unknown_stop_keeps_the_claim(self, rc, out, claimed[0] if claimed else None)
        self.assertIn("cannot read whether", out, "the stop does not name the unreadable base read")
        self.assertFalse(getattr(self.host, "merged", False), "the PUT was made")

    def test_a_rerun_over_its_own_claim_resumes_and_claims_and_pushes_nothing(self):
        rc, out, claim = self.unknown_at_the_claim_wait(merge.NetStop("the read after the claim push failed"))
        self.assertEqual(rc, 1, out)  # precondition: the first run stopped and left its claim on feat
        self.assertIn("id: D-002", self.show("feat", "docs/decisions/second.md"), "the first run did not leave its claim on feat")
        before = len(self.host.waits)
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)
        self.assertIn("resumed", out)
        self.assertEqual(self.host.waits[before:], [], "the rerun waited under the lock on its own claim: a claim-only commit is a green head")
        self.assertEqual(self.claims("main"), 1, "the rerun claimed again")

    def test_a_rerun_over_a_merge_commit_on_its_claim_claims_nothing_and_pushes_nothing(self):
        rc, out, claim = self.unknown_at_the_claim_wait(merge.NetStop("the read after the claim push failed"))
        self.assertEqual(rc, 1, out)  # precondition: the first run stopped and left its claim on feat
        merged = self.merge_main_onto_feat()
        self.assertNotEqual(merged, claim, "the merge commit did not land on top of the claim")
        before = len(self.host.waits)
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)
        self.assertIn("nothing to claim", out, "the rerun did not say it claims nothing")
        self.assertEqual(self.host.waits[before:], [], "the rerun waited under the lock on its merge commit: it has no wait to make")
        self.assertEqual(self.claims("main"), 1, "the rerun claimed again")

    def test_an_unknown_read_of_a_rerun_over_a_merge_commit_stops_unknown_and_pushes_nothing(self):
        """Re-point of the unknown read in the rerun's wait (the wait is removed): the rerun's base check gives no answer, which is unknown."""
        rc, out, claim = self.unknown_at_the_claim_wait(merge.NetStop("the read after the claim push failed"))
        self.assertEqual(rc, 1, out)  # precondition: the first run stopped and left its claim on feat
        merged = self.merge_main_onto_feat()
        real = merge.node_stamp
        def check_unknown(wt, cfgrel, mode, base):
            if mode == "check":
                return 0, "UNKNOWN: the stamp could not read origin/main"
            return real(wt, cfgrel, mode, base)
        with unittest.mock.patch.object(merge, "node_stamp", check_unknown), tempfiles_in_run_folder():
            rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 1, out)
        self.assertRegex(out.lower(), r"unknown", "the stop does not say the result is unknown")
        self.assertRegex(out.lower(), r"re-?run|run again", "the stop does not say to rerun merge")
        self.assertEqual(self.head(), merged, "feat moved: the rerun pushed or reverted")
        self.assertFalse(getattr(self.host, "merged", False), "the PUT was made")
        self.assertFalse(self.lock_ref(), "the merge lock was left on origin")

    def test_a_red_check_on_a_rerun_over_a_merge_commit_names_the_claim_as_staying_under_it(self):
        rc, out, claim = self.unknown_at_the_claim_wait(merge.NetStop("the read after the claim push failed"))
        self.assertEqual(rc, 1, out)  # precondition: the first run stopped and left its claim on feat
        merged = self.merge_main_onto_feat()
        self.host.state = "red: checks: fail"  # the one read of the head's checks (head_state), red
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 1, out)
        self.assertIn("checks: fail", out, "the stop does not print the red check")
        self.assertIn("nothing was claimed or pushed", out, "the red head was not refused before the claim")  # per-lane: the refusal comes before the
        # claim's "stays on" line, so that sentence is not printed on this path (reported as a lost sentence)
        self.assertNotIn("reverted", out, "a revert of the head was made: the head is a merge commit, not the claim")
        self.assertEqual(self.head(), merged, "feat moved: the red rerun pushed or reverted")
        sh(self.co, "git", "fetch", "-q", "origin")
        self.assertIn(claim, sh(self.co, "git", "rev-list", "origin/feat").split(), "the first run's claim is no longer on feat")
        self.assertFalse(getattr(self.host, "merged", False), "the PUT was made")

    def test_a_base_proof_read_that_cannot_run_after_the_claim_push_stops_unknown_and_keeps_the_claim(self):
        # main moved in the wait, so the green run needs the small-move proof, and that proof's first read (rev-parse of origin/main) cannot run.
        claimed = []
        def main_moves_during_the_wait():
            claimed.append(self.head())
            self.main_moves()
        self.host.on_claim = main_moves_during_the_wait
        real_git = merge.git
        def base_unreadable(cwd, *a, input=None):
            if claimed and a == ("rev-parse", "origin/main"):
                return 128, "fatal: ambiguous argument 'origin/main': unknown revision"
            return real_git(cwd, *a, input=input)
        with unittest.mock.patch.object(merge, "git", base_unreadable), tempfiles_in_run_folder():
            rc, out = self.run_merge("7", "--confirm")
        assert_unknown_stop_keeps_the_claim(self, rc, out, claimed[0] if claimed else None)
        self.assertFalse(getattr(self.host, "merged", False), "the PUT was made")

    def test_a_base_config_listing_that_cannot_run_after_the_claim_push_stops_unknown_and_keeps_the_claim(self):
        claimed = []
        self.host.on_claim = lambda: claimed.append(self.head())
        real_git = merge.git
        def listing_unreadable(cwd, *a, input=None):
            if claimed and a[:3] == ("ls-tree", "--name-only", "origin/main"):
                return 128, "fatal: not a tree object"
            return real_git(cwd, *a, input=input)
        with unittest.mock.patch.object(merge, "git", listing_unreadable):
            rc, out = self.run_merge("7", "--confirm")
        assert_unknown_stop_keeps_the_claim(self, rc, out, claimed[0] if claimed else None)
        self.assertFalse(getattr(self.host, "merged", False), "the PUT was made")

    def test_a_base_config_read_that_cannot_run_after_the_claim_push_stops_unknown_and_keeps_the_claim(self):
        claimed = []
        self.host.on_claim = lambda: claimed.append(self.head())
        real_git = merge.git
        def config_unreadable(cwd, *a, input=None):
            if claimed and a == ("show", "origin/main:.github/stamp.json"):
                return 128, "fatal: path '.github/stamp.json' does not exist"
            return real_git(cwd, *a, input=input)
        with unittest.mock.patch.object(merge, "git", config_unreadable):
            rc, out = self.run_merge("7", "--confirm")
        assert_unknown_stop_keeps_the_claim(self, rc, out, claimed[0] if claimed else None)
        self.assertFalse(getattr(self.host, "merged", False), "the PUT was made")

    def test_a_records_merge_that_fails_without_a_conflict_after_the_claim_push_stops_unknown_and_keeps_the_claim(self):
        claimed = []
        self.host.on_claim = lambda: claimed.append(self.head())
        real_git = merge.git
        def merge_fails_without_a_conflict(cwd, *a, input=None):
            if claimed and "--no-commit" in a:  # the records proof's merge: it fails, and leaves no unmerged file
                return 1, "fatal: unable to write new index file"
            return real_git(cwd, *a, input=input)
        with unittest.mock.patch.object(merge, "git", merge_fails_without_a_conflict):
            rc, out = self.run_merge("7", "--confirm")
        assert_unknown_stop_keeps_the_claim(self, rc, out, claimed[0] if claimed else None)
        self.assertFalse(getattr(self.host, "merged", False), "the PUT was made")

    def test_a_worktree_gone_at_the_base_proof_after_the_claim_push_stops_unknown_and_keeps_the_claim(self):
        claimed = []
        def tree_swept():
            claimed.append(self.head())
            for line in sh(self.co, "git", "worktree", "list", "--porcelain").splitlines():
                path = line[len("worktree "):] if line.startswith("worktree ") else ""
                if path and os.path.realpath(path) != os.path.realpath(self.co):
                    shutil.rmtree(path)  # swept or cleaned: the merge tool's tree is gone before the base proof
        self.host.on_claim = tree_swept
        rc, out = self.run_merge("7", "--confirm")
        assert_unknown_stop_keeps_the_claim(self, rc, out, claimed[0] if claimed else None)
        self.assertFalse(getattr(self.host, "merged", False), "the PUT was made")

    def test_an_os_error_from_the_merge_call_after_the_claim_push_stops_unknown_and_says_it_may_have_landed(self):
        claimed = []
        self.host.on_claim = lambda: claimed.append(self.head())
        def merge_fails(*a):
            raise OSError(5, "Input/output error")
        self.host.merge = merge_fails
        rc, out = self.run_merge("7", "--confirm")
        assert_unknown_stop_keeps_the_claim(self, rc, out, claimed[0] if claimed else None)
        self.assertIn("may have landed", out, "the stop does not say the merge may have landed")

    def test_a_timeout_from_the_merge_call_after_the_claim_push_stops_unknown_and_says_it_may_have_landed(self):
        claimed = []
        self.host.on_claim = lambda: claimed.append(self.head())
        def merge_times_out(*a):
            raise subprocess.TimeoutExpired(["gh", "api"], 30)
        self.host.merge = merge_times_out
        rc, out = self.run_merge("7", "--confirm")
        assert_unknown_stop_keeps_the_claim(self, rc, out, claimed[0] if claimed else None)
        self.assertIn("may have landed", out, "the stop does not say the merge may have landed")


class RerunAfterRevert(tm.Env):
    def test_second_run_claims_the_same_number_again_and_merges(self):
        # Banchi #595, DEBT81: a refusal after the claim reverts it; the rerun, once the merge goes through, must claim again.
        self.host.refuse = "the merge was refused after the claim push"  # per-lane: no check is read after the claim, so the refusal is the revert
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 1, out)
        self.assertIn("reverted", out)
        self.assertEqual(self.show("feat", "docs/decisions/second.md"), record("pending", "second").strip())
        self.host.refuse = None
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)
        self.assertNotIn("resumed", self.run_texts[0], "the rerun's claim run resumed a claim instead of claiming the number again")  # the merge run resumes its own claim
        self.assertIn("Record-claim: D-002 pushed", out)  # the same number, no branch reset
        self.assertIn("id: D-002", self.show("main", "docs/decisions/second.md"))
        # the claim, its revert, and the claim again: three commits on top of the feature commit
        subjects = sh(self.co, "git", "log", "--first-parent", "--format=%s", "origin/main^2").splitlines()  # feat is deleted after the merge.splitlines()
        self.assertEqual(subjects[:4], ["Claim record numbers", 'Revert "Claim record numbers"', "Claim record numbers", "feat: second"], subjects)
        self.assertEqual(sh(self.co, "git", "log", "--first-parent", "--format=%s", "origin/main").splitlines()[0], "merge #7")
        self.assertFalse(self.lock_ref())
        self.assertEqual(self.worktrees(), 1)


class Stopped(tm.Env):
    def test_stopped_run_resumes_after_its_dead_holder_lock_is_taken_over(self):  # c189: its live lock used to refuse with "Run: merge --unlock"
        child = subprocess.run([sys.executable, tm.__file__, "--child", self.co], capture_output=True, text=True)
        self.assertEqual(child.returncode, 9, child.stderr)
        self.assertEqual(self.claims("feat"), 1)
        self.assertTrue(self.lock_ref())  # the run died holding the lock
        rc, out = self.run_merge("7", "--confirm")  # the lock is unexpired, its pid is dead, this host
        self.assertEqual(rc, 0, out)
        self.assertIn("took over", out)
        self.assertIn("resumed", out)
        self.assertEqual(self.claims(), 1)  # no second claim
        self.assertIn("id: D-002", self.show("main", "docs/decisions/second.md"))
        self.assertFalse(self.lock_ref())

    def test_an_unreadable_base_is_never_a_resume(self):
        # stamp --check prints UNKNOWN and exits 0 off Actions. The tool must read that as failure.
        info = self.host.pr(7)
        tmp, wt = merge.open_worktree(self.co, info, "main")
        try:
            cfg = ".github/stamp.json"
            trailer = merge.do_claim(wt, cfg, "origin/main")
            merge.commit_claim(wt, trailer)
            self.assertEqual(merge.own_claim(wt, cfg, "origin/main"), "D-002")
            self.assertIsNone(merge.own_claim(wt, cfg, "origin/no-such-ref"))
        finally:
            merge.drop_worktree(self.co, tmp, wt)


class ClaimOnlyVerdict(tm.Env):
    """claim_only's verdict on a claim commit. A claim that also edits a file beside its record is not claim-only, and a frontmatter claim alone is."""

    def commit_files(self, files, message):
        for rel, text in files.items():
            put(os.path.join(self.co, rel), text)
        sh(self.co, "git", "add", "-A"); sh(self.co, "git", "commit", "-q", "-m", message)
        return sh(self.co, "git", "rev-parse", "HEAD")

    def claim_range(self, before, after, claim_id):
        """A branch on origin's main: a pending commit (`before`, path -> text), then a claim commit (`after`) with a Record-claim trailer
        naming `claim_id`. -> (linted, live)."""
        sh(self.co, "git", "checkout", "-q", "-B", "claim-under-test", "origin/main")
        linted = self.commit_files(before, "pending record")
        live = self.commit_files(after, f"Claim the number\n\nRecord-claim: {claim_id}")
        return linted, live

    def assert_claim_range(self, linted, live, files):
        """Scope before subject: the live commit is one commit on `linted`, it carries a Record-claim trailer, and it changes exactly `files`."""
        self.assertEqual(sh(self.co, "git", "rev-parse", live + "^"), linted, "the claim commit is not one commit on the pending commit")
        self.assertTrue(merge.head_claim(self.co, live), "the claim commit has no Record-claim trailer")
        changed = sh(self.co, "git", "diff-tree", "--no-commit-id", "--name-only", "-r", live).split()
        self.assertEqual(sorted(changed), sorted(files), "the claim commit changes other files than the fixture names")

    def verdict(self, linted, live):
        """claim_only's answer on the range: True, False, or the Stop it raised. Any other exception fails here by name, so the red is an assert."""
        try:
            return merge.claim_only(self.co, merge.DEFAULT_CONFIG, "main", linted, live)
        except merge.Stop as e:
            return e
        except Exception as e:
            self.fail(f"claim_only raised {type(e).__name__}: {e} on the claim range {linted[:9]}..{live[:9]}")

    def test_claim_that_also_edits_another_file_is_not_claim_only(self):
        linted, live = self.claim_range({"docs/decisions/second.md": record("pending", "second"), "docs/guide.md": "See second for the record.\n"},
                                        {"docs/decisions/second.md": record("D-002", "second"), "docs/guide.md": "See D-002 for the record.\n"}, "D-002")
        self.assert_claim_range(linted, live, ["docs/decisions/second.md", "docs/guide.md"])
        got = self.verdict(linted, live)
        self.assertIs(got, False, f"a claim commit that also edits docs/guide.md is not claim-only, got {got!r}")

    def test_frontmatter_claim_stays_claim_only(self):
        """Control: the frontmatter kind in build_repos's origin/main, with no config change, reads a claim as claim-only."""
        linted, live = self.claim_range({"docs/decisions/second.md": record("pending", "second")},
                                        {"docs/decisions/second.md": record("D-002", "second")}, "D-002")
        self.assert_claim_range(linted, live, ["docs/decisions/second.md"])
        got = self.verdict(linted, live)
        self.assertIs(got, True, f"a frontmatter claim must stay claim-only, got {got!r}")


class ResumedClaimConfirm(tm.Env):
    """`merge N --confirm` on a head that holds a resumed claim. head_under_claims (merge.py :2573) names the commit under the claim when
    claim_only reads that claim as claim-only, and the head itself when it does not (:2586). The lane head it returns is what the confirm's
    cited run and undo check read (merge.py :6575). These pins read that path on today's code, through the real confirm."""

    def watch_lane_heads(self):
        """Each head_under_claims call of the run as (sha given, sha returned). The real function runs."""
        real = merge.head_under_claims
        seen = []

        def watched(wt, cfgrel, base, sha):
            got = real(wt, cfgrel, base, sha)
            seen.append((sha, got))
            return got
        patch = unittest.mock.patch.object(merge, "head_under_claims", watched)
        patch.start()
        self.addCleanup(patch.stop)
        return seen

    def resumed_claim(self, files, claim_id):
        """A claim commit on origin's feat: a Record-claim trailer over the feat head, with `files` (path -> text) in it. -> (below, head):
        the commit under the claim and the new head."""
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", "feat", "origin/feat")
        below = sh(o, "git", "rev-parse", "HEAD")
        for rel, text in files.items():
            put(os.path.join(o, rel), text)
        sh(o, "git", "add", "-A"); sh(o, "git", "commit", "-q", "-m", "Claim record numbers", "-m", f"Record-claim: {claim_id}")
        sh(o, "git", "push", "-q", "origin", "feat")
        return below, self.head("feat")

    def test_resumed_claim_that_is_not_claim_only_names_its_own_head_as_the_lane_head(self):
        seen = self.watch_lane_heads()
        below, head = self.resumed_claim({"docs/decisions/second.md": record("D-002", "second"),
                                          "docs/guide.md": "See D-002 for the second record.\n"}, "D-002")
        rc, out = self.run_merge("7", "--confirm")
        lanes = [got for sha, got in seen if sha == head]
        self.assertEqual(lanes, [head], f"head_under_claims did not name the head as the lane head: {lanes}; {out[-300:]}")
        self.assertEqual(rc, 0, out)
        self.assertIn("#7 merged", out, "the confirm did not merge on the head's own green run")
        self.assertNotIn("Traceback", out)

    def test_control_resumed_claim_that_is_claim_only_names_the_commit_under_it_as_the_lane_head(self):
        seen = self.watch_lane_heads()
        below, head = self.resumed_claim({"docs/decisions/second.md": record("D-002", "second")}, "D-002")
        rc, out = self.run_merge("7", "--confirm")
        lanes = [got for sha, got in seen if sha == head]
        self.assertEqual(lanes, [below], f"head_under_claims did not name the commit under the claim: {lanes}; {out[-300:]}")
        self.assertEqual(rc, 0, out)
        self.assertNotIn("Traceback", out)


class ClaimSkipped(tm.Env):
    """A base with no stamp kinds: the claim and the numbering check are skipped, and stamp.mjs never runs."""
    def setUp(self):
        super().setUp()
        self.mark = stamp_marker(self)

    def base_config(self, cfg):
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", "main", "origin/main")
        put(os.path.join(o, ".github/stamp.json"), json.dumps(cfg))
        sh(o, "git", "commit", "-qam", "config without kinds"); sh(o, "git", "push", "-q", "origin", "main")
        sh(self.co, "git", "pull", "-q", "--ff-only")
        head_takes_base(self)

    def check_skipped(self, cfg):
        self.base_config(cfg)
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)
        self.assertFalse(os.path.exists(self.mark), "stamp.mjs ran")
        self.assertEqual(self.claims(), 0)
        self.assertIn("id: pending", self.show("main", "docs/decisions/second.md"))

    def test_empty_kinds_skips_the_claim_and_stamp(self):
        self.check_skipped(dict(CONFIG, kinds=[]))

    def test_no_kinds_key_skips_the_claim_and_stamp(self):
        self.check_skipped({k: v for k, v in CONFIG.items() if k != "kinds"})


class ClaimFromBase(tm.Env):
    """The claim reads the config from the base branch, not the pull request's tree (ios-adblock #28)."""
    def test_a_pr_tree_without_the_config_claims_from_the_base(self):
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", "feat", "origin/feat")
        sh(o, "git", "rm", "-q", ".github/stamp.json")
        sh(o, "git", "commit", "-qm", "feat predates the config")
        sh(o, "git", "push", "-q", "origin", "feat")
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)
        self.assertNotIn("Traceback", out)
        self.assertEqual(self.claims(), 1)
        self.assertIn("id: D-002", self.show("main", "docs/decisions/second.md"))


class StampFailure(tm.Env):  # glossary-ok: the stamp tool in actions/stamp, a name moved unchanged, not a Verified line
    """stamp.mjs fails for any reason: merge prints one line with the reason and a remedy, never a stack trace."""
    def stamp_fails(self, program, reason):
        before = self.head()
        with unittest.mock.patch.object(merge, "STAMP", program):
            rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 1, out)
        stamp_lines = [l for l in out.splitlines() if "claim was refused" in l]  # the stamp line alone
        self.assertEqual(len(stamp_lines), 1, out)
        self.assertIn(reason, stamp_lines[0])
        self.assertNotIn("    at ", out)
        self.assertNotIn("Traceback", out)
        self.assertEqual(self.head(), before)  # nothing was pushed

    def test_a_stamp_that_throws_prints_one_line_and_no_stack(self):
        program = os.path.join(self.t, "throws.mjs")
        put(program, 'throw new Error("boom: fake stamp failure");\n')
        self.stamp_fails(program, "boom")

    def test_a_missing_stamp_program_prints_one_line_and_no_stack(self):
        self.stamp_fails(os.path.join(self.t, "no-such-stamp.mjs"), "Cannot find module")


class StampEnv(unittest.TestCase):
    def test_the_stamp_child_never_sees_the_runners_ref(self):
        # On a push to main the runner sets GITHUB_REF=refs/heads/main. stamp would read it as the worktree's branch.
        seen = {}
        def fake(args, cwd=None, input=None, env=None, stdout_only=False, **_):  # canned: a stamp call's reply is "" either way
            seen.update(env or {"__none__": "1"})
            return 0, ""
        with unittest.mock.patch.dict(os.environ, {"GITHUB_REF": "refs/heads/main", "GITHUB_BASE_REF": "main"}), \
             unittest.mock.patch.object(merge, "sh", fake):
            merge.node_stamp("/wt", ".github/stamp.json", "check", "origin/main")
        self.assertNotIn("__none__", seen)
        self.assertNotIn("GITHUB_REF", seen)
        self.assertNotIn("GITHUB_BASE_REF", seen)


class ClaimStderr(unittest.TestCase):
    """stamp.mjs --claim prints Record-claim: on stdout, but its regenerate step
    (npm) can write warn/notice lines on stderr. sh() concatenates stdout+stderr, so those land
    after the trailer. do_claim must find the trailer, not assume it is the last line."""
    def fake_sh(self, stdout, stderr=""):
        # sh() joins the two streams on exit 0 unless the caller asks stdout_only, which gives stdout alone. The fake does the same.
        def fake(args, cwd=None, input=None, env=None, stdout_only=False):
            return (0, stdout.strip()) if stdout_only else (0, (stdout + stderr).strip())
        return fake

    def test_a_trailer_followed_by_npm_noise_on_stderr_is_still_read(self):
        out = "Record-claim: D-701\n"
        noise = "npm warn deprecated inflight@1.0.6: this module is not supported\nnpm notice new version of npm available"
        with unittest.mock.patch.object(merge, "sh", self.fake_sh(out, noise)):
            trailer = merge.do_claim("/wt", ".github/stamp.json", "origin/main")
        self.assertEqual(trailer, "Record-claim: D-701")

    def test_nothing_to_claim_is_still_none(self):
        with unittest.mock.patch.object(merge, "sh", self.fake_sh("nothing pending.\n")):
            trailer = merge.do_claim("/wt", ".github/stamp.json", "origin/main")
        self.assertIsNone(trailer)


class Identity(tm.Env):
    def test_a_commit_with_no_identity_is_refused_in_the_fixture_env(self):
        # CI has no machine identity, and git's auto-detect of one fails there. The fixture env must refuse the same commit, or a fixture
        # that commits with no identity passes here and fails on CI. The control commits with the env identity and must go through.
        repo = os.path.join(self.t, "no-identity")
        sh(self.t, "git", "init", "-q", repo)
        commit = "git commit -q --allow-empty -m x".split()
        control = subprocess.run(commit, cwd=repo, capture_output=True, text=True)
        self.assertEqual(control.returncode, 0, "control: a commit with the fixture's identity did not go through: %s" % control.stderr)
        bare_env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_AUTHOR_", "GIT_COMMITTER_"))}
        r = subprocess.run(commit, cwd=repo, env=bare_env, capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0, "a commit with no identity went through in the fixture env")
        self.assertIn("auto-detection is disabled", r.stderr, "the commit with no identity failed for another cause: %s" % r.stderr)

    def test_claim_commit_falls_back_when_only_the_email_is_set(self):
        info = self.host.pr(7)
        tmp, wt = merge.open_worktree(self.co, info, "main")
        try:
            sh(wt, "git", "config", "user.email", "x@x"); sh(wt, "git", "config", "user.useConfigOnly", "true")
            trailer = merge.do_claim(wt, ".github/stamp.json", "origin/main")
            with unittest.mock.patch.dict(os.environ):
                for k in ("GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_COMMITTER_NAME", "GIT_COMMITTER_EMAIL"):
                    os.environ.pop(k)
                merge.commit_claim(wt, trailer)
            self.assertEqual(sh(wt, "git", "log", "-1", "--format=%an"), "merge")
        finally:
            merge.drop_worktree(self.co, tmp, wt)


class TwoStepConfirm(tm.RecordsEnv):
    """Two-step confirm. A claim is a commit on the pull request head, and the claim head's own checks must run before it merges. So a confirm
    that must push its claim commit pushes it and stops: no merge call, no wait, and one stop line that says the claim is pushed and to confirm
    again. The next confirm, on the claim head, merges it. A confirm that needs no claim merges in one run. Each case names its cause in its first assert."""

    def test_the_first_confirm_calls_no_merge_put(self):
        asked = []
        real_merge = self.host.merge
        def spy(n, method, sha):
            asked.append(sha)
            return real_merge(n, method, sha)
        self.host.merge = spy
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(asked, [], "the first confirm called the merge PUT, so it did not stop at the claim: %s" % out)

    def test_the_first_confirm_stops_with_a_line_that_says_the_claim_is_pushed(self):
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(rc, 0, out)
        self.assertTrue(claim_pushed_line(out), "no stop line says the claim is pushed and to confirm again: %s" % out)

    def test_the_first_confirm_leaves_its_claim_commit_on_the_lane_head(self):
        before = self.head("feat")
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertFalse(getattr(self.host, "merged", False), "the first confirm merged, so the lane head is gone: %s" % out)  # scope first
        claim = self.head("feat")
        self.assertNotEqual(claim, before, "the first confirm pushed no claim commit: %s" % out)
        sh(self.co, "git", "fetch", "-q", "origin")
        self.assertEqual(sh(self.co, "git", "log", "-1", "--format=%s", claim), "Claim record numbers", "the lane head is not the claim commit")

    def test_a_confirm_that_needs_no_claim_merges_in_one_run(self):
        self.leave_no_pending_record()
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(rc, 0, out)
        self.assertTrue(getattr(self.host, "merged", False), "a confirm with nothing to claim did not merge in one run: %s" % out)

    def test_the_second_confirm_merges_the_claim_head(self):
        relayed = self.head("feat")
        self.claim_head()  # the claim commit the first confirm pushes, on the relayed head
        rc, out = self.run_merge_once("7", "--confirm", "--head", relayed)
        self.assertEqual(rc, 0, out)
        self.assertTrue(getattr(self.host, "merged", False), "the second confirm did not merge the claim head: %s" % out)

    def test_the_second_confirm_on_a_pending_claim_head_refuses_before_any_push(self):
        relayed = self.head("feat")
        self.claim_head()
        self.host.state = "pending: checks: running"  # the claim head's required check has not reported
        self.host.checks = (None, "a required check is pending")
        before = self.refs()
        rc, out = self.run_merge_once("7", "--confirm", "--head", relayed)
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.refs(), before, "a push landed on a claim head whose check is pending")
        self.assertFalse(getattr(self.host, "merged", False), out)

    def test_the_second_confirm_on_a_red_claim_head_refuses(self):
        relayed = self.head("feat")
        self.claim_head()
        self.host.state = "red: checks: fail"  # the claim head's required check is red
        self.host.checks = (False, "a check is red: checks: fail")
        before = self.refs()
        rc, out = self.run_merge_once("7", "--confirm", "--head", relayed)
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.refs(), before, "a push landed on a claim head whose check is red")
        self.assertFalse(getattr(self.host, "merged", False), out)

    def test_the_relayed_yes_binds_across_the_claim_commit(self):
        relayed = self.head("feat")
        rc, out = self.run_merge_once("7", "--confirm", "--head", relayed)
        self.assertFalse(getattr(self.host, "merged", False), "the first confirm merged instead of stopping at the claim: %s" % out)
        self.assertTrue(claim_pushed_line(out), "no stop line after the claim push: %s" % out)
        rc, out = self.run_merge_once("7", "--confirm", "--head", relayed)  # the relayed head is the parent of the claim commit
        self.assertEqual(rc, 0, out)
        self.assertTrue(getattr(self.host, "merged", False), "the relayed yes did not carry over the claim commit: %s" % out)

    def test_a_rival_commit_on_the_claim_head_refuses_the_relayed_yes(self):
        relayed = self.head("feat")
        self.claim_head()  # the claim commit on the relayed head
        self.competitor_push()  # a rival commit lands on top of the claim: the relayed head is no longer the parent of the live head
        rc, out = self.run_merge_once("7", "--confirm", "--head", relayed)
        self.assertEqual(rc, 1, out)
        self.assertIn("moved", out, "the refusal does not say the head moved: %s" % out)
        self.assertFalse(getattr(self.host, "merged", False), out)

    def test_a_relayed_yes_survives_a_page_only_rebuild_commit_on_the_claim_head(self):
        relayed = self.head("feat")
        self.claim_head()  # the claim commit the first confirm pushes, on the relayed head
        self.on("feat", {merge.RECORDS_PAGE: tm.page()}, "Rebuild the records page")  # the resumed page commit: the records page alone, no trailer
        rc, out = self.run_merge_once("7", "--confirm", "--head", relayed)
        self.assertNotIn("so that yes does not cover it", out, "the relayed yes was refused for a page-only rebuild commit: %s" % out)  # scope first: not refused as moved
        self.assertEqual(rc, 0, out)
        self.assertTrue(getattr(self.host, "merged", False), "the relayed yes did not carry over the page-only rebuild commit: %s" % out)

    def test_a_relayed_yes_survives_a_catalog_rebuild_commit_on_the_claim_head(self):
        # The catalog part (mods/, which the guard does not read) is on the relayed head, so the catalog page the generator writes lists it.
        self.use_fake_records()
        self.on("feat", {"mods/guard.txt": "guard\n"}, "a catalog part for the head")
        relayed = self.head("feat")
        self.claim_head()  # the claim commit the first confirm pushes, on the relayed head
        self.on("feat", {"docs/catalog.md": "catalog\n- mods/guard.txt\n", merge.RECORDS_PAGE: tm.page()}, "Rebuild the records page")  # the ready pass's catalog and records pages
        rc, out = self.run_merge_once("7", "--confirm", "--head", relayed)
        self.assertNotIn("so that yes does not cover it", out, "the relayed yes was refused for a catalog rebuild commit: %s" % out)
        self.assertEqual(rc, 0, out)
        self.assertTrue(getattr(self.host, "merged", False), "the relayed yes did not carry over the catalog rebuild commit: %s" % out)

    def test_a_relayed_yes_does_not_survive_a_hand_written_catalog_commit_under_the_page_subject(self):
        self.use_fake_records()
        self.on("feat", {"mods/guard.txt": "guard\n"}, "a catalog part for the head")
        relayed = self.head("feat")
        self.claim_head()  # the claim commit on the relayed head
        self.on("feat", {"docs/catalog.md": "hand edit\n"}, merge.PAGE_SUBJECT)  # a catalog the generator did not write, under the page subject
        rc, out = self.run_merge_once("7", "--confirm", "--head", relayed)
        self.assertIn("so that yes does not cover it", out, "the relayed yes was carried over a hand-written catalog commit: %s" % out)
        self.assertEqual(rc, 1, out)
        self.assertFalse(getattr(self.host, "merged", False), out)

    def test_a_relayed_yes_does_not_survive_a_hand_written_concept_commit_under_the_page_subject(self):
        relayed = self.head("feat")
        self.claim_head()  # the claim commit on the relayed head
        self.on("feat", {CONCEPT_PAGE: concept_page_text(purpose="Purpose: a hand edit.\n")}, merge.PAGE_SUBJECT)  # a concept page with hand prose, under the page subject
        rc, out = self.run_merge_once("7", "--confirm", "--head", relayed)
        self.assertIn("so that yes does not cover it", out, "the relayed yes was carried over a hand-written concept commit: %s" % out)
        self.assertEqual(rc, 1, out)
        self.assertFalse(getattr(self.host, "merged", False), out)

    def test_a_relayed_yes_survives_a_concept_rebuild_commit_on_the_claim_head(self):  # control: green on the old code
        concept_store(self, "first")
        stale = self.concept_commit(self.head("feat"), page=concept_page_text(), message="Add the merge pilot concept")  # the page as the generator wrote it from the first store
        sh(self.co, "git", "push", "-q", "origin", f"{stale}:refs/heads/feat")
        relayed = stale
        concept_store(self, "second")  # the store moves on, so the block the generator writes from it changes
        tool = self.concept_commit(stale)
        sh(self.co, "git", "push", "-q", "origin", f"{tool}:refs/heads/feat")
        self.claim_head()  # the claim commit above the tool's concept rebuild
        rc, out = self.run_merge_once("7", "--confirm", "--head", relayed)
        self.assertNotIn("so that yes does not cover it", out, "the relayed yes was refused for a concept rebuild commit: %s" % out)
        self.assertEqual(rc, 0, out)
        self.assertTrue(getattr(self.host, "merged", False), "the relayed yes did not carry over the concept rebuild commit: %s" % out)

    def test_a_relayed_yes_carries_a_hand_edited_records_page_as_main_does(self):  # control: green on the old code
        relayed = self.head("feat")
        self.claim_head()  # the claim commit on the relayed head
        self.on("feat", {merge.RECORDS_PAGE: "hand edit\n"}, merge.PAGE_SUBJECT)  # a records page the generator did not write, under the page subject: origin/main's page_only carries it
        live = self.head("feat")
        self.assertTrue(merge.relayed_head_holds(self.co, "feat", relayed, live, "main"), "the relayed walk does not carry a hand-edited records page as origin/main does")

    def test_a_commit_with_the_page_subject_but_another_file_still_refuses_the_relayed_yes(self):  # control: green on the old code
        relayed = self.head("feat")
        self.claim_head()
        self.on("feat", {"rival.txt": "someone else pushed\n"}, "Rebuild the records page")  # the subject alone does not make a page commit
        rc, out = self.run_merge_once("7", "--confirm", "--head", relayed)
        self.assertEqual(rc, 1, out)
        self.assertIn("so that yes does not cover it", out, "the refusal does not say the relayed yes is not covered: %s" % out)
        self.assertFalse(getattr(self.host, "merged", False), out)


class ClaimCollision(tm.RecordsEnv):
    """Two lanes claim the same record number between their confirms (per-lane merge, the coordinator's pick of Nov 12 2026). Lane B's first
    confirm pushes its claim D-002 and stops. Lane A then merges, and main holds D-002. Lane B's second confirm finds its own claim taken on main:
    it reverts that claim while its branch still holds it, says so, and stops. Its next confirm claims a fresh number and merges. Lane A's merge
    is a push of its record to main from the second clone, as a landed merge leaves it. Each case names its cause in its first assert."""

    def setUp(self):
        super().setUp()
        self.use_fake_records()

    def lane_b_pushes_its_claim(self):
        """Lane B's first confirm: it pushes its claim commit and stops. -> the sha of that claim head."""
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(rc, 0, out)
        self.assertTrue(claim_pushed_line(out), "lane B's first confirm did not stop at its pushed claim: %s" % out)
        return self.head("feat")

    def lane_a_merges(self):
        """Lane A's merge lands on main: its record holds D-002 and carries the claim trailer."""
        self.on("main", {"docs/decisions/lane-a.md": record("D-002", "lane-a")}, "Claim record numbers\n\nRecord-claim: D-002")

    def test_a_second_confirm_whose_claim_main_holds_reverts_it_and_stops(self):
        claim = self.lane_b_pushes_its_claim()
        self.lane_a_merges()
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(rc, 1, out)  # scope first: the confirm stops
        self.assertFalse(getattr(self.host, "merged", False), "lane B merged on a claim main already holds: %s" % out)
        self.assertNotEqual(self.head("feat"), claim, "lane B kept the claim D-002 that main holds: %s" % out)
        self.assertEqual(self.log1("%s", "origin/feat"), 'Revert "Claim record numbers"', "feat's head is not the revert of the claim: %s" % out)
        self.assertRegex(out, r"[Rr]evert", "the stop does not name the revert: %s" % out)
        self.assertRegex(out, r"--confirm", "the stop does not name the next confirm: %s" % out)

    def test_the_lane_whose_claim_collided_claims_a_fresh_number_and_merges(self):
        self.lane_b_pushes_its_claim()
        self.lane_a_merges()
        self.run_merge_once("7", "--confirm")  # the revert stop
        rc, out = self.run_merge("7", "--confirm")  # the next confirm claims, pushes, and merges on its second step
        self.assertEqual(rc, 0, "the confirm after the revert did not merge: %s" % out)
        self.assertTrue(getattr(self.host, "merged", False), "the confirm after the revert did not merge: %s" % out)
        self.assertEqual(self.log1("%(trailers:key=Record-claim,valueonly)", "origin/main^2").strip(), "D-003",
                         "the merged claim is not the fresh number D-003: %s" % out)

    def test_a_second_confirm_whose_claim_main_does_not_hold_still_merges(self):  # control: green on the old code
        self.lane_b_pushes_its_claim()
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(rc, 0, out)
        self.assertTrue(getattr(self.host, "merged", False), "a claim main does not hold did not merge on its second confirm: %s" % out)
        self.assertEqual(self.log1("%(trailers:key=Record-claim,valueonly)", "origin/main^2").strip(), "D-002")


SECTION_HEAD_TAKEN = "tests/guard/s43880-agent-tree-scratch.py"  # the head adds a second file with section 43880
SECTION_RENAMED_TO = "tests/guard/s43880-hook-timeout-renamed.py"  # the rename of SECTION_ON_MAIN: the same number, another name


def section_crlf(number):
    """section_text with CRLF line ends, as bytes: what a Windows editor saves, and what git keeps when core.autocrlf is false."""
    return section_text(number).replace("\n", "\r\n").encode("utf-8")


class ClaimSectionNumber(tm.RecordsEnv):
    """A guard test section file carries its number in its name and in its header. The claim numbers only pending records (the --claim pass of
    actions/stamp/stamp.mjs), and this repo's stamp config lists no kinds, so no claim touches a section file. The duplicate check reads the
    head's own tree. A head cut before main took a number passes it, and the merge tool merges a head that merges cleanly with the tip of
    main (decision merge-needs-current-base). So two heads that each take 43880 can both merge. Each case names its cause in its first assert."""

    def setUp(self):
        super().setUp()
        self.kinds_off()  # this repo's stamp config lists no kinds: the claim has nothing to number

    def no_newline_translation(self):
        """Each clone keeps the line ends a case writes: core.autocrlf false, so the runner's own git config turns no CRLF into LF."""
        for repo in (self.co, self.other):
            sh(repo, "git", "config", "core.autocrlf", "false")

    def cut_head_and_land_main(self, head_file, head_number, text=section_text, main_text=section_text):
        """The head adds head_file, then main lands SECTION_ON_MAIN from the second clone, as another head's merge does after this one was cut.
        `text` and `main_text` are the file texts of the head's section file and main's, each a function of the number: section_text, or section_crlf.
        Scope first: main holds its file, the head holds its own and not main's. -> the refs before the run."""
        self.on("feat", {head_file: text(head_number)}, "guard section for the head")
        self.main_moves({SECTION_ON_MAIN: main_text(43880)})
        self.assertIn(SECTION_ON_MAIN, self.tree_names("origin/main"), "fixture: main does not hold section 43880")
        self.assertIn(head_file, self.tree_names("origin/feat"), "fixture: the head does not add its own section file")
        self.assertNotIn(SECTION_ON_MAIN, self.tree_names("origin/feat"), "fixture: the head already holds main's section file")
        return self.refs()

    def test_a_head_adding_a_section_number_main_holds_is_refused_before_the_merge(self):
        refs_before = self.cut_head_and_land_main(SECTION_HEAD_TAKEN, 43880)
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(rc, 1, "a head that adds section 43880 merged after main took section 43880: %s" % out)
        self.assertFalse(getattr(self.host, "merged", False), "the head merged over main's section 43880: %s" % out)
        self.assertIn("43880", out, "the refusal does not name section 43880: %s" % out)
        self.assertIn(SECTION_ON_MAIN, out, "the refusal does not name the file main holds: %s" % out)
        self.assertTrue(audit.cites(out, CITE_HOMES), "the refusal prints no decision or rule cite: %s" % out)
        self.assert_refused_untouched(rc, out, refs_before)

    def blob_size(self, ref, path):
        """The stored size in bytes of path at ref in the fixture clone: 17 for a CRLF section file, 16 for an LF one."""
        return int(sh(self.co, "git", "cat-file", "-s", "%s:%s" % (ref, path)))

    def assert_crlf_head_refused(self, refs_before):
        """The refusal a head adding section 43880 gets when main holds 43880, as the CRLF cases read it. Scope: the run refuses, then names."""
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(rc, 1, "a head adding section 43880 merged when main's section file holds 43880 as CRLF bytes: %s" % out)
        self.assertFalse(getattr(self.host, "merged", False), "the head merged over main's section 43880 held as CRLF bytes: %s" % out)
        self.assertIn("43880", out, "the refusal does not name section 43880: %s" % out)
        self.assertIn(SECTION_ON_MAIN, out, "the refusal does not name the file main holds: %s" % out)
        self.assertTrue(audit.cites(out, CITE_HOMES), "the refusal prints no decision or rule cite: %s" % out)
        self.assert_refused_untouched(rc, out, refs_before)

    def test_a_crlf_head_adding_a_section_number_main_holds_is_refused_before_the_merge(self):
        self.no_newline_translation()
        refs_before = self.cut_head_and_land_main(SECTION_HEAD_TAKEN, 43880, text=section_crlf, main_text=section_crlf)
        self.assertEqual(self.blob_size("origin/main", SECTION_ON_MAIN), len(section_crlf(43880)), "fixture: main's section file is not the CRLF bytes of 43880")
        self.assertEqual(self.blob_size("origin/feat", SECTION_HEAD_TAKEN), len(section_crlf(43880)), "fixture: the head's section file is not the CRLF bytes of 43880")
        self.assert_crlf_head_refused(refs_before)

    def test_a_lf_head_adding_a_section_number_main_holds_as_crlf_is_refused_before_the_merge(self):  # the measured Windows shape: main's file is CRLF
        self.no_newline_translation()
        refs_before = self.cut_head_and_land_main(SECTION_HEAD_TAKEN, 43880, text=section_text, main_text=section_crlf)
        self.assertEqual(self.blob_size("origin/main", SECTION_ON_MAIN), len(section_crlf(43880)), "fixture: main's section file is not the CRLF bytes of 43880")
        self.assertEqual(self.blob_size("origin/feat", SECTION_HEAD_TAKEN), len(section_text(43880)), "fixture: the head's section file is not the LF bytes of 43880")
        self.assert_crlf_head_refused(refs_before)

    def test_control_a_head_adding_a_free_section_number_merges(self):  # control: green on the old code
        self.cut_head_and_land_main(SECTION_HEAD_FREE, 43881)
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, "a head with a free section number did not merge: %s" % out)
        self.assertTrue(getattr(self.host, "merged", False), "a head with a free section number did not merge: %s" % out)
        self.assertIn(SECTION_HEAD_FREE, self.tree_names("origin/main"), "the merge did not land the head's section file")

    def fail_section_read(self):
        """The section clash's read of the head's added section files exits 128: a read that cannot run. Only that call fails; the merge's
        other reads run as git gives them. -> the calls it hit, read by the caller after the run."""
        return fail_section_diff(self)

    def test_a_head_adding_a_section_number_is_refused_when_its_section_read_fails(self):
        refs_before = self.cut_head_and_land_main(SECTION_HEAD_TAKEN, 43880)
        hits = self.fail_section_read()
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertTrue(hits, "fixture: the section read never ran, so no read failed: %s" % out)
        self.assertEqual(rc, 1, "a head adding section 43880 merged when its section read failed: %s" % out)
        self.assertFalse(getattr(self.host, "merged", False), "the head merged when its section read failed: %s" % out)
        self.assertRegex(out, "UNKNOWN", "the refusal does not report the failed read as UNKNOWN: %s" % out)
        self.assert_refused_untouched(rc, out, refs_before)

    def test_a_head_adding_a_section_number_is_refused_when_the_guard_runner_is_missing(self):  # F7: no section folder, so the clash is unknown, never clear
        refs_before = self.cut_head_and_land_main(SECTION_HEAD_TAKEN, 43880)
        with unittest.mock.patch("rule_audit.section_dir", return_value=None) as section_dir:  # the runner hooks/test_guard.py names no folder
            rc, out = self.run_merge_once("7", "--confirm")
        self.assertTrue(section_dir.called, "fixture: the clash check never asked for the section folder, so the runner was never read: %s" % out)
        self.assertEqual(rc, 1, "a head adding section 43880 merged when the guard runner is missing: %s" % out)
        self.assertFalse(getattr(self.host, "merged", False), "the head merged when the guard runner is missing: %s" % out)
        self.assertRegex(out, "UNKNOWN", "the refusal does not report the missing runner as UNKNOWN: %s" % out)
        self.assertIn("hooks/test_guard.py", out, "the refusal does not name the missing guard runner: %s" % out)
        self.assert_refused_untouched(rc, out, refs_before)

    def head_changes_main_section(self, files, msg):
        """main takes SECTION_ON_MAIN, then feat merges main in and commits `files` (a None value removes its path). So the head's merge base holds
        the file, and the commit changes a file the base holds. -> the name-status lines of the head against main, read as scope before the run."""
        self.main_moves({SECTION_ON_MAIN: section_text(43880)})
        o = self.other
        sh(o, "git", "fetch", "-q", "origin"); sh(o, "git", "checkout", "-q", "-B", "feat", "origin/feat")
        sh(o, "git", "merge", "-q", "--no-edit", "origin/main"); sh(o, "git", "push", "-q", "origin", "feat")
        self.on("feat", files, msg)
        sh(self.co, "git", "fetch", "-q", "origin")
        return sorted(sh(self.co, "git", "diff", "--name-status", "--no-renames", "origin/main...origin/feat", "--", os.path.dirname(SECTION_ON_MAIN)).splitlines())

    def test_a_head_that_renames_a_section_file_keeping_its_number_merges(self):  # control: the file the head renamed away is no clash
        lines = self.head_changes_main_section({SECTION_ON_MAIN: None, SECTION_RENAMED_TO: section_text(43880)}, "rename the section file, keeping its number")
        self.assertEqual(lines, sorted(["D\t%s" % SECTION_ON_MAIN, "A\t%s" % SECTION_RENAMED_TO]), "fixture: the head is not the rename: %s" % lines)
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, "a rename that keeps section 43880 was refused, so the file it renamed away still counts as held: %s" % out)
        self.assertTrue(getattr(self.host, "merged", False), "a rename that keeps section 43880 did not merge: %s" % out)
        self.assertIn(SECTION_RENAMED_TO, self.tree_names("origin/main"), "the merge did not land the renamed section file")

    def test_a_head_that_deletes_a_section_file_merges(self):  # control
        # a delete drops lines main holds, so the silent-undo check refuses it unless the commit says so (lint/check_silent_undo.py)
        lines = self.head_changes_main_section({SECTION_ON_MAIN: None}, "delete the section file\n\nDrops-lines: %s -- the head deletes its section file on purpose" % SECTION_ON_MAIN)
        self.assertEqual(lines, ["D\t%s" % SECTION_ON_MAIN], "fixture: the head does not delete the section file: %s" % lines)
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, "a head that deletes a section file was refused: %s" % out)
        self.assertTrue(getattr(self.host, "merged", False), "a head that deletes a section file did not merge: %s" % out)
        self.assertNotIn(SECTION_ON_MAIN, self.tree_names("origin/main"), "the merge kept the deleted section file")

    def test_a_head_that_only_edits_a_section_file_merges(self):  # control: an edit of a file the base holds is no added file
        lines = self.head_changes_main_section({SECTION_ON_MAIN: section_text(43880) + "# the edit keeps the number\n"}, "edit the section file")
        self.assertEqual(lines, ["M\t%s" % SECTION_ON_MAIN], "fixture: the head does not edit the section file: %s" % lines)
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, "a head that only edits a section file was refused: %s" % out)
        self.assertTrue(getattr(self.host, "merged", False), "a head that only edits a section file did not merge: %s" % out)
        self.assertIn(SECTION_ON_MAIN, self.tree_names("origin/main"), "the merge lost the edited section file")


class ClaimOnlyReviewed(tm.ReviewEnv, tm.RecordsEnv):
    """`merge --reviewed` reads a one-parent claim commit as the head it stacks on: the record done at the reviewed head survives the claim, and the
    lane-lint PASS on the reviewed head carries to the claim head (claim_only, the rule lint_check already uses). A claim-shaped commit that
    writes a code file carries neither, so the control reads not done. A records-page commit (page_only: one parent, the subject PAGE_SUBJECT,
    the records page alone) carries both the same way when the generator wrote its page. A hand-written page carries neither, on the claims route
    or off it; a commit that breaks one of those rules carries neither."""

    def claim_host(self, fx, claim, record_head, lint_head):
        """The host of `merge --reviewed` for pull request 7 at `claim`: its one record for `record_head`, and a lane-lint PASS on `lint_head`."""
        comments = [review_comment(1, 7, record_text(head=record_head, rounds=REVIEW_PASS)), lint_of(7, lint_head)]
        return self.reviewed_host(fx, claim, comments=comments)

    def test_j_a_record_done_at_the_reviewed_head_reads_done_on_a_claim_only_head(self):
        # Catches: the clean-merge walk refusing a one-parent claim commit, so the record done at the reviewed head reads stale on the claim head.
        fx = self.real_commits()
        self.base_tip(fx.main2)
        claim = self.claim_over(fx.fixed, {"docs/decisions/second.md": record("D-002", "second")})
        self.facts(fx, [claim])
        self.reviewed_line(self.claim_host(fx, claim, record_head=fx.fixed, lint_head=claim), claim, "done",
                           "a claim-only head reads stale for a record done at the reviewed head")

    def test_k_a_lint_pass_on_the_reviewed_head_carries_to_the_claim_only_head(self):
        # Catches: lint_check's carry (claim_only) not reaching --reviewed, so the PASS on the reviewed head reads as no lint at the claim head.
        fx = self.real_commits()
        self.base_tip(fx.main2)
        claim = self.claim_over(fx.fixed, {"docs/decisions/second.md": record("D-002", "second")})
        self.facts(fx, [claim])
        self.reviewed_line(self.claim_host(fx, claim, record_head=claim, lint_head=fx.fixed), claim, "done",
                           "a lint PASS on the reviewed head does not carry to the claim-only head")

    def test_l_a_claim_shaped_commit_that_writes_a_code_file_carries_no_lint(self):  # control: green on the old code
        fx = self.real_commits()
        self.base_tip(fx.main2)
        claim = self.claim_over(fx.fixed, {"a.txt": "claimed\n"})
        self.facts(fx, [claim])
        rc, out, err = self.run_args("--reviewed", host=self.claim_host(fx, claim, record_head=claim, lint_head=fx.fixed))
        self.assertEqual(rc, 0, out + err)
        self.assertNotIn(" done: ", list_line(self, out, 7), "a code-file commit carried the lint of its parent:\n" + out)
        self.assertIn("merge --lane-lint 7", out, out)

    def assert_page_not_carried(self, fx, page, cause):
        """`page` carries neither the record nor the lint. The record done at the reviewed head reads stale on `page`, and a lint PASS on the reviewed
        head does not carry to `page` (the record done on `page` then reads done, and the lane lint is still owed)."""
        with self.subTest(cause=cause, carry="record"):
            rc, out, err = self.run_args("--reviewed", host=self.claim_host(fx, page, record_head=fx.fixed, lint_head=page))
            self.assertEqual(rc, 0, out + err)
            self.assertRegex(list_line(self, out, 7), rf"^#7 feat7 {page[:9]} stale: ", f"{cause}: a record done at the reviewed head carried to the page head:\n{out}")
        with self.subTest(cause=cause, carry="lint"):
            rc, out, err = self.run_args("--reviewed", host=self.claim_host(fx, page, record_head=page, lint_head=fx.fixed))
            self.assertEqual(rc, 0, out + err)
            self.assertNotIn(" done: ", list_line(self, out, 7), f"{cause}: a lint PASS on the reviewed head carried to the page head:\n{out}")
            self.assertIn("merge --lane-lint 7", out, out)

    def test_m_a_record_done_at_the_reviewed_head_reads_done_on_a_records_page_head(self):
        # Catches: the clean-merge walk refusing a records-page commit, so the record done at the reviewed head reads stale on the page head.
        fx = self.real_commits()
        self.base_tip(fx.main2)
        self.use_fake_records()
        page = self.tool_page(fx.fixed)
        self.facts(fx, [page])
        self.assert_page_scope(page, fx.fixed)
        self.reviewed_line(self.claim_host(fx, page, record_head=fx.fixed, lint_head=page), page, "done",
                           "a records-page head reads stale for a record done at the reviewed head")

    def test_n_a_lint_pass_on_the_reviewed_head_carries_to_the_records_page_head(self):
        # Catches: lint_check's carry (claim_only) refusing a records-page commit, so the PASS on the reviewed head reads as no lint at the page head.
        fx = self.real_commits()
        self.base_tip(fx.main2)
        self.use_fake_records()
        page = self.tool_page(fx.fixed)
        self.facts(fx, [page])
        self.assert_page_scope(page, fx.fixed)
        self.reviewed_line(self.claim_host(fx, page, record_head=page, lint_head=fx.fixed), page, "done",
                           "a lint PASS on the reviewed head does not carry to a records-page head")

    def test_o_two_records_page_commits_stacked_carry_the_record_and_the_lint_of_the_reviewed_head(self):
        # Catches: the walk and the carry stopping at the first records-page commit, so the second one breaks a chain the first one kept.
        # Two page commits cannot sit side by side with different pages: a page commit changes the page alone, and the page is what the generator
        # writes for the tree. So a claim that leaves the page stale sits between them, as a claim does when the page goes stale.
        fx = self.real_commits()
        self.base_tip(fx.main2)
        self.use_fake_records()
        first = self.tool_page(fx.fixed)
        stale = self.claim_over(first, {merge.RECORDS_PAGE: "records page, stale\n", "docs/decisions/second.md": record("D-002", "second")})
        second = self.tool_page(stale)
        self.facts(fx, [first, stale, second])
        self.assert_page_scope(first, fx.fixed)
        self.assert_page_scope(second, stale)
        self.reviewed_line(self.claim_host(fx, second, record_head=fx.fixed, lint_head=fx.fixed), second, "done",
                           "two records-page commits on the reviewed head break the record or the lint carry")

    def test_p_a_claim_then_a_records_page_commit_carry_the_record_and_the_lint_of_the_reviewed_head(self):
        # Catches: a records-page commit after a claim commit breaking the chain the claim alone keeps (test_j, test_k), or the page's walk stopping there.
        fx = self.real_commits()
        self.base_tip(fx.main2)
        self.use_fake_records()
        claim = self.claim_over(fx.fixed, {"docs/decisions/second.md": record("D-002", "second")})
        page = self.tool_page(claim)
        self.facts(fx, [claim, page])
        self.assert_page_scope(page, claim)
        self.reviewed_line(self.claim_host(fx, page, record_head=fx.fixed, lint_head=fx.fixed), page, "done",
                           "a records-page commit after a claim commit breaks the record or the lint carry")

    def test_q_a_records_page_subject_on_a_commit_that_also_touches_a_file_is_not_carried(self):  # control: green on the old code
        # page_only needs the records page alone. A page-subject commit that also writes notes.txt is no page commit, so nothing carries over it.
        fx = self.real_commits()
        self.base_tip(fx.main2)
        page = self.page_over(fx.fixed, {merge.RECORDS_PAGE: "records page, rebuilt\n", "notes.txt": "notes\n"})
        self.facts(fx, [page])
        self.assert_page_not_carried(fx, page, "a records-page subject on a commit that also touches notes.txt")

    def test_r_a_records_page_only_commit_with_another_subject_and_no_trailer_is_not_carried(self):  # control: green on the old code
        # The records page alone is not enough: the subject must be PAGE_SUBJECT, and a commit with no Record-claim trailer is no claim either.
        fx = self.real_commits()
        self.base_tip(fx.main2)
        page = self.page_over(fx.fixed, message="Fix the records page")
        self.facts(fx, [page])
        self.assert_page_not_carried(fx, page, "a records-page-only commit with another subject and no Record-claim trailer")

    def test_s_a_two_parent_commit_with_the_records_page_subject_is_not_carried(self):  # control: green on the old code
        # The second parent is feat, which main does not hold. A two-parent commit is a merge, and only a clean merge of main carries.
        fx = self.real_commits()
        self.base_tip(fx.main2)
        merged = self.claim_over(fx.fixed, {merge.RECORDS_PAGE: "records page, rebuilt\n"}, message=merge.PAGE_SUBJECT, more_parents=(fx.feat,))
        self.facts(fx, [merged])
        self.assert_page_not_carried(fx, merged, "a two-parent commit with the records-page subject, the second parent off main")

    def test_t_a_records_page_commit_whose_parent_is_off_the_reviewed_head_is_not_carried(self):  # control: green on the old code
        # The page commit stacks on feat, which is not the reviewed head's chain: the head it reads is not the record's head plus clean steps.
        fx = self.real_commits()
        self.base_tip(fx.main2)
        page = self.page_over(fx.feat)
        self.facts(fx, [page])
        self.assert_page_not_carried(fx, page, "a records-page commit on a parent that is not the reviewed head's chain")

    def test_u_a_hand_written_records_page_reached_through_the_claims_route_carries_neither_the_record_nor_the_lint(self):
        # Catches: claim_only accepting any records-page commit, so a page the generator did not write carries the record and the lint of the reviewed
        # head on the claims route (clean_merges_after and lint_carried both call claim_only before the generator proof).
        fx = self.real_commits()
        self.base_tip(fx.main2)
        self.use_fake_records()
        page = self.page_over(fx.fixed)
        self.facts(fx, [page])
        self.assert_page_scope(page, fx.fixed)
        self.assert_page_not_carried(fx, page, "a hand-written records page reached through the claims route")

    def test_v_a_lint_pass_on_the_reviewed_head_carries_to_a_records_page_head_when_the_base_has_no_record_kinds(self):
        # Catches: claim_only refusing a generator-proved records page on a base with no stamp kinds, so the lint PASS on the reviewed head reads as no lint.
        fx = self.real_commits()
        self.base_without_kinds(fx)
        self.use_fake_records()
        page = self.tool_page(fx.fixed)
        self.facts(fx, [page])
        self.assert_page_scope(page, fx.fixed)
        self.reviewed_line(self.claim_host(fx, page, record_head=page, lint_head=page), page, "done",
                           "control: a records-page head with its own lane lint PASS does not read done")
        self.reviewed_line(self.claim_host(fx, page, record_head=page, lint_head=fx.fixed), page, "done",
                           "a lint PASS on the reviewed head does not carry to a records-page head when the base has no record kinds")


class PageOnlyRecordCarry(tm.ReviewEnv, tm.RecordsEnv):
    """A records-page commit the merge tool wrote carries a review record the way a claim commit does. The tool's page commit has one parent, the
    subject PAGE_SUBJECT, and the records page alone changed, and its page is what the generator writes for its tree. The generator is FAKE_RECORDS
    through merge.RECORDS, so a proof that runs the generator reads the same page here. A commit the tool did not write, or a page it did not write,
    reads stale or unknown, never done."""

    def setUp(self):
        super().setUp()
        self.use_fake_records()

    def debts(self, n):
        """-> {path: text} for n debt files. The fake generator lists each one by its name, so the page lists n lines in order."""
        return {f"debts/gap-{i:02d}.md": DEBT_TEXT for i in range(1, n + 1)}

    def record_at(self, fx, live, record_head):
        """The host of `merge --reviewed` for pull request 7 at `live`: its one record for `record_head`, and a lane-lint PASS on `live`, so the
        read is of the record's carry alone."""
        return self.reviewed_host(fx, live, comments=[review_comment(1, 7, record_text(head=record_head, rounds=REVIEW_PASS)), lint_of(7, live)])

    def state_of(self, line):
        """The state word of a `merge --reviewed` line."""
        m = re.match(r"#7 \S+ \S+ (\w+): ", line)
        self.assertIsNotNone(m, "not a state line: " + line)
        return m.group(1)

    def test_a_generated_page_on_the_reviewed_head_carries_the_record(self):
        fx = self.real_commits()
        self.reviewed_line(self.record_at(fx, fx.fixed, fx.fixed), fx.fixed, "done", "control: the record does not read done at its own head")
        page = self.tool_page(fx.fixed)
        self.facts(fx, [page])
        self.assert_page_scope(page, fx.fixed)
        self.reviewed_line(self.record_at(fx, page, fx.fixed), page, "done",
                           "a records page the tool wrote on the reviewed head must carry the record, but the page commit reads stale")

    def test_b_a_claim_then_a_generated_page_carries_the_record(self):
        fx = self.real_commits()
        claim = self.claim_over(fx.fixed, {"docs/decisions/second.md": record("D-002", "second")})
        page = self.tool_page(claim)
        self.facts(fx, [claim, page])
        self.assert_page_scope(page, claim)
        self.reviewed_line(self.record_at(fx, page, fx.fixed), page, "done",
                           "a records page the tool wrote on a claim commit must carry the record the claim carries, but the page commit reads stale")

    def test_c_a_generated_page_then_a_claim_carries_the_record(self):
        fx = self.real_commits()
        page = self.tool_page(fx.fixed)
        claim = self.claim_over(page, {"docs/decisions/second.md": record("D-002", "second")})
        self.facts(fx, [page, claim])
        self.assert_page_scope(page, fx.fixed)
        self.reviewed_line(self.record_at(fx, claim, fx.fixed), claim, "done",
                           "a claim commit over the records page the tool wrote must carry the record, but the walk stops at the page commit")

    def test_d_a_generated_page_listing_a_full_records_folder_carries_the_record(self):
        fx = self.real_commits()
        debted = self.git_commit(fx.fixed, self.debts(60))
        self.facts(fx, [debted])
        self.reviewed_line(self.record_at(fx, debted, debted), debted, "done", "control: the record does not read done at its own head")
        page = self.tool_page(debted)
        self.facts(fx, [page])
        self.assert_page_scope(page, debted)
        self.assertEqual(len(sh(self.co, "git", "show", f"{page}:{merge.RECORDS_PAGE}").splitlines()), 61, "fixture: the page does not list all 60 debts")
        self.reviewed_line(self.record_at(fx, page, debted), page, "done",
                           "the tool's page for 60 debts must carry the record of the head it rebuilds, but the page commit reads stale")

    def test_e_a_page_commit_that_changes_another_file_does_not_carry_the_record(self):  # control: green on the old code
        fx = self.real_commits()
        for name, changes in (("a code file", {"x.txt": "x\n"}), ("a decision file", {"docs/decisions/second.md": record("D-002", "second")})):
            with self.subTest(name):
                page = self.tool_page(fx.fixed, changes)
                self.facts(fx, [page])
                self.assert_page_scope(page, fx.fixed, files=[merge.RECORDS_PAGE, *changes])
                out = self.reviewed_line(self.record_at(fx, page, fx.fixed), page, "stale",
                                         "a page commit that also changes %s must not carry the record" % name)
                self.assertNotIn("unknown", list_line(self, out, 7), "the stale line says unknown: the walk stopped on a read, not on the other file")
        with self.subTest("a page-subject commit that changes no file"):
            empty = self.git_commit(fx.fixed, {}, message=merge.PAGE_SUBJECT)
            self.assertEqual(sh(self.co, "git", "diff-tree", "--no-commit-id", "--name-only", "-r", empty).split(), [], "fixture: the commit changes a file")
            self.assertIsNone(merge.page_only(self.co, empty), "page_only reads a commit that changes no file, under the page subject, as a page-only commit: no generated page changed, so there is no page commit")

    def test_f_a_hand_edited_page_under_the_page_subject_does_not_carry_the_record(self):  # control: green on the old code
        fx = self.real_commits()
        pc = self.tool_page(fx.fixed, hand="hand line\n")
        self.facts(fx, [pc])
        self.assert_page_scope(pc, fx.fixed)
        self.assertNotEqual(sh(self.co, "git", "show", f"{pc}:{merge.RECORDS_PAGE}"), tm.page().strip(),
                            "fixture: the page is the generator's output, so the hand edit is not in it")
        self.reviewed_line(self.record_at(fx, pc, fx.fixed), pc, "stale",
                           "a page under the page subject that the generator did not write must not carry the record")

    def test_g_a_page_commit_the_checkout_cannot_read_never_reads_done(self):  # control: green on the old code
        fx = self.real_commits()
        page = self.tool_page(fx.fixed)
        self.facts(fx, [page])
        clone = self.main_only_clone()
        self.assertFalse(self.has_commit(clone, page), "fixture: the main-only clone holds the page commit, so its reads are not unreadable")
        host = self.record_at(fx, page, fx.fixed)
        host.cwd = clone
        rc, out, err = self.run_args("--reviewed", host=host)
        self.assertEqual(rc, 0, out + err)
        self.assertNotEqual(self.state_of(list_line(self, out, 7)), "done", "a page commit the checkout cannot read reads done")

    def test_h_a_page_commit_the_checkout_cannot_read_says_unknown(self):
        fx = self.real_commits()
        page = self.tool_page(fx.fixed)
        self.facts(fx, [page])
        clone = self.main_only_clone()
        self.assertFalse(self.has_commit(clone, page), "fixture: the main-only clone holds the page commit, so its reads are not unreadable")
        host = self.record_at(fx, page, fx.fixed)
        host.cwd = clone
        rc, out, err = self.run_args("--reviewed", host=host)
        self.assertEqual(rc, 0, out + err)
        line = list_line(self, out, 7)
        self.assertEqual(self.state_of(line), "stale", "fixture: the record reads %r, not stale, so the unknown line below tests nothing" % self.state_of(line))
        self.assertIn("unknown", line, "the stale line does not say unknown: the page commit's diff cannot be read, so the verdict is unknown, not a plain stale")

    def test_i_a_page_commit_the_host_cannot_read_says_unknown(self):  # control: green on the old code
        fx = self.real_commits()
        page = self.tool_page(fx.fixed)
        self.assert_page_scope(page, fx.fixed)
        self.assertNotIn(page, fx.parents, "fixture: the host answers the page commit's read, so the read below is not of a missing commit")
        rc, out, err = self.run_args("--reviewed", host=self.record_at(fx, page, fx.fixed))
        self.assertEqual(rc, 0, out + err)
        line = list_line(self, out, 7)
        self.assertEqual(self.state_of(line), "stale", "a page commit whose host read fails reads %r, not stale" % self.state_of(line))
        self.assertIn("unknown", line, "a failed commit read does not say unknown")

    def test_j_a_merge_commit_between_that_is_not_a_clean_merge_stops_the_walk(self):  # control: green on the old code
        fx = self.real_commits()
        page = self.tool_page(fx.fixed)
        msg = sh(self.co, "git", "log", "-1", "--format=%B", page)
        two = sh(self.co, "git", "commit-tree", sh(self.co, "git", "rev-parse", f"{page}^{{tree}}"), "-p", fx.fixed, "-p", fx.main2, "-m", msg)
        self.facts(fx, [two])
        self.assertEqual(sh(self.co, "git", "diff", "--name-only", fx.fixed, two).split(), [merge.RECORDS_PAGE],
                         "fixture: the two-parent commit does not change the records page alone against its first parent")
        self.reviewed_line(self.record_at(fx, two, fx.fixed), two, "stale",
                           "a two-parent commit that is no clean merge of main must not count as a tool commit")
        under = self.tool_page(fx.edited)
        self.facts(fx, [under])
        self.assert_page_scope(under, fx.edited)
        self.reviewed_line(self.record_at(fx, under, fx.fixed), under, "stale",
                           "a page commit over a merge that is no clean merge of main must not carry the record")

    def test_l_a_generated_page_over_a_clean_merge_of_main_carries_the_record(self):
        fx = self.real_commits()
        self.reviewed_line(self.record_at(fx, fx.clean, fx.fixed), fx.clean, "done", "control: the record does not read done at a clean merge of main")
        page = self.tool_page(fx.clean)
        self.facts(fx, [page])
        self.assert_page_scope(page, fx.clean)
        self.reviewed_line(self.record_at(fx, page, fx.fixed), page, "done",
                           "a records page the tool wrote over a clean merge of main must carry the record, but the page commit reads stale")

    def test_m_a_generator_that_cannot_rebuild_the_page_reads_stale_and_unknown(self):  # control: green on the old code
        fx = self.real_commits()
        page = self.tool_page(fx.fixed)
        self.facts(fx, [page])
        self.assert_page_scope(page, fx.fixed)
        with self.subTest("the generator exits 1"):
            runs = self.generator_runs()
            with self.generator_mode("fail"):
                out = self.reviewed_line(self.record_at(fx, page, fx.fixed), page, "stale",
                                         "a generator that exits 1 on a records-page commit must not carry the record")
            self.assertEqual(self.generator_runs() - runs, 1, "fixture: the failing generator did not run once, on the page commit")
            line = list_line(self, out, 7)
            self.assertIn("unknown", line, "the stale line does not say unknown, though the generator failed: the verdict is unknown, not a plain stale")
            self.assertIn("records: the generator failed", line, "the stale line does not carry the generator's own failure")
        with self.subTest("merge.RECORDS names a file that is not there"):
            with unittest.mock.patch.object(merge, "RECORDS", os.path.join(self.t, "no-such-records.py")):
                out = self.reviewed_line(self.record_at(fx, page, fx.fixed), page, "stale",
                                         "a generator that cannot start on a records-page commit must not carry the record")
            line = list_line(self, out, 7)
            self.assertIn("unknown", line, "the stale line does not say unknown, though the generator could not run")
            self.assertIn("cannot be rebuilt", line, "the stale line does not carry the rebuild's own failure")

    def test_n_a_hand_written_page_the_generator_leaves_alone_does_not_carry_the_record(self):
        fx = self.real_commits()
        pc = self.tool_page(fx.fixed, rebuild=False, hand="hand-written page\n")
        self.facts(fx, [pc])
        self.assert_page_scope(pc, fx.fixed)
        self.assertNotEqual(sh(self.co, "git", "show", f"{pc}:{merge.RECORDS_PAGE}"), tm.page().strip(),
                            "fixture: the hand-written page equals the generator's output, so a silent generator proves nothing")
        runs = self.generator_runs()
        with self.generator_mode("silent"):
            self.reviewed_line(self.record_at(fx, pc, fx.fixed), pc, "stale",
                               "a hand-written page must not carry the record when the generator writes nothing: no file changes, so nothing is proved")
        self.assertGreater(self.generator_runs() - runs, 0, "fixture: the generator did not run on the page commit")

    def test_o_a_deleted_records_page_the_generator_leaves_alone_does_not_carry_the_record(self):
        fx = self.real_commits()
        page = self.tool_page(fx.fixed)
        gone = self.tool_page(page, rebuild=False, hand=None)
        self.facts(fx, [page, gone])
        self.assert_page_scope(gone, page)
        self.assertNotEqual(subprocess.run(["git", "cat-file", "-e", f"{gone}:{merge.RECORDS_PAGE}"], cwd=self.co, capture_output=True).returncode, 0,
                            "fixture: the deleting commit still holds the records page")
        runs = self.generator_runs()
        with self.generator_mode("silent"):
            self.reviewed_line(self.record_at(fx, gone, fx.fixed), gone, "stale",
                               "a commit that deletes the records page must not carry the record when the generator writes nothing: no file changes, so nothing is proved")
        self.assertGreater(self.generator_runs() - runs, 0, "fixture: the generator did not run on the page commit")

    def test_p_a_page_the_tool_did_not_write_that_equals_the_generator_output_carries_the_record(self):  # control: green on the old code
        fx = self.real_commits()
        pc = self.tool_page(fx.fixed, rebuild=False, hand=tm.page())
        self.facts(fx, [pc])
        self.assert_page_scope(pc, fx.fixed)
        raw = subprocess.run(["git", "show", f"{pc}:{merge.RECORDS_PAGE}"], cwd=self.co, capture_output=True).stdout
        self.assertEqual(raw, tm.page().encode(), "fixture: the committed page is not the generator's output, byte for byte")
        self.reviewed_line(self.record_at(fx, pc, fx.fixed), pc, "done",
                           "a page equal to the generator's output, byte for byte, must carry the record, however it was written")

    def test_q_a_walk_over_two_generated_pages_runs_the_generator_once_per_page(self):  # control: green on the old code
        fx = self.real_commits()
        first = self.tool_page(fx.fixed)  # the empty state: no debts
        debt_main = self.git_commit(fx.seed, self.debts(60))  # the full-size state: 60 debts, as test d lists them
        self.base_tip(debt_main)
        fx.on_main[(debt_main, "main")] = "identical"
        merged = self.git_commit(first, self.debts(60), debt_main)  # git's clean merge of first and main: it brings the debts in
        second = self.tool_page(merged)
        self.facts(fx, [first, merged, second])
        self.assert_page_scope(first, fx.fixed)
        self.assert_page_scope(second, merged)
        self.assertEqual(sh(self.co, "git", "show", f"{second}:{merge.RECORDS_PAGE}"), tm.page(*[f"gap-{i:02d}" for i in range(1, 61)]).strip(),
                         "fixture: the second page does not list the 60 debts")
        real, runs = merge.add_worktree, self.generator_runs()
        with unittest.mock.patch.object(merge, "add_worktree", wraps=real) as worktrees:
            self.reviewed_line(self.record_at(fx, second, fx.fixed), second, "done",
                               "a walk over two records-page commits must carry the record to the reviewed head")
        self.assertEqual(self.generator_runs() - runs, 2, "the generator did not run once per records-page commit of the walk")
        logged = [json.loads(l) for l in open(self.calls).read().splitlines()][runs:]
        self.assertEqual({args[-1] for args in logged}, {RECORDS_ONLY}, "a records-page proof ran the generator in another mode, so it proved a catalog or concept page: %s" % logged)
        self.assertEqual({len(args) for args in logged}, {3}, "a records-page proof passed the generator more than --root and the records-only mode: %s" % logged)
        self.assertEqual([c.args[1] for c in worktrees.call_args_list], [second, first],
                         "a records-page commit of the walk got a worktree more or less than once, or for another commit")

    def test_r_a_removal_that_outlives_its_budget_keeps_the_verdict_and_leaves_no_tree(self):
        """The tree's removal has its own budget, so a caller's spent deadline never reaches it. Two faults, both at the git seam on the removal's
        unlock, remove and prune: (1) the removal's own calls outlive their budget and raise TimeoutExpired, as sh raises past its budget; (2) the
        caller's deadline is spent when the generator run ends, and the removal must not run on that deadline. Under each fault the verdict is the
        one it is without the fault (True for the generator's own page, False for a hand-written one, Stop when the generator fails), nothing
        escapes page_is_generated, and no temporary tree is left behind."""
        fx = self.real_commits()
        full = self.git_commit(fx.fixed, self.debts(60))
        cases = (
            ("the empty page, the generator's own output", self.tool_page(fx.fixed), fx.fixed, "", True),
            ("the full page of 60 debts, the generator's own output", self.tool_page(full), full, "", True),
            ("a hand-written page the generator does not write", self.tool_page(fx.fixed, rebuild=False, hand="hand-written page\n"), fx.fixed, "", False),
            ("the generator exits 1 on the empty page", self.tool_page(fx.fixed), fx.fixed, "fail", merge.Stop),
        )
        tmp_root = os.path.join(self.t, "tmp-root")
        os.makedirs(tmp_root)
        real_git, real_sh = merge.git, merge.sh
        removal = {("worktree", "unlock"), ("worktree", "remove"), ("worktree", "prune")}

        def spend_after_generator(args, *a, **k):
            """Both versions run the generator as one sh call that carries --records-only. The caller's deadline is spent once that call returns."""
            r = real_sh(args, *a, **k)
            if "--records-only" in args:
                merge._READ_DEADLINE = float("-inf")
            return r

        for own_budget in (True, False):
            fault = "the removal's own calls outlive their budget" if own_budget else "the caller's deadline is spent during the generator run"
            for name, page, parent, mode, want in cases:
                with self.subTest(fault=fault, case=name):
                    self.assert_page_scope(page, parent)
                    reached, spent = [], []

                    def removal_git(cwd, *a, input=None):
                        if a[:2] not in removal:
                            return real_git(cwd, *a, input=input)
                        reached.append(a[:2])
                        spent.append(merge._READ_DEADLINE == float("-inf"))
                        if own_budget or spent[-1]:  # sh's floor: a call on a spent deadline runs out at once
                            raise subprocess.TimeoutExpired(cmd=["git", *a], timeout=1)
                        return real_git(cwd, *a, input=input)

                    outer = contextlib.nullcontext() if own_budget else merge.shared_deadline(3600)
                    generator = contextlib.nullcontext() if own_budget else unittest.mock.patch.object(merge, "sh", side_effect=spend_after_generator)
                    with unittest.mock.patch.object(merge, "git", side_effect=removal_git), \
                            unittest.mock.patch.object(tempfile, "tempdir", tmp_root), self.generator_mode(mode), outer, generator:
                        try:
                            got = merge.page_is_generated(self.co, page)
                        except merge.Stop as stop:
                            got = stop
                        except subprocess.TimeoutExpired as e:
                            self.fail(f"the removal's TimeoutExpired escaped page_is_generated: {e}")
                    self.assertTrue(reached, "fixture: the removal's git calls were not reached, so the case tests nothing")
                    self.assertNotIn(True, spent, "the removal ran on the caller's spent deadline, so it has no budget of its own")
                    if want is merge.Stop:
                        self.assertIsInstance(got, merge.Stop, f"the generator failed, but the call returned {got!r}, not a Stop")
                    else:
                        self.assertIs(got, want, f"the verdict changed when the removal timed out: got {got!r}, want {want!r}")
                    self.assertEqual([n for n in os.listdir(tmp_root) if n.startswith("merge-wt-")], [], "the removal left a temporary tree behind")

    def generated_commit(self, parent, changes=None, generate=True):
        """-> the sha of a page commit the way the ready pass makes one: the plain run of the generator (the records page and the catalog) in a
        worktree of `parent`, then one commit with PAGE_SUBJECT. `changes` are written before the run, so the generator's pages sit in the tree
        they were written for. generate=False: no run, so the commit holds `changes` alone, as a page the generator did not write."""
        wt = os.path.join(self.t, "generated-wt")
        sh(self.co, "git", "worktree", "add", "-q", "--detach", wt, parent)
        try:
            for path, text in (changes or {}).items():
                put_lf(os.path.join(wt, *path.split("/")), text)
            if generate:
                sh(wt, sys.executable, merge.RECORDS, "--root", wt)
            sh(wt, "git", "add", "-A")
            sh(wt, "git", "-c", "user.name=merge", "-c", "user.email=merge@localhost", "commit", "-q", "-m", merge.PAGE_SUBJECT)
            return sh(wt, "git", "rev-parse", "HEAD")
        finally:
            sh(self.co, "git", "worktree", "remove", "--force", wt)

    def test_a_generated_catalog_commit_carries_the_record(self):
        fx = self.real_commits()
        hooked = self.git_commit(fx.fixed, {"hooks/guard.sh": "echo guard\n"})
        self.facts(fx, [hooked])
        self.reviewed_line(self.record_at(fx, hooked, hooked), hooked, "done", "control: the record does not read done at its own head")
        cat = self.generated_commit(hooked)
        self.facts(fx, [hooked, cat])
        self.assert_page_scope(cat, hooked, files=[merge.RECORDS_PAGE, "docs/catalog.md"])
        self.reviewed_line(self.record_at(fx, cat, hooked), cat, "done",
                           "a catalog page the generator wrote on the reviewed head must carry the record, but the page commit reads stale")

    def test_a_hand_edited_catalog_under_the_page_subject_does_not_carry_the_record(self):  # control: green on the old code
        fx = self.real_commits()
        hooked = self.git_commit(fx.fixed, {"hooks/guard.sh": "echo guard\n"})
        hand = self.generated_commit(hooked, {merge.RECORDS_PAGE: tm.page(), "docs/catalog.md": "hand edit\n"}, generate=False)
        self.facts(fx, [hooked, hand])
        self.assert_page_scope(hand, hooked, files=[merge.RECORDS_PAGE, "docs/catalog.md"])
        self.reviewed_line(self.record_at(fx, hand, hooked), hand, "stale",
                           "a catalog the generator did not write, under the page subject, must not carry the record")

    def test_a_generated_catalog_mixed_with_another_file_does_not_carry_the_record(self):  # control: green on the old code
        fx = self.real_commits()
        hooked = self.git_commit(fx.fixed, {"hooks/guard.sh": "echo guard\n"})
        mixed = self.generated_commit(hooked, {"notes.txt": "notes\n"})
        self.facts(fx, [hooked, mixed])
        self.assert_page_scope(mixed, hooked, files=[merge.RECORDS_PAGE, "docs/catalog.md", "notes.txt"])
        self.reviewed_line(self.record_at(fx, mixed, hooked), mixed, "stale",
                           "a generated catalog that also writes notes.txt must not carry the record")
        # The reviewed line above never reaches page_is_generated: page_only refuses a mixed commit first. These rows call it directly.
        with self.subTest("page_is_generated refuses the mixed catalog commit"):
            self.assertIs(merge.page_is_generated(self.co, mixed), False,
                          "page_is_generated proves a catalog commit that also writes notes.txt by its records page: a generated page mixed with another file is refused")
        with self.subTest("page_is_generated refuses a mixed concept commit"):
            base = self.tool_page(fx.fixed)  # a records page the generator wrote, so the records-page proof alone would pass
            mixed_concept = self.git_commit(base, {CONCEPT_PAGE: concept_page_text(), "notes.txt": "notes\n"}, message=merge.PAGE_SUBJECT)
            self.assert_page_scope(mixed_concept, base, files=[CONCEPT_PAGE, "notes.txt"])
            self.assertIs(merge.page_is_generated(self.co, mixed_concept), False,
                          "page_is_generated proves a concept commit that also writes notes.txt by its records page: a generated page mixed with another file is refused")
        with self.subTest("a records-page commit beside another file is still proved on its records page"):
            beside = self.tool_page(fx.fixed, {"x.txt": "x\n"})
            self.assert_page_scope(beside, fx.fixed, files=[merge.RECORDS_PAGE, "x.txt"])
            self.assertIs(merge.page_is_generated(self.co, beside), True,
                          "page_is_generated refuses a records-page commit that writes x.txt beside it, so the records-page proof the stable reader asks is gone")
        with self.subTest("the files of the commit cannot be read"):
            real_git = merge.git

            def unreadable_files(cwd, *a, input=None):
                if a[:1] == ("diff-tree",) and "--no-commit-id" in a:
                    return 128, "fatal: cannot read the tree"
                return real_git(cwd, *a, input=input)
            with unittest.mock.patch.object(merge, "git", side_effect=unreadable_files):
                with self.assertRaises(merge.Stop, msg="page_is_generated answered a verdict for a commit whose files it could not read, where the contract is Stop (unknown)"):
                    merge.page_is_generated(self.co, mixed)

    def test_a_commit_that_touches_only_the_concepts_readme_does_not_carry_the_record(self):  # control: green on the old code
        fx = self.real_commits()
        hooked = self.git_commit(fx.fixed, {"hooks/guard.sh": "echo guard\n"})
        readme = self.generated_commit(hooked, {"docs/concepts/README.md": "readme\n"}, generate=False)
        self.facts(fx, [hooked, readme])
        self.assert_page_scope(readme, hooked, files=["docs/concepts/README.md"])
        self.reviewed_line(self.record_at(fx, readme, hooked), readme, "stale",
                           "the concepts README is not a generated page, so a commit that touches it alone must not carry the record")

    def test_a_generated_concept_commit_carries_the_record(self):
        fx = self.real_commits()
        concept_store(self, "first")
        stale = self.concept_commit(fx.fixed, page=concept_page_text(), message="Add the merge pilot concept")
        self.facts(fx, [stale])
        self.reviewed_line(self.record_at(fx, stale, stale), stale, "done", "control: the record does not read done at its own head")
        concept_store(self, "second")  # the store moves on, so the block the generator writes from it changes
        tool = self.concept_commit(stale)
        self.facts(fx, [stale, tool])
        self.assert_page_scope(tool, stale, files=[CONCEPT_PAGE])
        self.reviewed_line(self.record_at(fx, tool, stale), tool, "done",
                           "a concept page the generator rebuilt from a newer store must carry the record, but the page commit reads stale")

    def test_a_concept_page_with_its_prose_edited_outside_the_block_does_not_carry_the_record(self):  # control: green on the old code
        fx = self.real_commits()
        concept_store(self, "first")
        stale = self.concept_commit(fx.fixed, page=concept_page_text(), message="Add the merge pilot concept")
        concept_store(self, "second")
        tool = self.concept_commit(stale)
        text = subprocess.run(["git", "show", f"{tool}:{CONCEPT_PAGE}"], cwd=self.co, capture_output=True).stdout.decode("utf-8")
        self.assertIn("Purpose: keep the merge pilot small.", text, "fixture: the concept page the generator wrote has no purpose line to edit")
        hand = self.generated_commit(stale, {CONCEPT_PAGE: text.replace("Purpose: keep the merge pilot small.", "Purpose: a hand edit.").encode("utf-8")}, generate=False)  # bytes: put_lf writes text in the platform codepage
        self.facts(fx, [stale, hand])
        self.assert_page_scope(hand, stale, files=[CONCEPT_PAGE])
        self.reviewed_line(self.record_at(fx, hand, stale), hand, "stale",
                           "a concept page with its prose edited outside the generated block must not carry the record")
        with self.subTest("a line added outside the generated block does not carry the record"):
            extra = "A hand line added outside the block.\n"
            added_text = text.replace("Purpose: keep the merge pilot small.\n", "Purpose: keep the merge pilot small.\n" + extra)
            self.assertEqual(added_text.count(extra), 1, "fixture: the added line is not in the concept page once")
            self.assertEqual(added_text.replace(extra, ""), text, "fixture: removing the added line does not give back the generator's page")
            added = self.generated_commit(stale, {CONCEPT_PAGE: added_text.encode("utf-8")}, generate=False)  # bytes: the dash must stay UTF-8, as the generator writes it
            self.facts(fx, [added])
            self.assert_page_scope(added, stale, files=[CONCEPT_PAGE])
            self.reviewed_line(self.record_at(fx, added, stale), added, "stale",
                               "a concept page with one line added outside the generated block must not carry the record")

    def walked_lane_head(self, head):
        """head_under_claims as the confirm calls it, on the default base."""
        return merge.head_under_claims(self.co, merge.DEFAULT_CONFIG, "main", head)

    def proven_lane_head(self, merged):
        """proven_head as the confirm's proof walk calls it: a clean merge of main is a merge the walk may read through."""
        return merge.proven_head(self.co, merged, "main", lambda: True)

    def merge_of_main(self, first, main_tip):
        """-> a commit with parents `first` and `main_tip` whose tree is git's clean merge of the two. Fixture check: git must merge them clean."""
        merged = self.git_commit(first, {}, main_tip)
        self.assertEqual(self.git_merged(first, main_tip), (0, sh(self.co, "git", "rev-parse", f"{merged}^{{tree}}")), "fixture: the merge of the two is not git's clean merge")
        return merged

    def test_a_hand_written_catalog_above_a_claim_is_the_lane_head_itself(self):
        fx = self.real_commits()
        hooked = self.git_commit(fx.fixed, {"hooks/guard.sh": "echo guard\n"})
        claim = self.claim_over(hooked, {"docs/decisions/second.md": record("D-002", "second")})
        hand = self.page_over(claim, {"docs/catalog.md": "hand edit\n"})
        self.assert_page_scope(hand, claim, files=["docs/catalog.md"])
        got = self.walked_lane_head(hand)
        self.assertEqual(got, hand, f"head_under_claims walked past a hand-written catalog commit under the page subject: it named {got[:9]}, not {hand[:9]}")

    def test_a_hand_written_concept_above_a_claim_is_the_lane_head_itself(self):
        fx = self.real_commits()
        hooked = self.git_commit(fx.fixed, {"hooks/guard.sh": "echo guard\n"})
        claim = self.claim_over(hooked, {"docs/decisions/second.md": record("D-002", "second")})
        hand = self.page_over(claim, {CONCEPT_PAGE: concept_page_text(purpose="Purpose: a hand edit.\n")})
        self.assert_page_scope(hand, claim, files=[CONCEPT_PAGE])
        got = self.walked_lane_head(hand)
        self.assertEqual(got, hand, f"head_under_claims walked past a hand-written concept commit under the page subject: it named {got[:9]}, not {hand[:9]}")

    def test_a_generated_catalog_above_a_claim_is_walked_past_to_the_commit_under_the_claim(self):
        fx = self.real_commits()
        hooked = self.git_commit(fx.fixed, {"hooks/guard.sh": "echo guard\n"})
        claim = self.claim_over(hooked, {"docs/decisions/second.md": record("D-002", "second")})
        tool = self.generated_commit(claim)
        self.assert_page_scope(tool, claim, files=[merge.RECORDS_PAGE, "docs/catalog.md"])
        got = self.walked_lane_head(tool)
        self.assertEqual(got, hooked, f"head_under_claims did not walk past a generated catalog commit to the commit under the claim: it named {got[:9]}, not {hooked[:9]}")
        with self.subTest("the generator cannot run on the catalog commit"):
            self.assertEqual(merge.page_only(self.co, tool), claim, "fixture: the unproven shape of the catalog commit is not carried, so the proof below is what refuses it")
            with self.generator_mode("fail"):
                self.assertIsNone(merge.page_only(self.co, tool, proven=True), "page_only carried a catalog commit whose proof could not run: a failed proof must read as not page-only")
                with self.assertRaises(merge.Stop, msg="page_only with strict and proven did not re-raise the Stop of a catalog commit whose proof could not run") as caught:
                    merge.page_only(self.co, tool, strict=True, proven=True)
                self.assertIn("the catalog cannot be rebuilt", str(caught.exception), "the Stop does not name the catalog rebuild that failed: %s" % caught.exception)
                got = self.walked_lane_head(tool)
            self.assertEqual(got, tool, f"head_under_claims walked past a catalog commit whose proof could not run: it named {got[:9]}, not the commit itself")

    def test_a_generated_concept_above_a_claim_is_walked_past_to_the_commit_under_it(self):
        fx = self.real_commits()
        hooked = self.git_commit(fx.fixed, {"hooks/guard.sh": "echo guard\n"})
        claim = self.claim_over(hooked, {"docs/decisions/second.md": record("D-002", "second")})
        concept_store(self, "first")
        stale = self.concept_commit(claim, page=concept_page_text(), message="Add the merge pilot concept")  # the page as the generator wrote it from the first store
        concept_store(self, "second")  # the store moves on, so the block the generator writes from it changes
        tool = self.concept_commit(stale)
        self.assert_page_scope(tool, stale, files=[CONCEPT_PAGE])
        got = self.walked_lane_head(tool)
        self.assertEqual(got, stale, f"head_under_claims did not walk past a generated concept commit to the commit under it: it named {got[:9]}, not {stale[:9]}")

    def test_a_hand_edited_records_page_above_a_claim_is_walked_past_as_origin_main_does(self):  # control: green on the old code
        fx = self.real_commits()
        hooked = self.git_commit(fx.fixed, {"hooks/guard.sh": "echo guard\n"})
        claim = self.claim_over(hooked, {"docs/decisions/second.md": record("D-002", "second")})
        hand = self.page_over(claim, {merge.RECORDS_PAGE: "hand edit\n"})
        self.assert_page_scope(hand, claim)
        got = self.walked_lane_head(hand)
        self.assertEqual(got, hooked, f"head_under_claims does not walk past a hand-edited records page as origin/main does: it named {got[:9]}, not {hooked[:9]}")

    def test_a_clean_merge_over_a_hand_written_catalog_stops_the_proof_walk(self):
        fx = self.real_commits()
        hooked = self.git_commit(fx.main3, {"hooks/guard.sh": "echo guard\n"})
        hand = self.page_over(hooked, {"docs/catalog.md": "hand edit\n"})
        self.assert_page_scope(hand, hooked, files=["docs/catalog.md"])
        merged = self.merge_of_main(hand, fx.main3)
        got = self.proven_lane_head(merged)
        self.assertEqual(got, hand, f"proven_head walked past a hand-written catalog commit under the page subject: it named {got[:9]}, not {hand[:9]}")

    def test_a_clean_merge_over_a_hand_written_concept_stops_the_proof_walk(self):
        fx = self.real_commits()
        hooked = self.git_commit(fx.main3, {"hooks/guard.sh": "echo guard\n"})
        hand = self.page_over(hooked, {CONCEPT_PAGE: concept_page_text(purpose="Purpose: a hand edit.\n")})
        self.assert_page_scope(hand, hooked, files=[CONCEPT_PAGE])
        merged = self.merge_of_main(hand, fx.main3)
        got = self.proven_lane_head(merged)
        self.assertEqual(got, hand, f"proven_head walked past a hand-written concept commit under the page subject: it named {got[:9]}, not {hand[:9]}")

    def test_a_clean_merge_over_a_generated_catalog_is_walked_past_to_the_commit_under_it(self):
        fx = self.real_commits()
        hooked = self.git_commit(fx.main3, {"hooks/guard.sh": "echo guard\n"})
        tool = self.generated_commit(hooked)
        self.assert_page_scope(tool, hooked, files=[merge.RECORDS_PAGE, "docs/catalog.md"])
        merged = self.merge_of_main(tool, fx.main3)
        got = self.proven_lane_head(merged)
        self.assertEqual(got, hooked, f"proven_head did not walk past a generated catalog commit to the commit under it: it named {got[:9]}, not {hooked[:9]}")

    def test_a_clean_merge_over_a_generated_concept_is_walked_past_to_the_commit_under_it(self):
        fx = self.real_commits()
        hooked = self.git_commit(fx.main3, {"hooks/guard.sh": "echo guard\n"})
        concept_store(self, "first")
        stale = self.concept_commit(hooked, page=concept_page_text(), message="Add the merge pilot concept")  # the page as the generator wrote it from the first store
        concept_store(self, "second")
        tool = self.concept_commit(stale)
        self.assert_page_scope(tool, stale, files=[CONCEPT_PAGE])
        merged = self.merge_of_main(tool, fx.main3)
        got = self.proven_lane_head(merged)
        self.assertEqual(got, stale, f"proven_head did not walk past a generated concept commit to the commit under it: it named {got[:9]}, not {stale[:9]}")

    def test_a_clean_merge_over_a_hand_edited_records_page_is_walked_past_as_origin_main_does(self):  # control: green on the old code
        fx = self.real_commits()
        hooked = self.git_commit(fx.main3, {"hooks/guard.sh": "echo guard\n"})
        hand = self.page_over(hooked, {merge.RECORDS_PAGE: "hand edit\n"})
        self.assert_page_scope(hand, hooked)
        merged = self.merge_of_main(hand, fx.main3)
        got = self.proven_lane_head(merged)
        self.assertEqual(got, hooked, f"proven_head does not walk past a hand-edited records page as origin/main does: it named {got[:9]}, not {hooked[:9]}")


class VerifiedLine(tm.RecordsEnv):
    """The claim commit and the records-page commit each carry a Verified line (lint/check_red_run.py)."""

    def test_claim_commit_carries_a_verified_line(self):
        info = self.host.pr(7)
        tmp, wt = merge.open_worktree(self.co, info, "main")
        try:
            trailer = merge.do_claim(wt, ".github/stamp.json", "origin/main")
            sha = merge.commit_claim(wt, trailer)
            subject = sh(self.co, "git", "log", "-1", "--format=%s", sha)
            message = sh(self.co, "git", "log", "-1", "--format=%B", sha)
        finally:
            merge.drop_worktree(self.co, tmp, wt)
        self.assertEqual(subject, "Claim record numbers", "fixture: the commit is not the claim")  # scope before subject
        self.assertIn("Record-claim: ", message, "fixture: the claim commit holds no Record-claim trailer")
        self.assertRegex(message, r"(?m)^Verified: \S", "the claim commit has no Verified line:\n" + message)

    def test_page_commit_carries_a_verified_line(self):
        parent = sh(self.co, "git", "rev-parse", "origin/main")
        page = self.tool_page(parent, rebuild=False, hand="# Records\n\nwritten by the Verified line case\n")
        subject = sh(self.co, "git", "log", "-1", "--format=%s", page)
        message = sh(self.co, "git", "log", "-1", "--format=%B", page)
        self.assertEqual(subject, merge.PAGE_SUBJECT, "fixture: the commit is not the records-page commit")  # scope before subject
        self.assertRegex(message, r"(?m)^Verified: \S", "the records-page commit has no Verified line:\n" + message)


if __name__ == "__main__":
    unittest.main()
