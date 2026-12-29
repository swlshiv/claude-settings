#!/usr/bin/env python3
"""Accuracy of the machine-load readings against the OS's own tools. Standard library only, and no
test runner.

Run it from the repository root, on a real Windows or Mac host:

    python hooks/test_guard_load_os.py

On any other platform each case prints SKIP and the run passes. GUARD_UNDER_TEST points the run at
another copy of the guard, as in hooks/test_guard.py.

WHAT IT PROVES. The load brake in hooks/guard.py judges a start call from memory and disk. A reading
that is off by a wide margin brakes a healthy machine or lets a full one run, and the unit cases in
hooks/test_guard.py cannot see it, because they replace the reader. Here the real reader runs and
each reading is compared with the OS's own tool, taken a moment later, within a tolerance. The
tolerances are wide on purpose: the machine moves between two reads, and the brake needs the right
level, not the exact digit. This file checks memory and disk against the OS's tools. The Windows run queue is compared
with no OS tool here: its cases feed read_run_queue_per_cpu fixed counts and check the arithmetic (decision machine-load-brake).

THE READER. read_load() is the function named in the load-brake section of hooks/test_guard.py. It
returns a dict, and each reading is defined here:

  memory_pct      percent of physical memory IN USE.
                  Windows reference: Win32_OperatingSystem, 100 * (total - free) / total.
                  Mac reference: memory_pressure, 100 - "System-wide memory free percentage".
  disk_free_gb    GB FREE on the drive that holds the home folder, 2**30 bytes to the GB.
                  Windows reference: Get-PSDrive, Free / 1GB.
                  Mac reference: df -k on the home folder, Available / 1048576 (KiB to GiB).
  disk_total_gb   GB of the drive that holds the home folder, in the same unit.
                  Windows reference: Get-PSDrive, (Free + Used) / 1GB.
                  Mac reference: df -k on the home folder, 1K-blocks / 1048576.

The brake counts no claude process, so no reading here does.
"""

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys

import case_runner_test  # noqa: E402  the one zero-case check for a hand runner (hooks/case_runner_test.py)

HERE = os.path.dirname(os.path.abspath(__file__))
GUARD = os.environ.get("GUARD_UNDER_TEST") or os.path.join(HERE, "guard.py")

# Per reading, the points of percent (or GB, for the disk) by which the reader and the OS tool may differ.
TOLERANCE = {
    "win32": {"memory_pct": 5.0, "disk_free_gb": 2.0, "disk_total_gb": 1.0},
    "darwin": {"memory_pct": 8.0, "disk_free_gb": 2.0, "disk_total_gb": 1.0},
}

WINDOWS_SCRIPT = r"""
$os = Get-CimInstance Win32_OperatingSystem
$drive = Get-PSDrive -Name $env:LB_DRIVE
[pscustomobject]@{
  memory_pct = 100 * ($os.TotalVisibleMemorySize - $os.FreePhysicalMemory) / $os.TotalVisibleMemorySize
  disk_free_gb = $drive.Free / 1GB
  disk_total_gb = ($drive.Free + $drive.Used) / 1GB
} | ConvertTo-Json -Compress
"""


def run(*command, env=None):
    done = subprocess.run(list(command), capture_output=True, text=True, timeout=60, env=env)
    if done.returncode != 0:
        raise RuntimeError("%s exited %d: %s" % (command[0], done.returncode, done.stderr.strip()[:120]))
    return done.stdout


def windows_reference():
    drive = os.path.splitdrive(os.path.expanduser("~"))[0].rstrip(":")
    shell = shutil.which("powershell") or shutil.which("pwsh")
    out = run(shell, "-NoProfile", "-NonInteractive", "-Command", WINDOWS_SCRIPT,
              env=dict(os.environ, LB_DRIVE=drive))
    return json.loads(out)


