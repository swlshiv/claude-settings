#!/usr/bin/env python3
"""Records cases of the merge tool (decision merge-split-by-family): the draft step and the confirm that leave the records
page alone, a page conflict, and the records page path's one home, moved out of merge/test_merge.py. Their bodies are unchanged. The code under test
is merge/merge.py.

Run: python3 merge/test_merge_records.py
One class: python3 merge/test_merge_records.py RecordsRebuild

The fixtures stay in merge/test_merge.py, the one home. A TestCase there is read here as `tm.<name>` and never bound by name, so this
file collects only the classes below. Helpers and constants come from test_merge by name. setUpModule stands in what test_merge's own
setUpModule stands in, so a case here cannot start `claude -p` and the ready checks read no live CPU load or disk.
"""
import ast
import json
import os
import subprocess
import sys
import unittest
import unittest.mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_merge as tm  # noqa: E402  the fixtures (merge/test_merge.py): bases and helpers, one home
from test_merge import (  # noqa: E402
    CONFIG, DEBT_TEXT, LINT_STATES, QUEUE_RULE, cpu_wait, disk_floor,
    install_model_guard, lint_body, merge, page, put_base_config, put_lf, record, sh,
    tool_sources,
)


def setUpModule():
    install_model_guard()
    cpu_wait.start_quiet()  # the stand-ins test_merge's setUpModule stands in, for the same reasons
    disk_floor.start_clear()


class ModelGuard(tm.ModelGuard):
    """Inherits the test base's model guard case (test_merge.py), so this file's setUpModule is checked by it."""


