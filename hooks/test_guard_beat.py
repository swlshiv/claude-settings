#!/usr/bin/env python3
"""The progress beat of hooks/test_guard.py (decision stall-watch).

A full run of test_guard.py can print nothing for minutes, and the stall watch then reports a stall on a
healthy run. The runner owes a line at least every GUARD_HEARTBEAT seconds of quiet (default 60). The line
goes to stderr, flushed, and is appended to STALL_WATCH_BEAT when that is set. Each run class runs test_guard.py
on one family (FAMILY: cases and no log check of its own, so a family run does not build every fixture; the class
FamilyBuildsNoFixture holds it to that) and reads what it printed. The watch classes run that family under hooks/stall_watch.py with a short limit. The defs classes run
the beat's own defs with a fake clock, so no suite runs. Two cases judge by a count, not by wall time, so machine
load cannot move them: DefaultIntervalOnFakeClock counts checkpoints on a fake clock, with the suite's own default
line, and WatcherOnFakeClock runs stall_watch.watch() in this process on a fake clock, where each sleep is one tick
and moves it 0.2 s. The run folder and its sweep are the shared helper's (lint/_test_temp.py); its sweep is proved in
lint/test_find_copies.py. The class HoldersEndWithTheRun proves that a run which exits early stops the holders its
kill cases started.

This file also holds the runner's own proofs of its crash scan and its registration hygiene (classes CrashScan and
RegistrationHygiene). Each runs the runner on a section set of its own, so no suite case is in them.

The GuardShardParts classes pin GUARD_JOBS: a shard run as several processes.

The GuardLoader classes pin how a guard start is loaded. Every guard start runs through hooks/launch_guard.py beside
the guard, as settings.json does (test_guard.py guard_start). GuardLoaderCount counts the compiles of the guard and of
each of its modules in those starts: one from a cold cache, none from a warm one, also under PYTHONDONTWRITEBYTECODE=1.
GuardLoaderCache pins that a stale, corrupt, truncated, empty or other-version cache is rebuilt with the uncached
verdicts. GuardLoaderLocation pins where the cache lives and that a read-only or missing cache folder changes no
verdict. GuardLoaderCachePath pins that the longest guard cache path keeps its margin under Windows's path limit.
GuardLauncher pins that the settings.json guard command names the launcher, and that without the launcher
the same command falls back to the guard with the same verdict. Each runs test_guard.py as a child on one existing
family of the real suite (LOADER_FAMILY, the same family as FAMILY), so a case costs one child run and no clock is read.

    python3 hooks/test_guard_beat.py
"""
import ast
import concurrent.futures
import contextlib
import importlib.util
import io
import json
import math
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
from collections import namedtuple
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(HERE, "..", "lint"))
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (the one home, lint/_test_temp.py)
sys.path.insert(0, HERE)
import mutate_shared  # noqa: E402  module_files and guard_tree: the one home of the guard's module list and copy
import stall_watch  # noqa: E402  the watcher, and its exit code on a stall (STALL_EXIT)
import guard_merge  # noqa: E402  merge_module: the merge tool's own FAIL-line parser, read by merge.failing_line

RUN_FOLDER = _test_temp.run_folder()
CONFIG_DIR = os.path.join(RUN_FOLDER, "config")
os.makedirs(CONFIG_DIR)
SUITE = os.path.join(HERE, "test_guard.py")
SUITE_CMD = [sys.executable, SUITE]
WATCHER = os.path.join(HERE, "stall_watch.py")
FAMILY = "sendmessage-session-id"  # builds no full fixture set, and holds both allow and deny cases
TINY = "0.001"  # a quiet stretch of a millisecond: every checkpoint that finds one beats
OFF = "100000"  # a quiet stretch no run reaches: the beat never fires
WATCH_QUIET = "8"  # the watcher's limit in seconds: above the ~2 s import and registration, far below 300 s
TIMEOUT = 2400 if os.name == "nt" else 900  # a bound against a hang, never an assert. On this PC alone one child run of hooks/test_guard.py, on a family that built every fixture, took 731 s, so Windows gets 2400 s; POSIX keeps 900 s
CLEAN_WAIT = 10.0  # seconds for a run's holders to end once the run is down: a hang cap, never a pause
REAL_SECTIONS = os.path.normpath(os.path.join(HERE, "..", "tests", "guard"))  # the section files the runner loads
PY_SLEEP = [sys.executable, "-c", "import time; time.sleep(300)"]  # a holder: it ends when the test ends it
PY_IGNORES_TERM = [sys.executable, "-c", "import signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); "
                                         "print('ready', flush=True); time.sleep(300)"]
DEFAULT_RUN_SECONDS = 32  # a short quiet stretch: 128 checkpoints, 0.25 s of quiet apart
FAKE_JOB_TICKS = 150  # the fake job ends at this watcher sleep: 30 fake seconds at 0.2 s a sleep
FAKE_BEAT_TICKS = 35  # with beats on, the fake job writes one beat line every 35 sleeps: one each 7 fake seconds
FAKE_PID = 0  # the fake watch's job pid; the faked job state ignores it
MAX_TICKS = 1000  # a fake watch still running at this sleep has not returned: a failure, not a hang
MAX_READS = 20000  # a fake watch that reads the clock this often without a sleep spins: a failure, not a hang
BEAT = "test_guard: still running"  # the beat line's prefix; a case line starts with PASS, FAIL or SKIP
CASE_START = ("PASS", "FAIL", "SKIP")
SUMMARY = "test_guard PASS:"  # the last line of a family run that passed
# Set by a wrapper or an outer run. A child of this test must not read them. PYTHONUNBUFFERED would
# make stdout unbuffered whatever the runner flushes, so a missing flush could not show.
INHERITED = ("STALL_WATCH_BEAT", "GUARD_HEARTBEAT", "GUARD_FAMILY", "GUARD_SHARD", "GUARD_TESTS",
             "MUTATE_ONLY", "GUARD_TIMING", "PYTHONUNBUFFERED", "GUARD_SECTION_DIR", "GUARD_HOLDER_RECORD",
             "VERDICT_HANG_SECONDS", "VERDICT_FULL_LOG", "GUARD_JOBS", "GUARD_PART", "FIXTURELESS_SHARD")

Run = namedtuple("Run", "rc out err")
Watched = namedtuple("Watched", "watch_rc watch_out job_rc job_out")


def case_lines(text):
    return [line for line in text.splitlines() if line.startswith(CASE_START)]


def beat_lines(text):
    return [line for line in text.splitlines() if line.startswith(BEAT)]


def suite_env(heartbeat=None, beat_file=None):
    """The environment of one family run: the caller's, minus the knobs of an outer run, plus this run's."""
    env = {k: v for k, v in os.environ.items() if k not in INHERITED}
    env["GUARD_FAMILY"] = FAMILY
    env["CLAUDE_CONFIG_DIR"] = CONFIG_DIR
    if heartbeat is not None:
        env["GUARD_HEARTBEAT"] = heartbeat
    if beat_file is not None:
        env["STALL_WATCH_BEAT"] = beat_file
    return env


def run_suite(heartbeat=None, beat_file=None, merged=False):
    """Run test_guard.py on FAMILY and return a Run. With merged, stdout and stderr share one file, so
    the order of lines is the order they were written; otherwise stdout is a pipe and stderr is a file.
    stderr is never a pipe: a `sleep` the suite leaves behind holds a pipe open, and the run would wait."""
    env = suite_env(heartbeat, beat_file)
    with tempfile.TemporaryFile(dir=RUN_FOLDER) as err:
        if merged:
            with tempfile.TemporaryFile(dir=RUN_FOLDER) as out:
                rc = subprocess.run(SUITE_CMD, stdout=out, stderr=subprocess.STDOUT, env=env,
                                    timeout=TIMEOUT).returncode
                out.seek(0)
                return Run(rc, out.read().decode("utf-8", "replace"), "")
        done = subprocess.run(SUITE_CMD, stdout=subprocess.PIPE, stderr=err, env=env, timeout=TIMEOUT)
        err.seek(0)
        return Run(done.returncode, done.stdout.decode("utf-8", "replace"),
                   err.read().decode("utf-8", "replace"))


def kill_job(job):
    """End a job this test started, and what it started, when the test ends while the job still runs. TERM goes to the
    job's own pid first, so a runner that handles it runs its holder reap. After CLEAN_WAIT the job's session gets
    SIGKILL, which reaches a child that did not handle TERM."""
    try:
        os.kill(job.pid, signal.SIGTERM)
    except OSError:
        pass
    try:
        job.wait(timeout=CLEAN_WAIT)
        return
    except subprocess.TimeoutExpired:
        pass
    try:
        os.killpg(job.pid, signal.SIGKILL)  # the job's own session (start_new_session)
    except (AttributeError, OSError):
        job.kill()


EARLY_EXIT = "refused-by-the-test"  # a GUARD_TESTS value the runner refuses before any case runs
EARLY_EXIT_RC = 2  # the runner's exit for a value it refuses
NOTHING_RAN = "Nothing ran."


def read_pids(path):
    """The pids in a record file the runner wrote, or [] when it wrote none."""
    try:
        with open(path, encoding="utf-8") as record:
            return [int(line) for line in record.read().split()]
    except OSError:
        return []


def run_ps(args):
    """The stdout of `ps` with `args`. With ps missing from PATH it raises, and the error names ps missing, so a caller
    never reads the silence as a process table with no processes in it."""
    try:
        return subprocess.run(["ps"] + args, capture_output=True, text=True, timeout=30).stdout
    except FileNotFoundError as err:
        raise RuntimeError("ps missing from PATH, so the process table cannot be read: %s" % err) from err


def group_members(group):
    """The pids of the live processes in process group `group`. The child leads its own group (start_new_session),
    so a holder that did not call setsid is in it. A zombie is not listed: its exit is over."""
    rows = run_ps(["-axo", "pid=,pgid=,stat="]).splitlines()
    members = []
    for row in rows:
        fields = row.split()
        if len(fields) == 3 and fields[1] == str(group) and not fields[2].startswith("Z"):
            members.append(int(fields[0]))
    return members


def still_alive(pids):
    """The pids that have not ended. A zombie has ended: its exit waits only to be collected."""
    alive = []
    for pid in pids:
        stat = run_ps(["-o", "stat=", "-p", str(pid)]).strip()
        if stat and not stat.startswith("Z"):
            alive.append(pid)
    return alive


def start_time(pid):
    """The start time ps gives `pid` now: what a holder's record holds from the moment it starts."""
    return run_ps(["-o", "lstart=", "-p", str(pid)]).strip()


def pids_and_cwds():
    """{pid: cwd} for each live process: /proc on Linux, lsof -Fn on macOS (lsof prints a cwd path, never arguments)."""
    pids = [int(row) for row in run_ps(["-axo", "pid="]).split() if row.isdigit()]
    cwds = {}
    if os.path.isdir("/proc/self/cwd"):
        for pid in pids:
            try:
                cwds[pid] = os.readlink("/proc/%d/cwd" % pid)
            except OSError:
                pass
        return cwds
    done = subprocess.run(["lsof", "-a", "-d", "cwd", "-Fn", "-p", ",".join(str(pid) for pid in pids)],
                          capture_output=True, text=True, timeout=120)
    pid = None
    for line in done.stdout.splitlines():
        if line.startswith("p"):
            pid = int(line[1:])
        elif line.startswith("n") and pid is not None:
            cwds[pid] = line[1:]
    return cwds


def run_holders(child_pid, folders):
    """The live pids a kill child started, found without its help: each process whose working directory lies under one
    of `folders` (the child's own cwd, which its holders inherit) or in the child's run folder (<child pid>-<32 hex>,
    where its cases keep their fixtures). The test's own pid and the child's are left out."""
    run = re.compile(r"(^|/)%d-[0-9a-f]{32}(/|$)" % child_pid)
    real = [os.path.realpath(folder) for folder in folders]
    skip = (child_pid, os.getpid())
    found = []
    for pid, cwd in pids_and_cwds().items():
        if pid in skip:
            continue
        if run.search(cwd) or any(cwd == folder or cwd.startswith(folder + os.sep) for folder in real):
            found.append(pid)
    return found


class NoOwned:
    """Stands in for the kill section's OWNED sleep, which the reap kills and waits for."""

    def kill(self):
        pass

    def wait(self, timeout=None):
        return 0


def reap_namespace(pids, starts, cap=5.0, on_signal=None):
    """hooks/test_guard.py's reap in a namespace of its own, over the holders `pids` with the start times `starts` they
    recorded. The os, subprocess and clock are real. The signal module is a stand-in, since the reap's TERM handling
    would otherwise change this test process. HOLDER_WAIT is `cap`, a hang cap. `on_signal`, when given, runs at each
    signal call the reap makes, so a test can raise an interrupt at the call it names. The names the file has are run:
    stop_holders and holder_ended always, and the newer helpers when the file has them."""
    hup = {"SIGHUP": signal.SIGHUP} if hasattr(signal, "SIGHUP") else {}  # the reap ignores HUP only where the module has it
    fake_signal = types.SimpleNamespace(SIGTERM=signal.SIGTERM, SIGINT=signal.SIGINT, SIG_IGN=signal.SIG_IGN,
                                        signal=on_signal or (lambda *args: None), **hup)
    return Defs(["stop_holders", "holder_ended"],
                optional=["reap_holders", "holder_start", "proc_fields", "ps_on_path"],
                extra={"os": os, "subprocess": subprocess, "signal": fake_signal, "time": time,
                       "OWNED": NoOwned(), "ORPHAN_PIDS": list(pids), "HOLDER_STARTS": dict(starts),
                       "HOLDER_RECORD": "", "HOLDER_WAIT": cap, "HOLDERS_STOPPED": []})


def section_folder_with_unknown_family(name):
    """A section folder: a symlink to each real section, and one more section, numbered above them all, that sets a FAMILY
    FAMILIES does not name and holds one case under it. The sections load and the kill section starts its holders, and
    the run then stops at its family check. Symlinks, so no section is copied."""
    folder = os.path.join(RUN_FOLDER, name)
    os.makedirs(folder)
    for entry in sorted(os.listdir(REAL_SECTIONS)):
        if entry.endswith(".py"):
            os.symlink(os.path.join(REAL_SECTIONS, entry), os.path.join(folder, entry))
    with open(os.path.join(folder, "s99999-unknown-family.py"), "w", encoding="utf-8") as f:
        f.write('# section 99999\nFAMILY = "not-a-family"\n'
                'sh("holders: a case under a family FAMILIES does not name", "echo hi", "allow", cwd=NOGIT)\n')
    return folder


