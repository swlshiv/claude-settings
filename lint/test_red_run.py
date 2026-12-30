#!/usr/bin/env python3
"""Cases for bin/red-run, the copy of an old commit that a test-author runs its new tests in. Standard library only.

    python3 lint/test_red_run.py

Each case builds a fixture repo under this run's folder, then runs the command with that repo as its cwd. The
export takes the commit's tree from the caller's repo, so the fixture's commits are the only source a case reads.

RED_RUN_UNDER_TEST overrides the module path. A stub run points it at lint/red_run_stub_test.py, which exits 0 and
prints nothing, so each case fails on its own assert and not on a missing file. Each case first asserts that its
test command ran in a copy (the probe's report or marker), so a case whose subject did not run cannot pass.

The contract these cases read:
  - `bin/red-run <commit> [--add <path>]... [--replace <path> <old> <new>]... [--cwd <path>] -- <test cmd>`, run from the caller's repo.
  - The test command runs in a copy at <TMPDIR>/claude-settings-test-temp/<pid>-<uuid>. Each case sets TMPDIR to a
    folder beside its fixture repo, never inside it.
  - `--link <path>` (read from the cwd, a folder of the caller's checkout) puts a link to that folder at the same path in the copy: a symlink, else a junction on Windows,
    never a copy of its files. The end of the run (a pass, a fail, TERM) removes the link and never the folder. A path that is no folder of the checkout, or that the copy already holds, exits 2 and names it.
  - A bare test command (no path separator) is resolved by _nowindow.resolve_program: a `.cmd` shim on PATH, and Git's bash, not the System32 WSL launcher.
  - `--cwd <path>` (read from the repo root, `.` for the copy root, given once) runs the test command in that folder of the copy; outside the repo or missing from it, exit 2 and name it.
  - The output names the class of the run as one word: pass, assert, build, crash or timeout (mutate_shared classify_run).
  - Exit 2 for a commit that does not exist, for a missing `--`, for a --replace whose old text is missing (STALE), for
    a test command that cannot start, and for an --add of a path with a newline in its name, which also names that path. That call prints one verdict line, and leaves no copy.
  - The exit codes of a pass and of a fail are not read here.
  - A signal to red-run (TERM, HUP or INT) removes the copy and stops the child.
"""
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import _test_git  # noqa: E402,F401  test-run signing opt-out (lint/_test_git.py)
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)
sys.path.insert(0, os.path.join(HERE, "..", "testing"))
import proc_fixture  # noqa: E402  the one home of the process waits and kills (testing/proc_fixture.py)
import tracked_tree  # noqa: E402  copies and removes trees (testing/tracked_tree.py)
import pin_files  # noqa: E402  the one import walk (hooks/pin_files.py)

