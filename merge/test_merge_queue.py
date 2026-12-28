#!/usr/bin/env python3
"""Queue cases of the merge tool (decision merge-split-by-family): the clash read with the entries ahead, the batch hint that
`merge <pr> --confirm` prints under a merge queue, and the take-out from the queue, moved out of merge/test_merge.py. Their bodies are
unchanged, but for one qualifier: a body that named its base class CloudSession now names it as tm.CloudSession.

Run: python3 merge/test_merge_queue.py
One class: python3 merge/test_merge_queue.py QueueClash

The fixtures stay in merge/test_merge.py, the one home. A TestCase there is read here as `tm.<name>` and never bound by name, so this
file collects only the classes below. Helpers and constants come from test_merge by name. setUpModule stands in what test_merge's own
setUpModule stands in, so a case here cannot start `claude -p`.
"""
import contextlib
import io
import json
import os
import re
import sys
import tempfile
import unittest
import unittest.mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import merge  # noqa: E402  merge/merge.py: the tool under test, the same module object test_merge.py patches
import combine_train  # noqa: E402  the build's verdict and measures (one home: merge/combine_train.py)
import test_merge as tm  # noqa: E402  the fixtures (merge/test_merge.py): bases and helpers, one home
from test_merge_phase_timing import PHASE_LINE  # noqa: E402  the form of a timing line, one home
from batch_history import expected_reason, folding_history, load_at, served_history  # noqa: E402  the batch-verdict fakes (testing/batch_history.py)
from test_merge import (  # noqa: E402
    LOCAL_SID, OTHER_PR_BODY, OWN_SESSION_LINK, QUEUE_RULE, ROLE_SESSION, SECTION_HEAD_FREE, SECTION_ON_MAIN, complete_config, cpu_wait,
    disk_floor, fail_section_diff, head_takes_base, install_model_guard, page, put, put_base_config, put_lf, run_folder, section_text, sh,
)


def setUpModule():
    install_model_guard()
    cpu_wait.start_quiet()  # the stand-ins test_merge's setUpModule stands in, for the same reasons
    disk_floor.start_clear()


class ModelGuard(tm.ModelGuard):
    """Inherits the test base's model guard case (test_merge.py), so this file's setUpModule is checked by it."""


QUEUE_HEAD_SECTION = "tests/guard/s43882-queue-head.py"  # QueueClash: the head's section file, number 43882
QUEUE_ENTRY_SECTION = "tests/guard/s43882-queue-entry.py"  # QueueClash: an entry ahead's section file that takes 43882 under another name
QUEUE_HIGH_SECTION = "tests/guard/s43890-queue-high.py"  # QueueClash: an entry ahead's higher section, which the free number must clear
QUEUE_RENUMBERED_TO = "tests/guard/s43885-hook-timeout-row.py"  # QueueClash: SECTION_ON_MAIN renamed to 43885 by an entry ahead, keeping its slug
QUEUE_RENUMBER_HEAD = "tests/guard/s43885-queue-head.py"  # QueueClash: the head's section file, number 43885, the number the renamed file takes
QUEUE_EDIT_HEAD = "tests/guard/s43880-queue-edit-head.py"  # QueueClash: the head's section file, number 43880, the number SECTION_ON_MAIN holds on main
QUEUE_NEXT_SECTION = "tests/guard/s43883-queue-next.py"  # QueueClash: a section file the head adds beside a file it shares with an entry ahead, number 43883
QUEUE_HEAD_TOP = "tests/guard/s43900-queue-head-top.py"  # QueueClash: a section file the head adds above main and every entry ahead, so the free number must clear it
SECTION_TOP_ON_MAIN = "tests/guard/s43895-main-top.py"  # QueueClash: a section file main holds above every entry ahead, so the free number must clear it
SECTION_BODY = "".join('FAMILY_%d = "body line %d of a section file"\n' % (i, i) for i in range(12))  # QueueClash: git pairs a renamed file with its old path only when it has a body, so a renumbered section file reads as a rename

