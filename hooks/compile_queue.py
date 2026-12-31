#!/usr/bin/env python3
"""compile-queue: the one queue per machine for compiles (a build or a test run that fills the CPUs).

Usage:
  compile-queue run [--repo-dir D] [--remote R] [--wait S] [--work LABEL] -- CMD...
  compile-queue waits

run    takes a slot, runs CMD with COMPILE_SLOT_HELD=<slot>, gives the slot back on every exit the process can catch, and exits with
       CMD's code (128+N when CMD dies of signal N; the run ends 128+N too when it takes INT, TERM or HUP: CMD gets TERM, then KILL
       after a grace, and the slot goes back). Exit 1: no slot within the wait; stderr names each holder's pid and slot. Exit 2: refused
       (a push the store refused, a full disk, a whole test file or a red run on a busy machine, a bad argument). Exit 28: the disk stop ended CMD (see Disk). Exit 124: the hang stop (Hang). A run that waits prints one stderr line
       starting `waiting:`, with the brake's offer to push to CI.
waits  reads the log and prints the runs, the runs that waited, the median wait and the longest wait, then one line per work type:
       its runs, its total CPU seconds, and the median and the largest cores one run used (CPU seconds over wall seconds). A run logged
       `cpu_src=floor` has a lower bound for CPU, so it is left out of both and named as `floor runs N`. After the work lines, the same
       totals for each program name, one line `prog <name>: ...`. A line with no `prog=` counts in the work lines only. A run refused to CI
       (kind=ci) is counted on its own line and nowhere else.
--work LABEL names the kind of work (default `compile`; letters, digits, `.`, `_` and `-`). It reaches only the log: `kind=` still
       names the grant.

Slots: COMPILE_SLOTS when a positive integer, else a quarter of the CPUs (a Mac only: Windows has no guessed count, see No-op); never fewer
than 3 and never more than the CPU count (`slot_count`). COMPILE_QUEUE_CPUS stands in for os.cpu_count(). Slot `compile-<hosthash>-<n>` belongs to one host (COMPILE_QUEUE_HOST,
else the hardware id, else the hostname, hashed), so a holder of another host is never judged or taken over.
Order: strict first come, first served. A run that cannot take a slot at once files a ticket in one of the host's waiter cells
`compile-<hosthash>-w<k>`, and only the earliest live ticket may take a free slot; a newcomer behind a live ticket files its own.
Past 16 waiters a run waits with no ticket. A ticket of a dead run is ignored.
Liveness: a holder is live when its pid is alive and its start time is the one its record holds (epoch ms as text, read by hooks/git_reads.py
`_process_start_ms`: `ps -o lstart=` on a Mac, the creation time and the exit code on Windows, where a process that has exited is dead even
while a handle to its pid stays open). A read that cannot tell counts as live. A slot whose holder is dead is taken over, and the log says so.
SIGKILL is recovered at the next take.
Start hold (a Mac only): a build that has just started is not yet in the load average, so before a take the queue judges the last
build start (hooks/guard_load_brake.py StartHold; rows load-shows-seconds and load-settles-seconds of hooks/limits.json). That start is
one record per host in the cell `compile-<hosthash>-start`, which a run writes before it takes a slot; of two runs that ask at once,
one writes it and the other reads it again. A last start that only waits for a simulator (bin/sim-lease `live_waiters`) holds nobody
for its age. A run's own start never holds it. `override load-brake` lifts the hold, and a lifted run passes the earlier tickets the
hold stops. COMPILE_QUEUE_NEW_LOAD_PER_CPU stands in for the 1-minute load per CPU; with only COMPILE_QUEUE_LOAD_PER_CPU set, there is
no hold.
Nested: COMPILE_SLOT_HELD set, the run takes and gives nothing and runs CMD at once, save a simulator build (COMPILE_QUEUE_FROM_SIM_TEST=1),
which waits out the start hold and writes its own start first; the outer run's start does not hold it.
No slot: a CMD that is no compile (`needs_no_slot`: `cheap-lints`, or `sim-test --hold` with no build or test after its `--`, after an optional `verdict`) runs at once, with no CPU
wait, no slot and no hang stop, and logs slot=- kind=noslot; `waits` leaves it out of the wait counts. The disk floor still refuses it and the disk stop still ends it.
No-op: CI or GITHUB_ACTIONS is `true`, or the host is neither a Mac nor Windows (`uname -s`), or Windows with COMPILE_SLOTS unset or not a positive
integer (`queue_off` and `compile_slots`). Also a cloud session (CLAUDE_CODE_REMOTE is `true`), which may first wait for the CPU (CPU wait, below). CMD then runs, nothing is taken, no store is
made or touched, and the log says kind=skip. The CPU of CMD is still timed and logged on every one of those paths. Gap: nothing sets COMPILE_SLOTS
on a Windows machine yet (a later step's count), so the Windows queue stays off until it is set by hand.
Simulator: a command that boots a simulator (`simctl boot`, or xcodebuild `test` or `test-without-building` on an iOS Simulator destination;
a generic destination only builds) is refused with exit 2 unless COMPILE_QUEUE_FROM_SIM_TEST=1, which bin/sim-test sets on its own run. The command is read as the outer guard
reads one (hooks/guard_simulator.py): through prefix words (`env`, `nice`, `time`), `sh -c` and `bash -c` strings with several commands, and
`( ... )` and `$(...)`; a comment or a quoted text boots nothing. A command with no word `simctl` or `xcodebuild` is no boot, so a skip
run (the no-op modes) loads no guard_simulator; the refusal still comes before the skip check.
Disk: before a take, the brake's own disk floor (hooks/guard_load_brake.py disk_floor). A full disk refuses (exit 2), unread grants too.
While CMD runs, the run reads the same floor every second (hooks/_nowindow.py DiskWatch; row disk-watch-seconds): a drive under it whose
free space fell kills CMD's tree at once (no TERM, no grace), prints one `DISK ...` line on stdout and exits 28. Off in CI and inside a
wrapper that can stop; a recovery act (merge, git, `ci-job --lint` or `--plan`, the janitor sweep) is never stopped.
Hang: a queued run's CMD (a taken or unread grant, never a skip or a nested run) runs under the hang stop (HangWatch): no new stdout and
no CPU in its tree for hooks/_nowindow.py hang_seconds_default seconds ends the tree, prints one `HANG ` line on stdout, exits 124 and
gives the slot back. VERDICT_HANG_SECONDS=0 turns it off. The run reads the window and loads the check before it waits. With the stop on, CMD's stdout is a temp file whose new bytes the run
copies on at each step of its wait (at most 0.5 s late); its stderr is the run's own.
Unread: when the store cannot be read, the run takes no slot, prints one stderr line, runs CMD and logs kind=unread, at the first failed
read (decision lease, unknown reads; compile kind only). A store that cannot be made on first use reads so for that run, and so does a push the store refused
while a young `.lock` (younger than PUSH_TIMEOUT_S) sits on the cell's ref in a local bare repo. A refused push with no such lock still refuses. A lost take (another run took the cell first) never refuses: the run tries the next free or dead
cell of the same read, and when every such cell is lost it files a ticket and waits its turn as any waiter does, reading again after the store's poll
(exit 1 at the deadline). A refused push in the wait, the ticket's or a slot's, with no young `.lock` is exit 2.

Store: one interface (read the host's cells, take a cell, give a cell back), one backend (`GitStore`, hooks/lease.py): a cell is the lease ref
lease/<cell> on a git remote, with a record of `holder`, `pid`, `start`, `at` and `seq` lines and no hostname, user name, path or calling repo. With no
--repo-dir or --remote the store is `default_store`: a local bare repo at ${CLAUDE_CONFIG_DIR:-~/.claude}/state/compile-queue.git, its own --repo-dir
with remote `.`, never pushed anywhere. First use is `git init --bare` with gc.packRefs=false (so a gc takes no packed-refs lock) and receive.autogc=false, and git's own gc.auto and gc.pruneExpire decide when a gc runs; a run that loses the init race reads
`unread` for that run. A `.lock` on a cell's ref older than PUSH_TIMEOUT_S is taken as a dead writer's leftover, though the margin past PUSH_TIMEOUT_S is unmeasured: a taker renames it
away, and only the run whose rename won deletes it, and only when the moved file is the one it saw. After a give back, a run starts `git gc --auto` in a local bare store, in the foreground (`-c gc.autoDetach=false`), with no timeout; it never raises, and a hang costs only that
run's exit, after its slot is given back. --repo-dir or --remote names another git store, which is read the same way.
Wait: no default wait, so a run waits as long as the CPU and the slots need (decision machine-load-brake). --wait, else COMPILE_QUEUE_WAIT_S, is a caller's own cap in seconds. The store is read again every 5 s.
CPU wait: before it asks for a slot, a queued run waits while the load brake judges the CPU over (hooks/guard_load_brake.py wait_for_cpu,
this queue's word is `wait`; its limit is the Busy row load-per-cpu-darwin of hooks/limits.json, not the Full row load-per-cpu-full-darwin; decision machine-load-brake),
re-reading every 5 s inside the same wait. A host with no slots (Linux, Windows with no COMPILE_SLOTS) waits the same way, though its own platform has no row, so only the platform stand-in makes it wait. A cloud run takes no slot and waits by the row of platform `cloud`. CI runs never wait. Past a caller's cap: one stderr line with the reading, kind=timeout, exit 1, and CMD never starts.
Memory: while a Mac reports critical pressure, or its compressed memory is at or over its line, the same wait holds, and the first run in line takes no slot and keeps its
ticket (guard_load_brake.MemoryHold). A run the owner's `override load-brake` lifted, and a run on a simulator its own sim-test
booted (COMPILE_QUEUE_SIM_BOOTED=1), is not held: its ticket records `free`, and while memory holds it passes every
earlier ticket that does not. COMPILE_QUEUE_MEMORY_CRITICAL (1 or 0) stands in for the whole memory hold; with only the load stand-in set,
memory holds nothing.
Busy test file: while the CPU is over or memory holds, a run of one test file, whole or some of its cases, that the draft pull request's run takes is
refused (exit 2, kind=ci, no slot), on a machine with no slot too: commit, push, read the draft run (owner, 00:41 CST Dec 31 2026;
decision machine-load-brake, caller `queued-test`; `busy_test_refusal`). So is a `red-run` that adds test files and runs one, where the
`checks` run can make that red run (`ci_proves_red`): commit with `Red-run: ci-pending:` and push. Every other run waits as above. The
owner's `override load-brake` runs it here, with no CPU wait. CI runs are never refused.
COMPILE_QUEUE_LOAD_PER_CPU stands in for the 5-minute load per CPU and COMPILE_QUEUE_PLATFORM for the platform whose row judges it.
Gentle: on a Mac, outside CI and cloud, CMD starts as given with hooks/compile-shims first on its PATH, so each `xcodebuild` or `swift`
it starts by name reads the brake mode then and puts its compile behind `taskpolicy` (that program; decision machine-load-brake, Modes).

Log: ${CLAUDE_CONFIG_DIR:-~/.claude}/state/compile-queue.log, one line per run, the last 2000 kept:
`t=<UTC> slot=<name or -> waited=<whole s> kind=<taken|takeover|unread|nested|noslot|skip|timeout|refused|ci|stopped|error> exit=<code>
work=<label> cpu_s=<CPU seconds of CMD and its process tree, or -> wall_s=<seconds CMD ran>` and, on Windows, `cpu_src=job` (the job total,
and no process outside the job was seen), `cpu_src=child` (the direct child only: the join failed, or CMD sits outside the job) or
`cpu_src=floor` (a descendant ran outside the job, as the WindowsApps `python3` alias's program does; its CPU is added as far as the run
saw it, so the number is a lower bound). `waits` leaves the `floor` lines out of its CPU and cores and counts them apart.
Every line ends with `prog=<name>`, what CMD was (`prog_name`): each program's file name, with the script, module, target or action word it
ran (`make:test,pytest`), at most 3 of a chain and then `,+N`, at most 120 bytes, `-` when none can be named. No other argument is recorded,
because an argument can hold a secret.
A run whose CMD never started logs cpu_s=0.00 wall_s=0.00; a stop during the start logs cpu_s=-.
CPU: timed around CMD alone, on every path, so the queue's own git and `ps` starts never count. Mac: getrusage(RUSAGE_CHILDREN) before
and after (each child the run waited for, grandchildren included). Windows: the run joins a Job Object before it starts CMD; the CPU is the
job's accounting total over the window minus this process's own GetProcessTimes over the window.
A fault of the queue itself logs kind=error exit=1 and its traceback reaches stderr.
A run ended by SIGKILL writes none. Reader: `waits`.
Cost per run (one run of `true`, no wait): the git store's 13 git starts for a take and its give back (one `ls-remote`; 6 for the take's push; 6 for the
give back's push), plus 2 (`fetch`, `log`) per record on the store that this process has not read, at most the slots plus 16 waiter cells (R), and a
take of a cell that holds a released record reads it: 13 + 2R, about 1 s at R=0 and under 3 s at the worst R. A Mac run adds `ioreg` once for the host
id and one `ps` per live holder it reads; a Windows run starts no such process. A waiting run adds 13 for its ticket and one `ls-remote` per poll (every
5 s). A lost take adds one take push (6 starts) for each further free cell of the same read, and no sleep. On a Mac a take
also pushes the start cell (6 starts) and reads its record (2). While the last start is young, each 5 s poll of a run it could hold
adds one read of sim-lease's queue, and when a run waits there, one `ps -A` and one `ps` per waiter. First use of the default store adds 3 starts (`git init`, two `git config`);
each give back of a local bare store adds one `git gc --auto` start, outside the take's count, with no stat and no marker.
The CPU log adds no process start: two getrusage calls on a Mac, a Job Object create and join plus about five ctypes calls on Windows, and
one log line about 37 bytes longer, and `prog=`, at most 120 bytes; no process start, no file. A stop (INT, TERM, HUP to the run) reads the process list once with `ps -A` on POSIX, to TERM CMD's whole tree, and once more
for the KILL after the grace; a run that is not stopped starts no such process. On Windows the wait also reads the process list (one ctypes snapshot) every 0.25 s.
A queued `interpreter FILE` run in a checkout with the draft workflow adds one load reading; on a CPU over the limit it also adds
three git starts (`symbolic-ref`, `diff`, `show`), and a refusal one guard.log line.
The hang stop starts no process while output grows; a silent window reads the process table (`ps` on a Mac) about four times. It writes one
temp file, which holds CMD's stdout, removed unless the stop ended the run.
Files written: the log line (on Windows too, under a byte lock); per take and per give back one loose commit object and the cell's ref (through its
`.lock`); whatever `git gc --auto` writes when git's thresholds say so. The read's fetch writes no FETCH_HEAD. No daemon and no timer.
"""
import argparse
import contextlib
import fnmatch
import hashlib
import os
import re
import select
import shlex
import signal
import socket
import statistics
import subprocess
import sys
import tempfile
import time
from collections import namedtuple

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import _nowindow  # noqa: E402  the one home of a no-window child start (hooks/_nowindow.py)

