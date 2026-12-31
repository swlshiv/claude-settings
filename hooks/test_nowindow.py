#!/usr/bin/env python3
"""Unit suite for the no-window helper, hooks/_nowindow.py. Run: python3 hooks/test_nowindow.py -v

Pins the contract that lint/check_no_window_spawn.py relies on:
- The file is hooks/_nowindow.py and loads by path. While it is missing, every test fails with
  "module missing".
- Five drop-in wrappers: run, Popen, call, check_call, check_output. Each calls subprocess.<name> at
  call time, so a patch on subprocess.<name> sees the call, and each returns what subprocess returns.
- The platform test is read at call time: sys.platform == "win32" or os.name == "nt". This suite
  patches both signals, so the helper may read either one.
- On Windows the wrapper ORs CREATE_NO_WINDOW (0x08000000) into the caller's creationflags and keeps
  every flag the caller passed. The constant is pinned as a number, because subprocess has no
  CREATE_NO_WINDOW on the Linux CI runner.
- On Windows the wrapper also sets stdin=DEVNULL when the caller gives no stdin (or stdin=None) and no input,
  unless this process's stdin is a pipe or a file, which the child inherits. The check_output wrapper then drops
  input=None. A no-window child cannot use an inherited console stdin. The suite patches fstat(0) for the type.
- Popen's share_console=True, on Windows with a console, adds no CREATE_NO_WINDOW and no PowerShell flag: the child stays on
  the caller's console. With no console, or with the default share_console=False, the flag stays, and a PowerShell start gets
  its flags as any child does. Off Windows, a share_console PowerShell start gets -NonInteractive only.
- Elsewhere the wrapper adds no creationflags key. The kwargs reach subprocess unchanged.
- A PowerShell start gets -NonInteractive on every platform, and -WindowStyle Hidden on Windows only: PowerShell 7 on
  Linux and macOS rejects -WindowStyle. Each flag is added only when the caller has not passed it.
- ShellJob (Windows only, SKIP elsewhere): the shell-job keeper on Git Bash, end to end. The hook rewrites a
  background Bash call, the rewrite runs in Git Bash, and the test ends the Git launcher alone, then the real
  shell alone. Each child and grandchild must end with it. A stub python first on PATH must not stop the keeper. Controls: a release then a quick exit keeps a daemon; a keeper killed mid-run
  kills nothing; a failed keeper runs the original with its return code; the hook writes no file under TEMP.
"""
import ast
import contextlib
import errno
import functools
import importlib.util
import json
import os
import re
import shlex
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)  # hooks/_nowindow.py imports git_bash by name
sys.path.append(os.path.join(ROOT, "lint"))  # appended: a module already in sys.modules wins
sys.path.append(os.path.join(ROOT, "testing"))
import fake_kernel32  # noqa: E402  the one stand-in for the pid reads of kernel32 (testing/fake_kernel32.py)
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)
import guard_paths  # noqa: E402  is_test_rel, the one home of what a test path is (hooks/guard_paths.py)
from git_bash import find_git_bash  # noqa: E402  the Git Bash that the ShellJob cases run the rewrite in

HELPER_PATH = os.path.join(HERE, "_nowindow.py")
CREATE_NO_WINDOW = 0x08000000
CREATE_NEW_PROCESS_GROUP = 0x00000200
DETACHED_PROCESS = 0x00000008
WRAPPERS = ("run", "Popen", "call", "check_call", "check_output")
PS_ARGV = ["powershell", "-File", "x.ps1"]  # a PowerShell start the caller gave no flags