MODULE = os.path.abspath(os.environ.get("RED_RUN_UNDER_TEST") or os.path.join(HERE, "..", "bin", "red-run"))
HANG_CAP = 120  # a hang guard, far above any one case
RUN_FOLDER_RE = re.compile(r"[0-9]+-[0-9a-f]{32}")
BAD_SHA = "deadbeef" * 5  # no commit of any fixture has this sha
WIDGET_OLD = "def widget():\n    return 1\n"
WIDGET_NEW = "def widget():\n    return 2\n"
ONLY_IN_HEAD = "def head_only():\n    return 3\n"
NEW_TEST = "def test_new():\n    assert True\n"  # a test file the caller has not committed
# The probe runs in the copy. It writes its cwd, its pid, the paths it reads and the .git folders it finds up the tree.
PROBE = (
    "import json, os, sys\n"
    "out, paths = sys.argv[1], sys.argv[2:]\n"
    "here = os.getcwd()\n"
    "git, above = [], here\n"
    "while True:\n"
    "    if os.path.lexists(os.path.join(above, '.git')):\n"
    "        git.append(above)\n"
    "    parent = os.path.dirname(above)\n"
    "    if parent == above:\n"
    "        break\n"
    "    above = parent\n"
    "files = {}\n"
    "for rel in paths:\n"
    "    files[rel] = None\n"
    "    if os.path.isfile(rel):\n"
    "        with open(rel, encoding='utf-8') as handle:\n"
    "            files[rel] = handle.read()\n"
    "with open(out, 'w', encoding='utf-8') as handle:\n"
    "    json.dump({'pid': os.getpid(), 'cwd': here, 'files': files, 'git': git}, handle)\n"
)
# The stop probe writes its pid and cwd by a rename, so a reader never sees half of it. Then it blocks, passes or fails.
MARK = (
    "import json, os, sys, threading\n"
    "out, mode = sys.argv[1], sys.argv[2]\n"
    "with open(out + '.part', 'w', encoding='utf-8') as handle:\n"
    "    json.dump({'pid': os.getpid(), 'cwd': os.getcwd()}, handle)\n"
    "os.replace(out + '.part', out)\n"
    "if mode == 'block':\n"
    "    threading.Event().wait()\n"
    "if mode == 'fail':\n"
    "    print('FAIL: probe')\n"
    "    sys.exit(1)\n"
)
# The link probe runs in the copy. It reports the folder it was given (what a link shows: its real folder, its files, a .bin link), then by MODE passes,
# or fails.
LINK_PROBE = (
    "import json, os, sys\n"
    "out, rel, mode = sys.argv[1], sys.argv[2], sys.argv[3]\n"
    "files = sorted(os.path.relpath(os.path.join(root, name), rel).replace(os.sep, '/') for root, _, names in os.walk(rel) for name in names)\n"
    "tool = os.path.join(rel, '.bin', 'tool')\n"
    "attrs = getattr(os.lstat(rel), 'st_file_attributes', 0)\n"
    "report = {'pid': os.getpid(), 'cwd': os.getcwd(), 'files': files, 'real': os.path.realpath(rel), 'islink': os.path.islink(rel),\n"
    "          'reparse': bool(attrs & 0x400), 'bin_link': os.path.islink(tool), 'bin_target': os.readlink(tool).replace(os.sep, '/') if os.path.islink(tool) else None}\n"
    "with open(out + '.part', 'w', encoding='utf-8') as handle:\n"
    "    json.dump(report, handle)\n"
    "os.replace(out + '.part', out)\n"
    "if mode == 'fail':\n"
    "    print('FAIL: probe')\n"
    "    sys.exit(1)\n"
    "if mode == 'swap':\n"
    "    os.unlink(rel) if os.path.islink(rel) else os.rmdir(rel)\n"
    "    os.makedirs(rel)\n"
    "    open(os.path.join(rel, 'kept.txt'), 'w').write('a real folder where the link was')\n"
)
FORCE_JUNCTION = (  # a sitecustomize: this process cannot make a symlink, as a Windows user without the right
    "import os\n"
    "def _refuse(*args, **kwargs):\n"
    "    raise OSError(1314, 'A required privilege is not held by the client')\n"
    "os.symlink = _refuse\n"
)
DEP_FILES = ["pkg/index.js", "pkg/lib/deep.js", ".bin/tool"]  # what make_dep builds, as the link probe lists it
CRASH_CODE = 'raise RuntimeError("boom")'
FAIL_CODE = 'import sys\nprint("FAIL: probe")\nsys.exit(1)'
PASS_CODE = 'print("green")'
# The verdict line bin/red-run prints last: `red-run <sha7>: <class>`. A class word anywhere else in the output is the child's, not the verdict.
VERDICT_LINE = re.compile(r"^red-run [0-9a-f]{7,}: (pass|assert|build|crash|timeout)$", re.M)


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def run_env(tmp):
    """The environment of red-run and of the fixture's git. Git's own variables are stripped, so the caller's repo is
    the one the fixture names. TMPDIR is this case's folder, so the copies land there."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k != "RED_RUN_UNDER_TEST"}
    env.update(TMPDIR=tmp, TMP=tmp, TEMP=tmp, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull)
    return _test_git.apply(env)


def git(repo, env, *args):
    done = subprocess.run(["git", "-C", repo, "-c", "user.name=test", "-c", "user.email=test@example.com",
                           "-c", "core.autocrlf=false", *args], check=True, capture_output=True, text=True, env=env)
    return done.stdout


def commit(repo, env, files, message):
    for rel, text in files.items():
        write(os.path.join(repo, rel), text)
    git(repo, env, "add", "-A")
    git(repo, env, "commit", "-q", "-m", message)


def fixture_repo(repo, env):
    """The caller's repo: the old commit, then a HEAD that changes the widget and adds a file. Returns the old sha."""
    os.makedirs(repo)
    git(repo, env, "init", "-q", "-b", "main")
    commit(repo, env, {"src/widgets.py": WIDGET_OLD}, "old widget")
    old = git(repo, env, "rev-parse", "HEAD").strip()
    commit(repo, env, {"src/widgets.py": WIDGET_NEW, "src/only_in_head.py": ONLY_IN_HEAD}, "new widget")
    return old


def verdict_classes(out):
    """The class word of each verdict line in OUT, in order."""
    return VERDICT_LINE.findall(out)


def reap(proc):
    if proc.poll() is None:
        proc.kill()
        proc.wait(timeout=HANG_CAP)


RUN_FOLDER = None


def setUpModule():
    global RUN_FOLDER
    RUN_FOLDER = _test_temp.run_folder()


def tearDownModule():
    if RUN_FOLDER and os.path.isdir(RUN_FOLDER):
        tracked_tree.rm_tree(RUN_FOLDER)  # test-temp-standard: teardown removes the run folder