class QueueClash(tm.RecordsEnv):
    """queue_clash: before a queue run enqueues its head, it test-merges the head with the head of each entry the queue holds ahead. A conflict
    refuses the enqueue and names the entry and its files. A conflict only in generated pages says so. A head that merges clean with each entry
    ahead enqueues. A read that cannot finish refuses the enqueue and nothing enqueues: a queue that cannot be read, a head the clone cannot
    fetch, or a merge-tree with no answer. A guard section number that an entry ahead adds, or renames a section file to, is held: a head that
    adds it is refused, and the refusal names the next free number above every section of main, the head and the entries ahead."""

    def setUp(self):
        super().setUp()
        self.use_fake_records()
        self.host.queue = QUEUE_RULE
        put_base_config(self, complete_config())
        self.drop("feat", "docs/decisions/second.md", "drop the pending decision: the run claims nothing")
        self.on("feat", {merge.RECORDS_PAGE: page()}, "the records page, current for the head's own debts")

    def queue_entry(self, name, files, base="origin/main"):
        """A merge-queue entry ahead of the head: a branch off `base` with `files` ({path: text}, a None text removes the path), pushed to origin. -> its head sha."""
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", name, base)
        for rel, text in files.items():
            if text is None:
                sh(o, "git", "rm", "-q", rel)
            else:
                put_lf(os.path.join(o, rel), text)
        sh(o, "git", "add", "-A"); sh(o, "git", "commit", "-qm", "entry " + name)
        sh(o, "git", "push", "-q", "origin", name)
        return sh(o, "git", "rev-parse", "HEAD")

    def head_takes(self, commit):
        """The head merges `commit` (an entry's head, or a commit inside an entry) and is pushed, as a stacked branch does. -> the new head sha."""
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", "feat", "origin/feat")
        sh(o, "git", "merge", "-q", "--no-ff", "--no-edit", commit)
        sh(o, "git", "push", "-q", "origin", "feat")
        return self.head()

    def merge_bases(self, head, entry):
        """-> the set of merge bases of `head` with the line main plus `entry`, as git gives them."""
        sh(self.co, "git", "fetch", "-q", "origin")
        return set(sh(self.co, "git", "merge-base", "--all", head, "origin/main", entry).split())

    def stacked_head(self):
        """Entry #9 is queued ahead, and the head merged its branch: the one merge base of the head with the line is entry #9's head, which main lacks. -> (head, entry head)."""
        entry = self.queue_entry("queued-below", {"below.txt": "the entry below\n"})
        head = self.head_takes(entry)
        self.host.queue_ahead = [(9, entry)]
        self.assertEqual(self.merge_bases(head, entry), {entry}, "fixture: entry #9's head is not the one merge base of the head with the line")
        self.assertNotIn("below.txt", self.tree_names("origin/main"), "fixture: entry #9 is already on main")
        self.assert_clean(head, entry)
        return head, entry

    def assert_enqueued(self, head, shape):
        rc, out = self.run_merge("7", "--confirm", "--head", head)
        self.assertEqual(rc, 0, shape + " was refused:\n" + out)
        self.assertEqual(self.host.enqueued, [(7, head)], shape + " did not enqueue:\n" + out)

    def assert_carry_refused(self, rc, out, enqueued):
        self.assertNotEqual(rc, 0, "a head that holds an unmerged entry ahead was not refused:\n" + out)
        self.assertEqual(enqueued, [], "the carrying head was enqueued:\n" + out)
        self.assertIn("#9", out, "the refusal does not name the carried entry:\n" + out)
        self.assertIn("holds the commits", out, "the refusal does not say that the head holds the entry's commits:\n" + out)

    def cloud_confirm(self, head):
        """-> (rc, output) of a confirm of #7 in a cloud session, by a lane."""
        self.cfg = tempfile.mkdtemp(dir=self.t)
        self.role_file = os.path.join(self.cfg, "state", "merge-role.json")
        self.host.repo = merge.LANE_MERGE_REPO
        with tm.CloudSession.cloud(self):  # the one home of a cloud session's environment and of a lane's role record
            tm.CloudSession.put_role(self, "lane", step="feat")
            return self.run_merge("7", "--confirm", "--head", head)

    def test_a_head_that_holds_an_entry_ahead_refuses_and_enqueues_nothing(self):
        # GitHub's queue dropped pull requests whose head held the head commit of an entry ahead, where that commit is the one merge base with the line.
        # The run also claims a number first, and the refusal reverts that claim: the head changes, so the text cannot promise the old head.
        drop = sh(self.other, "git", "log", "-1", "--format=%H", "origin/feat", "--", "docs/decisions/second.md")
        sh(self.other, "git", "checkout", "-q", "-B", "feat", "origin/feat")
        sh(self.other, "git", "revert", "--no-edit", drop)
        sh(self.other, "git", "push", "-q", "origin", "feat")
        head, _ = self.stacked_head()
        rc, out = self.run_merge("7", "--confirm", "--head", head)
        self.assert_carry_refused(rc, out, self.host.enqueued)
        self.assertIn("the claim is reverted", out, "fixture: the run claimed nothing, so no revert changed the head:\n" + out)
        self.assertNotIn("same head can be queued", out, "the refusal promises the same head after its claim revert changed it:\n" + out)

    def test_a_cloud_enqueue_refuses_a_head_that_holds_an_entry_ahead(self):
        head, _ = self.stacked_head()
        rc, out = self.cloud_confirm(head)
        self.assert_carry_refused(rc, out, self.host.cloud_enqueued)

    def test_an_unreadable_carried_entry_read_refuses_and_enqueues_nothing(self):
        # Every git merge-base that names both the head and entry #9's head exits 128, so whether the head carries #9 is unknown: the enqueue is refused with git's cause.
        head, entry = self.stacked_head()
        replies = [(128, "fatal: boom")] * 20
        starts = self.script_git(lambda words: words[0] == "merge-base" and entry in words and head in words, replies)
        rc, out = self.run_merge("7", "--confirm", "--head", head)
        self.assertNotEqual(rc, 0, "a head whose carried-entry read gave no answer was not refused:\n" + out)
        self.assertEqual(self.host.enqueued, [], "the head was enqueued although the carried-entry read failed:\n" + out)
        self.assertTrue(starts, "fixture: no merge-base read of the entry ran, so no read failed:\n" + out)
        self.assertIn("#9", out, "the refusal does not name the entry it could not compare:\n" + out)
        self.assertIn("boom", out, "the refusal does not carry the cause git gave:\n" + out)
        # The second carried-entry read, whether entry #9's head is on main, gives no answer: unknown too.
        del replies[:]  # merge-base runs for real again
        real, starts = merge.ancestry, []

        def unread(cwd, tip, base):
            if tip != entry:
                return real(cwd, tip, base)
            starts.append(base)
            return None, "git exited 128: fatal: no ancestry"
        with unittest.mock.patch.object(merge, "ancestry", unread):
            rc, out = self.run_merge("7", "--confirm", "--head", head)
        self.assertNotEqual(rc, 0, "a head whose landed read gave no answer was not refused:\n" + out)
        self.assertEqual(self.host.enqueued, [], "the head was enqueued although the landed read failed:\n" + out)
        self.assertTrue(starts, "fixture: no ancestry read of the entry ran, so no read failed:\n" + out)
        self.assertIn("is unknown", out, "the refusal does not say that the carried-entry read is unknown:\n" + out)
        self.assertIn("no ancestry", out, "the refusal does not carry the cause of the landed read:\n" + out)

    def test_a_head_that_holds_an_entry_ahead_and_newer_main_enqueues(self):
        # The head merged entry #9, then merged a newer main: two merge bases with the line. The queue took this shape (banchi 1360), so it enqueues.
        entry = self.queue_entry("queued-below", {"below.txt": "the entry below\n"})
        self.head_takes(entry)
        self.main_lands({"later.txt": "main moved after the entry\n"})
        self.host.queue_ahead = [(9, entry)]
        head = self.head()
        bases = self.merge_bases(head, entry)
        self.assertEqual(len(bases), 2, "fixture: the head does not have two merge bases with the line: %s" % bases)
        self.assertIn(entry, bases, "fixture: entry #9's head is not one of the bases")
        self.assert_clean(head, entry)
        # First in a shallow clone, which can show one base too many: these two bases are not to be trusted there.
        import git_reads
        real = git_reads.is_shallow

        def cut(where, **read):  # shallow for the carried-entry probe alone: other reads of the run would refuse first
            return True if sys._getframe(1).f_code.co_name == "carried_entries" else real(where, **read)
        with unittest.mock.patch.object(git_reads, "is_shallow", cut):
            rc, out = self.run_merge("7", "--confirm", "--head", head)
        self.assertNotEqual(rc, 0, "a head read in a shallow clone was not refused:\n" + out)
        self.assertEqual(self.host.enqueued, [], "the head was enqueued from a shallow clone:\n" + out)
        self.assertIn("git fetch --unshallow", out, "the refusal does not name the shallow clone's remedy:\n" + out)
        self.assert_enqueued(head, "a head with entry #9's head and a newer main as bases")

    def test_a_head_that_holds_part_of_an_entry_ahead_enqueues(self):
        # The head merged the first commit of entry #9, not its head. No drop of this shape was seen.
        first = self.queue_entry("queued-below", {"below.txt": "the first commit\n"})
        entry = self.queue_entry("queued-below", {"below-2.txt": "the second commit\n"}, base=first)
        head = self.head_takes(first)
        self.host.queue_ahead = [(9, entry)]
        self.assertEqual(self.merge_bases(head, entry), {first}, "fixture: the head does not hold the first commit alone")
        self.assert_clean(head, entry)
        self.assert_enqueued(head, "a head with part of entry #9")

    def test_a_head_inside_an_entry_ahead_enqueues(self):
        # Entry #9 was cut from the head, so #9 holds the head and the head holds none of #9's own commits.
        head = self.head()
        entry = self.queue_entry("queued-above", {"above.txt": "the entry above\n"}, base="origin/feat")
        self.host.queue_ahead = [(9, entry)]
        self.assertEqual(self.merge_bases(head, entry), {head}, "fixture: the entry ahead does not hold the head")
        self.assert_clean(head, entry)
        self.assert_enqueued(head, "a head that an entry ahead holds")

    def test_a_head_that_holds_a_listed_entry_already_on_main_enqueues(self):
        # Entry #9's head is on main and the queue still lists it: the head carries nothing unmerged.
        head, entry = self.stacked_head()
        sh(self.other, "git", "push", "-q", "origin", entry + ":refs/heads/main")
        self.assertIn("below.txt", self.tree_names("origin/main"), "fixture: entry #9 did not land on main")
        self.assertEqual(self.merge_bases(head, entry), {entry}, "fixture: entry #9's head is not the one merge base, so the landed state is not what is judged")
        self.assert_enqueued(head, "a head that holds a listed entry already on main")

    def test_a_head_already_queued_is_not_refused_for_the_entry_it_holds(self):
        # The queue holds #7 itself again, beside entry #9, whose head #7 holds: the own entry is queued already, so nothing is refused.
        head, entry = self.stacked_head()
        self.host.queue_ahead = [(9, entry), (7, head)]
        self.assert_enqueued(head, "a head that the queue already holds")

    def test_a_cloud_enqueue_never_skips_the_clash_read(self):
        # A cloud session enqueues by REST, so it owes the same clash read as a computer: a head that conflicts with an entry ahead never enqueues.
        self.on("feat", {"clash.txt": "the head's side\n"})
        entry = self.queue_entry("queued-cloud", {"clash.txt": "the entry's side\n"})
        self.host.queue_ahead = [(9, entry)]
        head = self.head()
        self.assert_conflict(head, entry, "clash.txt")
        rc, out = self.cloud_confirm(head)
        self.assertNotEqual(rc, 0, "a cloud confirm of a head that conflicts with an entry ahead was not refused:\n" + out)
        self.assertEqual(self.host.cloud_enqueued, [], "the conflicting head was enqueued by the cloud route:\n" + out)
        self.assertIn("#9", out, "the refusal does not name the entry ahead:\n" + out)
        self.assertIn("clash.txt", out, "the refusal does not name the conflicting file:\n" + out)

    def assert_conflict(self, head, entry, path):
        """The scope the refusal rests on: git's merge-tree finds the head and the entry in conflict, on `path` alone."""
        sh(self.co, "git", "fetch", "-q", "origin")
        self.assertEqual(merge.conflicting_files(self.co, head, entry), ("conflict", [path]), "fixture: the head and the entry do not conflict on " + path)

    def assert_clean(self, head, entry):
        """The scope a section refusal rests on: git's merge-tree finds the head and the entry clean, so no file clash is the cause. Read in the second
        clone, as the clean case reads it: the clone under test keeps no entry head."""
        sh(self.other, "git", "fetch", "-q", "origin")
        self.assertEqual(merge.conflicting_files(self.other, head, entry)[0], "clean", "fixture: the head and the entry do not merge clean, so merge-tree could be the cause")

    def main_lands(self, files):
        """main takes `files` after the head was cut, and the head takes that base, as a lane does before its run (merge-needs-current-base): a refusal
        in the cases that use it is the section read's, not a moved base's."""
        self.main_moves(files)
        head_takes_base(self)

    def free_number_fixture(self, head_files):
        """main holds 43880 and 43895, the highest number of all. Entry #9 adds 43882 under another name, and entry #10 adds 43890, both ahead of the head.
        The head takes main's base and adds `head_files` ({path: text}). -> (entry #9's head, entry #10's head)."""
        self.main_lands({SECTION_ON_MAIN: section_text(43880) + SECTION_BODY, SECTION_TOP_ON_MAIN: section_text(43895)})
        clash = self.queue_entry("queued-s", {QUEUE_ENTRY_SECTION: section_text(43882)})
        high = self.queue_entry("queued-h", {QUEUE_HIGH_SECTION: section_text(43890)})
        self.on("feat", head_files)
        self.host.queue_ahead = [(9, clash), (10, high)]
        return clash, high

    def test_a_conflict_with_an_entry_ahead_refuses_and_enqueues_nothing(self):
        # The head and the entry ahead both add clash.txt with other text, so the queue would drop the head as UNMERGEABLE.
        self.on("feat", {"clash.txt": "the head's side\n"})
        entry = self.queue_entry("queued-a", {"clash.txt": "the entry's side\n"})
        self.host.queue_ahead = [(9, entry)]
        head = self.head()
        self.assert_conflict(head, entry, "clash.txt")
        rc, out = self.run_merge("7", "--confirm", "--head", head)
        self.assertNotEqual(rc, 0, "a head that conflicts with an entry ahead was not refused:\n" + out)
        self.assertEqual(self.host.enqueued, [], "the refused head was enqueued anyway")
        self.assertIn("#9", out, "the refusal does not name the entry ahead:\n" + out)
        self.assertIn("clash.txt", out, "the refusal does not name the conflicting file:\n" + out)

    def test_a_clean_entry_ahead_lets_the_head_enqueue(self):
        # The head and the entry ahead add different files, and each adds a guard section file under a different number (43881 and 43882), so
        # git's merge-tree finds no clash and no section number is held twice: the entry is clean for the head, and the head enqueues.
        # The clone lacks the entry's head until the run fetches it: the run fetches the branch heads before the lock, then reads the entry.
        self.on("feat", {"head-only.txt": "the head's side\n", SECTION_HEAD_FREE: section_text(43881)})
        entry = self.queue_entry("queued-c", {"entry-only.txt": "the entry's side\n", QUEUE_ENTRY_SECTION: section_text(43882)})
        self.host.queue_ahead = [(9, entry)]
        head = self.head()
        self.assertEqual(merge.missing_commits(self.co, entry), [entry], "fixture: the clone already holds the entry's head, so the run need not fetch it")
        sh(self.other, "git", "fetch", "-q", "origin")  # the fixture's check reads in the second clone; the clone under test keeps no entry head
        self.assertEqual(merge.conflicting_files(self.other, head, entry)[0], "clean", "fixture: the head and the entry do not merge clean")
        rc, out = self.run_merge("7", "--confirm", "--head", head)
        self.assertEqual(rc, 0, "a head that merges clean with an entry ahead was refused:\n" + out)
        self.assertEqual(self.host.enqueued, [(7, head)], "the head did not enqueue behind a clean entry ahead:\n" + out)
        self.assertEqual(self.host.queue_lock, [True], "the queue was not read once, under the merge lock: the clash read belongs in the enqueue span:\n" + out)
        self.main_lands({"later.txt": "main moved after the entry's own base\n"})  # the head takes a newer main than the entry was cut from: the two share main's commits alone
        self.host.enqueued = []
        self.assert_enqueued(self.head(), "a head that merged main after the entry's base")

    def test_a_conflict_only_in_generated_pages_is_labelled(self):
        # The head and the entry ahead both write the records page. The generator writes a generated page, so either side can be taken, and the refusal says so.
        # A concept page holds hand text, so a conflict on one is never said to be one that either side settles.
        head = self.head()
        rc, out = self.run_merge("7", "--confirm", "--head", head)  # the control: with no entry ahead, the head enqueues
        self.assertEqual(self.host.enqueued, [(7, head)], "scope: the head did not enqueue with no entry ahead:\n" + out)
        self.host.enqueued = []
        entry = self.queue_entry("queued-b", {merge.RECORDS_PAGE: page("ghost")})
        self.host.queue_ahead = [(9, entry)]
        self.assert_conflict(head, entry, merge.RECORDS_PAGE)
        rc, out = self.run_merge("7", "--confirm", "--head", head)
        self.assertNotEqual(rc, 0, "a head that conflicts on the records page with an entry ahead was not refused:\n" + out)
        self.assertEqual(self.host.enqueued, [], "the refused head was enqueued anyway")
        label = "only generated pages, which hold no hand text, so either side will do"
        self.assertIn(label, out, "the conflict in generated pages is not labelled:\n" + out)
        concept = "docs/concepts/pilot.md"
        self.on("feat", {concept: "# Pilot\n\nthe head's text\n"})
        head = self.head()
        entry = self.queue_entry("queued-k", {concept: "# Pilot\n\nthe entry's text\n"})
        self.host.queue_ahead = [(9, entry)]
        self.assert_conflict(head, entry, concept)
        rc, out = self.run_merge("7", "--confirm", "--head", head)
        self.assertNotEqual(rc, 0, "a head that conflicts on a concept page with an entry ahead was not refused:\n" + out)
        self.assertIn(concept, out, "scope: the refusal does not name the concept page, so the label was not judged:\n" + out)
        self.assertNotIn("either side will do", out, "a concept page, which holds hand text, is said to take either side:\n" + out)

    def test_an_unreadable_queue_refuses_and_enqueues_nothing(self):
        # queue_clash cannot read the queue, so it cannot show the head clean of the entries ahead: the enqueue is refused, names the read
        # that failed, and enqueues nothing.
        self.host.queue_stop = "reading the merge queue failed: HTTP 502"
        head = self.head()
        rc, out = self.run_merge("7", "--confirm", "--head", head)
        self.assertTrue(self.host.queue_snapshots, "scope: the queue was not read, so the read cannot have failed")
        self.assertNotEqual(rc, 0, "an unreadable queue did not refuse the enqueue:\n" + out)
        self.assertEqual(self.host.enqueued, [], "the head was enqueued while the queue could not be read:\n" + out)
        self.assertIn("HTTP 502", out, "the refusal does not carry the reason the queue read failed:\n" + out)

    def test_a_head_the_clone_cannot_fetch_refuses_and_enqueues_nothing(self):
        # The entry ahead names a head that no branch of origin holds. The run fetches the branch heads before the lock; queue_clash does no
        # fetch. No commit to test-merge with is found, so a clash cannot be ruled out: the enqueue is refused, names the entry, and enqueues nothing.
        missing = "f" * 40
        self.host.queue_ahead = [(9, missing)]
        head = self.head()
        sh(self.co, "git", "fetch", "-q", "origin")
        self.assertEqual(merge.conflicting_files(self.co, head, missing)[0], "unknown", "fixture: a commit the clone lacks gave an answer")
        rc, out = self.run_merge("7", "--confirm", "--head", head)
        self.assertNotEqual(rc, 0, "a head the clone cannot test-merge with an entry ahead was not refused:\n" + out)
        self.assertEqual(self.host.enqueued, [], "the head was enqueued while its entry ahead could not be read:\n" + out)
        self.assertIn("#9", out, "the refusal does not name the entry ahead that could not be read:\n" + out)

    def test_a_merge_tree_with_no_answer_refuses_and_enqueues_nothing(self):
        # git's merge-tree gives no answer for the head and the entry ahead, so the clash cannot be ruled out: the enqueue is refused,
        # names the entry and the reason, and enqueues nothing. The stub answers the entry's read alone; other reads keep git's answer.
        entry = self.queue_entry("queued-d", {"entry-only.txt": "the entry's side\n"})
        self.host.queue_ahead = [(9, entry)]
        head = self.head()
        real, asked = merge.conflicting_files, []
        def no_answer(root, ours, theirs):
            if theirs != entry:
                return real(root, ours, theirs)
            asked.append(theirs)
            return "unknown", ["merge-tree gave no answer"]
        with unittest.mock.patch.object(merge, "conflicting_files", no_answer):
            rc, out = self.run_merge("7", "--confirm", "--head", head)
        self.assertEqual(asked, [entry], "scope: merge-tree was not asked about the entry ahead, so no answer was stubbed")
        self.assertNotEqual(rc, 0, "a merge-tree with no answer did not refuse the enqueue:\n" + out)
        self.assertEqual(self.host.enqueued, [], "the head was enqueued although merge-tree gave no answer:\n" + out)
        self.assertIn("merge-tree gave no answer", out, "the refusal does not carry the reason merge-tree gave no answer:\n" + out)

    def test_an_entry_ahead_adding_the_heads_section_number_refuses_the_enqueue(self):
        # The head and the entry ahead each add a guard section file with number 43882, under other names. Main holds no guard section file, and the two
        # files merge clean, so neither section_clash on main nor merge-tree can be the cause: the refusal must come from the entry's section numbers.
        entry = self.queue_entry("queued-s", {QUEUE_ENTRY_SECTION: section_text(43882)})
        self.on("feat", {QUEUE_HEAD_SECTION: section_text(43882)})
        self.host.queue_ahead = [(9, entry)]
        head = self.head()
        self.assertFalse([p for p in self.tree_names("origin/main") if p.startswith("tests/guard/")], "fixture: main holds a guard section file, so section_clash on main could be the cause")
        self.assert_clean(head, entry)
        rc, out = self.run_merge("7", "--confirm", "--head", head)
        self.assertNotEqual(rc, 0, "a head adding section 43882, the number an entry ahead adds, was not refused:\n" + out)
        self.assertEqual(self.host.enqueued, [], "the refused head was enqueued anyway:\n" + out)
        self.assertIn("#9", out, "the refusal does not name the entry ahead #9:\n" + out)
        self.assertIn(QUEUE_HEAD_SECTION, out, "the refusal does not name the head's section file:\n" + out)
        self.assertIn(QUEUE_ENTRY_SECTION, out, "the refusal does not name the entry's section file:\n" + out)
        self.assertIn(merge.SECTION_CLASH_CITE, out, "the refusal does not cite the section number decision:\n" + out)

    def test_a_section_file_an_entry_ahead_renumbers_holds_its_new_number(self):
        # main holds SECTION_ON_MAIN as 43880. The entry ahead renames it to 43885 and keeps its slug. Under the default diff git reads that as a rename
        # (R), not an add (A), so a read of added files alone would hold no number, and the head that adds 43885 would enqueue behind two files on 43885.
        self.main_lands({SECTION_ON_MAIN: section_text(43880) + SECTION_BODY})
        entry = self.queue_entry("queued-r", {SECTION_ON_MAIN: None, QUEUE_RENUMBERED_TO: section_text(43885) + SECTION_BODY})
        self.on("feat", {QUEUE_RENUMBER_HEAD: section_text(43885)})
        self.host.queue_ahead = [(9, entry)]
        head = self.head()
        self.assertIn(SECTION_ON_MAIN, self.tree_names("origin/main"), "fixture: main does not hold section 43880")
        sh(self.co, "git", "fetch", "-q", "origin")
        lines = sh(self.co, "git", "diff", "--name-status", "origin/main...%s" % entry, "--", "tests/guard").splitlines()
        self.assertEqual(len(lines), 1, "fixture: the entry does not rename one section file: %s" % lines)
        self.assertTrue(lines[0].startswith("R"), "fixture: git does not pair the renamed section file under the default diff, so the trap is not set: %s" % lines)
        self.assert_clean(head, entry)
        rc, out = self.run_merge("7", "--confirm", "--head", head)
        self.assertNotEqual(rc, 0, "a head adding section 43885, the number an entry ahead renames a section file to, was not refused:\n" + out)
        self.assertEqual(self.host.enqueued, [], "the refused head was enqueued anyway:\n" + out)
        self.assertIn("#9", out, "the refusal does not name the entry ahead #9:\n" + out)
        self.assertIn(QUEUE_RENUMBERED_TO, out, "the refusal does not name the entry's renumbered section file:\n" + out)
        self.assertIn(QUEUE_RENUMBER_HEAD, out, "the refusal does not name the head's section file:\n" + out)
        self.assertIn(merge.SECTION_CLASH_CITE, out, "the refusal does not cite the section number decision:\n" + out)

    def test_the_refusal_names_the_next_free_number_above_every_section_held_or_added(self):
        # main holds 43880 and 43895, the highest number of all. Entry #9 takes 43882, the number the head takes. Entry #10 adds 43890 as its own file.
        # The free number is one above the highest of main, the head and both entries: 43896. Reading the entries alone names 43891, so the case
        # fails if the free number leaves main's sections out.
        clash, _ = self.free_number_fixture({QUEUE_HEAD_SECTION: section_text(43882)})
        head = self.head()
        self.assertIn(SECTION_ON_MAIN, self.tree_names("origin/main"), "fixture: main does not hold section 43880")
        self.assertIn(SECTION_TOP_ON_MAIN, self.tree_names("origin/main"), "fixture: main does not hold section 43895, so the free number is not above main")
        self.assert_clean(head, clash)
        rc, out = self.run_merge("7", "--confirm", "--head", head)
        self.assertNotEqual(rc, 0, "a head adding section 43882, which entry #9 adds, was not refused:\n" + out)
        self.assertEqual(self.host.enqueued, [], "the refused head was enqueued anyway:\n" + out)
        self.assertRegex(out, r"(?i)next free number is 43896\b", "the refusal does not name 43896, one above the highest section of main (43895), the head and both entries ahead:\n" + out)

    def test_the_free_number_clears_a_section_the_head_adds_above_main_and_every_entry(self):
        # The head adds 43900, above main's 43895 and entry #10's 43890, beside 43882, the number entry #9 holds. The free number is 43901. The case above
        # holds the head's file below main, so it cannot tell a free number that reads the head's added files from one that does not.
        clash, _ = self.free_number_fixture({QUEUE_HEAD_SECTION: section_text(43882), QUEUE_HEAD_TOP: section_text(43900)})
        head = self.head()
        self.assertIn(QUEUE_HEAD_TOP, self.tree_names(head), "fixture: the head does not hold section 43900")
        self.assert_clean(head, clash)
        rc, out = self.run_merge("7", "--confirm", "--head", head)
        self.assertNotEqual(rc, 0, "a head adding section 43882, which entry #9 adds, was not refused:\n" + out)
        self.assertEqual(self.host.enqueued, [], "the refused head was enqueued anyway:\n" + out)
        self.assertRegex(out, r"(?i)next free number is 43901\b", "the refusal does not name 43901, one above the head's own section 43900:\n" + out)

    def test_the_heads_own_entry_ahead_is_not_read_for_its_section_numbers(self):
        # The queue holds an older entry of this pull request, number 7, that adds section 43882 under another name. queue_clash leaves out an entry
        # with the head's own number, so the head enqueues. A control, green on the old code: a build that read the own entry would refuse the head.
        own = self.queue_entry("queued-own", {QUEUE_ENTRY_SECTION: section_text(43882)})
        self.on("feat", {QUEUE_HEAD_SECTION: section_text(43882)})
        self.host.queue_ahead = [(7, own)]
        head = self.head()
        self.assert_clean(head, own)
        rc, out = self.run_merge("7", "--confirm", "--head", head)
        self.assertEqual(rc, 0, "a head whose own older entry holds its section number was refused:\n" + out)
        self.assertEqual(self.host.enqueued, [(7, head)], "the head did not enqueue behind its own older entry:\n" + out)

    def test_a_head_that_already_holds_an_entry_aheads_section_file_enqueues(self):
        # The head merged entry #9's branch: the head and #9 add the same section file, same path and same bytes, and the head adds one more section,
        # 43883. Git merges the shared file clean. The two copies are one file, so no number is held twice, and the head enqueues.
        # Read today as a clash of 43882 with itself, refused with 43884 as the free number.
        entry = self.queue_entry("queued-held", {QUEUE_ENTRY_SECTION: section_text(43882)})
        self.on("feat", {QUEUE_ENTRY_SECTION: section_text(43882), QUEUE_NEXT_SECTION: section_text(43883)})
        self.host.queue_ahead = [(9, entry)]
        head = self.head()
        self.assertFalse([p for p in self.tree_names("origin/main") if p.startswith("tests/guard/")], "fixture: main holds a guard section file, so section_clash on main could be the cause")
        sh(self.co, "git", "fetch", "-q", "origin")
        self.assertEqual(sh(self.co, "git", "rev-parse", "%s:%s" % (entry, QUEUE_ENTRY_SECTION)), sh(self.co, "git", "rev-parse", "%s:%s" % (head, QUEUE_ENTRY_SECTION)), "fixture: the head and the entry ahead do not hold the same bytes at the shared section file")
        lines = sh(self.co, "git", "diff", "--name-status", "origin/main...%s" % head, "--", "tests/guard").splitlines()
        self.assertEqual(lines, ["A\t%s" % QUEUE_ENTRY_SECTION, "A\t%s" % QUEUE_NEXT_SECTION], "fixture: the head does not add the shared file and its own section: %s" % lines)
        self.assert_clean(head, entry)
        rc, out = self.run_merge("7", "--confirm", "--head", head)
        self.assertEqual(rc, 0, "a head holding an entry ahead's section file, byte for byte, was refused:\n" + out)
        self.assertEqual(self.host.enqueued, [(7, head)], "the head did not enqueue behind an entry ahead that holds the same section file:\n" + out)

    def test_a_head_holding_an_entry_aheads_section_file_refuses_a_second_file_with_its_number(self):
        # The head holds entry #9's section file, the same path and bytes, and adds a second section file with the same number, 43882, under another name.
        # The head's own tree holds 43882 twice, and git merges the two clean. queue_section_clash skips an entry file only against the head file at the same path, so the
        # second file is compared with #9's file. The refusal must name both files and #9.
        entry = self.queue_entry("queued-dup", {QUEUE_ENTRY_SECTION: section_text(43882)})
        self.on("feat", {QUEUE_ENTRY_SECTION: section_text(43882), QUEUE_HEAD_SECTION: section_text(43882)})
        self.host.queue_ahead = [(9, entry)]
        head = self.head()
        self.assertFalse([p for p in self.tree_names("origin/main") if p.startswith("tests/guard/")], "fixture: main holds a guard section file, so section_clash on main could be the cause")
        sh(self.co, "git", "fetch", "-q", "origin")
        lines = sh(self.co, "git", "diff", "--name-status", "origin/main...%s" % head, "--", "tests/guard").splitlines()
        self.assertEqual(lines, ["A\t%s" % QUEUE_ENTRY_SECTION, "A\t%s" % QUEUE_HEAD_SECTION], "fixture: the head does not add both section files: %s" % lines)
        self.assert_clean(head, entry)
        rc, out = self.run_merge("7", "--confirm", "--head", head)
        self.assertNotEqual(rc, 0, "a head holding entry #9's section file and adding a second file with its number 43882 was not refused:\n" + out)
        self.assertEqual(self.host.enqueued, [], "the refused head was enqueued anyway:\n" + out)
        self.assertIn("#9", out, "the refusal does not name the entry ahead #9:\n" + out)
        self.assertIn(QUEUE_ENTRY_SECTION, out, "the refusal does not name the entry's section file the head also holds:\n" + out)
        self.assertIn(QUEUE_HEAD_SECTION, out, "the refusal does not name the head's second section file:\n" + out)
        self.assertIn(merge.SECTION_CLASH_CITE, out, "the refusal does not cite the section number decision:\n" + out)

    def test_an_entry_ahead_whose_section_diff_cannot_be_read_refuses_the_enqueue(self):
        # The entry ahead adds section 43882 under another name, and the head adds 43882 too. The read of the entry's added section files exits 128,
        # so a clash of 43882 cannot be ruled out: the enqueue is refused as UNKNOWN, and nothing enqueues. A build that reads the failure as an empty
        # diff finds no clash and enqueues the head: that enqueue is the case's red.
        entry = self.queue_entry("queued-u", {QUEUE_ENTRY_SECTION: section_text(43882)})
        self.on("feat", {QUEUE_HEAD_SECTION: section_text(43882)})
        self.host.queue_ahead = [(9, entry)]
        head = self.head()
        self.assertFalse([p for p in self.tree_names("origin/main") if p.startswith("tests/guard/")], "fixture: main holds a guard section file, so section_clash on main could be the cause")
        self.assert_clean(head, entry)
        hits = fail_section_diff(self, entry)
        rc, out = self.run_merge("7", "--confirm", "--head", head)
        self.assertTrue(hits, "fixture: the entry ahead's section read never ran, so no read failed: %s" % out)
        self.assertNotEqual(rc, 0, "a head whose entry ahead's section read failed was not refused:\n" + out)
        self.assertEqual(self.host.enqueued, [], "the head was enqueued although an entry ahead's section read failed:\n" + out)
        self.assertRegex(out, "UNKNOWN", "the refusal does not report the failed read as UNKNOWN:\n" + out)

    def test_an_entry_ahead_that_only_edits_a_section_file_holds_no_number(self):
        # The entry ahead edits SECTION_ON_MAIN and adds no section file, so it holds no number: a head adding a different number enqueues.
        # A control, green on the old code. It proves that an edit alone blocks nothing: the clean-entry case covers an entry that adds a file, and this
        # one covers the shape where the entry only edits one. Its head adds 43882, which SECTION_ON_MAIN's 43880 does not hold.
        self.main_lands({SECTION_ON_MAIN: section_text(43880) + SECTION_BODY})
        entry = self.queue_entry("queued-m", {SECTION_ON_MAIN: section_text(43880) + SECTION_BODY + "FAMILY_EDIT = 1\n"})
        self.on("feat", {QUEUE_HEAD_SECTION: section_text(43882)})
        self.host.queue_ahead = [(9, entry)]
        head = self.head()
        self.assertIn(SECTION_ON_MAIN, self.tree_names("origin/main"), "fixture: main does not hold section 43880")
        sh(self.co, "git", "fetch", "-q", "origin")
        lines = sh(self.co, "git", "diff", "--name-status", "origin/main...%s" % entry, "--", "tests/guard").splitlines()
        self.assertEqual(lines, ["M\t%s" % SECTION_ON_MAIN], "fixture: the entry does not only edit the section file: %s" % lines)
        self.assert_clean(head, entry)
        rc, out = self.run_merge("7", "--confirm", "--head", head)
        self.assertEqual(rc, 0, "a head adding section 43882 was refused behind an entry that only edits a section file:\n" + out)
        self.assertEqual(self.host.enqueued, [(7, head)], "the head did not enqueue behind an entry that only edits a section file:\n" + out)

    def test_a_head_adding_an_edited_section_files_number_is_refused_by_main_not_by_the_entry(self):
        # main holds SECTION_ON_MAIN as 43880, and the entry ahead only edits that file. A head that adds 43880 under another name is refused by the
        # main check at confirm, before the queue read: the refusal names main's file and no entry ahead. A control, green on the old code.
        self.main_lands({SECTION_ON_MAIN: section_text(43880) + SECTION_BODY})
        entry = self.queue_entry("queued-m", {SECTION_ON_MAIN: section_text(43880) + SECTION_BODY + "FAMILY_EDIT = 1\n"})
        self.on("feat", {QUEUE_EDIT_HEAD: section_text(43880)})
        self.host.queue_ahead = [(9, entry)]
        head = self.head()
        self.assertIn(SECTION_ON_MAIN, self.tree_names("origin/main"), "fixture: main does not hold section 43880")
        sh(self.co, "git", "fetch", "-q", "origin")
        lines = sh(self.co, "git", "diff", "--name-status", "origin/main...%s" % entry, "--", "tests/guard").splitlines()
        self.assertEqual(lines, ["M\t%s" % SECTION_ON_MAIN], "fixture: the entry does not only edit the section file: %s" % lines)
        self.assert_clean(head, entry)
        rc, out = self.run_merge("7", "--confirm", "--head", head)
        self.assertNotEqual(rc, 0, "a head adding section 43880, which main holds, was not refused:\n" + out)
        self.assertEqual(self.host.enqueued, [], "the refused head was enqueued anyway:\n" + out)
        self.assertIn(SECTION_ON_MAIN, out, "the refusal does not name main's section file that holds 43880:\n" + out)
        self.assertNotIn("#9", out, "the refusal names the entry ahead, though main's section check refuses the head before the queue read:\n" + out)


