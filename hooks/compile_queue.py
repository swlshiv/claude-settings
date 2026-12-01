#!/usr/bin/env python3
"""compile-queue: the one Mac-wide queue for compiles (a build or a test run that fills the CPUs).

Usage:
  compile-queue run [--repo-dir D] [--remote R] [--wait S] -- CMD...
  compile-queue waits

run    takes a slot, runs CMD with COMPILE_SLOT_HELD=<slot>, gives the slot back on every exit the process can catch, and exits with
       CMD's code (128+N when CMD dies of signal N; the run ends 128+N too when it takes INT, TERM or HUP: CMD gets TERM, then KILL
       after a grace, and the slot goes back). Exit 1: no slot within the wait; stderr names each holder's pid and slot. Exit 2: refused
       (a push the store refused, a slot that kept changing, a full disk, a bad argument). A run that waits prints one stderr line
       starting `waiting:`.
waits  reads the log and prints the runs, the runs that waited, the median wait and the longest wait.

Slots: COMPILE_SLOTS when a positive integer, else a quarter of the CPUs; never fewer than 3 and never more than the CPU count
(`slot_count`). COMPILE_QUEUE_CPUS stands in for os.cpu_count(). Slot `compile-<hosthash>-<n>` belongs to one host (COMPILE_QUEUE_HOST,
else the hardware id, else the hostname, hashed), so a holder of another host is never judged or taken over.
Order: strict first come, first served. A run that cannot take a slot at once files a ticket in one of the host's waiter cells
`compile-<hosthash>-w<k>`, and only the earliest live ticket may take a free slot; a newcomer behind a live ticket files its own.
Past 16 waiters a run waits with no ticket. A ticket of a dead run is ignored.
Liveness: a holder is live when its pid is alive and `ps -o lstart=` gives the start time its record holds (bin/sim-lease `is_live`, the
one home). A slot whose holder is dead is taken over, and the log says so. SIGKILL is recovered at the next take.
Nested: COMPILE_SLOT_HELD set, the run takes and gives nothing and runs CMD at once.
No-op: `uname -s` is not Darwin, CI or GITHUB_ACTIONS is `true`, or CLAUDE_CODE_REMOTE is `true` (a cloud session): CMD runs at once,
nothing is taken and no store is touched.
Simulator: a command that boots a simulator (`simctl boot`, or xcodebuild `test` or `test-without-building` on an iOS Simulator destination;
a generic destination only builds) is refused with exit 2 unless COMPILE_QUEUE_FROM_SIM_TEST=1, which bin/sim-test sets on its own run. The command is read as the outer guard
reads one (hooks/guard_simulator.py): through prefix words (`env`, `nice`, `time`), `sh -c` and `bash -c` strings with several commands, and
`( ... )` and `$(...)`; a comment or a quoted text boots nothing. A command with no word `simctl` or `xcodebuild` is no boot, so a skip
run (the no-op modes) loads no guard_simulator; the refusal still comes before the skip check.
Disk: before a take, the brake's own disk floor (hooks/guard_load_brake.py read_load and load_full). A full disk refuses (exit 2), unread grants too.
Unread: when the store cannot be read, the run takes no slot, prints one stderr line, runs CMD and logs kind=unread, at the first failed
read (decision lease, unknown reads; compile kind only). An older bin/sim-lease, without the compile cells, reads as an unread store. A refused push and a slot that kept changing still refuse.

Store: two backends behind one interface (read the host's cells, take a cell, give a cell back). With no --repo-dir or --remote, a Mac run
keeps its cells in bin/sim-lease's state (SimLeaseStore): lease entries of device `compile` named `compile-<hosthash>-<n>` in leases.json, under
sim-lease's flock, with its State class, its liveness test and its state folder. --repo-dir or --remote names the git one: a cell is the
lease ref lease/<cell> on that remote (hooks/lease.py), with a record of `holder`, `pid`, `start`, `at` and `seq` lines and no hostname,
user name, path or calling repo. A git home can replace the default store later: the interface is read, take and give.
Wait: --wait, else COMPILE_QUEUE_WAIT_S, else 540 seconds (inside one 600 s call). The store is read again every 1 s (sim-lease) or 5 s (git).

Log: ${CLAUDE_CONFIG_DIR:-~/.claude}/state/compile-queue.log, one line per run, the last 2000 kept:
`t=<UTC> slot=<name or -> waited=<whole s> kind=<taken|takeover|unread|nested|skip|timeout|refused|stopped|error> exit=<code>`.
A fault of the queue itself logs kind=error exit=1 and its traceback reaches stderr.
A run ended by SIGKILL writes none. Reader: `waits`.
Cost per run (one run of `true`): `uname`, `ioreg` and `ps` once each, 0.6 s wall with the guard import, and no git on the sim-lease store.
A take is one locked read and one locked write of leases.json, a give back one locked write; a poll while waiting is one locked read
(every 1 s) and one `ps` per live holder or ticket. The git store adds 13 git starts for a take and its give back (one `ls-remote`; 6 for
the take's push; 6 for the give back's push), plus 2 (`fetch`, `log`) per record on the remote that this process has not read, and a take
of a cell that holds a released record reads it; each poll is one `ls-remote` (every 5 s).
Files written: the log line, and for the sim-lease store leases.json (rewritten on a change) and its lock file. No daemon and no timer.
"""
import argparse
import contextlib
import hashlib
import inspect
import importlib.machinery
import importlib.util
import os
import re
import shlex
import signal
import socket
import statistics
import subprocess
import sys
import time
from collections import namedtuple

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

