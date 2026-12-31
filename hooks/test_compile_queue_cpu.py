#!/usr/bin/env python3
"""Cases for the CPU each compile-queue run logs (CPU queue plan, Step 1): `--work LABEL` sets `work=`, and the log line gains
`cpu_s=` and `wall_s=` after `exit=`, and `prog=` (the program the run was) last. The CPU counts the run's whole process tree, a grandchild
too. A nested run logs it as well.
A CI or GITHUB_ACTIONS run takes no slot and loads no sim-lease. Without --work the label is `compile`, and `kind=` keeps its
grant meaning. Stdlib and unittest, on Windows and POSIX. The `sh -c` cases run where Git for Windows puts sh on PATH.

    python3 hooks/test_compile_queue_cpu.py

Each run is bin/compile-queue in a child process, with CLAUDE_CONFIG_DIR at a folder under this run's folder, so the log and the
state never reach the real ~/.claude. The granted path runs on a Mac, and on Windows when COMPILE_SLOTS is set: its one case runs on both.
"""
import argparse
import collections
import contextlib
import datetime
import functools
import glob
import importlib.util
import io
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import types
import unittest
import unittest.mock
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lint"))
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)
sys.path.insert(0, os.path.join(HERE, "..", "testing"))
import cpu_wait  # noqa: E402  the one stand-in for the CPU wait, and its Recorder (testing/cpu_wait.py)
import disk_floor  # noqa: E402  the one stand-in for the drive reads, and LAUNCHER for a child process (testing/disk_floor.py)
import proc_fixture  # noqa: E402  the one home of the signal-test helpers: the TERM probe's tree, wait_gone (testing/proc_fixture.py)
from silent_child import silent_child  # noqa: E402  the one stand-in for a silent, idle child under a hang stop

ROOT = os.path.dirname(HERE)
QUEUE_CMD = os.path.join(ROOT, "bin", "compile-queue")
QUEUE_MODULE = os.path.join(HERE, "compile_queue.py")
RUN_FOLDER = _test_temp.run_folder()
HANG_S = 120  # a hang guard well above one run; each run here burns about 0.5 s of CPU
GONE_CAP = 30  # a tree that a disk stop ends is gone at once; 30 s sits well above one poll of wait_gone
BUSY_SRC = "import time\nwhile time.process_time() < 0.5: pass\n"  # a busy loop: this process reaches 0.5 s of CPU
CPU_FLOOR_S = 0.2  # a run's cpu_s must be above this: a child's own start is far below it, the busy loop is 0.5 s
GRANT_KINDS = ("taken", "takeover", "unread", "nested", "skip", "timeout", "refused", "stopped", "error")
CALLER_VARS = cpu_wait.QUEUE_VARS
GENTLE_VARS = ("COMPILE_QUEUE_TASKPOLICY",)  # the stand-in for taskpolicy
QUEUE_HOST = "cpu-test-host"  # COMPILE_QUEUE_HOST: the host id is fixed, so no case reads the hardware id
QUIET_LOAD = "0.5"  # the CPU stand-in every case pins: well under the darwin row's 4.0, so no case waits on this host's load
QUIET_PLATFORM = "darwin"  # the platform whose row judges the stand-in
NUMBER = r"^[0-9]+(\.[0-9]+)?$"


def clean_env(config, **extra):
    """The caller's environment with the queue's own variables stripped, CLAUDE_CONFIG_DIR at `config`, the CPU stand-ins pinned
    quiet, then `extra`. A case outside CpuWaitTest that reads the host's live load at 4.0 per CPU would hang to HANG_S."""
    env = {key: value for key, value in os.environ.items() if key not in CALLER_VARS + GENTLE_VARS}
    env.update(CLAUDE_CONFIG_DIR=config, COMPILE_QUEUE_HOST=QUEUE_HOST,
               COMPILE_QUEUE_LOAD_PER_CPU=QUIET_LOAD, COMPILE_QUEUE_PLATFORM=QUIET_PLATFORM,
               COMPILE_QUEUE_MEMORY_CRITICAL="0")  # no case reads this host's memory pressure
    env.update(extra)
    return env


def busy_cmd():
    return [sys.executable, "-c", BUSY_SRC]


def grandchild_cmd():
    """A child that starts the busy loop as its own child and waits for it, so the loop is a grandchild of the queue's run."""
    child = "import subprocess, sys\nsubprocess.run([sys.executable, '-c', %r], check=True)\n" % BUSY_SRC
    return [sys.executable, "-c", child]