class CloudQueueHost(unittest.TestCase):
    """The real merge.Host in a cloud session, over a fake REST that answers every route itself: the enqueue (PUT and DELETE on
    pulls/<n>/ccr/auto_merge), queue_entries (the gh-readonly-queue branches, then each entry's head) and merge.take_out, whose DELETE leaves the queue. No case
    reaches GitHub."""
    PROVEN, MOVED = "a" * 40, "b" * 40
    ROUTE = "repos/%s/pulls/7/ccr/auto_merge" % tm.FAKE_REPO
    OUT = "merge: #7 is out of the merge queue of main"  # the take-out's closing line

    def setUp(self):
        self.sent, self.head, self.armed, self.queued = [], self.PROVEN, False, {}  # queued: number -> head of each queue branch
        self.put, self.delete = (0, '{"enabled":true,"merge_method":"merge"}'), (0, "{}")
        self.arms, self.joins, self.moves, self.fail_reads = True, False, False, ()  # what the PUT does; fail_reads: route parts whose GET fails
        self.events = []  # (id, pull request, event name) of each queue event, oldest first
        self.event_on_join, self.event_on_undo = True, False  # event_on_join: a join adds its event; event_on_undo: the DELETE adds a removal
        self.heads = {}  # number -> head of an entry that has an event and no branch
        self.closed = ()  # the numbers whose pull request reads closed
        self.bases = {}  # number -> base of a pull request that is not on main
        self.drops = False  # True: a removal event follows the PUT, and the queue branch stays, as when its deletion lags
        self.forgets = 0  # how many of its newest events each read after the PUT misses, as a stale read does
        self.leaves = False  # True: the queue branch of the pull request is gone once the PUT is sent
        self.merges = False  # True: the queue has merged the pull request by the read-back
        self.fail_after_put, self.build_window = False, tm.QUEUE_RULE["parameters"]["max_entries_to_build"]
        self.disarms = True  # False: the DELETE answers success and auto-merge stays armed
        self.merged, self.late_branch = False, 0  # merged: the pull request reads merged after the PUT; late_branch: the branch reads that miss the new entry first
        # The take-out's DELETE. lag_reads: the reads of #7's events after it that miss the lag_drop newest; held: the lock's state at each DELETE
        self.deleted, self.lag_reads, self.lag_drop, self.held, self.lock = False, 0, 1, [], StubLock()
        self.merge_on_delete, self.fail_after_delete, self.branch_on_delete = False, (), False
        self.add_on_delete, self.delete_lost = False, False  # delete_lost: the DELETE takes effect and its reply is lost
        self.merge_before_events = False  # True: after the DELETE, the queue merges #7 between a read of the pull request and the read of its events
        self.fail_after_events = False  # True: once #7's events are read after the DELETE, each later read of #7 fails

    def gh(self, args, cwd=None, **kw):
        self.sent.append(list(args))
        route = next((a for a in args if a.startswith("repos/")), "")
        if "graphql" in args:
            if os.environ.get("CLAUDE_CODE_REMOTE") == "true":
                return 1, "HTTP 403: a cloud session has no GraphQL"
            query = next(a for a in args if a.startswith("query="))
            if "dequeuePullRequest" in query:
                return 0, "{}"
            ahead = range(100, 100 + self.build_window)  # #7 is the first entry past the build window
            nodes = [{"position": i, "state": "QUEUED", "pullRequest": {"number": n, "headRefOid": "e" * 40}} for i, n in enumerate([*ahead, 7])]
            return 0, json.dumps({"data": {"repository": {"mergeQueue": {"entries": {"pageInfo": {"hasNextPage": False}, "nodes": nodes}}}}})
        if "PUT" in args:
            if self.moves:
                self.head = self.MOVED
            self.armed = self.arms
            if self.leaves:
                self.queued.pop(7, None)
            if self.joins:
                self.queued[7] = self.head
                if self.event_on_join:
                    self.events.append((900, 7, "added_to_merge_queue"))
            if self.forgets:
                del self.events[-self.forgets:]
            if self.drops:
                self.events.append((902, 7, "removed_from_merge_queue"))
            self.merged = self.merges
            if self.fail_after_put:
                self.fail_reads = ("pulls/", "matching-refs")
            if isinstance(self.put, Exception):
                raise self.put
            return self.put
        if "DELETE" in args:
            self.deleted = True
            self.held.append(self.lock.held)
            self.merged = self.merged or self.merge_on_delete
            if self.branch_on_delete:
                self.queued[7] = self.head
            if self.fail_after_delete:
                self.fail_reads = self.fail_after_delete
            if self.add_on_delete:
                self.events.append((903, 7, "added_to_merge_queue"))
            if not self.delete[0] and self.disarms:
                self.armed = False  # a queue branch stays: what the DELETE does to an entry that has one is unmeasured
            if self.event_on_undo:
                self.events.append((901, 7, "removed_from_merge_queue"))
            if self.delete_lost:
                raise merge.Stop("network-marker")
            return self.delete
        if any(part in route for part in self.fail_reads):
            return 1, "HTTP 502: read-marker"
        if "matching-refs/heads/gh-readonly-queue/main" in route:
            seen = self.queued
            if self.late_branch and 7 in self.queued:
                self.late_branch -= 1
                seen = [n for n in self.queued if n != 7]
            return 0, json.dumps([{"ref": "refs/heads/gh-readonly-queue/main/pr-%d-%s" % (n, "c" * 40), "object": {"sha": "d" * 40}} for n in seen])
        if route.endswith("/issues/events"):  # the repo's list, newest first
            return 0, json.dumps([{"id": i, "event": e, "issue": {"number": n}} for i, n, e in reversed(self.events)])
        if route.endswith("/events"):  # one pull request's list, oldest first
            events = self.events
            if self.deleted and self.merge_before_events and "/issues/7/" in route:
                self.merged = True
            if self.deleted and self.lag_reads and "/issues/7/" in route:
                self.lag_reads -= 1
                events = events[:-self.lag_drop]
            if self.deleted and self.fail_after_events and "/issues/7/" in route:
                self.fail_reads = ("pulls/7",)
            return 0, json.dumps([{"id": i, "event": e} for i, n, e in events if "/issues/%d/" % n in route])
        if "rules/branches/main" in route:
            rule = {"type": "merge_queue", "parameters": dict(tm.QUEUE_RULE["parameters"], max_entries_to_build=self.build_window)}
            return 0, json.dumps([rule])
        number = int(re.search(r"/pulls/(\d+)$", route).group(1))
        row = tm.REST.pull(number, self.head if number == 7 else self.queued.get(number) or self.heads[number], "feat", self.bases.get(number, "main"),
                           state="closed" if number in self.closed else "open")
        row["auto_merge"] = {"merge_method": "merge"} if self.armed and number == 7 else None
        row["merged"] = self.merged and number == 7
        row["node_id"] = "PR_%d" % number
        return 0, json.dumps(row)

    @contextlib.contextmanager
    def cloud_host(self):
        host = merge.Host(repo=tm.FAKE_REPO, cwd=os.getcwd(), pause=lambda s: None)
        host.gh, host.base = self.gh, "main"
        with unittest.mock.patch.dict(os.environ, {"CLAUDE_CODE_REMOTE": "true"}), unittest.mock.patch.object(merge, "APP_READS", False):
            yield host

    def enqueue(self):
        """The cloud enqueue of #7 at PROVEN, through enqueue_step over the real Host. -> (ok, text): ok is True only when the run printed
        QUEUED_LINE, and text is all it printed, with the reason of a refusal or a stop."""
        out, self.failed = io.StringIO(), []  # failed: each reason given to `fail`, which reverts the run's claim

        def fail(why):
            self.failed.append(why)
            raise merge.Stop(why)

        with self.cloud_host() as host, contextlib.redirect_stdout(out), contextlib.redirect_stderr(out), \
                unittest.mock.patch.object(merge, "cancel_replaced_runs", lambda h: None), \
                unittest.mock.patch.object(merge, "say_title_line", lambda *a: None):
            try:
                merge.enqueue_step(host, 7, self.PROVEN, {"base_repo": tm.FAKE_REPO}, {}, fail)
            except merge.Stop as e:
                print(e)
        return merge.QUEUED_LINE in out.getvalue(), out.getvalue()

    def writes(self):
        return [(args[args.index("-X") + 1], args[1]) for args in self.sent if "-X" in args and "GET" not in args]

    def test_an_armed_pull_request_not_seen_in_the_queue_is_not_called_enqueued(self):
        # Owner, 17:58 CST Dec 23, 2026: armed with no queue entry seen is not enqueued. A push to an armed branch would queue an unproven head.
        ok, why = self.enqueue()
        self.assertEqual(self.writes(), [("PUT", self.ROUTE)], "the queue was not joined by one PUT on the route: %r" % self.sent)
        self.assertIs(ok, False, "an armed pull request that no read shows in the queue is reported with QUEUED_LINE")
        self.assertNotIn("enqueued", why, "the armed text says enqueued: %r" % why)
        for part in ("armed", "not yet seen in the merge queue", "obody may push", "--confirm"):
            self.assertIn(part, why, "the armed text does not say %r: %r" % (part, why))
        self.assertEqual(self.failed, [], "an armed pull request went to fail, which reverts its claim by a push to the armed branch")
        reads = [a for a in self.sent if any("matching-refs" in x for x in a)]
        self.assertGreater(len(reads), 1, "the queue was not read once more before the armed answer")

    def test_an_armed_pull_request_gets_the_comment_that_names_its_lifted_checks(self):
        # The queue may merge it on this run's proof, so the reasons are owed as on an enqueue.
        posted = []
        with unittest.mock.patch.object(merge, "lift_message", lambda lifts: "lift-marker"), \
                unittest.mock.patch.object(merge.Host, "post_comment", lambda host, n, body: posted.append((n, body))):
            self.enqueue()
        self.assertEqual([n for n, body in posted if "lift-marker" in body], [7], "the lifted checks of an armed pull request are named nowhere: %r" % posted)

    def test_an_entry_with_an_event_and_no_branch_is_a_success(self):
        # An entry past the build window has no branch: its added event shows it.
        self.arms, self.joins, self.late_branch = False, True, 99
        ok, why = self.enqueue()
        self.assertIs(ok, True, "a pull request whose event shows it queued is not read as queued: %r" % why)

    def test_an_added_event_from_before_the_call_proves_no_join(self):
        self.arms, self.events = False, [(5, 7, "added_to_merge_queue")]
        for answer in ((0, "{}"), (1, "HTTP 422: refusal-marker")):
            with self.subTest(answer=answer):
                self.put = answer
                ok, why = self.enqueue()
                self.assertIs(ok, False, "an event from before the call reads as this call's join")
                self.assertIn("UNKNOWN", why, "an entry that may still be queued is reported as a refusal: %r" % why)

    def test_a_moved_head_is_a_refusal_only_when_a_new_event_shows_the_removal(self):
        # After the undo an empty read proves nothing: a branch can lag, and an entry past the build window has none.
        self.moves = True
        ok, why = self.enqueue()
        self.assertIs(ok, False, why)
        self.assertIn("UNKNOWN", why, "an undo with no proof is reported as a refusal: %r" % why)
        self.setUp()
        self.moves, self.joins, self.late_branch, self.event_on_undo = True, True, 99, True
        ok, why = self.enqueue()
        self.assertIs(ok, False, why)
        self.assertNotIn("UNKNOWN", why, "a removal that a new event proves is reported as unknown: %r" % why)

    def test_a_moved_head_whose_events_prove_no_removal_is_unknown_and_reverts_nothing(self):
        # The branch never shows in these cases, as when it lags or the entry is past the build window.
        add, removal = "added_to_merge_queue", "removed_from_merge_queue"
        for state, script in (("the newest event is the join", {"joins": True}),
                              ("the only removal is from before the call", {"events": [(4, 7, add), (5, 7, removal)]}),
                              ("the entry was queued before the call, so a late removal of it proves nothing", {"events": [(5, 7, add)], "event_on_undo": True}),
                              ("a queue branch showed the entry before the call, and its add event lagged", {"queued": {7: self.PROVEN}, "leaves": True, "event_on_undo": True, "late_branch": 0}),
                              ("it was armed before the call, so GitHub may have queued it since", {"armed": True, "event_on_undo": True})):
            with self.subTest(state):
                self.setUp()
                vars(self).update({"moves": True, "late_branch": 99, **script})
                ok, why = self.enqueue()
                self.assertIs(ok, False, why)
                self.assertIn("UNKNOWN", why, "a pull request that may still be queued is reported as a refusal: %r" % why)
                self.assertEqual(self.failed, [], "the claim of a pull request that may still be queued was reverted")

    def test_a_head_that_moved_before_the_call_is_unknown_when_something_is_armed_or_queued(self):
        for state, script in (("armed", {"armed": True}), ("a queue branch", {"queued": {7: self.MOVED}}), ("an added event", {"events": [(5, 7, "added_to_merge_queue")]})):
            with self.subTest(state):
                self.setUp()
                vars(self).update(script, head=self.MOVED)
                ok, why = self.enqueue()
                self.assertIs(ok, False, why)
                self.assertEqual(self.writes(), [], "a write was sent for a head that is not the proven one: %r" % self.sent)
                self.assertIn("UNKNOWN", why, "a pull request that is armed or queued is reported as a refusal: %r" % why)
                self.assertEqual(self.failed, [], "its claim was reverted")

    def test_a_refused_call_for_an_entry_that_was_queued_before_it_is_unknown(self):
        # Its branch showed before the call and is gone after it, with no event read yet: the entry may have moved out of the build window.
        self.arms, self.leaves, self.queued, self.put = False, True, {7: self.PROVEN}, (1, "HTTP 422: refusal-marker")
        ok, why = self.enqueue()
        self.assertIs(ok, False, why)
        self.assertIn("UNKNOWN", why, "an entry that was queued before the call is reported as a refusal: %r" % why)
        self.assertEqual(self.failed, [], "its claim was reverted")

    def test_a_refused_call_for_a_pull_request_that_was_armed_before_it_is_unknown(self):
        # GitHub may queue it between the two reads: auto-merge then reads off, and the branch and the event lag.
        self.armed, self.arms, self.put = True, False, (1, "HTTP 422: refusal-marker")
        ok, why = self.enqueue()
        self.assertIs(ok, False, why)
        self.assertIn("UNKNOWN", why, "a pull request that was armed before the call is reported as a refusal: %r" % why)
        self.assertEqual(self.failed, [], "its claim was reverted")

    def test_a_queue_branch_whose_removal_event_is_newest_is_no_success(self):
        # The deletion of a branch can lag its removal event, so such a branch proves no entry, and no refusal either.
        old = [(4, 7, "added_to_merge_queue"), (5, 7, "removed_from_merge_queue")]
        refused = (1, "HTTP 422: refusal-marker")
        for state, script in (("the branch was there before the call", {"queued": {7: self.PROVEN}, "events": old}),
                              ("the entry was removed after the call", {"joins": True, "drops": True}),
                              ("the call was refused and an entry was removed after it", {"joins": True, "drops": True, "put": refused})):
            with self.subTest(state):
                self.setUp()
                vars(self).update({"arms": False, **script})
                ok, why = self.enqueue()
                self.assertIs(ok, False, "a queue branch that may be left over reads as an entry")
                self.assertIn("UNKNOWN", why, "a pull request with a queue branch is reported as a refusal: %r" % why)
                self.assertEqual(self.failed, [], "its claim was reverted")

    def test_a_stale_event_read_after_the_call_proves_nothing(self):
        # A read that misses the newest events ends at an older one, which differs from the one before the call and is no newer.
        add, removal = "added_to_merge_queue", "removed_from_merge_queue"
        past = [(2, 7, add), (3, 7, removal), (4, 7, add), (5, 7, removal)]
        for state, script in (("it ends at an old add", {"arms": False, "forgets": 1}), ("it ends at an old removal, after a moved head", {"moves": True, "forgets": 2})):
            with self.subTest(state):
                self.setUp()
                vars(self).update(script, events=list(past))
                ok, why = self.enqueue()
                self.assertIs(ok, False, "an old add reads as this call's join")
                self.assertIn("UNKNOWN", why, "an old removal reads as a proof that nothing is queued: %r" % why)
                self.assertEqual(self.failed, [], "its claim was reverted")

    def test_a_new_queue_branch_is_a_success_while_its_added_event_lags(self):
        self.arms, self.joins, self.event_on_join = False, True, False
        self.events = [(4, 7, "added_to_merge_queue"), (5, 7, "removed_from_merge_queue")]
        ok, why = self.enqueue()
        self.assertIs(ok, True, "a branch that is new since the call is not read as queued: %r" % why)

    def test_an_event_of_a_pull_request_on_another_base_is_no_entry(self):
        self.heads, self.bases = {8: "f" * 40}, {8: "release"}
        self.events = [(4, 8, "added_to_merge_queue")]
        with self.cloud_host() as host, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(host.queue_entries(), [], "a pull request in the queue of another base reads as an entry of main")

    def test_a_rate_limit_does_not_resend_the_put(self):
        # The wait of a rate limit is minutes, and the head may move in it.
        self.put = (1, "gh: API rate limit exceeded for user ID 1. (HTTP 403)")
        self.arms = False
        host = merge.Host(repo=tm.FAKE_REPO, cwd=os.getcwd(), pause=lambda s: None)
        host.base = "main"
        with unittest.mock.patch.dict(os.environ, {"CLAUDE_CODE_REMOTE": "true"}), unittest.mock.patch.object(merge, "APP_READS", False), \
                unittest.mock.patch.object(merge, "sh", lambda args, **kw: self.gh(args[1:])), contextlib.redirect_stdout(io.StringIO()), \
                self.assertRaises(merge.UnknownStop):
            host.cloud_enqueue(7, self.PROVEN)
        self.assertEqual(self.writes(), [("PUT", self.ROUTE)], "the PUT was sent again after a rate limit")

    def test_a_failed_event_read_before_the_call_sends_nothing(self):
        self.fail_reads = ("issues/7/events",)
        ok, why = self.enqueue()
        self.assertIs(ok, False, why)
        self.assertEqual(self.writes(), [], "a write was sent though the state before the call is unread: %r" % self.sent)
        self.assertIn("UNKNOWN", why)

    def test_a_queue_branch_for_the_pull_request_is_a_success(self):
        # A green pull request joins the queue at once, and its auto-merge field then reads empty.
        self.arms, self.joins = False, True
        ok, why = self.enqueue()
        self.assertIs(ok, True, "a pull request with its queue branch is not read as queued: %r" % why)

    def test_a_head_that_moved_before_the_call_sends_nothing(self):
        self.head = self.MOVED
        ok, why = self.enqueue()
        self.assertIs(ok, False, "a head that is not the proven one is reported queued")
        self.assertEqual(self.writes(), [], "a write was sent for a head that is not the proven one: %r" % self.sent)
        self.assertIn(self.MOVED[:9], why, "the stop does not name the head the pull request moved to: %r" % why)

    def test_a_head_that_moves_during_the_call_is_disarmed_and_stops(self):
        self.moves = True
        ok, why = self.enqueue()
        self.assertEqual(self.writes(), [("PUT", self.ROUTE), ("DELETE", self.ROUTE)], "the unproven head was not disarmed: %r" % self.sent)
        self.assertIs(ok, False, "an unproven head is reported queued")
        self.assertIn(self.MOVED[:9], why, "the stop does not name the head the pull request moved to: %r" % why)

    def test_a_disarm_that_fails_is_unknown(self):
        # A disarm is proven only by the DELETE's success and a read-back with nothing armed and no queue branch.
        for state, script in (("the DELETE fails", {"delete": (1, "HTTP 500: delete-marker")}),
                              ("auto-merge stays armed after the DELETE", {"disarms": False}),
                              ("the queue branch stays after the DELETE", {"joins": True})):
            with self.subTest(state):
                self.setUp()
                vars(self).update(script, moves=True)
                ok, why = self.enqueue()
                self.assertEqual(self.writes(), [("PUT", self.ROUTE), ("DELETE", self.ROUTE)], "the unproven head was not disarmed: %r" % self.sent)
                self.assertIs(ok, False, "an unproven head is reported queued")
                self.assertIn("UNKNOWN", why, "a disarm that is not proven is not reported as unknown: %r" % why)

    def test_a_read_back_with_nothing_armed_is_no_success(self):
        self.arms = False
        for answer, marker in (((0, '{"note": "put-marker"}'), "put-marker"), ((1, "HTTP 403: refusal-marker"), "refusal-marker")):
            with self.subTest(put=answer):
                self.put = answer
                ok, why = self.enqueue()
                self.assertIs(ok, False, "nothing is armed and no queue branch exists, but it reads as queued")
                self.assertIn(marker, why, "GitHub's answer did not reach the caller: %r" % why)

    def test_a_lost_call_with_nothing_armed_is_unknown(self):
        self.arms, self.put = False, merge.Stop("network-marker")
        ok, why = self.enqueue()
        self.assertIs(ok, False, "a lost call with nothing armed reads as queued")
        self.assertIn("UNKNOWN", why, "a network error reads as a refusal, not as unknown: %r" % why)

    def test_an_accepted_call_with_nothing_to_see_is_unknown_and_a_refused_one_is_refused(self):
        # An entry past the build window has no branch and its auto-merge field reads empty, so an accepted call with nothing to see may have queued it.
        # A refusal makes the caller revert its claim, so only a call that GitHub refused may read as one.
        self.arms = False
        ok, why = self.enqueue()
        self.assertIs(ok, False, why)
        self.assertIn("UNKNOWN", why, "an accepted call with nothing to see is reported as a refusal: %r" % why)
        self.setUp()
        self.arms, self.put = False, (1, "HTTP 422: refusal-marker")
        ok, why = self.enqueue()
        self.assertIs(ok, False, why)
        self.assertNotIn("UNKNOWN", why, "a proven refusal is reported as unknown: %r" % why)

    def test_a_queue_branch_that_shows_late_is_a_success_after_one_call(self):
        self.arms, self.joins, self.late_branch = False, True, 1
        ok, why = self.enqueue()
        self.assertIs(ok, True, "a queue branch that shows on the second read is not read as queued: %r" % why)
        self.assertEqual(self.writes(), [("PUT", self.ROUTE)], "the call was sent more than once: %r" % self.sent)

    def test_a_pull_request_that_merged_before_the_read_back_is_unknown(self):
        self.arms, self.merges = False, True
        ok, why = self.enqueue()
        self.assertIs(ok, False, why)
        self.assertIn("UNKNOWN", why, "a merged pull request is reported as a refused enqueue: %r" % why)

    def test_a_lost_call_that_armed_is_unknown(self):
        self.put = merge.Stop("network-marker")
        ok, why = self.enqueue()
        self.assertIs(ok, False, "a lost call reads as queued")
        self.assertIn("UNKNOWN", why, "a network error is not reported as unknown: %r" % why)

    def test_a_failed_read_back_is_unknown(self):
        self.fail_after_put = True
        ok, why = self.enqueue()
        self.assertIs(ok, False, "an unread state reads as queued")
        self.assertIn("UNKNOWN", why, "a failed read-back is not reported as unknown: %r" % why)

    def test_the_queue_is_read_from_its_branches(self):
        self.queued = {5: "e" * 40, 8: "f" * 40}
        with self.cloud_host() as host:
            try:
                got = host.queue_entries()
            except merge.Stop as e:
                got = str(e)
        self.assertEqual(sorted(got) if isinstance(got, list) else got, [(5, "e" * 40), (8, "f" * 40)], "a cloud session did not read the entries from the queue branches: %r" % (got,))

    def test_a_failed_branch_or_entry_read_refuses(self):
        self.queued = {5: "e" * 40}
        for part in ("matching-refs", "pulls/5", "issues/events"):
            with self.subTest(part=part):
                self.fail_reads = (part,)
                with self.cloud_host() as host, self.assertRaises(merge.Stop) as stopped:
                    host.queue_entries()
                self.assertIn("read-marker", str(stopped.exception), "the refusal does not carry the failed read's reason")

    def test_an_entry_whose_branch_lags_is_read_from_its_event_and_named(self):
        self.queued, self.heads = {5: "e" * 40}, {8: "f" * 40, 9: "9" * 40}
        self.events = [(1, 5, "added_to_merge_queue"), (2, 6, "added_to_merge_queue"), (3, 6, "removed_from_merge_queue"),
                       (4, 8, "added_to_merge_queue"), (5, 9, "added_to_merge_queue")]
        self.closed = (9,)
        out = io.StringIO()
        with self.cloud_host() as host, contextlib.redirect_stdout(out):
            got = host.queue_entries()
        self.assertEqual(sorted(got), [(5, "e" * 40), (8, "f" * 40)], "the entries are not the open pull requests whose newest event is an add: %r" % (got,))
        self.assertIn("#8", out.getvalue(), "no line names the entry that has no branch")

    def test_the_branch_name_has_one_reader(self):
        # The form of a queue branch's name lives in queue_runs.QUEUE_BRANCH alone.
        self.queued = {5: "e" * 40}
        with self.cloud_host() as host, unittest.mock.patch.object(merge.queue_runs_module(), "QUEUE_BRANCH", re.compile(r"no-such-form")), \
                self.assertRaises(merge.Stop):
            host.queue_entries()

    def clash_read_output(self):
        """-> what queue_clash of #7 prints over the real queue read, with each entry clean."""
        out = io.StringIO()
        with self.cloud_host() as host, contextlib.redirect_stdout(out), contextlib.redirect_stderr(out), \
                unittest.mock.patch.object(merge, "conflicting_files", lambda *a: ("clean", [])), \
                unittest.mock.patch.object(merge._q, "queue_section_clash", lambda *a: ""), \
                unittest.mock.patch.object(merge._q, "carried_entries", lambda *a: ([], []), create=True):  # the shas are made up, so no ancestry read can answer
            try:
                self.assertEqual(merge.queue_clash(host, os.getcwd(), 7, self.PROVEN, "origin/main"), "")
            except merge.Stop as e:
                self.fail("the queue read stopped: %s" % e)
        return [line for line in out.getvalue().splitlines() if line.strip()]

    def test_a_full_build_window_says_once_that_later_entries_are_unread(self):
        self.build_window, self.queued = 2, {5: "e" * 40}
        self.assertEqual(self.clash_read_output(), [], "a queue with room in its build window printed a line")
        self.queued = {5: "e" * 40, 8: "f" * 40}
        lines = self.clash_read_output()
        self.assertEqual(len(lines), 1, "a full build window did not say its limit in one line: %r" % lines)
        self.assertIn("or its commits in this head", lines[0], "the line does not say that a carried later entry is unread too: %r" % lines)

    def take_out(self, cloud=True, **script):
        """merge.take_out of #7, this session's own open pull request, over the real Host. By default #7 waits in the queue (its newest event is an add, it has no queue branch) and the DELETE
        takes it out, as GitHub answered it once. `script` sets the fake's options over that. -> (end, text): end is "out" (rc 0), "refused" (Stop) or "unknown" (UnknownStop)."""
        self.setUp()
        vars(self).update({"events": [(5, 7, "added_to_merge_queue")], "event_on_undo": True,
                           "delete": (0, '{"enabled":false,"removed_from_merge_queue":true}'), **script})
        info = merge.Host.info(dict(tm.REST.pull(7, self.PROVEN, "feat", "main", state="open"), body=OWN_SESSION_LINK))
        out = io.StringIO()
        bare = tempfile.mkdtemp(dir=run_folder())  # no role file and no checkout, so the session has no merge record and no lease is read
        with self.cloud_host() as host, contextlib.redirect_stdout(out), contextlib.redirect_stderr(out), \
                unittest.mock.patch.dict(os.environ, {"CLAUDE_CODE_REMOTE_SESSION_ID": ROLE_SESSION, "CLAUDE_CONFIG_DIR": bare}):
            if not cloud:
                os.environ.pop("CLAUDE_CODE_REMOTE")  # cloud_host's patch of the environment restores it
            try:
                end = "out" if merge.take_out(7, host, self.lock, info, ROLE_SESSION, repo_dir=bare) == 0 else "nonzero"
            except merge.UnknownStop as e:
                end = "unknown"
                print(e)
            except merge.Stop as e:
                end = "refused"
                print(e)
        self.assertFalse(self.lock.held, "the merge lock was left held after the take-out: " + out.getvalue())
        return end, out.getvalue()

    def test_a_cloud_take_out_of_a_waiting_entry_sends_one_delete_and_says_out(self):
        for state, window in (("a rule with a build window", 2), ("a rule with no max_entries_to_build, which the cloud does not read", None)):
            with self.subTest(state):
                end, text = self.take_out(build_window=window)
                self.assertEqual(self.writes(), [("DELETE", self.ROUTE)], "a waiting entry was not taken out by one DELETE on the route: " + text)
                self.assertEqual(end, "out", "a removal that a new event proves did not end with rc 0: " + text)
                self.assertIn(self.OUT, text, "no closing line says the entry is out: " + text)
                self.assertNotRegex(text, "auto-merge|armed", "a queued entry is reported as an armed one: " + text)
                self.assertFalse([a for a in self.sent if "graphql" in a], "a cloud take-out sent a GraphQL call: %r" % self.sent)

    def test_a_computer_take_out_sends_the_graphql_call_and_no_delete(self):  # control
        end, text = self.take_out(cloud=False)
        self.assertEqual(end, "out", text)
        self.assertEqual(len([a for a in self.sent if any("dequeuePullRequest" in x for x in a)]), 1, "the computer route did not send one dequeue mutation: %r" % self.sent)
        self.assertEqual(self.writes(), [], "the computer route sent a REST write: %r" % self.sent)

    def test_a_cloud_take_out_leaves_an_entry_that_has_a_queue_branch(self):
        end, text = self.take_out(queued={7: self.PROVEN})
        self.assertIn("being built", text, "an entry with a queue branch is not refused as being built: " + text)
        self.assertIn(merge.QUEUE_CITE, text, "the refusal does not cite the queue decision: " + text)
        self.assertEqual(end, "refused", text)
        self.assertEqual(self.writes(), [], "an entry that is being built was sent a DELETE: " + text)

    def test_a_cloud_take_out_of_a_pull_request_neither_queued_nor_armed_sends_nothing(self):
        for state, events in (("no queue event", []), ("its newest event is a removal", [(4, 7, "added_to_merge_queue"), (5, 7, "removed_from_merge_queue")])):
            with self.subTest(state):
                end, text = self.take_out(events=events)
                self.assertRegex(text, "not (in|an entry of) the merge queue", "the refusal does not say the pull request is not in the queue: " + text)
                self.assertEqual(end, "refused", text)
                self.assertEqual(self.writes(), [], "a DELETE was sent for a pull request that is neither queued nor armed: " + text)

    def test_a_cloud_take_out_of_an_armed_pull_request_disarms_it_and_says_so(self):
        end, text = self.take_out(armed=True, events=[], event_on_undo=False)
        self.assertEqual(self.writes(), [("DELETE", self.ROUTE)], "an armed pull request was not disarmed by one DELETE: " + text)
        self.assertEqual(end, "out", "a disarm that a read proves did not end with rc 0: " + text)
        self.assertRegex(text, "auto-merge|armed", "the closing line does not say auto-merge was taken back: " + text)
        self.assertNotIn(self.OUT, text, "an armed pull request that was never queued is reported as taken out of the queue: " + text)

    def test_a_cloud_take_out_that_no_read_shows_is_unknown(self):
        add, removal = "added_to_merge_queue", "removed_from_merge_queue"
        for state, script in (("the reply is lost and nothing changed", {"delete_lost": True, "disarms": False, "event_on_undo": False}),
                              ("the reply is lost and the entry left", {"delete_lost": True}),
                              ("an armed pull request shows a queue branch after the call", {"armed": True, "events": [], "event_on_undo": False, "branch_on_delete": True}),
                              ("an armed pull request shows a new add event after the call", {"armed": True, "events": [], "event_on_undo": False, "add_on_delete": True}),
                              ("the pull request read after the call fails", {"fail_after_delete": ("pulls/7",)}),
                              ("the queue branch read after the call fails", {"fail_after_delete": ("matching-refs",)}),
                              ("the event read after the call fails", {"fail_after_delete": ("issues/7/events",)}),
                              ("the last pull request read fails, after a waiting entry left", {"fail_after_events": True}),
                              ("the last pull request read fails, after an armed pull request was disarmed",
                               {"armed": True, "events": [], "event_on_undo": False, "fail_after_events": True}),
                              ("no removal event follows", {"event_on_undo": False}),
                              ("the read ends at a removal older than the call", {"events": [(3, 7, removal), (5, 7, add)], "lag_reads": 99, "lag_drop": 2}),
                              ("the removal shows only after the two more reads", {"lag_reads": 3}),
                              ("a queue branch shows after the call", {"branch_on_delete": True}),
                              ("an armed pull request stays armed", {"armed": True, "events": [], "event_on_undo": False, "disarms": False})):
            with self.subTest(state):
                end, text = self.take_out(**script)
                self.assertEqual(end, "unknown", "a removal that no read proves does not end as UNKNOWN: " + text)
                self.assertTrue(self.deleted, "no DELETE was sent: " + text)
                self.assertRegex(text, "(?i)read .*on GitHub", "the UNKNOWN does not say to read the pull request on GitHub: " + text)
                self.assertNotIn(self.OUT, text, "an unproven removal is reported as done: " + text)

    def test_a_cloud_take_out_whose_first_read_fails_is_unknown_and_sends_nothing(self):
        for part in ("pulls/7", "matching-refs", "issues/7/events"):
            with self.subTest(part):
                end, text = self.take_out(fail_reads=(part,))
                self.assertIn("read-marker", text, "the stop does not carry the failed read's reason: " + text)
                self.assertEqual(end, "unknown", "a failed read does not end as UNKNOWN: " + text)
                self.assertEqual(self.writes(), [], "a DELETE was sent on a state that was not read: " + text)

    def test_a_cloud_take_out_that_github_refuses_is_a_plain_refusal_with_its_answer(self):
        for state, script in (("a waiting entry", {}), ("an armed pull request", {"armed": True, "events": []})):
            with self.subTest(state):
                end, text = self.take_out(delete=(1, "HTTP 422: refusal-marker"), event_on_undo=False, **script)
                self.assertIn("refusal-marker", text, "GitHub's answer did not reach the caller: " + text)
                self.assertEqual(end, "refused", "a refused call with the state unchanged is not a plain refusal: " + text)
                self.assertTrue(self.deleted, "no DELETE was sent: " + text)

    def test_a_removal_event_that_lags_still_counts(self):
        for reads in (1, 2):
            with self.subTest(reads_that_miss_it=reads):
                end, text = self.take_out(lag_reads=reads)
                self.assertEqual(end, "out", "a removal event that shows on a later read is not counted: " + text)
                self.assertEqual(self.writes(), [("DELETE", self.ROUTE)], "the DELETE was not sent exactly once: " + text)

    def test_a_cloud_take_out_of_a_pull_request_that_merged_never_says_taken_out(self):
        # A merge writes a removal event too, so a pull request read taken before the events read can still say open.
        for state, script in (("it merged before the read-back", {"merge_on_delete": True}),
                              ("a waiting entry merges between the pull request read and the events read", {"merge_before_events": True}),
                              ("an armed pull request merges between the pull request read and the events read",
                               {"merge_before_events": True, "armed": True, "events": [], "event_on_undo": False})):
            with self.subTest(state):
                end, text = self.take_out(**script)
                self.assertEqual(self.writes(), [("DELETE", self.ROUTE)], "the DELETE was not sent once: " + text)
                self.assertTrue(self.merged, "scope: the fake did not merge the pull request: " + text)
                self.assertIn("MERGED", text, "the text does not say the pull request reads MERGED: " + text)
                self.assertNotIn(self.OUT, text, "a merged pull request gets the closing line of a removal: " + text)
                self.assertNotIn("No pull request was merged", text, "a merged pull request is reported as not merged: " + text)
                self.assertNotRegex(text, "(?<!Nothing was )(?<!not )taken out", "a merged pull request is reported as taken out: " + text)

    def test_a_cloud_take_out_sends_its_delete_under_the_merge_lock(self):
        for state, want, script in (("it leaves", "out", {}),
                                    ("GitHub refuses", "refused", {"delete": (1, "HTTP 422: refusal-marker"), "event_on_undo": False}),
                                    ("the reply is lost", "unknown", {"delete_lost": True})):
            with self.subTest(state):
                end, text = self.take_out(**script)
                self.assertEqual(self.held[:1], [True], "no DELETE was sent under the merge lock: " + text)
                self.assertEqual(end, want, text)


