"""The guard's load brake family: the machine-load brake and the audit's disk cleanup.

guard.py is the only entry point, and it calls these checks in its fixed order. The family holds the start-call brake
(load_hit), the running-agent brake, the background-lint brake, the load readings, and the cleanup
form that the owed compaction audit lets through while a full disk refuses the audit spawn.
Other files reach these names through `guard`. This module's own `Rule index:` section lists each rule added
here; guard.py's header lists the earlier ones.
"""
# INSTALL_ID = "uninstalled"

import importlib
import os
import collections
import json
import random
import re
import shlex
import stat
import sys
import tempfile
import time

import limits
from guard_checkout import AGENT_ID
from guard_core import SHELL_TOOLS, WRITE_TOOLS, is_cloud, split_segments, strip_heredoc_bodies
from guard_handoff import AUDIT_SPAWN_PASSED
from guard_rule9 import SESSION_TOOL, SPAWN_TOOLS
from guard_browser import browser_run_hit
from guard_stream import CHECK_COMMANDS, cpu_heavy_hits, lint_start_hit, queue_required_hits
from override import BRAKE_MODES, WAIT_RULE, brake_mode_path


# THE MACHINE-LOAD BRAKE (decision machine-load-brake). A start call (a call that starts a lane or an agent) reads the machine's load once. Memory in
# use is a share of this machine's memory; disk free on the home drive is in GB (2**30 bytes) against the drive's
# size. Busy (memory over its Busy point, row memory-busy, or disk free under the smaller of 10% of the disk and 15 GB, or the CPU over its limit
# on a platform that has a CPU row: judge_cpu below, or on a Mac compressed memory at or over row memory-compressed-hold) refuses a Workflow and an
# explicit background Agent or Task call. An Agent or Task call passes at busy only when it leaves
# run_in_background out or sets it false. (In the desktop harness a left-out call still runs in the background
# and the field is not offered, so busy does not slow an Agent call there.) Full (memory over its Full point, row memory-full, disk free
# under the smaller of 15% of the disk and 5 GB) refuses every start call. A reading that cannot be read counts as normal. A shell
# or file write also reads load (RUNNING_AGENT_TOOLS, below) when an agent makes it, or on a Mac a session with a desktop id. A cloud session (CLAUDE_CODE_REMOTE
# "true") brakes a start call at a full disk (read once from "/") or at memory over its Full point, and skips busy memory,
# busy disk and every running-agent call. A cloud start and a cloud heavy shell command are also judged on the CPU, by the
# "cloud" row of hooks/limits.json (decision machine-load-brake, "Cloud sessions").
# SESSION_TOOL stays in the list, but no PreToolUse hook sees a start_session call (see SESSION_TOOL). The session-board
# mod calls load_hit with it from its own tool.call handler, for start_session and start_lane (mods/session-board/hooks/
# lib.mjs START_LOAD_PY). The audit after the call does not read load.
START_TOOLS = SPAWN_TOOLS + ("Workflow", SESSION_TOOL)
MEMORY_BUSY_ROW, MEMORY_FULL_ROW = "memory-busy", "memory-full"   # the rows of hooks/limits.json that hold the two memory points (owner, 16:41 CST Dec 10 2026)
# Compressed memory's share of a Mac's physical memory that holds new heavy work (owner, 01:02 CST Dec 31 2026), and the shipped
# point when the row cannot be read.
MEMORY_COMPRESSED_ROW, MEMORY_COMPRESSED_FALLBACK = "memory-compressed-hold", 40.0
LOAD_BUSY_DISK_SHARE, LOAD_BUSY_DISK_GB = 10.0, 15.0   # busy: free under the smaller of the two


def _full_disk_line():
    """(percent of the drive, GB) from the rows disk-full-share and disk-full-gb of hooks/limits.json, in one read, or the shipped
    line when they cannot be read: an unread line never counts as absent."""
    try:
        values = {row["id"]: row["value"] for row in limits.rows()}
        return float(values["disk-full-share"]), float(values["disk-full-gb"])
    except Exception:
        return 15.0, 5.0


# full: free under the smaller of the two; also the floor a running job stops at (owner, 19:34 CST Dec 13 2026).
LOAD_FULL_DISK_SHARE, LOAD_FULL_DISK_GB = _full_disk_line()
GIB = 2 ** 30
LOAD_CITE = "(decision machine-load-brake, a busy or full machine starts no new lane or agent)"
LOAD_LANE_CITE = "(decision machine-load-brake, a full machine stops a running agent at its next shell or file write)"
LOAD_BUSY_REASON = "the machine is busy (%s). %s " + LOAD_CITE
LOAD_BUSY_AGENT_FORM = ", or make this an Agent call that leaves run_in_background out or sets it false"
LOAD_BUSY_NO_FOREGROUND = "A Workflow has no foreground form. "
LOAD_FULL_REASON = "the machine is full (%s). No new lane or agent starts until the load drops. Wait, then retry. " + LOAD_CITE
LOAD_SWEEP = "python3 ~/.claude/janitor/sweep.py --root <repo> --attended --fast"
LOAD_FULL_CLOUD_REASON = ("the disk is full (%s). No new lane or agent starts until space is freed. Free it with "
                          + LOAD_SWEEP + " (preview first, then add --confirm), then retry. "
                          + 'On Windows, double-quote the root: --root "D:/a/repo". ' + LOAD_CITE)


LOAD_LINT_CITE = "(decision machine-load-brake, a full machine starts no lint)"
LOAD_LINT_REASON = "the machine is full (%s). No lint starts until the load drops. Wait, then retry. " + LOAD_LINT_CITE
LOAD_LINT_DISK_REASON = ("the disk is full (%s). No lint starts until space is freed. Free it with " + LOAD_SWEEP
                         + " (preview first, then add --confirm), then retry. " + LOAD_LINT_CITE)


# THE CPU READ (owner B1 a, 18:02 CST Dec 3 2026, scoped to darwin at 18:03 CST; the numbers 4 and 8, owner 23:48 CST Dec 9 2026;
# cloud 4.0, owner 15:50 CST Dec 23 2026; decision machine-load-brake). The one home of the CPU limits and of what each caller does
# when the CPU is over them. Busy is the row
# `load-per-cpu-<platform>` of hooks/limits.json and Full is the row `load-per-cpu-full-<platform>`; a platform with no row judges no
# CPU. The reading is the 5-minute load average per CPU on darwin and in cloud, and the run queue per CPU on win32
# (read_run_queue_per_cpu). The compile queue's start hold (StartHold) also judges the 1-minute value on darwin, while the last build
# start is too young for the 5-minute one to show it. Over is at or above the limit. A
# caller names itself, and the table holds its word for an over CPU: the callers act on that word and keep no copy of the limits.
# The table lists the exceptions only. A caller it does not list gets CPU_DEFAULT_ACTION, so a new caller that starts heavy work
# waits for the load to fall, never runs unbraked.
CPU_LIMIT_BASE = "load-per-cpu"
CPU_FULL_LIMIT_BASE = "load-per-cpu-full"
CPU_DEFAULT_ACTION = "wait"
CPU_ACTIONS = {"agent": "refuse", "heavy-shell": "refuse", "combine": "merge alone", "session-start": "none", "ready-rows": "ci", "queued-test": "ci", "lane-lint": "ci"}
CPU_NO_ACTION = "none"
CPU_PUSH_OFFER = "Push and let GitHub CI run it, or wait."   # the line a wait or a refusal on the CPU gives for a run the web CI can do (owner, 17:05 CST Dec 10 2026)
CPU_TURBO_OFFER = "To raise the limit, type `brake turbo 8h`."
# A cloud session hears no turbo offer (it reads no mode), and its push offer says what a push needs there.
CPU_CLOUD_PUSH_NOTE = " (this needs an open pull request: a push alone starts no CI run)"
CPU_POLL_S = 30.0         # time-pinned-ok: only how soon a waiting run sees the load fall; it bounds and refuses nothing
CPU_SAY_EVERY_S = 300.0   # time-pinned-ok: only how often a waiting run prints a line a person reads
LOAD_BRAKE_RULE = WAIT_RULE  # the rule id the owner's `override load-brake` names; the wait's row and its lift carry it
WAIT_DECISION, WAIT_TOOL = "wait", "wait_for_cpu"  # the guard.log decision and tool of a wait's own row


CGROUP_CPU_MAX = "/sys/fs/cgroup/cpu.max"   # cgroup v2: "<quota> <period>" in microseconds, the quota "max" when there is none


def _cloud_cpus():
    """The CPUs a cloud session may use: the smaller of its affinity set and its cgroup quota. A cloud host can report far more CPUs
    than the session gets, which would make its load per CPU read low. A part that cannot be read bounds nothing."""
    try:
        cpus = len(os.sched_getaffinity(0))
    except (AttributeError, OSError):
        cpus = os.cpu_count() or 1
    try:
        with open(CGROUP_CPU_MAX, encoding="ascii") as handle:
            quota, period = handle.read().split()
        share = int(quota) / int(period)
    except (OSError, ValueError, ZeroDivisionError):
        return cpus
    return min(cpus, share) if share > 0 else cpus


def read_new_load_per_cpu():
    """The 1-minute load average per CPU, which shows a new build sooner than the 5-minute one, or None where it cannot be read. Read
    by the start hold (StartHold) alone, on a Mac."""
    try:
        return os.getloadavg()[0] / (os.cpu_count() or 1)
    except (AttributeError, OSError):
        return None


def read_load_per_cpu():
    """The 5-minute load average per CPU, or None where it cannot be read (Windows has no load average). A cloud session divides
    by the CPUs it may use (_cloud_cpus)."""
    try:
        return os.getloadavg()[1] / (_cloud_cpus() if is_cloud() else os.cpu_count() or 1)
    except (AttributeError, OSError):
        return None