def load_queue_module():
    spec = importlib.util.spec_from_file_location("compile_queue_cpu_under_test", QUEUE_MODULE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def tearDownModule():
    shutil.rmtree(RUN_FOLDER, ignore_errors=True)


PROG_PYTHON = r"^python[\d.]*[tw]?$"  # `python -c CODE`: the interpreter's file name alone, never its path or its -c text
PROG_SCRIPT = r"^python[\d.]*[tw]?:prog_probe\.py$"  # the same interpreter on a script: program, then the script's file name


class CompileCpuCase(unittest.TestCase):
    """A config folder per case, under the run folder, and helpers that run the queue and read its last log line."""

    def setUp(self):
        self.config = tempfile.mkdtemp(prefix="config-", dir=RUN_FOLDER)

    def run_queue(self, args, cmd, cwd=None, **extra):
        """bin/compile-queue `run ARGS -- CMD` in a child process, with the caller's queue variables stripped."""
        return subprocess.run([sys.executable, QUEUE_CMD, "run", *args, "--", *cmd], env=clean_env(self.config, **extra), cwd=cwd,
                              stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", errors="replace", timeout=HANG_S)

    def last_line(self, label):
        """The last compile-queue log line, as text. The case fails when the run wrote no line."""
        try:
            with open(os.path.join(self.config, "state", "compile-queue.log"), encoding="utf-8") as handle:
                lines = handle.read().splitlines()
        except FileNotFoundError:
            lines = []
        self.assertTrue(lines, "%s: the run wrote no compile-queue log line" % label)
        return lines[-1]

    def last_run(self, label):
        """The fields of the last compile-queue log line, as a dict. The case fails when the run wrote no line."""
        return dict(re.findall(r"(\w+)=(\S+)", self.last_line(label)))

    def assert_prog_logged(self, line, pattern, what):
        """The line ends with `prog=`, and the name after it matches PATTERN: the program `what` ran, named from its command."""
        fields = line.split()
        last = fields[-1] if fields else ""
        self.assertTrue(last.startswith("prog="), "the last field of the log line is not prog=: %s" % line)
        self.assertRegex(last[len("prog="):], pattern, "%s: %s is not the program name the spec gives" % (what, last))

    def assert_exit(self, proc, want=0):
        self.assertEqual(proc.returncode, want, "exit %s, want %s: %s" % (proc.returncode, want, proc.stderr.strip()))

    def assert_cpu_logged(self, fields, what):
        """The line holds cpu_s and wall_s, and cpu_s is above the floor: the CPU of `what` is counted."""
        self.assertIn("cpu_s", fields, "the log line has no cpu_s field: %s" % fields)
        self.assertIn("wall_s", fields, "the log line has no wall_s field: %s" % fields)
        self.assertRegex(fields["cpu_s"], NUMBER, "cpu_s=%s is not a number" % fields["cpu_s"])
        self.assertRegex(fields["wall_s"], NUMBER, "wall_s=%s is not a number" % fields["wall_s"])
        self.assertGreater(float(fields["cpu_s"]), CPU_FLOOR_S,
                           "cpu_s=%s: %s is not counted (the loop burns 0.5 s)" % (fields["cpu_s"], what))

    def assert_counted_or_floor(self, fields, floor_s, what):
        """cpu_s is at least floor_s, or cpu_src names a floor: any value but the job total or the direct child."""
        self.assertRegex(fields.get("cpu_s", ""), NUMBER, "the log line has no cpu_s for %s: %s" % (what, fields))
        counted = float(fields["cpu_s"]) >= floor_s
        marked = fields.get("cpu_src", "") not in ("", "job", "child")
        self.assertTrue(counted or marked, "cpu_s=%s cpu_src=%s: %s is short of %.2f s and the line marks no floor"
                        % (fields["cpu_s"], fields.get("cpu_src", "-"), what, floor_s))


class CpuLogTest(CompileCpuCase):
    """The CPU and the work label on each log line, on the skip path (Windows and no-op hosts) and the granted path (a Mac)."""

    def test_work_label_and_cpu_on_the_direct_child(self):
        proc = self.run_queue(["--work", "lint"], busy_cmd())
        self.assert_exit(proc)
        fields = self.last_run("--work lint")
        self.assertEqual(fields.get("work"), "lint", "work=%s: --work lint did not name the run" % fields.get("work"))
        self.assert_cpu_logged(fields, "the busy loop of the direct child")
        line = self.last_line("--work lint")
        self.assertIn("work=lint cpu_s=", line, "work= is not directly followed by cpu_s=: %s" % line)
        self.assert_prog_logged(line, PROG_PYTHON, "the busy loop of the direct child")

    def test_cpu_logged_without_the_work_flag(self):
        proc = self.run_queue([], busy_cmd())
        self.assert_exit(proc)
        self.assert_cpu_logged(self.last_run("no --work"), "the busy loop of the direct child")

    def test_cpu_counts_a_grandchild(self):
        proc = self.run_queue([], grandchild_cmd())
        self.assert_exit(proc)
        self.assert_cpu_logged(self.last_run("grandchild"), "the grandchild's busy loop, which the child waits for")

    def test_nested_run_logs_cpu(self):
        proc = self.run_queue([], busy_cmd(), COMPILE_SLOT_HELD="compile-cpu-test-1")
        self.assert_exit(proc)
        self.assert_cpu_logged(self.last_run("nested"), "the busy loop of a nested run")

    def test_work_defaults_to_compile_and_kind_keeps_its_grant_meaning(self):
        proc = self.run_queue([], [sys.executable, "-c", "pass"])
        self.assert_exit(proc)
        fields = self.last_run("no --work")
        self.assertEqual(fields.get("work"), "compile", "work=%s: a run with no --work is logged as compile" % fields.get("work"))
        self.assertIn(fields.get("kind"), GRANT_KINDS,
                      "kind=%s is not a grant result: kind= names the grant, not the work type" % fields.get("kind"))
        self.assert_prog_logged(self.last_line("no --work"), PROG_PYTHON, "python -c pass")
        script = os.path.join(self.config, "prog_probe.py")
        with open(script, "w", encoding="utf-8") as handle:
            handle.write("pass\n")
        proc = self.run_queue([], [sys.executable, script])
        self.assert_exit(proc)
        self.assert_prog_logged(self.last_line("a script run"), PROG_SCRIPT, "python on prog_probe.py")

    def test_control_exit_code_passes_through(self):
        """The run returns CMD's exit code. A control: it proves the harness reaches the queue and its result."""
        proc = self.run_queue([], [sys.executable, "-c", "import sys; sys.exit(3)"])
        self.assertEqual(proc.returncode, 3, "exit %s: the run did not return CMD's code 3" % proc.returncode)

    @unittest.skipUnless(sys.platform in ("darwin", "win32"),
                         "the granted path runs on a Mac and on Windows (with COMPILE_SLOTS); Linux takes the skip path")
    def test_granted_run_logs_cpu(self):
        proc = self.run_queue(["--work", "lint"], busy_cmd(), COMPILE_QUEUE_CPUS="4", COMPILE_SLOTS="3")
        self.assert_exit(proc)
        fields = self.last_run("granted --work lint")
        self.assertEqual(fields.get("kind"), "taken", "kind=%s: a fresh store grants the slot at once" % fields.get("kind"))
        self.assertEqual(fields.get("work"), "lint", "work=%s: --work lint did not name the granted run" % fields.get("work"))
        self.assert_cpu_logged(fields, "the busy loop of the granted run")


class NoOpRunTest(CompileCpuCase):
    """A CI or GITHUB_ACTIONS run skips the queue: it takes no slot, logs kind=skip, loads no sim-lease and creates no store."""

    def check_noop(self, var):
        env = clean_env(self.config, **{var: "true"})
        module = load_queue_module()
        with mock.patch.dict(os.environ, env, clear=True):
            rc = module.main(["run", "--", sys.executable, "-c", "pass"])
        self.assertEqual(rc, 0, "%s=true: exit %s, want 0" % (var, rc))
        fields = self.last_run("%s=true" % var)
        self.assertEqual(fields.get("kind"), "skip", "%s=true: kind=%s, want skip" % (var, fields.get("kind")))
        self.assertEqual(fields.get("slot"), "-", "%s=true: a slot was taken (slot=%s)" % (var, fields.get("slot")))
        self.assertFalse(os.path.exists(os.path.join(self.config, "state", "compile-queue.git")),
                         "%s=true: the run created the local store, though it takes no slot" % var)
        self.assertFalse(os.path.exists(os.path.join(self.config, "state", "sim-lease")),
                         "%s=true: the run made state/sim-lease, though it skips the queue" % var)

    def test_ci_true_takes_no_slot_and_loads_no_sim_lease(self):
        self.check_noop("CI")

    def test_github_actions_true_takes_no_slot_and_loads_no_sim_lease(self):
        self.check_noop("GITHUB_ACTIONS")

    def check_queue_off_reads_var_first(self, var):
        """queue_off is True for `var` alone when the host reads say Mac (not Windows, `uname -s` Darwin). Windows would force
        the skip by itself, so its read is patched away. The control: with `var` unset, the same reads give False."""
        module = load_queue_module()
        host = [mock.patch.object(module, "on_windows", lambda: False), mock.patch.object(module, "uname_s", lambda: "Darwin")]
        with mock.patch.dict(os.environ, clean_env(self.config), clear=True), contextlib.ExitStack() as stack:
            for patch in host:
                stack.enter_context(patch)
            self.assertFalse(module.queue_off(), "control: queue_off is True on a Mac host with %s unset" % var)
            with mock.patch.dict(os.environ, clean_env(self.config, **{var: "true"}), clear=True):
                self.assertTrue(module.queue_off(), "%s=true: queue_off is False on a Mac host, so the variable is not read" % var)

    def test_queue_off_reads_ci_on_a_mac_host(self):
        self.check_queue_off_reads_var_first("CI")
        module = load_queue_module()  # uname_s is not patched: its own read is under test
        with silent_child(module._nowindow, lambda argv: argv == ["uname", "-s"], "Darwin\n") as reached:
            self.assertEqual(module.uname_s(), "", "a silent `uname -s` was not stopped on a hang: its late answer was read")
        self.assertTrue(reached, "uname_s started no `uname -s`")

    def test_queue_off_reads_github_actions_on_a_mac_host(self):
        self.check_queue_off_reads_var_first("GITHUB_ACTIONS")


FLOOR_FRACTION = 0.8  # a run under sh -c counts at least this share of the busy loop's CPU, as a direct child measures it
REFUSE_OPEN = ('q._WinTimes.open_process = lambda self, pid: (_ for _ in ()).throw(OSError(5, "test: OpenProcess refused")); '
               'sys.exit(q.main(sys.argv[1:]))')
REFUSE_JOIN = ('q._WinTimes.join_new_job = lambda self: (_ for _ in ()).throw(OSError(5, "test: nested job refused")); '
               'sys.exit(q.main(sys.argv[1:]))')
# A stop lands during Popen, after the child has started: run_cmd holds it, TERMs the child and waits. The parent ignores TERM across
# the start, so the child inherits the ignore on its exec and the held stop's TERM cannot end it before it has used its CPU. The patch
# takes **kw as subprocess.run does: kill_tree's `ps` read passes text= through it.
STOP_IN_POPEN = ('import signal; real = q.subprocess.Popen; '
                 'q.subprocess.Popen = lambda cmd, **kw: (signal.signal(signal.SIGTERM, signal.SIG_IGN), real(cmd, **kw), '
                 'q._on_signal(signal.SIGTERM, None))[1]; '
                 'q.host_hash = lambda: "abcd1234"; q.start_time = lambda pid: "start"; '
                 'store = type("Store", (), {"give": lambda self, *a: None}); '
                 'q.default_store = store; '
                 'q.acquire = lambda *a, **k: q.Grant("compile-abcd1234-1", "taken"); '
                 'import argparse; sys.exit(q.queued(argparse.Namespace(repo_dir=None, remote=None, work="lint"), sys.argv[1:], 5))')
UNREAD_CPU = "q.CpuMeter.close = lambda self, _c=q.CpuMeter.close: dict(_c(self), cpu=None, src=''); "  # the meter reads no CPU
# Lines 1 and 4 carry prog=make:test (the new shape, under two work labels); lines 2 and 3 are the old shape, with no prog. `waits`
# counts the old lines in the work lines only, so the prog line for make:test holds just lines 1 and 4.
SAMPLE_LOG = ("t=2026-01-01T00:00:00Z slot=- waited=0 kind=skip exit=0 work=lint cpu_s=0.50 wall_s=1.00 prog=make:test\n"
              "t=2026-01-01T00:00:01Z slot=- waited=0 kind=skip exit=0 work=lint cpu_s=0.50 wall_s=1.00\n"
              "t=2026-01-01T00:00:02Z slot=- waited=0 kind=skip exit=0 work=lint cpu_s=- wall_s=0.00\n"
              "t=2026-01-01T00:00:03Z slot=- waited=0 kind=skip exit=0 work=compile cpu_s=2.00 wall_s=1.00 prog=make:test\n")
# A floor run's CPU is a lower bound that `waits` keeps out of the totals: its 3.00 s would move lint's CPU and max cores if it counted.
FLOOR_LOG = SAMPLE_LOG + ("t=2026-01-01T00:00:04Z slot=- waited=0 kind=skip exit=0 work=lint cpu_s=3.00 wall_s=1.00 cpu_src=floor\n")


def windowsapps_python():
    """The WindowsApps `python3` alias when this machine has one. Its launcher starts the program outside the job, so the job total misses it."""
    found = shutil.which("python3") or ""
    return found if "windowsapps" in found.lower() else None


def direct_busy_cpu():
    """The CPU seconds a direct child of this process spends in the busy loop, read by the child at its end."""
    proc = subprocess.run([sys.executable, "-c", BUSY_SRC + "print(time.process_time())\n"], stdin=subprocess.DEVNULL,
                          capture_output=True, encoding="utf-8", errors="replace", timeout=HANG_S)
    return float(proc.stdout.strip())


def sh_python_cmd(program, src):
    """CMD as `sh -c "PROGRAM -c SRC"`: the shell starts the program, as a CI shell step does."""
    return ["sh", "-c", "%s -c %s" % (shlex.quote(program), shlex.quote(src))]


class JobEscapeTest(CompileCpuCase):
    """The CPU line says where its CPU came from when the job total may not hold the work."""

    def run_driver(self, body, args):
        """`body` run against the queue module as q, in a child process; `args` are its argv. The patches are this test's."""
        code = "import sys; sys.path.insert(0, %r); import compile_queue as q; %s" % (HERE, body)
        return subprocess.run([sys.executable, "-c", code, *args], env=clean_env(self.config), stdin=subprocess.DEVNULL,
                              capture_output=True, encoding="utf-8", errors="replace", timeout=HANG_S)

    @unittest.skipUnless(os.name == "nt", "the Job Object and its child handle are Windows only")
    def test_a_refused_child_handle_still_logs_a_cpu_src_marker(self):
        proc = self.run_driver(REFUSE_OPEN, ["run", "--work", "lint", "--", sys.executable, "-c", BUSY_SRC])
        self.assert_exit(proc)
        fields = self.last_run("OpenProcess refused")
        self.assert_cpu_logged(fields, "the busy loop of a run whose child handle was refused")
        self.assertIn("cpu_src", fields, "cpu_s=%s came from the job total with no child handle, and the line has no cpu_src marker"
                      % fields["cpu_s"])

    @unittest.skipUnless(os.name == "nt" and windowsapps_python() and shutil.which("sh"),
                         "needs Windows, the WindowsApps python3 alias and sh on PATH (Git for Windows): the alias is the launcher "
                         "that starts its program outside the job")
    def test_the_alias_under_sh_c_counts_its_cpu_or_marks_a_floor(self):
        floor = FLOOR_FRACTION * direct_busy_cpu()
        proc = self.run_queue(["--work", "lint"], sh_python_cmd("python3", BUSY_SRC))
        self.assert_exit(proc)
        self.assert_counted_or_floor(self.last_run("the alias under sh -c"), floor,
                                     "the busy loop the alias starts under sh -c")

    @unittest.skipUnless(os.name == "nt" and shutil.which("sh"),
                         "the sh -c shape needs Windows and sh on PATH (Git for Windows)")
    def test_a_real_python_under_sh_c_is_counted_in_full(self):
        """The control for the alias case: the same shape with the interpreter itself, which the job total does count."""
        floor = FLOOR_FRACTION * direct_busy_cpu()
        proc = self.run_queue(["--work", "lint"], sh_python_cmd(sys.executable.replace("\\", "/"), BUSY_SRC))
        self.assert_exit(proc)
        fields = self.last_run("a real python under sh -c")
        self.assertRegex(fields.get("cpu_s", ""), NUMBER, "the log line has no cpu_s: %s" % fields)
        self.assertGreaterEqual(float(fields["cpu_s"]), floor,
                                "cpu_s=%s: a real python under sh -c is short of %.2f s" % (fields["cpu_s"], floor))

    @unittest.skipUnless(os.name == "nt", "the Job Object is Windows only")
    def test_a_refused_job_join_logs_cpu_src_child(self):
        proc = self.run_driver(REFUSE_JOIN, ["run", "--work", "lint", "--", sys.executable, "-c", BUSY_SRC])
        self.assert_exit(proc)
        fields = self.last_run("job join refused")
        self.assertEqual(fields.get("cpu_src"), "child", "cpu_src=%s: the join was refused, so the CPU is the direct child's own"
                         % fields.get("cpu_src"))
        self.assert_cpu_logged(fields, "the busy loop of the direct child, with no job")


class StopDuringStartTest(CompileCpuCase):
    """A stop that lands during Popen is held and the child is waited, so its CPU is read: a 0.00 for a started child is a lost meter,
    and a child whose CPU is unread logs a dash."""

    def held_stop_line(self, prelude):
        """The queue run with a stop landing during Popen, after `prelude`. Returns the last log line's fields."""
        code = "import sys; sys.path.insert(0, %r); import compile_queue as q; %s%s" % (HERE, prelude, STOP_IN_POPEN)
        subprocess.run([sys.executable, "-c", code, sys.executable, "-c", BUSY_SRC], env=clean_env(self.config),
                       stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", errors="replace", timeout=HANG_S)
        return self.last_run("the stop during Popen")

    @unittest.skipUnless(os.name == "posix", "the held child is kept to its own CPU by the TERM the parent ignores: Windows "
                         "TerminateProcess ends a child at once, so its CPU would be the start-up alone")
    def test_a_stop_during_popen_never_logs_zero_cpu_for_a_started_child(self):
        """The child burns 0.5 s of CPU before it ends, and the held stop waits for all of it: the reading is above the floor. With the
        CPU unread, the same stop logs `-`, never 0.00."""
        fields = self.held_stop_line("")
        self.assertEqual(fields.get("kind"), "taken", "kind=%s: the stop was not held, so the run did not reach its child" % fields.get("kind"))
        self.assert_cpu_logged(fields, "the busy loop of the child the held stop let run to its end")
        unread = self.held_stop_line(UNREAD_CPU)
        self.assertEqual(unread.get("cpu_s"), "-", "cpu_s=%s with the CPU unread: a child whose CPU is unknown logs a number"
                         % unread.get("cpu_s"))


class WaitsAndWorkTest(CompileCpuCase):
    """The per-work line of `waits`, and the refusal of a bad --work label."""

    def waits_lines(self, log):
        """Writes LOG as the queue's log, runs `waits` on it, and returns the stdout lines. The exit must be 0."""
        os.makedirs(os.path.join(self.config, "state"), exist_ok=True)
        with open(os.path.join(self.config, "state", "compile-queue.log"), "w", encoding="utf-8") as handle:
            handle.write(log)
        proc = subprocess.run([sys.executable, QUEUE_CMD, "waits"], env=clean_env(self.config), stdin=subprocess.DEVNULL,
                              capture_output=True, encoding="utf-8", errors="replace", timeout=HANG_S)
        self.assertEqual(proc.returncode, 0, "waits exited %s" % proc.returncode)
        return proc.stdout.splitlines()

    def test_waits_prints_one_line_per_work_type(self):
        lines = self.waits_lines(SAMPLE_LOG)
        self.assertIn("work compile: runs 1, CPU 2.0 s, median cores 2.00, max cores 2.00", lines, "no per-work line for compile: %s" % lines)
        self.assertIn("work lint: runs 3, CPU 1.0 s, median cores 0.50, max cores 0.50", lines, "no per-work line for lint: %s" % lines)
        prog = [line for line in lines if line.startswith("prog ")]
        self.assertEqual(prog, ["prog make:test: runs 2, CPU 2.5 s, median cores 1.25, max cores 2.00"],
                         "want one prog line, for make:test over its two new lines, and none for the old lines: %s" % lines)
        work_at = max(i for i, line in enumerate(lines) if line.startswith("work "))
        self.assertGreater(lines.index(prog[0]), work_at, "the prog line is not after the work lines: %s" % lines)

    def test_a_floor_run_is_left_out_of_the_cpu_and_cores_and_counted_apart(self):
        lines = self.waits_lines(FLOOR_LOG)
        work = [line for line in lines if line.startswith("work lint:")]
        self.assertEqual(len(work), 1, "want one per-work line for lint, got %s" % work)
        self.assertIn("CPU 1.0 s, median cores 0.50, max cores 0.50", work[0],
                      "the floor run's 3.00 s is in the CPU or cores of lint: %s" % work[0])
        self.assertIn(", floor runs 1 (not in the CPU or cores)", work[0],
                      "the lint line has no `floor runs 1` text: %s" % work[0])

    def test_no_floor_line_prints_no_floor_runs_text(self):
        lines = self.waits_lines(SAMPLE_LOG)
        self.assertFalse([line for line in lines if "floor runs" in line],
                         "waits printed floor runs text with no floor line: %s" % lines)

    def test_a_work_label_with_a_space_is_refused_before_any_run(self):
        proc = self.run_queue(["--work", "bad label"], [sys.executable, "-c", "pass"])
        self.assertEqual(proc.returncode, 2, "exit %s for a bad --work label, want 2" % proc.returncode)
        self.assertIn("--work takes letters", proc.stderr, "the refusal does not name the label rule: %s" % proc.stderr.strip())
        self.assertFalse(os.path.exists(os.path.join(self.config, "state", "compile-queue.log")), "a refused --work label wrote a log line")


# prog_name(argv) over the spec's examples. `cmd` is an argv list, as queued receives it, so each row is one. A tuple lists the answers
# the spec allows; None pins only the 120-byte cut. The names are literal, so no path of this machine enters the table.
PROG_ROWS = [
    (["bash", "-c", "cd hooks && make test && pytest -q"], "make:test,pytest"),
    (["sh", "script.sh"], "sh:script.sh"),
    (["python3", "-m", "pytest", "-q"], "python3:pytest"),
    (["python3", "-W", "ignore", "x.py"], "python3:x.py"),
    (["python3", "-c", "print(1)"], "python3"),
    (["sh", "-o", "pipefail", "s.sh"], "sh:s.sh"),
    (["env", "X=1", "make", "test"], "make:test"),
    (["make", "-C", "web", "-j", "8", "test", "V=1"], "make:test"),
    (["xcodebuild", "-scheme", "A", "test"], "xcodebuild:test"),
    (["swift", "build"], "swift:build"),
    (["npm", "run", "test"], "npm:test"),
    (["npm", "--otp", "abc123", "publish"], ("npm:publish", "npm")),
    (["npm", "--prefix", "web", "test"], ("npm:test", "npm")),
    (["/Users/x/bin/sim-test", "--udid", "U"], "sim-test"),
    (["curl", "-H", "Auth: k", "u"], "curl"),
    (["timeout", "300", "make"], "make"),
    (["bash", "-c", 'echo "# x /* y // z" && make test'], "make:test"),
    (["bash", "-c", "echo Don't && make test"], "bash"),
    (["bash", "-c", "make test\npytest -q"], "make:test,pytest"),
    (["cd", "x"], "-"),
    ([], "-"),
    (["p" * 300, "test"], None),
    (["bash", "-c", " && ".join(["make test"] * 20)], "make:test,make:test,make:test,+17"),
]


def name_of(module, argv):
    """prog_name(argv) as text, or the exception it raised: a raise shows as a failed assert, never as an error."""
    try:
        return str(module.prog_name(argv))
    except Exception as error:  # the spec says prog_name never raises, so a raise is the failure the assert names
        return "raised %s: %s" % (type(error).__name__, error)


class ProgNameTableTest(unittest.TestCase):
    """prog_name over the spec's examples, in process: no shell runs, so the table holds on Windows too."""

    def test_prog_name_gives_each_spec_example(self):
        module = load_queue_module()
        self.assertTrue(hasattr(module, "prog_name"), "compile_queue has no prog_name: the table cannot run")
        for argv, want in PROG_ROWS:
            with self.subTest(argv=argv):
                got = name_of(module, argv)
                self.assertLessEqual(len(got.encode("utf-8")), 120,
                                     "prog_name(%r) is %d bytes: the field is cut at 120" % (argv, len(got.encode("utf-8"))))
                if want is not None:
                    allowed = (want,) if isinstance(want, str) else want
                    self.assertIn(got, allowed, "prog_name(%r) gave %r, want %s" % (argv, got, " or ".join(allowed)))


# A child that patches subprocess.Popen to refuse, loads the queue, and reports what prog_name did. The fault check patches
# guard_core.split_segments, which prog_name reads the command through: a fault must give `-`, not a raise.
PROG_CHILD = r'''
import importlib.util, json, os, subprocess, sys
queue, config = sys.argv[1], sys.argv[2]
popens = []
def popen_refused(*args, **kwargs):
    popens.append(args)
    raise OSError("subprocess.Popen is patched in this child: prog_name must start no process")
subprocess.Popen = popen_refused
spec = importlib.util.spec_from_file_location("compile_queue_prog_child", queue)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
def listing():
    return sorted(os.path.join(d, f) for d, _, names in os.walk(config) for f in names)
out = {"has_prog_name": hasattr(module, "prog_name")}
if out["has_prog_name"]:
    before = listing()
    out["name"] = str(module.prog_name(["make", "test"]))
    out["files_before"], out["files_after"] = before, listing()
out["popen_calls"] = len(popens)
out["loaded"] = sorted(name for name in ("guard_stream", "guard_simulator") if name in sys.modules)
import guard_core
def split_broken(*args, **kwargs):
    raise RuntimeError("split_segments is patched to fail in this child")
guard_core.split_segments = split_broken
try:
    out["fault"] = str(module.prog_name(["make", "test"])) if out["has_prog_name"] else None
except Exception as error:
    out["fault"] = "raised %s: %s" % (type(error).__name__, error)
print(json.dumps(out))
'''


class ProgNameCostTest(CompileCpuCase):
    """prog_name starts no process, writes no file, loads neither guard_stream nor guard_simulator, and gives `-` on a fault."""

    def test_starts_no_process_writes_no_file_and_loads_no_guard_module(self):
        proc = subprocess.run([sys.executable, "-c", PROG_CHILD, QUEUE_MODULE, self.config], env=clean_env(self.config),
                              stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", errors="replace", timeout=HANG_S)
        self.assert_exit(proc)
        got = json.loads(proc.stdout.strip().splitlines()[-1])
        self.assertTrue(got["has_prog_name"], "compile_queue has no prog_name: the cost pin cannot run")
        self.assertEqual(got["name"], "make:test", "prog_name(make test) gave %r with Popen patched: a process start or a fault" % got["name"])
        self.assertEqual(got["popen_calls"], 0, "prog_name started %d process(es) with Popen patched to refuse" % got["popen_calls"])
        self.assertEqual(got["loaded"], [], "prog_name loaded %s: it must load neither guard module" % got["loaded"])
        self.assertEqual(got["files_after"], got["files_before"], "prog_name wrote files: %s" % got["files_after"])
        self.assertEqual(got["fault"], "-", "with guard_core.split_segments failing, prog_name gave %r: a fault must give -" % got["fault"])


class SimPhoneMemoryWaitTest(CompileCpuCase):
    """A simulator test comes through bin/sim-test (COMPILE_QUEUE_FROM_SIM_TEST=1). When that run booted the phone itself it sets
    COMPILE_QUEUE_SIM_BOOTED=1: the lease judged the pressure just before, so the run skips the memory wait, or two booted phones
    could each wait for memory the other holds."""

    def test_a_booted_phone_skips_the_memory_wait_and_a_reused_one_waits(self):
        for booted, want_run in (("", False), ("1", True)):
            with self.subTest(booted=booted or "reused"):
                marker = os.path.join(self.config, "ran" + booted)
                cmd = [sys.executable, "-c", "open(%r, 'w').close()" % marker]
                proc = self.run_queue([], cmd, COMPILE_QUEUE_MEMORY_CRITICAL="1", COMPILE_QUEUE_FROM_SIM_TEST="1",
                                      COMPILE_QUEUE_SIM_BOOTED=booted, COMPILE_QUEUE_WAIT_S="0.5", COMPILE_QUEUE_CPUS="4",
                                      COMPILE_SLOTS="3")
                self.assertEqual(os.path.exists(marker), want_run, "a %s phone at critical pressure: the command %s: %s"
                                 % ("booted" if booted else "reused", "did not run" if want_run else "ran, it must wait",
                                    proc.stderr.strip()))


class CpuWaitTest(CompileCpuCase):
    """The compile queue waits while the CPU is over its row (owner B1 a, 18:02 CST Dec 3 2026: the brake's compile-queue
    action is "wait"). Two stand-ins are injected, so no case reads this host's load or platform: COMPILE_QUEUE_LOAD_PER_CPU
    is the 5-minute load per CPU, and COMPILE_QUEUE_PLATFORM is the platform whose row judges it. Whether the command ran
    is read from a marker file the command writes, so the case needs no message text from the queue."""

    def run_at(self, marker_name, per_cpu, platform):
        """Runs `run` with the reading and platform injected. Returns (the process, whether the command ran)."""
        marker = os.path.join(self.config, marker_name)
        proc = self.run_queue([], [sys.executable, "-c", "import sys; open(sys.argv[1], 'w').close()", marker],
                              COMPILE_QUEUE_LOAD_PER_CPU=per_cpu, COMPILE_QUEUE_PLATFORM=platform, COMPILE_QUEUE_WAIT_S="0.5")
        return proc, os.path.exists(marker)

    def test_a_run_waits_and_does_not_start_its_command_at_a_darwin_load_per_cpu_of_4_0(self):
        proc, ran = self.run_at("ran-under", "3.9", "darwin")
        self.assertTrue(ran, "scope: the command did not run at a darwin load per CPU of 3.9, under the row's limit of 4.0, "
                             "so the 4.0 case below proves nothing: %s" % proc.stderr.strip())
        self.assert_exit(proc, 0)
        proc, ran = self.run_at("ran-at", "4.0", "darwin")
        self.assertFalse(ran, "the command ran at a darwin load per CPU of 4.0 (the row's limit): the queue must wait, not start it")
        self.assertNotEqual(proc.returncode, 0, "exit 0 at a darwin load per CPU of 4.0: a run that waits must not read as granted")

    def test_control_a_platform_with_no_row_judges_no_cpu(self):
        proc, ran = self.run_at("ran-linux", "9.0", "linux")
        self.assertTrue(ran, "the command did not run on linux at 9.0 per CPU: linux has no CPU row, so it judges no CPU")
        self.assert_exit(proc, 0)

    def test_an_unreadable_store_still_waits_at_a_darwin_load_per_cpu_of_9_0(self):
        """The CPU wait does not depend on the slot: a store that cannot be read still waits while the CPU is over its row.
        `state` is a file, so the queue cannot make or read its store. The scope run at 0.5 per CPU shows that the same store
        runs a command when the CPU is under the row, so the 9.0 result is the wait's."""
        with open(os.path.join(self.config, "state"), "w", encoding="utf-8") as handle:
            handle.write("a file where the state folder belongs\n")
        proc, ran = self.run_at("ran-under", "0.5", "darwin")
        self.assertTrue(ran, "scope: the command did not run with an unreadable store at 0.5 per CPU, so the store case proves "
                             "nothing: %s" % proc.stderr.strip())
        self.assert_exit(proc, 0)
        proc, ran = self.run_at("ran-at", "9.0", "darwin")
        self.assertFalse(ran, "the command ran with an unreadable store at a darwin load per CPU of 9.0: the queue skipped the CPU "
                              "wait because the store was unread")
        self.assertEqual(proc.returncode, 1, "exit %s with an unreadable store at 9.0 per CPU, want 1: the bounded wait ends in a "
                         "timeout" % proc.returncode)

    def test_control_a_readable_store_waits_at_a_darwin_load_per_cpu_of_9_0(self):
        """The control for the unreadable store: with a readable store the same 9.0 reading waits and exits 1, so the store case
        above fails on the store and not on the wait itself."""
        proc, ran = self.run_at("ran-readable", "9.0", "darwin")
        self.assertFalse(ran, "the command ran at a darwin load per CPU of 9.0 with a readable store: the queue did not wait")
        self.assertEqual(proc.returncode, 1, "exit %s with a readable store at 9.0 per CPU, want 1: the bounded wait ends in a "
                         "timeout" % proc.returncode)


# Writes the marker STUB_MARKER names, so a case reads whether the command ran.
MARK_SRC = "import os\nopen(os.environ['STUB_MARKER'], 'w').close()\n"
# A stand-in for bin/verdict: the queue reads only the argv, so this one runs the rest of it and passes the exit code on.
VERDICT_SRC = "import subprocess, sys\nsys.exit(subprocess.run(sys.argv[1:]).returncode)\n"
BUSY_LOAD = "9.0"  # over the darwin row's 4.0: a run that judges the CPU waits out COMPILE_QUEUE_WAIT_S and never starts


class NoSlotRunTest(CompileCpuCase):
    """`compile-queue run -- [verdict] CMD` runs at once, with no CPU wait and no slot, when CMD is a lint or a hold, not a compile
    (decision machine-load-brake). cheap-lints answers at once on --diff and waits by itself in the full form. `sim-test --hold`
    takes no slot (bin/sim-test's header); --hold counts only among sim-test's own leading flags, and a hold whose command after
    `--` is a build or a test the guard holds still waits and takes a slot. A command that only mentions either still waits, and the disk floor still refuses. cheap-lints, sim-test and verdict are stubs on this run's folder."""

    def setUp(self):
        super().setUp()
        self.bin = os.path.join(self.config, "stubs")
        os.mkdir(self.bin)
        for name, src in (("cheap-lints", MARK_SRC), ("cheap-lints.cmd", MARK_SRC), ("sim-test", MARK_SRC), ("verdict", VERDICT_SRC)):
            path = os.path.join(self.bin, name)
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("#!%s\n%s" % (sys.executable, src))
            os.chmod(path, 0o755)

    def stub(self, name):
        return os.path.join(self.bin, name)

    def run_marked(self, cmd, per_cpu, **extra):
        """`run -- CMD` under a darwin load of `per_cpu`, with the granted path set up. -> (process, whether a stub or CMD marked)."""
        marker = os.path.join(self.config, "ran")
        with contextlib.suppress(FileNotFoundError):
            os.remove(marker)
        proc = self.run_queue([], cmd, COMPILE_QUEUE_LOAD_PER_CPU=per_cpu, COMPILE_QUEUE_WAIT_S="0.5", COMPILE_QUEUE_CPUS="4",
                              COMPILE_SLOTS="3", STUB_MARKER=marker,
                              PATH=self.bin + os.pathsep + os.environ.get("PATH", ""), **extra)
        return proc, os.path.exists(marker)

    def free_forms(self):
        """The commands that are no compile: cheap-lints by script path, and on POSIX also both tools as executables."""
        script = [sys.executable, self.stub("cheap-lints")]
        forms = {"python on the script, --diff": script + ["--diff", "main"], "python on the script, the full form": script}
        if os.name != "nt":
            forms.update({"the bare word, --diff": ["cheap-lints", "--diff", "main"],
                          "the bare word, the full form": ["cheap-lints"],
                          "a path to it": [self.stub("cheap-lints"), "--diff", "main"],
                          "cheap-lints.cmd": [self.stub("cheap-lints.cmd"), "--diff", "main"],
                          "through verdict": ["verdict", "cheap-lints", "--diff", "main"],
                          "through a path to verdict": [self.stub("verdict"), self.stub("cheap-lints"), "--diff", "main"],
                          "sim-test --hold": ["sim-test", "--hold"],
                          "sim-test --hold with its flags and a command": [self.stub("sim-test"), "--device", "pro", "--hold",
                                                                           "--for", "60", "--", "true"],
                          "sim-test with --hold after --for": ["sim-test", "--for", "60", "--hold"],
                          "sim-test --hold with a command that only names a build": ["sim-test", "--hold", "--", "echo", "swift test"],
                          "sim-test --hold through verdict": ["verdict", "sim-test", "--hold"]})
        return forms

    def held_build_forms(self):
        """A hold whose command after `--` the guard holds as heavy (hooks/guard_stream.py cpu_heavy_hits). sim-test is the stub,
        which marks and runs nothing after `--`. POSIX only, as the other executable forms."""
        if os.name == "nt":
            return {}
        hold = ["sim-test", "--hold", "--"]
        return {"a hold before swift test": hold + ["swift", "test"],
                "a hold before make in sh -c": hold + ["sh", "-c", "make -j8"],
                "a hold before xcodebuild build": hold + ["xcodebuild", "build"],
                "a hold before pytest": hold + ["pytest", "-n", "8"],
                "a hold with its flags before swift test": [self.stub("sim-test"), "--device", "pro", "--hold", "--for", "60",
                                                            "--", "swift", "test"],
                "a hold through verdict before swift test": ["verdict"] + hold + ["swift", "test"],
                "a hold before swift test through verdict": hold + ["verdict", "swift", "test"]}

    def test_a_lint_or_a_hold_runs_with_no_cpu_wait(self):
        for form, cmd in self.free_forms().items():
            with self.subTest(form=form):
                proc, ran = self.run_marked(cmd, BUSY_LOAD)
                self.assertTrue(ran, "%s: waited for the CPU and did not run: %s" % (form, proc.stderr.strip()))
                self.assert_exit(proc, 0)

    @unittest.skipUnless(sys.platform in ("darwin", "win32"), "only the granted path takes a slot; Linux takes the skip path")
    def test_a_lint_or_a_hold_takes_no_slot(self):
        for form, cmd in self.free_forms().items():
            with self.subTest(form=form):
                proc, ran = self.run_marked(cmd, QUIET_LOAD)
                self.assertTrue(ran, "scope: %s did not run at a quiet CPU: %s" % (form, proc.stderr.strip()))
                fields = self.last_run(form)
                self.assertEqual(fields.get("slot"), "-", "%s: took a slot (slot=%s)" % (form, fields.get("slot")))
                self.assertEqual(fields.get("kind"), "noslot", "%s: a free run is logged kind=%s, not noslot" % (form, fields.get("kind")))

    @unittest.skipUnless(sys.platform in ("darwin", "win32"), "only the granted path takes a slot; Linux takes the skip path")
    def test_a_hold_before_a_build_takes_a_slot(self):
        for form, cmd in self.held_build_forms().items():
            with self.subTest(form=form):
                proc, ran = self.run_marked(cmd, QUIET_LOAD)
                self.assertTrue(ran, "scope: %s did not run at a quiet CPU: %s" % (form, proc.stderr.strip()))
                slot = self.last_run(form).get("slot")
                self.assertNotEqual(slot, "-", "%s: the build after the hold ran with no slot" % form)

    def test_control_a_compile_or_a_mere_mention_still_waits(self):
        mark = [sys.executable, "-c", MARK_SRC]
        forms = {"an argument": mark + ["cheap-lints"],
                 "a quoted text": [sys.executable, "-c", MARK_SRC + "# cheap-lints --diff main\n"],
                 "sim-test --hold as arguments": mark + ["sim-test", "--hold"]}
        if os.name != "nt":
            forms.update({"an argument after verdict": ["verdict"] + mark + ["cheap-lints", "--diff"],
                          "cheap-lints, then more, in sh -c": ["sh", "-c", "cheap-lints; %s -c %s"
                                                               % (shlex.quote(sys.executable), shlex.quote(MARK_SRC))],
                          "an echoed text in sh -c": ["sh", "-c", "echo '# cheap-lints'; %s -c %s"
                                                      % (shlex.quote(sys.executable), shlex.quote(MARK_SRC))],
                          "sim-test with no --hold": ["sim-test", "test", "-scheme", "App"],
                          "sim-test with a device and no --hold": [self.stub("sim-test"), "--device", "pro"],
                          "sim-test through verdict with no --hold": ["verdict", "sim-test"],
                          "--hold among xcodebuild's arguments": ["sim-test", "-scheme", "App", "--hold"],
                          "--hold after --": ["sim-test", "--", "--hold"],
                          "sim-test --hold, then more, in sh -c": ["sh", "-c", "sim-test --hold; %s -c %s"
                                                                   % (shlex.quote(sys.executable), shlex.quote(MARK_SRC))]})
        forms.update(self.held_build_forms())
        for form, cmd in forms.items():
            with self.subTest(form=form):
                proc, ran = self.run_marked(cmd, BUSY_LOAD)
                self.assertFalse(ran, "%s: the command ran over the CPU limit, as if it were a lint or a hold" % form)
                self.assert_exit(proc, 1)

    @unittest.skipUnless(sys.platform in ("darwin", "win32"), "the take's disk refusal is on the granted path")
    def test_control_a_full_disk_still_refuses_cheap_lints(self):
        marker = os.path.join(self.config, "ran")
        env = clean_env(self.config, COMPILE_SLOTS="3", COMPILE_QUEUE_CPUS="4", STUB_MARKER=marker,
                        **disk_floor.stand_in_env([(4.0, 100.0)], (), None))
        env.pop(disk_floor.NEST_ENV, None)
        forms = {"cheap-lints": [sys.executable, self.stub("cheap-lints"), "--diff", "main"]}
        if os.name != "nt":
            forms["a sim-test hold"] = [self.stub("sim-test"), "--hold"]
        for form, cmd in forms.items():
            with self.subTest(form=form):
                proc = subprocess.run([sys.executable, "-c", disk_floor.LAUNCHER, QUEUE_CMD, "run", "--", *cmd], env=env,
                                      stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", errors="replace", timeout=HANG_S)
                self.assertFalse(os.path.exists(marker), "%s ran on a full disk: the queue's disk floor was skipped" % form)
                self.assert_exit(proc, 2)


# A cloud queued run in a child process, with the OS reads faked: CPU_TEST_LOADS is the 5-minute load of 4 CPUs at each read (the
# last repeats, null is unreadable), CPU_TEST_LIMITS the limits file, and the poll is short so a case waits on no real interval.
CLOUD_LAUNCHER = """
import json, os, sys
sys.path.insert(0, %r)
import limits
limits.limits_path = lambda: os.environ["CPU_TEST_LIMITS"]
loads = json.loads(os.environ["CPU_TEST_LOADS"])


def loadavg():
    load = loads.pop(0) if len(loads) > 1 else loads[0]
    if load is None:
        raise OSError("no load average")
    return (load, load, load)


os.getloadavg = loadavg
os.cpu_count = lambda: 4
os.sched_getaffinity = lambda pid: {0, 1, 2, 3}
import compile_queue
compile_queue.GIT_POLL_S = 0.05
sys.exit(compile_queue.main(sys.argv[1:]))
""" % HERE


# The checkout a test-file run stands in. The test files are real names of this repo that the draft run takes when a pull request
# edits them; their content here only marks that it ran.
DRAFT_WORKFLOW = os.path.join(".github", "workflows", "lane-touched-tests.yml")
NODE_PLAIN = "testing/skip-locally-fail-in-ci.test.mjs"  # a node test a Linux job runs, with no install need
NODE_NEEDS_NPM = "skills/plain-english-map/tests/typescript-home.test.mjs"  # loads typescript from the root npm install
DRAFT_PY = "hooks/test_lease.py"
DRAFT_PY_2 = "lint/test_layout.py"
DRAFT_SH = "hooks/test_cloud_setup.sh"
UNEDITED_PY = "lint/test_verdict.py"  # the lane does not edit it, so the draft run of its pull request leaves it out
LEFT_OUT_PY = "hooks/test_guard.py"  # HEAVY in .github/scripts/touched-tests.py: the draft run never runs it whole
LEFT_OUT_SH = "lint/test_sim_test.sh"  # NEEDS_SETUP there, and `"draft": false` in .github/scripts/suite-seconds.json
MARK_SH = ': > "$STUB_MARKER"\n'
PENDING_SCRIPT = os.path.join(".github", "scripts", "pending-red-runs.py")  # without it no red run goes to CI
# A `git` that marks a call made in the checkout (CHECKOUT) and passes every call to the real git (argv[1] of the format). The
# queue's slot store starts git too, in its own bare folder, so those calls leave no mark.
GIT_STUB_SRC = """import os, sys
if os.path.realpath(os.getcwd()) == os.path.realpath(os.environ.get('CHECKOUT') or os.devnull):
    open(os.environ['GIT_MARKER'], 'a').write(' '.join(sys.argv[1:]) + '\\n')
os.execv(%r, ['git'] + sys.argv[1:])
"""


def lane_checkout(folder, workflow=True, script=True):
    """A lane's git checkout under `folder`: this repo's .github (the draft workflow left out with workflow=False), and a lane
    branch ahead of origin/main that edits each test file above, so the draft run of its pull request would pick them."""
    repo = os.path.join(folder, "lane")
    shutil.copytree(os.path.join(ROOT, ".github"), os.path.join(repo, ".github"))
    if not workflow:
        os.remove(os.path.join(repo, DRAFT_WORKFLOW))
    pending = os.path.join(repo, PENDING_SCRIPT)
    if not script:
        with contextlib.suppress(FileNotFoundError):
            os.remove(pending)
    elif not os.path.exists(pending):
        with open(pending, "w", encoding="utf-8") as handle:
            handle.write("# the CI step's script\n")
    files = {name: MARK_SH if name.endswith(".sh") else MARK_SRC
             for name in (DRAFT_PY, DRAFT_PY_2, DRAFT_SH, LEFT_OUT_PY, LEFT_OUT_SH)}

    def git(*args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false",
                        "-c", "core.hooksPath=" + os.devnull, "-C", repo, *args], check=True, capture_output=True, timeout=HANG_S)

    def write(tail):
        for name, src in files.items():
            path = os.path.join(repo, name)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(src + tail)
        git("add", "-A")
        git("commit", "-q", "-m", "files")

    subprocess.run(["git", "init", "-q", "-b", "main", repo], check=True, capture_output=True, timeout=HANG_S)
    files[UNEDITED_PY] = MARK_SRC
    write("")
    del files[UNEDITED_PY]
    git("update-ref", "refs/remotes/origin/main", "HEAD")
    git("checkout", "-q", "-b", "lane")
    write("# edited on the lane\n")
    return repo


@unittest.skipUnless(sys.platform in ("darwin", "win32"), "the refusal is on the granted path; Linux takes the skip path")
class BusyTestFileTest(CompileCpuCase):
    """A run of one whole test file that would queue on a busy CPU is refused: push it, and the draft pull request's run takes
    it (owner, 11:45 CST Dec 23 2026, "Stop and say push"; decision machine-load-brake, caller `queued-test`). Every other run
    waits or runs as before. gh is a stub that marks, so a case sees a GitHub read; git is a stub that marks a read of the
    checkout and passes through."""

    def setUp(self):
        super().setUp()
        self.repo = lane_checkout(self.config)
        self.bin = os.path.join(self.config, "stubs")
        os.mkdir(self.bin)
        for name, src in (("verdict", VERDICT_SRC), ("gh", "import os\nopen(os.environ['GH_MARKER'], 'w').close()\n"),
                          ("git", GIT_STUB_SRC % shutil.which("git")),  # read here, before the stubs are on PATH
                          ("red-run", MARK_SRC), ("swift", MARK_SRC), ("make", MARK_SRC), ("xcodebuild", MARK_SRC)):
            path = os.path.join(self.bin, name)
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("#!%s\n%s" % (sys.executable, src))
            os.chmod(path, 0o755)

    def run_in(self, cmd, per_cpu, repo=None, **extra):
        """`run -- CMD` in the lane checkout under a darwin load of `per_cpu`. -> (process, whether CMD marked, whether gh ran)."""
        marker, gh_marker = os.path.join(self.config, "ran"), os.path.join(self.config, "gh-ran")
        self.git_marker = os.path.join(self.config, "git-ran")
        for path in (marker, gh_marker, self.git_marker):
            with contextlib.suppress(FileNotFoundError):
                os.remove(path)
        proc = self.run_queue([], cmd, cwd=repo or self.repo, COMPILE_QUEUE_LOAD_PER_CPU=per_cpu, COMPILE_QUEUE_WAIT_S="0.5",
                              COMPILE_QUEUE_CPUS="4", COMPILE_SLOTS="3", STUB_MARKER=marker, GH_MARKER=gh_marker,
                              GIT_MARKER=self.git_marker, CHECKOUT=repo or self.repo,
                              PATH=self.bin + os.pathsep + os.environ.get("PATH", ""), **extra)
        return proc, os.path.exists(marker), os.path.exists(gh_marker)

    def test_a_whole_test_file_run_is_refused_and_says_push(self):
        forms = {"python on a test file": [sys.executable, DRAFT_PY]}
        if os.name != "nt":
            forms.update({"through verdict": ["verdict", sys.executable, DRAFT_PY],
                          "through env": ["env", "PROBE=1", sys.executable, DRAFT_PY],
                          "a shell test file": ["sh", DRAFT_SH]})
        for form, cmd in forms.items():
            with self.subTest(form=form):
                proc, ran, gh = self.run_in(cmd, BUSY_LOAD)
                self.assertEqual(proc.returncode, 2, "%s: exit %s, want the refusal's 2: %s" % (form, proc.returncode,
                                                                                              proc.stderr.strip()))
                self.assertFalse(ran, "%s: the refused command ran" % form)
                self.assertFalse(gh, "%s: the refusal called gh" % form)
                lines = [line for line in proc.stderr.splitlines() if "refused:" in line]
                self.assertEqual(len(lines), 1, "%s: want one `refused:` line: %s" % (form, proc.stderr.strip()))
                for part in ("9.00 per CPU", "commit", "push", "draft run", "GitHub"):
                    self.assertIn(part.lower(), lines[0].lower(), "%s: the refusal does not say %r: %s" % (form, part, lines[0]))
                self.assertNotIn("waiting:", proc.stderr, "%s: the queue waited before it refused" % form)
                self.assertEqual(self.last_run(form).get("slot"), "-", "%s: a refused run took a slot" % form)

    def test_a_whole_test_file_at_critical_pressure_alone_is_sent_to_ci(self):
        """Owner, 00:41 CST Dec 31 2026, ruling own-busy-load-sends-work-to-github: memory that holds the run is load too."""
        proc, ran, _ = self.run_in([sys.executable, DRAFT_PY], QUIET_LOAD, COMPILE_QUEUE_MEMORY_CRITICAL="1")
        self.assertFalse(ran, "the test file ran at critical memory pressure: %s" % proc.stderr.strip())
        self.assertEqual((proc.returncode, self.last_run("critical")["kind"]), (2, "ci"), proc.stderr.strip())
        self.assertIn("memory pressure is critical", proc.stderr, "the refusal does not name the memory")

    def test_control_the_same_test_file_runs_under_the_limit_or_with_an_unread_load(self):
        for form, per_cpu in (("under the limit", QUIET_LOAD), ("an unread load", "unread")):
            with self.subTest(form=form):
                proc, ran, gh = self.run_in([sys.executable, DRAFT_PY], per_cpu)
                self.assertFalse(gh, "%s: the run called gh" % form)
                self.assertTrue(ran, "%s: the test file did not run: %s" % (form, proc.stderr.strip()))
                self.assert_exit(proc, 0)

    def test_control_a_nested_run_runs_its_test_file_on_a_busy_cpu(self):
        proc, ran, gh = self.run_in([sys.executable, DRAFT_PY], BUSY_LOAD, COMPILE_SLOT_HELD="compile-cpu-test-1")
        self.assertFalse(gh, "a nested run called gh")
        self.assertTrue(ran, "a nested run did not run its test file: %s" % proc.stderr.strip())
        self.assert_exit(proc, 0)

    def assert_waits(self, form, cmd, repo=None):
        proc, ran, gh = self.run_in(cmd, BUSY_LOAD, repo=repo)
        self.assertFalse(gh, "%s: the run called gh" % form)
        self.assertNotIn("refused:", proc.stderr, "%s: refused, want the wait as before" % form)
        self.assertFalse(ran, "%s: ran over the CPU limit" % form)
        self.assertEqual(proc.returncode, 1, "%s: exit %s, want the wait's timeout 1: %s" % (form, proc.returncode,
                                                                                          proc.stderr.strip()))
        self.assertEqual(self.last_run(form).get("kind"), "timeout", "%s: not logged as a wait that timed out" % form)

    def test_control_a_run_that_is_no_one_whole_draft_test_file_still_waits(self):
        forms = {"two test files": [sys.executable, "-m", "pytest", DRAFT_PY, DRAFT_PY_2],
                 "one named class of a file the lane did not edit": [sys.executable, UNEDITED_PY, "SomeClass"],
                 "a test file the lane did not edit": [sys.executable, UNEDITED_PY],
                 "no file named": [sys.executable, "-m", "unittest"],
                 "a file the draft run leaves out": [sys.executable, LEFT_OUT_PY]}
        if os.name != "nt":
            forms.update({"a shell file the draft run leaves out": ["bash", LEFT_OUT_SH],
                          "sh -c text": ["sh", "-c", "%s %s" % (shlex.quote(sys.executable), DRAFT_PY)],
                          "red-run": ["red-run", "abc1234", "--", sys.executable, DRAFT_PY],
                          "swift build": ["swift", "build"], "make": ["make", "test"], "xcodebuild": ["xcodebuild", "build"]})
        for form, cmd in forms.items():
            with self.subTest(form=form):
                self.assert_waits(form, cmd)

    def git_in(self, *args):
        done = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false",
                               "-c", "core.hooksPath=" + os.devnull, "-C", self.repo, *args], check=True, capture_output=True,
                              encoding="utf-8", timeout=HANG_S)
        return done.stdout.strip()

    def put(self, path, text):
        full = os.path.join(self.repo, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)

    def red_run(self, path=DRAFT_PY, ops=(), words=(), sha=None, add=None, interpreter=(sys.executable,)):
        """The red run of `path` at `sha` (HEAD by default): `red-run <sha> --add <add> <ops> -- python <path> <words>`."""
        return ["red-run", sha or self.git_in("rev-parse", "HEAD"), "--add", add or path, *ops, "--", *interpreter, path, *words]

    def assert_refused_red_run(self, form, cmd, line):
        proc, ran, gh = self.run_in(cmd, BUSY_LOAD)
        self.assertEqual(proc.returncode, 2, "%s: exit %s, want the refusal's 2: %s" % (form, proc.returncode, proc.stderr.strip()))
        self.assertFalse(ran, "%s: the refused command ran" % form)
        self.assertFalse(gh, "%s: the refusal called gh" % form)
        self.assertIn(line, proc.stderr, "%s: the refusal does not give the trailer line" % form)
        self.assertNotIn("waiting:", proc.stderr, "%s: the queue waited before it refused" % form)
        fields = self.last_run(form)
        self.assertEqual((fields.get("kind"), fields.get("slot")), ("ci", "-"), "%s: not logged as sent to CI: %s" % (form, fields))

    def test_a_red_run_of_one_test_file_is_refused_and_says_ci_pending(self):
        untracked = "lint/test_red_run.py"  # named by a Linux job of checks.yml; the fixture's commit does not hold it
        self.put(untracked, MARK_SRC)
        for form, path, words in (("the whole file", DRAFT_PY, ()), ("one named case", DRAFT_PY, ("SomeClass.test_one",)),
                                  ("an untracked file", untracked, ())):
            with self.subTest(form=form):
                line = "Red-run: ci-pending: " + " ".join((path,) + words)
                self.assert_refused_red_run(form, self.red_run(path, words=words), line)
        with self.subTest(form="a node test that needs no install"):
            self.put(NODE_PLAIN, MARK_SRC)
            self.assert_refused_red_run("a node test", self.red_run(NODE_PLAIN, interpreter=("node", "--test")),
                                        "Red-run: ci-pending: " + NODE_PLAIN)

    def test_a_red_run_at_a_commit_behind_only_on_tests_and_markdown_is_refused(self):
        old = self.git_in("rev-parse", "HEAD")
        self.put(DRAFT_PY_2, MARK_SRC + "# later\n")
        self.put("docs/notes/later.md", "- later: a note\n")
        self.git_in("add", "-A")
        self.git_in("commit", "-q", "-m", "a test and a note")
        self.assert_refused_red_run("tests and Markdown since", self.red_run(sha=old), "Red-run: ci-pending: " + DRAFT_PY)

    def test_control_a_red_run_that_ci_cannot_prove_still_waits(self):
        macos = "lint/test_red_run.py"
        self.put(macos, MARK_SRC + "# darwin\n")
        self.put(NODE_NEEDS_NPM, MARK_SRC)
        for form, cmd in (("a mutant", self.red_run(ops=("--replace", "hooks/lease.py", "a", "b"))),
                          ("a link", self.red_run(ops=("--link", "node_modules"))),
                          ("a --cwd", self.red_run(ops=("--cwd", "."))),
                          ("an unknown commit", self.red_run(sha="abc1234")),
                          ("the file is not added", self.red_run(add=DRAFT_PY_2)),
                          ("a second --add of a product file", self.red_run(ops=("--add", "hooks/lease.py"))),
                          ("a flag after the file", self.red_run(words=("-k", "one"))),
                          ("the guard suite", self.red_run(LEFT_OUT_PY)),
                          ("a macOS subject", self.red_run(macos)),
                          ("a node test that needs the root npm install",
                           self.red_run(NODE_NEEDS_NPM, interpreter=("node", "--test")))):
            with self.subTest(form=form):
                self.assert_waits(form, cmd)

    def test_control_a_red_run_at_a_commit_whose_product_differs_from_head_still_waits(self):
        old = self.git_in("rev-parse", "HEAD")
        self.put("hooks/widget.py", "WIDGET = 1\n")
        self.git_in("add", "-A")
        self.git_in("commit", "-q", "-m", "product")
        self.assert_waits("product since", self.red_run(sha=old))

    def test_control_a_red_run_in_a_checkout_with_no_ci_script_still_waits(self):
        self.repo = lane_checkout(tempfile.mkdtemp(prefix="bare-", dir=self.config), script=False)
        self.assert_waits("no pending-red-runs.py", self.red_run(), repo=self.repo)

    def test_control_a_red_run_on_an_integration_branch_still_waits(self):
        self.switch("-b", "batch-probe")
        self.assert_waits("a batch- branch", self.red_run())

    @unittest.skipIf(os.name == "nt", "a shebang stub does not start by its path on Windows")
    def test_control_a_red_run_under_the_limit_runs(self):
        proc, ran, _ = self.run_in(self.red_run(), QUIET_LOAD)
        self.assertTrue(ran, "the red run did not run: %s" % proc.stderr.strip())
        self.assert_exit(proc, 0)

    def test_control_a_checkout_with_no_draft_workflow_still_waits(self):
        repo = lane_checkout(tempfile.mkdtemp(prefix="bare-", dir=self.config), workflow=False)
        self.assert_waits("no lane-touched-tests.yml", [sys.executable, DRAFT_PY], repo=repo)

    def switch(self, *args):
        subprocess.run(["git", "-C", self.repo, "checkout", "-q", *args], check=True, capture_output=True, timeout=HANG_S)

    def test_an_integration_branch_still_waits(self):
        self.switch("-b", "batch-probe")  # lane-touched-tests.yml selects no tests for a `batch-` head branch
        self.assert_waits("a batch- branch", [sys.executable, DRAFT_PY])

    def test_a_detached_head_is_refused_like_a_branch(self):
        self.switch("--detach")  # lanes work detached and push HEAD:<branch>, so the draft run takes their files too
        proc, ran, _ = self.run_in([sys.executable, DRAFT_PY], BUSY_LOAD)
        self.assertEqual(proc.returncode, 2, "exit %s, want the refusal's 2: %s" % (proc.returncode, proc.stderr.strip()))
        self.assertIn("refused:", proc.stderr, "a detached HEAD was not refused")
        self.assertFalse(ran, "the refused command ran")

    @unittest.skipIf(os.name == "nt", "a shebang stub is not found as git on Windows")
    def test_under_the_limit_makes_no_git_call(self):
        def reads(per_cpu):
            proc, _, _ = self.run_in([sys.executable, DRAFT_PY], per_cpu)
            if not os.path.exists(self.git_marker):
                return proc, []
            with open(self.git_marker, encoding="utf-8") as handle:
                return proc, handle.read().splitlines()

        proc, busy = reads(BUSY_LOAD)
        self.assertTrue(busy, "scope: the stub saw no checkout read on the busy CPU: %s" % proc.stderr.strip())
        proc, quiet = reads(QUIET_LOAD)
        self.assert_exit(proc, 0)
        self.assertEqual(quiet, [], "a run under the limit read the checkout with git")

    def test_waits_counts_a_refused_run_apart_from_the_waits(self):
        def waits():
            done = subprocess.run([sys.executable, QUEUE_CMD, "waits"], env=clean_env(self.config), stdin=subprocess.DEVNULL,
                                  capture_output=True, encoding="utf-8", errors="replace", timeout=HANG_S)
            return done.stdout.splitlines()

        proc, ran, _ = self.run_in([sys.executable, DRAFT_PY], QUIET_LOAD)
        self.assertTrue(ran, "scope: the quiet run did not run: %s" % proc.stderr.strip())
        before = waits()
        self.run_in([sys.executable, DRAFT_PY], BUSY_LOAD)
        kind = self.last_run("the busy run").get("kind")
        self.assertNotIn(kind, GRANT_KINDS, "kind=%s: a run refused to CI has no kind of its own" % kind)
        after = waits()
        counts = ("runs:", "runs that waited:")
        self.assertEqual([line for line in after if line.startswith(counts)], [line for line in before if line.startswith(counts)],
                         "the refused run is counted among the runs or the waits: %s" % after)
        other = ("median wait:", "longest wait:", "work ", "prog ") + counts
        new = [line for line in after if line not in before and not line.startswith(other)]
        self.assertTrue(len(new) == 1 and re.search(r"\b1\b", new[0]), "waits has no line that counts the 1 refused run: %s" % after)


class BusySendsToGithubTest(CompileCpuCase):
    """On a busy machine every test run that GitHub can do is refused to it, with no wait (owner, 00:41 CST Dec 31 2026, ruling
    own-busy-load-sends-work-to-github): one named case as the whole file, on a machine with no slot too, and a suite the draft run
    reaches. The load and the platform are stand-ins, so each case runs on every OS."""

    def setUp(self):
        super().setUp()
        self.repo = lane_checkout(self.config)

    def assert_sent(self, form, cmd, **extra):
        marker = os.path.join(self.config, "ran")
        with contextlib.suppress(FileNotFoundError):
            os.remove(marker)
        proc = self.run_queue([], cmd, cwd=self.repo, COMPILE_QUEUE_LOAD_PER_CPU=BUSY_LOAD, COMPILE_QUEUE_PLATFORM="darwin",
                              COMPILE_QUEUE_WAIT_S="0.5", COMPILE_QUEUE_CPUS="4", COMPILE_SLOTS="3", STUB_MARKER=marker, **extra)
        self.assertEqual(proc.returncode, 2, "%s: exit %s, want the refusal's 2: %s" % (form, proc.returncode, proc.stderr.strip()))
        self.assertFalse(os.path.exists(marker), "%s: the refused command ran" % form)
        self.assertIn("draft run", proc.stderr, "%s: the refusal does not point at the run on GitHub" % form)
        self.assertEqual(self.last_run(form).get("kind"), "ci", "%s: not logged as sent to CI" % form)

    def test_a_named_case_of_a_draft_test_file_goes_to_github(self):
        for form, cmd in (("a class", [sys.executable, DRAFT_PY, "SomeClass"]),
                          ("a method, verbose", [sys.executable, DRAFT_PY, "-v", "SomeClass.test_one"]),
                          ("-k", [sys.executable, DRAFT_PY, "-k", "one"]),
                          ("quiet", [sys.executable, DRAFT_PY, "-q", "-f", "-b"]),
                          ("an interpreter flag", [sys.executable, "-u", DRAFT_PY]),
                          ("a flag before -m", [sys.executable, "-u", "-m", "unittest", DRAFT_PY]),
                          ("unittest on the module", [sys.executable, "-m", "unittest", "hooks.test_lease.SomeClass"]),
                          ("pytest on one case", [sys.executable, "-m", "pytest", DRAFT_PY + "::SomeClass"])):
            with self.subTest(form=form):
                self.assert_sent(form, cmd)

    def test_a_machine_with_no_slot_sends_it_too(self):
        self.assert_sent("cloud", [sys.executable, DRAFT_PY], CLAUDE_CODE_REMOTE="true")

    def test_a_suite_the_draft_run_reaches_through_a_product_file_goes_to_github(self):
        suite = "merge/test_merge_split_loader.py"  # in REACHED_SUITES of touched-tests.py, over merge/merge_*.py
        for path, text in ((suite, MARK_SRC), ("merge/merge_probe.py", "PROBE = 1\n")):
            os.makedirs(os.path.dirname(os.path.join(self.repo, path)), exist_ok=True)
            with open(os.path.join(self.repo, path), "w", encoding="utf-8", newline="\n") as handle:
                handle.write(text)
        git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false",
               "-c", "core.hooksPath=" + os.devnull, "-C", self.repo]
        for args in (["add", suite], ["commit", "-q", "-m", "suite"], ["update-ref", "refs/remotes/origin/main", "HEAD"],
                     ["add", "-A"], ["commit", "-q", "-m", "product"]):
            subprocess.run(git + args, check=True, capture_output=True, timeout=HANG_S)
        self.assert_sent("reached", [sys.executable, suite])


    def test_memory_that_holds_sends_it_on_a_quiet_cpu_and_a_booted_simulator_is_exempt(self):
        cmd = [sys.executable, DRAFT_PY]
        env = dict(COMPILE_QUEUE_LOAD_PER_CPU=QUIET_LOAD, COMPILE_QUEUE_PLATFORM="darwin", COMPILE_QUEUE_WAIT_S="0.5",
                   COMPILE_QUEUE_CPUS="4", COMPILE_SLOTS="3", COMPILE_QUEUE_MEMORY_CRITICAL="1",
                   STUB_MARKER=os.path.join(self.config, "ran"))
        proc = self.run_queue([], cmd, cwd=self.repo, **env)
        self.assertIn("refused: memory pressure is critical", proc.stderr, proc.stderr.strip())
        proc = self.run_queue([], cmd, cwd=self.repo, COMPILE_QUEUE_SIM_BOOTED="1", **env)
        self.assertNotIn("refused:", proc.stderr, "a run on a simulator its own sim-test booted is not held by memory")

    def test_control_the_fuzz_suite_reached_but_not_edited_waits(self):
        suite = "hooks/test_checks_never_raise.py"  # its draft leg runs only the changed modules, so GitHub does not run it whole
        for path, text in ((suite, MARK_SRC), ("hooks/guard.py", "PROBE = 1\n")):
            os.makedirs(os.path.dirname(os.path.join(self.repo, path)), exist_ok=True)
            with open(os.path.join(self.repo, path), "w", encoding="utf-8", newline="\n") as handle:
                handle.write(text)
        git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false",
               "-c", "core.hooksPath=" + os.devnull, "-C", self.repo]
        for args in (["add", suite], ["commit", "-q", "-m", "suite"], ["update-ref", "refs/remotes/origin/main", "HEAD"],
                     ["add", "-A"], ["commit", "-q", "-m", "product"]):
            subprocess.run(git + args, check=True, capture_output=True, timeout=HANG_S)
        proc = self.run_queue([], [sys.executable, suite], cwd=self.repo, COMPILE_QUEUE_LOAD_PER_CPU=BUSY_LOAD,
                              COMPILE_QUEUE_PLATFORM="darwin", COMPILE_QUEUE_WAIT_S="0.5", COMPILE_QUEUE_CPUS="4",
                              COMPILE_SLOTS="3", STUB_MARKER=os.path.join(self.config, "ran"))
        self.assertNotIn("refused:", proc.stderr, "refused, though GitHub does not run the whole file")


