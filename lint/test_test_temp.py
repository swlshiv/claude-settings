"""Cases for isolated_config(run) in lint/_test_temp.py: CLAUDE_CONFIG_DIR points at a fresh folder under the run folder while the
block runs, is put back after it (also when the block raises), and HOME and USERPROFILE stay as they were.

--stand-in PATH, a path from the repo root, names a stand-in module to run these cases against: lint/_test_temp_stub_test.py
changes nothing, and lint/_test_temp_leaky_stub_test.py never puts anything back. The red runs use them. Without it, the cases run
against lint/_test_temp.py. The caller's environment is never read: a stray value there changes nothing.

RunFolderExit cases: run_folder() removes its folder when the process that made it exits. Each case runs a child Python, so the exit is
the child's own. The child's temp dir is a folder of this run, so a leftover cannot reach the system temp dir.

SweepStaleReadOnly cases: sweep() removes a stale run folder that holds a read-only file. That pins the Windows fault; see the class.

CallerMailRepo cases: a suite run never reaches the caller's real mail repo. settings.json sets MAILBOX_REPO in every session, and
hooks and the sweep push to and delete from it. Importing _test_temp empties it, and every suite that names one of those writers
imports _test_temp, itself or through a test module it imports.

Run: python3 lint/test_test_temp.py [--stand-in PATH]
"""
import ast
import atexit
import importlib.util
import inspect
import io
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import types
import unittest
import uuid
from unittest import mock

import _test_temp

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LINT = os.path.dirname(os.path.abspath(__file__))  # the copy's lint folder under red-run, so a red run tests the copy's _test_temp
STAND_IN = None  # the __main__ block sets it from --stand-in; the caller's environment is never read
RUN = _test_temp.run_folder()  # this run's one folder (test-temp-standard); removed when the process exits
atexit.register(shutil.rmtree, RUN, True)
VAR = "CLAUDE_CONFIG_DIR"
PRIOR = "/prior/config/the/block/must/restore"  # what a caller sets before the block
CHILD_TIMEOUT = 120  # a hang guard well above one child's run; no case waits on a clock
CHILD_PRELUDE = "import os, shutil, sys\nsys.path.insert(0, sys.argv[1])\nimport _test_temp\n"
FOLDER_TAG = "FOLDER "  # a child prints each run folder it made on a line of this form
RUN_FOLDER_NAME = re.compile(r"[0-9]+-[0-9a-f]{32}")  # test-temp-standard: <pid>-<UUID hex>
KEEP_ONE = ("folder = _test_temp.run_folder()\n"
            "open(os.path.join(folder, 'kept.txt'), 'w').close()\n"
            "print('FOLDER ' + folder)\n")


def isolated_config_under_test():
    """The isolated_config the cases drive: the stand-in named by --stand-in, else the one in lint/_test_temp.py."""
    if not STAND_IN:
        return _test_temp.isolated_config
    spec = importlib.util.spec_from_file_location("test_temp_under_test", os.path.join(ROOT, STAND_IN))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.isolated_config


def put(value):
    """Set CLAUDE_CONFIG_DIR to `value`, or unset it when `value` is None."""
    if value is None:
        os.environ.pop(VAR, None)
    else:
        os.environ[VAR] = value


def under(path, folder):
    """True when `path` is a folder strictly inside `folder`, both resolved."""
    real, base = os.path.realpath(path), os.path.realpath(folder)
    return os.path.isdir(real) and real != base and os.path.commonpath([real, base]) == base