# THE WINDOWS CPU READ (decision machine-load-brake, "How it reads"). Windows has no load average, so its CPU reading is the run queue
# per CPU: the mean count of runnable threads over WIN_RUNQ_SAMPLES reads WIN_RUNQ_GAP_S apart, divided by the CPU count. One read is
# one NtQuerySystemInformation call through ctypes in this process (no child process, no file). Only wait_for_cpu and the send-to-GitHub reads take it, and only
# where the platform has a CPU row; the per-call brake never samples or sleeps.
WIN_RUNQ_SAMPLES = 5
WIN_RUNQ_GAP_S = 0.2   # time-pinned-ok: only how far apart the run-queue reads are; it bounds and refuses nothing
# SYSTEM_PROCESS_INFORMATION (class 5) offsets on 64-bit Windows: a 0x100-byte process header, then one 0x50-byte thread record per
# thread. The process header holds the next-record offset and the thread count at 0, the pid at 0x50; a thread's state is at 0x44.
NT_PROCESS_INFO_CLASS = 5
NT_INFO_LENGTH_MISMATCH = 0xC0000004
NT_PROCESS_HEADER, NT_THREAD_RECORD, NT_THREAD_STATE, NT_PROCESS_PID = 0x100, 0x50, 0x44, 0x50
NT_RUNNABLE_STATES = frozenset((1, 2, 3, 7))   # Ready, Running, Standby, DeferredReady
_nt_buffer = []


def count_runnable_threads(raw):
    """The number of runnable threads in one class 5 buffer `raw`: the threads in states 1, 2, 3 and 7 of every process but the Idle
    process (pid 0), whose per-CPU idle threads read as running."""
    import struct
    offset, count = 0, 0
    while True:
        following, threads = struct.unpack_from("<II", raw, offset)
        if struct.unpack_from("<Q", raw, offset + NT_PROCESS_PID)[0] != 0:
            first = offset + NT_PROCESS_HEADER
            for index in range(threads):
                if struct.unpack_from("<I", raw, first + index * NT_THREAD_RECORD + NT_THREAD_STATE)[0] in NT_RUNNABLE_STATES:
                    count += 1
        if not following:
            return count
        offset += following


def _runnable_threads():
    """The runnable-thread count now, from one NtQuerySystemInformation class 5 call. Raises OSError when the call fails; only
    Windows has the call."""
    import ctypes
    ntdll = ctypes.WinDLL("ntdll")
    if not _nt_buffer:
        _nt_buffer.append(ctypes.create_string_buffer(1 << 22))
    need = ctypes.c_ulong()
    while True:
        buffer = _nt_buffer[0]
        status = ntdll.NtQuerySystemInformation(NT_PROCESS_INFO_CLASS, buffer, len(buffer), ctypes.byref(need)) & 0xFFFFFFFF
        if status == NT_INFO_LENGTH_MISMATCH:
            _nt_buffer[0] = ctypes.create_string_buffer(need.value + (1 << 20))
            continue
        if status:
            raise OSError("NtQuerySystemInformation failed: 0x%08X" % status)
        return count_runnable_threads(buffer.raw)


def read_run_queue_per_cpu(samples=WIN_RUNQ_SAMPLES, gap_s=WIN_RUNQ_GAP_S, runnable=None, cpus=None, sleep=time.sleep, platform=None):
    """The mean runnable-thread count over `samples` reads `gap_s` seconds apart (`runnable`, _runnable_threads when none is passed,
    with `sleep` between reads), divided by `cpus` (os.cpu_count() when none). None off Windows and on a failed read."""
    if (platform or sys.platform) != "win32":
        return None
    try:
        runnable = runnable or _runnable_threads
        counts = []
        for index in range(samples):
            if index:
                sleep(gap_s)
            counts.append(runnable())
        return sum(counts) / len(counts) / (cpus or os.cpu_count() or 1)
    except Exception:
        return None


def cpu_platform(platform=None):
    """The platform key whose CPU row judges this session: `platform` when one is given, else "cloud" in a cloud session, else
    sys.platform. A cloud host reports linux, and it takes no linux row."""
    return platform or ("cloud" if is_cloud() else sys.platform)


def _is_windows(platform):
    return cpu_platform(platform) == "win32"


def _cpu_reader(platform):
    """wait_for_cpu's default reader for `platform`: the run queue per CPU (read_run_queue_per_cpu) on Windows, the 5-minute load per
    CPU elsewhere. The Windows read sleeps between its samples, so it reads only where a CPU row exists: with none the brake judges no
    CPU and the wait costs nothing. read_run_queue_per_cpu is looked up at call time."""
    if not _is_windows(platform):
        return read_load_per_cpu

    def read():
        if _cpu_row(CPU_LIMIT_BASE, platform) is None:
            return None
        return read_run_queue_per_cpu(WIN_RUNQ_SAMPLES, WIN_RUNQ_GAP_S, platform=platform)
    return read


def _cpu_text(per_cpu, platform, span="5-minute"):
    """What a CPU reading says in a waiting line: the run queue per CPU on Windows, the load per CPU of `span` elsewhere."""
    if _is_windows(platform):
        return "%.2f runnable threads per CPU, mean of %d reads %.1f s apart" % (per_cpu, WIN_RUNQ_SAMPLES, WIN_RUNQ_GAP_S)
    return "%s load %.2f per CPU" % (span, per_cpu)


def _cpu_row(base, platform):
    """The value of the CPU row `base` for `platform`, or None when the platform has no such row."""
    return limits.platform_limit(base, cpu_platform(platform))


# THE BRAKE MODE (owner rulings own-1089-modes-third-less-quarter-more and own-1091-battery-by-hand, 16:08 CST Dec 10 2026; decision
# machine-load-brake, the modes). The owner switches it by hand (override.grant_mode): the file <config dir>/state/brake-mode.json,
# {"mode", "until"}. Light multiplies the CPU Busy and Full limits by the light factor row (2/3, "a third less"), turbo by the turbo
# factor row (1.25, "a quarter more"). Memory and disk never change. A missing, unreadable or corrupt file, a mode that is none of
# BRAKE_MODES, an `until` that is unreadable or not after now, and a cloud session all read normal. A mode with no factor row for
# the platform judges by the normal limit, never as no brake. No timer: `until` is compared when the file is read.
MODE_NORMAL = "normal"
MODE_FACTOR_BASES = {"light": "load-per-cpu-light-factor", "turbo": "load-per-cpu-turbo-factor"}   # row id less its -<platform>


def brake_mode(now=None):
    """The brake mode now in force: one of BRAKE_MODES, MODE_NORMAL when the file says so or cannot be trusted. One open of the mode
    file per call, and none in a cloud session. `now` is the clock a test passes (override.now, the prompt hook's clock, when none)."""
    if is_cloud():
        return MODE_NORMAL
    try:
        with open(brake_mode_path(), encoding="utf-8") as handle:
            state = json.load(handle)
        mode = state["mode"]
        if mode not in BRAKE_MODES:
            return MODE_NORMAL
        until = state.get("until")
        if until is not None:
            import override
            when = override._parse_when(until)
            if when is None or when <= (now or override.now()):
                return MODE_NORMAL
        return mode
    except Exception:
        return MODE_NORMAL


def mode_note(mode):
    """The words that name a non-normal mode inside a wait or refusal line, ", mode light", else "". Every line that shows a CPU
    limit says the mode that moved it."""
    return "" if mode in (None, MODE_NORMAL) else ", mode %s" % mode


def _mode_limit(base, platform, mode):
    """The platform's `base` CPU limit times the factor of `mode`, or None when the platform has no `base` row (_cpu_row). A normal mode, and a mode with no factor row, give the base limit itself."""
    where = cpu_platform(platform)
    normal = _cpu_row(base, where)
    if normal is None:
        return None
    mode = brake_mode() if mode is None else mode
    factor_base = MODE_FACTOR_BASES.get(mode)
    factor = limits.platform_limit(factor_base, where) if factor_base else None
    return normal if factor is None else normal * factor


def cpu_limit(platform=None, mode=None):
    """The reading at which the CPU is over, for `platform` (this session's cpu_platform when none is given) and `mode` (the brake
    mode in force when none is given: brake_mode): a load per CPU (the run queue per CPU on win32). None when that platform has no
    row."""
    return _mode_limit(CPU_LIMIT_BASE, platform, mode)


def cpu_full_limit(platform=None, mode=None):
    """The reading at which a running agent's shell and file writes stop, for `platform` (this machine's when none is
    given) and `mode` (as cpu_limit): the same unit as cpu_limit. None when that platform has no Full row."""
    return _mode_limit(CPU_FULL_LIMIT_BASE, platform, mode)


# The shipped points of the two memory rows, the fallback when hooks/limits.json cannot be read (a broken limits file must not turn
# the brake off). Rows `memory-busy` and `memory-full` of hooks/limits.json hold the owner's values, so keep these equal to them.
MEMORY_FALLBACK_POINTS = {MEMORY_BUSY_ROW: 80.0, MEMORY_FULL_ROW: 90.0}


def memory_point(row_id, fallback=None):
    """The memory percent a row of hooks/limits.json holds (MEMORY_BUSY_ROW, MEMORY_FULL_ROW, MEMORY_COMPRESSED_ROW). When the file
    or the row cannot be read, the shipped point of that row (MEMORY_FALLBACK_POINTS, else `fallback`): an unread point never
    counts as absent."""
    try:
        return float(limits.limit(row_id))
    except Exception:
        return MEMORY_FALLBACK_POINTS.get(row_id, fallback)


def compressed_hold_text(share) -> str:
    """The reading as text when compressed memory's `share` of physical memory, in percent, is at or over its line, else "".
    An unread share (None) holds nothing."""
    if share is None:
        return ""
    line = memory_point(MEMORY_COMPRESSED_ROW, MEMORY_COMPRESSED_FALLBACK)
    return "compressed memory is %.1f%% of this Mac's memory, line %g%%" % (share, line) if share >= line else ""


def compressed_hold() -> str:
    """compressed_hold_text of one read; a read that fails holds nothing."""
    try:
        return compressed_hold_text(_read_compressed_share())
    except Exception:
        return ""