class BusyReadingTest(unittest.TestCase):
    def test_a_busy_windows_machine_reads_its_run_queue(self):
        """Windows has no load average, so the send-to-GitHub read is the run queue per CPU, as the wait's is."""
        import guard_load_brake as brake
        with unittest.mock.patch.object(brake, "_is_windows", lambda *a: True), \
                unittest.mock.patch.object(brake, "read_memory_hold", lambda: ""), \
                unittest.mock.patch.object(brake, "cpu_platform", lambda *a: "win32"), \
                unittest.mock.patch.object(brake, "read_load_per_cpu", lambda: None), \
                unittest.mock.patch.object(brake, "read_run_queue_per_cpu", lambda *a, **k: 99.0):
            self.assertIn("load brake's limit", brake.busy_reading("lane-lint"))


class BusyReadingMemoryTest(unittest.TestCase):
    def test_memory_that_holds_sends_the_lane_lint_on_a_quiet_cpu(self):
        import guard_load_brake as brake
        with unittest.mock.patch.object(brake, "read_memory_hold", lambda: True), \
                unittest.mock.patch.object(brake, "_cpu_reader", lambda platform: lambda: 0.1):
            self.assertIn("memory pressure is critical", brake.busy_reading("lane-lint"))


class CloudCpuWaitTest(CompileCpuCase):
    """A queued run in a cloud session waits for the CPU by the row load-per-cpu-cloud and takes no slot (owner, 00:09 CST Dec 23
    2026; decision machine-load-brake). The mechanism cases inject a row of 3.0; the shipped cases read hooks/limits.json as it is,
    at the owner's 4.0 (15:50 CST Dec 23 2026, "C then"). The two env stand-ins are emptied, so the run takes the brake's own
    reading and platform."""

    def cloud_run(self, loads, cloud_row=True):
        """-> (the process, whether the command ran), for a cloud run that reads `loads` in order. `cloud_row`: True injects the
        3.0 row, False leaves no cloud row, "shipped" keeps the file's own."""
        with open(os.path.join(HERE, "limits.json"), encoding="utf-8") as handle:
            rows = json.load(handle)["rows"]
        if cloud_row != "shipped":
            rows = [row for row in rows if row.get("platform") != "cloud"]
        if cloud_row is True:
            darwin = next(row for row in rows if row["id"] == "load-per-cpu-darwin")
            rows.append(dict(darwin, id="load-per-cpu-cloud", platform="cloud", value=3.0))
        limits_file = os.path.join(self.config, "limits.json")
        with open(limits_file, "w", encoding="utf-8") as handle:
            json.dump({"rows": rows}, handle)
        marker = os.path.join(self.config, "ran")
        env = clean_env(self.config, CLAUDE_CODE_REMOTE="true", COMPILE_QUEUE_LOAD_PER_CPU="", COMPILE_QUEUE_PLATFORM="",
                        COMPILE_QUEUE_WAIT_S="30", CPU_TEST_LIMITS=limits_file, CPU_TEST_LOADS=json.dumps(loads))
        proc = subprocess.run([sys.executable, "-c", CLOUD_LAUNCHER, "run", "--", sys.executable, "-c",
                               "import sys; open(sys.argv[1], 'w').close()", marker], env=env, stdin=subprocess.DEVNULL,
                              capture_output=True, encoding="utf-8", errors="replace", timeout=HANG_S)
        return proc, os.path.exists(marker)

    def assert_ran_at_once(self, proc, ran):
        self.assert_exit(proc, 0)
        self.assertTrue(ran, "the command did not run: %s" % proc.stderr.strip())
        self.assertNotIn("waiting:", proc.stderr, "the cloud run waited for the CPU")

    def test_a_cloud_run_waits_over_the_cloud_row_and_takes_no_slot(self):
        proc, ran = self.cloud_run([14.0, 2.0])  # 3.5 per CPU, then 0.5
        self.assertIn("waiting:", proc.stderr, "the cloud run did not wait at 3.5 per CPU over the cloud row of 3.0")
        self.assertIn("open pull request", proc.stderr, "the cloud waiting line's push offer names no open pull request")
        self.assertNotIn("brake turbo", proc.stderr, "the cloud waiting line offers brake turbo")
        self.assert_exit(proc, 0)
        self.assertTrue(ran, "the command did not run after the load fell: %s" % proc.stderr.strip())
        fields = self.last_run("cloud wait")
        self.assertEqual((fields.get("kind"), fields.get("slot")), ("skip", "-"), "a cloud run took a slot: %s" % fields)

    def test_a_cloud_run_waits_at_the_shipped_cloud_row(self):
        proc, ran = self.cloud_run([16.0, 2.0], cloud_row="shipped")  # 4.0 per CPU, then 0.5
        self.assertIn("waiting:", proc.stderr, "the cloud run did not wait at 4.0 per CPU, the shipped cloud row")
        self.assert_exit(proc, 0)
        self.assertTrue(ran, "the command did not run after the load fell: %s" % proc.stderr.strip())

    def test_control_a_cloud_run_under_the_shipped_cloud_row_runs_at_once(self):
        self.assert_ran_at_once(*self.cloud_run([15.6], cloud_row="shipped"))  # 3.9 per CPU

    def test_control_a_cloud_run_with_no_cloud_row_never_waits(self):
        self.assert_ran_at_once(*self.cloud_run([14.0, 2.0], cloud_row=False))

    def test_control_a_cloud_run_with_an_unreadable_load_never_waits(self):
        self.assert_ran_at_once(*self.cloud_run([None]))