class IsolatedConfig(unittest.TestCase):
    def setUp(self):
        self.caller = os.environ.get(VAR)  # the test process's own value, put back in tearDown
        self.homes = (os.environ.get("HOME"), os.environ.get("USERPROFILE"))

    def tearDown(self):
        put(self.caller)

    def test_points_inside_run_folder_while_active(self):
        put(PRIOR)
        with isolated_config_under_test()(RUN) as folder:
            self.assertTrue(under(os.environ.get(VAR) or "", RUN),
                            "CLAUDE_CONFIG_DIR is %r inside the block, not a folder under the run folder" % os.environ.get(VAR))
            self.assertEqual(os.environ.get(VAR), folder, "CLAUDE_CONFIG_DIR does not name the folder the block yields")

    def test_restores_prior_value(self):
        put(PRIOR)
        with isolated_config_under_test()(RUN):
            pass
        self.assertEqual(os.environ.get(VAR), PRIOR,
                         "CLAUDE_CONFIG_DIR is %r after the block, not the value set before it" % os.environ.get(VAR))

    def test_restores_unset(self):
        put(None)
        with isolated_config_under_test()(RUN):
            pass
        self.assertIsNone(os.environ.get(VAR), "CLAUDE_CONFIG_DIR is set after the block, though it was unset before")

    def test_restores_when_block_raises(self):
        put(PRIOR)
        with self.assertRaises(RuntimeError):
            with isolated_config_under_test()(RUN):
                raise RuntimeError("the block's own error")
        self.assertEqual(os.environ.get(VAR), PRIOR,
                         "CLAUDE_CONFIG_DIR is %r after a block that raised, not the value set before it" % os.environ.get(VAR))

    def test_leaves_home_and_userprofile_alone(self):
        put(PRIOR)
        with isolated_config_under_test()(RUN):
            self.assertEqual((os.environ.get("HOME"), os.environ.get("USERPROFILE")), self.homes,
                             "HOME or USERPROFILE changed inside the block")
        self.assertEqual((os.environ.get("HOME"), os.environ.get("USERPROFILE")), self.homes,
                         "HOME or USERPROFILE changed after the block")

    def test_each_block_gets_a_fresh_folder(self):
        put(None)
        with isolated_config_under_test()(RUN) as first:
            pass
        with isolated_config_under_test()(RUN) as second:
            pass
        self.assertNotEqual(first, second, "two blocks gave the same folder, so one block's files reach the next")

    def test_stray_stand_in_in_the_environment_changes_nothing(self):
        put(PRIOR)
        with mock.patch.dict(os.environ, {"TEST_TEMP_UNDER_TEST": "lint/_test_temp_stub_test.py"}):
            with isolated_config_under_test()(RUN):
                self.assertTrue(under(os.environ.get(VAR) or "", RUN),
                                "a stand-in named in the caller's environment changes what the suite tests: CLAUDE_CONFIG_DIR is %r inside the block"
                                % os.environ.get(VAR))


def inside(path, root):
    """True when `path` is strictly under `root`, both resolved. Unlike under(), `path` need not exist: a case checks what is gone."""
    real, base = os.path.realpath(path), os.path.realpath(root)
    return real != base and os.path.commonpath([real, base]) == base


def make_writable(path):
    """Restore the write and search bits under `path`, so a case's cleanup can remove what the case made read-only. A symlink is
    left alone: a chmod would reach its target, which may be outside the case."""
    for root, _, files in os.walk(path):
        os.chmod(root, 0o700)
        for name in files:
            if not os.path.islink(os.path.join(root, name)):
                os.chmod(os.path.join(root, name), 0o600)