class KillRun:
    """One runner child, in its own session, its own cwd and its own record file. The holders it starts inherit that cwd,
    so finish() can find them when the runner's own reap cannot be trusted to have run."""

    def __init__(self, name, family="kill", tests=None, section_dir=None, record=None, preexec=None):
        self.cwd = os.path.join(RUN_FOLDER, name + "-cwd")
        os.makedirs(self.cwd, exist_ok=True)
        self.record = record or os.path.join(RUN_FOLDER, name + "-holders.txt")
        self.out_path = os.path.join(RUN_FOLDER, name + "-out.txt")
        env = suite_env()
        env["GUARD_HOLDER_RECORD"] = self.record
        if family:
            env["GUARD_FAMILY"] = family
        if tests:
            env["GUARD_TESTS"] = tests
        if section_dir:
            env["GUARD_SECTION_DIR"] = section_dir
        with open(self.out_path, "wb") as out:  # preexec runs in the child before the runner starts (POSIX only)
            self.child = subprocess.Popen(SUITE_CMD, stdout=out, stderr=subprocess.STDOUT, env=env, cwd=self.cwd,
                                          start_new_session=True, preexec_fn=preexec)

    def output(self):
        with open(self.out_path, encoding="utf-8", errors="replace") as f:
            return f.read()

    def wait_exit(self, cap):
        """The run's exit code once it ends, or None when it is still running after `cap` seconds."""
        try:
            return self.child.wait(timeout=cap)
        except subprocess.TimeoutExpired:
            return None

    def wait_for_output(self, prefixes, cap):
        """True once the run has printed a line that starts with one of `prefixes`. False when `cap` seconds pass first,
        or the run ends first. A hang cap, never a pause: it polls the output file."""
        deadline = time.monotonic() + cap
        while True:
            if any(line.startswith(prefixes) for line in self.output().splitlines()):
                return True
            if time.monotonic() >= deadline or self.child.poll() is not None:
                return False
            time.sleep(0.05)

    def wait_for_record(self, cap):
        """True once the run has written its holder record, which its reap writes first. False when `cap` seconds pass
        first, or the run ends first. A hang cap, never a pause: it polls the record file."""
        deadline = time.monotonic() + cap
        while True:
            if read_pids(self.record):
                return True
            if time.monotonic() >= deadline or self.child.poll() is not None:
                return False
            time.sleep(0.02)

    def holders_alive(self):
        """The holders of this run still alive: the pids its record lists, its process group, and the processes its
        cwd and run folder place in it. The record misses a run that died before its reap; the group misses a holder
        that called setsid; the cwd finds both."""
        pids = set(read_pids(self.record)) | set(group_members(self.child.pid)) | set(run_holders(self.child.pid, [self.cwd]))
        pids.discard(self.child.pid)
        return still_alive(sorted(pids))

    def finish(self):
        """End the run and every holder it left, and return the holders still alive once the run was down, before that
        cleanup. A run still up is ended by kill_job, which is the timeout path. The caller asserts on the return value.
        Whatever it returns, this leaves none running: the test ends what it finds, so a red run leaks none."""
        if self.child.poll() is None:
            kill_job(self.child)
        else:
            self.child.wait()
        left = self.holders_alive()
        deadline = time.monotonic() + CLEAN_WAIT
        while left and time.monotonic() < deadline:
            time.sleep(0.05)
            left = self.holders_alive()
        for pid in left:
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass
        return left


def watched_run(name, heartbeat):
    """Run one family in the background under hooks/stall_watch.py, as the stall watch runs a background job.
    The job writes its output to a file the watcher does not read, and the watcher's --log is an idle file,
    so the beat file is the only thing the watcher reads. The watcher exits 0 when the job ends, or 3 after
    WATCH_QUIET seconds with no byte. After a stall the job runs on and is waited for, so its own cleanup runs."""
    beat_file = os.path.join(RUN_FOLDER, name + "-beat.txt")
    job_file = os.path.join(RUN_FOLDER, name + "-job.txt")
    idle_file = os.path.join(RUN_FOLDER, name + "-idle.txt")
    open(beat_file, "w").close()  # the stall-watch wrapper creates the beat file first (`: > BEAT`)
    open(idle_file, "w").close()
    with open(job_file, "wb") as out:
        job = subprocess.Popen(SUITE_CMD, stdout=out, stderr=subprocess.STDOUT,
                               env=suite_env(heartbeat, beat_file), start_new_session=True)
    # The watcher counts the CPU time of the process tree it watches as life (decision stall-watch), and a family
    # run works all the while. So it watches a stand-in that blocks on a pipe, uses no CPU, and exits when the
    # job ends: the beat file stays the only thing it can read.
    standin = subprocess.Popen([sys.executable, "-c", "import sys; sys.stdin.read()"], stdin=subprocess.PIPE)
    waiter = threading.Thread(target=lambda: (job.wait(), standin.stdin.close()), daemon=True)
    waiter.start()
    try:
        watcher = subprocess.run([sys.executable, WATCHER, "--watch-pid", str(standin.pid), "--log", idle_file,
                                  "--quiet", WATCH_QUIET, "--beat", beat_file],
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=TIMEOUT)
        job_rc = job.wait(timeout=TIMEOUT)
    finally:
        if job.poll() is None:
            kill_job(job)
        waiter.join(timeout=30)
        standin.wait(timeout=30)
    with open(job_file, "rb") as f:
        job_out = f.read().decode("utf-8", "replace")
    return Watched(watcher.returncode, watcher.stdout.decode("utf-8", "replace"), job_rc, job_out)


class FakeClock:
    """The watcher's clock. `monotonic` reads the fake time; `sleep` moves it by the sleep's length and counts a tick.
    The watcher's sleeps are the unit of time here, so a stall is a count of ticks. The guards turn a watch that
    never sleeps, or never returns, into an AssertionError, never a hang."""

    def __init__(self, on_tick):
        self.now = 0.0
        self.ticks = 0
        self.reads = 0
        self.on_tick = on_tick

    def monotonic(self):
        self.reads += 1
        if self.reads > MAX_READS:
            raise AssertionError("the watcher read the clock %d times without a sleep: a loop that never sleeps"
                                 % self.reads)
        return self.now

    def sleep(self, seconds):
        self.ticks += 1
        if self.ticks > MAX_TICKS:
            raise AssertionError("the watcher ran %d sleeps without returning: the fake job ended at sleep %d"
                                 % (self.ticks, FAKE_JOB_TICKS))
        self.now += seconds
        self.on_tick(self.ticks)


FakeWatch = namedtuple("FakeWatch", "rc out reports beats_written")


def watch_on_fake_clock(name, beats):
    """Run hooks/stall_watch.py's watch() in this process on a fake clock. The fake job ends at FAKE_JOB_TICKS. With
    beats on, it writes one beat line every FAKE_BEAT_TICKS sleeps, into the beat file the watch reads. A stall is
    recorded, not printed, so a stall ends the watch with a count and no ps call. The job state is faked too: no
    process starts, so nothing here depends on load."""
    beat_file = os.path.join(RUN_FOLDER, name + "-beat.txt")
    idle_file = os.path.join(RUN_FOLDER, name + "-idle.txt")  # the watch's log: idle, so only the beat file counts
    open(beat_file, "w").close()
    open(idle_file, "w").close()
    written = []

    def on_tick(tick):
        if beats and tick <= FAKE_JOB_TICKS and tick % FAKE_BEAT_TICKS == 0:
            with open(beat_file, "a", encoding="utf-8") as f:
                f.write("%s, fake job at sleep %d\n" % (BEAT, tick))
            written.append(tick)

    clock = FakeClock(on_tick)
    reports = []

    def job_state(pid):
        return stall_watch.JobState("S" if clock.ticks < FAKE_JOB_TICKS else "")

    def record(*args, **kwargs):
        reports.append(args)

    out = io.BytesIO()
    text = io.TextIOWrapper(out, encoding="utf-8", write_through=True)
    fake_time = types.SimpleNamespace(monotonic=clock.monotonic, sleep=clock.sleep)
    with mock.patch.object(stall_watch, "time", fake_time), \
            mock.patch.object(stall_watch, "job_state", job_state), \
            mock.patch.object(stall_watch, "report", record), \
            contextlib.redirect_stdout(text):
        rc = stall_watch.watch(FAKE_PID, idle_file, float(WATCH_QUIET), (), beat_file)
    return FakeWatch(rc, out.getvalue().decode("utf-8", "replace"), len(reports), len(written))


def checkpoints(defs, seconds, step):
    """One checkpoint every `step` seconds of fake quiet for `seconds`, the clock moving with them. The count of
    checkpoints is the work, so no wall second is read."""
    count = int(round(seconds / step))
    for i in range(1, count + 1):
        defs.now = i * step
        defs.call("beat", "case %d, before it runs" % i)
    return count


class Defs:
    """The named top-level defs of hooks/test_guard.py, run in one namespace with a fake clock (`now`) and a
    fake print (`printed`), so a beat is measured without running the suite. A def that is missing from the
    file fails here, so a moved beat cannot pass by vanishing."""

    def __init__(self, names, heartbeat=60.0, beat_file="", extra=None, optional=()):
        with open(SUITE, encoding="utf-8") as f:
            tree = ast.parse(f.read(), SUITE)
        found = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}
        missing = [name for name in names if name not in found]
        if missing:
            raise AssertionError("hooks/test_guard.py has no top-level def %s: the beat moved, so this test "
                                 "must follow it" % missing[0])
        self.now = 0.0
        self.printed = []
        self.ns = {
            "math": math,
            "sys": sys,
            "time": types.SimpleNamespace(monotonic=lambda: self.now),
            "print": lambda *args, **kw: self.printed.append(" ".join(str(a) for a in args)),
            "GUARD_HEARTBEAT": float(heartbeat),
            "BEAT_FILE": beat_file,
            "QUIET_SINCE": [0.0],
        }
        self.ns.update(extra or {})  # a caller's stand-ins for the names the defs use: a fake signal, or the real os
        # `optional` names run when the file has them, so a def a later change adds does not fail an older file
        chosen = [found[name] for name in names] + [found[name] for name in optional if name in found]
        module = ast.Module(body=chosen, type_ignores=[])
        ast.fix_missing_locations(module)
        exec(compile(module, SUITE, "exec"), self.ns)

    def call(self, name, *args):
        return self.ns[name](*args)

    def assign(self, name, environ):
        """Run the suite's own top-level line `name = ...` with os.environ replaced by environ, and keep the value in
        the namespace. The value is the one the suite computes, not a copy of it here."""
        with open(SUITE, encoding="utf-8") as f:
            tree = ast.parse(f.read(), SUITE)
        lines = [node for node in tree.body if isinstance(node, ast.Assign)
                 and any(isinstance(t, ast.Name) and t.id == name for t in node.targets)]
        if len(lines) != 1:
            raise AssertionError("hooks/test_guard.py has %d top-level lines for %s, want 1: the setting moved, so "
                                 "this test must follow it" % (len(lines), name))
        self.ns["os"] = types.SimpleNamespace(environ=environ)
        module = ast.Module(body=lines, type_ignores=[])
        ast.fix_missing_locations(module)
        exec(compile(module, SUITE, "exec"), self.ns)
        return self.ns[name]


class UnderPipe(unittest.TestCase):
    """stdout is a pipe, as under `| tail`. The beat must still reach stderr and the beat file, and the run
    must still pass: the beat changes no verdict."""

    @classmethod
    def setUpClass(cls):
        cls.beat_file = os.path.join(RUN_FOLDER, "stall-watch-beat.txt")
        open(cls.beat_file, "w").close()  # the stall-watch wrapper creates the beat file first (`: > BEAT`)
        cls.captured = run_suite(heartbeat=TINY, beat_file=cls.beat_file)

    def test_the_run_exits_zero_with_its_summary(self):
        self.assertEqual(self.captured.rc, 0, "the run with the beat on exited %d, not 0" % self.captured.rc)
        self.assertIn(SUMMARY, self.captured.out, "the run with the beat on printed no summary line")

    def test_the_run_reaches_its_cases(self):
        self.assertTrue(case_lines(self.captured.out), "no case line on stdout: the run never reached a case")

    def test_the_beat_reaches_stderr_under_a_pipe(self):
        self.assertTrue(beat_lines(self.captured.err), "no beat line on stderr while stdout was a pipe")

    def test_the_beat_file_is_appended(self):
        with open(self.beat_file, encoding="utf-8", errors="replace") as f:
            self.assertTrue(beat_lines(f.read()), "STALL_WATCH_BEAT holds no beat line after the run")


class BetweenCases(unittest.TestCase):
    """stdout and stderr share one file. A beat must fall between two case lines: that shows the beat
    fires during the run, not at import, and that each case line is flushed as it is printed (a held
    line would land after every beat). The run must also exit 0 with its summary."""

    @classmethod
    def setUpClass(cls):
        cls.captured = run_suite(heartbeat=TINY, merged=True)
        cls.lines = cls.captured.out.splitlines()

    def test_the_run_exits_zero_with_its_summary(self):
        self.assertEqual(self.captured.rc, 0, "the run with the beat on exited %d, not 0" % self.captured.rc)
        self.assertIn(SUMMARY, self.captured.out, "the run with the beat on printed no summary line")

    def test_a_beat_falls_between_the_first_two_case_lines(self):
        cases = [i for i, line in enumerate(self.lines) if line.startswith(CASE_START)]
        self.assertGreaterEqual(len(cases), 2, "fewer than two case lines: the run did not reach two cases")
        beats = [i for i, line in enumerate(self.lines) if line.startswith(BEAT)]
        self.assertTrue([i for i in beats if cases[0] < i < cases[1]],
                        "no beat between case lines %d and %d" % (cases[0] + 1, cases[1] + 1))


class DefaultIntervalOnFakeClock(unittest.TestCase):
    """Control: with GUARD_HEARTBEAT unset, a short quiet stretch prints no beat at the suite's default interval. No
    suite runs. The defs are the suite's parse_heartbeat and beat, and the interval is the suite's own default line,
    run with an empty environment, not a copy of it here. The stretch is counted on a fake clock: a checkpoint every
    0.25 s of fake quiet, DEFAULT_RUN_SECONDS in all."""

    def test_no_beat_in_a_short_quiet_stretch_at_the_default_interval(self):
        beat_file = os.path.join(RUN_FOLDER, "default-run-beat.txt")
        open(beat_file, "w").close()
        defs = Defs(["parse_heartbeat", "beat"], beat_file=beat_file)
        defs.assign("GUARD_HEARTBEAT", {})  # GUARD_HEARTBEAT unset
        checkpoints(defs, seconds=DEFAULT_RUN_SECONDS, step=0.25)
        self.assertEqual(len(defs.printed), 0, "%d beats printed in %d fake s of quiet under the default interval: %r"
                         % (len(defs.printed), DEFAULT_RUN_SECONDS, defs.printed[:1]))
        with open(beat_file, encoding="utf-8") as f:
            self.assertEqual(f.read(), "", "a beat was appended to the beat file in a short quiet stretch under the "
                             "default interval")
        # Control: the same instrument prints one beat once one gap runs past the same interval.
        control_file = os.path.join(RUN_FOLDER, "default-control-beat.txt")
        open(control_file, "w").close()
        control = Defs(["parse_heartbeat", "beat"], beat_file=control_file)
        interval = control.assign("GUARD_HEARTBEAT", {})
        checkpoints(control, seconds=DEFAULT_RUN_SECONDS, step=0.25)
        control.now = DEFAULT_RUN_SECONDS + interval + 1.0
        control.call("beat", "control, after one gap past the interval")
        quiet = DEFAULT_RUN_SECONDS + interval + 1.0
        self.assertEqual(len(control.printed), 1, "%.0f s of quiet past the default interval printed %d beats, want 1: "
                         "the beat cannot fire, so the quiet stretch proves nothing" % (quiet, len(control.printed)))