SLOT_FLOOR = 3
WAITER_CELLS = 16
DEFAULT_WAIT_S = 540  # inside one 600 s foreground call
LOCAL_POLL_S = 1.0
GIT_POLL_S = 5.0
LOST_TAKES_MAX = 5  # takes lost in a row with no wait between: the cell keeps changing
KILL_GRACE_S = 8  # CMD gets TERM, then KILL this long after; bin/sim-test's stop_child gives the queue 10 s
LOG_MAX = 2000
STOP_SIGNALS = tuple(getattr(signal, n) for n in ("SIGINT", "SIGTERM", "SIGHUP") if hasattr(signal, n))

Cell = namedtuple("Cell", "entry token")  # entry: dict of the live record, None when free; token: what a take must still find


class StoreUnread(Exception):
    """The store could not be read: the run is granted over the cap, as the lease decision rules for a compile."""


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
    raw = env.get("COMPILE_SLOTS", "")
    wanted = int(raw) if re.fullmatch(r"[0-9]+", raw) and int(raw) > 0 else cpus // 4
    return min(cpus, max(SLOT_FLOOR, wanted))


def cpu_count(env):
    raw = env.get("COMPILE_QUEUE_CPUS", "")
    return int(raw) if re.fullmatch(r"[0-9]+", raw) and int(raw) > 0 else (os.cpu_count() or 1)


_sim_lease_module = []


def sim_lease():
    """bin/sim-lease, loaded by path as hooks/guard_simulator.py sim_lease_holds loads it: the one home of start_time and is_live."""
    if not _sim_lease_module:
        keep = sys.dont_write_bytecode
        try:
            sys.dont_write_bytecode = True
            path = os.path.join(HERE, "..", "bin", "sim-lease")
            loader = importlib.machinery.SourceFileLoader("sim_lease", path)
            spec = importlib.util.spec_from_loader("sim_lease", loader)
            module = importlib.util.module_from_spec(spec)
            loader.exec_module(module)
        finally:
            sys.dont_write_bytecode = keep
        _sim_lease_module.append(module)
    return _sim_lease_module[0]


def alive(entry):
    try:
        return sim_lease().is_live({"pid": int(entry.get("pid")), "start": entry.get("start")})
    except (TypeError, ValueError):
        return False


def host_hash():
    """A short hash of the host's id, so no cell or record names the host: COMPILE_QUEUE_HOST, else the hardware id, else the hostname."""
    raw = os.environ.get("COMPILE_QUEUE_HOST")
    if not raw:
        found = re.search(r'"IOPlatformUUID" = "([0-9A-Fa-f-]+)"', sim_lease().out(["ioreg", "-rd1", "-c", "IOPlatformExpertDevice"]))
        raw = found.group(1) if found else socket.gethostname()
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:8]