class RunFolderExit(unittest.TestCase):
    def setUp(self):
        self.case_root = tempfile.mkdtemp(prefix="exit-", dir=RUN)
        self.addCleanup(shutil.rmtree, self.case_root, True)
        self.addCleanup(make_writable, self.case_root)  # runs first, so the read-only folders of a failed case come out

    def child(self, body):
        """Run `body` in a child Python whose temp dir is this case's root: TMPDIR, TEMP and TMP, the names tempfile reads on each OS."""
        env = dict(os.environ)
        for name in ("TMPDIR", "TEMP", "TMP"):
            env[name] = self.case_root
        return subprocess.run([sys.executable, "-I", "-c", CHILD_PRELUDE + body, LINT], env=env, capture_output=True, text=True,
                              timeout=CHILD_TIMEOUT)

    def folders(self, proc, count):
        """The run folders the child printed. Checks their scope first: each is <pid>-<UUID> under this case's root."""
        found = [line[len(FOLDER_TAG):] for line in proc.stdout.splitlines() if line.startswith(FOLDER_TAG)]
        self.assertEqual(len(found), count, "the child printed %d run folder(s), not %d; its stderr: %s" % (len(found), count, proc.stderr))
        for folder in found:
            self.assertTrue(RUN_FOLDER_NAME.fullmatch(os.path.basename(folder)) and inside(folder, self.case_root),
                            "the child's run folder %r is not a <pid>-<UUID> folder under its temp dir %r" % (folder, self.case_root))
        return found

    def assertGone(self, folders, how):
        for folder in folders:
            self.assertFalse(os.path.exists(folder), "run_folder() left %r after the process that made it ended by %s" % (folder, how))

    def test_normal_end_removes_folder(self):
        proc = self.child(KEEP_ONE)
        self.assertEqual(proc.returncode, 0, "the child did not end cleanly: %s" % proc.stderr)
        self.assertGone(self.folders(proc, 1), "a normal end")

    def test_empty_folder_removed(self):
        # Most leftovers are empty run folders, so the empty folder gets its own case.
        proc = self.child("folder = _test_temp.run_folder()\nprint('FOLDER ' + folder)\n")
        self.assertEqual(proc.returncode, 0, "the child did not end cleanly: %s" % proc.stderr)
        self.assertGone(self.folders(proc, 1), "a normal end, with nothing written in it")

    def test_sys_exit_nonzero_removes_folder(self):
        proc = self.child(KEEP_ONE + "sys.exit(3)\n")
        self.assertEqual(proc.returncode, 3, "the child's sys.exit(3) did not set its exit code: %s" % proc.stderr)
        self.assertGone(self.folders(proc, 1), "sys.exit(3)")

    def test_uncaught_exception_removes_folder(self):
        proc = self.child(KEEP_ONE + "raise RuntimeError('case-own error')\n")
        self.assertEqual(proc.returncode, 1, "the child with an uncaught exception did not exit 1: %s" % proc.stderr)
        self.assertIn("case-own error", proc.stderr, "the child did not reach its own raise: %s" % proc.stderr)
        self.assertGone(self.folders(proc, 1), "an uncaught exception")

    def test_read_only_contents_removed(self):
        proc = self.child(
            "folder = _test_temp.run_folder()\n"
            "ro = os.path.join(folder, 'ro.txt')\nopen(ro, 'w').close()\nos.chmod(ro, 0o444)\n"
            "sub = os.path.join(folder, 'ro_dir')\nos.mkdir(sub)\n"
            "open(os.path.join(sub, 'inner.txt'), 'w').close()\nos.chmod(sub, 0o555)\n"
            "print('FOLDER ' + folder)\n")
        self.assertEqual(proc.returncode, 0, "the child did not end cleanly: %s" % proc.stderr)
        self.assertGone(self.folders(proc, 1), "a normal end, with a read-only file and a read-only subfolder in it")

    def require_symlinks(self):
        probe = os.path.join(self.case_root, "probe-link")
        try:
            os.symlink(self.case_root, probe)
        except (OSError, NotImplementedError) as exc:
            self.skipTest("symlinks cannot be made here, so the no-follow case has nothing to test: %s" % exc)
        os.unlink(probe)

    def test_symlinks_to_an_outside_folder_are_not_followed(self):
        # The symlinks sit in a read-only subfolder. The first removal cannot reach them there, so the permission pass is what meets them.
        self.require_symlinks()
        outside = tempfile.mkdtemp(prefix="outside-", dir=RUN)
        self.addCleanup(shutil.rmtree, outside, True)
        self.addCleanup(make_writable, outside)
        target = os.path.join(outside, "target.txt")
        with open(target, "w") as handle:
            handle.write("outside")
        os.chmod(target, 0o555)
        os.chmod(outside, 0o555)
        outside_mode = stat.S_IMODE(os.stat(outside).st_mode)
        target_mode = stat.S_IMODE(os.stat(target).st_mode)
        proc = self.child(
            "folder = _test_temp.run_folder()\n"
            "sub = os.path.join(folder, 'ro_dir')\nos.mkdir(sub)\n"
            "os.symlink(%r, os.path.join(sub, 'link_dir'), target_is_directory=True)\n"
            "os.symlink(%r, os.path.join(sub, 'link_file'))\n"
            "open(os.path.join(sub, 'inner.txt'), 'w').close()\nos.chmod(sub, 0o555)\n"
            "print('FOLDER ' + folder)\n" % (outside, target))
        self.assertEqual(proc.returncode, 0, "the child did not end cleanly: %s" % proc.stderr)
        found = self.folders(proc, 1)
        self.assertEqual(stat.S_IMODE(os.stat(outside).st_mode), outside_mode,
                         "cleanup changed the mode of the outside folder a symlink names")
        self.assertEqual(stat.S_IMODE(os.stat(target).st_mode), target_mode,
                         "cleanup changed the mode of the outside file a symlink names")
        self.assertEqual(sorted(os.listdir(outside)), ["target.txt"], "the exit changed the contents of the outside folder")
        with open(target) as handle:
            self.assertEqual(handle.read(), "outside", "the exit changed the contents of the outside file")
        self.assertGone(found, "a normal end, with symlinks to an outside folder and file in a read-only subfolder")

    def test_two_calls_both_removed(self):
        proc = self.child(
            "first = _test_temp.run_folder()\nsecond = _test_temp.run_folder()\n"
            "print('FOLDER ' + first)\nprint('FOLDER ' + second)\n")
        self.assertEqual(proc.returncode, 0, "the child did not end cleanly: %s" % proc.stderr)
        self.assertGone(self.folders(proc, 2), "a normal end after two calls")

    @unittest.skipUnless(hasattr(os, "fork"), "os.fork is absent (Windows CI): there is no forked child to exit")
    def test_forked_child_exit_keeps_parent_folder(self):
        # The forked child ends by sys.exit, so its exit hooks run in the child. The parent must still hold its folder after that,
        # and its own normal end must remove it.
        proc = self.child(
            "folder = _test_temp.run_folder()\nprint('FOLDER ' + folder, flush=True)\n"
            "pid = os.fork()\n"
            "if pid == 0:\n    sys.exit(0)\n"
            "os.waitpid(pid, 0)\n"
            "print('HELD ' + str(os.path.isdir(folder)), flush=True)\n")
        self.assertEqual(proc.returncode, 0, "the parent did not end cleanly: %s" % proc.stderr)
        found = self.folders(proc, 1)
        self.assertIn("HELD True", proc.stdout.splitlines(),
                      "a forked child's normal exit removed the run folder of its parent, which is still running")
        self.assertGone(found, "the parent's normal end, after its forked child exited")

    def test_caller_removed_its_folder_exits_clean(self):
        proc = self.child("folder = _test_temp.run_folder()\nprint('FOLDER ' + folder)\nshutil.rmtree(folder)\n")
        self.assertEqual(proc.returncode, 0, "the child did not end cleanly: %s" % proc.stderr)
        found = self.folders(proc, 1)
        self.assertEqual(proc.stderr, "", "a caller that removed its own folder got error text at exit: %s" % proc.stderr)
        self.assertGone(found, "a normal end after the caller removed it")


