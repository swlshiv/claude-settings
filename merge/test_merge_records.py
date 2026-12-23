#!/usr/bin/env python3
"""Records cases of the merge tool (decision merge-split-by-family): the records rebuild, its scope, its heal, the resumed stale page and the
records page path's one home, moved out of merge/test_merge.py. Their bodies are unchanged. The code under test
is merge/merge.py.

Run: python3 merge/test_merge_records.py
One class: python3 merge/test_merge_records.py RecordsHeal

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
    CONCEPT_PAGE, CONFIG, DEBT_TEXT, FAKE_RECORDS, LINT_STATES, QUEUE_RULE, RECORDS_ONLY, concept_page_text, cpu_wait, disk_floor,
    head_takes_base, install_model_guard, lint_body, merge, page, put, put_base_config, put_lf, record, sh, stamp_marker,  # glossary-ok: the stamp tool in actions/stamp, a name moved unchanged, not a Verified line
    tool_sources,
)


def setUpModule():
    install_model_guard()
    cpu_wait.start_quiet()  # the stand-ins test_merge's setUpModule stands in, for the same reasons
    disk_floor.start_clear()


class ModelGuard(tm.ModelGuard):
    """Inherits the test base's model guard case (test_merge.py), so this file's setUpModule is checked by it."""


class ResumedPageStale(tm.RecordsEnv):
    """A resumed claim whose records page is current on its own tree, but stale for the merge with main. Confirm proves the merge result after
    its claim is on origin, and a stale proof stops the run. This run pushed nothing (the claim is the lane's, already on origin), so the
    refusal reverts nothing: a revert push would undo a claim this run did not make, and the refusal's words say nothing was pushed."""

    def setUp(self):
        super().setUp()
        self.use_fake_records()

    def test_a_resumed_claim_whose_page_main_makes_stale_is_refused_with_no_push(self):
        self.claim_head({"docs/records.md": page()})  # the claim, and a page current on the head's own tree
        self.on("main", {"debts/gap-two.md": DEBT_TEXT.replace("Gap one", "Main gap")}, "a debt lands on main")  # the merge result would change the page
        refs_before = self.refs()
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(rc, 1, out)  # scope first: the run refuses
        self.assertFalse(getattr(self.host, "merged", False), "the stale page was merged: %s" % out)
        self.assertEqual(self.refs(), refs_before, "a push landed on the page-stale refusal, which says nothing was pushed: %s" % out)
        self.assertIn("Nothing was merged or pushed", out)


class RecordsRebuild(tm.RecordsEnv):
    """The records index is rebuilt at merge time, the way record numbers are claimed
    from the slug form at merge: merge.py runs a records generator.

    The contract for merge/merge_confirm.py. The seam is confirm() and preview(), beside do_claim and commit_claim.
    - One home: `merge.RECORDS`, the path of lint/hook_catalog.py beside merge/ in the same checkout, as `merge.STAMP` is
      for the stamp engine. The tool brings the generator, so a repo adds no config and no script. These cases patch it.
    - Run `python3 <RECORDS> --root <worktree>`, nothing else, in the detached worktree that holds the head: the tree
      that merges, never the caller's checkout. A non-zero exit is one Stop line starting "merge: " that names the
      generator's reason once. Nothing is pushed, and the lock is freed.
    - When: after the claim, only when the pull request's base is the default branch (the claim's own rule). The rebuild
      runs with or without stamp kinds (claude-settings itself has `kinds: []`).
    - A stale page on a ready pull request with no claim to make or resume is refused before any wait. Nothing is pushed
      or claimed, the lock is freed, and the refusal names the remedy: back to draft, `merge <n> --confirm` on the draft,
      then ready. The draft step is where a stale page heals. A head that holds a Record-claim on a base with no stamp
      kinds is refused the same way, but its remedy is the revert of that claim commit, then the records step on the draft:
      the draft step refuses a claim head, so it is never named first. The preview's records line gives the same remedy.
    - The claim and the rebuild share one commit. With a claim: "Claim record numbers", with its Record-claim trailer, and
      the page in the same commit. A resumed claim with a stale page: the subject "Rebuild the records page", and no
      Record-claim trailer. The head is read green once, before the page commit is pushed; nothing waits on the new sha.
    - Nothing changed in the worktree: no commit, and no wait.
    - Proof before the merge call: after the last fetch of the base, merge origin/<base> into the worktree without a
      commit and run the generator. When it would change the page, the page on the head is stale for the merge result
      (the base moved with a record): refuse with a line that says "records page" and "stale", revert the rebuild
      commit, merge nothing. A base that moved with an unrelated change merges. The lock keeps other tool merges out,
      so only a push that did not use the tool can trip it.
    - The preview prints one line `  records: rebuild ...` or `  records: current`, and presses nothing. A ready pull request
      refused as above: the same line says `--confirm refuses it` and gives the remedy.
    - A draft pull request: `--confirm` is the records step. It refuses a head that does not hold the base tip (the line
      says BEHIND), commits the page alone when it is stale and pushes it, then marks the pull request ready and stops.
      It never merges, takes no merge lock and claims no record number. A current page adds no commit. A refused push
      stops before the mark-ready call. If the mark-ready call fails, one line tells the reader to mark it ready, the
      push stays, and the exit is 0. A ready confirm then finds the page current, pushes nothing, and merges the sha the
      draft step pushed.
    - Under merge.requiredChecks "none" (decision private-repos-no-ci) a ready confirm heals the page itself, in one run and with no
      wait: a page-only commit on the head, or main merged in first when main gained a record, then the merge of that head. A base that
      moves after the heal's push refuses and keeps the pushed commit.
    - Under a named list, the proof of a head is its own green rollup (the required checks it reports). A commit a run never read
      does not carry that proof, except a heal commit made of a clean merge of the base and a page-only commit on top of it. Such
      a commit merges on the proof of the head it sits on, with no run read on it. A relayed yes names that head and holds across
      the heal commit. A red or pending proof refuses. Ruling R1 (owner, 10:49 CST Nov 23, 2026): a stale page the tool rebuilds heals under a named list on a green proven head.
      "protection" is not decided here.

    Ruling: records-index-at-merge (confirm on a draft is the records page step)
    """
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

    def main_gains_a_record_under_none(self):
        """Under none: the head's own page is current, and main gains a record the head lacks. -> (main's tip, the head) before the run."""
        self.set_required("none")
        self.drop_pending_record()
        self.on("feat", {"docs/records.md": page()})  # current for the head's own debts: none
        self.on("main", {"debts/gap-one.md": DEBT_TEXT}, "untooled push")  # a record the head lacks
        return self.head("main"), self.head()

    def merge_and_page_pushed_on(self):
        """Push onto the head what a ready `merge --confirm` pushes on the default base when the head lacks the base tip: the base merged in, then the page rebuilt on
        that merge. The merge goes up from the other clone; the page is built in the tool's own checkout (tool_page). -> the page commit."""
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", "feat", "origin/feat")
        sh(o, "git", "merge", "-q", "--no-ff", "--no-edit", "origin/main")
        sh(o, "git", "push", "-q", "origin", "feat")
        merged = sh(o, "git", "rev-parse", "HEAD")
        sh(self.co, "git", "fetch", "-q", "origin")
        page_sha = self.tool_page(merged)
        sh(self.co, "git", "push", "-q", "origin", f"{page_sha}:refs/heads/feat")
        return page_sha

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

    def test_under_none_a_stale_own_page_heals_in_one_confirm_and_merges(self):
        self.set_required("none")
        self.drop_pending_record()
        self.on("feat", {"docs/records.md": page("ghost")})  # a page that names a debt nobody has
        before = self.head()
        rc, out = self.run_merge_once("7", "--confirm")  # one run: the case pins the single confirm, not the two-step claim stop
        self.assertEqual(rc, 0, "under none a stale own page did not heal in one confirm:\n" + out)
        healed = self.rev("origin/main^2")  # deleteBranch removes feat, so the merge's second parent is the page commit
        self.assert_page_scope(healed, before)
        self.assertEqual(self.show("main", merge.RECORDS_PAGE), page().strip())
        self.assertEqual(self.claims(), 0, "claimed a number for a page-only heal")
        self.assertEqual(self.host.waits, [], "the one confirm waited on a check")
        self.assertTrue(getattr(self.host, "merged", False), out)

    def test_under_none_a_base_that_gained_a_record_merges_main_in_and_heals_in_one_confirm(self):
        main_tip, before = self.main_gains_a_record_under_none()
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(rc, 0, "under none a base that gained a record did not merge in one confirm:\n" + out)
        self.assert_healed_merge(out, main_tip, before)

    def test_under_none_a_base_that_gained_a_record_whose_merge_a_hook_refuses_stops_and_pushes_nothing(self):  # control: green on the old code
        _, before = self.main_gains_a_record_under_none()
        markers = self.refuse_merge_commits()  # the heal's merge: git makes it clean, then the hook refuses the merge commit
        real, calls = merge.git, []

        def recording(cwd, *a, **k):
            calls.append(a)
            return real(cwd, *a, **k)
        with unittest.mock.patch.object(merge, "git", recording):
            rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(rc, 1, "a heal whose merge a hook refused did not stop the confirm:\n" + out)
        self.assertIn("failed, so nothing was pushed", out, "the stop does not name the failed merge:\n" + out)
        self.assertEqual(self.head(), before, "a heal whose merge was refused moved the head:\n" + out)
        self.assertFalse(getattr(self.host, "merged", False), "a confirm whose heal was refused merged the pull request:\n" + out)
        self.assertTrue(any("--abort" in a for a in calls), "the refused merge was not aborted:\n" + out)
        self.assertTrue(os.path.exists(markers), "setup: the merge never reached its commit, so the pre-merge-commit hook did not run:\n" + out)
        with open(markers, encoding="utf-8") as f:  # the hook's shell creates the file on its redirect: a file with no lines is no marker
            marked = f.read()
        self.assertEqual(marked, "", "the merged tree holds conflict markers, so the refusal is not the hook's:\n" + marked)

    def test_under_none_a_stale_own_page_and_a_base_that_gained_a_record_heal_in_one_confirm(self):
        # Both heals at once: the head's own page is stale, and main gained a record. The refusal for the own page must not stand in the way.
        self.set_required("none")
        self.drop_pending_record()
        self.on("feat", {"docs/records.md": page("ghost")})  # a page that names a debt nobody has
        before = self.head()
        self.on("main", {"debts/gap-one.md": DEBT_TEXT}, "untooled push")
        main_tip = self.head("main")
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(rc, 0, "under none a stale own page and a base that gained a record did not heal in one confirm:\n" + out)
        self.assert_healed_merge(out, main_tip, before)

    def test_under_none_a_relayed_head_merges_across_the_merge_and_page_commits(self):
        # The heal's commits are already on the head, as a ready `merge --confirm` pushes them. The relayed yes names the head before them, so the
        # check must read a merge commit of the base as part of the relayed head (a head that moved in one run would pass it trivially).
        self.set_required("none")
        self.drop_pending_record()
        self.on("feat", {"docs/records.md": page()})
        before = self.head()  # the head the relayed yes names
        self.on("main", {"debts/gap-one.md": DEBT_TEXT}, "untooled push")
        main_tip = self.head("main")
        pushed = self.merge_and_page_pushed_on()
        self.assertNotEqual(self.head(), before, "scope: the live head did not move off the relayed head")
        self.assertEqual(self.show("feat", merge.RECORDS_PAGE), page("gap-one").strip(), "scope: the pushed page is not current")
        rc, out = self.run_merge_once("7", "--confirm", "--head", before)
        self.assertEqual(rc, 0, "under none a relayed head did not merge across the merge and page commits:\n" + out)
        self.assertEqual(self.rev("origin/main^2"), pushed, "the merge did not take the head that was pushed")
        self.assert_healed_merge(out, main_tip, before)

    def test_under_none_a_red_head_does_not_refuse_the_heal_and_merge(self):
        # Under none the tool reads no CI run at all (decision private-repos-no-ci), so a red run on the head holds no heal.
        self.set_required("none")
        self.drop_pending_record()
        self.on("feat", {"docs/records.md": page("ghost")})
        self.host.state = "red: checks: fail"  # an old run on the head, which none does not read
        rc, out = self.run_merge_once("7", "--confirm")  # one run: the case pins the single confirm, as the heal case above does
        self.assertEqual(rc, 0, "under none a red run on the head refused the heal and merge:\n" + out)
        self.assertNotIn("not green", out)

    def test_under_none_a_base_that_moves_after_the_heal_push_refuses_and_keeps_the_page_commit(self):
        self.set_required("none")
        self.drop_pending_record()
        self.on("feat", {"docs/records.md": page("ghost")})
        before = self.head()
        self.host.on_claim = lambda: self.on("main", {"debts/rival-gap.md": DEBT_TEXT.replace("Gap one", "Rival gap")}, "untooled push")
        rc, out = self.run_merge_once("7", "--confirm")
        pushed = self.head()
        self.assertNotEqual(pushed, before, "under none the stale page was not pushed, so there was no pushed commit to keep:\n" + out)
        self.assertEqual(rc, 1, out)
        self.assertFalse(getattr(self.host, "merged", False), out)
        self.assertIn("stale", out.lower())
        self.assert_page_scope(pushed, before)  # the page commit stays on the head: no revert commit sits on it

    def test_a_named_required_list_heals_a_stale_page_on_a_green_proven_head(self):
        # Ruling R1 (owner, 10:49 CST Nov 23, 2026): the page the tool rebuilds rides the proof of the head under it. The head reads green, so one
        # confirm pushes the rebuilt page on it and merges, with no run read on the page commit.
        self.set_required(["checks"])
        self.drop_pending_record()
        self.on("feat", {"docs/records.md": page("ghost")})  # a page that names a debt nobody has
        self.rollup_reads(self.head())
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(rc, 0, "under a named list a stale page on a green proven head did not heal and merge:\n" + out)
        self.assertTrue(getattr(self.host, "merged", False), out)
        self.assertNotIn("ghost", self.show("main", merge.RECORDS_PAGE), "the merge took the stale page, not the rebuilt one")
        self.assertEqual(self.claims(), 0, "claimed a number for a page heal")
        self.assertEqual(self.host.waits, [], "the one confirm waited on a check")
        self.assertEqual(self.host.enqueued, [], "an enqueue with no merge_queue rule on the base")

    def test_a_named_list_heal_under_a_queue_rule_enqueues_the_healed_sha(self):
        # build C item 4: the heal pushes its page commit, waits for that head's run, and enqueues that sha. No PUT is sent.
        self.host.queue = QUEUE_RULE
        self.set_required(["checks"])
        self.drop_pending_record()
        self.on("feat", {"docs/records.md": page("ghost")})  # a page that names a debt nobody has
        self.rollup_reads(self.head(), others="green")  # the heal's page commit has no run yet: its own run reads green, which the queue waits for
        rc, out = self.run_merge_once("7", "--confirm")
        healed = self.head()  # the page commit the heal pushed
        self.assertFalse(getattr(self.host, "merged", False), "the PUT was sent under a merge_queue rule:\n" + out)
        self.assertEqual(rc, 0, "the healed head under a merge_queue rule was refused:\n" + out)
        self.assertEqual(self.host.enqueued, [(7, healed)], "the healed head was not enqueued at the sha its page commit pushed")
        self.assertIn(healed, self.host.state_reads, "no check read named the healed sha the enqueue waited on")

    def test_a_queue_heal_waits_for_its_pushed_head_with_the_lock_released(self):
        # wait_healed_head waits for GitHub to show the pushed heal, up to five minutes. A heal claims no number. Under a queue rule the
        # lock is held around the enqueue call only (owner, 17:00 CST Dec 12, 2026): not during the proof of the healed head, not during that wait.
        self.host.queue = QUEUE_RULE
        self.set_required(["checks"])
        self.drop_pending_record()
        self.on("feat", {"docs/records.md": page("ghost")})  # a page that names a debt nobody has
        stale = self.head()  # the head before the heal: GitHub shows it until the wait's first pause
        self.rollup_reads(stale, others="green")
        proofs = self.proof_lock_holders()  # the merge lock's holder at each read of the head's proof
        seen = self.lock_reads_in_pauses(stale)
        held_at_enqueue = []
        self.host.on_enqueue = lambda: held_at_enqueue.append(self.lock_ref())
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertTrue(seen, "scope: no wait paused, so the lock was never read inside one:\n" + out)
        self.assertTrue(proofs, "scope: the head was not proved, so the lock was never read during a proof:\n" + out)
        self.assertEqual([h for h in proofs if h is not None], [], "the merge lock was held while the healed head was proved:\n" + out)
        self.assertEqual(seen, [False] * len(seen), "the merge lock was held while the pushed heal was waited for:\n" + out)
        self.assertEqual(rc, 0, "the healed head under a merge_queue rule was refused:\n" + out)
        self.assertEqual(held_at_enqueue, [True], "the enqueue of the healed head ran without the merge lock: a queue run holds it around the enqueue call")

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

    def test_a_named_protection_heals_a_stale_page_on_a_green_proven_head(self):
        # Ruling R1 (owner, 10:49 CST Nov 23, 2026): "protection" heals a stale page the tool rebuilds on a green proven head, as a named list does.
        self.set_required("protection")
        self.drop_pending_record()
        self.on("feat", {"docs/records.md": page("ghost")})  # a page that names a debt nobody has
        self.rollup_reads(self.head())
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(rc, 0, "under protection a stale page on a green proven head did not heal and merge:\n" + out)
        self.assertTrue(getattr(self.host, "merged", False), out)
        self.assertNotIn("ghost", self.show("main", merge.RECORDS_PAGE), "the merge took the stale page, not the rebuilt one")
        self.assertEqual(self.claims(), 0, "claimed a number for a page heal")
        self.assertEqual(self.host.waits, [], "the one confirm waited on a check")

    def test_heal_under_list_merges_on_proven_head(self):
        # H's green rollup proves H. main gained a record, so H's page is stale for the merge result. One confirm pushes H' (main merged in,
        # the page rebuilt on it) and merges H' on H's proof: no run is read on H'.
        self.set_required(["all-jobs-passed"])
        self.drop_pending_record()
        self.on("feat", {"docs/records.md": page()})  # current for the head's own debts
        before = self.head()
        self.on("main", {"debts/gap-one.md": DEBT_TEXT}, "untooled push")
        main_tip = self.head("main")
        self.rollup_reads(before)
        rc, out = self.run_merge_once("7", "--confirm")  # one run: the case pins the single confirm, as the heal cases under none do
        self.assertEqual(rc, 0, "under a list a stale page did not heal and merge on the proven head in one confirm:\n" + out)
        self.assert_healed_merge(out, main_tip, before)

    # Ruling 22e (owner, 11:02 CST Dec 1, 2026, "approved"): a conflict on docs/records.md alone is repaired on the head and keeps its proof.
    def gap(self, name):
        """The text of debt `name`, so each debt is its own file."""
        return DEBT_TEXT.replace("Gap one", f"Gap {name}")

    def page_base(self):
        """main holds debts zz-1..zz-3 and their page, and feat holds main, with no pending record. Both sides of a later page change then insert
        above zz-1, so they conflict in one place."""
        self.set_required(["all-jobs-passed"])
        self.on("main", {"debts/zz-1.md": self.gap("zz-1"), "debts/zz-2.md": self.gap("zz-2"), "debts/zz-3.md": self.gap("zz-3"),
                         "docs/records.md": page("zz-1", "zz-2", "zz-3")}, "records page base")
        head_takes_base(self)
        self.drop_pending_record()

    def head_adds_gap_b(self):
        """The head adds debt gap-b and its page. -> the head's sha."""
        self.on("feat", {"debts/gap-b.md": self.gap("b"), "docs/records.md": page("gap-b", "zz-1", "zz-2", "zz-3")}, "feat: gap b")
        return self.head()

    def main_adds_gap_a(self):
        """main adds debt gap-a and its page. -> main's tip."""
        self.on("main", {"debts/gap-a.md": self.gap("a"), "docs/records.md": page("gap-a", "zz-1", "zz-2", "zz-3")}, "untooled push")
        return self.head("main")

    def page_conflict(self):
        """The head adds gap-b and main adds gap-a, each with its page: both insert above zz-1, so they conflict on docs/records.md alone.
        -> (the head, main's tip)."""
        self.page_base()
        head = self.head_adds_gap_b()
        main_tip = self.main_adds_gap_a()
        self.assertEqual(self.clean_merge_tree(main_tip, head, names=True, cwd=self.bare), [merge.RECORDS_PAGE],
                         "fixture: the head and main do not conflict on the records page alone")
        return head, main_tip

    def flag_follows_branch(self):
        """The pull request's flags are read from the branch, as GitHub recomputes them on each head: CONFLICTING (DIRTY) while the head's merge
        with main conflicts, MERGEABLE (CLEAN, or clean_state) once it is clean. Each read lands in self.flag_reads as (head, mergeable)."""
        self.flag_reads, self.clean_state = [], "CLEAN"
        real_pr = self.host.pr
        def pr(n):
            info = real_pr(n)
            now = self.head()
            if now:
                conflicts = self.clean_merge_tree(now, self.head("main"), names=True, cwd=self.bare)
                info["mergeable"] = "CONFLICTING" if conflicts else "MERGEABLE"
                info["merge_state"] = "DIRTY" if conflicts else self.clean_state
                self.flag_reads.append((now, info["mergeable"]))
            return info
        self.host.pr = pr

    def unreadable_merge_read(self, head, rc=2, out="fault: the merge-tree read failed"):
        """Each merge-tree call that names `head` returns (rc, out) in place of git's answer. Names are resolved in the bare, so a rev expression
        reads as its sha. Every other call runs as it does."""
        def names_head(argv):
            for x in argv[-2:]:
                r = subprocess.run(["git", "-C", self.bare, "rev-parse", "--verify", "-q", f"{x}^{{commit}}"], capture_output=True, text=True)
                if r.returncode == 0 and r.stdout.strip() == head:
                    return True
            return False
        self.merge_tree_faults((rc, out), only=names_head)

    def page_read_fails_once(self, sha):
        """The first read of `sha` in page_only's form (`git log -1` with its parents and subject) returns a failed git call, as a read that could not
        run. Every later call runs as git gives it. -> the list that holds one entry once the failure has been given."""
        real_git = merge.git
        failed = []
        def git(cwd, *a, **k):
            if not failed and a[:3] == ("log", "-1", "--format=%P%x09%s") and a[-1:] == (sha,):
                failed.append(True)
                return 128, "fatal: fault: the commit could not be read"
            return real_git(cwd, *a, **k)
        patch = unittest.mock.patch.object(merge, "git", git)
        patch.start()
        self.addCleanup(patch.stop)
        return failed

    def pushed_page_commit(self, parent, hand=None, rebuild=True):
        """The records page commit on `parent`, made by the tool's own commit (tool_page), pushed to feat. -> its sha."""
        sh(self.co, "git", "fetch", "-q", "origin")
        sha = self.tool_page(parent, hand=hand, rebuild=rebuild)
        sh(self.co, "git", "push", "-q", "origin", f"{sha}:refs/heads/feat")
        return sha

    def pushed_three(self, head, c1_page, c3_page=None):
        """The three commits a heal makes, pushed on feat from `head`: the page `c1_page`, a clean merge of main, then the page `c3_page` (the
        generator's own page when None). -> the three shas, oldest first."""
        c1 = self.pushed_page_commit(head, hand=c1_page, rebuild=False)
        c2 = self.base_merge_pushed_on("origin/main")
        c3 = self.pushed_page_commit(c2, hand=c3_page, rebuild=c3_page is None)
        return c1, c2, c3

    def three_above(self, head, top):
        """-> the shas of the first-parent walk from `head` up to `top`, oldest first."""
        sh(self.co, "git", "fetch", "-q", "origin")
        return sh(self.co, "git", "rev-list", "--first-parent", "--reverse", f"{head}..{top}").split()

    def subject(self, sha):
        return sh(self.co, "git", "log", "-1", "--format=%s", sha)

    def parents_of(self, sha):
        return sh(self.co, "git", "rev-list", "--parents", "-n", "1", sha).split()[1:]

    def page_blob(self, ref):
        return sh(self.co, "git", "rev-parse", f"{ref}:{merge.RECORDS_PAGE}")

    def assert_not_carried(self, head, what):
        """The run merges nothing on the proof of `head` once the commits above it are not carried: no merge, no push, and the stop says the
        head is not green. `what` names the cause for a failure message."""
        self.rollup_reads(head)
        refs_before = self.refs()
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertFalse(getattr(self.host, "merged", False), f"{what} was carried to a merge on the proof of the head under it:\n" + out)
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.refs(), refs_before, f"pushed over {what}:\n" + out)
        self.assertIn("not green", out, f"refused for another cause than {what}:\n" + out)

    def test_index_only_conflict_heals_and_keeps_the_proof(self):
        head, main_tip = self.page_conflict()
        self.rollup_reads(head)
        self.flag_follows_branch()
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(rc, 0, "a conflict on the records page alone was refused, not repaired and merged:\n" + out)
        self.assertTrue(getattr(self.host, "merged", False), out)
        self.assertTrue(self.flag_reads, "fixture: the run read no pull request flags")
        self.assertEqual(self.flag_reads[0][1], "CONFLICTING", "fixture: the first flag read was not CONFLICTING, so the run never saw the conflict")
        self.assertTrue(all(m == "MERGEABLE" for s, m in self.flag_reads if s != head), "a read of the repaired head still said CONFLICTING")
        page_now = self.show("main", merge.RECORDS_PAGE)
        self.assertIn("- gap-a", page_now, "main's page lacks the base's row")
        self.assertIn("- gap-b", page_now, "main's page lacks the head's row")
        top = self.rev("origin/main^2")
        walk = self.three_above(head, top)
        self.assertEqual(len(walk), 3, "the merge's second parent is not the three commits above the head")
        self.assertEqual(self.subject(walk[0]), merge.PAGE_SUBJECT, "the first commit above the head is not the page commit")
        self.assertEqual(len(self.parents_of(walk[1])), 2, "the middle commit is not a merge")
        self.assertEqual(self.subject(walk[2]), merge.PAGE_SUBJECT, "the last commit is not the page commit")
        self.assertEqual(self.page_blob(walk[0]), self.page_blob(main_tip), "the base's page commit is not main's page, byte for byte")
        self.assertEqual(self.host.waits, [], "the one confirm waited on a check")

    def test_index_and_another_path_conflict_refuses(self):
        self.page_conflict()
        self.on("feat", {"shared.txt": "head side\n"}, "feat: shared")
        self.on("main", {"shared.txt": "main side\n"}, "main: shared")
        head, main_tip = self.head(), self.head("main")
        self.assertEqual(sorted(self.clean_merge_tree(main_tip, head, names=True, cwd=self.bare)), sorted([merge.RECORDS_PAGE, "shared.txt"]),
                         "fixture: the conflict is not the records page and shared.txt")
        self.flag_follows_branch()
        refs_before = self.refs()
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertIn("CONFLICTING", out, "the refusal does not name CONFLICTING:\n" + out)
        self.assert_refused_untouched(rc, out, refs_before)
        self.assertEqual(self.claims(), 0, "claimed a number on a refused conflict")

    def test_index_only_conflict_preview_names_the_repair_and_another_path_still_refuses(self):
        """The preview of a conflict on the records page alone names the repair that confirm makes, and does not say CONFLICTING. The second
        subcase reuses the same repos: both sides then also change shared.txt, and the preview refuses that conflict as CONFLICTING."""
        self.page_conflict()
        self.flag_follows_branch()
        with self.subTest(conflict="records page alone"):
            rc, out = self.run_merge_once("7")
            self.assertEqual(rc, 0, "the preview refused a conflict on the records page alone:\n" + out)
            self.assertNotIn("CONFLICTING", out, "the preview says CONFLICTING for a conflict on the records page alone:\n" + out)
            self.assertIn("--confirm repairs it", out, "the preview does not name the repair of the records page:\n" + out)
        self.on("feat", {"shared.txt": "head side\n"}, "feat: shared")
        self.on("main", {"shared.txt": "main side\n"}, "main: shared")
        head, main_tip = self.head(), self.head("main")
        self.assertEqual(sorted(self.clean_merge_tree(main_tip, head, names=True, cwd=self.bare)), sorted([merge.RECORDS_PAGE, "shared.txt"]),
                         "fixture: the conflict is not the records page and shared.txt")
        with self.subTest(conflict="records page and another path"):
            rc, out = self.run_merge_once("7")
            self.assertEqual(rc, 1, "the preview of a conflict on another path too did not refuse:\n" + out)
            self.assertIn("CONFLICTING", out, "the preview of a conflict on another path too does not say CONFLICTING:\n" + out)

    def test_hand_edited_page_in_the_three_not_carried(self):
        head, main_tip = self.page_conflict()
        c1, c2, c3 = self.pushed_three(head, c1_page=page("gap-a", "zz-1", "zz-2", "zz-3"), c3_page=page("gap-a", "gap-b", "zz-1", "zz-2", "zz-3", "hand-row"))
        self.assertEqual(self.three_above(head, c3), [c1, c2, c3], "fixture: the three commits are not above the head")
        self.assert_merge_shape(c2, c1, main_tip, clean=True)
        self.assert_not_carried(head, "a hand-edited page in the three")

    def test_far_edited_base_page_in_the_three_not_carried(self):
        head, main_tip = self.page_conflict()
        c1, c2, c3 = self.pushed_three(head, c1_page=page("gap-a", "zz-1", "zz-2", "zz-3") + "far line\n")  # c3 is the generator's own page
        self.assertEqual(self.three_above(head, c3), [c1, c2, c3], "fixture: the three commits are not above the head")
        self.assert_merge_shape(c2, c1, main_tip, clean=True)
        self.assert_not_carried(head, "a base page with one far line")

    def test_unknown_page_read_refuses_and_is_not_healed(self):
        # A pin: the old code refuses every CONFLICTING head, so this passes on it too. It holds the new repair to a sure read.
        head, main_tip = self.page_conflict()
        self.flag_follows_branch()
        self.unreadable_merge_read(head)
        refs_before = self.refs()
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertIn("CONFLICTING", out, "the refusal does not name CONFLICTING:\n" + out)
        self.assert_refused_untouched(rc, out, refs_before)

    def test_conflict_naming_no_path_refuses_and_is_not_healed(self):
        # A pin, as above: git exits 1 and names no path, which is an unknown read, not a conflict on the records page.
        head, main_tip = self.page_conflict()
        self.flag_follows_branch()
        self.unreadable_merge_read(head, rc=1, out="")
        refs_before = self.refs()
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertIn("CONFLICTING", out, "the refusal does not name CONFLICTING:\n" + out)
        self.assert_refused_untouched(rc, out, refs_before)

    def test_unknown_shape_read_ends_the_proof_walk(self):
        head, main_tip = self.page_conflict()
        c1, c2, c3 = self.pushed_three(head, c1_page=page("gap-a", "zz-1", "zz-2", "zz-3"))
        self.assertEqual(self.three_above(head, c3), [c1, c2, c3], "fixture: the three commits are not above the head")
        self.assert_merge_shape(c2, c1, main_tip, clean=True)
        self.unreadable_merge_read(head)  # the shape read of (head, main) cannot run; the walk must end there, not carry the three
        self.assert_not_carried(head, "a shape read that could not run")

    def test_a_failed_page_read_of_the_base_page_commit_ends_the_proof_walk(self):
        # The base's page commit under the merge is read by repair_shape. A read that fails there must end the walk at the commit above the merge,
        # not read the merge as no repair and carry its proof down to the head.
        head, main_tip = self.page_conflict()
        c1, c2, c3 = self.pushed_three(head, c1_page=page("gap-a", "zz-1", "zz-2", "zz-3"))
        self.assertEqual(self.three_above(head, c3), [c1, c2, c3], "fixture: the three commits are not above the head")
        self.assert_merge_shape(c2, c1, main_tip, clean=True)
        failed = self.page_read_fails_once(c1)
        self.assert_not_carried(head, "a failed read of the base's page commit under the merge")
        self.assertTrue(failed, "fixture: the failed read of the base's page commit never ran")

    def test_a_rebuild_that_changes_nothing_pushes_nothing_and_says_so(self):
        self.page_base()
        self.on("feat", {"docs/records.md": page("ghost", "zz-1", "zz-2", "zz-3")}, "feat: a hand row")  # a row no debt names
        head = self.head()
        main_tip = self.main_adds_gap_a()
        self.assertEqual(self.clean_merge_tree(main_tip, head, names=True, cwd=self.bare), [merge.RECORDS_PAGE],
                         "fixture: the head and main do not conflict on the records page alone")
        self.flag_follows_branch()
        refs_before = self.refs()
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(rc, 1, out)
        self.assertFalse(getattr(self.host, "merged", False), out)
        self.assertEqual(self.refs(), refs_before, "pushed the repair of a rebuild that changes nothing:\n" + out)
        self.assertRegex(out, r"records page[^\n]*(changes nothing|no change)|(changes nothing|no change)[^\n]*records page",
                         "the refusal does not say that the rebuild changes nothing:\n" + out)

    def test_blocked_after_the_three_commits_says_a_rerun_merges_on_the_carried_proof(self):
        head, main_tip = self.page_conflict()
        self.rollup_reads(head)
        self.flag_follows_branch()
        self.clean_state = "BLOCKED"  # GitHub reads the repaired head BLOCKED: its one pending check has no run yet
        self.host.on_claim = lambda: setattr(self.host, "refuse", "#7 reads BLOCKED: its base rules are not met or its branch is behind the base. No merge call was sent.")
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(rc, 1, out)
        self.assertFalse(getattr(self.host, "merged", False), out)
        self.assertRegex(out, r"--confirm[^\n]*(again|re-?run)[^\n]*proof|(again|re-?run)[^\n]*--confirm[^\n]*proof",
                         "the BLOCKED refusal does not say that a re-run of --confirm merges on the carried proof:\n" + out)
        walk = self.three_above(head, self.head())
        self.assertEqual(len(walk), 3, "the three commits did not land on feat before the refusal")
        self.host.refuse, self.clean_state = None, "CLEAN"
        rc2, out2 = self.run_merge_once("7", "--confirm")
        self.assertEqual(rc2, 0, "a re-run of --confirm did not merge on the carried proof:\n" + out2)
        self.assertTrue(getattr(self.host, "merged", False), out2)

    def test_edited_merge_not_carried(self):
        # The proof is H's. A merge of main on H whose tree is not git's clean merge is a commit no run read: the proof is not carried.
        self.set_required(["all-jobs-passed"])
        self.drop_pending_record()
        self.on("feat", {"docs/records.md": page()})
        proven = self.head()
        self.main_moves()
        main_tip = self.head("main")
        live = self.base_merge_pushed_on("origin/main", edit={"edited.txt": "a line the proven head never had\n"})
        self.assert_merge_shape(live, proven, main_tip, clean=False)
        self.rollup_reads(proven)  # green on H, and pending on the edited merge
        refs_before = self.refs()
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(rc, 1, out)
        self.assertFalse(getattr(self.host, "merged", False), "merged an edited merge on the proven head:\n" + out)
        self.assertEqual(self.refs(), refs_before, "pushed over an edited merge on the proven head:\n" + out)
        self.assertIn("not green", out, "refused for another cause than the head's own run:\n" + out)

    def test_lane_commit_not_carried(self):
        # The proof is H's. An ordinary lane commit on top of H is a commit no run read: refused until its own run is green.
        self.set_required(["all-jobs-passed"])
        self.drop_pending_record()
        self.on("feat", {"docs/records.md": page()})
        proven = self.head()
        self.rollup_reads(proven)
        self.on("feat", {"lane-note.txt": "an ordinary lane commit on top of the proven head\n"}, "lane commit")
        sh(self.co, "git", "fetch", "-q", "origin")
        self.assertEqual(len(sh(self.co, "git", "rev-list", f"{proven}..origin/feat").split()), 1, "fixture: the lane commit is not the only commit above the proven head")
        refs_before = self.refs()
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(rc, 1, out)
        self.assertFalse(getattr(self.host, "merged", False), "merged a lane commit on the proven head:\n" + out)
        self.assertEqual(self.refs(), refs_before, "pushed over a lane commit on the proven head:\n" + out)
        self.assertIn("not green", out, "refused for another cause than the lane commit's own run:\n" + out)

    def test_red_proven_head_refuses(self):
        # H's rollup is red. A heal commit on top of H (main merged in, the page rebuilt) does not make the merge mergeable: the proof is H's.
        self.set_required(["all-jobs-passed"])
        self.drop_pending_record()
        self.on("feat", {"docs/records.md": page()})
        proven = self.head()
        self.on("main", {"debts/gap-one.md": DEBT_TEXT}, "untooled push")
        self.rollup_reads(proven, "red: all-jobs-passed: fail")  # red on H, and pending on the heal commit: no run reads it yet
        self.merge_and_page_pushed_on()
        self.assertNotEqual(self.head(), proven, "scope: the heal commit did not move the branch off the red head")
        refs_before = self.refs()
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(rc, 1, out)
        self.assertFalse(getattr(self.host, "merged", False), "merged a heal commit on a red proven head:\n" + out)
        self.assertEqual(self.refs(), refs_before, "pushed on a red proven head:\n" + out)
        self.assertIn("red: all-jobs-passed", out, "the refusal does not name the red rollup of the proven head:\n" + out)

    def test_pending_proven_head_refuses(self):
        # H's run is still in progress: there is no proof yet, so the merge is refused and nothing is pushed or waited on.
        self.set_required(["all-jobs-passed"])
        self.drop_pending_record()
        self.on("feat", {"docs/records.md": page()})
        self.rollup_reads(self.head(), "pending: all-jobs-passed")
        refs_before = self.refs()
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(rc, 1, out)
        self.assertFalse(getattr(self.host, "merged", False), "merged a pending proven head:\n" + out)
        self.assertEqual(self.refs(), refs_before, "pushed on a pending proven head:\n" + out)
        self.assertEqual(self.host.waits, [], "waited on the run instead of refusing:\n" + out)
        self.assertIn("pending: all-jobs-passed", out, "the refusal does not name the pending run of the proven head:\n" + out)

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

    def page_only_heal_on_stale_head(self):
        """A green proven head whose page is stale, and the tool's own page-only commit on it: the page rebuilt alone. -> (the proven head, the heal)."""
        self.set_required(["all-jobs-passed"])
        self.drop_pending_record()
        self.on("feat", {"docs/records.md": page("ghost")})  # a page that names a debt nobody has
        proven = self.head()
        sh(self.co, "git", "fetch", "-q", "origin")
        heal = self.tool_page(proven)
        sh(self.co, "git", "push", "-q", "origin", f"{heal}:refs/heads/feat")
        self.assert_page_scope(heal, proven)
        return proven, heal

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

    def test_a_page_only_heal_above_a_green_head_refuses_on_its_own_red_run(self):
        # Ruling R1 (owner, 10:49 CST Nov 23, 2026): the page-only heal rides the proof of the head under it. Its own run finished red, so the green parent does not cover it.
        proven, heal = self.page_only_heal_on_stale_head()
        self.rollup_reads(proven, states={heal: "red: all-jobs-passed: fail"})
        refs_before = self.refs()
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertFalse(getattr(self.host, "merged", False), "merged a page-only heal whose own run finished red, on its parent's proof:\n" + out)
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.refs(), refs_before, "pushed over a page-only heal whose own run finished red:\n" + out)
        self.assertIn("red: all-jobs-passed", out, "the refusal does not name the red own run of the heal:\n" + out)

    def test_a_pending_own_run_on_a_clean_main_merge_carries_the_green_parent(self):
        # Ruling R1 (owner, 10:49 CST Nov 23, 2026): no second full run. A clean merge of main whose own run is still pending merges on its parent's proof.
        proven, live = self.main_merged_in_above_green_head()
        self.rollup_reads(proven, states={live: "pending: all-jobs-passed"})
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(rc, 0, "a clean main merge with its own run pending did not merge on its parent's proof:\n" + out)
        self.assertTrue(getattr(self.host, "merged", False), out)
        self.assertEqual(self.host.waits, [], "waited on the merge's own pending run:\n" + out)

    def test_a_pending_own_run_on_a_page_only_heal_carries_the_green_parent(self):
        # Ruling R1 (owner, 10:49 CST Nov 23, 2026): a page-only heal whose own run is still pending merges on the proof of the head under it.
        proven, heal = self.page_only_heal_on_stale_head()
        self.rollup_reads(proven, states={heal: "pending: all-jobs-passed"})
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(rc, 0, "a page-only heal with its own run pending did not merge on its parent's proof:\n" + out)
        self.assertTrue(getattr(self.host, "merged", False), out)
        self.assertEqual(self.host.waits, [], "waited on the heal's own pending run:\n" + out)

    def test_a_page_only_heal_with_no_run_of_its_own_carries_the_green_parent(self):
        # Ruling R1 (owner, 10:49 CST Nov 23, 2026): a page-only heal with no run of its own yet merges on the proof of the head under it.
        proven, heal = self.page_only_heal_on_stale_head()
        self.rollup_reads(proven)
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(rc, 0, "a page-only heal with no run of its own did not merge on its parent's proof:\n" + out)
        self.assertTrue(getattr(self.host, "merged", False), out)
        self.assertEqual(self.host.waits, [], "waited on a run the heal does not have:\n" + out)

    def test_one_clean_main_merge_with_no_run_of_its_own_carries_the_green_parent(self):
        # Ruling R1 (owner, 10:49 CST Nov 23, 2026): the one clean merge of main the ruling names carries the proof of its parent.
        proven, live = self.main_merged_in_above_green_head(merges=1)
        self.rollup_reads(proven)
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(rc, 0, "one clean main merge above a green head did not merge on its parent's proof:\n" + out)
        self.assertTrue(getattr(self.host, "merged", False), out)

    def merge_and_page_over_a_draft_head(self):
        """A draft head H whose page is current, then the tool's heal as a ready `merge --confirm` pushes it: main merged in, and the page rebuilt on that
        merge. -> (H, the live head L, main's tip). The heal's two commits are the tool's own, so the walk from L reaches H."""
        self.set_required(["all-jobs-passed"])
        self.drop_pending_record()
        self.on("feat", {"docs/records.md": page()})  # current for the head's own debts
        draft = self.head()
        self.on("main", {"debts/gap-one.md": DEBT_TEXT}, "untooled push")  # a record the head lacks: the page goes stale on the merge
        main_tip = self.head("main")
        page_sha = self.merge_and_page_pushed_on()
        live = self.head()
        self.assertEqual(live, page_sha, "fixture: the live head is not the page commit the tool pushed")
        merged = self.rev(f"{page_sha}^")
        self.assert_merge_shape(merged, draft, main_tip, clean=True)
        self.assert_page_scope(page_sha, merged)
        return draft, live, main_tip

    def test_a_green_live_run_over_a_draft_head_with_a_skipped_rollup_merges(self):
        # The draft head's rollup is skipped, and head_state reads a skipped all-jobs-passed as pending. The live head's own run is green, and under a
        # named list that run proves the live head, so no check of the draft is needed.
        draft, live, main_tip = self.merge_and_page_over_a_draft_head()
        self.rollup_reads(draft, "pending: all-jobs-passed", states={live: "green"})
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(rc, 0, "a live head with its own green run did not merge over a draft head whose rollup is skipped:\n" + out)
        self.assertTrue(getattr(self.host, "merged", False), out)
        self.assertEqual(self.host.waits, [], "waited on a run instead of merging on the live head's own green run:\n" + out)
        self.assert_healed_merge(out, main_tip, draft)

    def test_a_red_live_run_over_a_draft_head_with_a_skipped_rollup_refuses(self):
        # The live head's own run finished red. The pending rollup under it must not hide that: the refusal names the live head's red run.
        draft, live, main_tip = self.merge_and_page_over_a_draft_head()
        self.rollup_reads(draft, "pending: all-jobs-passed", states={live: "red: all-jobs-passed: fail"})
        refs_before = self.refs()
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertFalse(getattr(self.host, "merged", False), "merged a live head whose own run finished red:\n" + out)
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.refs(), refs_before, "pushed over a live head whose own run finished red:\n" + out)
        self.assertIn("red: all-jobs-passed", out, "the refusal does not name the red own run of the live head:\n" + out)

    def test_a_pending_live_run_over_a_green_draft_head_still_merges_control(self):
        # Control, passes on today's code: the green head under the heal proves the merge while the live head's own run is still pending.
        draft, live, main_tip = self.merge_and_page_over_a_draft_head()
        self.rollup_reads(draft, "green", states={live: "pending: all-jobs-passed"})
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(rc, 0, "a pending live run did not merge on the green proven head under the heal:\n" + out)
        self.assertTrue(getattr(self.host, "merged", False), out)
        self.assertEqual(self.host.waits, [], "waited on the live head's own pending run:\n" + out)

    def test_an_unread_live_run_over_a_green_draft_head_refuses_control(self):
        # Control, passes on today's code: an unread own run of the live head is never a green proof, whatever the head under it reads.
        draft, live, main_tip = self.merge_and_page_over_a_draft_head()
        self.rollup_reads(draft, "green", states={live: "unknown (the read of the head's checks failed: HTTP 500)"})
        refs_before = self.refs()
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertFalse(getattr(self.host, "merged", False), "merged a live head whose own run was unread, on the green head under it:\n" + out)
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.refs(), refs_before, "pushed over a live head whose own run was unread:\n" + out)
        self.assertIn("unknown", out, "the refusal does not name the unread own run of the live head:\n" + out)

    def test_a_skipped_live_run_over_a_skipped_draft_head_refuses_control(self):
        # Control, passes on today's code: with both rollups skipped, neither head is proven, so the merge is refused and nothing waits.
        draft, live, main_tip = self.merge_and_page_over_a_draft_head()
        self.rollup_reads(draft, "pending: all-jobs-passed", states={live: "pending: all-jobs-passed"})
        refs_before = self.refs()
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertFalse(getattr(self.host, "merged", False), "merged with both rollups skipped:\n" + out)
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.refs(), refs_before, "pushed with both rollups skipped:\n" + out)
        self.assertEqual(self.host.waits, [], "waited on a skipped run instead of refusing:\n" + out)
        self.assertIn("pending: all-jobs-passed", out, "the refusal does not name the skipped rollup:\n" + out)

    def test_a_hand_commit_over_a_heal_merges_on_its_own_green_run_control(self):
        # Control, today's rule: a commit a person pushed on top ends the walk, so the heal under it is not carried. The commit's own green run proves the merge.
        draft, live, main_tip = self.merge_and_page_over_a_draft_head()
        self.on("feat", {"lane-note.txt": "a lane commit above the heal\n"}, "lane commit")
        hand = self.head()
        self.assertNotEqual(hand, live, "fixture: the lane commit did not move the branch off the heal")
        self.rollup_reads(hand, "green")
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(rc, 0, "a hand commit with its own green run did not merge:\n" + out)
        self.assertTrue(getattr(self.host, "merged", False), out)
        self.assertEqual(self.host.waits, [], "waited on a run instead of merging on the hand commit's own green run:\n" + out)

    def test_a_hand_commit_over_a_heal_with_its_own_run_pending_refuses_control(self):
        # Control, today's rule: the green head under the heal does not carry over a commit a person pushed on top, whose own run is pending.
        draft, live, main_tip = self.merge_and_page_over_a_draft_head()
        self.on("feat", {"lane-note.txt": "a lane commit above the heal\n"}, "lane commit")
        hand = self.head()
        self.assertNotEqual(hand, live, "fixture: the lane commit did not move the branch off the heal")
        self.rollup_reads(draft, "green", states={hand: "pending: all-jobs-passed"})
        refs_before = self.refs()
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertFalse(getattr(self.host, "merged", False), "merged a hand commit whose own run is pending, on the green head under it:\n" + out)
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.refs(), refs_before, "pushed over a hand commit whose own run is pending:\n" + out)
        self.assertIn("pending: all-jobs-passed", out, "the refusal does not name the pending own run of the hand commit:\n" + out)

    # Ruling (owner, 15:36 CST Nov 23, 2026, option a): no cap on stacked clean merges of main above a proven head, on either path. A busy main
    # never forces a second full CI run: main's own run after the merge is the net. The live head's own run decides only when it is red or unread.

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

    def test_an_unread_own_run_on_a_page_only_heal_refuses_as_unknown(self):
        # A page-only heal whose own run the tool could not read is unknown: the green parent does not stand in for it, and nothing is pushed or merged.
        proven, heal = self.page_only_heal_on_stale_head()
        self.rollup_reads(proven, states={heal: "unknown (the read of the heal's checks failed: HTTP 500)"})
        refs_before = self.refs()
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertFalse(getattr(self.host, "merged", False), "merged a page-only heal whose own run was unread, on its parent's proof:\n" + out)
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.refs(), refs_before, "pushed over a page-only heal whose own run was unread:\n" + out)
        self.assertIn("unknown", out, "the refusal does not name the unread own run:\n" + out)

    def lint_carried_head(self, kind, live_state):
        """A proven head whose run reads pending, with the live head above it carried by `kind`: "merge" (one clean merge of main) or "heal"
        (a page-only heal). The live head's own run reads `live_state`, and a lane-lint PASS names the live head. -> (the proven head, the live head)."""
        proven, live = self.main_merged_in_above_green_head() if kind == "merge" else self.page_only_heal_on_stale_head()
        self.host.issue_comments = lambda since: ({}, {7: [lint_body(live)]}, {}, {})  # the lane-lint PASS on the live head, as the comment read gives it
        self.rollup_reads(proven, "pending: all-jobs-passed", states={live: live_state})
        return proven, live

    # A lane-lint PASS on the live head lifts the pending run of the proven head under it. The live head's own run is then never read, so a red
    # or unread own run does not refuse a clean merge of main or a page-only heal. Decision merge-needs-current-base.

    def test_a_lint_pass_over_a_pending_proof_refuses_a_clean_main_merge_on_its_own_red_run(self):
        self.lint_carried_head("merge", "red: all-jobs-passed: fail")
        refs_before = self.refs()
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertFalse(getattr(self.host, "merged", False), "merged a clean main merge whose own run finished red, on a lane-lint PASS:\n" + out)
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.refs(), refs_before, "pushed over a clean main merge whose own run finished red:\n" + out)
        self.assertIn("red: all-jobs-passed", out, "the refusal does not name the red own run of the clean merge:\n" + out)

    def test_a_lint_pass_over_a_pending_proof_refuses_a_page_only_heal_on_its_own_red_run(self):
        self.lint_carried_head("heal", "red: all-jobs-passed: fail")
        refs_before = self.refs()
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertFalse(getattr(self.host, "merged", False), "merged a page-only heal whose own run finished red, on a lane-lint PASS:\n" + out)
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.refs(), refs_before, "pushed over a page-only heal whose own run finished red:\n" + out)
        self.assertIn("red: all-jobs-passed", out, "the refusal does not name the red own run of the heal:\n" + out)

    def test_a_lint_pass_over_a_pending_proof_refuses_a_clean_main_merge_with_its_own_run_unread(self):
        self.lint_carried_head("merge", "unknown (the read of the merge's checks failed: HTTP 500)")
        refs_before = self.refs()
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertFalse(getattr(self.host, "merged", False), "merged a clean main merge whose own run was unread, on a lane-lint PASS:\n" + out)
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.refs(), refs_before, "pushed over a clean main merge whose own run was unread:\n" + out)
        self.assertIn("unknown", out, "the refusal does not name the unread own run of the clean merge:\n" + out)

    def test_a_lint_pass_over_a_pending_proof_refuses_a_page_only_heal_with_its_own_run_unread(self):
        self.lint_carried_head("heal", "unknown (the read of the heal's checks failed: HTTP 500)")
        refs_before = self.refs()
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertFalse(getattr(self.host, "merged", False), "merged a page-only heal whose own run was unread, on a lane-lint PASS:\n" + out)
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.refs(), refs_before, "pushed over a page-only heal whose own run was unread:\n" + out)
        self.assertIn("unknown", out, "the refusal does not name the unread own run of the heal:\n" + out)

    def test_a_lint_pass_over_a_pending_proof_merges_a_clean_main_merge_with_its_own_run_pending(self):
        self.lint_carried_head("merge", "pending: all-jobs-passed")
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(rc, 0, "a lane-lint PASS on the live head did not merge a clean main merge above a pending proof:\n" + out)
        self.assertTrue(getattr(self.host, "merged", False), out)
        self.assertEqual(self.host.waits, [], "waited on the merge's own pending run instead of merging on the PASS:\n" + out)

    def test_a_lint_pass_over_a_pending_proof_merges_a_page_only_heal_with_its_own_run_pending(self):
        self.lint_carried_head("heal", "pending: all-jobs-passed")
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(rc, 0, "a lane-lint PASS on the live head did not merge a page-only heal above a pending proof:\n" + out)
        self.assertTrue(getattr(self.host, "merged", False), out)
        self.assertEqual(self.host.waits, [], "waited on the heal's own pending run instead of merging on the PASS:\n" + out)

    def test_relayed_yes_holds_after_heal_under_list(self):
        # The relayed yes names H, the proven head. H' is H with main merged in and the page rebuilt: a heal commit. Under a named list the yes
        # still holds across H', and H's proof merges H'. Today only a requiredChecks "none" lets a base merge sit above the relayed head.
        self.set_required(["all-jobs-passed"])
        self.drop_pending_record()
        self.on("feat", {"docs/records.md": page()})  # current for the head's own debts
        relayed = self.head()
        self.on("main", {"debts/gap-one.md": DEBT_TEXT}, "untooled push")
        main_tip = self.head("main")
        self.rollup_reads(relayed)
        pushed = self.merge_and_page_pushed_on()
        self.assertNotEqual(self.head(), relayed, "scope: the live head did not move off the relayed head")
        self.assertEqual(self.show("feat", merge.RECORDS_PAGE), page("gap-one").strip(), "scope: the pushed page is not current")
        rc, out = self.run_merge_once("7", "--confirm", "--head", relayed)
        self.assertEqual(rc, 0, "under a list a relayed yes did not hold across the heal commit:\n" + out)
        self.assertEqual(self.rev("origin/main^2"), pushed, "the merge did not take the heal commit that was pushed")
        self.assert_healed_merge(out, main_tip, relayed)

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

    def test_under_none_a_stale_page_on_a_blocked_head_refuses_before_the_heal_pushes(self):
        self.set_required("none")
        self.drop_pending_record()
        self.on("feat", {"docs/records.md": page("ghost")})  # a page that names a debt nobody has
        self.assertEqual(self.show("feat", merge.RECORDS_PAGE), page("ghost").strip(), "scope: the head's page is not the stale page")
        read = self.host.pr
        self.host.pr = lambda n: dict(read(n), merge_state="BLOCKED")  # GitHub reads the head BLOCKED, so the heal's commit would not merge
        self.assertEqual(self.host.pr(7)["merge_state"], "BLOCKED", "scope: the pull request does not read BLOCKED")
        refs_before = self.refs()
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(self.refs(), refs_before, "the heal pushed onto a BLOCKED head:\n" + out)
        self.assertEqual(rc, 1, "a BLOCKED head with a stale page did not refuse:\n" + out)
        self.assertIn("reads BLOCKED", out, "the refusal does not say the head reads BLOCKED:\n" + out)
        self.assertIn(merge.HEAL_BLOCKED, out, "the refusal does not carry the heal's BLOCKED text:\n" + out)
        self.assertEqual(self.host.waits, [], "the BLOCKED refusal waited on a check")
        self.assertFalse(getattr(self.host, "merged", False), out)

    def test_a_pr_that_adds_a_debt_gets_the_page_in_the_claim_commit(self):
        self.on("feat", {"debts/gap-one.md": DEBT_TEXT})
        before = self.head()
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.show("main", "docs/records.md"), page("gap-one").strip())
        self.assertEqual(self.claims(), 1)
        self.assertEqual(sh(self.co, "git", "rev-list", "--count", f"{before}..origin/main^2"), "1")  # one commit, claim and page together
        changed = sh(self.co, "git", "show", "--name-only", "--format=", "origin/main^2").splitlines()
        self.assertIn("docs/records.md", changed)
        self.assertIn("docs/decisions/second.md", changed)
        self.assertEqual(self.log1("%(trailers:key=Record-claim,valueonly)", "origin/main^2").strip(), "D-002")

    def test_pr_1009_ready_on_a_base_with_no_kinds_heals_its_own_stale_page_on_a_green_head(self):
        # Ruling R1 (owner, 10:49 CST Nov 23, 2026): a page-only commit the tool adds rides the proof of the head under it. Base kinds [] under a
        # named list: on a green head the tool pushes the page alone and merges it. No stamp runs and no number is claimed.
        mark = stamp_marker(self)
        self.kinds_off()
        self.set_required(["checks"], kinds=[])
        self.on("feat", {"debts/gap-one.md": DEBT_TEXT})
        self.rollup_reads(self.head())
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, "a page-only heal on a green head did not merge:\n" + out)
        self.assertTrue(getattr(self.host, "merged", False), out)
        self.assertFalse(os.path.exists(mark), "stamp.mjs ran")
        self.assertEqual(self.claims(), 0, "claimed a number for a page heal")
        self.assertEqual(self.show("main", merge.RECORDS_PAGE), page("gap-one").strip(), "main's page is not the rebuilt one")
        self.assertEqual(self.host.waits, [], "the heal waited on a check")

    def test_a_ready_pr_with_kinds_and_nothing_to_claim_refuses_a_stale_page_on_a_red_or_pending_head(self):
        # Ruling R1 (owner, 10:49 CST Nov 23, 2026): the heal rides a green proof only. With kinds on and nothing to claim, a stale page whose
        # proven head reads red or pending refuses before any push or wait, and the refusal names that state.
        self.set_required(["checks"])
        self.drop("feat", "docs/decisions/second.md", "drop the pending decision")
        self.on("feat", {"docs/records.md": page("ghost")})  # a page that names a debt nobody has
        head = self.head()
        for state in ("red: checks: fail", "pending: checks"):
            with self.subTest(state=state):
                self.rollup_reads(head, state)
                refs_before = self.refs()
                rc, out = self.run_merge("7", "--confirm")
                self.assert_refused_untouched(rc, out, refs_before)
                self.assertIn(state, out, "the refusal does not name the proven head's state " + state + ":\n" + out)

    def test_a_claim_head_on_a_base_with_no_stamp_kinds_refuses_a_stale_page_and_names_the_revert(self):
        # The base stamps nothing, so the head's Record-claim is not resumed. The draft step refuses a claim head, so the old
        # remedy (back to draft, then --confirm on the draft) loops. The path that works is to revert that claim commit first.
        self.kinds_off()
        self.claim_head({"debts/gap-one.md": DEBT_TEXT})
        refs_before = self.refs()
        rc, out = self.run_merge("7", "--confirm")
        self.assert_refused_untouched(rc, out, refs_before)
        self.assert_revert_remedy(out)

    def test_a_resumed_claim_with_a_stale_page_still_pushes_the_page(self):
        # Pinned: a claim the head already holds is resumed, and its stale page rides one commit on top of it, as before the ruling.
        self.claim_head({"debts/gap-one.md": DEBT_TEXT})
        before = self.head()
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)
        self.assertIn("already holds the claim D-002", out)
        after = self.rev("origin/main^2")  # the head's own commit, merged: feat is deleted after the merge
        self.assertNotEqual(after, before)
        self.assertEqual(sh(self.co, "git", "rev-list", "--count", f"{before}..{after}"), "1")
        self.assertEqual(self.log1("%s", after), "Rebuild the records page")
        self.assertEqual(self.log1("%(trailers:key=Record-claim,valueonly)", after).strip(), "")
        self.assertIn(merge.RECORDS_PAGE, self.log1("%(trailers:key=Drops-lines,valueonly)", after))
        self.assertEqual(self.show("main", merge.RECORDS_PAGE), page("gap-one").strip())
        self.assertEqual(self.host.waits, [], "confirm waited on a check")  # no wait: the head was read green, and nothing waits on the page commit
        self.assertTrue(getattr(self.host, "merged", False), out)

    def test_a_stale_page_on_a_draft_heals_even_when_the_pr_touches_no_record(self):
        # The heal of a stale page is the draft step's now: a ready pull request refuses it (the cases above).
        self.kinds_off()
        self.on("feat", {"docs/records.md": page("ghost")})  # a page that names a debt nobody has
        main_before = self.head("main")
        rc, out = self.draft_confirm()
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.log1("%s", "origin/feat"), "Rebuild the records page")
        self.assertEqual(self.show("feat", merge.RECORDS_PAGE), page().strip())
        self.assertEqual(self.host.readies, [], "the draft step pushed a page, so it did not mark the draft ready")
        self.assertEqual(self.head("main"), main_before, "the draft step moved main")
        self.assertFalse(getattr(self.host, "merged", False), out)

    def test_a_current_page_adds_no_commit_and_no_wait(self):
        self.kinds_off()
        self.on("feat", {"debts/gap-one.md": DEBT_TEXT, "docs/records.md": page("gap-one")})
        before = self.head()
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.rev("origin/main^2"), before)
        self.assertEqual(self.host.waits, [], "confirm waited on a check")
        self.assertTrue(os.path.exists(self.calls), "the generator did not run on a page that was already current")

    def test_a_base_that_is_not_the_default_is_left_alone(self):
        # A lane merged into an integration branch must not carry the page, or the
        # lanes conflict on it. The pull request that takes that branch into the default branch rebuilds it.
        sh(self.other, "git", "fetch", "-q", "origin")
        sh(self.other, "git", "push", "-q", "origin", "origin/main:refs/heads/integ")
        self.host.base = "integ"
        self.on("feat", {"debts/gap-one.md": DEBT_TEXT})
        before = self.head()
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)
        self.assertFalse(os.path.exists(self.calls), "the generator ran for a base that is not the default branch")
        self.assertEqual(self.rev("origin/integ^2"), before)
        self.assertNotIn("docs/records.md", self.tree_names("origin/integ"))

    def test_the_generator_runs_in_the_merge_worktree_in_records_only_mode(self):
        # The merge tool's own write of the records page runs the records-only mode, RECORDS_ONLY, and no other argument, in a detached merge-wt-
        # tree that is not the checkout. On the merge path the only other generator runs are page proofs (pages_generated): the plain run or
        # --concepts, in their own merge-wt- trees. No other caller runs the generator there, so the spy names each run's caller.
        # Phase one is a draft's ready pass, which runs the two generated-page writes in order: the plain run for the catalog, then the records-only
        # write last (decision records-index-at-merge), so the records page is the tool's render even when the head's plain run wrote it first. It
        # writes no concept page, though the head tracks one. Phase two is the merge path on the head that pass pushed.
        self.host.draft = True
        self.on("feat", {"debts/gap-one.md": DEBT_TEXT, "hooks/guard.sh": "echo guard\n", "docs/catalog.md": "stale catalog\n", CONCEPT_PAGE: concept_page_text()})
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)
        shape = ["concepts" if "--concepts" in args else "records-only" if RECORDS_ONLY in args else "catalog" for args in self.generator_calls()]
        self.assertEqual(shape, ["catalog", "records-only"], "the draft ready pass did not run the catalog write, then the records write, and no other: %s" % shape)
        rc, out = self.run_merge("7", "--confirm")  # marks the draft ready on the head phase one pushed; merges nothing
        self.assertEqual(rc, 0, out)
        before = self.generator_runs()
        runs = []
        tm.DraftReady.spy_rebuilds(self, [], runs)  # the one spy of the rebuild and generator runs, reused here
        rc, out = self.run_merge("7", "--confirm")  # the merge path, on that ready head
        self.assertEqual(rc, 0, out)
        self.assertTrue(getattr(self.host, "merged", False), "the merge path did not merge the head the ready pass pushed: %s" % out)
        ran = self.generator_calls()[before:]
        self.assertTrue(ran, "the generator never ran on the merge path")
        self.assertEqual(len(runs), len(ran), "a generator run on the merge path did not pass the spy: callers %s, runs %s" % (runs, ran))
        for kind, args in zip(runs, ran):
            if kind == "write":
                self.assertIn("--root", args, args)
                path = args[args.index("--root") + 1]
                self.assertEqual(set(args), {"--root", path, RECORDS_ONLY}, args)
                self.assertEqual(len(args), 3, args)
                self.assertTrue(os.path.basename(os.path.dirname(path)).startswith("merge-wt-"), path)  # the detached worktree
                self.assertNotEqual(os.path.realpath(path), os.path.realpath(self.co))
            elif kind == "proof":
                self.assertIn("--root", args, args)
                self.assertNotEqual(os.path.realpath(args[args.index("--root") + 1]), os.path.realpath(self.co), args)
            else:
                self.fail("a generator run on the merge path came from %r, not the records write or a page proof: %s" % (kind, args))
        self.assertIn("write", runs, "the merge path made no records write: callers %s" % runs)

    def test_the_preview_says_what_the_merge_will_do_to_the_page_and_presses_nothing(self):
        self.kinds_off()
        self.on("feat", {"debts/gap-one.md": DEBT_TEXT})
        before = self.refs()
        rc, out = self.run_merge("7")
        self.assertEqual(rc, 0, out)
        line = [l for l in out.splitlines() if l.startswith("  records:")]
        self.assertEqual(len(line), 1, out)
        self.assertIn("rebuild", line[0])
        self.assertEqual(self.refs(), before)
        self.assertEqual(self.worktrees(), 1)

    def test_the_ready_preview_says_confirm_heals_a_stale_page_with_no_claim_under_a_named_list(self):
        # Ruling R1 (owner, 10:49 CST Nov 23, 2026): under a named list confirm heals the tool's own page on a green proven head and merges that head,
        # so the preview says so, and does not name the refusal and its remedy.
        self.kinds_off()
        self.set_required(["checks"], kinds=[])
        self.on("feat", {"debts/gap-one.md": DEBT_TEXT})
        before = self.refs()
        rc, out = self.run_merge("7")
        self.assertEqual(rc, 0, out)
        line = self.preview_line(out, "records")
        self.assertIn("rebuild", line)
        self.assertIn("--confirm heals it", line, out)
        self.assertIn("merges that head once its checks are green", line, out)
        self.assertNotIn("refuses it", line, out)
        self.assertEqual(self.refs(), before)
        self.assertEqual(self.worktrees(), 1)

    def test_the_ready_preview_says_confirm_refuses_a_stale_page_on_a_red_or_pending_head_under_a_named_list(self):
        # Ruling R1 (owner, 10:49 CST Nov 23, 2026): a stale page heals under a named list only on a green proven head. The preview of a red or
        # pending head says confirm refuses it, names that state, and never says confirm heals it.
        self.kinds_off()
        self.set_required(["checks"], kinds=[])
        self.on("feat", {"debts/gap-one.md": DEBT_TEXT})
        head = self.head()
        for state in ("red: checks", "pending: checks"):
            with self.subTest(state=state):
                self.rollup_reads(head, state)
                before = self.refs()
                rc, out = self.run_merge("7")
                self.assertEqual(rc, 0, out)
                line = self.preview_line(out, "records")
                self.assertIn("--confirm refuses it", line, out)
                self.assertIn("(" + state + ")", line, "the preview does not name the head's state " + state + ":\n" + out)
                self.assertNotIn("heals it", line, "the preview says confirm heals a page on a head that is " + state + ":\n" + out)
                self.assertEqual(self.refs(), before)
                self.assertEqual(self.worktrees(), 1)

    def test_the_ready_preview_names_the_revert_for_a_claim_head_on_a_base_with_no_stamp_kinds(self):
        self.kinds_off()
        self.claim_head({"debts/gap-one.md": DEBT_TEXT})
        before = self.refs()
        rc, out = self.run_merge("7")
        self.assertEqual(rc, 0, out)
        line = self.preview_line(out, "records")
        self.assertIn("--confirm refuses it", line, out)
        self.assert_revert_remedy(line)
        self.assertEqual(self.refs(), before)
        self.assertEqual(self.worktrees(), 1)

    def test_the_ready_preview_does_not_refuse_a_claim_to_make_or_a_claim_held(self):
        # The refusal is for a stale page with nothing to claim or resume. A claim to make, and a claim the head holds, do not refuse.
        self.on("feat", {"debts/gap-one.md": DEBT_TEXT})  # the default config: a record to claim
        rc, out = self.run_merge("7")
        self.assertEqual(rc, 0, out)
        self.assertNotIn("refuses", self.preview_line(out, "records"), out)
        self.claim_head({"debts/gap-one.md": DEBT_TEXT})  # the same debt, and the claim now held: the resumed path
        rc, out = self.run_merge("7")
        self.assertEqual(rc, 0, out)
        self.assertIn("already claimed (D-002)", out)
        self.assertNotIn("refuses", self.preview_line(out, "records"), out)

    def test_the_preview_says_when_the_page_is_current(self):
        self.kinds_off()
        self.on("feat", {"debts/gap-one.md": DEBT_TEXT, "docs/records.md": page("gap-one")})
        before = self.refs()
        rc, out = self.run_merge("7")
        self.assertEqual(rc, 0, out)
        line = [l for l in out.splitlines() if l.startswith("  records:")]
        self.assertEqual(len(line), 1, out)
        self.assertIn("current", line[0])
        self.assertEqual(self.refs(), before)

    def test_a_generator_that_refuses_stops_with_one_line_and_pushes_nothing(self):
        self.kinds_off()
        self.on("feat", {"debts/bad.md": DEBT_TEXT})
        before = self.head()
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 1, out)
        lines = [l for l in out.splitlines() if "debts/bad.md has no What" in l]
        self.assertEqual(len(lines), 1, out)
        self.assertTrue(lines[0].startswith("merge: "), lines[0])
        self.assertNotIn("Traceback", out)
        self.assertEqual(self.head(), before)
        self.assertFalse(self.lock_ref())
        self.assertEqual(self.worktrees(), 1)

    def test_main_gaining_a_record_during_the_wait_refuses_and_reverts(self):
        # A push that did not use the tool: a debt lands on main and the page is not rebuilt. The merge result
        # would hold a stale page, so the merge must not happen.
        self.claim_head({"debts/gap-one.md": DEBT_TEXT})  # resumed, so the page commit is pushed and the proof runs after its wait
        before = self.head()
        self.host.on_claim = lambda: self.on("main", {"debts/rival-gap.md": DEBT_TEXT.replace("Gap one", "Rival gap")}, "untooled push")
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 1, out)
        self.assertIn("records page", out.lower())
        self.assertIn("stale", out.lower())
        self.assertIn("reverted", out)
        self.assertFalse(getattr(self.host, "merged", False), out)
        self.assertEqual(sh(self.co, "git", "diff", "--stat", before, "origin/feat"), "")
        self.assertFalse(self.lock_ref())
        self.assertEqual(self.worktrees(), 1)

    def test_main_gaining_an_unrelated_change_after_the_claim_merges_on_the_clean_merge(self):
        # Rule M3: main's new commit touches no path the head changes, so the merge of the two is clean and the green run stands.
        self.claim_head({"debts/gap-one.md": DEBT_TEXT})  # resumed, so the page commit is pushed and the proof runs after it
        self.host.on_claim = lambda: self.on("main", {"notes.txt": "unrelated\n"}, "untooled push")
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)
        self.assertIn("The green run stands", out)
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

    def test_the_preview_and_confirm_agree_on_a_resumed_head_that_needs_the_page(self):
        # The preview says the page needs a rebuild. Confirm skips the rebuild on a resumed head,
        # so the stale page is refused at the end. Both must agree: rebuild when the page lands, not otherwise.
        self.claim_head()
        rc, out = self.run_merge("7")
        self.assertEqual(rc, 0, out)
        self.assertIn("already claimed (D-002)", out)  # precondition: the head is a resumed claim
        line = [l for l in out.splitlines() if l.startswith("  records:")]
        self.assertEqual(len(line), 1, out)
        rc, out = self.run_merge("7", "--confirm")
        on_main = "docs/records.md" in self.tree_names("origin/main")
        self.assertEqual("rebuild" in line[0], on_main, f"{line[0]}\n{out}")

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

    def test_prepare_adds_no_commit_when_the_page_is_current(self):
        self.kinds_off()
        self.on("feat", {"debts/gap-one.md": DEBT_TEXT, "docs/records.md": page("gap-one")})
        before = (self.head(), self.head("main"))
        rc, out = self.draft_confirm()
        self.assertEqual(rc, 0, out)
        self.assertTrue(any("current" in l for l in out.splitlines()), out)
        self.assertEqual((self.head(), self.head("main")), before, "pushed a commit for a current page")
        self.assertEqual(self.host.readies, [7])
        self.assertFalse(getattr(self.host, "merged", False), out)

    def test_prepare_pushes_one_rebuild_commit_when_the_page_is_stale(self):
        self.kinds_off()
        self.on("feat", {"debts/gap-one.md": DEBT_TEXT})
        before = self.head()
        lock = merge.GitLock(self.co, now=lambda: self.now, pause=lambda s: None)
        with unittest.mock.patch.object(lock, "acquire", wraps=lock.acquire) as acquire:
            rc, out = self.draft_confirm(lock=lock)
        self.assertEqual(rc, 0, out)
        self.assertFalse(acquire.called, "the draft step took the merge lock")
        self.assertFalse(self.lock_ref())
        after = self.head()
        self.assertNotEqual(after, before)
        self.assertEqual(sh(self.co, "git", "rev-list", "--count", f"{before}..{after}"), "1")
        self.assertEqual(self.log1("%s", after), "Rebuild the records page")
        self.assertIn(merge.RECORDS_PAGE, self.log1("%(trailers:key=Drops-lines,valueonly)", after))
        self.assertEqual(self.log1("%(trailers:key=Record-claim,valueonly)", after).strip(), "")
        self.assertEqual(self.show("feat", merge.RECORDS_PAGE), page("gap-one").strip())
        self.assertEqual(self.host.readies, [], "the draft step pushed a page, so it did not mark the draft ready")
        self.assertFalse(getattr(self.host, "merged", False), out)

    def test_prepare_claims_no_record_numbers(self):
        # The pending decision on the head stays pending: claims are made at a ready confirm, never on the draft step.
        self.on("feat", {"debts/gap-one.md": DEBT_TEXT})
        before = self.head()
        rc, out = self.draft_confirm()
        self.assertEqual(rc, 0, out)
        after = self.head()
        self.assertNotEqual(after, before)
        self.assertEqual(sh(self.co, "git", "log", f"{before}..{after}", "--format=%s"), "Rebuild the records page")
        self.assertEqual(sh(self.co, "git", "log", f"{before}..{after}", "--format=%(trailers:key=Record-claim,valueonly)").strip(), "")
        self.assertIn("id: pending", self.show("feat", "docs/decisions/second.md"))
        self.assertEqual(self.host.readies, [], "the draft step pushed a page, so it did not mark the draft ready")

    def test_prepare_then_confirm_merges_the_head_prepare_pushed(self):
        # The one CI run of a batch: the draft confirm pushes the page and stays a draft. The next confirm finds the page current,
        # pushes nothing and marks the pull request ready. The confirm after that merges the sha the draft step pushed.
        self.kinds_off()
        self.on("feat", {"debts/gap-one.md": DEBT_TEXT})
        rc, out = self.draft_confirm()
        self.assertEqual(rc, 0, out)
        prepared = self.head()
        self.assertTrue(self.host.draft, "the draft confirm marked the pull request ready after it pushed the page")
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.head(), prepared, "the mark run pushed a commit")
        self.assertEqual(self.host.readies, [7], "the mark run did not mark it ready once")
        self.assertFalse(getattr(self.host, "merged", False), "the mark run merged the pull request: " + out)
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.host.readies, [7], "the merge run marked it ready again")
        # deleteBranch removes `feat` after the merge, so read the merge commit instead. Its second parent is the sha
        # the draft step pushed. The ready confirm pushed no commit after it, and waited on none.
        self.assertEqual(self.rev("origin/main^2"), prepared, "the ready confirm pushed a commit after the draft step")
        self.assertEqual(self.host.waits, [], "the ready confirm waited on a check")
        self.assertEqual(self.show("main", merge.RECORDS_PAGE), page("gap-one").strip())

    def test_prepare_draft_confirm_never_calls_merge_on_any_path(self):
        # One repo, four draft confirms in turn: a stale page, a current page, a refused push, and a head behind main.
        # On each, merge is never called and the pull request stays open.
        self.kinds_off()
        self.on("feat", {"debts/gap-one.md": DEBT_TEXT})
        asked = self.spy_merge()
        before = self.head()
        rc, out = self.draft_confirm()
        self.assertEqual(rc, 0, "stale page: " + out)
        self.assertNotEqual(self.head(), before, "stale page: no rebuild was pushed")
        self.assertEqual(asked, [], "stale page: merge was called")
        self.assertEqual(self.host.pr_state, "OPEN")
        rc, out = self.draft_confirm()  # the page is current now
        self.assertEqual(rc, 0, "current page: " + out)
        self.assertEqual(asked, [], "current page: merge was called")
        self.on("feat", {"debts/third-gap.md": DEBT_TEXT.replace("Gap one", "Third gap")})  # stale again
        before = self.head()
        self.reject_pushes("feat")
        rc, out = self.draft_confirm()
        self.assertNotEqual(rc, 0, "refused push: " + out)
        self.assertEqual(self.head(), before, "refused push: the head moved")
        self.assertEqual(len(self.host.readies), 1, "refused push: the pull request was marked ready")  # the stale page's run pushed and took no mark; the current page's run took the one; the refused push takes none
        self.assertEqual(asked, [], "refused push: merge was called")
        self.main_debt_conflicts()  # main moves on with a conflicting debt: the head is behind it
        rc, out = self.draft_confirm()
        self.assertNotEqual(rc, 0, "BEHIND: " + out)
        self.assertIn("BEHIND", out)
        self.assertEqual(asked, [], "BEHIND: merge was called")
        self.assertEqual(self.host.pr_state, "OPEN")

    def test_prepare_a_refused_ready_prints_one_line_and_keeps_the_push(self):
        self.kinds_off()
        self.on("feat", {"debts/gap-one.md": DEBT_TEXT})
        self.host.ready_refuse = "the host refused the change to ready"
        before = self.head()
        rc, out = self.draft_confirm()
        self.assertEqual(rc, 0, out)
        told = [l for l in out.splitlines() if "mark" in l.lower() and "ready" in l.lower()]
        self.assertEqual(len(told), 1, out)
        self.assertNotEqual(self.head(), before, "the push was not kept")
        self.assertEqual(self.show("feat", merge.RECORDS_PAGE), page("gap-one").strip())
        self.assertEqual(self.host.readies, [], "the draft step pushed a page, so it did not mark the draft ready")
        self.assertTrue(self.host.draft, "the refused ready cleared the draft flag")
        self.assertFalse(getattr(self.host, "merged", False), out)

    def test_prepare_goes_on_when_the_base_moved_by_a_clean_merge(self):
        self.kinds_off()
        self.on("feat", {"debts/gap-one.md": DEBT_TEXT})
        self.on("main", {"notes.txt": "unrelated\n"}, "untooled push")  # the head lacks the base tip; the merge of the two is clean, so the green run stands (M3)
        before = self.head()
        rc, out = self.draft_confirm()
        self.assertEqual(rc, 0, out)
        self.assertIn("The green run stands", out)
        self.assertNotIn("BEHIND", out)
        self.assertNotEqual(self.head(), before, "the stale page was not pushed")
        self.assertEqual(self.show("feat", merge.RECORDS_PAGE), page("gap-one").strip())
        self.assertEqual(self.host.readies, [], "the draft step pushed a page, so it did not mark the draft ready")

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

    def test_the_draft_preview_hints_the_push_when_the_head_holds_the_base_tip(self):
        self.kinds_off()
        self.on("feat", {"debts/gap-one.md": DEBT_TEXT})  # a stale page; the head holds the base tip, so --confirm on the draft pushes it
        before = self.refs()
        out = self.draft_preview()
        self.assertIn("--confirm on the draft", self.preview_line(out, "records"), out)
        self.assertEqual(self.refs(), before)

    def assert_refused_draft_preview_hints_no_push(self, out, state):
        base = self.preview_line(out, "base")
        self.assertIn(state, base, out)
        self.assertIn("refuses", base, out)
        self.assertIn("rebuild", self.preview_line(out, "records"), f"precondition: the page is stale\n{out}")
        self.assertNotIn("--confirm on the draft", self.preview_line(out, "records"), f"hints a push that --confirm refuses\n{out}")

    def test_the_draft_preview_hints_no_push_when_the_head_is_behind(self):
        # The draft step refuses a head that does not hold the base tip and conflicts with it, so there is no push to promise.
        self.kinds_off()
        self.on("feat", {"debts/gap-one.md": DEBT_TEXT})
        self.main_debt_conflicts()
        self.assert_refused_draft_preview_hints_no_push(self.draft_preview(), "BEHIND")

    def test_the_draft_preview_hints_no_push_when_the_base_cannot_be_read(self):
        self.kinds_off()
        self.on("feat", {"debts/gap-one.md": DEBT_TEXT})
        why = "cannot read whether 0123456789 holds origin/main, so the run cannot be proved current: boom"
        with unittest.mock.patch.object(merge, "holds_base", return_value=(why, None)):
            out = self.draft_preview()
        self.assert_refused_draft_preview_hints_no_push(out, "UNKNOWN")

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

    def test_prepare_a_pushed_page_with_a_refused_ready_does_not_read_as_a_failure(self):
        # A run that pushes a page does not call ready, so a refusal set here is never read. The push worked, so no line says "could not".
        self.kinds_off()
        self.on("feat", {"debts/gap-one.md": DEBT_TEXT})
        self.host.ready_refuse = "the host refused the change to ready"
        before = self.head()
        rc, out = self.draft_confirm()
        self.assertEqual(rc, 0, out)
        self.assertNotEqual(self.head(), before, "precondition: the page was pushed")
        self.assertEqual(self.host.readies, [], "the draft step pushed a page, so it did not mark the draft ready")
        self.assertNotIn("could not", out)

    # A base that lists a generated page in its .gitignore and holds none (origin/main after the page left the tree). The head's edit
    # of that page conflicts with the base (a modify/delete): the base has no page to take, so the repair removes the page.
    def drop_repo(self, name, edited, ignore=True):
        """A repository of its own in this run's folder, named `name`: main holds both generated pages and src/app.py, and feat edits each
        page of `edited`. Then main removes both pages, and lists them in .gitignore when `ignore`. -> (the repo, feat's sha, main's sha)."""
        repo = os.path.join(self.t, name)
        sh(self.t, "git", "init", "-q", "-b", "main", repo)
        put(os.path.join(repo, *merge.RECORDS_PAGE.split("/")), "# Records index\nv0\n")
        put(os.path.join(repo, *merge.CATALOG_PAGE.split("/")), "# Hook catalog\nv0\n")
        put(os.path.join(repo, "src", "app.py"), "x = 1\n")
        sh(repo, "git", "add", "-A"); sh(repo, "git", "commit", "-qm", "base")
        sh(repo, "git", "checkout", "-q", "-b", "feat")
        for rel in edited:
            put(os.path.join(repo, *rel.split("/")), "# edited by the lane\n")
        sh(repo, "git", "add", "-A"); sh(repo, "git", "commit", "-qm", "feat edits the pages")
        head = sh(repo, "git", "rev-parse", "HEAD")
        sh(repo, "git", "checkout", "-q", "main")
        sh(repo, "git", "rm", "-q", merge.RECORDS_PAGE, merge.CATALOG_PAGE)
        if ignore:
            put(os.path.join(repo, ".gitignore"), f"{merge.RECORDS_PAGE}\n{merge.CATALOG_PAGE}\n")
        sh(repo, "git", "add", "-A"); sh(repo, "git", "commit", "-qm", "main drops the pages")
        return repo, head, sh(repo, "git", "rev-parse", "HEAD")

    def test_page_conflict_only_counts_a_conflict_on_a_page_the_base_lists_and_drops(self):
        """page_conflict_only reads a conflict on a page the base's .gitignore lists and the base lacks as the records-page repair, for each
        page and for both. A page the base does not list is no such repair."""
        for name, edited, ignore, want in (("records, listed", [merge.RECORDS_PAGE], True, True),
                                           ("catalog, listed", [merge.CATALOG_PAGE], True, True),
                                           ("both, listed", [merge.RECORDS_PAGE, merge.CATALOG_PAGE], True, True),
                                           ("catalog, not listed", [merge.CATALOG_PAGE], False, False)):
            with self.subTest(name):
                repo, head, main = self.drop_repo(name.replace(", ", "-"), edited, ignore)
                state, files = merge.merge_read(repo, main, head)
                self.assertEqual((state, sorted(files)), ("conflict", sorted(edited)), "fixture: the conflict is not on the edited pages")
                self.assertEqual(merge.page_conflict_only(repo, "main", head), want, name)

    def test_a_conflict_on_a_page_the_base_drops_is_repaired_by_removing_it_and_stops_after_the_push(self):
        self.page_base()
        head = self.head_adds_gap_b()
        self.on("main", {merge.RECORDS_PAGE: None, ".gitignore": f"{merge.RECORDS_PAGE}\n"}, "untooled push: main drops the page")
        main_tip = self.head("main")
        self.assertEqual(self.clean_merge_tree(main_tip, head, names=True, cwd=self.bare), [merge.RECORDS_PAGE],
                         "fixture: the head and main do not conflict on the records page alone")
        self.rollup_reads(head)
        self.flag_follows_branch()
        rc, out = self.run_merge_once("7", "--confirm")
        self.assertEqual(rc, 1, "the repair of a page the base drops did not stop after its push:\n" + out)
        self.assertIn("dropped docs/records.md from feat", out, out)
        self.assertIn("Run --confirm again", out, out)
        self.assertFalse(getattr(self.host, "merged", False), "merged on the push that removed the page:\n" + out)
        self.assertEqual(self.host.waits, [], "the repair waited on a check before it stopped")
        healed = self.rev("origin/feat")
        self.assertEqual(self.parents_of(healed), [head, main_tip], "the pushed head is not one merge of the base onto the head")
        self.assertNotIn(merge.RECORDS_PAGE, self.tree_names(healed), "the pushed head still tracks the page the base drops")
        self.assertNotEqual(self.subject(healed), merge.PAGE_SUBJECT, "a page commit sits above the merge that removed the page")
        self.assertEqual(self.claims(), 0, "claimed a number for a page the repair removed")

    def test_a_draft_names_the_git_rm_that_settles_a_conflict_on_a_page_the_base_drops(self):
        self.page_base()
        head = self.head_adds_gap_b()
        self.on("main", {merge.RECORDS_PAGE: None, ".gitignore": f"{merge.RECORDS_PAGE}\n"}, "untooled push: main drops the page")
        rc, out = self.draft_confirm()
        self.assertEqual(rc, 1, "the draft step did not refuse a head that conflicts with a page the base drops:\n" + out)
        self.assertIn("`git rm docs/records.md`", out, "the draft step does not name the git rm that settles the conflict:\n" + out)
        self.assertEqual(self.head(), head, "a refused draft step pushed")

    def test_a_conflict_on_a_page_the_base_drops_is_previewed_as_a_removal_and_not_a_repair(self):
        self.page_base()
        head = self.head_adds_gap_b()
        self.on("main", {merge.RECORDS_PAGE: None, ".gitignore": f"{merge.RECORDS_PAGE}\n"}, "untooled push: main drops the page")
        self.rollup_reads(head)
        self.flag_follows_branch()
        rc, out = self.run_merge("7")
        self.assertEqual(rc, 0, out)
        base, records = self.preview_line(out, "base"), self.preview_line(out, "records")
        self.assertIn("removes it from the branch", base, "the base line does not say the merge removes the page from the branch:\n" + out)
        self.assertIn("drop docs/records.md from the branch", records, "the records line does not say the page leaves the branch:\n" + out)
        for line in (base, records):
            self.assertNotIn("repairs it", line, "a line of a dropped page says the merge repairs it:\n" + out)
            self.assertNotIn("rebuilt", line, "a line of a dropped page says the page is rebuilt:\n" + out)
        self.assertEqual(self.head(), head, "the preview pushed")

    def test_a_conflict_on_a_page_the_base_drops_beside_a_conflict_on_another_file_is_still_named_and_refused(self):
        self.page_base()
        self.head_adds_gap_b()
        self.on("feat", {"src/app.py": "x = 2\n"}, "feat: edits src/app.py")
        head = self.head()
        self.on("main", {merge.RECORDS_PAGE: None, ".gitignore": f"{merge.RECORDS_PAGE}\n", "src/app.py": "x = 3\n"},
                "untooled push: main drops the page and edits src/app.py")
        self.rollup_reads(head)
        self.flag_follows_branch()
        rc, out = self.run_merge("7")
        self.assertEqual(rc, 1, "the preview let a conflict on another file pass as a repair of the dropped page:\n" + out)
        self.assertIn("CONFLICTING", out, "the preview does not report the conflict beside the dropped page:\n" + out)
        self.assertNotIn("removes it from the branch", out, "the preview calls a conflict on another file a removal of the page:\n" + out)