class RedRunFixture(unittest.TestCase):
    """One fixture repo per case, and the shared steps: the red-run call, the probe's scope check, and the run folders."""

    def setUp(self):
        self.case = tempfile.mkdtemp(dir=RUN_FOLDER)
        self.repo = os.path.join(self.case, "repo")
        self.tmp = os.path.join(self.case, "tmp")  # TMPDIR of the run: a sibling of the repo
        self.outs = os.path.join(self.case, "out")
        for folder in (self.tmp, self.outs):
            os.makedirs(folder)
        self.temp_root = os.path.join(self.tmp, "claude-settings-test-temp")
        self.env = run_env(self.tmp)
        self.old = fixture_repo(self.repo, self.env)

    def red_run(self, *args, cwd=None, env=None):
        """Run bin/red-run with ARGS from the repo root, or from CWD when a case names a folder of the caller's checkout, with ENV when a case changes it."""
        done = subprocess.run([sys.executable, MODULE, *args], cwd=cwd or self.repo, env=env or self.env,
                              stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=HANG_CAP)
        return done.returncode, done.stdout + done.stderr

    def probe(self, name, *paths):
        """The test command that writes the probe's report to outs/<name>, then reads each of PATHS in the copy."""
        return [sys.executable, "-c", PROBE, os.path.join(self.outs, name), *paths]

    def make_dep(self, name="node_modules"):
        """An untracked dependency folder in the caller's checkout, with a `.bin` link inside it (a symlink, as npm makes). Returns its path."""
        dep = os.path.join(self.repo, name)
        write(os.path.join(dep, "pkg", "index.js"), "module.exports = 1;\n")
        write(os.path.join(dep, "pkg", "lib", "deep.js"), "module.exports = 2;\n")
        os.makedirs(os.path.join(dep, ".bin"))
        try:
            os.symlink("../pkg/index.js", os.path.join(dep, ".bin", "tool"))
        except (OSError, NotImplementedError) as exc:
            self.skipTest("this account cannot make a symlink for the .bin link: %s" % exc)
        return dep

    def snapshot(self, dep):
        """Every entry under DEP as {relative path: its bytes, its link target, or a folder mark}: equal before and after means the run left it whole."""
        seen = {}
        for root, dirs, names in os.walk(dep):
            for name in dirs + names:
                path = os.path.join(root, name)
                rel = os.path.relpath(path, dep).replace(os.sep, "/")
                if os.path.islink(path):
                    seen[rel] = ("link", os.readlink(path).replace(os.sep, "/"))
                elif os.path.isdir(path):
                    seen[rel] = ("dir",)
                else:
                    with open(path, "rb") as handle:
                        seen[rel] = ("file", handle.read())
        return seen

    def link_run(self, name, mode, env=None):
        """red-run with `--link node_modules` running the link probe in MODE. Returns (exit code, output)."""
        return self.red_run(self.old, "--link", "node_modules", "--",
                            sys.executable, "-c", LINK_PROBE, os.path.join(self.outs, name), "node_modules", mode, env=env)

    def scoped_report(self, name, sub=""):
        """The report that the test command wrote. The first assert of each case: no report means no test command ran
        in a copy, so the case's subject never ran. The report must come from a run folder under the temp root, and the
        command ran in SUB, a folder of that run folder ("" for the copy root, a --cwd folder otherwise)."""
        path = os.path.join(self.outs, name)
        self.assertTrue(os.path.isfile(path), "no test command ran in a copy: no report was written")
        with open(path, encoding="utf-8") as handle:
            report = json.load(handle)
        rel = os.path.relpath(os.path.realpath(report["cwd"]), os.path.realpath(self.temp_root))
        self.assertFalse(rel.startswith(os.pardir) or os.path.isabs(rel),
                         "the test command ran outside the temp root's run folders, in %s" % report["cwd"])
        run, _, inside = rel.partition(os.sep)
        self.assertIsNotNone(RUN_FOLDER_RE.fullmatch(run), "the copy is not named <pid>-<uuid>: %s" % report["cwd"])
        self.assertEqual(os.path.normpath(inside), os.path.normpath(sub),
                         "the test command ran in %s of its copy, want %s" % (inside or "the copy root", sub or "the copy root"))
        return report

    def run_folders(self):
        if not os.path.isdir(self.temp_root):
            return []
        return [name for name in os.listdir(self.temp_root)
                if RUN_FOLDER_RE.fullmatch(name) and os.path.isdir(os.path.join(self.temp_root, name))]

    def status(self):
        return git(self.repo, self.env, "status", "--porcelain")

    def assertVerdict(self, out, want, cause):
        """OUT holds one verdict line and its class is WANT. Each failure names one cause: no single line, or another class."""
        classes = verdict_classes(out)
        self.assertEqual(len(classes), 1, "%s: %d verdict lines, want 1" % (cause, len(classes)))
        self.assertEqual(classes[0], want, "%s: the verdict line reads %s, want %s" % (cause, classes[0], want))