SYNTHETIC_NOW = 1000000000.0  # a fixed clock: no case here reads the real time
FILE_NAME = "object.txt"  # the one file a stale folder holds


def dead_pid():
    """The pid of a child that has exited and been waited for, so no live process has it."""
    child = subprocess.Popen([sys.executable, "-I", "-c", "pass"])
    child.wait(timeout=CHILD_TIMEOUT)
    return child.pid


def stale_sibling(root, read_only):
    """A run folder under `root`, named <dead pid>-<UUID> like a real one, holding FILE_NAME, which is read-only when `read_only`.
    Its mtime is set last, since making the file moves the folder's mtime."""
    folder = os.path.join(root, "%d-%s" % (dead_pid(), uuid.uuid4().hex))
    os.mkdir(folder)
    with open(os.path.join(folder, FILE_NAME), "w") as handle:
        handle.write("object")
    if read_only:
        os.chmod(os.path.join(folder, FILE_NAME), stat.S_IREAD)
    os.utime(folder, (SYNTHETIC_NOW, SYNTHETIC_NOW))
    return folder


class SweepStaleReadOnly(unittest.TestCase):
    """sweep() removes a stale run folder that holds a read-only file. On Windows rmtree cannot unlink a read-only file, and the sweep's
    rmtree(ignore_errors=True) hides that error, so the folder stays and each later sweep checks it again. The read-only case pins that
    Windows fault, and is green on Linux and macOS, where a writable folder unlinks its read-only files. The writable
    case is the control: green on every OS."""

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="sweep-", dir=RUN)
        self.addCleanup(shutil.rmtree, self.root, True)
        self.addCleanup(make_writable, self.root)  # runs first, so a read-only file comes out before the rmtree

    def sweep_stale(self, read_only):
        """Sweep one stale sibling under this case's root, with `held` stubbed to False, and return the sibling's path."""
        folder = stale_sibling(self.root, read_only)
        file_path = os.path.join(folder, FILE_NAME)
        own = os.path.join(self.root, "%d-%s" % (os.getpid(), uuid.uuid4().hex))
        now = SYNTHETIC_NOW + _test_temp.MAX_AGE + 60
        self.assertIsNotNone(_test_temp.RUN_FOLDER_RE.fullmatch(os.path.basename(folder)),
                             "the case's folder %r is not named like a run folder" % folder)
        self.assertGreater(now - os.path.getmtime(folder), _test_temp.MAX_AGE, "the case's folder is not over the age limit")
        writable = bool(os.stat(file_path).st_mode & stat.S_IWUSR)
        self.assertEqual(writable, not read_only, "the case's file is %s, not %s" % ("writable" if writable else "read-only",
                                                                                     "read-only" if read_only else "writable"))
        with mock.patch.object(_test_temp, "held", return_value=False) as held:
            _test_temp.sweep(self.root, own, now=now)
        held.assert_called_once_with(folder)
        return folder

    def test_stale_folder_with_read_only_file_is_removed(self):
        folder = self.sweep_stale(read_only=True)
        self.assertFalse(os.path.exists(folder),
                         "sweep left a stale run folder that holds a read-only file, so the folder stays and each later sweep checks it again")

    def test_stale_folder_with_writable_file_is_removed(self):
        folder = self.sweep_stale(read_only=False)
        self.assertFalse(os.path.exists(folder), "sweep left a stale run folder that holds a writable file: the sweep did not remove it")


