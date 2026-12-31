#!/usr/bin/env python3
"""Fixture test for bin/verdict. Run: python lint/test_verdict.py -v"""
import ast, contextlib, ctypes, io, os, re, shlex, shutil, signal, subprocess, sys, tempfile, threading, time, types, unittest
from unittest import mock
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "testing"))
sys.path.insert(0, os.path.join(HERE, "..", "hooks"))
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (the one home, lint/_test_temp.py)
from proc_fixture import POSIX_SIGNAL_SKIP, alive, default_sigint, kill_all, stop_group, term_probe_src, tree_src, wait_for, wait_gone, zombie  # noqa: E402  the one home of the signal-test helpers (testing/proc_fixture.py)
import _nowindow  # noqa: E402  the module bin/verdict imports too; its reaped_readable() is the seam the hang-stop cases patch
import _test_standin  # noqa: E402  the one home of a test's stand-in program, with its Windows .cmd twin (lint/_test_standin.py)
import disk_floor  # noqa: E402  the one stand-in for the drive reads, in process and as a launcher for a child (testing/disk_floor.py)
from git_bash import find_git_bash, to_python_literal_path  # noqa: E402  the one home of the Git Bash lookup and of a native path in a bash line (hooks/git_bash.py)
sys.path.insert(0, os.path.join(HERE, "..", "merge"))
import merge  # noqa: E402  the one home of READY_PASS_FMT and READY_PASS_SKIPPED_FMT; the ready-pass cases read them, never a copy
from claim_line import claim_line  # noqa: E402  the merge tool's claim line (testing/claim_line.py)
import merge_tool_copy  # noqa: E402  the one home of the merge tool's source list, merge.py and its family files (testing/merge_tool_copy.py)
RUN_FOLDER = _test_temp.run_folder()  # its sweep is proved in test_find_copies.py
V = os.environ.get("VERDICT_UNDER_TEST") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bin", "verdict")
# The Windows launcher. It always runs its sibling bin/verdict, so VERDICT_UNDER_TEST does not reach it.
CMD = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bin", "verdict.cmd")]
UTF8 = {"PYTHONIOENCODING": "utf-8"}  # the child prints the real \u2714/\u2718 marks; a cp1252 stdout cannot
HB_FORMAT = re.compile(r"^verdict: still running, [0-9][0-9.]*s?, log=")
POSIX_SKIP = "the form runs through bash -c, and no Git Bash is installed on this Windows machine"
UV_WIN_SKIP = "uv on Windows runs the pytest.exe in the venv's Scripts folder, which this fixture cannot write"
HANG_SKIP = "the hang stop reads CPU through a POSIX ps and stops a process group, which Windows does not have"
HANG_CAP = 30  # the hang cases' guard: a stop takes about 2 N s, so 30 s sits well above a run of 1-2 s
INT_CAP = 30  # the shell-child INT cases' guard: a trap takes milliseconds, so 30 s sits well above a run
WIN_INT_SKIP = "Windows has no INT state that a child inherits as ignored, so there is no ignore for verdict to pass down"
PTY_SKIP = "Windows has no pty that is a controlling terminal, so a group INT to a verdict that starts with INT ignored has no such form there"
HANG_EARLY = "print('EARLY-HANG-MARK', flush=True)\nfor i in range(40): print(f'filler {i}', flush=True)\n"  # a line 40 lines before the stop
CI_VARS = ("CI", "GITHUB_ACTIONS")  # a CI runner sets these: the disk watch is off there
NEST_MARK = disk_floor.NEST_ENV  # the variable a verdict sets for its child, so a verdict inside another does not watch
DISK_CAP = 30  # the disk cases' guard: a stop takes a few ticks, and a case that gets no stop waits its child out (a child of 25 s at most)
CHILD_S = 5  # a control's child: it runs a few disk ticks (one a second), then ends on its own; five ticks leave the controls room to judge a read
GRACE_WRITES = 20  # a grandchild that writes a line every 10 ms writes about 500 in a 5 s grace; a stop at once lets a few through, not 20
DISK_LAUNCH = [sys.executable, "-c", disk_floor.LAUNCHER, V]  # verdict started through the disk stand-in
PS_SCOPE = "import os, subprocess\nsubprocess.run(['ps', '-p', str(os.getpid())], capture_output=True)\n"  # the child's own ps start: proves the counting shim is on its PATH
WALL_JUMP = ("import runpy, sys, time\n"  # the launcher: verdict runs in this process with its wall clock patched; the child is a separate process
             "real, reads = time.time, [0]\n"
             "def jumped():\n"  # each wall read lands an hour further on than the one before, so any two reads are 3600 s or more apart
             "    reads[0] += 1\n"
             "    return real() + 3600.0 * reads[0]\n"
             "time.time = jumped\n"  # time.monotonic is left as it is
             "sys.argv = sys.argv[1:]\n"
             "runpy.run_path(sys.argv[0], run_name='__main__')\n")

_VERDICT_MODULE = {}

def load_verdict_module():
    """bin/verdict loaded into this process, so a case can call its functions with fabricated samples. Its entry line calls
    main() and exits, so that line is swapped for `pass` before it runs: a `pass` still loads when the entry line sits under an
    `if __name__` guard. The swap must find the line (scope). No .pyc is written."""
    if "mod" not in _VERDICT_MODULE:
        with open(V, encoding="utf-8") as h: src = h.read()
        entry = "sys.exit(main(sys.argv[1:]))"
        if entry not in src: raise RuntimeError("bin/verdict's entry line moved, so the in-process load cannot swap it")
        mod = types.ModuleType("verdict_in_process")
        mod.__file__ = V
        exec(compile(src.replace(entry, "pass", 1), V, "exec"), mod.__dict__)
        _VERDICT_MODULE["mod"] = mod
    return _VERDICT_MODULE["mod"]

def busy(seconds):
    """A step of T.fake_run: the child burns CPU for `seconds` and writes nothing."""
    return ("busy", seconds)

class OsNoWaitid:  # bin/verdict's `os` where os.waitid is missing (macOS before Python 3.13): reading waitid raises AttributeError, every other name is the real os module's
    def __init__(self, real): self.real = real
    def __getattr__(self, name):
        if name == "waitid": raise AttributeError("module 'os' has no attribute 'waitid'")
        return getattr(self.real, name)

def run(code=None, log=None, extra=None, timeout=None, launcher=None, shell=None, argv=None, shim=None, cwd=None):
    """`shell` is an sh -c line in which {cmd} stands for the verdict command, e.g. a pipe or a redirect.
    `argv` runs `verdict <argv...>` in place of the script. `shim` is (name, body): a fake executable `name`
    in a folder that comes first on PATH, so verdict sees argv[0] as that fake. `cwd` is the child's folder."""
    env = dict(os.environ)
    env.pop("VERDICT_LOG", None)
    env.pop("VERDICT_HEARTBEAT", None)
    env.pop("STALL_WATCH_BEAT", None)  # an inherited beat file would take the beat lines of these runs
    env.pop("VERDICT_HANG_SECONDS", None)  # the hang stop is off unless a case sets it (decision hang-stop)
    env.pop("VERDICT_FULL_LOG", None)  # the full log is off unless a case sets it (decision hang-stop)
    if log: env["VERDICT_LOG"] = log
    env.update(extra or {})
    with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
        if shim:
            bindir = os.path.join(d, "bin")
            _test_standin.write_standin(bindir, shim[0], shim[1])  # the fake, and on Windows its .cmd twin
            env["PATH"] = bindir + os.pathsep + env.get("PATH", "")
        if argv is not None:
            cmd = [sys.executable, V] + argv
        else:
            script = os.path.join(d, "fx.py")
            open(script, "w").write(code)
            cmd = (launcher or [sys.executable, V]) + [sys.executable, script]
        if shell: cmd = ["sh", "-c", shell.replace("{cmd}", " ".join(shlex.quote(p) for p in cmd))]
        return subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=timeout, cwd=cwd)

def heartbeats(out):
    return [l for l in out.splitlines() if l.startswith("verdict: still running")]

def beats_on_stderr_only(case, r):
    """The beat goes to stderr, never stdout: the stall watch reads the task's output file, which keeps
    stderr when a pipe on stdout (`verdict ... | grep`) swallows the rest. Returns the beats."""
    beats = heartbeats(r.stderr)
    case.assertGreaterEqual(len(beats), 1, (r.stdout, r.stderr))
    case.assertEqual(heartbeats(r.stdout), [], r.stdout)
    return beats