class InvalidHeartbeat(unittest.TestCase):
    def test_an_invalid_value_exits_with_a_message(self):
        for value in ("abc", "0", "nan"):
            with self.subTest(value=value):
                run = run_suite(heartbeat=value, merged=True)
                self.assertNotEqual(run.rc, 0, "GUARD_HEARTBEAT=%s was accepted: the run exited 0" % value)
                self.assertIn("GUARD_HEARTBEAT", run.out,
                              "GUARD_HEARTBEAT=%s exited with no message that names it" % value)
                self.assertFalse(case_lines(run.out), "GUARD_HEARTBEAT=%s ran cases before it failed" % value)


class DefaultInterval(unittest.TestCase):
    def test_the_unset_interval_is_at_most_120_seconds(self):
        value = Defs(["parse_heartbeat"]).call("parse_heartbeat", "")  # "" is GUARD_HEARTBEAT unset
        self.assertTrue(0 < value <= 120, "the unset GUARD_HEARTBEAT is %r seconds: decision stall-watch wants "
                                          "a line at least every 120 s" % value)


class BeatCost(unittest.TestCase):
    """A quiet stretch of N seconds at interval I writes about N / I beat lines to the beat file, however
    many checkpoints it holds: the cost is set by the quiet time, not by the number of cases."""

    def test_a_full_quiet_stretch_writes_one_line_per_interval(self):
        beat_file = os.path.join(RUN_FOLDER, "cost-full.txt")
        open(beat_file, "w").close()
        defs = Defs(["beat"], heartbeat=10.0, beat_file=beat_file)
        count = checkpoints(defs, seconds=100, step=0.5)  # 200 checkpoints in 100 s at I = 10 s
        with open(beat_file, encoding="utf-8") as f:
            lines = f.read().splitlines()
        self.assertEqual(len(lines), 100 // 10, "%d s of quiet at I = 10 s over %d checkpoints wrote %d beat "
                                                "lines, want 10: one per interval" % (100, count, len(lines)))
        self.assertEqual(len(defs.printed), len(lines), "a beat was appended to the file but not printed")

    def test_a_stretch_with_no_quiet_time_writes_nothing(self):
        beat_file = os.path.join(RUN_FOLDER, "cost-empty.txt")
        open(beat_file, "w").close()
        defs = Defs(["beat"], heartbeat=10.0, beat_file=beat_file)
        for i in range(50):  # the clock never moves: no quiet time at all
            defs.call("beat", "case %d, before it runs" % i)
        with open(beat_file, encoding="utf-8") as f:
            self.assertEqual(f.read(), "", "a beat was written with no quiet time: the interval check is gone")


class WatcherOnFakeClock(unittest.TestCase):
    """The beat on, under stall_watch.watch() on a fake clock. No job starts: the fake job's state, its beats and its
    end are all faked, so the stall count depends on no load. The control is the same watch with no beats, which must
    stall at the same limit. The beats come every 7 fake seconds, under the 8 s limit, so a watch that stalls on a
    gap of 5 to 7 s goes red here."""

    def test_the_watcher_reports_no_stall(self):
        on = watch_on_fake_clock("fake-beat-on", beats=True)
        off = watch_on_fake_clock("fake-beat-off", beats=False)  # control: silence on the same watch must stall
        self.assertEqual(on.reports, 0, "the watcher reported a stall on a fake job that wrote a beat every %.0f fake "
                         "seconds under the %s s limit" % (FAKE_BEAT_TICKS * 0.2, WATCH_QUIET))
        self.assertEqual(on.rc, 0, "the watcher returned %r on a fake job that ended, not 0" % on.rc)
        self.assertEqual(len(beat_lines(on.out)), on.beats_written, "the watcher relayed %d beat lines of the %d the "
                         "fake job wrote" % (len(beat_lines(on.out)), on.beats_written))
        self.assertEqual(off.rc, stall_watch.STALL_EXIT, "the fake watch with no beat returned %r, not a stall: the "
                         "watch cannot fire, so the no-stall arm proves nothing" % off.rc)


class WatchedBeatOn(unittest.TestCase):
    """The beat on, under the watcher, with a real job. The job must pass first: a crash at import would also end with
    no stall. The relay case shows a real job's beat reaches the watcher. The no-stall case is WatcherOnFakeClock's,
    which starts no job."""

    @classmethod
    def setUpClass(cls):
        cls.watched = watched_run("watch-on", TINY)

    def test_the_job_exits_zero_with_its_summary(self):
        self.assertEqual(self.watched.job_rc, 0, "the watched run with the beat on exited %r, not 0"
                         % self.watched.job_rc)
        self.assertIn(SUMMARY, self.watched.job_out, "the watched run with the beat on printed no summary line")

    def test_the_watcher_relays_the_beat_from_the_beat_file(self):
        self.assertTrue(beat_lines(self.watched.watch_out), "the watcher relayed no beat line from the beat file")


class WatchedBeatOff(unittest.TestCase):
    """Control: the beat off, at the same watcher limit. No byte reaches the watcher for WATCH_QUIET seconds,
    so it must report a stall on a healthy run. Without it, the no-stall arm would pass on a watcher that
    never fires."""

    @classmethod
    def setUpClass(cls):
        cls.watched = watched_run("watch-off", OFF)

    def test_the_job_exits_zero_with_its_summary(self):
        self.assertEqual(self.watched.job_rc, 0, "the watched run with the beat off exited %r, not 0"
                         % self.watched.job_rc)
        self.assertIn(SUMMARY, self.watched.job_out, "the watched run with the beat off printed no summary line")

    def test_the_watcher_reports_a_stall(self):
        self.assertEqual(self.watched.watch_rc, stall_watch.STALL_EXIT,
                         "the watcher exited %r with the beat off, not a stall" % self.watched.watch_rc)
        self.assertIn("STALL", self.watched.watch_out, "the watcher exited with no STALL report")


class HoldersEndWithTheRun(unittest.TestCase):
    """The kill cases start holders: sleeps, python jobs and shell stubs that outlive the run, one of them a python
    holder that calls setsid. The run stops them at its end. A run that stops early must stop them too. The child is
    refused before any case runs, after its holders exist. Its holders are found two ways: those in its process group
    (a holder that did not call setsid shares it) and those the run recorded (GUARD_HOLDER_RECORD), since a holder that
    called setsid leads a group of its own."""

    @unittest.skipIf(os.name == "nt", "the holders are POSIX processes: a process group, and ps")
    def test_no_holder_of_the_run_is_alive_after_an_early_exit(self):
        run = KillRun("holders-early-exit", tests=EARLY_EXIT)
        rc = run.wait_exit(TIMEOUT)
        left = run.finish()
        output = run.output()
        recorded = read_pids(run.record)
        self.assertEqual(rc, EARLY_EXIT_RC, "the run exited %r, not the refusal's %r" % (rc, EARLY_EXIT_RC))
        self.assertIn(NOTHING_RAN, output, "the run did not stop at the refusal: it printed no %r" % NOTHING_RAN)
        self.assertEqual(left, [], "%d holder(s) of the run are alive after its early exit: pids %s"
                         % (len(left), left))
        self.assertTrue(recorded, "the run recorded no holder, so the check above proved nothing")


@unittest.skipIf(os.name == "nt", "the sections symlink, and the holders are POSIX processes: a process group, and ps")
class HoldersEndOnAnExit(unittest.TestCase):
    """The kill section starts its holders at import. A run that ends at a section check, after the section started them,
    must stop them too. This run ends at its family check (a case under a family FAMILIES does not name), which no
    reap that runs only from main() sees."""

    @classmethod
    def setUpClass(cls):
        cls.kill_run = KillRun("unknown-family", family=None, section_dir=section_folder_with_unknown_family("unknown-family"))
        cls.rc = cls.kill_run.wait_exit(TIMEOUT)
        cls.left = cls.kill_run.finish()
        cls.output = cls.kill_run.output()

    @unittest.skipIf(os.name == "nt", "the sections symlink and the holders are POSIX")
    def test_no_holder_is_alive_after_the_run_ends(self):
        self.assertEqual(self.left, [], "%d holder(s) of the run are alive after it ended at a section check: pids %s"
                         % (len(self.left), self.left))

    @unittest.skipIf(os.name == "nt", "the sections symlink and the holders are POSIX")
    def test_the_run_ends_at_the_family_check(self):
        self.assertEqual(self.rc, 1, "the run exited %r, not the family check's 1" % self.rc)
        self.assertTrue("families not in FAMILIES" in self.output, "the run did not stop at the family check")


@unittest.skipIf(os.name == "nt", "SIGTERM to a process group, and the holders, are POSIX")
class HoldersEndOnTerm(unittest.TestCase):
    """A run that is sent SIGTERM mid-run stops its holders and exits with the code for the signal (128 + 15)."""

    @classmethod
    def setUpClass(cls):
        cls.kill_run = KillRun("sigterm-mid-run")
        cls.reached = cls.kill_run.wait_for_output(CASE_START, cap=300)
        cls.rc = None
        if cls.reached:
            os.kill(cls.kill_run.child.pid, signal.SIGTERM)  # the runner alone: its group is not signalled
            cls.rc = cls.kill_run.wait_exit(TIMEOUT)
        cls.left = cls.kill_run.finish()

    @unittest.skipIf(os.name == "nt", "SIGTERM to a process group, and the holders, are POSIX")
    def test_the_run_reached_a_case_before_the_signal(self):
        self.assertTrue(self.reached, "the run printed no case line within 300 s, so it was never sent SIGTERM mid-run")

    @unittest.skipIf(os.name == "nt", "SIGTERM to a process group, and the holders, are POSIX")
    def test_no_holder_is_alive_after_sigterm(self):
        self.assertEqual(self.left, [], "%d holder(s) of the run are alive after SIGTERM: pids %s"
                         % (len(self.left), self.left))

    @unittest.skipIf(os.name == "nt", "SIGTERM to a process group, and the holders, are POSIX")
    def test_the_exit_code_is_the_signal_code(self):
        self.assertEqual(self.rc, 128 + signal.SIGTERM, "the run exited %r after SIGTERM, not %d"
                         % (self.rc, 128 + signal.SIGTERM))


HANG_UP_CAP = 60.0  # seconds for a run to exit after SIGHUP: the reap's own cap is 10 s, so this is a hang cap, not a pause


def hangup_at_start(disposition):
    """A KillRun preexec: the runner starts with SIGHUP set to `disposition`. SIG_DFL is a shell's start; SIG_IGN is what
    nohup and `trap '' HUP` leave."""
    return lambda: signal.signal(signal.SIGHUP, disposition)


@unittest.skipIf(os.name == "nt", "SIGHUP to the runner, and the holders, are POSIX")
class HoldersEndOnHangup(unittest.TestCase):
    """A closed terminal sends SIGHUP, the likeliest local exit. A run sent SIGHUP mid-run stops its holders and exits
    with the code for the signal (128 + 1), as it does for SIGTERM. The holders start at import, so they are up before
    the first case line; the run is then sent the signal."""

    @classmethod
    def setUpClass(cls):
        # A HUP ignored at start would leave the run up until the timeout, so this run starts with the default disposition.
        cls.kill_run = KillRun("sighup-mid-run", preexec=hangup_at_start(signal.SIG_DFL))
        cls.reached = cls.kill_run.wait_for_output(CASE_START, cap=300)
        cls.up_before = []
        cls.rc = None
        if cls.reached:
            cls.up_before = cls.kill_run.holders_alive()
            os.kill(cls.kill_run.child.pid, signal.SIGHUP)  # the runner alone: its group is not signalled
            cls.rc = cls.kill_run.wait_exit(HANG_UP_CAP)
        cls.left = cls.kill_run.finish()

    @unittest.skipIf(os.name == "nt", "SIGHUP to the runner, and the holders, are POSIX")
    def test_the_run_reached_a_case_before_the_signal(self):
        self.assertTrue(self.reached, "the run printed no case line within 300 s, so it was never sent SIGHUP mid-run")

    @unittest.skipIf(os.name == "nt", "SIGHUP to the runner, and the holders, are POSIX")
    def test_the_holders_were_up_before_the_signal(self):
        self.assertTrue(self.up_before, "no holder of the run was alive before SIGHUP, so the checks below prove nothing")

    @unittest.skipIf(os.name == "nt", "SIGHUP to the runner, and the holders, are POSIX")
    def test_no_holder_is_alive_after_sighup(self):
        self.assertEqual(self.left, [], "%d holder(s) of the run are alive after SIGHUP: pids %s"
                         % (len(self.left), self.left))

    @unittest.skipIf(os.name == "nt", "SIGHUP to the runner, and the holders, are POSIX")
    def test_the_exit_code_is_the_signal_code(self):
        self.assertEqual(self.rc, 128 + signal.SIGHUP, "the run exited %r after SIGHUP, not %d"
                         % (self.rc, 128 + signal.SIGHUP))


@unittest.skipIf(os.name == "nt", "SIGHUP to the runner, and the holders, are POSIX")
class HoldersEndNormallyWhenHangupIsIgnored(unittest.TestCase):
    """A run that starts with SIGHUP ignored (nohup, or `trap '' HUP`) keeps that ignore, so a HUP mid-run does not stop
    it. It runs to its own end, prints its summary and exits 0, and its holders are reaped by that end. The control is the
    same run with no signal: it shows the family ends 0 here, so a red HUP run is the signal's doing. The two start together."""

    @classmethod
    def setUpClass(cls):
        cls.hup_run = KillRun("hup-ignored", family=FAMILY, preexec=hangup_at_start(signal.SIG_IGN))
        cls.control_run = KillRun("hup-ignored-control", family=FAMILY, preexec=hangup_at_start(signal.SIG_IGN))
        cls.reached = cls.hup_run.wait_for_output(CASE_START, cap=TIMEOUT)
        cls.up_before = []
        cls.up_at_hangup = False
        if cls.reached:
            cls.up_before = cls.hup_run.holders_alive()
            cls.up_at_hangup = cls.hup_run.child.poll() is None
            os.kill(cls.hup_run.child.pid, signal.SIGHUP)  # the runner alone: its group is not signalled
        cls.rc = cls.hup_run.wait_exit(TIMEOUT) if cls.reached else cls.hup_run.child.poll()
        cls.output = cls.hup_run.output()
        cls.left = cls.hup_run.finish()
        cls.control_rc = cls.control_run.wait_exit(TIMEOUT)
        cls.control_output = cls.control_run.output()
        cls.control_run.finish()

    def test_the_hangup_run_reached_a_case_before_the_signal(self):
        self.assertTrue(self.reached, "the run printed no case line within %d s, so it was never sent SIGHUP mid-run" % TIMEOUT)

    def test_the_holders_were_up_before_the_signal(self):
        self.assertTrue(self.up_before, "no holder of the run was alive before SIGHUP, so the checks below prove nothing")

    def test_the_run_was_up_when_the_hangup_came(self):
        self.assertTrue(self.up_at_hangup, "the run had ended before SIGHUP was sent, so the signal did not come mid-run")

    def test_the_run_prints_its_summary_after_the_hangup(self):
        self.assertTrue(self.up_at_hangup, "the run had ended before SIGHUP was sent, so the checks below prove nothing")
        self.assertTrue(SUMMARY in self.output, "the run printed no summary after SIGHUP, so it did not reach its normal end")

    def test_the_run_exits_zero_after_the_hangup(self):
        self.assertTrue(self.up_at_hangup, "the run had ended before SIGHUP was sent, so the checks below prove nothing")
        self.assertEqual(self.rc, 0, "the run exited %r after SIGHUP, not 0, its normal exit" % (self.rc,))

    def test_no_holder_is_alive_after_the_normal_end(self):
        self.assertTrue(self.up_before, "no holder of the run was alive before SIGHUP, so the checks below prove nothing")
        self.assertEqual(self.left, [], "%d holder(s) of the run are alive after its normal end: pids %s"
                         % (len(self.left), self.left))

    def test_control_the_run_with_no_signal_prints_its_summary(self):
        self.assertTrue(SUMMARY in self.control_output, "the control run printed no summary, so the family does not end here")

    def test_control_the_run_with_no_signal_exits_zero(self):
        self.assertEqual(self.control_rc, 0, "the control run exited %r with no signal, not 0" % (self.control_rc,))