def _judge(per_cpu, limit, caller, mode=MODE_NORMAL) -> dict:
    if limit is None or isinstance(per_cpu, bool) or not isinstance(per_cpu, (int, float)) or per_cpu < limit:
        return {"cpu": "ok", "action": CPU_NO_ACTION, "mode": mode}
    return {"cpu": "over", "action": CPU_ACTIONS.get(caller, CPU_DEFAULT_ACTION), "mode": mode}


def judge_cpu(per_cpu, caller, platform=None) -> dict:
    """{"cpu": "over" or "ok", "action": the caller's word, "mode": the brake mode it judged under} for a load per CPU a caller
    already holds, judged by the row of `platform` (this machine's when none is given) in the brake mode in force. "action" is
    CPU_NO_ACTION unless the CPU is over. A load that is unread (None), a platform with no row and a limits file that cannot be
    read all judge "ok". One open of the mode file."""
    mode = brake_mode()
    try:
        limit = cpu_limit(platform, mode)
    except Exception:
        limit = None
    return _judge(per_cpu, limit, caller, mode)


def push_note():
    """What a push needs in a cloud session, for a text that offers the CI run; else ""."""
    return CPU_CLOUD_PUSH_NOTE if is_cloud() else ""


def push_offer():
    """CPU_PUSH_OFFER, with push_note."""
    return CPU_PUSH_OFFER.replace("run it", "run it" + push_note())


class CpuWaitTimeout(Exception):
    """wait_for_cpu ran past its `limit_s` with the CPU still over (`cpu`), memory still holding (`memory`, the hold's text), or both.
    `per_cpu` is the last CPU reading."""

    def __init__(self, per_cpu, mode=MODE_NORMAL, platform=None, memory="", cpu=True):
        why = [memory] if memory else []
        if cpu:
            why.append("the CPU is over the load brake's limit (%s%s)" % (_cpu_text(per_cpu, platform), mode_note(mode)))
        super().__init__("%s. %s" % (" and ".join(why), push_offer()))
        self.per_cpu = per_cpu


def _say_stderr(text):
    print(text, file=sys.stderr, flush=True)


# MEMORY HOLDS HEAVY WORK (decision machine-load-brake). While a Mac reports critical pressure, or its compressed memory is at or
# over the line, a wait does not end, the compile queue takes no slot and sim-lease grants no simulator. A running agent is not
# stopped for it.
CRITICAL_TEXT = "memory pressure is critical"
MEMORY_END_TEXT = "End a server, browser or simulator you started and no longer need"


def _tell(say, text, mode, cpu, memory):
    """Say one wait line and write its guard.log row. The turbo offer is made only when the CPU holds the wait too, since a mode
    never moves memory. A memory wait's row also names the swap in use, at its start so that log_line's cut keeps it."""
    offer = push_offer() + ("" if not cpu or mode == "turbo" or is_cloud() else " " + CPU_TURBO_OFFER)
    text += ". " + offer + " " + override_offer()
    swap = None
    if memory:
        try:
            swap = _read_swap_used_gb()
        except Exception:
            swap = None
    _wait_row(text if swap is None else "swap %.1f GB used; %s" % (swap, text))
    say(text)


def _held_by(read) -> str:
    """Why memory holds by one call of `read`, else "". `read` answers True for critical pressure, or the hold's own text
    (read_memory_hold). Anything else, an unread or a failed read included, holds nothing."""
    try:
        value = read()
    except Exception:
        return ""
    if value is True:
        return CRITICAL_TEXT
    return value if isinstance(value, str) else ""


def read_memory_hold():
    """The whole memory hold, read once: True at critical pressure, else compressed_hold's text ("" when it holds nothing)."""
    try:
        if _read_memory_critical() is True:
            return True
    except Exception:
        pass
    return compressed_hold()


class MemoryHold:
    """The memory hold at the compile queue's slot line (compile_queue.acquire). `free` is a run that memory does not hold: the
    owner's grant lifted it, or it runs on a simulator its own sim-test booted (the lease judged the pressure just before, and a
    second booted phone could otherwise wait for the memory this one holds)."""

    def __init__(self, caller, read=None, free=False, say=_say_stderr, lift=None):
        self.caller, self.free, self.say = caller, free, say
        self.read = read or (lambda: read_memory_hold())
        self.lift = lift or _owner_lift
        self.start = self.said = None
        self.why = ""

    def poll(self):
        """(holding, held), from one read of memory: `holding` is True while memory holds anyone, `held` while it holds this run.
        `why` says why. A held run asks for the owner's grant, and says one line at its start and one every CPU_SAY_EVERY_S."""
        self.why = _held_by(self.read)
        if not self.why:
            return False, False
        if not self.free and self.lift():
            self.free = True
        if self.free:
            return True, False
        now = time.monotonic()
        if self.said is None:
            self.start = self.said = now
            text = "waiting: %s, %s waits for it to ease. " % (self.why, self.caller)
        elif now - self.said >= CPU_SAY_EVERY_S:
            self.said = now
            text = "still waiting: %s, %s has waited %.0f s so far. " % (self.why, self.caller, now - self.start)
        else:
            return True, True
        _tell(self.say, text + MEMORY_END_TEXT, MODE_NORMAL, False, True)
        return True, True


# THE START HOLD (owner, 16:52 CST Dec 30 2026, "a, Yes", card 1463; decision machine-load-brake). A build that has just started is
# not yet in the load average, so the next one would read a free CPU. The numbers are the windows of the kernel's own averages.
LOAD_SHOWS_ROW, LOAD_SETTLES_ROW = "load-shows-seconds", "load-settles-seconds"


class StartHold:
    """The hold on the next build's start (compile_queue.acquire, and compile_queue.nested_start for a simulator build). `last` is
    the record of the last build start: `began` (epoch seconds as text), `prog`, `pid` and `start`. While it is younger than
    LOAD_SHOWS_ROW, its process lives and it does not only wait for a simulator, the next build waits. Until it is LOAD_SETTLES_ROW old
    the larger of the 1-minute and 5-minute loads is judged by the Busy row, after that the 5-minute load. A reading, a limit or a
    `began` that cannot be read holds nothing. `alive(last)` and `waits(pid)` are the queue's own reads. While it holds, `why` says
    why, `until` ends the first wait line and `waited` ends a timeout: a hold for the build's load names the build, a hold for a
    high load names the load."""

    def __init__(self, caller, alive, waits, read=None, read_new=None, say=_say_stderr, lift=None):
        self.caller, self.alive, self.waits, self.say = caller, alive, waits, say
        self.read = read or read_load_per_cpu
        self.read_new = read_new or read_new_load_per_cpu
        self.lift = lift or _owner_lift
        self.start = self.said = None
        self.why = self.until = self.waited = ""
        self.mode, self.cpu = MODE_NORMAL, False
        self.builds = True   # False for a run that is no build: it judges the load, and waits for no build's load to show

    def stops(self, last):
        """True when `last` holds the next build now. It says nothing and asks for no grant."""
        try:
            began = float(last["began"])
            age = time.time() - began
            shows, settles = float(limits.limit(LOAD_SHOWS_ROW)), float(limits.limit(LOAD_SETTLES_ROW))
            per_cpu, span = self.read(), "5-minute"
            new = self.read_new() if age < settles else None
            if age < 0 or per_cpu is None or (age < settles and new is None):
                return False
            build = "the build %s (pid %s)" % (last.get("prog") or "-", last.get("pid"))
            if self.builds and age < shows and self.alive(last) and not self.waits(last.get("pid")):
                self.why = "%s started %.0f s ago and its load does not show yet" % (build, age)
                self.until, self.waited = "it", build + " to show its load"
                self.mode, self.cpu = MODE_NORMAL, False
                return True
            if new is not None and new > per_cpu:
                per_cpu, span = new, "1-minute"
            verdict = judge_cpu(per_cpu, self.caller, "darwin")
            if verdict["action"] != "wait":
                return False
            self.mode, self.cpu = verdict["mode"], True
            self.why = "the CPU is over the load brake's limit (%s%s)" % (
                _cpu_text(per_cpu, "darwin", span), mode_note(self.mode))
            if age < settles:  # the build is still too young for the 5-minute load to show it, so it is named
                self.why += " %.0f s after %s started" % (age, build)
            self.until = self.waited = "the load to fall"
            return True
        except Exception:  # the brake's rule: a reading that fails holds nothing
            return False

    def tell(self):
        """One line at the hold's start and one every CPU_SAY_EVERY_S, each with its guard.log row (_tell)."""
        now = time.monotonic()
        if self.said is None:
            self.start = self.said = now
            text = "waiting: %s, %s waits for %s" % (self.why, self.caller, self.until)
        elif now - self.said >= CPU_SAY_EVERY_S:
            self.said = now
            text = "still waiting: %s, %s has waited %.0f s so far" % (self.why, self.caller, now - self.start)
        else:
            return
        _tell(self.say, text, self.mode, self.cpu, False)


def _owner_lift():
    """True when the owner's grant lifts this wait: a once or timed grant scoped to the load brake (`override load-brake`), spent
    here, or one that this process's parent spent (override._take_override). A blanket grant lifts nothing and stays unspent. The
    session is the one the owner's grant is written for (lease.holder_id). Any error means no lift, and the wait goes on."""
    try:
        import lease
        import override
        session = lease.holder_id(os.environ)
        if not session:
            return False
        return override._take_override(session, None, override.now(), rule=LOAD_BRAKE_RULE, scoped_only=True,
                                       parent=os.getppid()) == override.LIFTED
    except Exception:
        return False


def _wait_row(text):
    """The wait's guard.log row, decision `wait`, rule load-brake: override._recent_refusal reads it, so the owner's
    `override load-brake` binds to this wait. A session with no id writes none, and a write that fails loses the row only."""
    try:
        import lease
        import guard_core
        session = lease.holder_id(os.environ)
        if session:
            guard_core.set_log_session(session)
            guard_core.record(WAIT_TOOL, WAIT_DECISION, LOAD_BRAKE_RULE, text)
    except Exception:
        pass