class SweepStaleLinkedFolder(unittest.TestCase):
    """A kept red-run copy still holds a link (a symlink, or a junction on Windows) to the caller's real folder. When the sweep later removes
    that stale copy it must remove the link only: the real folder keeps every file."""

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="sweep-link-", dir=RUN)
        self.addCleanup(shutil.rmtree, self.root, True)

    def swept_with_link(self, force_junction):
        """Sweep a stale run folder whose node_modules links to a real folder. Returns (the run folder, the real folder, its files before)."""
        sys.path.insert(0, os.path.join(ROOT, "hooks"))
        try:
            from tree_export import link_dir
        finally:
            sys.path.pop(0)
        real = os.path.join(self.root, "real_modules")
        os.makedirs(os.path.join(real, "pkg"))
        for rel in ("a.js", os.path.join("pkg", "b.js")):
            with open(os.path.join(real, rel), "w") as handle:
                handle.write("kept " + rel)
        folder = stale_sibling(self.root, read_only=False)
        link = os.path.join(folder, "node_modules")
        if force_junction:
            with mock.patch("os.symlink", side_effect=OSError(1314, "no symlink right")):
                link_dir(real, link)
        else:
            try:
                link_dir(real, link)
            except OSError as exc:
                self.skipTest("this account cannot make a symlink: %s" % exc)
        os.utime(folder, (SYNTHETIC_NOW, SYNTHETIC_NOW))  # making the link moved the folder's mtime
        self.assertTrue(os.path.exists(os.path.join(link, "a.js")), "the case's link does not reach the real folder")
        before = sorted(os.listdir(real) + os.listdir(os.path.join(real, "pkg")))
        own = os.path.join(self.root, "%d-%s" % (os.getpid(), uuid.uuid4().hex))
        with mock.patch.object(_test_temp, "held", return_value=False):
            _test_temp.sweep(self.root, own, now=SYNTHETIC_NOW + _test_temp.DEAD_MAX_AGE + 60)
        self.assertFalse(os.path.exists(folder), "the sweep did not remove the stale folder, so the case did not reach its subject")
        return real, before

    def assertRealWhole(self, real, before):
        self.assertTrue(os.path.isdir(real), "the sweep removed the real folder behind the link")
        after = sorted(os.listdir(real) + (os.listdir(os.path.join(real, "pkg")) if os.path.isdir(os.path.join(real, "pkg")) else []))
        self.assertEqual(after, before, "the sweep removed files of the real folder behind the link")

    def test_a_symlink_in_a_stale_folder_leaves_the_real_folder_whole(self):
        self.assertRealWhole(*self.swept_with_link(force_junction=False))

    @unittest.skipUnless(os.name == "nt", "a junction exists only on Windows")
    def test_a_junction_in_a_stale_folder_leaves_the_real_folder_whole(self):
        self.assertRealWhole(*self.swept_with_link(force_junction=True))


STALE_TOOL_SOURCE = "def held_by_live_process(path, owner=None):\n    return False\n"  # the merge tool before windows_settled_only