@unittest.skipIf(os.name == "nt", "the holders are POSIX processes: a process group, and ps")
class HoldersEndWhenTheRecordCannotBeWritten(unittest.TestCase):
    """GUARD_HOLDER_RECORD names a directory, so the reap cannot write the record. The reap reports that on stderr and
    still stops every holder, and the run keeps its own exit code: the refusal's 2."""

    @classmethod
    def setUpClass(cls):
        folder = os.path.join(RUN_FOLDER, "record-is-a-folder")
        os.makedirs(folder)
        cls.kill_run = KillRun("record-is-a-folder", tests=EARLY_EXIT, record=folder)
        cls.rc = cls.kill_run.wait_exit(TIMEOUT)
        cls.left = cls.kill_run.finish()

    @unittest.skipIf(os.name == "nt", "the holders are POSIX processes: a process group, and ps")
    def test_no_holder_is_alive_when_the_record_cannot_be_written(self):
        self.assertEqual(self.left, [], "%d holder(s) of the run are alive after a failed record write: pids %s"
                         % (len(self.left), self.left))

    @unittest.skipIf(os.name == "nt", "the holders are POSIX processes: a process group, and ps")
    def test_the_exit_code_is_the_refusal_code(self):
        self.assertEqual(self.rc, EARLY_EXIT_RC, "the run exited %r after a failed record write, not the refusal's %r"
                         % (self.rc, EARLY_EXIT_RC))


@unittest.skipIf(os.name == "nt", "the holders are POSIX processes: a process group, and ps")
class HoldersEndAtTheTimeoutPath(unittest.TestCase):
    """A run still up when the wait for it runs out: the test's timeout path ends it. Its holders must end with it, not
    only the group the kill reaches."""

    @classmethod
    def setUpClass(cls):
        cls.kill_run = KillRun("timeout-path")
        cls.reached = cls.kill_run.wait_for_output(CASE_START, cap=300)
        cls.left = cls.kill_run.finish()  # the run is still up here: this is the timeout path

    @unittest.skipIf(os.name == "nt", "the holders are POSIX processes: a process group, and ps")
    def test_the_run_was_up_with_its_holders(self):
        self.assertTrue(self.reached, "the run printed no case line within 300 s: nothing was running to time out")

    @unittest.skipIf(os.name == "nt", "the holders are POSIX processes: a process group, and ps")
    def test_no_holder_is_alive_after_the_timeout_path(self):
        self.assertEqual(self.left, [], "%d holder(s) of the run are alive after the timeout path: pids %s"
                         % (len(self.left), self.left))


@unittest.skipIf(os.name == "nt", "SIGTERM and SIGINT to the runner, and the holders, are POSIX")
class HoldersEndWhenInterruptedDuringTheReap(unittest.TestCase):
    """A run sent SIGTERM stops its holders in a reap. A SIGINT that lands while that reap runs must not cut it short, so
    the holders still end. The reap writes the holder record first, so the test sends the SIGINT once the record exists:
    the run is then up and reaping, and the SIGINT lands in the reap."""

    @classmethod
    def setUpClass(cls):
        cls.kill_run = KillRun("interrupt-mid-reap")
        cls.reached = cls.kill_run.wait_for_output(CASE_START, cap=300)
        cls.reaping = False
        cls.up_at_interrupt = False
        if cls.reached:
            os.kill(cls.kill_run.child.pid, signal.SIGTERM)  # the runner alone: its group is not signalled
            cls.reaping = cls.kill_run.wait_for_record(cap=TIMEOUT)
            cls.up_at_interrupt = cls.kill_run.child.poll() is None
            os.kill(cls.kill_run.child.pid, signal.SIGINT)  # the runner alone, while its reap runs
        cls.left = cls.kill_run.finish()

    def test_the_run_reached_a_case_before_the_signal(self):
        self.assertTrue(self.reached, "the run printed no case line within 300 s, so it was never sent SIGTERM mid-run")

    def test_the_reap_wrote_its_record_before_the_interrupt(self):
        self.assertTrue(self.reaping, "the reap wrote no holder record, so the SIGINT was not sent into a reap")

    def test_the_run_was_up_when_the_interrupt_came(self):
        self.assertTrue(self.up_at_interrupt, "the run had ended before the SIGINT was sent, so it did not land in the reap")

    def test_no_holder_is_alive_after_an_interrupt_during_the_reap(self):
        self.assertEqual(self.left, [], "%d holder(s) of the run are alive after a SIGINT during the reap: pids %s"
                         % (len(self.left), self.left))


@unittest.skipIf(os.name == "nt", "the reap reads start times with ps, which Windows does not have")
class HoldersEndWhenInterruptedInTheStopGap(unittest.TestCase):
    """stop_holders sets its stop flag, then ignores TERM and INT. An INT that lands after the flag and before the ignore
    must not skip the reap: the run's atexit call then finds the flag set and does nothing, and the holder is left. The
    interrupt is raised at the reap's first signal call, the ignore of TERM, which is that gap. A real INT lands at a
    bytecode boundary there; this names the same point without a clock or a race. The control raises nothing."""

    @classmethod
    def setUpClass(cls):
        cls.gap_raised, cls.gap_ended = cls.stop_with_interrupt(interrupt=True)
        cls.control_raised, cls.control_ended = cls.stop_with_interrupt(interrupt=False)

    @classmethod
    def stop_with_interrupt(cls, interrupt):
        """One holder, one stop_holders call that the interrupt may cut short, then the call atexit makes after it.
        Returns (whether the interrupt was raised, whether the holder ended)."""
        holder = subprocess.Popen(PY_SLEEP)
        raised = []

        def interrupt_first_signal_call(*args):
            if interrupt and not raised:
                raised.append(args)
                raise KeyboardInterrupt  # the INT that lands after the flag is set, before the first ignore
        try:
            reap = reap_namespace([holder.pid], {holder.pid: start_time(holder.pid)}, cap=2.0,
                                  on_signal=interrupt_first_signal_call)
            try:
                reap.call("stop_holders")  # the stop the interrupt cuts short
            except KeyboardInterrupt:
                pass  # the interrupt's exit: the run goes on to its exit, where atexit runs the stop again
            reap.call("stop_holders")  # the call atexit makes after the interrupt
            ended = holder.poll() is not None
        finally:
            holder.kill()
            holder.wait()
        return bool(raised), ended

    @unittest.skipIf(os.name == "nt", "the reap reads start times with ps, which Windows does not have")
    def test_the_interrupt_was_raised_in_the_stop_gap(self):
        self.assertTrue(self.gap_raised, "the interrupt was never raised at the first signal call, so the stop gap was "
                        "not reached")

    @unittest.skipIf(os.name == "nt", "the reap reads start times with ps, which Windows does not have")
    def test_the_control_reaps_the_holder_without_an_interrupt(self):
        self.assertTrue(self.control_ended, "the stop with no interrupt did not end the holder, so the namespace proves "
                        "nothing")

    @unittest.skipIf(os.name == "nt", "the reap reads start times with ps, which Windows does not have")
    def test_the_holder_ends_after_an_interrupt_in_the_stop_gap(self):
        self.assertTrue(self.gap_ended, "the holder is alive after an interrupt in the stop gap: the flag was set, so the "
                        "stop after it reaped nothing")


class StopHoldersChecksStartTime(unittest.TestCase):
    """The reap signals a holder only while ps still gives the start time recorded when it started. A pid that a later
    process took has another start time, so the reap leaves it alone. Real sleeps, in the reap's own namespace."""

    @unittest.skipIf(os.name == "nt", "the reap reads start times with ps, which Windows does not have")
    def test_a_pid_whose_start_time_does_not_match_is_not_signalled(self):
        holder = subprocess.Popen(PY_SLEEP)
        try:
            reap = reap_namespace([holder.pid], {holder.pid: "Mon Jan  1 00:00:00 2001"}, cap=2.0)
            reap.call("stop_holders")
            self.assertIsNone(holder.poll(), "the reap signalled pid %d, whose start time is not the one recorded for it"
                              % holder.pid)
        finally:
            holder.kill()
            holder.wait()

    @unittest.skipIf(os.name == "nt", "the reap reads start times with ps, which Windows does not have")
    def test_a_pid_whose_start_time_matches_is_signalled(self):
        holder = subprocess.Popen(PY_SLEEP)
        try:
            reap = reap_namespace([holder.pid], {holder.pid: start_time(holder.pid)}, cap=2.0)
            reap.call("stop_holders")
            self.assertIsNotNone(holder.poll(), "the reap did not signal pid %d, whose start time matches the one "
                                 "recorded for it" % holder.pid)
        finally:
            holder.kill()
            holder.wait()


class StopHoldersNamesAHolderLeftAlive(unittest.TestCase):
    """A holder that ignores SIGTERM outlives the reap's cap. The reap names it on stderr, so the run's output says which
    holder is still running."""

    @unittest.skipIf(os.name == "nt", "the reap reads start times with ps, which Windows does not have")
    def test_a_holder_that_ignores_the_signal_is_named(self):
        holder = subprocess.Popen(PY_IGNORES_TERM, stdout=subprocess.PIPE)
        try:
            ready = holder.stdout.readline()  # the holder has set its handler: a signal before that would end it
            self.assertEqual(ready.strip(), b"ready", "the holder did not start: it printed %r" % ready)
            reap = reap_namespace([holder.pid], {holder.pid: start_time(holder.pid)}, cap=0.5)
            reap.call("stop_holders")
            named = [line for line in reap.printed if str(holder.pid) in line]
            self.assertTrue(named, "no line names holder pid %d, which is still alive after the reap's cap: %r"
                            % (holder.pid, reap.printed[:3]))
        finally:
            holder.kill()
            holder.wait()
            holder.stdout.close()


class StopHoldersWithoutPs(unittest.TestCase):
    """With no ps on PATH the reap cannot read a holder's start time from ps. It must not read that silence as the holder
    having ended. It ends a holder whose start time /proc confirms, or leaves it and names the reason on stderr as
    "ps missing". The holder is recorded with ps missing too, as note_holder records it in that case, so the record and
    the reap read the start time in one form. The control is
    StopHoldersChecksStartTime.test_a_pid_whose_start_time_matches_is_signalled, the same reap with ps on PATH."""

    @unittest.skipIf(os.name == "nt", "the reap reads start times with ps, which Windows does not have")
    def test_a_holder_is_not_left_unexplained_when_ps_is_missing(self):
        holder = subprocess.Popen(PY_SLEEP)
        no_ps = tempfile.mkdtemp(dir=RUN_FOLDER)  # a PATH folder with no ps in it
        try:
            with mock.patch.dict(os.environ, {"PATH": no_ps}):
                recorded = reap_namespace([holder.pid], {}, cap=2.0).call("holder_start", holder.pid)
                reap = reap_namespace([holder.pid], {holder.pid: recorded}, cap=2.0)
                reap.call("stop_holders")
            ended = holder.poll() is not None
            reasons = [line for line in reap.printed if "ps missing" in line]
            self.assertTrue(ended or reasons, "with ps missing from PATH, the reap left holder pid %d alive and printed no "
                            "'ps missing' reason: %r" % (holder.pid, reap.printed[:3]))
        finally:
            holder.kill()
            holder.wait()
            shutil.rmtree(no_ps, ignore_errors=True)


@unittest.skipIf(os.name == "nt", "the helpers read the process table with ps, and os.getpgrp, which Windows does not have")
class PsMissingReadsAsUnknown(unittest.TestCase):
    """With no ps on PATH the beat's process helpers cannot read the process table. Each must say so in an error whose
    message names "ps missing", and never return an answer that reads as no process. The control runs the same helpers
    with ps on PATH, where each one reads."""

    def setUp(self):
        self.no_ps = tempfile.mkdtemp(dir=RUN_FOLDER)  # a PATH folder with no ps in it
        self.addCleanup(shutil.rmtree, self.no_ps, True)

    def outcome_without_ps(self, call):
        """What the helper gives with ps missing from PATH: its answer, or the error it raised."""
        with mock.patch.dict(os.environ, {"PATH": self.no_ps}):
            try:
                return call()
            except Exception as err:  # the error is the outcome: it is judged by its message below
                return err

    def assertSaysPsMissing(self, outcome, name):
        self.assertIsInstance(outcome, Exception, "%s returned %r with ps missing from PATH, so the silence reads as an "
                              "answer" % (name, outcome))
        self.assertIn("ps missing", str(outcome), "%s raised %r with ps missing from PATH, and the error does not say so"
                      % (name, outcome))

    def test_group_members_says_ps_is_missing(self):
        self.assertSaysPsMissing(self.outcome_without_ps(lambda: group_members(os.getpgrp())), "group_members")

    def test_still_alive_says_ps_is_missing(self):
        self.assertSaysPsMissing(self.outcome_without_ps(lambda: still_alive([os.getpid()])), "still_alive")

    def test_start_time_says_ps_is_missing(self):
        self.assertSaysPsMissing(self.outcome_without_ps(lambda: start_time(os.getpid())), "start_time")

    def test_control_the_helpers_read_with_ps_on_path(self):
        self.assertIn(os.getpid(), group_members(os.getpgrp()), "group_members does not list this process with ps on PATH")
        self.assertEqual(still_alive([os.getpid()]), [os.getpid()], "still_alive does not read this live process with ps on PATH")
        self.assertTrue(start_time(os.getpid()), "start_time gives no start time for this process with ps on PATH")


class NoteHolderReadsTheStartTimeFirst(unittest.TestCase):
    """A holder is recorded only with its start time. An interrupt during the start-time read must leave no pid in the
    record with no start time, since the reap then cannot tell that holder from a reused pid."""

    def test_an_interrupt_during_the_start_time_read_records_no_pid(self):
        orphans = []

        def interrupted(pid):
            raise KeyboardInterrupt  # a SIGINT that lands during the read

        defs = Defs(["note_holder"], extra={"ORPHAN_PIDS": orphans, "HOLDER_STARTS": {}, "holder_start": interrupted})
        with self.assertRaises(KeyboardInterrupt):
            defs.call("note_holder", 4242)
        self.assertEqual(orphans, [], "the pid was recorded before its start time was read: %r" % orphans)

    def test_a_started_holder_is_recorded_with_its_start_time(self):
        orphans, starts = [], {}
        defs = Defs(["note_holder"], extra={"ORPHAN_PIDS": orphans, "HOLDER_STARTS": starts,
                                            "holder_start": lambda pid: "Mon Jan  1 00:00:00 2001"})
        defs.call("note_holder", 4242)
        self.assertEqual(orphans, [4242])
        self.assertEqual(starts, {4242: "Mon Jan  1 00:00:00 2001"})