class RecordsRebuild(tm.RecordsEnv):
    """The merge tool writes no records page: CI does, on the branch `pages` (decision records-index-at-merge). A stale page stops nothing and gets
    no commit. A draft confirm is the draft step: it refuses a head that does not merge cleanly with the base tip or that holds a Record-claim,
    takes no merge lock, claims no number, pushes nothing, and marks the pull request ready. A clean merge of the base above a green head
    carries that head's proof and a relayed yes; a lane commit, an edited merge or a red run of its own does not."""
    def setUp(self):
        super().setUp()
        self.use_fake_records()

    def set_required(self, required, kinds=CONFIG["kinds"]):
        """Commit the base's config with merge.requiredChecks `required`, and give the fake host the same value: production sets the host's
        value from this config (root_host), so a case states it once and both places read it. A list is also the names the host reports.
        `kinds`: the base's stamp kinds, CONFIG's unless a case takes them off (kinds=[])."""
        put_base_config(self, json.dumps(dict(CONFIG, kinds=kinds, merge=dict(CONFIG["merge"], requiredChecks=required))))
        self.assertEqual(json.loads(self.show("main", ".github/stamp.json"))["merge"]["requiredChecks"], required, "fixture: the base does not name " + repr(required))
        self.host.required = required
        if isinstance(required, list):
            self.host.required_names = lambda: list(required)

    def rollup_reads(self, head, state="green", states=None, others=None):
        """The fake host reads `state` on `head` only, and pending on any other head: a head with no run of its own yet. A case that merges on a
        proof names the head the proof is on, so a read of any other head is a pending read here. `states`: {sha: state} for the other heads a
        case reads apart, such as a merge's own run above the green head it sits on. `others`: the state of every other head in place of pending,
        for a case whose run pushes a head it cannot name before the push (a heal's page commit). Each read lands in host.state_reads, as FakeHost's does."""
        reads = dict(states or {})
        reads[head] = state
        def read(n, sha=None, **proof):
            self.host.state_reads.append(sha)
            return reads.get(sha, others or f"pending: all-jobs-passed has no run on {(sha or '')[:9]}")
        self.host.head_state = read

    def lock_reads_in_pauses(self, stale):
        """Observe a wait's pauses: GitHub reads `stale` until the first pause, and that pause clears it, so the wait for the pushed head ends
        there. FakeHost has no pause, so the case's host takes Host.pause and Host.minute here. Each pause records whether the merge lock
        is held. -> the list of those reads, one per pause."""
        seen = []
        self.host.minute = 60
        self.host.head_override = stale

        def pause(seconds):
            seen.append(self.lock_ref())
            self.host.head_override = None
            assert len(seen) <= 50, "fixture: the wait paused more than 50 times and never ended"
        self.host.pause = pause
        return seen

    def drop_pending_record(self):
        """The head holds no pending record, so a confirm claims no number and the page is its only change to make."""
        self.drop("feat", "docs/decisions/second.md", "drop the pending decision")



    def base_merge_pushed_on(self, source, edit=None):
        """Push onto the head a merge of `source` (a ref of the second clone), as a person makes one. `edit` ({path: text}) is written into the merge
        before it is committed, so the merge's tree may differ from git's clean merge. -> the merge sha."""
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", "feat", "origin/feat")
        sh(o, "git", "merge", "-q", "--no-ff", "--no-commit", source)
        for path, text in (edit or {}).items():
            put_lf(os.path.join(o, path), text)
        sh(o, "git", "add", "-A"); sh(o, "git", "commit", "-qm", "Merge " + source); sh(o, "git", "push", "-q", "origin", "feat")
        return sh(o, "git", "rev-parse", "HEAD")

    def clean_merge_tree(self, first, second, names=False, cwd=None):
        """-> the tree id of git's clean merge of two commits, or None when they conflict. `names`: the conflicted paths instead, [] when the merge
        is clean. `cwd` defaults to the clone; the bare holds every pushed object, so a read of pushed shas needs no fetch."""
        flags = ["--name-only"] if names else []
        r = subprocess.run(["git", "merge-tree", "--write-tree", "--no-messages", *flags, first, second], cwd=cwd or self.co, capture_output=True, text=True)
        if names:
            self.assertIn(r.returncode, (0, 1), r.stderr)
            return r.stdout.split()[1:] if r.returncode == 1 else []
        return r.stdout.split()[0] if r.returncode == 0 else None

    def assert_merge_shape(self, live, first, second, clean):
        """Scope before subject (P7): `live` is a merge of `first` then `second`. Its tree is git's clean merge of the two when `clean`, and is not when not."""
        sh(self.co, "git", "fetch", "-q", "origin")
        self.assertEqual(sh(self.co, "git", "rev-list", "--parents", "-n", "1", live).split()[1:], [first, second],
                         "fixture: the head is not a merge of the relayed head and the second parent")
        merged = self.clean_merge_tree(first, second)
        self.assertIsNotNone(merged, "fixture: git cannot merge the two parents cleanly")
        tree = sh(self.co, "git", "rev-parse", f"{live}^{{tree}}")
        if clean:
            self.assertEqual(tree, merged, "fixture: the merge's tree is not git's clean merge")
        else:
            self.assertNotEqual(tree, merged, "fixture: the merge's tree is git's clean merge, so the edit did not change it")

    def assert_healed_merge(self, out, main_tip, head):
        """The one confirm merged the head: the merge's second parent holds the base tip and the head the run started from, main's page is
        current, and the run claimed no number and waited on no check."""
        self.assertTrue(getattr(self.host, "merged", False), out)
        healed = self.rev("origin/main^2")  # deleteBranch removes feat, so the merge's second parent is the pushed head
        ancestors = sh(self.co, "git", "rev-list", healed).split()
        self.assertIn(main_tip, ancestors, "the merged head does not hold the base tip that the heal merged in")
        self.assertIn(head, ancestors, "the merged head does not hold the head the run started from")
        self.assertEqual(self.show("main", merge.RECORDS_PAGE), page("gap-one").strip(), "main's page is not current after the merge")
        self.assertEqual(self.claims(), 0, "claimed a number for a page heal")
        self.assertEqual(self.host.waits, [], "the one confirm waited on a check")






    # Ruling (owner, 15:36 CST Nov 23, 2026, option a): no cap on stacked clean merges of main above a proven head, on either path. A busy main
    # never forces a second full CI run: main's own run after the merge is the net. The live head's own run decides only when it is red or unread.






    def test_a_queue_claim_under_none_waits_for_its_pushed_head_with_the_lock_released(self):
        # The no_ci claim path: the pending record makes the confirm push a claim, and under none nothing runs on it,
        # so the wait for the pushed claim is the whole wait. Under a queue rule the lock is held only for the enqueue span (the queue read,
        # the merge-trees and the enqueue call): not while the claim is made, not around its push, not during the wait. It is held at the
        # queue read and at the enqueue (owner, 17:00 CST Dec 12, 2026).
        self.host.queue = QUEUE_RULE
        self.set_required("none")
        stale = self.head()  # the head before the claim: GitHub shows it until the wait's first pause
        seen = self.lock_reads_in_pauses(stale)
        held_at_claim, held_at_push, held_at_enqueue = [], [], []
        real_claim = merge.do_claim
        def claim_probe(*a, **k):  # the claim commit, made before its push: the lock must not be held while it is made
            held_at_claim.append(self.lock_ref())
            return real_claim(*a, **k)
        self.host.on_claim = lambda: held_at_push.append(self.lock_ref())  # fires right after the claim push, with no lock held
        self.host.on_enqueue = lambda: held_at_enqueue.append(self.lock_ref())
        with unittest.mock.patch.object(merge, "do_claim", claim_probe):
            rc, out = self.run_merge_once("7", "--confirm")  # one run: pushes the claim, waits for it, enqueues the claimed head
        self.assertTrue(seen, "scope: no wait paused, so the lock was never read inside one:\n" + out)
        self.assertTrue(held_at_claim, "scope: no claim was made, so the lock was never read during one:\n" + out)
        self.assertEqual(held_at_claim, [False], "the merge lock was held while the claim was made:\n" + out)
        self.assertEqual(held_at_push, [False], "the merge lock was held around the pushed claim:\n" + out)
        self.assertEqual(seen, [False] * len(seen), "the merge lock was held while the pushed claim was waited for:\n" + out)
        self.assertEqual(rc, 0, "the claimed head under a merge_queue rule was refused:\n" + out)
        self.assertEqual(self.host.queue_lock, [True], "the queue was not read once, under the merge lock: the clash read belongs in the enqueue span:\n" + out)
        self.assertEqual(held_at_enqueue, [True], "the enqueue of the claimed head ran without the merge lock: a queue run holds it around the enqueue call")



    # Ruling 22e (owner, 11:02 CST Dec 1, 2026, "approved"): a conflict on docs/records.md alone is repaired on the head and keeps its proof.
    def gap(self, name):
        """The text of debt `name`, so each debt is its own file."""
        return DEBT_TEXT.replace("Gap one", f"Gap {name}")


    # A lane-lint PASS on the live head lifts the pending run of the proven head under it. The live head's own run is then never read, so a red
    # or unread own run does not refuse a clean merge of main or a page-only heal. Decision merge-needs-current-base.






    def test_a_ready_pr_with_kinds_and_nothing_to_claim_merges_a_stale_page_as_it_stands(self):
        # CI writes the records page (decision records-index-at-merge), so a stale page on a ready head refuses nothing and adds no commit.
        self.set_required(["checks"])
        self.drop("feat", "docs/decisions/second.md", "drop the pending decision")
        self.on("feat", {"docs/records.md": page("ghost")})  # a page that names a debt nobody has
        before = self.head()
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.rev("origin/main^2"), before, "the merged head is not the lane's own head:\n" + out)
        self.assertTrue(getattr(self.host, "merged", False), out)




    def test_prepare_pushes_no_commit_when_the_page_is_stale(self):
        self.kinds_off()
        self.on("feat", {"docs/records.md": page("ghost")})  # a page that names a debt nobody has
        before = self.head()
        rc, out = self.draft_confirm()
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.head(), before, "the draft step pushed a commit for a stale records page:\n" + out)
    def subject(self, sha):
        return sh(self.co, "git", "log", "-1", "--format=%s", sha)



    def test_prepare_a_refused_ready_prints_one_line_and_pushes_nothing(self):
        self.kinds_off()
        self.on("feat", {"debts/gap-one.md": DEBT_TEXT})
        self.host.ready_refuse = "the host refused the change to ready"
        before = self.head()
        rc, out = self.draft_confirm()
        self.assertEqual(rc, 0, out)
        told = [l for l in out.splitlines() if "mark" in l.lower() and "ready" in l.lower()]
        self.assertEqual(len(told), 1, out)
        self.assertEqual(self.head(), before, "the draft step pushed a commit:\n" + out)
        self.assertEqual(self.host.readies, [7], "the draft step did not ask the host once to mark the draft ready:\n" + out)
        self.assertTrue(self.host.draft, "the refused ready cleared the draft flag")
        self.assertFalse(getattr(self.host, "merged", False), out)








    def main_merged_in_above_green_head(self, merges=1):
        """A green proven head with its page current, then main merged in as git's clean merge `merges` times. Each main change is a file with no
        record, so the page stays current on every merge result, and each merge stacks on the one before it. -> (the proven head, the live head)."""
        self.set_required(["all-jobs-passed"])
        self.drop_pending_record()
        self.on("feat", {"docs/records.md": page()})  # current on the head's own debts
        proven = self.head()
        below = proven
        for k in range(merges):
            self.on("main", {f"unrelated-{k}.txt": f"main change {k}, with no record\n"}, "untooled push")
            self.base_merge_pushed_on("origin/main")
            sh(self.co, "git", "fetch", "-q", "origin")
            self.assert_merge_shape(self.head(), below, self.rev("origin/main"), clean=True)
            below = self.head()
        return proven, below
    def test_a_clean_main_merge_above_a_green_head_refuses_on_its_own_red_run(self):
        # Ruling R1 (owner, 10:49 CST Nov 23, 2026): the clean merge of main rides the proof of the head under it, and no second run is waited on.
        # A run that finished red on the merge itself still refuses: the green parent does not cover it.
        proven, live = self.main_merged_in_above_green_head()
        self.rollup_reads(proven, states={live: "red: all-jobs-passed: fail"})
        refs_before = self.refs()
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertFalse(getattr(self.host, "merged", False), "merged a clean main merge whose own run finished red, on its parent's proof:\n" + out)
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.refs(), refs_before, "pushed over a clean main merge whose own run finished red:\n" + out)
        self.assertIn("red: all-jobs-passed", out, "the refusal does not name the red own run of the clean merge:\n" + out)
    def test_a_pending_own_run_on_a_clean_main_merge_carries_the_green_parent(self):
        # Ruling R1 (owner, 10:49 CST Nov 23, 2026): no second full run. A clean merge of main whose own run is still pending merges on its parent's proof.
        proven, live = self.main_merged_in_above_green_head()
        self.rollup_reads(proven, states={live: "pending: all-jobs-passed"})
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(rc, 0, "a clean main merge with its own run pending did not merge on its parent's proof:\n" + out)
        self.assertTrue(getattr(self.host, "merged", False), out)
        self.assertEqual(self.host.waits, [], "waited on the merge's own pending run:\n" + out)
    def test_one_clean_main_merge_with_no_run_of_its_own_carries_the_green_parent(self):
        # Ruling R1 (owner, 10:49 CST Nov 23, 2026): the one clean merge of main the ruling names carries the proof of its parent.
        proven, live = self.main_merged_in_above_green_head(merges=1)
        self.rollup_reads(proven)
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(rc, 0, "one clean main merge above a green head did not merge on its parent's proof:\n" + out)
        self.assertTrue(getattr(self.host, "merged", False), out)
    def test_two_clean_main_merges_stacked_above_a_green_head_carry_the_proof(self):
        # The live head has no run of its own yet, so the green head under both stacked merges of main is the proof, and no run is waited on.
        proven, live = self.main_merged_in_above_green_head(merges=2)
        self.rollup_reads(proven)
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(rc, 0, "two clean main merges stacked above a green head did not merge on the head's proof:\n" + out)
        self.assertTrue(getattr(self.host, "merged", False), out)
        self.assertEqual(self.host.waits, [], "waited on a stacked merge's own run instead of merging on the head's proof:\n" + out)
    def test_three_clean_main_merges_stacked_above_a_green_head_carry_the_proof(self):
        proven, live = self.main_merged_in_above_green_head(merges=3)
        self.rollup_reads(proven)
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(rc, 0, "three clean main merges stacked above a green head did not merge on the head's proof:\n" + out)
        self.assertTrue(getattr(self.host, "merged", False), out)
        self.assertEqual(self.host.waits, [], "waited on a stacked merge's own run instead of merging on the head's proof:\n" + out)
    def test_a_relayed_yes_holds_over_two_stacked_clean_main_merges_with_the_live_run_pending(self):
        # The relayed yes names the proven head. The stacked merges of main above it hold the yes, and the proof is the proven head's green run.
        proven, live = self.main_merged_in_above_green_head(merges=2)
        self.rollup_reads(proven)
        rc, out = self.run_merge_once("7", "--confirm", "--head", proven)
        self.assertEqual(rc, 0, "a relayed yes did not hold over two stacked clean main merges with the live run pending:\n" + out)
        self.assertTrue(getattr(self.host, "merged", False), out)
        self.assertEqual(self.host.waits, [], "waited on a stacked merge's own run instead of merging on the relayed head's proof:\n" + out)
    def test_a_relayed_yes_holds_over_three_stacked_clean_main_merges_with_the_live_run_pending(self):
        proven, live = self.main_merged_in_above_green_head(merges=3)
        self.rollup_reads(proven)
        rc, out = self.run_merge_once("7", "--confirm", "--head", proven)
        self.assertEqual(rc, 0, "a relayed yes did not hold over three stacked clean main merges with the live run pending:\n" + out)
        self.assertTrue(getattr(self.host, "merged", False), out)
        self.assertEqual(self.host.waits, [], "waited on a stacked merge's own run instead of merging on the relayed head's proof:\n" + out)
    def test_a_red_own_run_on_two_stacked_clean_main_merges_still_refuses(self):
        # The merge under the live head reads green, so the refusal is the live head's own red run, as it is on one merge.
        proven, live = self.main_merged_in_above_green_head(merges=2)
        self.rollup_reads(proven, states={self.rev(f"{live}^"): "green", live: "red: all-jobs-passed: fail"})
        refs_before = self.refs()
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertFalse(getattr(self.host, "merged", False), "merged two stacked clean main merges whose live run finished red, on the head's proof:\n" + out)
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.refs(), refs_before, "pushed over two stacked clean main merges whose live run finished red:\n" + out)
        self.assertIn("red: all-jobs-passed", out, "the refusal does not name the red own run of the live head:\n" + out)
    def test_an_unread_own_run_on_two_stacked_clean_main_merges_refuses_as_unknown(self):
        proven, live = self.main_merged_in_above_green_head(merges=2)
        self.rollup_reads(proven, states={self.rev(f"{live}^"): "green", live: "unknown (the read of the merge's checks failed: HTTP 500)"})
        refs_before = self.refs()
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertFalse(getattr(self.host, "merged", False), "merged two stacked clean main merges whose live run was unread, on the head's proof:\n" + out)
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.refs(), refs_before, "pushed over two stacked clean main merges whose live run was unread:\n" + out)
        self.assertIn("unknown", out, "the refusal does not name the unread own run of the live head:\n" + out)
    def test_an_edited_main_merge_under_a_clean_one_does_not_carry_the_proof(self):
        # The walk stops at a merge of main that is not git's clean merge, even with a clean merge stacked above it: that merge is a commit no run read.
        self.set_required(["all-jobs-passed"])
        self.drop_pending_record()
        self.on("feat", {"docs/records.md": page()})
        proven = self.head()
        self.on("main", {"unrelated-0.txt": "main change 0, with no record\n"}, "untooled push")
        self.base_merge_pushed_on("origin/main", edit={"edited.txt": "a line the proven head never had\n"})
        edited = self.head()
        self.assert_merge_shape(edited, proven, self.rev("origin/main"), clean=False)
        self.on("main", {"unrelated-1.txt": "main change 1, with no record\n"}, "untooled push")
        live = self.base_merge_pushed_on("origin/main")
        self.assert_merge_shape(live, edited, self.rev("origin/main"), clean=True)
        self.rollup_reads(proven)  # green on the proven head, pending on the edited merge and on the clean merge above it
        refs_before = self.refs()
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertFalse(getattr(self.host, "merged", False), "merged a clean main merge stacked above an edited one, on the proven head:\n" + out)
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.refs(), refs_before, "pushed over a clean main merge stacked above an edited one:\n" + out)
        self.assertIn("not green", out, "refused for another cause than the edited merge's own run:\n" + out)
    def test_a_lane_commit_above_a_clean_main_merge_does_not_carry_the_proof(self):
        # The walk stops at a commit this tool did not make, however many clean merges of main sit below it.
        proven, live = self.main_merged_in_above_green_head(merges=1)
        self.rollup_reads(proven)
        self.on("feat", {"lane-note.txt": "an ordinary lane commit above the clean merge of main\n"}, "lane commit")
        sh(self.co, "git", "fetch", "-q", "origin")
        self.assertEqual(len(sh(self.co, "git", "rev-list", f"{live}..origin/feat").split()), 1, "fixture: the lane commit is not the only commit above the clean merge")
        refs_before = self.refs()
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertFalse(getattr(self.host, "merged", False), "merged a lane commit above a clean main merge on the proven head:\n" + out)
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.refs(), refs_before, "pushed over a lane commit above a clean main merge:\n" + out)
        self.assertIn("not green", out, "refused for another cause than the lane commit's own run:\n" + out)
    def test_an_unread_own_run_on_a_clean_main_merge_refuses_as_unknown(self):
        # A merge's own run the tool could not read is unknown: the green parent does not stand in for it, and nothing is pushed or merged.
        proven, live = self.main_merged_in_above_green_head()
        self.rollup_reads(proven, states={live: "unknown (the read of the merge's checks failed: HTTP 500)"})
        refs_before = self.refs()
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertFalse(getattr(self.host, "merged", False), "merged a clean main merge whose own run was unread, on its parent's proof:\n" + out)
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.refs(), refs_before, "pushed over a clean main merge whose own run was unread:\n" + out)
        self.assertIn("unknown", out, "the refusal does not name the unread own run:\n" + out)
    def lint_carried_head(self, live_state):
        """A proven head whose run reads pending, with the live head above it carried by one clean merge of main. The live head's own run reads `live_state`, and a lane-lint PASS names the live head. -> (the proven head, the live head)."""
        proven, live = self.main_merged_in_above_green_head()
        self.host.issue_comments = lambda since: ({}, {7: [lint_body(live)]}, {}, {})  # the lane-lint PASS on the live head, as the comment read gives it
        self.rollup_reads(proven, "pending: all-jobs-passed", states={live: live_state})
        return proven, live
    def test_a_lint_pass_over_a_pending_proof_refuses_a_clean_main_merge_on_its_own_red_run(self):
        self.lint_carried_head("red: all-jobs-passed: fail")
        refs_before = self.refs()
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertFalse(getattr(self.host, "merged", False), "merged a clean main merge whose own run finished red, on a lane-lint PASS:\n" + out)
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.refs(), refs_before, "pushed over a clean main merge whose own run finished red:\n" + out)
        self.assertIn("red: all-jobs-passed", out, "the refusal does not name the red own run of the clean merge:\n" + out)
    def test_a_lint_pass_over_a_pending_proof_refuses_a_clean_main_merge_with_its_own_run_unread(self):
        self.lint_carried_head("unknown (the read of the merge's checks failed: HTTP 500)")
        refs_before = self.refs()
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertFalse(getattr(self.host, "merged", False), "merged a clean main merge whose own run was unread, on a lane-lint PASS:\n" + out)
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.refs(), refs_before, "pushed over a clean main merge whose own run was unread:\n" + out)
        self.assertIn("unknown", out, "the refusal does not name the unread own run of the clean merge:\n" + out)
    def test_a_lint_pass_over_a_pending_proof_merges_a_clean_main_merge_with_its_own_run_pending(self):
        self.lint_carried_head("pending: all-jobs-passed")
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(rc, 0, "a lane-lint PASS on the live head did not merge a clean main merge above a pending proof:\n" + out)
        self.assertTrue(getattr(self.host, "merged", False), out)
        self.assertEqual(self.host.waits, [], "waited on the merge's own pending run instead of merging on the PASS:\n" + out)
    def test_under_none_a_merge_of_a_commit_main_never_got_refuses_the_relayed_yes(self):
        # The tree is git's clean merge, so only the second parent tells this merge apart: a base merge's second parent is on main.
        self.set_required("none")
        self.drop_pending_record()
        self.on("feat", {"docs/records.md": page()})  # current for the head's own debts, so only the relayed yes can refuse the merge
        relayed = self.head()
        o = self.other
        sh(o, "git", "fetch", "-q", "origin"); sh(o, "git", "checkout", "-q", "-B", "side", "origin/main")
        put_lf(os.path.join(o, "side.txt"), "a commit off main that main never got\n")
        sh(o, "git", "add", "-A"); sh(o, "git", "commit", "-qm", "side work")
        side = sh(o, "git", "rev-parse", "HEAD")
        live = self.base_merge_pushed_on("side")
        self.assert_merge_shape(live, relayed, side, clean=True)
        self.assertNotIn(side, sh(self.co, "git", "rev-list", "origin/main").split(), "fixture: the second parent is on main")
        refs_before = self.refs()
        rc, out = self.run_merge_once("7", "--confirm", "--head", relayed)
        self.assertFalse(getattr(self.host, "merged", False), "under none a merge of a commit main never got carried a relayed yes:\n" + out)
        self.assertIn("so that yes does not cover it", out, "under none a relayed yes covered a merge whose second parent is not on main:\n" + out)
        self.assertEqual(self.refs(), refs_before, "under none a merge of a commit main never got was pushed over on a relayed yes")
        self.assertEqual(rc, 1, out)
    def test_under_none_an_edited_base_merge_refuses_the_relayed_yes(self):
        # The second parent is on main, so only the tree tells this merge apart: an edit the relayed yes did not see is not git's clean merge.
        self.set_required("none")
        self.drop_pending_record()
        self.on("feat", {"docs/records.md": page()})  # current for the head's own debts, so only the relayed yes can refuse the merge
        relayed = self.head()
        self.main_moves()
        main_tip = self.head("main")
        live = self.base_merge_pushed_on("origin/main", edit={"edited.txt": "a line the relayed yes never saw\n"})
        self.assert_merge_shape(live, relayed, main_tip, clean=False)
        refs_before = self.refs()
        rc, out = self.run_merge_once("7", "--confirm", "--head", relayed)
        self.assertFalse(getattr(self.host, "merged", False), "under none an edited base merge carried a relayed yes to a merge:\n" + out)
        self.assertIn("so that yes does not cover it", out, "under none a relayed yes covered an edited base merge:\n" + out)
        self.assertEqual(self.refs(), refs_before, "under none an edited base merge was pushed over on a relayed yes")
        self.assertEqual(rc, 1, out)
    def test_main_gaining_an_unrelated_change_after_the_claim_merges_on_the_clean_merge(self):
        # Rule M3: main's new commit touches no path the head changes, so the merge of the two is clean and the green run stands.
        self.claim_head({"debts/gap-one.md": DEBT_TEXT})  # resumed, so the proof is read on it
        self.host.on_claim = lambda: self.on("main", {"notes.txt": "unrelated\n"}, "untooled push")
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)
        self.assertNotIn("reverted", out)
        self.assertTrue(getattr(self.host, "merged", False), out)
    def test_the_preview_on_a_non_default_base_says_nothing_about_the_page(self):
        # The records line sits inside the default-branch block of preview(), so a pull request
        # into another base prints no page line, and confirm does not rebuild there either.
        sh(self.other, "git", "fetch", "-q", "origin")
        sh(self.other, "git", "push", "-q", "origin", "origin/main:refs/heads/integ")
        self.host.base = "integ"
        self.on("feat", {"debts/gap-one.md": DEBT_TEXT})
        before = self.refs()
        rc, out = self.run_merge("7")
        self.assertEqual(rc, 0, out)
        for line in [l for l in out.splitlines() if l.startswith("  records:")]:
            self.assertNotIn("rebuild", line)
        self.assertEqual(self.refs(), before)
    def test_prepare_refuses_a_head_that_does_not_hold_the_base_tip(self):
        self.on("feat", {"debts/gap-one.md": DEBT_TEXT})
        self.main_debt_conflicts()  # main moves on with a conflicting debt: the head does not hold its tip, and the merge conflicts
        before = (self.head(), self.head("main"))
        rc, out = self.draft_confirm()
        self.assertNotEqual(rc, 0, out)
        self.assertIn("BEHIND", out)
        self.assertEqual((self.head(), self.head("main")), before, "pushed on a refusal")
        self.assertEqual(self.host.readies, [], "marked ready on a refusal")
        self.assertFalse(getattr(self.host, "merged", False), out)
    def test_prepare_claims_no_record_numbers(self):
        # The pending decision on the head stays pending: claims are made at a ready confirm, never on the draft step.
        self.on("feat", {"debts/gap-one.md": DEBT_TEXT})
        before = self.head()
        rc, out = self.draft_confirm()
        self.assertEqual(rc, 0, out)
        after = self.head()
        self.assertEqual(after, before, "the draft step pushed a commit:\n" + out)
        self.assertIn("id: pending", self.show("feat", "docs/decisions/second.md"))
        self.assertEqual(self.host.readies, [7], "the draft step did not mark the draft ready:\n" + out)
    def test_prepare_draft_confirm_never_calls_merge_on_any_path(self):
        # One repo, two draft confirms in turn: a head the step marks ready, and a head behind main. On each, merge is never called and nothing is pushed.
        self.kinds_off()
        self.on("feat", {"debts/gap-one.md": DEBT_TEXT})
        asked = self.spy_merge()
        before = self.head()
        rc, out = self.draft_confirm()
        self.assertEqual(rc, 0, "stale page: " + out)
        self.assertEqual(self.head(), before, "stale page: the draft step pushed")
        self.assertEqual(asked, [], "stale page: merge was called")
        self.assertEqual(self.host.pr_state, "OPEN")
        self.main_debt_conflicts()  # main moves on with a conflicting debt: the head is behind it
        rc, out = self.draft_confirm()
        self.assertNotEqual(rc, 0, "BEHIND: " + out)
        self.assertIn("BEHIND", out)
        self.assertEqual(asked, [], "BEHIND: merge was called")
        self.assertEqual(self.host.pr_state, "OPEN")
    def test_prepare_goes_on_when_the_base_moved_by_a_clean_merge(self):
        self.kinds_off()
        self.on("feat", {"debts/gap-one.md": DEBT_TEXT})
        self.on("main", {"notes.txt": "unrelated\n"}, "untooled push")  # the head lacks the base tip; the merge of the two is clean, so the green run stands (M3)
        before = self.head()
        rc, out = self.draft_confirm()
        self.assertEqual(rc, 0, out)
        self.assertIn("The green run stands", out)
        self.assertNotIn("BEHIND", out)
        self.assertEqual(self.head(), before, "the draft step pushed a commit:\n" + out)
        self.assertEqual(self.host.readies, [7], "the draft step did not mark the draft ready:\n" + out)
    def test_prepare_says_unknown_not_behind_when_the_base_cannot_be_read(self):
        self.kinds_off()
        self.on("feat", {"debts/gap-one.md": DEBT_TEXT})
        before = self.head()
        why = "cannot read whether 0123456789 holds origin/main, so the run cannot be proved current: boom"
        with unittest.mock.patch.object(merge, "holds_base", return_value=(why, None)):
            rc, out = self.draft_confirm()
        self.assertNotEqual(rc, 0, out)
        self.assertIn("UNKNOWN: " + why, out)
        self.assertNotIn("BEHIND", out)
        self.assertEqual(self.head(), before, "pushed on a refusal")
        self.assertEqual(self.host.readies, [], "marked ready on a refusal")
    def test_prepare_behind_names_the_remedy_once(self):
        self.on("feat", {"debts/gap-one.md": DEBT_TEXT})
        self.main_debt_conflicts()
        rc, out = self.draft_confirm()
        self.assertNotEqual(rc, 0, out)
        self.assertIn("BEHIND: ", out)
        self.assertEqual(out.count("Merge main into"), 1, out)
    def test_prepare_refuses_a_head_that_holds_a_record_claim(self):
        # A page commit on top of a claim would hide the claim from the ready confirm, which then claims again.
        self.kinds_off()
        self.on("feat", {"debts/gap-one.md": DEBT_TEXT, "docs/decisions/second.md": record("D-002", "second")},
                "Claim record numbers\n\nRecord-claim: D-002")
        before = self.head()
        rc, out = self.draft_confirm()
        self.assertNotEqual(rc, 0, out)
        self.assertEqual(len([l for l in out.splitlines() if "Record-claim" in l]), 1, out)
        self.assertNotIn("Traceback", out)
        self.assertEqual(self.head(), before, "pushed a page commit on top of the claim")
        self.assertEqual(self.host.readies, [], "marked ready on a refusal")
    def test_prepare_under_the_lock_releases_it_before_the_draft_step(self):
        # A PR that turns draft once the lock is held: confirm releases the lock before the draft step, so the draft step's ready call runs
        # with no lock held and no before_wait. The CPU wait has no time cap, so none may run under the lock.
        # No debt and a current page: a push would withhold the mark this case needs, and the mark is what the ready call makes.
        self.kinds_off()
        self.on("feat", {merge.RECORDS_PAGE: page()})
        lock = merge.GitLock(self.co, now=lambda: self.now, pause=lambda s: None)
        self.turn_draft_once_locked(lock)
        real_ready, seen, held = self.host.ready, [], []
        def ready(n):
            seen.append(self.host.before_wait)
            held.append(self.lock_ref())
            return real_ready(n)
        self.host.ready = ready
        rc, out = self.run_merge("7", "--confirm", lock=lock)
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.host.readies, [7], out)  # the draft step readies once: the merge run's head is ready already
        self.assertEqual(seen, [None], "the draft step's ready call ran with a before_wait, not None: %s" % (seen,))
        self.assertEqual(held, [False], "the merge lock was held when the draft step's ready call ran: %s" % (held,))
        self.assertFalse(self.lock_ref(), "the lock was not released")
        self.assertFalse(getattr(self.host, "merged", False), "the draft run that marked ready also merged: " + out)
        rc, out = self.run_merge("7", "--confirm")  # the next run merges the head the mark left
        self.assertEqual(rc, 0, out)
        self.assertTrue(getattr(self.host, "merged", False), out)
    def test_no_merge_lock_is_held_during_the_draft_steps_cpu_wait(self):
        # The draft step's ready checks wait on the CPU first, with no time cap, so the merge lock must be released before that wait.
        self.kinds_off(ready_checks=["check invariants"])
        self.on("feat", {"debts/gap-one.md": DEBT_TEXT})
        lock = merge.GitLock(self.co, now=lambda: self.now, pause=lambda s: None)
        self.turn_draft_once_locked(lock)
        waits = []
        def wait(caller, *args, **kwargs):
            waits.append((caller, self.lock_ref()))
        with unittest.mock.patch.object(merge, "ci_job_run", return_value=LINT_STATES["fail"]), cpu_wait.patched(wait):
            rc, out = self.run_merge("7", "--confirm", lock=lock)
        ready = [locked for caller, locked in waits if caller == "ready-checks"]
        self.assertEqual(len(ready), 1, "setup: the draft step did not wait for the CPU once, as ready-checks: %s\n%s" % (waits, out))
        self.assertEqual(ready, [False], "the merge lock was held while the draft step waited for the CPU: %s" % (waits,))
    def test_the_draft_preview_says_confirm_refuses_a_head_that_holds_a_claim(self):
        # The ready preview says a run resumes at the wait. On a draft, --confirm refuses that head, and the preview must agree.
        self.claim_head()
        out = self.draft_preview()
        claim = self.preview_line(out, "claim")
        self.assertIn("already claimed (D-002)", claim, out)  # precondition: the head holds the claim
        self.assertIn("refuses", claim, out)
        before = self.head()
        rc, out = self.draft_confirm()
        self.assertNotEqual(rc, 0, out)
        self.assertEqual(self.head(), before, "pushed on a refusal")
    def test_the_draft_preview_of_a_claim_head_with_ready_checks_says_run_the_draft_first(self):
        block = dict(CONFIG["merge"], readyChecks=["check invariants"])
        put_base_config(self, json.dumps(dict(CONFIG, merge=block)))  # the config first: a merge after the claim would hide its trailer
        self.claim_head()
        out = self.draft_preview()
        claim = self.preview_line(out, "claim")
        self.assertIn("already claimed (D-002)", claim, out)  # precondition: the head holds the claim
        self.assertIn("--confirm` on the draft first", claim, out)