def cell_name(host, tail):
    return "compile-%s-%s" % (host, tail)


def now_utc():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def say(text):
    print("compile-queue: " + text, file=sys.stderr, flush=True)


# ---------------------------------------------------------------- the log

def log_path():
    return os.path.join(os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude"), "state", "compile-queue.log")


def write_log(slot, waited, kind, code):
    """Append this run's line and keep the last LOG_MAX lines. A log that cannot be written never changes the run's exit."""
    line = "t=%s slot=%s waited=%d kind=%s exit=%d\n" % (now_utc(), slot or "-", waited, kind, code)
    try:
        import fcntl
        path = log_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o644)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)  # one writer at a time; dropped when the descriptor closes
            with os.fdopen(os.dup(fd), "r+", encoding="utf-8") as handle:
                lines = handle.read().splitlines(keepends=True)
                if len(lines) < LOG_MAX:
                    handle.seek(0, os.SEEK_END)
                    handle.write(line)
                else:
                    handle.seek(0)
                    handle.write("".join(lines[len(lines) - LOG_MAX + 1:]) + line)
                    handle.truncate()
        finally:
            os.close(fd)
    except (OSError, ImportError):  # no fcntl (Windows): no log
        pass


def cmd_waits():
    waited, skipped = [], 0
    try:
        with open(log_path(), encoding="utf-8") as handle:
            for line in handle:
                found = re.search(r"\bwaited=(\d+) kind=(\w+)", line)
                if not found:
                    continue
                if found.group(2) == "skip":
                    skipped += 1
                else:
                    waited.append(int(found.group(1)))
    except OSError:
        pass
    print("runs: %d" % len(waited))
    print("runs that waited: %d" % sum(1 for w in waited if w > 0))
    print("median wait: %s s" % ("%g" % statistics.median(waited) if waited else "0"))
    print("longest wait: %d s" % (max(waited) if waited else 0))
    print("skipped (no queue on this host): %d" % skipped)
    return 0


# ---------------------------------------------------------------- the stores

class SimLeaseStore:
    """The default store on a Mac: compile cells in bin/sim-lease's own state (leases.json under its flock), as lease entries of device
    `compile` whose slot is the cell's name. The state class, the liveness test and the state folder are sim-lease's. Reads do not reap, so
    a dead holder's cell is still there for the take that logs it as a takeover; bin/sim-lease reaps it on its own calls like a device lease."""
    poll_s = LOCAL_POLL_S

    def __init__(self):
        self.sim = sim_lease()
        # An older bin/sim-lease has no `reap` option and no compile cells: read as an unreadable store, not a TypeError mid-run.
        self.skew = None
        if "reap" not in inspect.signature(self.sim.State).parameters or not hasattr(self.sim, "is_compile"):
            self.skew = "bin/sim-lease is older than the compile queue (no compile cells); update it"

    def read(self, host):
        if self.skew:
            raise StoreUnread(self.skew)
        prefix = cell_name(host, "")
        try:
            with self.sim.State(create=False, reap=False) as state:
                return {e["slot"]: Cell(e, e) for e in state.data["leases"] if self.sim.is_compile(e) and e["slot"].startswith(prefix)}
        except OSError as err:
            raise StoreUnread("cannot read the sim-lease state: %s" % err.strerror) from None

    def take(self, name, entry, token):
        try:
            with self.sim.State(create=True, reap=False) as state:
                current = next((e for e in state.data["leases"] if self.sim.is_compile(e) and e["slot"] == name), None)
                # A cell the caller read as a dead holder's may be gone by now, reaped by a sim-lease call: still the take of that cell.
                if current != token and not (current is None and token is not None and not self.sim.is_live(token)):
                    return False
                state.data["leases"] = [e for e in state.data["leases"] if e is not current]
                state.data["leases"].append(dict(entry, slot=name, device="compile"))
                return True
        except OSError as err:
            raise StoreUnread("cannot write the sim-lease state: %s" % err.strerror) from None

    def give(self, name, holder):
        try:
            with self.sim.State(create=False, reap=False) as state:
                state.data["leases"] = [e for e in state.data["leases"]
                                        if not (self.sim.is_compile(e) and e["slot"] == name and e.get("holder") == holder)]
        except OSError as err:
            raise StoreUnread("cannot write the sim-lease state: %s" % err.strerror) from None