class T(unittest.TestCase):
    def test_pass(self):
        r = run("print('noisy')")
        self.assertEqual(r.returncode, 0)
        self.assertTrue(r.stdout.startswith("PASS "))
        self.assertNotIn("noisy", r.stdout)

    def test_help_and_an_unknown_two_dash_word_run_nothing(self):
        for word, code in (("--help", 0), ("-h", 0), ("--no-such-flag", 2)):
            with self.subTest(word=word), tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
                extra = tmp_env(d)
                r = run(argv=[word], extra=extra)
                self.assertEqual(r.returncode, code, r.stdout + r.stderr)
                self.assertIn("usage: verdict ", r.stdout + r.stderr)
                folder = log_folder(extra)
                self.assertEqual(os.listdir(folder) if os.path.isdir(folder) else [], [], "no run, so no log")

    def test_fail_line_excerpt_and_exit_code(self):
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            log = os.path.join(d, "v.log")
            r = run("import sys\nprint('one')\nprint('FAIL boom')\nprint('err', file=sys.stderr)\nsys.exit(7)", log)
            self.assertEqual(r.returncode, 7)
            first = r.stdout.splitlines()[0]
            self.assertTrue(first.startswith("FAIL ") and " rc=7 " in first and f"log={log}" in first, first)
            self.assertIn("FAIL boom", r.stdout.splitlines()[1:])
            self.assertNotIn("one", r.stdout.splitlines()[1:])
            full = open(log).read()
            self.assertIn("one", full)
            self.assertIn("err", full)

    def test_tail_when_no_hot_line_and_cap(self):
        r = run("print('\\n'.join(f'l{i}' for i in range(100)))\nraise SystemExit(1)")
        body = r.stdout.splitlines()[1:]
        self.assertEqual(len(body), 30)
        self.assertEqual(body[-1], "l99")

    def test_fail_excerpt_keeps_every_failing_case_name(self):
        # A CI step shows only this excerpt, so a FAIL must name each failing case. Twelve failing unittest cases make 36 hot lines,
        # and the 30-line excerpt cut the first cases' names (decision hang-stop: a wrapped step's log is the excerpt).
        lines = []
        for i in range(12):
            lines += [f"print('FAIL: test_case_{i:02d} (m.T.test_case_{i:02d})')", "print('Traceback (most recent call last):')",
                      f"print('AssertionError: {i} != -1')"]
        r = run("\n".join(lines) + "\nprint('FAILED (failures=12)')\nraise SystemExit(1)\n")
        self.assertEqual(r.returncode, 1)
        missing = [f"test_case_{i:02d}" for i in range(12) if f"test_case_{i:02d}" not in r.stdout]
        self.assertEqual(missing, [], "the FAIL excerpt drops the names of these failing cases")

    def test_reused_log_is_not_truncated(self):
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            log = os.path.join(d, "v.log")
            run("print('first-run')", log)
            run("print('second-run')", log)
            full = open(log).read()
            self.assertIn("first-run", full)
            self.assertIn("second-run", full)

    @unittest.skipIf(os.name == "nt", "POSIX signals")
    def test_signal_kill(self):
        r = run("import os, signal\nos.kill(os.getpid(), signal.SIGTERM)")
        self.assertEqual(r.returncode, 128 + 15)
        self.assertIn("killed by signal 15", r.stdout)

    def test_heartbeat_while_slow(self):
        """A long, quiet run must not draw a false stall alarm (Tools that are quiet by design), so check for at least one beat, never an exact count (decision stall-watch)."""
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            log = os.path.join(d, "v.log")
            r = run("import time\ntime.sleep(3.5)\nprint('done')", log, {"VERDICT_HEARTBEAT": "1"})
            self.assertEqual(r.returncode, 0)
            beats = beats_on_stderr_only(self, r)
            for b in beats:
                self.assertRegex(b, HB_FORMAT)
                self.assertTrue(b.endswith(f"log={log}"), b)
            self.assertTrue(r.stdout.splitlines()[-1].startswith("PASS "), r.stdout)

    @unittest.skipIf(os.name == "nt", "POSIX sh pipe")
    def test_heartbeat_reaches_the_output_file_through_a_stdout_pipe(self):
        """`verdict ... | grep` swallows stdout, so the beat must come on stderr to reach the output file the stall watch reads (decision stall-watch)."""
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            log, out = os.path.join(d, "v.log"), os.path.join(d, "out")
            run("import time\ntime.sleep(3)", log, {"VERDICT_HEARTBEAT": "1"}, timeout=30,
                shell="({cmd} | grep nomatch) > " + shlex.quote(out) + " 2>&1")  # grep's exit 1 is no verdict here
            merged = open(out).read()
            self.assertIn("=== verdict run", open(log).read(), "verdict never ran")
            beats = heartbeats(merged)
            self.assertGreaterEqual(len(beats), 1, repr(merged))
            for b in beats:
                self.assertRegex(b, HB_FORMAT)
                self.assertTrue(b.endswith(f"log={log}"), b)
            self.assertFalse(any(l.startswith("PASS ") for l in merged.splitlines()), "grep passed stdout through: the pipe proves nothing")

    def test_heartbeat_also_appends_to_stall_watch_beat_file(self):
        """With STALL_WATCH_BEAT set, each beat line is appended to that file, so a watch reading it sees the job alive. Stderr keeps the same line (decision stall-watch)."""
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            log, beat = os.path.join(d, "v.log"), os.path.join(d, "stall-watch-x.beat")
            open(beat, "w").write("keep\n")
            r = run("import time\ntime.sleep(2.5)\nprint('done')", log,
                    {"VERDICT_HEARTBEAT": "1", "STALL_WATCH_BEAT": beat})
            self.assertEqual(r.returncode, 0, r.stdout)
            beats = beats_on_stderr_only(self, r)
            lines = open(beat).read().splitlines()
            self.assertEqual(lines[:1], ["keep"], "the beat file was truncated or not appended to")
            self.assertEqual(lines[1:], beats, "the beat file lines differ from the stderr beat lines")

    def test_fast_command_prints_no_heartbeat(self):
        """A child shorter than the beat interval gets no beat; 30 s is wide enough that Python start cost cannot reach it."""
        r = run("print('quick')", None, {"VERDICT_HEARTBEAT": "30"})
        self.assertEqual(r.returncode, 0)
        self.assertEqual(heartbeats(r.stdout + r.stderr), [], (r.stdout, r.stderr))
        self.assertTrue(r.stdout.startswith("PASS "), r.stdout)

    def test_no_heartbeat_after_the_child_exits(self):
        """A beat after exit is a false alarm: the beat count cannot exceed the whole seconds the verdict line reports."""
        r = run("import time\ntime.sleep(1.2)", None, {"VERDICT_HEARTBEAT": "1"})
        lines = r.stdout.splitlines()
        m = re.match(r"PASS .* \(([0-9.]+)s\)$", lines[-1])
        self.assertTrue(m, r.stdout)
        beats = beats_on_stderr_only(self, r)
        self.assertLessEqual(len(beats), int(float(m.group(1))), (r.stdout, r.stderr))
        self.assertEqual(heartbeats(lines[-1]), [], r.stdout)

    def test_slow_fail_heartbeats_then_same_excerpt(self):
        """A long, quiet run must not draw a false stall alarm (Tools that are quiet by design), so check for at least one beat, never an exact count (decision stall-watch)."""
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            log = os.path.join(d, "v.log")
            r = run("import sys, time\nprint('one')\ntime.sleep(2.5)\nprint('FAIL boom')\nprint('err', file=sys.stderr)\nsys.exit(7)", log, {"VERDICT_HEARTBEAT": "1"})
            self.assertEqual(r.returncode, 7)
            beats_on_stderr_only(self, r)
            lines = r.stdout.splitlines()
            first = lines[0]
            self.assertTrue(first.startswith("FAIL ") and " rc=7 " in first and f"log={log}" in first, first)
            body = lines[1:]
            self.assertIn("FAIL boom", body)
            self.assertNotIn("one", body)
            self.assertFalse(any("still running" in l for l in body), body)

    def test_heartbeat_never_carries_command_output(self):
        """A long, quiet run must not draw a false stall alarm (Tools that are quiet by design), so check for at least one beat, never an exact count (decision stall-watch)."""
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            log = os.path.join(d, "v.log")
            r = run("import time\nprint('SECRET-OUT-7731', flush=True)\ntime.sleep(2.5)\nprint('SECRET-OUT-7731 again')", log, {"VERDICT_HEARTBEAT": "1"})
            self.assertEqual(r.returncode, 0)
            beats = beats_on_stderr_only(self, r)
            for b in beats:
                self.assertRegex(b, HB_FORMAT)
                self.assertNotIn("SECRET-OUT-7731", b)
            self.assertNotIn("SECRET-OUT-7731", r.stdout + r.stderr)

    def test_bad_heartbeat_value_still_runs_the_command(self):
        code = "import sys, time\nprint('MARK-RAN', flush=True)\ntime.sleep(2)\nsys.exit(7)"
        for val in ["abc", "0", "-1", "1e-9", "0.001", "inf", "nan"]:
            with self.subTest(VERDICT_HEARTBEAT=val), tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
                log = os.path.join(d, "v.log")
                r = run(code, log, {"VERDICT_HEARTBEAT": val}, timeout=30)
                self.assertEqual(r.returncode, 7, (r.stdout[:300], r.stderr[-300:]))
                self.assertIn("MARK-RAN", open(log).read())
                self.assertNotIn("Traceback", r.stdout + r.stderr)
                self.assertLess(len(heartbeats(r.stdout + r.stderr)), 5, (r.stdout, r.stderr))

    @unittest.skipIf(os.name == "nt", "POSIX shell pipe and signals")
    def test_broken_pipe_does_not_orphan_child(self):
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            log = os.path.join(d, "v.log")
            pidfile = os.path.join(d, "child.pid")
            script = os.path.join(d, "fx.py")
            open(script, "w").write(f"import os, time\nopen({pidfile!r}, 'w').write(str(os.getpid()))\ntime.sleep(3)\n")
            env = dict(os.environ)
            env.pop("VERDICT_HEARTBEAT", None)
            env.pop("STALL_WATCH_BEAT", None)
            env.update({"VERDICT_HEARTBEAT": "1", "VERDICT_LOG": log})
            # 2>&1: the beat is on stderr, so the pipe must carry it or no beat meets the closed reader.
            cmd = " ".join(shlex.quote(p) for p in [sys.executable, V, sys.executable, script]) + " 2>&1 | head -n 1"
            r = subprocess.run(cmd, shell=True, executable="/bin/bash", capture_output=True, text=True, env=env, timeout=30)
            self.assertTrue(os.path.exists(pidfile), "child never started")
            pid = int(open(pidfile).read())
            self.assertFalse(alive(pid), f"child {pid} still running after verdict returned")
            self.assertNotIn("cannot run", open(log).read())
            self.assertNotIn("cannot run", r.stdout + r.stderr)

    @unittest.skipIf(os.name == "nt", "POSIX signals")
    def test_sigterm_forwards_to_child(self):
        """A TERM or HUP to verdict ends its child and the child's child before verdict returns. Verdict killed alone
        leaves its test run going."""
        for sig in (signal.SIGTERM, signal.SIGHUP):
            with self.subTest(signal=sig.name):
                self.assert_signal_ends_child_tree(sig)

    def start_child_tree(self, d, preexec=None, env_extra=None, output=None, before_sleep="", trapped=None, launcher=None):
        """Starts verdict in its own group, running a child that starts a grandchild. -> (the verdict Popen, child pid, grandchild pid).
        The pids are read from a marker the child writes once both run. A red run's pids are killed at cleanup.
        env_extra sets verdict's environment. output (an open file) takes verdict's stdout and stderr; else both go to nowhere.
        launcher (a list ending in bin/verdict's path) starts verdict through a launcher in its place, as a disk stand-in does.
        before_sleep is Python source the child runs after the marker, before it sleeps 300 s.
        trapped (a path) makes the child a bash script instead: it traps INT into that file and exits 7, and its pids are bash's and
        its sleep's. A shell cannot trap an INT that was ignored at its start, so this child shows whether verdict passed an ignore down."""
        ready = os.path.join(d, "ready.txt")
        # The child starts a grandchild, then writes both pids. The marker is renamed into place, so a reader sees it whole.
        if trapped is None:
            script = os.path.join(d, "fx.py")
            body = ("import os, subprocess, sys, time\n"
                    "grand = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(300)'])\n"
                    "tmp = READY + '.tmp'\n"
                    "open(tmp, 'w').write('%d %d' % (os.getpid(), grand.pid))\n"
                    "os.replace(tmp, READY)\n"
                    + before_sleep +
                    "time.sleep(300)\n").replace("READY", repr(ready))
            program = [sys.executable]
        else:
            script = os.path.join(d, "fx.sh")
            body = ("trap 'echo hit > \"$TRAPPED\"; exit 7' INT\n"
                    "if ( : > /dev/tty ) 2>/dev/null; then echo tty > \"$CTTY\"; else echo none > \"$CTTY\"; fi\n"
                    "sleep 300 & echo \"$$ $!\" > \"$READY.tmp\" && mv \"$READY.tmp\" \"$READY\"\n"
                    "wait $!\n")
            program = [bash_program()]
        with open(script, "w", encoding="utf-8") as handle:
            handle.write(body)
        found = []
        self.addCleanup(kill_all, found)  # the pids a red run leaves running are killed here
        env = dict(os.environ)
        env.pop("VERDICT_HEARTBEAT", None)
        env.pop("STALL_WATCH_BEAT", None)
        env.pop("VERDICT_HANG_SECONDS", None)
        env.pop("VERDICT_FULL_LOG", None)
        env.update(env_extra or {})
        env["VERDICT_LOG"] = os.path.join(d, "v.log")
        if trapped is not None: env.update(TRAPPED=trapped, READY=ready, CTTY=os.path.join(d, "ctty.txt"))  # the shell child's trap, marker and terminal probe, read by its body
        sink = output if output is not None else subprocess.DEVNULL
        proc = subprocess.Popen((launcher or [sys.executable, V]) + program + [script], env=env, start_new_session=True,
                                stdout=sink, stderr=subprocess.STDOUT if output is not None else subprocess.DEVNULL, preexec_fn=preexec)
        self.addCleanup(stop_group, proc)
        self.assertTrue(wait_for(ready, 60, proc), "fixture: verdict's child never wrote its pids")
        child, grand = (int(x) for x in open(ready, encoding="utf-8").read().split())
        found += [child, grand]
        return proc, child, grand

    def assert_signal_ends_child_tree(self, sig):
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            proc, child, grand = self.start_child_tree(d)
            self.assertTrue(alive(child) and alive(grand), "scope: the child and its child must run before %s" % sig.name)
            proc.send_signal(sig)
            try:
                proc.wait(timeout=60)
            except subprocess.TimeoutExpired:
                self.fail("verdict did not exit within 60 s of %s" % sig.name)
            self.assertFalse(alive(child), "%s to verdict did not reach its child %d, which runs after verdict returned" % (sig.name, child))
            self.assertFalse(alive(grand), "%s to verdict did not reach the child's child %d, which runs after verdict returned" % (sig.name, grand))

    @unittest.skipIf(os.name == "nt", "POSIX signals")
    def test_sigkill_to_the_group_that_started_verdict_ends_the_child_tree(self):
        """A KILL to the group that started verdict ends verdict's child and that child's child. The harness stops a background
        task by its own group, and no handler runs on a KILL, so the group is the only reach."""
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            proc, child, grand = self.start_child_tree(d)
            self.assertEqual(os.getpgid(proc.pid), proc.pid, "scope: verdict must lead its own group, the one the KILL goes to")
            self.assertTrue(alive(child) and alive(grand), "scope: the child and its child must run before the KILL")
            os.killpg(proc.pid, signal.SIGKILL)
            try:
                proc.wait(timeout=60)
            except subprocess.TimeoutExpired:
                self.fail("verdict did not exit within 60 s of a KILL to its group")
            self.assertTrue(wait_gone(child, 30), "a KILL to the group that started verdict did not end its child %d" % child)
            self.assertTrue(wait_gone(grand, 30), "a KILL to the group that started verdict did not end the child's child %d" % grand)

    @unittest.skipIf(os.name == "nt", "POSIX signals")
    def test_sigint_to_verdict_ends_the_child_tree(self):
        """An INT to verdict alone ends its child and that child's child before verdict returns."""
        # A process that inherits SIG_IGN for INT never gets Python's KeyboardInterrupt, so verdict starts with the default action.
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            proc, child, grand = self.start_child_tree(d, preexec=default_sigint())
            self.assertTrue(alive(child) and alive(grand), "scope: the child and its child must run before INT")
            proc.send_signal(signal.SIGINT)
            try:
                proc.wait(timeout=60)
            except subprocess.TimeoutExpired:
                self.fail("verdict did not exit within 60 s of INT")
            self.assertEqual(proc.returncode, 130, "INT to verdict is Ctrl-C: verdict must exit 130, got %s" % proc.returncode)
            self.assertTrue(wait_gone(child, 30), "INT to verdict did not end its child %d, which runs after verdict returned" % child)
            self.assertTrue(wait_gone(grand, 30), "INT to verdict did not end the child's child %d, which runs after verdict returned" % grand)

    @unittest.skipIf(os.name == "nt", WIN_INT_SKIP)
    def test_child_trap_takes_int_when_verdict_starts_with_int_ignored(self):
        """A caller that ignores INT starts verdict with it ignored. verdict's shell child traps INT, and an INT sent to that child must
        reach the trap. A shell cannot trap an INT ignored at its start, so verdict must give its child the default INT action."""
        # scope: a shell started with INT ignored must not trap it, or the ignore this case sets proves nothing
        probe = subprocess.run([bash_program(), "-c", "trap 'echo TRAPPED' INT; kill -INT $$; echo after"], preexec_fn=ignore_sigint(),
                               capture_output=True, text=True, timeout=INT_CAP)
        self.assertNotIn("TRAPPED", probe.stdout, "scope: a shell started with INT ignored trapped it, so the ignore is not in place")
        self.assert_int_reaches_child_trap(ignore_sigint())

    @unittest.skipIf(os.name == "nt", WIN_INT_SKIP)
    def test_child_trap_takes_int_when_verdict_starts_with_default(self):
        """The green twin: verdict starts with the default INT action, and its shell child's trap takes an INT sent to it."""
        self.assert_int_reaches_child_trap(default_sigint())

    def assert_int_reaches_child_trap(self, preexec):
        """Starts verdict with preexec over a shell child that traps INT into a file. An INT sent to that child, not to verdict, must
        reach the trap: the child writes the file and exits, and verdict returns. A child that ignores the INT never writes the file,
        and the wait fails at INT_CAP."""
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            trapped = os.path.join(d, "trapped.txt")
            proc, child, grand = self.start_child_tree(d, preexec=preexec, trapped=trapped)
            self.assertTrue(alive(child) and alive(grand), "scope: the child and its child must run before INT")
            self.assertTrue(wait_for(os.path.join(d, "ctty.txt"), 60, proc), "fixture: the child never wrote its terminal probe")
            probe = read_text(os.path.join(d, "ctty.txt")).strip()
            if probe != "none":
                proc.kill()  # verdict is then in no group the cleanup can end, so its wait would never return: end it here
            self.assertEqual(probe, "none", "scope: verdict's child must have no controlling terminal, as a background command has none")
            os.kill(child, signal.SIGINT)
            self.assertTrue(wait_for(trapped, INT_CAP, proc), "an INT sent to verdict's child did not reach its trap: the child ignored it")
            try:
                proc.wait(timeout=60)
            except subprocess.TimeoutExpired:
                self.fail("verdict did not return within 60 s after its child took the INT")

    def wait_draining(self, master, cap, done):
        """True once done() holds, within cap seconds; False at cap. The terminal is read while it waits, so verdict never stalls on it."""
        end = time.monotonic() + cap
        while not done():
            if time.monotonic() > end:
                return False
            drain_terminal(master)
            time.sleep(0.05)
        return True

    def start_verdict_on_terminal(self, d):
        """Starts verdict in a pty that is its controlling terminal, with SIGINT ignored, as a caller that ignores Ctrl-C starts it.
        -> (verdict's pid, the pty's master fd, child pid, grandchild pid). The pty's session leader is verdict, so its pid is its
        group's id. The child is bash: once its pids are written, it reads one line from the terminal and writes that line to a
        marker, so a case proves the child still runs by typing to it after an INT to the group."""
        import fcntl, pty  # POSIX only: the callers skip on Windows
        ready = os.path.join(d, "ready.txt")
        script = os.path.join(d, "fx.sh")
        with open(script, "w", encoding="utf-8") as handle:
            handle.write("if ( : > /dev/tty ) 2>/dev/null; then echo tty > \"$CTTY\"; else echo none > \"$CTTY\"; fi\n"
                         "sleep 300 & echo \"$$ $!\" > \"$READY.tmp\" && mv \"$READY.tmp\" \"$READY\"\n"
                         "read -r line && echo \"$line\" > \"$MARK\"\n")
        env = dict(os.environ)
        for name in ("VERDICT_HEARTBEAT", "STALL_WATCH_BEAT", "VERDICT_HANG_SECONDS", "VERDICT_FULL_LOG"):
            env.pop(name, None)
        env.update(CTTY=os.path.join(d, "ctty.txt"), READY=ready, MARK=os.path.join(d, "mark.txt"), VERDICT_LOG=os.path.join(d, "v.log"))
        pid, master = pty.fork()
        if pid == 0:  # the child: a session leader whose controlling terminal is the pty, with INT ignored as the caller leaves it
            try:
                signal.signal(signal.SIGINT, signal.SIG_IGN)
                os.execve(sys.executable, [sys.executable, V, bash_program(), script], env)
            finally:
                os._exit(127)
        found = []
        self.addCleanup(end_terminal_run, pid, master, found)
        flags = fcntl.fcntl(master, fcntl.F_GETFL)
        fcntl.fcntl(master, fcntl.F_SETFL, flags | os.O_NONBLOCK)  # drain_terminal reads what is there and never waits
        self.assertTrue(self.wait_draining(master, 60, lambda: os.path.exists(ready)),
                        "fixture: verdict's child on the terminal never wrote its pids")
        with open(ready, encoding="utf-8") as handle:
            child, grand = (int(x) for x in handle.read().split())
        found += [child, grand]
        return pid, master, child, grand

    @unittest.skipIf(os.name == "nt", PTY_SKIP)
    def test_group_int_leaves_verdict_and_its_child_running_on_a_controlling_terminal(self):
        """verdict starts with INT ignored on a terminal that is its controlling terminal. A group INT, which Ctrl-C sends the foreground
        group, must end neither verdict nor its child, as on main. The case types a line after the INT: the child writes it to the marker
        only if it still runs, and verdict then exits on its own result, not on a signal."""
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            pid, master, child, grand = self.start_verdict_on_terminal(d)
            self.assertEqual(read_text(os.path.join(d, "ctty.txt")).strip(), "tty", "scope: the child must have the pty as its controlling terminal")
            self.assertEqual(os.getpgid(child), pid, "scope: the child must share verdict's group, the one the INT goes to")
            self.assertTrue(alive(child) and alive(grand), "scope: the child and its child must run before the INT")
            os.killpg(pid, signal.SIGINT)
            os.write(master, b"ping\n")
            self.assertTrue(self.wait_draining(master, INT_CAP, lambda: os.path.exists(os.path.join(d, "mark.txt"))),
                            "a group INT ended verdict's child on a controlling terminal: it never read the line")
            self.assertTrue(self.wait_draining(master, 60, lambda: not alive(pid)), "verdict did not exit after its child read the line")
            _, status = os.waitpid(pid, 0)
            self.assertFalse(os.WIFSIGNALED(status) or os.WEXITSTATUS(status) == 130,
                             "a group INT ended verdict itself: verdict exited on the signal, not on its result")

    def run_hang_case(self, d, seconds, before_sleep="", extra_env=None):
        """Runs verdict over a child tree with VERDICT_HANG_SECONDS set and waits for verdict to return. A verdict that does not return
        within HANG_CAP fails here. extra_env adds verdict's other variables. -> (verdict's rc, its output, child pid, grandchild pid, the time it returned)."""
        out = os.path.join(d, "out.txt")
        env = {"VERDICT_HANG_SECONDS": str(seconds)}
        env.update(extra_env or {})
        with open(out, "wb") as fh:
            proc, child, grand = self.start_child_tree(d, env_extra=env, output=fh, before_sleep=before_sleep)
            self.assertTrue(alive(child) and alive(grand), "scope: the child and its child must run before the stop")
            try:
                proc.wait(timeout=HANG_CAP)
            except subprocess.TimeoutExpired:
                self.fail("verdict did not stop a hang within %d s with VERDICT_HANG_SECONDS=%d" % (HANG_CAP, seconds))
            returned = time.time()
        with open(out, encoding="utf-8", errors="replace") as fh:
            return proc.returncode, fh.read(), child, grand, returned

    def hang_output(self, d, before_sleep="", extra_env=None):
        """-> (verdict's rc, its output) for a silent child that verdict stops. POSIX stops it through the process group at N = 1 s;
        Windows stops it through the job at N = HANG_WIN_N s. Only the stop differs: the output shape is checked the same (decision hang-stop)."""
        if os.name == "nt": return win_hang_output(self, d, before_sleep, extra_env)
        rc, out, _, _, _ = self.run_hang_case(d, 1, before_sleep=before_sleep, extra_env=extra_env)
        return rc, out

    def count_ps_starts(self, code, seconds, launcher=None, extra=None):
        """Runs verdict over code with VERDICT_HANG_SECONDS set and a counting `ps` first on PATH. -> (the number of ps starts, the run).
        Each start writes one line to the counter file, so every ps call verdict or the child makes is counted. launcher and extra
        pass through to run(), so a case can add the disk stand-in and its variables."""
        real = shutil.which("ps")
        if real is None: raise unittest.SkipTest("no ps on PATH to count")
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            counter = os.path.join(d, "ps-starts.txt")
            body = "#!/bin/sh\necho start >> %s\nexec %s \"$@\"\n" % (shlex.quote(counter), shlex.quote(real))
            env = {"VERDICT_HANG_SECONDS": str(seconds)}
            env.update(extra or {})
            r = run(code, os.path.join(d, "v.log"), env, timeout=60, shim=("ps", body), launcher=launcher)
            starts = 0
            if os.path.exists(counter):
                with open(counter, encoding="utf-8") as h: starts = h.read().count("start")
        return starts, r

    @unittest.skipIf(os.name == "nt", HANG_SKIP)
    def test_hang_stop_idle_silent_child_is_stopped_with_its_tree(self):
        """An idle child that printed one line, then went silent, is stopped at N = 1 s. The output holds one HANG line,
        the process tree (both pids) and the log tail, and the child and its child are gone (decision hang-stop)."""
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            rc, out, child, grand, _ = self.run_hang_case(d, 1, before_sleep="print('LAST-LINE-BEFORE-SILENCE', flush=True)\n")
            self.assertNotEqual(rc, 0, out)
            self.assertTrue(any(l.startswith("HANG ") for l in out.splitlines()), "verdict printed no HANG line: " + out)
            self.assertIn(str(child), out, "the HANG output names no child pid: the process tree was not printed")
            self.assertIn(str(grand), out, "the HANG output names no grandchild pid: the process tree was not printed")
            self.assertIn("LAST-LINE-BEFORE-SILENCE", out, "the HANG output has no log tail")
            self.assertTrue(wait_gone(child, 30), "the stop left the child %d running" % child)
            self.assertTrue(wait_gone(grand, 30), "the stop left the child's child %d running" % grand)

    def test_hang_stop_busy_silent_child_is_not_stopped(self):
        """Control. A child that burns CPU for 4 s with no output advances its CPU, so at N = 2 s it is not stopped.
        It runs to its end and reads PASS."""
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            log = os.path.join(d, "v.log")
            r = run("import time\nend = time.time() + 4\nwhile time.time() < end: pass\nprint('END-MARK')", log,
                    {"VERDICT_HANG_SECONDS": "2"}, timeout=60)
            self.assertFalse(any(l.startswith("HANG ") for l in r.stdout.splitlines()), r.stdout)
            with open(log, encoding="utf-8") as h: full = h.read()
            self.assertIn("END-MARK", full, "the busy child was stopped before its end")
            self.assertTrue(r.stdout.startswith("PASS "), r.stdout)

    def test_hang_stop_child_printing_a_byte_each_window_is_not_stopped(self):
        """Control. A child that prints a new letter every 0.5 s for 4 s is never silent for N = 2 s, so it is not stopped."""
        code = "import time\nfor i in range(8):\n    print(chr(ord('g') + i), flush=True)\n    time.sleep(0.5)\nprint('END-MARK')"
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            log = os.path.join(d, "v.log")
            r = run(code, log, {"VERDICT_HANG_SECONDS": "2"}, timeout=60)
            self.assertFalse(any(l.startswith("HANG ") for l in r.stdout.splitlines()), r.stdout)
            with open(log, encoding="utf-8") as h: full = h.read()
            self.assertIn("END-MARK", full, "the printing child was stopped before its end")
            self.assertTrue(r.stdout.startswith("PASS "), r.stdout)

    def test_hang_stop_nested_runs_sharing_a_log_stop_a_silent_child(self):
        """A verdict inside a verdict, both on one VERDICT_LOG, with a silent child: the inner heartbeats must not count as the child's
        output, or neither run is ever stopped. Heartbeat 1 s, N = 3 s, child silent for 20 s."""
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            r = run(argv=[sys.executable, V, sys.executable, "-c", "import time; time.sleep(20)"], log=os.path.join(d, "v.log"),
                    extra={"VERDICT_HANG_SECONDS": "3", "VERDICT_HEARTBEAT": "1"}, timeout=60)
            self.assertEqual(r.returncode, 124, (r.stdout, r.stderr))

    def test_hang_stop_is_off_without_the_env_var(self):
        """Control. With VERDICT_HANG_SECONDS unset, an idle silent child is never stopped: it runs its 3 s and reads
        PASS. Session use never stops (decision hang-stop)."""
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            log = os.path.join(d, "v.log")
            r = run("import time\ntime.sleep(3)\nprint('END-MARK')", log, timeout=60)  # run() strips the variable from the caller's environment
            self.assertFalse(any(l.startswith("HANG ") for l in r.stdout.splitlines()), r.stdout)
            with open(log, encoding="utf-8") as h: full = h.read()
            self.assertIn("END-MARK", full, "the idle child was stopped with the env var unset")
            self.assertTrue(r.stdout.startswith("PASS "), r.stdout)
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:  # the repeat rule is off too: a repeating loop runs to its end
            log = os.path.join(d, "v.log")
            r = run("import time\nfor _ in range(10):\n    print('retry failed', flush=True)\n    time.sleep(0.3)\nprint('END-MARK')", log, timeout=60)
            self.assertFalse(any(l.startswith("HANG ") for l in r.stdout.splitlines()), r.stdout)
            with open(log, encoding="utf-8") as h: full = h.read()
            self.assertIn("END-MARK", full, "the repeating loop was stopped with the env var unset")
            self.assertTrue(r.stdout.startswith("PASS "), r.stdout)

    def repeat_run(self, body, n=2):
        """Runs verdict at N = `n` s over `body` (with `time` imported), which then prints END-MARK. -> (the run, its HANG lines, the log's text)."""
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            log = os.path.join(d, "v.log")
            r = self.run_bounded("import time\n" + body + "print('END-MARK', flush=True)\n", log, {"VERDICT_HANG_SECONDS": str(n)})
            with open(log, encoding="utf-8") as h: full = h.read()
        return r, [l for l in r.stdout.splitlines() if l.startswith("HANG ")], full

    def assert_repeat_stop(self, body, n=4):
        """N is 4 here, not 2: a stretch holds only while its repeats are at most N / 2 apart, and verdict sees them at wakes 1 s apart."""
        r, hang, full = self.repeat_run(body, n)
        self.assertEqual(len(hang), 1, "output that only repeats was not stopped: " + r.stdout)
        self.assertNotIn("\nEND-MARK", full, "the repeating loop ran to its end before the stop")
        return r, hang[0]

    def assert_runs_to_end(self, body, why, n=4):
        """A control. N is 4: at N = 2 a gap of one wake already ends a stretch, so no repeat rule could fire. Each body runs
        about 10 s or more, past the stop a wrong rule would make at about 7 s."""
        r, hang, full = self.repeat_run(body, n)
        self.assertEqual(hang, [], why)
        self.assertIn("\nEND-MARK", full, why)
        self.assertEqual(r.returncode, 0, r.stdout)

    def fake_run(self, steps, n=4):
        """hang_check's wakes over a child that is not run, on a synthetic clock (decision hang-stop). `steps` is what the child does: a
        str is written to its output, a number is an idle sleep, busy(s) is s seconds of CPU, and END-MARK follows. A wake comes every
        max(1, n / 4) s, as in bin/verdict; the CPU read is the busy time up to that wake. -> (hang_check's stop or None, the time of the
        last wake, the child's end, the output, the watch, the output's size)."""
        verdict = load_verdict_module()
        writes, spins, end = [], [], 0.1  # the child starts just after a wake boundary, so no write falls on a wake
        for step in steps:
            if isinstance(step, str): writes.append((end, step.encode()))
            elif isinstance(step, tuple): spins.append((end, step[1])); end += step[1]
            else: end += step
        writes.append((end, b"END-MARK\n"))
        clock, tick = [0.0], max(1.0, n / 4)
        def sample(proc):
            return {}, {"1": sum(min(s, max(0.0, clock[0] - at)) for at, s in spins)}
        proc = types.SimpleNamespace(pid=1, poll=lambda: None)
        watch, stop = {"seen": 0, "quiet": None, "base": None}, None
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            path = os.path.join(d, "v.log")
            with open(path, "ab") as f, mock.patch.object(verdict, "hang_sample", sample):
                try:
                    while stop is None and clock[0] < end:
                        clock[0] += tick
                        while writes and writes[0][0] <= clock[0]: f.write(writes.pop(0)[1])
                        f.flush()
                        stop = verdict.hang_check(proc, f, watch, n, clock[0])
                finally:
                    repeats = watch.get("repeats")
                    if repeats and repeats.reader: repeats.reader.close()  # Windows cannot delete the folder of an open file
                size = os.fstat(f.fileno()).st_size
            with open(path, "rb") as h: out = h.read()
        return stop, clock[0], end, out, watch, size

    def assert_fake_repeat_stop(self, steps, n=4):
        stop, now, end, out, _, _ = self.fake_run(steps, n)
        self.assertIsNotNone(stop, "output that only repeats was not stopped")
        self.assertEqual(stop[2:], (_nowindow.REPEAT_WORDS,), "the stop is not the repeat stop")
        self.assertLess(now, end, "the repeating loop ran to its end before the stop")
        self.assertNotIn(b"END-MARK", out, "the repeating loop ran to its end before the stop")

    def assert_fake_runs_to_end(self, steps, why, n=4):
        """A control. The wakes go past the child's end, so the last one reads END-MARK."""
        stop, now, _, out, watch, size = self.fake_run(steps, n)
        self.assertIsNone(stop, "%s: stopped at %.1f s" % (why, now))
        self.assertTrue(out.endswith(b"END-MARK\n"), "scope: the child's output was not written to its end")
        self.assertFalse(watch["repeats"].off, "scope: the repeat rule turned itself off, so it judged nothing")
        self.assertEqual(watch["repeats"].at, size, "scope: the repeat rule did not read the output to its end")

    def test_hang_stop_one_repeated_line_with_changing_numbers_is_stopped(self):
        """A line that differs only in its date, clock time, hex run and number is no new output, so the loop is stopped,
        whether the child burns CPU or sleeps between prints. The HANG line is the one bin/ci-job reads and says the output only repeated."""
        line = "    print('2026-12-%02d 01:%02d:%02d retry %d at 0x%x sha %08x failed' % (i + 1, i, i * 3, i * 7, i * 4096, 0xdeadbe00 + i * 27), flush=True)\n"
        waits = {"busy": "    end = time.time() + 0.5\n    while time.time() < end: pass\n", "asleep": "    time.sleep(0.5)\n"}
        for state, wait in waits.items():
            with self.subTest(child=state):
                r, hang = self.assert_repeat_stop("for i in range(40):\n" + line + wait)
                self.assertEqual(r.returncode, _nowindow.HANG_EXIT, r.stdout)
                self.assertRegex(hang, _nowindow.HANG_LINE, "the HANG line is not the one bin/ci-job reads")
                self.assertIn("repeat", hang.split(" log=")[0].lower(), "the HANG line does not say the output only repeated: " + hang)

    def test_hang_stop_two_line_cycle_is_stopped(self):
        """Two lines in turn are both seen after one round, so the cycle is no new output."""
        self.assert_fake_repeat_stop([x for i in range(40) for x in ("connecting\n" if i % 2 == 0 else "refused\n", 0.5)])

    def test_hang_stop_heartbeat_and_quiet_stretch_lines_do_not_count_as_new(self):
        """verdict's own heartbeat and quiet-stretch lines are ignored, so ones that read differently each time do not restart a repeat span."""
        steps = []
        for i in range(40):
            word = "zq" + chr(ord("g") + i // 10) + chr(ord("g") + i % 10)  # new on every round, with no digit or hex letter to normalize away
            steps += ["retry failed\n",
                      "verdict: still running, 1s, log=/nowhere/%s.log\n" % word,
                      "verdict: quiet stretch: seconds_quiet=61 cpu_seconds=0.0 new_processes=0 bytes_read=%s\n" % word,
                      0.5]
        self.assert_fake_repeat_stop(steps)

    def test_hang_stop_only_heartbeat_and_quiet_stretch_lines_are_not_repeats(self):
        """Control. A child that prints only those two lines, over and over, is not stopped by the repeat rule."""
        steps = []
        for i in range(30):
            steps += ["verdict: still running, %ds, log=/nowhere/v.log\n" % i,
                      "verdict: quiet stretch: seconds_quiet=61 cpu_seconds=0.0 new_processes=0 bytes_read=unknown\n",
                      "verdict: longest quiet stretch: seconds=61 step=- run=python3 a.py\n",
                      0.4]
        self.assert_fake_runs_to_end(steps, "verdict's own lines were counted as repeats")

    def test_hang_stop_distinct_lines_are_not_stopped(self):
        """Control. Every line is new, for longer than N."""
        words = "alpha bravo charlie delta echo foxtrot golf hotel india juliett kilo lima mike november oscar papa quebec romeo sierra tango uniform victor whiskey xray".split()
        self.assert_fake_runs_to_end([x for word in words for x in ("step %s\n" % word, 0.5)], "distinct lines were stopped")

    def test_hang_stop_brief_repeat_then_busy_silence_is_not_stopped(self):
        """Control. A line repeats twice at once, then the child is silent and busy past N: no repeat arrives over a span of N."""
        self.assert_fake_runs_to_end(["working\n"] * 3 + [busy(10)], "a repeat span was counted through silence after the last repeated line")

    def test_hang_stop_silence_then_one_repeated_line_is_not_stopped(self):
        """Control. The span starts at the first repeated line, not at the last new one: busy silence past N, then one repeated line."""
        self.assert_fake_runs_to_end(["working\n", busy(7), "working\n", busy(7)], "the silence before the first repeated line was counted in the repeat span")

    def test_hang_stop_new_lines_among_repeats_are_not_stopped(self):
        """Control. A new line every 0.6 s, well under N, restarts the span, though half the lines repeat."""
        self.assert_runs_to_end(
            "for word in ('alpha', 'bravo', 'charlie', 'delta', 'echo', 'foxtrot', 'golf', 'hotel', 'india', 'juliett', 'kilo', 'lima', 'mike', 'november', 'oscar', 'papa', 'quebec', 'romeo', 'sierra', 'tango', 'uniform', 'victor', 'whiskey', 'xray'):\n"
            "    print('step ' + word, flush=True)\n"
            "    time.sleep(0.3)\n"
            "    print('polling', flush=True)\n"
            "    time.sleep(0.3)\n", "repeats were stopped though new lines kept arriving")

    def test_hang_stop_growing_dot_row_is_not_a_repeat(self):
        """Control. An unfinished line that grows by one dot every 0.5 s (a unittest dot row) is never a repeat."""
        self.assert_fake_runs_to_end([".", 0.5] * 24 + ["\n"], "a growing dot row was stopped")

    def test_hang_stop_a_gap_over_half_of_n_starts_the_repeat_stretch_over(self):
        """A stretch holds only while completed repeat lines keep arriving. N is 4 s and each gap is 7 s, far over N / 2, while the
        child burns CPU, so neither silence, an unfinished dot row nor ignored lines are counted as repetition."""
        gaps = {"silence": [busy(7)],
                "dot row": [".", busy(0.5)] * 14 + ["\n"],
                "ignored lines": ["verdict: still running, 1s, log=/nowhere/v.log\n", busy(0.5)] * 14}
        for name, gap in gaps.items():
            with self.subTest(gap=name):
                self.assert_fake_runs_to_end(["working\n"] * 3 + [busy(1.5), "working\n"] + gap + ["working\n", busy(2)],
                                             "the gap was counted as part of the repeat stretch")

    def test_hang_stop_blank_lines_are_not_repeats(self):
        """A blank line is ignored like a heartbeat: blank lines that keep arriving past N are no repetition."""
        self.assert_fake_runs_to_end(["\n", 0.5] * 24, "blank lines were counted as repeats")

    def test_hang_stop_repeats_with_gaps_under_half_of_n_are_stopped(self):
        """Control for the gap cases: repeats 1 s apart at N = 6 s are one stretch."""
        self.assert_fake_repeat_stop(["working\n", 1] * 22, n=6)

    def test_hang_stop_completed_progress_rows_are_not_repeats(self):
        """A large pytest run prints rows of only dots and the letters F E s x X R, alike for a long time while healthy. Such a row
        is never a repeat, with or without a trailing percent, which changes as the run goes."""
        rows = {"dots": lambda i: "." * 60, "letters": lambda i: "..F..E.s..x" * 5, "percent": lambda i: "." * 60 + " [%3d%%]" % (i * 4),
                "letters and one percent": lambda i: "sxFE.." * 8 + " [ 45%]",
                "xpass": lambda i: "..X..X" * 8, "rerun": lambda i: "R.R..R" * 8 + " [%3d%%]" % (i * 4)}
        for name, row in rows.items():
            with self.subTest(row=name):
                self.assert_fake_runs_to_end([x for i in range(24) for x in (row(i) + "\n", 0.5)],
                                             "completed pytest progress rows were stopped as repeats")

    def test_hang_stop_a_repeated_sentence_ending_in_a_percent_is_stopped(self):
        """Control for the progress rows: a percent at the end does not make an ordinary line a progress row."""
        self.assert_fake_repeat_stop(["waiting for the server [ 45%]\n", 0.5] * 40)

    def test_hang_stop_finished_test_lines_alike_but_for_digits_are_not_stopped(self):
        """One test run over and over is healthy: each line that says a test case finished is new, though it differs from the last
        only in digits, and though each is printed after a started line that repeats (decision hang-stop)."""
        started = "Test Case '-[SimTests testTap]' started (iteration %d).\n"
        shapes = {"XCTest passed": "Test Case '-[SimTests testTap]' passed (%d.234 seconds).\n",
                  "XCTest failed": "Test Case '-[SimTests testTap]' failed (%d.234 seconds).\n",
                  "XCTest skipped": "Test Case '-[SimTests testTap]' skipped (%d.234 seconds).\n",
                  "xcodebuild on a device": "Test case 'SimTests.testTap()' passed on 'iPhone 18 Pro' (%d.234 seconds)\n",
                  "Swift Testing passed": "\u2714 Test \"taps the row\" passed after %d.123 seconds.\n",
                  "Swift Testing failed": "\u2718 Test tapsTheRow() failed after %d.123 seconds with 1 issue.\n",
                  "Swift Testing in colour": "\x1b[92m\u2714\x1b[0m Test tapsTheRow() passed after %d.123 seconds.\n",
                  "Swift Testing run summary": "\u2714 Test run with 1 test in 1 suite passed after %d.123 seconds.\n"}
        for shape, line in shapes.items():
            with self.subTest(shape=shape):
                self.assert_fake_runs_to_end([x for i in range(40) for x in (started % i, 0.5, line % i)],
                                             "finished test cases were counted as repeats")

    def test_hang_stop_started_test_lines_alone_are_stopped(self):
        """Control. A loop that starts tests and finishes none is a hang."""
        lines = {"XCTest": "Test Case '-[SimTests testTap]' started (iteration %d).\n",
                 "Swift Testing": "\u25c7 Test \"taps the row\" started (iteration %d).\n"}
        for shape, line in lines.items():
            with self.subTest(shape=shape):
                self.assert_fake_repeat_stop([x for i in range(40) for x in (line % i, 0.5)])

    def test_hang_stop_a_line_that_only_mentions_passed_is_stopped(self):
        """Control. A repeated line with "passed" but no finished test case's seconds figure in its place stays a repeat."""
        lines = {"prose": "retrying %d: last run passed\n",
                 "no seconds figure": "Test Case '-[SimTests testTap]' passed (attempt %d).\n",
                 "seconds in another sentence": "health check passed, retry in %d seconds\n"}
        for name, line in lines.items():
            with self.subTest(line=name):
                self.assert_fake_repeat_stop([x for i in range(40) for x in (line % i, 0.5)])

    def test_hang_stop_repeats_after_the_last_finished_test_are_stopped(self):
        """Control. Finished lines hold the stop off only while they come: once they end, lines that only repeat are stopped."""
        names = "Alpha Bravo Charlie Delta Echo Foxtrot Golf Hotel India Juliett Kilo Lima".split()
        finished = [x for name in names for x in ("Test Case '-[SimTests test%s]' passed (1.234 seconds).\n" % name, 0.5)]
        stop, now, end, out, _, _ = self.fake_run(finished + ["retry failed\n", 0.5] * 40)
        self.assertIsNotNone(stop, "repeats after the last finished test were not stopped")
        self.assertEqual(stop[2:], (_nowindow.REPEAT_WORDS,), "the stop is not the repeat stop")
        self.assertGreater(now, len(names) * 0.5, "stopped while test cases were still finishing")
        self.assertLess(now, end, "the repeating loop ran to its end before the stop")

    @unittest.skipIf(os.name == "nt", HANG_SKIP)
    def test_hang_stop_waits_for_cpu_to_go_still_too(self):
        """The child prints once, burns CPU silently for 3 s, then sits idle. At N = 2 s the stop needs the CPU still for
        N s as well as the output, so verdict returns no earlier than the busy run's end plus N - 1 s (ps counts whole seconds).
        A stop that reads output alone would land inside the busy run and never write its end marker."""
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            busy = os.path.join(d, "busy-end.txt")
            before = ("print('FIRST-BYTE', flush=True)\n"
                      "end = time.time() + 3\n"
                      "while time.time() < end: pass\n"
                      "with open(%r, 'w') as mark: mark.write(repr(time.time()))\n" % busy)
            rc, out, child, grand, returned = self.run_hang_case(d, 2, before_sleep=before)
            self.assertTrue(os.path.exists(busy), "the child was stopped during its busy run: it never wrote its busy end")
            with open(busy, encoding="utf-8") as h: busy_end = float(h.read())
            self.assertTrue(any(l.startswith("HANG ") for l in out.splitlines()), "verdict printed no HANG line: " + out)
            self.assertGreaterEqual(returned, busy_end + 2 - 1.0,
                                    "verdict returned %.1f s after the busy run's end, before the CPU had been still for N s" % (returned - busy_end))

    @unittest.skipIf(os.name == "nt", HANG_SKIP)
    def test_hang_stop_printing_child_makes_no_process_table_read(self):
        """Control. While the child prints a new line every 0.1 s, verdict starts no ps: a process-table read happens only on
        a silent wake (decision hang-stop). The child's own ps start first proves the counting shim is on the child's PATH.
        The disk watch runs in the same wait, with both drives clear: it reads them at least once, so the watch is on. Its reads per
        tick are not bounded here: that bound needs a synthetic clock (a gap in the disk-stop cases)."""
        code = PS_SCOPE + "import time\nfor i in range(30):\n    print(chr(ord('g') + i // 10) + chr(ord('g') + i % 10), flush=True)\n    time.sleep(0.1)\nprint('END-MARK')"
        log = os.path.join(tempfile.mkdtemp(dir=RUN_FOLDER), "reads.txt")
        with watch_on():  # a CI runner sets CI, which turns the disk watch off: the case needs it on
            starts, r = self.count_ps_starts(code, 2, launcher=DISK_LAUNCH, extra=stand_in_env(log=log))
        reads = disk_floor.read_log(log)
        self.assertGreaterEqual(len(reads), 1, "scope: the disk watch read no drive while the child printed, so the reads are not counted")
        self.assertTrue(r.stdout.startswith("PASS "), r.stdout)
        self.assertGreaterEqual(starts, 1, "scope: the child's own ps start never reached the counting shim")
        self.assertEqual(starts, 1, "verdict started a process-table read while the child was printing")

    @unittest.skipIf(os.name == "nt", HANG_SKIP)
    def test_hang_stop_silent_child_makes_a_process_table_read(self):
        """While the child sits silent for 4 s at N = 1 s, verdict reads the process table on a silent wake. Main reads
        none, so the count stays at the child's one ps start."""
        code = PS_SCOPE + "import time\ntime.sleep(4)\nprint('END-MARK')"
        starts, r = self.count_ps_starts(code, 1)
        self.assertGreaterEqual(starts, 1, "scope: the child's own ps start never reached the counting shim")
        self.assertGreater(starts, 1, "verdict read no process table during 4 s of silence")

    def test_hang_stop_verdict_line_is_one_bounded_hang_line(self):
        """A hang's verdict line is one HANG line, bounded in length, that names the command and its log. No other verdict
        word prints, and verdict exits non-zero."""
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            rc, out = self.hang_output(d)
            lines = out.splitlines()
            hang = [l for l in lines if l.startswith("HANG ")]
            self.assertEqual(len(hang), 1, "want one HANG line, got %d: %s" % (len(hang), out))
            self.assertLessEqual(len(hang[0]), 300, "the HANG line is not bounded: %d chars" % len(hang[0]))
            self.assertIn("fx.py", hang[0], "the HANG line does not name the command")
            self.assertIn("log=", hang[0], "the HANG line names no log")
            self.assertFalse(any(l.startswith(("FAIL ", "PASS ", "SKIP ")) for l in lines), "a second verdict word printed: " + out)
            self.assertNotEqual(rc, 0, "a hang exits zero")

    def test_full_log_hang_prints_the_verdict_line_first(self):
        """With VERDICT_FULL_LOG=1 the HANG line is the first printed line, then the log (decision hang-stop). Today the process tree
        and the log tail print before it, so this fails on the old code."""
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            _, out = self.hang_output(d, before_sleep=HANG_EARLY, extra_env={"VERDICT_FULL_LOG": "1"})
        first = out.splitlines()[:1]
        self.assertTrue(first and first[0].startswith("HANG "), "the first line with VERDICT_FULL_LOG=1 is not the HANG line: %r" % first)

    def test_full_log_hang_prints_a_line_more_than_30_before_the_stop(self):
        """With VERDICT_FULL_LOG=1 the HANG output keeps a child's line 40 lines before the stop: the log tail is 30 lines."""
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            _, out = self.hang_output(d, before_sleep=HANG_EARLY, extra_env={"VERDICT_FULL_LOG": "1"})
        self.assertEqual(sum(l.startswith("HANG ") for l in out.splitlines()), 1, "want one HANG line: " + out)
        self.assertIn("EARLY-HANG-MARK", out.splitlines(), "the HANG output with VERDICT_FULL_LOG=1 drops a line 40 lines before the stop")

    def test_hang_without_the_switch_keeps_the_excerpt(self):
        """Control, green on the old code: with the switch unset the early line stays out, and the HANG line is still there."""
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            _, out = self.hang_output(d, before_sleep=HANG_EARLY)
        self.assertTrue(any(l.startswith("HANG ") for l in out.splitlines()), out)
        self.assertNotIn("EARLY-HANG-MARK", out.splitlines(), "the HANG excerpt with the switch unset carries a line 40 before the stop")

    def run_bounded(self, *args, **kwargs):
        """run() with HANG_CAP as its timeout: a verdict that does not return fails the case."""
        try: return run(*args, timeout=HANG_CAP, **kwargs)
        except subprocess.TimeoutExpired: self.fail("verdict did not return within %d s" % HANG_CAP)

    @unittest.skipIf(os.name == "nt", HANG_SKIP)
    def test_hang_stop_wall_clock_jump_does_not_stop_a_quiet_child(self):
        """Silence is measured on a clock a wall-clock jump cannot move. The launcher's wall clock jumps an hour between reads,
        and verdict's wakes are 1 s apart, so the wall gap from the baseline to the next wake is an hour while N = 4 s of real
        time has not passed. The child prints once, sits idle for 4 s, then prints END-MARK: it runs to that end and reads PASS.
        N is 4, not 2: a wake is at least 1 s, so with N = 2 the child would have to end inside a 1 s window the wakes do not fix."""
        code = "import time\nprint('LAST-LINE-BEFORE-SILENCE', flush=True)\ntime.sleep(4)\nprint('END-MARK')"
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            log = os.path.join(d, "v.log")
            r = self.run_bounded(code, log, {"VERDICT_HANG_SECONDS": "4"}, launcher=[sys.executable, "-c", WALL_JUMP, V])
            self.assertFalse(any(l.startswith("HANG ") for l in r.stdout.splitlines()),
                             "a wall-clock jump stopped a child that had not been silent for N s of real time: " + r.stdout)
            with open(log, encoding="utf-8") as h: full = h.read()
            self.assertIn("END-MARK", full, "the child was stopped before its end")
            self.assertTrue(r.stdout.startswith("PASS "), r.stdout)

    @unittest.skipIf(os.name == "nt", HANG_SKIP)
    def test_hang_stop_reaped_children_are_work(self):
        """A step that prints nothing, and each second starts a short CPU-burning child that exits and is reaped, is working.
        At N = 2 s verdict runs it to END-MARK and reads PASS: the CPU of a child reaped between two samples still counts (decision hang-stop)."""
        burst = "%s -c 'for i in range(6000000): pass'" % shlex.quote(sys.executable)
        script = "for i in 1 2 3 4 5 6 7 8; do %s; sleep 1; done; echo END-MARK" % burst
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            log = os.path.join(d, "v.log")
            r = self.run_bounded(None, log, {"VERDICT_HANG_SECONDS": "2"}, argv=["bash", "-c", script])
            self.assertFalse(any(l.startswith("HANG ") for l in r.stdout.splitlines()),
                             "a step whose reaped children burn CPU was stopped as a hang: " + r.stdout)
            with open(log, encoding="utf-8") as h: full = h.read()
            self.assertIn("END-MARK", full, "the step was stopped before its end")
            self.assertEqual(r.returncode, 0, r.stdout)
            self.assertTrue(r.stdout.startswith("PASS "), r.stdout)

    def hang_check_on_new_idle_pid(self, readable):
        """hang_check at N = 2 s over fabricated samples, with reaped_readable() patched to `readable`. The first silent wake takes
        the baseline: pid 100 at 1.5 s of CPU. At 2 s of silence pid 100 is still at 1.5 s and a fresh idle pid 101 (0 s) has joined.
        -> hang_check's answer on that second wake. Patching the seam with create=True keeps a missing seam a failed assert."""
        verdict = load_verdict_module()
        samples = iter([({}, {"100": 1.5}), ({}, {"100": 1.5, "101": 0.0})])
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d, open(os.path.join(d, "log.txt"), "ab") as f:
            f.write(b"LAST-LINE-BEFORE-SILENCE\n")
            f.flush()
            watch = {"seen": os.fstat(f.fileno()).st_size, "quiet": None, "base": None}
            proc = types.SimpleNamespace(pid=1)
            with mock.patch.object(verdict, "hang_sample", lambda p: next(samples)), \
                 mock.patch.object(_nowindow, "reaped_readable", lambda: readable, create=True):
                first = verdict.hang_check(proc, f, watch, 2, 0.0)
                second = verdict.hang_check(proc, f, watch, 2, 2.0)
        self.assertIsNone(first, "scope: the first silent wake takes the baseline and must stop nothing")
        return second

    def test_hang_stop_new_idle_pid_is_stopped_where_reaped_cpu_reads(self):
        """P2, the red half. Where reaped CPU can be read, a new pid with no CPU is no work: at 2 s of silence with the child's CPU
        still, hang_check returns the sample to stop on. Under the new-pid clause it returns None (decision hang-stop)."""
        stop = self.hang_check_on_new_idle_pid(True)
        self.assertIsNotNone(stop, "a fresh idle pid with no CPU counted as work where reaped CPU reads: no stop at 2 s of silence")

    def test_hang_stop_new_idle_pid_is_work_where_reaped_cpu_cannot_read(self):
        """P2, the green control. Where reaped CPU cannot be read, a new pid is the only sign of work, so hang_check does not stop (decision hang-stop)."""
        stop = self.hang_check_on_new_idle_pid(False)
        self.assertIsNone(stop, "a fresh idle pid was not counted as work where reaped CPU cannot be read: a stop at 2 s of silence")

    def hang_check_from_quiet_mark(self, verdict, proc, f):
        """hang_check at N = 2 s: quiet since 0 s, with the baseline read from the process table now, checked at 10 s with no output
        since. The baseline is a real sample, so the case reads what ps shows for the child (decision hang-stop)."""
        watch = {"seen": os.fstat(f.fileno()).st_size, "quiet": 0.0, "base": None}
        sample = verdict.hang_sample(proc)
        self.assertIsNotNone(sample, "scope: the process table gives no row for child %d, so there is no baseline to compare" % proc.pid)
        watch["base"] = sample[1]
        return verdict.hang_check(proc, f, watch, 2, 10.0)

    def wait_until(self, cond, what):
        """Polls cond() until it holds, at most HANG_CAP s. A poll on the child's state, never a fixed sleep."""
        end = time.monotonic() + HANG_CAP
        while not cond():
            if time.monotonic() > end: self.fail("fixture: %s did not happen within %d s" % (what, HANG_CAP))
            time.sleep(0.02)

    @unittest.skipIf(os.name == "nt", HANG_SKIP)
    def test_hang_stop_finished_child_not_yet_reaped_is_not_a_hang(self):
        """P2, the red half. A child that has exited 0 but is not reaped keeps a zombie row in ps, with its CPU frozen. At 10 s of
        silence after a quiet mark at 0 s, hang_check stopped it, so verdict would print HANG and exit 124 for a step that
        finished. A finished step is never a hang: hang_check returns None (decision hang-stop)."""
        verdict = load_verdict_module()
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d, open(os.path.join(d, "log.txt"), "ab") as f:
            proc = subprocess.Popen(["bash", "-c", "echo END-MARK; exit 0"], stdout=f, stderr=subprocess.DEVNULL)
            try:
                self.wait_until(lambda: zombie(proc.pid), "the child exits without being reaped")
                stop = self.hang_check_from_quiet_mark(verdict, proc, f)
            finally:
                proc.wait()  # reaps the child here, so the case leaves no zombie behind
        self.assertTrue(stop is None, "hang_check stopped a child that had exited 0 and was not yet reaped: a finished step read as a hang")

    def hang_check_from_quiet_mark_without_waitid(self, verdict, proc, f):
        """hang_check_from_quiet_mark with bin/verdict's os missing os.waitid, as on macOS before Python 3.13: exited() then reads False.
        The scope assert keeps a patch that did nothing from passing a case."""
        with mock.patch.object(verdict, "os", OsNoWaitid(os)):
            self.assertFalse(hasattr(verdict.os, "waitid"), "scope: bin/verdict's os still has waitid, so the case does not test the missing read")
            return self.hang_check_from_quiet_mark(verdict, proc, f)

    @unittest.skipIf(os.name == "nt", HANG_SKIP)
    def test_hang_stop_finished_child_not_reaped_without_waitid_is_not_a_hang(self):
        """P2, the red half, with os.waitid missing as on macOS before Python 3.13. The child is the one the case above makes: exited 0,
        not reaped, a zombie row with its CPU frozen. exited() then answers False for it, so the zombie reads as a hang and hang_check
        stops it. A finished step is never a hang: hang_check returns None (decision hang-stop)."""
        verdict = load_verdict_module()
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d, open(os.path.join(d, "log.txt"), "ab") as f:
            proc = subprocess.Popen(["bash", "-c", "echo END-MARK; exit 0"], stdout=f, stderr=subprocess.DEVNULL)
            try:
                self.wait_until(lambda: zombie(proc.pid), "the child exits without being reaped")
                stop = self.hang_check_from_quiet_mark_without_waitid(verdict, proc, f)
            finally:
                proc.wait()  # reaps the child here, so the case leaves no zombie behind
        self.assertTrue(stop is None, "hang_check stopped a child that had exited 0 and was not yet reaped, with os.waitid missing: a finished step read as a hang")

    @unittest.skipIf(os.name == "nt", HANG_SKIP)
    def test_hang_stop_live_silent_child_is_stopped_from_the_same_quiet_mark(self):
        """Control, green. A live child that prints once and then sleeps is silent and idle. Under the same quiet mark hang_check returns
        the stop, so the finished-child case cannot pass by never stopping (decision hang-stop)."""
        verdict = load_verdict_module()
        code = "import time\nprint('LAST-LINE-BEFORE-SILENCE', flush=True)\ntime.sleep(60)\n"
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d, open(os.path.join(d, "log.txt"), "ab") as f:
            proc = subprocess.Popen([sys.executable, "-c", code], stdout=f, stderr=subprocess.DEVNULL)
            try:
                self.wait_until(lambda: os.fstat(f.fileno()).st_size > 0, "the child prints its last line")
                stop = self.hang_check_from_quiet_mark(verdict, proc, f)
            finally:
                proc.kill()
                proc.wait()
        self.assertTrue(stop is not None, "hang_check did not stop a live silent idle child under the same quiet mark: the finished-child case would pass by never stopping")

    @unittest.skipIf(os.name == "nt", HANG_SKIP)
    def test_hang_stop_live_silent_child_is_stopped_without_waitid(self):
        """Control, green. With os.waitid missing, a live child that prints once and then sleeps is silent and idle, so hang_check still
        returns the stop. The zombie case beside the live control cannot pass by never stopping (decision hang-stop)."""
        verdict = load_verdict_module()
        code = "import time\nprint('LAST-LINE-BEFORE-SILENCE', flush=True)\ntime.sleep(60)\n"
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d, open(os.path.join(d, "log.txt"), "ab") as f:
            proc = subprocess.Popen([sys.executable, "-c", code], stdout=f, stderr=subprocess.DEVNULL)
            try:
                self.wait_until(lambda: os.fstat(f.fileno()).st_size > 0, "the child prints its last line")
                stop = self.hang_check_from_quiet_mark_without_waitid(verdict, proc, f)
            finally:
                proc.kill()
                proc.wait()
        self.assertTrue(stop is not None, "hang_check did not stop a live silent idle child with os.waitid missing: the zombie case would pass by never stopping")

    @unittest.skipIf(os.name == "nt", HANG_SKIP)
    def test_hang_stop_ps_down_is_no_stop(self):
        """Control. When the process-table read fails, verdict has no table to judge CPU by, so a silent child is not stopped:
        at the baseline and after N = 1 s of silence it runs its 5 s and reads PASS. Two ways for ps to fail: a ps that exits
        non-zero (an empty table, no note), and a ps that PATH finds but that cannot start (the PS_DOWN note). Both reach the no-sample
        return of hang_sample in bin/verdict: a mutant that drops it stops the child."""
        code = "import time\nprint('LAST-LINE-BEFORE-SILENCE', flush=True)\ntime.sleep(5)\nprint('END-MARK')"
        for label in ("exits non-zero", "cannot start"):
            with self.subTest(ps=label), tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
                log = os.path.join(d, "v.log")
                if label == "exits non-zero":
                    counter = os.path.join(d, "ps-starts.txt")
                    body = "#!/bin/sh\necho start >> %s\nexit 1\n" % shlex.quote(counter)
                    r = self.run_bounded(code, log, {"VERDICT_HANG_SECONDS": "1"}, shim=("ps", body))
                    starts = 0
                    if os.path.exists(counter):
                        with open(counter, encoding="utf-8") as h: starts = h.read().count("start")
                    self.assertGreaterEqual(starts, 2, "scope: verdict read no process table at the baseline and after silence")
                else:
                    bad_ps = os.path.join(d, "bad-ps")  # the whole PATH, so the exec search finds no second ps
                    _test_standin.write_standin(bad_ps, "ps", "#!%s\n" % os.path.join(d, "no-such-interpreter"))
                    self.assertIsNotNone(shutil.which("ps", path=bad_ps), "scope: the PATH does not find the ps")
                    with self.assertRaises(OSError, msg="scope: the ps on the PATH can start"):
                        subprocess.run(["ps"], env={"PATH": bad_ps}, capture_output=True, timeout=HANG_CAP)
                    r = self.run_bounded(code, log, {"VERDICT_HANG_SECONDS": "1", "PATH": bad_ps})
                self.assertFalse(any(l.startswith("HANG ") for l in r.stdout.splitlines()),
                                 "a ps with no process table stopped a silent child: " + r.stdout)
                with open(log, encoding="utf-8") as h: full = h.read()
                self.assertIn("END-MARK", full, "the silent child was stopped before its end")
                self.assertTrue(r.stdout.startswith("PASS "), r.stdout)

    def test_hang_stop_bad_env_value_says_off_and_the_step_runs(self):
        """A VERDICT_HANG_SECONDS that is no whole number (10m, 1.5) turns the hang stop off and says so once on stderr. The
        step still runs: verdict exits 0 and reads PASS, and no HANG line prints. Control: with the variable unset, the
        stop-off line does not print (decision hang-stop)."""
        code = "print('END-MARK', flush=True)"
        for value in ("10m", "1.5"):
            with self.subTest(VERDICT_HANG_SECONDS=value), tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
                r = self.run_bounded(code, os.path.join(d, "v.log"), {"VERDICT_HANG_SECONDS": value})
                self.assertEqual(r.returncode, 0, "the step ran to its end, so verdict exits 0: " + r.stdout + r.stderr)
                self.assertTrue(r.stdout.startswith("PASS "), r.stdout)
                self.assertFalse(any(l.startswith("HANG ") for l in r.stdout.splitlines()), r.stdout)
                self.assertEqual(r.stderr.count("hang stop is off"), 1, "want one stop-off line on stderr: " + r.stderr)
        with self.subTest(VERDICT_HANG_SECONDS="unset"), tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            r = self.run_bounded(code, os.path.join(d, "v.log"))
            self.assertTrue(r.stdout.startswith("PASS "), r.stdout)
            self.assertNotIn("hang stop is off", r.stdout + r.stderr, "the stop-off line printed with the variable unset")

    def test_test_failed_marker_on_exit0_is_fail(self):
        r = run("print('Test Suite All tests')\nprint('** TEST FAILED **')")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertTrue(r.stdout.startswith("FAIL "), r.stdout)
        self.assertIn("** TEST FAILED **", r.stdout)

    def test_build_failed_marker_on_exit0_is_fail(self):
        r = run("print('Build target app')\nprint('** BUILD FAILED **')")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertTrue(r.stdout.startswith("FAIL "), r.stdout)
        self.assertIn("** BUILD FAILED **", r.stdout)

    def test_zero_tests_on_exit0_is_fail_no_tests_ran(self):
        r = run("print('Test Suite All tests')\nprint('Executed 0 tests, with 0 failures (0 unexpected) in 0.000 (0.001) seconds')\nprint('** TEST SUCCEEDED **')")
        self.assertEqual(r.returncode, 1, r.stdout)
        first = r.stdout.splitlines()[0]
        self.assertTrue(first.startswith("FAIL ") and "no tests ran" in first, first)

    def test_passing_runs_raise_no_false_alarm(self):
        cases = {
            "xcodebuild success": "print('Executed 12 tests, with 0 failures (0 unexpected) in 1.2 (1.3) seconds')\nprint('** TEST SUCCEEDED **')",
            "ordinary FAIL Error assert text": "print('checking FAIL paths')\nprint('Error handler: none raised')\nprint('assert 3 == 3 passed')",
            "TEST FAILED without ** markers": "print('test_retry TEST FAILED handled, passed')",
        }
        for name, code in cases.items():
            with self.subTest(name), tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
                r = run(code, os.path.join(d, "v.log"))
                self.assertEqual(r.returncode, 0, r.stdout)
                self.assertTrue(r.stdout.startswith("PASS "), r.stdout)

    def test_test_failed_marker_keeps_command_exit_code(self):
        r = run("print('** TEST FAILED **')\nraise SystemExit(65)")
        self.assertEqual(r.returncode, 65, r.stdout)
        first = r.stdout.splitlines()[0]
        self.assertTrue(first.startswith("FAIL ") and " rc=65 " in first, first)

    def test_marker_early_in_2mib_output_is_fail(self):
        code = ("import sys\n"
                "sys.stdout.write('** TEST FAILED **\\n')\n"
                "line = 'x' * 1023 + '\\n'\n"
                "for _ in range(2048):\n"
                "    sys.stdout.write(line)\n")
        r = run(code)
        self.assertEqual(r.returncode, 1, r.stdout[:300])
        self.assertTrue(r.stdout.startswith("FAIL "), r.stdout[:300])
        self.assertIn("runner failure marker", r.stdout.splitlines()[0])

    def test_marker_straddling_tail_boundary_is_fail(self):
        # Marker occupies bytes [1000, 1018) of the run. The last 1 MiB starts at byte 1009,
        # inside the marker, so a tail-only read sees "AILED **" and no marker.
        code = ("import sys\n"
                "sys.stdout.write('a' * 1000)\n"
                "sys.stdout.write('** TEST FAILED **\\n')\n"
                "sys.stdout.write('x' * (1048576 - 9))\n")
        r = run(code)
        self.assertEqual(r.returncode, 1, r.stdout[:300])
        self.assertTrue(r.stdout.startswith("FAIL "), r.stdout[:300])
        self.assertIn("runner failure marker", r.stdout.splitlines()[0])

    def test_zero_then_nonzero_tests_is_pass(self):
        code = ("print('Test Suite Bundle A')\n"
                "print('Executed 0 tests, with 0 failures (0 unexpected) in 0.000 (0.001) seconds')\n"
                "print('Test Suite Bundle B')\n"
                "print('Executed 12 tests, with 0 failures (0 unexpected) in 1.2 (1.3) seconds')\n"
                "print('** TEST SUCCEEDED **')")
        r = run(code)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertTrue(r.stdout.startswith("PASS "), r.stdout)

    # Lines captured from a real `swift test` (Swift 6.4): the XCTest summary is always there and says 0 for a Swift Testing run.
    XCT0 = "Executed 0 tests, with 0 failures (0 unexpected) in 0.000 (0.002) seconds"
    ST_PASS = "\u2714 Test run with 1 test in 0 suites passed after 0.001 seconds."
    ST_FAIL = "\u2718 Test run with 2 tests in 0 suites failed after 0.001 seconds with 1 issue."

    def test_swift_testing_pass_on_exit0_is_pass(self):
        r = run(f"print({self.XCT0!r})\nprint({ascii(self.ST_PASS)})", extra=UTF8)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertTrue(r.stdout.startswith("PASS "), r.stdout)

    def test_swift_testing_failure_on_exit0_is_fail_even_with_xctest_tests(self):
        r = run(f"print('Executed 3 tests, with 0 failures (0 unexpected) in 0.1 (0.2) seconds')\nprint({ascii(self.ST_FAIL)})", extra=UTF8)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("runner failure marker", r.stdout.splitlines()[0])

    def test_swift_testing_line_without_suite_count_is_still_read(self):
        r = run(f"print({self.XCT0!r})\nprint('Test run with 1 test passed after 0.001 seconds.')", extra=UTF8)
        self.assertEqual(r.returncode, 0, r.stdout)
        r = run("print('Executed 3 tests, with 0 failures (0 unexpected) in 0.1 (0.2) seconds')\nprint('Test run with 2 tests failed after 0.001 seconds with 1 issue.')", extra=UTF8)
        self.assertEqual(r.returncode, 1, r.stdout)

    def test_swift_testing_zero_tests_on_exit0_is_fail_no_tests_ran(self):
        r = run(f"print({self.XCT0!r})\nprint('\\u2714 Test run with 0 tests in 0 suites passed after 0.001 seconds.')", extra=UTF8)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("no tests ran", r.stdout.splitlines()[0])

    def test_singular_one_test_is_pass(self):
        r = run("print('Executed 1 test, with 0 failures (0 unexpected) in 0.1 (0.2) seconds')")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertTrue(r.stdout.startswith("PASS "), r.stdout)

    @unittest.skipIf(os.name == "nt", "Windows blocks deleting a file verdict holds open; the child exits 1 first")
    def test_child_deleting_log_is_fail_log_unreadable(self):
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            log = os.path.join(d, "v.log")
            r = run("import os\nos.remove(os.environ['VERDICT_LOG'])", log)
            self.assertNotEqual(r.returncode, 0, r.stdout)
            first = r.stdout.splitlines()[0] if r.stdout else ""
            self.assertTrue(first.startswith("FAIL "), (r.stdout[:300], r.stderr[-300:]))
            self.assertIn("log unreadable", first)
            self.assertNotIn("Traceback", r.stdout + r.stderr)

    def test_child_truncating_log_on_exit0_is_fail_log_unreadable(self):
        # Marker is flushed into the log, then the child empties the log: verdict cannot read its markers.
        code = ("import os\n"
                "print('** TEST FAILED **', flush=True)\n"
                "open(os.environ['VERDICT_LOG'], 'w').close()")
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            r = run(code, os.path.join(d, "v.log"))
            self.assertNotEqual(r.returncode, 0, r.stdout)
            first = r.stdout.splitlines()[0] if r.stdout else ""
            self.assertTrue(first.startswith("FAIL "), (r.stdout[:300], r.stderr[-300:]))
            self.assertIn("log unreadable", first)
            self.assertNotIn("Traceback", r.stdout + r.stderr)

    def test_child_truncating_log_on_exit7_keeps_rc_and_fails_log_unreadable(self):
        code = ("import os, sys\n"
                "print('** TEST FAILED **', flush=True)\n"
                "open(os.environ['VERDICT_LOG'], 'w').close()\n"
                "sys.exit(7)")
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            r = run(code, os.path.join(d, "v.log"))
            self.assertEqual(r.returncode, 7, r.stdout)
            first = r.stdout.splitlines()[0] if r.stdout else ""
            self.assertTrue(first.startswith("FAIL ") and " rc=7 " in first, (r.stdout[:300], r.stderr[-300:]))
            self.assertIn("log unreadable", first)
            self.assertNotIn("Traceback", r.stdout + r.stderr)

    def _fail_with_child_bytes(self, expr):
        # The child writes raw bytes itself: its own print() of a non-cp1252 character would fail first.
        # PYTHONUTF8 and PYTHONIOENCODING are removed so verdict meets the machine's default encoding.
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            script = os.path.join(d, "fx.py")
            with open(script, "w", encoding="ascii") as f:
                f.write("import sys\nsys.stdout.buffer.write(%s)\nsys.stdout.flush()\nsys.exit(7)\n" % expr)
            env = {k: v for k, v in os.environ.items()
                   if k not in ("VERDICT_LOG", "VERDICT_HEARTBEAT", "STALL_WATCH_BEAT", "PYTHONUTF8", "PYTHONIOENCODING")}
            env["VERDICT_LOG"] = os.path.join(d, "v.log")
            return subprocess.run([sys.executable, V, sys.executable, script], capture_output=True, env=env, timeout=60)

    def test_non_ascii_excerpt_reaches_stdout_as_utf8(self):
        # Windows: a piped stdout is cp1252. print() of U+2192 raised UnicodeEncodeError, the FAIL
        # excerpt was lost, and verdict exited 1 instead of the child's 7.
        r = self._fail_with_child_bytes("'caf\\u00e9 \\u2192 ok\\n'.encode('utf-8')")
        err = r.stderr.decode("utf-8", "replace")
        self.assertEqual(r.returncode, 7, err[-300:])
        out = r.stdout.decode("utf-8")
        self.assertTrue(out.startswith("FAIL ") and " rc=7 " in out.splitlines()[0], out[:300])
        self.assertIn("→", out)
        self.assertNotIn("Traceback", err)

    def test_lone_non_utf8_byte_in_excerpt_does_not_crash_verdict(self):
        # A byte that is not valid UTF-8 decodes to U+FFFD in the excerpt, and cp1252 cannot print that either.
        r = self._fail_with_child_bytes("b'caf\\xe9 ok\\n'")
        err = r.stderr.decode("utf-8", "replace")
        self.assertEqual(r.returncode, 7, err[-300:])
        out = r.stdout.decode("utf-8", "replace")
        self.assertTrue(out.startswith("FAIL ") and " rc=7 " in out.splitlines()[0], out[:300])
        self.assertIn("caf", out)
        self.assertNotIn("Traceback", err)

    @unittest.skipUnless(os.name == "nt", "System32's WSL launcher exists on Windows only")
    def test_a_bare_bash_argv_runs_git_bash_not_the_wsl_launcher(self):
        # verdict's own which() scan finds System32\bash.exe (WSL) ahead of Git's bin; a bash that ran under WSL would not say Msys
        # (decision windows-bash-may-be-wsl-stub)
        if find_git_bash() is None: self.skipTest(NO_BASH_SKIP)
        r = run(argv=["bash", "-c", 'test "$(uname -o)" = Msys'], timeout=60)
        self.assertEqual(r.returncode, 0, (r.stdout[:300], r.stderr[-300:]))
        self.assertTrue(r.stdout.startswith("PASS "), r.stdout)

    # These run bin/verdict.cmd. Only the checks-windows-rest CI job proves them.
    @unittest.skipUnless(os.name == "nt", "bin/verdict.cmd is the Windows launcher: it runs on Windows only (checks-windows-rest)")
    def test_cmd_launcher_pass(self):
        r = run("print('noisy')", launcher=CMD, timeout=60)
        self.assertEqual(r.returncode, 0, (r.stdout[:300], r.stderr[-300:]))
        self.assertTrue(r.stdout.startswith("PASS "), r.stdout)
        self.assertNotIn("noisy", r.stdout)

    @unittest.skipUnless(os.name == "nt", "bin/verdict.cmd is the Windows launcher: it runs on Windows only (checks-windows-rest)")
    def test_cmd_launcher_fail_keeps_rc_and_log(self):
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            log = os.path.join(d, "v.log")
            r = run("print('FAIL boom')\nraise SystemExit(7)", log, launcher=CMD, timeout=60)
            self.assertEqual(r.returncode, 7, (r.stdout[:300], r.stderr[-300:]))
            first = r.stdout.splitlines()[0]
            self.assertTrue(first.startswith("FAIL ") and " rc=7 " in first, first)
            m = re.search(r"log=(.+)$", first)
            self.assertTrue(m and os.path.exists(m.group(1)), first)
            self.assertEqual(os.path.normcase(m.group(1)), os.path.normcase(log))
            self.assertIn("FAIL boom", open(log).read())


class FullLog(unittest.TestCase):
    """VERDICT_FULL_LOG=1: a FAIL and a HANG print the verdict line first, then the whole log, every line unchanged and in order.
    A wrapped CI step shows only verdict's output, and its full log stays on the runner (decision hang-stop). PASS and SKIP print
    no log. Unset or any other value keeps the excerpt."""
    EARLY_PLAIN ="print('EARLY-PLAIN-MARK')\nfor i in range(35): print(f'ValueError: later {i}')\nraise SystemExit(1)\n"  # no hot word on the first line

    def run_logged(self, code, extra=None, timeout=None):
        """Runs code under verdict with its log in this run's folder. -> (verdict's run, the log's lines)."""
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            log = os.path.join(d, "v.log")
            r = run(code, log, extra, timeout=timeout)
            with open(log, encoding="utf-8") as h: full = h.read().splitlines()
        return r, full

    def test_full_log_fail_prints_a_plain_line_more_than_30_before_the_end(self):
        # The excerpt keeps the last 30 hot lines, so the plain first line, 35 hot lines before the end, is dropped without the switch.
        # The CI wrap sets VERDICT_HANG_SECONDS as well, and a child may exit with any non-zero code: verdict must exit with that code.
        code = self.EARLY_PLAIN.replace("raise SystemExit(1)", "raise SystemExit(7)")
        r, _ = self.run_logged(code, {"VERDICT_FULL_LOG": "1", "VERDICT_HANG_SECONDS": "600"}, timeout=HANG_CAP)
        self.assertTrue(r.stdout.startswith("FAIL ") and " rc=7 " in r.stdout.splitlines()[0], r.stdout[:300])
        self.assertIn("EARLY-PLAIN-MARK", r.stdout.splitlines(), "the FAIL output with VERDICT_FULL_LOG=1 drops a plain line 35 hot lines before the end")
        self.assertEqual(r.returncode, 7, "verdict exits %s for a child that exits 7, with VERDICT_FULL_LOG=1 and VERDICT_HANG_SECONDS=600" % r.returncode)

    def test_full_log_fail_prints_the_verdict_line_then_the_whole_log_in_order(self):
        code = ("print('EARLY-PLAIN-MARK')\n"
                "print('FAIL: test_one (m.T.test_one)')\n"
                "print('Traceback (most recent call last):')\n"
                "print('  File \"m.py\", line 5, in test_one')\n"
                "for i in range(40): print(f'step {i} done')\n"
                "print('AssertionError: 1 != 2')\n"
                "raise SystemExit(1)\n")
        r, full = self.run_logged(code, {"VERDICT_FULL_LOG": "1"})
        lines = r.stdout.splitlines()
        self.assertTrue(lines and lines[0].startswith("FAIL "), r.stdout[:300])
        self.assertEqual(lines[1:], full, "the FAIL output is not the whole log after its verdict line: %d lines printed, %d in the log"
                         % (len(lines) - 1, len(full)))

    def test_full_log_fail_names_every_case_past_300(self):
        # The excerpt keeps at most 300 names beside the last 30 hot lines, so 400 failing cases lose their first 70 names without the switch.
        r, _ = self.run_logged("for i in range(400): print(f'FAIL: test_case_{i:03d} (m.T.test_case_{i:03d})')\nraise SystemExit(1)\n",
                               {"VERDICT_FULL_LOG": "1"})
        missing = [i for i in range(400) if f"(m.T.test_case_{i:03d})" not in r.stdout]
        self.assertEqual(missing, [], "the FAIL output with VERDICT_FULL_LOG=1 drops %d of 400 failing case names" % len(missing))

    def test_full_log_fail_prints_a_name_line_past_300_chars_unchanged(self):
        # The excerpt cuts a name line at 300 chars. This name has 35 names after it, so it is outside the 30 hot lines that stay whole.
        long_line = "FAIL: test_long_" + "x" * 400 + " LONG-END-MARK"
        code = "print(%r)\nfor i in range(35): print(f'FAIL: test_after_{i:02d}')\nraise SystemExit(1)\n" % long_line
        r, _ = self.run_logged(code, {"VERDICT_FULL_LOG": "1"})
        self.assertIn(long_line, r.stdout.splitlines(), "the FAIL output with VERDICT_FULL_LOG=1 cuts a name line past 300 chars")

    def test_full_log_fail_prints_an_early_line_from_the_first_mib_of_a_2_mib_log(self):
        # The excerpt reads only the last 1 MiB of the run (TAIL), so a line at the start of a 2 MiB log is outside it without the switch.
        code = "print('EARLY-FIRST-MIB-MARK')\nfor i in range(2200): print('x' * 1000)\nprint('FAIL boom')\nraise SystemExit(1)\n"
        r, _ = self.run_logged(code, {"VERDICT_FULL_LOG": "1"})
        self.assertIn("EARLY-FIRST-MIB-MARK", r.stdout.splitlines(), "the FAIL output with VERDICT_FULL_LOG=1 drops a line from the first MiB of a 2 MiB log")

    def test_unset_or_other_switch_values_keep_the_excerpt(self):
        # Control, green on the old code: only VERDICT_FULL_LOG=1 prints the log. Unset, empty, 0 and true keep today's excerpt.
        for value in (None, "", "0", "true"):
            with self.subTest(value=value):
                r, _ = self.run_logged(self.EARLY_PLAIN, None if value is None else {"VERDICT_FULL_LOG": value})
                self.assertNotIn("EARLY-PLAIN-MARK", r.stdout.splitlines(), "VERDICT_FULL_LOG=%r prints the whole log" % value)

    def test_fail_with_no_output_still_leads_with_the_verdict_line(self):
        # Control, green on the old code: the empty log. verdict exits 1 and its FAIL line comes first.
        r, _ = self.run_logged("raise SystemExit(1)\n", {"VERDICT_FULL_LOG": "1"})
        self.assertEqual(r.returncode, 1, r.stdout[:300])
        self.assertTrue(r.stdout.startswith("FAIL "), r.stdout[:300])

    def test_pass_and_skip_print_no_log_with_the_switch(self):
        # Control, green on the old code: PASS and SKIP print one line each, with the switch on.
        cases = (("PASS", "print('NOISY-PASS-MARK')\n"), ("SKIP", "print('NOISY-SKIP-MARK')\nprint('SKIP test_one_case')\n"))
        for word, code in cases:
            with self.subTest(verdict=word):
                r, _ = self.run_logged(code, {"VERDICT_FULL_LOG": "1"})
                self.assertEqual(r.returncode, 0, r.stdout[:300])
                self.assertTrue(r.stdout.startswith(word + " "), r.stdout[:300])
                self.assertEqual(len(r.stdout.splitlines()), 1, "%s prints more than its verdict line with VERDICT_FULL_LOG=1: %r" % (word, r.stdout[:300]))


DAY = 86400

def tmp_env(d):
    return {"TMPDIR": d, "TEMP": d, "TMP": d}

def log_folder(extra):
    """The folder bin/verdict puts its logs in: whatever tempfile resolves under the same env."""
    env = dict(os.environ); env.update(extra)
    return subprocess.run([sys.executable, "-c", "import tempfile; print(tempfile.gettempdir())"], capture_output=True, text=True, env=env, check=True).stdout.strip()

OWN_HEADER = "=== verdict run 2026-01-01 00:00:00: fx\n"  # the first line bin/verdict writes

def plant(folder, name, age_days, header=True):
    p = os.path.join(folder, name)
    open(p, "w").write((OWN_HEADER if header else "") + "old")
    t = time.time() - age_days * DAY
    os.utime(p, (t, t))
    return p

class StdinPassesThrough(unittest.TestCase):
    """A piped stdin reaches the command on every OS: `printf x | verdict cmd` feeds cmd. On Windows only a console
    stdin becomes an empty one, inside hooks/_nowindow.py: a no-window child cannot use an inherited console stdin."""

    def test_a_piped_stdin_reaches_the_command(self):
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            script = os.path.join(d, "reads.py")
            with open(script, "w") as f:
                f.write("import sys\nsys.exit(0 if sys.stdin.read() == 'piped\\n' else 3)\n")
            r = subprocess.run([sys.executable, V, sys.executable, script], input="piped\n",
                               capture_output=True, text=True, timeout=60,
                               env={k: v for k, v in os.environ.items() if k != "VERDICT_LOG"})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(r.stdout.startswith("PASS "), r.stdout)


class Prune(unittest.TestCase):
    def setUp(self):
        self.sb = tempfile.TemporaryDirectory(dir=RUN_FOLDER)
        self.extra = tmp_env(self.sb.name)
        self.folder = log_folder(self.extra)
        os.makedirs(self.folder, exist_ok=True)
    def tearDown(self):
        self.sb.cleanup()
    def go(self, code="raise SystemExit(3)"):
        return run(code, None, self.extra, timeout=60)

    def test_old_log_gone_recent_and_own_stay(self):
        old = plant(self.folder, "verdict-old.log", 8)
        recent = plant(self.folder, "verdict-recent.log", 0.5)
        r = self.go()
        self.assertEqual(r.returncode, 3, r.stdout)
        own = re.search(r"log=(.+)$", r.stdout.splitlines()[0]).group(1)
        self.assertFalse(os.path.exists(old), "8-day-old verdict log must be pruned")
        self.assertTrue(os.path.exists(recent), "a 12-hour-old verdict log must stay")
        self.assertTrue(os.path.exists(own), "the run's own log must stay")
        self.assertEqual(os.path.dirname(os.path.normcase(own)), os.path.normcase(self.folder))

    def test_a_log_over_a_day_old_is_pruned(self):
        day_old = plant(self.folder, "verdict-day-old.log", 2)
        r = self.go()
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertFalse(os.path.exists(day_old), "a 2-day-old verdict log must be pruned: the limit is one day")

    def test_old_log_in_callers_verdict_log_folder_stays(self):
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as caller:
            audit = plant(caller, "verdict-audit-q4.log", 19)
            r = run("print('x')", os.path.join(caller, "mine.log"), self.extra, timeout=60)
            self.assertEqual(r.returncode, 0, r.stdout)
            self.assertTrue(os.path.exists(audit), "a caller's VERDICT_LOG folder must never be pruned")

    def test_old_log_without_own_header_stays(self):
        foreign = plant(self.folder, "verdict-foreign-tool.log", 30, header=False)
        old = plant(self.folder, "verdict-old.log", 30)
        r = self.go("print('x')")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertTrue(os.path.exists(foreign), "a verdict-*.log without bin/verdict's header is not ours")
        self.assertFalse(os.path.exists(old), "an old log with the header is still pruned")

    def test_non_verdict_logs_never_deleted(self):
        keep = [plant(self.folder, n, 30) for n in ("other.log", "verdict-old.txt", "xverdict-old.log", "verdict.log.bak")]
        r = self.go("print('x')")
        self.assertEqual(r.returncode, 0, r.stdout)
        for p in keep: self.assertTrue(os.path.exists(p), p)

    def test_folder_named_like_a_log_is_kept(self):
        d = os.path.join(self.folder, "verdict-x.log")
        os.mkdir(d)
        inner = plant(d, "inner.txt", 30)
        t = time.time() - 30 * DAY
        os.utime(d, (t, t))
        self.go("print('x')")
        self.assertTrue(os.path.isdir(d) and os.path.exists(inner))

    def test_symlink_named_like_a_log_leaves_target(self):
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as out:
            target = plant(out, "target.txt", 30)
            link = os.path.join(self.folder, "verdict-link.log")
            try: os.symlink(target, link)
            except (OSError, NotImplementedError) as e: self.skipTest(f"no symlink here: {e}")
            self.go("print('x')")
            self.assertTrue(os.path.exists(target), "a symlink must never delete what it points at")

    @unittest.skipUnless(os.name == "nt", "junctions are Windows only")
    def test_junction_named_like_a_log_leaves_target(self):
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as out:
            target = plant(out, "target.txt", 30)
            jn = os.path.join(self.folder, "verdict-junc.log")
            m = subprocess.run(["cmd", "/c", "mklink", "/J", jn, out], capture_output=True, text=True)
            if m.returncode: self.skipTest(f"no junction here: {m.stdout}{m.stderr}")
            self.go("print('x')")
            self.assertTrue(os.path.exists(target), "a junction must never delete what it points at")

    @unittest.skipUnless(os.name == "nt", "a locked file cannot be deleted on Windows only; POSIX has no deletion failure to build")
    def test_locked_old_log_does_not_change_verdict_or_rc(self):
        old = plant(self.folder, "verdict-locked.log", 30)
        with open(old, "rb"):
            fail = self.go("print('FAIL boom')\nraise SystemExit(7)")
            ok = self.go("print('fine')")
        self.assertEqual(fail.returncode, 7, (fail.stdout, fail.stderr[-300:]))
        self.assertTrue(fail.stdout.startswith("FAIL ") and " rc=7 " in fail.stdout.splitlines()[0], fail.stdout)
        self.assertNotIn("Traceback", fail.stderr)
        self.assertEqual(ok.returncode, 0, (ok.stdout, ok.stderr[-300:]))
        self.assertTrue(ok.stdout.startswith("PASS "), ok.stdout)
        self.assertNotIn("Traceback", ok.stderr)

class MissingVerdictLine(unittest.TestCase):
    """The verdict line is the contract: a run that dies in setup must still print FAIL."""
    def test_unwritable_verdict_log_prints_fail_line(self):
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            r = run("print('x')", os.path.join(d, "no-such-dir", "v.log"), timeout=60)
        self.assertNotEqual(r.returncode, 0)
        self.assertTrue(any(l.startswith("FAIL ") for l in r.stdout.splitlines()), (r.stdout, r.stderr[-300:]))

# Skip counting: a run that skipped tests reads SKIP with the count (plan row S8, a skip is counted and shown; test-ci-standard plan).
CHUNK, OVERLAP = 1 << 20, 256  # bin/verdict's chunk and overlap
UT_ONE_SKIP = "Ran 1 test in 0.000s\n\nOK (skipped=1)\n"  # the tail of a real `python3 -m unittest`, one skipped test
XCT_SKIPPED = ("Executed 12 tests, with 3 tests skipped and 0 failures (0 unexpected) in 1.2 (1.3) seconds\n"
               "** TEST SUCCEEDED **\n")  # xcodebuild's summary form; no swift here, so it is not captured
PYTEST_OUT = "=" * 25 + " 2 passed, 1 skipped in 0.01s " + "=" * 25 + "\n"  # pytest's summary, captured here
# pytest's summary with --color=yes, captured here: each count sits between SGR codes, not word edges
PYTEST_COLOUR = ("\x1b[32m========================= \x1b[32m\x1b[1m1 passed\x1b[0m, \x1b[33m2 skipped\x1b[0m"
                 "\x1b[32m in 0.01s\x1b[0m\x1b[32m =========================\x1b[0m\n")
# XCTest's output for nested suites, in its own shape: one Executed line per class, per bundle, and for All tests
XCT_NESTED = (
    "Test Suite 'All tests' started at 2026-11-02 00:00:00.000.\n"
    "Test Suite 'MyTests.xctest' started at 2026-11-02 00:00:00.001.\n"
    "Test Suite 'FooTests' started at 2026-11-02 00:00:00.002.\n"
    "Test Case '-[FooTests testA]' started.\n"
    "Test Case '-[FooTests testA]' passed (0.001 seconds).\n"
    "Test Case '-[FooTests testB]' skipped (0.000 seconds).\n"
    "Test Suite 'FooTests' passed at 2026-11-02 00:00:00.004.\n"
    "\t Executed 2 tests, with 1 test skipped and 0 failures (0 unexpected) in 0.001 (0.003) seconds\n"
    "Test Suite 'BarTests' started at 2026-11-02 00:00:00.005.\n"
    "Test Case '-[BarTests testC]' skipped (0.000 seconds).\n"
    "Test Suite 'BarTests' passed at 2026-11-02 00:00:00.006.\n"
    "\t Executed 1 test, with 1 test skipped and 0 failures (0 unexpected) in 0.000 (0.001) seconds\n"
    "Test Suite 'MyTests.xctest' passed at 2026-11-02 00:00:00.007.\n"
    "\t Executed 3 tests, with 2 tests skipped and 0 failures (0 unexpected) in 0.001 (0.006) seconds\n"
    "Test Suite 'All tests' passed at 2026-11-02 00:00:00.008.\n"
    "\t Executed 3 tests, with 2 tests skipped and 0 failures (0 unexpected) in 0.001 (0.007) seconds\n")
# Real `node --test` output of one skipped test (node 22, captured here): TAP first, then the spec reporter.
NODE_TAP = ("TAP version 13\n# Subtest: shelved\nok 1 - shelved # SKIP\n  ---\n  duration_ms: 1.069052\n  type: 'test'\n  ...\n"
            "1..1\n# tests 1\n# suites 0\n# pass 0\n# fail 0\n# cancelled 0\n# skipped 1\n# todo 0\n# duration_ms 133.734624\n")
NODE_SPEC = ("﹣ shelved (1.003516ms) # SKIP\nℹ tests 1\nℹ suites 0\nℹ pass 0\nℹ fail 0\n"
             "ℹ cancelled 0\nℹ skipped 1\nℹ todo 0\nℹ duration_ms 102.939863\n")
HOOKS = os.path.join(HERE, "..", "hooks")


def skipped_count(line):
    """N from the first `N skipped` on a verdict line, or None."""
    m = re.search(r"\b(\d+) skipped\b", line)
    return int(m.group(1)) if m else None


def printing(text, rc=0, raw=False):
    """Child code that writes `text` byte for byte, then exits `rc`. `raw` writes UTF-8 bytes to the binary stdout: a text
    stream turns each \\n into \\r\\n on Windows, so only raw keeps a CRLF line end as it is on every platform."""
    if raw:
        return "import sys\nsys.stdout.buffer.write(%r)\nsys.stdout.flush()\nsys.exit(%d)\n" % (text.encode("utf-8"), rc)
    return "import sys\nsys.stdout.write(%s)\nsys.exit(%d)\n" % (ascii(text), rc)  # ascii: the script file stays ASCII on any locale


def unittest_run(skips, fails=0, oks=1, module_skip=False):
    """Child code: a real unittest run of `oks` passing, `skips` skipped and `fails` failing tests. Its output goes to stderr.
    `module_skip` skips the whole module in setUpModule, so the run counts no test and one skip."""
    body = ["import sys, unittest", "class T(unittest.TestCase):", "    pass"]
    for i in range(oks):
        body += ["    def test_ok%d(self):" % i, "        pass"]
    for i in range(skips):
        body += ["    def test_skip_%d(self):" % i, "        self.skipTest('shelved')"]
    for i in range(fails):
        body += ["    def test_fail_%d(self):" % i, "        self.fail('boom')"]
    if module_skip:
        body += ["def setUpModule():", "    raise unittest.SkipTest('shelved')"]
    body += ["r = unittest.main(argv=['x'], exit=False)", "sys.exit(0 if r.result.wasSuccessful() else 1)"]
    return "\n".join(body) + "\n"


def two_suites_run():
    """Child code: two unittest runs in one process, 3 skipped tests and then 1, so two summaries reach the log."""
    body = ["import sys, unittest", "class A(unittest.TestCase):"]
    body += ["    def test_a%d(self):\n        self.skipTest('shelved')" % i for i in range(3)]
    body += ["class B(unittest.TestCase):", "    def test_b(self):", "        self.skipTest('shelved')"]
    body += ["rs = [unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(c)) for c in (A, B)]",
             "sys.exit(0 if all(r.wasSuccessful() for r in rs) else 1)"]
    return "\n".join(body) + "\n"


def case_runner_run(kinds):
    """Child code: hooks/case_runner_test.run_cases over one case per kind, "ok" or "skip", so its own output reaches the log."""
    body = ["import sys", "sys.path.insert(0, %r)" % HOOKS, "import case_runner_test as cr"]
    for i, kind in enumerate(kinds):
        body += ["def case_%d():" % i, '    """case %d"""' % i]
        body += ["    raise cr.Skip('no display here')" if kind == "skip" else "    return []"]
    body += ["sys.exit(cr.run_cases([%s]))" % ", ".join("case_%d" % i for i in range(len(kinds)))]
    return "\n".join(body) + "\n"


class Skips(unittest.TestCase):
    """A skip is counted and shown, never read as a pass (plan row S8, test-ci-standard plan)."""

    def check(self, code, extra=None, timeout=120):
        """Run one fixture with its log in this run's folder, never the system temp dir."""
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            return run(code, os.path.join(d, "v.log"), extra, timeout=timeout)

    def assert_skip(self, r, count):
        first = r.stdout.splitlines()[0] if r.stdout.strip() else ""
        self.assertEqual(r.returncode, 0, (r.stdout[:300], r.stderr[-300:]))
        self.assertEqual(first.split()[:1], ["SKIP"], r.stdout[:300])
        self.assertEqual(skipped_count(first), count, first)

    def assert_fail(self, r, rc, reason):
        first = r.stdout.splitlines()[0] if r.stdout.strip() else ""
        self.assertEqual(r.returncode, rc, (r.stdout[:300], r.stderr[-300:]))
        self.assertEqual(first.split()[:1], ["FAIL"], r.stdout[:300])
        self.assertIn(reason, first)

    def assert_pass(self, r):
        self.assertEqual(r.returncode, 0, (r.stdout[:300], r.stderr[-300:]))
        self.assertEqual(r.stdout.split()[:1], ["PASS"], r.stdout[:300])

    def test_every_test_skipped_reads_skip_with_its_count(self):
        self.assert_skip(self.check(unittest_run(skips=3)), 3)

    def test_summaries_sum_over_the_whole_run(self):
        self.assert_skip(self.check(two_suites_run()), 4)

    def test_xctest_skipped_tests_are_counted(self):
        self.assert_skip(self.check(printing(XCT_SKIPPED)), 3)

    def test_pytest_summary_skips_are_counted(self):
        self.assert_skip(self.check(printing(PYTEST_OUT)), 1)

    def test_case_runner_summary_skips_are_counted(self):
        self.assert_skip(self.check(case_runner_run(["ok", "skip", "skip", "ok", "ok"])), 2)

    def test_marker_lines_with_no_summary_are_counted(self):
        self.assert_skip(self.check(printing("PASS first\nSKIP second: no keychain\nSKIPPED third\nPASS fourth\n")), 2)

    def test_colon_marker_lines_with_no_summary_are_counted(self):
        """`SKIP: <case>` is a skip line, as `SKIP <case>` is. A suite that prints only colon lines reads SKIP, not PASS."""
        self.assert_skip(self.check(printing("PASS first\nSKIP: second case\nSKIP: third case\nPASS fourth\n")), 2)

    def test_colon_summary_line_is_not_counted_on_top_of_its_cases(self):
        """A summary `SKIP: N check(s)` after N colon case lines adds no skip: the run skipped N, not N + 1."""
        self.assert_skip(self.check(printing("SKIP: a: no display\nSKIP: b: no display\nSKIP: 2 check(s) not run, none failed\n")), 2)

    def test_space_marker_lines_and_colon_summary_count_once(self):
        """The shape a suite prints as one run: `SKIP <case> :: detail` lines and a `SKIP: N check(s)` summary (the
        send-message suite). Green on the old code: it pins that the summary is not counted again."""
        self.assert_skip(self.check(printing("SKIP a :: x\nSKIP b\nSKIP: 2 check(s) not run, none failed\n")), 2)

    def test_colon_skip_line_with_a_number_counts_as_one(self):
        """`SKIP: <case>` counts even when the case name starts with a digit, as `SKIP: 404 page not built` does."""
        self.assert_skip(self.check(printing("PASS first\nSKIP: 404 page not built\nPASS second\n")), 1)

    def test_colon_summary_with_a_count_adds_nothing(self):
        """A summary `SKIP: 3 checks` after three colon case lines adds no skip: the run skipped three, not four."""
        self.assert_skip(self.check(printing("SKIP: a: no display\nSKIP: b: no display\nSKIP: c: no display\nSKIP: 3 checks\n")), 3)

    def test_colon_skip_line_naming_a_checkout_count_counts_as_one(self):
        """`SKIP: 12 checkout cases not run` is one skip: a case line, not a summary, though it starts with a count."""
        self.assert_skip(self.check(printing("PASS first\nSKIP: 12 checkout cases not run\nPASS second\n")), 1)

    def test_colon_skip_line_naming_checksums_counts_as_one(self):
        """`SKIP: 7 checksums unavailable` is one skip: "checksums" starts with the word "check", and it is a case line."""
        self.assert_skip(self.check(printing("PASS first\nSKIP: 7 checksums unavailable\nPASS second\n")), 1)

    def test_a_summary_in_the_chunk_overlap_counts_once(self):
        """bin/verdict reads 1 MiB chunks that overlap by 256 bytes, so a summary in the overlap is read twice."""
        ok_at = UT_ONE_SKIP.index("OK (skipped=1)")
        for at in (CHUNK - OVERLAP - 10, CHUNK - OVERLAP - 1, CHUNK - OVERLAP, CHUNK - OVERLAP + 1,
                   CHUNK - 128, CHUNK - 16, CHUNK - 10, CHUNK - 7, CHUNK - 1):  # the last three straddle CHUNK
            with self.subTest(summary_starts_at=at):
                code = ("import sys\n"
                        "out = sys.stdout.buffer\n"
                        "out.write(b'x' * %d + b'\\n')\n" % (at - ok_at - 1)
                        + "out.write(%r.encode())\n" % UT_ONE_SKIP
                        + "row = b'y' * 1023 + b'\\n'\n"
                        + "for _ in range(1536):\n"
                        + "    out.write(row)\n"
                        + "out.flush()\n")
                self.assert_skip(self.check(code), 1)

    def test_a_summary_with_zero_skipped_stays_pass(self):
        self.assert_pass(self.check(case_runner_run(["ok", "ok"])))

    def test_a_skip_word_inside_a_line_is_no_marker(self):
        self.assert_pass(self.check(printing("checking SKIP handling\nthe SKIPPED flag is set\nSKIPS the step\n")))

    def test_a_nonzero_exit_with_skips_is_fail_not_skip(self):
        self.assert_fail(self.check(unittest_run(skips=2, fails=1)), 1, " rc=1 ")

    def test_a_runner_failure_marker_beats_skip(self):
        self.assert_fail(self.check(printing(XCT_SKIPPED + "** TEST FAILED **\n")), 1, "runner failure marker")

    def test_no_tests_ran_beats_skip(self):
        self.assert_fail(self.check(printing(T.XCT0 + "\nRan 2 tests in 0.000s\n\nOK (skipped=2)\n")), 1, "no tests ran")


    def test_pytest_colour_summary_skips_are_counted(self):
        """pytest with --color=yes puts each count between SGR codes, so no word edge sits before its number."""
        self.assert_skip(self.check(printing(PYTEST_COLOUR)), 2)

    def test_a_coloured_marker_line_is_counted(self):
        self.assert_skip(self.check(printing("\x1b[33mSKIP\x1b[0m a: no display\n")), 1)

    def test_xctest_nested_summaries_take_the_max_not_the_sum(self):
        """XCTest prints an Executed line per class, per bundle and for All tests. They nest, so the max is the count."""
        self.assert_skip(self.check(printing(XCT_NESTED)), 2)

    def test_marker_line_and_a_zero_summary_take_the_max(self):
        """The count is the max of the summary sum and the marker-line count, so a 0 summary does not hide a SKIP line."""
        self.assert_skip(self.check(printing("SKIP a: no display\n0 skipped\n")), 1)


    def test_a_node_run_counts_its_summary_not_an_app_log_line(self):
        """A test run's own output holds an app's log line with a count before `skipped`. The runner's summary says 6, so 6 is the count."""
        app = "[Worker] Recomputed under the live logic: 3 moved, 40 unchanged, 2460 skipped\n"
        for label, summary in (("spec", "\u2139 tests 5778\n\u2139 pass 5772\n\u2139 fail 0\n\u2139 skipped 6\n"),
                               ("TAP", "# tests 5778\n# pass 5772\n# fail 0\n# skipped 6\n")):
            with self.subTest(label):
                self.assert_skip(self.check(printing(app + summary), UTF8), 6)

    def test_a_passing_unittest_run_with_a_skip_count_in_a_label_reads_pass(self):
        label = "import sys\nsys.stderr.write('the banner says 3 skipped ... ok\\n')\nsys.stderr.flush()\n"
        self.assert_pass(self.check(label + unittest_run(skips=0)))

    def test_a_skip_count_a_summary_line_holds_is_counted_beside_a_node_summary(self):
        """Control: beside a node summary that says 0, each of these lines is still a real skip count of 2."""
        zero = "\u2139 tests 3\n\u2139 pass 3\n\u2139 fail 0\n\u2139 skipped 0\n"
        for line in ("2 skipped", "  Tests  2 skipped (2)", "10 passed, 2 skipped", "== 2 skipped in 0.10s ==", "5 cases, 2 skipped", "2 skipped, 9 total", "  Tests  2 skipped | 1 todo (3)"):
            with self.subTest(line=line):
                self.assert_skip(self.check(printing(line + "\n" + zero), UTF8), 2)

    def test_node_tap_summary_skips_are_counted(self):
        self.assert_skip(self.check(printing(NODE_TAP)), 1)

    def test_node_spec_summary_skips_are_counted(self):
        self.assert_skip(self.check(printing(NODE_SPEC), UTF8), 1)

    def test_an_sgr_code_between_count_and_word_is_read(self):
        self.assert_skip(self.check(printing("\x1b[1m2\x1b[22m skipped\n")), 2)

    def test_a_huge_count_is_not_a_log_unreadable_fail(self):
        """A 5000-digit count is past Python's int digit limit. verdict must still read the run as SKIP, never FAIL log unreadable."""
        r = self.check(printing("9" * 5000 + " skipped\n"))
        first = r.stdout.splitlines()[0] if r.stdout.strip() else ""
        self.assertEqual(r.returncode, 0, (r.stdout[:300], r.stderr[-300:]))
        self.assertNotIn("log unreadable", first, r.stdout[:300])
        self.assertEqual(first.split()[:1], ["SKIP"], r.stdout[:300])


def shim_script(*lines):
    """A POSIX shell fake: it prints the token SHIM-RAN, then each line, and exits 0."""
    return "#!/bin/sh\necho SHIM-RAN\n" + "".join("echo '%s'\n" % s for s in lines) + "exit 0\n"

NO_BASH_SKIP = "the case runs a shell fake or a bash -c line, and no Git Bash is installed on this Windows machine"
EXE_SHIM_SKIP = "a shell fake cannot run under a .exe name on Windows: a .exe needs a real Windows program"

def no_git_bash():  # True on Windows with no Git Bash: the one check every shell case reads (hooks/git_bash.py)
    return os.name == "nt" and find_git_bash() is None

def bash_program():  # the bash a bash -c case starts: PATH's on POSIX; Git Bash on Windows, since System32 holds the WSL launcher
    return find_git_bash() if os.name == "nt" else "bash"

def ignore_sigint():  # a preexec_fn that starts a child with INT ignored, as a caller that ignores Ctrl-C hands it down: default_sigint's twin
    return lambda: signal.signal(signal.SIGINT, signal.SIG_IGN)

def drain_terminal(master):  # reads what verdict's terminal shows, so a verdict that writes to it never stalls on a full buffer
    try:
        while os.read(master, 65536): pass
    except OSError: pass  # nothing to read yet (the master is non-blocking), or the child side has closed

def end_terminal_run(pid, master, found):  # the cleanup of a pty run: the master first, which unblocks a write, then the pids
    try: os.close(master)
    except OSError: pass
    kill_all(found + [pid])
    try: os.waitpid(pid, 0)
    except ChildProcessError: pass  # the case already reaped verdict

class NoTestCount(unittest.TestCase):
    """A run with no test count is unknown, so it is never PASS (verification-report-unknown-reads).
    FAIL for a success marker with no count, and for a test command by argv with no count. FAIL for a
    unittest run that counts zero tests (`Ran 0 tests`), with LF or CRLF line ends, run directly or through
    sim-test. SKIP for a module skipped in setUpModule, with its count. PASS for a run that is no counted test,
    for a zero count beside any other count, and for a counted run wherever its count sits."""
    BUILD_OK = "** BUILD SUCCEEDED **"
    ST_PASS = "Test run with 3 tests passed after 0.001 seconds."  # Swift Testing's summary, no XCTest line
    XCT_12 = "Executed 12 tests, with 0 failures (0 unexpected) in 1.2 (1.3) seconds"
    assert_pass = Skips.assert_pass  # one home for the PASS check
    assert_fail = Skips.assert_fail  # one home for the FAIL check
    assert_skip = Skips.assert_skip  # one home for the SKIP check

    def run_case(self, code=None, argv=None, shim=None, newline=None):
        """Run one case with its log in this run's folder. Returns the run and the log's text. `newline=""` keeps each CRLF
        as it is: the default text read folds CR LF to LF, so a CRLF case must pass it to see its own line ends."""
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            log = os.path.join(d, "v.log")
            r = run(code, log, argv=argv, shim=shim, timeout=120)
            with open(log, encoding="utf-8", errors="replace", newline=newline) as f: full = f.read()
        return r, full

    def assert_no_count_fail(self, r):
        first = r.stdout.splitlines()[0] if r.stdout.strip() else ""
        self.assertEqual(r.returncode, 1, (r.stdout[:300], r.stderr[-300:]))
        self.assertTrue(first.startswith("FAIL "), r.stdout[:300])
        self.assertIn("no test count", first, first)

    def test_success_marker_with_no_count_is_fail(self):
        """Case 1: exit 0, a success marker, and no Executed line or Swift Testing line."""
        for marker in ("** TEST SUCCEEDED **", "** TEST EXECUTE SUCCEEDED **"):
            with self.subTest(marker=marker):
                r, full = self.run_case(code=printing("Test Suite All tests started\n%s\n" % marker))
                self.assert_no_count_fail(r)

    def test_success_marker_in_full_size_output_with_no_count_is_fail(self):
        """The marker is early in 2 MiB of output with no count: the whole run is read, and still no count."""
        code = ("import sys\n"
                "sys.stdout.write('** TEST SUCCEEDED **\\n')\n"
                "line = 'x' * 1023 + '\\n'\n"
                "for _ in range(2048):\n"
                "    sys.stdout.write(line)\n")
        r, full = self.run_case(code=code)
        self.assert_no_count_fail(r)

    @unittest.skipIf(no_git_bash(), NO_BASH_SKIP)
    def test_xcodebuild_test_by_argv_with_no_count_is_fail(self):
        """Case 2: argv[0] is xcodebuild or xcodebuild.exe, and test or test-without-building is an argument."""
        commands = (
            ["xcodebuild", "test", "-scheme", "App"],
            ["xcodebuild", "test-without-building", "-scheme", "App"],
            ["xcodebuild", "-scheme", "App", "test"],
            ["xcodebuild.exe", "test", "-scheme", "App"],
        )
        for argv in commands:
            with self.subTest(argv=" ".join(argv)):
                if os.name == "nt" and argv[0].endswith(".exe"): self.skipTest(EXE_SHIM_SKIP)
                r, full = self.run_case(argv=argv, shim=(argv[0], shim_script("Running tests")))
                self.assertIn("SHIM-RAN", full, "the fake never ran, so this run proves nothing")
                self.assert_no_count_fail(r)

    @unittest.skipIf(no_git_bash(), NO_BASH_SKIP)
    def test_swift_test_by_argv_with_no_count_is_fail(self):
        """Case 2: argv[0] is swift and argv[1] is test."""
        r, full = self.run_case(argv=["swift", "test"], shim=("swift", shim_script("Running tests")))
        self.assertIn("SHIM-RAN", full, "the fake never ran, so this run proves nothing")
        self.assert_no_count_fail(r)

    def test_build_marker_and_plain_runs_stay_pass(self):
        """Case 3: a build-for-testing marker, a Swift Testing pass line and a command with no output are PASS."""
        cases = {
            "TEST BUILD SUCCEEDED, no tests expected": printing("** TEST BUILD SUCCEEDED **\n"),
            "Swift Testing pass line alone": printing(self.ST_PASS + "\n"),
            "plain command, no output": "pass\n",
        }
        for name, code in cases.items():
            with self.subTest(name):
                r, full = self.run_case(code=code)
                self.assert_pass(r)

    @unittest.skipIf(no_git_bash(), NO_BASH_SKIP)
    def test_xcodebuild_build_and_swift_build_by_argv_stay_pass(self):
        """Case 3: a build is not a test run, so it needs no count. Each fake prints its own success line."""
        for name, body in (("xcodebuild", shim_script(self.BUILD_OK)), ("swift", shim_script("Build complete!"))):
            with self.subTest(name):
                r, full = self.run_case(argv=[name, "build"], shim=(name, body))
                self.assertIn("SHIM-RAN", full, "the fake never ran, so this run proves nothing")
                self.assert_pass(r)

    @unittest.skipIf(no_git_bash(), NO_BASH_SKIP)
    def test_xcodebuild_test_by_argv_with_count_stays_pass(self):
        """Case 3: the argv route alone never fails a run; a count that is read passes it."""
        r, full = self.run_case(argv=["xcodebuild", "test", "-scheme", "App"],
                                shim=("xcodebuild", shim_script(self.XCT_12, "** TEST SUCCEEDED **")))
        self.assertIn("SHIM-RAN", full, "the fake never ran, so this run proves nothing")
        self.assert_pass(r)

    def test_count_more_than_1_mib_before_the_marker_stays_pass(self):
        """Case 3: the count may sit anywhere in the run. Here it is 2 MiB before the marker, past any tail read."""
        code = ("import sys\n"
                "sys.stdout.write(%s + '\\n')\n"
                "line = 'x' * 1023 + '\\n'\n"
                "for _ in range(2048):\n"
                "    sys.stdout.write(line)\n"
                "sys.stdout.write('** TEST SUCCEEDED **\\n')\n") % ascii(self.XCT_12)
        r, full = self.run_case(code=code)
        self.assert_pass(r)

    def test_echoed_marker_inside_a_line_with_no_count_is_pass(self):
        """Case 1, echoed marker: a grep hit or a source line that holds the marker mid-line is not the runner's
        marker, so the run is no test run and needs no count."""
        for line in ("bin/verdict:114:    if b\"** TEST SUCCEEDED **\" in buf",
                     "foo: ** TEST SUCCEEDED **",
                     "log.txt:3:** TEST EXECUTE SUCCEEDED **"):
            with self.subTest(line=line):
                r, full = self.run_case(code=printing(line + "\n"))
                self.assertIn(line, full, "the echoed line never reached the log")
                self.assert_pass(r)

    def test_marker_at_line_start_after_space_or_colour_with_no_count_is_fail(self):
        """Case 1 keeps its FAIL: a marker that starts a line, after spaces, a tab or a colour code, is the runner's marker."""
        for line in ("  ** TEST SUCCEEDED **", "\t** TEST EXECUTE SUCCEEDED **", "\x1b[1m** TEST SUCCEEDED **\x1b[0m"):
            with self.subTest(line=ascii(line)):
                r, full = self.run_case(code=printing(line + "\n"))
                self.assert_no_count_fail(r)

    @unittest.skipIf(no_git_bash(), NO_BASH_SKIP)
    def test_swift_test_info_flags_by_argv_with_no_count_are_pass(self):
        """Case 2: swift test with an info flag runs no tests, so it needs no count and reads PASS."""
        for flag in ("--list-tests", "-l", "--help", "-h", "--show-codecov-path", "--show-bin-path"):
            with self.subTest(flag=flag):
                r, full = self.run_case(argv=["swift", "test", flag], shim=("swift", shim_script("AppTests.testFoo")))
                self.assertIn("SHIM-RAN", full, "the fake never ran, so this run proves nothing")
                self.assert_pass(r)

    def test_unittest_zero_count_on_exit0_is_fail_no_tests_ran(self):
        """A real unittest run of no tests prints `Ran 0 tests` and exits 0. The count is read, so the run is no pass."""
        r, full = self.run_case(code=unittest_run(skips=0, oks=0))
        self.assertIn("Ran 0 tests", full, "the unittest run never printed its count, so this run proves nothing")
        self.assert_fail(r, 1, "no tests ran")

    @unittest.skipIf(no_git_bash(), NO_BASH_SKIP)
    def test_unittest_zero_count_through_sim_test_is_fail_no_tests_ran(self):
        """sim-test --hold -- CMD passes its child's output on, so a zero count reads FAIL under argv sim-test too."""
        shim = ("sim-test", shim_script("Ran 0 tests in 0.000s", "", "NO TESTS RAN"))
        r, full = self.run_case(argv=["sim-test", "--hold", "--", "python3", "-m", "unittest"], shim=shim)
        self.assertIn("SHIM-RAN", full, "the fake never ran, so this run proves nothing")
        self.assert_fail(r, 1, "no tests ran")

    def test_unittest_zero_count_after_one_mib_of_output_is_fail_no_tests_ran(self):
        """Full size: the zero count sits past the first 1 MiB chunk, so the whole run is read for it."""
        code = ("import sys\n"
                "line = 'x' * 1023 + '\\n'\n"
                "for _ in range(1100):\n"
                "    sys.stdout.write(line)\n"
                "sys.stdout.write('Ran 0 tests in 0.000s\\n\\nNO TESTS RAN\\n')\n")
        r, full = self.run_case(code=code)
        self.assertIn("Ran 0 tests", full, "the zero count never reached the log, so this run proves nothing")
        self.assert_fail(r, 1, "no tests ran")

    def test_unittest_five_tests_ok_stays_pass(self):
        """Control: a real unittest run of five passing tests counts them and reads PASS."""
        r, full = self.run_case(code=unittest_run(skips=0, oks=5))
        self.assertIn("Ran 5 tests", full, "the unittest run never printed its count, so this run proves nothing")
        self.assert_pass(r)

    @unittest.skipIf(no_git_bash(), NO_BASH_SKIP)
    def test_unittest_five_tests_ok_through_sim_test_stays_pass(self):
        """Control: the same five-test output through sim-test reads PASS."""
        shim = ("sim-test", shim_script("Ran 5 tests in 0.000s", "", "OK"))
        r, full = self.run_case(argv=["sim-test", "--hold", "--", "python3", "-m", "unittest"], shim=shim)
        self.assertIn("SHIM-RAN", full, "the fake never ran, so this run proves nothing")
        self.assert_pass(r)

    def test_zero_count_quoted_inside_a_line_stays_pass(self):
        """Control: `Ran 0 tests` quoted inside a line of other text is no count, as an echoed success marker is no marker."""
        r, full = self.run_case(code=printing("checked the old log: Ran 0 tests in 0.000s\n"))
        self.assertIn("Ran 0 tests", full, "the quoted text never reached the log, so this run proves nothing")
        self.assert_pass(r)

    def test_module_skipped_in_setup_reads_skip_with_its_count(self):
        """A module whose setUpModule skips runs no test and counts one skip. It reads SKIP 1, not FAIL no tests ran."""
        r, full = self.run_case(code=unittest_run(skips=0, oks=1, module_skip=True))
        self.assertRegex(full, r"(?m)^Ran 0 tests in\b", "the unittest run never printed its zero count, so this run proves nothing")
        self.assertIn("OK (skipped=1)", full, "the module skip never reached the log, so this run proves nothing")
        self.assert_skip(r, 1)

    def test_pytest_log_with_a_line_start_ran_zero_is_pass(self):
        """A passing pytest log that holds a line-start `Ran 0 tests in` and no unittest OK or FAILED line is no unittest run: PASS."""
        lines = ["=" * 25 + " test session starts " + "=" * 25, "collected 3 items",
                 "Ran 0 tests in 0.000s", "=" * 25 + " 3 passed in 0.01s " + "=" * 25]
        r, full = self.run_case(code=printing("\n".join(lines) + "\n"))
        self.assertRegex(full, r"(?m)^Ran 0 tests in\b", "the line-start zero count never reached the log, so this run proves nothing")
        self.assertNotRegex(full, r"(?m)^(OK|FAILED)\b", "a unittest verdict line would make this a unittest run, so the case proves nothing")
        self.assert_pass(r)

    def test_zero_count_beside_an_xctest_count_stays_pass(self):
        """Control: `Ran 0 tests` beside an XCTest `Executed 12 tests` line reads PASS, since any other count beats a unittest zero."""
        r, full = self.run_case(code=printing(self.XCT_12 + "\nRan 0 tests in 0.000s\n\nNO TESTS RAN\n"))
        self.assertRegex(full, r"(?m)^Ran 0 tests in\b", "the unittest zero count never reached the log, so this run proves nothing")
        self.assertIn("Executed 12 tests", full, "the XCTest count never reached the log, so this run proves nothing")
        self.assert_pass(r)

    def test_zero_count_beside_a_unittest_count_of_five_stays_pass(self):
        """Control: a unittest run of no tests beside one of five reads PASS, since a zero count loses to any other count."""
        r, full = self.run_case(code=printing("Ran 0 tests in 0.000s\n\nNO TESTS RAN\n" + "Ran 5 tests in 0.001s\n\nOK\n"))
        self.assertRegex(full, r"(?m)^Ran 0 tests in\b", "the zero count never reached the log, so this run proves nothing")
        self.assertRegex(full, r"(?m)^Ran 5 tests in\b", "the count of five never reached the log, so this run proves nothing")
        self.assert_pass(r)

    def test_crlf_unittest_zero_count_is_fail_no_tests_ran(self):
        """A zero count whose lines end in CRLF, as a Windows log holds it. The result line sits behind a CRLF blank
        line, which the summary match did not take, so the run read PASS."""
        log_text = "Ran 0 tests in 0.000s\r\n\r\nNO TESTS RAN\r\n"
        r, full = self.run_case(code=printing(log_text, raw=True), newline="")
        self.assertIn(log_text, full, "the CRLF zero count never reached the log, so this run proves nothing")
        self.assert_fail(r, 1, "no tests ran")

    def test_crlf_module_skip_reads_skip_with_its_count(self):
        """Control: a CRLF module skipped in setUpModule (`Ran 0 tests`, then `OK (skipped=1)`) reads SKIP 1, so the CRLF
        fix keeps a skip a skip and never reads it as a zero count."""
        log_text = "Ran 0 tests in 0.000s\r\n\r\nOK (skipped=1)\r\n"
        r, full = self.run_case(code=printing(log_text, raw=True), newline="")
        self.assertIn(log_text, full, "the CRLF module skip never reached the log, so this run proves nothing")
        self.assert_skip(r, 1)


# A cut run: pytest output that stops before its summary. The rule is in CutStream's docstring.
PYTEST_START = "=" * 29 + " test session starts " + "=" * 30 + "\n"  # pytest's session header, captured here
COLOURED_START = "\x1b[32m" + "=" * 29 + " \x1b[1mtest session starts\x1b[0m " + "\x1b[32m" + "=" * 30 + "\x1b[0m\n"  # the same header with --color=yes
PYTEST_ALL_PASS = "=" * 30 + " 3 passed in 0.02s " + "=" * 30 + "\n"  # a summary with no skip; PYTEST_OUT reads SKIP
PROGRESS = "tests/test_big.py " + "." * 1000 + "\n"  # one progress line, 1,019 bytes
CUT_LINE = r"^FAIL .* rc=1[^(]*\bcut\b"  # the note sits between rc=1 and the timing
QUIET_SUMMARY = "3 passed in 0.1s\n"  # the summary `pytest -q` prints: no bars
COLLECT_ITEMS = "collected 3 items\n\n<Module tests/test_big.py>\n  <Function test_one>\n"  # what --collect-only prints after its header
COLLECT_IDS = "tests/test_big.py::test_one\ntests/test_big.py::test_two\ntests/test_big.py::test_three\n"  # -q --collect-only lists node ids
COLLECT_BARS = "=" * 30 + " 3 tests collected in 0.01s " + "=" * 30 + "\n"  # --collect-only's summary, in bars
COLLECT_QUIET = "3 tests collected in 0.01s\n"  # the same summary with -q: no bars
NO_TESTS_BARS = "=" * 30 + " no tests ran in 0.01s " + "=" * 30 + "\n"  # the summary of a run that collected nothing, in bars
NO_TESTS_QUIET = "no tests ran in 0.01s\n"  # the same summary with -q: no bars
FILTERED_BARS = "=" * 30 + " 3/103 tests collected (100 deselected) in 0.09s " + "=" * 30 + "\n"  # --collect-only under -k: a filtered count, in bars
FILTERED_QUIET = "3/103 tests collected (100 deselected) in 0.09s\n"  # the same summary with -q: no bars
QQ_LINE = "..." + " " * 70 + "[100%]\n"  # pytest 9.2's -qq output for three passing tests: progress and the percent, no summary line (80 bytes)
QQ_FULL = ("." * 70 + " [ 50%]\n") * 14000 + QQ_LINE  # over one chunk of progress lines, ending in the same [100%] line
QQ_CUT = "..." + " " * 70 + "[ 30%]\n"  # a -qq run cut at 30 percent: progress with no [100%] line
SGR_DOT = "\x1b[32m.\x1b[0m"  # one green progress char, as --color=yes writes it (pytest 9.2)
QQ_COLOUR = SGR_DOT * 3 + "\x1b[32m" + " " * 70 + "[100%]\x1b[0m\n"  # pytest 9.2's -qq --color=yes for three passing tests, captured: SGR between the chars
QQ_COLOUR_FULL = ("\x1b[32m" + "." * 70 + "\x1b[0m [ 50%]\n") * 13000 + QQ_COLOUR  # over one chunk; one SGR pair per line, not per char
QQ_COLOUR_CUT = "\x1b[32m..\x1b[0m\x1b[32m" + " " * 70 + "[ 30%]\x1b[0m\n"  # the coloured run cut at 30 percent, no [100%] line
QQ_WIDE = "..." + " " * 190 + "[100%]\n"  # pytest 9.2's -qq at COLUMNS=200 for three passing tests, captured: 199 characters, 190 spaces before [100%]
QQ_WIDE_FULL = ("." * 70 + " [ 50%]\n") * 14000 + QQ_WIDE  # over one chunk
QQ_WIDE_CUT = "..." + " " * 190 + "[ 30%]\n"  # the padded line cut at 30 percent
QQ_SUB = "..u" + " " * 70 + "[100%]\n"  # a subtest char u (subtests.py: the SUBPASSED and SUBFAILED progress char) in the last line; synthetic, no captured pytest 9.2 run holds a u on an rc-0 run
QQ_SUB_FULL = ("." * 70 + " [ 50%]\n") * 14000 + QQ_SUB  # over one chunk, ending in the u line
QQ_SUB_CUT = "..u" + " " * 70 + "[ 30%]\n"  # the subtest line cut at 30 percent
QQ_CO = "test_plain.py: 3\n\n"  # pytest 9.2's -qq --co for a three-test module, captured: per-file counts, no progress, no summary line
QQ_CO_FULL = "".join("test_%05d.py: 1\n" % i for i in range(65000))  # over one chunk, one count line per file
HANG_GUARD = 20  # seconds before a verdict counts as hung; a linear scan of one 1 MiB line finishes far below it


def straddling_body():
    """A complete run whose summary starts 40 bytes before the chunk edge, so the summary crosses that edge. Returns (body, offset)."""
    offset = CHUNK - 40
    n = (offset - len(PYTEST_START) - 1) // len(PROGRESS)
    pad = offset - len(PYTEST_START) - n * len(PROGRESS)  # 1 to len(PROGRESS) bytes: the dots that end the filler
    return PYTEST_START + PROGRESS * n + "." * (pad - 1) + "\n" + PYTEST_ALL_PASS, offset


class CutStream(unittest.TestCase):
    """A pytest run that exits 0 and stops before its summary reads FAIL, with `cut` in the note.
    Rule: the argv is pytest's, as typed: `pytest`, `py.test`, `python -m pytest`, `python -mpytest`, `env pytest`,
    `uv run pytest`, or `bash -c "python -m pytest ..."`. The argv has `-q` (not `-qq`) or the output has pytest's header
    (`=` bars around `test session starts` at a line start), and no line starts with pytest's summary: `=` bars around
    ` in <N>s`, or the bare `<counts> in <N>s` that `-q` prints. A `--collect-only` run ends `N tests collected in <N>s`,
    an empty run ends `no tests ran in <N>s`, and a filtered one ends `N/M tests collected (K deselected) in <N>s`. All
    of these count as summaries. A `-qq` run prints no summary: it reads PASS when its last progress line ends `[100%]`,
    and is cut otherwise. A subtest char `u` in that line and any padding before `[100%]` do not change that. A
    `-qq --collect-only` run prints per-file counts and no summary: it reads PASS when it prints some, and is cut when it
    prints none. Where the header sits does not matter. Colour codes are ignored. A `bash -c` line runs pytest when a
    newline or `do` starts its command, and a `#` that does not start a word is no comment. A quote in heredoc text is
    text. A pytest run with neither `-q` nor a header is never cut. A run that is not pytest is never cut, even
    when it prints pytest's header or progress lines, so `print('noisy')` reads PASS. A header quoted mid-line is no
    header. Other runners are not covered."""
    check = Skips.check  # one home for a fixture's run and its timeout
    assert_pass = Skips.assert_pass
    assert_skip = Skips.assert_skip
    assert_fail = Skips.assert_fail

    def pytest_case(self, text, args=(), form="module", timeout=120, hard=False, env=None, bash_line=None):
        """Run `text` as the output of a pytest run, and return the run. The fake pytest writes `text`, exits 0 and
        leaves a sentinel file, so a case knows the fake ran before it reads the verdict. `hard` ends the fake with
        os._exit(0) after a flush, as a test that exits mid-run does. Each form is the argv as verdict receives it:
        "module" runs `python -m pytest` and "glued" runs `python -mpytest`, through a fake package on PYTHONPATH;
        "bash" runs `bash -c "python -m pytest <args>"` through the same package; "bare" runs `pytest` and "env" runs
        `env pytest` through a fake on PATH; "uv" runs `uv run pytest` through a fake in a throwaway venv's bin.
        `bash_line` runs that line as `bash -c`, with the fake on PATH, so the line's own words decide what runs; the
        line names pytest and its args as a user types them. `env` adds variables to the run's environment."""
        if form == "uv" and os.name == "nt": raise unittest.SkipTest(UV_WIN_SKIP)
        if (form == "bash" or bash_line is not None) and no_git_bash(): raise unittest.SkipTest(POSIX_SKIP)
        if form == "uv" and shutil.which("uv") is None: raise unittest.SkipTest("uv is not installed")
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            ran, log = os.path.join(d, "ran"), os.path.join(d, "v.log")
            end = "import os, sys\nsys.stdout.write(%s)\nsys.stdout.flush()\nos._exit(0)\n" % ascii(text) if hard else printing(text)
            fake = "open(%r, 'w').close()\n" % ran + end
            # The fake's #! line: this interpreter on POSIX; on Windows `/usr/bin/env python3`, the one form write_standin reads for its .cmd twin
            shebang = "#!/usr/bin/env python3" if os.name == "nt" else "#!%s" % sys.executable
            script = shebang + "\n" + fake
            if bash_line is not None:
                os.mkdir(os.path.join(d, "d"))  # a line may `cd d` before it runs pytest
                r = run(log=log, extra=env, shim=("pytest", script), argv=[bash_program(), "-c", bash_line], timeout=timeout, cwd=d)
            elif form in ("bare", "env"):
                argv = {"bare": ["pytest"], "env": ["env", "pytest"]}[form] + list(args)
                r = run(log=log, extra=env, shim=("pytest", script), argv=argv, timeout=timeout, cwd=d)
            elif form == "uv":
                # uv finds pytest in the environment's bin before PATH (a shim on PATH loses), so the fake goes in a throwaway venv
                venv = os.path.join(d, "venv")
                subprocess.run([sys.executable, "-m", "venv", "--without-pip", venv], check=True, capture_output=True)
                with open(os.path.join(venv, "bin", "pytest"), "w") as g: g.write(script)
                os.chmod(os.path.join(venv, "bin", "pytest"), 0o755)
                r = run(log=log, extra=dict(env or {}, VIRTUAL_ENV=venv), argv=["uv", "run", "pytest"] + list(args), timeout=timeout, cwd=d)
            else:
                pkg = os.path.join(d, "pytest")
                os.mkdir(pkg)
                open(os.path.join(pkg, "__init__.py"), "w").close()
                with open(os.path.join(pkg, "__main__.py"), "w") as g: g.write(fake)
                path = os.pathsep.join(p for p in (d, os.environ.get("PYTHONPATH")) if p)
                if form == "glued": argv = [sys.executable, "-mpytest"] + list(args)
                elif form == "bash": argv = [bash_program(), "-c", " ".join(shlex.quote(p) for p in [to_python_literal_path(sys.executable), "-m", "pytest"] + list(args))]
                else: argv = [sys.executable, "-m", "pytest"] + list(args)
                r = run(log=log, extra=dict(env or {}, PYTHONPATH=path), argv=argv, timeout=timeout, cwd=d)
            self.assertTrue(os.path.exists(ran), "the fake pytest never ran, so this case proves nothing")
        return r

    def run_logged(self, code=None, argv=None, timeout=120):
        """Run one fixture as `check` does, and return the run with its log text, so a case reads its output first."""
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            log = os.path.join(d, "v.log")
            r = run(code, log, argv=argv, timeout=timeout)
            with open(log, encoding="utf-8", errors="replace") as f: full = f.read()
        return r, full

    def assert_cut(self, r):
        first = r.stdout.splitlines()[0] if r.stdout.strip() else ""
        self.assertRegex(first, CUT_LINE, f"a run cut before its summary must read FAIL with cut, got: {first!r}")
        self.assertEqual(r.returncode, 1, r.stdout[:300])

    def test_header_only_run_that_exits_0_is_cut(self):
        self.assert_cut(self.pytest_case(PYTEST_START))

    def test_run_cut_after_progress_lines_is_cut(self):
        self.assert_cut(self.pytest_case(PYTEST_START + PROGRESS * 3))

    def test_coloured_run_cut_after_progress_lines_is_cut(self):
        self.assert_cut(self.pytest_case(COLOURED_START + PROGRESS * 3))

    def test_full_size_run_cut_after_2mib_is_cut(self):
        body = PYTEST_START + PROGRESS * 2048
        self.assertGreater(len(body), CHUNK, "the fixture must hold more than one chunk")
        self.assert_cut(self.pytest_case(body))

    def test_quiet_run_cut_before_its_summary_is_fail(self):
        """`-q` prints no header, so a cut quiet run is progress lines with no summary. Its argv is pytest's, so it is cut."""
        for form in ("module", "bare"):
            with self.subTest(form=form):
                self.assert_cut(self.pytest_case(PROGRESS * 3, args=("-q",), form=form))
        with self.subTest(size="full"):
            body = PROGRESS * 2048
            self.assertGreater(len(body), CHUNK, "the fixture must hold more than one chunk")
            self.assert_cut(self.pytest_case(body, args=("-q",)))

    def test_quiet_complete_run_is_pass(self):
        """The control for the quiet cut: the same progress lines, ending in the summary `-q` prints, read as complete."""
        for form in ("module", "bare"):
            with self.subTest(form=form):
                self.assert_pass(self.pytest_case(PROGRESS * 3 + QUIET_SUMMARY, args=("-q",), form=form))
        with self.subTest(size="full"):
            self.assert_pass(self.pytest_case(PROGRESS * 2048 + QUIET_SUMMARY, args=("-q",)))

    def test_collect_only_summary_with_bars_is_pass(self):
        """`--collect-only` ends with `N tests collected in Ns`. In bars, that is a complete run."""
        for form in ("module", "bare"):
            with self.subTest(form=form):
                self.assert_pass(self.pytest_case(PYTEST_START + COLLECT_ITEMS + COLLECT_BARS, args=("--collect-only",), form=form))

    def test_collect_only_quiet_summary_is_pass(self):
        """With `-q`, `--collect-only` prints node ids and the same count with no bars. That is a complete run."""
        for form in ("module", "bare"):
            with self.subTest(form=form):
                self.assert_pass(self.pytest_case(COLLECT_IDS + COLLECT_QUIET, args=("--collect-only", "-q"), form=form))

    def test_no_tests_ran_summary_is_pass(self):
        """A run that collects nothing ends with `no tests ran in Ns`: in bars by default, bare with `-q`."""
        with self.subTest(verbosity="default"):
            self.assert_pass(self.pytest_case(PYTEST_START + "collected 0 items\n" + NO_TESTS_BARS))
        with self.subTest(verbosity="quiet"):
            self.assert_pass(self.pytest_case(NO_TESTS_QUIET, args=("-q",)))

    def test_filtered_collect_summary_is_pass(self):
        """A filtered `--collect-only` ends `N/M tests collected (K deselected) in Ns`. That is a complete run, in bars or with `-q`."""
        for form in ("module", "bare"):
            with self.subTest(form=form, verbosity="default"):
                self.assert_pass(self.pytest_case(PYTEST_START + COLLECT_ITEMS + FILTERED_BARS, args=("--collect-only",), form=form))
            with self.subTest(form=form, verbosity="quiet"):
                self.assert_pass(self.pytest_case(COLLECT_IDS + FILTERED_QUIET, args=("--collect-only", "-q"), form=form))

    def test_header_first_in_a_later_chunk_still_cuts(self):
        body = PROGRESS * 1100 + PYTEST_START + PROGRESS * 3  # 1,100 progress lines first, so the header is past the first chunk
        self.assertGreater(body.index(PYTEST_START), CHUNK, "the fixture must put the header past the first chunk")
        self.assert_cut(self.pytest_case(body))

    def test_run_with_a_summary_is_not_cut(self):
        self.assert_pass(self.pytest_case(PYTEST_START + PROGRESS * 3 + PYTEST_ALL_PASS))

    def test_coloured_complete_run_is_not_cut(self):
        self.assert_skip(self.pytest_case(COLOURED_START + PROGRESS + PYTEST_COLOUR), 2)

    def test_full_size_complete_run_is_not_cut(self):
        body = PYTEST_START + PROGRESS * 2048 + PYTEST_ALL_PASS
        self.assertGreater(len(body), CHUNK, "the fixture must hold more than one chunk")
        self.assert_pass(self.pytest_case(body))

    def test_summary_straddling_the_chunk_edge_is_not_cut(self):
        body, offset = straddling_body()
        self.assertEqual(body.index(PYTEST_ALL_PASS), offset, "the fixture must start the summary at its offset")
        self.assertGreater(offset + len(PYTEST_ALL_PASS), CHUNK, "the fixture must run the summary past the edge")
        self.assert_pass(self.pytest_case(body))

    def test_non_pytest_run_with_a_pytest_header_is_pass(self):
        """A command that is not pytest reads PASS, though its output is the output of a cut pytest run."""
        body = PYTEST_START + PROGRESS * 3
        commands = {"script": {"code": printing(body)},
                    "c": {"argv": [sys.executable, "-c", "import sys; sys.stdout.write(%s)" % ascii(body)]}}
        for name, kwargs in commands.items():
            with self.subTest(command=name):
                r, full = self.run_logged(**kwargs)
                self.assertIn(PYTEST_START.strip(), full, "the header must reach the log, or this case proves nothing")
                self.assert_pass(r)

    def test_non_pytest_progress_run_with_no_summary_is_pass(self):
        """A command that is not pytest is never cut, even with progress lines and no summary."""
        self.assert_pass(self.check(printing(PROGRESS * 3)))

    def test_one_mib_equals_line_finishes_under_the_guard(self):
        """One 1 MiB line of `=` finishes, as a plain command and as a pytest run. The scan of such a line must be
        linear, so a run still going at HANG_GUARD seconds is hung, and that is the failure."""
        line = "=" * CHUNK + "\n"
        runs = {"plain": lambda: self.check(printing(line), timeout=HANG_GUARD),
                "pytest": lambda: self.pytest_case(line, timeout=HANG_GUARD)}
        for name, go in runs.items():
            with self.subTest(run=name):
                try:
                    r = go()
                except subprocess.TimeoutExpired:
                    self.fail(f"verdict hung: still running after {HANG_GUARD} s on one 1 MiB '=' line")
                self.assertIn(r.stdout.split()[:1], (["PASS"], ["FAIL"]), r.stdout[:300])

    def test_header_quoted_mid_line_is_no_header(self):
        """A pytest run with no `-q` and a quoted header is not cut: the quoted text is no header."""
        body = "note: the pytest header is '=== test session starts ===' here\n" + PROGRESS * 3
        self.assert_pass(self.pytest_case(body))

    def test_silent_run_is_not_cut(self):
        """A pytest run with no output, no `-q` and no header is not cut. `pytest --version` has neither, so it reads PASS."""
        self.assert_pass(self.pytest_case(""))

    def test_header_then_log_truncated_under_verdict_keeps_log_unreadable(self):
        code = ("import os\n"
                f"print({PYTEST_START!r}, end='', flush=True)\n"
                "open(os.environ['VERDICT_LOG'], 'w').close()\n")
        self.assert_fail(self.check(code), 1, "log unreadable")

    def assert_argv_cut(self, form, sizes=("empty", "three")):
        """F2, a bypass: a pytest run that exits 0 mid-run reads FAIL with cut through `form`. The control for it is
        test_quiet_run_cut_before_its_summary_is_fail, which reads the same cut through `python -m pytest -q`."""
        bodies = {"empty": "", "three": PROGRESS * 3, "full": PROGRESS * 2048}
        for size in sizes:
            with self.subTest(form=form, size=size):
                body = bodies[size]
                if size == "full": self.assertGreater(len(body), CHUNK, "the full fixture must hold more than one chunk")
                self.assert_cut(self.pytest_case(body, args=("-q",), form=form, hard=True))

    def test_argv_glued_cut_run_is_fail(self):
        """F2: `python -mpytest -q` is pytest's argv, so a run it cuts reads FAIL with cut."""
        self.assert_argv_cut("glued", sizes=("empty", "three", "full"))

    def test_argv_env_cut_run_is_fail(self):
        """F2: `env pytest -q` is pytest's argv, so a run it cuts reads FAIL with cut."""
        self.assert_argv_cut("env")

    def test_argv_uv_run_cut_run_is_fail(self):
        """F2: `uv run pytest -q` is pytest's argv, so a run it cuts reads FAIL with cut. Skipped when uv is missing."""
        self.assert_argv_cut("uv")

    def test_argv_bash_c_cut_run_is_fail(self):
        """F2: `bash -c "python -m pytest -q"` is pytest's argv, so a run it cuts reads FAIL with cut."""
        self.assert_argv_cut("bash")

    def test_argv_forms_summary_run_is_pass(self):
        """Control, green on the old code: a complete `-q` run through each new form reads PASS. A fix that cuts every
        wrapped run fails here."""
        for form in ("glued", "env", "uv", "bash"):
            with self.subTest(form=form):
                self.assert_pass(self.pytest_case(PROGRESS * 3 + QUIET_SUMMARY, args=("-q",), form=form))

    def test_argv_bash_quoted_pytest_text_is_pass(self):
        """Control, green on the old code: pytest's words inside a quoted `bash -c` string run no pytest, so the run reads PASS."""
        if no_git_bash(): raise unittest.SkipTest(POSIX_SKIP)
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            r = run(log=os.path.join(d, "v.log"), argv=[bash_program(), "-c", "echo 'python3 -m pytest -q'"], cwd=d)
        self.assert_pass(r)

    def test_argv_qq_complete_run_without_summary_is_pass(self):
        """F1, a false alarm: a complete `-qq` run of passing tests prints no summary line in pytest 9.x, only progress
        that ends `[100%]`, so it reads PASS. Today it reads FAIL, cut before the pytest summary. No empty state is
        built: pytest 9.x exits 5 when `-qq` collects no test, so an rc-0 empty run is not a complete one."""
        for form in ("module", "bare"):
            with self.subTest(form=form, size="three"):
                self.assert_pass(self.pytest_case(QQ_LINE, args=("-qq",), form=form))
        with self.subTest(form="module", size="full"):
            self.assertGreater(len(QQ_FULL), CHUNK, "the full fixture must hold more than one chunk")
            self.assert_pass(self.pytest_case(QQ_FULL, args=("-qq",)))

    def test_argv_qq_cut_run_is_fail(self):
        """Control, green on the old code: a `-qq` run cut at 30 percent, with no `[100%]` line, reads FAIL with cut. A fix
        that stops counting `-qq` as quiet would pass it, so this pins that a complete `-qq` run is the one ending `[100%]`."""
        self.assert_cut(self.pytest_case(QQ_CUT, args=("-qq",), hard=True))

    def assert_complete_qq(self, three, full, args, env=None):
        """A complete run whose output is `three`, or `full` (over one chunk), reads PASS through the module and bare
        forms. Each form and size is one subtest."""
        for form in ("module", "bare"):
            with self.subTest(form=form, size="three"):
                self.assert_pass(self.pytest_case(three, args=args, form=form, env=env))
            with self.subTest(form=form, size="full"):
                self.assertGreater(len(full), CHUNK, "the full fixture must hold more than one chunk")
                self.assert_pass(self.pytest_case(full, args=args, form=form, env=env))

    def test_argv_qq_subtest_char_run_is_pass(self):
        """A complete `-qq` run whose last progress line holds the subtest char `u` reads FAIL with cut. It must read PASS."""
        self.assertRegex(QQ_SUB, r"\.\.u +\[100%\]\n\Z", "the fixture must hold u in its last progress line, or this case proves nothing")
        self.assert_complete_qq(QQ_SUB, QQ_SUB_FULL, ("-qq",))

    def test_argv_qq_coloured_run_is_pass(self):
        """With `--color=yes`, SGR codes sit between the progress chars and around `[100%]`. A complete `-qq` run like that
        reads FAIL with cut. It must read PASS."""
        self.assertIn("\x1b[0m\x1b[32m.", QQ_COLOUR, "the fixture must hold SGR codes between the progress chars, or this case proves nothing")
        self.assert_complete_qq(QQ_COLOUR, QQ_COLOUR_FULL, ("-qq", "--color=yes"))

    def test_argv_qq_padding_over_120_run_is_pass(self):
        """At COLUMNS=200 pytest pads the last progress line with more than 120 spaces before `[100%]`. The padding is no
        limit: a complete `-qq` run like that must read PASS."""
        self.assertGreater(QQ_WIDE.index("[100%]"), 3 + 120, "the fixture must pad past 120 spaces, or this case proves nothing")
        self.assert_complete_qq(QQ_WIDE, QQ_WIDE_FULL, ("-qq",), env={"COLUMNS": "200"})

    def test_argv_qq_collect_only_run_is_pass(self):
        """`pytest -qq --co` prints per-file counts, with no progress line and no summary line. A complete collect-only run
        must read PASS."""
        self.assert_complete_qq(QQ_CO, QQ_CO_FULL, ("-qq", "--co"))

    def test_argv_qq_cut_runs_of_those_shapes_stay_fail(self):
        """Control: a `-qq` run cut at 30 percent, with no `[100%]` line, reads FAIL with cut in each shape the complete-run
        cases above use: a subtest char, colour, and padding past 120. A `-qq --co` run that exits 0 before it prints
        anything reads FAIL too."""
        shapes = {"subtest char": (QQ_SUB_CUT, ("-qq",), None),
                  "colour": (QQ_COLOUR_CUT, ("-qq", "--color=yes"), None),
                  "padding": (QQ_WIDE_CUT, ("-qq",), {"COLUMNS": "200"})}
        for shape, (body, args, env) in shapes.items():
            with self.subTest(shape=shape):
                self.assert_cut(self.pytest_case(body, args=args, hard=True, env=env))
        with self.subTest(shape="collect only, no output"):
            self.assert_cut(self.pytest_case("", args=("-qq", "--co"), hard=True))

    def assert_line_cut(self, line, sizes=("empty", "three", "full")):
        """A pytest run that exits 0 mid-run, started by the bash line `line`, reads FAIL with cut. The fake pytest is first
        on PATH, so the sentinel proves the line ran it. A line with a newline in it prints its command name on more than
        one line, so the note may sit on a later line than `FAIL`."""
        bodies = {"empty": "", "three": PROGRESS * 3, "full": PROGRESS * 2048}
        for size in sizes:
            with self.subTest(line=line, size=size):
                if size == "full": self.assertGreater(len(bodies[size]), CHUNK, "the full fixture must hold more than one chunk")
                r = self.pytest_case(bodies[size], bash_line=line, hard=True)
                self.assertTrue(r.stdout.startswith("FAIL "), f"a cut run must read FAIL, got: {r.stdout[:200]!r}")
                self.assertRegex(r.stdout, r"rc=1[^(\n]*\bcut\b", "a cut run must carry rc=1 and the cut note")
                self.assertEqual(r.returncode, 1, r.stdout[:300])

    def test_bash_newline_before_pytest_cut_run_is_fail(self):
        """In `bash -c`, a newline ends a command, so `pytest -q` on the line after `cd d` runs pytest. A scanner that reads
        the two lines as one command, `cd d pytest -q`, finds no pytest and reads the cut run as PASS."""
        self.assert_line_cut("cd d\npytest -q")

    def test_bash_for_loop_pytest_cut_run_is_fail(self):
        """`do` starts a command, so `pytest -q $f` in a `for` loop runs pytest. A scanner that reads the command as `do`
        finds no pytest and reads the cut run as PASS."""
        self.assert_line_cut("for f in a; do pytest -q $f; done")

    def test_bash_newline_and_for_loop_summary_runs_are_pass(self):
        """Control: a complete `-q` run through the newline line and the `for` line reads PASS, in three and full size. A fix
        that cuts every run a shell wrapper starts fails here."""
        for line in ("cd d\npytest -q", "for f in a; do pytest -q $f; done"):
            for size, body in (("three", PROGRESS * 3 + QUIET_SUMMARY), ("full", PROGRESS * 2048 + QUIET_SUMMARY)):
                with self.subTest(line=line, size=size):
                    if size == "full": self.assertGreater(len(body), CHUNK, "the full fixture must hold more than one chunk")
                    self.assert_pass(self.pytest_case(body, bash_line=line))

    def test_scanner_hash_after_a_quoted_hash_is_cut(self):
        """A `#` inside quotes is text, and so is a `#` that follows the quote in the same word, so `pytest -q` after
        `echo 'a#b'#c;` runs pytest. A scanner that reads that second `#` as a comment drops the rest of the line."""
        self.assert_line_cut("echo 'a#b'#c; pytest -q")

    def test_scanner_apostrophe_in_heredoc_text_is_cut(self):
        """An apostrophe in heredoc text (`Don't`) is text, not an open quote, so the `pytest -q` after the heredoc runs
        pytest. A scanner that reads the apostrophe as an open quote never finds its close and reads no pytest. The heredoc
        also holds newlines, which end commands in bash, so the newline fix is needed for this case too."""
        self.assert_line_cut("cat <<EOF\nDon't\nEOF\npytest -q")

    def test_scanner_hash_in_quotes_and_apostrophe_in_comment_are_cut(self):
        """Control: a `#` inside quotes opens no comment, so `echo '#'; pytest -q` runs pytest. An apostrophe in a comment
        after pytest is text, so `pytest -q # don't` runs it too. A fix that cuts a line at its first `#` before it reads
        quotes fails the first line."""
        for line in ("echo '#'; pytest -q", "pytest -q # don't"):
            self.assert_line_cut(line)

    def test_scanner_newline_inside_quotes_is_text_pass(self):
        """Control: a newline inside single quotes is text, so the `pytest -q` in the quoted string runs no pytest, and the
        run reads PASS. A fix that splits lines before it reads quotes cuts this run."""
        if no_git_bash(): raise unittest.SkipTest(POSIX_SKIP)
        line = "echo 'x\npytest -q'"
        r, full = self.run_logged(argv=[bash_program(), "-c", line])
        self.assertIn("x\npytest -q\n", full, "the quoted text must reach the log, or this case proves nothing")
        self.assert_pass(r)


class HangLineOneHome(unittest.TestCase):
    """The HANG line's fixed words have one home, hooks/_nowindow.py. bin/verdict, bin/ci-job and every merge tool source file (merge.py
    and each family file it loads, listed by merge_tool_copy.source_files) read the line from there and copy none of it (rule
    building-allow-list-is-the-constant; decision hang-stop). The scan reads each file's string constants with ast, so a comment that
    names the words does not count, and a string that holds them does."""

    WORDS = "no output or CPU for"  # the fixed words after the name in verdict's hang line
    HOME = os.path.join(HERE, "..", "hooks", "_nowindow.py")
    USERS = [os.path.join(HERE, "..", *parts) for parts in (("bin", "verdict"), ("bin", "ci-job"))] + \
            [os.path.join(HERE, "..", *rel.split("/")) for rel in merge_tool_copy.source_files(os.path.join(HERE, ".."))]

    @staticmethod
    def constants_with(text, words):
        """The string constants of the Python source `text` that hold `words`, read with the language's own parser."""
        return [node.value for node in ast.walk(ast.parse(text)) if isinstance(node, ast.Constant) and isinstance(node.value, str) and words in node.value]

    @staticmethod
    def read(path):
        with open(path, encoding="utf-8") as f:
            return f.read()

    def test_the_hang_words_are_copied_nowhere_outside_the_home(self):
        family = [path for path in self.USERS if os.path.basename(path).startswith("merge_")]
        self.assertTrue(family, "the scan reads no merge/merge_*.py family file, so a copy there would pass unseen")
        for path in self.USERS:
            with self.subTest(path=os.path.relpath(path, HERE)):
                found = self.constants_with(self.read(path), self.WORDS)
                self.assertEqual(found, [], "%s copies the HANG line's words %r; it must read them from the one home, hooks/_nowindow.py"
                                 % (os.path.relpath(path, os.path.join(HERE, "..")), self.WORDS))

    def test_the_one_home_holds_the_words(self):
        self.assertTrue(self.constants_with(self.read(self.HOME), self.WORDS),
                        "hooks/_nowindow.py holds no HANG line words: the one home of the hang line is not built")

    def test_the_scan_reads_strings_and_not_comments(self):  # the scanner's control: a string holding the words counts, a comment does not
        text = ('# no output or CPU for, in a comment\n'
                'one = "# no output or CPU for"\n'
                'two = """\nno output or CPU for\n"""\n'
                "# don't count this: no output or CPU for\n")
        self.assertEqual(len(self.constants_with(text, self.WORDS)), 2, "the scan does not read string constants alone")


def fifty_lines_with(*lines):
    """Code that prints 50 filler lines, and each of `lines` among them, 25 lines in: merge-tool lines in the middle of a long run."""
    body = ["print('filler %d')" % i for i in range(50)]
    body[25:25] = ["print(%r)" % line for line in lines]
    return "\n".join(body) + "\n"

class ReadyPassLine(unittest.TestCase):
    """On a PASS, verdict prints its PASS line, then each line of the wrapped output that is a ready-pass line of the merge tool, word for
    word, and nothing else of the log. The merge guard reads that line from the transcript (hooks/guard_merge.py _ready_pass_shas)."""
    READY = merge.READY_PASS_FMT.format(checks="lint, guard", sha="1234abcde")  # the line merge/merge_ready_pass.py prints on a pass
    SKIPPED = merge.READY_PASS_SKIPPED_FMT.format(checks="lint, guard", sha="1234abcde", skipped=1)  # the pass beside one skipped step
    BRACKET = merge.READY_PASS_FMT.format(checks="lint, Workflow supply-chain audit (zizmor)", sha="1234abcde")  # a check name with a bracket

    def pass_lines(self, r):
        lines = r.stdout.splitlines()
        self.assertTrue(lines and lines[0].startswith("PASS "), "the run did not print its PASS line first: %r" % r.stdout)
        return lines

    def test_pass_keeps_the_ready_pass_line_after_its_pass_line(self):
        r = run(fifty_lines_with(self.READY))
        lines = self.pass_lines(r)
        self.assertEqual(r.returncode, 0)
        self.assertEqual(lines[1:], [self.READY], "a PASS drops the merge tool's ready-pass line, which the merge guard reads: %r" % r.stdout)

    def test_pass_keeps_the_skipped_ready_pass_line_after_its_pass_line(self):
        # verdict's skip count reads the line's `1 skipped`, so its first line is SKIP, not PASS: the kept line follows either first line
        r = run(fifty_lines_with(self.SKIPPED))
        lines = r.stdout.splitlines()
        self.assertEqual(r.returncode, 0)
        self.assertTrue(lines and lines[0].startswith(("PASS ", "SKIP ")), "the run did not print a pass or skip line first: %r" % r.stdout)
        self.assertEqual(lines[1:], [self.SKIPPED], "a passing run drops the skipped-step ready-pass line, which the merge guard reads: %r" % r.stdout)

    def test_pass_with_no_ready_pass_line_prints_its_pass_line_only(self):
        r = run(fifty_lines_with())
        lines = self.pass_lines(r)
        self.assertEqual(r.returncode, 0)
        self.assertEqual(len(lines), 1, "a PASS with no ready-pass line in its output prints more than its PASS line: %r" % r.stdout)

    def test_fail_with_no_ready_pass_line_prints_no_kept_line(self):  # control: a FAIL whose output holds no ready-pass line keeps its FAIL output as it is
        kept = merge.READY_PASS_FMT.split("{")[0]  # the fixed prefix of the ready-pass line, read from its one home
        r = run(fifty_lines_with() + "import sys\nprint('FAIL boom')\nsys.exit(1)\n")
        lines = r.stdout.splitlines()
        self.assertEqual(r.returncode, 1)
        self.assertTrue(lines and lines[0].startswith("FAIL "), "a failing run does not lead with its FAIL line: %r" % r.stdout)
        self.assertEqual([l for l in lines if l.startswith(kept)], [], "a FAIL with no ready-pass line in its output prints a kept line: %r" % r.stdout)
        self.assertEqual(lines[1:], ["FAIL boom"], "a FAIL with no ready-pass line in its output changed its FAIL output: %r" % r.stdout)

    def test_a_line_that_quotes_the_format_mid_line_is_not_kept(self):  # control: the format is kept at a line start only
        r = run(fifty_lines_with("note: " + self.READY))
        lines = self.pass_lines(r)
        self.assertEqual(lines[1:], [], "a PASS keeps a line that only quotes the ready-pass format mid-line: %r" % r.stdout)
        r = run(fifty_lines_with("note: " + self.BRACKET))  # the same control for a pass line whose checks hold a bracket
        lines = self.pass_lines(r)
        self.assertEqual(lines[1:], [], "a PASS keeps a mid-line quote of a ready-pass line whose checks hold a bracket: %r" % r.stdout)

    LONG = merge.READY_PASS_FMT.format(checks=", ".join("step%02d" % i for i in range(60)), sha="1234abcde")  # a 523-byte pass line
    EDGE_GAP = OVERLAP + 44  # the line starts this far before a chunk edge: past OVERLAP, so the next chunk reads it from mid-line

    def edge_run(self, before):
        """Run a wrapped command that prints `before` bytes of filler, then LONG on its own line, and exits 0. LONG starts at byte `before` of the run."""
        code = ("import sys\n"
                "out = sys.stdout.buffer\n"
                "out.write(b'x' * %d + b'\\n')\n" % (before - 1)
                + "out.write(%r.encode() + b'\\n')\n" % self.LONG
                + "out.flush()\n")
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            return run(code, log=os.path.join(d, "v.log"))

    def test_a_kept_line_that_starts_before_a_chunk_edge_prints_whole(self):
        """bin/verdict reads the run in CHUNK-byte pieces, each starting OVERLAP bytes before the last one ended. LONG starts EDGE_GAP bytes
        before an edge and runs past it. The next piece then starts mid-line, and the scan keeps the first piece's copy, which stops at the
        edge, so the line prints cut. The edges are CHUNK, where the first piece ends, and 2 * CHUNK - OVERLAP, where the second ends."""
        self.assertGreater(len(self.LONG), self.EDGE_GAP, "the fixture line must run past the edge")
        for at in (CHUNK - self.EDGE_GAP, 2 * CHUNK - OVERLAP - self.EDGE_GAP):
            with self.subTest(line_starts_at=at):
                r = self.edge_run(at)
                lines = self.pass_lines(r)
                self.assertEqual(r.returncode, 0)
                self.assertEqual(lines[1:], [self.LONG], "a kept line that starts %d bytes before a chunk edge prints cut, not whole: %r"
                                 % (self.EDGE_GAP, lines[1:]))

    def test_a_kept_line_well_inside_a_chunk_prints_whole(self):  # control: the same line in a run of the same size, away from any edge
        r = self.edge_run(CHUNK + 1000)
        lines = self.pass_lines(r)
        self.assertEqual(r.returncode, 0)
        self.assertEqual(lines[1:], [self.LONG], "a kept line well inside a chunk does not print whole: %r" % (lines[1:],))

    def test_a_fail_keeps_the_ready_pass_line_of_a_run_that_exits_1(self):
        """A passing `merge N --ready` run can print its ready-pass line and then exit 1. In merge/merge_ready_pass.py, `draft_step` on the default
        branch runs the ready checks (`run_ready_checks` prints the pass line), then raises Stop(READY_CLAIM_STOP_FMT) when the head holds
        a Record-claim commit. That stop's remedy says to mark the pull request ready by hand and run --confirm. `main`'s `except Stop`
        returns 1 for every Stop. hooks/guard_merge.py `_ready_pass_shas` reads the pass line from a bare run's result text and never reads
        its exit code, so the guard accepts the line and allows the ready mark. Under verdict this run reads FAIL, so verdict keeps the
        line beside its FAIL output, as it does beside a PASS."""
        r = run(fifty_lines_with(self.READY) + "import sys\nprint('FAIL boom')\nsys.exit(1)\n")
        lines = r.stdout.splitlines()
        self.assertEqual(r.returncode, 1)
        self.assertTrue(lines and lines[0].startswith("FAIL ") and " rc=1 " in lines[0],
                        "a run that exits 1 does not lead with its FAIL line: %r" % r.stdout)
        self.assertIn("FAIL boom", lines, "a FAIL drops its normal excerpt: %r" % r.stdout)
        self.assertEqual(lines.count(self.READY), 1, "a FAIL drops the merge tool's ready-pass line, so the ready mark the stop names is "
                         "refused, though a bare run allows it: %r" % r.stdout)

    def test_a_kept_line_the_fail_excerpt_also_holds_prints_once(self):
        """A FAIL prints its kept ready-pass lines, then its excerpt. The excerpt holds the hot lines of the log tail (FAIL, Error, assert,
        Traceback), so a kept line that is hot too prints twice unless bin/verdict drops it from the excerpt. The checks name holds the hot
        word FAIL, which makes this kept line hot."""
        hot = merge.READY_PASS_FMT.format(checks="lint, FAIL guard", sha="1234abcde")
        r = run(fifty_lines_with(hot) + "import sys\nprint('FAIL boom')\nsys.exit(1)\n")
        lines = r.stdout.splitlines()
        self.assertEqual(r.returncode, 1)
        self.assertEqual(lines.count(hot), 1, "a kept line that the FAIL excerpt also holds prints %d times, not once: %r"
                         % (lines.count(hot), r.stdout))

    def test_a_final_ready_pass_line_with_no_newline_prints(self):
        """The run's last output is the ready-pass line, with no newline after it. bin/verdict keeps the unfinished last line of the log
        (the carry) and prints it after its PASS line, as it prints a kept line that ends in a newline."""
        r = run(fifty_lines_with() + "import sys\nsys.stdout.write(%r)\nsys.stdout.flush()\n" % self.READY)
        lines = self.pass_lines(r)
        self.assertEqual(r.returncode, 0)
        self.assertEqual(lines[1:], [self.READY], "a PASS drops a ready-pass line that is the run's last output, with no newline after it: %r"
                         % r.stdout)

    def one_line_run(self, filler, text, after):
        """Run a wrapped command that prints one line: `filler` x bytes, then `text`, then `after` y bytes, then a newline. It exits 0."""
        code = ("import sys\n"
                "out = sys.stdout.buffer\n"
                "out.write(b'x' * %d + %r.encode() + b'y' * %d + b'\\n')\n"
                "out.flush()\n") % (filler, text, after)
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            return run(code, log=os.path.join(d, "v.log"))

    def test_a_kept_prefix_at_a_chunk_edge_inside_a_line_prints_no_kept_line(self):
        """bin/verdict reads the run in CHUNK-byte pieces, and a piece can start mid-line, on the kept prefix. The rest of that line is not a
        ready-pass line, so the scan skips it. A line whose unfinished part passes KEPT_CARRY is skipped the same way: it prints no kept
        line, and no partial one."""
        keep_carry = load_verdict_module().KEPT_CARRY
        with self.subTest("the kept prefix starts at a chunk edge, inside a longer line"):
            lines = self.pass_lines(self.one_line_run(CHUNK, self.READY, 0))
            self.assertEqual(lines[1:], [], "a kept prefix that starts at a chunk edge inside a longer line prints as a kept line: %r"
                             % ([l[:80] for l in lines[1:]],))
        with self.subTest("a line whose unfinished part passes KEPT_CARRY"):
            lines = self.pass_lines(self.one_line_run(CHUNK, self.READY, keep_carry + 1024))
            self.assertEqual(lines[1:], [], "a line whose unfinished part passes KEPT_CARRY prints a kept line or a partial one: %r"
                             % ([l[:80] for l in lines[1:]],))

    def test_kept_forms_are_fixed_prefixes_of_the_lines_the_guard_reads(self):
        """The kept forms are fixed prefixes of the printed lines the merge guard reads (hooks/guard_merge.py _ready_stood_shas), and each
        of those lines has a kept form. A run with no ready checks prints no pass line, so the pass formats alone do not cover it."""
        kept = getattr(load_verdict_module(), "READY_PASS_KEPT", None)
        self.assertIsNotNone(kept, "bin/verdict holds no READY_PASS_KEPT constant, so no ready-pass line is kept")
        printed = (merge.READY_PASS_FMT, merge.READY_PASS_SKIPPED_FMT, merge.READY_NO_CHECKS_LINE, merge.READY_UNCHECKED_FMT,
                   merge.READY_RECORDS_CURRENT_FMT, merge.READY_RECORDS_PUSHED_FMT, merge.READY_MERGED_FMT,
                   "merge: " + merge.READY_CLAIM_STOP_FMT)  # the stop prints "merge: " before its text
        for form in kept:
            self.assertTrue(form and "{" not in form and any(fmt.startswith(form) for fmt in printed),
                            "kept form %r is not a fixed prefix of a line the merge guard reads" % form)
        for fmt in printed:
            self.assertTrue(any(fmt.startswith(form) for form in kept), "no kept form covers %r" % fmt)


class NoChecksReadyLines(unittest.TestCase):
    """A repo that declares no merge.readyChecks prints no pass line. Its ready run prints READY_NO_CHECKS_LINE and each line that names its
    head, and the merge guard reads the head from those lines (hooks/guard_merge.py _ready_stood_shas). verdict keeps each of them, word for
    word, after its PASS line, as it keeps a pass line. The lines are built from the templates in merge/merge.py, never copied."""
    SHA = "1234abcde"
    LINES = (  # every line of the draft step that the guard reads for a run with no ready checks
        ("the no-checks line", merge.READY_NO_CHECKS_LINE),
        ("the unchecked line", merge.READY_UNCHECKED_FMT.format(n="12", sha=SHA)),
        ("the records-current line", merge.READY_RECORDS_CURRENT_FMT.format(branch="feat-x", sha=SHA)),
        ("the records-pushed line", merge.READY_RECORDS_PUSHED_FMT.format(branch="feat-x", sha=SHA)),
        ("the merged-here line", merge.READY_MERGED_FMT.format(base="main", branch="feat-x", sha=SHA)),
        ("the claim-stop line", "merge: " + merge.READY_CLAIM_STOP_FMT.format(sha=SHA, branch="feat-x", claim="D-002")),  # the stop prints "merge: " first
        ("the claim-stop line with a bracket in its claim", "merge: " + merge.READY_CLAIM_STOP_FMT.format(sha=SHA, branch="feat-x", claim="D-002 (see the lane)")),  # a claim text with a bracket
    )
    DRAFT = "merge: #12 stays a draft. Mark it ready after its draft run shows."  # a line of the draft step the guard does not read

    def kept(self, printed):
        """The lines verdict prints after its PASS line, for a run that prints `printed` in the middle of a long log."""
        r = run(fifty_lines_with(*printed))
        lines = r.stdout.splitlines()
        self.assertEqual(r.returncode, 0)
        self.assertTrue(lines and lines[0].startswith("PASS "), "the run did not print its PASS line first: %r" % r.stdout)
        return lines[1:]

    def test_no_checks_run_keeps_every_line_the_guard_reads(self):
        kept = self.kept([line for _, line in self.LINES])
        for label, line in self.LINES:
            with self.subTest(label):
                self.assertIn(line, kept, "verdict drops %s, which the merge guard reads to find the head (hooks/guard_merge.py "
                              "_ready_stood_shas): kept %r" % (label, kept))

    def test_no_checks_line_alone_is_kept(self):  # the least a no-checks run can print: its no-checks line, and no line that names a head
        self.assertEqual(self.kept([merge.READY_NO_CHECKS_LINE]), [merge.READY_NO_CHECKS_LINE],
                         "verdict drops the no-checks line of a run that prints no other step line")

    def test_no_checks_run_keeps_no_line_the_guard_does_not_read(self):  # control: the draft line names no head, and verdict keeps it as before
        self.assertEqual(self.kept([self.DRAFT]), [], "verdict keeps a draft line that the merge guard does not read")


class EnqueueLine(unittest.TestCase):
    """A bin/merge run that enqueues its pull request prints the merge tool's enqueue line (merge/merge.py QUEUED_LINE, which opens with
    MERGE_ENQUEUED_LINE, the one home in hooks/shared_names.py). verdict keeps that line, and the draft step's line that names the PR's head
    and branch (merge.READY_HEAD_FMT), after its PASS line, word for word. The Stop check
    reads it in the transcript to know the merge only enqueued the pull request (hooks/stall_watch.py scan_ci_wait). Without it, a
    `verdict bin/merge N --confirm` result is a bare PASS line, and the Stop check takes the call for a merge."""
    LINE = merge.QUEUED_LINE  # the one line the merge tool prints after `merge: #N enqueued at <sha>.`

    def test_enqueue_line_and_head_line_are_kept_after_the_pass_line(self):
        head = merge.READY_HEAD_FMT.format(n="12", sha="1234abcde", branch="feat-x")  # hooks/stall_watch.py TOOL_READY_HEAD reads it
        claim = claim_line("12", "feat-x", "1234abcde" + "0" * 31) + " (the claim step's cite)"  # the Stop and the CI watch read it
        r = run(fifty_lines_with(head, self.LINE, claim))
        lines = r.stdout.splitlines()
        self.assertEqual(r.returncode, 0)
        self.assertTrue(lines and lines[0].startswith("PASS "), "the run did not print its PASS line first: %r" % r.stdout)
        self.assertEqual(lines[1:], [head, self.LINE, claim], "verdict drops the merge tool's head line, enqueue line or claim line, which the Stop check "
                         "and the CI watch read (hooks/stall_watch.py, hooks/ci_wake.py): %r" % r.stdout)

    def test_a_line_that_quotes_the_enqueue_line_mid_line_is_not_kept(self):  # control: the line is kept at a line start only
        r = run(fifty_lines_with("note: " + self.LINE))
        lines = r.stdout.splitlines()
        self.assertTrue(lines and lines[0].startswith("PASS "), "the run did not print its PASS line first: %r" % r.stdout)
        self.assertEqual(lines[1:], [], "verdict keeps a line that only quotes the enqueue line mid-line: %r" % r.stdout)


# A run whose own summary names a failing test: unittest's `FAILED (...)` after `Ran N tests`, pytest's `N failed` summary, node's `# fail N` and `ℹ fail N`.
UT_FAILED_ONE = "Ran 1 test in 0.001s\n\nFAILED (failures=1)\n"  # the tail of `python3 -m unittest` for one failing test
UT_FAILED_ERRORS = "Ran 2 tests in 0.002s\n\nFAILED (errors=2)\n"
UT_FAILED_FIVE = "Ran 5 tests in 0.002s\n\nFAILED (failures=1)\n"
# The tail of the same one-test run under FORCE_COLOR=1 (python 3.15 unittest, captured): the result word sits between SGR codes
UT_FAILED_COLOUR = ("----------------------------------------------------------------------\nRan 1 test in 0.001s\n\n"
                    "\x1b[1;31mFAILED\x1b[0m (\x1b[1;31mfailures=1\x1b[0m)\n")
UT_OK_FAILED_WORDS = ("test_FAILED_word_in_name (__main__.T.test_FAILED_word_in_name) ... ok\n"
                      "retry: FAILED to reach the cache, using the fallback\n"
                      "FAILED lookups are counted in the cache stats\n"  # a line that starts with the word, before the count: no summary
                      "----------------------------------------------------------------------\n"
                      "Ran 3 tests in 0.001s\n\nOK\n")
PYTEST_FAILED = "".join([  # one list item per line: adjacent literals would join before a `* 30`, which repeats the text
    "=" * 29 + " test session starts " + "=" * 30 + "\n",
    "collected 3 items\n\n",
    "test_x.py .FF" + " " * 60 + "[100%]\n\n",
    "=" * 30 + " short test summary info " + "=" * 30 + "\n",
    "FAILED test_x.py::test_b - assert 1 == 2\n",
    "FAILED test_x.py::test_c - assert 1 == 2\n",
    "=" * 30 + " 2 failed, 1 passed in 0.02s " + "=" * 30 + "\n"])  # the summary line the fix must read
PYTEST_QUIET_FAILED = "FF.   [100%]\n2 failed, 1 passed in 0.02s\n"  # the `-q` form: no bars around the summary
# Node's TAP reporter for one failing test, trimmed to the lines verdict reads (node 26 shape)
NODE_TAP_FAILED = ("TAP version 13\n# Subtest: shelved\nnot ok 1 - shelved\n  ---\n  error: 'Expected values to be strictly equal'\n  ...\n"
                   "1..1\n# tests 1\n# suites 0\n# pass 0\n# fail 1\n# cancelled 0\n# skipped 0\n# todo 0\n# duration_ms 100.643791\n")
# Node's spec reporter for the same failing test: the summary counts, then the `✖ failing tests:` header the spec reporter prints
NODE_SPEC_FAILED = ("✖ shelved (0.776958ms)\nℹ tests 1\nℹ suites 0\nℹ pass 0\nℹ fail 1\nℹ cancelled 0\nℹ skipped 0\nℹ todo 0\nℹ duration_ms 119.9335\n\n"
                    "✖ failing tests:\n\ntest at fail_node.test.mjs:3:1\n✖ shelved (0.776958ms)\n")
NODE_TAP_OK = ("TAP version 13\nok 1 - a\nok 2 - b\nok 3 - c\n1..3\n"
               "# tests 3\n# suites 0\n# pass 3\n# fail 0\n# cancelled 0\n# skipped 0\n# todo 0\n# duration_ms 1.2\n")
# Node's spec summary when colour is on: each count line is wrapped in SGR codes, so `fail 1` never starts its line
NODE_SPEC_FAILED_COLOUR = ("\x1b[34mℹ\x1b[39m tests 1\n\x1b[34mℹ\x1b[39m pass 0\n\x1b[34mℹ\x1b[39m fail 1\n")
# unittest's tail for a run that collected no test, with colour on: the OK sits between SGR codes
UT_ZERO_COLOUR = "Ran 0 tests in 0.000s\n\n\x1b[32mOK\x1b[0m\n"

class FailedSummary(unittest.TestCase):
    """A run whose own summary names a failing test reads FAIL, whatever its exit code (slug verdict-reads-failed-summary).
    The summaries read: unittest's `FAILED (...)` after `Ran N tests`, pytest's `N failed` (`===` bars and `-q`), and node's
    `# fail N` (TAP) and `ℹ fail N` (spec). A run that names no failure stays PASS."""
    pytest_case = CutStream.pytest_case  # one home for the fake pytest run (argv as typed)
    assert_pass = Skips.assert_pass  # one home for the PASS check

    def case(self, text, args=(), pytest=False, extra=None):
        """Run `text` as one verdict run with its log in this run's folder. Returns the run and the log's text, so a
        case shows its fixture reached the log before it reads the verdict."""
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d:
            log = os.path.join(d, "v.log")
            env = dict(UTF8, **(extra or {}))
            if pytest: r = self.pytest_case(text, args=args, env=dict(env, VERDICT_LOG=log))  # the fake's own run keeps the log named here
            else: r = run(printing(text), log, env, timeout=120)
            with open(log, encoding="utf-8", errors="replace") as f: full = f.read()
        return r, full

    def assert_failed(self, r):
        first = r.stdout.splitlines()[0] if r.stdout.strip() else ""
        self.assertNotEqual(r.returncode, 0, (r.stdout[:300], r.stderr[-300:]))
        self.assertEqual(first.split()[:1], ["FAIL"], r.stdout[:300])

    def test_unittest_failed_summary_on_exit0_is_fail(self):
        """A unittest run with one failure, `Ran 1 test` and `FAILED (failures=1)`, exits 0 under a wrapper: FAIL."""
        r, full = self.case(UT_FAILED_ONE)
        self.assertIn("FAILED (failures=1)", full, "the unittest summary never reached the log, so this run proves nothing")
        self.assert_failed(r)

    def test_unittest_errors_summary_on_exit0_is_fail(self):
        """`FAILED (errors=2)` after `Ran 2 tests`, exit 0: FAIL."""
        r, full = self.case(UT_FAILED_ERRORS)
        self.assertIn("FAILED (errors=2)", full, "the unittest summary never reached the log, so this run proves nothing")
        self.assert_failed(r)

    def test_unittest_five_tests_failed_summary_on_exit0_is_fail(self):
        """`FAILED (failures=1)` after `Ran 5 tests`, exit 0: FAIL for any count, not only zero."""
        r, full = self.case(UT_FAILED_FIVE)
        self.assertIn("Ran 5 tests", full, "the count of five never reached the log, so this run proves nothing")
        self.assert_failed(r)

    def test_unittest_forced_colour_failed_summary_on_exit0_is_fail(self):
        """Under FORCE_COLOR=1 the result word sits between SGR codes, and the summary is still a failure: FAIL."""
        r, full = self.case(UT_FAILED_COLOUR, extra={"FORCE_COLOR": "1"})
        self.assertIn("\x1b[1;31mFAILED", full, "the coloured summary never reached the log, so this run proves nothing")
        self.assert_failed(r)

    def test_unittest_zero_tests_coloured_ok_on_exit0_is_fail_no_tests_ran(self):
        """`Ran 0 tests` then an `OK` wrapped in colour codes, exit 0: FAIL, and the FAIL line says `no tests ran`."""
        r, full = self.case(UT_ZERO_COLOUR)
        self.assertIn("Ran 0 tests", full, "the zero count never reached the log, so this run proves nothing")
        self.assert_failed(r)
        self.assertIn("no tests ran", r.stdout.splitlines()[0], r.stdout[:300])

    def test_control_unittest_ok_with_failed_word_in_name_or_log_is_pass(self):
        """Control: a passing run, `Ran 3 tests` then `OK`, with the word FAILED in a test name and in log lines that
        start no summary, is PASS."""
        r, full = self.case(UT_OK_FAILED_WORDS)
        self.assertRegex(full, r"(?m)^Ran 3 tests in\b", "the passing count never reached the log, so this run proves nothing")
        self.assertIn("test_FAILED_word_in_name", full, "the test name never reached the log, so this run proves nothing")
        self.assert_pass(r)

    def test_pytest_failed_summary_on_exit0_is_fail(self):
        """pytest's `=== 2 failed, 1 passed in 0.02s ===` line, exit 0 through the fake pytest: FAIL."""
        r, full = self.case(PYTEST_FAILED, pytest=True)
        self.assertIn("2 failed, 1 passed", full, "the pytest summary never reached the log, so this run proves nothing")
        self.assert_failed(r)

    def test_pytest_quiet_failed_summary_on_exit0_is_fail(self):
        """pytest `-q` prints `2 failed, 1 passed in 0.02s` with no bars, exit 0: FAIL."""
        r, full = self.case(PYTEST_QUIET_FAILED, args=("-q",), pytest=True)
        self.assertIn("2 failed, 1 passed", full, "the pytest -q summary never reached the log, so this run proves nothing")
        self.assert_failed(r)

    def test_control_pytest_passing_summary_is_pass(self):
        """Control: pytest's `=== 3 passed in 0.02s ===` line, exit 0: PASS."""
        r, full = self.case(PYTEST_ALL_PASS, pytest=True)
        self.assertIn("3 passed", full, "the pytest summary never reached the log, so this run proves nothing")
        self.assert_pass(r)

    def test_node_tap_failed_summary_on_exit0_is_fail(self):
        """node --test's TAP `# fail 1`, exit 0: FAIL."""
        r, full = self.case(NODE_TAP_FAILED)
        self.assertIn("# fail 1", full, "the node summary never reached the log, so this run proves nothing")
        self.assert_failed(r)

    def test_node_spec_failed_summary_on_exit0_is_fail(self):
        """node's spec reporter, `ℹ fail 1` beside its `✖ failing tests:` header, exit 0: FAIL."""
        r, full = self.case(NODE_SPEC_FAILED)
        self.assertIn("ℹ fail 1", full, "the node spec summary never reached the log, so this run proves nothing")
        self.assert_failed(r)

    def test_node_spec_coloured_failed_summary_on_exit0_is_fail(self):
        """node's spec summary with colour codes around each count, `\\x1b[34mℹ\\x1b[39m fail 1`, exit 0: FAIL."""
        r, full = self.case(NODE_SPEC_FAILED_COLOUR)
        self.assertIn("\x1b[34mℹ\x1b[39m fail 1", full, "the coloured node summary never reached the log, so this run proves nothing")
        self.assert_failed(r)

    def test_control_node_tap_passing_summary_is_pass(self):
        """Control: node's TAP `# fail 0` with `# pass 3`, exit 0: PASS."""
        r, full = self.case(NODE_TAP_OK)
        self.assertIn("# fail 0", full, "the node summary never reached the log, so this run proves nothing")
        self.assert_pass(r)

# The Windows tree kill of hooks/_nowindow.py: kill_tree on Windows, and run(..., tree=True) when its timeout fires. Each case starts a
# real tree shaped like a cut run (python root, bash, python child, python grandchild). Every level is judged by a process handle:
# WaitForSingleObject reads a process's end. Not by taskkill's exit code, and not by os.kill(pid, 0), where signal 0 is CTRL_C_EVENT.
import git_bash  # noqa: E402  the one home of finding Git Bash (hooks/git_bash.py): never the System32 WSL launcher
WIN_TREE_SKIP = "the Windows tree kill is judged through Windows process handles: it runs on Windows only (checks-windows-rest-2)"
TREE_TIMEOUT = 8  # seconds the timed run gets: the four levels were ready in 0.8 to 1.8 s on this box, so 2 s could cut mid-start
TREE_CAP = 20  # seconds a case waits for the tree to be ready, or for a level to end: a poll cap, well above a run
TREE_ORDER = ("grand", "child", "bash", "root")  # deepest first, so a surviving grandchild is the failure a case names
TREE_SCRIPT = r'''
import os, subprocess, sys, threading
kind, rec = sys.argv[1], sys.argv[2]


def fwd(path):
    return path.replace("\\", "/")


def note(name, pid):
    with open(rec, "a", encoding="utf-8") as f:
        f.write("%s %d\n" % (name, pid))


if kind == "root":
    note("root", os.getpid())
    env = dict(os.environ, TREE_PY=fwd(sys.executable), TREE_SELF=fwd(os.path.abspath(__file__)), TREE_REC=fwd(rec))
    # The `; true` keeps bash alive as the parent: a lone command would be exec'd in place of bash.
    subprocess.Popen([sys.argv[3], "-c", '"$TREE_PY" "$TREE_SELF" child "$TREE_REC"; true'], env=env)
elif kind == "child":
    note("bash", os.getppid())
    note("child", os.getpid())
    subprocess.Popen([sys.executable, os.path.abspath(__file__), "grand", rec])
else:
    note("grand", os.getpid())
    with open(rec + ".ready", "w", encoding="utf-8") as f:  # written last: every level above has written its pid by now
        f.write("ready")
threading.Event().wait()
'''
EXITED_ROOT_SCRIPT = r'''
import os, subprocess, sys
# The child takes this process's stdout and stderr pipes: the pipes stay open after the root exits, so a wait on them reaches its cap.
child = subprocess.Popen([sys.executable, "-c", "import threading; threading.Event().wait()"], stdin=subprocess.DEVNULL, stdout=1, stderr=2)
with open(sys.argv[1], "w", encoding="utf-8") as f:
    f.write("%d %d" % (os.getpid(), child.pid))
'''
PROCESS_TERMINATE, SYNCHRONIZE, WAIT_OBJECT_0 = 0x0001, 0x00100000, 0
_KERNEL = {}


def win_kernel32():
    """kernel32 with the handle calls typed, so a handle is not cut to an int."""
    if "k" not in _KERNEL:
        from ctypes import wintypes
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.OpenProcess.restype, k.OpenProcess.argtypes = wintypes.HANDLE, [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        k.WaitForSingleObject.restype, k.WaitForSingleObject.argtypes = wintypes.DWORD, [wintypes.HANDLE, wintypes.DWORD]
        k.TerminateProcess.restype, k.TerminateProcess.argtypes = wintypes.BOOL, [wintypes.HANDLE, wintypes.UINT]
        k.CloseHandle.restype, k.CloseHandle.argtypes = wintypes.BOOL, [wintypes.HANDLE]
        _KERNEL["k"] = k
    return _KERNEL["k"]


def hold_process(pid):
    """A handle to pid. While it is open the pid cannot be reused. Raises when pid has already ended."""
    h = win_kernel32().OpenProcess(SYNCHRONIZE | PROCESS_TERMINATE, False, pid)
    if not h:
        raise ctypes.WinError(ctypes.get_last_error())
    return h


def has_ended(h, cap):
    """True once the process behind handle h has ended, within `cap` seconds. A wait on the handle, never a fixed sleep."""
    return win_kernel32().WaitForSingleObject(h, int(cap * 1000)) == WAIT_OBJECT_0

def win_hang_output(case, d, before_sleep="", extra_env=None):
    """The Windows run of an output-shape hang case (the POSIX run is run_hang_case): verdict runs a silent child that it stops at
    N = HANG_WIN_N s, with its log in d. -> (verdict's rc, its output text). The child and verdict are held, and ended at cleanup,
    so a red run leaves no process running and no file open."""
    child, script, out = (os.path.join(d, name) for name in ("child.pid", "fx.py", "out.txt"))
    with open(script, "w", encoding="utf-8") as f:
        f.write(HANG_WIN_NOTE + "import subprocess, sys, time\n" + "note(%r)\n" % child + before_sleep + "time.sleep(60)\n")
    env = dict(os.environ)
    for name in ("VERDICT_HEARTBEAT", "STALL_WATCH_BEAT", "VERDICT_FULL_LOG", "VERDICT_LOG", "VERDICT_HANG_SECONDS"):
        env.pop(name, None)  # the caller's values must not reach these runs (rule: set or strip each variable the code reads)
    env["VERDICT_HANG_SECONDS"] = str(HANG_WIN_N)
    env["VERDICT_LOG"] = os.path.join(d, "v.log")
    env.update(extra_env or {})
    with open(out, "wb") as fh:
        proc = subprocess.Popen([sys.executable, V, sys.executable, script], stdin=subprocess.DEVNULL, stdout=fh,
                                stderr=subprocess.STDOUT, env=env, creationflags=CNW)
    held = [hold_process(proc.pid)]
    case.addCleanup(end_held, held)
    if not wait_for(child, HANG_WIN_STOP_CAP, proc): case.fail("fixture: the child never wrote its pid, so the case cannot reach its subject")
    held.append(hold_process(int(read_text(child))))
    try:
        proc.wait(timeout=HANG_WIN_STOP_CAP)
    except subprocess.TimeoutExpired:
        case.fail("verdict did not stop a hang within %d s with VERDICT_HANG_SECONDS=%d" % (HANG_WIN_STOP_CAP, HANG_WIN_N))
    return proc.returncode, read_text(out)


def end_held(handles):
    """Ends each process a case still holds, by its handle: terminates it, waits for its end, then closes the handle. Cleanup only:
    never a pid found by name. The wait keeps a file the process holds from failing the run folder's removal after this."""
    k = win_kernel32()
    for h in handles:
        k.TerminateProcess(h, 1)
        has_ended(h, TREE_CAP)
        k.CloseHandle(h)


class ThreadPoll:
    """What wait_for reads as `proc` for a run on a thread: the run has ended once the thread is no longer alive."""
    def __init__(self, thread):
        self.thread = thread

    def poll(self):
        return None if self.thread.is_alive() else 0


@unittest.skipUnless(os.name == "nt", WIN_TREE_SKIP)
class WindowsTreeKill(unittest.TestCase):
    def setUp(self):
        self.holds = {}

    def start_tree(self):
        """Writes the tree script into a fresh run folder. -> (record path, root command). The folder's cleanup is queued first, so
        the processes a case holds end before it (cleanups run last-in first-out)."""
        bash = git_bash.find_git_bash()
        self.assertIsNotNone(bash, "Git Bash was not found: the tree's bash level cannot start")
        d = tempfile.TemporaryDirectory(dir=RUN_FOLDER)
        self.addCleanup(d.cleanup)
        script = os.path.join(d.name, "tree.py")
        with open(script, "w", encoding="utf-8") as f:
            f.write(TREE_SCRIPT)
        rec = os.path.join(d.name, "levels.txt")
        return rec, [sys.executable, script, "root", rec, bash]

    def await_tree(self, rec, proc, out=None):
        """Waits until the tree is ready. A run that ended first raises what it raised, so a crash stays a crash, not a red."""
        wait_for(rec + ".ready", TREE_CAP, proc)
        if os.path.exists(rec + ".ready"):
            return
        if out and "exc" in out:
            raise out["exc"]
        self.fail("the tree did not become ready within %s s of its start" % TREE_CAP)

    def read_levels(self, rec):
        levels = {}
        with open(rec, encoding="utf-8") as f:
            for line in f:
                name, pid = line.split()
                levels[name] = int(pid)
        self.assertEqual(sorted(levels), sorted(TREE_ORDER), "the tree wrote %s, not all four levels" % sorted(levels))
        return levels

    def watch(self, levels):
        """Holds every level while the tree is ready, so each one's end is read from its handle. Cleanup ends what is still held."""
        self.addCleanup(lambda: end_held(list(self.holds.values())))
        for name in TREE_ORDER:
            self.holds[name] = hold_process(levels[name])

    def assert_ended(self, levels, when):
        for name in TREE_ORDER:
            self.assertTrue(has_ended(self.holds[name], TREE_CAP), "%s pid %d still running %s" % (name, levels[name], when))

    def test_run_tree_timeout_on_windows_ends_the_whole_tree(self):
        rec, cmd = self.start_tree()
        out = {}

        def go():
            try:
                _nowindow.run(cmd, timeout=TREE_TIMEOUT, tree=True, capture_output=True)
            except BaseException as exc:  # a crash is re-raised below, so it stays a crash
                out["exc"] = exc
        thread = threading.Thread(target=go, daemon=True)
        thread.start()
        self.await_tree(rec, ThreadPoll(thread), out)
        levels = self.read_levels(rec)
        self.watch(levels)
        thread.join(TREE_TIMEOUT + TREE_CAP)
        self.assertFalse(thread.is_alive(), "run(tree=True) did not return within its timeout plus %s s: the wait after the kill hangs" % TREE_CAP)
        if "exc" in out and not isinstance(out["exc"], subprocess.TimeoutExpired):
            raise out["exc"]
        self.assertIn("exc", out, "run(tree=True) returned without reaching its timeout")
        self.assert_ended(levels, "after the timed-out run")

    def test_kill_tree_on_windows_ends_the_grandchild(self):
        rec, cmd = self.start_tree()
        root = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(root.kill)
        self.await_tree(rec, root)
        levels = self.read_levels(rec)
        self.watch(levels)
        _nowindow.kill_tree(root, signal.SIGTERM)
        self.assert_ended(levels, "after kill_tree on Windows")

    def test_control_taskkill_tree_ends_the_recorded_tree(self):
        """Control on origin/main: the judge reads a death, and the tree is one that taskkill /T reaches from the root."""
        rec, cmd = self.start_tree()
        root = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(root.kill)
        self.await_tree(rec, root)
        levels = self.read_levels(rec)
        self.watch(levels)
        _nowindow.taskkill_tree(root.pid)
        self.assert_ended(levels, "after taskkill_tree on the root")

    def test_kill_tree_on_windows_skips_a_reaped_root(self):
        root = subprocess.Popen([sys.executable, "-c", "pass"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        root.wait(timeout=TREE_CAP)
        self.assertIsNotNone(root.poll(), "the root was not reaped, so this case proves nothing")
        with mock.patch.object(_nowindow, "taskkill_tree") as taskkill:
            _nowindow.kill_tree(root, signal.SIGTERM)
        self.assertEqual(taskkill.call_count, 0, "kill_tree ran taskkill on a reaped root, whose pid may now belong to another process")

    def test_run_tree_keeps_check_input_capture(self):
        """tree=True keeps check, input and capture_output: for an empty and a full-size stdin, on success and on a nonzero exit,
        the same result or CalledProcessError as subprocess.run. The timeout is set and does not fire, so run takes the tree path."""
        echo = [sys.executable, "-c",
                "import sys; data = sys.stdin.buffer.read(); sys.stdout.buffer.write(data.upper()); "
                "sys.stderr.buffer.write(b'warn'); sys.exit(int(sys.argv[1]))"]
        for data in (b"", b"ab" * 150000):
            for code in ("0", "3"):
                with self.subTest(stdin_bytes=len(data), exit=code):
                    want = self.checked(subprocess.run, echo + [code], data, timeout=TREE_CAP)
                    got = self.checked(_nowindow.run, echo + [code], data, tree=True, timeout=TREE_CAP)
                    expect = "raised" if code == "3" else "returned"
                    self.assertEqual(got[0], expect, "run(tree=True, timeout=, check=True) on exit %s gave %s, want %s" % (code, got[0], expect))
                    self.assertEqual(got, want, "run(tree=True, check=True, input=, capture_output=True) differs from subprocess.run")

    def test_run_tree_skips_taskkill_for_an_exited_root(self):
        """The root exits before the timeout, and its child holds the stdout pipe, so the wait reaches the cap. _run_tree must not run
        taskkill on the root's pid, which a later process may hold by then. The call still ends within its bound."""
        d = tempfile.TemporaryDirectory(dir=RUN_FOLDER)
        self.addCleanup(d.cleanup)
        script = os.path.join(d.name, "exited_root.py")
        rec = os.path.join(d.name, "pids.txt")
        with open(script, "w", encoding="utf-8") as f:
            f.write(EXITED_ROOT_SCRIPT)
        out = {}

        def go():
            try:
                _nowindow.run([sys.executable, script, rec], timeout=TREE_TIMEOUT, tree=True, capture_output=True)
            except BaseException as exc:  # a crash is re-raised below, so it stays a crash
                out["exc"] = exc
        with mock.patch.object(_nowindow, "taskkill_tree") as taskkill:
            thread = threading.Thread(target=go, daemon=True)
            thread.start()
            thread.join(TREE_TIMEOUT + TREE_CAP)
        self.assertFalse(thread.is_alive(), "run(tree=True) did not return within its timeout plus %s s: the wait after the cut hangs" % TREE_CAP)
        self.assertIsInstance(out.get("exc"), subprocess.TimeoutExpired, "run(tree=True) did not raise TimeoutExpired at its timeout: %r" % (out.get("exc"),))
        with open(rec, encoding="utf-8") as f:
            root, child = (int(p) for p in f.read().split())
        held = hold_process(child)
        self.addCleanup(end_held, [held])  # the child outlives the run: this case ends it
        ran = [c.args[0] for c in taskkill.call_args_list]
        self.assertNotIn(root, ran, "run(tree=True) ran taskkill on pid %d after that root had exited, so the pid may name another process" % root)

    @staticmethod
    def checked(runner, cmd, data, **kw):
        try:
            done = runner(cmd, input=data, capture_output=True, check=True, **kw)
        except subprocess.CalledProcessError as exc:
            return ("raised", exc.cmd, exc.returncode, exc.stdout, exc.stderr)
        return ("returned", done.args, done.returncode, done.stdout, done.stderr)


# The Windows hang stop of bin/verdict (decision hang-stop): a step with no output and no CPU in its tree for N s is stopped. Each case runs
# verdict over a real child tree with VERDICT_HANG_SECONDS=4. Liveness is read through process handles (hold_process, has_ended), never by
# alive() or os.kill(pid, 0), where signal 0 is CTRL_C_EVENT. Output goes to a file, never a pipe, so a grandchild that outlives its step
# cannot hold a read open. Each fixture process writes its own pid file, so the cleanup can end it.
WIN_HANG_SKIP = "the Windows hang stop reads the process table and CPU through ctypes: it runs on Windows only"
HANG_WIN_N = 4  # VERDICT_HANG_SECONDS for every case here
HANG_WIN_STOP_CAP = 40  # s a stop must land in: a silent tree is stopped about N + 2 s after silence, and this sits under case 1's 60 s child
HANG_WIN_RUN_CAP = 120  # s a run that must not be stopped may take: its busy part is 10 s
CNW = _nowindow.CREATE_NO_WINDOW  # a fixture child opens no console window
HANG_WIN_NOTE = ("import os\n"
                 "def note(path, pid=None):  # the pid, written under a tmp name and renamed, so a reader sees it whole\n"
                 "    tmp = path + '.tmp'\n"
                 "    with open(tmp, 'w') as f: f.write(str(os.getpid() if pid is None else pid))\n"
                 "    os.replace(tmp, path)\n")
BUSY_BODY = "end = time.time() + 10\nwhile time.time() < end: pass\n"  # a silent child that burns CPU for 10 s
BUSY_SHORT = "end = time.time() + 1.5\nwhile time.time() < end: pass\n"  # a silent child that burns CPU for 1.5 s, then ends


def read_text(path):
    with open(path, encoding="utf-8", errors="replace") as h:
        return h.read()


class FakeSnapshot:
    """kernel32 for _nowindow.win_process_table, with fixed rows: a Toolhelp walk over rows (pid, ppid, created), and GetProcessTimes
    that reads each row's creation time back. A handle is 1000 + pid, so GetProcessTimes finds the row it belongs to."""
    def __init__(self, rows):
        self.rows, self.born, self.at = rows, {pid: made for pid, _, made in rows}, 0

    def CreateToolhelp32Snapshot(self, flags, pid):
        return 1

    def fill(self, ref):  # ref is ctypes.byref of the walk's entry; _obj is that structure
        if self.at == len(self.rows): return False
        pid, ppid, _ = self.rows[self.at]
        self.at += 1
        ref._obj.th32ProcessID, ref._obj.th32ParentProcessID = pid, ppid
        return True

    def Process32FirstW(self, snap, ref):
        self.at = 0
        return self.fill(ref)

    def Process32NextW(self, snap, ref):
        return self.fill(ref)

    def OpenProcess(self, access, inherit, pid):
        return 1000 + pid

    def GetProcessTimes(self, handle, made, gone, kernel, user):
        made.dwLowDateTime = self.born[handle - 1000]
        kernel.dwLowDateTime = 1  # a sliver of CPU, so the row reads as a time and not as unreadable
        return True

    def CloseHandle(self, handle):
        return True


@unittest.skipUnless(os.name == "nt", WIN_HANG_SKIP)
class WindowsHangStop(unittest.TestCase):
    def setUp(self):
        self.held = []

    def run_folder(self):
        """One folder per case, under RUN_FOLDER. Cleanups run last-in first-out: the processes the case holds end first, then the folder goes."""
        d = tempfile.TemporaryDirectory(dir=RUN_FOLDER)
        self.addCleanup(d.cleanup)
        self.addCleanup(self.end_held_processes)
        return d.name

    def hold(self, pid):
        """A handle to pid, held until the case ends. The handle reads the pid's end, and keeps the pid from being reused."""
        self.held.append(hold_process(pid))
        return self.held[-1]

    def end_held_processes(self):
        """Cleanup: ends each process the case holds and waits for its end, so no file it holds keeps the run folder."""
        end_held(self.held)
        self.held = []

    def script(self, d, name, body):
        """Writes one fixture script into d. The pid-file helper comes first; body is Python source."""
        path = os.path.join(d, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(HANG_WIN_NOTE + "import subprocess, sys, time\n" + body)
        return path

    def start(self, d, script, launcher=None):
        """Starts verdict over script with VERDICT_HANG_SECONDS=4 and its log in d. Its handle is held. launcher, when given, is a script
        that runs verdict in its own process (see job_refused_launcher). -> (the Popen, the output file, the log)."""
        env = dict(os.environ)
        for name in ("VERDICT_HEARTBEAT", "STALL_WATCH_BEAT", "VERDICT_FULL_LOG", "VERDICT_LOG"):
            env.pop(name, None)  # the caller's values must not reach these runs (rule: set or strip each variable the code reads)
        env["VERDICT_HANG_SECONDS"] = str(HANG_WIN_N)
        env["VERDICT_LOG"] = os.path.join(d, "v.log")
        out = os.path.join(d, "out.txt")
        argv = [sys.executable, V, sys.executable, script] if launcher is None else [sys.executable, launcher, V, sys.executable, script]
        with open(out, "wb") as fh:
            proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=fh, stderr=subprocess.STDOUT, env=env, creationflags=CNW)
        self.hold(proc.pid)
        return proc, out, env["VERDICT_LOG"]

    def job_refused_launcher(self, d):
        """A launcher script for start(launcher=...). It runs verdict in its own process, with _nowindow.put_in_job replaced by a stand-in
        that makes no job: proc.job is None and False comes back, as the real put_in_job does when the job cannot be made. verdict ignores
        that return, so the no-job path (job_cpu reads None) is the real one. The stand-in writes a marker first, so the case can show the
        refusal ran in verdict's own process. -> (the launcher's path, the marker's path)."""
        marker = os.path.join(d, "job-refused.txt")
        hooks = os.path.abspath(os.path.join(HERE, "..", "hooks"))
        body = ("import runpy\n"
                "sys.path.insert(0, %r)\n"
                "import _nowindow\n"
                "def refused(proc):\n"
                "    note(%r)\n"
                "    proc.job = None\n"
                "    return False\n"
                "_nowindow.put_in_job = refused\n"
                "sys.argv = sys.argv[1:]\n"
                "runpy.run_path(sys.argv[0], run_name='__main__')\n") % (hooks, marker)
        return self.script(d, "refuse_job.py", body), marker

    def await_pid(self, proc, path, what):
        """The pid that a fixture process wrote to path. Fails when the file does not appear before verdict ends."""
        if not wait_for(path, HANG_WIN_STOP_CAP, proc):
            self.fail("fixture: %s never wrote its pid file, so the case cannot reach its subject" % what)
        return int(read_text(path))

    def finish(self, proc, cap, what):
        """verdict's rc once it returns within cap seconds. A verdict still running at cap fails the case."""
        try:
            proc.wait(timeout=cap)
        except subprocess.TimeoutExpired:
            self.fail("verdict did not %s within %d s with VERDICT_HANG_SECONDS=%d" % (what, cap, HANG_WIN_N))
        return proc.returncode

    @staticmethod
    def hang_lines(text):
        """The output lines that match bin/verdict's HANG line, read from the one home (hooks/_nowindow.py)."""
        return [l for l in text.splitlines() if _nowindow.HANG_LINE.search(l)]

    def test_idle_silent_child_is_stopped(self):
        """An idle child that prints nothing and sleeps 60 s is stopped at N = 4 s. verdict prints one HANG line and exits HANG_EXIT
        well before the child's 60 s (decision hang-stop)."""
        d = self.run_folder()
        child = os.path.join(d, "child.pid")
        script = self.script(d, "fx.py", "note(%r)\ntime.sleep(60)\n" % child)
        proc, out, _ = self.start(d, script)
        self.hold(self.await_pid(proc, child, "the child"))
        rc = self.finish(proc, HANG_WIN_STOP_CAP, "stop a silent idle child")
        text = read_text(out)
        self.assertEqual(len(self.hang_lines(text)), 1, "verdict printed no HANG line for a silent idle child: " + text)
        self.assertEqual(rc, _nowindow.HANG_EXIT, "verdict exited %s for a silent idle child, not HANG_EXIT: %s" % (rc, text))

    def test_job_unavailable_silent_idle_child_is_not_stopped(self):
        """The child's job cannot be made, so job_cpu reads None and no sample is taken. A silent child that sleeps 10 s is not stopped at
        N = 4 s: no sample is no stop. verdict reads PASS, rc 0, and the child reaches its end (decision hang-stop)."""
        d = self.run_folder()
        child = os.path.join(d, "child.pid")
        script = self.script(d, "fx.py", "note(%r)\ntime.sleep(10)\nprint('END-MARK', flush=True)\n" % child)
        launcher, marker = self.job_refused_launcher(d)
        proc, out, log = self.start(d, script, launcher=launcher)
        self.hold(self.await_pid(proc, child, "the child"))
        rc = self.finish(proc, HANG_WIN_RUN_CAP, "end a silent idle child with no job")
        text = read_text(out)
        self.assertTrue(os.path.exists(marker), "scope: put_in_job was not refused, so the case never reaches the no-job path: " + text)
        self.assertEqual(self.hang_lines(text), [], "verdict stopped a silent idle child with no job as a hang: " + text)
        self.assertEqual(rc, 0, "verdict exited %s for a silent idle child with no job, not 0: %s" % (rc, text))
        self.assertTrue(text.startswith("PASS "), text)
        self.assertIn("END-MARK", read_text(log), "the silent idle child was stopped before its end")

    def test_busy_grandchild_of_an_ended_parent_keeps_the_silent_child_running(self):
        """F2. The child starts a middle process, which starts a busy grandchild and ends at once. The child then waits, silent, for the
        grandchild to end. The grandchild's parent has ended, so only the job's CPU shows the grandchild's work: at N = 4 s verdict reads
        PASS, rc 0, and the child reaches its end (decision hang-stop). The middle's end is the child's marker, written only after
        subprocess.run returns, so the case holds no handle on the middle's pid and cannot race its exit."""
        d = self.run_folder()
        child = os.path.join(d, "child.pid")
        middle_ended = os.path.join(d, "middle.ended")
        grand = os.path.join(d, "grand.pid")
        done = os.path.join(d, "grand.done")
        busy = self.script(d, "busy.py", BUSY_BODY + "note(%r)\n" % done)
        middle = self.script(d, "middle.py", "g = subprocess.Popen([sys.executable, %r], creationflags=%d)\nnote(%r, g.pid)\n"
                             % (busy, CNW, grand))
        body = ("note(%r)\n"
                "subprocess.run([sys.executable, %r], creationflags=%d)\n"
                "note(%r)\n"
                "while not os.path.exists(%r): time.sleep(0.2)\n"
                "print('END-MARK', flush=True)\n") % (child, middle, CNW, middle_ended, done)
        proc, out, log = self.start(d, self.script(d, "fx.py", body))
        self.hold(self.await_pid(proc, child, "the child"))
        g = self.hold(self.await_pid(proc, grand, "the grandchild"))
        self.assertTrue(wait_for(middle_ended, TREE_CAP, proc), "scope: the middle process did not end before verdict did, so the grandchild's parent has not ended")
        self.assertFalse(has_ended(g, 0), "scope: the busy grandchild ended before the run, so the case proves nothing")
        rc = self.finish(proc, HANG_WIN_RUN_CAP, "end a silent child whose busy grandchild outlived its parent")
        text = read_text(out)
        self.assertEqual(self.hang_lines(text), [], "verdict stopped a silent child whose busy grandchild outlived its parent: " + text)
        self.assertEqual(rc, 0, "verdict exited %s for a silent child whose busy grandchild outlived its parent, not 0: %s" % (rc, text))
        self.assertTrue(text.startswith("PASS "), text)
        self.assertIn("END-MARK", read_text(log), "the silent child was stopped before the grandchild ended")

    def test_silent_busy_child_is_not_stopped(self):
        """Control, green on today's code. A child that prints nothing and burns CPU for 10 s advances its CPU, so at N = 4 s it is not
        stopped: verdict reads PASS, rc 0, and the child reaches its end marker (decision hang-stop)."""
        d = self.run_folder()
        child = os.path.join(d, "child.pid")
        script = self.script(d, "fx.py", "note(%r)\n" % child + BUSY_BODY + "print('END-MARK', flush=True)\n")
        proc, out, log = self.start(d, script)
        self.hold(self.await_pid(proc, child, "the child"))
        rc = self.finish(proc, HANG_WIN_RUN_CAP, "end a silent busy child")
        text = read_text(out)
        self.assertEqual(self.hang_lines(text), [], "verdict stopped a silent busy child as a hang: " + text)
        self.assertEqual(rc, 0, "verdict exited %s for a silent busy child, not 0: %s" % (rc, text))
        self.assertTrue(text.startswith("PASS "), text)
        self.assertIn("END-MARK", read_text(log), "the silent busy child was stopped before its end")

    def test_silent_busy_grandchild_keeps_an_idle_child_running(self):
        """Control, green on today's code. The child waits on a grandchild that burns CPU for 10 s and prints nothing. The child is idle,
        so only the CPU of the tree keeps the run from a stop: verdict reads PASS, rc 0, and the child reaches its end (decision hang-stop)."""
        d = self.run_folder()
        child = os.path.join(d, "child.pid")
        grand = os.path.join(d, "grand.pid")
        busy = self.script(d, "busy.py", BUSY_BODY)
        body = ("note(%r)\n"
                "g = subprocess.Popen([sys.executable, %r], creationflags=%d)\n"
                "note(%r, g.pid)\n"
                "g.wait()\n"
                "print('END-MARK', flush=True)\n") % (child, busy, CNW, grand)
        proc, out, log = self.start(d, self.script(d, "fx.py", body))
        self.hold(self.await_pid(proc, child, "the child"))
        g = self.hold(self.await_pid(proc, grand, "the grandchild"))
        self.assertFalse(has_ended(g, 0), "scope: the busy grandchild ended before the run, so the case proves nothing")
        rc = self.finish(proc, HANG_WIN_RUN_CAP, "end an idle child with a busy grandchild")
        text = read_text(out)
        self.assertEqual(self.hang_lines(text), [], "verdict stopped an idle child whose grandchild was busy: " + text)
        self.assertEqual(rc, 0, "verdict exited %s for an idle child with a busy grandchild, not 0: %s" % (rc, text))
        self.assertTrue(text.startswith("PASS "), text)
        self.assertIn("END-MARK", read_text(log), "the idle child was stopped before its busy grandchild ended")

    def test_after_a_hang_stop_the_silent_grandchild_is_gone(self):
        """An idle child with a silent idle grandchild is stopped at N = 4 s. After the HANG line and HANG_EXIT, the grandchild's own
        pid file names a process that has ended, read through its handle (decision hang-stop)."""
        d = self.run_folder()
        child = os.path.join(d, "child.pid")
        grand = os.path.join(d, "grand.pid")
        sleepy = self.script(d, "sleepy.py", "note(%r)\ntime.sleep(300)\n" % grand)
        body = ("note(%r)\n"
                "subprocess.Popen([sys.executable, %r], creationflags=%d)\n"
                "time.sleep(300)\n") % (child, sleepy, CNW)
        proc, out, _ = self.start(d, self.script(d, "fx.py", body))
        self.hold(self.await_pid(proc, child, "the child"))
        g = self.hold(self.await_pid(proc, grand, "the grandchild"))
        self.assertFalse(has_ended(g, 0), "scope: the silent grandchild ended before the stop, so the case proves nothing")
        rc = self.finish(proc, HANG_WIN_STOP_CAP, "stop a silent idle tree")
        text = read_text(out)
        self.assertEqual(len(self.hang_lines(text)), 1, "verdict printed no HANG line for a silent idle tree: " + text)
        self.assertEqual(rc, _nowindow.HANG_EXIT, "verdict exited %s for a silent idle tree, not HANG_EXIT: %s" % (rc, text))
        self.assertTrue(has_ended(g, HANG_WIN_STOP_CAP), "the HANG stop left the silent grandchild %d running" % int(read_text(grand)))

    def test_short_busy_children_between_samples_are_not_stopped(self):
        """F1, end to end. A silent root sleeps 3 s, then runs a child that burns CPU for 1.5 s, six times, and prints nothing. Each
        child starts and ends between two samples, so only the CPU of the job shows the work. At N = 4 s every 4 s window holds part of
        a child's run: verdict reads PASS, rc 0, and the root reaches its end (decision hang-stop)."""
        d = self.run_folder()
        root = os.path.join(d, "root.pid")
        count = os.path.join(d, "children.txt")
        busy = self.script(d, "busy.py", BUSY_SHORT)
        body = ("note(%r)\n"
                "for _ in range(6):\n"
                "    time.sleep(3)\n"
                "    subprocess.run([sys.executable, %r], creationflags=%d)\n"
                "    with open(%r, 'a') as f: f.write('x')\n"
                "print('END-MARK', flush=True)\n") % (root, busy, CNW, count)
        proc, out, log = self.start(d, self.script(d, "fx.py", body))
        self.hold(self.await_pid(proc, root, "the root"))
        rc = self.finish(proc, HANG_WIN_RUN_CAP, "end a silent step whose short busy children ran between samples")
        text = read_text(out)
        self.assertEqual(self.hang_lines(text), [], "verdict stopped a step whose short busy children ran between samples: " + text)
        self.assertEqual(rc, 0, "verdict exited %s for a step that ran to its end, not 0: %s" % (rc, text))
        self.assertTrue(text.startswith("PASS "), text)
        self.assertIn("END-MARK", read_text(log), "the step was stopped before its end")
        self.assertEqual(len(read_text(count)), 6, "fixture: the six busy children did not all run, so the case proves nothing")

    def test_win_process_table_leaves_out_a_pid_reused_after_its_parent(self):
        """F5. A process created before its recorded parent is not that parent's child: the parent's pid was reused. The snapshot is
        fixed: parent 10 created at 200, a real child 11 created at 300, and a row 12 with parent 10 created at 100. Row 12 stays in
        the table and is left out of kids (decision hang-stop)."""
        fake = FakeSnapshot([(10, 1, 200), (11, 10, 300), (12, 10, 100)])
        entry = _nowindow._win_api()[1]  # the real PROCESSENTRY32W, so the fake fills the layout the code reads
        with mock.patch.object(_nowindow, "_win_api", lambda: (fake, entry, None)):
            rows, kids, note = _nowindow.win_process_table()
        self.assertEqual(note, "", "scope: the fake snapshot did not answer, so the table was not read: " + note)
        self.assertEqual(sorted(rows), ["10", "11", "12"], "scope: the fake snapshot's rows are not all in the table")
        self.assertIn("11", kids.get("10", []), "a child created after its parent is not listed as the parent's kid")
        self.assertNotIn("12", kids.get("10", []), "a process created before its parent is listed as the parent's kid")


class QuietRecord(unittest.TestCase):
    """The stderr line bin/verdict prints for each stretch of more than QUIET_RECORD s with no new output (decision hang-stop).
    The recorder reads the clock it is given, so a stretch of 61 s is a number, not a minute: no case sleeps.
    Named failure: a stretch past the limit prints no record line, or a stretch at the limit prints one."""

    def recorded(self, quiet_s):
        """What Quiet prints for one stretch of quiet_s seconds with no new output: a sample at its start, then the record at its end."""
        verdict = load_verdict_module()
        stderr = io.StringIO()
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d, open(os.path.join(d, "log.txt"), "ab") as f:
            f.write(b"LAST-LINE-BEFORE-SILENCE\n")
            f.flush()
            proc = types.SimpleNamespace(pid=1)
            with mock.patch.object(verdict, "hang_sample", lambda p: ({}, {"1": 2.5})), mock.patch.object(sys, "stderr", stderr):
                quiet = verdict.Quiet(proc, f, 0.0)
                quiet.sample()
                quiet.record(quiet_s)
        return stderr.getvalue()

    def test_a_stretch_past_the_limit_prints_one_record_line_with_its_length(self):
        limit = load_verdict_module().QUIET_RECORD
        out = self.recorded(limit + 1)
        self.assertRegex(out, r"^verdict: quiet stretch: seconds_quiet=%d cpu_seconds=\S+ new_processes=\S+ bytes_read=\S+\n$" % (limit + 1),
                         "a stretch of %d s with no output printed no record line: %r" % (limit + 1, out))

    def test_a_stretch_at_the_limit_prints_no_record_line(self):
        limit = load_verdict_module().QUIET_RECORD
        out = self.recorded(limit)
        self.assertEqual(out, "", "a stretch of %d s, at the limit, printed a record line: %r" % (limit, out))


class LongestQuietStretch(unittest.TestCase):
    """The longest-gap line each run under the hang stop prints once at its end, with no floor (decision hang-stop).
    Named failure: a short run prints no line, a run with the stop off prints one, or the line names no command."""

    LINE = re.compile(r"^verdict: longest quiet stretch: seconds=(\d+) step=\S+ run=(.*)$", re.M)

    def test_a_run_under_the_stop_prints_one_line_with_its_command_and_longest_gap(self):
        code = "import time\nprint('a', flush=True)\ntime.sleep(2)\nprint('b', flush=True)"
        r = run(code, extra={"VERDICT_HANG_SECONDS": "60"})
        found = self.LINE.findall(r.stderr)
        self.assertEqual(len(found), 1, "want one gap line, got %r" % (r.stderr,))
        self.assertGreaterEqual(int(found[0][0]), 2, "the 2 s silence is missing from the gap: %r" % (found,))
        self.assertTrue(found[0][1].startswith(sys.executable), "the line does not name the command: %r" % (found,))

    def test_the_verdict_line_stays_first_when_both_streams_are_read_together(self):
        r = run("print('a')", extra={"VERDICT_HANG_SECONDS": "60"}, shell="{cmd} 2>&1")
        lines = r.stdout.splitlines()
        self.assertTrue(lines and lines[0].startswith("PASS "), lines)
        self.assertTrue(lines[-1].startswith("verdict: longest quiet stretch: "), lines)

    def test_a_run_with_the_stop_off_prints_no_line(self):
        r = run("print('a')")
        self.assertEqual(self.LINE.findall(r.stderr), [], r.stderr)

    def test_the_label_is_the_first_non_blank_line_cut_to_200_characters(self):
        verdict = load_verdict_module()
        self.assertEqual(verdict.run_label("\n  python3 a.py  \nb\n"), "python3 a.py")
        self.assertEqual(verdict.run_label("x" * 500), "x" * 200)

    def test_hang_wait_hands_the_longest_gap_to_its_caller_and_prints_nothing(self):
        verdict = load_verdict_module()
        stderr, longest = io.StringIO(), []
        with tempfile.TemporaryDirectory(dir=RUN_FOLDER) as d, open(os.path.join(d, "log.txt"), "ab") as f:
            proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(1.2)"], stdout=f)
            with mock.patch.object(sys, "stderr", stderr):
                rc, stopped = verdict.hang_wait(proc, f, 60, longest=longest)
        self.assertEqual((rc, stopped), (0, None))
        self.assertEqual(len(longest), 1, longest)
        self.assertGreaterEqual(longest[0], 1.0)
        self.assertEqual(stderr.getvalue(), "")


FULL_FALLING = [(4.0, 100.0), (3.0, 100.0)]  # a drive of 100 GB: under the floor (5 GB), and the second read is lower than the first


stand_in_env = disk_floor.stand_in_env  # the one home of the drive stand-in's environment (testing/disk_floor.py)


@contextlib.contextmanager
def watch_on():
    """Takes the CI variables and the nested-wrapper marker out of os.environ while the block runs, restored after. The disk watch is
    on only outside CI, and a verdict started inside another verdict does not watch. The test process itself runs under verdict, so
    its own environment carries the marker. Use this around every verdict start that builds its environment from os.environ."""
    with mock.patch.dict(os.environ):
        for key in CI_VARS + (NEST_MARK,): os.environ.pop(key, None)
        yield


def line_count(path):
    """The lines a file holds now, 0 while it does not exist. A poll reads it while a writer appends, so it reads what is there."""
    if not os.path.exists(path):
        return 0
    with open(path, encoding="utf-8") as handle:
        return sum(1 for _ in handle)


def until(cond, cap=DISK_CAP):
    """True once cond() holds, within cap seconds. A poll on the state, never a fixed sleep."""
    end = time.monotonic() + cap
    while not cond():
        if time.monotonic() > end:
            return False
        time.sleep(0.05)
    return True


NESTED_WRITE_AFTER_S = 15  # the nested case's inner child writes its late file after this many s: the outer stop lands at the eleventh read, about 11 s in
WRITE_AFTER_S = 5  # the kill case's child writes its late file after this many s: the stop lands at the second read, about 2 s in


def timed_write_src(sleep_s, marker, first=""):
    """Source for a child: it runs `first`, sleeps `sleep_s` s, then writes `marker`. A stop that ends the child leaves `marker` absent;
    a child left running writes it. Plain Python with no signal or liveness probe, so it runs on Windows too."""
    return "import os, time\n" + first + ("time.sleep(%d)\n" % sleep_s) + ("open(%r, 'w').close()\n" % marker)


class DiskStopTest(unittest.TestCase):
    """verdict's mid-run disk stop. While its child runs, verdict reads the home and temp drives every second (DISK_TICK). A drive under the
    stop floor, min(15% of that drive, 5 GB),
    that has fallen since its last read stops the child's tree at once: KILL, with no TERM and no grace (owner, 23:49 CST Dec 13).
    verdict then prints one stdout line
    that starts DISK and exits 28. The brake's new-call refusal reads the same floor. The drives are stood in
    (testing/disk_floor.py), so no case reads this host's disks. Each stop follows a read of a list entry, never a clock. The controls
    name what must not stop: a drive that rises, one that stays full, an unread drive, a CI run, a git, merge-tool or janitor sweep child,
    a `ci-job --lint` or `--plan` run, and a watch inside a nested verdict. The recovery read judges a command word only where a shell
    reads one: inside a string, a comment or quoted multi-line text, it is text."""

    def setUp(self):
        self.d = tempfile.mkdtemp(dir=RUN_FOLDER)
        self.log = os.path.join(self.d, "reads.txt")
        self.addCleanup(shutil.rmtree, self.d, True)

    def disk_run(self, code, home=(), temp=(), extra=None):
        """verdict over `code`, through the disk stand-in. -> the run (returncode, stdout, stderr)."""
        env = stand_in_env(home, temp, self.log)
        env.update(extra or {})
        with watch_on():
            return run(code, os.path.join(self.d, "v.log"), env, timeout=DISK_CAP, launcher=DISK_LAUNCH)

    def start_disk_run(self, code, home=()):
        """disk_run, started and not waited on: the verdict Popen, so a case can watch the drives' read log while the child runs."""
        script = os.path.join(self.d, "fx.py")
        with open(script, "w", encoding="utf-8") as handle:
            handle.write(code)
        return self.start_argv([sys.executable, script], home)

    def start_witness(self, sleep_s, marker):
        """The child's body, started outside verdict's tree. A case starts it once the child has started: the witness writes `marker`
        after the same sleep, so the marker's appearing means the child's own write time has passed. Killed at cleanup."""
        witness = subprocess.Popen([sys.executable, "-c", timed_write_src(sleep_s, marker)])
        self.addCleanup(witness.kill)
        return witness

    def start_argv(self, argv, home, stdin=None, extra=None):
        """verdict started through the disk stand-in on `argv`, not waited on: the Popen a case watches while the child runs. The
        environment is disk_run's: the CI variables and the nested marker out, the drives stood in, the log in this case's folder, and
        `extra` on top (a PATH that puts a stand-in first)."""
        with watch_on():
            env = dict(os.environ)
        for key in ("VERDICT_HEARTBEAT", "STALL_WATCH_BEAT", "VERDICT_HANG_SECONDS", "VERDICT_FULL_LOG"): env.pop(key, None)
        env.update(stand_in_env(home, (), self.log))
        env["VERDICT_LOG"] = os.path.join(self.d, "v.log")
        env.update(extra or {})
        return subprocess.Popen(DISK_LAUNCH + list(argv), env=env, stdin=stdin, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True)

    def tool_stand_in(self, name):
        """A stand-in program `name`, first on PATH for the child of a start_argv run. It writes its pid to `<name>.pid` when it starts,
        and it ends once `<name>.release` exists, or after 60 s, so an orphan from a failed case ends by itself.
        -> (the `extra` environment that puts it first, its pid file, its release file)."""
        bindir = os.path.join(self.d, "bin")
        pidfile, release = os.path.join(self.d, name + ".pid"), os.path.join(self.d, name + ".release")
        shebang = "#!/usr/bin/env python3" if os.name == "nt" else "#!%s" % sys.executable
        body = ("import os, time\n"
                "with open(%r, 'w') as handle:\n"
                "    handle.write(str(os.getpid()))\n"
                "for _ in range(1200):\n"
                "    if os.path.exists(%r):\n"
                "        break\n"
                "    time.sleep(0.05)\n") % (pidfile, release)
        _test_standin.write_standin(bindir, name, shebang + "\n" + body)
        return {"PATH": bindir + os.pathsep + os.environ.get("PATH", "")}, pidfile, release

    def run_spared(self, argv, tool):
        """A recovery act under a falling drive: verdict on `argv`, whose `tool` is a stand-in. The stand-in is released only after the
        watch has read past the fall, so a stop would end the run before its release. Asserts the run is still going at the read, the
        watch read the drive three times, the stand-in started, and the run ends with its PASS line."""
        extra, pidfile, release = self.tool_stand_in(tool)
        proc = self.start_argv(argv, FULL_FALLING, extra=extra)
        try:
            until(lambda: len(self.reads()) >= 3 or proc.poll() is not None)
            self.assertIsNone(proc.poll(), "verdict stopped %s under a falling drive, before its release: rc %s"
                              % (" ".join(argv), proc.returncode))
            self.assertGreaterEqual(len(self.reads()), 3, "scope: the watch read the drive fewer than three times, so the fall was never judged past")
            self.assertTrue(os.path.exists(pidfile), "scope: the stand-in %s never started, so the run was not %s" % (tool, " ".join(argv)))
            open(release, "w").close()
            out, _ = proc.communicate(timeout=DISK_CAP)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
        self.assertEqual(proc.returncode, 0, "verdict did not end the spared run with exit 0: rc %s: %s" % (proc.returncode, out))
        self.assertTrue(out.startswith("PASS "), "the spared run did not end with the PASS line: " + out)

    def run_stopped(self, argv, extra=None):
        """A run that expects the disk stop: verdict on `argv` under a falling drive, not spared. -> (rc, stdout). A run still going
        DISK_CAP seconds after its start gives rc None, which no stop assertion accepts."""
        proc = self.start_argv(argv, FULL_FALLING, extra=extra)
        try:
            out, _ = proc.communicate(timeout=DISK_CAP)
        except subprocess.TimeoutExpired:
            return None, "the run was still going %d s after its start" % DISK_CAP
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
        return proc.returncode, out

    def assert_stopped(self, rc, out, what):
        """The run ended with the disk stop's exit 28 and one DISK line on stdout."""
        self.assertEqual(rc, 28, "verdict did not stop %s under a falling drive: rc %s: %s" % (what, rc, out))
        self.assertEqual(len([l for l in out.splitlines() if l.startswith("DISK ")]), 1, "want one DISK line for %s: %s" % (what, out))

    def bash_argv(self, script):
        """`bash -c <script>` as a case starts it; a case on Windows with no Git Bash is skipped, as the other shell cases are."""
        if no_git_bash(): raise unittest.SkipTest(POSIX_SKIP)
        return [bash_program(), "-c", script]

    def reads(self):
        return disk_floor.read_log(self.log)

    def test_a_fall_under_the_floor_stops_the_child_with_exit_28_and_one_disk_line(self):
        """The second read is under the floor and lower than the first, so verdict stops the child (which would sleep 25 s) and exits 28.
        Its one stdout line starts DISK, names the free and total GB, gives the sweep command, and never says wait."""
        from guard_load_brake import LOAD_SWEEP
        r = self.disk_run("import time\ntime.sleep(25)\nprint('END-MARK')", home=FULL_FALLING)
        disks = [l for l in r.stdout.splitlines() if l.startswith("DISK ")]
        self.assertEqual(r.returncode, 28, "verdict exited %s, want 28 for a disk stop: %s" % (r.returncode, r.stdout))
        self.assertEqual(len(disks), 1, "want one DISK line on stdout, got %d: %s" % (len(disks), r.stdout))
        self.assertIn("3.0 GB free of 100 GB", disks[0], "the DISK line does not name the free and total GB: " + disks[0])
        self.assertIn(LOAD_SWEEP, disks[0], "the DISK line does not give the sweep command: " + disks[0])
        self.assertNotIn("wait", disks[0].lower(), "the DISK line says wait, which is not a remedy: " + disks[0])
        self.assertNotIn("END-MARK", r.stdout, "the child ran to its end, so verdict did not stop it")

    def test_a_fall_on_a_60_gb_drive_stops_at_its_5_gb_floor_not_the_5_percent_line(self):
        """The floor is min(15% of 60 GB, 5 GB) = 5 GB. Free space falls from 4.0 to 3.0 GB: under 5 GB, so the child is stopped (exit 28).
        The old 5% line (3 GB) would leave the child running, so this case tells the two apart."""
        r = self.disk_run("import time\ntime.sleep(25)\nprint('END-MARK')", home=[(4.0, 60.0), (3.0, 60.0)])
        self.assertEqual(r.returncode, 28, "verdict exited %s, want 28: a 60 GB drive under its 5 GB floor was not stopped: %s" % (r.returncode, r.stdout))
        self.assertNotIn("END-MARK", r.stdout, "the child ran to its end, so the 60 GB drive was not stopped")

    def test_a_fall_on_a_30_gb_drive_stops_at_its_4_5_gb_floor_where_15_percent_is_lesser(self):
        """The floor is min(15% of 30 GB, 5 GB) = 4.5 GB, the 15% line being the lesser. Free space falls from 4.4 to 4.0 GB: under 4.5, so stopped."""
        r = self.disk_run("import time\ntime.sleep(25)\nprint('END-MARK')", home=[(4.4, 30.0), (4.0, 30.0)])
        self.assertEqual(r.returncode, 28, "verdict exited %s, want 28: a 30 GB drive under its 4.5 GB floor was not stopped: %s" % (r.returncode, r.stdout))
        self.assertNotIn("END-MARK", r.stdout, "the child ran to its end, so the 30 GB drive was not stopped")

    def test_control_a_fall_above_the_4_5_gb_floor_on_a_30_gb_drive_is_not_stopped(self):
        """Control for the case above. Free space falls from 4.8 to 4.6 GB on the 30 GB drive: under 5 GB but above the 4.5 GB floor.
        The child runs to its end. A stop at a flat 5 GB floor would fail this."""
        r = self.disk_run("import time\ntime.sleep(%d)\nprint('END-MARK')" % CHILD_S, home=[(4.8, 30.0), (4.6, 30.0)])
        self.assertGreaterEqual(len(self.reads()), 2, "scope: the watch read the drive fewer than twice, so the fall was never judged")
        self.assertEqual(r.returncode, 0, "verdict stopped a 30 GB drive above its 4.5 GB floor: %s" % r.stdout)
        self.assertTrue(r.stdout.startswith("PASS "), "the child did not run to its end: " + r.stdout)  # verdict prints its PASS line, never the child's output

    @unittest.skipIf(os.name == "nt", POSIX_SIGNAL_SKIP)
    def test_a_fall_under_the_floor_ends_the_tree_at_once_with_no_term_to_any_of_it(self):
        """The stop reaches the whole tree at once: no TERM to the child or the grandchild, and no grace before the KILL. The grandchild
        keeps writing a line every 10 ms and has a TERM probe. The writes are counted from the stop read on: the watch has logged its
        fourth read, so the stop is under way. A grace before the KILL writes about 500 lines in 5 s; a stop at once writes none.
        Red on the old code: TERM to both, then KILL after the 5 s grace."""
        marker = os.path.join(self.d, "termed.txt")
        pidfile = os.path.join(self.d, "pids.txt")
        writes = os.path.join(self.d, "writes.txt")
        proc = self.start_disk_run(tree_src(marker, pidfile, writes), home=FULL_FALLING)
        self.assertTrue(until(lambda: os.path.exists(pidfile) or proc.poll() is not None), "scope: the child never started")
        self.assertTrue(os.path.exists(pidfile), "scope: the child never wrote its pids, so the tree was not stopped")
        child, grand = (int(pid) for pid in open(pidfile, encoding="utf-8").read().split())
        self.assertTrue(until(lambda: len(self.reads()) >= 4 or proc.poll() is not None), "scope: the watch never logged its fourth read")
        self.assertGreaterEqual(len(self.reads()), 4, "scope: verdict ended before the watch logged its fourth read")
        from_stop = line_count(writes)
        out, _ = proc.communicate(timeout=DISK_CAP)
        self.assertEqual(proc.returncode, 28, "verdict exited %s, want 28 for a disk stop: %s" % (proc.returncode, out))
        self.assertFalse(os.path.exists(marker), "the disk stop sent TERM to the tree: a TERM probe ran: "
                         + (open(marker).read() if os.path.exists(marker) else ""))
        self.assertTrue(wait_gone(child, DISK_CAP), "the disk stop did not end the child %d" % child)
        self.assertTrue(wait_gone(grand, DISK_CAP), "the disk stop did not end the child's child %d" % grand)
        written = line_count(writes) - from_stop
        self.assertLessEqual(written, GRACE_WRITES, "the grandchild wrote %d lines after the stop was logged: a grace ran before its KILL"
                             % written)

    @unittest.skipIf(os.name == "nt", POSIX_SIGNAL_SKIP)
    def test_a_fall_under_the_floor_sends_the_child_no_term_and_ends_it_at_once(self):
        """The stop sends no TERM: the child's TERM probe leaves no line in the marker file, and the child is gone when verdict exits 28.
        Red on the old code: the stop sent TERM, then KILL after the 5 s grace."""
        marker = os.path.join(self.d, "termed.txt")
        pidfile = os.path.join(self.d, "child.pid")
        body = ("import os, signal, time\n" + term_probe_src(marker, "child") +
                ("open(%r, 'w').write(str(os.getpid()))\n" % pidfile) + "time.sleep(25)\n")
        r = self.disk_run(body, home=FULL_FALLING)
        self.assertTrue(os.path.exists(pidfile), "scope: the child never started, so it was not stopped: " + r.stdout)
        child = int(open(pidfile, encoding="utf-8").read())
        self.assertEqual(r.returncode, 28, "verdict exited %s, want 28 for a disk stop: %s" % (r.returncode, r.stdout))
        self.assertFalse(os.path.exists(marker), "the disk stop sent the child TERM: its TERM probe ran: "
                         + (open(marker).read() if os.path.exists(marker) else ""))
        self.assertTrue(wait_gone(child, DISK_CAP), "the disk stop did not end the child %d" % child)

    def test_a_fall_under_the_floor_kills_the_child_before_its_late_write(self):
        """Runs on every platform, with no TERM probe and no liveness probe: a disk stop ends the child before the child's late write.
        The child writes `started`, sleeps WRITE_AFTER_S s, then writes `done`. A witness of the same body, started once the child has
        started, writes `witness` after the child's write time, so when `witness` is there `done` must be absent. Red on the old code: a
        stop that waits for the child instead of ending it (`proc.wait()` alone) lets the child reach its write."""
        started, done, witness = (os.path.join(self.d, name) for name in ("started.txt", "done.txt", "witness.txt"))
        proc = self.start_disk_run(timed_write_src(WRITE_AFTER_S, done, first="open(%r, 'w').close()\n" % started), home=FULL_FALLING)
        try:
            self.assertTrue(wait_for(started, DISK_CAP, proc), "scope: the child never started, so it was not stopped")
            self.start_witness(WRITE_AFTER_S, witness)
            out, _ = proc.communicate(timeout=DISK_CAP)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
        self.assert_stopped(proc.returncode, out, "a child that writes its file a few seconds on")
        self.assertTrue(wait_for(witness, DISK_CAP), "scope: the witness never wrote its file, so the child's write time was never reached")
        self.assertFalse(os.path.exists(done), "the disk stop let the child run on to its write: done.txt exists")

    @unittest.skipIf(os.name == "nt", HANG_SKIP)
    def test_control_a_hang_stop_still_sends_term_first(self):
        """Control. The hang stop keeps TERM: a silent child with a TERM probe that exits on TERM leaves its line in the marker file, and
        verdict exits 124 with its HANG line. The disk stop's change must not reach this stop."""
        marker = os.path.join(self.d, "termed.txt")
        body = ("import os, signal, time\n"
                "def on_term(*_):\n"
                "    with open(%r, 'a') as h: h.write('child\\n')\n"
                "    os._exit(0)\n"
                "signal.signal(signal.SIGTERM, on_term)\n"
                "time.sleep(60)\n") % marker
        r = self.disk_run(body, extra={"VERDICT_HANG_SECONDS": "1"})
        self.assertEqual(r.returncode, _nowindow.HANG_EXIT, "verdict exited %s, want %s for a hang: %s" % (r.returncode, _nowindow.HANG_EXIT, r.stdout))
        self.assertTrue(any(line.startswith("HANG ") for line in r.stdout.splitlines()), "no HANG line: " + r.stdout)
        self.assertTrue(os.path.exists(marker), "the hang stop did not send TERM first: the child's TERM probe never ran")

    def test_the_watch_reads_the_drives_every_second(self):
        """The wait loop asks for DISK_TICK, one second. A fake child times out three times, so the loop waits four times, with both drives
        stood in clear and no stop. The waits are recorded, never slept on, so no real time is read. Red on the old code: 0.5 s."""
        import io
        waits = []

        class FakeChild:
            pid, returncode = 4242, None

            def wait(self, timeout=None):
                waits.append(timeout)
                if len(waits) < 4: raise subprocess.TimeoutExpired("fx", timeout)
                self.returncode = 0
                return 0

            def poll(self): return self.returncode
            def kill(self): self.returncode = -9
            def terminate(self): self.returncode = -15

        stood = disk_floor.start(home=(), temp=(), log=None)  # both drives read clear
        self.addCleanup(stood.stop)
        mod = load_verdict_module()
        with watch_on(), mock.patch.object(_nowindow, "Popen", lambda argv, **kwargs: FakeChild()), \
                mock.patch.dict(os.environ), contextlib.redirect_stdout(io.TextIOWrapper(io.BytesIO(), encoding="utf-8")):
            for key in ("VERDICT_HEARTBEAT", "VERDICT_HANG_SECONDS", "STALL_WATCH_BEAT", "VERDICT_FULL_LOG"): os.environ.pop(key, None)
            os.environ["VERDICT_LOG"] = os.path.join(self.d, "v.log")
            rc = mod.main([sys.executable, "-c", "pass"])
        self.assertEqual(rc, 0, "the fake child ended with rc %s, want 0" % rc)
        self.assertGreaterEqual(len(waits), 3, "scope: the loop waited %d times, so no tick was judged" % len(waits))
        self.assertEqual(set(waits), {1.0}, "the watch asked for %s s between reads, want 1 s (every second, always)" % sorted(set(waits)))

    def test_control_the_stop_leaves_a_process_outside_the_tree_running(self):
        """A process the test starts, outside verdict's tree, is still running after the stop. The scope is the stop itself: verdict exits 28."""
        bystander = subprocess.Popen([sys.executable, "-c", "import time\ntime.sleep(60)"])
        self.addCleanup(kill_all, [bystander.pid])
        r = self.disk_run("import time\ntime.sleep(25)", home=FULL_FALLING)
        self.assertEqual(r.returncode, 28, "scope: verdict exited %s, not 28, so no stop happened to test the bystander against" % r.returncode)
        self.assertIsNone(bystander.poll(), "the disk stop ended a process outside verdict's tree")

    def test_control_a_drive_whose_free_space_rises_is_not_stopped(self):
        """Under the floor but rising: the reads go up, so the child runs to its end and verdict exits 0. The reads prove the watch ran."""
        r = self.disk_run("import time\ntime.sleep(%d)\nprint('END-MARK')" % CHILD_S,
                          home=[(3.0, 100.0), (3.5, 100.0), (4.0, 100.0), (4.5, 100.0)])
        self.assertGreaterEqual(len(self.reads()), 2, "scope: the watch read the drive fewer than twice, so a rise was never judged")
        self.assertEqual(r.returncode, 0, "verdict exited %s for a drive whose free space rose: %s" % (r.returncode, r.stdout))
        self.assertTrue(r.stdout.startswith("PASS "), "the child was stopped although the free space rose: " + r.stdout)

    def test_control_a_drive_that_stays_full_is_not_stopped(self):
        """Under the floor and flat: a drive that did not fall since its last read is not stopped. The first read is never a stop."""
        r = self.disk_run("import time\ntime.sleep(%d)\nprint('END-MARK')" % CHILD_S, home=[(3.0, 100.0)])
        self.assertGreaterEqual(len(self.reads()), 2, "scope: the watch read the drive fewer than twice, so a flat read was never judged")
        self.assertEqual(r.returncode, 0, "verdict stopped a drive that did not fall: %s" % r.stdout)
        self.assertTrue(r.stdout.startswith("PASS "), "the child did not run to its end: " + r.stdout)  # verdict prints its PASS line, never the child's output

    def test_control_an_unread_drive_counts_as_normal(self):
        """The home drive cannot be read and the temp drive has room: no stop, and the child runs to its end."""
        r = self.disk_run("import time\ntime.sleep(%d)\nprint('END-MARK')" % CHILD_S, home=["raise"])
        self.assertEqual(r.returncode, 0, "an unread drive stopped the child: %s" % r.stdout)
        self.assertTrue(r.stdout.startswith("PASS "), "the child did not run to its end: " + r.stdout)  # verdict prints its PASS line, never the child's output

    def test_control_a_ci_run_is_never_stopped(self):
        """CI turns the watch off: a full, falling drive stops nothing when CI is set, and the child runs to its end."""
        r = self.disk_run("import time\ntime.sleep(%d)\nprint('END-MARK')" % CHILD_S, home=FULL_FALLING, extra={"CI": "true"})
        self.assertEqual(r.returncode, 0, "verdict stopped a child in a CI run: %s" % r.stdout)
        self.assertTrue(r.stdout.startswith("PASS "), "the child did not run to its end: " + r.stdout)  # verdict prints its PASS line, never the child's output

    def test_control_a_git_child_is_never_stopped(self):
        """git is a recovery act the brake exempts. A `git hash-object --stdin` waits for its stdin, and it runs on past the fall: the
        test closes its stdin after the watch has read past the fall, and git ends with its own exit 0."""
        proc = self.start_argv(["git", "hash-object", "--stdin"], FULL_FALLING, stdin=subprocess.PIPE)
        try:
            self.assertTrue(until(lambda: len(self.reads()) >= 3 or proc.poll() is not None), "scope: the watch never read past the fall")
            self.assertGreaterEqual(len(self.reads()), 3, "scope: the watch stopped reading before the git child ended")
            proc.stdin.close()
            out, _ = proc.communicate(timeout=DISK_CAP)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
        self.assertEqual(proc.returncode, 0, "verdict stopped a git child under a falling drive: %s" % out)
        self.assertFalse([l for l in out.splitlines() if l.startswith("DISK ")], "a git child read a DISK line: " + out)

    def test_control_a_janitor_sweep_is_never_stopped(self):
        """The janitor sweep frees space while verdict's log grows, so a stop on it would undo the fix. The stand-in sweep ends when
        its release file appears, and verdict must let it run to that end under the falling drive."""
        folder = os.path.join(self.d, "janitor")
        os.makedirs(folder)
        sweep = os.path.join(folder, "sweep.py")
        release = os.path.join(self.d, "release")
        with open(sweep, "w", encoding="utf-8") as handle:
            handle.write("import os, time\nwhile not os.path.exists(%r):\n    time.sleep(0.05)\nprint('SWEPT')\n" % release)
        proc = self.start_argv([sys.executable, sweep], FULL_FALLING)
        try:
            self.assertTrue(until(lambda: len(self.reads()) >= 3 or proc.poll() is not None), "scope: the watch never read past the fall")
            self.assertGreaterEqual(len(self.reads()), 3, "scope: the watch stopped reading before the sweep ended")
            open(release, "w").close()
            out, _ = proc.communicate(timeout=DISK_CAP)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
        self.assertEqual(proc.returncode, 0, "verdict stopped the janitor sweep under a falling drive: %s" % out)
        self.assertFalse([l for l in out.splitlines() if l.startswith("DISK ")], "the janitor sweep read a DISK line: " + out)

    def test_control_a_merge_tool_run_is_never_stopped(self):
        """`verdict merge 1 --confirm`: the merge tool is a recovery act, so the disk stop never ends it (guard_stream.py
        _recovery_segment reads it through guard_merge_runs)."""
        self.run_spared(["merge", "1", "--confirm"], "merge")

    def test_control_a_verdict_merge_spelling_in_a_shell_line_is_never_stopped(self):
        """`bash -c 'verdict merge 1 --confirm'`: a shell line whose command word is verdict is read as the wrapper, so the merge call
        in it is spared. The `verdict` on PATH is a stand-in, released like the merge one."""
        self.run_spared(self.bash_argv("verdict merge 1 --confirm"), "verdict")

    def test_control_a_ci_job_lint_run_is_never_stopped(self):
        """`ci-job --lint`: the lint waits for the CPU inside itself, so the disk stop spares it (the exemption list
        FG_CPU_CI_JOB_EXEMPT in guard_stream.py)."""
        self.run_spared(["ci-job", "--lint"], "ci-job")

    def test_control_a_ci_job_plan_run_is_never_stopped(self):
        """`ci-job --plan`: the plan runs nothing, so the disk stop spares it (the exemption list FG_CPU_CI_JOB_EXEMPT in
        guard_stream.py)."""
        self.run_spared(["ci-job", "--plan"], "ci-job")

    def test_a_ci_job_suite_run_is_stopped_under_a_falling_drive(self):
        """`ci-job unit` runs a job's suites, which the exemption does not name: a full disk stops it. The stand-in ends only on its
        release, so a run that were spared would still be going at the stop."""
        extra, _, _ = self.tool_stand_in("ci-job")
        rc, out = self.run_stopped(["ci-job", "unit"], extra=extra)
        self.assert_stopped(rc, out, "a ci-job suite run")

    def test_a_git_word_in_a_quoted_string_does_not_spare_the_run(self):
        """`echo "x; git status; y"` is one quoted argument, so its git is text. The run is judged as `sleep 25` and stopped. A split on
        the `;` inside the quotes would read ` git status` there as a command and spare the run."""
        rc, out = self.run_stopped(self.bash_argv('echo "x; git status; y"; sleep 25'))
        self.assert_stopped(rc, out, "a sleep after a quoted git word")

    def test_a_git_word_after_a_hash_comment_does_not_spare_the_run(self):
        """`sleep 25 # wait; git status`: the `#` starts a comment to the end of its line, so the shell runs `sleep 25` alone and the
        run is stopped. A split on the comment's `;` would read a git command there and spare the run."""
        rc, out = self.run_stopped(self.bash_argv("sleep 25 # wait; git status"))
        self.assert_stopped(rc, out, "a sleep with a git word in its comment")

    def test_a_git_line_in_multi_line_quoted_text_does_not_spare_the_run(self):
        """`echo "first`, then a line ` git status`, then `"; sleep 25`: the newlines are inside the quotes, so the git line is text, and
        `sleep 25` after the closing quote is the command that is stopped. A split on newlines before the quotes are read would spare the run."""
        rc, out = self.run_stopped(self.bash_argv('echo "first\n git status\n"; sleep 25'))
        self.assert_stopped(rc, out, "a sleep after a multi-line quoted git line")

    def test_control_a_lone_quote_in_a_comment_does_not_hide_the_merge_run_after_it(self):
        """`# don't stop the merge`: the apostrophe is text in a comment, so it opens no quote, and the merge call on the next line is
        still the command. The run is spared and ends with its PASS line. A reader that let the apostrophe open a quote would miss the
        merge call and stop the run."""
        self.run_spared(self.bash_argv("# don't stop the merge\nmerge 1 --confirm"), "merge")

    def test_only_the_outer_wrapper_watches_a_nested_one(self):
        """A verdict inside another verdict does not watch: the env marker the outer sets keeps the inner one quiet. So every read is the
        outer's, and the one stop is the outer's: it ends the inner verdict and the child with it, and prints the one DISK line.
        The child's end is judged with a witness (start_witness): its late file must be absent once the witness's file appears. POSIX
        also probes the child's pid at once."""
        child_py = os.path.join(self.d, "fx.py")
        pidfile = os.path.join(self.d, "child.pid")
        late, witness_done = os.path.join(self.d, "late.txt"), os.path.join(self.d, "witness.txt")
        with open(child_py, "w", encoding="utf-8") as handle:
            handle.write(timed_write_src(NESTED_WRITE_AFTER_S, late, first="open(%r, 'w').write(str(os.getpid()))\n" % pidfile))
        inner = [sys.executable, "-c", disk_floor.LAUNCHER, V, sys.executable, child_py]
        with watch_on():
            env = dict(os.environ)
        # Ten clear reads (10 s, one a second) lead the outer's drive list, so the inner chain starts and reads before the fall. A nested verdict that
        # watched would read clear in that time and put its pid in the log.
        home = [disk_floor.CLEAR] * 10 + [(4.0, 100.0)]
        env.update(stand_in_env(home=home, log=self.log))
        env["VERDICT_LOG"] = os.path.join(self.d, "v.log")
        proc = subprocess.Popen(DISK_LAUNCH + inner, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env, text=True)
        try:
            self.assertTrue(wait_for(pidfile, DISK_CAP, proc), "scope: the inner child never started")
            self.start_witness(NESTED_WRITE_AFTER_S, witness_done)
            out, _ = proc.communicate(timeout=DISK_CAP)
        except subprocess.TimeoutExpired:
            self.fail("the nested verdicts did not stop within %d s under a falling drive" % DISK_CAP)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
        pids = {pid for pid, _ in self.reads()}
        self.assertTrue(pids, "scope: no drive was read, so the nested wrappers were not judged")
        self.assertEqual(pids, {proc.pid}, "the reads came from %s, not only from the outer verdict %d" % (sorted(pids), proc.pid))
        self.assertEqual(proc.returncode, 28, "the outer verdict exited %s, want 28: %s" % (proc.returncode, out))
        self.assertEqual(len([l for l in out.splitlines() if l.startswith("DISK ")]), 1, "want one DISK line from the nested run: " + out)
        if os.name != "nt":  # POSIX: the child's pid is also probed at once, where a liveness probe exists
            self.assertFalse(alive(int(open(pidfile, encoding="utf-8").read())), "the disk stop left the inner verdict's child running")
        self.assertTrue(wait_for(witness_done, DISK_CAP), "scope: the witness never wrote its file, so the child's write time was never reached")
        self.assertFalse(os.path.exists(late), "the disk stop left the inner verdict's child running: it wrote its late file after its sleep")

    def test_control_a_watch_with_no_stop_prints_no_beat_per_tick(self):
        """With VERDICT_HEARTBEAT=2 and no hang stop, a 5 s child that is never stopped gets at most two heartbeats. A beat per
        disk tick (one a second) would print about four, so the beat keeps its own cadence while the watch reads the drives."""
        r = self.disk_run("import time\ntime.sleep(%d)\nprint('END-MARK')" % CHILD_S, extra={"VERDICT_HEARTBEAT": "2"})
        beats = heartbeats(r.stderr)
        self.assertEqual(r.returncode, 0, "verdict exited %s for a child that ran to its end: %s" % (r.returncode, r.stdout))
        self.assertLessEqual(len(beats), 2, "%d heartbeats in %d s with a 2 s beat: the disk tick prints one each time" % (len(beats), CHILD_S))
        self.assertEqual(heartbeats(r.stdout), [], "a heartbeat reached stdout: " + r.stdout)


class CountingReader:
    """The log handle of a Repeats, counting the bytes each read returns."""
    def __init__(self, handle): self.handle, self.got = handle, 0
    def seek(self, at): return self.handle.seek(at)
    def read(self, n):
        data = self.handle.read(n)
        self.got += len(data)
        return data

class RepeatScanWake(unittest.TestCase):
    """One wake of the repeat rule on a prepared log that grew by several chunks since the last wake, with a synthetic clock
    (decision hang-stop). A wake that reads the whole backlog can outlast N / 2 in a fast loop, so no stretch ever holds."""
    LINE = b"working on it\n"  # 14 bytes, which no chunk size of 2**n divides: a window that starts anywhere in it starts mid-line

    def setUp(self):
        self.v = load_verdict_module()
        d = tempfile.TemporaryDirectory(dir=RUN_FOLDER)
        self.addCleanup(d.cleanup)
        path = os.path.join(d.name, "v.log")
        self.log = open(path, "ab", buffering=0)
        self.addCleanup(self.log.close)
        self.repeats = self.v.Repeats(0)
        self.reader = self.repeats.reader = CountingReader(open(path, "rb", buffering=0))
        self.addCleanup(self.reader.handle.close)
        self.now, self.serial = 0, 0

    def flood(self):
        """Over two chunks of one repeating line."""
        return self.LINE * (2 * self.v.CHUNK // len(self.LINE) + 1)

    def distinct(self):
        """Over two chunks of lines that never repeat, told apart by letters."""
        rows, size = [], 0
        while size <= 2 * self.v.CHUNK:
            self.serial += 1
            rows.append(str(self.serial).translate(str.maketrans("0123456789", "ghijklmnop")).encode() + b" " + b"-" * 80 + b"\n")
            size += len(rows[-1])
        return b"".join(rows)

    def wake(self, data, n=4):
        """Append `data`, then one wake a second after the last. -> the repeat span in seconds."""
        self.log.write(data)
        self.now += 1
        before = self.reader.got
        span = self.repeats.span(self.log, os.fstat(self.log.fileno()).st_size, self.now, self.now - 1, n)
        self.read_now = self.reader.got - before
        return span

    def test_a_wake_reads_at_most_one_chunk_of_a_backlog(self):
        for data in (self.flood(), self.distinct(), self.flood() * 2):
            self.wake(data)
            self.assertGreater(self.read_now, 0, "scope: the wake read nothing through the counted handle")
            self.assertLessEqual(self.read_now, self.v.CHUNK, "one wake read %d bytes of a %d byte backlog, over one chunk" % (self.read_now, len(data)))

    def test_a_repeating_flood_reaches_a_span_of_n(self):
        """Each wake ends mid-line, at a new place each time, and each window starts mid-line. Neither cut piece, nor a half line
        held over a skip and joined to a later one, is a new line, or the flood would never be stopped."""
        spans, cut = [], 0
        for k in range(1, 9):
            spans.append(self.wake(self.LINE[cut:] + self.flood() + self.LINE[:k]))
            cut = k
        self.assertGreaterEqual(spans[-1], 4, "a flood of one line never reached N = 4 s: spans %r" % spans)

    def test_a_flood_of_distinct_lines_has_no_span(self):
        spans = [self.wake(self.distinct()) for _ in range(8)]
        self.assertEqual(spans, [0] * 8, "distinct lines were read as repeating")

    def test_skipped_backlog_is_not_judged(self):
        """The newest lines repeat and older unread ones are new: the wake judges the newest only, so the span runs on."""
        spans = [self.wake(self.flood()) for _ in range(3)]
        spans += [self.wake(self.distinct() + self.flood()) for _ in range(5)]
        self.assertGreaterEqual(spans[-1], 4, "new lines in the skipped backlog restarted the span: spans %r" % spans)

def tearDownModule():
    shutil.rmtree(RUN_FOLDER, ignore_errors=True)  # test-temp-standard: teardown removes the run folder

if __name__ == "__main__":
    unittest.main()