class RedRunCopyCases(RedRunFixture):
    """What the copy holds, and what the command does to the copy and to the caller's checkout."""

    def test_the_copy_holds_the_commit_tree_not_head(self):
        self.red_run(self.old, "--", *self.probe("tree.json", "src/widgets.py", "src/only_in_head.py"))
        report = self.scoped_report("tree.json")
        self.assertEqual(report["files"]["src/widgets.py"], WIDGET_OLD, "the copy holds HEAD's widget, not the commit's")
        self.assertIsNone(report["files"]["src/only_in_head.py"], "the copy holds a file that only HEAD has")

    def test_add_puts_the_callers_file_at_the_same_path(self):
        write(os.path.join(self.repo, "tests", "test_new.py"), NEW_TEST)
        self.red_run(self.old, "--add", "tests/test_new.py", "--", *self.probe("add.json", "tests/test_new.py"))
        report = self.scoped_report("add.json")
        self.assertEqual(report["files"]["tests/test_new.py"], NEW_TEST, "--add did not put the caller's file in the copy")

    @unittest.skipUnless(shutil.which("node"), "node is not on PATH")
    def test_a_node_test_run_is_classed_by_its_own_reporter(self):
        """`node --test` prints no FAIL line, so a failed assertion read as `crash` and could be no red. A throw stays a crash."""
        for name, body, want in (("assert", "assert.strictEqual(1, 2)", "assert"), ("throw", "{ throw new Error('boom') }", "crash")):
            with self.subTest(name=name):
                rel = "tests/%s.test.mjs" % name
                write(os.path.join(self.repo, *rel.split("/")),
                      "import test from 'node:test';\nimport assert from 'node:assert';\ntest('one', () => %s);\n" % body)
                _rc, out = self.red_run(self.old, "--add", rel, "--", "node", "--test", rel)
                self.assertIn("one", out, "scope: node did not run the test: " + out)
                self.assertVerdict(out, want, "a node --test run that ends red on %s" % name)

    def test_the_copy_has_no_git_in_it_or_above(self):
        self.red_run(self.old, "--", *self.probe("git.json"))
        report = self.scoped_report("git.json")
        self.assertEqual(report["git"], [], "a .git sits in or above the copy: %s" % report["git"])

    def test_replace_mutates_the_copy_and_not_the_callers_checkout(self):
        self.red_run(self.old, "--replace", "src/widgets.py", "return 1", "return 7",
                     "--", *self.probe("replace.json", "src/widgets.py"))
        report = self.scoped_report("replace.json")
        self.assertEqual(report["files"]["src/widgets.py"], "def widget():\n    return 7\n",
                         "--replace did not mutate the copy")
        self.assertEqual(self.status(), "", "--replace left the caller's checkout changed")

    def test_replace_with_missing_old_text_exits_2_as_stale(self):
        rc, out = self.red_run(self.old, "--replace", "src/widgets.py", "return 99", "return 7",
                               "--", *self.probe("stale.json", "src/widgets.py"))
        self.assertEqual(rc, 2, "a --replace whose old text is missing exited %d, want 2" % rc)
        self.assertIn("STALE", out, "a --replace whose old text is missing named no STALE")

    def test_a_crashing_child_reads_as_crash(self):
        _, out = self.red_run(self.old, "--", sys.executable, "-c", CRASH_CODE)
        self.assertVerdict(out, "crash", "a child that raised an error")

    def test_a_failing_child_reads_as_assert(self):
        _, out = self.red_run(self.old, "--", sys.executable, "-c", FAIL_CODE)
        self.assertVerdict(out, "assert", "a child that printed a FAIL line")

    def test_a_cp1252_pipe_still_gets_a_childs_check_mark_as_utf8(self):
        """The child writes UTF-8 bytes; red-run decodes them and must print them on a cp1252 pipe without raising."""
        env = dict(self.env, PYTHONIOENCODING="cp1252")
        env.pop("PYTHONUTF8", None)
        code = "import sys; sys.stdout.buffer.write('\\u2714 ok\\n'.encode('utf-8'))"
        done = subprocess.run([sys.executable, MODULE, self.old, "--", sys.executable, "-c", code], cwd=self.repo, env=env,
                              stdin=subprocess.DEVNULL, capture_output=True, timeout=HANG_CAP)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("\u2714 ok".encode("utf-8"), done.stdout)

    def test_a_childs_crlf_lines_reach_the_caller_with_one_carriage_return(self):
        """The child writes CRLF line ends, as a Windows program does. Red-run prints the text through a text-mode stdout, which
        turns each LF into CRLF again on Windows, so a CRLF kept in the text reached the caller as CR CR LF."""
        code = "import sys; sys.stdout.buffer.write(b'first\\r\\nsecond\\r\\n')"
        done = subprocess.run([sys.executable, MODULE, self.old, "--", sys.executable, "-c", code], cwd=self.repo, env=self.env,
                              stdin=subprocess.DEVNULL, capture_output=True, timeout=HANG_CAP)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn(b"first", done.stdout)
        self.assertNotIn(b"\r\r\n", done.stdout, "a child's CRLF line end reached the caller as CR CR LF")

    def test_a_passing_child_reads_as_pass(self):
        _, out = self.red_run(self.old, "--", sys.executable, "-c", PASS_CODE)
        self.assertVerdict(out, "pass", "a child that exits 0")

    def assertCwdRuns(self, cwd, sub, caller=""):
        """`--cwd CWD`, called from the caller's folder CALLER (a repo folder, "" for the root), runs the test command in
        the copy's folder SUB ("." for the copy root). CWD is read from the repo root, never from CALLER."""
        rc, out = self.red_run(self.old, "--cwd", cwd, "--", *self.probe("cwd.json"),
                               cwd=os.path.join(self.repo, caller))
        self.assertEqual(rc, 0, "--cwd %s from %s was refused, exit %d, so no test command ran: %s" % (cwd, caller or ".", rc, out))
        self.scoped_report("cwd.json", sub)

    def test_cwd_runs_the_test_command_in_that_folder_of_the_copy(self):
        self.assertCwdRuns("src", "src")

    def test_cwd_is_read_from_the_repo_root_not_the_callers_folder(self):
        self.assertCwdRuns("src", "src", caller="src")

    def test_cwd_dot_from_the_repo_root_runs_in_the_copy_root(self):
        self.assertCwdRuns(".", ".")

    def test_cwd_dot_from_a_subfolder_runs_in_the_copy_root(self):
        self.assertCwdRuns(".", ".", caller="src")