SLOT_FLOOR = 3
WAITER_CELLS = 16
DEFAULT_WAIT_S = float("inf")  # no cap: a queued run waits as long as it needs (decision machine-load-brake); only a caller's --wait or COMPILE_QUEUE_WAIT_S times out
GIT_POLL_S = 5.0
KILL_GRACE_S = 8  # CMD gets TERM, then KILL this long after; bin/sim-test's stop_child gives the queue 10 s
LOG_MAX = 2000
TASKPOLICY = "/usr/sbin/taskpolicy"
BUILD_PRIORITY = {"light": ("-b",), "normal": ("-c", "utility"), "turbo": ()}  # brake mode -> taskpolicy's words; () is none
SHIM_DIR = os.path.join(HERE, "compile-shims")  # holds `xcodebuild` and `swift`; on PATH only inside a queued run
STOP_SIGNALS = tuple(getattr(signal, n) for n in ("SIGINT", "SIGTERM", "SIGHUP") if hasattr(signal, n))

Cell = namedtuple("Cell", "entry token")  # entry: dict of the live record, None when free; token: what a take must still find


class StoreUnread(Exception):
    """The store could not be read: the run is granted over the cap, as the lease decision rules for a compile."""


class Locked(StoreUnread):
    """A young `.lock` sits on a cell's ref: another writer is at work."""


class Refused(Exception):
    """A push the store refused, or a cell that kept changing: the run exits 2."""


class Stopped(Exception):
    """INT, TERM or HUP reached the run before its CMD started."""

    def __init__(self, signum):
        super().__init__(signum)
        self.signum = signum


# ---------------------------------------------------------------- helpers

def slot_count(env, cpus):
    """The slot count: COMPILE_SLOTS when a positive integer, else a quarter of the CPUs, floored at SLOT_FLOOR and capped at the CPU count."""
    cpus = max(1, int(cpus))
    wanted = compile_slots(env) or cpus // 4
    return min(cpus, max(SLOT_FLOOR, wanted))


def compile_slots(env):
    """COMPILE_SLOTS as a positive integer, or 0 when it is unset or not one."""
    raw = env.get("COMPILE_SLOTS", "")
    return int(raw) if re.fullmatch(r"[0-9]+", raw) and int(raw) > 0 else 0


def cpu_count(env):
    raw = env.get("COMPILE_QUEUE_CPUS", "")
    return int(raw) if re.fullmatch(r"[0-9]+", raw) and int(raw) > 0 else (os.cpu_count() or 1)


def on_windows():
    return sys.platform.startswith("win")


def cmd_out(cmd):
    """The stdout of a command, stripped; '' when it fails or is missing."""
    try:
        done = _nowindow.run(cmd, capture_output=True, text=True)
    except (OSError, subprocess.SubprocessError):
        return ""
    return done.stdout.strip() if done.returncode == 0 else ""


def uname_s():
    """`uname -s`, or '' when it cannot be read. Not bin/sim-lease's `out`: that module imports fcntl, which Windows lacks, and the
    off-switch must answer before any sim-lease load."""
    try:
        done = _nowindow.run(["uname", "-s"], capture_output=True, text=True, hang=_nowindow.hang_seconds_default())
    except (OSError, subprocess.SubprocessError):
        return ""
    return done.stdout.strip() if done.returncode == 0 else ""


def host_queues(is_mac):
    """The one rule for which host has the queue: none in CI (CI or GITHUB_ACTIONS is `true`); else Windows, or a Mac by `is_mac()`,
    which is called off Windows only."""
    if "true" in (os.environ.get("CI"), os.environ.get("GITHUB_ACTIONS")):
        return False
    return on_windows() or is_mac()


def queue_on_here():
    """The queue's on-rule with no process start, for a caller inside a tool call (hooks/guard_load_brake.py queue_required_here): a
    Mac is read from sys.platform, and Windows queues only when COMPILE_SLOTS names a count, as `run` does. The cloud check stays the
    caller's (guard_core.is_cloud)."""
    return host_queues(lambda: sys.platform == "darwin") and (not on_windows() or bool(compile_slots(os.environ)))


def queue_off():
    """True when the queue is off for this host: CI or GITHUB_ACTIONS is `true`, or the host is neither a Mac nor Windows. Windows starts
    no process here."""
    return not host_queues(lambda: uname_s() == "Darwin")


def process_start(pid):
    """The pid's start time (git_reads._process_start_ms, epoch ms) as text; None when the pid is confirmed dead;
    git_reads.PROCESS_START_UNREADABLE when the read could not tell."""
    import git_reads
    start = git_reads._process_start_ms(pid)
    return start if start is None or start is git_reads.PROCESS_START_UNREADABLE else str(start)


def start_time(pid):
    """The start-time text a record holds for pid (epoch ms). '' when the pid is dead or the read failed."""
    start = process_start(pid)
    return start if isinstance(start, str) else ""


def alive(entry):
    try:
        pid = int(entry.get("pid"))
    except (TypeError, ValueError):
        return False
    if not entry.get("start"):
        return False
    start = process_start(pid)
    # Dead only when confirmed dead or the start time changed: a read that could not tell counts as live.
    return start is not None and (not isinstance(start, str) or start == entry["start"])


def host_hash():
    """A short hash of the host's id, so no cell or record names the host: COMPILE_QUEUE_HOST, else the Mac's hardware id, else the hostname."""
    raw = os.environ.get("COMPILE_QUEUE_HOST")
    if not raw:
        found = None
        if sys.platform == "darwin":
            found = re.search(r'"IOPlatformUUID" = "([0-9A-Fa-f-]+)"', cmd_out(["ioreg", "-rd1", "-c", "IOPlatformExpertDevice"]))
        raw = found.group(1) if found else socket.gethostname()
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:8]


def cell_name(host, tail):
    return "compile-%s-%s" % (host, tail)


def now_utc():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def say(text):
    print("compile-queue: " + text, file=sys.stderr, flush=True)


# ---------------------------------------------------------------- the log