class RecordsRebuildReal(tm.RecordsEnv):
    """The same seam with the real generator, lint/hook_catalog.py, as merge.RECORDS defaults to it."""

    def generated(self, ref):
        """The page the real generator writes for the tree at ref, made in a scratch worktree that is removed again."""
        self.rev(ref)  # fetches origin first
        wt = os.path.join(self.t, "gen")
        sh(self.co, "git", "worktree", "add", "-q", "--detach", wt, ref)
        try:
            sh(wt, sys.executable, merge.RECORDS, "--root", wt)
            with open(os.path.join(wt, "docs", "records.md"), encoding="utf-8") as f:
                return f.read().strip()
        finally:
            sh(self.co, "git", "worktree", "remove", "--force", wt)
    def test_a_conflict_on_another_file_still_refuses_and_reverts(self):
        # A conflict on a file must stop the merge. This blocks a blanket
        # -X ours or -X theirs that would silence every conflict.
        self.claim_head({"debts/gap-one.md": DEBT_TEXT, "notes.txt": "head side\n"})
        before = self.head()
        self.in_wait(lambda: self.on("main", {"notes.txt": "main side\n"}, "a note on main"))
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 1, out)
        self.assertIn("conflicts in notes.txt", out)
        self.assertIn("reverted", out)
        self.assertFalse(getattr(self.host, "merged", False), out)
        self.assertEqual(sh(self.co, "git", "diff", "--stat", f"{before}^", "origin/feat"), "")  # the resumed claim is the head commit, so the revert leaves its parent's tree
        self.assertFalse(self.lock_ref())
        self.assertEqual(self.worktrees(), 1)