class SuiteEnvDropsTheCallersKnobs(unittest.TestCase):
    """A family run's environment is this test's own: a value the caller set for its own run must not reach the child."""

    def test_a_callers_section_folder_is_not_passed_on(self):
        with mock.patch.dict(os.environ, {"GUARD_SECTION_DIR": "/no/such/section/folder"}):
            env = suite_env()
        # A boolean, not assertNotIn: its message would print the whole environment, secrets included.
        self.assertFalse("GUARD_SECTION_DIR" in env, "the family run would read the caller's section folder, and a "
                                                      "caller's value would give a false red")

    def test_a_callers_holder_record_is_not_passed_on(self):
        with mock.patch.dict(os.environ, {"GUARD_HOLDER_RECORD": "/no/such/record"}):
            env = suite_env()
        self.assertFalse("GUARD_HOLDER_RECORD" in env, "the family run would write its holders to the caller's record")

# ---- the guard loader cases (GuardLoaderCount, GuardLoaderCache, GuardLoaderLocation, GuardLauncher) ----
# The child runs one existing family of the real suite: its allow and deny cases carry the expected verdicts, which
# main gives uncached, so a family that passes under the loader gives the uncached verdicts. The family is small and
# holds both kinds. A section folder of its own cannot run: the sections depend on one another (LOG_CHECKS_EXTRA).
LOADER_FAMILY = FAMILY
GUARD = os.path.join(HERE, "guard.py")
LAUNCHER = os.path.join(HERE, "launch_guard.py")
SETTINGS = os.path.join(REPO, "settings.json")
CACHE_ENV = ("PYTHONDONTWRITEBYTECODE", "PYTHONPYCACHEPREFIX", "PYTHONPATH")  # set or stripped per case, never inherited
# A sitecustomize that logs one line per compile() call: the compiled file, and the argv of the process that compiled
# it. The audit hook reads no clock. It is the count the loader cases read; a compile is what a cached start skips.
PROBE_SITE = """import os, sys
LOG = os.environ.get("LOADER_PROBE_LOG", "")
BUSY = [False]


def hook(event, args):
    if not LOG or BUSY[0] or event != "compile":
        return
    BUSY[0] = True
    try:
        fd = os.open(LOG, os.O_WRONLY | os.O_APPEND | os.O_CREAT)
        os.write(fd, ("%s\\t%s\\n" % (args[1], sys.argv[0] if sys.argv else "-c")).encode())
        os.close(fd)
    finally:
        BUSY[0] = False


sys.addaudithook(hook)
"""


def base_env():
    """The caller's environment, minus the knobs of an outer run and the cache knobs each case sets itself."""
    return {k: v for k, v in os.environ.items() if k not in INHERITED + CACHE_ENV}


def probe_folder(root):
    """A folder with the probe sitecustomize in it, for PYTHONPATH. Returns the folder."""
    folder = os.path.join(root, "probe")
    os.makedirs(folder)
    with open(os.path.join(folder, "sitecustomize.py"), "w", encoding="utf-8") as handle:
        handle.write(PROBE_SITE)
    return folder


def loader_env(cache=None, probe=None, log=None, dont_write=False):
    """The environment of one child run of test_guard.py on LOADER_FAMILY. `cache` sets PYTHONPYCACHEPREFIX; None
    leaves the cache at the guard's own __pycache__ beside it. `probe` and `log` turn on the compile probe.
    `dont_write` sets PYTHONDONTWRITEBYTECODE=1, the host's setting in this session."""
    env = base_env()
    env["CLAUDE_CONFIG_DIR"] = CONFIG_DIR
    env["GUARD_FAMILY"] = LOADER_FAMILY
    if cache is not None:
        env["PYTHONPYCACHEPREFIX"] = cache
    if probe is not None:
        env["PYTHONPATH"] = probe
        env["LOADER_PROBE_LOG"] = log
    if dont_write:
        env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def loader_run(env):
    """Run test_guard.py as a child with `env`, on LOADER_FAMILY. Returns a Run."""
    with tempfile.TemporaryFile(dir=RUN_FOLDER) as out, tempfile.TemporaryFile(dir=RUN_FOLDER) as err:
        done = subprocess.run(SUITE_CMD, stdout=out, stderr=err, env=env, timeout=TIMEOUT)
        out.seek(0)
        err.seek(0)
        return Run(done.returncode, out.read().decode("utf-8", "replace"), err.read().decode("utf-8", "replace"))


LOADER_WORKERS = min(10, os.cpu_count() or 2)  # child runs at once: each thread only waits on its own child process


def run_all(envs):
    """loader_run on each env, LOADER_WORKERS at a time. -> the Runs, in the order given. Each child gets a config folder
    of its own, so no two children share a guard log. The caller builds every cache root before the call."""
    jobs = []
    for env in envs:
        env = dict(env)
        env["CLAUDE_CONFIG_DIR"] = tempfile.mkdtemp(dir=RUN_FOLDER)
        jobs.append(env)
    with concurrent.futures.ThreadPoolExecutor(max_workers=LOADER_WORKERS) as pool:
        return list(pool.map(loader_run, jobs))


def cache_file(prefix, source=GUARD):
    """The path Python writes `source`'s bytecode to, with `prefix` as the cache root (None: beside the source)."""
    saved = sys.pycache_prefix
    sys.pycache_prefix = prefix
    try:
        return importlib.util.cache_from_source(source)
    finally:
        sys.pycache_prefix = saved


WINDOWS_PATH_LIMIT = 260  # MAX_PATH: a path holds 259 characters here, since LongPathsEnabled is 0 on this PC
LOADER_CACHE_MARGIN = 24  # the longest guard cache path keeps this many characters under that limit (GuardLoaderCachePath)


# Short folder names directly under the run folder. A cache path is the cache root, then the mirrored absolute path of the
# source, then the file name, so a longer root name lengthens every cache path past WINDOWS_PATH_LIMIT. Keep them short:
# GuardLoaderCachePath pins the margin.
LOADER_CACHE_DIR = "c"  # the plain runs' cache root
LOADER_HOST_DIR = "h"  # the host setting's cache root
PROBE_STAND_DIR = "s"  # the probe's standin folder
PROBE_CACHE_DIR = "p"  # the probe's cache root


def loader_cache_roots():
    """The two cache roots the loader cases write under: the plain runs' and the host setting's. -> (cache, host_cache)."""
    return os.path.join(RUN_FOLDER, LOADER_CACHE_DIR), os.path.join(RUN_FOLDER, LOADER_HOST_DIR)


def read_bytes_or_none(path):
    if not os.path.isfile(path):
        return None
    with open(path, "rb") as handle:
        return handle.read()


def write_bytes(path, data):
    with open(path, "wb") as handle:
        handle.write(data)


def compiles_of(log, target):
    """How many compiles of `target` the probe logged, outside test_guard.py's own process (its argv ends in test_guard.py)."""
    if not os.path.exists(log):
        return 0
    want = os.path.realpath(target)
    with open(log, encoding="utf-8") as handle:
        rows = [line.rstrip("\n").split("\t") for line in handle if line.strip()]
    return sum(1 for row in rows
               if len(row) == 2 and os.path.realpath(row[0]) == want and not row[1].endswith("test_guard.py"))


def guard_modules():
    """The realpaths of the guard and of each module it may import: mutate_shared.module_files, the one home of that
    list. The launcher is left out: Python compiles a script's own source on every start, cached or not, and the
    launcher is that script. What the loader caches is the guard and its modules."""
    return {os.path.realpath(path) for path in mutate_shared.module_files(HERE)} - {os.path.realpath(LAUNCHER)}


def guard_compiles(log):
    """{realpath: compiles} of the guard and its modules that the probe logged in the guard starts. The runner's own
    process (its argv ends in test_guard.py) is left out: it imports the guard's names, which is no start, and it keeps
    its cache root of its own (test_guard.py)."""
    counts = {}
    if not os.path.exists(log):
        return counts
    modules = guard_modules()
    with open(log, encoding="utf-8") as handle:
        for line in handle:
            row = line.rstrip("\n").split("\t")
            if len(row) != 2 or row[1].endswith("test_guard.py"):
                continue
            path = os.path.realpath(row[0])
            if path in modules:
                counts[path] = counts.get(path, 0) + 1
    return counts


def loader_clean(test, run, what):
    """Fail the test unless the child passed every case of the family. The FAIL lines name the case whose verdict moved,
    and a crashed run shows the tail of its stderr, so the failure names the input."""
    if run.rc != 0 or SUMMARY not in run.out:
        wrong = [line for line in run.out.splitlines() if line.startswith(("FAIL", "test_guard FAIL"))]
        detail = "; ".join(wrong[:3]) or run.err.strip()[-300:] or "no output"
        test.fail("%s: the guard did not give the uncached verdict on every case of %s (rc %s): %s"
                  % (what, LOADER_FAMILY, run.rc, detail))


def stale(data):
    """The guard's source changed after this cache was written: the mtime the cache records no longer matches the file."""
    return data[:8] + bytes([data[8] ^ 1]) + data[9:]


def corrupt(data):
    """The header is right and the marshal body is not: every byte past the 16-byte header is flipped."""
    return data[:16] + bytes(byte ^ 0x5A for byte in data[16:])


def other_version(data):
    """A magic number no CPython writes: the cache is not this interpreter's."""
    return b"\x00\x00\x00\x00" + data[4:]