class RedRunBadCallCases(RedRunFixture):
    """A call that is refused leaves no run folder behind."""

    def test_a_commit_that_does_not_exist_exits_2_and_leaves_no_folder(self):
        rc, _ = self.red_run(BAD_SHA, "--", *self.probe("bad.json"))
        self.assertEqual(rc, 2, "a commit that does not exist exited %d, want 2" % rc)
        self.assertEqual(self.run_folders(), [], "a commit that does not exist left a run folder")

    def test_a_missing_dashdash_exits_2_and_leaves_no_folder(self):
        rc, _ = self.red_run(self.old, *self.probe("nodash.json"))
        self.assertEqual(rc, 2, "a call with no `--` exited %d, want 2" % rc)
        self.assertEqual(self.run_folders(), [], "a call with no `--` left a run folder")

    def test_a_command_that_cannot_start_exits_2_with_one_verdict_line_and_leaves_no_folder(self):
        rc, out = self.red_run("HEAD", "--", "no-such-test-runner-xyz")
        self.assertEqual(rc, 2, "a test command that cannot start exited %d, want 2" % rc)
        self.assertNotIn("Traceback (most recent call last)", out, "a test command that cannot start printed a traceback")
        lines = verdict_classes(out)
        self.assertEqual(len(lines), 1, "a test command that cannot start printed %d verdict lines, want 1" % len(lines))
        self.assertEqual(self.run_folders(), [], "a test command that cannot start left a run folder")

    def test_an_add_of_a_path_with_a_newline_exits_2_and_names_the_path(self):
        path = os.path.join(self.repo, "src", "two\nlines.py")
        try:
            write(path, "x = 1\n")
        except OSError as exc:
            self.skipTest("the file system refuses a newline in a name: %s" % exc)
        self.assertTrue(os.path.isfile(path), "the fixture wrote no file with a newline in its name")
        rc, out = self.red_run(self.old, "--add", "src/two\nlines.py", "--", sys.executable, "-c", "pass")
        self.assertEqual(rc, 2, "an --add of a path with a newline exited %d, want 2: %s" % (rc, out))
        self.assertNotIn("Traceback (most recent call last)", out, "an --add of a path with a newline printed a traceback: %s" % out)
        self.assertIn("src/two", out, "the refusal names no part of the path: %s" % out)

    def assertCallRefused(self, names, *flags):
        """A call with FLAGS before `--` is a bad call: exit 2, the refusal names NAMES, no verdict line (no test command
        ran), and no run folder is left behind."""
        label = " ".join(flags)
        rc, out = self.red_run(self.old, *flags, "--", *self.probe("cwd.json"))
        self.assertEqual(rc, 2, "%s exited %d, want 2: %s" % (label, rc, out))
        self.assertNotIn("Traceback (most recent call last)", out, "%s printed a traceback: %s" % (label, out))
        self.assertIn(names, out, "the refusal of %s names no %s: %s" % (label, names, out))
        self.assertEqual(verdict_classes(out), [], "%s printed a verdict line, so a test command started" % label)
        self.assertEqual(self.run_folders(), [], "%s left a run folder" % label)

    def test_a_cwd_above_the_repo_exits_2_and_names_the_path(self):
        self.assertCallRefused("../out", "--cwd", "../out")

    def test_an_absolute_cwd_outside_the_repo_exits_2_and_names_the_path(self):
        self.assertCallRefused(self.outs, "--cwd", self.outs)

    def test_a_cwd_the_copy_lacks_exits_2_and_names_the_path(self):
        write(os.path.join(self.repo, "fresh_dir", "a.py"), "a = 1\n")  # in the checkout, not in the commit's tree
        self.assertCallRefused("fresh_dir", "--cwd", "fresh_dir")

    def test_a_link_of_a_path_that_is_not_there_exits_2_and_names_the_path(self):
        self.assertCallRefused("no_such_modules", "--link", "no_such_modules")

    def test_a_link_of_a_path_the_copy_already_holds_exits_2_and_says_so(self):
        self.assertCallRefused("already in the copy", "--link", "src")  # src is tracked: the commit's tree puts it in the copy

    def test_a_second_cwd_exits_2_and_names_it(self):
        self.assertCallRefused("given once", "--cwd", "src", "--cwd", "src")