def wait_for_cpu(caller, say=_say_stderr, sleep=time.sleep, read=None, platform=None, poll=CPU_POLL_S, limit_s=None, lift=None,
                 read_critical=None, judge=None):
    """The one wait for the CPU and for memory (owner, 19:01 CST Dec 6 2026, picked "Lint and ready checks wait on CPU";
    the lane lint, the ready checks and the compile queue all call it). -> True when the owner's grant lifted it, else False.
    Returns at once when the caller's word for the CPU is not "wait" (judge_cpu: under the limit, an unread load, a platform with
    no row, a read that fails) and memory holds nothing (read_memory_hold; an unread value holds nothing). Otherwise says one line, reads both
    again every `poll` seconds, says one more line every CPU_SAY_EVERY_S, and returns when neither holds. Each line it says also
    lands in guard.log as a `wait` row (_tell) and ends with the owner's override line. After each reading that holds it asks
    `lift` (the owner's `override load-brake`, _owner_lift when none is passed), and returns when it says yes. It has no time cap
    unless the caller passes `limit_s`; counted from the call, past it, raises CpuWaitTimeout with the last reading, no later
    than `limit_s` plus one poll (a read that would end past that is not started). `say`, `sleep`, `read`, `platform`, `lift` and
    `read_critical` are the stand-ins a test or the compile queue's env stand-ins pass; `read` left out reads the machine's CPU
    (_cpu_reader: the 5-minute load per CPU, or on Windows the run queue per CPU). `read_critical` stands in for the whole memory
    hold; left out, the wait reads read_memory_hold. `judge` is the verdict on one reading, judge_cpu (the Busy limit) when left out: a caller that waits on
    another limit passes its own (wait_out_full_cpu). The wait takes no lock and writes only its guard.log rows."""
    start = time.monotonic()  # the limit counts from the call, so a first read's window counts against it
    # What one read costs in seconds: the Windows reader's sleeps between its samples, else nothing.
    read_s = (WIN_RUNQ_SAMPLES - 1) * WIN_RUNQ_GAP_S if read is None and _is_windows(platform) else 0.0
    read = read or _cpu_reader(platform)
    read_critical = read_critical or (lambda: read_memory_hold())
    lift = lift or _owner_lift
    judge = judge or (lambda per_cpu: judge_cpu(per_cpu, caller, platform))
    # The latest poll: the mode it judged under (each poll reads the mode file once, in judge_cpu) and what holds the wait.
    seen = {"mode": MODE_NORMAL, "per_cpu": None, "cpu": False, "memory": ""}

    def over():
        try:  # the brake's rule: a reading that fails counts as normal
            per_cpu = read()
            verdict = judge(per_cpu)
            seen.update(mode=verdict["mode"], per_cpu=per_cpu, cpu=verdict["action"] == "wait")
        except Exception:
            seen["cpu"] = False
        seen["memory"] = _held_by(read_critical)
        return seen["cpu"] or bool(seen["memory"])

    def tell(head, waited=""):
        cpu = ("the CPU is over the load brake's limit (%s%s)" % (_cpu_text(seen["per_cpu"], platform), mode_note(seen["mode"]))
               if seen["cpu"] else "")
        if seen["memory"]:
            why = seen["memory"] + (" and " + cpu if cpu else "")
            rest = waited or "%s waits for %s to ease" % (caller, "both" if cpu else "it")
            text = "%s: %s, %s. %s" % (head, why, rest, MEMORY_END_TEXT)
        else:
            text = "%s: %s, %s" % (head, cpu, waited or "%s waits for it to fall" % caller)
        _tell(say, text, seen["mode"], seen["cpu"], seen["memory"])

    def late():
        return CpuWaitTimeout(seen["per_cpu"], seen["mode"], platform, memory=seen["memory"], cpu=seen["cpu"])

    if not over():
        return False
    if lift():
        return True
    last_said = time.monotonic()
    tell("waiting")
    while True:
        now = time.monotonic()
        if limit_s is not None and now - start >= limit_s:
            raise late()
        sleep(poll if limit_s is None else max(0.0, min(poll, start + limit_s - now)))
        if limit_s is not None and time.monotonic() + read_s > start + limit_s + poll:
            raise late()  # a read that would end past the limit and one poll is not started
        if not over():
            return False
        if lift():
            return True
        now = time.monotonic()
        if now - last_said >= CPU_SAY_EVERY_S:
            last_said = now
            tell("still waiting", "%s has waited %.0f s so far" % (caller, now - start))


def busy_reading(caller) -> str:
    """Why this caller's work goes to GitHub, else "": memory holds (read_memory_hold, as the ready rows read it), or the table says
    `ci` for `caller` at this load. One memory read, one load read and one mode-file open. An unread value holds nothing."""
    memory = _held_by(read_memory_hold)
    if memory:
        return memory
    per_cpu = _cpu_reader(None)()  # the wait's own read: the load average, or on Windows the run queue
    judged = judge_cpu(per_cpu, caller)
    if judged["action"] != "ci":
        return ""
    return "the CPU is over the load brake's limit (%s%s)" % (_cpu_text(per_cpu, None), mode_note(judged["mode"]))


def override_offer():
    """The line that tells the owner how to lift a wait: override.offer for the load brake, the one home of that line."""
    import override
    return override.offer(LOAD_BRAKE_RULE)


def judge_reading(reading, caller) -> dict:
    """judge_cpu for a read_load() reading. The reading carries the limit it was read under (`cpu_limit`), so the judge
    needs no platform of its own, and the brake mode it was read under (`brake_mode`), so the judge opens no file. A reading with
    no CPU keys judges "ok"."""
    if not isinstance(reading, dict):
        return _judge(None, None, caller)
    return _judge(reading.get("load_per_cpu"), _load_value(reading, "cpu_limit"), caller, reading.get("brake_mode") or MODE_NORMAL)


def load_verdict(caller) -> dict:
    """The one reading judged for a caller: {"cpu", "action"} (judge_reading). Reads the load once, as read_load does."""
    return judge_reading(read_load(), caller)