class LinkedHelper(unittest.TestCase):
    """The installer lands ~/.claude/lint/_test_temp.py as a link into the pinned checkout. The merge tool the helper loads must be the one
    beside the link's target, never one beside the link. abspath does not follow a link, so MERGE_TOOL pointed at ~/.claude/merge/merge.py,
    a stale hand copy with no windows_settled_only: held()'s call raised TypeError, held() read that as held, and sweep kept every sibling."""

    def setUp(self):
        self.tree = tempfile.mkdtemp(prefix="linked-", dir=RUN)
        self.addCleanup(shutil.rmtree, self.tree, True)
        self.addCleanup(make_writable, self.tree)  # runs first, so a read-only file of a failed case comes out

    def link_with_stale_tool(self):
        """Make <tree>/lint/_test_temp.py a symlink to the checkout's helper, and put a stale merge tool at <tree>/merge/merge.py, beside the link.
        Skips when this host cannot make a symlink, since the link is the subject of the case. Returns the link and the helper it names."""
        helper = os.path.realpath(os.path.join(ROOT, "lint", "_test_temp.py"))
        os.mkdir(os.path.join(self.tree, "lint"))
        os.mkdir(os.path.join(self.tree, "merge"))
        link = os.path.join(self.tree, "lint", "_test_temp.py")
        try:
            os.symlink(helper, link)
        except (OSError, NotImplementedError) as exc:
            self.skipTest("symlinks cannot be made here, so the linked-helper case has no link to reach the helper through: %s" % exc)
        with open(os.path.join(self.tree, "merge", "merge.py"), "w", encoding="utf-8") as handle:
            handle.write(STALE_TOOL_SOURCE)
        return link, helper

    def test_linked_helper_loads_the_merge_tool_beside_its_target_and_sweeps_a_stale_folder(self):
        link, helper = self.link_with_stale_tool()
        # Scope first: the helper is reached through a link, and the tool beside the link is the stale one.
        self.assertTrue(os.path.islink(link), "the helper is not a link, so the case does not reach it through one")
        with open(os.path.join(self.tree, "merge", "merge.py"), encoding="utf-8") as handle:
            self.assertNotIn("windows_settled_only", handle.read(), "the stale tool beside the link has windows_settled_only, so it is not stale")
        spec = importlib.util.spec_from_file_location("test_temp_linked", link)
        linked = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(linked)
        target = os.path.realpath(os.path.join(os.path.dirname(os.path.dirname(helper)), "merge", "merge.py"))
        self.assertEqual(os.path.realpath(linked.MERGE_TOOL), target,
                         "the helper loads %r, not the merge tool beside its target %r: its path is built from abspath, which does not follow the link"
                         % (linked.MERGE_TOOL, target))
        temp_root = tempfile.mkdtemp(prefix="sweep-", dir=RUN)
        self.addCleanup(shutil.rmtree, temp_root, True)
        self.addCleanup(make_writable, temp_root)
        folder = stale_sibling(temp_root, read_only=False)
        own = os.path.join(temp_root, "%d-%s" % (os.getpid(), uuid.uuid4().hex))
        linked.sweep(temp_root, own, now=SYNTHETIC_NOW + _test_temp.MAX_AGE + 60)
        self.assertFalse(os.path.exists(folder),
                         "sweep through the linked helper left an old run folder that nothing holds: held() read the stale tool as held")

    def test_unlinked_helper_loads_the_merge_tool_beside_it(self):
        # The control: the helper reached with no link loads the checkout's own merge tool, on the old code and the fix alike.
        self.assertEqual(os.path.realpath(_test_temp.MERGE_TOOL), os.path.realpath(os.path.join(ROOT, "merge", "merge.py")),
                         "the unlinked helper loads %r, not the merge tool beside it" % _test_temp.MERGE_TOOL)


def stale_hold(path, owner=None):
    """A merge tool's held_by_live_process from before windows_settled_only: held() calls it with that keyword, so the call raises TypeError."""
    return False


# The child body: stale_hold as the merge tool, held() twice in this one process, each result printed as JSON. The stub's source is
# stale_hold's own, so the fixture has one home.
STALE_TWICE = inspect.getsource(stale_hold) + (
    "import json, types\n"
    "_test_temp._MERGE[:] = [types.SimpleNamespace(held_by_live_process=stale_hold)]\n"
    "results = []\n"
    "for _ in range(2):\n"
    "    try:\n"
    "        results.append(_test_temp.held(sys.argv[2]))\n"
    "    except Exception as exc:\n"
    "        results.append('raised ' + type(exc).__name__)\n"
    "print(json.dumps(results))\n"
)