class RedRunLinkCases(RedRunFixture):
    """--link: the folder shows in the copy as a link, and the end of the run removes the link and never the folder."""

    def assertLinked(self, report, dep, how):
        """The probe saw DEP's files through a link (HOW) to DEP itself, so the copy holds no copy of them."""
        self.assertEqual(report["files"], sorted(DEP_FILES), "the copy's node_modules lists other files than the caller's folder (%s)" % how)
        self.assertEqual(os.path.normcase(report["real"]), os.path.normcase(os.path.realpath(dep)),
                         "the copy's node_modules is not a link to the caller's folder: it resolves to %s" % report["real"])

    def assertWholeAfter(self, report, dep, before, how):
        self.assertFalse(os.path.exists(report["cwd"]), "the copy survived a run that ended with %s" % how)
        self.assertEqual(self.snapshot(dep), before, "the run that ended with %s changed the caller's folder: its files are not all there" % how)

    def test_link_puts_the_folder_in_the_copy_as_a_link_and_keeps_its_bin_link(self):
        dep = self.make_dep()
        rc, out = self.link_run("link.json", "pass")
        self.assertEqual(rc, 0, "--link of a folder of the checkout exited %d, so no test command ran: %s" % (rc, out))
        report = self.scoped_report("link.json")
        self.assertLinked(report, dep, "a pass")
        self.assertTrue(report["bin_link"], "the .bin link inside the linked folder is not a link in the copy")
        self.assertEqual(report["bin_target"], "../pkg/index.js", "the .bin link in the copy points at %s" % report["bin_target"])

    def run_to_end(self, mode):
        dep = self.make_dep()
        before = self.snapshot(dep)
        rc, out = self.link_run("end-%s.json" % mode, mode)
        self.assertNotEqual(rc, 2, "--link was refused, so no test command ran: %s" % out)
        report = self.scoped_report("end-%s.json" % mode)
        self.assertLinked(report, dep, mode)
        self.assertWholeAfter(report, dep, before, mode)

    def test_a_passing_run_leaves_the_linked_folder_whole(self):
        self.run_to_end("pass")

    def test_a_failing_run_leaves_the_linked_folder_whole(self):
        self.run_to_end("fail")

    def assertWriteUnderLinkRefused(self, write_flags, path):
        """A --add or --replace (WRITE_FLAGS) of PATH, a path under the --link folder, exits 2 naming PATH, in either order of the two
        flags, and the caller's real folder stays byte-identical: a write through the link would rewrite the caller's file."""
        dep = self.make_dep()
        before = self.snapshot(dep)
        for order, flags in (("link first", ["--link", "node_modules", *write_flags]), ("link last", [*write_flags, "--link", "node_modules"])):
            rc, out = self.red_run(self.old, *flags, "--", *self.probe("under.json"))
            self.assertEqual(rc, 2, "%s of %s (%s) exited %d, want 2: %s" % (write_flags[0], path, order, rc, out))
            self.assertIn(path, out, "the refusal (%s) names no %s: %s" % (order, path, out))
            self.assertEqual(self.snapshot(dep), before, "%s of %s (%s) changed the caller's real folder" % (write_flags[0], path, order))

    def test_a_replace_under_a_link_exits_2_and_leaves_the_real_folder_whole(self):
        path = "node_modules/pkg/index.js"
        self.assertWriteUnderLinkRefused(["--replace", path, "module.exports = 1", "module.exports = 9"], path)

    def test_an_add_under_a_link_exits_2_and_leaves_the_real_folder_whole(self):
        path = "node_modules/pkg"
        self.assertWriteUnderLinkRefused(["--add", path], path)

    def test_an_add_of_a_sibling_that_only_shares_the_link_name_prefix_is_not_refused(self):
        self.make_dep()
        write(os.path.join(self.repo, "node_modules_extra", "x.js"), "extra\n")  # a sibling folder: not under node_modules
        rc, out = self.red_run(self.old, "--link", "node_modules", "--add", "node_modules_extra/x.js", "--",
                               *self.probe("sibling.json", "node_modules_extra/x.js"))
        self.assertEqual(rc, 0, "an --add of node_modules_extra/x.js beside a --link of node_modules exited %d, want 0: %s" % (rc, out))
        report = self.scoped_report("sibling.json")
        self.assertEqual(report["files"]["node_modules_extra/x.js"], "extra\n", "the sibling file did not reach the copy")

    def test_the_copy_is_kept_and_its_path_printed_when_a_link_will_not_go(self):
        dep = self.make_dep()
        before = self.snapshot(dep)
        rc, out = self.link_run("swap.json", "swap")  # the test command swaps the link for a real folder: unlink_dir cannot remove it
        self.assertNotEqual(rc, 2, "--link was refused, so no test command ran: %s" % out)
        report = self.scoped_report("swap.json")
        self.assertTrue(os.path.isdir(report["cwd"]), "the copy was removed although a link in it did not go: %s" % out)
        self.assertTrue(os.path.isfile(os.path.join(report["cwd"], "node_modules", "kept.txt")),
                        "the kept copy lacks the probe's swap, so the case did not reach its subject")
        self.assertIn(os.path.basename(report["cwd"]), out, "the run printed no path of the kept copy: %s" % out)
        self.assertEqual(self.snapshot(dep), before, "the caller's folder changed")

    @unittest.skipUnless(os.name == "nt", "a junction is the Windows fallback of a symlink; off Windows a failed symlink is a failed --link")
    def test_a_junction_stands_in_when_the_symlink_is_refused(self):
        dep = self.make_dep()
        before = self.snapshot(dep)
        force = os.path.join(self.case, "force")
        write(os.path.join(force, "sitecustomize.py"), FORCE_JUNCTION)
        env = dict(self.env, PYTHONPATH=force)
        rc, out = self.link_run("junction.json", "pass", env=env)
        self.assertEqual(rc, 0, "--link with no symlink right exited %d, so no junction was made: %s" % (rc, out))
        report = self.scoped_report("junction.json")
        self.assertFalse(report["islink"], "the link in the copy is a symlink although symlinks were refused")
        self.assertTrue(report["reparse"], "the link in the copy is no junction (no reparse point)")
        self.assertLinked(report, dep, "a junction")
        self.assertWholeAfter(report, dep, before, "a pass")