class RecordsScope(tm.RecordsEnv):
    """The real generator, lint/hook_catalog.py. merge.py runs it on every root, so a root with catalog parts must merge, and
    its merge commit may carry the records page alone (the records-only mode, RECORDS_ONLY). The whole
    generator must not refuse a root with hooks/ and no settings.json, nor write docs/catalog.md into the merge."""
    def test_a_page_edited_on_both_sides_with_no_records_stops_the_merge(self):
        # The generator writes nothing here, so the page with conflict markers would be committed and merged.
        self.kinds_off()
        self.on("main", {"docs/records.md": "records\n- base\n"}, "a hand-written page")
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", "feat", "origin/feat")
        sh(o, "git", "merge", "-q", "--no-edit", "origin/main")
        put_lf(os.path.join(o, "docs", "records.md"), "records\n- head\n")
        sh(o, "git", "add", "-A"); sh(o, "git", "commit", "-qm", "the head edits the page"); sh(o, "git", "push", "-q", "origin", "feat")
        self.in_wait(lambda: self.on("main", {"docs/records.md": "records\n- main\n"}, "main edits the page"))
        before = self.head()
        rc, out = self.run_merge("7", "--confirm")
        self.assertNotIn("<<<<<<<", self.show("main", "docs/records.md"))  # the defect: markers reach main
        self.assertEqual(rc, 1, out)
        lines = [l for l in out.splitlines() if l.startswith("merge: ") and "conflict" in l and "records" in l]
        self.assertTrue(lines, out)
        self.assertFalse(getattr(self.host, "merged", False), out)
        self.assertEqual(self.head(), before)  # nothing pushed to feat
        self.assertFalse(self.lock_ref())
        self.assertEqual(self.worktrees(), 1)

    def test_a_page_edited_on_both_sides_with_nine_char_markers_stops_the_merge(self):
        # The heal must not look for seven-character markers only: a page with nine-character markers passes that look.
        self.kinds_off()
        self.on("main", {".gitattributes": "docs/records.md conflict-marker-size=9\n", "docs/records.md": "records\n- base\n"},
                "a hand-written page, nine-character markers")
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", "feat", "origin/feat")
        sh(o, "git", "merge", "-q", "--no-edit", "origin/main")
        self.assertIn("conflict-marker-size: 9", sh(o, "git", "check-attr", "conflict-marker-size", "--", "docs/records.md"))  # the precondition
        put_lf(os.path.join(o, "docs", "records.md"), "records\n- head\n")
        sh(o, "git", "add", "-A"); sh(o, "git", "commit", "-qm", "the head edits the page"); sh(o, "git", "push", "-q", "origin", "feat")
        self.in_wait(lambda: self.on("main", {"docs/records.md": "records\n- main\n"}, "main edits the page"))
        before = self.head()
        rc, out = self.run_merge("7", "--confirm")
        self.assertNotIn("<<<<<<<", self.show("main", "docs/records.md"), "the defect: nine-character markers reach main")
        self.assertEqual(rc, 1, out)
        lines = [l for l in out.splitlines() if l.startswith("merge: ") and "conflict" in l and "records" in l]
        self.assertTrue(lines, out)
        self.assertFalse(getattr(self.host, "merged", False), out)
        self.assertEqual(self.head(), before)  # nothing pushed to feat
        self.assertFalse(self.lock_ref())
        self.assertEqual(self.worktrees(), 1)

    def delete_edit_setup(self, head_files=None, generated=False, trailer=False, lane_heals=False):
        """The page is in the base. The head edits it: by hand, or, when generated, to the generator's own output for the head's
        debts (head_files are written first, so the generator sees them). Then main deletes it. trailer adds the Drops-lines
        trailer on the head's commit. lane_heals: main deletes it before the run, so the lane heals against that drop (lane_heal)
        before the confirm; otherwise main deletes it during the run's first head read."""
        self.kinds_off()
        self.on("main", {"docs/records.md": "records\n- base\n"}, "a hand-written page")
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", "feat", "origin/feat")
        sh(o, "git", "merge", "-q", "--no-edit", "origin/main")
        for rel, text in (head_files or {}).items():
            put_lf(os.path.join(o, rel), text)
        if generated:
            sh(o, sys.executable, merge.RECORDS, "--root", o, "--records-only")
        else:
            put_lf(os.path.join(o, "docs", "records.md"), "records\n- head\n")
        msg = ["-m", "the head edits the page"] + (["-m", "Drops-lines: docs/records.md -- a generated page, rebuilt by the generator"] if trailer else [])
        sh(o, "git", "add", "-A"); sh(o, "git", "commit", "-q", *msg); sh(o, "git", "push", "-q", "origin", "feat")
        if lane_heals:
            self.drop("main", "docs/records.md", "main drops the page")  # before the run: the lane merges this drop, then the confirm reads it
        else:
            self.in_wait(lambda: self.drop("main", "docs/records.md", "main drops the page"))

    def lane_heal(self):
        """The lane's heal, before the confirm: merge origin/main into feat, rebuild the page, commit the merge and push it. main deleted
        the page and the head edited it, so the merge conflicts on the page alone, and the generator's rebuild resolves it. -> the pushed sha."""
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", "feat", "origin/feat")
        merged = subprocess.run(["git", "merge", "--no-edit", "origin/main"], cwd=o, capture_output=True, text=True)
        self.assertNotEqual(merged.returncode, 0, "the merge of main did not conflict, so there is no page to heal")  # scope before subject
        self.assertEqual(sh(o, "git", "diff", "--name-only", "--diff-filter=U"), "docs/records.md", "the merge conflicts on more than the page")
        sh(o, sys.executable, merge.RECORDS, "--root", o, "--records-only")
        sh(o, "git", "add", "-A"); sh(o, "git", "commit", "-q", "-m", "Merge main into feat")
        sh(o, "git", "merge-base", "--is-ancestor", "origin/main", "HEAD")  # the head holds main's tip, so the confirm's merge reads it clean
        sh(o, "git", "push", "-q", "origin", "feat")
        return sh(o, "git", "rev-parse", "HEAD")

    def test_a_page_deleted_on_main_and_edited_on_the_head_with_no_records_stops_the_merge(self):
        # The generator writes nothing here, and the head's page has no marker, so the head's page would be committed to main.
        self.delete_edit_setup()
        head_before = self.head()
        rc, out = self.run_merge("7", "--confirm")
        self.assertNotIn("docs/records.md", self.tree_names("origin/main"), "the defect: the head's page reaches main")
        self.assertEqual(rc, 1, out)
        lines = [l for l in out.splitlines() if l.startswith("merge: ") and "records" in l]
        self.assertTrue(lines, out)
        self.assertFalse(getattr(self.host, "merged", False), out)
        self.assertEqual(self.log1("%s", "origin/main"), "main drops the page")  # main's tip is the drop: nothing merged
        self.assertEqual(self.head(), head_before)  # nothing pushed to feat
        self.assertFalse(self.lock_ref())
        self.assertEqual(self.worktrees(), 1)