class HeldCallErrors(unittest.TestCase):
    """held() reads an error raised by the CALL of held_by_live_process as held, since a removed copy kills a running red-run. An OSError (the
    process state cannot be read) keeps the folder and prints nothing. Any other error from that call (a TypeError from a stale signature, or a
    bug in the tool) also keeps the folder, and prints one line to stderr per process that names the error and says the folder was kept, so a
    broken tool shows in every run's output. A merge tool that fails to LOAD (an import error or a SystemExit) still reads as held; this class
    does not test that path. A stderr the one-line print cannot write to (closed, or a broken pipe) does not make held() raise."""

    def setUp(self):
        self.path = os.path.join(RUN, "%d-%s" % (os.getpid(), uuid.uuid4().hex))

    def held_by(self, call):
        """held() with the merge tool's call replaced by `call`. The tool is already loaded, so no file is read."""
        tool = types.SimpleNamespace(held_by_live_process=call)
        with mock.patch.object(_test_temp, "_MERGE", [tool]):
            return _test_temp.held(self.path)

    def test_other_call_error_keeps_the_folder_and_prints_one_line(self):
        # A child process, so the stderr count is one process's: two calls in it print one line between them.
        proc = subprocess.run([sys.executable, "-I", "-c", CHILD_PRELUDE + STALE_TWICE, LINT, self.path],
                              capture_output=True, text=True, timeout=CHILD_TIMEOUT)
        self.assertEqual(proc.returncode, 0, "the child did not end cleanly: %s" % proc.stderr)
        results = json.loads(proc.stdout)
        self.assertEqual(results, [True, True],
                         "held() did not keep the folder for the TypeError its call of held_by_live_process raised: it gave %r. "
                         "A folder the sweep cannot read must be kept, not raised out of run_folder() in every test module" % results)
        lines = proc.stderr.splitlines()
        self.assertEqual(len(lines), 1, "two held() calls in one process printed %d stderr line(s), not one: %r" % (len(lines), proc.stderr))
        self.assertIn("TypeError", lines[0], "the stderr line does not name TypeError: %r" % lines[0])
        self.assertIn("windows_settled_only", lines[0], "the stderr line does not name the TypeError's message: %r" % lines[0])
        self.assertIn("kept", lines[0], "the stderr line does not say the folder was kept: %r" % lines[0])

    def test_oserror_from_the_call_still_reads_as_held(self):
        # The control: an unreadable process state keeps the folder and is not reported, on the old code and the fix alike.
        def unreadable(path, owner=None, windows_settled_only=False, unsettled=None):
            raise OSError("the process state cannot be read")

        err = io.StringIO()
        with mock.patch("sys.stderr", err):
            held = self.held_by(unreadable)
        self.assertTrue(held,
                        "held() did not read an OSError from the call as held, so a folder whose process state cannot be read could be removed")
        self.assertEqual(err.getvalue(), "",
                         "held() printed for an OSError from the call, a normal unreadable state: %r" % err.getvalue())

    def held_with_unwritable_stderr(self, stream):
        """held() with stale_hold (a TypeError from the call) and sys.stderr replaced by `stream`, which the one-line print cannot write to.
        The once-per-process flag is a fresh list, so the call takes the first-error path that prints."""
        with mock.patch.object(_test_temp, "_CALL_ERROR_REPORTED", []), mock.patch("sys.stderr", stream):
            try:
                return self.held_by(stale_hold)
            except Exception as exc:
                self.fail("held() raised %s from its stderr print instead of returning True: %s. The print must never break the call "
                          "that keeps the folder" % (type(exc).__name__, exc))

    def test_closed_stderr_does_not_break_held(self):
        closed = open(os.devnull, "w")
        closed.close()
        self.assertTrue(self.held_with_unwritable_stderr(closed),
                        "held() did not return True with sys.stderr closed: the folder is not kept, or the print's error is raised")

    def test_broken_stderr_write_does_not_break_held(self):
        class BrokenPipe(io.StringIO):
            def write(self, text):
                raise OSError("Broken pipe")

        self.assertTrue(self.held_with_unwritable_stderr(BrokenPipe()),
                        "held() did not return True when writing to sys.stderr raised OSError: the folder is not kept, or the error is raised")


MAIL_WRITERS = ("local_time", "stall_watch", "session_state", "sweep")  # each pushes to, or deletes from, MAILBOX_REPO


def is_test_module(path):
    return os.path.basename(path).startswith(("test_", "_test")) or path.startswith("testing/") or "/tests/" in path


