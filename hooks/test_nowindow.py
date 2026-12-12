#!/usr/bin/env python3
"""Unit suite for the no-window helper, hooks/_nowindow.py. Run: python3 hooks/test_nowindow.py -v

Pins the contract that lint/test_no_window_spawn.py relies on:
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


def repo_python_files(root):
    """-> the non-test .py files under `root`, repo-relative with forward slashes. A filesystem walk, not git ls-files: a red run's copy has no .git."""
    found = []
    for folder, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for f in files:
            rel = os.path.relpath(os.path.join(folder, f), root).replace(os.sep, "/")
            if f.endswith(".py") and not guard_paths.is_test_rel(rel):
                found.append(rel)
    return sorted(found)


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
    (decision bare-bash-on-windows-can-resolve-to-the-wsl-stub). The scan parses each file with ast, so a string or a comment is never a call."""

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
    """True while the Windows process `pid` runs. It reads the process's exit code and sends it no signal."""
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