def mac_reference():
    pressure = run("memory_pressure")
    free = re.search(r"System-wide memory free percentage:\s*(\d+)%", pressure)
    df = run("df", "-k", os.path.expanduser("~")).strip().splitlines()[-1].split()
    return {
        "memory_pct": 100 - int(free.group(1)),
        "disk_free_gb": int(df[3]) / 1048576,
        "disk_total_gb": int(df[1]) / 1048576,
    }


REFERENCE = {"win32": windows_reference, "darwin": mac_reference}


def load_reader():
    """The read_load function of the guard under test, or None."""
    for name in [n for n in sys.modules if n == "guard_core" or n.startswith("guard_")]:
        sys.modules.pop(name, None)   # each load gets modules of its own
    spec = importlib.util.spec_from_file_location("guard_under_test", GUARD)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    holders = [module] + [m for n, m in list(sys.modules.items())
                          if n.startswith("guard_") and m is not None]
    return next((m.read_load for m in holders if hasattr(m, "read_load")), None)


def check_reading(key):
    """The reader's `key` against the OS tool, within the platform's tolerance. Returns (ok, note)."""
    read_load = load_reader()
    if read_load is None:
        return False, "no read_load function in guard.py or a guard_*.py module"
    tolerance = TOLERANCE[sys.platform][key]
    try:
        reading = read_load()[key]
    except Exception as exc:
        return False, "read_load failed on %s: %s: %s" % (sys.platform, type(exc).__name__, str(exc)[:80])
    if reading is None:
        return False, "read_load left %s unread on %s" % (key, sys.platform)
    reference = REFERENCE[sys.platform]()[key]
    gap = abs(reading - reference)
    return (gap <= tolerance,
            "%s read %.1f, the OS tool %.1f, gap %.1f, tolerance %.1f" % (key, reading, reference, gap, tolerance))


# THE RUN QUEUE, IN PROCESS (decision machine-load-brake). read_run_queue_per_cpu(samples, gap_s, runnable, cpus, sleep, platform) is
# the Windows CPU reading: the mean of `samples` counts of runnable threads (Ready, Running, Standby, DeferredReady; the Idle process
# skipped), `gap_s` apart, over the CPU count. count_runnable_threads(raw) reads one NtQuerySystemInformation class 5 buffer. These
# cases feed fixed counts and a counting sleep, so no case waits; the one live case reads this host.
WINDOWS = ("win32", "darwin", "linux")


def brake():
    import guard_load_brake
    return guard_load_brake


def queue_reader():
    """read_run_queue_per_cpu from hooks/guard_load_brake.py. Until it exists, a stand-in returns None, so each case that expects a
    reading fails on its value and not on an import error."""
    return getattr(brake(), "read_run_queue_per_cpu", lambda *args, **kwargs: None)


def fixed_counts(*counts):
    """A runnable-thread counter that yields each count in turn. A call past the last one raises, so a loop cannot hang."""
    queue = list(counts)

    def runnable():
        if not queue:
            raise RuntimeError("the reader asked for more samples than the case gives")
        return queue.pop(0)
    return runnable


def queue_want_check(counts, want, cpus=8, platform="win32"):
    """read_run_queue_per_cpu over `counts` on `cpus` CPUs gives `want`, or no reading when `want` is None."""
    def check():
        got = queue_reader()(platform=platform, runnable=fixed_counts(*counts), cpus=cpus, sleep=lambda seconds: None)
        if want is None:
            return got is None, "read_run_queue_per_cpu returned %r, want no reading (None)" % (got,)
        return got is not None and abs(got - want) < 1e-9, "read_run_queue_per_cpu returned %r, want %r" % (got, want)
    return check


def queue_sleeps_check():
    """The default is 5 samples with a sleep of 0.2 s between each pair: 4 sleeps."""
    sleeps = []
    queue_reader()(platform="win32", runnable=fixed_counts(8, 8, 8, 8, 8), cpus=8, sleep=sleeps.append)
    return sleeps == [0.2] * 4, "read_run_queue_per_cpu slept %r between its 5 samples, want four sleeps of 0.2 s" % (sleeps,)