def truncated(data):
    """The first half of the cache: the marshal body stops short."""
    return data[:len(data) // 2]


def empty(data):
    """A cache file of no bytes, as a write cut off before its first byte leaves it."""
    return b""


TAMPERS = (  # (name, the change, what the case calls the cache)
    ("stale", stale, "a stale cache, its recorded source mtime no longer matching"),
    ("corrupt", corrupt, "a corrupt cache, its header right and its body flipped"),
    ("truncated", truncated, "a truncated cache, its body cut short"),
    ("empty", empty, "an empty cache file"),
    ("other-version", other_version, "a cache written by another version, its magic number wrong"),
)


class GuardLoaderCount(unittest.TestCase):
    """A guard start, through the launcher, compiles the guard and each of its modules once from a cold cache, and
    compiles none of them from a warm one. Under PYTHONDONTWRITEBYTECODE=1 the same holds: the launcher writes its
    cache there as well."""

    @classmethod
    def setUpClass(cls):
        # Cold then warm on one cache root, and cold then warm again under the host's setting on another. Each run writes
        # its own probe log, so the counts do not mix.
        cls.root = tempfile.mkdtemp(dir=RUN_FOLDER)
        cls.cache, host_cache = loader_cache_roots()
        probe = probe_folder(cls.root)
        names = ("cold", "warm", "host-cold", "host-warm")
        cls.logs = {name: os.path.join(cls.root, name + ".log") for name in names}
        # The host's own setting: this session's shell sets PYTHONDONTWRITEBYTECODE=1, and the guard starts inherit it.
        # A warm run reads the cache its cold run wrote, so the cold runs go first, side by side, then the warm runs.
        first = run_all([loader_env(cache=cls.cache, probe=probe, log=cls.logs["cold"]),
                         loader_env(cache=host_cache, probe=probe, log=cls.logs["host-cold"], dont_write=True)])
        second = run_all([loader_env(cache=cls.cache, probe=probe, log=cls.logs["warm"]),
                          loader_env(cache=host_cache, probe=probe, log=cls.logs["host-warm"], dont_write=True)])
        cls.runs = {"cold": first[0], "host-cold": first[1], "warm": second[0], "host-warm": second[1]}

    def assert_cold(self, name, what):
        counts = guard_compiles(self.logs[name])
        guard = os.path.realpath(GUARD)
        self.assertEqual(counts.get(guard), 1,
                         "%s: guard.py was compiled %r times in the guard starts, want 1: a cached start compiles "
                         "it once; counts %r" % (what, counts.get(guard), {os.path.basename(p): n for p, n in counts.items()}))
        twice = sorted(os.path.basename(path) for path, n in counts.items() if n != 1)
        self.assertFalse(twice, "%s: %s compiled more than once in the guard starts" % (what, ", ".join(twice)))

    def assert_warm(self, name, what):
        counts = guard_compiles(self.logs[name])
        self.assertFalse(counts, "%s: the guard starts compiled %r, want nothing: a cached start compiles nothing"
                         % (what, {os.path.basename(p): n for p, n in counts.items()}))

    def test_cold_start_compiles_the_guard_and_each_module_once(self):
        loader_clean(self, self.runs["cold"], "the cold-cache run")
        self.assert_cold("cold", "a cold-cache run of %s" % LOADER_FAMILY)

    def test_warm_start_compiles_nothing(self):
        loader_clean(self, self.runs["warm"], "the warm-cache run")
        self.assert_warm("warm", "a warm-cache run of %s" % LOADER_FAMILY)

    def test_host_env_cold_start_compiles_the_guard_and_each_module_once(self):
        loader_clean(self, self.runs["host-cold"], "the cold-cache run under PYTHONDONTWRITEBYTECODE=1")
        self.assert_cold("host-cold", "a cold-cache run under PYTHONDONTWRITEBYTECODE=1")

    def test_host_env_warm_start_compiles_nothing(self):
        loader_clean(self, self.runs["host-warm"], "the warm-cache run under PYTHONDONTWRITEBYTECODE=1")
        self.assert_warm("host-warm", "a warm-cache run under PYTHONDONTWRITEBYTECODE=1")

    def test_probe_counts_one_compile_per_script_start_and_one_per_module_cache_fill(self):
        # The instrument's own control: a script compiles on every start, a cached import compiles once. Green on
        # main, because the probe, not the guard, is what it checks.
        root = tempfile.mkdtemp(dir=RUN_FOLDER)  # the log and the probe folder
        stand = os.path.join(RUN_FOLDER, PROBE_STAND_DIR)
        os.makedirs(stand)
        module = os.path.join(stand, "standin_mod.py")
        script = os.path.join(stand, "standin_script.py")
        for path in (module, script):
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("VALUE = 1\n")
        log = os.path.join(root, "control.log")
        env = base_env()
        env["PYTHONPYCACHEPREFIX"] = os.path.join(RUN_FOLDER, PROBE_CACHE_DIR)
        env["PYTHONPATH"] = probe_folder(root)
        env["LOADER_PROBE_LOG"] = log
        importer = [sys.executable, "-c", "import sys; sys.path.insert(0, %r); import standin_mod" % stand]
        starter = [sys.executable, script]
        for command in (importer, importer, starter, starter):
            subprocess.run(command, env=env, capture_output=True, timeout=60, check=True)
        self.assertEqual(compiles_of(log, module), 1,
                         "a cached import of standin_mod.py should compile it once in two starts")
        self.assertEqual(compiles_of(log, script), 2,
                         "a script should compile on each of its two starts")


class GuardLoaderCachePath(unittest.TestCase):
    """The longest guard cache path, under each loader cache root, keeps LOADER_CACHE_MARGIN characters under Windows's
    path limit. Past the limit the atomic write of a cache fails, and every guard start compiles the module. Path
    arithmetic only: it starts no child run."""

    def test_longest_guard_cache_path_keeps_the_margin_under_the_limit(self):
        modules = guard_modules()
        self.assertTrue(modules, "guard_modules() lists no module, so the margin check reads nothing")
        self.assertIn(os.path.realpath(GUARD), modules, "guard.py is not among the modules the loader caches")
        worst = None
        for root in loader_cache_roots():
            for module in sorted(modules):
                path = cache_file(root, module)
                self.assertTrue(path.startswith(root + os.sep), "the cache path %r is not under its root %r" % (path, root))
                if worst is None or len(path) > len(worst[0]):
                    worst = (path, root)
        longest = len(worst[0])
        self.assertLess(longest + LOADER_CACHE_MARGIN, WINDOWS_PATH_LIMIT,
                        "the longest guard cache path is %d characters (%s, under the root %s): with the margin of %d it must "
                        "be under %d. Past the limit the atomic write of the cache fails, and every guard start compiles "
                        "the module" % (longest, os.path.basename(worst[0]), worst[1], LOADER_CACHE_MARGIN, WINDOWS_PATH_LIMIT))


class GuardLoaderCache(unittest.TestCase):
    """A stale, corrupt, truncated, empty or other-version cache is rebuilt by the guard start: the run gives the uncached
    verdicts, and the cache holds the warm bytes again. Each case runs under the host's setting too."""

    @classmethod
    def setUpClass(cls):
        # One warm run writes the guard's cache under a cache root of this class's own: the bytes every rebuilt cache must
        # equal. Each tampered case gets a cache root of its own holding the tampered warm bytes, so no case reads another
        # case's file, and the cases run side by side.
        cls.root = tempfile.mkdtemp(dir=RUN_FOLDER)
        cls.cache = os.path.join(cls.root, "pyc")
        cls.path = cache_file(cls.cache)
        cls.warm = loader_run(loader_env(cache=cls.cache))
        cls.warm_bytes = read_bytes_or_none(cls.path)
        cls.cases = {}
        if cls.warm_bytes is None:
            return
        keys, paths, envs = [], [], []
        for name, tamper, what in TAMPERS:
            for dont_write in (False, True):
                cache = os.path.join(cls.root, "%s-%s" % (name, "host" if dont_write else "plain"))
                path = cache_file(cache)
                os.makedirs(os.path.dirname(path))
                write_bytes(path, tamper(cls.warm_bytes))
                keys.append((name, dont_write, what + (" under PYTHONDONTWRITEBYTECODE=1" if dont_write else "")))
                paths.append(path)
                envs.append(loader_env(cache=cache, dont_write=dont_write))
        for (name, dont_write, label), path, run in zip(keys, paths, run_all(envs)):
            cls.cases[(name, dont_write)] = (run, read_bytes_or_none(path), label)

    def assert_rebuilt(self, name):
        if self.warm_bytes is None:
            self.fail("no guard cache was written at %s by a guard call, so there is no cache to tamper with (%s)"
                      % (self.path, name))
        for dont_write in (False, True):
            run, after, label = self.cases[(name, dont_write)]
            with self.subTest(host_env=dont_write):
                loader_clean(self, run, label)
                self.assertEqual(after, self.warm_bytes,
                                 "%s: the cache was not rebuilt to the bytes a warm start writes" % label)

    def test_stale_cache_gives_the_uncached_verdicts(self):
        self.assert_rebuilt("stale")

    def test_corrupt_cache_gives_the_uncached_verdicts(self):
        self.assert_rebuilt("corrupt")

    def test_truncated_cache_gives_the_uncached_verdicts(self):
        self.assert_rebuilt("truncated")

    def test_empty_cache_gives_the_uncached_verdicts(self):
        self.assert_rebuilt("empty")

    def test_other_version_cache_gives_the_uncached_verdicts(self):
        self.assert_rebuilt("other-version")

    def test_same_size_edit_in_one_second_gives_the_uncached_verdict(self):
        # A same-size edit of guard.py, its mtime pinned back to the cached one. A cache trusted by mtime and size
        # judges with the edited code; the launcher must rebuild it from the hash of the source it reads, and give
        # the verdict a plain start gives. No sleep: the mtime is set to the cached one's exact value.
        root = tempfile.mkdtemp(dir=RUN_FOLDER)
        config = os.path.join(root, "config")
        hooks = os.path.join(config, "hooks")
        mutate_shared.guard_tree(hooks)
        guard_copy = os.path.join(hooks, "guard.py")
        launcher = os.path.join(hooks, "launch_guard.py")
        cache = cache_file(None, guard_copy)   # beside the copy: base_env strips PYTHONPYCACHEPREFIX for every child
        nogit = os.path.join(root, "nogit")   # a folder that is no git tree, so the payload reads no repo
        os.makedirs(nogit)
        payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": "cat .env"}, "cwd": nogit,
                              "session_id": "s-same-size-edit"})
        with open(guard_copy, "rb") as handle:
            true_source = handle.read()
        # The same eleven bytes: the env-file check in judge_shell never fires in the variant.
        old, new = b"if refusal:", b"if 0 and 1:"
        self.assertEqual(len(old), len(new), "the variant must be the same size as the source")
        self.assertEqual(true_source.count(old), 1, "the variant's anchor is not in guard.py exactly once")
        variant = true_source.replace(old, new, 1)

        # Warm the cache on the variant, and keep the variant's mtime: the cache records it.
        write_bytes(guard_copy, variant)
        cached_mtime = os.stat(guard_copy)
        warm = verdict_with_rule(*guard_call([sys.executable, launcher], payload, config))
        self.assertIsNotNone(read_bytes_or_none(cache), "no guard cache at %s after the warm start on the variant" % cache)
        self.assertNotEqual(warm[1], "deny", "the variant still denies cat .env (%r), so a stale cache would not show"
                            % (warm,))

        # Restore the true source, then pin its mtime to the cached one's: same size, same mtime as the stale cache.
        write_bytes(guard_copy, true_source)
        os.utime(guard_copy, ns=(cached_mtime.st_atime_ns, cached_mtime.st_mtime_ns))
        plain = verdict_with_rule(*guard_call([sys.executable, guard_copy], payload, config))
        self.assertEqual(plain[1:], ("deny", "env-file"), "a plain start gave %r for cat .env, want deny by env-file"
                         % (plain,))

        launched = verdict_with_rule(*guard_call([sys.executable, launcher], payload, config))
        self.assertEqual(launched, plain, "the launcher gave %r for cat .env after a same-size edit, a plain start %r: "
                         "the stale cache judged with the edited code" % (launched, plain))
        # By count of the stored hash: the stale cache was not used, so it now holds the hash of the restored source.
        expected_head = importlib.util.MAGIC_NUMBER + b"\x03\x00\x00\x00" + importlib.util.source_hash(true_source)
        head = (read_bytes_or_none(cache) or b"")[:16]
        self.assertEqual(head, expected_head, "the cache at %s does not hold the hash of the restored source: the "
                         "launcher did not rewrite the stale cache" % cache)


GUARD_PAYLOADS = (("rm -rf /", "deny"), ("echo hi", "allow"))  # a refused delete, and a call the guard lets through silently


def guard_call(argv, payload, config):
    """One guard start: argv, with the payload on stdin and CLAUDE_CONFIG_DIR at `config`. -> (rc, stdout)."""
    env = base_env()
    env["CLAUDE_CONFIG_DIR"] = config
    env["CLAUDE_GUARD_ROOT_PID"] = str(os.getpid())   # the suite stands in for `claude`, as test_guard.py does
    done = subprocess.run(argv, input=payload, capture_output=True, text=True, env=env, timeout=TIMEOUT)
    return done.returncode, done.stdout


def verdict_of(rc, out):
    """The verdict of one guard start: its return code and the permission it prints, or "allow" when it prints nothing."""
    if not out.strip():
        return rc, "allow"
    try:
        return rc, json.loads(out)["hookSpecificOutput"]["permissionDecision"]
    except (ValueError, KeyError, TypeError):
        return rc, "unreadable: " + out[:120]


def verdict_with_rule(rc, out):
    """The verdict of one guard start as (rc, decision, rule). The rule is the word before the colon of the printed
    reason, or "" when the start printed none."""
    rc, decision = verdict_of(rc, out)
    try:
        rule = json.loads(out)["hookSpecificOutput"]["permissionDecisionReason"].split(":", 1)[0]
    except (ValueError, KeyError, TypeError):
        rule = ""
    return rc, decision, rule


class GuardLauncher(unittest.TestCase):
    """The settings.json guard command starts hooks/launch_guard.py. Without the launcher beside the guard, the same
    command falls back to guard.py. Each start gives the verdict a plain start gives."""

    def guard_commands(self):
        with open(SETTINGS, encoding="utf-8") as handle:
            settings = json.load(handle)
        commands = []
        for groups in settings.get("hooks", {}).values():
            for group in groups:
                for hook in group.get("hooks", []):
                    if "hooks/guard.py" in hook.get("command", ""):
                        commands.append(hook["command"])
        return commands

    def test_the_settings_guard_commands_name_the_launcher(self):
        commands = self.guard_commands()
        self.assertTrue(commands, "settings.json holds no guard hook command, so the launcher check reads nothing")
        for command in commands:
            self.assertIn("launch_guard.py", command,
                          "a settings.json guard command starts guard.py without the launcher: %r" % command[:160])

    def test_without_the_launcher_the_command_falls_back_to_the_guard(self):
        root = tempfile.mkdtemp(dir=RUN_FOLDER)
        with_launcher = os.path.join(root, "with")
        without = os.path.join(root, "without")
        nogit = os.path.join(root, "nogit")   # a folder that is no git tree, so the payload reads no repo
        os.makedirs(nogit)
        for config in (with_launcher, without):
            mutate_shared.guard_tree(os.path.join(config, "hooks"))
        launcher = os.path.join(without, "hooks", "launch_guard.py")
        if os.path.isfile(launcher):   # main has no launcher to remove, and the same check then holds as its control
            os.remove(launcher)
        plain = [sys.executable, os.path.join(without, "hooks", "guard.py")]
        for command in self.guard_commands():
            for call, want in GUARD_PAYLOADS:
                payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": call}, "cwd": nogit,
                                      "session_id": "s-launcher-fallback"})
                with self.subTest(call=call, command=command[:48]):
                    start = verdict_of(*guard_call(plain, payload, without))
                    launched = verdict_of(*guard_call(["sh", "-c", command], payload, with_launcher))
                    fallback = verdict_of(*guard_call(["sh", "-c", command], payload, without))
                    self.assertEqual(start[1], want, "a plain start gave %r for %r, want %r" % (start, call, want))
                    self.assertEqual(launched, start, "the command through the launcher gave %r, a plain start %r"
                                     % (launched, start))
                    self.assertEqual(fallback, start, "the command without the launcher gave %r, a plain start %r: "
                                     "it does not fall back to guard.py" % (fallback, start))


class GuardLoaderLocation(unittest.TestCase):
    """The guard's cache lives beside the guard, and a read-only or missing cache folder changes no verdict."""

    @classmethod
    def setUpClass(cls):
        # The three runs need no cache of one another, so they run side by side. The default run starts with no cache
        # beside the guard: removing it makes the run show whether a start writes it.
        root = tempfile.mkdtemp(dir=RUN_FOLDER)
        cls.default_path = cache_file(None)   # the default: hooks/__pycache__/guard.<tag>.pyc
        if os.path.isfile(cls.default_path):
            os.remove(cls.default_path)
        readonly = os.path.join(root, "readonly")
        os.makedirs(readonly)
        os.chmod(readonly, 0o555)
        blocker = os.path.join(root, "not-a-folder")
        write_bytes(blocker, b"")   # a file where the cache folder would sit: the folder cannot be made
        try:
            cls.default, cls.read_only, cls.missing = run_all([
                loader_env(),
                loader_env(cache=readonly),
                loader_env(cache=os.path.join(blocker, "pyc")),
            ])
        finally:
            os.chmod(readonly, 0o755)
        cls.default_written = os.path.isfile(cls.default_path)

    def test_guard_cache_is_written_beside_the_guard(self):
        loader_clean(self, self.default, "the default-location run")
        self.assertTrue(self.default_written,
                        "no guard cache at %s after a guard call: the guard's source is compiled on every call"
                        % self.default_path)

    def test_read_only_cache_folder_changes_no_verdict(self):
        loader_clean(self, self.read_only, "a read-only cache folder")

    def test_missing_cache_folder_changes_no_verdict(self):
        loader_clean(self, self.missing, "a missing cache folder")


# --- The runner's crash scan (decide, tests/guard/s27664-owner-judge.py) and registration hygiene (add, hooks/test_guard.py).
# Each proof runs the runner on this repository's section files plus one section of its own, with MUTATE_ONLY set to the
# proof's prefix, so only the proof's cases run. The controls pass on the old runner; the proofs fail there: the planted
# crash passes, a twin name runs, and a FAIL line has no section line.
CRASH_PROOF = "crash-scan proof:"
REG_PROOF = "registration proof:"
EXTRA_SECTION = "s99990-hygiene.py"   # the one section file this file adds: last in order, its cases on line 2
EXTRA_NUMBER = 99990
JUDGE_CALL = "        judge(payload)\n"   # guard.py main(): the call a crash inside the guard raises from


def section_set(name, body):
    """This repository's section files, copied into a folder of the run folder named `name`, with one more: `body` as
    section 99990. The runner loads the whole set, so its ROOT and fixtures are the real ones. The copy follows
    build_with_extra in hooks/test_guard.py, which this file cannot import: that builder runs inside the runner."""
    folder = os.path.join(RUN_FOLDER, name)
    os.makedirs(folder, exist_ok=True)
    for entry in os.listdir(REAL_SECTIONS):
        if entry.endswith(".py"):
            shutil.copyfile(os.path.join(REAL_SECTIONS, entry), os.path.join(folder, entry))
    with open(os.path.join(folder, EXTRA_SECTION), "w", encoding="utf-8") as handle:
        handle.write("# section %d\n%s" % (EXTRA_NUMBER, body))
    return folder


def suite_run(folder, only=None, guard=None, knobs=None):
    """One run of the runner on the section set of `folder` (None is the repository's own), with MUTATE_ONLY=`only` when
    given, judged by `guard` when given, else by this repository's guard, with `knobs` set last. stdout goes to a file: a `sleep` the suite leaves behind holds a pipe open, and the run
    would wait."""
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GUARD_", "MUTATE_ONLY"))}
    if folder:
        env["GUARD_SECTION_DIR"] = folder
    if only:
        env["MUTATE_ONLY"] = only
    if guard:
        env["GUARD_UNDER_TEST"] = guard
    env.update(knobs or {})
    fd, out_path = tempfile.mkstemp(dir=RUN_FOLDER, suffix=".txt")
    with os.fdopen(fd, "w", encoding="utf-8") as out:
        done = subprocess.run(SUITE_CMD, stdout=out, stderr=subprocess.STDOUT, env=env, timeout=TIMEOUT)
    with open(out_path, encoding="utf-8", errors="replace") as handle:
        return Run(done.returncode, handle.read(), "")