class RecordsRebuildReal(tm.RecordsEnv):
    """The same seam with the real generator, lint/hook_catalog.py, as merge.RECORDS defaults to it."""
    def test_the_default_generator_is_the_one_in_this_checkout(self):
        want = os.path.join(HERE, "..", "lint", "hook_catalog.py")
        self.assertTrue(getattr(merge, "RECORDS", None), "merge.RECORDS is not defined")
        self.assertTrue(os.path.samefile(merge.RECORDS, want), merge.RECORDS)

    def test_a_pr_that_adds_a_debt_gets_a_real_page_on_main(self):
        # The default config: a record to claim, so the real page rides the claim commit. A ready pull request with no claim is refused.
        self.on("feat", {"debts/gap-one.md": DEBT_TEXT})
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)
        text = self.show("main", "docs/records.md")
        self.assertIn("gap-one", text)
        self.assertIn("../debts/gap-one.md", text)
        self.assertIn("The check misses one case.", text)

    def test_a_repo_with_no_records_gains_no_page_and_no_commit(self):
        # The tool runs the generator on every repo, so an empty repo must stay empty.
        self.kinds_off()
        before = self.head()
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.rev("origin/main^2"), before)
        self.assertNotIn("docs/records.md", self.tree_names("origin/main"))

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

    def test_a_conflict_only_on_the_page_is_refused_for_a_rebuild_before_any_push(self):
        # Only the generated page conflicts (add/add on both sides). The merged tree needs a page rebuild, which is a heal: it would push a
        # commit no check has read. The ready pull request is refused with the rebuild remedy, and the feat head stays where it was.
        # A conflict on the page reads as stale, never as unknown, so the refusal is the page's, not the conflict's.
        self.claim_head({"debts/gap-one.md": DEBT_TEXT})  # resumed: the head already holds its claim
        before = self.head()
        self.in_wait(lambda: self.on("main", {"debts/main-gap.md": DEBT_TEXT.replace("Gap one", "Main gap"), "docs/records.md": "records\n- main-gap\n"},
                                     "a debt and a hand-written page on main"))
        rc, out = self.run_merge("7", "--confirm")
        self.assertFalse(getattr(self.host, "merged", False), "the heal merged a page commit no check read:\n" + out)
        self.assertEqual(self.head(), before, "the heal pushed a page commit before it refused:\n" + out)
        self.assertEqual(rc, 1, out)
        self.assertRegex(out, r"rebuild[\s\S]*\bpush\b[\s\S]*\breview\b", "the refusal does not say to rebuild the page and push before review:\n" + out)

    def test_a_conflict_on_another_file_still_refuses_and_reverts(self):
        # A conflict outside the generated page must still stop the merge. This blocks a blanket
        # -X ours or -X theirs that would silence every conflict.
        self.claim_head({"debts/gap-one.md": DEBT_TEXT, "notes.txt": "head side\n"})
        before = self.head()
        self.in_wait(lambda: self.on("main", {"notes.txt": "main side\n"}, "a note on main"))
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 1, out)
        self.assertIn("does not merge cleanly", out)
        self.assertIn("reverted", out)
        self.assertFalse(getattr(self.host, "merged", False), out)
        self.assertEqual(sh(self.co, "git", "diff", "--stat", before, "origin/feat"), "")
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

    def test_a_generated_page_deleted_on_main_with_records_rebuilds_and_merges(self):
        # The control: a root with a record folder. The head's page is the generator's output for its debt, and main deletes
        # the page. The lane merges main and rebuilds the page before the confirm, so the confirm reads a head that holds main's
        # tip and merges it. The silent-undo check allows the page: it is the generator's output for the head, with no trailer needed.
        self.delete_edit_setup({"debts/gap-one.md": DEBT_TEXT}, generated=True, lane_heals=True)
        healed = self.lane_heal()
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)
        self.assertTrue(getattr(self.host, "merged", False), out)
        self.assertIn("gap-one", self.show("main", "docs/records.md"))
        self.assertEqual(self.rev("origin/main^2"), healed, "the confirm did not merge the head the lane pushed")

    def test_a_generated_page_with_a_drops_trailer_deleted_on_main_with_records_rebuilds_and_merges(self):
        # The twin: the same head with the Drops-lines trailer on its commit. The page is generated, so the drop of a base line
        # is excused, and the lane's heal and the merge go on as in the control.
        self.delete_edit_setup({"debts/gap-one.md": DEBT_TEXT}, generated=True, trailer=True, lane_heals=True)
        healed = self.lane_heal()
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)
        self.assertTrue(getattr(self.host, "merged", False), out)
        self.assertIn("gap-one", self.show("main", "docs/records.md"))
        self.assertEqual(self.rev("origin/main^2"), healed, "the confirm did not merge the head the lane pushed")

    def test_a_root_with_hooks_and_no_settings_merges(self):
        # The generator must not stop on "hook_catalog: cannot read settings.json": the records page can be rebuilt.
        self.on("feat", {"hooks/guard.sh": "#!/bin/sh\necho hi\n", "debts/gap-one.md": DEBT_TEXT})  # the default config: the page rides the claim
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)
        self.assertTrue(getattr(self.host, "merged", False), out)
        self.assertIn("gap-one", self.show("main", "docs/records.md"))
        changed = sh(self.co, "git", "diff", "--name-only", "origin/main^1", "origin/main").split()  # the merge commit
        self.assertIn("docs/records.md", changed)
        self.assertNotIn("docs/catalog.md", changed, changed)  # no generated catalog page: the records-only mode

    def test_the_merge_commit_carries_no_catalog_page(self):
        # The root renders a catalog, so the generator would write docs/catalog.md and the merge would bring it in.
        self.on("feat", {"settings.json": "{}\n", "hooks/.gitkeep": "", "skills/.gitkeep": "",
                         "decisions/agent-model-cap.md": "# Agent model cap\n\nOwner ruling. The table names each role model.\n",
                         "debts/gap-one.md": DEBT_TEXT})
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)
        self.assertTrue(getattr(self.host, "merged", False), out)
        self.rev("origin/main")  # fetches
        changed = sh(self.co, "git", "diff", "--name-only", "origin/main^1", "origin/main").split()
        self.assertIn("docs/records.md", changed)
        self.assertNotIn("docs/catalog.md", changed, changed)