class StubLock:
    """The merge lock as take_out uses it, with no origin: `held` says whether it is taken."""
    held = False

    def acquire(self, base, ttl):
        self.held = True
        return "token"

    def release(self, base, token):
        self.held = False


class ReadyList:
    """A stand-in for merge.reviewed_read, the read a queue hint takes of the ready pull requests. `ready` are the numbers on main whose record passes;
    `acts` maps a number to its row's act. A number it lacks is `lane lint`: a head with no proof yet, so a member of the set. `batch` marks a head
    with a proof (a lint PASS), which merges alone and is no member. `heads` maps a number to its head sha, and a number it lacks gets a made-up one.
    `calls` counts the reads, so a case proves whether the list was read. This copies test_lane_lint.py's ReviewedRead, which that file cannot share:
    it imports this module, so an import back is a cycle.
    One home for both: move ReviewedRead here and have test_lane_lint take tm.ReviewedRead (a test_lane_lint edit)."""

    def __init__(self, ready=(), heads=None, acts=None):
        self.ready, self.heads, self.acts, self.calls = list(ready), dict(heads or {}), dict(acts or {}), 0

    def __call__(self, h, cfgrel=None, facts=None, ledger=None):
        self.calls += 1
        acts = {n: self.acts.get(n, "lane lint") for n in self.ready}
        ledger.extend({"number": n, "act": acts[n], "owner": "lane",
                       "ageHours": 1.0, "red": False} for n in self.ready)
        pulls = [{"number": n, "base": {"ref": "main"}, "head": {"sha": self.heads.get(n, "%040d" % n)}} for n in self.ready]
        return [], pulls, {}