# The wait's stand-ins for one session and one clock. SYNTH is LOCAL_TIME_NOW: the owner's grant's `at`, the lift's `now` and the
# guard.log row stamps all read it, so no case reads the real date.
SESSION = "lift-test-session-1"  # CLAUDE_CODE_SESSION_ID, the session id the wait and the owner's grant share
SYNTH = "2026-12-07T18:00:00+00:00"  # LOCAL_TIME_NOW
SYNTH_AT = datetime.datetime.fromisoformat(SYNTH)
# The payload `source` values that are not the owner's: their words grant nothing on the first-word route (owner-override: a
# scheduled or agent text grants nothing). The owner's typed words carry OWNER_SOURCE, the value the plain asks read as the owner.
NON_OWNER_SOURCES = ("agent", "loop_wakeup", "schedule_wakeup", "poll_event", "sdk")
OWNER_SOURCE = "user"
READ_SPAN_S = 0.8  # the fake time of one Windows read: 5 samples, 4 gaps of 0.2 s
Run = collections.namedtuple("Run", "returned said sleeps reads end windows timed_out said_at why")  # one wait: returned at all, the lines said, the sleeps, the reads, the end, the Windows reads asked for (samples, gap_s, platform), whether CpuWaitTimeout ended it, the fake second each line was said, the words of that timeout
WIN32 = "win32"  # the platform whose CPU reading is the runnable threads per CPU (hooks/guard_load_brake.py read_run_queue_per_cpu)
WIN_BUSY_LIMIT = 4.0  # a fixture Busy row for win32 in load per CPU: the owner's 4.0 (hooks/limits.json load-per-cpu-win32)


class Parked(BaseException):
    """The fake sleep's stop after its cap of polls. The wait is still waiting, so a case reads that as a wait that did not return."""


class FrozenDatetime(datetime.datetime):
    """guard.log's clock for a case: now() is SYNTH, so a row the wait writes and an owner's grant at SYNTH agree."""

    @classmethod
    def now(cls, tz=None):
        return SYNTH_AT if tz is None else SYNTH_AT.astimezone(tz)


class CpuWaitHarness(unittest.TestCase):
    """The wait that the lane lint, the ready checks and the compile queue share: hooks/guard_load_brake.py wait_for_cpu, judged per
    caller by the one table (decision machine-load-brake). Fakes stand in for the load reading, the sleep and the clock. The fake
    clock moves only when the fake sleep is called, so no case waits on this host's load or on real time. Each case has its own
    config folder and session, and no case reads the real ~/.claude."""

    def setUp(self):
        import guard_core
        import override
        self.config = tempfile.mkdtemp(prefix="config-", dir=RUN_FOLDER)
        env = clean_env(self.config, CLAUDE_CODE_SESSION_ID=SESSION, LOCAL_TIME_NOW=SYNTH)
        env.pop("CLAUDE_CODE_REMOTE_SESSION_ID", None)
        patches = [mock.patch.dict(os.environ, env, clear=True),
                   mock.patch.object(guard_core, "datetime", FrozenDatetime),
                   mock.patch.object(guard_core, "_log_session", None, create=True),
                   mock.patch.object(guard_core, "_override_who", ("", None)),
                   mock.patch.object(override, "_claimed_here", set())]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)

    def wait_run(self, load_at, platform="darwin", caller="lint", after=None, cap=None, pid=None, ppid=None, win_row=WIN_BUSY_LIMIT,
                 host=None, poll=None, limit_s=None, via_queue=False, stand_in=None, memory=None, swap=None,
                 compressed=None):
        """Runs wait_for_cpu as `caller` with no lift argument, so the wait's own lift is what a case tests. `load_at(s)` is the
        5-minute load per CPU at fake second s, or, on platform "win32", the runnable threads per CPU at fake second s. `after(n)` runs
        inside the fake sleep after its n-th poll, so a case can type a grant while the wait waits. `cap` parks the wait: the fake
        sleep raises Parked after that many polls. `pid` and `ppid` stand in for this process's ids, so a case can play a spender,
        its child and an unrelated process. A win32 run calls wait_for_cpu as the callers do: no reader, platform win32 passed in.
        Its default reader is read_run_queue_per_cpu, replaced by a fake that returns the load at the fake second and moves the clock
        READ_SPAN_S; each read asked for is recorded as (samples, gap_s, platform). `host` is the
        value patched into sys.platform (win32 on a win32 run), so a case runs on any host. `poll` and `limit_s` go to the wait.
        `memory(s)` is the brake's critical-pressure reading at fake second s (False when left out, so no case reads this Mac's).
        `swap()` is the brake's swap-used read in GB (None, unread, when left out).
        `compressed(s)` is the compressor's share of physical memory in percent at fake second s (None, unread, when left out);
        "host" leaves the brake's own reader in place, for a case that fakes the OS under it.
        `via_queue` runs the compile queue's own wait (hooks/compile_queue.py wait_for_cpu) with `limit_s` as its wait_s, and
        `stand_in` sets the queue's COMPILE_QUEUE_LOAD_PER_CPU. The limits give win32 the Busy row `win_row` (None: no win32 row).
        -> Run."""
        import guard_load_brake
        import limits
        clock, said, said_at, sleeps, reads, windows = [0.0], [], [], [], [], []

        def read():
            reads.append(clock[0])
            return load_at(clock[0])

        def window_read(samples=None, gap_s=None, platform=None, **more):
            # The reader's own cost: its samples span (samples - 1) gaps of fake time, so the clock moves as a real read would.
            windows.append((samples, gap_s, platform))
            reads.append(clock[0])
            value = load_at(clock[0])
            clock[0] += READ_SPAN_S
            return value

        def sleep(seconds):
            sleeps.append(seconds)
            clock[0] += seconds
            if after is not None:
                after(len(sleeps))
            if cap is not None and len(sleeps) >= cap:
                raise Parked(len(sleeps))

        def say(text):
            said.append(text)
            said_at.append(clock[0])

        real_row = limits.platform_limit

        def win_rows(base, platform_name, path=None):
            if platform_name == WIN32 and base == guard_load_brake.CPU_LIMIT_BASE:
                return win_row
            return real_row(base, platform_name, path)

        def read_critical():
            return False if memory is None else memory(clock[0])

        patches = [mock.patch.object(time, "monotonic", lambda: clock[0]), mock.patch.object(time, "time", lambda: clock[0]),
                   mock.patch.object(guard_load_brake, "_read_memory_critical", read_critical),
                   mock.patch.object(guard_load_brake, "_read_swap_used_gb", swap or (lambda: None), create=True)]
        if compressed != "host":
            patches.append(mock.patch.object(guard_load_brake, "_read_compressed_share",
                                             lambda: None if compressed is None else compressed(clock[0]), create=True))
        if pid is not None:
            patches += [mock.patch.object(os, "getpid", lambda: pid), mock.patch.object(os, "getppid", lambda: ppid)]
        if platform == WIN32:
            patches += [mock.patch.object(limits, "platform_limit", win_rows),
                        mock.patch.object(guard_load_brake, "read_run_queue_per_cpu", window_read, create=True)]
        if host is not None or platform == WIN32:
            patches.append(mock.patch.object(sys, "platform", host or WIN32))
        if via_queue:
            patches.append(mock.patch.object(guard_load_brake, "read_load_per_cpu", lambda: 0.0))
        kwargs = {"say": say, "sleep": sleep}
        if poll is not None:
            kwargs["poll"] = poll
        if limit_s is not None and not via_queue:
            kwargs["limit_s"] = limit_s
        returned, timed_out, why = True, False, ""
        with contextlib.ExitStack() as stack:
            for patch in patches:
                stack.enter_context(patch)
            try:
                if via_queue:
                    queue = load_queue_module()
                    real_wait = guard_load_brake.wait_for_cpu

                    def pinned(*args, **more):  # the brake's wait as the queue calls it, with this case's say and sleep
                        return real_wait(*args, **dict(more, **kwargs))
                    stack.enter_context(mock.patch.object(guard_load_brake, "wait_for_cpu", pinned))
                    stack.enter_context(mock.patch.dict(os.environ))
                    os.environ.pop("COMPILE_QUEUE_LOAD_PER_CPU", None)
                    os.environ.pop("COMPILE_QUEUE_MEMORY_CRITICAL", None)  # the patched reader above is the queue's too
                    os.environ["COMPILE_QUEUE_PLATFORM"] = platform
                    if stand_in is not None:
                        os.environ["COMPILE_QUEUE_LOAD_PER_CPU"] = stand_in
                    try:
                        queue.wait_for_cpu(limit_s)
                    except queue.Timeout as late:
                        returned, timed_out, why = False, True, late.text
                elif platform == WIN32:
                    guard_load_brake.wait_for_cpu(caller, platform=platform, **kwargs)
                else:
                    guard_load_brake.wait_for_cpu(caller, read=read, platform=platform, **kwargs)
            except Parked:
                returned = False
            except guard_load_brake.CpuWaitTimeout as late:
                returned, timed_out, why = False, True, str(late)
        return Run(returned, said, sleeps, reads, clock[0], windows, timed_out, said_at, why)

    def config_files(self):
        """Every file under this case's config folder, as a path relative to it."""
        return {os.path.relpath(os.path.join(folder, name), self.config) for folder, _, names in os.walk(self.config) for name in names}

    def wait(self, load_at, platform="darwin", caller="lint"):
        """Runs wait_for_cpu as `caller`, with the 5-minute load per CPU that `load_at(s)` reads at fake second s. -> (the lines
        said, the seconds slept, the fake second the wait returned at)."""
        run = self.wait_run(load_at, platform=platform, caller=caller)
        return run.said, run.sleeps, run.end