def suites_without_the_pin(root, paths):
    """The suites among `paths` (from `root`, with /) that name a mail writer, by an import or a `<writer>.py` string, and import
    _test_temp neither themselves nor through a test module. It reads the syntax tree, so a comment or a sentence names none."""
    named = {}
    for path in paths:
        named.setdefault(os.path.basename(path)[:-3], []).append(path)

    def read(path):
        with open(os.path.join(root, path), encoding="utf-8") as handle:
            nodes = list(ast.walk(ast.parse(handle.read())))
        imports = {alias.name.split(".")[-1] for node in nodes if isinstance(node, ast.Import) for alias in node.names}
        for node in nodes:
            if isinstance(node, ast.ImportFrom) and node.module:
                imports.add(node.module.split(".")[-1])
                if node.module == "testing":
                    imports.update(alias.name for alias in node.names)
        scripts = tuple(writer + ".py" for writer in MAIL_WRITERS)
        writes = bool(imports & set(MAIL_WRITERS)) or any(
            isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value.endswith(scripts)
            and not any(char.isspace() for char in node.value) for node in nodes)
        return imports, writes

    def pinned(path, seen):
        imports, _ = read(path)
        if "_test_temp" in imports:
            return True
        for other in (p for name in imports for p in named.get(name, []) if is_test_module(p) and p not in seen):
            seen.add(other)
            if pinned(other, seen):
                return True
        return False

    return [path for path in paths
            if os.path.basename(path).startswith("test_") and read(path)[1] and not pinned(path, {path})]


class CallerMailRepo(unittest.TestCase):
    def test_importing_the_helper_drops_the_callers_mail_repo(self):
        # Set and empty, not unset: with it unset, the sweep reads the real address from settings.json.
        real = "file:///caller/real/mail.git"  # names no repo: nothing here reads or writes it
        code = ("import os, subprocess, sys\nsys.path.insert(0, sys.argv[1])\nimport _test_temp\n"
                "subprocess.run([sys.executable, '-c', \"import os; print(os.environ.get('MAILBOX_REPO'))\"], check=True)\n")
        done = subprocess.run([sys.executable, "-c", code, LINT], env=dict(os.environ, MAILBOX_REPO=real),
                              capture_output=True, text=True, timeout=CHILD_TIMEOUT)
        self.assertEqual(done.returncode, 0, "scope: the child did not run: %s" % done.stderr)
        self.assertEqual(done.stdout.strip(), "", "a hook started by a suite still gets the caller's MAILBOX_REPO")

    def test_every_suite_that_names_a_mail_writer_imports_the_helper(self):
        listed = subprocess.run(["git", "-C", ROOT, "ls-files", "-z", "*.py"], capture_output=True, text=True,
                                timeout=CHILD_TIMEOUT)
        if listed.returncode == 0:
            paths = [p for p in listed.stdout.split("\0") if p]
        else:  # red-run's copy has no .git: it holds the tracked files only
            paths = [os.path.relpath(os.path.join(at, name), ROOT).replace(os.sep, "/")
                     for at, _, names in os.walk(ROOT) for name in names if name.endswith(".py")]
        self.assertIn("janitor/test_sweep.py", paths, "scope: the walk did not reach the suites")
        self.assertEqual(sorted(suites_without_the_pin(ROOT, paths)), [],
                         "these suites can run a mail writer and never import _test_temp, so the caller's MAILBOX_REPO stays")

    def test_the_suite_walk_reads_code_not_text(self):
        root = tempfile.mkdtemp(prefix="suites-", dir=RUN)
        files = {
            "test_bare.py": "HOOK = 'hooks/local_time.py'\n",
            "test_imports.py": "import sweep\n",
            "test_own.py": "import _test_temp\nimport sweep\n",
            "test_through.py": "import test_own\nHOOK = 'stall_watch.py'\n",
            "test_text.py": "# local_time.py\nA = '/* see local_time.py'\nB = \"\"\"\n# sweep.py\n\"\"\"\nC = \"Don't\"\n",
        }
        for name, text in files.items():
            with open(os.path.join(root, name), "w", encoding="utf-8") as handle:
                handle.write(text)
        self.assertEqual(suites_without_the_pin(root, sorted(files)), ["test_bare.py", "test_imports.py"])


if __name__ == "__main__":
    if "--stand-in" in sys.argv:  # this suite's own entry point sets its stand-in; unittest never sees the flag
        at = sys.argv.index("--stand-in")
        if at + 1 == len(sys.argv):
            sys.exit("--stand-in needs a path from the repo root")
        STAND_IN = sys.argv[at + 1]
        del sys.argv[at:at + 2]
    unittest.main()