class RecordsPageHome(unittest.TestCase):
    """The records page path has one home, lint/hook_catalog.py. merge.py and its family files import it and hold no copy."""
    def test_no_tool_source_copies_the_records_page_path(self):
        copies = [(rel, n.lineno) for rel, text in tool_sources() for n in ast.walk(ast.parse(text, rel))
                  if isinstance(n, ast.Constant) and n.value == "docs/records.md"]
        self.assertEqual(copies, [], "a merge tool source copies the records page path, at (file, line) %s. Import it from the generator." % copies)

    def test_merge_and_the_generator_name_one_value(self):
        self.assertTrue(hasattr(merge, "RECORDS_PAGE"), "merge.py must bind RECORDS_PAGE, from the generator")
        with open(merge.RECORDS, encoding="utf-8") as f:
            homes = [n.value for n in ast.parse(f.read()).body
                     if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "RECORDS_PAGE" for t in n.targets)]
        self.assertEqual(len(homes), 1, "lint/hook_catalog.py must assign RECORDS_PAGE exactly once")
        # The generator reads the path from the layout file, the one home of every record path.
        with open(os.path.join(os.path.dirname(merge.RECORDS), "layout.json"), encoding="utf-8") as f:
            self.assertEqual(merge.RECORDS_PAGE, json.load(f)["kinds"]["records-index"]["path"])


if __name__ == "__main__":
    unittest.main()