class RedRunBareProgramCases(RedRunFixture):
    """A bare test command is looked up by _nowindow.resolve_program, as verdict looks it up. On POSIX Popen already finds a bare name on PATH."""

    @unittest.skipUnless(os.name == "nt", "off Windows a bare name on PATH starts without resolve_program, so this case would pass on the old code too")
    def test_a_bare_command_finds_a_cmd_shim_on_path(self):
        shims = os.path.join(self.case, "shims")
        write(os.path.join(shims, "redrun_shim.cmd"), "@echo SHIM_RAN %*\r\n")
        env = dict(self.env, PATH=shims + os.pathsep + self.env.get("PATH", ""))
        rc, out = self.red_run(self.old, "--", "redrun_shim", "one", env=env)
        self.assertEqual(rc, 0, "a bare name with a .cmd shim on PATH exited %d: %s" % (rc, out))
        self.assertIn("SHIM_RAN one", out, "the shim did not run with its argument: %s" % out)

    @unittest.skipUnless(os.name == "nt", "System32's WSL launcher stands in for bash only on Windows")
    def test_a_bare_bash_is_git_bash_and_not_the_system32_launcher(self):
        rc, out = self.red_run(self.old, "--", "bash", "-c", "uname -o")
        self.assertEqual(rc, 0, "a bare bash exited %d: %s" % (rc, out))
        self.assertIn("Msys", out, "a bare bash is not Git Bash (uname -o reads no Msys): %s" % out)


@unittest.skipIf(os.name == "nt", "proc_fixture's waits and kills are POSIX only, and the signal cases need a POSIX child")
class RedRunStopCases(RedRunFixture):
    """The copy goes at the end of a run, and at a signal the child is stopped and the copy goes."""

    def run_to_end(self, mode):
        self.red_run(self.old, "--", sys.executable, "-c", MARK, os.path.join(self.outs, mode + ".json"), mode)
        report = self.scoped_report(mode + ".json")
        self.assertFalse(os.path.exists(report["cwd"]), "a run that ended with %s left its copy behind" % mode)

    def stop_while_running(self, name, sig, link=None):
        """LINK is a folder of the caller's checkout that the run links into the copy: the signal must leave it whole."""
        marker = os.path.join(self.outs, name + ".json")
        log = os.path.join(self.outs, name + ".log")
        flags = ["--link", link] if link else []
        with open(log, "w", encoding="utf-8") as out:
            proc = subprocess.Popen([sys.executable, MODULE, self.old, *flags, "--", sys.executable, "-c", MARK, marker, "block"],
                                    cwd=self.repo, env=self.env, stdin=subprocess.DEVNULL, stdout=out,
                                    stderr=subprocess.STDOUT, preexec_fn=proc_fixture.default_sigint())
        self.addCleanup(reap, proc)
        started = proc_fixture.wait_for(marker, HANG_CAP, proc=proc)
        if not started and proc.poll() is not None:
            self.fail("red-run exited %d before its test command started in a copy" % proc.returncode)
        self.assertTrue(started, "red-run started no test command in a copy within the hang cap")
        report = self.scoped_report(name + ".json")
        self.addCleanup(proc_fixture.kill_all, [report["pid"]])
        if link:
            self.assertTrue(os.path.lexists(os.path.join(report["cwd"], link)), "the copy holds no link at %s while the test command runs" % link)
        proc.send_signal(sig)
        try:
            proc.wait(timeout=HANG_CAP)
        except subprocess.TimeoutExpired:
            self.fail("red-run did not exit after %s" % name)
        self.assertFalse(os.path.exists(report["cwd"]), "the copy survived %s" % name)
        self.assertTrue(proc_fixture.wait_gone(report["pid"], HANG_CAP), "the test command survived %s" % name)

    def test_a_passing_run_removes_the_copy(self):
        self.run_to_end("pass")

    def test_a_failing_run_removes_the_copy(self):
        self.run_to_end("fail")

    def test_term_removes_the_copy_and_stops_the_child(self):
        self.stop_while_running("term", signal.SIGTERM)

    def test_term_with_a_link_leaves_the_linked_folder_whole(self):
        dep = self.make_dep()
        before = self.snapshot(dep)
        self.stop_while_running("termlink", signal.SIGTERM, link="node_modules")
        self.assertEqual(self.snapshot(dep), before, "TERM changed the caller's folder: its files are not all there")

    def test_hup_removes_the_copy_and_stops_the_child(self):
        self.stop_while_running("hup", signal.SIGHUP)

    def test_int_removes_the_copy_and_stops_the_child(self):
        self.stop_while_running("int", signal.SIGINT)