def batch_hint_lines(text):
    """The lines a queue hint prints: each one names the queue (the word in any case), so no other message counts as the hint. A phase timing
    line can name the queue (queue-hint, enqueue-lock) and is no hint."""
    return [line for line in text.splitlines() if "queue" in line.lower() and not PHASE_LINE.fullmatch(line)]


class ConfirmBatchHint(tm.CloudSession):
    """The batch hint that `merge <pr> --confirm` prints on a ready pull request, and `--ready` does not (owner, 00:28 CST Dec 13, "good ya fix that"):
    one read of the CI queue depth (Host.queued_runs), then one line. The queue depth gates only empty against not empty: an empty queue says the pull request goes alone and
    reads no ready list. A queue that is not empty reads the ready, reviewed pull requests (merge.reviewed_read) and names the set a train would take:
    merge.ready_batch_numbers, the lane lint rows (heads with no proof yet), but the front PR (the lowest number), which merges alone. #7 is named when it is a lane lint row. The count
    of that set is judged by the verdict (combine_train.batch_verdict) on the measures of the integration history: a fold gives any session the `--build --own`
    command, which batches only its own pull requests (ruling own-eliminate-batch-runner). The hint is a hint: no verdict and no exit code changes. A cloud run needs
    a merge role, so those cases take a standing lease or write a lane's role; every case counts its reads."""

    def ready_pulls(self, others):
        """The ready pull requests a read of main finds, with #7 (the pull request under merge) among them: `others` besides #7. #5 is the lowest
        number, the front PR, which the build leaves out while it keeps #7. The measures count the others, as the verdict's members do."""
        return tuple(sorted({5, 7} | set(range(8, 8 + others - 1)))) if others else (7,)

    def build_set(self, ready, heads=None, acts=None):
        """-> the set of members a hint names for the ready list `ready`: merge.ready_batch_numbers but the front PR, on the rows the reader gives.
        The read is a ReadyList of its own, so the case's read count is not touched."""
        rows = []
        _lines, pulls, _totals = ReadyList(ready, heads, acts)(None, ledger=rows)
        return set(merge.ready_batch_numbers(rows, pulls)[1:])

    @staticmethod
    def hint_names(line):
        """-> the set of pull request numbers a hint line names, as #N tokens."""
        return {int(n) for n in re.findall(r"#(\d+)\b", line)}

    @staticmethod
    def lane_lint(ready):
        """-> the acts of `ready` as lane-lint rows: each head holds no proof yet, so it is a member of the set (F2: the verdict and the build read these)."""
        return {n: "lane lint" for n in ready}

    def hint_run(self, *argv, depth=0, ready=(), heads=None, error=None, cloud=False, history=None, acts=None):
        """One first step of `merge <argv>` with the queue at `depth` and merge.reviewed_read as a ReadyList of `ready` (their acts `acts`). The pull request's
        head is feat's; the others' are origin/main's unless `heads` says otherwise. -> (rc, stdout and stderr together, the ReadyList)."""
        self.host.queue_depth, self.host.queue_error = depth, error
        main = self.rev("origin/main")
        heads = {**{n: main for n in ready}, 7: self.head()} if heads is None else heads
        reads = ReadyList(ready, heads, acts)
        if history is not None:  # the integration history the reader reads: an empty one leaves every measure unknown
            served_history(self.host, *history)
        out, err = io.StringIO(), io.StringIO()
        with unittest.mock.patch.object(merge, "reviewed_read", reads), contextlib.ExitStack() as stack:
            if history is not None:
                stack.enter_context(load_at(1.0))
            if cloud:
                stack.enter_context(self.cloud())
            try:
                rc = self.run_merge_once(*argv, stdout=out, stderr=err)[0]
            except SystemExit as e:
                rc = e.code
        return rc, out.getvalue() + err.getvalue(), reads

    def test_queue_empty_says_alone_and_reads_no_ready_list(self):
        rc, text, reads = self.hint_run("7", "--confirm", depth=0, ready=self.ready_pulls(11))  # a full-size ready list, which an empty queue never reads
        self.assertEqual(self.host.queue_reads, 1, "scope: the queue was read %d times, want once: %s" % (self.host.queue_reads, text))
        self.assertEqual(rc, 0, text)
        hint = batch_hint_lines(text)
        self.assertEqual(len(hint), 1, "an empty queue wants one hint line, got %d: %s" % (len(hint), text))
        self.assertIn("alone", hint[0].lower(), "the empty-queue line does not say the pull request goes alone: " + hint[0])
        self.assertEqual(reads.calls, 0, "an empty queue read the ready list %d times, want none" % reads.calls)

    def test_deep_queue_names_the_build_set(self):
        ready = self.ready_pulls(2)  # #5, #7, #8 ready: the line names the build's set anyway, #7 and #8, the front #5 left out
        acts = self.lane_lint(ready)  # lane-lint rows: no proof, so they are the set's members
        rc, text, reads = self.hint_run("7", "--confirm", depth=5, ready=ready, acts=acts)  # the queue depth gates only empty against not empty
        self.assertEqual(reads.calls, 1, "scope: the ready list was read %d times, want once: %s" % (reads.calls, text))
        self.assertEqual(rc, 0, text)
        hint = batch_hint_lines(text)
        self.assertEqual(len(hint), 1, "a deep queue wants one hint line, got %d: %s" % (len(hint), text))
        want = self.build_set(ready, acts=acts)
        self.assertEqual(len(want), 2, "scope: the build takes %d members of these rows, want 2: %s" % (len(want), sorted(want)))
        self.assertEqual(self.hint_names(hint[0]), want, "the queue hint names a set other than the build's members: %s, the build takes %s: %s"
                         % (sorted(self.hint_names(hint[0])), sorted(want), hint[0]))

    def test_a_measured_backlog_of_four_gives_the_build_line_and_the_verdict_reason(self):
        """No count of ten: four ready pull requests beside the front one fold on the measures of the integration history, so the line gives the
        build command, names the set the build takes, and carries the verdict's reason (decision session-tiers, item 2)."""
        self.take_lease("coordinator")
        others = 4
        ready = self.ready_pulls(others)
        acts = self.lane_lint(ready)  # lane-lint rows: four heads with no proof beside the front #5
        rc, text, reads = self.hint_run("7", "--confirm", "--head", self.head(), depth=3, ready=ready, acts=acts, cloud=True, history=folding_history())
        self.assertEqual(reads.calls, 1, "scope: the ready list was read %d times, want once: %s" % (reads.calls, text))
        self.assertEqual(rc, 0, text)
        hint = batch_hint_lines(text)
        self.assertEqual(len(hint), 1, "a measured backlog wants one hint line, got %d: %s" % (len(hint), text))
        line = hint[0]
        self.assertRegex(line, r"--build --name <name> --own <your PR numbers>", "a measured backlog of %d folds, so the line gives no build command: %s" % (others, line))
        want = self.build_set(ready, acts=acts)
        self.assertEqual(len(want), others, "scope: the build takes %d members of these rows, want %d" % (len(want), others))
        self.assertEqual(self.hint_names(line), want, "the queue hint names a set other than the build's members: %s, the build takes %s: %s"
                         % (sorted(self.hint_names(line)), sorted(want), line))
        reason = expected_reason(self, self.host, want)
        self.assertIn(reason, line, "the line does not carry the verdict's reason %r: %s" % (reason, line))

    def test_a_measured_standing_backlog_names_the_build_set_and_the_verdict_reason(self):
        self.take_lease("coordinator")
        ready = self.ready_pulls(4)  # #5 (the front PR) and #7 with 8 to 10: #7 is a lane-lint row, no proof, so the build takes it
        acts = self.lane_lint(ready)
        rc, text, reads = self.hint_run("7", "--confirm", "--head", self.head(), depth=3, ready=ready, acts=acts, cloud=True, history=folding_history())
        self.assertEqual(reads.calls, 1, "scope: the ready list was read %d times, want once: %s" % (reads.calls, text))
        self.assertEqual(rc, 0, text)
        hint = batch_hint_lines(text)
        self.assertEqual(len(hint), 1, "a session with a measured backlog wants one hint line, got %d: %s" % (len(hint), text))
        line = hint[0]
        self.assertRegex(line, r"--build --name <name> --own <your PR numbers>", "a session with a measured backlog got no build command: " + line)
        want = self.build_set(ready, acts=acts)
        self.assertEqual(len(want), 4, "scope: the build takes %d members of these rows, want 4: %s" % (len(want), sorted(want)))
        self.assertEqual(self.hint_names(line), want, "the build hint names a set other than the build's members: %s, the build takes %s: %s"
                         % (sorted(self.hint_names(line)), sorted(want), line))
        reason = expected_reason(self, self.host, want)
        self.assertIn(reason, line, "the build hint does not carry the verdict's reason %r: %s" % (reason, line))

    def test_build_set_when_n_is_no_batch_row(self):
        """#7 is no lane-lint row, so the build takes the lane-lint rows but the front #5: three. The measured backlog folds, so the hint must name those three
        and the build command, and must not name #7."""
        self.take_lease("coordinator")
        ready = (5, 8, 9, 10)  # the front #5 and three more lane-lint rows; #7 is not among them
        acts = self.lane_lint(ready)
        self.assertNotIn(7, ready, "scope: #7 is a lane-lint row here, so this case tests the other shape")
        rc, text, reads = self.hint_run("7", "--confirm", "--head", self.head(), depth=3, ready=ready, acts=acts, cloud=True, history=folding_history())
        self.assertEqual(reads.calls, 1, "scope: the ready list was read %d times, want once: %s" % (reads.calls, text))
        self.assertEqual(rc, 0, text)
        hint = batch_hint_lines(text)
        self.assertEqual(len(hint), 1, "a session with three members wants one hint line, got %d: %s" % (len(hint), text))
        line = hint[0]
        want = self.build_set(ready, acts=acts)
        self.assertEqual(len(want), 3, "scope: the build takes %d members of these rows, want 3: %s" % (len(want), sorted(want)))
        self.assertRegex(line, r"--build --name <name> --own <your PR numbers>", "a session with a measured backlog of three got no build command: " + line)
        self.assertEqual(self.hint_names(line), want, "the hint names a set other than the build's members: %s, the build takes %s: %s"
                         % (sorted(self.hint_names(line)), sorted(want), line))
        reason = expected_reason(self, self.host, want)
        self.assertIn(reason, line, "the hint does not carry the verdict's reason %r: %s" % (reason, line))

    def test_when_n_is_the_front_pr_hint_and_build_set_agree(self):
        """#7 is the lowest lane-lint row, the front PR the build leaves out, so the hint's set and the build's set agree, and the measured backlog of
        four folds with the verdict's reason on the line."""
        self.take_lease("coordinator")
        ready = (7, 8, 9, 10, 11)  # #7 the front, then four lane-lint rows
        acts = self.lane_lint(ready)
        rc, text, reads = self.hint_run("7", "--confirm", "--head", self.head(), depth=3, ready=ready, acts=acts, cloud=True, history=folding_history())
        self.assertEqual(reads.calls, 1, "scope: the ready list was read %d times, want once: %s" % (reads.calls, text))
        self.assertEqual(rc, 0, text)
        hint = batch_hint_lines(text)
        self.assertEqual(len(hint), 1, "the control wants one hint line, got %d: %s" % (len(hint), text))
        self.assertRegex(hint[0], r"--build --name <name> --own <your PR numbers>", "the measured backlog folds, so the control gives no build command: " + hint[0])
        want = self.build_set(ready, acts=acts)
        self.assertEqual(len(want), 4, "scope: the build takes %d members of these rows, want 4" % len(want))
        self.assertNotIn(7, want, "scope: the build keeps #7, which is the front PR here")
        self.assertEqual(self.hint_names(hint[0]), want, "the hint names a set other than the build's members: %s, the build takes %s: %s"
                         % (sorted(self.hint_names(hint[0])), sorted(want), hint[0]))
        reason = expected_reason(self, self.host, want)
        self.assertIn(reason, hint[0], "the hint does not carry the verdict's reason %r: %s" % (reason, hint[0]))

    def test_two_ready_heads_without_proof_fold_into_one_train(self):
        """The members are the ready heads with no proof yet (`lane lint` rows): #7 and #8 beside the front #5, which merges alone. Two members fold on
        the history's measures (2 x 550 s against 550 s + 0.2 x 1200 s), so the line gives the build command and names the two heads (F2, case A)."""
        self.take_lease("coordinator")
        ready = self.ready_pulls(2)  # #5, #7, #8: #5 the front PR, left out
        acts = {n: "lane lint" for n in ready}
        want = self.build_set(ready, acts=acts)
        self.assertEqual(want, {7, 8}, "scope: the build takes %s from the lane-lint rows, want #7 and #8, the two heads with no proof" % sorted(want))
        rc, text, reads = self.hint_run("7", "--confirm", "--head", self.head(), depth=3, ready=ready, acts=acts, cloud=True, history=folding_history())
        self.assertEqual(reads.calls, 1, "scope: the ready list was read %d times, want once: %s" % (reads.calls, text))
        self.assertEqual(rc, 0, text)
        hint = batch_hint_lines(text)
        self.assertEqual(len(hint), 1, "two ready heads with no proof wants one hint line, got %d: %s" % (len(hint), text))
        self.assertRegex(hint[0], r"--build --name <name> --own <your PR numbers>", "two ready heads with no proof fold on the measures, so the line gives no build command: " + hint[0])
        self.assertEqual(self.hint_names(hint[0]), want, "the queue hint names a set other than the build's members: %s, the build takes %s: %s"
                         % (sorted(self.hint_names(hint[0])), sorted(want), hint[0]))

    def test_a_proof_head_beside_lane_lint_heads_is_left_out_and_the_hint_names_the_build_set(self):
        """#10 holds a lint PASS (a `batch` row), so it merges alone and is no member: the members are #7, #8 and #9 beside the front #5. The hint judges
        that set and the build takes the same one, and the line carries the verdict's reason (F2, case C)."""
        self.take_lease("coordinator")
        ready = self.ready_pulls(4)  # #5, #7, #8, #9, #10
        acts = {n: "lane lint" for n in ready}
        acts[10] = "batch"
        want = self.build_set(ready, acts=acts)
        self.assertEqual(want, {7, 8, 9}, "scope: the build takes %s from these rows, want #7, #8 and #9: the lane-lint heads, not #10 with its lint PASS" % sorted(want))
        rc, text, reads = self.hint_run("7", "--confirm", "--head", self.head(), depth=3, ready=ready, acts=acts, cloud=True, history=folding_history())
        self.assertEqual(reads.calls, 1, "scope: the ready list was read %d times, want once: %s" % (reads.calls, text))
        self.assertEqual(rc, 0, text)
        hint = batch_hint_lines(text)
        self.assertEqual(len(hint), 1, "the hint wants one line, got %d: %s" % (len(hint), text))
        self.assertRegex(hint[0], r"--build --name <name> --own <your PR numbers>", "three members with no proof fold on the measures, so the line gives no build command: " + hint[0])
        self.assertEqual(self.hint_names(hint[0]), want, "the queue hint names a set other than the build's members: %s, the build takes %s: %s"
                         % (sorted(self.hint_names(hint[0])), sorted(want), hint[0]))
        reason = expected_reason(self, self.host, sorted(want))
        self.assertIn(reason, hint[0], "the line does not carry the verdict's reason %r: %s" % (reason, hint[0]))

    def test_an_unmeasured_history_says_the_backlog_goes_alone_at_the_hint(self):
        """No past integration PR: the reader measures no clash rate and no rebuild time, so the verdict goes alone, names them, and the line gives no
        build command. The pull list reaches host_json as merge.Host.api's (code, text) tuple, the branch the real host takes (F10)."""
        self.take_lease("coordinator")
        ready = self.ready_pulls(4)
        acts = {n: "lane lint" for n in ready}
        with unittest.mock.patch.object(combine_train, "host_json", wraps=combine_train.host_json) as read_json:
            rc, text, reads = self.hint_run("7", "--confirm", "--head", self.head(), depth=3, ready=ready, acts=acts, cloud=True, history=([], {}))
        shapes = [type(c.args[0]).__name__ for c in read_json.call_args_list]
        self.assertIn("tuple", shapes, "the history's pull list reached host_json as %s, not as merge.Host.api's (code, text) tuple: the tuple branch did not run" % shapes)
        self.assertEqual(rc, 0, text)
        hint = batch_hint_lines(text)
        self.assertEqual(len(hint), 1, "an unmeasured history wants one hint line, got %d: %s" % (len(hint), text))
        self.assertNotIn("--build", hint[0], "an unmeasured history gave the build command, which a backlog with no measures must not get: " + hint[0])
        self.assertIn("alone", hint[0].lower(), "an unmeasured history does not say the set goes alone: " + hint[0])
        self.assertRegex(hint[0], r"\b3\b", "the alone line does not give the queue depth, 3: " + hint[0])
        self.assertRegex(hint[0], r"\b4\b", "the alone line does not give the ready count, 4: " + hint[0])
        reason = expected_reason(self, self.host, [7, 8, 9, 10])
        self.assertIn(reason, hint[0], "the line does not carry the verdict's reason %r: %s" % (reason, hint[0]))

    def test_a_broken_combine_train_leaves_the_confirm_working(self):
        """The tool is a hint's, and merge.py reaches it only inside combine_hint. With the tool unloadable (its import raises), the hint prints one
        line that says the ready PRs are unknown, and `merge 7 --confirm` goes on to the same first step as with the tool."""
        with unittest.mock.patch.dict(sys.modules, {"combine_train": None}):  # an import of a module mapped to None raises ImportError
            try:
                rc, text, reads = self.hint_run("7", "--confirm", depth=3, ready=self.ready_pulls(4))
            except Exception as e:  # the failure is an assert, named by its cause, not a crash of the run
                self.fail("a broken combine_train raised out of `merge 7 --confirm` (%s): the hint must print its failure and stop nothing" % type(e).__name__)
        self.assertEqual(rc, 0, "a broken combine_train stopped `merge 7 --confirm` (rc %s): %s" % (rc, text))
        hint = batch_hint_lines(text)
        self.assertEqual(len(hint), 1, "a broken combine_train wants one failure line in the hint, got %d: %s" % (len(hint), text))
        self.assertIn("unknown", hint[0].lower(), "the hint does not say the read failed: " + hint[0])

    def test_a_measured_lane_backlog_names_no_session_to_take_them_and_the_verdict_reason(self):
        self.put_role("lane", step="feat")
        self.host.repo = "swlshiv/claude-settings"  # ruling own-lanes-merge-claude-settings-prs: a lane merges its own pull request in this repo (LaneOwnMerge.setUp)
        rc, text, reads = self.hint_run("7", "--confirm", "--head", self.head(), depth=3, ready=self.ready_pulls(4), cloud=True, history=folding_history())
        self.assertEqual(reads.calls, 1, "scope: the ready list was read %d times, want once: %s" % (reads.calls, text))
        self.assertEqual(rc, 0, text)
        hint = batch_hint_lines(text)
        self.assertEqual(len(hint), 1, "a lane with a measured backlog wants one hint line, got %d: %s" % (len(hint), text))
        line = hint[0]
        reason = expected_reason(self, self.host, [7, 8, 9, 10])
        self.assertIn(reason, line, "the lane's hint does not carry the verdict's reason %r: %s" % (reason, line))
        self.assertEqual(self.hint_names(line), {7, 8, 9, 10}, "the lane's hint does not name the ready pull requests that could fold: " + line)
        self.assertIn("--own <your PR numbers>", line, "a lane's hint does not show the --own build command, the one command a session may run (owner, 2026-12-21 14:58 CST, 'build'): " + line)
        self.assertNotRegex(line, r"--name <name>(?! --own)", "a lane got a build line that holds no --own list: " + line)
        self.assertNotRegex(line, r"(?i)hand (them|it|these)", "a lane's hint hands its pull requests to a target nobody fills: " + line)
        self.assertIn("batch only the PRs this session opened", line, "the lane's hint does not say what --own batches: " + line)
        self.assertIn("session-tiers", line, "the lane's hint does not cite decision session-tiers: " + line)

    def test_member_clashing_with_n_named(self):
        o = self.other  # a rival branch from main that writes docs/decisions/second.md, the file this pull request adds: the two heads clash
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", "rival", "origin/main")
        put(os.path.join(o, "docs/decisions/second.md"), "rival: a second record, written on main's side\n")
        sh(o, "git", "add", "-A"); sh(o, "git", "commit", "-qm", "rival: second"); sh(o, "git", "push", "-q", "origin", "rival")
        rival = self.head("rival")
        row = {"number": 8, "state": "open", "draft": False, "body": "", "head": {"sha": rival, "ref": "rival"}, "base": {"ref": "main"}}
        self.host.pulls = {8: row}  # the REST row FakeHost.pr and open_pulls read for #8
        rc, text, reads = self.hint_run("7", "--confirm", depth=3, ready=(7, 8), heads={7: self.head(), 8: rival})
        self.assertEqual(reads.calls, 1, "scope: the ready list was read %d times, want once: %s" % (reads.calls, text))
        self.assertEqual(rc, 0, text)
        hint = batch_hint_lines(text)
        self.assertEqual(len(hint), 1, "no one queue hint line names the clash: " + text)
        self.assertRegex(hint[0], r"#8\b", "the pull request that clashes with #7 is not named in the hint: " + hint[0])

    def unknown_clash_lines(self, text):
        """The lines of stdout and stderr that say the clash read is unknown. Not filtered through batch_hint_lines: the line need not name the queue."""
        return [line for line in text.splitlines() if "clash" in line.lower() and "unknown" in line.lower()]

    def test_failed_fetch_for_the_clash_read_prints_one_unknown_line(self):
        """#8's head is a sha the clone lacks, and the fetch that would bring it fails: the clash read of #8 is unknown. The hint prints one line
        that says so, and the merge's exit code is unchanged."""
        heads = {7: self.head(), 8: "%040d" % 8}  # a made-up sha the clone lacks: the clash read must fetch it first
        with unittest.mock.patch.object(merge, "fetch_branch_heads", return_value=(1, "fatal: could not reach origin")) as fetch:
            rc, text, reads = self.hint_run("7", "--confirm", depth=3, ready=(8,), heads=heads)
        self.assertEqual(reads.calls, 1, "scope: the ready list was read %d times, want once: %s" % (reads.calls, text))
        self.assertEqual(fetch.call_count, 1, "scope: the clash read made %d fetches, want one: %s" % (fetch.call_count, text))
        self.assertEqual(rc, 0, "a failed clash fetch changed the exit code: " + text)
        unknown = self.unknown_clash_lines(text)
        self.assertEqual(len(unknown), 1, "a failed fetch for the clash read printed %d lines that say it is unknown, want one: %s" % (len(unknown), text))

    def test_merge_tree_unknown_for_a_member_prints_one_unknown_line(self):
        """merge-tree reads the pair of #8 and the pull request under merge as unknown (neither clean nor a conflict). The hint prints one line
        that says the clash read is unknown, and the merge's exit code is unchanged."""
        sha8 = self.rev("origin/main")  # #8's head: a commit the clone holds, so no fetch runs
        real, reads_of_8 = merge.conflicting_files, []
        def unknown_for_8(root, ours, theirs):
            if theirs == sha8:
                reads_of_8.append(theirs)
                return "unknown", ["git merge-tree exited 129: unknown option"]
            return real(root, ours, theirs)
        with unittest.mock.patch.object(merge, "conflicting_files", unknown_for_8), unittest.mock.patch.object(merge, "fetch_branch_heads", return_value=(0, "")) as fetch:
            rc, text, reads = self.hint_run("7", "--confirm", depth=3, ready=(8,))
        self.assertGreaterEqual(len(reads_of_8), 1, "scope: the merge-tree read of #8 never ran: " + text)
        self.assertEqual(fetch.call_count, 0, "scope: the clash read fetched %d times, want none, since #8's head is in the clone: %s" % (fetch.call_count, text))
        self.assertEqual(rc, 0, "a merge-tree unknown changed the exit code: " + text)
        unknown = self.unknown_clash_lines(text)
        self.assertEqual(len(unknown), 1, "a merge-tree unknown for #8 printed %d lines that say the clash read is unknown, want one: %s" % (len(unknown), text))

    def test_clean_clash_read_prints_no_unknown_clash_line(self):
        """Control, green on the old code: #8's head reads clean against the pull request under merge, so no line says the clash read is unknown."""
        rc, text, reads = self.hint_run("7", "--confirm", depth=3, ready=(8,))
        self.assertEqual(reads.calls, 1, "scope: the ready list was read %d times, want once: %s" % (reads.calls, text))
        self.assertEqual(len(batch_hint_lines(text)), 1, "scope: the control printed no queue hint line: " + text)
        self.assertEqual(rc, 0, text)
        self.assertEqual(self.unknown_clash_lines(text), [], "a clean clash read printed a line that says it is unknown: " + text)

    def test_hint_printed_before_lock_acquire(self):
        seen = []  # the hint text on stdout at each lock acquire
        acquire = self.lock.acquire
        def acquire_spy(b, ttl):
            seen.append(sys.stdout.getvalue() if isinstance(sys.stdout, io.StringIO) else "")
            return acquire(b, ttl)
        self.lock.acquire = acquire_spy
        rc, text, reads = self.hint_run("7", "--confirm", depth=3, ready=(8,))
        self.assertTrue(seen, "scope: the run never took the lock: " + text)
        self.assertEqual(rc, 0, text)
        self.assertEqual(len(batch_hint_lines(seen[0])), 1, "no queue hint was printed before the lock was taken: " + text)

    def test_failed_queue_read_prints_unknown_exit_unchanged(self):
        rc, text, reads = self.hint_run("7", "--confirm", depth=3, ready=(8,), error=RuntimeError("the queue read failed"))
        self.assertEqual(self.host.queue_reads, 1, "scope: the queue was read %d times, want once: %s" % (self.host.queue_reads, text))
        hint = batch_hint_lines(text)
        self.assertEqual(len(hint), 1, "a failed queue read printed %d queue lines, want one unknown line: %s" % (len(hint), text))
        self.assertIn("unknown", hint[0].lower(), "a failed queue read is not reported as unknown: " + hint[0])
        self.assertEqual(rc, 0, "a failed queue read changed the exit code: " + text)

    def test_draft_confirm_prints_no_hint(self):
        self.host.draft = True
        rc, text, reads = self.hint_run("7", "--confirm", depth=12, ready=(8, 9))
        self.assertEqual(self.host.readies, [7], "scope: the draft confirm did not mark #7 ready: " + text)
        self.assertEqual(batch_hint_lines(text), [], "a draft confirm printed a queue hint: " + text)
        self.assertEqual(self.host.queue_reads, 0, "a draft confirm read the queue %d times, want none" % self.host.queue_reads)

    def test_integration_pr_confirm_prints_no_hint(self):
        batch = merge.integration_branch("x")
        self.push_branch(batch)
        self.host.branch = batch
        self.host.body = "\n".join(merge.freeze_lines("x", {8: f"{8:040x}", 9: f"{9:040x}"}))
        self.assertTrue(merge.is_integration_pr(self.host.pr(7)), "scope: #7 is not read as a batch integration PR: " + self.host.body)
        rc, text, reads = self.hint_run("7", "--confirm", depth=12, ready=(8, 9))
        self.assertEqual(batch_hint_lines(text), [], "a batch integration PR's confirm printed a queue hint: " + text)
        self.assertEqual(self.host.queue_reads, 0, "a batch integration PR's confirm read the queue %d times, want none" % self.host.queue_reads)

    def test_ready_flag_hint_after_mark(self):
        """--ready marks #7 ready and prints no queue hint: the hint is --confirm's alone (owner, 00:28 CST Dec 13, "good ya fix that")."""
        self.host.draft = True
        events = []  # the order the mark and the queue read happen in
        mark = self.host.ready
        self.host.ready = lambda n: (events.append("ready"), mark(n))[1]
        read = self.host.queued_runs
        self.host.queued_runs = lambda: (events.append("queued"), read())[1]
        rc, text, reads = self.hint_run("7", "--ready", depth=3, ready=(8,))
        self.assertEqual(events.count("ready"), 1, "scope: --ready did not mark #7 ready once: " + text)
        self.assertEqual(rc, 0, text)
        self.assertNotIn("queued", events, "--ready read the CI queue after it marked #7 ready, and the hint is --confirm's alone: " + text)
        self.assertEqual(batch_hint_lines(text), [], "--ready after the mark printed a queue hint line, and the hint is --confirm's alone: " + text)

    def test_ready_flag_on_a_ready_pr_prints_the_hint(self):
        """#7 is ready already, and --ready reads no queue and prints no hint (owner, 00:28 CST Dec 13, "good ya fix that")."""
        rc, text, reads = self.hint_run("7", "--ready", depth=3, ready=(8,))  # #7 is ready already: the mark is skipped, and the hint is --confirm's alone
        self.assertEqual(self.host.queue_reads, 0, "--ready on a ready pull request read the queue %d times, want none: %s" % (self.host.queue_reads, text))
        self.assertEqual(rc, 0, text)
        self.assertEqual(batch_hint_lines(text), [], "--ready on a ready pull request printed a queue hint line, and the hint is --confirm's alone: " + text)

    def test_a_merge_queue_base_prints_no_hint_and_reads_nothing_for_one(self):
        """A base with a merge queue batches its own entries, so the hint would be read for no use (decision gh-api-budget)."""
        self.host.queue = QUEUE_RULE
        self.leave_no_pending_record()  # no claim commit, so this run reaches the enqueue
        ready = self.ready_pulls(2)
        rc, text, reads = self.hint_run("7", "--confirm", depth=5, ready=ready, acts=self.lane_lint(ready))
        self.assertTrue(self.host.queue_rule(), "scope: the host has no merge_queue rule")
        self.assertEqual(rc, 0, text)
        self.assertEqual([n for n, _sha in self.host.enqueued], [7], "scope: the run did not enqueue #7: " + text)
        self.assertEqual(reads.calls, 0, "under a merge queue the hint read the ready pull requests and their comments %d times, want none: %s" % (reads.calls, text))
        self.assertEqual(self.host.queue_reads, 0, "under a merge queue the hint read the CI queue depth %d times, want none: %s" % (self.host.queue_reads, text))
        hint = [line for line in batch_hint_lines(text) if "CI queue" in line]  # the enqueue's own lines name the queue too; every hint line says CI queue
        self.assertEqual(hint, [], "under a merge queue the confirm printed a queue hint: " + text)

    def test_a_failed_queue_rule_read_does_not_stop_the_hint(self):
        """queue_hint is called directly: a lasting queue_rule failure stops confirm at its own read, so only the hint is judged here."""
        def unread():
            raise merge.Stop("the rules read failed")
        self.host.queue_rule = unread
        self.host.queue_depth = 0  # an empty queue: the hint reads nothing past the depth
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            try:
                merge.queue_hint(self.co, self.host, 7, self.host.pr(7))
            except merge.Stop as e:
                self.fail("a failed queue_rule read stopped the hint: %s" % e)
        self.assertEqual(self.host.queue_reads, 1, "a failed queue_rule read changed the depth reads: " + out.getvalue())
        self.assertIn("goes alone", out.getvalue(), "a failed queue_rule read lost the hint line: " + out.getvalue())

    def test_queued_runs_reads_the_queued_run_count_in_one_get(self):
        """Host.queued_runs, the real read: one GET of actions/runs with status queued and one run a page, reading total_count."""
        self.assertTrue(callable(getattr(merge.Host, "queued_runs", None)), "Host has no queued_runs, so the queue depth cannot be read")

        class GhReply(merge.Host):  # the real Host with gh scripted: its one reply carries total_count 4
            def __init__(self):
                super().__init__(required=["checks"], base="main", minute=60, now=lambda: 0.0, pause=lambda s: None)
                self.calls = []

            def gh(self, args, cwd=None, idempotent=False, landed=None):
                self.calls.append(list(args))
                return 0, json.dumps({"total_count": 4, "workflow_runs": []})

        h = GhReply()
        self.assertEqual(h.queued_runs(), 4, "queued_runs did not read total_count from the reply: %r" % (h.calls,))
        self.assertEqual(len(h.calls), 1, "queued_runs made %d gh calls, want one" % len(h.calls))
        joined = " ".join(h.calls[0])
        for want in ("actions/runs", "status=queued", "per_page=1"):
            self.assertIn(want, joined, "the queued read has no %r: %s" % (want, joined))