class SharedCpuWaitTest(CpuWaitHarness):
    """The wait's own cases (decision machine-load-brake): the return at once, the one wait, the say cadence and a platform with
    no row. The harness above holds the stand-ins."""

    def test_returns_at_once_when_the_cpu_is_under_the_limit(self):
        said, slept, _ = self.wait(lambda s: 0.5)
        self.assertEqual(slept, [], "the wait slept at 0.5 per CPU, under the darwin row's 4.0: it must return at once")
        self.assertEqual(said, [], "the wait said a line at 0.5 per CPU, under the limit: %s" % said)

    def test_waits_while_over_and_returns_once_the_load_falls(self):
        said, slept, end = self.wait(lambda s: 4.1 if s < 60 else 3.9)
        self.assertTrue(slept, "the wait did not sleep at 4.1 per CPU, over the darwin row's 4.0, so the return below proves nothing")
        self.assertGreaterEqual(end, 60, "the wait returned at fake second %s, before the load fell at 60 s" % end)
        self.assertLessEqual(end, 120, "the wait returned at fake second %s, two polls or more after the load fell at 60 s" % end)
        self.assertEqual(len(said), 1, "the wait said %d lines when it began to wait, want one: %s" % (len(said), said))

    def test_says_one_line_when_it_starts_and_one_per_five_minutes(self):
        said, slept, _ = self.wait(lambda s: 4.1 if s < 90 else 3.9)
        self.assertTrue(slept, "scope: the wait did not sleep at 4.1 per CPU over 90 s")
        self.assertEqual(len(said), 1, "the wait said %d lines over 90 s of waiting, want the start line only: %s" % (len(said), said))
        said, slept, _ = self.wait(lambda s: 4.1 if s < 320 else 3.9)
        self.assertTrue(slept, "scope: the wait did not sleep at 4.1 per CPU over 320 s")
        self.assertEqual(len(said), 2, "the wait said %d lines over 320 s of waiting, want the start line and the 5-minute line: %s"
                         % (len(said), said))
        self.assertIn("so far", said[1], "the 5-minute line does not say how long the wait is so far: %s" % said[1])
        self.assertRegex(said[1].split("so far")[0], r"\blint\b", "the 5-minute line does not name its caller, lint: %s" % said[1])

    def test_a_platform_with_no_row_never_waits(self):
        said, slept, _ = self.wait(lambda s: 9.0, platform="linux")
        self.assertEqual(slept, [], "the wait slept on linux at 9.0 per CPU: linux has no CPU row, so it judges no CPU")
        self.assertEqual(said, [], "the wait said a line on linux at 9.0 per CPU: %s" % said)

    def test_control_the_same_load_on_darwin_waits(self):
        said, slept, _ = self.wait(lambda s: 9.0 if s < 60 else 3.9, platform="darwin")
        self.assertTrue(slept, "the control did not wait on darwin at 9.0 per CPU, so the linux case above proves nothing")

    def wait_cost(self, load_at, **kwargs):
        """One win32 wait, with a watch on the child processes it starts and the files it makes. -> (the Run, the commands started,
        the relative paths of the files made)."""
        before = self.config_files()
        started = []
        real_popen = subprocess.Popen

        def counting_popen(*args, **more):
            started.append(args[0] if args else more.get("args"))
            return real_popen(*args, **more)

        with mock.patch.object(subprocess, "Popen", counting_popen):
            run = self.wait_run(load_at, platform=WIN32, **kwargs)
        return run, started, self.config_files() - before

    def test_win32_a_load_per_cpu_over_the_limit_holds_the_wait_with_its_waiting_line(self):
        """On Windows the wait reads the load per CPU of the CPU and holds while it is at or over the win32 Busy row (decision
        machine-load-brake). The wait says the existing waiting line."""
        run = self.wait_run(lambda s: 4.5, platform=WIN32, cap=3)
        self.assertTrue(run.sleeps, "the wait did not hold at a Windows load per CPU of 4.5, over the fixture Busy row %s: it returned "
                        "at once, so the wait does not read the Windows CPU" % WIN_BUSY_LIMIT)
        self.assertEqual(len(run.said), 1, "the wait said %d lines at its start, want the one waiting line: %s" % (len(run.said), run.said))
        self.assertTrue(run.said[0].startswith("waiting:"), "the wait's first line is not the existing waiting line: %s" % run.said[0])

    def test_win32_a_load_per_cpu_at_the_limit_holds_the_wait(self):
        """The Busy row holds at or over, as on darwin: a share equal to the row is over."""
        run = self.wait_run(lambda s: WIN_BUSY_LIMIT, platform=WIN32, cap=3)
        self.assertTrue(run.sleeps, "the wait did not hold at a Windows load per CPU equal to the fixture Busy row %s: at or over must hold"
                        % WIN_BUSY_LIMIT)

    def test_win32_the_wait_returns_once_the_load_per_cpu_falls_under_the_limit(self):
        said, slept, end = self.wait(lambda s: 4.5 if s < 60 else 0.5, platform=WIN32)
        self.assertTrue(slept, "the wait did not hold at a Windows load per CPU of 4.5 before the fall at 60 s, so no release is shown")
        self.assertGreaterEqual(end, 60, "the wait returned at fake second %s, before the load per CPU fell at 60 s" % end)
        self.assertLessEqual(end, 120, "the wait returned at fake second %s, two polls or more after the fall at 60 s" % end)

    def test_win32_control_a_load_per_cpu_under_the_limit_returns_at_once(self):
        said, slept, _ = self.wait(lambda s: 2.0, platform=WIN32)
        self.assertEqual(slept, [], "the wait slept at a Windows load per CPU of 2.0, under the fixture Busy row %s" % WIN_BUSY_LIMIT)
        self.assertEqual(said, [], "the wait said a line at a Windows load per CPU of 2.0: %s" % said)

    def test_win32_the_default_reader_is_asked_for_five_samples_200_ms_apart(self):
        """The wait reads the runnable threads per CPU as the mean of 5 samples 200 ms apart, and hands the reader the platform
        win32, because read_run_queue_per_cpu gives no reading off Windows unless it is handed one."""
        run = self.wait_run(lambda s: 2.0, platform=WIN32)
        self.assertTrue(run.windows, "the wait read no Windows run queue: the default reader was never asked")
        self.assertEqual(run.windows[0], (5, 0.2, WIN32), "the wait asked for (samples, gap_s, platform) %r, want (5, 0.2, 'win32')"
                         % (run.windows[0],))

    def test_win32_control_no_busy_row_reads_no_load_and_never_waits(self):
        """With no win32 row the brake judges no CPU, so the wait reads nothing: a read would cost a window of sleep on every Windows
        lint and ready check."""
        run = self.wait_run(lambda s: 9.0, platform=WIN32, win_row=None)
        self.assertEqual(run.windows, [], "the wait read a Windows load per CPU with no win32 row: %s" % (run.windows,))
        self.assertEqual(run.sleeps, [], "the wait slept with no win32 row: %s" % (run.sleeps,))
        self.assertEqual(run.said, [], "the wait said a line with no win32 row: %s" % (run.said,))

    def test_win32_control_a_wait_under_the_limit_starts_no_child_and_makes_no_file(self):
        """The wait takes nothing (owner ruled no per-machine pass lock, #4130): under the Busy row it starts no process and makes no file."""
        _, started, made = self.wait_cost(lambda s: 2.0)
        self.assertEqual(started, [], "the wait under the Busy row started %d child process(es): %r" % (len(started), started[:3]))
        self.assertEqual(made, set(), "the wait under the Busy row made %d file(s): %s" % (len(made), sorted(made)[:3]))

    def test_win32_a_wait_over_the_limit_starts_no_child_and_writes_only_the_guard_log_row(self):
        """Over the Busy row the wait starts no process and makes one file: the guard.log row each waiting line lands in."""
        run, started, made = self.wait_cost(lambda s: 4.5, cap=3)
        self.assertTrue(run.said, "the wait said no line at a Windows load per CPU of 4.5, so no row is shown: the wait did not hold")
        self.assertEqual(started, [], "the wait over the Busy row started %d child process(es): %r" % (len(started), started[:3]))
        self.assertEqual(made, {"guard.log"}, "the wait over the Busy row made %s, want only the guard.log row" % (sorted(made)[:3],))

    def test_win32_the_load_is_read_through_the_platform_on_a_host_that_is_not_windows(self):
        """The wait is handed platform win32 on a Linux host: the reader gives the Windows reading, so the wait holds at a load per CPU
        over the row. read_run_queue_per_cpu gives no reading off Windows unless it is handed the platform."""
        run = self.wait_run(lambda s: 4.5, platform=WIN32, host="linux", cap=3)
        self.assertTrue(run.windows, "the wait read no load per CPU on a linux host with platform win32: the reader was never asked")
        self.assertEqual(run.windows[0][2], WIN32, "the reader was asked with platform %r on a linux host, want 'win32'"
                         % (run.windows[0][2],))
        self.assertTrue(run.sleeps, "the wait did not hold at a load per CPU of 4.5 on a linux host with platform win32, over the row %s"
                        % WIN_BUSY_LIMIT)

    def test_win32_a_limit_raises_no_later_than_one_poll_past_the_limit(self):
        """The limit counts from the call, and each window read is fake time that moves the clock. With limit_s 3 and a 0.5 s poll the
        wait raises by 3.5 s at the latest (the limit and one poll). A 1.0 s window fits that bound: the first read ends at 1 s, and
        the in-loop guard refuses the read that would end at 4 s, so the wait raises at 3 s. A 5 s window's first read, which the
        wait starts before any guard, ends at 5 s, past 3.5 s."""
        run = self.wait_run(lambda s: 4.5, platform=WIN32, poll=0.5, limit_s=3)
        self.assertTrue(run.timed_out, "the wait with limit_s 3 did not raise CpuWaitTimeout at a load per CPU of 4.5 over the row %s"
                        % WIN_BUSY_LIMIT)
        bound = 3 + 0.5
        self.assertLessEqual(run.end, bound, "the wait raised CpuWaitTimeout at fake second %s, want no later than %s (limit_s 3 "
                             "plus one poll of 0.5 s): a window read ran past that bound" % (run.end, bound))


class MemoryWaitTest(CpuWaitHarness):
    """The one wait also holds while macOS reports critical memory pressure (owner, 16:46 CST Dec 24 2026, "approved"; decision
    machine-load-brake). `memory` is that reading at each fake second, and the CPU is quiet unless a case says otherwise."""

    def test_the_wait_holds_at_critical_pressure_with_an_idle_cpu_and_ends_when_it_clears(self):
        import guard_load_brake
        run = self.wait_run(lambda s: 0.5, memory=lambda s: s < 60)
        self.assertTrue(run.sleeps, "the wait returned at once at critical memory pressure and 0.5 per CPU: it must hold")
        self.assertGreaterEqual(run.end, 60, "the wait returned at fake second %s, while the pressure was still critical" % run.end)
        self.assertLessEqual(run.end, 120, "the wait returned at fake second %s, two polls or more after the pressure cleared" % run.end)
        self.assertEqual(len(run.said), 1, "the wait said %d lines at its start, want one: %s" % (len(run.said), run.said))
        line = run.said[0]
        self.assertTrue(line.startswith("waiting: memory pressure is critical"), "the line does not say why it waits: %s" % line)
        self.assertIn("End a server, browser or simulator you started", line, "the line does not say what may free memory: %s" % line)
        self.assertIn(guard_load_brake.CPU_PUSH_OFFER, line, "the line offers no push to CI: %s" % line)
        self.assertIn("override load-brake", line, "the line names no override: %s" % line)
        self.assertNotIn(guard_load_brake.CPU_TURBO_OFFER, line, "the line offers turbo, which never moves memory: %s" % line)

    def test_the_cpu_falls_while_pressure_stays_critical_and_the_wait_goes_on(self):
        run = self.wait_run(lambda s: 9.0 if s < 60 else 0.5, memory=lambda s: s < 300)
        self.assertGreaterEqual(run.end, 300, "the wait returned at fake second %s: the CPU fell at 60 s, the pressure stayed "
                                "critical to 300 s" % run.end)

    def test_control_an_unread_pressure_never_waits(self):
        run = self.wait_run(lambda s: 0.5, memory=lambda s: None)
        self.assertEqual((run.sleeps, run.said), ([], []), "the wait held on an unread pressure reading")

    def test_a_capped_wait_ends_at_critical_pressure_with_an_idle_cpu_and_names_the_memory(self):
        run = self.wait_run(lambda s: 0.5, memory=lambda s: True, limit_s=120, cap=40)
        self.assertTrue(run.timed_out, "the wait with a 120 s cap did not end with a timeout at critical pressure: returned %s at "
                        "fake second %s" % (run.returned, run.end))
        self.assertIn("memory pressure", run.why, "the timeout does not name the memory: %s" % run.why)
        self.assertNotIn("CPU is over", run.why, "the timeout blames an idle CPU: %s" % run.why)

    def test_a_held_wait_reads_the_pressure_once_per_poll_starts_no_child_and_writes_only_guard_log(self):
        reads, started, before = [], [], self.config_files()
        real_popen = subprocess.Popen

        def counting_popen(*args, **more):
            started.append(args[0] if args else more.get("args"))
            return real_popen(*args, **more)

        def memory(second):
            reads.append(second)
            return True

        with mock.patch.object(subprocess, "Popen", counting_popen):
            run = self.wait_run(lambda s: 0.5, memory=memory, cap=5)
        self.assertEqual(len(run.sleeps), 5, "scope: the wait did not hold through 5 polls, so no cost is judged")
        # The fake sleep parks the wait after its 5th poll, so the reads are the first one and one after each of 4 polls.
        self.assertEqual(len(reads), 5, "%d pressure reads for 5 polls, want one before each: %s" % (len(reads), reads))
        self.assertEqual(started, [], "the held wait started a child: %s" % started)
        made = sorted(os.path.basename(path) for path in self.config_files() - before)
        self.assertEqual(made, ["guard.log"], "the held wait wrote %s, want only guard.log" % made)


    def guard_log(self):
        """The guard.log lines under this case's config folder."""
        lines = []
        for path in self.config_files():
            if os.path.basename(path) == "guard.log":
                with open(os.path.join(self.config, path), encoding="utf-8") as handle:
                    lines += handle.read().splitlines()
        return lines

    def test_a_memory_wait_row_names_the_swap_used_and_reads_it_only_when_a_row_is_written(self):
        reads = []

        def swap():
            reads.append(1)
            return 10.6

        run = self.wait_run(lambda s: 0.5, memory=lambda s: True, swap=swap, cap=15)
        self.assertEqual(len(run.said), 2, "scope: want the start row and the 5-minute row over %d polls: %s" % (len(run.sleeps), run.said))
        rows = self.guard_log()
        self.assertEqual(len(rows), 2, "guard.log holds %d rows for 2 said lines: swap adds no row" % len(rows))
        for row in rows:
            self.assertIn("swap 10.6 GB used", row, "the memory wait's row does not name the swap used: %s" % row)
        self.assertEqual(len(reads), 2, "%d swap reads for 2 rows over %d polls: want one per row" % (len(reads), len(run.sleeps)))

    def test_a_failed_swap_read_leaves_the_figure_out_and_never_stops_or_lengthens_the_wait(self):
        def raises():
            raise OSError("no sysctl")

        for form, swap in (("an unread value", lambda: None), ("a read that raises", raises)):
            with self.subTest(form=form):
                run = self.wait_run(lambda s: 0.5, memory=lambda s: s < 60, swap=swap)
                self.assertTrue(run.returned and run.sleeps, "%s: the wait did not hold and then end: %s" % (form, run))
                self.assertLessEqual(run.end, 60, "%s: the wait ended at fake second %s, later than the 60 s the pressure took "
                                     "to clear" % (form, run.end))
                self.assertNotIn("swap", " ".join(self.guard_log()), "%s: the row names a swap figure that was never read" % form)


class FakeMach:
    """The OS calls under the brake's compressed-memory reader: a host of 100000 pages of this process's page size, `pages` of
    them held by the compressor. host_statistics64 writes compressor_page_count at its place in vm_statistics64 (byte 128).
    Any other sysctl name, vm.compressor_bytes_used included, fails."""

    TOTAL_PAGES = 100000

    def __init__(self, pages):
        import ctypes
        import mmap
        page, memsize = mmap.PAGESIZE, mmap.PAGESIZE * self.TOTAL_PAGES

        def target(pointer):
            found = getattr(pointer, "_obj", None)
            return found if found is not None else getattr(pointer, "contents", pointer)

        def write(pointer, value, size, offset=0):
            ctypes.memmove(ctypes.addressof(target(pointer)) + offset, value.to_bytes(size, sys.byteorder), size)

        def host_statistics64(host, flavor, info, count):
            write(info, pages, 4, 128)
            return 0

        def host_page_size(host, out):
            write(out, page, 4)
            return 0

        def sysctlbyname(name, oldp, oldlenp, newp, newlen):
            value = {b"hw.memsize": memsize, b"hw.pagesize": page}.get(name)
            if value is None:
                return -1
            write(oldp, value, min(8, ctypes.sizeof(target(oldp))))
            return 0

        def mach_host_self():
            return 1

        self.libc = types.SimpleNamespace(mach_host_self=mach_host_self, host_statistics64=host_statistics64,
                                          host_page_size=host_page_size, sysctlbyname=sysctlbyname)


class CompressedMemoryWaitTest(CpuWaitHarness):
    """The wait also holds while the compressor holds 40% of physical memory or more (owner, 01:02 CST Dec 31 2026, "ok let's do
    40%"; decision machine-load-brake). `compressed` is that share at each fake second, with a quiet CPU and no critical pressure."""

    def test_the_wait_holds_at_40_percent_and_ends_on_the_first_reading_below(self):
        run = self.wait_run(lambda s: 0.5, compressed=lambda s: 40.0 if s < 60 else 39.9, cap=40)
        self.assertTrue(run.sleeps, "the wait returned at once with compressed memory at 40% and 0.5 per CPU: it must hold")
        self.assertTrue(run.returned and 60 <= run.end <= 120, "the wait did not end on the first reading of 39.9%%: returned %s "
                        "at fake second %s" % (run.returned, run.end))
        line = run.said[0]
        self.assertIn("compressed memory", line, "the line does not say compressed memory holds it: %s" % line)
        self.assertNotIn("critical", line, "the line blames critical pressure, which is not the cause: %s" % line)
        self.assertIn("override load-brake", line, "the line names no override: %s" % line)

    def test_a_capped_wait_names_compressed_memory_in_its_timeout(self):
        run = self.wait_run(lambda s: 0.5, compressed=lambda s: 45.0, limit_s=120, cap=40)
        self.assertTrue(run.timed_out, "the capped wait did not time out with compressed memory at 45%%: returned %s" % run.returned)
        self.assertIn("compressed memory", run.why, "the timeout does not name compressed memory: %s" % run.why)

    def test_the_line_is_the_owner_row_of_limits_json(self):
        import limits
        real = limits.limit

        def row(row_id, *args, **kwargs):
            return 30 if row_id == "memory-compressed-hold" else real(row_id, *args, **kwargs)

        with mock.patch.object(limits, "limit", row):
            run = self.wait_run(lambda s: 0.5, compressed=lambda s: 35.0, cap=3)
        self.assertTrue(run.sleeps, "with row memory-compressed-hold at 30 the wait did not hold at 35%: the row is not read")

    def test_a_brake_mode_does_not_move_the_memory_line(self):
        import guard_load_brake
        with mock.patch.object(guard_load_brake, "brake_mode", lambda now=None: "turbo"):
            run = self.wait_run(lambda s: 0.5, compressed=lambda s: 40.0, cap=3)
        self.assertTrue(run.sleeps, "in turbo mode the wait did not hold with compressed memory at 40%")

    def test_the_brake_reads_compressor_pages_over_memsize_with_no_child_and_no_file(self):
        import ctypes
        for pages, held in ((40000, True), (39999, False)):
            with self.subTest(pages=pages):
                started, before = [], self.config_files()
                real_popen = subprocess.Popen

                def counting_popen(*args, **more):
                    started.append(args)
                    return real_popen(*args, **more)

                fake = FakeMach(pages)
                with mock.patch.object(ctypes, "CDLL", lambda *args, **kwargs: fake.libc), \
                        mock.patch.object(subprocess, "Popen", counting_popen):
                    run = self.wait_run(lambda s: 0.5, compressed="host", host="darwin", cap=3)
                self.assertEqual(bool(run.sleeps), held, "%d compressor pages of 100000: held is %s, want %s"
                                 % (pages, bool(run.sleeps), held))
                self.assertEqual(started, [], "the compressed-memory read started a child: %s" % started)
                made = {os.path.basename(path) for path in self.config_files() - before}
                self.assertLessEqual(made, {"guard.log"}, "the compressed-memory read wrote a file: %s" % sorted(made))

    def test_load_hit_refuses_a_workflow_on_the_reading_read_load_takes(self):
        import guard_load_brake
        with mock.patch.object(sys, "platform", "darwin"), \
                mock.patch.object(guard_load_brake, "_read_compressed_share", lambda: 45.0, create=True), \
                mock.patch.object(guard_load_brake, "_read_memory", lambda: 40.0), \
                mock.patch.object(guard_load_brake, "_read_memory_critical", lambda: False), \
                mock.patch.object(guard_load_brake, "read_load_per_cpu", lambda: 0.5), \
                mock.patch.object(guard_load_brake, "read_drive", lambda *args, **kwargs: (500.0, 926.0)):
            reason, _ = guard_load_brake.load_hit("Workflow", {})
        self.assertIn("compressed memory", reason,
                      "a Workflow start with compressed memory at 45%% is not refused for it: %r" % reason)


