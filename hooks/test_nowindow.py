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
- Elsewhere the wrapper adds no creationflags key. The kwargs reach subprocess unchanged.
"""
import ast
import contextlib
import importlib.util
import os
import signal
import stat
import subprocess
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)  # hooks/_nowindow.py imports git_bash by name
sys.path.append(os.path.join(ROOT, "lint"))  # appended: a module already in sys.modules wins
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)
import guard_paths  # noqa: E402  is_test_rel, the one home of what a test path is (hooks/guard_paths.py)

HELPER_PATH = os.path.join(HERE, "_nowindow.py")
CREATE_NO_WINDOW = 0x08000000
CREATE_NEW_PROCESS_GROUP = 0x00000200
DETACHED_PROCESS = 0x00000008
WRAPPERS = ("run", "Popen", "call", "check_call", "check_output")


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


if __name__ == "__main__":
    unittest.main()