class TakeOut(tm.Env):
    """`merge <pr> --take-out`: this session's own pull request leaves the base's merge queue (Host.dequeue, GitHub's dequeuePullRequest; in a cloud session
    Host.cloud_dequeue). A refusal holds on a computer and in the cloud. The build window and its parameter are the computer's (CloudQueueHost holds the cloud's).
    The removal runs under the merge lock, as an enqueue does. A refusal sends no dequeue. It refuses a pull request among the entries being
    built: the first max_entries_to_build entries of the queue, read from the base's merge_queue rule and never a number in code, and a rule
    with no such parameter refuses too. It refuses a batch integration pull request, whose freeze block holds its lanes (FREEZE_CITE)."""

    def queued_at(self, position, max_entries=None):
        """Pull request 7 is entry `position` (0-based) of the queue: `position` entries ahead of it. The base's rule holds max_entries_to_build,
        QUEUE_RULE's value unless the case gives one."""
        window = QUEUE_RULE["parameters"]["max_entries_to_build"] if max_entries is None else max_entries
        self.host.queue = {"type": "merge_queue", "parameters": dict(QUEUE_RULE["parameters"], max_entries_to_build=window)}
        self.host.queue_ahead = [(100 + i, f"{100 + i:040x}") for i in range(position)] + [(7, self.head())]
        self.host.cloud_dequeue = self.host.dequeue  # one record for both routes, so `dequeued` shows a cloud removal too

    def take_out(self):
        """-> (rc, stdout and stderr together) of `merge 7 --take-out`. A usage error's SystemExit is read as its code (run_args)."""
        rc, out, err = self.run_args("7", "--take-out")
        return rc, out + err

    @contextlib.contextmanager
    def as_session(self, **env):
        """Run the block with the cloud variables unset, and `env` set over them (a None unsets its name). Restored on exit."""
        values = {"CLAUDE_CODE_REMOTE": None, "CLAUDE_CODE_REMOTE_SESSION_ID": None, "CLAUDE_CODE_SESSION_ID": None, "CLAUDE_CODE_HOST_SESSION_ID": None, **env}
        with unittest.mock.patch.dict(os.environ):
            for name, value in values.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value
            yield

    def put_lane_role(self, step):
        """-> a config folder that holds this session's lane role for `step`, the file read_merge_record reads from CLAUDE_CONFIG_DIR. Each call makes its own
        folder: every case shares the run's config folder, and a role file left there would judge the next case."""
        cfg = tempfile.mkdtemp(dir=run_folder())
        put(os.path.join(cfg, "state", "merge-role.json"), json.dumps({"session": ROLE_SESSION, "role": "lane", "step": step}))
        return cfg

    def test_an_entry_past_the_build_window_is_taken_out_with_one_dequeue(self):
        self.queued_at(position=QUEUE_RULE["parameters"]["max_entries_to_build"])  # the first entry outside the window
        rc, text = self.take_out()
        self.assertEqual(self.host.dequeued, [7], "the entry past the build window was not taken out of the queue once: " + text)
        self.assertEqual(rc, 0, text)

    def test_an_entry_inside_the_build_window_is_refused_and_no_dequeue_is_sent(self):
        self.queued_at(position=2)  # entry 2 of a queue that builds QUEUE_RULE's window, so it is being built
        rc, text = self.take_out()
        self.assertIn(merge.QUEUE_CITE, text, "an entry being built was not refused with the queue decision cited: " + text)
        self.assertEqual(rc, 1, text)
        self.assertEqual(self.host.dequeued, [], "an entry being built was taken out of the queue: " + text)

    def test_the_build_window_is_the_rules_max_entries_to_build_and_no_other_number(self):
        for window, want in ((2, [7]), (3, [])):  # entry 2 is past a window of 2 and inside a window of 3
            with self.subTest(max_entries_to_build=window):
                self.host.dequeued = []
                self.queued_at(position=2, max_entries=window)
                rc, text = self.take_out()
                self.assertEqual(self.host.dequeued, want, "the window read from the rule decided wrongly: " + text)

    def test_a_rule_with_no_max_entries_to_build_refuses_and_names_the_parameter(self):
        self.queued_at(position=9)
        self.host.queue = {"type": "merge_queue", "parameters": {"merge_method": "MERGE"}}  # no window in the rule
        rc, text = self.take_out()
        self.assertIn("max_entries_to_build", text, "the refusal does not name the parameter it could not read: " + text)
        self.assertEqual(rc, 1, text)
        self.assertEqual(self.host.dequeued, [], "a rule with no max_entries_to_build took the entry out on a guessed window: " + text)

    def test_a_batch_integration_pull_request_is_refused_past_the_window_too(self):
        batch = merge.integration_branch("x")
        self.push_branch(batch)
        self.host.branch = batch
        self.host.body = "\n".join([*merge.freeze_lines("x", {8: f"{8:040x}", 9: f"{9:040x}"}), OWN_SESSION_LINK])  # this session's own, so ownership refuses nothing
        self.queued_at(position=QUEUE_RULE["parameters"]["max_entries_to_build"])  # past the window, so only its freeze block can refuse it
        self.assertTrue(merge.is_integration_pr(self.host.pr(7)), "scope: #7 is not read as a batch integration PR")
        for remote in (None, "true"):
            with self.subTest(CLAUDE_CODE_REMOTE=remote), self.as_session(CLAUDE_CODE_REMOTE=remote, CLAUDE_CODE_REMOTE_SESSION_ID=ROLE_SESSION):
                rc, text = self.take_out()
                self.assertIn(merge.FREEZE_CITE, text, "the batch integration pull request was not refused with its freeze block cited: " + text)
                self.assertEqual(rc, 1, text)
                self.assertEqual(self.host.dequeued, [], "a batch integration pull request was taken out of the queue: " + text)

    def test_a_session_that_did_not_open_the_pull_request_is_refused_past_the_window_too(self):
        # Ownership by the body's own link: a local session with an id and no lease or role record (take_out_refusal's last branch).
        self.queued_at(position=QUEUE_RULE["parameters"]["max_entries_to_build"])  # past the window, so only ownership can refuse
        self.host.body = OTHER_PR_BODY  # another session's link only
        for remote in (None, "true"):
            with self.subTest(CLAUDE_CODE_REMOTE=remote), self.as_session(CLAUDE_CODE_REMOTE=remote, CLAUDE_CODE_REMOTE_SESSION_ID=ROLE_SESSION):
                self.assertIsNone(merge.read_merge_record(self.co), "scope: this session holds a merge record, so the ownership branch is not the one that refuses")
                rc, text = self.take_out()
                self.assertIn("this session did not open this pull request, so it may not take it out of the queue.", text, "the refusal does not name the ownership check: " + text)
                self.assertIn(merge.ROLE_CITE, text, "the refusal does not cite the session-tiers decision: " + text)
                self.assertEqual(rc, 1, text)
                self.assertEqual(self.host.dequeued, [], "a pull request this session did not open was taken out of the queue: " + text)
        # A cloud session whose id cannot be read cannot be shown to own any pull request.
        for state, sid in (("no session id", None), ("a session id of another shape", "session_role_check_test")):
            with self.subTest(state), self.as_session(CLAUDE_CODE_REMOTE="true", CLAUDE_CODE_REMOTE_SESSION_ID=sid):
                self.host.dequeued = []
                rc, text = self.take_out()
                self.assertEqual(self.host.dequeued, [], "a cloud session with no readable id sent the removal of another session's pull request: " + text)
                self.assertIn("id cannot be read", text, "the refusal does not say that this session's id cannot be read: " + text)
                self.assertIn(merge.ROLE_CITE, text, "the refusal does not cite the session-tiers decision: " + text)
                self.assertEqual(rc, 1, text)

    def test_a_session_whose_own_link_is_in_the_body_takes_it_out_past_the_window(self):  # control: the same setup with this session's link
        self.queued_at(position=QUEUE_RULE["parameters"]["max_entries_to_build"])
        self.host.body = OWN_SESSION_LINK + "\n"
        for remote in (None, "true"):
            with self.subTest(CLAUDE_CODE_REMOTE=remote), self.as_session(CLAUDE_CODE_REMOTE=remote, CLAUDE_CODE_REMOTE_SESSION_ID=ROLE_SESSION):
                self.host.dequeued = []
                rc, text = self.take_out()
                self.assertEqual(self.host.dequeued, [7], "the session's own pull request was not taken out past the window: " + text)
                self.assertEqual(rc, 0, text)

    def test_the_removal_runs_under_the_merge_lock_and_the_queue_is_read_under_it(self):
        self.queued_at(position=QUEUE_RULE["parameters"]["max_entries_to_build"])
        self.host.lock_probe = self.lock_ref  # True while the merge lock is held on origin
        rc, text = self.take_out()
        self.assertEqual(self.host.dequeued, [7], "scope: the entry was not taken out, so the lock reads prove nothing: " + text)
        self.assertEqual(self.host.dequeue_lock, [True], "the removal ran without the merge lock: " + text)
        self.assertTrue(self.host.queue_lock and all(self.host.queue_lock), "the queue was read without the merge lock: %r" % self.host.queue_lock)
        self.assertFalse(self.lock_ref(), "the merge lock was left held after the removal")

    def test_a_removal_is_not_sent_while_another_run_holds_the_merge_lock(self):
        self.queued_at(position=QUEUE_RULE["parameters"]["max_entries_to_build"])
        rc, text = self.take_out()  # control: with the lock free, the same entry is taken out, so the refusal below is the lock's doing
        self.assertEqual(self.host.dequeued, [7], "control: the entry was not taken out with the merge lock free: " + text)
        self.host.dequeued = []
        rival = merge.GitLock(self.other, now=lambda: self.now)
        rival_ref = rival.acquire("main", 600)  # another run's live lock: it never lets go in this case
        self.lock.pause = lambda seconds: None  # no real wait, whatever bound the removal takes
        with unittest.mock.patch.object(merge, "ENQUEUE_LOCK_WAIT_SECONDS", 0, create=True):
            rc, text = self.take_out()
        self.assertNotEqual(rc, 0, "a removal under a lock another run holds was not refused: " + text)
        self.assertEqual(self.host.dequeued, [], "a removal was sent while another run held the merge lock: " + text)
        self.assertEqual(self.head("merge-lock/main"), rival_ref, "the removal moved the other run's merge lock")

    def test_a_pull_request_that_is_not_open_is_refused_and_no_dequeue_is_sent(self):
        self.queued_at(position=QUEUE_RULE["parameters"]["max_entries_to_build"])  # past the window, so only the state check can refuse; the open case is the control above
        self.host.pr_state = "CLOSED"
        for remote in (None, "true"):
            with self.subTest(CLAUDE_CODE_REMOTE=remote), self.as_session(CLAUDE_CODE_REMOTE=remote):
                rc, text = self.take_out()
                self.assertEqual(self.host.dequeued, [], "a closed pull request was taken out of the queue: " + text)
                self.assertIn("the pull request is CLOSED", text, "the refusal does not name the state: " + text)
                self.assertIn(merge.QUEUE_CITE, text, "the refusal does not cite the queue decision: " + text)
                self.assertEqual(rc, 1, text)

    def test_a_pull_request_the_queue_does_not_hold_is_refused_and_no_dequeue_is_sent(self):
        window = QUEUE_RULE["parameters"]["max_entries_to_build"]
        self.queued_at(position=window)  # past the window, so a dequeue of it would have been sent; the open case above is the control
        self.host.queue_ahead = [entry for entry in self.host.queue_ahead if entry[0] != 7]  # the queue read no longer holds #7
        rc, text = self.take_out()
        self.assertEqual(self.host.dequeued, [], "a pull request the queue does not hold was taken out: " + text)
        self.assertIn("is not an entry of the merge queue of main", text, "the refusal does not name the queue read: " + text)
        self.assertIn(merge.QUEUE_CITE, text, "the refusal does not cite the queue decision: " + text)
        self.assertEqual(rc, 1, text)

    def test_a_base_with_no_merge_queue_rule_is_refused_and_no_dequeue_is_sent(self):
        self.queued_at(position=QUEUE_RULE["parameters"]["max_entries_to_build"])
        self.host.queue = None
        self.host.body = OWN_SESSION_LINK + "\n"  # this session's own, so ownership refuses nothing
        for remote in (None, "true"):
            with self.subTest(CLAUDE_CODE_REMOTE=remote), self.as_session(CLAUDE_CODE_REMOTE=remote, CLAUDE_CODE_REMOTE_SESSION_ID=ROLE_SESSION):
                rc, text = self.take_out()
                self.assertIn("main has no merge queue", text, "the refusal does not say the base has no queue: " + text)
                self.assertEqual(rc, 1, text)
                self.assertEqual(self.host.dequeued, [], "a removal was sent on a base with no merge queue: " + text)

    def test_a_local_session_is_unjudged_though_it_holds_the_old_batch_lease(self):
        # ruling own-eliminate-batch-runner: a local session has no merge role, so lease/batch-runner does not make take-out ask whose pull request it is
        self.queued_at(position=QUEUE_RULE["parameters"]["max_entries_to_build"])  # past the window, so only an ownership check could refuse
        self.host.body = OTHER_PR_BODY
        with self.as_session(CLAUDE_CODE_SESSION_ID=LOCAL_SID):
            tm.CloudSession.take_lease(self, "batch-runner", holder=LOCAL_SID)  # the lease this local session holds on origin
            self.assertIsNone(merge.read_merge_record(self.co), "a local session reads a merge role from its lease")
            rc, text = self.take_out()
        self.assertEqual(self.host.dequeued, [7], "a local session holding the old batch lease was refused the take-out: " + text)
        self.assertEqual(rc, 0, text)

    def test_a_lane_is_refused_a_pull_request_its_step_does_not_carry(self):
        self.queued_at(position=QUEUE_RULE["parameters"]["max_entries_to_build"])  # past the window, so only the lane's step check can refuse
        self.host.repo = merge.LANE_MERGE_REPO  # lane_own_pr_refusal: a lane merges in its own repo only
        with self.as_session(CLAUDE_CODE_REMOTE_SESSION_ID=ROLE_SESSION, CLAUDE_CONFIG_DIR=self.put_lane_role("feat")):
            rc, text = self.take_out()  # control: the step carries this pull request's branch, feat
            self.assertEqual(self.host.dequeued, [7], "control: a lane did not take out the pull request its step carries: " + text)
            self.host.dequeued = []
        for remote in (None, "true"):
            with self.subTest(CLAUDE_CODE_REMOTE=remote), \
                    self.as_session(CLAUDE_CODE_REMOTE=remote, CLAUDE_CODE_REMOTE_SESSION_ID=ROLE_SESSION, CLAUDE_CONFIG_DIR=self.put_lane_role("other")):
                self.assertEqual(merge.read_merge_record(self.co), {"role": "lane", "step": "other"}, "scope: the lane role does not read as the lane's record")
                rc, text = self.take_out()
                self.assertEqual(self.host.dequeued, [], "a lane took out a pull request its step does not carry: " + text)
                self.assertIn("this session may act only on the pull request its own step carries", text, "the refusal does not name the step check: " + text)
                self.assertIn(merge.ROLE_CITE, text, "the refusal does not cite the session-tiers decision: " + text)
                self.assertEqual(rc, 1, text)


if __name__ == "__main__":
    unittest.main()