class RecordsHeal(tm.RecordsEnv):
    """The heal of a page that conflicts with main: the merge commit that heals the page is pushed and merged in one run, with no
    wait on its checks. The fake generator writes the page, so the heal is a real conflict on docs/records.md. The keep-path cases
    that pinned the old third wait are retired (see the commit message); the heal's own records and drops-lines contract stays here."""
    def setUp(self):
        super().setUp()
        self.calls, self.prog = os.path.join(self.t, "records-calls.log"), os.path.join(self.t, "records.py")
        put(self.prog, FAKE_RECORDS)
        for p in (unittest.mock.patch.object(merge, "RECORDS", self.prog, create=True),
                  unittest.mock.patch.dict(os.environ, {"RECORDS_CALLS": self.calls})):
            p.start(); self.addCleanup(p.stop)

    def heal_setup(self, page=True):
        """The head holds its claim and adds a debt. During the head's wait, main adds a debt, and with page also a hand-written page that
        conflicts with the head's generated one. The merged tree then needs a page rebuild, which is a heal."""
        self.claim_head({"debts/gap-one.md": DEBT_TEXT})
        files = {"debts/main-gap.md": DEBT_TEXT.replace("Gap one", "Main gap")}
        if page:
            files["docs/records.md"] = "records\n- main-gap\n"
        self.in_wait(lambda: self.on("main", files, "a debt and a hand-written page on main" if page else "a debt on main"))

    def test_a_heal_with_no_page_conflict_is_refused_before_any_check_is_read(self):
        """Main adds a debt and no page edit, so the head's page is stale with no conflict. The merged tree still needs the rebuild, and the
        rebuild would be a commit no check has read. The per-lane run refuses it at once: no check wait, nothing pushed, nothing merged, and
        a line that tells the lane to rebuild the page and push before review (decision: two-step confirm)."""
        self.heal_setup(page=False)
        before = self.head()
        rc, out = self.run_merge("7", "--confirm")
        self.assertFalse(getattr(self.host, "merged", False), "the heal merged a page commit no check read:\n" + out)
        self.assertEqual(self.host.waits, [], "the heal waited on a check:\n" + out)
        self.assertEqual(self.head(), before, "the heal pushed a page commit before it refused:\n" + out)
        self.assertEqual(rc, 1, out)
        self.assertRegex(out, r"rebuild[\s\S]*\bpush\b[\s\S]*\breview\b", "the refusal does not say to rebuild the page and push before review:\n" + out)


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