class CompileQueueWin32WaitTest(CpuWaitHarness):
    """The compile queue's CPU wait on Windows (hooks/compile_queue.py wait_for_cpu). The queue passes no reader on a real read, so
    the brake's default reader reads the load per CPU over the win32 Busy row. Each case runs through the harness, so it has its own
    config folder, session and clock. The queue's 5-minute load reading is fixed at 0.0 in every case: a queue that reads it judges
    no CPU over and never holds."""

    def test_the_queue_holds_at_a_load_per_cpu_over_the_win32_row(self):
        run = self.wait_run(lambda s: 4.5, platform=WIN32, via_queue=True, limit_s=300, cap=3)
        self.assertTrue(run.sleeps, "the queue's CPU wait did not hold at a Windows load per CPU of 4.5 over the win32 Busy row %s: "
                        "it read the 5-minute load (fixed at 0.0) instead" % WIN_BUSY_LIMIT)
        self.assertEqual(len(run.said), 1, "the queue's wait said %d lines at its start, want the one waiting line: %s"
                         % (len(run.said), run.said))
        self.assertTrue(run.said[0].startswith("waiting:"), "the queue's first line is not the waiting line: %s" % run.said[0])

    def test_the_queue_returns_once_the_load_per_cpu_falls_under_the_win32_row(self):
        run = self.wait_run(lambda s: 4.5 if s < 60 else 0.5, platform=WIN32, via_queue=True, limit_s=300)
        self.assertTrue(run.sleeps, "scope: the queue's CPU wait did not hold at a Windows load per CPU of 4.5 before the fall at 60 s")
        self.assertTrue(run.returned and not run.timed_out, "the queue's wait did not return once the load per CPU fell to 2.0 under "
                        "the row %s" % WIN_BUSY_LIMIT)
        self.assertGreaterEqual(run.end, 60, "the queue's wait returned at fake second %s, before the load per CPU fell at 60 s" % run.end)
        self.assertLessEqual(run.end, 120, "the queue's wait returned at fake second %s, two polls or more after the fall at 60 s"
                             % run.end)

    def test_control_no_win32_row_the_queue_reads_no_load_and_never_waits(self):
        """With no win32 row the brake judges no CPU, so the queue's wait reads no window and never holds."""
        run = self.wait_run(lambda s: 9.0, platform=WIN32, via_queue=True, limit_s=300, win_row=None)
        self.assertEqual(run.windows, [], "the queue read a Windows load per CPU with no win32 row: %s" % (run.windows,))
        self.assertEqual(run.sleeps, [], "the queue's wait slept with no win32 row: %s" % (run.sleeps,))

    def test_control_the_queue_stand_in_replaces_the_reading_and_reads_no_window(self):
        """COMPILE_QUEUE_LOAD_PER_CPU stands in for the reading, so a queue with the stand-in set reads no window on Windows."""
        run = self.wait_run(lambda s: 9.0, platform=WIN32, via_queue=True, limit_s=300, stand_in="0.5")
        self.assertEqual(run.windows, [], "the queue read a Windows load per CPU with its stand-in set: %s" % (run.windows,))
        self.assertEqual(run.sleeps, [], "the queue's wait slept at the stand-in 0.5, under the win32 row %s" % WIN_BUSY_LIMIT)


class OverrideLiftTest(CpuWaitHarness):
    """The owner's `override load-brake` lifts a wait for the CPU (decision machine-load-brake, the override lift). The grant is
    scoped to load-brake and bound to the wait's own `wait` row in guard.log, which names the rule. The lift spends only a grant
    scoped to load-brake; a process whose parent spent the grant lifts too; a plain once or timed grant lifts nothing. Each case types
    its grants through override.grant, the real path, at SYNTH, and scopes its asserts before the wait's own."""

    def grant_path(self):
        import override
        return override._path(SESSION)

    def grant_file(self):
        """The session's override file as it is on disk, or None when no grant is written."""
        try:
            with open(self.grant_path(), encoding="utf-8") as handle:
                return json.load(handle)
        except FileNotFoundError:
            return None

    def markers(self):
        """The claim markers of the session's grants on disk."""
        return glob.glob(self.grant_path() + ".*.claim")

    def clear_grant(self):
        """Removes the session's grant and its claim markers, so the next part of a case types a fresh grant."""
        for path in [self.grant_path()] + self.markers():
            try:
                os.remove(path)
            except FileNotFoundError:
                pass

    def typing_at(self, poll, prompt, sink, source=None):
        """An `after` callback: after the fake sleep's `poll`-th poll the owner types `prompt` through override.grant at SYNTH (or
        `source` says where the words came from). Appends {"result", "file"} to `sink`: the grant's return and the file on disk after
        it. defer=False: a length form takes the grant's own result, as override.grant_override_ask does after its judge says yes."""
        import override

        def after(n):
            if n == poll:
                result = override.grant(SESSION, prompt, SYNTH_AT, defer=False, source=source)
                sink.append({"result": result, "file": self.grant_file()})
        return after

    def assert_scoped_once(self, granted, what):
        """Scope first: the grant typed for `what` is on disk as a once grant scoped to load-brake. A grant that did not bind to
        the wait's row reads as that cause, before any wait result is read."""
        self.assertTrue(granted, "scope: the grant step for %s did not run" % what)
        grant = granted[0]["file"]
        self.assertIsNotNone(grant, "scope: %s wrote no grant on disk (its return %r): nothing binds it to a load-brake wait row"
                             % (what, granted[0]["result"]))
        self.assertEqual((grant.get("kind"), grant.get("rule")), ("once-rule", "load-brake"),
                         "scope: %s wrote %r, not a once grant scoped to load-brake" % (what, grant))

    def wait_rows(self):
        """The guard.log rows the waits wrote: decision `wait`, each as its tab-separated fields (time, tool, decision, rule,
        matched, session)."""
        try:
            with open(os.path.join(self.config, "guard.log"), encoding="utf-8") as handle:
                lines = handle.read().splitlines()
        except FileNotFoundError:
            return []
        return [fields for fields in (line.split("\t") for line in lines) if len(fields) >= 6 and fields[2] == "wait"]

    def assert_lift_by_the_grant(self, platform, load):
        """The owner's scoped once grant lifts a wait while the CPU stays over: the wait holds through three polls, the grant is typed
        at poll 3, and the wait returns within one poll of it. `load` is the reading the wait sees on `platform`."""
        granted = []
        run = self.wait_run(lambda s: load, platform=platform, cap=40, after=self.typing_at(3, "override load-brake", granted))
        self.assertGreaterEqual(len(run.sleeps), 3, "scope: the wait did not hold through 3 polls on %s at %s, so the lift below proves "
                                "nothing: %d polls" % (platform, load, len(run.sleeps)))
        self.assert_scoped_once(granted, "override load-brake")
        self.assertTrue(run.returned, "the wait did not return after the owner's scoped once grant: it parked through %d polls, "
                        "the CPU still over" % len(run.sleeps))
        self.assertLessEqual(len(run.sleeps), 4, "the wait returned after %d polls, want within one poll of the grant at poll 3"
                             % len(run.sleeps))

    def test_the_owners_load_brake_grant_lifts_a_wait_while_the_cpu_stays_over(self):
        self.assert_lift_by_the_grant("darwin", 4.1)

    def test_win32_the_owners_grant_lifts_a_wait_while_the_load_per_cpu_stays_over(self):
        """The same lift on Windows: the load per CPU over the fixture row, lifted by the same scoped grant (decision owner-override)."""
        self.assert_lift_by_the_grant(WIN32, 4.5)

    def test_with_no_grant_the_wait_parks_reads_the_override_once_per_poll_and_writes_one_row_per_said_line(self):
        import override
        reads = []
        real_read = override._read_override

        def counted(path):
            reads.append(path)
            return real_read(path)

        with mock.patch.object(override, "_read_override", counted):
            run = self.wait_run(lambda s: 4.1, cap=25)
        self.assertFalse(run.returned, "the wait returned with no grant at 4.1 per CPU, over the darwin row's 4.0")
        self.assertEqual(len(reads), len(run.reads), "override reads %d for %d polls: want one override read per poll"
                         % (len(reads), len(run.reads)))
        rows = self.wait_rows()
        self.assertEqual(len(rows), len(run.said), "guard.log holds %d wait rows for %d said lines: want one row per line"
                         % (len(rows), len(run.said)))
        self.assertGreater(len(run.said), 1, "scope: the wait said %d line over %d s, so the 5-minute line is not shown"
                           % (len(run.said), 30 * len(run.sleeps)))
        self.assertTrue(rows and rows[0][3] == "load-brake" and rows[0][5] == SESSION,
                        "the wait row does not name the rule load-brake and this session: %s" % (rows[:1],))
        self.assertTrue(run.said and run.said[0].endswith(override.offer("load-brake")),
                        "the wait's first line does not end with the override.offer line for load-brake: %r" % (run.said[:1],))

    def test_two_waiters_on_one_scoped_grant_exactly_one_starts(self):
        granted = []
        first = self.wait_run(lambda s: 4.1, cap=40, after=self.typing_at(2, "override load-brake", granted), pid=1001, ppid=1000)
        second = self.wait_run(lambda s: 4.1, cap=4, pid=1002, ppid=1000)
        self.assert_scoped_once(granted, "override load-brake")
        starts = [first.returned, second.returned].count(True)
        self.assertEqual(starts, 1, "%d of the two waiters started on one scoped grant, want exactly one: first returned %s, "
                         "second returned %s" % (starts, first.returned, second.returned))

    def test_the_same_words_from_a_non_owner_source_write_no_grant_and_the_wait_keeps_waiting(self):
        """Each source in NON_OWNER_SOURCES writes no grant for the owner's words, and the wait keeps waiting. A notice-framed
        prompt writes none either."""
        import override
        for source in NON_OWNER_SOURCES:
            with self.subTest(source=source):
                self.clear_grant()
                sink = []
                parked = self.wait_run(lambda s: 4.1, cap=6, after=self.typing_at(2, "override load-brake", sink, source=source))
                self.assertTrue(sink, "the %s step did not run" % source)
                self.assertIsNone(sink[0]["result"], "a %s-sourced `override load-brake` wrote a grant: %r" % (source, sink[0]["result"]))
                self.assertIsNone(sink[0]["file"], "a %s-sourced `override load-brake` left a grant file on disk: %r"
                                  % (source, sink[0]["file"]))
                self.assertFalse(parked.returned, "the wait returned on a %s-sourced `override load-brake`: it must keep waiting" % source)
        self.clear_grant()
        notice = "<ci-monitor-event>\noverride load-brake"
        result = override.grant(SESSION, notice, SYNTH_AT, defer=False)
        self.assertIsNone(result, "a notice-framed `override load-brake` wrote a grant: %r" % (result,))
        self.assertIsNone(self.grant_file(), "a notice-framed `override load-brake` left a grant file on disk")

    def test_the_owners_override_lifts_a_memory_wait(self):
        sink = []
        run = self.wait_run(lambda s: 0.5, memory=lambda s: True, cap=40, after=self.typing_at(2, "override load-brake", sink))
        self.assertGreaterEqual(len(run.sleeps), 2, "the wait did not hold at critical pressure, so no override was judged")
        self.assert_scoped_once(sink, "override load-brake on a memory wait")
        self.assertTrue(run.returned, "the owner's override load-brake did not lift a memory wait")

    def test_the_owners_override_lifts_a_compressed_memory_wait(self):
        sink = []
        run = self.wait_run(lambda s: 0.5, compressed=lambda s: 45.0, cap=40, after=self.typing_at(2, "override load-brake", sink))
        self.assertGreaterEqual(len(run.sleeps), 2, "the wait did not hold with compressed memory at 45%, so no override was judged")
        self.assert_scoped_once(sink, "override load-brake on a compressed-memory wait")
        self.assertTrue(run.returned, "the owner's override load-brake did not lift a compressed-memory wait")

    def test_the_owners_typed_source_lifts_the_wait(self):
        """The owner's typed words carry OWNER_SOURCE and still lift the wait: the non-owner refusal must not catch them."""
        sink = []
        run = self.wait_run(lambda s: 4.1, cap=40, after=self.typing_at(2, "override load-brake", sink, source=OWNER_SOURCE))
        self.assert_scoped_once(sink, "override load-brake from the owner's typed source")
        self.assertTrue(run.returned, "the owner's override load-brake from its typed source did not lift the wait")

    def test_a_system_source_still_grants_a_blanket_timed_override(self):
        """`system` is not a non-owner source: `override 15m` still writes a blanket timed override on the first-word route, as
        test_local_time pins on the opus route (case_opus_model_ask_source_check_covers_typed_forms)."""
        import override
        result = override.grant(SESSION, "override 15m", SYNTH_AT, defer=False, source="system")
        self.assertIsNotNone(result, "source 'system' `override 15m` wrote no grant: a system source must still grant")
        grant = self.grant_file()
        self.assertIsNotNone(grant, "source 'system' `override 15m` left no grant file on disk")
        self.assertEqual(grant.get("kind"), "timed", "source 'system' `override 15m` wrote %r, not a blanket timed override" % (grant,))
        self.assertNotIn("rule", grant, "source 'system' `override 15m` wrote a scoped grant: %r" % (grant,))

    def test_the_spender_is_recorded_its_child_lifts_and_an_unrelated_process_does_not(self):
        granted = []
        spender = self.wait_run(lambda s: 4.1, cap=40, after=self.typing_at(2, "override load-brake", granted), pid=1001, ppid=1000)
        self.assert_scoped_once(granted, "override load-brake")
        self.assertTrue(spender.returned, "the spender did not lift on the owner's scoped grant")
        claims = self.markers()
        self.assertEqual(len(claims), 1, "want one claim marker for the spent grant, got %d" % len(claims))
        with open(claims[0], encoding="utf-8") as handle:
            spent_by = handle.read()
        self.assertIn("1001", spent_by, "the claim marker %r does not record the spender's pid 1001" % spent_by)
        child = self.wait_run(lambda s: 4.1, cap=4, pid=1002, ppid=1001)
        self.assertTrue(child.returned, "a child of the spender (parent pid 1001) did not lift on the spent grant")
        unrelated = self.wait_run(lambda s: 4.1, cap=4, pid=1003, ppid=1000)
        self.assertFalse(unrelated.returned, "an unrelated process (parent pid 1000) lifted on a grant another process spent")

    def test_an_empty_marker_from_an_older_grant_still_claims_that_grant(self):
        import override
        self.wait_run(lambda s: 4.1, cap=2)  # a wait writes its `wait` row before the owner types: the grant binds to that row
        result = override.grant(SESSION, "override load-brake", SYNTH_AT, defer=False)
        self.assert_scoped_once([{"result": result, "file": self.grant_file()}], "override load-brake, the older grant")
        with open(self.grant_path(), "rb") as handle:
            raw = handle.read()
        override._claim(self.grant_path(), raw)  # the claim this grant had when it was spent
        for marker in self.markers():  # the older marker: a claim with no pid in it
            with open(marker, "w", encoding="utf-8"):
                pass
        run = self.wait_run(lambda s: 4.1, cap=4, pid=1001, ppid=1000)
        self.assertFalse(run.returned, "a new waiter lifted on a grant whose older marker is empty: an empty marker still claims it")
        self.clear_grant()
        granted = []
        control = self.wait_run(lambda s: 4.1, cap=40, after=self.typing_at(2, "override load-brake", granted))
        self.assert_scoped_once(granted, "control: a fresh override load-brake with no marker")
        self.assertTrue(control.returned, "control: a fresh scoped grant with no marker did not lift the wait")

    def test_a_plain_override_while_a_lint_waits_does_not_bind_to_load_brake(self):
        plain = []
        parked = self.wait_run(lambda s: 4.1, cap=4, after=self.typing_at(2, "override", plain))
        self.assertTrue(plain and plain[0]["file"], "scope: the plain override wrote no grant on disk, so the binding read proves nothing")
        self.assertNotIn("rule", plain[0]["file"], "a plain override while a lint waits bound to a rule: %r" % (plain[0]["file"],))
        self.assertFalse(parked.returned, "the wait lifted on a plain override: a blanket once grant does not lift a load-brake wait")
        self.clear_grant()
        named = []
        self.wait_run(lambda s: 4.1, cap=4, after=self.typing_at(2, "override load-brake", named))
        self.assert_scoped_once(named, "control: override load-brake while the same wait waits")

    def test_a_plain_once_or_timed_grant_lifts_nothing_and_a_scoped_one_lifts(self):
        for prompt in ("override", "override 30m"):
            self.clear_grant()
            typed = []
            parked = self.wait_run(lambda s: 4.1, cap=4, after=self.typing_at(2, prompt, typed))
            self.assertTrue(typed and typed[0]["file"], "scope: %r wrote no grant on disk, so the lift check proves nothing" % prompt)
            self.assertFalse(parked.returned, "the wait lifted on the plain grant %r: only a grant scoped to load-brake lifts it" % prompt)
        self.clear_grant()
        once = []
        run = self.wait_run(lambda s: 4.1, cap=40, after=self.typing_at(2, "override load-brake", once))
        self.assert_scoped_once(once, "control: override load-brake")
        self.assertTrue(run.returned, "control: the scoped once grant did not lift the wait")
        self.clear_grant()
        timed = []
        first = self.wait_run(lambda s: 4.1, cap=40, after=self.typing_at(2, "override load-brake 30m", timed), pid=1001, ppid=1000)
        second = self.wait_run(lambda s: 4.1, cap=4, pid=1002, ppid=1000)
        grant = timed[0]["file"] if timed else None
        self.assertEqual((grant or {}).get("kind"), "timed-rule", "scope: override load-brake 30m wrote %r, not a timed grant scoped "
                         "to load-brake" % (grant,))
        self.assertTrue(first.returned and second.returned, "control: a scoped timed grant did not lift every wait in its window: "
                        "first %s, second %s" % (first.returned, second.returned))


class BusyTestFileLiftTest(CpuWaitHarness):
    """The owner's `override load-brake` runs a refused test file here. In process, so the grant and the guard.log rows share
    the harness's clock and session."""

    def test_the_owners_load_brake_grant_runs_a_refused_test_file_here(self):
        import override
        if sys.platform not in ("darwin", "win32"):
            self.skipTest("the refusal is on the granted path; Linux takes the skip path")
        marker = os.path.join(self.config, "ran")
        os.environ.update(COMPILE_QUEUE_LOAD_PER_CPU=BUSY_LOAD, COMPILE_QUEUE_WAIT_S="0.5", COMPILE_QUEUE_CPUS="4",
                          COMPILE_SLOTS="3", STUB_MARKER=marker)
        repo = lane_checkout(self.config)
        queue = load_queue_module()
        here = os.getcwd()
        self.addCleanup(os.chdir, here)
        os.chdir(repo)
        cmd = ["run", "--", sys.executable, DRAFT_PY]
        said = io.StringIO()
        with contextlib.redirect_stderr(said):
            first = queue.main(cmd)
        self.assertEqual(first, 2, "exit %s with no grant, want the refusal's 2: %s" % (first, said.getvalue().strip()))
        self.assertFalse(os.path.exists(marker), "the refused command ran")
        override.grant(SESSION, "override load-brake", SYNTH_AT, defer=False)
        with open(override._path(SESSION), encoding="utf-8") as handle:
            grant = json.load(handle)
        self.assertEqual((grant.get("kind"), grant.get("rule")), ("once-rule", "load-brake"),
                         "scope: the typed override wrote %r, not a once grant scoped to load-brake" % grant)
        said = io.StringIO()
        with contextlib.redirect_stderr(said):
            second = queue.main(cmd)
        self.assertEqual(second, 0, "exit %s after the owner's override load-brake: %s" % (second, said.getvalue().strip()))
        self.assertTrue(os.path.exists(marker), "the owner's override load-brake did not run the test file here")

    @unittest.skipIf(os.name == "nt", "a shebang stub does not start by its path on Windows")
    def test_the_owners_load_brake_grant_runs_a_refused_red_run_here(self):
        import override
        if sys.platform != "darwin":
            self.skipTest("the refusal is on the granted path; Linux takes the skip path")
        marker = os.path.join(self.config, "ran")
        stub = os.path.join(self.config, "red-run")  # the queue reads the program's name; the stub only marks
        with open(stub, "w", encoding="utf-8") as handle:
            handle.write("#!%s\n%s" % (sys.executable, MARK_SRC))
        os.chmod(stub, 0o755)
        os.environ.update(COMPILE_QUEUE_LOAD_PER_CPU=BUSY_LOAD, COMPILE_QUEUE_WAIT_S="0.5", COMPILE_QUEUE_CPUS="4",
                          COMPILE_SLOTS="3", STUB_MARKER=marker)
        repo = lane_checkout(self.config)
        sha = subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"], check=True, capture_output=True, encoding="utf-8",
                             timeout=HANG_S).stdout.strip()
        queue = load_queue_module()
        here = os.getcwd()
        self.addCleanup(os.chdir, here)
        os.chdir(repo)
        cmd = ["run", "--", stub, sha, "--add", DRAFT_PY, "--", sys.executable, DRAFT_PY]
        said = io.StringIO()
        with contextlib.redirect_stderr(said):
            first = queue.main(cmd)
        self.assertEqual(first, 2, "exit %s with no grant, want the refusal's 2: %s" % (first, said.getvalue().strip()))
        self.assertFalse(os.path.exists(marker), "the refused red run ran")
        override.grant(SESSION, "override load-brake", SYNTH_AT, defer=False)
        said = io.StringIO()
        with contextlib.redirect_stderr(said):
            second = queue.main(cmd)
        self.assertEqual(second, 0, "exit %s after the owner's override load-brake: %s" % (second, said.getvalue().strip()))
        self.assertTrue(os.path.exists(marker), "the owner's override load-brake did not run the red run here")


class DiskRefusalTest(unittest.TestCase):
    """The queue's disk refusal (compile_queue.disk_refusal) reads the brake's disk floor on the home drive and the temp drive
    (owner, 22:58 CST Dec 6 2026). A full temp drive refuses a take as a full home drive does; an unread drive counts as normal.
    The drive reads are stood in through guard_load_brake._read_disk, so no case reads this host's disks."""

    def refusal(self, home, temp):
        """disk_refusal() with the drives stood in: `home` and `temp` are (free GB, total GB), or "raise" for an unread drive."""
        import guard_load_brake
        queue = load_queue_module()
        temp_dir = tempfile.gettempdir()

        def fake(path=None):
            drive = temp if path == temp_dir else home
            if drive == "raise":
                raise OSError("an unread drive (stand-in)")
            return drive
        with mock.patch.object(guard_load_brake, "_read_disk", fake):
            return queue.disk_refusal()

    def test_a_full_temp_drive_refuses_when_the_home_drive_is_clear(self):  # red on the old code: the queue read the home drive only
        text = self.refusal((500.0, 926.0), (2.0, 100.0))
        self.assertTrue(text, "a full temp drive (2.0 GB of 100 GB) did not refuse the take while the home drive is clear")
        self.assertIn("2.0 GB free of 100 GB", text, "the refusal does not name the full temp drive: %r" % text)

    def test_control_a_full_home_drive_refuses(self):  # the control: the home drive is the old read, and it still refuses
        text = self.refusal((3.0, 926.0), (500.0, 926.0))
        self.assertIn("3.0 GB free of 926 GB", text, "a full home drive did not refuse the take: %r" % text)

    def test_control_an_unread_temp_drive_counts_as_normal(self):  # the control: an unread drive refuses nothing
        text = self.refusal((500.0, 926.0), "raise")
        self.assertEqual(text, "", "an unread temp drive refused the take: %r" % text)

    def test_control_clear_drives_refuse_nothing(self):  # the control: both drives clear, no refusal
        text = self.refusal((500.0, 926.0), (500.0, 100.0))
        self.assertEqual(text, "", "clear drives refused the take: %r" % text)

    def test_a_drive_under_33_gb_refuses_at_its_15_percent_floor(self):
        # The floor is min(15% of the drive, 5 GB): on a 30 GB drive the 15% line is the lesser, 4.5 GB.
        text = self.refusal((500.0, 926.0), (4.0, 30.0))
        self.assertIn("4.0 GB free of 30 GB", text, "a 30 GB drive at 4.0 GB free, under its 4.5 GB floor, did not refuse the take: %r" % text)

    def test_control_a_drive_above_its_15_percent_floor_refuses_nothing(self):  # the control: 4.8 GB is above the 4.5 GB floor, and a flat 5 GB floor would refuse it
        text = self.refusal((500.0, 926.0), (4.8, 30.0))
        self.assertEqual(text, "", "a 30 GB drive at 4.8 GB free, above its 4.5 GB floor, refused the take: %r" % text)