def state_dir():
    return os.path.join(os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude"), "state")


def log_path():
    return os.path.join(state_dir(), "compile-queue.log")


LOG_LOCK_OFFSET = 1 << 40  # Windows byte lock: a byte past any log data, so a reader never meets it (hooks/guard_core.py _log_lock)
LOG_LOCK_WAIT_S = 2.0  # then the line is written unlocked, never dropped
WORK_LABEL = re.compile(r"[A-Za-z0-9_.-]+")
NO_COST = {"cpu": 0.0, "wall": 0.0, "src": ""}  # a run whose CMD never started


def lock_log(fd):
    """One writer at a time: flock on POSIX (dropped when the descriptor closes), a byte lock past the data on Windows (msvcrt)."""
    if not on_windows():
        import fcntl
        fcntl.flock(fd, fcntl.LOCK_EX)
        return True
    import msvcrt
    deadline = time.monotonic() + LOG_LOCK_WAIT_S
    while True:
        try:
            os.lseek(fd, LOG_LOCK_OFFSET, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            return True
        except OSError:
            if time.monotonic() >= deadline:
                return False
            time.sleep(0.005)
        finally:
            os.lseek(fd, 0, os.SEEK_SET)  # the data is read and written from the start


def unlock_log(fd):
    if on_windows():
        import msvcrt
        with contextlib.suppress(OSError):
            os.lseek(fd, LOG_LOCK_OFFSET, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)


# ---------------------------------------------------------------- what a run was: the log's prog= field

PROG_VERBS = frozenset("test build ci install lint check run start dev clean archive analyze publish deploy bench fmt format typecheck "
                       "e2e all verify package release build-for-testing test-without-building".split())
PROG_TARGET = re.compile(r"[A-Za-z0-9_:.-]{1,40}")  # a make target or `run` script name that is not on PROG_VERBS
PROG_BYTES, PROG_COMMANDS = 120, 3
PROG_DEPTH = 2  # how far `-c` text inside `-c` text is read
PROG_SKIP = ("export", "set", "unset", "true", ":", "echo", "printf", "tee", "for", "case", "select", "function", "done", "fi", "esac")
PROG_REDIRECT = re.compile(r"(\d*|&)[<>]")
PROG_ASSIGNMENT = re.compile(r"[A-Za-z_]\w*(\[[^]]*\])?\+?=")
# A script runner's flags: (short letters after which no script follows, short letters that take a value, long flags that take a value).
PROG_SHELL_FLAGS = ("cs", "oO", ("--rcfile", "--init-file"))
PROG_RUNNERS = {
    "python": ("c", "", ()),  # python's and node's value flags are read from their home (`_prog_script`)
    "node": ("cep", "", ()),
    "ruby": ("e", "IrCEFKi", ("--require", "--encoding")),
    "perl": ("eE", "IMmi", ()),
    "deno": ("", "cL", ("--config", "--import-map", "--lock", "--cert", "--log-level")),
}


def _prog_clean(word):
    return re.sub(r"[^A-Za-z0-9_.-]", "_", word)


def _prog_script(family, args):
    """The script's file name, or python's `-m` module, that a shell or interpreter runs; "" for `-c`/`-e` code, stdin or an unsure read."""
    no_script, valued, long_valued = PROG_RUNNERS.get(family, PROG_SHELL_FLAGS)
    if family in ("python", "node"):
        import guard_frozen  # the one home of python's and node's flags that take a value
        flags = guard_frozen._PY_VALUE_FLAGS if family == "python" else guard_frozen._NODE_VALUE_FLAGS
        valued = "".join(flag[1] for flag in flags if len(flag) == 2)
        long_valued = tuple(flag for flag in flags if flag.startswith("--"))
    rest, running = iter(args), False
    for word in rest:
        if word == "--":
            word = next(rest, "")
        elif word == "-":
            return ""
        elif word.startswith("--"):
            flag, glued, _ = word.partition("=")
            if flag in long_valued:
                if not glued:
                    next(rest, None)
            elif not glued and family in ("node", "ruby", "perl", "deno"):
                return ""  # an unlisted flag may take the next word as its value
            continue
        elif word[:1] in ("-", "+"):
            for at, letter in enumerate(word[1:], 1):
                if family == "python" and letter == "m":
                    return _prog_clean(word[at + 1:] or next(rest, ""))
                if letter in no_script:
                    return ""
                if letter in valued:
                    if at == len(word) - 1 and letter != "i":  # perl's and ruby's `-i` takes only a glued suffix
                        next(rest, None)
                    break
            continue
        if family == "deno" and not running:
            if word != "run":
                return word if word in PROG_VERBS else ""
            running = True  # its script comes next
            continue
        return "" if "$" in word or "=" in word else _prog_clean(re.split(r"[/\\]", word.rstrip(")`"))[-1])
    return ""


def _prog_target(args):
    """make's target: the first word after `make`, else the first target on PROG_VERBS."""
    words, rest = [], iter(enumerate(args))
    for at, word in rest:
        if word.startswith("--"):
            if word in ("--directory", "--file", "--makefile", "--include-dir", "--old-file", "--assume-old", "--what-if", "--new-file",
                        "--assume-new", "--eval"):
                next(rest, None)
            elif word in ("--jobs", "--load-average", "--max-load") and args[at + 1:at + 2] and args[at + 1].replace(".", "").isdigit():
                next(rest, None)
        elif word.startswith("-"):
            for spot, letter in enumerate(word[1:], 1):
                if letter in "CfIoWEjl":
                    takes_next = letter not in "jl" or (args[at + 1:at + 2] and args[at + 1].replace(".", "").isdigit())
                    if spot == len(word) - 1 and takes_next:
                        next(rest, None)
                    break
        elif "=" not in word:
            words.append(word.rstrip(")"))
    first = args[0].rstrip(")") if args else ""
    if words and first == words[0] and PROG_TARGET.fullmatch(first) and not first.isdigit():
        return first
    return next((word for word in words if word in PROG_VERBS), "")


def _prog_package(args):
    """npm's, pnpm's, yarn's and bun's script: the word after `run`, else a first plain word on PROG_VERBS."""
    args = [word.rstrip(")") for word in args]
    for at, word in enumerate(args):
        if word in ("run", "run-script"):
            name = next((after for after in args[at + 1:] if not after.startswith("-")), "")
            if name in PROG_VERBS:
                return name
            direct = at == 0 and args[1:2] == [name] and PROG_TARGET.fullmatch(name) and not name.isdigit()
            return name if direct else ""
    first = next((word for word in args if not word.startswith("-")), "")
    return first if first in PROG_VERBS else ""


def _prog_action(args, value_flags=frozenset()):
    """xcodebuild's, swift's, cargo's and go's action: the first word on PROG_VERBS that is no flag's value."""
    for at, word in enumerate(args):
        if word == "--":
            break
        if word.rstrip(")") in PROG_VERBS and not (at and args[at - 1] in value_flags):
            return word.rstrip(")")
    return ""


def _prog_one(guard_core, words):
    """`program` or `program:operand` for the command words[0] with its arguments, "" for a command that is not named."""
    word = words[0]
    if "=" in word or PROG_REDIRECT.match(word):
        return ""
    program = guard_core.basename(word).rstrip(")`")
    program = re.sub(r"\.(exe|cmd|bat)$", "", program)
    if program in PROG_SKIP + guard_core.CD_WORDS + guard_core.POP_WORDS or not re.search(r"[A-Za-z0-9]", program):
        return ""
    args = words[1:]
    args = args[:next((at for at, arg in enumerate(args) if PROG_REDIRECT.match(arg)), len(args))]
    if program == "xcrun" and "xcodebuild" in args:
        program, args = "xcodebuild", args[args.index("xcodebuild") + 1:]
    family = "python" if re.fullmatch(guard_core.PYTHON_WORDS + "[tw]?", program) else program
    if family in PROG_RUNNERS or family in guard_core.INLINE_SCRIPT_SHELLS:
        operand = _prog_script(family, args)
    elif program == "make":
        operand = _prog_target(args)
    elif program in ("npm", "pnpm", "yarn", "bun"):
        operand = _prog_package(args)
    elif program in ("xcodebuild", "swift", "cargo", "go"):
        value_flags = frozenset()
        if program == "xcodebuild":
            import guard_simulator
            value_flags = guard_simulator.SIM_ROUTE_VALUE_FLAGS
        operand = _prog_action(args, value_flags)
    else:
        operand = ""
    return _prog_clean(program) + (":" + operand if operand else "")


def _prog_open(word):
    """True for an assignment whose `(`, `$(` or backtick is still open: the words after it are its value."""
    return PROG_ASSIGNMENT.match(word) and (word.count("(") > word.count(")") or word.count("`") % 2 == 1)


def _prog_names(guard_core, text, depth):
    """The name of each command in the shell text TEXT, in order, or None when a part of it cannot be read. The walk is the outer
    guard's (hooks/guard_core.py): segments, the command word past wrappers, and the text a shell is handed (`nested_script`)."""
    names = []
    for segment in guard_core.split_segments(text):
        tokens = guard_core.segment_tokens(segment)
        if tokens is None:
            return None
        if any(_prog_open(word) for word in tokens):
            joined = []
            for word in tokens:  # `KEY=$(echo VALUE)` is one word, so VALUE is never read as a program
                if joined and _prog_open(joined[-1]):
                    joined[-1] += " " + word
                else:
                    joined.append(word)
            tokens = joined
        starts = guard_core.command_indexes(tokens)
        whole = guard_core.nested_script(tokens)  # asked of the whole segment too: `env -S STRING` has no command word
        for at in starts or ([0] if whole else []):
            script = whole if at == (starts[0] if starts else 0) else guard_core.nested_script(tokens[at:])
            inner = None
            if script and depth < PROG_DEPTH:
                if "<<" in script:  # a heredoc body is data, never a command
                    script = type(script)(guard_core._strip_heredoc_bodies_unconditionally(script))
                inner = _prog_names(guard_core, script, depth + 1)
            if inner is not None:
                names += inner
            elif tokens:
                name = _prog_one(guard_core, tokens[at:])
                names += [name] if name else []
    return names


def prog_name(cmd):
    """What the run of CMD (an argv list) was, for the log: each program's file name and, for the few kinds named above, its script, module,
    target or action word. No other argument. Starts no process, writes no file and never raises: a fault gives `-`."""
    try:
        import guard_core
        names = _prog_names(guard_core, shlex.join(cmd), 0) or []
        if len(names) > PROG_COMMANDS:
            names = names[:PROG_COMMANDS] + ["+%d" % (len(names) - PROG_COMMANDS)]
        return ",".join(names)[:PROG_BYTES] or "-"  # every part is ASCII, so a character is a byte
    except Exception:  # the log line matters more than the name
        return "-"


def log_line(slot, waited, kind, code, work, cost, cmd=()):
    cpu = "-" if cost["cpu"] is None else "%.2f" % cost["cpu"]
    return "t=%s slot=%s waited=%d kind=%s exit=%d work=%s cpu_s=%s wall_s=%.2f%s prog=%s\n" % (
        now_utc(), slot or "-", waited, kind, code, work, cpu, cost["wall"], " cpu_src=%s" % cost["src"] if cost["src"] else "",
        prog_name(cmd))


def write_log(slot, waited, kind, code, work="compile", cost=NO_COST, cmd=()):
    """Append this run's line and keep the last LOG_MAX lines. A log that cannot be written never changes the run's exit."""
    line = log_line(slot, waited, kind, code, work, cost, cmd)
    try:
        path = log_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        # O_BINARY: Windows would otherwise turn each \n into \r\n under the descriptor.
        fd = os.open(path, os.O_RDWR | os.O_CREAT | getattr(os, "O_BINARY", 0), 0o644)
        try:
            locked = lock_log(fd)
            with os.fdopen(os.dup(fd), "r+", encoding="utf-8", newline="\n") as handle:
                lines = handle.read().splitlines(keepends=True)
                if len(lines) < LOG_MAX:
                    handle.seek(0, os.SEEK_END)
                    handle.write(line)
                else:
                    handle.seek(0)
                    handle.write("".join(lines[len(lines) - LOG_MAX + 1:]) + line)
                    handle.truncate()
            if locked:
                unlock_log(fd)
        finally:
            os.close(fd)
    except (OSError, ImportError):
        pass


def totals_line(title, runs):
    """One `waits` line for RUNS, each (cpu_s, wall_s, floor) as the log wrote them."""
    cpu_total, cores = 0.0, []
    for cpu, wall, floor in runs:
        if floor:
            continue
        if re.fullmatch(r"[0-9]+(\.[0-9]+)?", cpu):
            cpu_total += float(cpu)
            if re.fullmatch(r"[0-9]+(\.[0-9]+)?", wall) and float(wall) > 0:
                cores.append(float(cpu) / float(wall))
    floors = sum(1 for _, _, floor in runs if floor)
    return "%s: runs %d, CPU %.1f s, median cores %s, max cores %s%s" % (
        title, len(runs), cpu_total, "%.2f" % statistics.median(cores) if cores else "-", "%.2f" % max(cores) if cores else "-",
        ", floor runs %d (not in the CPU or cores)" % floors if floors else "")


def cmd_waits():
    waited, skipped, no_slot, to_ci, work, progs = [], 0, 0, 0, {}, {}
    try:
        with open(log_path(), encoding="utf-8") as handle:
            for line in handle:
                found = re.search(r"\bwaited=(\d+) kind=(\w+)", line)
                if not found:
                    continue
                if found.group(2) == "ci":  # refused to CI: it never ran and never waited
                    to_ci += 1
                    continue
                if found.group(2) == "skip":
                    skipped += 1
                elif found.group(2) == "noslot":
                    no_slot += 1
                else:
                    waited.append(int(found.group(1)))
                label = re.search(r"\bwork=([\w.-]+) cpu_s=(\S+) wall_s=(\S+)", line)
                if label:
                    floor = re.search(r"\bcpu_src=floor\b", line) is not None
                    run = (*label.groups()[1:], floor)
                    work.setdefault(label.group(1), []).append(run)
                    prog = re.search(r"\bprog=(\S+)", line)
                    if prog:
                        progs.setdefault(prog.group(1), []).append(run)
    except OSError:
        pass
    print("runs: %d" % len(waited))
    print("runs that waited: %d" % sum(1 for w in waited if w > 0))
    print("median wait: %s s" % ("%g" % statistics.median(waited) if waited else "0"))
    print("longest wait: %d s" % (max(waited) if waited else 0))
    print("skipped (no queue on this host): %d" % skipped)
    if no_slot:
        print("ran with no slot (no compile): %d" % no_slot)
    if to_ci:
        print("refused to CI (busy machine): %d" % to_ci)
    for kind, totals in (("work", work), ("prog", progs)):
        for name in sorted(totals):
            print(totals_line("%s %s" % (kind, name), totals[name]))
    return 0


# ---------------------------------------------------------------- the stores

def local_bare(repo_dir, remote):
    """The bare repo directory a store lives in when the store is a local path (remote `.` in a bare repo, or a remote that is a path to
    one), else None: only such a store has a `.lock` this run can read and a gc it can run."""
    base = repo_dir if remote == "." else os.path.join(repo_dir, remote)
    if all(os.path.exists(os.path.join(base, name)) for name in ("HEAD", "objects", "refs")) and not os.path.exists(os.path.join(base, ".git")):
        return base
    return None


def init_store(path):
    """The first use of the default store: a plain `git init --bare` with receive.autogc off (no run's push may start a gc) and gc.packRefs
    off (a gc takes no packed-refs lock). git's own gc.auto and gc.pruneExpire decide when a give back's `gc --auto` does work. A failure,
    such as a second first run that lost the init race, is an unread store for this one run."""
    import lease
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        steps = [(os.path.dirname(path), ["init", "-q", "--bare", path]), (path, ["config", "gc.packRefs", "false"]),
                 (path, ["config", "receive.autogc", "false"])]
        for repo, args in steps:
            code, out, err = lease._git(repo, args, lease.PUSH_TIMEOUT_S)
            if code:
                raise StoreUnread("cannot set up the local store %s: %s" % (path, err or out))
    except (OSError, lease.Unknown) as err:
        raise StoreUnread("cannot set up the local store %s: %s" % (path, err)) from None


def default_store():
    """The default store: the lease family in a local bare repo, ${CLAUDE_CONFIG_DIR:-~/.claude}/state/compile-queue.git, which is its own
    --repo-dir with remote `.` (nothing is pushed anywhere). It is made on first use."""
    path = os.path.join(state_dir(), "compile-queue.git")
    if not os.path.isfile(os.path.join(path, "HEAD")):
        init_store(path)
    return GitStore(path, ".")


class GitStore:
    """The lease family on a git remote (hooks/lease.py): a cell is the ref lease/<cell>. The cells stay a fixed set per host, since a lease
    ref is never deleted."""
    poll_s = GIT_POLL_S

    def __init__(self, repo_dir, remote):
        import lease
        self.lease, self.repo, self.remote = lease, repo_dir, remote
        self.bare = local_bare(repo_dir, remote)
        self.mine = {}  # cell -> the sha of the record this run pushed, so its give back needs no read

    def lock_verdict(self, name):
        """A push refused with the cell's ref unmoved: look for the `.lock` of a writer in the local bare repo. A young one is a writer
        at work, so the store reads as unread (StoreUnread). One older than PUSH_TIMEOUT_S is taken as a dead writer's leftover (receive-pack removes
        its own, and the push timeout kills only the client; the margin is unmeasured): it is renamed away, and only the run whose rename won deletes it,
        and only if the moved file is the one first seen (a young lock swapped in between goes back). -> True when
        the take is to be tried again, False when no lock explains the refusal."""
        if not self.bare:
            return False
        lock = os.path.join(self.bare, "refs", "heads", "lease", name + ".lock")
        try:
            seen = os.stat(lock)
        except OSError:
            return False
        age = time.time() - seen.st_mtime
        if age <= self.lease.PUSH_TIMEOUT_S:
            raise Locked("another writer holds the lock on %s" % name)
        moved = os.path.join(self.bare, "%s.stale.%d.%s" % (name, os.getpid(), os.urandom(4).hex()))  # outside refs/: no ref read sees it
        try:
            os.rename(lock, moved)
        except FileNotFoundError:
            return True  # another run's rename won, or the writer finished
        except OSError as err:
            raise StoreUnread("cannot clear the stale lock on %s: %s" % (name, err.strerror)) from None
        # The stat and the rename are two steps: a run may have deleted the stale lock and a writer made a young one at the path between
        # them. Delete only the file that was stale; a different one goes back, or stays where it is when the rename back fails.
        try:
            now = os.stat(moved)
        except OSError:
            return True
        same = now.st_mtime_ns == seen.st_mtime_ns and now.st_size == seen.st_size
        if same and seen.st_ino:  # st_ino may be 0 on Windows: mtime and size only
            same = (now.st_ino, now.st_dev) == (seen.st_ino, seen.st_dev)
        if same:
            with contextlib.suppress(OSError):
                os.remove(moved)
            return True
        with contextlib.suppress(OSError):
            os.rename(moved, lock)
        return True

    def gc_after_give(self):
        """After a give back, a local bare store runs `git gc --auto`: git's own thresholds (gc.auto, gc.pruneExpire) decide whether it does
        any work. gc.autoDetach is false on the command line, so the gc ends before this run does (git's default forks it to the background
        where the system can, which would leave a daemon). No timeout: a hang costs only this run's exit, after its slot is given back.
        Never raises."""
        if not self.bare:
            return
        with contextlib.suppress(OSError, subprocess.SubprocessError):
            _nowindow.run(["git", "-c", "gc.autoDetach=false", "gc", "--auto"], cwd=self.bare, capture_output=True)

    def read(self, host):
        lease = self.lease
        try:
            cells = {}
            for name, sha in lease.listed(self.repo, self.remote, cell_name(host, "")).items():
                record = lease.record_of(self.repo, self.remote, name, sha)
                fields = record.fields
                entry = None
                if not record.released and fields.get("holder"):
                    entry = {"holder": fields["holder"], "pid": fields.get("pid"), "start": fields.get("start"),
                             "at": fields.get("at"), "seq": int(fields.get("seq") or 0)}
                    entry["pid"] = int(entry["pid"]) if re.fullmatch(r"[0-9]+", entry["pid"] or "") else None
                    for key in ("free", "lifted", "browser"):
                        if fields.get(key):
                            entry[key] = 1
                    for key in ("began", "prog"):
                        if fields.get(key):
                            entry[key] = fields[key]
                cells[name] = Cell(entry, record.sha)
            return cells
        except lease.Unknown as err:
            raise StoreUnread(str(err)) from None

    def take(self, name, entry, token):
        lines = ["lease " + name] + ["%s: %s" % (key, entry[key]) for key in ("holder", "pid", "start", "at", "seq", "free", "lifted", "browser", "began", "prog")
                                     if key in entry]
        while True:
            try:
                sha = self.lease.put(self.repo, self.remote, name, token or "", "\n".join(lines))
            except self.lease.Refused as err:
                if self.lock_verdict(name):
                    continue  # a stale lock was cleared, or its writer finished: no run won the cell, so push again at once
                raise Refused(str(err)) from None
            except self.lease.Unknown as err:
                raise StoreUnread(str(err)) from None
            break
        if sha:
            self.mine[name] = sha
        return bool(sha)

    def give(self, name, holder):
        if name not in self.mine:
            return
        try:
            self.lease.release(self.repo, self.remote, name, self.mine.pop(name))
        except self.lease.Unknown as err:
            say("could not give back %s (%s); the next take recovers it, as its holder is dead by then" % (name, err))


# ---------------------------------------------------------------- the queue

Grant = namedtuple("Grant", "slot kind")


class Timeout(Exception):
    def __init__(self, text):
        super().__init__(text)
        self.text = text


def holders_text(cells, slot_names):
    parts = []
    for name in slot_names:
        cell = cells.get(name)
        if cell and cell.entry:
            parts.append("%s held by pid %s" % (name, cell.entry.get("pid")))
    return "; ".join(parts) or "no holder could be read"


def push_offer():
    """The brake's offer of a push to CI (hooks/guard_load_brake.py CPU_PUSH_OFFER), as the end of a wait line; '' when the brake faults."""
    try:
        import guard_load_brake
        return ". " + guard_load_brake.CPU_PUSH_OFFER
    except Exception:  # the brake's rule: a fault in the brake changes no wait
        return ""


def memory_hold(free):
    """The brake's hold at the slot line (hooks/guard_load_brake.py MemoryHold), or None when the brake faults: it holds nothing."""
    try:
        import guard_load_brake
        return guard_load_brake.MemoryHold("compile-queue", read=read_memory_critical, free=free)
    except Exception:
        return None


def waits_for_simulator(pid):
    """True while a live entry of sim-lease's queue is `pid` or a process below it: that build has not started. False when the queue
    cannot be read."""
    try:
        waiting = {entry["pid"] for entry in _nowindow.load_sim_lease().live_waiters()}
        return bool(waiting) and (pid in waiting or bool(waiting.intersection(_nowindow.descendants(pid))))
    except Exception:
        return False


def start_hold():
    """The brake's start hold (hooks/guard_load_brake.py StartHold), or None where it holds nothing: any platform but a Mac, a run
    that stands in the 5-minute load with no 1-minute stand-in, and a fault in the brake. Each stand-in is read at each poll."""
    new, old = (os.environ.get(name) for name in ("COMPILE_QUEUE_NEW_LOAD_PER_CPU", "COMPILE_QUEUE_LOAD_PER_CPU"))
    if old and not new:
        return None
    try:
        import guard_load_brake
        read, platform = cpu_stand_ins()
        if guard_load_brake.cpu_platform(platform) != "darwin":
            return None
        read_new = (lambda: float(os.environ["COMPILE_QUEUE_NEW_LOAD_PER_CPU"])) if new else None
        return guard_load_brake.StartHold("compile-queue", alive, waits_for_simulator, read=read, read_new=read_new)
    except Exception:
        return None


def last_start(cells, host, own):
    """(the start cell's name, the sha a write must still find, the record of another run's last build start or None). The start cell
    holds one record per host, of the last build start. `own` names the holders that are this run."""
    name = cell_name(host, "start")
    cell = cells.get(name, Cell(None, None))
    return name, cell.token, cell.entry if cell.entry and cell.entry.get("holder") not in own else None


def claim_start(store, name, token, entry, cmd):
    """Write this run's start into the start cell over the record it read, so two runs that ask at once start one at a time.
    -> False when another run is writing or wrote first. True on a refused push: the start then holds nobody."""
    record = {key: entry[key] for key in ("holder", "pid", "start", "at")}
    record.update(began=repr(time.time()), prog=prog_name(cmd))
    try:
        return store.take(name, record, token)
    except Locked:
        return False
    except Refused:
        return True


def nested_start(args, cmd, held, wait_s):
    """A simulator build inside a run that holds slot `held` takes no slot, but it is a build start: it waits for the last one, then
    writes its own. The outer run's start does not hold it. An unread or refusing store holds nothing. Raises Timeout past wait_s."""
    start = start_hold()
    if start is None:
        return
    deadline = time.monotonic() + wait_s
    lifted = False
    try:
        store = (GitStore(args.repo_dir or os.getcwd(), args.remote or "origin") if (args.repo_dir or args.remote)
                 else default_store())
        host = host_hash()
        entry = run_entry(host)
        while True:
            cells = store.read(host)
            outer = cells.get(held)
            if outer and outer.entry:  # the start is the outer run's: it holds none of that run's later simulator builds
                entry["holder"] = outer.entry.get("holder")
            name, token, last = last_start(cells, host, {entry["holder"]})
            stopped = not lifted and last is not None and start.stops(last)
            if stopped:
                lifted = start.lift()
            if stopped and not lifted:
                start.tell()
            elif claim_start(store, name, token, entry, cmd):
                return
            if time.monotonic() >= deadline:
                raise Timeout(start.why if stopped else "another run was writing its build start")
            time.sleep(max(0.0, min(store.poll_s, deadline - time.monotonic())))
    except (StoreUnread, Refused) as err:
        say("the store cannot be read (%s); starting with no hold" % " ".join(str(err).split()))


def run_entry(host):
    """This run's record for a cell of the store."""
    start = start_time(os.getpid())
    return {"holder": "run-%s-%d-%s" % (host, os.getpid(), hashlib.sha1(start.encode("utf-8")).hexdigest()[:6]),
            "pid": os.getpid(), "start": start, "at": now_utc()}


BROWSER_SLOTS_ROW = "browser-slots"   # the row of hooks/limits.json: the most browser runs that hold a slot at once


def _browser_slots():
    import limits
    return int(limits.limit(BROWSER_SLOTS_ROW))


def browser_only(cmd):
    """True when CMD starts a browser and is no build or test: it then records no build start, waits for none, and counts
    against BROWSER_SLOTS_ROW. A command that cannot be read is not one."""
    try:
        import guard_browser
        import guard_core
        import guard_stream
        text = shlex.join(cmd)
        return bool(guard_browser.browser_run_hit(text, os.getcwd(), exempt=False)) and not guard_stream.queue_required_hits(
            guard_core.split_segments(text))
    except Exception:
        return False


def browser_holders(cells, slot_names, own):
    """How many slots another live browser run holds."""
    held = (cells[n].entry for n in slot_names if n in cells and cells[n].entry)
    return sum(1 for one in held if one.get("browser") and one.get("holder") != own and alive(one))


def acquire(store, host, nslots, entry, wait_s, lifted=False, booted=False, cmd=()):
    """Take a slot for `entry`, in the order runs arrived, save that a run memory or the start hold does not hold (`lifted`: the
    owner's grant; `booted`, memory only: its own sim-test booted the simulator) passes the runs that one holds. A slot is taken only
    after `cmd`'s start is written (claim_start). -> Grant. Raises Timeout past wait_s, Refused, StoreUnread, Stopped."""
    deadline = time.monotonic() + wait_s
    slot_names = [cell_name(host, str(n)) for n in range(1, nslots + 1)]
    waiter_names = [cell_name(host, "w%d" % k) for k in range(1, WAITER_CELLS + 1)]
    ticket, my_key, told, marked = None, None, set(), {}
    hold, start = memory_hold(lifted or booted), start_hold()
    browser, most = browser_only(cmd), 0
    if browser:
        most = _browser_slots()
        entry = dict(entry, browser=1)
        if start:
            start.builds = False   # it keeps the load re-check, and waits for no build's load to show
    others = start_hold() if browser else None   # what holds a build, which a browser run passes
    try:
        while True:
            cells = store.read(host)
            holding, held = hold.poll() if hold else (False, False)
            lifted = lifted or bool(hold and hold.free and not booted)
            start_name, start_token, last = last_start(cells, host, {entry["holder"]})
            stopped = bool(start) and last is not None and start.stops(last)
            if stopped and not lifted and start.lift():
                lifted = True
                if hold:
                    hold.free = True
            waiting_start = stopped and not lifted
            builds_held = bool(others) and last is not None and others.stops(last)
            if waiting_start:
                start.tell()
            free = bool(hold and hold.free)
            flags = dict(({"free": 1} if free else {}), **({"lifted": 1} if lifted else {}))
            # A lift that came after the ticket was filed goes onto it, so that other lifted runs see it is not held.
            cell = cells.get(ticket) if ticket else None
            if cell and flags != marked and store.take(ticket, dict(entry, seq=my_key[0], **flags), cell.token):
                marked = flags
            ahead = False  # a live ticket of an earlier run: it, not this run, takes the next free slot
            slot_holders = {cells[n].entry.get("holder") for n in slot_names if n in cells and cells[n].entry}
            for name in waiter_names:
                cell = cells.get(name)
                # A run that holds a slot is no longer waiting: its ticket is a leftover of a give back that failed.
                if not cell or not cell.entry or cell.entry.get("holder") == entry["holder"] or cell.entry.get("holder") in slot_holders:
                    continue
                theirs = (cell.entry.get("seq") or 0, cell.entry["holder"])
                if holding and free and not cell.entry.get("free"):
                    continue  # memory holds that run, not this one
                if (stopped and lifted or builds_held and not cell.entry.get("browser")) and not cell.entry.get("lifted"):
                    continue  # the start hold holds that run, not this one
                if cell.entry.get("browser") and not browser and browser_holders(cells, slot_names, entry["holder"]) >= _browser_slots():
                    continue  # the browser cap holds that run, not this one
                if (my_key is None or theirs < my_key) and alive(cell.entry):
                    ahead = True
                    break
            raced = False  # another run holds the start cell or wrote it first
            capped = browser and browser_holders(cells, slot_names, entry["holder"]) >= most
            if not ahead and not held and not waiting_start and not capped:
                claimed = False
                for name in slot_names:
                    cell = cells.get(name, Cell(None, None))
                    dead = cell.entry is not None and not alive(cell.entry)
                    if cell.entry is not None and not dead:
                        continue
                    if start and not browser and not claimed:
                        claimed = claim_start(store, start_name, start_token, entry, cmd)
                        if not claimed:
                            raced = True
                            break  # another run is starting: judge its start at the next read
                    if store.take(name, {k: v for k, v in entry.items() if k != "seq"}, cell.token):
                        # Two browser runs can take two slots from one read. The later taker sees the earlier and gives back.
                        if browser and browser_holders(store.read(host), slot_names, entry["holder"]) >= most:
                            store.give(name, entry["holder"])
                            break
                        return Grant(name, "takeover" if dead else "taken")
                    # Lost: another run took this cell first. Try the next free or dead cell of the same read; when every one is lost,
                    # fall through to the ticket and the wait as any waiter does, and read again after the store's poll.
            if time.monotonic() >= deadline:
                why = hold.why + "; " if held else ""
                if waiting_start:
                    why += "waited for %s; " % start.waited
                raise Timeout(why + ("another run was writing its build start" if raced else holders_text(cells, slot_names)))
            if ticket is None:
                seq = time.time_ns()
                for name in waiter_names:
                    cell = cells.get(name, Cell(None, None))
                    mine = dict(entry, seq=seq, **flags)
                    if (cell.entry is None or not alive(cell.entry)) and store.take(name, mine, cell.token):
                        ticket, my_key, marked = name, (seq, entry["holder"]), flags
                        break
            line = "start" if raced else "slot"
            if line not in told and not held and not waiting_start:  # a held run has said its own line
                told.add(line)
                unheld = [n for n in slot_names if cells.get(n, Cell(None, None)).entry is None or not alive(cells[n].entry)]
                why = ("%d browser runs hold slots, the most at once (%s)" % (most, holders_text(cells, slot_names)) if capped else
                       "another run is writing its build start, which is read again" if raced else
                       "every slot is held (%s)" % holders_text(cells, slot_names) if not unheld else
                       "an earlier waiter takes the next free slot first (%d of %d slots free; %s)" % (
                           len(unheld), len(slot_names), holders_text(cells, slot_names)))
                print("waiting: %s%s%s" % (why, "" if ticket else "; no ticket free, waiting unqueued", push_offer()), file=sys.stderr, flush=True)
            time.sleep(max(0.0, min(store.poll_s, deadline - time.monotonic())))
    finally:
        if ticket is not None:
            try:
                store.give(ticket, entry["holder"])
            except (StoreUnread, Refused):
                pass  # a ticket of a dead run is ignored by the next one


# ---------------------------------------------------------------- running CMD

_child = {"proc": None, "got": 0, "kill_at": None, "busy": False, "reached": [], "starting": False}


def _signal_child(proc, sig):
    """Send `sig` to CMD and, where POSIX parent links can be read, to each descendant found by one read of the process list: a stop to the
    run would leave a grandchild such as xcodebuild running. The pids a TERM reached stay in _child["reached"], so the KILL after the grace reaches them even
    when their parent has gone. Windows keeps Popen's terminate and kill: its tree kill (taskkill /F) has no grace."""
    if hasattr(os, "killpg"):
        _child["reached"] = _nowindow.kill_tree(proc, sig, _child["reached"])
    elif sig == getattr(signal, "SIGKILL", None):
        proc.kill()
    else:
        proc.terminate()


def _on_signal(signum, _frame):
    if _child["busy"]:
        return
    _child["got"] = signum
    proc = _child["proc"]
    if proc is None:
        if _child["starting"]:
            return  # Popen is starting the child: run_cmd holds the stop, and ends the child once it has it
        raise Stopped(signum)
    if _child["kill_at"] is None:
        _child["kill_at"] = time.monotonic() + KILL_GRACE_S
        with contextlib.suppress(OSError):
            _signal_child(proc, signal.SIGTERM)  # TERM, whatever signal reached the run: a child may have inherited an ignored INT


@contextlib.contextmanager
def handling_signals():
    """INT, TERM and HUP end the run through its `finally`, which gives the slot back; the old handlers return with the run."""
    old = {}
    _child.update(proc=None, got=0, kill_at=None, busy=False, reached=[], starting=False)
    for sig in STOP_SIGNALS:
        with contextlib.suppress(ValueError, OSError):  # not the main thread: nothing to install
            old[sig] = signal.signal(sig, _on_signal)
    try:
        yield
    finally:
        _child["busy"] = True
        for sig, handler in old.items():
            signal.signal(sig, handler)


class CpuMeter:
    """The CPU seconds of CMD and its whole process tree, timed around CMD alone. `open` before the start, `started(proc)` after it,
    `look` on each tick of the wait, `close` after the wait -> {"cpu": seconds or None, "wall": seconds, "src": "", "job", "child" or "floor"}.
    POSIX: getrusage(RUSAGE_CHILDREN) before and after, which counts each child this run waited for, grandchildren included.
    Windows: this process joins a Job Object before CMD starts, so CMD's tree is in the job; the CPU is the job's accounting total over the
    window minus this process's own GetProcessTimes over the window. A launcher such as the WindowsApps `python3` alias starts its program
    outside every job, even when the shell that ran it is in the job, so the job total misses that program. `look` reads the process list on
    each tick and follows CMD's descendants by parent pid; it holds each one outside the job, and `close` adds its CPU. src is then `floor`:
    a lower bound, since a program that started and ended between two looks was not seen. src is `child`, the direct child's
    GetProcessTimes, when the join failed or CMD itself is outside the job. None when no read worked."""

    TICK_S = 0.25  # the wait's tick on Windows, where `look` has work to do

    def __init__(self):
        self.job = self.child = self.api = None
        self.start_wall = self.before = None
        self.tree = {}  # pid -> (handle, outside the job) for CMD and each live descendant seen; a held handle keeps its pid from reuse
        self.root_pid = None
        self.escaped = False  # a descendant outside the job was seen
        self.extra = 0.0  # the CPU of the descendants outside the job that have ended

    def open(self):
        if on_windows():
            with contextlib.suppress(Exception):  # no job: the child's own times stand in
                self.api = _WinTimes()
                self.job = self.api.join_new_job()
            self.before = self.windows_total()
        else:
            self.before = self.children_cpu()
        self.start_wall = time.monotonic()

    def started(self, proc):
        if self.api is not None:
            with contextlib.suppress(Exception):
                self.child = self.api.open_process(proc.pid)  # held until `close`: the pid cannot be reused meanwhile
                if self.job is not None:
                    self.root_pid = proc.pid
                    self.tree[proc.pid] = (self.child, False)

    def look(self):
        """Adopt each new descendant of CMD and settle each that ended. A failed look loses a sample, never the run."""
        if self.root_pid is not None:
            with contextlib.suppress(Exception):
                self.follow()

    def follow(self):
        for pid in [pid for pid, (handle, _) in self.tree.items() if not self.api.alive(handle)]:
            self.settle(pid)
        parents = self.api.parent_pids()
        grew = True
        while grew:  # a grandchild is found in the same look as its parent
            grew = False
            for pid, parent in parents.items():
                if parent in self.tree and pid not in self.tree:
                    grew = self.adopt(pid) or grew

    def adopt(self, pid):
        try:
            handle = self.api.open_process(pid)
        except OSError:  # a protected or just ended process: neither counted nor followed
            return False
        try:
            outside = not self.api.in_job(handle, self.job)
        except OSError:
            self.api.close(handle)
            return False
        self.tree[pid] = (handle, outside)
        self.escaped = self.escaped or outside
        return True

    def settle(self, pid):
        """A descendant ended: its CPU joins the extra when it ran outside the job. CMD's own handle is closed by `close`."""
        handle, outside = self.tree.pop(pid)
        if pid != self.root_pid:
            if outside:
                self.extra += self.api.process_cpu(handle)
            self.api.close(handle)

    def close(self):
        wall = time.monotonic() - self.start_wall
        cpu, src = None, ""
        try:
            if on_windows():
                after = self.windows_total()
                if after is not None and self.before is not None and self.child_in_job() is not False:
                    cpu, src = max(0.0, after - self.before), "job"
                if cpu is None and self.api is not None and self.child is not None:
                    cpu, src = self.api.process_cpu(self.child), "child"
                if cpu is not None and self.escaped:
                    cpu, src = cpu + self.extra + self.live_outside_cpu(), "floor"
            else:
                cpu = max(0.0, self.children_cpu() - self.before)
        except Exception:  # a failed read leaves cpu_s unset; it never changes the run
            cpu = None
        if self.api is not None:
            self.api.close(self.job, self.child, *[handle for pid, (handle, _) in self.tree.items() if pid != self.root_pid])
        return {"cpu": cpu, "wall": wall, "src": src if cpu is not None else ""}

    def live_outside_cpu(self):
        """The CPU of each descendant outside the job that `look` has not settled."""
        return sum(self.api.process_cpu(handle) for pid, (handle, outside) in self.tree.items() if outside and pid != self.root_pid)

    def child_in_job(self):
        """True or False once CMD's handle and the job are known, else None."""
        if self.job is None or self.child is None:
            return None
        try:
            return self.api.in_job(self.child, self.job)
        except Exception:
            return None

    def windows_total(self):
        """Job CPU minus this process's own CPU, now. None when there is no job or a read failed."""
        if self.job is None:
            return None
        try:
            return self.api.job_cpu(self.job) - self.api.process_cpu(self.api.current)
        except Exception:
            return None

    @staticmethod
    def children_cpu():
        import resource
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        return usage.ru_utime + usage.ru_stime


class _WinTimes:
    """The few kernel32 calls CpuMeter needs on Windows (ctypes, no process start). Handles are typed, so none is cut to 32 bits."""

    def __init__(self):
        import ctypes
        from ctypes import wintypes
        self.ctypes, self.wintypes = ctypes, wintypes
        k = self.k = ctypes.WinDLL("kernel32", use_last_error=True)
        H, D, B = wintypes.HANDLE, wintypes.DWORD, wintypes.BOOL
        k.GetCurrentProcess.restype = H
        k.CreateJobObjectW.argtypes, k.CreateJobObjectW.restype = [ctypes.c_void_p, wintypes.LPCWSTR], H
        k.AssignProcessToJobObject.argtypes, k.AssignProcessToJobObject.restype = [H, H], B
        k.QueryInformationJobObject.argtypes = [H, ctypes.c_int, ctypes.c_void_p, D, ctypes.c_void_p]
        k.QueryInformationJobObject.restype = B
        k.OpenProcess.argtypes, k.OpenProcess.restype = [D, B, D], H
        k.GetProcessTimes.argtypes, k.GetProcessTimes.restype = [H, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p], B
        k.IsProcessInJob.argtypes, k.IsProcessInJob.restype = [H, H, ctypes.POINTER(B)], B
        k.CloseHandle.argtypes = [H]
        k.GetExitCodeProcess.argtypes, k.GetExitCodeProcess.restype = [H, ctypes.POINTER(D)], B
        k.CreateToolhelp32Snapshot.argtypes, k.CreateToolhelp32Snapshot.restype = [D, D], H
        k.Process32FirstW.argtypes = k.Process32NextW.argtypes = [H, ctypes.c_void_p]
        k.Process32FirstW.restype = k.Process32NextW.restype = B
        self.current = k.GetCurrentProcess()

        class ProcessEntry(ctypes.Structure):  # PROCESSENTRY32W
            _fields_ = [("dwSize", D), ("cntUsage", D), ("th32ProcessID", D), ("th32DefaultHeapID", ctypes.c_size_t),
                        ("th32ModuleID", D), ("cntThreads", D), ("th32ParentProcessID", D), ("pcPriClassBase", ctypes.c_long),
                        ("dwFlags", D), ("szExeFile", wintypes.WCHAR * 260)]
        self.ProcessEntry = ProcessEntry

        class JobBasicAccounting(ctypes.Structure):  # JOBOBJECT_BASIC_ACCOUNTING_INFORMATION
            _fields_ = [("TotalUserTime", ctypes.c_longlong), ("TotalKernelTime", ctypes.c_longlong),
                        ("ThisPeriodTotalUserTime", ctypes.c_longlong), ("ThisPeriodTotalKernelTime", ctypes.c_longlong),
                        ("TotalPageFaultCount", D), ("TotalProcesses", D), ("ActiveProcesses", D), ("TotalTerminatedProcesses", D)]
        self.JobBasicAccounting = JobBasicAccounting

    def join_new_job(self):
        """A new Job Object that this process has joined. Raises OSError when it cannot, e.g. an outer job that forbids a nested one."""
        job = self.k.CreateJobObjectW(None, None)
        if not job:
            raise self.ctypes.WinError(self.ctypes.get_last_error())
        if not self.k.AssignProcessToJobObject(job, self.current):
            error = self.ctypes.get_last_error()
            self.k.CloseHandle(job)
            raise self.ctypes.WinError(error)
        return job

    def job_cpu(self, job):
        info = self.JobBasicAccounting()
        if not self.k.QueryInformationJobObject(job, 1, self.ctypes.byref(info), self.ctypes.sizeof(info), None):  # 1: BasicAccountingInformation
            raise self.ctypes.WinError(self.ctypes.get_last_error())
        return (info.TotalUserTime + info.TotalKernelTime) / 1e7  # 100 ns ticks

    def in_job(self, process, job):
        result = self.wintypes.BOOL()
        if not self.k.IsProcessInJob(process, job, self.ctypes.byref(result)):
            raise self.ctypes.WinError(self.ctypes.get_last_error())
        return bool(result.value)

    def parent_pids(self):
        """{pid: parent pid} for every process, from one Toolhelp snapshot (TH32CS_SNAPPROCESS)."""
        snapshot = self.k.CreateToolhelp32Snapshot(2, 0)
        if not snapshot or snapshot == self.wintypes.HANDLE(-1).value:  # INVALID_HANDLE_VALUE
            raise self.ctypes.WinError(self.ctypes.get_last_error())
        found = {}
        try:
            entry = self.ProcessEntry()
            entry.dwSize = self.ctypes.sizeof(entry)
            more = self.k.Process32FirstW(snapshot, self.ctypes.byref(entry))
            while more:
                found[entry.th32ProcessID] = entry.th32ParentProcessID
                more = self.k.Process32NextW(snapshot, self.ctypes.byref(entry))
        finally:
            self.k.CloseHandle(snapshot)
        return found

    def alive(self, handle):
        code = self.wintypes.DWORD()
        if not self.k.GetExitCodeProcess(handle, self.ctypes.byref(code)):
            raise self.ctypes.WinError(self.ctypes.get_last_error())
        return code.value == 259  # STILL_ACTIVE

    def open_process(self, pid):
        handle = self.k.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            raise self.ctypes.WinError(self.ctypes.get_last_error())
        return handle

    def process_cpu(self, handle):
        times = [self.wintypes.FILETIME() for _ in range(4)]  # creation, exit, kernel, user
        if not self.k.GetProcessTimes(handle, *[self.ctypes.byref(t) for t in times]):
            raise self.ctypes.WinError(self.ctypes.get_last_error())
        ticks = lambda t: (t.dwHighDateTime << 32) | t.dwLowDateTime  # noqa: E731
        return (ticks(times[2]) + ticks(times[3])) / 1e7

    def close(self, *handles):
        for handle in handles:
            if handle:
                self.k.CloseHandle(handle)


def _put(data, drain):
    """Writes `data` to fd 1 and returns what is left: empty, unless the pipe is non-blocking and full, which is a slow reader and no
    broken pipe. With `drain` it waits for the reader instead, until a stop signal is taken. Another OSError is the caller's."""
    while data:
        try:
            data = data[os.write(1, data):]
        except BlockingIOError:
            if not drain or _child["got"]:
                break
            if on_windows():  # select takes sockets only there
                time.sleep(0.05)  # time-pinned-ok: how often a full pipe is retried; it stops no run
            else:
                select.select([], [1], [], 0.5)
    return data


def _say_on_stdout(text):
    """A stop's own lines, past a full non-blocking pipe. A reader that is gone loses them."""
    with contextlib.suppress(OSError):
        _put(memoryview((text + "\n").encode("utf-8", "replace")), True)


class HangWatch:
    """A queued CMD's hang stop (decision hang-stop): no new stdout and no CPU in its tree for `hang` seconds ends the tree, as
    hooks/_nowindow.py run_until_hang judges it, and as there CMD's stdout is a temp file, so nothing waits on a pipe that a
    background process holds. The check and the stop are bin/verdict's. The run's wait loop copies the file's new bytes to this
    run's stdout. CMD's stderr stays ours and counts for nothing: a `verdict` inside prints its beat there, which would hide a
    hung step. `open` -> None when there is no stop."""

    def __init__(self, verdict, hang, out, back, path):
        self.verdict, self.hang, self.out, self.back, self.path = verdict, hang, out, back, path
        self.step = min(120, max(1.0, hang / 4))
        self.state = {"seen": 0, "quiet": None, "base": None}
        self.tree, self.due, self.reader_gone = None, None, False
        self.pending = b""  # read from the log, not yet taken by our stdout

    @staticmethod
    def early():
        """-> (window, bin/verdict or None), read before the run waits. On Windows an install can remove the live folder this run
        started from while it waits (merge/install_from_main.sh prune_trees holds no folder for a live process there), and a stop
        read after that finds no file."""
        hang = _nowindow.hang_seconds_default()
        try:
            return hang, _nowindow.load_verdict() if hang else None
        except Stopped:
            raise
        except Exception:  # `open` tries again, and says when there is no stop
            return hang, None

    @classmethod
    def open(cls, hang, verdict=None):
        if not hang:
            return None
        try:
            verdict = verdict or _nowindow.load_verdict()
            fd, path = tempfile.mkstemp(prefix="compile-queue-", suffix=".log")
            os.close(fd)
            out, back = open(path, "ab", buffering=0), open(path, "rb", buffering=0)
        except Exception as err:  # no stop is better than no run
            say("the hang stop is off for this run (%s)" % err)
            return None
        _nowindow.warm_job_api()
        return cls(verdict, hang, out, back, path)

    def started(self, proc):
        _nowindow.put_in_job(proc)
        self.due = time.monotonic() + self.step

    def copy(self, proc, drain=False):
        """Writes CMD's new output to our stdout. A full non-blocking pipe keeps the rest for the next step, so the wait loop's stops
        go on, or with `drain` waits for the reader (_put). When our reader is gone, CMD's tree gets SIGPIPE, as it would have from
        the pipe."""
        if self.reader_gone:
            return
        if os.fstat(self.back.fileno()).st_size < self.back.tell():  # CMD truncated its own stdout
            self.back.seek(0)
        try:
            while True:
                self.pending = self.pending or memoryview(self.back.read(65536))
                if not self.pending:
                    return
                self.pending = _put(self.pending, drain)
                if self.pending:
                    return
        except OSError as err:
            self.reader_gone = True
            if not isinstance(err, BrokenPipeError):
                say("CMD's output could not be copied on (%s)" % err)
            if proc.poll() is None:
                with contextlib.suppress(OSError):
                    _signal_child(proc, getattr(signal, "SIGPIPE", signal.SIGTERM))

    def stopped(self, proc):
        """One look when due. True when this look ended CMD's tree."""
        now = time.monotonic()
        if now < self.due:
            return False
        self.due = now + self.step
        tree = self.verdict.hang_check(proc, self.out, self.state, self.hang, now)
        if tree is None or not self.verdict.hang_stop(proc, self.out, 0, tree, full=True):
            return False
        self.tree = tree
        return True

    def close(self, proc=None):
        """Copies what is left. The log is kept only after a stop, as the HANG line names it."""
        if proc is not None:
            self.copy(proc, drain=True)
        self.out.close()
        self.back.close()
        if self.tree is None:
            with contextlib.suppress(OSError):
                os.remove(self.path)

    def report(self, cmd, took):
        line = _nowindow.hang_line(prog_name(cmd), _nowindow.HANG_EXIT, self.hang, "%.1fs" % took, self.path)
        _say_on_stdout("\n".join([*self.verdict.tree_lines(self.tree), line]))


def gentle_tool():
    """The taskpolicy that a compile on this host may be put behind, else None: not a Mac, CI, a cloud session, or no such tool.
    COMPILE_QUEUE_TASKPOLICY stands in for the tool. A fault gives None."""
    try:
        tool = os.environ.get("COMPILE_QUEUE_TASKPOLICY") or TASKPOLICY
        if (cpu_stand_ins()[1] or sys.platform) != "darwin" or not (os.path.isfile(tool) and os.access(tool, os.X_OK)):
            return None
        import guard_core
        if guard_core.is_cloud() or "true" in (os.environ.get("CI"), os.environ.get("GITHUB_ACTIONS")):
            return None
        return tool
    except Exception:  # the brake's rule: a fault in the brake never stops a build
        return None


def win_priority_flags():
    """The Popen creationflags that start CMD at the brake mode's Windows priority: light below normal, normal and turbo no class.
    0 off Windows, in CI, in a cloud session and on a fault. The class covers CMD's whole run: Windows has no compile shims."""
    try:
        if sys.platform != "win32" or "true" in (os.environ.get("CI"), os.environ.get("GITHUB_ACTIONS")):
            return 0
        import guard_core
        import guard_load_brake
        if guard_core.is_cloud() or guard_load_brake.brake_mode() != "light":
            return 0
        return subprocess.BELOW_NORMAL_PRIORITY_CLASS
    except Exception:  # the brake's rule: a fault in the brake never stops a build
        return 0


def shim_first(env):
    """Put SHIM_DIR first on env's PATH when this host slows compiles. A nested run whose PATH holds it later adds it again."""
    if gentle_tool() is None:
        return
    path = env.get("PATH", os.defpath)
    if path.split(os.pathsep)[0] != SHIM_DIR:
        env["PATH"] = SHIM_DIR + os.pathsep + path


def run_cmd(cmd, slot, cost=None, watch=None, hang=0, verdict=None):
    """Run CMD to its end. -> its exit code; 128+N when it died of signal N or the run took a stop signal. 127 when it cannot start.
    `cost`, when given, is filled with CpuMeter's CPU and wall seconds of CMD. `watch` is the run's disk watch (hooks/_nowindow.py
    DiskWatch), else one is made: a stop by it kills CMD's tree at once, prints its DISK line on stdout and returns DISK_EXIT.
    `hang` above 0 is the hang stop's window in seconds (HangWatch): a stop by it prints one HANG line and returns HANG_EXIT.
    `verdict` is the bin/verdict that HangWatch.early loaded, else it is loaded here."""
    watch = watch or _nowindow.DiskWatch(cmd)
    disk = None
    env = watch.child_env(dict(os.environ))
    if slot:
        env["COMPILE_SLOT_HELD"] = slot
    shim_first(env)
    quiet = HangWatch.open(hang, verdict)
    out = {"stdout": quiet.out} if quiet else {}
    meter = CpuMeter()
    meter.open()
    started = time.monotonic()
    _child["starting"] = True  # a stop from here until the child is held is recorded, not raised: a raise would leave a started child unwaited
    try:
        # nowindow: CMD is the caller's build or test run and needs the caller's terminal; the wrapper's no-window flag and empty stdin would break it
        proc = subprocess.Popen(cmd, env=env, creationflags=win_priority_flags(), **out)
    except OSError as err:
        _child["starting"] = False
        if quiet:
            quiet.close()
        say("cannot start %s: %s" % (cmd[0], err.strerror))
        meter.close()
        if _child["got"]:  # a stop landed while the start failed: no child to end, the run ends as stopped
            raise Stopped(_child["got"])
        return 127
    meter.started(proc)
    if quiet:
        quiet.started(proc)
    _child["proc"] = proc
    _child["starting"] = False
    if _child["got"]:  # a signal landed between the grant and the start
        _signal_child(proc, signal.SIGTERM)
        _child["kill_at"] = time.monotonic() + KILL_GRACE_S
    step = meter.TICK_S if on_windows() else 0.5  # the look and the stop's grace; the drives have their own deadline
    next_read = time.monotonic() + watch.tick_s if watch.on else None
    if quiet:
        step = min(step, quiet.step)
    while True:
        try:
            code = proc.wait(timeout=step if next_read is None else min(step, max(0.0, next_read - time.monotonic())))
            break
        except subprocess.TimeoutExpired:
            meter.look()
            if quiet:
                quiet.copy(proc)
            if next_read is not None and time.monotonic() >= next_read:
                next_read = time.monotonic() + watch.tick_s
                if _child["kill_at"] is None:  # no stop is under way
                    disk = watch.tick()
                    if disk and proc.poll() is None:  # a CMD that finished first keeps its real rc
                        _nowindow.kill_tree_now(proc)
                        code = proc.wait()
                        break
                    disk = None
            if quiet and _child["kill_at"] is None and quiet.stopped(proc):
                code = proc.wait()
                break
            if _child["kill_at"] is not None and time.monotonic() >= _child["kill_at"]:
                with contextlib.suppress(OSError):
                    _signal_child(proc, getattr(signal, "SIGKILL", signal.SIGTERM))
    meter.look()
    measured = meter.close()
    if cost is not None:
        cost.update(measured)
    _child["proc"] = None
    if quiet:
        quiet.close(proc)
    if _child["got"]:
        return 128 + _child["got"]
    if disk:
        _say_on_stdout(disk)
        return _nowindow.DISK_EXIT
    if quiet and quiet.tree is not None:
        quiet.report(cmd, time.monotonic() - started)
        return _nowindow.HANG_EXIT
    return 128 - code if code < 0 else code


# ---------------------------------------------------------------- run

def cpu_stand_ins():
    """(read, platform) from the two env stand-ins, each None where the brake reads this machine's own. The load is read at each call."""
    stand_in = os.environ.get("COMPILE_QUEUE_LOAD_PER_CPU")
    return (lambda: float(os.environ["COMPILE_QUEUE_LOAD_PER_CPU"])) if stand_in else None, os.environ.get("COMPILE_QUEUE_PLATFORM") or None


def read_memory_critical():
    """The memory hold as the queue reads it: True critical, a text when compressed memory holds, else False, "" or None. The env
    stand-in replaces the whole hold; a run that stands in only the load reads no hold, so it never reads this machine."""
    stand_in = os.environ.get("COMPILE_QUEUE_MEMORY_CRITICAL")
    if stand_in:
        return {"1": True, "0": False}.get(stand_in)
    if os.environ.get("COMPILE_QUEUE_LOAD_PER_CPU"):
        return False
    import guard_load_brake
    return guard_load_brake.read_memory_hold()


def sim_booted():
    """True on a run whose own sim-test booted its simulator."""
    return os.environ.get(SIM_BOOTED_MARKER) == "1"


def wait_for_cpu(wait_s):
    """Waits while the CPU is over or memory holds. -> (the seconds of `wait_s` left, True when the owner's grant
    lifted the wait). Raises Timeout past `wait_s`. The wait is the brake's one (hooks/guard_load_brake.py wait_for_cpu), here as
    the caller compile-queue; the env stand-ins replace the readings and the platform. A run on a simulator it booted waits for no
    memory. A fault in the reading or the limits file waits for nothing, as the brake's rule says."""
    deadline = time.monotonic() + wait_s
    try:
        import guard_load_brake
    except Exception:  # the brake's rule: a fault in the brake judges the CPU ok
        return wait_s, False
    read, platform = cpu_stand_ins()
    try:
        lifted = guard_load_brake.wait_for_cpu("compile-queue", read=read, platform=platform, poll=GIT_POLL_S, limit_s=wait_s,
                                               read_critical=(lambda: False) if sim_booted() else read_memory_critical)
    except guard_load_brake.CpuWaitTimeout as late:
        raise Timeout(str(late))
    return max(0.0, deadline - time.monotonic()), bool(lifted)


def disk_refusal(watch=None):
    """The brake's own disk floor (hooks/guard_load_brake.py disk_floor: the home drive and the temp drive), as text when a drive is full, else ''. An unread disk counts as normal. It runs no sweep: the refusal tells the caller to free space.
    `watch`, the run's disk watch, takes this read as its first, so a drive that falls under the floor later has fallen."""
    try:
        import guard_load_brake
        return ", ".join((watch.read()[0] if watch else guard_load_brake.disk_floor()).full)
    except Exception:  # the brake's rule: a reading that fails reads as normal
        return ""


SIM_MARKER = "COMPILE_QUEUE_FROM_SIM_TEST"  # set by bin/sim-test on its own `compile-queue run`, which holds the Mac lock and the sim lease
SIM_BOOTED_MARKER = "COMPILE_QUEUE_SIM_BOOTED"  # bin/sim-test sets it to 1 when it booted the simulator itself


def sim_commands(cmd):
    """(command word, its arguments) for each command CMD runs: past prefix words (`env VAR=x`, `nice`, `time`), into `sh -c` and `bash -c`
    strings split by `;`, `&&` or a newline, and into `$(...)`. The walk is the outer guard's own (hooks/guard_simulator.py `_sim_commands`,
    over hooks/guard_core.py `split_segments`), which reads a comment, a quoted text and an echoed text as no command and a lone quote
    as text. Imported, not copied; the underscore name is the guard's one walk of the simulator rules and has no public twin."""
    import guard_core
    import guard_simulator
    for segment in guard_core.split_segments(shlex.join(cmd)):
        yield from guard_simulator._sim_commands(segment)


def tests_on_a_simulator(args):
    """True when the arguments of an `xcodebuild` run a `test` or `test-without-building` action against an iOS Simulator destination.
    A generic destination only builds, so it does not count."""
    import guard_simulator
    action, destinations = False, []
    for at, word in enumerate(args):
        before = args[at - 1] if at else ""
        if before == "-destination":
            destinations.append(word)
        elif word.startswith("-destination="):
            destinations.append(word.split("=", 1)[1])
        elif before not in guard_simulator.SIM_ROUTE_VALUE_FLAGS and word in ("test", "test-without-building"):
            action = True
    # a shell operator glued after a closing quote reads into the value (`'id=X'&`): cut it, as the guard's `_xcodebuild_boot_names` does
    destinations = [re.split(r"[&<>|;]", value, maxsplit=1)[0] for value in destinations]
    return action and any("platform=iOS Simulator" in value and not value.startswith("generic/") for value in destinations)


def may_boot_a_simulator(cmd):
    """The cheap first pass: False when no word of CMD holds `simctl` or `xcodebuild`, so the command boots nothing and a skip run
    never loads guard_simulator. A substring test over the joined argv, so a word inside `sh -c` text counts."""
    text = " ".join(cmd).lower()
    return "simctl" in text or "xcodebuild" in text


def boots_a_simulator(cmd):
    """True when a command in CMD boots a simulator: `simctl boot`, or xcodebuild `test` or `test-without-building` on an iOS Simulator
    destination (`xcrun xcodebuild` too). The command word is read as the outer guard reads it (guard_core.basename: a glued `(` or `$(`
    goes, a path and the case go). bin/sim-test is the one path that boots one (decision sim-test-is-the-one-boot-path)."""
    import guard_core
    import guard_simulator
    for command, rest in sim_commands(cmd):
        word = guard_core.basename(command)
        if word == "xcrun" and "xcodebuild" in rest:
            word, rest = "xcodebuild", rest[rest.index("xcodebuild") + 1:]
        if guard_simulator._simctl_boot_args(word, rest) is not None or (word == "xcodebuild" and tests_on_a_simulator(rest)):
            return True
    return False


def needs_no_slot(cmd):
    """True when CMD, after an optional `verdict` wrapper, is no compile: `cheap-lints`, a lint (`--diff` answers at once, the full form
    waits for the CPU itself), or `sim-test --hold`, which itself runs no xcodebuild. --hold counts only among sim-test's own flags: they are
    double-dash, come first, end at `--`, and a bare word after one is its value (bin/sim-test's header). A hold whose command after
    `--` is heavy or queue-required (a build or a test, `-c` text included) is a compile and queues."""
    text = " ".join(cmd).lower()
    if "cheap-lints" not in text and "sim-test" not in text:  # the cheap first pass, so other runs load no guard_stream
        return False
    import guard_core
    import guard_stream
    at = guard_core.resolve_command(cmd)
    if at is None:
        return False
    program = guard_stream.program_name(cmd[at])
    script = guard_stream.program_name(guard_stream._script_run(cmd, at))
    if {program, script} & set(guard_stream.CHEAP_LINTS_WORDS):
        return True
    if program != "sim-test":
        return False
    hold, flagged = False, False
    for i in range(at + 1, len(cmd)):
        word = cmd[i]
        if word == "--":
            after = shlex.join(cmd[i + 1:])
            return hold and not (guard_stream.cpu_heavy_hits([after]) or guard_stream.queue_required_hits([after]))
        if word == "--hold":
            hold, flagged = True, False
        elif word.startswith("--") or flagged:
            flagged = word.startswith("--")
        else:
            break
    return hold


# A WHOLE TEST-FILE RUN ON A BUSY CPU is refused: the draft pull request's run takes it (decision machine-load-brake, caller
# `queued-test`). Each step answers None on any doubt, and the run then waits in the queue as every other run does.
DRAFT_WORKFLOW = (".github", "workflows", "lane-touched-tests.yml")
DRAFT_SELECTOR = (".github", "scripts", "touched-tests.py")  # its lists say what the draft run runs; no copy is kept here
TEST_FILE_INTERPRETERS = ("sh", "bash", "node")  # and python, by guard_core.PYTHON_WORDS


def unwrapped(cmd):
    """CMD's words after any leading `verdict` or `env VAR=value` wrapper."""
    import guard_core
    words = list(cmd)
    while words:
        head = guard_core.basename(words[0])
        if head == "verdict":
            words = words[1:]
        elif head == "env":
            words = words[1:]
            while words and PROG_ASSIGNMENT.match(words[0]):
                words = words[1:]
        else:
            break
    return words


def script_args(words):
    """What follows the interpreter in WORDS (`python3 ...`, `bash ...`, `node [--test] ...`), else None."""
    import guard_core
    if not words:
        return None
    program = re.sub(r"\.exe$", "", guard_core.basename(words[0]))
    if program not in TEST_FILE_INTERPRETERS and not re.fullmatch(guard_core.PYTHON_WORDS, program):
        return None
    return words[2:] if program == "node" and words[1:2] == ["--test"] else words[1:]


def test_file_run(cmd):
    """The one test file CMD runs, whole or some of its cases, after the wrappers of `unwrapped`, else None. Read: `python3 FILE`
    with case names, unittest's `-v -q -f -b` or `-k x` after it (and `-u` or `-B` before it), `python3 -m unittest|pytest` naming one file or case, `bash FILE` and
    `node [--test] [--test-x=y] FILE`. Any other word, a second file, `-c` text, `red-run` and every other program are not this."""
    import guard_core
    words = unwrapped(cmd)
    args = script_args(words)
    if not args:
        return None
    while args[1:] and args[0] in ("-u", "-B"):
        args = args[1:]
    if args[0] == "-m" and args[1:2] in (["unittest"], ["pytest"]):
        import guard_stream  # the one home of how a test runner names its files
        found = {path for path, _, _ in guard_stream._suite_runs(words, 0, guard_core.basename(words[0]), args[1] + ".py")
                 if os.path.isfile(path)}
        return found.pop() if len(found) == 1 else None
    if guard_core.basename(words[0]).startswith("node"):
        while args[1:] and args[0].startswith("--test-") and "=" in args[0]:
            args = args[1:]
    name, rest = args[0], args[1:]
    if name.startswith("-"):
        return None
    if rest and not name.endswith(".py"):
        return None
    names, at = [], 0
    while at < len(rest):
        if rest[at] == "-k":
            at += 2
            continue
        if rest[at] not in ("-v", "-q", "-f", "-b"):
            names.append(rest[at])
        at += 1
    if names:
        sys.path.append(os.path.join(os.path.dirname(HERE), "lint"))
        from check_red_run import case_words_fit  # the one home of what may follow a test file
        if not case_words_fit(name, names):
            return None
    return name


def red_run_parser():
    """The `parse` of bin/red-run beside this queue, compiled here so no bytecode is written beside it."""
    import types
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "bin", "red-run")
    module = types.ModuleType("red_run_of_queue")
    module.__file__ = path
    with open(path, "rb") as handle:
        exec(compile(handle.read(), path, "exec", dont_inherit=True), module.__dict__)
    return module.parse


def red_run_parts(cmd, root):
    """(commit, file, case words) when CMD is a red run that only adds test files of this checkout to a commit and runs one of
    them by an interpreter, with case names at most; else None. The file is a path from `root`, the checkout's root and the cwd."""
    import guard_core
    words = unwrapped(cmd)
    if not words or guard_core.basename(words[0]) != "red-run":
        return None
    commit, ops, inner = red_run_parser()(words[1:])
    args = script_args(inner)
    if not args or args[0].startswith("-") or any(op[0] != "add" for op in ops):
        return None
    from guard_paths import is_test_rel  # the one home of what a test path is
    sys.path.append(os.path.join(os.path.dirname(HERE), "lint"))
    from check_red_run import case_words_fit  # the one home of what may follow the file on a pending line

    def from_root(path):
        return os.path.relpath(os.path.realpath(path), os.path.realpath(root)).replace(os.sep, "/")
    path, added = from_root(args[0]), [from_root(op[1]) for op in ops]
    if path not in added or not all(map(is_test_rel, added)) or not case_words_fit(path, args[1:]):
        return None
    return commit, path, args[1:]


def load_selector(root):
    """The checkout's own draft-run selector as a module, with no bytecode written into the checkout. It loads lint/workflow_steps.py
    from its checkout; a checkout without one reads this queue's own."""
    import importlib.util
    for folder in (root, os.path.dirname(HERE)):
        sys.path.append(os.path.join(folder, "lint"))
    spec = importlib.util.spec_from_file_location("touched_tests_of_checkout", os.path.join(root, *DRAFT_SELECTOR))
    module = importlib.util.module_from_spec(spec)
    kept, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = kept
    return module


def on_integration_branch(root):
    """True on a `batch-` branch, whose draft run selects no tests (lane-touched-tests.yml). A detached HEAD names no branch."""
    from shared_names import BATCH_PREFIX
    branch = _nowindow.run(["git", "symbolic-ref", "--short", "-q", "HEAD"], cwd=root, capture_output=True, encoding="utf-8",
                           errors="replace", hang=_nowindow.hang_seconds_default()).stdout.strip()
    return branch.startswith(BATCH_PREFIX)


def ci_proves_red(root, commit, path):
    """True when the `checks` run can make the red run of `path` at `commit` in this run's place (.github/scripts/pending-red-runs.py):
    the script is here, Linux runs the file, it is no macOS subject, and HEAD differs from `commit` by test paths and Markdown
    alone. CI runs the test on the lane's product code, so an older commit could be red here and green there."""
    from guard_paths import is_test_rel
    if not os.path.isfile(os.path.join(root, ".github", "scripts", "pending-red-runs.py")) or on_integration_branch(root):
        return False
    selector = load_selector(root)
    if selector.linux_command(path)[0] is None or selector.reason(path, selector.MACOS_SUBJECT):
        return False
    with open(os.path.join(root, path), encoding="utf-8", errors="replace") as handle:
        if selector.MACOS_WORDS.search(handle.read()):
            return False
    sha = _nowindow.run(["git", "rev-parse", "--verify", "--quiet", "--end-of-options", commit + "^{commit}"], cwd=root, capture_output=True,
                        encoding="utf-8", errors="replace", hang=_nowindow.hang_seconds_default()).stdout.strip()
    if not sha:
        return False
    since = _nowindow.run(["git", "diff", "--name-only", "--no-renames", "-z", sha, "HEAD"], cwd=root, capture_output=True,
                          encoding="utf-8", errors="replace", hang=_nowindow.hang_seconds_default())
    return since.returncode == 0 and all(is_test_rel(changed) or changed.lower().endswith(".md")
                                         for changed in since.stdout.split("\0") if changed)


def reached_by_change(root, selector, path):
    """True when `path` is a suite of the selector's REACHED_SUITES and the lane changes a product path it is built from."""
    globs = [glob for suite, paths in selector.REACHED_SUITES if suite == path for glob in paths]
    if not globs:
        return False
    changed = _nowindow.run(["git", "diff", "--name-only", "--no-renames", "-z", "--merge-base", "origin/main"], cwd=root,
                            capture_output=True, encoding="utf-8", errors="replace", hang=_nowindow.hang_seconds_default())
    return changed.returncode == 0 and any(fnmatch.fnmatchcase(name, glob) for name in changed.stdout.split("\0") if name
                                           for glob in globs)


def draft_run_takes(root, path):
    """True when the draft run of this lane's pull request would run the whole file at `path` (from the checkout's root): the lane
    edits it against origin/main, or changes a path a REACHED_SUITES suite is built from (the Linux leg alone), and the selector's lists leave at least one OS's job that runs it. False on a `batch-` branch, whose
    draft run selects no tests (lane-touched-tests.yml); a detached HEAD names no branch and is judged as a lane."""
    if on_integration_branch(root):
        return False
    edited = _nowindow.run(["git", "diff", "--quiet", "--merge-base", "origin/main", "--", path], cwd=root, capture_output=True,
                           hang=_nowindow.hang_seconds_default()).returncode == 1
    selector = load_selector(root)
    if not edited:
        return (path != selector.GUARD_FUZZ_SUITE and reached_by_change(root, selector, path) and selector.is_test(path)  # that leg runs changed modules only
                and selector.linux_command(path, root_npm=True)[0] is not None)
    heavy = selector.reason(path, selector.HEAVY)
    if not selector.is_test(path) or selector.reason(path, selector.NEEDS_SETUP) or (heavy and path not in selector.PLAIN_HEAVY):
        return False
    for word, runs in selector.os_runs().items():
        if word == "linux":
            if selector.linux_command(path, root_npm=True)[0] is None:
                continue
        elif selector.command_for(path, runs)[0] is None or word == "macos" and (heavy or selector.shared_on_macos(path)):
            continue
        return True
    return False


def busy_test_refusal(cmd):
    """The refusal line when the CPU is over the brake's limit, or memory holds (not for a run on a simulator its own sim-test
    booted), and CMD runs one test file, whole or some of its cases, that the draft
    run takes, or is a red
    run that the `checks` run can make (`ci_proves_red`); else None. Cheapest gate first; no network and no `gh`."""
    try:
        name, red = test_file_run(cmd), None
        root = os.getcwd()  # a run from any other folder of the checkout waits: the selector's reads are from its root
        if name is None:
            red = red_run_parts(cmd, root)
            if red is None:
                return None
            name = red[1]
        elif not os.path.isfile(os.path.join(root, *DRAFT_WORKFLOW)):
            return None
        if not os.path.isfile(name):
            return None
        path = os.path.relpath(os.path.realpath(name), os.path.realpath(root)).replace(os.sep, "/")
        if path.startswith("../"):
            return None
        import guard_load_brake
        read, platform = cpu_stand_ins()
        per_cpu = (read or guard_load_brake._cpu_reader(platform))()
        verdict = guard_load_brake.judge_cpu(per_cpu, "queued-test", platform)
        memory = "" if sim_booted() else guard_load_brake._held_by(read_memory_critical)
        if not (memory or verdict["action"] == "ci") or not (ci_proves_red(root, red[0], path) if red else draft_run_takes(root, path)):
            return None
        over = "refused: %s, so " % (memory or "the CPU is over the load brake's limit (%s%s)" % (
            guard_load_brake._cpu_text(per_cpu, platform), guard_load_brake.mode_note(verdict["mode"])))
        if red:
            return over + ("this red run of `%s` does not run here. Commit the test with no product change, with the line "
                           "`Red-run: ci-pending: %s`, and push%s. The pull request's `checks` run runs it at that commit and fails "
                           "unless it is red (step \"Pending red run check\"). Write no second commit. A mutant (`--replace`) or a "
                           "build still waits its turn here. %s" % (path, " ".join([path, *red[2]]), guard_load_brake.push_note(),
                                                                  guard_load_brake.override_offer()))
        return over + ("%s does not run here: commit, push%s, and read the run on GitHub (the draft run on a draft, `checks` on a "
                       "ready pull request). A mutant or a build still waits its turn here. %s" % (
                           path, guard_load_brake.push_note(), guard_load_brake.override_offer()))
    except Stopped:
        raise
    except (Exception, SystemExit):  # the selector exits on a checks.yml or a git read it cannot use; red-run's parse on a bad call
        return None


def sent_to_ci(args, cmd):
    """-> (refused, lifted) for a run the draft run or `checks` can do (busy_test_refusal): refused, or lifted by the owner."""
    refusal = busy_test_refusal(cmd)
    if not refusal:
        return False, False
    import guard_load_brake
    if guard_load_brake._owner_lift():  # asked last, so a grant is spent only on a run it lets through
        return False, True
    guard_load_brake._wait_row(refusal)  # the row the owner's `override load-brake` binds to
    say(refusal)
    write_log("", 0, "ci", 2, args.work, cmd=cmd)
    return True, False


def cmd_run(args):
    cmd = args.cmd
    wait_s = args.wait if args.wait is not None else float(os.environ.get("COMPILE_QUEUE_WAIT_S") or DEFAULT_WAIT_S)
    held = os.environ.get("COMPILE_SLOT_HELD")
    if os.environ.get(SIM_MARKER) != "1" and may_boot_a_simulator(cmd) and boots_a_simulator(cmd):
        say("refused: this command boots a simulator; run it with sim-test, the one path that boots one")
        write_log("", 0, "refused", 2, args.work, cmd=cmd)
        return 2
    with handling_signals():
        # Windows queues only when COMPILE_SLOTS names a count: it has no guessed cap, so with none the run takes the skip path.
        noop = queue_off() or (on_windows() and not compile_slots(os.environ))
        import guard_core  # the one home of the cloud check
        cloud = guard_core.is_cloud()
        noop = noop or cloud
        kind = "skip" if noop else "nested" if held else None
        no_slot = kind != "nested" and needs_no_slot(cmd)
        if kind == "skip" and not no_slot and not held and "true" not in (os.environ.get("CI"), os.environ.get("GITHUB_ACTIONS")):
            # A host with no slots (Linux, Windows with no COMPILE_SLOTS) still judges the CPU by the brake's row: a platform with no
            # row, or no load reading, judges ok, so only a stand-in (COMPILE_QUEUE_PLATFORM) waits there. A cloud run is judged by
            # the "cloud" row (guard_load_brake.cpu_platform). CI runs never wait.
            refused, lifted = sent_to_ci(args, cmd)
            if refused:
                return 2
            try:
                if not lifted:
                    wait_for_cpu(wait_s)
            except Timeout as err:
                say("no slot within %ds: %s" % (wait_s, err.text))
                write_log("", int(wait_s), "timeout", 1, args.work, cmd=cmd)
                return 1
        watch = _nowindow.DiskWatch(cmd)
        if kind:
            cost, waited = dict(NO_COST), 0
            if kind == "nested" and os.environ.get(SIM_MARKER) == "1":
                asked = time.monotonic()
                try:
                    nested_start(args, cmd, held, wait_s)
                except Timeout as err:
                    say("no start within %ds: %s" % (wait_s, err.text))
                    write_log(held, int(wait_s), "timeout", 1, args.work, cmd=cmd)
                    return 1
                except Stopped as err:
                    write_log(held, int(time.monotonic() - asked), "stopped", 128 + err.signum, args.work, cmd=cmd)
                    return 128 + err.signum
                waited = int(time.monotonic() - asked)
            code = run_cmd(cmd, held if kind == "nested" else None, cost, watch)
            write_log(held if kind == "nested" else "", waited, kind, code, args.work, cost, cmd)
            return code
        full = disk_refusal(watch)
        if full:
            say("refused: the disk is full (%s). Free space (the machine load brake reads the same floor), then retry." % full)
            write_log("", 0, "refused", 2, args.work, cmd=cmd)
            return 2
        if no_slot:  # no CPU wait, no slot and no hang stop: a hold, and a lint in its own CPU wait, are silent and idle by design
            cost = dict(NO_COST)
            code = run_cmd(cmd, None, cost, watch)
            write_log("", 0, "noslot", code, args.work, cost, cmd)
            return code
        refused, lifted = sent_to_ci(args, cmd)
        if refused:
            return 2
        return queued(args, cmd, wait_s, watch, lifted)


def queued(args, cmd, wait_s, watch=None, lifted=False):
    """Run CMD in a slot. `lifted`: the owner's grant lifted the brake's hold on this run, so it waits for no CPU and no memory."""
    try:
        host = host_hash()
        nslots = slot_count(os.environ, cpu_count(os.environ))
        unread = None
        try:
            store = (GitStore(args.repo_dir or os.getcwd(), args.remote or "origin") if (args.repo_dir or args.remote)
                     else default_store())
        except StoreUnread as err:  # the run is granted over the cap below, as for any unread store
            store, unread = None, err
        entry = run_entry(host)
    except Exception:  # a fault before the grant: logged as an error, never run as if granted; the traceback reaches stderr, exit 1
        write_log("", 0, "error", 1, args.work, cmd=cmd)
        raise
    slot, kind, code, waited, owned, cost = None, None, 0, 0, False, dict(NO_COST)
    asked = time.monotonic()
    try:
        hang, verdict = HangWatch.early()
        try:
            left = wait_s
            if not lifted:
                left, lifted = wait_for_cpu(wait_s)  # this wait does not depend on the slot: an unread store waits too
            if unread:
                raise unread
            grant = acquire(store, host, nslots, entry, left, lifted=lifted, booted=sim_booted(), cmd=cmd)
            slot, kind = grant.slot, grant.kind
            owned = kind in ("taken", "takeover")
        except StoreUnread as err:
            slot, kind = cell_name(host, "1"), "unread"
            say("the store cannot be read (%s); running with no slot" % " ".join(str(err).split()))
        except Timeout as err:
            say("no slot within %ds: %s" % (wait_s, err.text))
            code, kind = 1, "timeout"
        except Refused as err:
            say("refused: %s" % err)
            code, kind = 2, "refused"
        waited = int(time.monotonic() - asked)
        if code == 0:
            code = run_cmd(cmd, slot, cost, watch, hang, verdict)
    except Stopped as err:
        waited = int(time.monotonic() - asked)
        code, kind = 128 + err.signum, kind or "stopped"
    except Exception:
        code, kind = 1, "error"  # a fault of the queue itself: logged as such, and the traceback still reaches stderr
        raise
    finally:
        _child["busy"] = True  # the slot goes back whatever else arrives
        if owned:
            with contextlib.suppress(StoreUnread, Refused):
                store.give(slot, entry["holder"])
        write_log(slot or "", waited, kind or "stopped", code, args.work, cost, cmd)
        if owned and hasattr(store, "gc_after_give"):
            store.gc_after_give()
    return code


# ---------------------------------------------------------------- command line

class OneLineParser(argparse.ArgumentParser):
    """A bad argument prints one usage line on stderr and exits 2."""

    def error(self, message):
        print("usage: compile-queue run [--repo-dir D] [--remote R] [--wait S] [--work LABEL] -- CMD... | waits; " + message.replace("\n", " "),
              file=sys.stderr)
        sys.exit(2)


def work_label(text):
    if not WORK_LABEL.fullmatch(text):
        raise argparse.ArgumentTypeError("--work takes letters, digits, '.', '_' and '-'")
    return text


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    cmd = []
    if "--" in argv:
        cut = argv.index("--")
        argv, cmd = argv[:cut], argv[cut + 1:]
    p = OneLineParser(prog="compile-queue", description="The per-machine queue for compiles.")
    sub = p.add_subparsers(dest="verb", required=True)
    run = sub.add_parser("run")
    run.add_argument("--repo-dir")
    run.add_argument("--remote")
    run.add_argument("--wait", type=float)
    run.add_argument("--work", default="compile", type=work_label)
    sub.add_parser("waits")
    args = p.parse_args(argv)
    if args.verb == "waits":
        return cmd_waits()
    if not cmd:
        p.error("say the command after --")
    args.cmd = cmd
    return cmd_run(args)


if __name__ == "__main__":
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main())