class GitStore:
    """The lease family on a git remote (hooks/lease.py): a cell is the ref lease/<cell>. The cells stay a fixed set per host, since a lease
    ref is never deleted."""
    poll_s = GIT_POLL_S

    def __init__(self, repo_dir, remote):
        import lease
        self.lease, self.repo, self.remote = lease, repo_dir, remote
        self.mine = {}  # cell -> the sha of the record this run pushed, so its give back needs no read

    def read(self, host):
        lease = self.lease
        try:
            cells = {}
            for name, sha in lease.tips(self.repo, self.remote, cell_name(host, "")).items():
                record = lease.record_of(self.repo, self.remote, name, sha)
                fields = record.fields
                entry = None
                if not record.released and fields.get("holder"):
                    entry = {"holder": fields["holder"], "pid": fields.get("pid"), "start": fields.get("start"),
                             "at": fields.get("at"), "seq": int(fields.get("seq") or 0)}
                    entry["pid"] = int(entry["pid"]) if re.fullmatch(r"[0-9]+", entry["pid"] or "") else None
                cells[name] = Cell(entry, record.sha)
            return cells
        except lease.Unknown as err:
            raise StoreUnread(str(err)) from None

    def take(self, name, entry, token):
        lines = ["lease " + name] + ["%s: %s" % (key, entry[key]) for key in ("holder", "pid", "start", "at", "seq") if key in entry]
        try:
            sha = self.lease.put(self.repo, self.remote, name, token or "", "\n".join(lines))
        except self.lease.Refused as err:
            raise Refused(str(err)) from None
        except self.lease.Unknown as err:
            raise StoreUnread(str(err)) from None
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


def acquire(store, host, nslots, entry, wait_s):
    """Take a slot for `entry`, strictly in the order runs arrived. -> Grant. Raises Timeout past wait_s, Refused, StoreUnread, Stopped."""
    deadline = time.monotonic() + wait_s
    slot_names = [cell_name(host, str(n)) for n in range(1, nslots + 1)]
    waiter_names = [cell_name(host, "w%d" % k) for k in range(1, WAITER_CELLS + 1)]
    ticket, my_key, told, lost = None, None, False, 0
    try:
        while True:
            cells = store.read(host)
            ahead = False  # a live ticket of an earlier run: it, not this run, takes the next free slot
            slot_holders = {cells[n].entry.get("holder") for n in slot_names if n in cells and cells[n].entry}
            for name in waiter_names:
                cell = cells.get(name)
                # A run that holds a slot is no longer waiting: its ticket is a leftover of a give back that failed.
                if not cell or not cell.entry or cell.entry.get("holder") == entry["holder"] or cell.entry.get("holder") in slot_holders:
                    continue
                theirs = (cell.entry.get("seq") or 0, cell.entry["holder"])
                if (my_key is None or theirs < my_key) and alive(cell.entry):
                    ahead = True
                    break
            if not ahead:
                for name in slot_names:
                    cell = cells.get(name, Cell(None, None))
                    dead = cell.entry is not None and not alive(cell.entry)
                    if cell.entry is not None and not dead:
                        continue
                    if store.take(name, {k: v for k, v in entry.items() if k != "seq"}, cell.token):
                        return Grant(name, "takeover" if dead else "taken")
                    lost += 1
                    break
                else:
                    lost = 0
                if lost:
                    if lost >= LOST_TAKES_MAX:
                        raise Refused("slot %s kept changing while it was taken" % name)
                    continue
            else:
                lost = 0
            if time.monotonic() >= deadline:
                raise Timeout(holders_text(cells, slot_names))
            if ticket is None:
                seq = time.time_ns()
                for name in waiter_names:
                    cell = cells.get(name, Cell(None, None))
                    if (cell.entry is None or not alive(cell.entry)) and store.take(name, dict(entry, seq=seq), cell.token):
                        ticket, my_key = name, (seq, entry["holder"])
                        break
            if not told:
                told = True
                free = [n for n in slot_names if cells.get(n, Cell(None, None)).entry is None or not alive(cells[n].entry)]
                why = ("every slot is held (%s)" % holders_text(cells, slot_names) if not free else
                       "an earlier waiter takes the next free slot first (%d of %d slots free; %s)" % (
                           len(free), len(slot_names), holders_text(cells, slot_names)))
                print("waiting: %s%s" % (why, "" if ticket else "; no ticket free, waiting unqueued"), file=sys.stderr, flush=True)
            time.sleep(max(0.0, min(store.poll_s, deadline - time.monotonic())))
    finally:
        if ticket is not None:
            try:
                store.give(ticket, entry["holder"])
            except (StoreUnread, Refused):
                pass  # a ticket of a dead run is ignored by the next one