def planted_guard(folder):
    """A copy of this repository's guard with its siblings, whose judge call raises: main() then fails open and logs a
    `crash` row, as a real crash inside the guard does. -> the copy's guard.py."""
    mutate_shared.guard_tree(folder)
    path = os.path.join(folder, "guard.py")
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    if text.count(JUDGE_CALL) != 1:
        raise RuntimeError("guard.py holds %d judge calls, want 1, so no crash can be planted" % text.count(JUDGE_CALL))
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text.replace(JUDGE_CALL, '        raise RuntimeError("planted crash")\n'))
    return path


FAIL_CLOSED_CALL = "        guard_pages._question_form_module()\n"   # planted in guard.py main(): the fail-closed writer, a refusal that logs a deny row
BROKEN_QUESTION_FORM = 'raise ImportError("this copy of the module was replaced by the case")\n'


def planted_fail_closed_guard(folder):
    """A copy of this repository's guard whose judge call is the fail-closed writer's own call, guard_pages._question_form_module, with
    the copy's question_form.py unimportable. The copy refuses as guard-crash (decision install-hooks-whole) and logs its
    row as `deny`, not `crash`, which is the row decide must read too. -> the copy's guard.py."""
    mutate_shared.guard_tree(folder)
    path = os.path.join(folder, "guard.py")
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    if text.count(JUDGE_CALL) != 1:
        raise RuntimeError("guard.py holds %d judge calls, want 1, so no refusal can be planted" % text.count(JUDGE_CALL))
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text.replace(JUDGE_CALL, FAIL_CLOSED_CALL))
    with open(os.path.join(folder, "question_form.py"), "w", encoding="utf-8") as handle:
        handle.write(BROKEN_QUESTION_FORM)
    return path


def printed_lines(text, prefix, name):
    return [line for line in text.splitlines() if line.startswith(prefix) and name in line]


class CrashScan(unittest.TestCase):
    """L2: an allow case fails when its guard run logged a crash row (decide), and a row of either writer counts: the
    fail-open `crash` row and the fail-closed `deny` row under rule guard-crash. One run holds six cases: a planted crash
    and a planted refusal (the proofs), and four controls: an intact guard, a crash row written before the run, and two
    cases that declare their crash."""

    @classmethod
    def setUpClass(cls):
        planted = planted_guard(os.path.join(RUN_FOLDER, "planted-guard"))
        refusing = planted_fail_closed_guard(os.path.join(RUN_FOLDER, "refusing-guard"))
        old_row = os.path.join(RUN_FOLDER, "old-row-config")
        os.makedirs(old_row, exist_ok=True)
        with open(os.path.join(old_row, "guard.log"), "w", encoding="utf-8") as handle:
            handle.write("2026-11-25T10:00:00-06:00\t\tcrash\tguard-crash\tan earlier crash\t-\n")
        body = "\n".join([
            'add(%r, "allow", command="echo hi", guard=%r)' % (CRASH_PROOF + " planted", planted),
            'add(%r, "allow", command="echo hi")' % (CRASH_PROOF + " intact"),
            'add(%r, "allow", command="echo hi", config=%r)' % (CRASH_PROOF + " old row", old_row),
            'add(%r, "allow", command="echo hi", guard=%r, crash=True)' % (CRASH_PROOF + " declared", planted),
            'add(%r, "deny", rule="guard-crash", command="echo hi", guard=%r, carries=("guard-crash",))'
            % (CRASH_PROOF + " refused as guard-crash", refusing),
            'add(%r, "deny", rule="guard-crash", command="echo hi", guard=%r, carries=("guard-crash",), crash=True)'
            % (CRASH_PROOF + " crash declared", refusing),
        ]) + "\n"
        cls.proof = suite_run(section_set("crash-scan", body), CRASH_PROOF)

    def test_an_allow_under_a_crashing_guard_fails_its_case(self):
        self.assertTrue(printed_lines(self.proof.out, "FAIL", CRASH_PROOF + " planted"),
                        "the allow case under a crashing guard printed no FAIL line (rc %d)" % self.proof.rc)

    def test_the_failing_line_says_a_crash_row_was_logged(self):
        lines = printed_lines(self.proof.out, "FAIL", CRASH_PROOF + " planted")
        self.assertTrue(lines, "no FAIL line for the allow case under the crashing guard")
        self.assertIn("the guard logged a crash row", lines[0], "the FAIL line does not name the crash row: %s" % lines[0])

    def test_control_an_intact_guard_passes_its_allow_case(self):
        self.assertTrue(printed_lines(self.proof.out, "PASS", CRASH_PROOF + " intact"), "no PASS line for the intact allow case")

    def test_control_a_crash_row_from_before_the_run_does_not_fail_a_case(self):
        self.assertTrue(printed_lines(self.proof.out, "PASS", CRASH_PROOF + " old row"),
                        "a crash row written before the run failed a later case")

    def test_control_a_case_that_declares_its_crash_passes_beside_its_row(self):
        self.assertTrue(printed_lines(self.proof.out, "PASS", CRASH_PROOF + " declared"),
                        "the case that declares its crash failed beside its row")

    def test_a_refusal_by_the_fail_closed_writer_fails_its_case(self):
        lines = printed_lines(self.proof.out, "FAIL", CRASH_PROOF + " refused as guard-crash")
        self.assertTrue(lines, "the case the fail-closed guard refuses printed no FAIL line (rc %d): its deny row was not read"
                        % self.proof.rc)
        self.assertIn("the guard logged a crash row", lines[0], "the FAIL line does not name the crash row: %s" % lines[0])

    def test_control_a_refusal_that_declares_its_crash_passes_beside_its_row(self):
        self.assertTrue(printed_lines(self.proof.out, "PASS", CRASH_PROOF + " crash declared"),
                        "the refusal that declares its crash failed beside its row")


REG_CASES = 3  # the cases the registration-lines section adds under REG_PROOF: one, two, wrong input


class RegistrationHygiene(unittest.TestCase):
    """L7: a second case under one name stops the run before any case, and a FAIL line names the case's section line and
    its input. Controls: distinct names run, and the merge tool's FAIL-line parser still reads the case name alone. The
    count line and the selected: lines of its MUTATE_ONLY run (REG_PROOF) say the cases that run, after the name filter."""

    @classmethod
    def setUpClass(cls):
        twins = "\n".join(['add(%r, "allow", command="echo hi")' % (REG_PROOF + " twin"),
                           'add(%r, "allow", command="echo bye")' % (REG_PROOF + " twin")]) + "\n"
        cls.twins = suite_run(section_set("twin-names", twins), REG_PROOF)
        body = "\n".join(['add(%r, "allow", command="echo hi")' % (REG_PROOF + " one"),
                          'add(%r, "allow", command="echo bye")' % (REG_PROOF + " two"),
                          'add(%r, "deny", command="echo hi")' % (REG_PROOF + " wrong input")]) + "\n"
        cls.lines = suite_run(section_set("registration-lines", body), REG_PROOF)

    def test_a_name_registered_twice_stops_the_run_before_any_case(self):
        self.assertIn("is registered at", self.twins.out, "the run with a twin name printed no refusal (rc %d)" % self.twins.rc)
        self.assertNotEqual(self.twins.rc, 0, "the run with a twin name exited 0")

    def test_a_failing_line_names_its_section_line_and_input(self):
        lines = printed_lines(self.lines.out, "FAIL", REG_PROOF + " wrong input")
        self.assertTrue(lines, "no FAIL line for the case the guard allows")
        self.assertIn("at %s:4, input: echo hi" % EXTRA_SECTION, lines[0],
                      "the FAIL line names no section line or input: %s" % lines[0])

    def test_control_distinct_names_run_and_pass(self):
        self.assertTrue(printed_lines(self.lines.out, "PASS", REG_PROOF + " one"), "no PASS line for the first distinct name")
        self.assertTrue(printed_lines(self.lines.out, "PASS", REG_PROOF + " two"), "no PASS line for the second distinct name")

    def test_control_the_merge_tool_reads_the_case_name_of_a_fail_line(self):
        merge = guard_merge.merge_module()
        self.assertIsNotNone(merge, "the merge tool did not load, so its FAIL-line parser cannot be read")
        lines = printed_lines(self.lines.out, "FAIL", REG_PROOF + " wrong input")
        self.assertTrue(lines, "no FAIL line to parse")
        self.assertEqual(merge.failing_line(lines[0])[1], REG_PROOF + " wrong input",
                         "the merge tool reads a different case name from the FAIL line: %s" % lines[0])

    def test_control_a_mutate_only_run_prints_the_cases_its_text_names(self):
        ran = [line for line in case_lines(self.lines.out) if REG_PROOF in line]
        self.assertEqual(len(ran), REG_CASES, "the run printed %d case lines for MUTATE_ONLY=%r, want %d"
                         % (len(ran), REG_PROOF, REG_CASES))

    def test_count_line_says_the_cases_the_run_ran(self):
        ran = [line for line in case_lines(self.lines.out) if REG_PROOF in line]
        selected = [line for line in self.lines.out.splitlines() if "selected: " in line and REG_PROOF in line]
        bad = [line for line in selected if line.startswith(CASE_START)]
        self.assertFalse(bad, "a selected: line starts with a result prefix: %s" % bad[:1])
        self.assertEqual(len(selected), len(ran), "the run printed %d selected: lines for %d cases, want one each"
                         % (len(selected), len(ran)))
        counts = re.findall(r"(\d+) cases selected to run", self.lines.out)
        self.assertTrue(counts, "the run printed no 'cases selected to run' count line")
        self.assertEqual(int(counts[0]), len(ran), "the count line says %s cases selected to run, but MUTATE_ONLY=%r ran %d"
                         % (counts[0], REG_PROOF, len(ran)))


def exit_of(**knobs):
    """The exit code of one run of test_guard.py under `knobs`, on top of the caller's environment minus an outer run's."""
    env = suite_env()
    env.pop("GUARD_FAMILY", None)
    env.update(knobs)
    with tempfile.TemporaryFile(dir=RUN_FOLDER) as err:
        return subprocess.run(SUITE_CMD, stdout=subprocess.PIPE, stderr=err, env=env, timeout=TIMEOUT).returncode


class AllSkippedRunReadsAsCannotRun(unittest.TestCase):
    """A family whose every check skips on this system exits 77, the code that says "could not run here"
    (lint/check_debt_retire.py reads it as unknown, which a cited run clears). A run that matched nothing exits 1."""

    def test_a_family_that_only_skips_exits_77(self):
        # scratchpad-owner is POSIX only: every check skips on Windows and runs on the other systems.
        want = 77 if os.name == "nt" else 0
        got = exit_of(GUARD_FAMILY="scratchpad-owner")
        self.assertEqual(got, want, "scratchpad-owner exited %r on this system, not %r" % (got, want))

    def test_a_run_that_matched_nothing_still_exits_1(self):
        # No family is set, so the opt-in family's skip row is printed: a skip count above 0 must not turn this into 77.
        got = exit_of(MUTATE_ONLY="no-such-case-name-in-any-family")
        self.assertEqual(got, 1, "a run that matched no case exited %r, not 1" % got)


# A section folder of the run-in-parts cases, in place of the real sections: its own stand-ins for what the runner
# takes from a section, so no guard starts. The runner's own log checks are left out of LOG_CHECKS (_Own), since they copy
# the real sections. `decide` allows every command but the three the failure cases name.
TINY_SECTION = """# section 1
ROOT = os.path.join(RUNNER_RUN, "tiny-root")
os.makedirs(ROOT, exist_ok=True)
WINDOWS_CHECKERS = set()


def materialize_all():
    pass


def slash(path):
    return path.replace(os.sep, "/")


def carried(fragment, reason):
    return fragment in reason


def names_the_target(reason, rule=None):
    return None


def decide(case):
    command = case["tool_input"]["command"]
    if command == "die":
        os._exit(0)
    if command.startswith("hang "):
        with open(command[5:], "w") as marker:
            marker.write(str(os.getpid()))
        time.sleep(600)
    return "allow", ""


class _Own(tuple):
    def __add__(self, more):
        return _Own(tuple(self) + tuple(m for m in more if not m[0].startswith(("sections:", "ready-budget:"))))


LOG_CHECKS_EXTRA = _TaggedLogs()
FAMILY = "misc"
"""
TINY_TAIL = """for number in range(1, 8):
    add("tiny case %d" % number, "allow", command="echo %d" % number)
LOG_CHECKS_EXTRA.append(("tiny log check", lambda: (True, "ok")))
skip_case("tiny skipped case", "no system runs it")
FAMILY = "fixtureless"
LOG_CHECKS_EXTRA.append(("tiny opt-in check", lambda: (True, "ok")))
LOG_CHECKS = _Own() + tuple(LOG_CHECKS_EXTRA)
"""
PART_LINE = re.compile(r"^GUARD_SHARD=(\d+/\d+): \d+ of those cases run in this shard$", re.M)
PAST_END = 999999  # a shard number past the end of any selection of the real sections, so no case runs
THREE_CPUS = ("import os\nos.cpu_count = lambda: 3\nos.process_cpu_count = lambda: 3\n"
              "os.sched_getaffinity = lambda pid: {0, 1, 2}\n")


def tiny_folder(name, head=""):
    """A section folder in the run folder named `name`: the stand-ins, then `head` (cases that come first), then
    seven cases, one log check, one skip row and one opt-in check."""
    folder = os.path.join(RUN_FOLDER, "tiny-" + name)
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "s00001-tiny.py"), "w", encoding="utf-8") as handle:
        handle.write(TINY_SECTION + head + TINY_TAIL)
    return folder


def local_run(folder, **knobs):
    """One run of the runner as a local run, or as `knobs` make it."""
    return suite_run(folder, knobs={"GITHUB_ACTIONS": "", **knobs})


def parts_of(run):
    """The GUARD_SHARD values of the shard lines a run printed, sorted."""
    return sorted(PART_LINE.findall(run.out))


def last_line(run):
    lines = [line for line in run.out.splitlines() if line.strip()]
    return lines[-1] if lines else ""