def _read_memory():
    """Percent of physical memory in use, from the OS's own counter (/proc/meminfo on Linux), or None on another platform."""
    import ctypes
    if sys.platform == "win32":
        from ctypes import wintypes

        class MemoryStatus(ctypes.Structure):
            _fields_ = [("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

        status = MemoryStatus()
        status.dwLength = ctypes.sizeof(status)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return None
        return 100.0 * (status.ullTotalPhys - status.ullAvailPhys) / status.ullTotalPhys
    if sys.platform.startswith("linux") or is_cloud():
        # A cloud host is Linux (decision machine-load-brake), so a cloud start reads meminfo on any reported platform.
        # MemAvailable is the kernel's own estimate of what a new process can use, caches included.
        fields = {}
        with open("/proc/meminfo", encoding="ascii", errors="replace") as handle:
            for line in handle:
                name, _, rest = line.partition(":")
                if name in ("MemTotal", "MemAvailable"):
                    fields[name] = int(rest.split()[0])
        total, available = fields.get("MemTotal"), fields.get("MemAvailable")
        if not total or available is None:
            return None
        return 100.0 * (total - available) / total
    if sys.platform == "darwin":
        # kern.memorystatus_level is the free share that `memory_pressure` prints.
        level, size = ctypes.c_int(0), ctypes.c_size_t(ctypes.sizeof(ctypes.c_int))
        if ctypes.CDLL(None).sysctlbyname(b"kern.memorystatus_level", ctypes.byref(level),
                                          ctypes.byref(size), None, 0) != 0:
            return None
        return 100.0 - level.value
    return None


# macOS's own pressure level (kern.memorystatus_vm_pressure_level): 1 normal, 2 warning, 4 critical. Only critical is Full; warning
# is not judged (decision machine-load-brake).
MACOS_PRESSURE_CRITICAL = 4


def _read_memory_critical():
    """True when memory is critical, False at a lower level, None where it is not read or cannot be. A Mac reports it itself. On
    Windows, which has no such flag, it is the memory share strictly over the Full row (memory_point(MEMORY_FULL_ROW), as load_full
    judges it). No commit charge: the page file grows by itself, so a share of the commit limit flaps."""
    if is_cloud():
        return None
    if sys.platform == "win32":
        try:
            share = _read_memory()
        except Exception:
            return None
        return None if share is None else share > memory_point(MEMORY_FULL_ROW)
    if sys.platform != "darwin":
        return None
    import ctypes
    level, size = ctypes.c_int(0), ctypes.c_size_t(ctypes.sizeof(ctypes.c_int))
    if ctypes.CDLL(None).sysctlbyname(b"kern.memorystatus_vm_pressure_level", ctypes.byref(level),
                                      ctypes.byref(size), None, 0) != 0:
        return None
    return level.value >= MACOS_PRESSURE_CRITICAL


# host_statistics64's flavor HOST_VM_INFO64, the length of its vm_statistics64 in 32-bit words, and the word of
# compressor_page_count (byte 128).
HOST_VM_INFO64, HOST_VM_INFO64_COUNT, COMPRESSOR_PAGE_WORD = 4, 38, 32


def _read_compressed_share():
    """The share of physical memory, in percent, that a Mac's memory compressor holds: its pages over hw.memsize, in-process. None
    off a Mac, in a cloud session or when unread. vm.compressor_bytes_used is the uncompressed size, so it is not read."""
    if sys.platform != "darwin" or is_cloud():
        return None
    try:
        import ctypes
        libc = ctypes.CDLL(None)
        host = libc.mach_host_self()
        words = (ctypes.c_uint32 * HOST_VM_INFO64_COUNT)()
        count = ctypes.c_uint32(HOST_VM_INFO64_COUNT)
        page = ctypes.c_size_t(0)
        total, size = ctypes.c_uint64(0), ctypes.c_size_t(ctypes.sizeof(ctypes.c_uint64))
        if (libc.host_statistics64(host, HOST_VM_INFO64, ctypes.byref(words), ctypes.byref(count)) != 0
                or libc.host_page_size(host, ctypes.byref(page)) != 0
                or libc.sysctlbyname(b"hw.memsize", ctypes.byref(total), ctypes.byref(size), None, 0) != 0
                or not total.value):
            return None
        return 100.0 * words[COMPRESSOR_PAGE_WORD] * page.value / total.value
    except Exception:
        return None


def _read_swap_used_gb():
    """GB of swap a Mac has in use (vm.swapusage, one in-process read), None off a Mac or when unread. It judges nothing."""
    if sys.platform != "darwin" or is_cloud():
        return None
    import ctypes

    class SwapUsage(ctypes.Structure):
        _fields_ = [("total", ctypes.c_uint64), ("avail", ctypes.c_uint64), ("used", ctypes.c_uint64),
                    ("pagesize", ctypes.c_uint32), ("encrypted", ctypes.c_int)]

    usage, size = SwapUsage(), ctypes.c_size_t(ctypes.sizeof(SwapUsage))
    if ctypes.CDLL(None).sysctlbyname(b"vm.swapusage", ctypes.byref(usage), ctypes.byref(size), None, 0) != 0:
        return None
    return usage.used / GIB


def _read_disk(path=None):
    """(GB free, GB total) of the drive that holds `path`, the home folder when none is given, 2**30 bytes to the GB.
    The lane lint calls it bare and so reads the home drive in every session."""
    import shutil
    usage = shutil.disk_usage(path or os.path.expanduser("~"))
    return usage.free / GIB, usage.total / GIB


# THE DISK READ (owner, 22:58 CST Dec 6 2026, "oh it shudda been the same that's the whole point of living them in one ocnce[t"). The one home of
# the drives a call writes to and of the full floor. A drive is read by `read_drive`, the floor is `load_full` (min(15% of the drive, 5 GB)), and
# `disk_floor` is the whole read: the drives, the floor, one safe sweep before it says full. The guard's start calls and its agent
# brake read the home drive through `read_load`; the lane lint, the ready checks, cheap-lints (all through merge.refuse_full_disk) and the
# compile queue read through `disk_floor`, and so does the running-job stop (hooks/_nowindow.py DiskWatch). No caller holds a second copy of the floor or of the drive list.
DISK_DRIVES = ("home", "temp")   # the home folder's drive, and the temp folder's drive (where the lint tree and logs land)
DiskFloor = collections.namedtuple("DiskFloor", "full unknown freed swept reads", defaults=((),))


def read_drive(name="home", start=False):
    """(GB free, GB total) of one of DISK_DRIVES. `start`: the guard's own read at an Agent, Task, Workflow or lint start, which reads
    "/" in a cloud session; every other read, a cloud one too, reads the home folder's drive."""
    if name not in DISK_DRIVES:
        raise ValueError("no drive named %r (DISK_DRIVES)" % (name,))
    return _read_disk(tempfile.gettempdir() if name == "temp" else ("/" if start and is_cloud() else None))


def disk_floor(drives=DISK_DRIVES, sweep=None) -> DiskFloor:
    """The one read of the disk floor. -> DiskFloor(full, unknown, freed, swept, reads): `full` the drives under the floor as text (a drive both
    folders sit on is named once; [] when none is), `unknown` true when a drive could not be read (the others are still judged, and an
    unread drive counts as normal), `freed` the GiB the sweep freed on a drive that read full before it, and `swept` None when no sweep ran,
    else whether `sweep()` ran (a falsy return is a sweep that did not run or refused). A full drive runs `sweep` once, when one is passed,
    reads the drives again, and names only the drives still under the floor. `reads` is (name, free, total, under the floor) for each drive
    of the last read that could be read. Memory and the CPU are never read here."""
    def read_all():
        """-> (the full drives as text, a drive was unread, each drive's free GiB or None, the positions of the full drives in that list,
        the `reads` of DiskFloor)."""
        full, unknown, frees, full_at, reads = [], False, [], [], []
        for at, name in enumerate(drives):
            try:
                free, total = read_drive(name)
            except Exception:
                unknown = True
                frees.append(None)
                continue
            frees.append(free)
            named = load_full({"disk_free_gb": free, "disk_total_gb": total}, disk_only=True)
            reads.append((name, free, total, bool(named)))
            if named:
                full_at.append(at)
            full += [t for t in named if t not in full]
        return full, unknown, frees, full_at, tuple(reads)
    full, unknown, before, full_at, reads = read_all()
    freed, swept = 0.0, None
    if full and sweep is not None:
        swept = bool(sweep())
        full, unknown, after, _, reads = read_all()
        # Only a drive that read full before the sweep counts: the other drive's free space moves with other work, not with this sweep.
        freed = max([after[i] - before[i] for i in full_at if after[i] is not None and before[i] is not None] + [0.0])
    return DiskFloor(full, unknown, freed, swept, reads)


def read_load() -> dict:
    """The readings: memory_pct (percent in use, clamped to 0-100), memory_critical (_read_memory_critical), compressed_pct
    (_read_compressed_share), disk_free_gb
    and disk_total_gb (GB, not clamped), load_per_cpu (the 5-minute load average per CPU, not clamped), cpu_limit (the
    Busy limit it is judged by), cpu_full_limit (the Full limit) and brake_mode (the mode both limits were set under, one
    open of the mode file). No child process. A reading that fails or cannot be read is None, and one failure hides no other. The
    load is read only on a platform that has a CPU row, so the reading itself says whether a CPU is judged."""
    out = {"brake_mode": MODE_NORMAL}
    try:
        out["brake_mode"] = brake_mode()
        out["cpu_limit"] = cpu_limit(mode=out["brake_mode"])
        out["cpu_full_limit"] = cpu_full_limit(mode=out["brake_mode"])
        out["load_per_cpu"] = read_load_per_cpu() if out["cpu_limit"] is not None else None
    except Exception:
        out["cpu_limit"] = out["cpu_full_limit"] = out["load_per_cpu"] = None
    for key, read in (("memory_pct", _read_memory),):
        try:
            value = read()
            out[key] = None if value is None else min(100.0, max(0.0, float(value)))
        except Exception:
            out[key] = None
    try:
        out["memory_critical"] = _read_memory_critical()
    except Exception:
        out["memory_critical"] = None
    try:
        out["compressed_pct"] = _read_compressed_share()
    except Exception:
        out["compressed_pct"] = None
    try:
        # A cloud start reads "/": df "available" (f_bavail, the free that shutil reports) is what it can use.
        out["disk_free_gb"], out["disk_total_gb"] = read_drive("home", start=True)
    except Exception:
        out["disk_free_gb"] = out["disk_total_gb"] = None
    return out


def _load_value(reading: dict, key: str):
    """A reading as a float, or None when it is unread or not a number."""
    v = reading.get(key)
    return None if isinstance(v, bool) or not isinstance(v, (int, float)) else float(v)


def lint_start_hit_of(tool: str, tool_input) -> str:
    """The matched text when this call starts a lint in the background (`merge --lane-lint`, `bin/ci-job --lint`), else "".
    A lint start is judged on the machine's load like an Agent start. A call with run_in_background, a lint ended by `&`,
    and a lint in `bash -c` or `( ... )` all count. A foreground lint with no `&` is no start.
    Never raises: a call it cannot read is no lint start."""
    if tool not in SHELL_TOOLS or not isinstance(tool_input, dict):
        return ""
    try:
        return lint_start_hit(strip_heredoc_bodies(tool_input.get("command") or ""), bool(tool_input.get("run_in_background")))
    except Exception:
        return ""


def lint_load_hit() -> tuple:
    """(rule reason, matched) when the machine is full at a background lint start, else ("", ""). One read of the load.
    Memory counts in a cloud session too: a lint is the heaviest call a session makes. Critical pressure does not refuse it:
    the lint waits inside (wait_for_cpu). A failed or unread reading counts as normal."""
    try:
        full = load_full(read_load(), critical=False)
    except Exception:
        return "", ""
    if not full:
        return "", ""
    text = ", ".join(full)
    if any(t.startswith("disk") for t in full):
        return LOAD_LINT_DISK_REASON % text, text
    return LOAD_LINT_REASON % text, text


def load_hit(tool: str, tool_input) -> tuple:
    """(rule reason, matched) when the machine's load refuses this start call, else ("", ""). The one
    read of the call: a failed read or an unread value counts as normal. A cloud session is braked at a full disk
    or at memory over its Full point; of the busy readings only the CPU refuses its start."""
    if lint_start_hit_of(tool, tool_input):
        return lint_load_hit()
    if tool not in START_TOOLS:
        return "", ""
    cloud = is_cloud()
    if cloud and tool == SESSION_TOOL:   # a cloud brake covers Agent, Task and Workflow starts only
        return "", ""
    try:
        reading = read_load()
    except Exception:
        return "", ""
    if not isinstance(reading, dict):
        return "", ""
    memory = _load_value(reading, "memory_pct")
    disk, disk_total = _load_value(reading, "disk_free_gb"), _load_value(reading, "disk_total_gb")
    disk_text = None if disk is None or disk_total is None else "disk %.1f GB free of %.0f GB" % (disk, disk_total)

    def disk_under(share, gb):
        return disk_text is not None and disk < min(disk_total * share / 100.0, gb)

    full = load_full(reading)
    # The owed audit's own Audit: spawn is not refused at the Full memory point (decision machine-load-brake, Full): it is
    # the one call that clears the audit. Only Full memory is lifted: a full disk still refuses it (the disk cleanup frees
    # that first), and the busy test below still judges both readings, so a background spawn or a busy disk refuses as on
    # main. AUDIT_SPAWN_PASSED is set only for that spawn, while the audit is owed.
    if full and AUDIT_SPAWN_PASSED and not any(t.startswith("disk") for t in full):
        full = []
    if full:
        disk_tripped = any(t.startswith("disk") for t in full)
        return (LOAD_FULL_CLOUD_REASON if cloud and disk_tripped else LOAD_FULL_REASON) % ", ".join(full), ", ".join(full)
    # An Agent or Task call that leaves run_in_background out or sets it false passes busy. Any other present value
    # is a background request. A session start has no such field, and no ruling covers it at busy.
    if tool == SESSION_TOOL or (tool in SPAWN_TOOLS and (
            "run_in_background" not in tool_input or tool_input["run_in_background"] is False)):
        return "", ""
    per_cpu, cpu_limit_now = _load_value(reading, "load_per_cpu"), _load_value(reading, "cpu_limit")
    cpu_over = judge_reading(reading, "agent")["cpu"] == "over"
    busy_point = None if cloud else memory_point(MEMORY_BUSY_ROW)
    busy = [t for t in (memory is not None and busy_point is not None and memory > busy_point and "memory %.1f%% in use" % memory,
                        compressed_hold_text(_load_value(reading, "compressed_pct")),
                        cpu_over and "CPU load %.1f per CPU over 5 minutes, limit %.1f%s"
                        % (per_cpu, cpu_limit_now, mode_note(reading.get("brake_mode"))),
                        not cloud and disk_under(LOAD_BUSY_DISK_SHARE, LOAD_BUSY_DISK_GB) and disk_text) if t]
    if busy:
        # The remedy matches the reading: load drops by waiting, disk space comes back only when it is freed.
        waits = [t for t in busy if not t.startswith("disk")]
        remedy = " and ".join((["wait until the load drops"] if waits else [])
                              + (["free disk space"] if len(waits) < len(busy) else []))
        text = (LOAD_BUSY_NO_FOREGROUND + remedy.capitalize() if tool == "Workflow"
                else remedy.capitalize() + LOAD_BUSY_AGENT_FORM)
        return LOAD_BUSY_REASON % (", ".join(busy), text + "."), ", ".join(busy)
    return "", ""


# A RUNNING AGENT (decision machine-load-brake, "Running agents"). An agent's own call that can fill a disk (a shell or
# a file write) reads the load once, inside this hook that already runs for the call. Full refuses it, so an agent
# stops even while its orchestrator waits on the owner. Critical memory pressure alone stops no running agent. Busy lets it run. An orchestrator the owner opened from
# nothing or forked himself, or one with a hat of lease.BRAKE_HATS, is never braked by the full disk, so it can free it; started_session_hit judges the other sessions.
RUNNING_AGENT_TOOLS = SHELL_TOOLS + WRITE_TOOLS
LOAD_LANE_FULL_REASON = ("the machine is full (%s). Stop this agent now. If you changed files, first keep your work: one Bash call of only "
                           "`git add <paths> && git commit -m '<message>'` passes (in another folder, `git -C <dir>` on each). Then end your turn and report the reading "
                           "and the commit to your orchestrator, which frees space or waits for the load to drop. " + LOAD_LANE_CITE)


def _runs_a_substitution(text: str) -> bool:
    """True when `text` holds a backtick or `$(` that bash runs, a `$'` string, a comment, or a quote left open. A quote in a comment
    would hide what follows it from this reader. The first two run inside double quotes, and neither runs inside single quotes or after a backslash. A `$'` string can hold an escaped quote, which this
    reader and shlex would take for its end, so it is never read."""
    quote, at = "", 0
    while at < len(text):
        char = text[at]
        if quote == "'":
            quote = "" if char == "'" else quote
        elif char == "\\":
            at += 1
        elif char == "`" or text.startswith("$(", at) or (not quote and text.startswith("$'", at)):
            return True
        elif char == "#" and not quote and (not at or text[at - 1] in " \t\n;&|()"):
            return True
        elif char == quote:
            quote = ""
        elif not quote and char in "'\"":
            quote = char
        at += 1
    return bool(quote)


# A commit message as a heredoc: `<<'EOF'` or `<<EOF` at the end of a line, alone (read from stdin) or as `"$(cat <<'EOF'`.
MESSAGE_HEREDOC = re.compile(r"""(?P<cat>(?<=[\s=])"\$\(cat )?(?<=\s)<<[ \t]*(?P<quote>['"]?)(?P<word>\w+)(?P=quote)[ \t]*\n""")


def _without_message_heredocs(command: str) -> str:
    """`command` with each heredoc of the two forms above taken out, so that what is left is the commands bash runs. A heredoc whose text
    bash could run, or whose place or end is in doubt, stays in, and the caller refuses it: one inside a quote or a comment, one with
    no quote on its word whose text holds `$`, a backtick or a backslash, and one in `$(cat` whose text holds a `)` and also a `$`, a
    backtick or a double quote: macOS bash 3.2 ends the `$(` at that `)` and runs what follows it."""
    while True:
        head = MESSAGE_HEREDOC.search(command)
        if not head:
            return command
        before, rest = command[:head.start()], command[head.end():]
        end = re.search(r"(?m)^%s$" % head["word"], rest)
        if not end or _runs_a_substitution(before):
            return command
        text, after = rest[:end.start()], rest[end.end():]
        if not head["quote"] and re.search(r"[$`\\]", text) or head["cat"] and ")" in text and re.search(r"[$`\"]", text):
            return command
        if head["cat"]:
            close = re.match(r'\s*\)"', after)
            if not close:
                return command
            command = before + "'message'" + after[close.end():]
        else:
            command = before + after


def last_commit_call(tool: str, tool_input) -> bool:
    """True for a Bash call made only of `git add` and `git commit`, each with no option before the verb but `-C <dir>`. The message may
    be a heredoc (_without_message_heredocs). A pipe, any other redirect, a lone `&`, a substitution, a variable before git or a call that cannot be read is not one. It fails closed."""
    command = tool_input.get("command") if isinstance(tool_input, dict) else None
    if tool != "Bash" or not isinstance(command, str):   # bash-only: read with bash's shlex; fails closed
        return False
    command = _without_message_heredocs(command)
    if _runs_a_substitution(command):
        return False
    ends = []
    segments = [s for s in split_segments(command, ends) if s.strip()]
    if not segments or "|" in ends:
        return False
    for segment in segments:
        lexer = shlex.shlex(segment, posix=True, punctuation_chars=True)
        lexer.whitespace_split, lexer.commenters = True, ""
        try:
            words = list(lexer)
        except ValueError:
            return False
        if any(word and not word.strip("();<>|&") for word in words):   # an operator split_segments does not cut on
            return False
        at = 1
        while words[at:at + 1] == ["-C"]:
            at += 2
        if words[:1] != ["git"] or words[at:at + 1] not in (["add"], ["commit"]):
            return False
    return True


# THE PAUSE AT CPU FULL (owner, 14:42 CST Dec 26 2026, "Yes, build it"; decision machine-load-brake, "Pause in place"). A shell or
# file write that the CPU alone would stop waits inside this hook, then goes on to the later rules when the CPU is under Full. The
# app cuts a hook at the command-hook-timeout row and then lets the call through unjudged, so the wait ends well before that.
CPU_HOLD_ROW = "cpu-full-hold-seconds"
CPU_HOLD_POLL_S = (10.0, 20.0)   # time-pinned-ok: only how soon a held call sees the load fall; a random gap, so held calls do not all go at once
LOAD_HELD_REASON = (
    "the machine is still full (%s) after a wait of %d minutes. Send the same call again to go on waiting: it runs when the load drops. "
    "If your work can stop here, keep it instead: one Bash call of only `git add <paths> && git commit -m '<message>'` passes "
    "(in another folder, `git -C <dir>` on each). %s (decision machine-load-brake, a full CPU pauses a call in place)")
# How a caller whose work can stop ends its turn after a wait that ran out: an agent, and a session that another session started.
LOAD_HELD_AGENT_END = "Then end your turn and report the reading."
LOAD_STARTED_END = ("Write your own handoff too: that passes. Then set one one-time check-in to go on, tell the session that started you the "
                    "reading, and end your turn.")


def cpu_hold_seconds() -> float:
    """How long one call waits at CPU Full. 0, or a row that cannot be read, holds nothing, and the call is refused at once."""
    try:
        return max(0.0, float(limits.limit(CPU_HOLD_ROW)))
    except Exception:
        return 0.0


CPU_FELL, CPU_LIFTED, CPU_STAYED = "fell", "lifted", "stayed"   # how a wait at CPU Full ended


def wait_out_full_cpu() -> str:
    """Wait while the CPU is at Full (wait_for_cpu). CPU_FELL when the load fell or could not be read, CPU_LIFTED when the owner's
    override ended the wait (the grant is spent), CPU_STAYED when the time ran out. Each poll is one read_load."""
    latest = {}

    def read():
        latest.clear()
        latest.update(read_load())
        return _load_value(latest, "load_per_cpu")

    def judge(per_cpu):
        return _judge(per_cpu, _load_value(latest, "cpu_full_limit"), "full-cpu", latest.get("brake_mode") or MODE_NORMAL)
    try:
        lifted = wait_for_cpu("this call", say=lambda text: None, sleep=time.sleep, read=read, poll=random.uniform(*CPU_HOLD_POLL_S),
                              limit_s=cpu_hold_seconds(), read_critical=lambda: False, judge=judge)
    except CpuWaitTimeout:
        return CPU_STAYED
    return CPU_LIFTED if lifted else CPU_FELL


def full_machine_hit(payload, tool: str, reading, stop_reason: str, held_end: str) -> tuple:
    """(rule reason, matched) for a shell or file write that `reading` stops, else ("", ""). At CPU Full alone the call waits first,
    and the machine is read again after the wait: it goes on when nothing is Full. Memory and disk never wait, because a wait frees
    neither. A command that a later rule of the brake refuses at any such load (a heavy one, or a build or test outside the compile
    queue) gets that refusal at once: its wait would end in it. `held_end` is what the caller does when the wait ran out."""
    other, cpu = load_full(reading, critical=False), cpu_full(reading)
    if cpu and not other and cpu_hold_seconds():
        given = payload.get("tool_input")
        reason, matched = queue_required_hit(tool, given, payload.get("cwd"))
        if not reason:
            reason, matched = cpu_shell_hit(tool, given, payload.get("agent_id"))
        if reason:
            return reason, matched
        ended = wait_out_full_cpu()
        if ended == CPU_LIFTED:   # the grant is spent, so no second rule of the brake may ask for it
            return "", ""
        try:
            reading = read_load()
        except Exception:
            reading = None
        other, cpu = load_full(reading, critical=False), cpu_full(reading)
        if not other and (ended == CPU_FELL or not cpu):
            return "", ""
        if not other:
            return LOAD_HELD_REASON % (", ".join(cpu), round(cpu_hold_seconds() / 60), held_end), ", ".join(cpu)
    full = other + cpu
    return (stop_reason % ", ".join(full), ", ".join(full)) if full else ("", "")


def running_agent_hit(payload, tool: str) -> tuple:
    """(rule reason, matched) when an agent's disk-filling call meets a full machine, else ("", ""). One read
    per such call, and one per poll of a wait at CPU Full (full_machine_hit); none for a session's own call, which started_session_hit judges, and none for a
    start call, which load_hit reads. The agent's last commit passes (last_commit_call)."""
    agent_id = payload.get("agent_id") if isinstance(payload, dict) else None
    if is_cloud() or tool not in RUNNING_AGENT_TOOLS or not isinstance(agent_id, str) or not AGENT_ID.match(agent_id):
        return "", ""
    try:
        reading = read_load()
    except Exception:
        return "", ""
    if not load_full(reading, critical=False) + cpu_full(reading):
        return "", ""
    if last_commit_call(tool, payload.get("tool_input")):
        return "", ""
    return full_machine_hit(payload, tool, reading, LOAD_LANE_FULL_REASON, LOAD_HELD_AGENT_END)


# A SESSION THAT ANOTHER SESSION STARTED (owner, 17:47 CST Dec 24 2026, card 1361; decision machine-load-brake, "Started sessions").
# Its own shell and file writes stop at Full as a running agent's do. The desktop app's record of the session names the one that
# started it. A session that holds a hat of lease.BRAKE_HATS goes on: it is the one that frees the machine.
LOAD_STARTED_FULL_REASON = (
    "the machine is full (%s), and another session started this one, so its commands and file writes stop until the load drops. "
    "If you changed files, first keep your work: one Bash call of only `git add <paths> && git commit -m '<message>'` passes "
    "(in another folder, `git -C <dir>` on each). " + LOAD_STARTED_END +
    " (decision machine-load-brake, a full machine stops a session that another session started)")


STARTED_STOP_PLATFORM = "darwin"   # the ruling names a full Mac


def started_session_ids():
    """The ids this session goes by (its desktop id, its current chat and its earlier chats) when the desktop app's record says another
    session started it (`spawnedFrom`), else None. A card the owner clicked counts as started. None for a session the owner opened from nothing or forked himself (`userFork`), for a fork the
    record does not say who made, for one with no desktop id, and for a record that cannot be read. One glob and one file read."""
    import lease   # here, not at the top: most calls never reach this read
    import override
    host = lease.host_local_id()
    record, _why = override.desktop_record(host[len(override.DESKTOP_PREFIX):]) if host else (None, "")
    parent = record.get("spawnedFrom") if record else None
    if not isinstance(parent, dict) or not parent.get("sessionId"):
        return None
    if record.get("forkedFromSessionId") and parent.get("userFork") is not False:
        return None
    prior = record.get("priorCliSessionIds")
    return [host, record.get("cliSessionId")] + (prior if isinstance(prior, list) else [])


def holds_standing_hat(payload, ids):
    """Whether a live hat that goes on at Full (lease.BRAKE_HATS) names one of `ids` or this session's holder id. It reads the lease refs of the
    project's checkout, of the cwd, and of the clone that the config folder's hooks link into: a hat holder may work in another repo, whose
    refs hold no such lease. True at the first match, False when a read found none, None when no lease refs could be read. One local
    git start per checkout, no network."""
    import lease
    import own_session
    from shared_names import config_dir
    holders = [one for one in ids if isinstance(one, str)] + [lease.holder_id(os.environ, payload.get("session_id"))]
    answer = None
    clone = os.path.dirname(os.path.realpath(os.path.join(config_dir(), "hooks", "guard.py")))   # each installed hook links into it
    for where in dict.fromkeys((os.environ.get("CLAUDE_PROJECT_DIR"), payload.get("cwd"), clone)):
        held = own_session.lease_held_by(where, lease.BRAKE_HATS, holders)
        if held:
            return True
        answer = held if answer is None else answer
    return answer


def own_record_write(payload, tool: str) -> bool:
    """True when this Write or Edit has one target, the session's own handoff or its own feedback log. Those two files hold what the
    session must not lose, and the Stop hooks ask for both. No file is read."""
    given, session = payload.get("tool_input"), payload.get("session_id")
    path = given.get("file_path") if isinstance(given, dict) else None
    if tool not in ("Write", "Edit", "MultiEdit") or not isinstance(path, str) or not isinstance(session, str) or not session:
        return False
    import swlshiv_precompaction
    own = swlshiv_precompaction.handoff_path(session)
    return os.path.realpath(os.path.expanduser(path)) in (os.path.realpath(own), os.path.realpath(own[:-3] + ".inbox.md"))


def started_session_hit(payload, tool: str) -> tuple:
    """(rule reason, matched) when the own shell or file-write call of a session that another session started meets a full machine,
    else ("", ""). An agent's call is running_agent_hit's. The load is read first, so the record and the lease are read only at
    Full. An unread record, no lease refs that can be read (holds_standing_hat) or any error stops nothing. The last commit passes (last_commit_call), and so do a
    disk cleanup (audit_cleanup_form) and a write of its own handoff or feedback log (own_record_write)."""
    if (not isinstance(payload, dict) or sys.platform != STARTED_STOP_PLATFORM or is_cloud() or tool not in RUNNING_AGENT_TOOLS
            or payload.get("agent_id")):
        return "", ""
    try:
        import lease
        if not lease.host_local_id():
            return "", ""
        reading = read_load()
        full = load_full(reading, critical=False) + cpu_full(reading)
        given = payload.get("tool_input")
        if not full or last_commit_call(tool, given) or audit_cleanup_form(tool, given) or own_record_write(payload, tool):
            return "", ""
        ids = started_session_ids()
        if ids is None or holds_standing_hat(payload, ids) is not False:
            return "", ""
        return full_machine_hit(payload, tool, reading, LOAD_STARTED_FULL_REASON, LOAD_STARTED_END)
    except Exception:
        return "", ""


def cpu_full(reading) -> list:
    """The CPU reading as text when it is at or over the Full limit, else []. A start call's Full (load_full) leaves the CPU out:
    the CPU Full limit stops the shell and file writes of a running agent (owner, 22:05 CST Dec 6 2026) and of a started session.
    An unread or malformed reading counts as normal."""
    if not isinstance(reading, dict):
        return []
    per_cpu, limit = _load_value(reading, "load_per_cpu"), _load_value(reading, "cpu_full_limit")
    if per_cpu is None or limit is None or per_cpu < limit:
        return []
    return ["CPU load %.1f per CPU over 5 minutes, limit %.1f%s" % (per_cpu, limit, mode_note(reading.get("brake_mode")))]


def load_full(reading, disk_only=False, critical=True) -> list:
    """The readings over the full point, as text, or []. An unread or malformed reading counts as normal. `disk_only`
    leaves memory out, the Mac's critical pressure too. `critical` False leaves only the pressure out: it refuses a start, and
    stops no running agent and no lint."""
    if not isinstance(reading, dict):
        return []
    memory = _load_value(reading, "memory_pct")
    disk, disk_total = _load_value(reading, "disk_free_gb"), _load_value(reading, "disk_total_gb")
    disk_full = (disk is not None and disk_total is not None
                 and disk < min(disk_total * LOAD_FULL_DISK_SHARE / 100.0, LOAD_FULL_DISK_GB))
    full_point = None if disk_only else memory_point(MEMORY_FULL_ROW)   # the memory row is read only when memory is judged
    return [t for t in (not disk_only and memory is not None and full_point is not None and memory > full_point
                        and "memory %.1f%% in use" % memory,
                        not disk_only and critical and reading.get("memory_critical") is True and "memory pressure critical",
                        disk_full and "disk %.1f GB free of %.0f GB" % (disk, disk_total)) if t]


# A HEAVY SHELL COMMAND AT THE CPU BUSY LIMIT (owner, 22:05 CST Dec 6 2026; decision machine-load-brake). A heavy shell command (the
# foreground long list, read by cpu_heavy_hit: a test run, a build, an installer) is refused while the CPU is at or over the Busy
# limit, whoever runs it and in the foreground or the background: the orchestrator, a lane or an agent. Recovery commands are
# never refused (cpu_heavy_hit), so the load can always be brought down. `compile-queue run` waits for the CPU itself, with no time limit unless the caller passes `--wait` or sets `COMPILE_QUEUE_WAIT_S`, and then runs the
# command, so it is the remedy (a lint or an idle sim hold runs at once: `needs_no_slot`). A foreground call ends at the tool's own limit, so the reason says to start the queued run in the background. The load is read only for a heavy command: any other call reads nothing.
LOAD_CPU_SHELL_REASON = ("the CPU is busy (%s) and this command is heavy (%s). Push and let GitHub CI run it%s, or wait for the load to drop, then retry. Or run it through "
                         "`compile-queue run -- <command>`, which waits for the CPU to fall for as long as it needs and then runs it (a lint, or a sim hold with no build or test after `--`, runs at once, and a whole test-file run that the draft pull request's run takes is refused there instead: commit and push); a foreground call ends at the tool's own limit, so a run that may wait long belongs in the background (run_in_background). "
                         "(decision machine-load-brake, a busy CPU holds a heavy shell command)")


# AN AGENT'S HEAVY SHELL COMMAND WHILE MEMORY HOLDS (decision machine-load-brake). The command is refused, the agent goes on. The
# main session passes. `why` is the hold, `what` is what eases, `kind` names it in the citation.
LOAD_MEMORY_SHELL_REASON = ("%(why)s and this command is heavy (%(heavy)s). Push and let GitHub CI run it%(push)s, or wait for %(what)s to ease, then retry. Or run it through "
                            "`compile-queue run -- <command>`, which waits for %(what)s to ease for as long as it needs and then runs it; a foreground call ends at the tool's own limit, so a run that may wait long belongs in the background (run_in_background). "
                            "(decision machine-load-brake, %(kind)s memory holds an agent's heavy shell command)")
LOAD_MEMORY_CI_JOB_REASON = ("%(why)s and this command is heavy (%(heavy)s). Push the branch and let CI run this job on the web%(push)s, "
                             "or wait for %(what)s to ease, then retry. "
                             "(decision machine-load-brake, %(kind)s memory holds an agent's heavy shell command)")


# A `ci-job <job>` run is the one heavy command whose remedy is not the compile queue: the web CI runs the same job, so the
# remedy is to push and let CI run it there, but only when every heavy part of the call is such a run (CHECK_COMMANDS names
# the matched text; `--lint` and `--plan` are never heavy). Any other heavy part gets the compile-queue remedy (owner, 22:05 CST Dec 6 2026, "every heavy command"; decision machine-load-brake).
LOAD_CPU_CI_JOB_REASON = ("the CPU is busy (%s) and this command is heavy (%s). Push the branch and let CI run this job on the web%s, "
                          "or wait for the load to drop, then retry. "
                          "(decision machine-load-brake, a busy CPU holds a heavy shell command)")


# THE REQUIRED COMPILE QUEUE (decision machine-load-brake, "The compile queue is required, and its wait has no cap"). Where the queue
# is on, a build or test shell is refused at any load, and no load is read for it.
LOAD_QUEUE_REQUIRED_REASON = ("this command builds, runs tests or starts a browser (%s), and on this machine such a run goes through the compile queue. Run it as "
                              "`compile-queue run -- <command>`, which waits for its turn with no time limit and then runs it (one whole test file on a busy "
                              "machine may be refused instead, with the line that says what to do); start it in the "
                              "background (run_in_background), as a foreground call ends at the tool's own limit. A simulator test runs "
                              "through `sim-test`. (decision machine-load-brake, the compile queue is required)")


def queue_required_here() -> bool:
    """True when the compile queue is on for this host (compile_queue.queue_on_here, no process) and its launcher is in this checkout."""
    # Loaded by name, and only for a build or test shell, as background_work_running loads stall_watch: queue_on_here reads
    # sys.platform and starts nothing, so this call reaches none of compile_queue's macOS arms, which the darwin-arm scan of
    # test_guard reads from import statements.
    compile_queue = importlib.import_module("compile_queue")
    launcher = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "bin", "compile-queue")
    if not compile_queue.queue_on_here():
        return False
    try:  # os.stat, not os.path.isfile: Windows answers isfile without it
        return stat.S_ISREG(os.stat(launcher).st_mode)
    except OSError:
        return False


def _shell_segments(tool, tool_input):
    """The segments of a shell call, else []."""
    if tool not in SHELL_TOOLS or not isinstance(tool_input, dict):
        return []
    return split_segments(strip_heredoc_bodies(tool_input.get("command") or ""))


def queue_required_hit(tool: str, tool_input, cwd=None) -> tuple:
    """(rule reason, matched) when this shell call runs a build, a test or a browser where the compile queue is required, else
    ("", ""). A cloud session, CI, a missing launcher and a host with no queue require none. A browser run is read from the script
    files under `cwd` (guard_browser.browser_run_hit). It reads no load. Never raises."""
    try:
        if is_cloud():
            return "", ""
        required = queue_required_hits(_shell_segments(tool, tool_input))
        if not required and tool in SHELL_TOOLS and isinstance(tool_input, dict):
            browser = browser_run_hit(tool_input.get("command") or "", cwd)
            required = [browser] if browser else []
        if required and queue_required_here():
            return LOAD_QUEUE_REQUIRED_REASON % required[0], required[0]
    except Exception:
        pass
    return "", ""


def cpu_shell_hit(tool: str, tool_input, agent_id=None) -> tuple:
    """(rule reason, matched) when this shell call runs a heavy command while the CPU is at or over the Busy limit, or, for an
    agent's call (`agent_id`), while memory holds (critical pressure, or compressed memory over its line); else ("", "").
    A build or a test the queue requires is left to queue_required_hit, which guard.py asks after the other shell rules, so a
    narrower refusal wins (a call that CPU Full would hold gets it at once, full_machine_hit). A platform with no CPU row, an unread load and a call that cannot be read are never refused.
    Never raises."""
    try:
        segments = _shell_segments(tool, tool_input)
        hits = cpu_heavy_hits(segments)
        if not hits or queue_required_hit(tool, tool_input)[0]:
            return "", ""
        heavy = next((hit for hit in hits if hit not in CHECK_COMMANDS), hits[0])   # name a local suite part first
        ci_only = all(hit in CHECK_COMMANDS for hit in hits)
        reading = read_load()
        if judge_reading(reading, "heavy-shell")["action"] != "refuse":
            agent = isinstance(agent_id, str) and AGENT_ID.match(agent_id)
            if not agent:
                return "", ""
            if reading.get("memory_critical") is True:
                why, what, kind, matched = CRITICAL_TEXT, "the pressure", "critical", "memory pressure critical"
            else:
                why = matched = compressed_hold_text(_load_value(reading, "compressed_pct"))
                what, kind = "it", "compressed"
            if not why:
                return "", ""
            reason = LOAD_MEMORY_CI_JOB_REASON if ci_only else LOAD_MEMORY_SHELL_REASON
            return reason % {"why": why, "what": what, "kind": kind, "heavy": heavy, "push": push_note()}, matched
        text = "CPU load %.1f per CPU over 5 minutes, limit %.1f%s" % (_load_value(reading, "load_per_cpu"), _load_value(reading, "cpu_limit"),
                                                                    mode_note(reading.get("brake_mode")))
    except Exception:
        return "", ""
    return (LOAD_CPU_CI_JOB_REASON if ci_only else LOAD_CPU_SHELL_REASON) % (text, heavy, push_note()), text


# THE AUDIT'S DISK CLEANUP (decision machine-load-brake, with precompact-handoff). The owed audit refuses every shell call
# until the audit spawn runs, and a full disk refuses that spawn: a session could neither spawn nor free the disk. While the
# brake itself refuses the audit spawn for disk, every disk-cleanup shell call passes the compaction audit (no count limit).
# A pass clears nothing: the audit stays owed.
AUDIT_CLEANUP_SHELL_BAD = re.compile(r"[;&|<>`$()\n\r\\*?\[\]{}~]")
# The sweep's flags are LOAD_SWEEP's own, the words after its <repo> placeholder; --confirm is the one it adds on top.
AUDIT_CLEANUP_SWEEP_FLAGS = tuple(LOAD_SWEEP.split("<repo>", 1)[1].split())
AUDIT_CLEANUP_SWEEP_CONFIRM = "--confirm"
AUDIT_CLEANUP_TMP = "/tmp/"
# On Windows the sweep's --root is a drive path. Bash strips an unquoted backslash (D:\a\repo arrives as D:arepo), so that
# form cannot work and stays refused. Two forms arrive whole: a double-quoted drive path (it keeps its backslashes) and a
# forward-slash drive path, quoted or not. Each is judged on its own charset, then stands in as a POSIX root below.
AUDIT_CLEANUP_WIN_ROOT = re.compile(r'(?<=\s--root )(?:"[A-Za-z]:[\\/][\w.\-\\/]*"|[A-Za-z]:/[\w.\-/]*)(?=\s|$)')


def audit_cleanup_form(tool: str, tool_input) -> bool:
    """True when this call is a disk cleanup: the janitor sweep (its preview, or --confirm), or an rm -rf of absolute
    paths that all sit under /tmp. Anything chained, redirected, expanded or globbed is not one."""
    command = tool_input.get("command") if isinstance(tool_input, dict) else None
    if tool != "Bash" or not isinstance(command, str):   # bash-only: judges bash's rm and its expansions; fails closed
        return False
    sweep_script = LOAD_SWEEP.split()[1]
    if sweep_script in command:
        command = AUDIT_CLEANUP_WIN_ROOT.sub("/root", command, count=1)
    # The sweep's own script path, with its ~ left for the shell to expand, is the one place a ~ may sit.
    if AUDIT_CLEANUP_SHELL_BAD.search(command.replace(sweep_script, "", 1)):
        return False
    try:
        words = shlex.split(command)
    except ValueError:
        return False
    if len(words) >= 2 and words[0] in ("python3", "python") and words[1] == sweep_script:
        rest, flags, root = words[2:], [], None
        while rest:
            word = rest.pop(0)
            if word == "--root" and rest and root is None and rest[0].startswith("/"):
                root = rest.pop(0)
            elif word in AUDIT_CLEANUP_SWEEP_FLAGS + (AUDIT_CLEANUP_SWEEP_CONFIRM,) and word not in flags:
                flags.append(word)
            else:
                return False
        # LOAD_SWEEP's exact flag set, or that set plus --confirm: no other mix is the sweep the load brake names.
        return root is not None and set(flags) in (set(AUDIT_CLEANUP_SWEEP_FLAGS),
                                                   set(AUDIT_CLEANUP_SWEEP_FLAGS) | {AUDIT_CLEANUP_SWEEP_CONFIRM})
    if len(words) >= 3 and words[0] == "rm":
        flags = [w for w in words[1:] if w.startswith("-")]
        paths = [w for w in words[1:] if not w.startswith("-")]
        letters = "".join(f[1:] for f in flags).replace("R", "r")
        if not paths or any(f.startswith("--") for f in flags) or set(letters) != {"r", "f"}:
            return False
        # /tmp// and /tmp/// are /tmp itself: the part after /tmp/ must hold a name once the slashes are dropped.
        return all(w.startswith(AUDIT_CLEANUP_TMP) and w[len(AUDIT_CLEANUP_TMP):].strip("/") and ".." not in w.split("/")
                   for w in paths)
    return False


def audit_disk_cleanup_hit(tool: str, tool_input) -> bool:
    """True when the compaction audit lets this call through: it is a disk cleanup (audit_cleanup_form), and the load
    brake's own verdict on the audit spawn is a refusal for disk (one read, in load_hit). The form is judged first, so
    an ordinary call reads no load."""
    if not audit_cleanup_form(tool, tool_input):
        return False
    try:
        _reason, matched = load_hit(SPAWN_TOOLS[0], {})
    except Exception:
        return False
    return "disk" in matched