# ---------------------------------------------------------------- running CMD

_child = {"proc": None, "got": 0, "kill_at": None, "busy": False}


def _on_signal(signum, _frame):
    if _child["busy"]:
        return
    _child["got"] = signum
    proc = _child["proc"]
    if proc is None:
        raise Stopped(signum)
    if _child["kill_at"] is None:
        _child["kill_at"] = time.monotonic() + KILL_GRACE_S
        with contextlib.suppress(OSError):
            proc.terminate()  # TERM, whatever signal reached the run: a child may have inherited an ignored INT


@contextlib.contextmanager
def handling_signals():
    """INT, TERM and HUP end the run through its `finally`, which gives the slot back; the old handlers return with the run."""
    old = {}
    _child.update(proc=None, got=0, kill_at=None, busy=False)
    for sig in STOP_SIGNALS:
        with contextlib.suppress(ValueError, OSError):  # not the main thread: nothing to install
            old[sig] = signal.signal(sig, _on_signal)
    try:
        yield
    finally:
        _child["busy"] = True
        for sig, handler in old.items():
            signal.signal(sig, handler)


def run_cmd(cmd, slot):
    """Run CMD to its end. -> its exit code; 128+N when it died of signal N or the run took a stop signal. 127 when it cannot start."""
    env = dict(os.environ)
    if slot:
        env["COMPILE_SLOT_HELD"] = slot
    try:
        # nowindow: CMD is the caller's build or test run and needs the caller's terminal; the wrapper's no-window flag and empty stdin would break it
        proc = subprocess.Popen(cmd, env=env)
    except OSError as err:
        say("cannot start %s: %s" % (cmd[0], err.strerror))
        return 127
    _child["proc"] = proc
    if _child["got"]:  # a signal landed between the grant and the start
        proc.terminate()
        _child["kill_at"] = time.monotonic() + KILL_GRACE_S
    while True:
        try:
            code = proc.wait(timeout=0.5)
            break
        except subprocess.TimeoutExpired:
            if _child["kill_at"] is not None and time.monotonic() >= _child["kill_at"]:
                with contextlib.suppress(OSError):
                    proc.kill()
    _child["proc"] = None
    if _child["got"]:
        return 128 + _child["got"]
    return 128 - code if code < 0 else code


# ---------------------------------------------------------------- run

def disk_refusal():
    """The brake's own disk reading (hooks/guard_load_brake.py read_load, load_full), as text when the disk is full, else ''. An unread disk counts as normal."""
    import guard
    try:
        return ", ".join(guard.load_full(guard.read_load(), disk_only=True))
    except Exception:  # the brake's rule: a reading that fails reads as normal
        return ""