def load_helper():
    if not os.path.exists(HELPER_PATH):
        raise AssertionError("module missing: hooks/_nowindow.py does not exist yet")
    spec = importlib.util.spec_from_file_location("_nowindow", HELPER_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@contextlib.contextmanager
def on_platform(windows, stdin_mode=stat.S_IFCHR):
    """Patch the platform, and this process's stdin type as fstat(0) reads it: a console by default."""
    name, plat = ("nt", "win32") if windows else ("posix", "linux")
    real_fstat = os.fstat
    fstat = lambda fd: os.stat_result((stdin_mode,) + (0,) * 9) if fd == 0 else real_fstat(fd)  # noqa: E731
    with mock.patch.object(os, "name", name), mock.patch.object(sys, "platform", plat), \
            mock.patch.object(os, "fstat", fstat):
        yield


class HelperContract(unittest.TestCase):
    def setUp(self):
        self.h = load_helper()

    def recorder(self, name):
        rec = mock.Mock(name=name, return_value="ret-" + name)
        patcher = mock.patch.object(subprocess, name, rec)
        patcher.start()
        self.addCleanup(patcher.stop)
        return rec

    def test_constant_is_the_windows_flag(self):
        self.assertEqual(self.h.CREATE_NO_WINDOW, CREATE_NO_WINDOW)

    def test_every_wrapper_sets_the_flag_on_windows_and_returns_the_result(self):
        for name in WRAPPERS:
            with self.subTest(wrapper=name):
                rec = self.recorder(name)
                with on_platform(True):
                    got = getattr(self.h, name)(["x"])
                self.assertEqual(got, "ret-" + name)
                rec.assert_called_once()
                self.assertEqual(rec.call_args.kwargs.get("creationflags"), CREATE_NO_WINDOW)

    def test_windows_keeps_caller_flags_by_or_not_replacement(self):
        rec = self.recorder("run")
        with on_platform(True):
            self.h.run(["x"], creationflags=DETACHED_PROCESS, capture_output=True)
        self.assertEqual(rec.call_args.kwargs["creationflags"], CREATE_NO_WINDOW | DETACHED_PROCESS)
        self.assertIs(rec.call_args.kwargs["capture_output"], True)

    def test_windows_keeps_a_second_caller_flag(self):
        rec = self.recorder("Popen")
        with on_platform(True):
            self.h.Popen(["x"], creationflags=CREATE_NEW_PROCESS_GROUP)
        self.assertEqual(rec.call_args.kwargs["creationflags"], CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP)

    def popen_on_windows(self, console, argv=("x",), **kwargs):
        """Popen of `argv` with a caller flag on Windows, with _has_console reporting `console`. -> (the argv, the kwargs) subprocess.Popen got."""
        rec = self.recorder("Popen")
        with on_platform(True), mock.patch.object(self.h, "_has_console", return_value=console):
            self.h.Popen(list(argv), creationflags=CREATE_NEW_PROCESS_GROUP, **kwargs)
        self.assertEqual(rec.call_count, 1, "scope: subprocess.Popen was not called once")
        return rec.call_args.args[0], rec.call_args.kwargs

    def test_share_console_with_a_console_adds_no_window_flag(self):
        # lease.py starts a CTRL_BREAK child that must stay on the caller's console: it gets the caller's flags and nothing more.
        # A PowerShell child on that console gets no PowerShell flag either: a share_console child is passed on unchanged.
        for argv in (["x"], PS_ARGV):
            with self.subTest(argv=argv):
                got_argv, kwargs = self.popen_on_windows(console=True, argv=argv, share_console=True)
                self.assertEqual(got_argv, argv,
                                 "share_console=True with a console: the wrapper changed the argv it passed on")
                self.assertEqual(kwargs.get("creationflags"), CREATE_NEW_PROCESS_GROUP,
                                 "share_console=True with a console: CREATE_NO_WINDOW was ORed into the child's flags")
                self.assertEqual(kwargs, {"creationflags": CREATE_NEW_PROCESS_GROUP},
                                 "share_console=True with a console: the wrapper changed the kwargs it passed on")

    def test_share_console_without_a_console_still_hides_the_window(self):
        # With no console the child starts as any other wrapper child: a PowerShell one gets the PowerShell flags as well.
        for argv, want in (
            (["x"], ["x"]),
            (PS_ARGV, ["powershell", "-NonInteractive", "-WindowStyle", "Hidden", "-File", "x.ps1"]),
        ):
            with self.subTest(argv=argv):
                got_argv, kwargs = self.popen_on_windows(console=False, argv=argv, share_console=True)
                self.assertEqual(kwargs.get("creationflags"), CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP,
                                 "share_console=True with no console: CREATE_NO_WINDOW was dropped, so a window can open")
                self.assertNotIn("share_console", kwargs, "share_console=True reached subprocess.Popen")
                self.assertEqual(got_argv, want,
                                 "share_console=True with no console: the PowerShell flags were not added to the argv")

    def test_share_console_powershell_off_windows_gets_non_interactive_only(self):
        # Off Windows share_console changes nothing, even with a console: a PowerShell start gets -NonInteractive, and no
        # -WindowStyle (PowerShell 7 rejects it there).
        rec = self.recorder("Popen")
        with on_platform(False), mock.patch.object(self.h, "_has_console", return_value=True):
            self.h.Popen(list(PS_ARGV), share_console=True)
        self.assertEqual(rec.call_count, 1, "scope: subprocess.Popen was not called once")
        self.assertEqual(rec.call_args.args[0], ["powershell", "-NonInteractive", "-File", "x.ps1"],
                         "share_console=True off Windows: the PowerShell start did not get -NonInteractive only")
        self.assertNotIn("creationflags", rec.call_args.kwargs,
                         "share_console=True off Windows: a creationflags key was added")

    def test_default_share_console_with_a_console_still_hides_the_window(self):
        _, kwargs = self.popen_on_windows(console=True)
        self.assertEqual(kwargs.get("creationflags"), CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP,
                         "share_console off (the default) with a console: CREATE_NO_WINDOW was dropped")

    def test_windows_gives_an_empty_stdin_when_the_caller_names_none(self):
        # A no-window child's inherited console stdin is an invalid handle: its own subprocess calls hit WinError 6.
        for name in WRAPPERS:
            with self.subTest(wrapper=name):
                rec = self.recorder(name)
                with on_platform(True):
                    getattr(self.h, name)(["x"])
                self.assertIs(rec.call_args.kwargs.get("stdin"), subprocess.DEVNULL)

    def test_windows_treats_stdin_none_as_no_stdin(self):
        rec = self.recorder("run")
        with on_platform(True):
            self.h.run(["x"], capture_output=True, stdin=None)  # a caller forwarding an optional stdin
        self.assertIs(rec.call_args.kwargs["stdin"], subprocess.DEVNULL)

    def test_windows_keeps_the_callers_stdin_and_input(self):
        rec = self.recorder("run")
        with on_platform(True):
            self.h.run(["x"], stdin=subprocess.PIPE)
        self.assertIs(rec.call_args.kwargs["stdin"], subprocess.PIPE)
        with on_platform(True):
            self.h.run(["x"], input="data")
        self.assertNotIn("stdin", rec.call_args.kwargs)  # subprocess.run refuses stdin= beside input=
        self.assertEqual(rec.call_args.kwargs["input"], "data")
        with on_platform(True):
            self.h.run(["x"], input="")  # an empty input still sets stdin itself
        self.assertNotIn("stdin", rec.call_args.kwargs)
        with on_platform(True):
            self.h.run(["x"], input=None)  # no input: the child needs a valid stdin
        self.assertIs(rec.call_args.kwargs["stdin"], subprocess.DEVNULL)

    def test_windows_check_output_with_input_none_names_no_input_beside_stdin(self):
        # check_output turns input=None into "", and subprocess refuses input beside stdin.
        rec = self.recorder("check_output")
        with on_platform(True):
            self.h.check_output(["x"], input=None)
        self.assertIs(rec.call_args.kwargs["stdin"], subprocess.DEVNULL)
        self.assertNotIn("input", rec.call_args.kwargs)

    def test_windows_passes_a_piped_or_file_stdin_through(self):
        # `printf x | verdict cmd` and `verdict cmd < file` must feed cmd; only a console stdin is replaced.
        for mode in (stat.S_IFIFO, stat.S_IFREG):
            with self.subTest(mode=oct(mode)):
                rec = self.recorder("run")
                with on_platform(True, stdin_mode=mode):
                    self.h.run(["x"], stdout=subprocess.PIPE)
                self.assertNotIn("stdin", rec.call_args.kwargs)
                rec = self.recorder("check_output")
                with on_platform(True, stdin_mode=mode):
                    self.h.check_output(["x"], input=None)
                self.assertEqual(rec.call_args.kwargs.get("input", "absent"), None)  # empty input, as on POSIX
                self.assertNotIn("stdin", rec.call_args.kwargs)

    def test_windows_unreadable_stdin_becomes_empty(self):
        rec = self.recorder("run")

        def no_stdin(fd):
            raise OSError(9, "Bad file descriptor")
        with on_platform(True), mock.patch.object(os, "fstat", no_stdin):
            self.h.run(["x"])
        self.assertIs(rec.call_args.kwargs["stdin"], subprocess.DEVNULL)

    def test_posix_check_output_keeps_input_none(self):
        rec = self.recorder("check_output")
        with on_platform(False):
            self.h.check_output(["x"], input=None)
        self.assertEqual(rec.call_args.kwargs, {"input": None})

    def test_posix_sets_no_creationflags_key(self):
        for name in WRAPPERS:
            with self.subTest(wrapper=name):
                rec = self.recorder(name)
                with on_platform(False):
                    getattr(self.h, name)(["x"], capture_output=True)
                self.assertEqual(rec.call_args.kwargs, {"capture_output": True})

    def test_posix_passes_caller_creationflags_unchanged(self):
        rec = self.recorder("run")
        with on_platform(False):
            self.h.run(["x"], creationflags=DETACHED_PROCESS)
        self.assertEqual(rec.call_args.kwargs, {"creationflags": DETACHED_PROCESS})

    def test_run_default_still_calls_subprocess_run(self):
        """With tree omitted, run calls subprocess.run as before: the timeout passed through, and no tree key. Both platforms."""
        for windows in (True, False):
            with self.subTest(windows=windows):
                rec = self.recorder("run")
                with on_platform(windows):
                    got = self.h.run(["x"], timeout=2)
                self.assertEqual(got, "ret-run")
                rec.assert_called_once()
                self.assertEqual(rec.call_args.kwargs.get("timeout"), 2)
                self.assertNotIn("tree", rec.call_args.kwargs)

    def stand_in_popen(self, communicate, returncode):
        """A Popen stand-in for the tree path: communicate returns `communicate`, or raises it when it is an exception, and poll() reports the child alive while returncode is None."""
        proc = mock.MagicMock(name="proc", pid=4242, returncode=returncode, args=["x"])  # MagicMock: subprocess.run uses `with Popen(...)`
        proc.__enter__.return_value = proc
        proc.poll.return_value = returncode
        if isinstance(communicate, BaseException):
            proc.communicate.side_effect = communicate
        else:
            proc.communicate.return_value = communicate
        return mock.Mock(name="Popen", return_value=proc)

    def test_posix_never_calls_taskkill(self):
        """run(tree=True) with a timeout: on POSIX it keeps tree= away from subprocess.run and kill_tree never reaches taskkill_tree.
        On simulated Windows a patched subprocess.run gets the call with no tree key, and a timed-out tree call ends the tree with taskkill_tree."""
        # subprocess.run is patched inside each block below and not after it, so the Windows control row runs the real one.
        rec = mock.Mock(name="run", return_value="ret-run")
        with on_platform(False), mock.patch.object(subprocess, "run", rec), \
                mock.patch.object(self.h, "taskkill_tree") as taskkill:
            self.h.run(["x"], timeout=2, tree=True)
            self.assertNotIn("tree", rec.call_args.kwargs, "tree= reached subprocess.run on POSIX")
            proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
            self.addCleanup(proc.kill)
            self.h.kill_tree(proc, signal.SIGTERM)
            try:
                proc.wait(timeout=20)
            except subprocess.TimeoutExpired:
                self.fail("kill_tree did not end its process on POSIX")
            self.assertEqual(taskkill.call_count, 0, "kill_tree called taskkill_tree on POSIX")

        # Simulated Windows. Each row is its own subTest, so one row's failure does not hide the other's result.
        with self.subTest(row="red: a patched subprocess.run gets the tree=True call with no tree key"):
            rec = mock.Mock(name="run", return_value="ret-run")
            popen = self.stand_in_popen(("", ""), returncode=0)  # stood in so a red is an assert, not a missing child
            with on_platform(True), mock.patch.object(subprocess, "run", rec), mock.patch.object(subprocess, "Popen", popen):
                self.h.run(["x"], tree=True, timeout=2)
            self.assertEqual(rec.call_count, 1,
                             "subprocess.run got %d calls: on Windows a tree=True call with a timeout never reaches subprocess.run" % rec.call_count)
            self.assertNotIn("tree", rec.call_args.kwargs, "tree= reached subprocess.run on Windows")
            self.assertEqual(rec.call_args.kwargs.get("timeout"), 2)

        with self.subTest(row="control: a timed-out tree call ends the tree with taskkill_tree"):
            # subprocess.run is not patched here: the timed-out call runs on the real path, and only Popen is stood in.
            popen = self.stand_in_popen(subprocess.TimeoutExpired(["x"], 2), returncode=None)
            with on_platform(True), mock.patch.object(subprocess, "Popen", popen), \
                    mock.patch.object(self.h, "taskkill_tree") as taskkill:
                with self.assertRaises(subprocess.TimeoutExpired):
                    self.h.run(["x"], tree=True, timeout=2)
            self.assertEqual(taskkill.call_count, 1,
                             "taskkill_tree ran %d times for a timed-out tree call" % taskkill.call_count)

    def test_a_stand_in_in_place_before_the_helper_loads_gets_the_tree_call(self):
        """A stand-in on subprocess.run that is in place when hooks/_nowindow.py imports (a sitecustomize stand-in on Windows) gets a
        tree=True call with a timeout. The helper reads the patch when the call runs: a run captured at import would send the call down
        the tree path, which starts the real program past the stand-in. Simulated Windows, with the helper loaded fresh."""
        stand_in = mock.Mock(name="run", return_value="ret-run")
        popen = self.stand_in_popen(("", ""), returncode=0)  # stood in so a red is an assert, not a missing program
        saved = sys.modules.pop("_nowindow", None)

        def restore():
            sys.modules.pop("_nowindow", None)
            if saved is not None:
                sys.modules["_nowindow"] = saved
        self.addCleanup(restore)
        with mock.patch.object(subprocess, "run", stand_in), mock.patch.object(subprocess, "Popen", popen):
            fresh = importlib.import_module("_nowindow")  # imported while the stand-in is in place
            with on_platform(True):
                fresh.run(["x"], tree=True, timeout=2)
        self.assertEqual(stand_in.call_count, 1,
                         "subprocess.run got %d calls: a tree=True call with a timeout did not reach the stand-in in place at import"
                         % stand_in.call_count)
        self.assertNotIn("tree", stand_in.call_args.kwargs, "tree= reached the stand-in")
        self.assertEqual(stand_in.call_args.kwargs.get("timeout"), 2)

    def test_a_wrapper_of_run_installed_after_the_helper_loads_gets_the_tree_call(self):
        """A functools.wraps wrapper of subprocess.run, installed after hooks/_nowindow.py loads, gets a tree=True call with a timeout.
        functools.wraps copies the wrapped function's __module__ ("subprocess"), so the helper must tell the patch apart another way:
        a reading of __module__ takes the wrapper for the real run and starts the real program past it. Simulated Windows."""
        calls = []

        @functools.wraps(subprocess.run)
        def wrapper(*args, **kwargs):
            calls.append(kwargs)
            return "ret-run"

        popen = self.stand_in_popen(("", ""), returncode=0)  # stood in so a red is an assert, not a missing program
        with mock.patch.object(subprocess, "run", wrapper), mock.patch.object(subprocess, "Popen", popen):
            with on_platform(True):
                self.h.run(["x"], tree=True, timeout=2)
        self.assertEqual(len(calls), 1,
                         "the wrapper of subprocess.run got %d calls: a tree=True call with a timeout did not reach it" % len(calls))
        self.assertNotIn("tree", calls[0], "tree= reached the wrapper of subprocess.run")
        self.assertEqual(calls[0].get("timeout"), 2)
        self.assertEqual(popen.call_count, 0, "Popen started a program past the wrapper of subprocess.run")


class BashLookupOnWindows(unittest.TestCase):
    """On Windows, resolve_program("bash") with no Git Bash on the PATH it is given never returns the WSL launcher in System32."""

    @classmethod
    def setUpClass(cls):
        cls.folder = _test_temp.run_folder()  # not `run`: that name is TestCase.run

    def setUp(self):
        self.h = load_helper()
        self.system32 = os.path.join(self.folder, "Windows", "System32")
        os.makedirs(self.system32, exist_ok=True)
        # The launcher's stand-in, in the PATHEXT spelling that shutil.which looks for on a case-sensitive runner too.
        self.stub = os.path.join(self.system32, "bash.EXE")
        with open(self.stub, "w") as handle:
            handle.write("")
        os.chmod(self.stub, 0o755)
        self.env = {"PATH": self.system32, "SystemRoot": os.path.join(self.folder, "Windows")}

    def test_bash_with_no_git_bash_is_not_the_wsl_launcher(self):
        import git_bash
        from git_bash import find_git_bash
        self.assertTrue(os.path.isfile(self.stub), "scope: the launcher stand-in is not on disk")
        self.assertIsNone(find_git_bash(nt=True, environ=self.env),
                          "scope: find_git_bash found a Git Bash, so the fallback is not reached")
        # resolve_program imports find_git_bash by name on each call, so the patch on the git_bash module is the one it reads.
        # The real lookup calls shutil.which, which fails under the faked Windows platform on a non-Windows Python. This case pins the fallback, so the lookup is stubbed to None.
        with on_platform(True), mock.patch.object(git_bash, "find_git_bash", return_value=None) as finder:
            got = self.h.resolve_program("bash", self.env)
        finder.assert_called_once_with(nt=True, environ=self.env)
        self.assertIsInstance(got, str, "resolve_program(\"bash\") returned %r, not a program path" % (got,))
        self.assertNotEqual(os.path.normcase(os.path.dirname(got)), os.path.normcase(self.system32),
                            "resolve_program(\"bash\") returned the WSL launcher in System32: %r" % got)
        self.assertTrue(os.path.isabs(got),
                        "resolve_program(\"bash\") returned the bare name %r, which CreateProcess also finds in System32" % got)


GH_CALLS = ("run", "Popen", "call", "check_call", "check_output")
SKIP_DIRS = (".git", ".claude", "__pycache__", "node_modules")  # .claude holds other sessions' worktrees, never repository content


def _repo_python(rel):
    """True for a repo-relative path that is a non-test .py file outside SKIP_DIRS. The one home of that rule."""
    return rel.endswith(".py") and not any(part in SKIP_DIRS for part in rel.split("/")[:-1]) and not guard_paths.is_test_rel(rel)


def repo_python_files(root):
    """-> the non-test .py files under `root`, repo-relative with forward slashes. A filesystem walk, not git ls-files: a red run's copy has no .git."""
    found = []
    for folder, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for f in files:
            rel = os.path.relpath(os.path.join(folder, f), root).replace(os.sep, "/")
            if _repo_python(rel):
                found.append(rel)
    return sorted(found)


def repo_python_paths(rels):
    """-> the same files, picked out of a list of repo-relative paths (a git archive's members, read with no checkout)."""
    return sorted(rel for rel in rels if _repo_python(rel))


def _bare_gh(node):
    return isinstance(node, ast.Constant) and node.value == "gh"


def gh_bound_names(tree):
    """Names bound at statement level to a bare "gh": `gh = "gh"`, or one value of an `or` (`gh = os.environ.get(X) or "gh"`). A "gh" inside
    a call's arguments binds nothing, so `gh = resolve_program(... or "gh")` is not a bare start."""
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            values = node.value.values if isinstance(node.value, ast.BoolOp) else [node.value]
            if any(_bare_gh(v) for v in values):
                names.update(t.id for t in node.targets if isinstance(t, ast.Name))
    return names


def bare_gh_starts(src, name="<source>"):
    """-> line numbers of the subprocess calls in `src` (GH_CALLS) whose argv list starts with the bare "gh", or with a name bound to it.
    `sh([...])` is not scanned: that helper resolves argv[0] itself. A keyword argv (`args=[...]`) is not scanned."""
    tree = ast.parse(src, filename=name)
    names = gh_bound_names(tree)
    lines = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not node.args:
            continue
        func = node.func
        callee = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", None)
        if callee not in GH_CALLS:
            continue
        argv = node.args[0]
        if isinstance(argv, ast.BinOp) and isinstance(argv.op, ast.Add):
            argv = argv.left  # `[gh] + argv`
        if isinstance(argv, ast.List) and argv.elts:
            first = argv.elts[0]
            if _bare_gh(first) or (isinstance(first, ast.Name) and first.id in names):
                lines.append(first.lineno)
    return sorted(lines)


class GhStartsResolve(unittest.TestCase):
    """A subprocess start of `gh` in non-test Python goes through resolve_program, which finds the program by its full path on Windows
    (decision windows-bash-may-be-wsl-stub). The scan parses each file with ast, so a string or a comment is never a call."""

    def test_no_non_test_python_starts_gh_by_its_bare_name(self):
        scanned, unread = {}, []
        for rel in repo_python_files(ROOT):
            with open(os.path.join(ROOT, rel), encoding="utf-8") as handle:
                src = handle.read()
            try:
                scanned[rel] = bare_gh_starts(src, rel)
            except SyntaxError as err:
                unread.append("%s:%s" % (rel, err.lineno))
        # Scope first: the walk reaches the helper, a file that uses resolve_program, and a start outside hooks/ and lint/.
        for rel in ("hooks/_nowindow.py", "lint/report_guard.py", ".github/scripts/cancel_closed_pr_runs.py"):
            self.assertIn(rel, scanned, "scope: the walk did not reach %s" % rel)
        self.assertEqual(unread, [], "scope: these files do not parse, so the scan cannot read them: " + ", ".join(unread))
        hits = ["%s:%d" % (rel, line) for rel in sorted(scanned) for line in scanned[rel]]
        self.assertEqual(hits, [], "a subprocess start of \"gh\" by its bare name, not through resolve_program: " + ", ".join(hits))

    def test_a_real_file_that_uses_resolve_program_has_no_bare_start(self):
        with open(os.path.join(ROOT, "lint", "report_guard.py"), encoding="utf-8") as handle:
            self.assertEqual(bare_gh_starts(handle.read()), [],
                             "lint/report_guard.py starts gh through resolve_program, so the scan must not flag it")

    def test_the_scan_flags_each_subprocess_argv_that_starts_gh(self):
        src = 'import subprocess\n_nowindow.run(["gh", "api", path])\nsubprocess.run(["gh", "api"])\nPopen(["gh"])\n'
        self.assertEqual(bare_gh_starts(src), [2, 3, 4])

    def test_the_scan_follows_a_name_bound_to_a_bare_gh_default(self):
        src = 'gh = os.environ.get("WAITING_PAGE_GH") or "gh"\n_nowindow.run([gh] + argv)\n'
        self.assertEqual(bare_gh_starts(src), [2])

    def test_the_scan_passes_a_start_through_resolve_program(self):
        src = ('gh = _nowindow.resolve_program(os.environ.get("WAITING_PAGE_GH") or "gh")\n'
               '_nowindow.run([gh] + argv)\n'
               '_nowindow.run([_nowindow.resolve_program("gh"), "api"])\n'
               'sh(["gh", "api"])\n')  # merge's sh resolves argv[0] itself
        self.assertEqual(bare_gh_starts(src), [])

    def test_a_keyword_argument_binds_no_name(self):
        self.assertEqual(bare_gh_starts('f(gh="gh")\n_nowindow.run([gh, "api"])\n'), [])

    def test_strings_and_comments_are_text_not_calls(self):
        cases = (
            ("a comment opener inside a string, then a real start", 'x = "# not a comment"; _nowindow.run(["gh", "api"])\n', [1]),
            ("a start inside a multi-line string", 'DOC = """\n_nowindow.run(["gh", "api"])\n"""\n', []),
            ("a start inside a comment", '# _nowindow.run(["gh", "api"])\n', []),
            ("a lone quote in a comment, then a real start", "# don't do this\n_nowindow.run([\"gh\", \"api\"])\n", [2]),
            ("an empty file", "", []),
        )
        for label, src, want in cases:
            with self.subTest(label):
                self.assertEqual(bare_gh_starts(src), want)


# ShellJob: the shell-job keeper, end to end on Git Bash (decision windows-shell-job-keeper; plan rules R1 to R6). The hook
# rewrites a background Bash call, Git Bash runs the rewrite, and the test ends the shell alone. Windows only.
STALL_WATCH = os.path.join(HERE, "stall_watch.py")
KEEPER = os.path.join(HERE, "_nowindow.py")
WAIT_BOUND = 30.0  # the test's own bound on a wait: a condition is polled, never slept for
BAD_PID = 2147483640  # no process has this pid: the keeper's OpenProcess fails on it
HOLD = 3.0  # a negative check: the pid must stay alive for this window (polled)
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
ERROR_ACCESS_DENIED = 5
STILL_ACTIVE = 259
PARENT_SCRIPT = (
    "import os, subprocess, sys, time\n"
    "pidfile, mode = sys.argv[1], sys.argv[2]\n"
    "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(600)'])\n"
    "with open(pidfile + '.tmp', 'w') as f:\n"
    "    f.write('%d %d' % (os.getpid(), child.pid))\n"
    "os.replace(pidfile + '.tmp', pidfile)\n"  # the file appears whole, only once both pids are in it
    "if mode == 'hold':\n"
    "    time.sleep(600)\n"
)


def pid_alive(pid):
    """True while the process `pid` runs. On Windows it reads the process's exit code and sends it no signal."""
    if os.name != "nt":
        try:
            os.kill(pid, 0)  # signal 0 sends nothing
        except ProcessLookupError:
            return False
        return True
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.restype = wintypes.HANDLE
    handle = kernel.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return ctypes.get_last_error() == ERROR_ACCESS_DENIED  # a pid we cannot open is still a live process
    try:
        code = wintypes.DWORD()
        return bool(kernel.GetExitCodeProcess(handle, ctypes.byref(code))) and code.value == STILL_ACTIVE
    finally:
        kernel.CloseHandle(handle)


def wait_for(cond, secs=WAIT_BOUND):
    """True once cond() holds, polled; False when the bound passes first."""
    end = time.monotonic() + secs
    while not cond():
        if time.monotonic() >= end:
            return False
        time.sleep(0.1)
    return True


def held_alive(pid, secs=HOLD):
    """True if `pid` is still alive at the end of the window. Polled, so a death shows at once."""
    end = time.monotonic() + secs
    while time.monotonic() < end:
        if not pid_alive(pid):
            return False
        time.sleep(0.1)
    return pid_alive(pid)


def read_line_bounded(stream, secs=WAIT_BOUND):
    """The stream's first line, or "" if none comes within the bound. The read runs on a thread, so a silent process cannot hang the test."""
    box = []
    reader = threading.Thread(target=lambda: box.append(stream.readline()), daemon=True)
    reader.start()
    reader.join(secs)
    return box[0].decode("utf-8", "replace").strip() if box else ""


@unittest.skipIf(os.name == "nt", "the gh shim is a POSIX sh file under ~/.claude/bin; its Windows lookup is not this case")
class GhShimHome(unittest.TestCase):
    """resolve_program("gh") returns ~/.claude/bin/gh, the gh shim, when that file is there, so a hook or tool reaches the shim whatever PATH
    says. With no such file it finds gh on PATH, as before."""

    @classmethod
    def setUpClass(cls):
        cls.folder = _test_temp.run_folder()  # not `run`: that name is TestCase.run

    def setUp(self):
        self.h = load_helper()
        self.dir = tempfile.mkdtemp(dir=self.folder)
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.home = os.path.join(self.dir, "home")
        self.pathdir = os.path.join(self.dir, "path")
        os.makedirs(os.path.join(self.home, ".claude", "bin"))
        os.makedirs(self.pathdir)
        self.path_gh = os.path.join(self.pathdir, "gh")  # the gh a PATH lookup finds
        self.home_gh = os.path.join(self.home, ".claude", "bin", "gh")  # the shim's place under the home folder
        self.write_gh(self.path_gh)

    def write_gh(self, p):
        with open(p, "w", encoding="utf-8") as handle:
            handle.write("#!/bin/sh\nexit 0\n")
        os.chmod(p, 0o755)

    def resolve(self):
        env = {"PATH": self.pathdir, "HOME": self.home}
        with mock.patch.dict(os.environ, {"HOME": self.home}):
            return self.h.resolve_program("gh", env)

    def test_the_home_shim_wins_over_the_gh_on_path(self):
        self.write_gh(self.home_gh)
        got = self.resolve()
        self.assertEqual(got, self.home_gh, "resolve_program(\"gh\") returned %r, not the gh shim %r, with the shim present" % (got, self.home_gh))

    def test_without_the_home_shim_the_gh_on_path_is_found(self):
        got = self.resolve()
        self.assertEqual(got, self.path_gh, "resolve_program(\"gh\") returned %r, not the gh on PATH %r, with no shim" % (got, self.path_gh))


@unittest.skipUnless(os.name == "nt", "Windows only: the shell-job keeper runs only on Windows (elsewhere this class reports SKIP)")
class ShellJob(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = _test_temp.run_folder()  # not `run`: that name is TestCase.run
        cls.bash = find_git_bash(nt=True)

    def setUp(self):
        if self.bash is None:
            self.fail("no Git Bash found: the shell-job cases run the hook's rewrite in it")
        self.dir = tempfile.mkdtemp(dir=self.folder)
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.tmp = os.path.join(self.dir, "tmp")  # TEMP, TMP and TMPDIR: any file a hook or the keeper makes lands here
        os.makedirs(self.tmp)
        self.procs, self.pids = [], []
        self.addCleanup(self.reap)
        self.pidfile = os.path.join(self.dir, "pids.txt")
        self.parent_script = os.path.join(self.dir, "parent.py")
        with open(self.parent_script, "w", encoding="utf-8", newline="\n") as f:
            f.write(PARENT_SCRIPT)

    def reap(self):
        """Ends only what this test started: its own Popen handles and the pids its own parent script wrote."""
        for proc in self.procs:
            if proc.poll() is None:
                proc.kill()
        for pid in self.pids:
            if pid_alive(pid):
                os.kill(pid, signal.SIGTERM)  # on Windows this is TerminateProcess

    @staticmethod
    def posix(path):
        return path.replace("\\", "/")

    def original(self, mode):
        """The original command: a python parent starts a child, writes both pids, then ends (daemon) or waits (hold)."""
        q = lambda p: shlex.quote(self.posix(p))  # noqa: E731
        return "%s %s %s %s" % (q(sys.executable), q(self.parent_script), q(self.pidfile), mode)

    def pids_written(self):
        return os.path.exists(self.pidfile)

    def read_pids(self):
        with open(self.pidfile, encoding="utf-8") as f:
            parent, child = (int(x) for x in f.read().split())
        self.pids += [parent, child]
        return parent, child

    def hook_rewrite(self, command):
        """The hook's rewrite of a background Bash call on nt, or None when it printed no updatedInput command."""
        call = {"session_id": "shell-job-test", "hook_event_name": "PreToolUse", "tool_name": "Bash",
                "tool_input": {"command": command, "description": "test", "run_in_background": True}}
        env = dict(os.environ, TEMP=self.tmp, TMP=self.tmp, TMPDIR=self.tmp)
        done = subprocess.run([sys.executable, STALL_WATCH, "--hook"], input=json.dumps(call).encode("utf-8"),
                              capture_output=True, env=env, timeout=60)
        try:
            return json.loads(done.stdout.decode("utf-8", "replace"))["hookSpecificOutput"]["updatedInput"]["command"]
        except (ValueError, KeyError, TypeError):
            return None

    def start_shell(self, command, path_front=()):
        """Runs `command` in Git Bash as the harness's shell does, and returns its Popen. Output goes to a file, so a
        child that keeps it open never blocks the test."""
        script = os.path.join(self.dir, "job.sh")
        with open(script, "w", encoding="utf-8", newline="\n") as f:
            f.write(command + "\n")
        env = dict(os.environ, CLAUDE_CONFIG_DIR=ROOT, TEMP=self.tmp, TMP=self.tmp, TMPDIR=self.tmp)
        env["PATH"] = os.pathsep.join(list(path_front) + [os.path.dirname(sys.executable), os.environ.get("PATH", "")])
        out = open(os.path.join(self.dir, "out.txt"), "wb")
        self.addCleanup(out.close)
        proc = subprocess.Popen([self.bash, self.posix(script)], cwd=ROOT, env=env, stdin=subprocess.DEVNULL,
                                stdout=out, stderr=subprocess.STDOUT)
        self.procs.append(proc)
        return proc

    def output(self):
        with open(os.path.join(self.dir, "out.txt"), "rb") as f:
            return f.read().decode("utf-8", "replace")

    def stub_python_folder(self, marker=None):
        """A folder whose python and python3 exit 1, so the keeper cannot start. With marker, each stub first writes a
        line to that file, so a case can tell that a stub ran."""
        stubs = os.path.join(self.dir, "stubs")
        os.makedirs(stubs)
        for name in ("python", "python3"):
            path = os.path.join(stubs, name)
            touch = "echo stub-ran >> %s\n" % shlex.quote(self.posix(marker)) if marker else ""
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write("#!/bin/sh\n" + touch + "exit 1\n")
            os.chmod(path, 0o755)
        return stubs

    def test_ending_the_launcher_alone_ends_every_child(self):
        # Ends Git's bin\bash.exe launcher, not the shell it started: the keeper waits on the launcher too.
        rewritten = self.hook_rewrite(self.original("hold"))
        self.assertIsNotNone(rewritten, "the hook rewrote no background command on nt: no keeper prefix")
        proc = self.start_shell(rewritten)
        self.assertTrue(wait_for(self.pids_written), "the rewritten command never started its child")
        parent, child = self.read_pids()
        self.assertTrue(pid_alive(parent) and pid_alive(child), "scope: a child is not alive before the stop")
        proc.kill()  # TerminateProcess on the Git launcher alone, no /T
        proc.wait(timeout=WAIT_BOUND)
        wait_for(lambda: not pid_alive(parent) and not pid_alive(child))
        self.assertFalse(pid_alive(parent), "the python parent survived the death of its Git launcher")
        self.assertFalse(pid_alive(child), "the python child survived the death of its Git launcher")
        self.assertEqual(os.listdir(self.tmp), [], "the rewritten job wrote a file under TEMP")

    def test_ending_the_real_shell_alone_ends_every_child(self):
        # The shell writes its own Windows pid first (/proc/$$/winpid, the pid the keeper gets). The case ends that
        # process, the child of the Git launcher, and not the launcher. The keeper joins the shell to its job, so
        # ending the shell alone must end every child; without that join, the children outlive the shell.
        shellpid = os.path.join(self.dir, "shellpid.txt")
        original = "cat /proc/$$/winpid > %s\n%s" % (shlex.quote(self.posix(shellpid)), self.original("hold"))
        rewritten = self.hook_rewrite(original) or original
        proc = self.start_shell(rewritten)
        self.assertTrue(wait_for(self.pids_written), "the command never started its child")
        parent, child = self.read_pids()
        self.assertTrue(wait_for(lambda: os.path.exists(shellpid) and os.path.getsize(shellpid) > 0), "the shell never wrote its pid")
        with open(shellpid, encoding="utf-8") as f:
            shell = int(f.read().strip())
        self.pids.append(shell)
        _rows, kids, _err = load_helper().win_process_table()
        self.assertIn(str(shell), kids.get(str(proc.pid), []), "scope: the real shell is not the child of its Git launcher")
        self.assertTrue(pid_alive(shell) and pid_alive(parent) and pid_alive(child),
                        "scope: the shell or a child is not alive before the stop")
        os.kill(shell, signal.SIGTERM)  # TerminateProcess on the real shell alone, no /T
        wait_for(lambda: not pid_alive(shell) and not pid_alive(parent) and not pid_alive(child))
        self.assertFalse(pid_alive(parent), "the python parent survived the death of its real shell")
        self.assertFalse(pid_alive(child), "the python child survived the death of its real shell")
        self.assertEqual(os.listdir(self.tmp), [], "the rewritten job wrote a file under TEMP")

    def test_a_stub_python_first_on_path_still_ends_every_child(self):
        # The rewrite must run the hook's own interpreter, not `python` from PATH. The stub is first on PATH and
        # exits at once; the working python is behind it. The marker says a stub ran (the cause of a red).
        rewritten = self.hook_rewrite(self.original("hold"))
        self.assertIsNotNone(rewritten, "the hook rewrote no background command on nt: no keeper prefix")
        marker = os.path.join(self.dir, "stub-ran.txt")
        proc = self.start_shell(rewritten, path_front=(self.stub_python_folder(marker),))
        self.assertTrue(wait_for(self.pids_written), "the rewritten command never started its child")
        parent, child = self.read_pids()
        self.assertTrue(pid_alive(parent) and pid_alive(child), "scope: a child is not alive before the stop")
        self.assertFalse(os.path.exists(marker), "the rewrite ran `python` from PATH (a stub), not the hook's own interpreter")
        proc.kill()  # TerminateProcess on the Git launcher alone, as the launcher case does
        proc.wait(timeout=WAIT_BOUND)
        wait_for(lambda: not pid_alive(parent) and not pid_alive(child))
        self.assertFalse(pid_alive(parent), "the python parent survived its shell: no keeper joined the shell to its job")
        self.assertFalse(pid_alive(child), "the python child survived its shell: no keeper joined the shell to its job")

    def test_release_then_quick_exit_keeps_a_daemon(self):
        # Holds on main too: with no keeper the command runs unchanged, and nothing ends the daemon.
        proc = self.start_shell(self.hook_rewrite(self.original("daemon")) or self.original("daemon"))
        self.assertTrue(wait_for(self.pids_written), "the command never started its child")
        parent, child = self.read_pids()
        code = proc.wait(timeout=WAIT_BOUND)
        self.assertEqual(code, 0, "the shell's return code is not the original's")
        self.assertTrue(held_alive(child), "the daemon died with its shell after a normal exit with release")

    def test_a_failed_keeper_runs_the_original_and_keeps_its_return_code(self):
        # Holds on main too: with no keeper the original runs unchanged. The control runs the hook's output when it has one.
        command = self.hook_rewrite("echo ran; exit 7") or "echo ran; exit 7"
        proc = self.start_shell(command, path_front=(self.stub_python_folder(),))
        code = proc.wait(timeout=WAIT_BOUND)
        self.assertIn("ran", self.output(), "the original did not run after the keeper failed to start")
        self.assertEqual(code, 7, "the original's return code was not kept after the keeper failed")
        # The keeper is given a pid that does not exist: it prints an error and exits, and the original still runs.
        rewritten = self.hook_rewrite("echo ran; exit 7")
        self.assertIsNotNone(rewritten, "scope: the hook rewrote no background command on nt")
        self.assertFalse(pid_alive(BAD_PID), "scope: the bad pid %d is alive" % BAD_PID)
        command, named = re.subn(r"\$\(cat /proc/\$\$/winpid\)", str(BAD_PID), rewritten)
        self.assertEqual(named, 1, "scope: the rewrite names the shell's pid %d times, want once" % named)
        proc = self.start_shell(command)
        code = proc.wait(timeout=WAIT_BOUND)
        self.assertIn("ran", self.output(), "the original did not run after the keeper got a pid that does not exist")
        self.assertEqual(code, 7, "the original's return code was not kept after the keeper got a pid that does not exist")

    def test_the_hook_writes_no_file_on_nt(self):
        # Holds on main too: a non-posix background call makes no file under TEMP. The job makes its own files when it runs.
        self.hook_rewrite("echo hi")
        self.assertEqual(os.listdir(self.tmp), [], "the hook wrote a file under TEMP on nt")

    def test_a_keeper_killed_mid_run_kills_nothing(self):
        shell = self.start_shell(self.original("hold"))
        self.assertTrue(wait_for(self.pids_written), "the shell never started its child")
        parent, child = self.read_pids()
        keeper = subprocess.Popen([sys.executable, KEEPER, "--shell-job", str(shell.pid)], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        self.procs.append(keeper)
        ready = read_line_bounded(keeper.stdout)
        self.assertTrue(ready.startswith("ready"), "the keeper printed no ready line: %r" % ready)
        self.assertTrue(pid_alive(child), "scope: the child is not alive before the keeper is killed")
        keeper.kill()  # TerminateProcess on the keeper alone
        keeper.wait(timeout=WAIT_BOUND)
        self.assertTrue(held_alive(shell.pid), "the shell died when its keeper was killed")
        self.assertTrue(held_alive(parent), "the python parent died when its keeper was killed")
        self.assertTrue(held_alive(child), "the python child died when its keeper was killed")
        self.assertEqual(os.listdir(self.tmp), [], "the keeper wrote a file under TEMP")


class HangStopCall(unittest.TestCase):
    """run_until_hang is the call a caller that watches its own child makes under the hang stop (decision hang-stop). The child
    sleeps 60 s, so a stop that never fires reads as a failed assert, not a stall."""

    def setUp(self):
        self.h = load_helper()

    def test_a_child_silent_and_idle_past_its_hang_stop_is_stopped_as_a_hang(self):
        code, _out, stopped = self.h.run_until_hang([sys.executable, "-c", "import time; time.sleep(60)"], hang=1)
        self.assertTrue(stopped, "a child silent and idle for 1 s was not stopped as a hang")
        self.assertEqual(code, self.h.HANG_EXIT, "a hang stop ends the tree with exit %d, not %r" % (self.h.HANG_EXIT, code))

    def test_a_child_whose_lines_only_repeat_past_its_hang_stop_is_stopped_as_a_hang(self):
        child = "import time\nfor _ in range(40):\n    print('waiting', flush=True)\n    time.sleep(0.5)\nprint('END-MARK')"
        code, out, stopped = self.h.run_until_hang([sys.executable, "-c", child], hang=4)
        self.assertTrue(stopped, "a child that printed only one line for over 4 s was not stopped as a hang: %r" % out)
        self.assertEqual(code, self.h.HANG_EXIT, "a hang stop ends the tree with exit %d, not %r" % (self.h.HANG_EXIT, code))
        self.assertNotIn("END-MARK", out, "the child ran to its end before the stop")

    @unittest.skipUnless(hasattr(os, "killpg"), "POSIX only: Windows forwards no signal")
    def test_a_signal_sent_to_the_caller_during_the_call_still_ends_the_caller(self):
        # the call's own child sends the signal, so it cannot arrive before the call has started
        child = "import os, signal, time; time.sleep(1); os.kill(os.getppid(), signal.SIGTERM); time.sleep(60)"
        code = ("import sys; sys.path.insert(0, %r); import _nowindow\n"
                "_nowindow.run_until_hang([sys.executable, '-c', %r], hang=600)\n"
                "print('the caller went on')\n" % (os.path.dirname(os.path.abspath(__file__)), child))
        done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
        self.assertEqual(done.returncode, -signal.SIGTERM, "the caller was not ended by its signal: %r" % (done.stdout + done.stderr,))

    def _load_verdict_in_a_tree_copy(self, prelude=""):
        """Runs load_verdict() in a child over a copy of the tree, after `prelude` (`tree` and `hooks` name the copy)."""
        # The install test copies bin/ whole, so a cache folder the load leaves there fails it. A copy of the tree, and a
        # child with no Python cache setting of its own or its build's, so no setting can hide the write.
        tree = os.path.realpath(tempfile.mkdtemp(dir=_test_temp.run_folder()))
        for rel in ("hooks/_nowindow.py", "hooks/git_bash.py", "hooks/shared_names.py", "hooks/utf8_streams.py",
                    "hooks/launch_guard.py", "bin/verdict"):
            os.makedirs(os.path.join(tree, os.path.dirname(rel)), exist_ok=True)
            shutil.copy(os.path.join(ROOT, rel), os.path.join(tree, rel))
        child = ("import os, sys; sys.pycache_prefix = None; tree = %r; hooks = os.path.join(tree, 'hooks'); sys.path.insert(0, hooks)\n"
                 "%s"
                 "import _nowindow\n"
                 "before = sys.dont_write_bytecode\n"
                 "_nowindow.load_verdict()\n"
                 "print(before, sys.dont_write_bytecode)\n" % (tree, prelude))
        env = {k: v for k, v in os.environ.items() if k not in ("PYTHONDONTWRITEBYTECODE", "PYTHONPYCACHEPREFIX")}
        done = subprocess.run([sys.executable, "-c", child], capture_output=True, text=True, env=env)
        self.assertEqual(done.returncode, 0, "the load failed: %r" % (done.stderr,))
        return tree, done.stdout.split()

    def test_loading_verdict_writes_no_bytecode_into_the_tree(self):
        tree, flags = self._load_verdict_in_a_tree_copy()
        self.assertFalse(os.path.exists(os.path.join(tree, "bin", "__pycache__")), "load_verdict left bin/__pycache__ in the tree")
        self.assertEqual(flags, ["False", "False"], "load_verdict changed sys.dont_write_bytecode")

    def test_loading_verdict_under_the_guard_launcher_writes_no_bytecode_into_bin(self):
        # launch_guard.cached_code patches get_code on the loader class, and that get_code writes the cache with
        # py_compile, so a loader subclass that only refuses the write is never asked.
        tree, _ = self._load_verdict_in_a_tree_copy(
            "import launch_guard\n"
            "assert launch_guard.cached_code(os.path.join(hooks, 'launch_guard.py'), tree) is not None\n")
        self.assertTrue(os.path.exists(os.path.join(tree, "hooks", "__pycache__")), "the launcher's loader patch wrote no cache at all")
        self.assertFalse(os.path.exists(os.path.join(tree, "bin", "__pycache__")), "load_verdict under the launcher left bin/__pycache__ in the tree")

    def test_hang_seconds_default_reads_the_environment_and_falls_back_to_the_default(self):
        with mock.patch.dict(os.environ, {"VERDICT_HANG_SECONDS": "7"}):
            self.assertEqual(self.h.hang_seconds_default(), 7, "VERDICT_HANG_SECONDS=7 does not set the hang stop to 7 s")
        with mock.patch.dict(os.environ):
            os.environ.pop("VERDICT_HANG_SECONDS", None)
            self.assertEqual(self.h.hang_seconds_default(), self.h.HANG_SECONDS_DEFAULT,
                             "with no VERDICT_HANG_SECONDS the hang stop is not the default %d s" % self.h.HANG_SECONDS_DEFAULT)


SILENT = "import time; time.sleep(20)"  # no output and no CPU; exit 0 if it is left to end


@contextlib.contextmanager
def silent_starts(nowindow, hit=lambda argv: True):
    """A silent child for a caller of `nowindow.run` only (decision hang-stop). Each start that `hit(argv)` picks runs SILENT in its
    place, with its `hang` or, with no `hang`, its `timeout` cut to 1 s. Every other start, and the process table reads of the stop
    itself, run as given. -> the list of how each picked start ended: the exception's type name, or "returned". For a child at
    run_until_hang or Popen, or one that answers late, use silent_child (testing/silent_child.py)."""
    real, ends = nowindow.run, []

    def run(argv, *args, **kwargs):
        if os.path.basename(str(argv[0])) in ("ps", "taskkill") or not hit(argv):
            return real(argv, *args, **kwargs)
        kwargs["hang" if kwargs.get("hang") else "timeout"] = 1
        try:
            done = real([sys.executable, "-c", SILENT], *args, **kwargs)
        except BaseException as exc:
            ends.append(type(exc).__name__)
            raise
        ends.append("returned")
        return done

    with mock.patch.object(nowindow, "run", run):
        yield ends


def assert_stopped_as_hung(case, ends):
    case.assertTrue(ends, "scope: the caller started no child that the stand-in picked")
    for end in ends:
        case.assertIn("hung", end.lower(), "the silent child was not ended by the hang stop: the call ended as %r" % end)


class HangStopRun(unittest.TestCase):
    """run(..., hang=N) (decision hang-stop): a child with no output and no CPU for N seconds is stopped with its tree."""

    def setUp(self):
        self.h = load_helper()
        self.tmp = tempfile.mkdtemp(prefix="nowindow-hang-", dir=_test_temp.run_folder())
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def outcome(self, code, **kwargs):
        """(result, None) or (None, the exception) of one run of the Python `code` through the helper."""
        try:
            return self.h.run([sys.executable, "-c", code], **kwargs), None
        except Exception as exc:
            return None, exc

    def done(self, code, **kwargs):
        result, exc = self.outcome(code, **kwargs)
        if exc is not None:
            self.fail("run(..., %s) raised %r, want a finished child" % (", ".join(sorted(kwargs)), exc))
        return result

    @unittest.skipIf(os.name == "nt", "Windows reads its process table from win_process_table, not from ps")
    def test_a_path_with_no_ps_still_reads_the_process_table(self):
        if not os.path.exists("/bin/ps"):
            self.skipTest("this host has no /bin/ps")
        me = str(os.getpid())
        self.assertIn(me, self.h.proc_table()[0], "control: the table lacks the caller under the normal PATH")
        with mock.patch.dict(os.environ, {"PATH": self.tmp}):
            self.assertIsNone(shutil.which("ps"), "scope: the PATH still finds a ps")
            rows, _kids, note = self.h.proc_table()
        self.assertIn(me, rows, "a PATH with no ps left the process table without the caller: %r" % note)

    @unittest.skipIf(os.name == "nt", "Windows reads its process table from win_process_table, not from ps")
    def test_a_fallback_ps_that_cannot_start_gives_no_row_and_the_note(self):
        with mock.patch.dict(os.environ, {"PATH": self.tmp}), mock.patch.object(self.h, "run", side_effect=FileNotFoundError()):
            rows, kids, note = self.h.proc_table()
        self.assertEqual((rows, kids), ({}, {}), "the text of a ps that did not start was read as process rows")
        self.assertTrue(note.startswith(self.h.PS_DOWN), "a ps that did not start left no note: %r" % note)

    def assert_hung(self, exc):
        self.assertIsInstance(exc, subprocess.TimeoutExpired, "a silent idle child did not end as a TimeoutExpired: %r" % (exc,))
        self.assertIn("hung", type(exc).__name__.lower(), "the exception's type name does not say hung: %s" % type(exc).__name__)

    def prints(self, body, rounds):
        """run() with hang=4 and both streams captured, over `rounds` rounds of `body` half a second apart. In `body`, `word` is new
        each round. N is 4: repeats must be at most N / 2 apart, seen at wakes 1 s apart. -> (result, None) or (None, the exception)."""
        code = ("import sys, time\nfor i in range(%d):\n    word = chr(ord('g') + i // 10) + chr(ord('g') + i %% 10)\n"
                "    %s\n    time.sleep(0.5)\nprint('END-MARK')" % (rounds, body))
        return self.outcome(code, capture_output=True, text=True, hang=4)

    def test_one_line_repeating_on_either_stream_is_stopped(self):
        for stream in ("stdout", "stderr"):
            with self.subTest(prints_on=stream):
                result, exc = self.prints("print('waiting', file=sys.%s, flush=True)" % stream, 40)
                self.assertIsNone(result, "a child repeating one line on %s ran to its end" % stream)
                self.assert_hung(exc)
                self.assertIn("repeated", exc.words, "the stop on %s is not the repeat stop: %r" % (stream, exc.words))

    def test_new_lines_on_both_streams_in_turn_are_not_stopped(self):
        result, exc = self.prints("print('step ' + word, file=sys.stdout if i % 2 else sys.stderr, flush=True)", 24)
        self.assertIsNone(exc, "distinct lines across stdout and stderr were stopped: %r" % (exc,))
        self.assertIn("END-MARK", result.stdout, "the child did not reach its end")

    def test_repeats_on_one_stream_beside_new_lines_on_the_other_are_not_stopped(self):
        for repeating, fresh in (("stdout", "stderr"), ("stderr", "stdout")):
            with self.subTest(repeats_on=repeating):
                body = "print('waiting', file=sys.%s, flush=True); print('step ' + word, file=sys.%s, flush=True)" % (repeating, fresh)
                result, exc = self.prints(body, 24)
                self.assertIsNone(exc, "new lines on %s did not keep a child repeating on %s: %r" % (fresh, repeating, exc))
                self.assertIn("END-MARK", result.stdout, "the child did not reach its end")

    def test_a_silent_idle_child_raises_a_hung_timeout(self):
        # control: with no hang=, a timeout is still the plain TimeoutExpired of today
        _, plain = self.outcome(SILENT, capture_output=True, timeout=0.5)
        self.assertIs(type(plain), subprocess.TimeoutExpired, "control: a timeout with no hang= did not raise plain TimeoutExpired: %r" % (plain,))
        _, exc = self.outcome(SILENT, capture_output=True, hang=1)
        self.assert_hung(exc)

    def test_a_hung_stop_ends_the_grandchild_too(self):
        note = os.path.join(self.tmp, "grandchild.pid")
        code = ("import subprocess, sys, time\n"
                "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(20)'], stdin=subprocess.DEVNULL,\n"
                "                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)\n"
                "open(%r, 'w').write(str(child.pid))\n"
                "time.sleep(20)\n" % note)
        _, exc = self.outcome(code, capture_output=True, hang=1)
        self.assert_hung(exc)
        with open(note) as handle:
            grandchild = int(handle.read())
        self.assertTrue(wait_for(lambda: not pid_alive(grandchild), 10), "the hung child's own child was left running")

    def test_a_busy_silent_child_is_not_cut(self):
        code = "import time\nt = time.monotonic()\nwhile time.monotonic() - t < 4: pass\nprint('done')"
        self.assertEqual(self.done(code, capture_output=True, text=True, hang=1).stdout, "done\n", "the busy child did not finish")

    def test_an_idle_child_that_keeps_printing_is_not_cut(self):
        for stream in ("stdout", "stderr"):
            with self.subTest(prints_on=stream):
                code = "import sys, time\nfor i in range(16):\n    print(i, file=sys.%s, flush=True)\n    time.sleep(0.25)" % stream
                result = self.done(code, capture_output=True, text=True, hang=1)
                self.assertEqual(getattr(result, stream).split(), [str(i) for i in range(16)], "the printing child lost lines")

    def test_hang_takes_the_place_of_timeout(self):
        result = self.done("import time; time.sleep(2); print('done')", capture_output=True, text=True, hang=30, timeout=0.5)
        self.assertEqual(result.stdout, "done\n", "timeout= still cut a call that gave hang=")

    def test_hang_keeps_the_other_arguments_as_run_has_them(self):
        code = ("import os, sys\n"
                "sys.stdout.buffer.write(b'out %s %s ' % (os.path.basename(os.getcwd()).encode(), os.environ['HANG_PIN'].encode()))\n"
                "sys.stdout.buffer.write(sys.stdin.buffer.read() + b'\\r\\n\\xc3\\xa9')\n"
                "sys.stderr.write('err'); sys.exit(3)")
        env = dict(os.environ, HANG_PIN="pinned")
        forms = {"bytes": {"input": b"in"}, "text": {"input": "in", "text": True, "errors": "replace"},
                 "encoding": {"input": "in", "encoding": "utf-8"}}
        for name, form in forms.items():
            with self.subTest(form=name):
                kwargs = dict(form, capture_output=True, env=env, cwd=self.tmp)
                today = self.done(code, **kwargs)
                self.assertEqual(today.returncode, 3, "control: the child did not run: %r" % (today,))
                got = self.done(code, hang=30, **kwargs)
                self.assertEqual((got.returncode, got.stdout, got.stderr), (today.returncode, today.stdout, today.stderr))
                _, exc = self.outcome(code, hang=30, check=True, **kwargs)
                self.assertIsInstance(exc, subprocess.CalledProcessError, "check=True did not raise on exit 3: %r" % (exc,))
                self.assertEqual((exc.returncode, exc.output, exc.stderr), (3, today.stdout, today.stderr))
        with self.subTest(form="no capture"):
            got = self.done("pass", hang=30)
            self.assertEqual((got.returncode, got.stdout, got.stderr), (0, None, None))


READ_ROW = "hook-read-silence-seconds"  # the row of hooks/limits.json that holds the silence window of a read inside a hook

# A stand-in for git. STAND_MODE is "silent" (idle, no output), "busy" (CPU, no output) or "printing" (idle, one line each 0.25 s).
# Left alone it runs STAND_SECONDS, then answers STAND_OUT with exit STAND_EXIT. The shallow probe is answered
# at once. STAND_MODE "enospc" fails as git does on a full disk, but only while its stdout is a file: on a pipe it answers.
STAND_GIT = """
import os, stat, sys, time
if "--is-shallow-repository" in sys.argv:
    print("false")
    sys.exit(0)
mode, seconds = os.environ["STAND_MODE"], float(os.environ["STAND_SECONDS"])
end = time.monotonic() + seconds
while time.monotonic() < end:
    if mode == "busy":
        continue
    time.sleep(0.25 if mode == "printing" else seconds)
    if mode == "printing":
        print(flush=True)
if mode == "enospc" and stat.S_ISREG(os.fstat(1).st_mode):
    sys.stderr.write("fatal: write failure on standard output: No space left on device\\n")
    sys.exit(128)
sys.stdout.write(os.environ.get("STAND_OUT", ""))
sys.exit(int(os.environ.get("STAND_EXIT", "0")))
"""


class HookReadHang(unittest.TestCase):
    """A git_reads read inside a hook is stopped on silence, at the window of READ_ROW, never on total time (decision hang-stop)."""

    SILENT_SECONDS = 7  # well past the patched window, and under the 10 s total-time cap, so an uncut read still answers
    SHA = "a" * 40

    def setUp(self):
        import git_reads
        import guard_merge
        import limits
        self.reads, self.guard, self.limits = git_reads, guard_merge, limits
        self.tmp = tempfile.mkdtemp(prefix="hook-read-", dir=_test_temp.run_folder())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.stand = os.path.join(self.tmp, "stand_git.py")
        with open(self.stand, "w") as handle:
            handle.write(STAND_GIT)

    @contextlib.contextmanager
    def git_is(self, mode, seconds, code=0, out="", window=1):
        """Each `git` start runs the stand-in (mode "real": the real git), and READ_ROW holds `window` seconds. -> the list of git starts."""
        with open(self.limits.limits_path(), encoding="utf-8") as handle:
            data = json.load(handle)
        owners = next(r for r in data["rows"] if r.get("source_kind") == "owner-ruling")  # a valid row to remold
        data["rows"] = [r for r in data["rows"] if r["id"] != READ_ROW] + [dict(owners, id=READ_ROW, value=window)]
        patched = os.path.join(self.tmp, "limits.json")
        with open(patched, "w", encoding="utf-8") as handle:
            json.dump(data, handle)
        stand, starts = self.stand, []

        class StandIn(subprocess.Popen):
            def __init__(self, args, *rest, **kwargs):
                if isinstance(args, list) and args[:1] == ["git"]:
                    starts.append(args)
                    if mode != "real":
                        args = [sys.executable, stand, *args[1:]]
                super().__init__(args, *rest, **kwargs)

        env = {"STAND_MODE": mode, "STAND_SECONDS": str(seconds), "STAND_EXIT": str(code), "STAND_OUT": out}
        with mock.patch.dict(os.environ, env), mock.patch.object(subprocess, "Popen", StandIn), \
                mock.patch.object(self.limits, "limits_path", lambda: patched):
            yield starts

    def rewritten(self):
        return self.guard._rewritten(self.tmp, "origin/lane", "origin/lane", "HEAD")

    def landed(self):
        return self.guard._desktop_branch_landed({"branch": "lane", "cwd": self.tmp})

    def test_the_window_is_the_owners_60_seconds(self):
        row = next((r for r in self.limits.rows() if r["id"] == READ_ROW), None)
        self.assertIsNotNone(row, "hooks/limits.json holds no row %s" % READ_ROW)
        self.assertEqual((row["value"], row["unit"], row["source_kind"]), (60, "s", "owner-ruling"))
        self.assertIn("20:10", row["source"], "the row's source does not cite the owner's ruling")

    def test_a_silent_git_reads_as_unknown_at_the_guards_two_ancestry_reads(self):
        # exit 1 is "not an ancestor" and exit 0 is "ancestor": an uncut read answers True at both sites, an unknown one False
        for name, site, code in (("rewritten", self.rewritten, 1), ("desktop landed", self.landed, 0)):
            with self.subTest(site=name), self.git_is("silent", self.SILENT_SECONDS, code=code):
                self.assertIs(site(), False, "the silent read was waited out, not stopped as unknown")

    def test_a_silent_git_is_stopped_in_each_form_of_read(self):
        line = "%s commit 1\n" % self.SHA
        with self.subTest(read="plain"), self.git_is("silent", self.SILENT_SECONDS, out="x\n"):
            self.assertIsNone(self.reads._git(self.tmp, "status"), "the silent read was waited out")
        with self.subTest(read="stdin"), self.git_is("silent", self.SILENT_SECONDS, out=line):
            self.assertEqual(self.reads.held_commits(self.tmp, [self.SHA]), [], "the silent --stdin read was waited out")
        with self.subTest(read="env"), self.git_is("silent", self.SILENT_SECONDS, out="%s\trefs/heads/x\n" % self.SHA):
            self.assertIsNone(self.reads.ls_remote_heads(self.tmp, "origin"), "the silent ls-remote was waited out")
        with self.subTest(read="ancestry cause"), self.git_is("silent", self.SILENT_SECONDS):
            answer, cause = self.reads.branch_ancestry(self.tmp, "base", "tip")
            self.assertIsNone(answer, "the silent ancestry read was waited out")
            self.assertIn("1 s", cause, "the cause does not name the window that stopped the read")

    def test_a_busy_or_printing_git_is_not_cut(self):
        for mode in ("busy", "printing"):
            for name, site, code in (("rewritten", self.rewritten, 1), ("desktop landed", self.landed, 0)):
                with self.subTest(git=mode, site=name), self.git_is(mode, 4, code=code):
                    self.assertIs(site(), True, "a %s git was cut before it answered" % mode)

    def test_a_full_disk_leaves_a_default_window_read_on_the_pipe_read(self):
        # the hang stop needs a temp file: a disk that refuses one must not blind the reads the recovery sweep needs
        full = OSError(28, "No space left on device")
        forms = (("in a hook", contextlib.nullcontext, {}), ("outside a hook", functools.partial(self.reads.reads_bounded, hang=600), {}),
                 ("explicit hang=", contextlib.nullcontext, {"hang": 600}))
        for where, bound, named in forms:
            with self.subTest(where=where), bound(), mock.patch.object(tempfile, "TemporaryFile", side_effect=full), \
                    mock.patch.object(self.reads._nowindow, "run", wraps=self.reads._nowindow.run) as run:
                self.assert_pipe_read(self.reads._git(self.tmp, "--version", **named), run)

    def assert_pipe_read(self, got, run, out="git version"):
        """`got` is git's answer, and the last read through `run` was the pipe read on its old bound."""
        self.assertIsNotNone(got, "a full disk left the git read with no answer")
        self.assertEqual(got.returncode, 0, "the failed read was handed back, stderr %r" % got.stderr)
        self.assertIn(out, got.stdout)
        kwargs = run.call_args.kwargs
        self.assertEqual((kwargs.get("timeout"), kwargs.get("hang")), (10, None),
                         "the fallback read does not keep the pipe read's old 10 s bound")

    FORMS = (("default window", {}), ("explicit hang=", {"hang": 600}))

    def test_a_git_that_cannot_write_its_temp_file_is_read_again_on_pipes(self):
        # a temp file that opens and then takes no write: git exits 128, and its `fatal:` line cannot be written either
        empty = os.path.join(self.tmp, "read-only")
        open(empty, "wb").close()

        def read_only(*args, **kwargs):
            return open(empty, "rb", buffering=0)

        for form, named in self.FORMS:
            with self.subTest(read=form), self.git_is("real", 0, window=30) as starts, \
                    mock.patch.object(tempfile, "TemporaryFile", read_only), \
                    mock.patch.object(self.reads._nowindow, "run", wraps=self.reads._nowindow.run) as run:
                self.assert_pipe_read(self.reads._git(self.tmp, "--version", **named), run)
                self.assertEqual(len(starts), 2, "git did not run exactly once on the file and once on pipes")

    def test_a_git_that_reports_no_space_left_is_read_again_on_pipes(self):
        for form, named in self.FORMS:
            with self.subTest(read=form), self.git_is("enospc", 0, out="ok\n", window=30) as starts, \
                    mock.patch.object(self.reads._nowindow, "run", wraps=self.reads._nowindow.run) as run:
                self.assert_pipe_read(self.reads._git(self.tmp, "status", **named), run, out="ok")
                self.assertEqual(len(starts), 2, "git did not run exactly once on the file and once on pipes")

    def test_a_git_that_fails_on_its_own_runs_once(self):
        nowhere = os.path.join(self.tmp, "none")
        cases = (("a fatal: 128", ("--git-dir=" + nowhere, "rev-parse", "HEAD"), 128, "fatal:"),
                 ("a silent exit 1", ("config", "--file", nowhere, "--get", "no.such"), 1, ""))
        for name, args, code, words in cases:
            for form, named in self.FORMS:
                with self.subTest(exit=name, read=form), self.git_is("real", 0, window=30) as starts:
                    got = self.reads._git(self.tmp, *args, **named)
                    self.assertEqual(got and got.returncode, code, "git's own answer did not reach the caller")
                    self.assertIn(words, got.stderr)
                    self.assertEqual(len(starts), 1, "git's own failure was read a second time")

    def test_a_named_hang_read_with_no_bin_verdict_is_read_on_pipes(self):
        with mock.patch.object(self.reads._nowindow, "VERDICT_PATH", os.path.join(self.tmp, "no-verdict")), \
                mock.patch.object(self.reads._nowindow, "run", wraps=self.reads._nowindow.run) as run:
            got = self.reads._git(self.tmp, "--version", hang=600)
            self.assertIsNotNone(got, "a copy of hooks/ with no bin/verdict left the named hang= read with no answer")
            self.assert_pipe_read(got, run)

    def test_reads_bounded_gives_its_bound_to_a_read_that_names_none_and_only_inside_the_block(self):
        with self.git_is("silent", 4, out="x\n"):
            for name, bound in (("no argument: the total-time cap", {}), ("hang=", {"hang": 30})):
                with self.subTest(bound=name), self.reads.reads_bounded(**bound):
                    self.assertIsNotNone(self.reads._git(self.tmp, "status"), "the hook window cut a read inside the block")
            self.assertIsNone(self.reads._git(self.tmp, "status"), "the block's bound outlived the block")

    def test_the_merge_tools_janitor_reads_outlast_the_hook_window(self):
        spec = importlib.util.spec_from_file_location("merge_for_hook_reads", os.path.join(ROOT, "merge", "merge.py"))
        merge = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(merge)
        with mock.patch.object(sys, "path", [os.path.join(ROOT, "janitor")] + sys.path):
            import sweep
        window = 37  # no default of any bound, so only hang_seconds_default can supply it

        def read():
            self.reads._git(self.tmp, "status")

        def safe_sweep():
            with mock.patch.object(sweep, "sweep_repo", lambda *a, **k: read() or {}), \
                    mock.patch.object(sweep, "default_restore_log_path", lambda: os.path.join(self.tmp, "restore.jsonl")):
                merge.run_safe_sweep(self.tmp)

        def held_tree():
            with mock.patch.object(sweep, "parse_worktree_list", lambda root: read() or []), \
                    mock.patch.object(merge, "say", lambda *a, **k: None):
                merge.remove_held_tree(self.tmp, "lane", os.path.join(self.tmp, "held"), "HEAD")

        for name, run in (("run_safe_sweep", safe_sweep), ("remove_held_tree", held_tree)):
            with self.subTest(entry=name), self.git_is("silent", 0), mock.patch.object(sys, "path", list(sys.path)), \
                    mock.patch.object(merge._nowindow, "hang_seconds_default", return_value=window), \
                    mock.patch.object(self.reads._nowindow, "run", wraps=self.reads._nowindow.run) as started:
                run()
                self.assertEqual(started.call_count, 1, "scope: the entry point reads git once")
                self.assertEqual(started.call_args.kwargs.get("hang"), window, "a janitor read of the merge tool does not take the long hang stop")

    def test_a_caller_that_passes_its_own_hang_keeps_it(self):
        helper = load_helper()
        with self.git_is("silent", 4):
            got = self.reads.branch_ancestry(self.tmp, "base", "tip", hang=helper.hang_seconds_default())
        self.assertEqual(got, (True, ""), "the hook window cut a caller that gave its own hang=")


class PidRunning(unittest.TestCase):
    """_nowindow.pid_running(pid): True, False, or None when the read proves nothing."""

    PID = 4242

    def read(self, pid):
        pid_running = getattr(load_helper(), "pid_running", None)
        self.assertIsNotNone(pid_running, "hooks/_nowindow.py has no pid_running: there is no one answer to read")
        return pid_running(pid)

    def test_on_windows_only_error_87_and_a_read_exit_code_prove_a_pid_gone(self):
        for label, answer, expected in (
                ("error 87, no such process", {"opened": False, "error": 87}, False),
                ("error 5, access denied", {"opened": False, "error": 5}, True),
                ("another open error", {"opened": False, "error": 31}, None),
                ("a failed exit-code read", {"opened": True, "exit_read_fails": True}, None),
                ("still active", {"opened": True, "exit_code": 259}, True),
                ("exited", {"opened": True, "exit_code": 0}, False)):
            with self.subTest(label), fake_kernel32.faked_windows(fake_kernel32.FakeKernel32(**answer)) as kernel:
                got = self.read(self.PID)
                self.assertEqual(kernel.asked, [self.PID], "scope: the faked OpenProcess was never asked for this pid")
                self.assertIs(got, expected, "%s read %r, expected %r" % (label, got, expected))

    def test_on_posix_only_no_such_process_proves_a_pid_gone(self):
        for label, error, expected in (
                ("the signal is taken", None, True),
                ("no such process", ProcessLookupError(), False),
                ("another user's process", PermissionError(), True),
                ("another OS error", OSError(errno.EINVAL, "odd"), None),
                ("a pid too big for the call", OverflowError(), None)):
            with self.subTest(label), fake_kernel32.faked_posix(mock.Mock(side_effect=error)):
                got = self.read(self.PID)
                self.assertIs(got, expected, "%s read %r, expected %r" % (label, got, expected))

    def test_a_pid_of_zero_or_less_is_unknown_and_never_signalled(self):
        for pid in (0, -1):
            kill = mock.Mock()
            with self.subTest(pid=pid), fake_kernel32.faked_posix(kill):
                self.assertIsNone(self.read(pid), "pid %d read as a process" % pid)
                self.assertEqual(kill.call_args_list, [], "pid %d was signalled: it names a process group" % pid)

    def test_this_system_reads_its_own_process_as_running_and_an_ended_child_as_gone(self):
        """No fake: the Linux and Windows CI legs run this against their own process table."""
        self.assertIs(self.read(os.getpid()), True, "this running process does not read as running")
        child = subprocess.Popen([sys.executable, "-c", "pass"])
        child.wait()
        self.assertIs(self.read(child.pid), False, "an ended, waited-for child does not read as gone")


# The PowerShell argument shapes, ported from the excel-ui-kit's tests/test_launch.py (POWERSHELL_SHAPES). Each row:
# (label, the argument the caller passes, {"win32": ..., "posix": ...}): the argument the helper must hand subprocess on
# Windows, and on every other platform. -WindowStyle Hidden goes on Windows only: PowerShell 7 on Linux and macOS rejects
# it ("Parameter -WindowStyle is not implemented on this platform"). A string command gets its flags inside the text, so
# its expected text is split into words. The kit's holds_flags reading has no row here: the helper has no such function,
# and each expected argument shows the same reading of the caller's flags.
PS_FULL_PATH = r"C:\Windows\System32\WindowsPowerShell\v1.0\POWERSHELL.EXE"
PS_PLATFORMS = (("win32", True), ("posix", False))  # (the expected key, on_platform's windows flag)
PS_SHAPES = (
    ("bare program", ["powershell"],
     {"win32": ["powershell", "-NonInteractive", "-WindowStyle", "Hidden"],
      "posix": ["powershell", "-NonInteractive"]}),
    ("long flags before -File", ["powershell.exe", "-NonInteractive", "-WindowStyle", "Hidden", "-File", "x.ps1"],
     {"win32": ["powershell.exe", "-NonInteractive", "-WindowStyle", "Hidden", "-File", "x.ps1"],
      "posix": ["powershell.exe", "-NonInteractive", "-WindowStyle", "Hidden", "-File", "x.ps1"]}),
    ("short prefixes before -c", ["pwsh", "-noni", "-win", "hidden", "-c", "Get-Date"],
     {"win32": ["pwsh", "-noni", "-win", "hidden", "-c", "Get-Date"],
      "posix": ["pwsh", "-noni", "-win", "hidden", "-c", "Get-Date"]}),
    ("pwsh by Linux path, no flags", ["/usr/bin/pwsh", "-c", "x"],
     {"win32": ["/usr/bin/pwsh", "-NonInteractive", "-WindowStyle", "Hidden", "-c", "x"],
      "posix": ["/usr/bin/pwsh", "-NonInteractive", "-c", "x"]}),
    ("flags after -Command are script text", ["powershell", "-NonInteractive", "-Command", "-WindowStyle", "Hidden"],
     {"win32": ["powershell", "-WindowStyle", "Hidden", "-NonInteractive", "-Command", "-WindowStyle", "Hidden"],
      "posix": ["powershell", "-NonInteractive", "-Command", "-WindowStyle", "Hidden"]}),
    ("flags after -File are script arguments", ["powershell", "-File", "x.ps1", "-NonInteractive"],
     {"win32": ["powershell", "-NonInteractive", "-WindowStyle", "Hidden", "-File", "x.ps1", "-NonInteractive"],
      "posix": ["powershell", "-NonInteractive", "-File", "x.ps1", "-NonInteractive"]}),
    ("-EncodedCommand ends the options", ["powershell", "-EncodedCommand", "SQBFAFgA"],
     {"win32": ["powershell", "-NonInteractive", "-WindowStyle", "Hidden", "-EncodedCommand", "SQBFAFgA"],
      "posix": ["powershell", "-NonInteractive", "-EncodedCommand", "SQBFAFgA"]}),
    ("-w with a window style", ["powershell", "-w", "hidden", "-c", "x"],
     {"win32": ["powershell", "-NonInteractive", "-w", "hidden", "-c", "x"],
      "posix": ["powershell", "-NonInteractive", "-w", "hidden", "-c", "x"]}),
    ("-WindowStyle with a colon value", ["powershell", "-WindowStyle:Normal", "-File", "x"],
     {"win32": ["powershell", "-NonInteractive", "-WindowStyle:Normal", "-File", "x"],
      "posix": ["powershell", "-NonInteractive", "-WindowStyle:Normal", "-File", "x"]}),
    ("caller's -WindowStyle Normal stays", ["powershell", "-WindowStyle", "Normal", "-File", "x.ps1"],
     {"win32": ["powershell", "-NonInteractive", "-WindowStyle", "Normal", "-File", "x.ps1"],
      "posix": ["powershell", "-NonInteractive", "-WindowStyle", "Normal", "-File", "x.ps1"]}),
    ("slash options", ["powershell", "/NonInteractive", "/File", "x.ps1"],
     {"win32": ["powershell", "-WindowStyle", "Hidden", "/NonInteractive", "/File", "x.ps1"],
      "posix": ["powershell", "/NonInteractive", "/File", "x.ps1"]}),
    ("an option with a value before -File", ["powershell", "-ExecutionPolicy", "Bypass", "-File", "x.ps1"],
     {"win32": ["powershell", "-NonInteractive", "-WindowStyle", "Hidden", "-ExecutionPolicy", "Bypass", "-File", "x.ps1"],
      "posix": ["powershell", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", "x.ps1"]}),
    ("full path, upper-case .EXE", [PS_FULL_PATH, "-c", "x"],
     {"win32": [PS_FULL_PATH, "-NonInteractive", "-WindowStyle", "Hidden", "-c", "x"],
      "posix": [PS_FULL_PATH, "-NonInteractive", "-c", "x"]}),
    ("string command", 'powershell -Command "Get-Date"',
     {"win32": ["powershell", "-NonInteractive", "-WindowStyle", "Hidden", "-Command", '"Get-Date"'],
      "posix": ["powershell", "-NonInteractive", "-Command", '"Get-Date"']}),
)


class PowerShellStarts(unittest.TestCase):
    """A PowerShell start through the helper gets -NonInteractive on every platform and -WindowStyle Hidden on Windows only,
    each only when the caller has not passed it. Each row runs on both platforms: on_platform patches the platform for each
    call, so the win32 and posix expectations are both checked on any host. The argument the helper hands subprocess is read
    from a patched subprocess function, one per wrapper."""

    def setUp(self):
        self.h = load_helper()

    def started(self, wrapper, args, windows, **kw):
        with on_platform(windows), mock.patch.object(subprocess, wrapper) as fake:
            getattr(self.h, wrapper)(args, **kw)
        return fake.call_args.args[0]

    def test_each_shape_gets_its_hidden_flags_through_every_wrapper(self):
        for label, args, expected in PS_SHAPES:
            for key, windows in PS_PLATFORMS:
                for wrapper in WRAPPERS:
                    with self.subTest(shape=label, platform=key, wrapper=wrapper):
                        got = self.started(wrapper, args, windows)
                        if isinstance(got, str):
                            got = got.split()
                        self.assertEqual(got, expected[key],
                                         "the helper's %s gave the %s shape the wrong argument on %s" % (wrapper, label, key))

    def test_a_string_command_with_shell_true_keeps_the_flags_before_command(self):
        for key, windows in PS_PLATFORMS:
            with self.subTest(platform=key):
                got = self.started("run", 'powershell -Command "Get-Date"', windows, shell=True)
                self.assertIsInstance(got, str, "the helper changed a string command to %s on %s" % (type(got).__name__, key))
                words = got.split()
                self.assertIn("-NonInteractive", words, "the helper added no -NonInteractive to a string PowerShell command on %s" % key)
                self.assertLess(words.index("-NonInteractive"), words.index("-Command"),
                                "the helper put -NonInteractive after -Command on %s" % key)
                if windows:
                    self.assertIn("-WindowStyle", words, "the helper added no -WindowStyle to a string PowerShell command on win32")
                    self.assertLess(words.index("-WindowStyle"), words.index("-Command"),
                                    "the helper put the hidden flags after -Command, where they reach the script")
                else:
                    self.assertNotIn("-WindowStyle", words,
                                     "the helper added -WindowStyle to a string PowerShell command on %s, which rejects it" % key)

    def test_a_non_powershell_start_comes_back_as_it_came(self):  # control
        for key, windows in PS_PLATFORMS:
            for args in (["git", "status"], "git status"):
                for wrapper in WRAPPERS:
                    with self.subTest(platform=key, args=args, wrapper=wrapper):
                        self.assertEqual(self.started(wrapper, args, windows), args,
                                         "the helper changed a non-PowerShell start on %s" % key)

    def test_the_callers_list_is_never_changed(self):  # control
        for label, args, _ in PS_SHAPES:
            if isinstance(args, str):
                continue
            for key, windows in PS_PLATFORMS:
                for wrapper in WRAPPERS:
                    with self.subTest(shape=label, platform=key, wrapper=wrapper):
                        before = list(args)
                        self.started(wrapper, args, windows)
                        self.assertEqual(args, before, "the helper changed the caller's list in the %s shape on %s" % (label, key))


if __name__ == "__main__":
    unittest.main()
