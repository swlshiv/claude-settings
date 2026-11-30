#!/usr/bin/env python3
"""Cases for the CPU each compile-queue run logs (CPU queue plan, Step 1): `--work LABEL` sets `work=`, and the log line gains
`cpu_s=` and `wall_s=` after `exit=`. The CPU counts the run's whole process tree, a grandchild too. A nested run logs it as well.
A CI or GITHUB_ACTIONS run takes no slot and loads no sim-lease. Without --work the label is `compile`, and `kind=` keeps its
grant meaning. Stdlib and unittest, on Windows and POSIX, with no shell shim.

    python3 hooks/test_compile_queue_cpu.py

Each run is bin/compile-queue in a child process, with CLAUDE_CONFIG_DIR at a folder under this run's folder, so the log and the
state never reach the real ~/.claude. The granted path is a Mac path: its one case runs only on Darwin.
"""
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lint"))
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)

ROOT = os.path.dirname(HERE)
QUEUE_CMD = os.path.join(ROOT, "bin", "compile-queue")
QUEUE_MODULE = os.path.join(HERE, "compile_queue.py")
RUN_FOLDER = _test_temp.run_folder()
HANG_S = 120  # a hang guard well above one run; each run here burns about 0.5 s of CPU
BUSY_SRC = "import time\nwhile time.process_time() < 0.5: pass\n"  # a busy loop: this process reaches 0.5 s of CPU
CPU_FLOOR_S = 0.2  # a run's cpu_s must be above this: a child's own start is far below it, the busy loop is 0.5 s
GRANT_KINDS = ("taken", "takeover", "unread", "nested", "skip", "timeout", "refused", "stopped", "error")
CALLER_VARS = ("CI", "GITHUB_ACTIONS", "CLAUDE_CODE_REMOTE", "COMPILE_SLOTS", "COMPILE_SLOT_HELD", "COMPILE_QUEUE_CPUS",
               "COMPILE_QUEUE_HOST", "COMPILE_QUEUE_FROM_SIM_TEST", "COMPILE_QUEUE_WAIT_S")
QUEUE_HOST = "cpu-test-host"  # COMPILE_QUEUE_HOST: the host id is fixed, so no case reads the hardware id
NUMBER = r"^[0-9]+(\.[0-9]+)?$"


class SimLeaseLoaded(Exception):
    """Raised in place of bin/sim-lease's loader: the run loaded sim-lease."""


def clean_env(config, **extra):
    """The caller's environment with the queue's own variables stripped, CLAUDE_CONFIG_DIR at `config`, then `extra`."""
    env = {key: value for key, value in os.environ.items() if key not in CALLER_VARS}
    env.update(CLAUDE_CONFIG_DIR=config, COMPILE_QUEUE_HOST=QUEUE_HOST)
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


class CompileCpuCase(unittest.TestCase):
    """A config folder per case, under the run folder, and helpers that run the queue and read its last log line."""

    def setUp(self):
        self.config = tempfile.mkdtemp(prefix="config-", dir=RUN_FOLDER)

    def run_queue(self, args, cmd, **extra):
        """bin/compile-queue `run ARGS -- CMD` in a child process, with the caller's queue variables stripped."""
        return subprocess.run([sys.executable, QUEUE_CMD, "run", *args, "--", *cmd], env=clean_env(self.config, **extra),
                              stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", errors="replace", timeout=HANG_S)

    def last_run(self, label):
        """The fields of the last compile-queue log line, as a dict. The case fails when the run wrote no line."""
        try:
            with open(os.path.join(self.config, "state", "compile-queue.log"), encoding="utf-8") as handle:
                lines = handle.read().splitlines()
        except FileNotFoundError:
            lines = []
        self.assertTrue(lines, "%s: the run wrote no compile-queue log line" % label)
        return dict(re.findall(r"(\w+)=(\S+)", lines[-1]))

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


class CpuLogTest(CompileCpuCase):
    """The CPU and the work label on each log line, on the skip path (Windows and no-op hosts) and the granted path (a Mac)."""

    def test_work_label_and_cpu_on_the_direct_child(self):
        proc = self.run_queue(["--work", "lint"], busy_cmd())
        self.assert_exit(proc)
        fields = self.last_run("--work lint")
        self.assertEqual(fields.get("work"), "lint", "work=%s: --work lint did not name the run" % fields.get("work"))
        self.assert_cpu_logged(fields, "the busy loop of the direct child")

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

    def test_control_exit_code_passes_through(self):
        """Green on main: the run returns CMD's exit code. It proves the harness reaches the queue and its result."""
        proc = self.run_queue([], [sys.executable, "-c", "import sys; sys.exit(3)"])
        self.assertEqual(proc.returncode, 3, "exit %s: the run did not return CMD's code 3" % proc.returncode)

    @unittest.skipUnless(sys.platform == "darwin",
                         "the granted path is the Mac's: Windows and Linux take the skip path, so no slot is granted there")
    def test_granted_run_logs_cpu(self):
        proc = self.run_queue(["--work", "lint"], busy_cmd(), COMPILE_QUEUE_CPUS="4")
        self.assert_exit(proc)
        fields = self.last_run("granted --work lint")
        self.assertEqual(fields.get("kind"), "taken", "kind=%s: a fresh store grants the slot at once" % fields.get("kind"))
        self.assertEqual(fields.get("work"), "lint", "work=%s: --work lint did not name the granted run" % fields.get("work"))
        self.assert_cpu_logged(fields, "the busy loop of the granted run")


class NoOpRunTest(CompileCpuCase):
    """A CI or GITHUB_ACTIONS run skips the queue: it takes no slot, logs kind=skip, and loads no sim-lease."""

    def check_noop(self, var):
        env = clean_env(self.config, **{var: "true"})
        module = load_queue_module()

        def loaded_sim_lease():
            raise SimLeaseLoaded()

        with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(module, "sim_lease", loaded_sim_lease):
            try:
                rc = module.main(["run", "--", sys.executable, "-c", "pass"])
            except SimLeaseLoaded:
                self.fail("%s=true: the run loaded sim-lease, so it did not skip at once" % var)
        self.assertEqual(rc, 0, "%s=true: exit %s, want 0" % (var, rc))
        fields = self.last_run("%s=true" % var)
        self.assertEqual(fields.get("kind"), "skip", "%s=true: kind=%s, want skip" % (var, fields.get("kind")))
        self.assertEqual(fields.get("slot"), "-", "%s=true: a slot was taken (slot=%s)" % (var, fields.get("slot")))

    def test_ci_true_takes_no_slot_and_loads_no_sim_lease(self):
        self.check_noop("CI")

    def test_github_actions_true_takes_no_slot_and_loads_no_sim_lease(self):
        self.check_noop("GITHUB_ACTIONS")


if __name__ == "__main__":
    unittest.main()
