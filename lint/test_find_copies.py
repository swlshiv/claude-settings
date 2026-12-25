#!/usr/bin/env python3
"""Cases for lint/find_copies.py. Standard library only.

    python3 lint/test_find_copies.py

Each case builds a temp parent and a temp child, then runs the real script on them. The
fixtures copy the shape of the worked examples: q_max's drifted plain-english-map skill,
q_max's verbatim copy of a parent test with a header added, and the impeccable copies in
ios-adblock, joyous and degen, which differ from the parent and from each other.
FIND_COPIES_UNDER_TEST overrides the module path.
"""
# imported before any os.name patch: ctypes' own import would take the Windows path under a faked "nt" (merge.py boot_stamp imports it lazily)
import contextlib
import ctypes  # noqa: F401
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _test_temp  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "hooks"))
import tree_export  # noqa: E402  the name an export writes its manifest under (hooks/tree_export.py, MANIFEST)
MODULE = os.environ.get("FIND_COPIES_UNDER_TEST") or os.path.join(HERE, "find_copies.py")
RUN_FOLDER = _test_temp.run_folder()  # test-temp-standard (one run folder per test run)

SKILL_MD = "---\nname: {name}\ndescription: A shared skill for the fixture.\n---\n\n" + "".join(
    f"Step {i}: do the shared thing number {i} with care.\n" for i in range(12)
)
HELPER = "".join(f"export function helper{i}(value) {{ return value * {i} + 1; }}\n" for i in range(15))
TEST = "// Red proof: node --test testing/\nimport { helper } from './helper.mjs';\n" + "".join(
    f"test('case {i} keeps its promise', () => assert.equal(helper({i}), {i * 2}));\n" for i in range(15)
)
# Comment openers inside strings, a multi-line template literal and a lone quote in text.
TRAPS = (
    "const a = 'not /* a comment';\nconst b = \"not // a comment either\";\nconst c = `line one\n"
    "line two # not a comment`;\nconst d = <p>Don't stop here</p>;\n"
    + "".join(f"const keep{i} = 'value number {i} for the trap file';\n" for i in range(10))
)

# A PR template the size of the real one: over MIN_BYTES and over MIN_LINES significant lines,
# so a miss is a real miss and not boilerplate that a floor skips.
PR_TEMPLATE = (
    "## Summary\n\n"
    + "".join(f"Summary line {i}: say what this pull request changes and why it matters.\n" for i in range(12))
    + "\n## Test plan\n\n"
    + "".join(f"Check {i}: name the command you ran and its verdict for this change.\n" for i in range(6))
)
OWN_TEMPLATE = ".github/pull_request_template.md"  # a child's own copy of the parent's PR template
CONTROL = "vendor/whatever.mjs"  # a child copy of another parent file, reported in every run
# A parent file of 20 significant lines, none of them in PR_TEMPLATE. A child template that holds the
# template and this file whole scores 1.0 for both, and the ranking picks the template.
Z_TEXT = "".join(f"export function zed{i}(value) {{ return value + {i}; }}\n" for i in range(20))
Z_EDITED = Z_TEXT.replace("return value + 3;", "return value + 33;", 1)  # a near copy: 19 of 20 lines
# The parent's twin of the template at a second path, drifted on line 3 only, and a 100-line parent file
# that shares no line with the template.
TWIN = ".claude/pull_request_template.md"
DRIFTED_TWIN = PR_TEMPLATE.replace("Summary line 0: say", "Summary line 0: this parent says", 1)
LONG = "testing/long.mjs"
LONG_TEXT = "".join(f"export function long{i}(value) {{ return value - {i}; }}\n" for i in range(100))