def read_text(path):
    with open(path, encoding="utf-8", newline="") as handle:
        return handle.read()


class RedRunTrackedCopyCases(RedRunFixture):
    """A run_in_copy-shaped case runs to a verdict in a copy of a commit. Its copy has no .git, so tracked_tree must list it
    by the manifest the export wrote (testing/tracked_tree.py, ManifestCases in lint/test_tracked_tree.py)."""

    # The probe runs in the copy. It lists the copy's probe/ folder with the helper and writes the list to the report path it is given.
    PROBE = (
        "import json, os, sys\n"
        "ROOT = os.path.dirname(os.path.abspath(__file__))\n"
        "sys.path.insert(0, os.path.join(ROOT, 'testing'))\n"
        "import tracked_tree\n"
        "got = tracked_tree.tracked('probe')\n"
        "with open(sys.argv[1], 'w', encoding='utf-8') as handle:\n"
        "    json.dump({'cwd': os.getcwd(), 'got': got}, handle)\n"
        "print('probe lists %s' % got)\n"
    )

    def helper_commit(self):
        """Commit the probe, and the helper with each module it imports, read from this checkout at run time. The imports are found by
        the import walk (pin_files.import_closure), so a module the helper gains is committed with no edit here. A copy is stated here:
        the probe runs the same helper and export name this checkout runs, and no test file is copied."""
        files = {rel: read_text(os.path.join(HERE, "..", *rel.split("/")))
                 for rel in pin_files.import_closure(os.path.join(HERE, ".."), ["testing/tracked_tree.py"], ["hooks"])}
        commit(self.repo, self.env, {
            **files,
            "run_probe.py": self.PROBE,
            "probe/data.txt": "data\n",
            "probe/mod.py": "x = 1\n",
        }, "probe: the helper and a folder to list")
        return git(self.repo, self.env, "rev-parse", "HEAD").strip()

    def probe_listing(self, sha, *add):
        """Run the probe in a copy of SHA, with the --add paths. The verdict must be pass; the copy's listing of probe/ is returned."""
        _, out = self.red_run(sha, *add, "--", sys.executable, "run_probe.py", os.path.join(self.outs, "listing.json"))
        self.assertVerdict(out, "pass", "the probe in the copy of the commit")
        return self.scoped_report("listing.json")["got"]

    def test_a_run_in_copy_shaped_probe_runs_to_a_verdict_in_a_copy_of_the_commit(self):
        sha = self.helper_commit()
        got = self.probe_listing(sha)
        self.assertEqual(got, ["data.txt", "mod.py"],
                         "the copy lists probe/ as %s, want the two files the commit tracks" % (got,))

    def test_add_puts_the_added_file_in_the_copys_listing(self):
        sha = self.helper_commit()
        write(os.path.join(self.repo, "probe", "zz_new.py"), "y = 2\n")
        got = self.probe_listing(sha, "--add", "probe/zz_new.py")
        self.assertEqual(got, ["data.txt", "mod.py", "zz_new.py"],
                         "--add left probe/zz_new.py out of the copy's listing of probe/: it lists %s" % (got,))

    def test_add_of_a_folder_lists_each_file_under_it_in_the_copys_listing(self):
        sha = self.helper_commit()
        write(os.path.join(self.repo, "probe", "extra", "a.py"), "a = 1\n")
        write(os.path.join(self.repo, "probe", "extra", "sub", "b.py"), "b = 2\n")
        got = self.probe_listing(sha, "--add", "probe/extra")
        self.assertEqual(got, ["data.txt", "extra/a.py", "extra/sub/b.py", "mod.py"],
                         "--add probe/extra left a file under that folder out of the copy's listing of probe/: it lists %s" % (got,))


if __name__ == "__main__":
    unittest.main()