class DiskStopRunTest(CompileCpuCase):
    """The queue run stops its child when a drive falls under the stop floor while the child runs: min(15% of the drive, 5 GB), the
    same floor as the new-call refusal. The take reads a clear drive first, since a full drive refuses
    the take, and then the drive falls. The drives are stood in (testing/disk_floor.py), so no case reads this host's disks."""

    def run_stood_in(self, cmd, home=(), temp=(), extra=None):
        """bin/compile-queue `run -- CMD` through the drive stand-in, in a child process. The CI variables and the nested marker are out
        of its environment; `extra` is added after. -> the process."""
        env = clean_env(self.config, **disk_floor.stand_in_env(home, temp, None))
        for key in ("CI", "GITHUB_ACTIONS", disk_floor.NEST_ENV): env.pop(key, None)
        env.update(extra or {})
        return subprocess.run([sys.executable, "-c", disk_floor.LAUNCHER, QUEUE_CMD, "run", "--", *cmd], env=env,
                              stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", errors="replace", timeout=HANG_S)

    def test_a_fall_under_the_stop_floor_stops_the_child_with_exit_28(self):  # red on the old code: the run waits its child out and exits 0
        cmd = [sys.executable, "-c", "import time\ntime.sleep(25)\nprint('END-MARK')"]
        proc = self.run_stood_in(cmd, home=[(500.0, 926.0), (4.0, 100.0)])
        disks = [line for line in proc.stdout.splitlines() if line.startswith("DISK ")]
        self.assertEqual(proc.returncode, 28, "exit %s, want 28 for a disk stop under the floor: %s" % (proc.returncode, proc.stderr.strip()))
        self.assertEqual(len(disks), 1, "want one DISK line on stdout, got %d: %s" % (len(disks), proc.stdout))
        self.assertIn("4.0 GB free of 100 GB", disks[0], "the DISK line does not name the free and total GB: " + disks[0])
        self.assertNotIn("END-MARK", proc.stdout, "the child ran to its end, so the run did not stop it")

    @unittest.skipIf(os.name == "nt", proc_fixture.POSIX_SIGNAL_SKIP)
    def test_a_stop_sends_the_tree_no_term_and_ends_it_at_once(self):  # red on the old code: the stop sends TERM, then KILL after the grace
        """The disk stop sends no TERM to the child or to its grandchild: each has a TERM probe, and the marker stays absent. Both are
        gone when the run exits 28. The first clear read is the take; the second is clear too, so the fall is read on the third."""
        marker = os.path.join(self.config, "termed.txt")
        pidfile = os.path.join(self.config, "pids.txt")
        proc = self.run_stood_in([sys.executable, "-c", proc_fixture.tree_src(marker, pidfile)],
                                 home=[(500.0, 926.0), (500.0, 926.0), (4.0, 100.0)])
        self.assertTrue(os.path.exists(pidfile), "scope: the child never wrote its pids, so the stop did not reach a running tree: "
                        + proc.stderr.strip())
        child, grand = (int(pid) for pid in open(pidfile, encoding="utf-8").read().split())
        self.assertEqual(proc.returncode, 28, "exit %s, want 28 for a disk stop: %s" % (proc.returncode, proc.stderr.strip()))
        self.assertFalse(os.path.exists(marker), "the disk stop sent TERM to the tree: a TERM probe ran: "
                         + (open(marker).read() if os.path.exists(marker) else ""))
        self.assertTrue(proc_fixture.wait_gone(child, GONE_CAP), "the disk stop did not end the child %d" % child)
        self.assertTrue(proc_fixture.wait_gone(grand, GONE_CAP), "the disk stop did not end the child's child %d" % grand)

    def test_control_a_drive_that_stays_clear_runs_its_child_to_the_end(self):  # the control: no fall, so no stop
        proc = self.run_stood_in([sys.executable, "-c", "import time\ntime.sleep(3)\nprint('END-MARK')"], home=[(500.0, 926.0)])
        self.assertEqual(proc.returncode, 0, "exit %s for a clear drive: %s" % (proc.returncode, proc.stderr.strip()))
        self.assertIn("END-MARK", proc.stdout, "the child was stopped on a clear drive")

    def test_control_a_ci_run_is_never_stopped(self):  # the control: CI turns the watch off, so the falling drive stops nothing
        proc = self.run_stood_in([sys.executable, "-c", "import time\ntime.sleep(3)\nprint('END-MARK')"],
                                 home=[(500.0, 926.0), (4.0, 100.0)], extra={"CI": "true"})
        self.assertEqual(proc.returncode, 0, "exit %s for a CI run under a falling drive: %s" % (proc.returncode, proc.stderr.strip()))
        self.assertIn("END-MARK", proc.stdout, "the child of a CI run was stopped")


class CompileQueueWaitHomeTest(unittest.TestCase):
    """The compile queue's CPU wait goes through the brake's one wait as the caller compile-queue (hooks/guard_load_brake.py
    wait_for_cpu): the queue keeps no wait loop of its own, so a change to the limit or the wait lands in one place."""

    def test_the_queue_waits_through_the_brakes_wait_as_compile_queue(self):
        queue = load_queue_module()
        recorder = cpu_wait.Recorder()
        env = {"COMPILE_QUEUE_LOAD_PER_CPU": QUIET_LOAD, "COMPILE_QUEUE_PLATFORM": QUIET_PLATFORM}
        with mock.patch.dict(os.environ, env), cpu_wait.patched(recorder):
            queue.wait_for_cpu(1.0)
        self.assertEqual(recorder.callers, ["compile-queue"],
                         "the queue's CPU wait did not go through the brake's wait as compile-queue: %s" % (recorder.callers,))


class CompileQueueDefaultWaitTest(unittest.TestCase):
    """The default wait of `compile-queue run` is no cap, on the CPU wait too (decision machine-load-brake, the bullet "The compile
    queue is required, and its wait has no cap"). With no --wait and no COMPILE_QUEUE_WAIT_S, a run waits while the CPU is over its
    row, past the old 540 s. The brake's wait takes a fake sleep and the reading is a function of the fake clock, so no case waits on
    the host's load or on real time."""

    def test_a_run_with_no_wait_waits_past_fake_second_540_and_runs_once_the_cpu_falls(self):
        import guard_load_brake
        queue = load_queue_module()
        clock = [0.0]
        falls_at = 600  # fake second the CPU falls: past the old default of 540 s
        real_wait = guard_load_brake.wait_for_cpu

        def read():
            return 9.0 if clock[0] < falls_at else 0.5

        def sleep(seconds):
            clock[0] += seconds

        config = tempfile.mkdtemp(prefix="config-", dir=RUN_FOLDER)
        marker = os.path.join(config, "ran")
        cmd = [sys.executable, "-c", "import sys; open(sys.argv[1], 'w').close()", marker]
        args = argparse.Namespace(cmd=cmd, wait=None, work="compile")
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.dict(os.environ))
            for key in CALLER_VARS:
                os.environ.pop(key, None)
            os.environ.update(CLAUDE_CONFIG_DIR=config, COMPILE_QUEUE_PLATFORM=QUIET_PLATFORM, COMPILE_QUEUE_MEMORY_CRITICAL="0")
            stack.enter_context(mock.patch.object(guard_load_brake, "_read_memory_critical", lambda: False))
            stack.enter_context(mock.patch.object(queue, "queue_off", lambda: True))  # the no-store path: the CPU wait is all that runs
            stack.enter_context(mock.patch.object(time, "monotonic", lambda: clock[0]))
            stack.enter_context(mock.patch.object(guard_load_brake, "read_load_per_cpu", read))
            stack.enter_context(mock.patch.object(guard_load_brake, "wait_for_cpu", functools.partial(real_wait, sleep=sleep)))
            rc = queue.cmd_run(args)
        self.assertEqual(rc, 0, "the run with no --wait gave up at fake second %d with exit %s, and its command did not run: the "
                                "default wait is capped" % (clock[0], rc))
        self.assertTrue(os.path.exists(marker), "the command did not run once the CPU fell")
        self.assertGreaterEqual(clock[0], falls_at, "the run ran at fake second %d, before the CPU fell at %d" % (clock[0], falls_at))


# The brake mode (decision machine-load-brake, the modes): the mode file is <config dir>/state/brake-mode.json. The opens of it are
# counted by an audit hook (every open() and pathlib read raises the "open" event), only while MODE_WATCH is set, so a case counts the
# reads its own wait makes and no other.
MODE_OPENS = []
MODE_WATCH = [False]


def count_mode_opens(event, args):
    if event == "open" and MODE_WATCH[0] and args and isinstance(args[0], (str, bytes, os.PathLike)):
        path = os.fsdecode(args[0])
        if path.endswith(os.path.join("state", "brake-mode.json")):
            MODE_OPENS.append(path)


sys.addaudithook(count_mode_opens)


class ModeWaitTest(CpuWaitHarness):
    """The brake mode and the wait (decision machine-load-brake): a switch to turbo ends a wait at its next poll, and each poll
    reads the mode file once, beside the override read. The fake clock and the cap bound each case, so a wait that never
    ends fails its assert and does not hang."""

    def mode_path(self):
        return os.path.join(self.config, "state", "brake-mode.json")

    def write_mode(self, mode, until=None):
        os.makedirs(os.path.dirname(self.mode_path()), exist_ok=True)
        with open(self.mode_path(), "w", encoding="utf-8") as handle:
            json.dump({"mode": mode, "until": until}, handle)

    def test_switching_to_turbo_mid_wait_ends_the_wait_at_its_next_poll(self):
        def after(n):
            if n == 1:
                self.write_mode("turbo")
        run = self.wait_run(lambda s: 4.5, after=after, cap=25)
        self.assertTrue(run.returned, "the wait parked past 25 polls at 4.5 per CPU after a switch to turbo: turbo Busy is 5.0, "
                        "so the wait should end at the next poll")
        self.assertEqual(len(run.sleeps), 1, "the wait slept %d time(s) before it returned, want 1: the switch is read at the next poll"
                         % len(run.sleeps))

    def test_control_the_same_wait_with_no_switch_parks_at_4_5_per_cpu(self):
        run = self.wait_run(lambda s: 4.5, cap=5)
        self.assertFalse(run.returned, "the wait returned at 4.5 per CPU with no mode file: normal Busy is 4.0, so it must park")

    def test_each_poll_reads_the_mode_file_once(self):
        self.write_mode("light")
        del MODE_OPENS[:]
        MODE_WATCH[0] = True
        try:
            run = self.wait_run(lambda s: 4.1, cap=25)
        finally:
            MODE_WATCH[0] = False
        self.assertGreater(len(run.reads), 1, "scope: the wait polled %d time(s), so one read per poll is not counted" % len(run.reads))
        self.assertEqual(len(MODE_OPENS), len(run.reads),
                         "the wait opened the mode file %d time(s) for %d polls: want one open per poll" % (len(MODE_OPENS), len(run.reads)))


# The taskpolicy words of each brake mode (decision machine-load-brake, Modes). Turbo has none.
WORDS = {"light": ["-b"], "normal": ["-c", "utility"], "turbo": []}
# The stand-in for /usr/sbin/taskpolicy: it marks its child's environment with its words, then becomes CMD, as the real tool does.
TASKPOLICY_SRC = """import os, sys
cut = {"-b": 2, "-c": 3}.get(sys.argv[1], 1)
os.environ["FAKE_SLOW"] = " ".join(sys.argv[1:cut])
os.execvp(sys.argv[cut], sys.argv[cut:])
"""
# The stand-in for `xcodebuild` and `swift`: it appends one record per start to FAKE_LOG, then ends as the FAKE_* variables say.
# A "first step" is the compile alone that a test run is split into (`build-for-testing`, `swift build --build-tests`).
COMPILER_SRC = """import json, os, signal, subprocess, sys, time
args = sys.argv[1:]
first = "build-for-testing" in args or "--build-tests" in args
record = {"tool": os.path.basename(sys.argv[0]), "args": args, "slow": os.environ.get("FAKE_SLOW", ""), "pid": os.getpid()}
if os.environ.get("FAKE_PRI"):
    record["pri"] = int(subprocess.check_output(["ps", "-o", "pri=", "-p", str(os.getpid())], text=True).split()[0])
with open(os.environ["FAKE_LOG"], "a", encoding="utf-8") as handle:
    handle.write(json.dumps(record) + "\\n")
print("out-first" if first else "out-real", flush=True)
if first and os.environ.get("FAKE_HANG"):
    time.sleep(300)
if os.environ.get("FAKE_FIRST_SIGNAL") and first:
    os.kill(os.getpid(), int(os.environ["FAKE_FIRST_SIGNAL"]))
if os.environ.get("FAKE_SIGNAL") and not first:
    os.kill(os.getpid(), signal.SIGTERM)
sys.exit(int(os.environ.get("FAKE_FIRST_EXIT" if first else "FAKE_EXIT", "0")))
"""
# A CMD that is no compile: it says whether it is itself slowed, then starts its arguments as a child, found by PATH.
CALLER_SRC = "import os, subprocess, sys\nprint('own=[%s]' % os.environ.get('FAKE_SLOW', ''), file=sys.stderr, flush=True)\n" \
             "sys.exit(subprocess.call(sys.argv[1:]))\n"
PATH_SRC = "import json, os; print(json.dumps(os.environ['PATH'].split(os.pathsep)))"
# A brake fault, loaded as sitecustomize: the brake that cannot load, and the brake that raises.
NO_BRAKE_SRC = "import sys\nsys.modules['guard_load_brake'] = None\n"
RAISING_BRAKE_SRC = ("import sys\nsys.path.append(%r)\nimport guard_load_brake\n"
                     "def fault(*args, **kwargs):\n    raise RuntimeError('brake fault')\n"
                     "guard_load_brake.brake_mode = fault\n" % HERE)
# A test run that also compiles, with what both forms share and what only the test form takes.
XC_SHARED = ["-project", "A.xcodeproj", "-scheme", "S", "-destination", "platform=macOS", "-derivedDataPath", "D",
             "-configuration", "Debug", "OTHER_SWIFT_FLAGS=-DX"]
XC_TEST_ONLY = ["-only-testing:T/a", "-skip-testing:T/b", "-resultBundlePath", "R.xcresult", "-parallel-testing-enabled", "YES",
                "-retry-tests-on-failure", "-test-iterations", "3"]
XC_TEST = ["xcodebuild", *XC_SHARED, *XC_TEST_ONLY, "test"]
SW_SHARED = ["--package-path", "P", "-c", "debug", "--scratch-path", "S", "-Xswiftc", "-DX"]
SW_TEST = ["swift", "test", *SW_SHARED, "--filter", "F", "--parallel", "--num-workers", "2", "--xunit-output", "x.xml"]