SIM_MARKER = "COMPILE_QUEUE_FROM_SIM_TEST"  # set by bin/sim-test on its own `compile-queue run`, which holds the Mac lock and the sim lease
XCODEBUILD_VALUE_FLAGS = frozenset("-scheme -project -workspace -destination -configuration -derivedDataPath -sdk -testPlan -only-testing "
                                   "-skip-testing -resultBundlePath -xctestrun -arch -toolchain -jobs -test-iterations "
                                   "-parallel-testing-worker-count -archivePath -exportPath -exportOptionsPlist".split())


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
    action, destinations = False, []
    for at, word in enumerate(args):
        before = args[at - 1] if at else ""
        if before == "-destination":
            destinations.append(word)
        elif word.startswith("-destination="):
            destinations.append(word.split("=", 1)[1])
        elif before not in XCODEBUILD_VALUE_FLAGS and word in ("test", "test-without-building"):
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


def cmd_run(args):
    cmd = args.cmd
    wait_s = args.wait if args.wait is not None else float(os.environ.get("COMPILE_QUEUE_WAIT_S") or DEFAULT_WAIT_S)
    held = os.environ.get("COMPILE_SLOT_HELD")
    if os.environ.get(SIM_MARKER) != "1" and may_boot_a_simulator(cmd) and boots_a_simulator(cmd):
        say("refused: this command boots a simulator; run it with sim-test, the one path that boots one")
        write_log("", 0, "refused", 2)
        return 2
    with handling_signals():
        # bin/sim-lease imports fcntl, which Windows lacks: that platform is a no-op before the module loads.
        noop = sys.platform.startswith("win") or sim_lease().is_noop()[0]
        if not noop:
            import guard_core  # the one home of the cloud check
            noop = guard_core.is_cloud()
        kind = "skip" if noop else "nested" if held else None
        if kind:
            code = run_cmd(cmd, held if kind == "nested" else None)
            write_log(held if kind == "nested" else "", 0, kind, code)
            return code
        full = disk_refusal()
        if full:
            say("refused: the disk is full (%s). Free space (the machine load brake reads the same floor), then retry." % full)
            write_log("", 0, "refused", 2)
            return 2
        return queued(args, cmd, wait_s)


def queued(args, cmd, wait_s):
    try:
        host = host_hash()
        nslots = slot_count(os.environ, cpu_count(os.environ))
        store = (GitStore(args.repo_dir or os.getcwd(), args.remote or "origin") if (args.repo_dir or args.remote)
                 else SimLeaseStore())
        start = sim_lease().start_time(os.getpid())
        entry = {"holder": "run-%s-%d-%s" % (host, os.getpid(), hashlib.sha1(start.encode("utf-8")).hexdigest()[:6]),
                 "pid": os.getpid(), "start": start, "at": now_utc()}
    except Exception:  # a fault before the grant: logged as an error, never run as if granted; the traceback reaches stderr, exit 1
        write_log("", 0, "error", 1)
        raise
    slot, kind, code, waited, owned = None, None, 0, 0, False
    asked = time.monotonic()
    try:
        try:
            grant = acquire(store, host, nslots, entry, wait_s)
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
            code = run_cmd(cmd, slot)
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
        write_log(slot or "", waited, kind or "stopped", code)
    return code


# ---------------------------------------------------------------- command line

class OneLineParser(argparse.ArgumentParser):
    """A bad argument prints one usage line on stderr and exits 2."""

    def error(self, message):
        print("usage: compile-queue run [--repo-dir D] [--remote R] [--wait S] -- CMD... | waits; " + message.replace("\n", " "), file=sys.stderr)
        sys.exit(2)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    cmd = []
    if "--" in argv:
        cut = argv.index("--")
        argv, cmd = argv[:cut], argv[cut + 1:]
    p = OneLineParser(prog="compile-queue", description="The Mac-wide queue for compiles.")
    sub = p.add_subparsers(dest="verb", required=True)
    run = sub.add_parser("run")
    run.add_argument("--repo-dir")
    run.add_argument("--remote")
    run.add_argument("--wait", type=float)
    sub.add_parser("waits")
    args = p.parse_args(argv)
    if args.verb == "waits":
        return cmd_waits()
    if not cmd:
        p.error("say the command after --")
    args.cmd = cmd
    return cmd_run(args)


if __name__ == "__main__":
    sys.exit(main())