class GuardShardParts(unittest.TestCase):
    """GUARD_JOBS=<k> runs a shard as k processes, labelled (i + j*n)/(n*k), and the parent is red when a part is.
    A part takes the plain cut of its label, except where FULL_BUILD_COST divides the shard (split_over)."""

    @classmethod
    def setUpClass(cls):
        cls.folder = tiny_folder("plain")

    def assert_same_case_lines(self, split, single):
        self.assertTrue(case_lines(single.out), "the one-process run printed no case line (rc %d)" % single.rc)
        self.assertEqual(sorted(case_lines(split.out)), sorted(case_lines(single.out)),
                         "the parts did not print each case line exactly once, unchanged")

    def test_every_case_line_prints_once_and_the_sums_match_one_process(self):
        single = local_run(self.folder)
        split = local_run(self.folder, GUARD_JOBS="4")
        self.assertEqual(parts_of(split), ["1/4", "2/4", "3/4", "4/4"], "GUARD_JOBS=4 did not run four parts")
        self.assert_same_case_lines(split, single)
        self.assertEqual((split.rc, last_line(split)), (0, last_line(single)),
                         "the parent's summary is not the one-process summary")

    def test_the_full_build_runs_in_one_part_only_where_it_is_weighed(self):
        # Four log checks in a row that need the full build, the first one red: a plain cut gives one to each of the
        # four parts. FULL_BUILD_COST is weighed on Windows only, and a section can weigh it anywhere.
        head = 'def materialize_all():\n    say("tiny full build")\n' + "".join(
            'LOG_CHECKS_EXTRA.append(("tiny build check %d", lambda: (%r, "ok")))\n' % (n, n > 0) for n in range(4))
        for name, weigh, builds in (("this system", "", 1 if os.name == "nt" else 4),
                                    ("weighed", "FULL_BUILD_COST = 188\n", 1)):
            with self.subTest(name):
                folder = tiny_folder("builder " + name, weigh + head)
                single = local_run(folder)
                split = local_run(folder, GUARD_JOBS="4")
                self.assertEqual(parts_of(split), ["1/4", "2/4", "3/4", "4/4"], "GUARD_JOBS=4 did not run four parts")
                self.assert_same_case_lines(split, single)
                self.assertEqual(split.out.splitlines().count("tiny full build"), builds,
                                 "the full fixture build did not run in %d parts" % builds)
                self.assertEqual((split.rc, last_line(split)), (1, last_line(single)),
                                 "the parent's summary is not the one-process summary")
        # The rerun that a red part's line prints runs that part's cases, which here its GUARD_SHARD alone does not.
        printed = re.search(r"(?m)^test_guard FAIL: part GUARD_SHARD=1/4 exited 1; rerun it with (GUARD_.*)$", split.out)
        self.assertIsNotNone(printed, "the red part's line prints no rerun: %s" % split.out[-600:])
        rerun = local_run(folder, **dict(knob.split("=", 1) for knob in printed.group(1).split()))
        share = re.compile(r"(?m)^GUARD_SHARD=1/4: \d+ of those cases run in this shard$")
        self.assertEqual(share.findall(rerun.out), share.findall(split.out), "the rerun picked another share")
        self.assertEqual([n for n in range(4) if "tiny build check %d " % n in rerun.out], [0, 1, 2, 3],
                         "the rerun did not run the red part's log checks")
        self.assertEqual(rerun.rc, 1, "the rerun of the red part is not red")

    def test_each_log_check_starts_the_hook_clock_anew(self):
        # A stand-in guard_merge holds a load start an hour old, and each check puts it back there.
        head = ('import types\n'
                'clock = sys.modules["guard_merge"] = types.ModuleType("guard_merge")\n'
                'clock.HOOK_START = time.monotonic() - 3600\n'
                'def clock_check():\n'
                '    age, clock.HOOK_START = time.monotonic() - clock.HOOK_START, time.monotonic() - 3600\n'
                '    return age < 1800, "the hook clock is %d s old" % age\n'
                'LOG_CHECKS_EXTRA.append(("tiny first clock check", clock_check))\n'
                'LOG_CHECKS_EXTRA.append(("tiny second clock check", clock_check))\n')
        run = local_run(tiny_folder("clock", head))
        for label in ("tiny first clock check", "tiny second clock check"):
            self.assertRegex(run.out, r"(?m)^PASS .*\] %s\b" % label,
                             "%r read a hook clock that did not start with it" % label)

    def test_parts_of_a_shard_hold_the_cases_of_that_shard(self):
        single = local_run(self.folder, GUARD_SHARD="2/3")
        split = local_run(self.folder, GUARD_SHARD="2/3", GUARD_JOBS="2")
        self.assertEqual(parts_of(split), ["2/6", "5/6"], "GUARD_SHARD=2/3 with two jobs did not run shards 2 and 5 of 6")
        self.assert_same_case_lines(split, single)
        self.assertEqual((split.rc, last_line(split)), (0, last_line(single)),
                         "the parent's summary is not the one-process summary of the shard")

    def test_a_part_with_an_empty_share_is_no_failure(self):
        single = local_run(self.folder)
        split = local_run(self.folder, GUARD_JOBS="12")
        self.assertEqual(len(parts_of(split)), 12, "GUARD_JOBS=12 did not run twelve parts")
        self.assert_same_case_lines(split, single)
        self.assertEqual((split.rc, last_line(split)), (0, last_line(single)), "an empty share made the run red")

    def test_a_red_case_makes_the_parent_red(self):
        folder = tiny_folder("red", 'add("tiny red case", "deny", rule="x", command="echo red")\n')
        single = local_run(folder)
        split = local_run(folder, GUARD_JOBS="2")
        self.assertEqual(parts_of(split), ["1/2", "2/2"], "GUARD_JOBS=2 did not run two parts")
        self.assertEqual(split.rc, 1, "a red case left the parent's exit code at %d" % split.rc)
        self.assert_same_case_lines(split, single)
        self.assertEqual(last_line(split), last_line(single), "the parent's summary does not count the red case")
        self.assertRegex(split.out, r"(?m)^test_guard FAIL: .*1/2", "no line names the part that was red")

    def test_a_part_that_dies_makes_the_parent_red_and_is_named(self):
        head = 'add("tiny first", "allow", command="echo")\nadd("tiny dies", "allow", command="die")\n'
        split = local_run(tiny_folder("die", head), GUARD_JOBS="2")
        self.assertEqual(split.rc, 1, "a part that died with no summary left the exit code at %d" % split.rc)
        self.assertRegex(split.out, r"(?m)^test_guard FAIL: .*2/2", "no line names the part that died")

    def test_parts_that_select_different_counts_make_the_parent_red(self):
        head = 'if os.environ.get("GUARD_SHARD") == "2/2":\n    add("tiny extra", "allow", command="echo")\n'
        split = local_run(tiny_folder("disagree", head), GUARD_JOBS="2")
        self.assertEqual(split.rc, 1, "parts that selected different counts left the exit code at %d" % split.rc)
        self.assertRegex(split.out, r"(?m)^test_guard FAIL: .*selected", "no line names the disagreement")

    def test_parts_whose_shares_do_not_add_up_make_the_parent_red(self):
        # Part 2/2 takes a smaller share of the same selection, so only the sum of the shares is wrong.
        head = 'if os.environ.get("GUARD_SHARD") == "2/2":\n    GUARD_SHARD = (2, 3)\n'
        split = local_run(tiny_folder("short", head), GUARD_JOBS="2")
        self.assertEqual(split.rc, 1, "parts that ran fewer cases than the shard left the exit code at %d" % split.rc)
        self.assertRegex(split.out, r"(?m)^test_guard FAIL: the parts ran \d+ cases of this shard's \d+$",
                         "no line says the shares do not add up")

    def test_a_malformed_jobs_value_stops_before_any_case(self):
        bad = [("0", {}), ("two", {}), ("-1", {}), ("1.5", {}), ("2", {"MUTATE_ONLY": "tiny case"})]
        for value, extra in bad:
            with self.subTest(value=value, **extra):
                run = local_run(self.folder, GUARD_JOBS=value, **extra)
                self.assertEqual((run.rc != 0, case_lines(run.out)), (True, []), "GUARD_JOBS=%r ran cases" % value)
                self.assertIn("GUARD_JOBS", run.out, "the stop does not name GUARD_JOBS")

    @unittest.skipIf(os.name == "nt", "Windows delivers no SIGTERM to a handler")
    def test_a_signal_to_the_parent_ends_the_parts(self):
        markers = [os.path.join(RUN_FOLDER, "tiny-hang-%d" % n) for n in (1, 2)]
        head = "".join('add("tiny hang %d", "allow", command=%r)\n' % (n, "hang " + path)
                       for n, path in enumerate(markers, 1))
        folder = tiny_folder("hang", head)
        env = {k: v for k, v in os.environ.items() if k not in INHERITED}
        env.update(GUARD_SECTION_DIR=folder, GUARD_JOBS="2", CLAUDE_CONFIG_DIR=CONFIG_DIR)
        pids = []
        with tempfile.TemporaryFile(dir=RUN_FOLDER) as out:
            job = subprocess.Popen(SUITE_CMD, stdout=out, stderr=subprocess.STDOUT, env=env, start_new_session=True)
            try:
                deadline = time.monotonic() + 60  # a hang cap, never a pause
                while len(pids) < 2 and job.poll() is None and time.monotonic() < deadline:
                    pids = [pid for path in markers for pid in read_pids(path)]
                    time.sleep(0.05)
                self.assertEqual(len(set(pids)), 2, "two parts did not run their first case at once")
                job.send_signal(signal.SIGTERM)
                job.wait(timeout=CLEAN_WAIT * 3)
                deadline = time.monotonic() + CLEAN_WAIT
                while still_alive(pids) and time.monotonic() < deadline:
                    time.sleep(0.05)
                self.assertEqual(still_alive(pids), [], "a part outlived the signalled parent")
            finally:
                kill_job(job)
                for pid in still_alive(pids):
                    os.kill(pid, signal.SIGKILL)


class GuardShardPartsByDefault(unittest.TestCase):
    """With no GUARD_JOBS, a CI shard runs one process per CPU, and every other run runs one. The runs load the real
    sections, in a shard past the end, so no case runs. A sitecustomize on PYTHONPATH gives each run three CPUs."""

    @classmethod
    def setUpClass(cls):
        cls.cpus = os.path.join(RUN_FOLDER, "three-cpus")
        os.makedirs(cls.cpus, exist_ok=True)
        with open(os.path.join(cls.cpus, "sitecustomize.py"), "w", encoding="utf-8") as handle:
            handle.write(THREE_CPUS)

    def parts(self, ci="true", **knobs):
        """The shard values the parts printed, the parent's own left out."""
        run = local_run(None, GITHUB_ACTIONS=ci, PYTHONPATH=self.cpus,
                        GUARD_SHARD="%d/%d" % (PAST_END, PAST_END), **knobs)
        found = parts_of(run)
        self.assertTrue(found, "the run printed no shard line (rc %d): %s" % (run.rc, last_line(run)))
        return found

    def test_a_ci_shard_runs_one_process_per_cpu(self):
        want = sorted("%d/%d" % (PAST_END * j, PAST_END * 3) for j in (1, 2, 3))
        self.assertEqual(self.parts(), want, "a CI shard on three CPUs did not run its three parts")

    def test_control_a_local_run_or_a_narrowed_run_is_one_process(self):
        """A control: today's runner starts one process too."""
        one = ["%d/%d" % (PAST_END, PAST_END)]
        section = os.path.join(REAL_SECTIONS, "s02747-shared-tree.py")
        runs = [{"ci": ""}, {"MUTATE_ONLY": "no-such-case"}, {"GUARD_FAMILY": "misc"}, {"GUARD_TESTS": "windows-slice"},
                {"GUARD_SECTION_DIR": tiny_folder("default")}, {"GUARD_SECTIONS": section}]
        for knobs in runs:
            with self.subTest(**knobs):
                self.assertEqual(self.parts(**knobs), one, "the run started parts")


class FamilyBuildsNoFixture(unittest.TestCase):
    """A run of FAMILY does not build every fixture. A child loads test_guard.py, puts a marker and an exit in place of
    the full build (materialize_all), and runs it on FAMILY. With the argument "plant" it first adds one log check to
    FAMILY that is not fixtureless, which shows the marker does fire. With "skip" it adds one skip row, which reads no
    fixture, so it builds none."""

    DRIVER = ("import sys; sys.path.insert(0, %r); import test_guard\n"
              "def built():\n"
              "    print('FULL FIXTURE BUILD')\n"
              "    sys.exit(3)\n"
              "test_guard.materialize_all = built\n"
              "if sys.argv[1:] == ['skip']:\n"
              "    test_guard.skip_case('planted: a skip row', 'no system runs it')\n"
              "    test_guard.LOG_FAMILY['planted: a skip row'] = test_guard.GUARD_FAMILY\n"
              "    test_guard.LOG_CHECKS += (test_guard.SKIP_ROWS[-1],)\n"
              "if sys.argv[1:] == ['plant']:\n"
              "    test_guard.LOG_CHECKS += (('planted: not fixtureless', lambda: (True, '')),)\n"
              "    test_guard.LOG_FAMILY['planted: not fixtureless'] = test_guard.GUARD_FAMILY\n"
              "sys.exit(test_guard.main())\n" % HERE)

    def run_driver(self, *args):
        return subprocess.run([sys.executable, "-c", self.DRIVER, *args], capture_output=True, text=True,
                              encoding="utf-8", errors="replace", env=suite_env(), timeout=TIMEOUT)

    def test_a_family_run_builds_no_full_fixture_set(self):
        done = self.run_driver()
        self.assertNotIn("FULL FIXTURE BUILD", done.stdout, "a run of the %s family builds every fixture: the beat "
                         "suite would pay for it in each child run" % FAMILY)
        self.assertIn(SUMMARY, done.stdout, done.stdout[-800:] + done.stderr[-800:])
        skip = self.run_driver("skip")
        self.assertNotIn("FULL FIXTURE BUILD", skip.stdout, "a skip row counts as a check that builds every fixture")
        self.assertIn("SKIP  planted: a skip row", skip.stdout, skip.stdout[-800:] + skip.stderr[-800:])

    def test_control_a_log_check_that_is_not_fixtureless_builds_it(self):
        done = self.run_driver("plant")
        self.assertIn("FULL FIXTURE BUILD", done.stdout, "the marker did not fire for a log check that is not "
                      "fixtureless, so the case above proves nothing: %s" % done.stderr[-500:])


class OneCaseRunLeavesTheArmCheckOut(unittest.TestCase):
    """macos_arm_problems() walks the syntax tree of every guard module, and a run of one named case (MUTATE_ONLY) does
    not need it. A child loads test_guard.py, puts a problem in place of the arm check, and runs it on FAMILY: a run
    that does the check prints the problem and stops."""

    DRIVER = ("import sys; sys.path.insert(0, %r); import test_guard\n"
              "test_guard.macos_arm_problems = lambda: ['stand-in arm problem']\n"
              "sys.exit(test_guard.main())\n" % HERE)
    ONE_NAME = "sendmessage-session-id: to a session_ id is refused"  # a case of FAMILY

    def run_driver(self, only=None):
        env = suite_env()
        if only:
            env["MUTATE_ONLY"] = only
        return subprocess.run([sys.executable, "-c", self.DRIVER], capture_output=True, text=True,
                              encoding="utf-8", errors="replace", env=env, timeout=TIMEOUT)

    def test_a_family_run_does_the_arm_check(self):
        """Control: with no case filter the check runs."""
        done = self.run_driver()
        self.assertIn("macos arm check FAIL: stand-in arm problem", done.stdout, done.stderr[-500:])

    def test_a_one_case_run_leaves_the_arm_check_out(self):
        done = self.run_driver(self.ONE_NAME)
        self.assertNotIn("macos arm check FAIL", done.stdout, "a run of one named case still ran the arm check")
        self.assertEqual(done.returncode, 0, done.stdout[-800:] + done.stderr[-800:])


if __name__ == "__main__":
    try:
        result = unittest.main(exit=False, verbosity=2).result
    finally:
        shutil.rmtree(RUN_FOLDER, ignore_errors=True)  # test-temp-standard: teardown removes the run folder
    sys.exit(0 if result.wasSuccessful() else 1)