def module_under_test():
    """The module under test, loaded to read its floors: MIN_BYTES, MIN_LINES, significant_lines."""
    spec = importlib.util.spec_from_file_location("find_copies_under_test", MODULE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def text_reports(stdout, child):
    """True when the text report has a file line for this child path."""
    return any(line.startswith("file " + child + " ") for line in stdout.splitlines())


def write(root, rel, text):
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def make_parent(root):
    write(root, "skills/impeccable/SKILL.md", SKILL_MD.format(name="impeccable"))
    write(root, "skills/impeccable/scripts/run.mjs", HELPER)
    write(root, "skills/impeccable/reference/document.md", "".join(f"Rule {i} of the reference.\n" for i in range(12)))
    write(root, "skills/plain-english-map/SKILL.md", SKILL_MD.format(name="plain-english-map"))
    write(root, "skills/plain-english-map/scripts/map-check.mjs", HELPER)
    write(root, "skills/plain-english-map/scripts/map-upgrade.mjs", HELPER.replace("helper", "upgrade"))
    write(root, "testing/skip-locally-fail-in-ci.test.mjs", TEST)
    write(root, "lint/traps.mjs", TRAPS)
    write(root, OWN_TEMPLATE, PR_TEMPLATE)
    write(root, "LICENSE", "MIT License\n" * 30)
    write(root, "actions/stamp/examples/frontmatter.stamp.json", HELPER)


def run(parent, child, *extra):
    proc = subprocess.run(
        [sys.executable, MODULE, child, "--parent", parent, *extra],
        capture_output=True, text=True, timeout=60,
    )
    return proc


def reaped_child_pid():
    """A pid whose process has run to its end, so no live process holds it."""
    child = subprocess.Popen([sys.executable, "-c", "pass"])
    child.wait(timeout=60)
    return child.pid


def aged_folder(root, name, hours):
    path = os.path.join(root, name)
    os.makedirs(path)
    stamp = time.time() - hours * 3600
    os.utime(path, (stamp, stamp))
    return path


SYNTHETIC_NOW = 1800000000  # the sweep's clock in the hold case: a fixed epoch, so no case reads the real one


def folder_aged_at(root, name, now, days):
    path = os.path.join(root, name)
    os.makedirs(path)
    mtime = now - days * 24 * 60 * 60
    os.utime(path, (mtime, mtime))
    return path


def end_holder(proc):
    """Close the holder's stdin, so it reads EOF and exits, then reap it."""
    proc.stdin.close()
    proc.wait(timeout=60)


MERGE_TOOL = os.path.join(HERE, "..", "merge", "merge.py")


def merge_tool():
    """The merge tool loaded as its own module, the way lint/_test_temp.py loads it, so a case patches the copy its hold check calls."""
    spec = importlib.util.spec_from_file_location("merge_tool_under_test", MERGE_TOOL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def janitor_sweep():
    """janitor/sweep.py, the module the merge tool's hold check reads a folder's processes through."""
    sys.path.insert(0, os.path.join(HERE, "..", "janitor"))
    import sweep  # janitor/sweep.py, the one reader of a process's cwd; merge.py imports it under this name
    return sweep


def fake_proc_stat(proc, pid, comm, flags, tpgid=0):
    """A fake /proc with one stat line for PID: its comm in parentheses, as the kernel writes it, the tpgid word as field 8 and the flags word as field 9."""
    write(proc, "%d/stat" % pid, "%d (%s) S 2 0 0 0 %d %d 0 0 0 0 0 0 0 20 0 1 0 1 0 0 0\n" % (pid, comm, tpgid, flags))


class RunFolderSweepTest(unittest.TestCase):
    """The sweep of test-temp-standard: a run folder whose pid is dead goes after an hour, and a live run's folder stays."""

    def test_old_sibling_goes_and_new_one_stays(self):
        root = os.path.join(RUN_FOLDER, "root")
        old = os.path.join(root, "1-" + "a" * 32)
        new = os.path.join(root, "2-" + "b" * 32)
        other = os.path.join(root, "not-a-run-folder")
        for path in (old, new, other):
            os.makedirs(path)
        two_days_ago = time.time() - 2 * 24 * 60 * 60
        os.utime(old, (two_days_ago, two_days_ago))
        os.utime(other, (two_days_ago, two_days_ago))
        own = _test_temp.run_folder(root)
        self.assertFalse(os.path.exists(old))
        self.assertTrue(os.path.isdir(new))
        self.assertTrue(os.path.isdir(other))
        self.assertTrue(os.path.isdir(own))

    def test_a_dead_pid_folder_over_an_hour_old_goes(self):
        root = os.path.join(RUN_FOLDER, "sweep-dead-hour")
        stale = aged_folder(root, "%d-%s" % (reaped_child_pid(), "c" * 32), 2)
        own = _test_temp.run_folder(root)
        self.assertFalse(os.path.exists(stale), "a run folder whose pid is dead and that is over an hour old must be swept")
        self.assertTrue(os.path.isdir(own), "the sweep must keep the run's own folder")

    def test_a_dead_pid_folder_under_an_hour_old_stays(self):
        root = os.path.join(RUN_FOLDER, "sweep-dead-fresh")
        control = aged_folder(root, "%d-%s" % (reaped_child_pid(), "c" * 32), 2)
        fresh = aged_folder(root, "%d-%s" % (reaped_child_pid(), "d" * 32), 0.5)
        _test_temp.run_folder(root)
        self.assertFalse(os.path.exists(control), "positive control: a dead-pid folder over an hour old must be swept in this run")
        self.assertTrue(os.path.isdir(fresh), "a run folder whose pid is dead but that is under an hour old must stay")

    def test_a_live_pid_folder_an_hour_old_stays(self):
        root = os.path.join(RUN_FOLDER, "sweep-live-hour")
        control = aged_folder(root, "%d-%s" % (reaped_child_pid(), "c" * 32), 2)
        live = aged_folder(root, "%d-%s" % (os.getpid(), "e" * 32), 2)
        _test_temp.run_folder(root)
        self.assertFalse(os.path.exists(control), "positive control: a dead-pid folder over an hour old must be swept in this run")
        self.assertTrue(os.path.isdir(live), "a run folder whose pid is alive must stay: a parallel run owns it")

    # A folder that a live process holds stays, whatever its age. The holder's cwd is the folder: the shape of a red-run copy.
    @unittest.skipUnless(sys.platform.startswith("linux"), "the hold read is /proc/<pid>/cwd; a Mac or Windows read is not designed yet")
    def test_a_folder_a_live_process_holds_stays_whatever_its_age(self):
        root = os.path.join(RUN_FOLDER, "sweep-held")
        os.makedirs(root)
        control = folder_aged_at(root, "%d-%s" % (os.getpid(), "c" * 32), SYNTHETIC_NOW, 2)
        held = folder_aged_at(root, "%d-%s" % (os.getpid(), "d" * 32), SYNTHETIC_NOW, 2)
        holder = subprocess.Popen([sys.executable, "-c", "import sys; sys.stdin.read()"], cwd=held, stdin=subprocess.PIPE)
        self.addCleanup(end_holder, holder)
        _test_temp.sweep(root, os.path.join(root, "own-run"), now=SYNTHETIC_NOW)
        self.assertFalse(os.path.exists(control), "positive control: an unheld folder two days old must be swept")
        self.assertTrue(os.path.isdir(held), "a run folder that a live process holds must stay, whatever its age")

    # A holder whose cwd cannot be read: the sweep cannot tell which folder it runs in, so the folder stays. Root reads every cwd here,
    # so the read is refused for the holder's pid alone. The unpatched read first shows that the holder does run in the folder.
    @unittest.skipUnless(sys.platform.startswith("linux"), "the hold read is /proc/<pid>/cwd; a Mac or Windows read is not designed yet")
    def test_a_folder_whose_holder_cwd_cannot_be_read_stays(self):
        sweep = janitor_sweep()
        root = os.path.join(RUN_FOLDER, "sweep-unreadable-holder")
        os.makedirs(root)
        held = folder_aged_at(root, "%d-%s" % (os.getpid(), "d" * 32), SYNTHETIC_NOW, 2)
        holder = subprocess.Popen([sys.executable, "-c", "import sys; sys.stdin.read()"], cwd=held, stdin=subprocess.PIPE)
        self.addCleanup(end_holder, holder)
        self.assertEqual(os.path.realpath(sweep.process_cwd(holder.pid)), os.path.realpath(held),
                         "control: the holder's cwd, read unpatched, is not the folder it was started in")
        reads = []
        real_process_cwd = sweep.process_cwd

        def refuse_the_holder(pid):
            reads.append(pid)
            return None if pid == holder.pid else real_process_cwd(pid)

        with mock.patch.object(sweep, "process_cwd", refuse_the_holder):
            _test_temp.sweep(root, os.path.join(root, "own-run"), now=SYNTHETIC_NOW)
        self.assertIn(holder.pid, reads, "scope: the sweep never read the holder's cwd, so the refusal was not reached")
        self.assertTrue(os.path.isdir(held), "a run folder whose holder's cwd cannot be read must stay: the sweep reaped it")

    # An unreadable pid below the folder's owner holds the folder, unless it is a kernel thread: a kernel thread's cwd is unreadable to a
    # user, and it descends from pid 2, so it must not tie to a folder named for this run. The child is this run's, so only the kernel
    # flag differs between the control and the case. The hold check is called on the merge tool's own module, whose kernel_thread is patched.
    @unittest.skipUnless(sys.platform.startswith("linux"), "the hold read is /proc/<pid>/stat and fd; a Mac or Windows read is not designed yet")
    def test_a_kernel_thread_holds_no_folder(self):
        tool = merge_tool()
        sweep = janitor_sweep()
        folder = os.path.join(RUN_FOLDER, "kthread-hold", "%d-%s" % (os.getpid(), "e" * 32))
        os.makedirs(folder)
        child = subprocess.Popen([sys.executable, "-c", "import sys; sys.stdin.read()"], stdin=subprocess.PIPE)
        self.addCleanup(end_holder, child)
        with mock.patch.object(sweep, "processes_in", return_value=([], [child.pid])):
            with mock.patch.object(tool, "kernel_thread", return_value=False, create=True):
                control = tool.held_by_live_process(folder)
            with mock.patch.object(tool, "kernel_thread", return_value=True, create=True):
                kernel = tool.held_by_live_process(folder)
        self.assertTrue(control, "positive control: an unreadable child of this run that is not a kernel thread must hold the folder")
        self.assertFalse(kernel, "a kernel thread holds no folder: the hold check kept a folder for an unreadable kernel thread")

    # kernel_thread reads field 9 after the last ")" of the stat, because the comm between the parentheses may hold both.
    def test_a_kernel_thread_with_parentheses_in_its_comm_reads_true(self):
        proc = os.path.join(RUN_FOLDER, "proc-kthread")
        fake_proc_stat(proc, 4242, "kworker/0:1 (x) y", 0x200000)
        self.assertTrue(merge_tool().kernel_thread(4242, proc=proc),
                        "a stat whose flags carry PF_KTHREAD reads as a kernel thread, whatever its comm holds")

    def test_a_comm_with_parentheses_and_no_kernel_flag_reads_false(self):
        proc = os.path.join(RUN_FOLDER, "proc-plain")
        # The kernel bit sits in field 8, where a parser that splits at the first ")" reads field 9. The flags word is 0.
        fake_proc_stat(proc, 4243, "a b) c", 0, tpgid=0x200000)
        self.assertFalse(merge_tool().kernel_thread(4243, proc=proc),
                         "a stat whose flags lack PF_KTHREAD reads as no kernel thread, whatever its comm holds")

    def test_a_missing_stat_reads_false(self):
        proc = os.path.join(RUN_FOLDER, "proc-missing")
        os.makedirs(proc)
        self.assertFalse(merge_tool().kernel_thread(4244, proc=proc),
                         "a pid whose stat cannot be read is never proven a kernel thread")


    # The owner rule rules out only pid 1, which is every process's ancestor. A folder named for pid 2 keeps its unreadable descendants,
    # so a live child whose parent reads as 2 holds it. The child is this run's; the parent read is the one the case fakes.
    @unittest.skipUnless(sys.platform.startswith("linux"), "the hold read is /proc/<pid>/stat and fd; a Mac or Windows read is not designed yet")
    def test_a_folder_named_for_pid_2_is_held_by_its_unreadable_child(self):
        tool = merge_tool()
        sweep = janitor_sweep()
        folder = os.path.join(RUN_FOLDER, "owner-two", "2-" + "b" * 32)
        os.makedirs(folder)
        child = subprocess.Popen([sys.executable, "-c", "import sys; sys.stdin.read()"], stdin=subprocess.PIPE)
        self.addCleanup(end_holder, child)
        real_parent_pid = sweep._parent_pid

        def parent_of(pid):
            return 2 if pid == child.pid else real_parent_pid(pid)

        with mock.patch.object(sweep, "processes_in", return_value=([], [child.pid])):
            with mock.patch.object(sweep, "_parent_pid", side_effect=parent_of):
                with mock.patch.object(tool, "kernel_thread", return_value=False, create=True):
                    held = tool.held_by_live_process(folder)
        self.assertTrue(held, "a folder named for pid 2 is held by its unreadable child: the owner rule must rule out only pid 1")


# The climb cases' pids. Each is fake: the parent reader and the liveness read are faked, so no real process decides a verdict.
# CLIMB_INIT is pid 1: a readable chain that reaches it ends without the owner, the control for a case that holds nothing.
CLIMB_OWNER, CLIMB_HOLDER, CLIMB_LIVE_PARENT, CLIMB_ENDED, CLIMB_INIT = 7000000, 7000001, 7000002, 7000003, 1
CLIMB_CYCLE_A, CLIMB_CYCLE_B, CLIMB_REUSED = 7000004, 7000005, 7000006  # a two-pid parent loop, and a pid number a live unrelated process now holds


class DescendsFromTest(unittest.TestCase):
    """The climb that ties an unreadable pid to its folder's owner. A climb that ends at an ended ancestor whose parent cannot be read
    is unknown, not False: the owner may sit above that ancestor, so the holder keeps its folder. A live pid whose parent cannot be read
    is unknown too."""

    def fake_climb(self, alive, fake_parent=True):
        """The merge tool and the sweep, with the parent reader and the liveness read faked. `parents` maps a pid to its parent. A pid it
        does not name has no readable parent. Only the pids in `alive` are live. Each parent read lands in self.asked. With fake_parent
        False the parent reader stays real, so its Windows read walks whatever process table the caller fakes."""
        tool, sweep, parents = merge_tool(), janitor_sweep(), {}
        self.asked = []

        def parent_of(pid):
            self.asked.append(pid)
            return parents.get(pid)

        fakes = [(tool, "pid_alive", lambda pid: pid in alive)]
        if fake_parent:
            fakes.insert(0, (sweep, "_parent_pid", parent_of))
        for target, name, fake in fakes:
            patcher = mock.patch.object(target, name, side_effect=fake)
            patcher.start()
            self.addCleanup(patcher.stop)
        return tool, sweep, parents

    def test_an_ended_ancestor_with_unreadable_parent_reads_unknown(self):
        tool, sweep, parents = self.fake_climb(alive={CLIMB_HOLDER})
        parents[CLIMB_HOLDER] = CLIMB_OWNER
        self.assertIs(tool._descends_from(sweep, CLIMB_HOLDER, CLIMB_OWNER), True,
                      "positive control: a live holder whose parent is the owner descends from the owner")
        parents[CLIMB_HOLDER] = CLIMB_INIT
        self.assertIs(tool._descends_from(sweep, CLIMB_HOLDER, CLIMB_OWNER), False,
                      "positive control: a readable chain that reaches init without the owner reads False")
        parents[CLIMB_HOLDER] = CLIMB_ENDED  # the ancestor is dead, and its own parent cannot be read
        descends = tool._descends_from(sweep, CLIMB_HOLDER, CLIMB_OWNER)
        self.assertIn(CLIMB_ENDED, self.asked, "scope: the climb never reached the ended ancestor, so the case proves nothing")
        self.assertIsNone(descends, "an ended ancestor whose parent cannot be read reads None: the owner may sit above it")

    def test_a_live_pid_under_an_unreadable_parent_reads_unknown(self):
        tool, sweep, parents = self.fake_climb(alive={CLIMB_HOLDER, CLIMB_LIVE_PARENT})
        parents[CLIMB_HOLDER] = CLIMB_OWNER
        self.assertIs(tool._descends_from(sweep, CLIMB_HOLDER, CLIMB_OWNER), True,
                      "positive control: a live holder whose parent is the owner descends from the owner")
        parents[CLIMB_HOLDER] = CLIMB_LIVE_PARENT  # a live parent whose own parent cannot be read: the owner may sit above it
        descends = tool._descends_from(sweep, CLIMB_HOLDER, CLIMB_OWNER)
        self.assertIn(CLIMB_LIVE_PARENT, self.asked, "scope: the climb never reached the live parent, so the case proves nothing")
        self.assertIsNone(descends, "a live pid under an unreadable parent reads None (unknown): the hold check must keep its folder")

    def held_verdicts(self, owner):
        """(control, held) for a live holder that cannot be read, in a folder named for OWNER. The control's chain reaches init without
        the owner. The held chain ends at a dead ancestor whose parent cannot be read."""
        tool, sweep, parents = self.fake_climb(alive={CLIMB_HOLDER})
        folder = os.path.join(RUN_FOLDER, "held-verdicts", "%d-%s" % (owner, "f" * 32))
        with mock.patch.object(sweep, "processes_in", return_value=([], [CLIMB_HOLDER])), \
                mock.patch.object(tool, "kernel_thread", return_value=False):
            parents[CLIMB_HOLDER] = CLIMB_INIT
            control = tool.held_by_live_process(folder)
            parents[CLIMB_HOLDER] = CLIMB_ENDED  # the ancestor is dead, and its own parent cannot be read
            parents[CLIMB_ENDED] = None
            held = tool.held_by_live_process(folder)
        self.assertIn(CLIMB_ENDED, self.asked, "scope: the climb never reached the ended ancestor, so the case proves nothing")
        return control, held

    def test_a_holder_under_an_ended_ancestor_holds_its_folder(self):
        control, held = self.held_verdicts(os.getpid())  # the folder is named for this run, so its owner is this process
        self.assertFalse(control, "positive control: a readable chain that reaches init without the owner holds no folder")
        self.assertTrue(held, "a live holder under an ended ancestor whose parent cannot be read holds its folder: the owner may sit above it")

    def test_an_unreadable_holder_under_a_dead_owner_holds_its_folder(self):
        control, held = self.held_verdicts(CLIMB_OWNER)  # CLIMB_OWNER is not alive: the owner has ended
        self.assertFalse(control, "positive control: a readable chain that reaches init without the owner holds no folder")
        self.assertTrue(held, "a live unreadable holder under a dead owner holds the folder when its climb ends at an ended ancestor")

    def test_a_parent_loop_reads_unknown_not_false(self):
        """A live unreadable pid whose parent chain loops, A -> B -> A, reads None. A revisited pid is a stale parent number on
        Windows, so the loop is no proof that the folder's owner is not above it: the read stays unknown, and never False."""
        tool, sweep, parents = self.fake_climb(alive={CLIMB_HOLDER})
        parents[CLIMB_HOLDER] = CLIMB_CYCLE_A
        parents[CLIMB_CYCLE_A] = CLIMB_CYCLE_B
        parents[CLIMB_CYCLE_B] = CLIMB_CYCLE_A
        descends = tool._descends_from(sweep, CLIMB_HOLDER, CLIMB_OWNER)
        self.assertIn(CLIMB_CYCLE_B, self.asked, "scope: the climb never walked the loop, so the case proves nothing")
        self.assertIsNone(descends, "a parent chain that revisits a pid reads None (unknown), not False")

    def test_a_parent_loop_stops_at_its_first_revisit(self):
        """The climb ends at the first pid it sees twice, so a two-pid loop costs three parent reads. Only the revisit exit ends it that
        early: the depth bound would let it walk the loop MAX_CLIMB times."""
        tool, sweep, parents = self.fake_climb(alive={CLIMB_HOLDER})
        parents[CLIMB_HOLDER] = CLIMB_CYCLE_A
        parents[CLIMB_CYCLE_A] = CLIMB_CYCLE_B
        parents[CLIMB_CYCLE_B] = CLIMB_CYCLE_A
        self.assertGreater(sweep.MAX_CLIMB, 8, "scope: the depth bound must sit well above the read count, or the count proves nothing")
        descends = tool._descends_from(sweep, CLIMB_HOLDER, CLIMB_OWNER)
        self.assertIn(CLIMB_CYCLE_B, self.asked, "scope: the climb never walked the loop, so the case proves nothing")
        self.assertIsNone(descends, "a parent loop reads None (unknown) at its first revisit")
        self.assertLessEqual(len(self.asked), 4,
                             "a parent loop of two pids stops at its first revisit after 3 parent reads; the climb asked %d pids (depth bound %d)"
                             % (len(self.asked), sweep.MAX_CLIMB))

    def test_a_dead_owners_folder_is_kept_when_a_pid_in_a_parent_loop_holds_it(self):
        """A live unreadable pid whose parent chain loops reads unknown, so it keeps the folder of a dead owner: the loop may be
        stale parent numbers, and the owner may sit above it. The folder goes only when a readable chain proves no owner above."""
        tool, sweep, parents = self.fake_climb(alive={CLIMB_HOLDER})
        folder = os.path.join(RUN_FOLDER, "parent-loop", "%d-%s" % (CLIMB_OWNER, "a" * 32))
        with mock.patch.object(sweep, "processes_in", return_value=([], [CLIMB_HOLDER])), \
                mock.patch.object(tool, "kernel_thread", return_value=False):
            parents[CLIMB_HOLDER] = CLIMB_OWNER
            control = tool.held_by_live_process(folder)
            parents[CLIMB_HOLDER] = CLIMB_CYCLE_A
            parents[CLIMB_CYCLE_A] = CLIMB_CYCLE_B
            parents[CLIMB_CYCLE_B] = CLIMB_CYCLE_A
            held = tool.held_by_live_process(folder)
        self.assertTrue(control, "positive control: a live holder whose parent is the dead owner holds the folder")
        self.assertIn(CLIMB_CYCLE_B, self.asked, "scope: the climb never walked the loop, so the case proves nothing")
        self.assertTrue(held, "a live unreadable pid whose parent chain loops keeps a dead owner's folder: the read is unknown, not no-owner")

    def test_a_live_unreadable_pid_under_a_live_parent_holds_a_dead_owners_folder(self):
        tool, sweep, parents = self.fake_climb(alive={CLIMB_HOLDER, CLIMB_LIVE_PARENT})
        folder = os.path.join(RUN_FOLDER, "live-chain", "%d-%s" % (CLIMB_OWNER, "b" * 32))
        parents[CLIMB_HOLDER] = CLIMB_LIVE_PARENT
        parents[CLIMB_LIVE_PARENT] = CLIMB_OWNER
        with mock.patch.object(sweep, "processes_in", return_value=([], [CLIMB_HOLDER])), \
                mock.patch.object(tool, "kernel_thread", return_value=False):
            held = tool.held_by_live_process(folder)
        self.assertIn(CLIMB_LIVE_PARENT, self.asked, "scope: the climb never reached the live parent, so the case proves nothing")
        self.assertTrue(held, "a live unreadable pid whose readable chain reaches the owner holds the owner's folder")

    def test_an_unrelated_live_pid_whose_parent_number_is_reused_holds_nothing(self):
        tool, sweep, parents = self.fake_climb(alive={CLIMB_HOLDER, CLIMB_REUSED})
        folder = os.path.join(RUN_FOLDER, "reused", "%d-%s" % (CLIMB_OWNER, "c" * 32))
        parents[CLIMB_HOLDER] = CLIMB_REUSED  # the holder's parent number now belongs to a live process that is no relative
        parents[CLIMB_REUSED] = CLIMB_INIT  # that process's readable chain reaches init without the owner
        with mock.patch.object(sweep, "processes_in", return_value=([], [CLIMB_HOLDER])), \
                mock.patch.object(tool, "kernel_thread", return_value=False):
            held = tool.held_by_live_process(folder)
        self.assertIn(CLIMB_REUSED, self.asked, "scope: the climb never reached the reused number, so the case proves nothing")
        self.assertFalse(held, "a readable chain through a reused pid number that reaches init without the owner holds no folder")

    def test_the_tool_own_pid_working_in_a_folder_holds_it(self):
        tool, sweep, _ = self.fake_climb(alive=set())
        folder = os.path.join(RUN_FOLDER, "own-cwd", "%d-%s" % (CLIMB_OWNER, "d" * 32))
        with mock.patch.object(sweep, "processes_in", return_value=([os.getpid()], [])):
            held = tool.held_by_live_process(folder)
        self.assertTrue(held, "the tool's own process working in a folder holds it, whatever the folder's owner")


# The test-temp hold on Windows. The pids are fake: DescendsFromTest.fake_climb supplies the parent reader and the liveness read.
WIN_DEAD_PARENT, WIN_DEAD_PARENT_B, WIN_OTHER_OWNER = 7000010, 7000011, 7000012  # two dead non-owner parents; a dead owner for a control
WIN_REFUSED = [7100000 + i for i in range(300)]  # a full pile of refused pids, each under one of the two dead parents
BULK_REFUSED = [7200000 + i for i in range(50)]  # fifty refused pids, each under its own 3-deep chain
# The debt a printed line names: a folder or tree that stays after its removal, on the doubt of a refused pid whose chain did not settle.
DEAD_PID_DEBT = "windows-merge-dead-pid-trees"


def chain_rows(pids):
    """(pid, parent) process-table rows for PIDS: each pid's parent is a, a's parent is b, b's parent is c. c has exited, so no row names it."""
    rows = []
    for i, pid in enumerate(pids):
        a, b = 7210000 + i, 7220000 + i
        rows += [(pid, a), (a, b), (b, 7230000 + i)]
    return rows


class TempHoldWindowsTest(unittest.TestCase):
    """The hold read of the test-temp sweep on Windows: lint/_test_temp.py held, which calls merge.py held_by_live_process. A pid this user
    cannot read holds a folder only when its parent chain settles at the folder's owner. A chain that ends unsettled, at a dead parent whose
    own parent cannot be read, holds nothing for the test-temp sweep. On Windows the merge tool's two scratch cleaners, sweep_dead_folders and
    sweep_dead_trees, read an unopenable pid as no holder only when its chain does not settle at the owner (owner question 20 pick a (00:30 CST Dec 1, 2026)); off Windows they keep the wider read. The Windows shape is
    faked: the process reads are stubs, and os.name and sys.platform are patched. No process is read."""

    def world(self, alive, unreadable=(), inside=(), os_name="nt", platform="win32", table=None):
        """Fake the hold check's inputs and return (tool, parents). DescendsFromTest.fake_climb gives the merge tool, the parent reader
        (self.asked records its reads) and the liveness read. `parents` maps a pid to its parent; an unnamed pid has no readable parent.
        With `table` (the (pid, parent) rows of a fake process table) the parent reader is the real one, which walks that table: each walk
        is a fresh iterator, and self.walks counts the walks. self.processes_in is the process reader's mock."""
        tool, sweep, parents = DescendsFromTest.fake_climb(self, alive, fake_parent=table is None)
        if table is not None:
            self.walks = self.patch(sweep, "_toolhelp_process_entries", side_effect=lambda: iter(table))
        self.processes_in = self.patch(sweep, "processes_in", return_value=(list(inside), list(unreadable)))
        self.patch(tool, "kernel_thread", return_value=False)
        self.patch(os, "name", os_name)
        self.patch(sys, "platform", platform)
        real_listdir = os.listdir

        def listdir(path, *args, **kwargs):
            if os.fspath(path) == "/proc":  # the fd scan reads /proc, which a Windows host does not have
                raise FileNotFoundError(2, "no /proc in the fake shape", path)
            return real_listdir(path, *args, **kwargs)

        self.patch(os, "listdir", listdir)
        self.patch(_test_temp, "_MERGE", [tool])  # lint/_test_temp.py held() calls this copy of the merge tool
        return tool, parents

    def patch(self, target, name, *new, **kwargs):
        """Patch TARGET's NAME until the case ends, and return the mock."""
        patcher = mock.patch.object(target, name, *new, **kwargs)
        self.addCleanup(patcher.stop)
        return patcher.start()

    def refused_chains(self, parents):
        """Each refused pid's chain ends at one of two dead parents, and neither has a readable parent: unsettled, with no owner in sight."""
        for i, pid in enumerate(WIN_REFUSED):
            parents[pid] = WIN_DEAD_PARENT if i % 2 else WIN_DEAD_PARENT_B

    def folder(self, owner):
        """A run folder named for OWNER, so the hold check reads OWNER as the folder's owner."""
        path = os.path.join(RUN_FOLDER, "win-hold", self.id().rsplit(".", 1)[-1], "%d-%s" % (owner, "f" * 32))
        os.makedirs(path, exist_ok=True)
        return path

    def sweep_root(self, name):
        """A temp folder for a sweep caller, resolved, so the caller's own path checks see the same spelling."""
        path = os.path.join(RUN_FOLDER, "win-hold", self.id().rsplit(".", 1)[-1], name)
        os.makedirs(path, exist_ok=True)
        return os.path.realpath(path)

    def test_test_temp_refused_pids_with_unsettled_dead_chains_hold_nothing(self):
        """A full pile of refused pids, each chain ending at a dead parent with no readable parent, keeps no folder for the test-temp sweep."""
        tool, parents = self.world(alive=set(WIN_REFUSED), unreadable=WIN_REFUSED)
        self.refused_chains(parents)
        held = _test_temp.held(self.folder(CLIMB_OWNER))
        self.assertTrue(self.processes_in.called, "scope: the process reader never ran, so the case proves nothing")
        self.assertIn(WIN_DEAD_PARENT_B, self.asked, "scope: the climb never reached a dead parent, so the case proves nothing")
        self.assertFalse(held, "refused pids whose chains end unsettled at dead parents hold no folder for the test-temp sweep")

    def test_test_temp_own_refused_pid_with_an_unsettled_chain_holds_nothing(self):
        """A live refused pid under a live parent whose own parent cannot be read: the ctfmon.exe shape. The chain is unsettled, so it holds
        nothing for the test-temp sweep. The user is not modelled: the fake reads a refused pid the same whoever owns it."""
        tool, parents = self.world(alive={CLIMB_HOLDER, CLIMB_LIVE_PARENT}, unreadable=[CLIMB_HOLDER])
        parents[CLIMB_HOLDER] = CLIMB_LIVE_PARENT  # CLIMB_LIVE_PARENT has no readable parent
        held = _test_temp.held(self.folder(CLIMB_OWNER))
        self.assertIn(CLIMB_LIVE_PARENT, self.asked, "scope: the climb never reached the live parent, so the case proves nothing")
        self.assertFalse(held, "an own refused pid whose chain stays unsettled holds no folder for the test-temp sweep")

    def test_test_temp_readable_process_in_the_folder_holds_it(self):
        """A readable process whose working folder is the run folder holds it, whatever the refused-pid reads say."""
        tool, parents = self.world(alive={CLIMB_HOLDER}, inside=[CLIMB_HOLDER])
        held = _test_temp.held(self.folder(CLIMB_OWNER))
        self.assertTrue(self.processes_in.called, "scope: the process reader never ran, so the case proves nothing")
        self.assertTrue(held, "a readable process working in the run folder holds it for the test-temp sweep")

    def test_test_temp_refused_child_of_the_owner_holds_it(self):
        """A refused child of the folder's dead owner: its chain settles at the owner, so it holds the folder."""
        tool, parents = self.world(alive={CLIMB_HOLDER}, unreadable=[CLIMB_HOLDER])
        parents[CLIMB_HOLDER] = CLIMB_OWNER
        held = _test_temp.held(self.folder(CLIMB_OWNER))
        self.assertIn(CLIMB_HOLDER, self.asked, "scope: the child's chain was never read, so the case proves nothing")
        self.assertTrue(held, "a refused child of the folder's owner holds the folder: its chain settles at the owner")

    def shape(self, case, os_name="nt", platform="win32"):
        """Fake one refused-pid shape and return the merge tool. The dead folder owner is CLIMB_OWNER in every shape. a and b: a pile of
        refused pids, each chain unsettled. c (and mutate): one live refused pid under a live parent with no readable parent, the ctfmon.exe
        shape. d: one live refused child whose chain settles at the owner. Off Windows the same shapes are read with os_name and platform."""
        if case in ("a", "b"):
            tool, parents = self.world(alive=set(WIN_REFUSED), unreadable=WIN_REFUSED, os_name=os_name, platform=platform)
            self.refused_chains(parents)
        elif case in ("c", "mutate"):
            tool, parents = self.world(alive={CLIMB_HOLDER, CLIMB_LIVE_PARENT}, unreadable=[CLIMB_HOLDER], os_name=os_name, platform=platform)
            parents[CLIMB_HOLDER] = CLIMB_LIVE_PARENT
        else:  # d
            tool, parents = self.world(alive={CLIMB_HOLDER}, unreadable=[CLIMB_HOLDER], os_name=os_name, platform=platform)
            parents[CLIMB_HOLDER] = CLIMB_OWNER
        return tool

    def sweep_folder_kept(self, tool, name, basename):
        """Run sweep_dead_folders over a fresh temp that holds one run folder named BASENAME. -> whether that folder is still there.
        Sets self.printed to the lines the sweep printed, and self.swept to the folder's path."""
        temp = self.sweep_root(name)
        path = os.path.join(temp, basename)
        os.makedirs(path)
        self.processes_in.reset_mock()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            tool.sweep_dead_folders(temp)
        self.printed, self.swept = out.getvalue().splitlines(), path
        self.assertTrue(self.processes_in.called, "scope: the process reader never ran for this sweep, so the case proves nothing")
        return os.path.isdir(path)

    def tree_dropped(self, tool, name, tree_owner, real_drop=False):
        """Run sweep_dead_trees over a fresh temp that holds one merge tree locked by TREE_OWNER, a dead owner. -> whether the tree was dropped.
        With real_drop the real drop_worktree runs over the faked git (which succeeds silently), and the verdict is whether the tree's folder is gone.
        Sets self.printed to the lines the sweep printed, and self.swept to the tree's folder."""
        temp = self.sweep_root(name)
        tree = os.path.join(temp, "merge-wt-%d" % tree_owner, "tree")
        os.makedirs(tree)
        tree = os.path.realpath(tree)
        folder = os.path.dirname(tree)
        porcelain = "worktree %s\nHEAD %s\ndetached\nlocked merge tool, pid %d\n\n" % (tree, "0" * 40, tree_owner)
        self.patch(tempfile, "gettempdir", return_value=temp)
        drop = None if real_drop else self.patch(tool, "drop_worktree")
        self.patch(tool, "git", return_value=(0, porcelain))
        self.processes_in.reset_mock()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            tool.sweep_dead_trees(temp)
        self.printed, self.swept = out.getvalue().splitlines(), folder
        self.assertTrue(self.processes_in.called, "scope: the process reader never ran for this sweep, so the case proves nothing")
        return (not os.path.exists(folder)) if real_drop else drop.called

    def leave_folders(self, tool):
        """Give TOOL a removal that leaves every folder, as Windows does when a live process's working folder survives it: the tool's shutil
        reads rmtree as a stand-in that removes nothing. -> the stand-in rmtree, whose calls a case reads."""
        stand_in = mock.Mock(wraps=shutil)
        stand_in.rmtree = mock.Mock(return_value=None)
        self.patch(tool, "shutil", stand_in)
        return stand_in.rmtree

    def held_no_mode(self, tool, owner):
        """held_by_live_process with no mode, over a run folder named for OWNER. -> its verdict."""
        self.processes_in.reset_mock()
        held = tool.held_by_live_process(self.folder(owner))
        self.assertTrue(self.processes_in.called, "scope: the process reader never ran for this read, so the case proves nothing")
        return held

    def debt_lines(self):
        """The lines the last sweep printed that name the debt DEAD_PID_DEBT."""
        return [line for line in self.printed if DEAD_PID_DEBT in line]

    def assert_debt_line(self, why):
        """The last sweep (self.printed, self.swept) printed exactly one line: the merge tool's `merge:` line, naming the path in full
        and the debt DEAD_PID_DEBT. WHY names the case in the failure message."""
        self.assertEqual(len(self.printed), 1, "%s: the removal prints ONE line; it printed %d: %r" % (why, len(self.printed), self.printed))
        line = self.printed[0]
        self.assertTrue(line.startswith("merge: "), "%s: the line keeps the merge tool's `merge:` prefix: %r" % (why, line))
        self.assertIn(self.swept, line, "%s: the line names the removed path in full: %r" % (why, line))
        self.assertIn(DEAD_PID_DEBT, line, "%s: the line names the debt %s: %r" % (why, DEAD_PID_DEBT, line))

    def test_a_sweep_dead_folders_removes_a_dead_owners_folder_under_unsettled_refused_pids(self):
        """Owner question 20 pick a (00:30 CST Dec 1, 2026): on Windows, for sweep_dead_folders, an unopenable pid whose chain does not settle at the owner is no holder. A dead owner's folder whose only refused
        pids have unsettled chains goes. The control has no refused pid, and its folder goes too."""
        tool = self.shape("a")
        self.processes_in.return_value = ([], [])
        self.assertFalse(self.sweep_folder_kept(tool, "a-control", "ci-job-lint-%d-control" % WIN_OTHER_OWNER),
                         "positive control: with no refused pid, a dead owner's folder goes")
        self.processes_in.return_value = ([], list(WIN_REFUSED))
        self.assertFalse(self.sweep_folder_kept(tool, "a-held", "ci-job-lint-%d-held" % CLIMB_OWNER),
                         "sweep_dead_folders removes a dead owner's folder when every refused pid's chain is unsettled (owner question 20 pick a (00:30 CST Dec 1, 2026))")

    def test_b_sweep_dead_trees_drops_a_dead_lock_tree_when_the_only_refused_pid_is_foreign(self):
        """Owner question 20 pick a (00:30 CST Dec 1, 2026): on Windows, for sweep_dead_trees, an unopenable pid whose chain does not settle at the owner is no holder. A dead owner's locked merge tree whose only
        refused pids have unsettled chains is dropped. The control has no refused pid, and its tree is dropped too."""
        tool = self.shape("b")
        self.processes_in.return_value = ([], [])
        self.assertTrue(self.tree_dropped(tool, "b-control", WIN_OTHER_OWNER),
                        "positive control: with no refused pid, a dead owner's locked tree is dropped")
        self.processes_in.return_value = ([], list(WIN_REFUSED))
        self.assertTrue(self.tree_dropped(tool, "b-held", CLIMB_OWNER),
                        "sweep_dead_trees drops a dead owner's locked tree when every refused pid's chain is unsettled (owner question 20 pick a (00:30 CST Dec 1, 2026))")

    def test_c_ctfmon_shape_is_no_holder_for_both_cleaners(self):
        """Owner question 20 pick a (00:30 CST Dec 1, 2026): an own refused pid under a live parent whose own parent cannot be read (the ctfmon.exe shape) holds nothing for
        either cleaner on Windows. Both cleaners remove the dead owner's folder and tree."""
        tool = self.shape("c")
        with self.subTest(cleaner="sweep_dead_folders"):
            self.assertFalse(self.sweep_folder_kept(tool, "c-folder", "ci-job-lint-%d-ctfmon" % CLIMB_OWNER),
                             "sweep_dead_folders keeps a dead owner's folder under an own refused pid with an unsettled chain on Windows (owner question 20 pick a (00:30 CST Dec 1, 2026))")
        with self.subTest(cleaner="sweep_dead_trees"):
            self.assertTrue(self.tree_dropped(tool, "c-tree", CLIMB_OWNER),
                            "sweep_dead_trees keeps a dead owner's locked tree under an own refused pid with an unsettled chain on Windows (owner question 20 pick a (00:30 CST Dec 1, 2026))")

    # A refused child whose chain settles at the dead owner keeps the folder.
    def test_d_refused_child_settled_at_the_dead_owner_is_a_holder_for_both_cleaners(self):
        """On Windows a live refused child whose chain settles at the dead owner holds the owner's folder and tree, for
        both cleaners. _test_temp.held counts only settled chains on Windows, and this one settles, so it still holds that folder."""
        tool = self.shape("d")
        with self.subTest(cleaner="sweep_dead_folders"):
            self.assertTrue(self.sweep_folder_kept(tool, "d-folder", "ci-job-lint-%d-settled" % CLIMB_OWNER),
                            "sweep_dead_folders drops a dead owner's folder under a refused child settled at the owner, on Windows (owner question 20 pick a (00:30 CST Dec 1, 2026))")
        with self.subTest(cleaner="sweep_dead_trees"):
            self.assertFalse(self.tree_dropped(tool, "d-tree", CLIMB_OWNER),
                             "sweep_dead_trees drops a dead owner's locked tree under a refused child settled at the owner, on Windows (owner question 20 pick a (00:30 CST Dec 1, 2026))")
        self.processes_in.reset_mock()
        held = _test_temp.held(self.folder(CLIMB_OWNER))
        self.assertTrue(self.processes_in.called, "scope: the process reader never ran for the test-temp read, so the case proves nothing")
        self.assertTrue(held, "_test_temp.held still holds a refused child settled at the owner: PR 4120's narrow form is kept")

    def test_e_a_live_readable_process_inside_holds_for_both_cleaners(self):
        """A live readable process working in a dead owner's folder or tree holds it for both cleaners on Windows, whatever the refused reads say."""
        tool, _ = self.world(alive={CLIMB_HOLDER}, inside=[CLIMB_HOLDER])
        with self.subTest(cleaner="sweep_dead_folders"):
            self.assertTrue(self.sweep_folder_kept(tool, "e-folder", "ci-job-lint-%d-inside" % CLIMB_OWNER),
                            "sweep_dead_folders drops a dead owner's folder with a readable process working in it, on Windows")
        with self.subTest(cleaner="sweep_dead_trees"):
            self.assertFalse(self.tree_dropped(tool, "e-tree", CLIMB_OWNER),
                             "sweep_dead_trees drops a dead owner's locked tree with a readable process working in it, on Windows")

    def test_g_held_by_live_process_with_no_mode_keeps_the_unsettled_verdict_on_windows(self):
        """Owner question 20 pick a (00:30 CST Dec 1, 2026): held_by_live_process with no mode keeps today's verdict. On Windows an unsettled refused chain still holds."""
        tool = self.shape("a")
        self.assertTrue(self.held_no_mode(tool, CLIMB_OWNER),
                        "held_by_live_process with no mode drops a folder under an unsettled refused chain on Windows, where it holds today")

    def test_mutate_guard_folder_with_an_unsettled_refused_child_is_removed_on_windows(self):
        """Owner question 20 pick a (00:30 CST Dec 1, 2026): a dead owner's mutate_guard folder whose only pid inside is a refused child with an unsettled chain is removed by
        sweep_dead_folders on Windows."""
        tool = self.shape("mutate")
        self.assertFalse(self.sweep_folder_kept(tool, "mutate-folder", "mutate_guard_%d-%s" % (CLIMB_OWNER, "k3_x9w0z")),
                         "sweep_dead_folders keeps a dead owner's mutate_guard folder under a refused child with an unsettled chain, on Windows (owner question 20 pick a (00:30 CST Dec 1, 2026))")

    # One world per test: fake_climb reloads merge.py, and a second load under a patched os.name = "posix" cannot build a PosixPath on Windows.
    def test_off_windows_linux_a_is_kept_by_every_reader(self):
        self.off_windows_keeps("a", "linux")

    def test_off_windows_linux_b_is_kept_by_every_reader(self):
        self.off_windows_keeps("b", "linux")

    def test_off_windows_linux_c_is_kept_by_every_reader(self):
        self.off_windows_keeps("c", "linux")

    def test_off_windows_linux_d_is_kept_by_every_reader(self):
        self.off_windows_keeps("d", "linux")

    def test_off_windows_linux_mutate_guard_folder_is_kept(self):
        self.off_windows_mutate_kept("linux")

    def test_off_windows_darwin_a_is_kept_by_every_reader(self):
        self.off_windows_keeps("a", "darwin")

    def test_off_windows_darwin_b_is_kept_by_every_reader(self):
        self.off_windows_keeps("b", "darwin")

    def test_off_windows_darwin_c_is_kept_by_every_reader(self):
        self.off_windows_keeps("c", "darwin")

    def test_off_windows_darwin_d_is_kept_by_every_reader(self):
        self.off_windows_keeps("d", "darwin")

    def test_off_windows_darwin_mutate_guard_folder_is_kept(self):
        self.off_windows_mutate_kept("darwin")

    def off_windows_keeps(self, case, platform):
        """Owner question 20 pick a (00:30 CST Dec 1, 2026), off Windows: held_by_live_process with no mode, sweep_dead_folders and sweep_dead_trees keep shape CASE, as they do today."""
        tool = self.shape(case, os_name="posix", platform=platform)
        self.assertTrue(self.held_no_mode(tool, CLIMB_OWNER), "held_by_live_process with no mode drops a folder off Windows")
        self.assertTrue(self.sweep_folder_kept(tool, "%s-%s-folder" % (platform, case), "ci-job-lint-%d-%s" % (CLIMB_OWNER, case)),
                        "sweep_dead_folders drops a dead owner's folder off Windows")
        self.assertFalse(self.tree_dropped(tool, "%s-%s-tree" % (platform, case), CLIMB_OWNER),
                         "sweep_dead_trees drops a dead owner's locked tree off Windows")

    def off_windows_mutate_kept(self, platform):
        """Owner question 20 pick a (00:30 CST Dec 1, 2026), off Windows: sweep_dead_folders keeps a dead owner's mutate_guard folder under a refused child with an unsettled chain."""
        tool = self.shape("mutate", os_name="posix", platform=platform)
        self.assertTrue(self.sweep_folder_kept(tool, "%s-mutate-folder" % platform, "mutate_guard_%d-%s" % (CLIMB_OWNER, "k3_x9w0z")),
                        "sweep_dead_folders drops a dead owner's mutate_guard folder off Windows")

    def test_off_windows_the_test_temp_verdict_is_unchanged(self):
        """Off Windows the test-temp caller reads as before: an unsettled refused chain still holds, and a readable chain that reaches init
        without the owner holds nothing."""
        tool, parents = self.world(alive={CLIMB_HOLDER}, unreadable=[CLIMB_HOLDER], os_name="posix", platform="linux")
        folder = self.folder(CLIMB_OWNER)
        parents[CLIMB_HOLDER] = CLIMB_ENDED  # dead, and its own parent cannot be read: unsettled
        held = _test_temp.held(folder)
        self.assertIn(CLIMB_ENDED, self.asked, "scope: the climb never reached the ended parent, so the case proves nothing")
        self.assertTrue(held, "off Windows an unsettled refused chain still holds the folder, as the test-temp caller read it before")
        self.asked.clear()
        parents[CLIMB_HOLDER] = CLIMB_INIT  # a readable chain that reaches init without the owner
        held = _test_temp.held(folder)
        self.assertIn(CLIMB_HOLDER, self.asked, "scope: the climb never read the holder's chain, so the case proves nothing")
        self.assertFalse(held, "off Windows a readable chain that reaches init without the owner holds nothing")

    def test_test_temp_fifty_unsettled_refused_chains_walk_the_process_table_once(self):
        """Fifty refused pids, each under a 3-deep chain that ends at an exited parent, cost one walk of the process table in one held()
        call. The parent climb reads one pid-to-parent table per call; a walk per climb step puts the count far above one."""
        self.world(alive=set(BULK_REFUSED), unreadable=BULK_REFUSED, table=chain_rows(BULK_REFUSED))
        held = _test_temp.held(self.folder(CLIMB_OWNER))
        walks = self.walks.call_count
        self.assertTrue(self.processes_in.called, "scope: the process reader never ran, so the case proves nothing")
        self.assertGreaterEqual(walks, 1, "scope: the fake process table was never walked, so the case proves nothing")
        self.assertFalse(held, "fifty refused pids whose chains end unsettled at exited parents hold no folder for the test-temp sweep")
        self.assertLessEqual(walks, 1, "one held() call walked the process table %d times; the parent climb needs one walk, not one per step" % walks)

    def test_test_temp_refused_child_of_the_owner_holds_from_the_table(self):
        """Green control for the walk bound: a refused child of the folder's owner holds the folder, read from the fake process table."""
        self.world(alive={CLIMB_HOLDER}, unreadable=[CLIMB_HOLDER], table=[(CLIMB_HOLDER, CLIMB_OWNER)])
        held = _test_temp.held(self.folder(CLIMB_OWNER))
        self.assertGreaterEqual(self.walks.call_count, 1, "scope: the fake process table was never walked, so the case proves nothing")
        self.assertTrue(held, "positive control: a refused child of the folder's owner holds the folder, read from the process table")

    def test_test_temp_empty_process_table_holds_nothing_with_one_walk(self):
        """Empty state: a refused pid that no table row names has an unsettled chain, so it holds nothing, and the table is read once."""
        self.world(alive={CLIMB_HOLDER}, unreadable=[CLIMB_HOLDER], table=[])
        held = _test_temp.held(self.folder(CLIMB_OWNER))
        walks = self.walks.call_count
        self.assertGreaterEqual(walks, 1, "scope: the fake process table was never walked, so the case proves nothing")
        self.assertFalse(held, "a refused pid that no process-table row names holds no folder for the test-temp sweep")
        self.assertLessEqual(walks, 1, "one held() call walked the empty process table %d times; the parent climb needs one walk" % walks)

    # The printed line. A folder or tree that stays after its removal, on the doubt of an unsettled refused pid, prints one line naming
    # the path and the debt. A full removal prints no line: no path is left for the debt to name. Printed output only.
    def test_unsettled_pid_folder_left_behind_prints_one_debt_line(self):
        """On Windows a dead owner's folder whose only doubt is one refused pid with an unsettled chain stays after the removal, as a live
        process's working folder does. sweep_dead_folders prints ONE line naming the path and the debt."""
        tool = self.shape("c")
        rmtree = self.leave_folders(tool)
        self.assertTrue(self.sweep_folder_kept(tool, "left-c-folder", "ci-job-lint-%d-left" % CLIMB_OWNER),
                        "the folder stays, as the fake removal leaves it")
        self.assertIn(mock.call(self.swept, ignore_errors=True), rmtree.call_args_list,
                      "scope: sweep_dead_folders never tried the removal of the folder, so the case proves nothing")
        self.assert_debt_line("one refused pid, unsettled chain, folder left behind")

    def test_unsettled_pid_folder_left_behind_under_300_refused_pids_prints_one_debt_line(self):
        """Full-size state: 300 refused pids, each chain unsettled. The folder stays after the removal, and the sweep prints ONE line for it, not one per pid."""
        tool = self.shape("a")
        rmtree = self.leave_folders(tool)
        self.assertTrue(self.sweep_folder_kept(tool, "left-a-folder", "ci-job-lint-%d-left" % CLIMB_OWNER),
                        "the folder stays, as the fake removal leaves it")
        self.assertIn(mock.call(self.swept, ignore_errors=True), rmtree.call_args_list,
                      "scope: sweep_dead_folders never tried the removal of the folder, so the case proves nothing")
        self.assert_debt_line("300 refused pids, unsettled chains, folder left behind")

    def test_unsettled_pid_tree_left_behind_refusal_names_the_debt(self):
        """On Windows drop_worktree's refusal for a dead owner's locked tree whose only doubt is one refused pid with an unsettled chain names
        the debt. The fake removal leaves the tree's folder, so that refusal is the one line the sweep prints."""
        tool = self.shape("c")
        rmtree = self.leave_folders(tool)
        self.assertFalse(self.tree_dropped(tool, "left-c-tree", CLIMB_OWNER, real_drop=True),
                         "the tree's folder stays, as the fake removal leaves it")
        self.assertIn(mock.call(self.swept, ignore_errors=True), rmtree.call_args_list,
                      "scope: drop_worktree never tried the removal of the tree's folder, so the case proves nothing")
        self.assert_debt_line("one refused pid, unsettled chain, tree left behind")
        self.assertIn("merge: could not remove the worktree", self.printed[0],
                      "the one line is drop_worktree's refusal, which carries the debt: %r" % self.printed[0])

    def test_unsettled_pid_tree_left_behind_under_300_refused_pids_refusal_names_the_debt(self):
        """Full-size state: 300 refused pids, each chain unsettled. The tree's folder stays, and the one line the sweep prints is drop_worktree's
        refusal, carrying the debt, not one line per pid."""
        tool = self.shape("a")
        rmtree = self.leave_folders(tool)
        self.assertFalse(self.tree_dropped(tool, "left-a-tree", CLIMB_OWNER, real_drop=True),
                         "the tree's folder stays, as the fake removal leaves it")
        self.assertIn(mock.call(self.swept, ignore_errors=True), rmtree.call_args_list,
                      "scope: drop_worktree never tried the removal of the tree's folder, so the case proves nothing")
        self.assert_debt_line("300 refused pids, unsettled chains, tree left behind")
        self.assertIn("merge: could not remove the worktree", self.printed[0],
                      "the one line is drop_worktree's refusal, which carries the debt: %r" % self.printed[0])

    def test_folder_left_behind_with_no_refused_pid_prints_no_debt_line(self):
        """On Windows a dead owner's folder that stays after the removal, with no refused pid, prints no line naming the debt. The tree that stays
        gets drop_worktree's plain refusal: one line, its text unchanged, and no debt."""
        tool, _ = self.world(alive=set())
        rmtree = self.leave_folders(tool)
        self.assertTrue(self.sweep_folder_kept(tool, "left-none-folder", "ci-job-lint-%d-left-none" % CLIMB_OWNER),
                        "the folder stays, as the fake removal leaves it")
        self.assertIn(mock.call(self.swept, ignore_errors=True), rmtree.call_args_list,
                      "scope: sweep_dead_folders never tried the removal of the folder, so the case proves nothing")
        self.assertEqual(self.debt_lines(), [], "a folder that stays with no refused pid prints no line naming the debt")
        self.assertFalse(self.tree_dropped(tool, "left-none-tree", CLIMB_OWNER, real_drop=True),
                         "the tree's folder stays, as the fake removal leaves it")
        self.assertIn(mock.call(self.swept, ignore_errors=True), rmtree.call_args_list,
                      "scope: drop_worktree never tried the removal of the tree's folder, so the case proves nothing")
        self.assertEqual(len(self.printed), 1, "drop_worktree's plain refusal is the one line; it printed %r" % (self.printed,))
        self.assertTrue(self.printed[0].startswith("merge: could not remove the worktree "),
                        "the plain refusal keeps its text: %r" % self.printed[0])
        self.assertEqual(self.debt_lines(), [], "a plain refusal with no refused pid prints no line naming the debt")

    def test_unsettled_pid_folder_full_removal_under_one_refused_pid_prints_no_debt_line(self):
        """On Windows sweep_dead_folders removes a dead owner's folder whose only doubt is one refused pid with an unsettled chain, and no line names the debt."""
        tool = self.shape("c")
        self.assertFalse(self.sweep_folder_kept(tool, "line-c-folder", "ci-job-lint-%d-line" % CLIMB_OWNER),
                         "scope: sweep_dead_folders kept a dead owner's folder under an unsettled refused pid on Windows, so the full removal this case needs never happened")
        self.assertEqual(self.debt_lines(), [], "a full removal prints no line naming the debt, with one refused pid")

    def test_unsettled_pid_folder_full_removal_under_300_refused_pids_prints_no_debt_line(self):
        """Full-size state: 300 refused pids, each chain unsettled. The folder goes, and no line names the debt."""
        tool = self.shape("a")
        self.assertFalse(self.sweep_folder_kept(tool, "line-a-folder", "ci-job-lint-%d-line" % CLIMB_OWNER),
                         "scope: sweep_dead_folders kept a dead owner's folder under 300 unsettled refused pids on Windows, so the full removal this case needs never happened")
        self.assertEqual(self.debt_lines(), [], "a full removal prints no line naming the debt, with 300 refused pids")

    def test_unsettled_pid_tree_full_drop_under_one_refused_pid_prints_no_debt_line(self):
        """On Windows sweep_dead_trees drops a dead owner's locked tree whose only doubt is one refused pid with an unsettled chain, and no line names
        the debt. The real drop_worktree runs, so a line it prints counts too."""
        tool = self.shape("c")
        self.assertTrue(self.tree_dropped(tool, "line-c-tree", CLIMB_OWNER, real_drop=True),
                        "scope: sweep_dead_trees kept a dead owner's locked tree under an unsettled refused pid on Windows, so the full drop this case needs never happened")
        self.assertEqual(self.debt_lines(), [], "a full drop prints no line naming the debt, with one refused pid")

    def test_unsettled_pid_tree_full_drop_under_300_refused_pids_prints_no_debt_line(self):
        """Full-size state: 300 refused pids, each chain unsettled. The tree goes, and no line names the debt."""
        tool = self.shape("a")
        self.assertTrue(self.tree_dropped(tool, "line-a-tree", CLIMB_OWNER, real_drop=True),
                        "scope: sweep_dead_trees kept a dead owner's locked tree under 300 unsettled refused pids on Windows, so the full drop this case needs never happened")
        self.assertEqual(self.debt_lines(), [], "a full drop prints no line naming the debt, with 300 refused pids")

    def test_removal_with_no_refused_pid_prints_no_debt_line(self):
        """Empty state: on Windows a dead owner's folder and locked tree with no refused pid go, and no printed line names the debt."""
        tool, _ = self.world(alive=set())
        with self.subTest(cleaner="sweep_dead_folders"):
            self.assertFalse(self.sweep_folder_kept(tool, "none-folder", "ci-job-lint-%d-none" % CLIMB_OWNER),
                             "scope: sweep_dead_folders kept a dead owner's folder with no refused pid, so the removal this case needs never happened")
            self.assertEqual(self.debt_lines(), [], "a removal with no refused pid prints no line naming the debt")
        with self.subTest(cleaner="sweep_dead_trees"):
            self.assertTrue(self.tree_dropped(tool, "none-tree", CLIMB_OWNER, real_drop=True),
                            "scope: sweep_dead_trees kept a dead owner's locked tree with no refused pid, so the drop this case needs never happened")
            self.assertEqual(self.debt_lines(), [], "a drop with no refused pid prints no line naming the debt")

    def test_refused_pid_settled_at_the_owner_keeps_the_item_and_prints_no_debt_line(self):
        """On Windows a refused child whose chain settles at the dead owner keeps the folder and the tree, so nothing is removed and no line names the debt."""
        tool = self.shape("d")
        with self.subTest(cleaner="sweep_dead_folders"):
            self.assertTrue(self.sweep_folder_kept(tool, "settled-folder", "ci-job-lint-%d-settled" % CLIMB_OWNER),
                            "scope: sweep_dead_folders removed a dead owner's folder under a refused child settled at the owner, so the case proves nothing about the line")
            self.assertEqual(self.debt_lines(), [], "a kept folder prints no line naming the debt")
        with self.subTest(cleaner="sweep_dead_trees"):
            self.assertFalse(self.tree_dropped(tool, "settled-tree", CLIMB_OWNER, real_drop=True),
                             "scope: sweep_dead_trees dropped a dead owner's locked tree under a refused child settled at the owner, so the case proves nothing about the line")
            self.assertEqual(self.debt_lines(), [], "a kept tree prints no line naming the debt")

    def test_off_windows_linux_prints_no_debt_line(self):
        self.off_windows_prints_no_debt_line("linux")

    def test_off_windows_darwin_prints_no_debt_line(self):
        self.off_windows_prints_no_debt_line("darwin")

    def off_windows_prints_no_debt_line(self, platform):
        """Off Windows the settled-only read is off: an unsettled refused pid still holds, as today, so the folder and tree stay and print no line.
        With no refused pid the folder and tree go, and print no line. A folder and a tree that a fake removal leaves stay, and print no debt
        line either. One world per test, so the later halves reuse the first world."""
        tool = self.shape("c", os_name="posix", platform=platform)
        self.assertTrue(self.sweep_folder_kept(tool, "%s-c-folder" % platform, "ci-job-lint-%d-c" % CLIMB_OWNER),
                        "off Windows an unsettled refused pid holds a dead owner's folder, as it does today")
        self.assertEqual(self.debt_lines(), [], "off Windows a kept folder prints no line naming the debt")
        self.assertFalse(self.tree_dropped(tool, "%s-c-tree" % platform, CLIMB_OWNER, real_drop=True),
                         "off Windows an unsettled refused pid holds a dead owner's locked tree, as it does today")
        self.assertEqual(self.debt_lines(), [], "off Windows a kept tree prints no line naming the debt")
        self.processes_in.return_value = ([], [])
        self.assertFalse(self.sweep_folder_kept(tool, "%s-none-folder" % platform, "ci-job-lint-%d-none" % CLIMB_OWNER),
                         "off Windows a dead owner's folder with no refused pid goes, as it does today")
        self.assertEqual(self.debt_lines(), [], "off Windows a removed folder prints no line naming the debt")
        self.assertTrue(self.tree_dropped(tool, "%s-none-tree" % platform, CLIMB_OWNER, real_drop=True),
                        "off Windows a dead owner's locked tree with no refused pid is dropped, as it does today")
        self.assertEqual(self.debt_lines(), [], "off Windows a dropped tree prints no line naming the debt")
        rmtree = self.leave_folders(tool)
        self.assertTrue(self.sweep_folder_kept(tool, "%s-left-folder" % platform, "ci-job-lint-%d-left" % CLIMB_OWNER),
                        "off Windows a folder that a fake removal leaves stays, as it does today")
        self.assertIn(mock.call(self.swept, ignore_errors=True), rmtree.call_args_list,
                      "scope: sweep_dead_folders never tried the removal of the folder, so the case proves nothing")
        self.assertEqual(self.debt_lines(), [], "off Windows a folder left behind with no doubt prints no line naming the debt")
        self.assertFalse(self.tree_dropped(tool, "%s-left-tree" % platform, CLIMB_OWNER, real_drop=True),
                         "off Windows a tree that a fake removal leaves stays, as it does today")
        self.assertIn(mock.call(self.swept, ignore_errors=True), rmtree.call_args_list,
                      "scope: drop_worktree never tried the removal of the tree's folder, so the case proves nothing")
        self.assertEqual(self.debt_lines(), [], "off Windows a tree left behind with no doubt prints no line naming the debt")

    def test_the_debt_the_line_names_has_a_record(self):
        """The id the line prints must name a debt record, or the printed id points to nothing."""
        record = os.path.join(HERE, "..", "docs", "debts", DEAD_PID_DEBT + ".md")
        self.assertTrue(os.path.isfile(record), "the debt %s, which the printed line names, has no record file under docs/debts" % DEAD_PID_DEBT)


class FindCopiesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=RUN_FOLDER)
        self.parent = os.path.join(self.tmp.name, "parent")
        self.child = os.path.join(self.tmp.name, "child")
        make_parent(self.parent)
        os.makedirs(self.child)

    def tearDown(self):
        self.tmp.cleanup()

    def findings(self, *extra):
        proc = run(self.parent, self.child, "--json", *extra)
        self.assertIn(proc.returncode, (0, 1), proc.stderr)
        return proc.returncode, json.loads(proc.stdout)

    def test_clean_child_is_quiet(self):
        write(self.child, "src/app.ts", "".join(f"export const own{i} = {i};\n" for i in range(20)))
        write(self.child, "LICENSE", "MIT License\n" * 30)
        proc = run(self.parent, self.child)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("no copies", proc.stdout)

    def test_drifted_skill_copy(self):
        # q_max shape: the copy lags the parent, with edits and a missing file.
        base = ".claude/skills/plain-english-map"
        write(self.child, f"{base}/SKILL.md", SKILL_MD.format(name="plain-english-map") + "A local edit.\n")
        write(self.child, f"{base}/scripts/map-check.mjs", HELPER)
        code, out = self.findings()
        self.assertEqual(code, 1)
        skills = [f for f in out["skills"] if f["skill"] == "plain-english-map"]
        self.assertEqual(len(skills), 1, out)
        s = skills[0]
        self.assertEqual(s["child_path"], base)
        self.assertEqual(s["state"], "drifted")
        self.assertEqual(s["differ"], ["SKILL.md"])
        self.assertEqual(s["only_in_parent"], ["scripts/map-upgrade.mjs"])
        # Files inside a reported skill copy are not reported again as file copies.
        self.assertEqual([f for f in out["files"] if f["child"].startswith(base)], [])

    def test_identical_skill_copy_is_still_a_copy(self):
        base = ".claude/skills/impeccable"
        write(self.child, f"{base}/SKILL.md", SKILL_MD.format(name="impeccable"))
        write(self.child, f"{base}/scripts/run.mjs", HELPER)
        write(self.child, f"{base}/reference/document.md", "".join(f"Rule {i} of the reference.\n" for i in range(12)))
        code, out = self.findings()
        self.assertEqual(code, 1)
        self.assertEqual([(s["skill"], s["state"]) for s in out["skills"]], [("impeccable", "same")])

    def test_three_impeccable_copies_that_differ(self):
        # ios-adblock, joyous and degen each hold a copy that differs from the parent and from
        # the others. Each child is its own run, so each run reports its own copy.
        edits = {
            "ios-adblock": ("SKILL.md", "Edited for ios-adblock.\n"),
            "joyous": ("scripts/run.mjs", "// joyous edit\n"),
            "degen": ("reference/document.md", "Degen's own rule.\n"),
        }
        for repo, (rel, extra) in edits.items():
            child = os.path.join(self.tmp.name, repo)
            base = os.path.join(child, ".claude/skills/impeccable")
            write(base, "SKILL.md", SKILL_MD.format(name="impeccable"))
            write(base, "scripts/run.mjs", HELPER)
            write(base, "reference/document.md", "".join(f"Rule {i} of the reference.\n" for i in range(12)))
            with open(os.path.join(base, rel), "a", encoding="utf-8") as f:
                f.write(extra)
            proc = run(self.parent, child, "--json")
            self.assertEqual(proc.returncode, 1, repo + proc.stderr)
            out = json.loads(proc.stdout)
            self.assertEqual(len(out["skills"]), 1, repo)
            self.assertEqual(out["skills"][0]["state"], "drifted", repo)
            self.assertEqual(out["skills"][0]["differ"], [rel], repo)

    def test_skill_found_by_frontmatter_name_under_another_folder(self):
        write(self.child, "tools/map-skill/SKILL.md", SKILL_MD.format(name="plain-english-map"))
        code, out = self.findings()
        self.assertEqual(code, 1)
        self.assertEqual([(s["skill"], s["child_path"]) for s in out["skills"]],
                         [("plain-english-map", "tools/map-skill")])

    def test_verbatim_test_copy_with_header(self):
        # q_max shape: the parent test, with a provenance header added on top.
        header = "// Copied verbatim from claude-settings, testing/skip-locally-fail-in-ci.test.mjs.\n// Import path adapted.\n"
        write(self.child, "harness/tests/skip-locally-fail-in-ci.test.mjs", header + TEST)
        code, out = self.findings()
        self.assertEqual(code, 1)
        self.assertEqual(len(out["files"]), 1, out)
        f = out["files"][0]
        self.assertEqual(f["parent"], "testing/skip-locally-fail-in-ci.test.mjs")
        self.assertEqual(f["child"], "harness/tests/skip-locally-fail-in-ci.test.mjs")
        self.assertEqual(f["kind"], "near-equal")
        self.assertGreaterEqual(f["score"], 0.8)

    def test_the_helper_that_is_meant_to_be_copied_is_no_copy(self):
        # skill ci-hygiene tells a child to copy this file, so a child that does is right.
        write(self.parent, "testing/skip-locally-fail-in-ci.mjs", Z_TEXT)
        for case, rel, text in (
                ("byte-equal at its own path", "testing/skip-locally-fail-in-ci.mjs", Z_TEXT),
                ("byte-equal elsewhere", "test/helpers/skip-locally-fail-in-ci.mjs", Z_TEXT),
                ("with a header that says so", "testing/skip-locally-fail-in-ci.mjs",
                 "// Copied from claude-settings.\n" + Z_TEXT)):
            with self.subTest(case=case):
                write(self.child, rel, text)
                write(self.child, CONTROL, TEST)  # control: a copy of another parent file is still reported
                try:
                    code, out = self.findings()
                    self.assertEqual((code, [f["child"] for f in out["files"]]), (1, [CONTROL]), out)
                finally:
                    os.remove(os.path.join(self.child, rel))

    def test_a_file_that_says_it_is_copied_from_claude_settings_is_a_copy_when_it_drifted(self):
        # q_max's `.claude/hooks/reference-transaction`: the header on line 2, the body far from the parent's.
        source = "githooks/main-ref/reference-transaction"
        write(self.parent, source, "#!/usr/bin/env bash\n" + Z_TEXT)
        drifted = "".join("own_line_%d() { echo drifted-%d; }\n" % (i, i) for i in range(20))
        rel = ".claude/hooks/reference-transaction"
        for case, header in (
                ("vendored", "# Vendored from claude-settings (the owner's settings repo), path\n# %s.\n" % source),
                ("copied", "# Copied from claude-settings, %s.\n" % source)):
            with self.subTest(case=case):
                write(self.child, rel, "#!/usr/bin/env bash\n" + header + drifted)
                code, out = self.findings()
                self.assertEqual((code, [f["child"] for f in out["files"]]), (1, [rel]), out)

    def test_a_file_that_only_names_claude_settings_is_no_copy(self):
        own = "".join("own_line_%d() { echo ours-%d; }\n" % (i, i) for i in range(20))
        for case, text in (
                ("a mention", "# Reads its rules from claude-settings.\n" + own),
                ("copied from elsewhere", "# Copied from the vendor's repo.\n" + own),
                ("no longer copied", "# No longer copied from claude-settings.\n" + own),
                ("only the idea", "# The idea is copied from claude-settings; the code is ours.\n" + own),
                ("the words past line ten", "".join("# note %d\n" % i for i in range(10))
                 + "# Vendored from claude-settings.\n" + own)):
            with self.subTest(case=case):
                write(self.child, "tools/run.sh", text)
                code, out = self.findings()
                self.assertEqual((code, out["files"]), (0, []), out)

    def test_byte_equal_file_under_another_name(self):
        write(self.child, "vendor/whatever.mjs", TEST)
        code, out = self.findings()
        self.assertEqual(code, 1)
        self.assertEqual([(f["parent"], f["kind"]) for f in out["files"]],
                         [("testing/skip-locally-fail-in-ci.test.mjs", "byte-equal")])

    def test_scanner_traps_compare_as_plain_text(self):
        write(self.child, "src/traps.mjs", TRAPS)
        code, out = self.findings()
        self.assertEqual(code, 1)
        self.assertEqual([(f["parent"], f["kind"]) for f in out["files"]], [("lint/traps.mjs", "byte-equal")])

    def test_large_file_that_quotes_a_parent_file_is_not_a_copy(self):
        write(self.child, "src/big.mjs", TEST + "".join(f"const mine{i} = 'own line {i}';\n" for i in range(60)))
        code, out = self.findings()
        self.assertEqual(code, 0, out)

    def test_scanner_traps_near_equal(self):
        write(self.child, "src/traps.mjs", "// local header\n" + TRAPS)
        code, out = self.findings()
        self.assertEqual([(f["parent"], f["kind"]) for f in out["files"]], [("lint/traps.mjs", "near-equal")])

    def test_shared_boilerplate_is_not_a_copy(self):
        # A file that shares a few common lines with a parent file is not a copy.
        write(self.child, "src/other.mjs", HELPER[:200] + "".join(f"const mine{i} = {i};\n" for i in range(40)))
        code, out = self.findings()
        self.assertEqual(code, 0, out)

    def test_parent_example_is_meant_to_be_copied(self):
        write(self.child, ".github/stamp.json", HELPER.replace("helper1(", "local1("))
        code, out = self.findings()
        self.assertEqual([f["parent"] for f in out["files"]],
                         ["skills/impeccable/scripts/run.mjs"])

    def test_missing_child_is_unknown(self):
        proc = run(self.parent, os.path.join(self.tmp.name, "nowhere"))
        self.assertEqual(proc.returncode, 2)
        self.assertIn("unknown", proc.stdout + proc.stderr)

    def test_a_child_holding_the_export_manifest_reads_the_same_as_one_without_it(self):
        # A parent that is an exported copy holds the manifest too, as the default parent does when the checker runs from a copy.
        manifest = "".join(f"lint/check_{i}.py\n" for i in range(20))
        self.assertGreaterEqual(len(manifest.encode()), module_under_test().MIN_BYTES,
                                "fixture: the manifest is under MIN_BYTES, so the checker skips it as boilerplate")
        write(self.parent, tree_export.MANIFEST, manifest)
        before = self.findings()
        write(self.child, tree_export.MANIFEST, manifest)
        after = self.findings()
        self.assertEqual(after, before, "a child that holds the export manifest reads other than one without it: the manifest is reported")

    def own_template_run(self, text, *extra):
        # Scope first (P7): the fixture clears the floors, and the control shows the scan reached the child.
        mod = module_under_test()
        self.assertGreaterEqual(len(PR_TEMPLATE.encode()), mod.MIN_BYTES, "fixture: the PR template is under MIN_BYTES")
        self.assertGreaterEqual(len(mod.significant_lines(PR_TEMPLATE.encode())), mod.MIN_LINES,
                                "fixture: the PR template is under MIN_LINES")
        write(self.child, OWN_TEMPLATE, text)
        write(self.child, CONTROL, TEST)
        return run(self.parent, self.child, *extra)

    def assert_own_template_not_reported(self, text, mode):
        if mode == "json":
            proc = self.own_template_run(text, "--json")
            self.assertIn(proc.returncode, (0, 1), proc.stderr)
            reported = [f["child"] for f in json.loads(proc.stdout)["files"]]
            self.assertIn(CONTROL, reported, "control: the run did not report the other copy")
            self.assertNotIn(OWN_TEMPLATE, reported, "the child's own PR template is reported as a copy")
        else:
            proc = self.own_template_run(text)
            self.assertIn(proc.returncode, (0, 1), proc.stderr)
            self.assertTrue(text_reports(proc.stdout, CONTROL), "control: the run did not report the other copy")
            self.assertFalse(text_reports(proc.stdout, OWN_TEMPLATE), "the child's own PR template is reported as a copy")

    def test_own_pr_template_copy_is_not_reported(self):
        for mode in ("json", "text"):
            with self.subTest(mode=mode):
                self.assert_own_template_not_reported(PR_TEMPLATE, mode)

    def near_variants(self):
        edited = PR_TEMPLATE.replace("Check 0: name", "Check 0: this repo names", 1)
        self.assertNotEqual(edited, PR_TEMPLATE, "fixture: the one-line edit did not change the template")
        return {
            "header added": "<!-- added in this repo -->\n" + PR_TEMPLATE,
            "one line edited": edited,
        }

    def test_own_pr_template_near_copy_is_not_reported(self):
        for label, text in self.near_variants().items():
            for mode in ("json", "text"):
                with self.subTest(variant=label, mode=mode):
                    self.assert_own_template_not_reported(text, mode)

    def test_pr_template_copy_elsewhere_is_still_reported(self):
        write(self.child, "docs/pr.md", PR_TEMPLATE)
        code, out = self.findings()
        self.assertEqual([(f["child"], f["parent"], f["kind"]) for f in out["files"]],
                         [("docs/pr.md", OWN_TEMPLATE, "byte-equal")],
                         "a copy of the parent's PR template outside .github/ is not reported")

    def test_near_pr_template_copy_elsewhere_is_still_reported(self):
        write(self.child, "docs/pr-draft.md", "<!-- draft header -->\n" + PR_TEMPLATE)
        code, out = self.findings()
        self.assertEqual([(f["child"], f["parent"], f["kind"]) for f in out["files"]],
                         [("docs/pr-draft.md", OWN_TEMPLATE, "near-equal")],
                         "a near copy of the parent's PR template outside .github/ is not reported")

    def test_other_parent_copy_at_pr_template_path_is_still_reported(self):
        write(self.child, OWN_TEMPLATE, TEST)
        code, out = self.findings()
        self.assertEqual([(f["child"], f["parent"], f["kind"]) for f in out["files"]],
                         [(OWN_TEMPLATE, "testing/skip-locally-fail-in-ci.test.mjs", "byte-equal")],
                         "a copy of another parent file at the PR template path is not reported")

    def test_empty_own_pr_template_is_quiet(self):
        write(self.child, OWN_TEMPLATE, "")
        code, out = self.findings()
        self.assertEqual((code, out["files"]), (0, []), "an empty child PR template is reported")

    def assert_template_holds_parent_file(self, text):
        # Scope first (P7): the fixtures clear the floors and sit inside the growth bound, so a miss is the subject's.
        mod = module_under_test()
        tlines, zlines = mod.significant_lines(PR_TEMPLATE.encode()), mod.significant_lines(Z_TEXT.encode())
        clines = mod.significant_lines(text.encode())
        self.assertGreaterEqual(len(Z_TEXT.encode()), mod.MIN_BYTES, "fixture: the parent file is under MIN_BYTES")
        self.assertGreaterEqual(len(zlines), mod.MIN_LINES, "fixture: the parent file is under MIN_LINES")
        self.assertFalse(tlines & zlines, "fixture: the parent file shares a line with the template")
        self.assertTrue(tlines <= clines, "fixture: the child does not hold the whole template")
        self.assertGreaterEqual(len(zlines & clines) / len(zlines), 0.8,
                                "fixture: the child holds too little of the parent file")
        self.assertLessEqual(len(clines), mod.CHILD_GROWTH * min(len(tlines), len(zlines)),
                             "fixture: the child is over the growth bound for one of the two")
        write(self.parent, "testing/z.mjs", Z_TEXT)
        write(self.child, OWN_TEMPLATE, text)
        write(self.child, CONTROL, TEST)
        with self.subTest(mode="json"):
            proc = run(self.parent, self.child, "--json")
            self.assertIn(proc.returncode, (0, 1), proc.stderr)
            pairs = [(f["child"], f["parent"], f["kind"]) for f in json.loads(proc.stdout)["files"]]
            self.assertIn((CONTROL, "testing/skip-locally-fail-in-ci.test.mjs", "byte-equal"), pairs,
                          "control: the run did not report the other copy")
            self.assertIn((OWN_TEMPLATE, "testing/z.mjs", "near-equal"), pairs,
                          "the child's PR template holding a copy of testing/z.mjs is not reported as that copy")
        with self.subTest(mode="text"):
            proc = run(self.parent, self.child)
            self.assertIn(proc.returncode, (0, 1), proc.stderr)
            self.assertTrue(text_reports(proc.stdout, CONTROL), "control: the run did not report the other copy")
            lines = proc.stdout.splitlines()
            self.assertTrue(any(line.startswith(f"file {OWN_TEMPLATE} copies testing/z.mjs (near-equal, ")
                                for line in lines),
                            "the child's PR template holding a copy of testing/z.mjs is not reported as that copy")

    def test_own_pr_template_holding_a_parent_file_is_reported(self):
        # The template and the parent file tie at 1.0, and the ranking picks the template, so the old code excuses the file.
        self.assert_template_holds_parent_file(PR_TEMPLATE + Z_TEXT)

    def test_own_pr_template_holding_a_near_copy_of_a_parent_file_is_reported(self):
        self.assertNotEqual(Z_EDITED, Z_TEXT, "fixture: the one-line edit did not change the parent file")
        self.assert_template_holds_parent_file(PR_TEMPLATE + Z_EDITED)

    def test_own_pr_template_twin_in_parent_is_not_reported(self):
        # The parent keeps the same template at a second path. The child's own copy matches its own path.
        write(self.parent, ".claude/pull_request_template.md", PR_TEMPLATE)
        self.assertTrue(os.path.isfile(os.path.join(self.parent, ".claude", "pull_request_template.md")),
                        "fixture: the parent has no twin template")
        variants = {"copy": PR_TEMPLATE, **self.near_variants()}
        for label, text in variants.items():
            for mode in ("json", "text"):
                with self.subTest(variant=label, mode=mode):
                    self.assert_own_template_not_reported(text, mode)

    def assert_twin_would_be_reported(self, text):
        # Scope first (P7): the twin is a near copy of this child text, so the scan would report it without the rule.
        mod = module_under_test()
        tlines, clines = mod.significant_lines(DRIFTED_TWIN.encode()), mod.significant_lines(text.encode())
        self.assertGreaterEqual(len(DRIFTED_TWIN.encode()), mod.MIN_BYTES, "fixture: the twin is under MIN_BYTES")
        self.assertGreaterEqual(len(tlines), mod.MIN_LINES, "fixture: the twin is under MIN_LINES")
        self.assertLessEqual(len(clines), mod.CHILD_GROWTH * len(tlines),
                             "fixture: the child is over the growth bound for the twin")
        self.assertGreaterEqual(len(tlines & clines) / len(tlines), 0.8,
                                "fixture: the child holds too little of the twin")

    def test_own_pr_template_near_copy_is_not_reported_against_drifted_twin(self):
        # The parent keeps the template at a second path, drifted on line 3. The child keeps its own
        # template, so the drifted twin does not make that template a copy.
        write(self.parent, TWIN, DRIFTED_TWIN)
        for label, text in self.near_variants().items():
            self.assert_twin_would_be_reported(text)
            for mode in ("json", "text"):
                with self.subTest(variant=label, mode=mode):
                    self.assert_own_template_not_reported(text, mode)

    def test_own_pr_template_holding_a_whole_parent_file_beside_drifted_twin_is_reported(self):
        # The control for the drifted twin: the same parent, and a child template that holds the whole
        # template and a 100-line parent file. The rule excuses the template, never that parent file.
        mod = module_under_test()
        write(self.parent, TWIN, DRIFTED_TWIN)
        write(self.parent, LONG, LONG_TEXT)
        llines = mod.significant_lines(LONG_TEXT.encode())
        clines = mod.significant_lines((PR_TEMPLATE + LONG_TEXT).encode())
        self.assertGreaterEqual(len(LONG_TEXT.encode()), mod.MIN_BYTES, "fixture: the parent file is under MIN_BYTES")
        self.assertEqual(len(llines), 100, "fixture: the parent file is not 100 significant lines")
        self.assertFalse(llines & mod.significant_lines(PR_TEMPLATE.encode()),
                         "fixture: the parent file shares a line with the template")
        self.assertTrue(llines <= clines, "fixture: the child does not hold the whole parent file")
        self.assertLessEqual(len(clines), mod.CHILD_GROWTH * len(llines),
                             "fixture: the child is over the growth bound for the parent file")
        write(self.child, OWN_TEMPLATE, PR_TEMPLATE + LONG_TEXT)
        write(self.child, CONTROL, TEST)
        with self.subTest(mode="json"):
            proc = run(self.parent, self.child, "--json")
            self.assertIn(proc.returncode, (0, 1), proc.stderr)
            pairs = [(f["child"], f["parent"], f["kind"]) for f in json.loads(proc.stdout)["files"]]
            self.assertIn((CONTROL, "testing/skip-locally-fail-in-ci.test.mjs", "byte-equal"), pairs,
                          "control: the run did not report the other copy")
            self.assertIn((OWN_TEMPLATE, LONG, "near-equal"), pairs,
                          "the child's PR template holding a whole parent file is not reported as that copy")
        with self.subTest(mode="text"):
            proc = run(self.parent, self.child)
            self.assertIn(proc.returncode, (0, 1), proc.stderr)
            self.assertTrue(text_reports(proc.stdout, CONTROL), "control: the run did not report the other copy")
            self.assertTrue(any(line.startswith(f"file {OWN_TEMPLATE} copies {LONG} (near-equal, ")
                                for line in proc.stdout.splitlines()),
                            "the child's PR template holding a whole parent file is not reported as that copy")

    def test_reads_only(self):
        write(self.child, "harness/tests/copy.test.mjs", TEST)
        before = sorted(os.walk(self.child))
        run(self.parent, self.child)
        self.assertEqual(before, sorted(os.walk(self.child)))


if __name__ == "__main__":
    try:
        unittest.main()
    finally:
        shutil.rmtree(RUN_FOLDER, ignore_errors=True)