def queue_failed_sample_check():
    def failing():
        raise OSError("NtQuerySystemInformation failed")
    got = queue_reader()(platform="win32", runnable=failing, cpus=8, sleep=lambda seconds: None)
    return got is None, "read_run_queue_per_cpu returned %r on a failed sample, want no reading (None)" % (got,)


def process_record(pid, states, last):
    """One SYSTEM_PROCESS_INFORMATION record of an NtQuerySystemInformation class 5 buffer: next offset (0 for the last), thread
    count, pid at 0x50, a 0x100-byte header, then one 0x50-byte thread record per state with its state at 0x44."""
    import struct
    size = 0x100 + 0x50 * len(states)
    raw = bytearray(size)
    struct.pack_into("<II", raw, 0, 0 if last else size, len(states))
    struct.pack_into("<Q", raw, 0x50, pid)
    for index, state in enumerate(states):
        struct.pack_into("<I", raw, 0x100 + index * 0x50 + 0x44, state)
    return bytes(raw)


def count_check():
    """States 1, 2, 3 and 7 count; 0, 4, 5, 6 and 8 do not; the Idle process (pid 0) counts nothing."""
    counter = getattr(brake(), "count_runnable_threads", lambda raw: None)
    raw = (process_record(0, [2, 2, 2], False) + process_record(4, [1, 2, 3, 7, 0, 4, 5, 6, 8], False)
           + process_record(9, [5, 5], True))
    got = counter(raw)
    return got == 4, "count_runnable_threads returned %r, want 4 (states 1, 2, 3 and 7 of a real process, the Idle process skipped)" % (got,)


def live_runnable_check():
    """The real call on this host: a positive count, at least this process's own running thread."""
    got = getattr(brake(), "_runnable_threads", lambda: None)()
    return isinstance(got, int) and got >= 1, "_runnable_threads returned %r on this host, want a count of at least 1" % (got,)


CASES = [
    ("memory in use matches the OS tool", lambda: check_reading("memory_pct"), ("win32", "darwin")),
    ("disk free on the home drive matches the OS tool", lambda: check_reading("disk_free_gb"),
     ("win32", "darwin")),
    ("disk size on the home drive matches the OS tool", lambda: check_reading("disk_total_gb"),
     ("win32", "darwin")),
    ("run queue: the mean of 5 samples over the CPU count (8, 16, 24, 32, 40 on 8 CPUs reads 3.0)",
     queue_want_check((8, 16, 24, 32, 40), 3.0), WINDOWS),
    ("run queue: an idle machine reads 0.0", queue_want_check((0, 0, 0, 0, 0), 0.0), WINDOWS),
    ("run queue: four sleeps of 0.2 s between the 5 samples", queue_sleeps_check, WINDOWS),
    ("run queue: a failed sample reads no reading", queue_failed_sample_check, WINDOWS),
    ("run queue: off Windows reads no reading, even with counts",
     queue_want_check((8, 8, 8, 8, 8), None, platform="darwin"), WINDOWS),
    ("run queue: counts thread states 1, 2, 3 and 7 and skips the Idle process", count_check, WINDOWS),
    ("run queue: the live call counts at least one runnable thread", live_runnable_check, ("win32",)),
]


def main():
    if case_runner_test.no_cases_exit(CASES, "test_guard_load_os"):
        return 1
    failed = skipped = ran = 0
    for label, check, platforms in CASES:
        if sys.platform not in platforms:
            skipped += 1
            print("SKIP  %s  (needs %s, this is %s)" % (label, " or ".join(platforms), sys.platform))
            continue
        ran += 1
        ok, note = check()
        failed += 0 if ok else 1
        print("%s  %s  (%s)" % ("PASS" if ok else "FAIL", label, note))
    if failed:
        print("test_guard_load_os FAIL: %d of %d cases wrong, %d skipped" % (failed, ran, skipped))
        return 1
    print("test_guard_load_os PASS: %d of %d cases right, %d skipped" % (ran, ran, skipped))
    return 0


if __name__ == "__main__":
    sys.exit(main())