class GentleCase(CompileCpuCase):
    """A mode file, and stand-ins for xcodebuild, swift and taskpolicy in a folder of the case's own, first on the caller's PATH."""

    def setUp(self):
        super().setUp()
        self.fakes = os.path.join(self.config, "fake tools")
        os.makedirs(self.fakes)
        self.log = os.path.join(self.config, "starts.jsonl")
        for name in ("xcodebuild", "swift"):
            self.stub(name, COMPILER_SRC)
        self.tool = self.stub("taskpolicy", TASKPOLICY_SRC)

    def stub(self, name, src):
        path = os.path.join(self.fakes, name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("#!%s\n%s" % (sys.executable, src))
        os.chmod(path, 0o755)
        return path

    def mode_path(self):
        return os.path.join(self.config, "state", "brake-mode.json")

    def write_mode(self, mode, until=None, raw=None):
        """The mode file for MODE, or RAW as its text; with both None there is no file."""
        os.makedirs(os.path.dirname(self.mode_path()), exist_ok=True)
        with contextlib.suppress(FileNotFoundError):
            os.remove(self.mode_path())
        if mode is not None or raw is not None:
            with open(self.mode_path(), "w", encoding="utf-8") as handle:
                handle.write(raw if raw is not None else json.dumps({"mode": mode, "until": until}))

    def gentle_env(self, **extra):
        extra.setdefault("COMPILE_QUEUE_TASKPOLICY", self.tool)
        extra.setdefault("PATH", self.fakes + os.pathsep + os.environ.get("PATH", ""))
        extra.setdefault("FAKE_LOG", self.log)
        extra.setdefault("COMPILE_QUEUE_FROM_SIM_TEST", "1")  # the queue refuses a test run's simulator boot from any other caller
        return extra

    def gentle_run(self, cmd, **extra):
        return self.run_queue([], cmd, **self.gentle_env(**extra))

    def starts(self):
        """One record per start of a stand-in compiler since the last read."""
        try:
            with open(self.log, encoding="utf-8") as handle:
                lines = handle.read().splitlines()
            os.remove(self.log)
        except FileNotFoundError:
            return []
        return [json.loads(line) for line in lines]

    def seen(self):
        """(tool, arguments, taskpolicy words) of each start."""
        return [(start["tool"], start["args"], start["slow"].split()) for start in self.starts()]

    def assert_as_given(self, proc, cmd, what):
        got = self.seen()
        self.assertEqual(got, [(os.path.basename(cmd[0]), cmd[1:], [])],
                         "%s: want one start at full speed with the arguments as given, got %s: %s" % (what, got, proc.stderr.strip()))


@unittest.skipIf(os.name == "nt", "Windows cannot start the stub scripts, and the build priority is a Mac's")
class GentleRunTest(GentleCase):
    """The brake mode sets how hard each compile of a queued Mac run works (decision machine-load-brake, Modes): CMD starts as
    given, and each `xcodebuild` or `swift` compile inside it starts behind `taskpolicy` with the mode's words."""

    def said(self, proc, mode):
        return [line for line in proc.stderr.splitlines() if mode in line]

    def test_each_build_is_slowed_by_the_mode_and_cmd_is_not(self):
        for what, mode, until, raw, want in (
                ("light", "light", None, None, "light"), ("light that ends in 2999", "light", "2999-01-01T00:00:00+00:00", None, "light"),
                ("normal", "normal", None, None, "normal"), ("no mode file", None, None, None, "normal"),
                ("an expired light", "light", "2000-01-01T00:00:00+00:00", None, "normal"),
                ("a corrupt mode file", None, None, "{", "normal"), ("turbo", "turbo", None, None, "turbo")):
            with self.subTest(what):
                self.write_mode(mode, until, raw)
                proc = self.gentle_run([sys.executable, "-c", CALLER_SRC, "xcodebuild", "build"])
                self.assert_exit(proc)
                self.assertIn("own=[]", proc.stderr, "%s: CMD, which is no compile, is itself slowed" % what)
                self.assertEqual(self.seen(), [("xcodebuild", ["build"], WORDS[want])], "%s: the build's priority" % what)
                self.assertEqual(len(self.said(proc, want)), 0 if want == "turbo" else 1,
                                 "%s: want one stderr line that names %s only for a slowed compile: %r" % (what, want, proc.stderr))
                self.assertNotIn("gentle=", self.last_line(what), "%s: the log line is marked" % what)

    def test_every_build_form_is_one_slowed_start(self):
        self.write_mode("light")
        for cmd in (["xcodebuild"], ["xcodebuild", "build"], ["xcodebuild", "build-for-testing"], ["xcodebuild", "archive"],
                    ["xcodebuild", "analyze"], ["xcodebuild", "install"], ["xcodebuild", "docbuild"], ["xcodebuild", "clean", "build"],
                    ["xcodebuild", "-target", "build"], ["xcodebuild", "-scheme", "test", "build"],
                    ["xcodebuild", "-xcconfig", "test", "build"], ["swift", "build"],
                    ["swift", "build", "-c", "release"]):
            with self.subTest(" ".join(cmd)):
                proc = self.gentle_run([sys.executable, "-c", CALLER_SRC, *cmd])
                self.assert_exit(proc)
                self.assertIn("own=[]", proc.stderr, "CMD, which is no compile, is itself slowed")
                self.assertEqual(self.seen(), [(cmd[0], cmd[1:], WORDS["light"])], "%s: want one slowed start" % " ".join(cmd))

    def test_all_else_runs_as_given_at_full_speed(self):
        self.write_mode("light")
        for cmd in (["xcodebuild", "test-without-building"], ["xcodebuild", "-xctestrun", "x.xctestrun", "test-without-building"],
                    ["xcodebuild", "-exportArchive", "-archivePath", "a"], ["xcodebuild", "-resolvePackageDependencies"],
                    ["xcodebuild", "-create-xcframework", "-output", "o"], ["xcodebuild", "-version"], ["xcodebuild", "-list"],
                    ["xcodebuild", "-showBuildSettings"], ["xcodebuild", "-showsdks"], ["xcodebuild", "-checkFirstLaunchStatus"],
                    ["swift", "run"], ["swift", "package", "resolve"], ["swift", "--version"], ["swift", "test", "--skip-build"],
                    # a release test build, or one with other testability, is not what `swift build --build-tests` makes
                    ["swift", "test", "-c", "release"], ["swift", "test", "--configuration", "release"],
                    ["swift", "test", "--configuration=release"], ["swift", "test", "--disable-testable-imports"],
                    ["swift", "test", "--enable-testable-imports"], ["swift", "test", "--a-flag-of-a-later-swift"]):
            with self.subTest(" ".join(cmd)):
                proc = self.gentle_run(cmd)
                self.assert_exit(proc)
                self.assert_as_given(proc, cmd, " ".join(cmd))

    def assert_two_steps(self, cmd, first, what):
        proc = self.gentle_run(cmd)
        self.assert_exit(proc)
        got = self.seen()
        self.assertEqual(len(got), 2, "%s: want a slowed compile, then the real command, got %s: %s" % (what, got, proc.stderr.strip()))
        self.assertEqual((got[0][0], sorted(got[0][1]), got[0][2]), (cmd[0], sorted(first), WORDS["light"]),
                         "%s: the first step is the compile alone, slowed, with only the shared arguments" % what)
        self.assertEqual(got[1], (cmd[0], cmd[1:], []), "%s: the real command is not exactly as given at full speed" % what)
        self.assertNotIn("out-first", proc.stdout, "%s: the first step's output is on stdout" % what)
        self.assertIn("out-first", proc.stderr, "%s: the first step's output is not on stderr" % what)
        self.assertIn("out-real", proc.stdout, "%s: the real run's output left stdout" % what)
        self.assertEqual(len(self.said(proc, "light")), 1, "%s: want one stderr line that names light: %r" % (what, proc.stderr))

    def test_a_test_run_compiles_slowly_first_and_then_runs_as_given(self):
        self.write_mode("light")
        for what, cmd, first in (
                ("xcodebuild test", XC_TEST, [*XC_SHARED, "build-for-testing"]),
                ("xcodebuild build test", ["xcodebuild", "-scheme", "S", "build", "test"], ["-scheme", "S", "build-for-testing"]),
                ("swift test", SW_TEST, ["build", "--build-tests", *SW_SHARED])):
            with self.subTest(what):
                self.assert_two_steps(cmd, first, what)

    def test_no_first_step_lacks_a_build_flag_of_the_command(self):
        self.write_mode("light")
        for flags in (["--pkg-config-path", "P"], ["--pkg-config-path=P"], ["-Xmanifest", "-DX"]):
            with self.subTest(" ".join(flags)):
                cmd = ["swift", "test", *flags, "--filter", "F"]
                proc = self.gentle_run(cmd)
                self.assert_exit(proc)
                got = self.seen()
                self.assertIn(len(got), (1, 2), "want the command as given, or a compile then the command: %s" % got)
                self.assertEqual(got[-1][:2], ("swift", cmd[1:]), "the command did not run as given")
                if len(got) == 1:
                    self.assertEqual(got[0][2], [], "the one start is not at full speed")
                else:
                    first = got[0][1]
                    self.assertIn(flags, [first[at:at + len(flags)] for at in range(len(first))],
                                  "the first step lacks the build flag: %s" % first)

    def test_a_failed_or_killed_compile_ends_the_run_and_no_test_starts(self):
        self.write_mode("light")
        for what, cmd, extra, want, says in (
                ("swift test, compile exit 1", SW_TEST, {"FAKE_FIRST_EXIT": "1"}, 1, True),
                ("xcodebuild test, compile exit 65", XC_TEST, {"FAKE_FIRST_EXIT": "65"}, 65, True),
                ("a compile that SIGKILL ends", XC_TEST, {"FAKE_FIRST_SIGNAL": str(int(signal.SIGKILL))}, 128 + 9, False)):
            with self.subTest(what):
                proc = self.gentle_run(cmd, **extra)
                got = self.seen()
                self.assertEqual(len(got), 1, "%s: the command as given started after the compile: %s" % (what, got))
                self.assert_exit(proc, want)
                if says:
                    lines = [line for line in proc.stderr.splitlines() if "no test ran" in line]
                    self.assertEqual(len(lines), 1, "%s: want one stderr line that says no test ran: %r" % (what, proc.stderr))
                    self.assertRegex(lines[0], "compile.*failed|failed.*compile", "%s: the line does not say the compile failed" % what)

    def test_the_real_run_decides_after_any_other_first_step(self):
        self.write_mode("light")
        for what, cmd, extra, want in (
                ("xcodebuild usage error, then a pass", XC_TEST, {"FAKE_FIRST_EXIT": "64"}, 0),
                ("swift usage error, then exit 3", SW_TEST, {"FAKE_FIRST_EXIT": "64", "FAKE_EXIT": "3"}, 3),
                ("xcodebuild has no such destination", XC_TEST, {"FAKE_FIRST_EXIT": "70"}, 0),
                ("xcodebuild exit 66, then exit 3", XC_TEST, {"FAKE_FIRST_EXIT": "66", "FAKE_EXIT": "3"}, 3),
                ("a pass, then exit 3", XC_TEST, {"FAKE_EXIT": "3"}, 3),
                ("a real run that SIGTERM ends", XC_TEST, {"FAKE_SIGNAL": "1"}, 128 + 15)):
            with self.subTest(what):
                proc = self.gentle_run(cmd, **extra)
                got = self.seen()
                self.assertEqual(len(got), 2, "%s: the command as given did not start: %s: %s" % (what, got, proc.stderr.strip()))
                self.assert_exit(proc, want)

    def test_a_stop_signal_in_the_first_step_ends_both(self):
        self.write_mode("light")
        env = clean_env(self.config, **self.gentle_env(FAKE_HANG="1"))
        proc = subprocess.Popen([sys.executable, QUEUE_CMD, "run", "--", *XC_TEST], env=env, stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        try:
            end = time.monotonic() + HANG_S
            while proc.poll() is None and not os.path.exists(self.log) and time.monotonic() < end:
                time.sleep(0.05)
            with open(self.log, encoding="utf-8") as handle:
                started = json.loads(handle.readline())
            self.assertIn("build-for-testing", started["args"], "no first step ran before the real command")
            proc.send_signal(signal.SIGTERM)
            self.assertEqual(proc.wait(timeout=HANG_S), 128 + 15, "the stopped run did not exit 143")
            self.assertTrue(proc_fixture.wait_gone(started["pid"], GONE_CAP), "the first step outlived the stop")
            self.assertEqual(len(self.starts()), 1, "the real command ran after the stop")
        finally:
            with contextlib.suppress(OSError):
                os.killpg(proc.pid, signal.SIGKILL)
            proc.wait(timeout=HANG_S)

    def test_the_mode_is_read_fresh_at_each_compile(self):
        self.write_mode("light")
        src = ("import subprocess, sys\nsubprocess.check_call(['xcodebuild', 'build'])\n"
               "open(sys.argv[1], 'w').write('{\"mode\": \"turbo\", \"until\": null}')\n"
               "subprocess.check_call(['xcodebuild', 'build'])\n")
        proc = self.gentle_run([sys.executable, "-c", src, self.mode_path()])
        self.assert_exit(proc)
        self.assertEqual([slow for _, _, slow in self.seen()], [WORDS["light"], []],
                         "a switch to turbo between two compiles of one run did not reach the second")

    def test_a_space_and_a_newline_reach_both_steps_unchanged(self):
        self.write_mode("light")
        odd = ["-derivedDataPath", "a b/D", "NOTE=one\ntwo"]
        self.assert_two_steps(["xcodebuild", *odd, "test"], [*odd, "build-for-testing"], "odd arguments")

    def queue_folder(self):
        """The first PATH entry that a queued CMD sees."""
        proc = self.gentle_run([sys.executable, "-c", PATH_SRC])
        self.assert_exit(proc)
        folder = json.loads(proc.stdout)[0]
        for name in ("xcodebuild", "swift"):
            self.assertTrue(folder != self.fakes and os.access(os.path.join(folder, name), os.X_OK),
                            "the first PATH entry of CMD holds no %s of the queue's: %s" % (name, folder))
        self.assertFalse(os.path.exists(os.path.join(folder, "xcrun")), "the queue's folder takes over xcrun")
        return folder

    def test_a_nested_run_puts_the_queues_folder_first_again(self):
        self.write_mode("light")
        folder = self.queue_folder()
        src = ("import os, subprocess, sys\nparts = os.environ['PATH'].split(os.pathsep)\n"
               "moved = [p for p in parts if p != sys.argv[1]]\nmoved.insert(1, sys.argv[1])\n"
               "os.environ['PATH'] = os.pathsep.join(moved)\nsys.exit(subprocess.call(sys.argv[2:]))\n")
        nested = [sys.executable, QUEUE_CMD, "run", "--"]
        proc = self.gentle_run([sys.executable, "-c", src, folder, *nested, sys.executable, "-c", PATH_SRC])
        self.assert_exit(proc)
        self.assertEqual(json.loads(proc.stdout)[0], folder, "a nested run left the queue's folder behind another on PATH")
        proc = self.gentle_run([sys.executable, "-c", src, folder, *nested, "bash", "-c", "xcodebuild build"])
        self.assert_exit(proc)
        self.assertEqual(self.seen(), [("xcodebuild", ["build"], WORDS["light"])], "the nested run's build: one slowed start")

    def test_a_copied_or_linked_folder_on_path_makes_no_loop(self):
        self.write_mode("light")
        folder = self.queue_folder()
        copy, link = os.path.join(self.config, "copy"), os.path.join(self.config, "link")
        shutil.copytree(folder, copy)
        os.symlink(folder, link)
        for what, others in (("a symlink to the folder", [link]), ("a copy of the folder", [copy]), ("both", [copy, link])):
            with self.subTest(what):
                path = os.pathsep.join([*others, self.fakes, os.environ.get("PATH", "")])
                proc = self.gentle_run(["xcodebuild", "build"], PATH=path)
                self.assert_exit(proc)
                got = self.seen()
                self.assertEqual([(name, args) for name, args, _ in got], [("xcodebuild", ["build"])],
                                 "%s: want the real tool started once, got %s: %s" % (what, got, proc.stderr.strip()))

    def test_ci_cloud_and_every_other_platform_run_as_given(self):
        self.write_mode("light")
        self.assert_two_steps(XC_TEST, [*XC_SHARED, "build-for-testing"], "scope: light on a Mac")
        for what, extra in (("linux", {"COMPILE_QUEUE_PLATFORM": "linux"}), ("win32", {"COMPILE_QUEUE_PLATFORM": "win32"}),
                            ("a cloud session", {"CLAUDE_CODE_REMOTE": "true"}), ("CI", {"CI": "true"}),
                            ("GitHub Actions", {"GITHUB_ACTIONS": "true"})):
            with self.subTest(what):
                proc = self.gentle_run(XC_TEST, **extra)
                self.assert_exit(proc)
                self.assert_as_given(proc, XC_TEST, what)

    def test_a_fault_runs_the_real_tool_as_given(self):
        self.write_mode("light")
        self.assert_two_steps(XC_TEST, [*XC_SHARED, "build-for-testing"], "scope: light with a sound brake")
        faults = [("a missing taskpolicy", {"COMPILE_QUEUE_TASKPOLICY": self.tool + "-gone"})]
        for what, src in (("a brake that cannot load", NO_BRAKE_SRC), ("a brake that raises", RAISING_BRAKE_SRC)):
            folder = tempfile.mkdtemp(prefix="fault-", dir=self.config)
            with open(os.path.join(folder, "sitecustomize.py"), "w", encoding="utf-8") as handle:
                handle.write(src)
            faults.append((what, {"PYTHONPATH": folder}))
        for what, extra in faults:
            with self.subTest(what):
                proc = self.gentle_run(XC_TEST, **extra)
                self.assert_exit(proc)
                self.assert_as_given(proc, XC_TEST, what)


# A Mac process runs at 31 unless it is slowed: `-c utility` gives 20 at most, `-b` 4.
LOW_PRI = 20


@unittest.skipUnless(sys.platform == "darwin" and os.path.exists("/usr/sbin/taskpolicy"), "the real taskpolicy is a Mac's")
class GentleMacTest(GentleCase):
    def test_the_real_taskpolicy_starts_each_slowed_compile_below_a_turbo_one(self):
        own = int(subprocess.check_output(["ps", "-o", "pri=", "-p", str(os.getpid())], encoding="utf-8").split()[0])
        if own <= LOW_PRI:
            self.skipTest("this suite runs at low priority (%d, at or under utility's %d), so its turbo child is low too" % (own, LOW_PRI))
        def priorities(mode):
            self.write_mode(mode)
            proc = self.gentle_run(XC_TEST, COMPILE_QUEUE_TASKPOLICY="/usr/sbin/taskpolicy", FAKE_PRI="1")
            self.assert_exit(proc)
            return [start["pri"] for start in self.starts()]
        turbo = priorities("turbo")
        self.assertEqual(len(turbo), 1, "turbo started more than the real command: %s" % turbo)
        for mode in ("light", "normal"):
            got = priorities(mode)
            self.assertEqual(len(got), 2, "%s: want a compile step and the real command: %s" % (mode, got))
            self.assertLess(got[0], turbo[0], "%s: the compile step's priority %d is not below turbo's %d" % (mode, got[0], turbo[0]))
            self.assertEqual(got[1], turbo[0], "%s: the test itself does not run at turbo's priority" % mode)


class Win32RowsTest(CpuWaitHarness):
    """The shipped win32 CPU rows of hooks/limits.json, read through the brake's own readers (owner picks A
    and B: load per CPU, Busy 4.0, Full 8.0, light 2/3, turbo 1.25). The mode is passed, so no case reads a mode file."""

    def limit(self, reader, mode):
        import guard_load_brake
        return getattr(guard_load_brake, reader)("win32", mode)

    def test_the_win32_busy_row_is_read_as_a_load_per_cpu_of_4_0(self):
        got = self.limit("cpu_limit", "normal")
        self.assertIsNotNone(got, "cpu_limit gives no win32 Busy limit: the row load-per-cpu-win32 is missing or refused as above 1")
        self.assertAlmostEqual(got, 4.0, msg="the win32 Busy limit is %r, want 4.0 load per CPU" % (got,))

    def test_the_win32_full_row_is_read_as_a_load_per_cpu_of_8_0(self):
        got = self.limit("cpu_full_limit", "normal")
        self.assertIsNotNone(got, "cpu_full_limit gives no win32 Full limit: the row load-per-cpu-full-win32 is missing or refused")
        self.assertAlmostEqual(got, 8.0, msg="the win32 Full limit is %r, want 8.0 load per CPU" % (got,))

    def test_light_mode_on_win32_gives_two_thirds_of_the_busy_row(self):
        got = self.limit("cpu_limit", "light")
        self.assertIsNotNone(got, "scope: cpu_limit gives no win32 Busy limit, so light mode proves nothing")
        self.assertAlmostEqual(got, 4.0 * 2 / 3, places=2, msg="light mode on win32 gives %r, want 2.67" % (got,))

    def test_turbo_mode_on_win32_gives_one_and_a_quarter_times_the_busy_row(self):
        got = self.limit("cpu_limit", "turbo")
        self.assertIsNotNone(got, "scope: cpu_limit gives no win32 Busy limit, so turbo mode proves nothing")
        self.assertAlmostEqual(got, 5.0, msg="turbo mode on win32 gives %r, want 5.0" % (got,))

    def test_light_and_turbo_move_the_win32_full_row_too(self):
        light, turbo = self.limit("cpu_full_limit", "light"), self.limit("cpu_full_limit", "turbo")
        self.assertIsNotNone(light, "scope: cpu_full_limit gives no win32 Full limit")
        self.assertAlmostEqual(light, 8.0 * 2 / 3, places=2, msg="light mode gives a win32 Full limit of %r, want 5.33" % (light,))
        self.assertAlmostEqual(turbo, 10.0, msg="turbo mode gives a win32 Full limit of %r, want 10.0" % (turbo,))

    def test_control_the_per_call_brake_reads_no_windows_cpu(self):
        """Per-call refusals judge no Windows CPU (lane 2): read_load_per_cpu has no load average on win32."""
        import guard_load_brake
        with mock.patch.object(sys, "platform", WIN32), mock.patch.object(os, "getloadavg", side_effect=AttributeError, create=True):
            got = guard_load_brake.read_load_per_cpu()
        self.assertIsNone(got, "read_load_per_cpu gave %r on win32: the per-call brake would judge a Windows CPU" % (got,))


class Win32CriticalMemoryTest(CpuWaitHarness):
    """Critical memory on Windows: the memory share strictly over the memory-full row (`load_full`'s comparator), through the
    existing reader. No commit charge: commit use sits high on a healthy PC, so it would flap. The
    row's point is patched to 70.0, so a copied 90 would show."""

    POINT = 70.0

    def critical(self, share, cloud=False):
        import guard_load_brake
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(sys, "platform", WIN32))
            stack.enter_context(mock.patch.object(guard_load_brake, "_read_memory", lambda: share))
            stack.enter_context(mock.patch.object(guard_load_brake, "memory_point", lambda row: self.POINT))
            stack.enter_context(mock.patch.object(guard_load_brake, "is_cloud", lambda: cloud))
            return guard_load_brake._read_memory_critical()

    def test_a_share_over_the_full_row_is_critical(self):
        got = self.critical(self.POINT + 0.1)
        self.assertIs(got, True, "win32 memory %.1f%% over the Full row %.1f gave %r, want True" % (self.POINT + 0.1, self.POINT, got))

    def test_a_share_at_the_full_row_is_not_critical(self):
        got = self.critical(self.POINT)
        self.assertIs(got, False, "win32 memory at the Full row %.1f gave %r, want False: Full is strictly over, as load_full" % (self.POINT, got))

    def test_control_a_share_under_the_full_row_is_not_critical(self):
        got = self.critical(self.POINT - 10)
        self.assertIs(got, False, "win32 memory under the Full row gave %r, want False" % (got,))

    def test_a_failed_memory_read_is_unknown(self):
        got = self.critical(None)
        self.assertIsNone(got, "win32 with an unread memory share gave %r, want None (unknown holds nothing)" % (got,))

    def test_a_cloud_session_reads_no_critical_pressure(self):
        got = self.critical(self.POINT + 20, cloud=True)
        self.assertIsNone(got, "a cloud session on win32 gave %r over the Full row, want None" % (got,))

    def test_the_wait_holds_at_a_win32_critical_share_and_returns_when_it_eases(self):
        """The caller needs no platform check: wait_for_cpu holds on the real reader's True, with the CPU quiet."""
        import guard_load_brake
        clock, said, sleeps = [0.0], [], []

        def share():
            return 95.0 if clock[0] < 60 else 50.0

        def sleep(seconds):
            sleeps.append(seconds)
            clock[0] += seconds

        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(sys, "platform", WIN32))
            stack.enter_context(mock.patch.object(time, "monotonic", lambda: clock[0]))
            stack.enter_context(mock.patch.object(guard_load_brake, "_read_memory", share))
            stack.enter_context(mock.patch.object(guard_load_brake, "memory_point", lambda row: 90.0))
            stack.enter_context(mock.patch.object(guard_load_brake, "is_cloud", lambda: False))
            guard_load_brake.wait_for_cpu("lint", say=said.append, sleep=sleep, read=lambda: 0.0, platform="darwin",
                                          lift=lambda: False)
        self.assertTrue(sleeps, "the wait did not hold at a win32 memory share of 95%%, over the Full row 90: it returned at once")
        self.assertGreaterEqual(clock[0], 60, "the wait returned at fake second %s, before the share eased at 60 s" % clock[0])
        self.assertTrue(said and "memory pressure is critical" in said[0], "the wait's first line does not name critical memory: %s" % said[:1])


@unittest.skipUnless(sys.platform == "win32", "the priority class is a Windows Popen flag; Mac has taskpolicy, Linux none")
class WindowsPriorityTest(unittest.TestCase):
    """run_cmd starts CMD with a priority class from the brake mode: light below normal, normal and turbo no class."""

    def started_flags(self, mode, cloud=False, **env):
        """The creationflags that run_cmd gave Popen for CMD under MODE. A stand-in Popen runs a real no-op child."""
        import guard_core
        import guard_load_brake
        module = load_queue_module()
        seen = []
        real = subprocess.Popen

        def recording(cmd, *args, **kwargs):
            seen.append(kwargs.get("creationflags", 0))
            return real(cmd, *args, **kwargs)

        base = {"PATH": os.environ.get("PATH", ""), "SystemRoot": os.environ.get("SystemRoot", "")}
        with mock.patch.dict(os.environ, {**base, **env}, clear=True), \
                mock.patch.object(guard_load_brake, "brake_mode", lambda now=None: mode), \
                mock.patch.object(guard_core, "is_cloud", lambda: cloud), \
                mock.patch.object(subprocess, "Popen", recording):
            code = module.run_cmd([sys.executable, "-c", "pass"], None)
        self.assertEqual(code, 0, "control: the no-op child did not run clean")
        self.assertEqual(len(seen), 1, "run_cmd started %d children, want 1" % len(seen))
        return seen[0]

    def test_light_starts_cmd_below_normal(self):
        flags = self.started_flags("light")
        self.assertTrue(flags & subprocess.BELOW_NORMAL_PRIORITY_CLASS, "light: creationflags %#x lack BELOW_NORMAL" % flags)

    def test_normal_and_turbo_start_cmd_at_normal_priority(self):
        priority = (subprocess.BELOW_NORMAL_PRIORITY_CLASS | subprocess.IDLE_PRIORITY_CLASS | subprocess.HIGH_PRIORITY_CLASS
                    | subprocess.ABOVE_NORMAL_PRIORITY_CLASS | subprocess.REALTIME_PRIORITY_CLASS)
        for mode in ("normal", "turbo"):
            with self.subTest(mode):
                flags = self.started_flags(mode)
                self.assertFalse(flags & priority, "%s: creationflags %#x set a priority class" % (mode, flags))

    def test_ci_and_cloud_start_light_at_normal_priority(self):
        for what, env in (("CI", {"CI": "true"}), ("GITHUB_ACTIONS", {"GITHUB_ACTIONS": "true"})):
            with self.subTest(what):
                flags = self.started_flags("light", **env)
                self.assertFalse(flags & subprocess.BELOW_NORMAL_PRIORITY_CLASS, "%s: light still got BELOW_NORMAL" % what)
        with self.subTest("cloud"):
            flags = self.started_flags("light", cloud=True)
            self.assertFalse(flags & subprocess.BELOW_NORMAL_PRIORITY_CLASS, "cloud: light still got BELOW_NORMAL")


if __name__ == "__main__":
    unittest.main()
