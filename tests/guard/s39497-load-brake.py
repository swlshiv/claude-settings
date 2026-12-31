# section 39497
FAMILY = "load-brake"
import override as _lb_override  # the offer line's one home (hooks/override.py)
import guard_load_brake as _lb_brake  # the sweep line's one home (LOAD_SWEEP, hooks/guard_load_brake.py)
# The machine-load brake. On a start call only (Agent, Task, Workflow, mcp__ccd_session__start_session)
# the guard reads the machine's load once: memory in use as a share of this machine's memory, and disk free on
# the home drive (the root drive in a cloud session) in GB against the drive's size. CPU is judged where
# hooks/limits.json has a row (darwin, and "cloud" below). On darwin (owner B1 a, 18:02 CST Dec 3 2026; scope 18:03 CST): the 5-minute load average per CPU against the
# limit in hooks/limits.json, row load-per-cpu-darwin (4.0, owner 23:48 CST Dec 9 2026). A 200 ms CPU tick sample is still never read
# (decision machine-load-brake). It counts no claude process and no running
# lane. A GB here is 2**30 bytes, as df -k and PowerShell 1GB give. The levels:
#   busy  memory over 80%, or disk free under the smaller of 10% of the disk and 15 GB. An Agent or Task call
#         passes busy only when run_in_background is absent or exactly false. Any other value (true, a string,
#         null, a number) is refused. Any Workflow is refused. The refusal says to wait for the load to drop, or
#         to make this an Agent call that leaves run_in_background out or sets it false. A disk reading
#         names free disk space instead.
#   full  memory over 90%, or disk free under the smaller of 15% of the disk and 5 GB. Every lane call is refused,
#         an Agent or Task call too. In a cloud session a full disk or memory over 90% refuses a start (CLOUD, below).
# The refusal names the reading that tripped it. A read that fails, or a reading left unread, counts as normal.
# CPU CONTRACT (the names the CPU cases below pin). load_verdict(caller) in hooks/guard_load_brake.py returns a dict:
# "cpu" is "over" or "ok", and "action" is the caller's word for an over CPU. Callers: "agent" (Agent, Task and Workflow
# starts), "lint" (a background lint start), "ready-checks" (the ready checks of merge --ready), "combine", "compile-queue",
# "sim-lease", "session-start". Actions:
# "refuse", "wait", "merge alone". read_load() carries the CPU in its one reading: os.getloadavg index 1 (the
# 5-minute value) divided by os.cpu_count(). The verdict judges that reading. Over is at or above the limit (4.0 Busy, 8.0 Full).
# A cloud session is judged by the row of platform "cloud", never "linux": its load is the 5-minute load over the usable CPUs, the
# smaller of os.sched_getaffinity and the quota in /sys/fs/cgroup/cpu.max (CLOUD CPU, below).
# A platform with no row (win32, linux) reads CPU "ok". A reading dict with no CPU key counts as CPU normal, so every
# reading-dict case stays green. The reading's key for the CPU is the builder's choice; no case pins its name. An agent's own shell or file write reads once and is refused at full only
# (A RUNNING AGENT, below). Every other tool reads no load. The read starts no child process, writes no file,
# and sleeps for no wait.
# Not pinned: start_session at busy.
#
# THE SEAM. The cases drive the guard in a probe process that imports guard.py (GUARD_UNDER_TEST
# honored), patches the function below, and calls main() with the real stdin payload. The
# builder must honor this contract:
#   read_load()    a function in guard.py, or in a guard_*.py module that guard.py imports. It takes
#                  no argument and does every OS read. It returns a dict with the keys memory_pct
#                  (percent of physical memory IN USE), disk_free_gb and disk_total_gb (GB FREE and GB
#                  TOTAL on the home drive (the root drive in a cloud session), never clamped to 0-100). It returns no
#                  cpu_pct key. A
#                  missing key or a None is an unread reading, which counts as normal. read_load may
#                  raise: every reading then counts as normal. It returns no claude_procs, and a
#                  claude_procs key in a reading changes nothing. A cpu_pct key in a stub reading changes
#                  nothing either: a change that still reads the CPU refuses on those stubs and fails here.
#                  The OS sources, all faked by THE FAKE HOST: darwin reads memory through sysctlbyname;
#                  linux reads memory from /proc/meminfo (MemTotal and MemAvailable); both read the disk through
#                  shutil.disk_usage: the home folder, or "/"
#                  in a cloud session. Neither reads the CPU ticks nor waits. The load average is read here
#                  too, for the CPU key (see CPU CONTRACT above).
# The judge must call it by its bare name, so the probe's patch (set on every guard module that
# holds the name) is the function that runs. A function the probe cannot replace fails every case.
# The reading of a call is one read_load() per start call, and none on any other call.
# THE FAKE HOST. A case with a `fake` spec runs the real read_load under fakes, in the probe, and judges the
# call on what it read. The fake sets sys.platform, ctypes.CDLL and ctypes.cdll, os.getloadavg and os.cpu_count
# (the load average and the CPU count: `load` is the 1-minute value, `load5` the 5-minute, `cpus` the count,
# `no_loadavg` makes the read raise), os.sched_getaffinity (`affinity` CPUs, `cpus` when None), shutil.disk_usage,
# and the /proc/stat and /sys/fs/cgroup/cpu.max files (builtins.open and io.open; `cpu_max` is the latter's text, and
# None makes the file missing). The guard reads cpu.max with open, so the fake reaches it.
# The fake counts what it served, as out["served"]: a case checks the load average was read before it judges it.
# Each source is restored before the judge runs. Tick samples: a base sample, then one that adds the case's
# busy share, so a reader that reads the ticks would see that share. `tick_reads` counts each read of them.
# THE WAITS. Every time.sleep the probe makes is counted in `sleeps`, and nothing waits. On Windows the probe
# also counts each GetSystemTimes call (`GetSystemTimes`). A judge with no `reading` and no `fake` runs the
# real reader on this host (the live judge), so its waits and tick calls are the lane call's own.
# A fake case must start no child process; the probe counts them and the case checks the count.
# The probe also counts the child processes a run starts (subprocess.Popen, os.system, os.spawn*,
# os.posix_spawn*, os.startfile), which is the harness's process seam for the "zero children" cases.
LB_PROBE = r"""
import builtins, importlib.machinery, importlib.util, io, json, os, subprocess, sys, time, types
from unittest import mock
guard_path, side, spec = sys.argv[1], sys.argv[2], json.loads(sys.argv[3])
children = []
sleeps = []
disk_paths = []   # each path that shutil.disk_usage is asked for under THE FAKE HOST, in order


def disk_read(path, usage):
    disk_paths.append(str(path))
    return usage
time.sleep = lambda seconds: sleeps.append(seconds)   # counted, never waited on
real_popen = subprocess.Popen
in_popen = [0]


# Python 3.13+ may start a Popen child through os.posix_spawn, so the os-level counters skip calls made
# inside a counted Popen: one child counts once.
class CountingPopen(real_popen):
    def __init__(self, *args, **kwargs):
        children.append(str(args[0] if args else kwargs.get("args"))[:80])
        in_popen[0] += 1
        try:
            super().__init__(*args, **kwargs)
        finally:
            in_popen[0] -= 1


subprocess.Popen = CountingPopen


def counted(name, real):
    def call(*args, **kwargs):
        if not in_popen[0]:
            children.append(name)
        return real(*args, **kwargs)
    return call


for name in ("system", "spawnv", "spawnve", "spawnvp", "spawnvpe", "posix_spawn", "posix_spawnp",
             "startfile"):
    if hasattr(os, name):
        setattr(os, name, counted(name, getattr(os, name)))


def listing():
    return sorted(os.path.join(folder, n) for top in spec.get("watch", [])
                  for folder, _, names in os.walk(top) for n in names)


GB = 2 ** 30


# Run `read` with every OS source faked, then restore each one: the platform, the Mach ticks and
# memory level (darwin), the load average, the disk and /proc/stat. The waits stay counted, not waited on.
def under_fake(read, fake):
    real_open = open
    busy = int(fake["busy"])
    samples = [(1000, 0, 9000, 0), (1000 + busy * 10, 0, 9000 + (100 - busy) * 10, 0)]   # (user, system, idle, nice)
    calls = {"ticks": 0, "stat": 0}

    def sample(counter):
        # A read past 100 raises, so a loop with no bound fails its case instead of hanging the run.
        calls[counter] += 1
        if calls[counter] > 100:
            raise RuntimeError("the fake host gave more than 100 tick reads")
        return samples[min(calls[counter] - 1, len(samples) - 1)]

    def host_statistics(host, flavor, info, count):
        user, system, idle, nice = sample("ticks")
        target = getattr(info, "_obj", info)
        for index, value in enumerate((user, system, idle, nice)):
            target[index] = value
        return 0

    def sysctlbyname(name, oldp, oldlenp, newp, newlen):
        if name == b"kern.memorystatus_vm_pressure_level":
            if fake.get("pressure") == "unreadable":
                return -1
            getattr(oldp, "_obj", oldp).value = fake.get("pressure", 1)
            return 0
        getattr(oldp, "_obj", oldp).value = 100 - int(fake["memory"])
        return 0

    def cdll(*args, **kwargs):
        return types.SimpleNamespace(mach_host_self=lambda: 1, host_statistics=host_statistics,
                                     sysctlbyname=sysctlbyname)

    def stat_open(file, *args, **kwargs):
        if str(file) == "/proc/stat":
            user, system, idle, nice = sample("stat")
            return io.StringIO("cpu  %d %d %d %d 0 0 0 0 0 0\n" % (user, nice, system, idle))
        if str(file) == "/sys/fs/cgroup/cpu.max":
            if fake.get("cpu_max") is None:
                raise FileNotFoundError(2, "fake: no cpu.max", str(file))
            return io.StringIO(fake["cpu_max"])
        if str(file) == "/proc/meminfo":
            # MemAvailable leaves fake["memory"] percent of MemTotal in use. "unreadable" makes the read fail.
            if fake.get("meminfo") == "unreadable":
                raise OSError("fake: /proc/meminfo is unreadable")
            total = 1000000
            return io.StringIO("MemTotal: %d kB\nMemAvailable: %d kB\n" % (total, total - int(total * fake["memory"] / 100.0)))
        return real_open(file, *args, **kwargs)

    total, free = int(fake["disk_total_gb"] * GB), int(fake["disk_free_gb"] * GB)
    usage = types.SimpleNamespace(total=total, used=total - free, free=free)
    load, load5 = fake.get("load", 0.5), fake.get("load5", fake.get("load", 0.5))
    real_cpus = os.cpu_count
    served = {"loadavg": 0, "cpu_count": 0}

    def loadavg():
        served["loadavg"] += 1
        if fake.get("no_loadavg"):
            raise AttributeError("fake: this platform has no load average")
        return (load, load5, load)

    def cpu_count():
        served["cpu_count"] += 1
        return fake.get("cpus") or real_cpus()

    def affinity(pid=0):
        return set(range(fake.get("affinity") or fake.get("cpus") or real_cpus()))
    # `no_queue_bin`: bin/compile-queue is missing. Every way a guard can look for it (stat, lstat, access) fails for that name only.
    real_stat, real_lstat, real_access = os.stat, os.lstat, os.access

    def missing(name):
        return os.path.basename(str(name).rstrip("/")) == "compile-queue"

    def queue_stat(path, *args, **kwargs):
        if fake.get("no_queue_bin") and not isinstance(path, int) and missing(path):
            raise FileNotFoundError(2, "fake: no bin/compile-queue", str(path))
        return real_stat(path, *args, **kwargs)

    def queue_lstat(path, *args, **kwargs):
        if fake.get("no_queue_bin") and not isinstance(path, int) and missing(path):
            raise FileNotFoundError(2, "fake: no bin/compile-queue", str(path))
        return real_lstat(path, *args, **kwargs)

    def queue_access(path, *args, **kwargs):
        if fake.get("no_queue_bin") and not isinstance(path, int) and missing(path):
            return False
        return real_access(path, *args, **kwargs)
    with mock.patch.object(sys, "platform", fake["platform"]), \
            mock.patch("os.stat", queue_stat), mock.patch("os.lstat", queue_lstat), mock.patch("os.access", queue_access), \
            mock.patch("ctypes.CDLL", cdll), \
            mock.patch("ctypes.cdll", types.SimpleNamespace(LoadLibrary=cdll)), \
            mock.patch("os.getloadavg", loadavg, create=True), \
            mock.patch("os.cpu_count", cpu_count), \
            mock.patch("os.sched_getaffinity", affinity, create=True), \
            mock.patch("shutil.disk_usage", lambda path: disk_read(path, usage)), \
            mock.patch("builtins.open", stat_open), mock.patch("io.open", stat_open):
        try:
            return read()
        finally:
            out["tick_reads"] = calls["ticks"] + calls["stat"]
            out["served"] = served


out = {"reads": 0}


# `call`, run under the host the spec's `loaded` names (its load average and CPU count, served as the fake host
# serves them), or as it stands when the spec names none.
def loaded(call):
    return under_fake(call, spec["loaded"]) if spec.get("loaded") else call()


if sys.platform == "win32":
    # The Windows CPU tick read is GetSystemTimes: count each call the reader makes, then make the real one.
    import ctypes
    kernel = ctypes.windll.kernel32
    real_times = kernel.GetSystemTimes

    def counted_times(*args):
        out["GetSystemTimes"] = out.get("GetSystemTimes", 0) + 1
        return real_times(*args)
    kernel.GetSystemTimes = counted_times
try:
    if spec.get("limits_file"):
        # The case's limits file is the one the brake reads: limits.limits_path is patched before the guard loads, so
        # an import-time read of the rows gets the case's rows too.
        sys.path.insert(0, os.path.dirname(guard_path))
        import limits as limits_module
        limits_module.limits_path = lambda: spec["limits_file"]
    # The loader is named, so a GUARD_UNDER_TEST copy with a .bak suffix loads like guard.py does.
    loader = importlib.util.spec_from_file_location(
        "guard_under_test", guard_path,
        loader=importlib.machinery.SourceFileLoader("guard_under_test", guard_path))
    g = importlib.util.module_from_spec(loader)
    loader.loader.exec_module(g)
    mods = [g] + [m for n, m in list(sys.modules.items()) if n.startswith("guard_") and m is not None]
    holders = [m for m in mods if hasattr(m, "read_load")]
    out["had_reader"] = bool(holders)

    def put(name, fn):
        for m in mods:
            if m is g or hasattr(m, name):
                setattr(m, name, fn)

    if "mac" in spec:   # this host stands in for the Mac, or for a machine that is none
        put("STARTED_STOP_PLATFORM", sys.platform if spec["mac"] else "another platform")
    before = listing()
    if spec.get("spy"):
        # The spy counts each open of the transcript path, through builtins.open and io.open, the two names a guard
        # reads a file by. The path is compared by its real path, so a link to the same file counts too.
        real_open, target = open, os.path.realpath(spec["spy"])

        def spy_open(file, *args, **kwargs):
            if isinstance(file, (str, bytes, os.PathLike)) and os.path.realpath(os.fsdecode(file)) == target:
                out["opened"] = out.get("opened", 0) + 1
            return real_open(file, *args, **kwargs)
        builtins.open = spy_open
        io.open = spy_open
    if spec["mode"] == "selfcheck_child":
        subprocess.run([sys.executable, "-c", "pass"])
    elif spec["mode"] == "selfcheck_open":
        open(spec["spy"], encoding="utf-8").close()
    elif spec["mode"] == "verdict":
        # load_verdict(caller), called on the module that holds it, under THE FAKE HOST. A module with no such name
        # leaves out["missing"] set, and the case reads that as no verdict.
        holder = next((m for m in mods if hasattr(m, "load_verdict")), None)
        out["missing"] = holder is None
        if holder is not None:
            out["verdict"] = under_fake(lambda: holder.load_verdict(spec["caller"]), spec["fake"])
    elif spec["mode"] == "start":
        # The SessionStart flag: start_check.flag_text on a startup payload, under THE FAKE HOST. guard is the module
        # this probe loaded, so the flag reads the same brake the calls do.
        sys.path.insert(0, os.path.dirname(guard_path))
        sys.modules.setdefault("guard", g)
        import start_check
        out["flag"] = under_fake(lambda: start_check.flag_text({"source": "startup"}), spec["fake"])
    elif spec["mode"] == "reader":
        if not holders:
            out["missing"] = True
        else:
            try:
                if "fake" in spec:
                    out["reading"] = under_fake(holders[0].read_load, spec["fake"])
                else:
                    out["reading"] = holders[0].read_load()
            except Exception as exc:
                out["raised"] = type(exc).__name__ + ": " + str(exc)[:80]
    else:
        if "fake" in spec and holders:
            spec["reading"] = under_fake(holders[0].read_load, spec["fake"])
        if "reading" in spec:
            later = list(spec.get("later") or [])   # the readings after the first, in order; the last one stays

            def read_load():
                out["reads"] += 1
                now = spec["reading"]
                if out["reads"] > 1 and later:
                    now = later[min(out["reads"] - 2, len(later) - 1)]
                if now == "raise":
                    raise OSError("fake read failure")
                return dict(now)
            put("read_load", read_load)
        # A hold runs on a clock of its own, which only its sleeps move. A case that names no `later` holds nothing: it reads
        # today's stop, as the limits row at 0 gives it.
        if spec.get("later") is None:
            put("cpu_hold_seconds", lambda: 0)
        else:
            def grant():   # the file that the owner's typed `override load-brake` leaves for this session, written once
                import override
                path = override._path(os.environ["CLAUDE_CODE_SESSION_ID"])
                if not os.path.exists(path):
                    override._write(path, {"kind": override.ONCE_RULE, "rule": "load-brake", "until": "2999-01-01T00:00:00+00:00"})

            class HoldClock:
                now = 1000.0
                monotonic = staticmethod(lambda: HoldClock.now)

                @staticmethod
                def sleep(seconds):
                    HoldClock.now += seconds
                    out["held"] = HoldClock.now - 1000.0
                    if spec.get("lift") == "during":
                        grant()

                def __getattr__(self, name):
                    return getattr(time, name)
            sys.modules["guard_load_brake"].time = HoldClock()
            out["held"] = 0.0
            if spec.get("lift") == "before":
                grant()
        # floor_call reads floor_hit from guard_rule9, so put() patches that module's name as well as guard's own.
        if spec.get("patch_floor") == "deny":
            put("floor_hit", lambda tool, tool_input: "haiku")
        elif spec.get("patch_floor") == "read":
            put("floor_hit", lambda tool, tool_input: g.read_load() and "")
        try:
            if spec["mode"] == "hit":
                # The brake's two functions, called direct on the call's own payload (the probe's stdin), so a
                # case reads each pair they return, not only the decision.
                body = json.loads(sys.stdin.read())
                out["hit"] = list(g.load_hit(body.get("tool_name"), body.get("tool_input")))
                # A guard with no running_agent_hit records None, which the check reports as a missing name.
                running_hit = getattr(g, "running_agent_hit", None)
                out["running"] = list(running_hit(body, body.get("tool_name"))) if running_hit else None
            else:
                loaded(g.main)
        except SystemExit:
            pass
    out["files"] = [p for p in listing() if p not in before]
except Exception as exc:
    out["probe_error"] = type(exc).__name__ + ": " + str(exc)[:200]
out["sleeps"] = len(sleeps)
out["children"] = children
out["disk_paths"] = disk_paths
with open(side, "w", encoding="utf-8") as handle:
    json.dump(out, handle, default=str)
if out.get("probe_error"):
    sys.exit("probe: " + out["probe_error"])   # decide() reads a non-zero exit as an error, never an allow
"""

LB_DIR = os.path.join(ROOT, "loadbrake")
LB_TOOLS = (("Agent", "Agent"), ("Task", "Task"), ("Workflow", "Workflow"),
            ("start_session", "mcp__ccd_session__start_session"))
# These cases test the load brake, so each Agent, Task and Workflow start names a Prior work line and passes that other rule
# (rule spawn-searches-existing-builds). A named line passes without a search. The text matches the owner-judge default.
LB_PRIOR_WORK = "Prior work: fixture default, no real build"
LB_LANE_INPUT = {
    "Agent": {"description": "d", "prompt": "x\n" + LB_PRIOR_WORK, "model": "sonnet"},
    "Task": {"description": "d", "prompt": "x\n" + LB_PRIOR_WORK, "model": "sonnet"},
    "Workflow": {"script": _flow("sonnet").replace("prompt: 'x'", "prompt: 'x\\n" + LB_PRIOR_WORK + "'")},
    "mcp__ccd_session__start_session": {"initiation": "user_asked", "prompt": "x", "model": "sonnet"},
}
LB_NORMAL = {"memory_pct": 40.0, "disk_free_gb": 500.0, "disk_total_gb": 926.0}
LB_ALL_HIGH = {"memory_pct": 99.0, "disk_free_gb": 1.0, "disk_total_gb": 926.0}
# The tools that take run_in_background. At busy, only an absent or exactly false value passes.
LB_SPAWNS = (("Agent", "Agent"), ("Task", "Task"))
LB_BG = ((True, "run_in_background true"), (None, "run_in_background left out"),
         (False, "run_in_background false"))
LB_REMEDY = re.compile(re.escape("Wait until the load drops, or make this an Agent call that leaves "
                                 "run_in_background out or sets it false."), re.I)
LB_FREE_DISK = re.compile(r"free disk space", re.I)   # the disk reading's remedy
LB_FOREGROUND = re.compile(r"foreground", re.I)   # a busy refusal of an Agent or Task call never says this
LB_BUSY_CITE = re.compile(r"starts no new lane or agent")   # the decision cite of a busy or full refusal
LB_NO_NEW = re.compile(r"No new lane or agent starts")   # the first sentence of a full refusal
LB_RUN_CITE = re.compile(r"stops a running agent")   # the decision cite of a running agent's full refusal


def lb_gb(free, total):
    """A disk reading as a refusal words it: free GB to one place, total GB to a whole number."""
    return re.compile(re.escape("disk %.1f GB free of %.0f GB" % (free, total)))


def lb_fake(platform, busy=10.0, load=0.5, memory=40, disk_total=926.0, disk_free=500.0, meminfo="read",
            load5=None, cpus=15, no_loadavg=False, no_queue_bin=False, pressure=1, affinity=None, cpu_max=None):
    """A fake host for THE FAKE HOST: `busy` the CPU share the tick samples would show, `load` the 1-minute
    load average, `load5` the 5-minute one (`load` when None), `cpus` the CPU count, `memory` the percent in use,
    and the disk in GB. `no_loadavg` makes the load average unreadable, as on Windows. The defaults are a quiet
    host with room on the disk, and 15 CPUs, so a fixed load reads the same on every machine. `no_queue_bin` makes
    bin/compile-queue missing, as in a checkout that has no queue launcher. `affinity` is the CPUs this process may use
    (`cpus` when None) and `cpu_max` the cgroup quota file's text (no file when None)."""
    return {"platform": platform, "busy": busy, "load": load, "load5": load if load5 is None else load5,
            "cpus": cpus, "no_loadavg": no_loadavg, "memory": memory,
            "disk_total_gb": disk_total, "disk_free_gb": disk_free, "meminfo": meminfo, "no_queue_bin": no_queue_bin,
            "pressure": pressure, "affinity": affinity, "cpu_max": cpu_max}


def lb_reading(**changes):
    """A normal reading with the named readings changed."""
    return dict(LB_NORMAL, **changes)


def lb_lane_input(tool, background=None):
    """The input of a start call. `background` is run_in_background: True, False, or None to
    leave it out. Only Agent and Task take it."""
    given = dict(LB_LANE_INPUT[tool])
    if background is not None and tool in dict(LB_SPAWNS).values():
        given["run_in_background"] = background
    return given


def lb_spawn_input(tool, value):
    """A spawn call whose run_in_background is `value` exactly as given: a string, null or a number included."""
    return dict(LB_LANE_INPUT[tool], run_in_background=value)




LB_HOST_ID = "local_0a1b2c3d-0000-4000-8000-00000000abcd"   # the desktop app's id for the session under test


def lb_hat_checkout(where, hat, holder, line="holder"):
    """Make `where` a checkout whose fetched lease ref of `hat` names `holder` on its `line`. An empty holder makes a checkout with
    no lease."""
    def git(*args, text=""):
        done = subprocess.run(["git", "-C", where, "-c", "user.name=t", "-c", "user.email=t@example.com"] + list(args), input=text,
                              capture_output=True, text=True, timeout=60)
        if done.returncode:
            raise RuntimeError("git %s: %s" % (args[0], done.stderr[-160:]))
        return done.stdout.strip()
    git("init", "-q")
    if holder:
        tree = git("hash-object", "-w", "-t", "tree", "--stdin")
        lease_commit = git("commit-tree", tree, text="lease %s\n\n%sholder: %s\n" % (
            hat, "local: %s\n" % holder if line == "local" else "", "another" if line == "local" else holder))
        git("update-ref", "refs/remotes/origin/lease/" + hat, lease_commit)


def lb_run(tool, spec, tool_input=None, event=None, agent=None, remote=None, own_env=None, transcript=None,
           spy=False, limits_rows=None, mode=None, clock=None, desktop=None, hat=None, mac=True, files=None):
    """One guard run in the probe. `desktop` is the desktop app's record of this session (a dict, or a str written as it is), put in
    a home folder of the run with the env id that names it; None leaves both out, and `mac` says whether that app runs on a Mac. `hat` is (hat, holder), with
    an optional place and lease line: the cwd becomes a checkout, and the fetched lease ref of that hat names the holder there, or in
    the "project" checkout (CLAUDE_PROJECT_DIR) or the "clone" that the files of the config folder's hooks link into. Returns (decision, reason, side): the decision the run printed,
    and what the probe saw (reads, children, files, had_reader, reading, opened...). `agent` is the payload's
    agent_id, so the call is an agent's own; None leaves it out (the orchestrator's call). `remote` is the
    value of CLAUDE_CODE_REMOTE; None leaves it unset. The runner's own value never reaches a case, so
    every case judges a local machine unless it names `remote`. `own_env` is a dict of env values that name the
    session's own id (CLAUDE_CODE_REMOTE_SESSION_ID); None leaves it unset, as the runner's value is never kept.
    `transcript` is the payload's transcript_path: a list of JSONL lines written to the run folder. `spy` counts the opens of that transcript path, into side["opened"].
    `files` maps a path under the run's cwd to its text, written before the run."""
    os.makedirs(LB_DIR, exist_ok=True)
    run = tempfile.mkdtemp(dir=LB_DIR)
    try:
        dirs = {name: os.path.join(run, name) for name in ("cfg", "tmp", "side", "cwd")}
        for path in dirs.values():
            os.makedirs(path)
        for name, text in (files or {}).items():
            path = os.path.join(dirs["cwd"], name)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(text)
        side_file = os.path.join(dirs["side"], "probe.json")
        spec = dict(spec, watch=[dirs["cfg"], dirs["tmp"]])
        if limits_rows is not None:
            # The case's own limits file, beside the run folders and outside the watched ones. The probe reads it in place
            # of hooks/limits.json (limits_file). A str is written as it is: a limits file that does not parse (a broken file).
            limits_file = os.path.join(run, "limits.json")
            with open(limits_file, "w", encoding="utf-8") as handle:
                handle.write(limits_rows if isinstance(limits_rows, str) else json.dumps({"rows": limits_rows}))
            spec = dict(spec, limits_file=limits_file)
        if event:
            body = {"hook_event_name": event}
        else:
            given = LB_LANE_INPUT[tool] if tool_input is None else tool_input
            body = {"tool_name": tool, "tool_input": {
                k: v.replace("{cwd}", dirs["cwd"]).replace("{handoffs}", os.path.join(dirs["cfg"], "handoffs"))
                .replace("{session}", "lb-" + os.path.basename(run)) if isinstance(v, str) else v
                for k, v in given.items()}}
        body["cwd"] = dirs["cwd"]
        body["session_id"] = "lb-" + os.path.basename(run)
        if mode is not None:
            # The owner's brake-mode file (decision machine-load-brake): <config dir>/state/brake-mode.json, seeded before the
            # run. A str is written as it is (a corrupt file), any other value as JSON. The spy counts its opens (side["opened"]).
            os.makedirs(os.path.join(dirs["cfg"], "state"))
            mode_path = os.path.join(dirs["cfg"], "state", "brake-mode.json")
            with open(mode_path, "w", encoding="utf-8") as handle:
                handle.write(mode if isinstance(mode, str) else json.dumps(mode))
            spec = dict(spec, spy=mode_path)
        if agent is not None:
            body["agent_id"], body["agent_type"] = agent, "general-purpose"
        if transcript is not None:
            # The transcript sits in the run folder, outside cfg and tmp, so the file listing never counts it.
            path = os.path.join(run, "transcript.jsonl")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("".join(line + "\n" for line in transcript))
            body["transcript_path"] = path
            if spy:
                spec = dict(spec, spy=path)
        env = dict(os.environ)
        for name in ("TMPDIR", "TEMP", "TMP"):
            env[name] = dirs["tmp"]
        env["CLAUDE_CONFIG_DIR"] = dirs["cfg"]
        env.pop("LOCAL_TIME_NOW", None)   # the clock home (hooks/local_time.py) reads the real time unless a case injects one
        if clock is not None:
            env["LOCAL_TIME_NOW"] = clock
        env.pop("CLAUDE_CODE_SESSION_ID", None)
        env.pop("CLAUDE_CODE_REMOTE", None)
        env.pop("CLAUDE_CODE_HOST_SESSION_ID", None)   # the desktop app sets one: only a case with `desktop` has one
        env.pop("CLAUDE_PROJECT_DIR", None)
        if desktop is not None:
            spec = dict(spec, mac=mac)
            home = os.path.join(run, "home")
            folder = os.path.join(home, "Library", "Application Support", "Claude", "claude-code-sessions", "a", "b")
            os.makedirs(folder)
            with open(os.path.join(folder, LB_HOST_ID + ".json"), "w", encoding="utf-8") as handle:
                handle.write(desktop if isinstance(desktop, str) else json.dumps(desktop))
            env["HOME"] = env["USERPROFILE"] = home
            env.pop("APPDATA", None)
            env["CLAUDE_CODE_HOST_SESSION_ID"] = LB_HOST_ID
        if hat is not None:
            name, holder, place, line = tuple(hat) + ("cwd", "holder")[len(hat) - 2:]
            lb_hat_checkout(dirs["cwd"], name, holder if place == "cwd" else "", line)
            if place != "cwd":
                other = os.path.join(run, place)
                os.makedirs(other)
                lb_hat_checkout(other, name, holder, line)
                if place == "project":
                    env["CLAUDE_PROJECT_DIR"] = other
                else:   # as installed on the Mac: a plain hooks folder whose files link into the clone
                    os.makedirs(os.path.join(other, "hooks"))
                    os.makedirs(os.path.join(dirs["cfg"], "hooks"))
                    with open(os.path.join(other, "hooks", "guard.py"), "w", encoding="utf-8") as handle:
                        handle.write("")
                    os.symlink(os.path.join(other, "hooks", "guard.py"), os.path.join(dirs["cfg"], "hooks", "guard.py"))
        env.pop("CLAUDE_CODE_REMOTE_SESSION_ID", None)   # this container sets one: only a case that names it has one
        env.pop("CI", None)               # CI and GITHUB_ACTIONS turn the compile queue off: a case sets them through own_env
        env.pop("GITHUB_ACTIONS", None)   # or judges a local machine, whatever runs the suite
        if spec.get("lift"):
            env["CLAUDE_CODE_SESSION_ID"] = body["session_id"]   # the session that the owner's grant is written for
        if own_env:
            env.update(own_env)
        if remote is not None:
            env["CLAUDE_CODE_REMOTE"] = remote
        env["CLAUDE_GUARD_ROOT_PID"] = str(os.getpid())   # the suite stands in for `claude`
        done = subprocess.run([sys.executable, "-c", LB_PROBE, GUARD, side_file, json.dumps(spec)],
                              input=json.dumps(body), capture_output=True, text=True, env=env,
                              timeout=120)
        try:
            with open(side_file, "r", encoding="utf-8") as handle:
                side = json.load(handle)
        except Exception:
            return "error", "the probe wrote nothing: " + done.stderr.strip()[-160:], {}
        if side.get("probe_error"):
            return "error", "the probe failed: " + side["probe_error"], side
        decision, reason = read_decision(done.stdout)
        return decision, reason, side
    finally:
        shutil.rmtree(run, ignore_errors=True)


def lb_names(word, *numbers, percent=True):
    """Patterns a refusal's reason must match to name a reading: the word, and one of the numbers
    (a reading spelled whole, rounded or to one place) followed by % or the word percent."""
    tail = r"\s*(?:%|percent)" if percent else ""
    return (re.compile(word, re.I), re.compile(
        r"(?<![\d.])(?:%s)(?!\d)(?!\.\d)%s" %("|".join(re.escape(n) for n in numbers), tail)))


def lb_decision_check(tool, reading, want, names=(), background=None, tool_input=None, reads=1, lacks=(),
                      fake=None, agent=None, remote=None, own_env=None, transcript=None, spy=False,
                      disk_paths=None, disk_reads=None, loaded=None, limits_rows=None, mode=None, clock=None,
                      desktop=None, hat=None, mac=True):
    """A start call under a forced reading, or under THE FAKE HOST when `fake` is given (then `reading`
    is unused and the real read_load runs). `background` is the call's run_in_background: True, False, or
    None to leave it out. `tool_input` replaces the whole input. `remote` is CLAUDE_CODE_REMOTE (see lb_run),
    and `own_env`, `transcript` and `spy` are lb_run's. `loaded` is a fake host whose load average and CPU count
    the judge runs under while `reading` is forced, so a judge that reads the load outside read_load meets it."""
    def check():
        given = lb_lane_input(tool, background) if tool_input is None else tool_input
        spec = {"mode": "judge", "fake": fake} if fake else {"mode": "judge", "reading": reading}
        if loaded:
            spec["loaded"] = loaded
        got, reason, side = lb_run(tool, spec, given, agent=agent, remote=remote, own_env=own_env,
                                   transcript=transcript, spy=spy, limits_rows=limits_rows, mode=mode, clock=clock,
                                   desktop=desktop, hat=hat, mac=mac)
        if got == "error":
            return False, reason
        called = side.get("reads")
        if fake and side["children"]:
            return False, "%d child process(es) started under the fake host: %s" % (
                len(side["children"]), side["children"][:3])
        if got != want:
            return False, "%s, want %s (the reader ran %s times): %s" % (got, want, called, reason[:80])
        if reads is not None and called != reads:
            return False, "%s as wanted, but the reader ran %s times, want %d" % (got, called, reads)
        if disk_reads is not None and len(side.get("disk_paths", [])) != disk_reads:
            return False, "the start read the disk %d time(s), want %d" % (len(side.get("disk_paths", [])), disk_reads)
        if disk_paths is not None:
            want_paths = disk_paths() if callable(disk_paths) else disk_paths
            if side.get("disk_paths") != want_paths:
                return False, "the disk reads %r, want %r" % (side.get("disk_paths"), want_paths)
        if got == "allow" and side["files"]:
            return False, "an allowed lane call wrote %d file(s)" % len(side["files"])
        for pattern in names:
            if not pattern.search(reason):
                return False, "the reason does not name the reading (%s): %s" % (
                    pattern.pattern[:30], reason[:100])
        for pattern in lacks:
            if pattern.search(reason):
                return False, "the reason matches %r, which it must not: %s" % (pattern.pattern[:30], reason[:100])
        return True, "%s, the reader ran %d time" % (got, called)
    return check


def lb_no_read_check(tool, tool_input=None, event=None, agent=None, remote=None):
    """A call that reads no load under the worst reading: one that is not a lane start, or a lane start in a
    cloud session (`remote` "true"), where the brake is skipped and the reader is never called."""
    def check():
        got, reason, side = lb_run(tool, {"mode": "judge", "reading": LB_ALL_HIGH}, tool_input, event, agent,
                                   remote=remote)
        if got == "error":
            return False, reason
        if got != "allow":
            return False, "%s, want allow: %s" % (got, reason[:90])
        if side.get("reads"):
            return False, "the call read the load (%s read_load)" % side.get("reads")
        return True, "allow, no read"
    return check


def lb_real_children_check(tool, background=None):
    """A start call with the real reader starts no child process, whatever the machine reads
    and whatever the call is then judged."""
    def check():
        got, reason, side = lb_run(tool, {"mode": "judge"}, lb_lane_input(tool, background))
        if got == "error":
            return False, reason
        if not side.get("had_reader"):
            return False, "the guard has no read_load, so no real reading was taken"
        if side["children"]:
            return False, "%d child process(es) started: %s" % (len(side["children"]), side["children"][:3])
        return True, "%s, no child process" % got
    return check


def lb_reader(spec_check):
    """A check on the real read_load, called alone. `spec_check(side)` returns (ok, note)."""
    def check():
        got, reason, side = lb_run(None, {"mode": "reader"}, tool_input={})
        if got == "error":
            return False, reason
        if side.get("missing"):
            return False, "no read_load function in guard.py or a guard_*.py module"
        return spec_check(side)
    return check


def lb_reader_fake(fake, spec_check, side_check=False, limits_rows=None):
    """The real read_load under THE FAKE HOST, called alone. `spec_check(reading)` returns (ok, note), or
    `spec_check(side)` when side_check is set, for the probe's own counts. The read must start no child
    process and write no file, and must not raise."""
    def check():
        got, reason, side = lb_run(None, {"mode": "reader", "fake": fake}, tool_input={},
                                   limits_rows=limits_rows() if callable(limits_rows) else limits_rows)
        if got == "error":
            return False, reason
        if side.get("missing"):
            return False, "no read_load function in guard.py or a guard_*.py module"
        if side.get("raised"):
            return False, "read_load raised under the fake host: %s" % side["raised"]
        if side["children"]:
            return False, "read_load started %d child process(es): %s" % (len(side["children"]), side["children"][:3])
        if side["files"]:
            return False, "read_load wrote %d file(s): %s" % (len(side["files"]), side["files"][:2])
        if side_check:
            return spec_check(side)
        return spec_check(side.get("reading") or {})
    return check


def lb_gb_unclamped(reading):
    """A 926 GB disk with 119 GB free reads disk_total_gb 926 and disk_free_gb 119, not a value clamped to 100."""
    total, free = reading.get("disk_total_gb"), reading.get("disk_free_gb")
    if total is None or free is None:
        return False, "read_load left disk_free_gb or disk_total_gb unset: %r" % (reading,)
    ok = abs(total - 926.0) < 0.01 and abs(free - 119.0) < 0.01
    return ok, "disk_free_gb %s, disk_total_gb %s, want 119 and 926" % (free, total)


def lb_reader_children(side):
    if side["children"]:
        return False, "read_load started %d child process(es): %s" % (len(side["children"]), side["children"][:3])
    return True, "no child process"


def lb_reader_files(side):
    if side["files"]:
        return False, "read_load wrote %d file(s): %s" % (len(side["files"]), side["files"][:2])
    return True, "no file written"


def lb_reader_shape(side):
    supported = sys.platform in ("win32", "darwin")
    if side.get("raised"):
        if supported:
            return False, "exception raised in read_load on %s: %s" % (sys.platform, side["raised"])
        return True, "read_load raised on %s, which counts as normal" % sys.platform
    reading = side.get("reading")
    if not isinstance(reading, dict):
        return False, "read_load returned %r, want a dict" % (reading,)
    if "claude_procs" in reading:
        return False, "read_load still returns claude_procs, the process count the owner dropped"
    if "cpu_pct" in reading:
        return False, "read_load still returns cpu_pct %r, the CPU reading the owner dropped" % (reading["cpu_pct"],)
    for key in ("memory_pct",):
        value = reading.get(key)
        if value is None:
            continue
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 100:
            return False, "%s is %r, want a number in range" % (key, value)
    for key in ("disk_free_gb", "disk_total_gb"):
        value = reading.get(key)
        if value is None:
            continue
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
            return False, "%s is %r, want a number of GB" % (key, value)
    if supported:
        need = ("memory_pct", "disk_free_gb", "disk_total_gb")
        unread = [key for key in need if reading.get(key) is None]
        if unread:
            return False, "read_load left %s unread on %s" % (", ".join(unread), sys.platform)
        if not (reading["memory_pct"] > 0 and reading["disk_free_gb"] > 0):
            return False, "memory_pct and disk_free_gb read 0: %r" % (reading,)
        if reading["disk_free_gb"] > reading["disk_total_gb"]:
            return False, "disk_free_gb %r is over disk_total_gb %r" % (
                reading["disk_free_gb"], reading["disk_total_gb"])
    return True, "%s" % {k: reading[k] for k in sorted(reading)}


def lb_probe_child_check():
    got, reason, side = lb_run(None, {"mode": "selfcheck_child"}, tool_input={})
    if got == "error":
        return False, reason
    return (len(side["children"]) == 1,
            "the probe counted %d child(ren), want 1" % len(side["children"]))


def lb_probe_patch_check():
    got, reason, side = lb_run("Agent", {"mode": "judge", "patch_floor": "deny"})
    if got == "error":
        return False, reason
    return (got == "deny" and "floor" in reason,
            "a patched floor_hit gave %s: %s, want a floor deny" % (got, reason[:60]))


def lb_probe_reads_check():
    # A Bash call, so that the brake's own read of a lane call does not add to the count.
    got, reason, side = lb_run("Bash", {"mode": "judge", "reading": LB_NORMAL, "patch_floor": "read"},
                               {"command": "echo hi"})
    if got == "error":
        return False, reason
    return (got == "allow" and side["reads"] == 1 and not side["files"],
            "a patched read_load called once was counted %s times, the call was %s, %d file(s) written" % (
                side["reads"], got, len(side["files"])))


# A stand-in guard whose own reader reads busy. It denies on a busy reading and allows otherwise.
LB_STAND_IN = '''import json, sys


def read_load():
    return {"memory_pct": 99.0, "disk_free_gb": 500.0, "disk_total_gb": 926.0}


def main():
    sys.stdin.read()
    busy = read_load()["memory_pct"] > 90
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
          "permissionDecision": "deny" if busy else "allow", "permissionDecisionReason": "host busy"}}))


if __name__ == "__main__":
    main()
'''


def lb_neutral_default_check():
    """decide() gives a start call a neutral load unless the case names one (`load`), so a case about
    another rule never meets the host's load. A call that starts no lane runs the guard file itself. A Bash call
    is not here: only a heavy shell command reads the CPU, and lb_neutral_shell_check holds that claim."""
    global GUARD
    folder = os.path.join(ROOT, "neutral-load")
    os.makedirs(folder, exist_ok=True)
    stand_in = os.path.join(folder, "guard.py")
    with open(stand_in, "w", encoding="utf-8") as handle:
        handle.write(LB_STAND_IN)

    def judged(tool, **more):
        given = {"prompt": "x"} if tool == "Agent" else {"command": "echo hi"}
        return decide(dict({"raw": None, "tool": tool, "cwd": folder, "session": None, "env_path": None,
                            "config": None, "tool_input": given}, **more))[0]

    real, GUARD = GUARD, stand_in
    try:
        got = (judged("Agent"), judged("Agent", load=lb_reading(memory_pct=99.0)))
    finally:
        GUARD = real
    want = ("allow", "deny")
    return got == want, "a start call, a start call named busy: %s, want %s" % (got, want)


LB_CHECKS = []   # the checks that reach the real reader: the Windows slice runs these too


def lb_add(label, check, real=False):
    LOG_CHECKS_EXTRA.append(("load-brake: " + label, check))
    FIXTURELESS_CHECKS.add(check)
    if real:
        LB_CHECKS.append(check)


lb_add("probe control: a child process the probe starts is counted", lb_probe_child_check)
lb_add("probe control: a patch on a guard function reaches the judge", lb_probe_patch_check)
lb_add("probe control: a call to the patched read_load is counted", lb_probe_reads_check)
lb_add("neutral default: a lane call in another family's case meets a neutral load, not the host's",
       lb_neutral_default_check)


def lb_neutral_shell_check():
    """On a platform with a CPU row, decide() runs a heavy shell command of another family's case under the neutral probe with
    the neutral reading, so a host's busy CPU never refuses it (cpu_shell_hit reads the CPU). On a platform with no row the
    brake reads no CPU, so the command runs the guard directly. The command is captured; the guard run itself is real."""
    global _judged
    folder = os.path.join(ROOT, "neutral-load")
    os.makedirs(folder, exist_ok=True)
    captured = []

    def record(case, command, payload, env):
        captured.append(command)
        return real(case, command, payload, env)

    real = _judged
    case = {"raw": None, "tool": "Bash", "cwd": folder, "session": None, "env_path": None, "config": None,
            "tool_input": {"command": "pytest -q"}}
    _judged = record
    try:
        decide(case)
    finally:
        _judged = real
    if not captured:
        return False, "decide ran no guard call for a Bash case"
    command = captured[0]
    probed = command[1:3] == ["-c", LB_PROBE]
    if cpu_limit() is None and cpu_full_limit() is None:
        if probed:
            return False, "a platform with no CPU row runs a heavy Bash call under the probe: %r" % command[:3]
        return True, "no CPU row here: a heavy Bash call runs the guard directly, as the brake reads no CPU"
    if not probed:
        return False, "a heavy Bash call of another family's case runs the guard directly, not under the neutral probe: %r" % command[:3]
    spec = json.loads(command[-1])
    if spec.get("reading") != LB_NORMAL:
        return False, "the neutral probe's reading is %r, want the neutral reading %r" % (spec.get("reading"), LB_NORMAL)
    return True, "a heavy Bash call of another family's case runs under the neutral probe with the neutral reading"


lb_add("neutral default: a heavy shell command of another family's case runs under the neutral reading, not the host's CPU",
       lb_neutral_shell_check)


def lb_neutral_cloud_check():
    """A heavy shell case that sets CLAUDE_CODE_REMOTE=true is judged by the cloud row, whatever the host: on a host with no
    row of its own (a Linux CI runner) it still runs under the neutral reading, so a busy runner never refuses it."""
    import limits
    rows = [row for row in lb_limit_rows() if row.get("platform") not in (sys.platform, "cloud")]
    rows.append(lb_cpu_row(3.0, row_id="load-per-cpu-cloud", platform="cloud"))
    case = {"tool": "Bash", "tool_input": {"command": "pytest -q"}, "env": {"CLAUDE_CODE_REMOTE": "true"}}
    with mock.patch.object(limits, "rows", lambda path=None: rows), mock.patch.dict(os.environ):
        os.environ.pop("CLAUDE_CODE_REMOTE", None)
        if _reads_the_cpu(dict(case, env={})):
            return False, "scope: a local case on a host with no CPU row is probed, so the cloud case below proves nothing"
        probed = _reads_the_cpu(case)
    return probed, "a cloud heavy shell case on a host with no CPU row of its own runs the guard directly, on the live load"


lb_add("neutral default: a heavy shell command of a cloud case runs under the neutral reading on any host",
       lb_neutral_cloud_check)

LB_MEM_BUSY = lb_names("memory", "85.5", "85", "86")
LB_MEM_FULL = lb_names("memory", "97.2", "97")
LB_MEM99 = lb_names("memory", "99.0", "99")
LB_MEM90 = lb_names("memory", "90.0", "90")
LB_CPU_WORD = re.compile(r"cpu", re.I)   # a refusal that names the CPU at all

# Agent and Task: every way a call says run_in_background, at normal, busy and full. At busy only a value
# other than absent or false is refused.
for _short, _tool in LB_SPAWNS:
    for _bg, _say in LB_BG:
        lb_add("%s, normal reading, %s: allowed" % (_short, _say),
               lb_decision_check(_tool, LB_NORMAL, "allow", background=_bg))
        if _bg is True:
            lb_add("%s, memory 85.5%%, %s: busy, refused, names the reading, gives the wait or Agent-call remedy"
                   % (_short, _say),
                   lb_decision_check(_tool, lb_reading(memory_pct=85.5), "deny",
                                     LB_MEM_BUSY + (LB_REMEDY, LB_BUSY_CITE), background=_bg,
                                     lacks=(LB_FOREGROUND,)))
        else:
            lb_add("%s, memory 85.5%%, %s: busy, allowed" % (_short, _say),
                   lb_decision_check(_tool, lb_reading(memory_pct=85.5), "allow", background=_bg))
        lb_add("%s, memory 97.2%%, %s: full, refused, names the reading, says no new lane or agent starts"
               % (_short, _say),
               lb_decision_check(_tool, lb_reading(memory_pct=97.2), "deny", LB_MEM_FULL + (LB_NO_NEW,),
                                 background=_bg))
        lb_add("%s, a read that raises, %s: allowed" % (_short, _say),
               lb_decision_check(_tool, "raise", "allow", background=_bg))

# Workflow is refused at busy. start_session at busy is not pinned.
lb_add("Workflow, memory 85.5%: busy, refused, names the reading",
       lb_decision_check("Workflow", lb_reading(memory_pct=85.5), "deny", LB_MEM_BUSY))
lb_add("Workflow named, not scripted, memory 85.5%: busy, refused",
       lb_decision_check("Workflow", lb_reading(memory_pct=85.5), "deny", tool_input={"name": "audit"}))
for _short, _tool in (("Workflow", "Workflow"), ("start_session", "mcp__ccd_session__start_session")):
    lb_add("%s, normal reading: allowed" % _short, lb_decision_check(_tool, LB_NORMAL, "allow"))
    lb_add("%s, memory 97.2%%: full, refused, names the reading" % _short,
           lb_decision_check(_tool, lb_reading(memory_pct=97.2), "deny", LB_MEM_FULL))
    lb_add("%s, a read that raises: allowed" % _short, lb_decision_check(_tool, "raise", "allow"))

# The other readings, on Agent. Each trips on its own, and an absent or false run_in_background passes busy
# but not full.
lb_add("Agent, 9.4 GB free of 926 GB, run_in_background left out: busy, allowed",
       lb_decision_check("Agent", lb_reading(disk_free_gb=9.4, disk_total_gb=926.0), "allow"))
lb_add("Agent, 9.4 GB free of 926 GB, run_in_background true: busy, refused, names the reading and free disk space",
       lb_decision_check("Agent", lb_reading(disk_free_gb=9.4, disk_total_gb=926.0), "deny",
                         (lb_gb(9.4, 926), LB_FREE_DISK), background=True, lacks=(LB_FOREGROUND,)))
lb_add("Agent, 9.4 GB free of 926 GB, run_in_background false: busy, allowed",
       lb_decision_check("Agent", lb_reading(disk_free_gb=9.4, disk_total_gb=926.0), "allow", background=False))
lb_add("Agent, 3.1 GB free of 926 GB, run_in_background false: full, refused, names the reading",
       lb_decision_check("Agent", lb_reading(disk_free_gb=3.1, disk_total_gb=926.0), "deny", (lb_gb(3.1, 926),),
                         background=False))

# THE DISK LINE, on the real reader under THE FAKE HOST. Busy is free under the smaller of 10% of the disk and
# 15 GB; full is free under the smaller of 15% and 5 GB. A share rule would brake the 926 GB disk with 119 GB
# free (12.85%) and the 100 GB disk with 12 GB free (12%), which this line lets run.
lb_add("disk 926 GB, 119 GB free, run_in_background true: not busy, allowed",
       lb_decision_check("Agent", None, "allow", background=True,
                         fake=lb_fake("darwin", disk_total=926.0, disk_free=119.0)))
# The 15 GB cap pins here: 50 GB is under 10% of 926 GB (92.6 GB) but not under 15 GB, so a share-only busy
# line would refuse it.
lb_add("disk 926 GB, 50 GB free, run_in_background true: not busy, allowed",
       lb_decision_check("Agent", None, "allow", background=True,
                         fake=lb_fake("darwin", disk_total=926.0, disk_free=50.0)))
lb_add("disk 926 GB, 10 GB free, run_in_background true: busy, refused, names disk 10.0 GB free of 926 GB",
       lb_decision_check("Agent", None, "deny", (lb_gb(10.0, 926), LB_FREE_DISK), background=True,
                         lacks=(LB_FOREGROUND,), fake=lb_fake("darwin", disk_total=926.0, disk_free=10.0)))
lb_add("disk 926 GB, 10 GB free, run_in_background false: busy, allowed",
       lb_decision_check("Agent", None, "allow", background=False,
                         fake=lb_fake("darwin", disk_total=926.0, disk_free=10.0)))
lb_add("disk 926 GB, 3 GB free, run_in_background true: full, refused, names disk 3.0 GB free of 926 GB",
       lb_decision_check("Agent", None, "deny", (lb_gb(3.0, 926),), background=True,
                         fake=lb_fake("darwin", disk_total=926.0, disk_free=3.0)))
lb_add("disk 100 GB, 9 GB free, run_in_background true: busy, refused, names disk 9.0 GB free of 100 GB",
       lb_decision_check("Agent", None, "deny", (lb_gb(9.0, 100), LB_FREE_DISK), background=True,
                         lacks=(LB_FOREGROUND,), fake=lb_fake("darwin", disk_total=100.0, disk_free=9.0)))
lb_add("disk 100 GB, 12 GB free, run_in_background true: not busy, allowed",
       lb_decision_check("Agent", None, "allow", background=True,
                         fake=lb_fake("darwin", disk_total=100.0, disk_free=12.0)))
lb_add("disk GB not clamped: a 926 GB disk with 119 GB free reads disk_total_gb 926 and disk_free_gb 119",
       lb_reader_fake(lb_fake("darwin", disk_total=926.0, disk_free=119.0), lb_gb_unclamped))
# A 5-minute load of 107 on 15 CPUs is 7.1 per CPU, over the 4.0 Busy limit (owner, 23:48 CST Dec 9 2026), so an Agent
# start is refused at any memory.
lb_add("Agent, darwin host, 15 CPUs at 5-minute load 107 (7.1 per CPU), memory 80%, run_in_background true: refused, CPU over",
       lb_decision_check("Agent", None, "deny", background=True,
                         fake=lb_fake("darwin", busy=50.0, load=107.0, memory=80)))
lb_add("Agent, darwin host at memory 80%, load 1.0 and CPU ticks 90% busy, run_in_background true: not busy, allowed",
       lb_decision_check("Agent", None, "allow", background=True,
                         fake=lb_fake("darwin", busy=90.0, load=1.0, memory=80)))


def lb_no_tick_check(side):
    """The reader read no CPU tick: on a host whose ticks would read 90% busy, the host_statistics, /proc/stat and (on
    Windows) GetSystemTimes counts stay at zero."""
    reads = (side.get("tick_reads") or 0) + (side.get("GetSystemTimes") or 0)
    if reads:
        return False, "read_load made %s CPU tick read(s), want none" % reads
    return True, "no CPU tick read"


def lb_no_cpu_key(reading):
    if "cpu_pct" in reading:
        return False, "read_load returns cpu_pct %r, want no cpu_pct key" % (reading["cpu_pct"],)
    return True, "no cpu_pct key: %s" % ", ".join(sorted(reading))


lb_add("CPU on darwin: read_load makes no host_statistics tick read on a host whose ticks would read 90% busy",
       lb_reader_fake(lb_fake("darwin", busy=90.0), lb_no_tick_check, side_check=True))
lb_add("CPU on linux: read_load makes no /proc/stat read on a host whose ticks would read 90% busy",
       lb_reader_fake(lb_fake("linux", busy=90.0), lb_no_tick_check, side_check=True))
LB_WIN_FIXTURE = 3.0   # a fixture win32 Busy row in load per CPU: a stand-in that differs from the shipped 4.0
LB_CPU_UNIT = "load per CPU"         # the unit of every CPU row, win32 included (owner, 11:08 CST Dec 28 2026)


def lb_win_rows():
    """The rows of hooks/limits.json with the shipped win32 Busy row swapped for a fixture one, for a case that reads the Windows CPU rows."""
    return [row for row in lb_limit_rows() if row.get("id") != "load-per-cpu-win32"] + [
        lb_cpu_row(LB_WIN_FIXTURE, row_id="load-per-cpu-win32", platform="win32")]


lb_add("CPU on win32: read_load makes no GetSystemTimes read with a fixture win32 row, on a host whose ticks would read 90% busy",
       lb_reader_fake(lb_fake("win32", busy=90.0, no_loadavg=True), lb_no_tick_check, side_check=True, limits_rows=lb_win_rows))
lb_add("the reader returns no cpu_pct key on darwin", lb_reader_fake(lb_fake("darwin"), lb_no_cpu_key))
lb_add("the reader returns no cpu_pct key on linux", lb_reader_fake(lb_fake("linux"), lb_no_cpu_key))


# =========================================================================== CPU, one home
# Owner B1 a (18:02 CST Dec 3 2026; the darwin scope, 18:03 CST): the one brake reads the 5-minute load average per CPU
# and judges it against the darwin row of hooks/limits.json (load-per-cpu-darwin, 4.0 Busy, owner 23:48 CST Dec 9 2026).
# Over is at or above the limit, as lanes-run-no-full-ci-job:29 and combine_train's `>=` read it. A platform with no row
# (linux, win32) judges no CPU. The Full row (load-per-cpu-full-darwin, 8.0) is pinned in the CPU Full cases below.
# The caller names and actions are the CPU CONTRACT in the header.
LB_CPU_ROW = "load-per-cpu-darwin"
LB_CPU_FULL_ROW = "load-per-cpu-full-darwin"
LB_CPU_LIMIT = 4.0
LB_CPU_FULL_LIMIT = 8.0
LB_CALLER_ACTIONS = (("agent", "refuse"), ("lint", "wait"), ("ready-checks", "wait"), ("combine", "merge alone"),
                   ("compile-queue", "wait"), ("sim-lease", "wait"), ("ready-rows", "ci"),
                   ("queued-test", "ci"))
LB_CPU_OVER = lb_fake("darwin", load5=61.5)            # 4.1 per CPU on 15 CPUs
LB_CPU_UNDER = lb_fake("darwin", load5=58.5)           # 3.9 per CPU
LB_CPU_EDGE = lb_fake("darwin", load5=60.0)            # exactly 4.0 per CPU
LB_CPU_ONE_MIN = lb_fake("darwin", load=76.5, load5=0.5)   # a high 1-minute load, a low 5-minute one
LB_CPU_FULL_OVER = lb_fake("darwin", load5=121.5)      # 8.1 per CPU on 15 CPUs: over the Full row
LB_CPU_FULL_UNDER = lb_fake("darwin", load5=118.5)     # 7.9 per CPU: under the Full row, over the Busy one
LB_CPU_FIXTURE = 3.0   # a fixture limit row: 3.5 per CPU is over it, and under the real 4.0 it is not


def lb_cpu_row(value, row_id=LB_CPU_ROW, platform="darwin", unit=LB_CPU_UNIT):
    """A CPU row for a case's limits file: every field set, so the file validates (limits.rows). `row_id` names the row: the
    Busy row by default, or the Full row. `platform` is the row's platform (darwin by default). `unit` is the row's unit: a load
    per CPU by default."""
    return {"id": row_id, "value": value, "unit": unit, "imposer": "owner", "owner_picked": True,
            "platform": platform, "source": "owner, 23:48 CST Dec 9 2026: a fixture row of this case",
            "date": "2026-12-06", "source_kind": "owner-ruling"}


def lb_limit_rows():
    """The rows of hooks/limits.json as this checkout holds them."""
    with open(os.path.join(os.path.dirname(GUARD), "limits.json"), encoding="utf-8") as handle:
        return json.load(handle).get("rows", [])


def lb_cpu_text(fake):
    return "%.2f per CPU" % (fake["load5"] / float(fake["cpus"]))


def lb_verdict(caller, fake, limits_rows=None):
    """load_verdict(caller) under THE FAKE HOST, as (verdict, served, error). `served` is what the fake served, read in the
    probe: the load-average reads and the CPU-count reads. It is empty when the probe failed."""
    got, reason, side = lb_run(None, {"mode": "verdict", "caller": caller, "fake": fake}, tool_input={},
                               limits_rows=limits_rows)
    if got == "error":
        return None, {}, reason
    return side.get("verdict"), side.get("served") or {}, ""


def lb_cpu_verdict_check(caller, fake, want, limits_rows=None, scope=True):
    """load_verdict(caller)["cpu"] is `want` under the fake host. With `scope`, the platform has a row, so the verdict
    branches on the load: the brake must first read the load average, and a verdict with no read fails on that cause."""
    def check():
        verdict, served, error = lb_verdict(caller, fake, limits_rows() if callable(limits_rows) else limits_rows)
        if error:
            return False, error
        if scope and not served.get("loadavg"):
            return False, ("the brake read no load average at %s on %s, so no CPU verdict was made"
                           % (lb_cpu_text(fake), fake["platform"]))
        cpu = verdict.get("cpu") if isinstance(verdict, dict) else None
        return cpu == want, "load_verdict(%r) gives cpu %r at %s, want %r" % (caller, cpu, lb_cpu_text(fake), want)
    return check


lb_add("CPU on win32: load_verdict judges no CPU with a fixture win32 row and no load average",
       lb_cpu_verdict_check("agent", lb_fake("win32", busy=90.0, no_loadavg=True), "ok", limits_rows=lb_win_rows, scope=False))

LB_WIN_BUSY, LB_WIN_FULL = 4.0, 8.0   # the shipped win32 rows, in load per CPU


def lb_win_shipped_check():
    """The shipped win32 Busy row 4.0 and Full row 8.0 are served as given (a value above 1 is no longer refused), and judge_cpu
    waits for a lint at 4.0 on win32. A fixture row swaps in 3.0 and is served too, and the darwin row 4.0 is served beside them."""
    # judge_cpu reads the host's brake-mode file in this process, so the mode is pinned to normal: a light or turbo file must not move it.
    with mock.patch.object(_lb_brake, "brake_mode", return_value=_lb_brake.MODE_NORMAL):
        busy, full = _lb_brake.cpu_limit("win32"), _lb_brake.cpu_full_limit("win32")
        if (busy, full) != (LB_WIN_BUSY, LB_WIN_FULL):
            return False, ("cpu_limit('win32') gives %r and cpu_full_limit('win32') %r, want the shipped rows %s and %s as given"
                           % (busy, full, LB_WIN_BUSY, LB_WIN_FULL))
        verdict = _lb_brake.judge_cpu(LB_WIN_BUSY, "lint", "win32")
    want = {"cpu": "over", "action": "wait", "mode": _lb_brake.MODE_NORMAL}
    return verdict == want, "judge_cpu(%s, 'lint', 'win32') gives %r on the shipped win32 row, want %r" % (LB_WIN_BUSY, verdict, want)


def lb_win_served_check():
    """A win32 Busy row of any load per CPU, here the fixture 3.0 and 9.5, is served as given, and a darwin row of 4.0 beside it too."""
    import limits
    for value in (LB_WIN_FIXTURE, 9.5):
        rows = [row for row in lb_limit_rows() if row.get("id") != "load-per-cpu-win32"] + [
            lb_cpu_row(value, row_id="load-per-cpu-win32", platform="win32")]
        with mock.patch.object(limits, "rows", lambda path=None, rows=rows: rows):
            busy = _lb_brake.cpu_limit("win32", _lb_brake.MODE_NORMAL)
            darwin = _lb_brake.cpu_limit("darwin", _lb_brake.MODE_NORMAL)
        if busy != value:
            return False, "cpu_limit('win32') gives %r for a load per CPU row of %s, want %s served as given" % (busy, value, value)
        if darwin != LB_CPU_LIMIT:
            return False, "cpu_limit('darwin') gives %r, want the darwin row %s served as given" % (darwin, LB_CPU_LIMIT)
    return True, "win32 load per CPU rows 3.0 and 9.5 are served as given, and the darwin row 4.0 is served"


lb_add("CPU on win32: the shipped Busy row 4.0 and Full row 8.0 are served as given, and judge_cpu at 4.0 waits", lb_win_shipped_check)
lb_add("CPU on win32: a load per CPU row of 3.0 or 9.5 is served as given, and the darwin row 4.0 too", lb_win_served_check)


def lb_table_check():
    """Over the CPU limit, each caller's action is the word the one table holds for it."""
    wrong = []
    for caller, want in LB_CALLER_ACTIONS:
        verdict, served, error = lb_verdict(caller, LB_CPU_OVER)
        if error:
            return False, error
        if not served.get("loadavg"):
            return False, "the brake read no load average at %s, so the table is not read" % lb_cpu_text(LB_CPU_OVER)
        action = verdict.get("action") if isinstance(verdict, dict) else None
        if action != want:
            wrong.append("%s gives %r, want %r" % (caller, action, want))
    return not wrong, "over the CPU limit, the actions differ from the table: " + "; ".join(wrong)


def lb_unlisted_wait_check():
    """Over the CPU limit, a caller the table does not list gets the word "wait": the table holds the exceptions only, so a
    new caller that starts heavy work waits for the load to fall instead of going unbraked."""
    verdict, served, error = lb_verdict("unlisted-caller", LB_CPU_OVER)
    if error:
        return False, error
    if not served.get("loadavg"):
        return False, "the brake read no load average at %s, so the unlisted caller is not judged" % lb_cpu_text(LB_CPU_OVER)
    action = verdict.get("action") if isinstance(verdict, dict) else None
    return action == "wait", "an unlisted caller over the CPU limit gets action %r, want 'wait'" % action


def lb_ready_rows_documented_check():
    """The decision's "Who reads the CPU today." line names the ready-rows caller, quoted or in backticks: that line is the one
    list of who reads the CPU (docs/decisions/machine-load-brake.md)."""
    with open(os.path.join(REPO, "docs", "decisions", "machine-load-brake.md"), encoding="utf-8") as handle:
        lines = [line for line in handle if line.startswith("- **" + LB_WHO_READS)]
    if len(lines) != 1:
        return False, "the decision has %d 'Who reads the CPU today.' lines, want one" % len(lines)
    line = lines[0]
    named = '"ready-rows"' in line or "`ready-rows`" in line
    return named, "the 'Who reads the CPU today.' line does not name the ready-rows caller"


def lb_real_row_check(row_id=LB_CPU_ROW, value=LB_CPU_LIMIT):
    """hooks/limits.json holds the darwin CPU row `row_id` at `value`: the one limit the CPU judge reads for that row."""
    rows = [row for row in lb_limit_rows() if row.get("id") == row_id]
    if not rows:
        return False, "hooks/limits.json has no row %s" % row_id
    row = rows[0]
    return (row.get("value") == value and row.get("platform") == "darwin",
            "row %s is value %r on platform %r, want %r on darwin" % (row_id, row.get("value"), row.get("platform"), value))


def lb_real_full_row_check():
    """hooks/limits.json holds the darwin CPU Full row at 8.0, the point a running agent's shell stops at."""
    return lb_real_row_check(LB_CPU_FULL_ROW, LB_CPU_FULL_LIMIT)


def lb_real_cite_check(row_id=LB_CPU_ROW):
    """The darwin CPU row `row_id` is owner-picked, owner-ruling kind, dated 9 Dec 2026, names darwin, and cites the owner's
    23:48 CST Dec 9 2026 ruling (the 4 and 8 picks)."""
    rows = [row for row in lb_limit_rows() if row.get("id") == row_id]
    if not rows:
        return False, "hooks/limits.json has no row %s" % row_id
    row, source, problems = rows[0], str(rows[0].get("source", "")), []
    if row.get("source_kind") != "owner-ruling":
        problems.append("source_kind is %r" % row.get("source_kind"))
    if row.get("owner_picked") is not True:
        problems.append("owner_picked is not true")
    if row.get("date") != "2026-12-09":
        problems.append("date is %r" % row.get("date"))
    if row.get("imposer") != "owner":
        problems.append("imposer is %r" % row.get("imposer"))
    for text in ("23:48", "Dec 9", "darwin"):
        if text not in source:
            problems.append("source lacks %r" % text)
    return not problems, "row %s: %s" % (row_id, "; ".join(problems) or "owner-picked, cited")


def lb_real_full_cite_check():
    """The darwin CPU Full row carries the same citation as the Busy row."""
    return lb_real_cite_check(LB_CPU_FULL_ROW)


def lb_start_check(fake, want_flag):
    """The SessionStart flag at a startup under THE FAKE HOST. Today's flag reads memory and disk only (pinned here)."""
    def check():
        got, reason, side = lb_run(None, {"mode": "start", "fake": fake}, tool_input={})
        if got == "error":
            return False, reason
        flag = side.get("flag") or ""
        if want_flag:
            return "machine is full" in flag, "the session start flag is %r, want a full-machine flag" % flag[:80]
        return flag == "", "the session start flagged %r, want no flag" % flag[:80]
    return check


lb_add("darwin, 15 CPUs at 5-minute load 61.5 (4.1 per CPU): the agent's CPU verdict is over",
       lb_cpu_verdict_check("agent", LB_CPU_OVER, "over"))
lb_add("darwin, 15 CPUs at 5-minute load 58.5 (3.9 per CPU): the agent's CPU verdict is ok",
       lb_cpu_verdict_check("agent", LB_CPU_UNDER, "ok"))
lb_add("darwin, 15 CPUs at 5-minute load 60 (exactly 4.0 per CPU): over, since the limit is at or over",
       lb_cpu_verdict_check("agent", LB_CPU_EDGE, "over"))
lb_add("darwin, 1-minute load 76.5 and 5-minute load 0.5: the CPU verdict is ok, so the 1-minute load is not judged",
       lb_cpu_verdict_check("agent", LB_CPU_ONE_MIN, "ok"))
lb_add("the limit is read from the limits file: a row of 3.0 judges 3.5 per CPU (52.5 on 15) over",
       lb_cpu_verdict_check("agent", lb_fake("darwin", load5=52.5), "over",
                            limits_rows=[lb_cpu_row(LB_CPU_FIXTURE)]))
lb_add("hooks/limits.json holds the darwin CPU row load-per-cpu-darwin at 4.0", lb_real_row_check)
lb_add("hooks/limits.json holds the darwin CPU Full row load-per-cpu-full-darwin at 8.0", lb_real_full_row_check)
lb_add("the darwin CPU row is owner-picked, owner-ruling kind, dated 9 Dec 2026 and cites owner 23:48 CST Dec 9, naming darwin",
       lb_real_cite_check)
lb_add("the darwin CPU Full row is owner-picked, owner-ruling kind, dated 9 Dec 2026 and cites owner 23:48 CST Dec 9, naming darwin",
       lb_real_full_cite_check)
lb_add("actions by caller from one table: over the CPU limit, agent refuses, lint and ready-checks wait, combine merges alone, "
       "compile-queue and sim-lease wait", lb_table_check)
lb_add("a caller the table does not list waits when the CPU is over (catch-all: the table lists only the exceptions)",
       lb_unlisted_wait_check)
lb_add("the decision's 'Who reads the CPU today.' line names the ready-rows caller", lb_ready_rows_documented_check)


# THE CALLER NAMES (decision machine-load-brake: the one table CPU_ACTIONS and the one line that says who reads the CPU). A
# caller name is the string a judge or wait call passes as its caller. The names come from the parser (ast), so a name in a
# comment, a docstring, a multi-line string or beside a lone quote is no caller. A caller passed as a variable is no literal.
# The three rows session-start, agent and sim-lease are exempt from the two checks that need a literal caller in the code and
# a line in the decision; every other row must have both.
LB_CALLER_ARGS = {"busy_reading": 0, "judge_cpu": 1, "judge_reading": 1, "load_verdict": 0, "wait_for_cpu": 0}  # the index of the caller argument
LB_CALLER_EXEMPT = ("session-start", "agent", "sim-lease")
CPU_NO_ACTION_WORD = "none"   # the word a caller gets when the CPU is not over; session-start's word, always (CPU_ACTIONS)
LB_WHO_READS = "Who reads the CPU today."  # the lead of the decision's line that names each reader


def lb_cpu_literal_callers(source):
    """(line, caller name) for each judge or wait call in `source` whose caller argument is a string literal, read by ast. Raises
    SyntaxError for a source that does not parse."""
    import ast
    found = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        callee = func.id if isinstance(func, ast.Name) else func.attr if isinstance(func, ast.Attribute) else None
        index = LB_CALLER_ARGS.get(callee)
        if index is None:
            continue
        arg = node.args[index] if len(node.args) > index else next((k.value for k in node.keywords if k.arg == "caller"), None)
        if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
            found.append((node.lineno, arg.value))
    return found


def lb_cpu_callers_in_tree(root):
    """-> (callers, problems): (file, line, name) for each literal caller in the product code under `root` (.py files outside the
    test folders and test files, and bin/ scripts that are Python), and each file that names a judge but does not parse."""
    callers, problems = [], []
    skip = {".git", ".claude", "node_modules", "tests", "testing", "docs"}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in skip]
        for name in filenames:
            path = os.path.join(dirpath, name)
            rel = os.path.relpath(path, root).replace(os.sep, "/")
            if name.startswith("test_") or name.endswith("_test.py"):
                continue
            if not name.endswith(".py"):
                # a bin/ script with no extension is product code when its first line is a Python interpreter line
                if not (rel.startswith("bin/") and "." not in name):
                    continue
                with open(path, encoding="utf-8", errors="replace") as handle:
                    if "python" not in handle.readline():
                        continue
            with open(path, encoding="utf-8", errors="replace") as handle:
                text = handle.read()
            if not any(word in text for word in LB_CALLER_ARGS):
                continue
            try:
                found = lb_cpu_literal_callers(text)
            except SyntaxError:
                problems.append(rel)
                continue
            callers += [(rel, line, caller) for line, caller in found]
    return callers, problems


def lb_cpu_rows():
    import guard_load_brake
    return list(guard_load_brake.CPU_ACTIONS)


def lb_caller_names_check():
    """Every literal caller name in the code gets a word over the CPU limit: the table's word for a row, else the catch-all's
    "wait" (lb_unlisted_wait_check). Only session-start gets "none". So no caller in the code goes unbraked, listed or not."""
    callers, problems = lb_cpu_callers_in_tree(REPO)
    if problems:
        return False, "cannot parse, so no caller is read from: %s" % ", ".join(problems)
    wrong = []
    for name in sorted({c for _, _, c in callers}):
        verdict, served, error = lb_verdict(name, LB_CPU_OVER)
        if error:
            return False, error
        if not served.get("loadavg"):
            return False, "the brake read no load average at %s, so the caller names are not judged" % lb_cpu_text(LB_CPU_OVER)
        action = verdict.get("action") if isinstance(verdict, dict) else None
        if (action == CPU_NO_ACTION_WORD) != (name == "session-start"):
            wrong.append("%s gives %r" % (name, action))
    return not wrong, "caller names that get the wrong word over the CPU limit: %s" % "; ".join(wrong)


def lb_caller_used_check():
    """Each row but session-start, agent and sim-lease is passed as a literal caller in the code. A row no call names is dead."""
    callers, problems = lb_cpu_callers_in_tree(REPO)
    if problems:
        return False, "cannot parse, so no caller is read from: %s" % ", ".join(problems)
    used = {c for _, _, c in callers}
    dead = [r for r in lb_cpu_rows() if r not in LB_CALLER_EXEMPT and r not in used]
    return not dead, "CPU_ACTIONS rows no code passes as a caller: %s" % ", ".join(dead)


def lb_caller_documented_check():
    """Each row but session-start, agent and sim-lease is named in the decision's "Who reads the CPU today." line, quoted or in
    backticks: that line is the one list of who reads the CPU (docs/decisions/machine-load-brake.md)."""
    with open(os.path.join(REPO, "docs", "decisions", "machine-load-brake.md"), encoding="utf-8") as handle:
        lines = [line for line in handle if line.startswith("- **" + LB_WHO_READS)]
    if len(lines) != 1:
        return False, "the decision has %d 'Who reads the CPU today.' lines, want one" % len(lines)
    line = lines[0]
    missing = [r for r in lb_cpu_rows() if r not in LB_CALLER_EXEMPT and '"%s"' % r not in line and "`%s`" % r not in line]
    return not missing, "the 'Who reads the CPU today.' line does not name: %s" % ", ".join(missing)


def lb_caller_scanner_check():
    """The caller scan reads the parser's view. A name in a comment, a docstring, a multi-line string, or in a string beside a
    lone quote is no caller; the one real call is the only caller found."""
    source = (
        '# judge_cpu(0.1, "comment-row")\n'
        'def f():\n'
        '    """judge_cpu(0.1, "docstring-row")"""\n'
        '    text = """\n'
        'judge_cpu(0.1, "multiline-row")\n'
        '"""\n'
        '    note = "it\'s judge_cpu(0.1, \'lone-quote-row\')"\n'
        '    return judge_cpu(0.1, "real-row")\n'
    )
    got = [name for _, name in lb_cpu_literal_callers(source)]
    return got == ["real-row"], "the caller scan found %s, want only real-row" % got


lb_add("every literal CPU caller name in the code is a CPU_ACTIONS row", lb_caller_names_check)
lb_add("every CPU_ACTIONS row but session-start, agent and sim-lease is passed as a caller in the code", lb_caller_used_check)
lb_add("every CPU_ACTIONS row but session-start, agent and sim-lease is named in the decision's 'Who reads the CPU today.' line",
       lb_caller_documented_check)
lb_add("the caller scan reads the parser's view: a comment, a docstring, a multi-line string and a lone quote name no caller",
       lb_caller_scanner_check)
for tool in ("Agent", "Task", "Workflow"):
    lb_add("%s start on darwin at 4.1 per CPU (15 CPUs): refused, the CPU is over" % tool,
           lb_decision_check(tool, None, "deny", background=True, fake=LB_CPU_OVER))
lb_add("Agent start on darwin at 3.9 per CPU, run_in_background true: allowed, the CPU is under the limit",
       lb_decision_check("Agent", None, "allow", background=True, fake=LB_CPU_UNDER))
# A reading with no CPU key is CPU normal. The stub's reading decides the CPU here, so a judge that reads the load
# average outside read_load (where the stub cannot reach it) refuses this allowed start.
lb_add("a reading with no CPU key is CPU normal: a normal stub reading allows an Agent start while the host reads 107 on 15 darwin CPUs",
       lb_decision_check("Agent", LB_NORMAL, "allow", background=True, loaded=lb_fake("darwin", load=107.0)))
lb_add("linux, 15 CPUs at 5-minute load 61.5: CPU ok (no row, so no CPU judge)",
       lb_cpu_verdict_check("agent", lb_fake("linux", load5=61.5), "ok", scope=False))
lb_add("win32, 15 CPUs, no load average to read: CPU ok (the per-call brake judges no Windows CPU)",
       lb_cpu_verdict_check("agent", lb_fake("win32", load5=61.5, no_loadavg=True), "ok", scope=False))
lb_add("linux, 15 CPUs at 5-minute load 61.5: an Agent start is allowed (only memory and disk judge)",
       lb_decision_check("Agent", None, "allow", background=True, fake=lb_fake("linux", load5=61.5)))
lb_add("linux, memory 97%: an Agent start is refused (memory still judges with no row)",
       lb_decision_check("Agent", None, "deny", background=True, fake=lb_fake("linux", memory=97)))
lb_add("darwin, no load average (as on Windows): CPU ok",
       lb_cpu_verdict_check("agent", lb_fake("darwin", no_loadavg=True), "ok", scope=False))
lb_add("darwin, no load average, memory 97%: an Agent start is refused (memory still judges)",
       lb_decision_check("Agent", None, "deny", background=True, fake=lb_fake("darwin", no_loadavg=True, memory=97)))
lb_add("darwin, no load average, 3 GB free on 926 GB: an Agent start is refused (disk still judges)",
       lb_decision_check("Agent", None, "deny", background=True,
                         fake=lb_fake("darwin", no_loadavg=True, disk_free=3.0)))
lb_add("darwin, no load average, normal memory and disk: an Agent start is allowed",
       lb_decision_check("Agent", None, "allow", background=True, fake=lb_fake("darwin", no_loadavg=True)))
lb_add("SessionStart on darwin at 4.1 per CPU, memory normal: no flag (today's flag reads memory and disk only)",
       lb_start_check(LB_CPU_OVER, False))
lb_add("SessionStart on darwin at memory 97%: flagged as full (today's flag, pinned)",
       lb_start_check(lb_fake("darwin", memory=97), True))
# Memory and disk limits judge exactly as today: the boundaries are pinned on each side.
lb_add("Workflow at memory 80.0%: not busy, allowed (busy is over 80%)",
       lb_decision_check("Workflow", lb_reading(memory_pct=80.0), "allow"))
lb_add("Workflow at memory 80.1%: busy, refused",
       lb_decision_check("Workflow", lb_reading(memory_pct=80.1), "deny"))
lb_add("Workflow on 926 GB with 15.0 GB free: not busy, allowed (busy disk is under 15 GB)",
       lb_decision_check("Workflow", lb_reading(disk_free_gb=15.0, disk_total_gb=926.0), "allow"))
lb_add("Workflow on 926 GB with 14.9 GB free: busy, refused",
       lb_decision_check("Workflow", lb_reading(disk_free_gb=14.9, disk_total_gb=926.0), "deny"))
# macOS's own memory pressure level (owner, 20:45 CST Dec 21 2026, decision machine-load-brake): critical (4) is full, warning (2) is not.
LB_PRESSURE = (re.compile(r"memory pressure", re.I),)
lb_add("Agent on darwin, memory 40%, pressure critical: full, refused, names the pressure",
       lb_decision_check("Agent", None, "deny", LB_PRESSURE, background=False, fake=lb_fake("darwin", pressure=4)))
# Critical pressure alone stops no running agent (owner, 16:46 CST Dec 24 2026, "approved, id be interested in seeing how
# thorughouly a plan for this can be made tho, but approved."): tests, builds and simulator starts wait, new agents stay refused.
lb_add("an agent's shell, pressure reading critical: allowed, a running agent goes on",
       lb_decision_check("Bash", lb_reading(memory_critical=True), "allow", tool_input={"command": "ls"},
                         agent="a0123456789abcdef"))
for _level, _word in ((1, "normal"), (2, "warning"), ("unreadable", "unreadable")):
    lb_add("Agent on darwin, memory 40%%, pressure %s: allowed" % _word,
           lb_decision_check("Agent", None, "allow", background=True, fake=lb_fake("darwin", pressure=_level)))
lb_add("Agent on darwin, memory 97%, pressure unreadable: full on the percent, refused",
       lb_decision_check("Agent", None, "deny", background=True,
                         fake=lb_fake("darwin", memory=97, pressure="unreadable")))
lb_add("Agent on linux, memory 40%: no pressure level is read, allowed",
       lb_decision_check("Agent", None, "allow", background=True, fake=lb_fake("linux", pressure=4)))
lb_add("Agent at memory 90.1%: full, refused (full is over 90%)",
       lb_decision_check("Agent", lb_reading(memory_pct=90.1), "deny"))
lb_add("Agent on 926 GB with 4.9 GB free: full, refused (full disk is under 5 GB)",
       lb_decision_check("Agent", lb_reading(disk_free_gb=4.9, disk_total_gb=926.0), "deny"))
lb_add("Agent on 926 GB with 5.0 GB free: not full, allowed",
       lb_decision_check("Agent", lb_reading(disk_free_gb=5.0, disk_total_gb=926.0), "allow"))


# Memory 90% and 80% are the memory levels. The CPU never adds to a refusal, and a CPU reading never makes a busy
# call of its own.
for _short, _tool in LB_SPAWNS:
    lb_add("%s, memory 90%%, run_in_background left out: busy, allowed" % _short,
           lb_decision_check(_tool, lb_reading(memory_pct=90.0), "allow"))
    lb_add("%s, memory 90%%, run_in_background true: busy, refused, names the memory" % _short,
           lb_decision_check(_tool, lb_reading(memory_pct=90.0), "deny", LB_MEM90 + (LB_REMEDY,),
                             background=True, lacks=(LB_FOREGROUND,)))
    lb_add("%s, memory 90%%, run_in_background false: busy, allowed" % _short,
           lb_decision_check(_tool, lb_reading(memory_pct=90.0), "allow", background=False))
    for _label, _value in (('the string "true"', "true"), ("null", None), ("the number 1", 1)):
        lb_add("%s, memory 90%%, run_in_background %s: busy, refused, names the memory" % (_short, _label),
               lb_decision_check(_tool, lb_reading(memory_pct=90.0), "deny", LB_MEM90 + (LB_REMEDY,),
                                 tool_input=lb_spawn_input(_tool, _value), lacks=(LB_FOREGROUND,)))
    lb_add("%s, memory 70%%, disk 463 of 926 GB free, CPU 94%% ignored, run_in_background true: allowed" % _short,
           lb_decision_check(_tool, lb_reading(cpu_pct=94.0, memory_pct=70.0, disk_free_gb=463.0, disk_total_gb=926.0),
                             "allow", background=True))
    # Any CPU state at memory 80% is not busy. A stub's CPU is ignored, and a reading with no CPU key is the shape
    # the reader returns.
    lb_add("%s, memory 80%%, CPU 94%%, run_in_background true: not busy, allowed" % _short,
           lb_decision_check(_tool, lb_reading(cpu_pct=94.0, memory_pct=80.0), "allow", background=True))
    lb_add("%s, memory 80%%, CPU 99%%, run_in_background true: not busy, allowed" % _short,
           lb_decision_check(_tool, lb_reading(cpu_pct=99.0, memory_pct=80.0), "allow", background=True))
    lb_add("%s, memory 80%%, no CPU reading, run_in_background true: not busy, allowed" % _short,
           lb_decision_check(_tool, lb_reading(memory_pct=80.0), "allow", background=True))

# A refusal never names the CPU. Memory 90 with CPU 94 is refused on memory alone; a brake that still reads the CPU
# names both, and these cases catch that.
for _short, _tool in LB_SPAWNS:
    lb_add("%s, memory 90%%, CPU 94%%, run_in_background true: busy, refused, names memory and never CPU" % _short,
           lb_decision_check(_tool, lb_reading(cpu_pct=94.0, memory_pct=90.0), "deny", LB_MEM90 + (LB_REMEDY,),
                             background=True, lacks=(LB_CPU_WORD, LB_FOREGROUND)))
lb_add("Workflow, memory 80%, CPU 94%: not busy, allowed",
       lb_decision_check("Workflow", lb_reading(cpu_pct=94.0, memory_pct=80.0), "allow"))
lb_add("Workflow, memory 80%, no CPU reading: not busy, allowed",
       lb_decision_check("Workflow", lb_reading(memory_pct=80.0), "allow"))
lb_add("Workflow, memory 70%, disk 463 of 926 GB free, CPU 94% ignored: allowed",
       lb_decision_check("Workflow", lb_reading(cpu_pct=94.0, memory_pct=70.0, disk_free_gb=463.0,
                                                disk_total_gb=926.0), "allow"))
lb_add("Workflow, memory 90%, CPU 94%: busy, refused, names memory and never CPU",
       lb_decision_check("Workflow", lb_reading(cpu_pct=94.0, memory_pct=90.0), "deny", LB_MEM90,
                         lacks=(LB_CPU_WORD,)))
lb_add("Agent, darwin host at memory 90%, CPU ticks 94% busy, run_in_background true: busy, refused, names memory and never CPU",
       lb_decision_check("Agent", None, "deny", LB_MEM90 + (LB_REMEDY,), background=True,
                         lacks=(LB_CPU_WORD, LB_FOREGROUND), fake=lb_fake("darwin", busy=94.0, memory=90)))
lb_add("Agent, memory 97.2%, CPU 99%, run_in_background false: full, refused, names memory and never CPU",
       lb_decision_check("Agent", lb_reading(cpu_pct=99.0, memory_pct=97.2), "deny", LB_MEM_FULL,
                         background=False, lacks=(LB_CPU_WORD,)))
lb_add("Agent, 20 claude processes read, the rest normal: no process count, allowed",
       lb_decision_check("Agent", lb_reading(claude_procs=20), "allow"))
lb_add("Agent, memory unread and the rest normal, run_in_background left out: allowed",
       lb_decision_check("Agent", lb_reading(memory_pct=None), "allow"))
lb_add("Agent, an empty reading, run_in_background left out: allowed",
       lb_decision_check("Agent", {}, "allow"))
lb_add("Agent, memory unread but disk 3.1 GB free of 926 GB: one unread reading hides no other, refused",
       lb_decision_check("Agent", lb_reading(memory_pct=None, disk_free_gb=3.1, disk_total_gb=926.0), "deny",
                         (lb_gb(3.1, 926),), background=False))

lb_add("Bash reads no load under the worst reading", lb_no_read_check("Bash", {"command": "echo hi"}))
lb_add("PowerShell reads no load under the worst reading",
       lb_no_read_check("PowerShell", {"command": "Write-Output hi"}))
lb_add("Edit reads no load under the worst reading",
       lb_no_read_check("Edit", {"file_path": "{cwd}/notes.txt", "old_string": "a", "new_string": "b"}))
lb_add("Write reads no load under the worst reading",
       lb_no_read_check("Write", {"file_path": "{cwd}/notes.txt", "content": "a"}))
lb_add("a session tool that starts no lane reads no load under the worst reading",
       lb_no_read_check("mcp__ccd_session__list_start_targets", {}))
lb_add("a SubagentStop reads no load under the worst reading",
       lb_no_read_check(None, {}, event="SubagentStop"))

# A RUNNING AGENT. An agent's own shell or file write reads the load once, so an agent stops at full even while
# its main session waits on the owner. Busy lets it run. The main session's own calls above read nothing.
LB_AGENT = "a64a7f84210a8721d"
LB_STOP_AGENT = re.compile(r"Stop this agent now")
LB_WRITES = (("Bash", {"command": "echo hi"}), ("PowerShell", {"command": "Write-Output hi"}),
             ("Edit", {"file_path": "{cwd}/notes.txt", "old_string": "a", "new_string": "b"}),
             ("Write", {"file_path": "{cwd}/notes.txt", "content": "a"}),
             ("MultiEdit", {"file_path": "{cwd}/notes.txt", "edits": [{"old_string": "a", "new_string": "b"}]}),
             ("NotebookEdit", {"notebook_path": "{cwd}/n.ipynb", "new_source": "a"}))
for _tool, _given in LB_WRITES:
    lb_add("an agent's %s, 3.1 GB free of 926 GB: full, refused, names the reading, tells the agent to stop" % _tool,
           lb_decision_check(_tool, lb_reading(disk_free_gb=3.1, disk_total_gb=926.0), "deny",
                             (lb_gb(3.1, 926), LB_STOP_AGENT, LB_RUN_CITE), tool_input=_given, agent=LB_AGENT))
lb_add("an agent's Bash, memory 97.2%: full, refused, names the reading",
       lb_decision_check("Bash", lb_reading(memory_pct=97.2), "deny", LB_MEM_FULL + (LB_STOP_AGENT,),
                         tool_input={"command": "echo hi"}, agent=LB_AGENT))
lb_add("an agent's Bash, memory 85.5% and 9.4 GB free of 926 GB: busy, allowed, one read",
       lb_decision_check("Bash", lb_reading(memory_pct=85.5, disk_free_gb=9.4, disk_total_gb=926.0), "allow",
                         tool_input={"command": "echo hi"}, agent=LB_AGENT))
lb_add("an agent's Bash, memory 90% and 8 GB free of 100 GB (8%): busy, not full, allowed, one read",
       lb_decision_check("Bash", lb_reading(memory_pct=90.0, disk_free_gb=8.0, disk_total_gb=100.0), "allow",
                         tool_input={"command": "echo hi"}, agent=LB_AGENT))
lb_add("an agent's Write, memory 90.0% and 5.0 GB free of 100 GB: on the line, not over it, allowed",
       lb_decision_check("Write", lb_reading(memory_pct=90.0, disk_free_gb=5.0, disk_total_gb=100.0), "allow",
                         tool_input={"file_path": "{cwd}/notes.txt", "content": "a"}, agent=LB_AGENT))
# THE LAST COMMIT (owner, 15:17 CST Dec 23 2026, "yes they should be allowed to commit first"; decision machine-load-brake,
# "The last commit"). At Full (memory, CPU or disk) an agent's Bash call of only `git add` and `git commit` passes, and
# every other refusal says so.
LB_COMMIT_OFFER = re.compile(r"git add.*git commit")
LB_LAST_COMMITS = ("git add notes.txt && git commit -m 'Keep the last pass'",
                   "git commit -am 'Keep; the \"last\" pass & more'",
                   "git -C . add notes.txt; git -C . commit -m \"Keep the last pass\"",
                   "git commit -m 'Keep `x` and $(y)\n\nBody > text'",
                   # a message in a heredoc, as Claude often writes one
                   "git add notes.txt && git commit -F - <<'EOF'\nKeep the last pass\n\nIt's `x` & $(y) # z\nEOF",
                   "git commit -F - <<EOF\nKeep the last pass\nEOF\n",
                   "git commit -m \"$(cat <<'EOF'\nKeep the last pass\n\nBody's > text\nEOF\n)\"",
                   "git commit -m \"$(cat <<'EOF'\nKeep the last pass (one of two)\nEOF\n)\"",
                   "git commit -m 'Fix #12' -F - << 'EOF'\nKeep the last pass\nEOF")
LB_NOT_LAST_COMMITS = ("git add notes.txt && echo hi", "echo hi; git commit -m x", "git commit -m x\necho hi",
                       "git commit -m x | tee log", "git commit -m x & echo hi", "git commit -m \"$(echo hi)\"",
                       "git commit -m \"`echo hi`\"", "git commit -m x > log", "git commit -F <(echo hi)",
                       "git -c alias.commit=!sh commit -m x", "PAGER=sh git commit -m x", "git status", "git push",
                       "git commit -m \"don't $(echo hi)\"", "git commit -m 'x", "",
                       "git commit -m $'\\'' & echo hi -m \\'", "git commit -m $'\\'' -m \"$(echo hi)\" -m \\'",
                       # a heredoc that hides a command, or whose text bash runs or never closes
                       "git commit -F - <<EOF\n$(echo hi)\nEOF", "git commit -F - <<EOF\n`echo hi`\nEOF",
                       "git commit -F - <<'EOF'\nx\nEOF\necho hi", "git commit -F - <<'EOF' | tee log\nx\nEOF",
                       "git commit -F - <<'EOF'\nx", "git commit -F - <<<'EOF'\necho hi\nEOF", "bash <<'EOF'\necho hi\nEOF",
                       "git commit -m \"$(cat <<'EOF'\nx\nEOF\n)\" && echo hi",
                       "git commit -m \"$(cat <<'EOF'\nx\nEOF\necho hi\n)\"",
                       "git add x # \"$(cat <<'EOF'\necho hi\nEOF\n)\"", "git add x # <<'EOF'\necho hi\nEOF",
                       "git commit -m 'a \"$(cat <<'EOF'\necho hi\nEOF\n)\"",
                       # macOS bash 3.2 ends `$(` at a `)` in the message, and runs what follows it
                       "git commit -m \"$(cat <<'EOF'\n1) run `echo hi` first\nEOF\n)\"",
                       "git commit -m \"$(cat <<'EOF'\n1) run $(echo hi) first\nEOF\n)\"",
                       "git commit -m \"$(cat <<'EOF'\n1) x\"; echo hi; \"\nEOF\n)\"",
                       "git commit -m \\\"$(cat <<'EOF'\nx\nEOF\n)\" $(echo hi) \" #'",
                       "git add x # don't\ngit commit -m \"$(echo hi)\" # it's done")
for _command in LB_LAST_COMMITS:
    lb_add("an agent's last commit %r, memory 97.2%%: allowed, one read" % _command,
           lb_decision_check("Bash", lb_reading(memory_pct=97.2), "allow", tool_input={"command": _command}, agent=LB_AGENT))
lb_add("an agent's last commit, 3.1 GB free of 926 GB: allowed, a commit is small and Full still leaves space",
       lb_decision_check("Bash", lb_reading(disk_free_gb=3.1, disk_total_gb=926.0), "allow",
                         tool_input={"command": LB_LAST_COMMITS[0]}, agent=LB_AGENT))
lb_add("an agent's Bash, memory 97.2%: the refusal offers the last commit",
       lb_decision_check("Bash", lb_reading(memory_pct=97.2), "deny", (LB_STOP_AGENT, LB_COMMIT_OFFER),
                         tool_input={"command": "echo hi"}, agent=LB_AGENT))


def lb_last_commit_reader_check():
    """last_commit_call takes each form of LB_LAST_COMMITS and none of LB_NOT_LAST_COMMITS."""
    reader = getattr(_lb_brake, "last_commit_call", None)
    if reader is None:
        return False, "hooks/guard_load_brake.py has no last_commit_call"
    wrong = [c for c in LB_LAST_COMMITS if not reader("Bash", {"command": c})]
    wrong += [c for c in LB_NOT_LAST_COMMITS if reader("Bash", {"command": c})]
    wrong += [t for t in ("Write", "PowerShell") if reader(t, {"command": LB_LAST_COMMITS[0]})]
    return (False, "misread: %r" % wrong) if wrong else (True, "each form is read as wanted")


lb_add("the last-commit reader takes only git add and git commit", lb_last_commit_reader_check)

# A SESSION THAT ANOTHER SESSION STARTED (owner, 17:47 CST Dec 24 2026, card 1361, "A: Yes"; decision machine-load-brake, "Started
# sessions"). At Full its own shell and file writes are refused, as a running agent's are. The desktop app's record names the
# session that started it. A session that holds a standing hat, and one the owner opened, go on.
LB_STARTED = {"sessionId": LB_HOST_ID, "cliSessionId": "x", "spawnedFrom": {"sessionId": "local_parent", "title": "a parent"}}
LB_USER_FORK = dict(LB_STARTED, forkedFromSessionId="local_parent", spawnedFrom=dict(LB_STARTED["spawnedFrom"], userFork=True))
LB_AGENT_FORK = dict(LB_USER_FORK, spawnedFrom=dict(LB_STARTED["spawnedFrom"], userFork=False))
LB_OPENED = {"sessionId": LB_HOST_ID, "cliSessionId": "x"}
LB_STARTED_STOP = re.compile(r"another session started this one")
LB_NO_HAT, LB_HOLDER = ("triage", ""), {"CLAUDE_CODE_SESSION_ID": "lb-holder"}
for _tool, _given in LB_WRITES:
    lb_add("a started session's %s, memory 97.2%%: full, refused, names the reading and offers the last commit" % _tool,
           lb_decision_check(_tool, lb_reading(memory_pct=97.2), "deny", LB_MEM_FULL + (LB_STARTED_STOP, LB_COMMIT_OFFER),
                             tool_input=_given, desktop=LB_STARTED, hat=LB_NO_HAT))
lb_add("a started session's Bash, 3.1 GB free of 926 GB: full, refused, names the disk",
       lb_decision_check("Bash", lb_reading(disk_free_gb=3.1, disk_total_gb=926.0), "deny", (lb_gb(3.1, 926), LB_STARTED_STOP),
                         tool_input={"command": "echo hi"}, desktop=LB_STARTED, hat=LB_NO_HAT))
lb_add("a started session's Bash, memory 85.5%: busy, not full, allowed",
       lb_decision_check("Bash", lb_reading(memory_pct=85.5), "allow", tool_input={"command": "echo hi"}, desktop=LB_STARTED,
                         hat=LB_NO_HAT))
lb_add("a started session's last commit, memory 97.2%: allowed",
       lb_decision_check("Bash", lb_reading(memory_pct=97.2), "allow", tool_input={"command": LB_LAST_COMMITS[0]},
                         desktop=LB_STARTED, hat=LB_NO_HAT))
lb_add("a session the owner opened, memory 97.2%: allowed",
       lb_decision_check("Bash", lb_reading(memory_pct=97.2), "allow", tool_input={"command": "echo hi"}, desktop=LB_OPENED,
                         hat=LB_NO_HAT))
for _hat in ("coordinator", "triage", "consultant", "resource-manager"):
    lb_add("a started session that holds the %s hat, memory 97.2%%: allowed" % _hat,
           lb_decision_check("Bash", lb_reading(memory_pct=97.2), "allow", tool_input={"command": "echo hi"}, desktop=LB_STARTED,
                             hat=(_hat, "lb-holder"), own_env=LB_HOLDER))
for _what, _record, _want in (
        ("a session the owner forked himself", LB_USER_FORK, "allow"),
        ("a fork whose record does not say who made it", dict(LB_STARTED, forkedFromSessionId="local_parent"), "allow"),
        ("a started session that another session forked", LB_AGENT_FORK, "deny")):
    lb_add("%s, memory 97.2%%: %s" % (_what, "refused" if _want == "deny" else "allowed"),
           lb_decision_check("Bash", lb_reading(memory_pct=97.2), _want, (LB_STARTED_STOP,) if _want == "deny" else (),
                             tool_input={"command": "echo hi"}, desktop=_record, hat=LB_NO_HAT))
for _what, _hat in (("whose hat names an earlier chat", ("triage", "old-chat")),
                    ("whose hat names its desktop id", ("triage", LB_HOST_ID, "cwd", "local")),
                    ("at work in another repo, its hat in the project's checkout", ("triage", "x", "project")),
                    ("at work in another repo, its hat in the clone", ("triage", "x", "clone"))):
    if "clone" in _hat and sys.platform == "win32":
        continue   # a link needs a privilege there, and the case needs the Mac's installed shape
    lb_add("a started session %s, memory 97.2%%: allowed" % _what,
           lb_decision_check("Bash", lb_reading(memory_pct=97.2), "allow", tool_input={"command": "echo hi"},
                             desktop=dict(LB_STARTED, priorCliSessionIds=["old-chat"]), hat=_hat))
# Its own handoff and feedback log: a stop that loses them loses the session's work (owner, 13:47 CST Dec 26 2026, "i've seena. lot
# blocked from writing handoffs"). Another session's handoff is no part of saving its own work.
with open(os.path.join(HERE, "precompact_handoff_prompt.md"), encoding="utf-8") as _handle:
    LB_HANDOFF = "".join("## %s\n\ntext\n\n" % _name.strip()   # the marker line is the one list of the sections
                         for _name in re.search(r"<!-- handoff-sections: (.*?) -->", _handle.read()).group(1).split("|"))
for _what, _path, _want in (("own handoff", "{handoffs}/{session}.md", "allow"),
                            ("own feedback log", "{handoffs}/{session}.inbox.md", "allow"),
                            ("Write of another session's feedback log", "{handoffs}/other.inbox.md", "deny")):
    lb_add("a started session's %s, memory 97.2%%: %s" % (_what, "refused" if _want == "deny" else "allowed"),
           lb_decision_check("Write", lb_reading(memory_pct=97.2), _want, (LB_STARTED_STOP,) if _want == "deny" else (),
                             tool_input={"file_path": _path, "content": LB_HANDOFF}, desktop=LB_STARTED, hat=LB_NO_HAT))
lb_add("a started session's disk cleanup, 3.1 GB free of 926 GB: allowed",
       lb_decision_check("Bash", lb_reading(disk_free_gb=3.1, disk_total_gb=926.0), "allow",
                         tool_input={"command": "rm -rf /tmp/lb-old-build"}, desktop=LB_STARTED, hat=LB_NO_HAT))
lb_add("a started session beside another session's triage hat, memory 97.2%: refused",
       lb_decision_check("Bash", lb_reading(memory_pct=97.2), "deny", (LB_STARTED_STOP,), tool_input={"command": "echo hi"},
                         desktop=LB_STARTED, hat=("triage", "someone-else"), own_env=LB_HOLDER))
lb_add("a session whose desktop record does not parse, memory 97.2%: unread, allowed",
       lb_decision_check("Bash", lb_reading(memory_pct=97.2), "allow", tool_input={"command": "echo hi"}, desktop="{", hat=LB_NO_HAT))
lb_add("a started session in no checkout, memory 97.2%: its hats are unread, allowed",
       lb_decision_check("Bash", lb_reading(memory_pct=97.2), "allow", tool_input={"command": "echo hi"}, desktop=LB_STARTED))
# THE PAUSE AT CPU FULL (owner, 14:42 CST Dec 26 2026, "Yes, build it"; ruling own-test-pausing-work-on-full-mac; decision
# machine-load-brake, "Pause in place"). The call waits in the hook while the CPU alone is Full, then runs. After the row's time it
# is refused with the word to send it again. Memory and disk never hold.
LB_COMPILE_QUEUE = re.compile(re.escape("compile-queue run"))
LB_HOT = dict(load_per_cpu=12.0, cpu_limit=4.0, cpu_full_limit=8.0, brake_mode="normal")
LB_COOL = dict(LB_HOT, load_per_cpu=5.0)
LB_SEND_AGAIN = re.compile(r"[Ss]end the same call again")
LB_STARTED_ACTS = tuple(re.compile(_words) for _words in (r"own handoff", r"one one-time check-in", r"tell the session that started you"))


def lb_hold_check(later, want, held, names=(), lacks=(), first=None, given=None, agent=LB_AGENT, lift=None, **kwargs):
    """A call at CPU Full whose next readings are `later`. `held` is (least, most) seconds that the pause may last. `lift` is when the
    owner's one-act `override load-brake` lands: "before" the call or "during" its wait."""
    def check():
        spec = {"mode": "judge", "reading": lb_reading(**(LB_HOT if first is None else first)),
                "later": [one if isinstance(one, str) else lb_reading(**one) for one in later], "lift": lift}
        got, reason, side = lb_run("Bash", spec, given or {"command": "echo hi"}, agent=agent, **kwargs)
        if lift and got == "unparsable" and "override lifted: load-brake" in reason and "permissionDecision" not in reason:
            got = "allow"   # a lifted call prints the lift notice and no decision
        if got != want:
            return False, "%s, want %s: %s" % (got, want, reason[:200])
        if not held[0] <= side.get("held", -1) <= held[1]:
            return False, "held %s s, want %s to %s" % (side.get("held"), held[0], held[1])
        for pattern in names:
            if not pattern.search(reason):
                return False, "the reason lacks %r: %s" % (pattern.pattern[:40], reason[:200])
        for pattern in lacks:
            if pattern.search(reason):
                return False, "the reason holds %r: %s" % (pattern.pattern[:40], reason[:200])
        return True, "%s after %s s" % (got, side.get("held"))
    return check


lb_add("the pause: an agent's shell at CPU Full waits, then runs when the CPU is under Full",
       lb_hold_check([LB_HOT, LB_HOT, LB_COOL], "allow", (20, 60)))
lb_add("the pause: a CPU that stays Full is refused after 420 s, with the word to send the call again",
       lb_hold_check([LB_HOT], "deny", (419, 440), names=(LB_SEND_AGAIN, LB_COMMIT_OFFER), lacks=(LB_STOP_AGENT,)))
lb_add("the pause: memory that fills during the wait stops the agent as today",
       lb_hold_check([LB_HOT, dict(LB_COOL, memory_pct=97.2)], "deny", (5, 25), names=(LB_STOP_AGENT,), lacks=(LB_SEND_AGAIN,)))
lb_add("the pause: CPU and memory both Full stop the agent at once",
       lb_hold_check([LB_HOT], "deny", (0, 0), names=(LB_STOP_AGENT,), first=dict(LB_HOT, memory_pct=97.2)))
lb_add("the pause: CPU and disk both Full stop the agent at once",
       lb_hold_check([LB_HOT], "deny", (0, 0), names=(LB_STOP_AGENT,), first=dict(LB_HOT, disk_free_gb=3.1, disk_total_gb=926.0)))
lb_add("the pause: critical memory pressure holds no call once the CPU is under Full",
       lb_hold_check([dict(LB_HOT, memory_critical=True), dict(LB_COOL, memory_critical=True)], "allow", (5, 25), first=dict(LB_HOT, memory_critical=True)))
lb_add("the pause: an agent's last commit never waits",
       lb_hold_check([LB_HOT], "allow", (0, 0), given={"command": LB_LAST_COMMITS[0]}))
lb_add("the pause: a load that cannot be read lets the call go on",
       lb_hold_check([LB_HOT, "raise"], "allow", (5, 25)))
lb_add("the pause: the owner's override ends the wait and the call runs",
       lb_hold_check([LB_HOT], "allow", (5, 25), lift="during"))
lb_add("the pause: the owner's override lifts the whole brake, memory that filled during the wait too",
       lb_hold_check([dict(LB_HOT, memory_pct=97.2)], "allow", (5, 25), lift="during"))
for _what, _command in (("a heavy command", "npm install"), ("a test run outside the compile queue", "python3 -m pytest tests/x.py")):
    lb_add("the pause: %s never waits, because a later brake rule refuses it" % _what,
           lb_hold_check([LB_HOT, LB_HOT, LB_HOT, LB_COOL], "deny", (0, 0), names=(LB_COMPILE_QUEUE,), lacks=(LB_STOP_AGENT,), given={"command": _command}))
    lb_add("the pause: %s runs at once under the owner's override" % _what,
           lb_hold_check([LB_HOT, LB_HOT, LB_HOT, LB_COOL], "allow", (0, 0), lift="before", given={"command": _command}))
lb_add("the pause: a started session's shell waits too, then runs",
       lb_hold_check([LB_HOT, LB_COOL], "allow", (10, 45), agent=None, desktop=LB_STARTED, hat=LB_NO_HAT))
lb_add("the pause: a started session at a CPU that stays Full is told to send the call again",
       lb_hold_check([LB_HOT], "deny", (419, 440), names=(LB_SEND_AGAIN, LB_COMMIT_OFFER) + LB_STARTED_ACTS, agent=None, desktop=LB_STARTED, hat=LB_NO_HAT))
lb_add("the pause: a started session with the triage hat never waits",
       lb_hold_check([LB_HOT], "allow", (0, 0), agent=None, desktop=LB_STARTED, hat=("triage", LB_HOST_ID, "cwd", "local")))
lb_add("the pause: a session the owner opened never waits",
       lb_hold_check([LB_HOT], "allow", (0, 0), agent=None, desktop=LB_OPENED, hat=LB_NO_HAT))


def lb_hold_row_check():
    """The pause must end well before the app cuts the hook: a cut guard lets the call through unjudged. The later rules' reads of a
    hung git can take one silence window and its slack."""
    import limits
    if not any(row.get("id") == "cpu-full-hold-seconds" for row in lb_limit_rows()):
        return False, "hooks/limits.json has no row cpu-full-hold-seconds"
    held, app = limits.limit("cpu-full-hold-seconds"), limits.limit("command-hook-timeout")
    room = app - held - _lb_brake.CPU_HOLD_POLL_S[1]
    need = 2 * limits.limit("hook-read-silence-seconds")
    return room >= need, "hold %s s, app %s s, room %s s, want %s s" % (held, app, room, need)


lb_add("the pause: its limits row leaves the later rules room before the app cuts the hook", lb_hold_row_check)

lb_add("a started session on a PC, memory 97.2%: allowed, no read",   # his ruling names a full Mac
       lb_decision_check("Bash", lb_reading(memory_pct=97.2), "allow", tool_input={"command": "echo hi"}, desktop=LB_STARTED,
                         hat=LB_NO_HAT, mac=False, reads=0))
lb_add("a started session's agent, memory 97.2%: the agent's own refusal",
       lb_decision_check("Bash", lb_reading(memory_pct=97.2), "deny", (LB_STOP_AGENT,), tool_input={"command": "echo hi"},
                         agent=LB_AGENT, desktop=LB_STARTED, hat=LB_NO_HAT, lacks=(LB_STARTED_STOP,)))
lb_add("a started session's Bash at CLAUDE_CODE_REMOTE=true, memory 97.2%: allowed, no read",
       lb_decision_check("Bash", lb_reading(memory_pct=97.2), "allow", tool_input={"command": "echo hi"}, desktop=LB_STARTED,
                         hat=LB_NO_HAT, remote="true", reads=0))
lb_add("the orchestrator's own Bash, full machine: never braked, no read",
       lb_no_read_check("Bash", {"command": "df -h"}))
lb_add("an agent's Bash, normal reading: allowed, one read, no file",
       lb_decision_check("Bash", LB_NORMAL, "allow", tool_input={"command": "echo hi"}, agent=LB_AGENT))
lb_add("an agent's Bash, a read that raises: allowed",
       lb_decision_check("Bash", "raise", "allow", tool_input={"command": "echo hi"}, agent=LB_AGENT))
lb_add("an agent's Agent call, memory 97.2%: full, refused, one read, not two",
       lb_decision_check("Agent", lb_reading(memory_pct=97.2), "deny", LB_MEM_FULL, agent=LB_AGENT))
# The agent's call is a read, so no agent rule refuses it before the brake runs. A refusal there would end the case with
# the reader never reached.
lb_add("an agent's read_artifact, a read the allow list covers and that writes nothing: "
       "reads no load under the worst reading",
       lb_no_read_check("mcp__claude-artifacts__read_artifact", {"slug": "load-brake-probe"}, agent=LB_AGENT))
lb_add("a Bash call whose agent_id is malformed reads no load under the worst reading",
       lb_no_read_check("Bash", {"command": "echo hi"}, agent="not an id!"))

# A HEAVY SHELL AT THE CPU BUSY LIMIT (owner, 23:48 CST Dec 9 2026; decision machine-load-brake). A heavy shell command (the
# foreground heavy list: pytest, swift build or test, cargo, xcodebuild, make, and the installers) is refused while the
# 5-minute load per CPU is at or over the Busy limit. It applies to a foreground call, a background call and an agent's
# call alike. Recovery and tool commands are never refused here: the verdict wrapper's sweep, a compile-queue run (which
# waits inside), merge, git, `ci-job --lint` and `ci-job --plan`, cheap-lints --diff and gh. A `ci-job <job>` run of a job's
# suites is heavy and is refused at Busy. A platform with no CPU row is never refused here.
# The remedy names `compile-queue run`, which waits for the CPU and then runs the command. The one exception is a `ci-job <job>`
# run: its remedy is the CI push (the web runs the job) or the wait, and it names no compile-queue run (LB_CI_PUSH).
LB_SHELL_CPU_OVER = LB_CPU_OVER
LB_CI_PUSH = re.compile(r"\b[Pp]ush\b.*\bCI\b.*\bweb\b")
LB_WAIT_LOAD = re.compile(r"[Ww]ait for the load to drop")
LB_SHELL_RULE = re.compile(r"^load-brake: ")
LB_CAP_540 = re.compile(r"\b540\b")   # the old cap of a queued run's wait: the refusal names no cap, since that wait has none
LB_BACKGROUND = re.compile(r"\bbackground\b", re.I)   # the refusal says to start the queued run in the background
LB_LOAD_SWEEP_CALL = "verdict " + _lb_brake.LOAD_SWEEP.replace("<repo>", "{cwd}")


def lb_call_check(tool, tool_input, want, fake, agent=None, names=(), lacks=(), scope=True, mode=None, clock=None, rule=None,
                  remote=None, opened=None, limits_rows=None, loaded=False, own_env=None, transcript=None):
    """A `tool` call of `tool_input` under THE FAKE HOST `fake`, judged `want` (allow or deny). With `scope`, the platform has
    a CPU row, so the verdict branches on the load: the load average must be read before the call is judged (served). A deny
    must be the load-brake rule (or `rule`, the pattern of another one) and name each of `names`, and no `lacks` pattern. The fake's child-process count is not read
    here: an agent's call makes the guard's own checkout read, which is not the reader's. With `loaded`, main sees the fake host
    too, as in lb_required_run; its counts replace the reader's, so `loaded` takes scope=False."""
    def check():
        spec = {"mode": "judge", "fake": fake}
        if loaded:
            spec["loaded"] = fake
        got, reason, side = lb_run(tool, spec, tool_input, agent=agent, remote=remote, own_env=own_env,
                                   transcript=transcript, mode=mode, clock=clock, limits_rows=limits_rows)
        if got == "error":
            return False, reason
        if scope and not side.get("served", {}).get("loadavg"):
            return False, "the brake read no load average at %s, so %s is not judged" % (lb_cpu_text(fake), tool)
        if opened is not None and side.get("opened", 0) != opened:
            return False, "the brake opened the mode file %d time(s), want %d" % (side.get("opened", 0), opened)
        if got != want:
            return False, "%s at %s is %s, want %s: %s" % (tool, lb_cpu_text(fake), got, want, reason[:120])
        if want == "deny" and not (rule or LB_SHELL_RULE).search(reason):
            return False, "%s is refused, but not by load-brake: %s" % (tool, reason[:120])
        for pattern in names:
            if not pattern.search(reason):
                return False, "the reason does not match %r: %s" % (pattern.pattern[:30], reason[:120])
        for pattern in lacks:
            if pattern.search(reason):
                return False, "the reason matches %r, which it must not: %s" % (pattern.pattern[:30], reason[:120])
        return True, "%s as wanted" % got
    return check


lb_add("an agent's last commit at the CPU Full limit: allowed",
       lb_call_check("Bash", {"command": LB_LAST_COMMITS[0]}, "allow", LB_CPU_FULL_OVER, agent=LB_AGENT))


def lb_shell_check(command, want, fake, background=None, agent=None, names=(), lacks=(), scope=True, rule=None):
    """lb_call_check for a Bash call of `command`, with run_in_background set when `background` is given."""
    tool_input = {"command": command}
    if background is not None:
        tool_input["run_in_background"] = background
    return lb_call_check("Bash", tool_input, want, fake, agent=agent, names=names, lacks=lacks, scope=scope, rule=rule)


# THE COMPILE QUEUE IS REQUIRED (owner, 14:52 CST Dec 21 2026, "ok then go for it now"; decision machine-load-brake, the bullet
# "The compile queue is required, and its wait has no cap"). On a local darwin session with the queue on, a heavy BUILD or TEST
# shell command is refused at ANY load, idle included, with a reason that names `compile-queue run -- <command>` and says
# nothing about the CPU: the branch reads no load average. Lint, installers, `ci-job <job>` (busy-only, as above), sim-test,
# ios-ship, merge, git and gh stay allowed at idle. A cloud session, CI, a missing bin/compile-queue and a platform that is
# not darwin are never refused (fail open). Each case judges main under THE FAKE HOST (`loaded`), so the platform is the
# case's own, and lb_run clears CI and GITHUB_ACTIONS.
LB_IDLE = lb_fake("darwin")                     # 0.03 per CPU on 15 CPUs
LB_QUEUE_RUN = re.compile(re.escape("compile-queue run --"))   # the remedy's own form: the run goes after `--`
LB_REQUIRED_LACKS = (LB_CPU_WORD, LB_CI_PUSH, LB_WAIT_LOAD, LB_CAP_540)   # the required reason names no CPU, CI push, load wait or cap


def lb_required_run(command, fake, background=None, agent=None, remote=None, env=None, files=None):
    """A Bash call of `command`, judged in main under THE FAKE HOST `fake` (the platform and the files main sees are the fake's)."""
    tool_input = {"command": command}
    if background is not None:
        tool_input["run_in_background"] = background
    return lb_run("Bash", {"mode": "judge", "fake": fake, "loaded": fake}, tool_input, agent=agent, remote=remote, own_env=env,
                  files=files)


def lb_required_check(command, want, fake=None, background=None, agent=None, remote=None, env=None, names=(), lacks=(), files=None):
    """`command` at `fake` (an idle darwin host when None) is judged `want`. An allow is scoped first: `pytest -q` on a plain local
    darwin host with the queue on must be refused by load-brake, so an allow cannot pass because the queue is off in the fixture.
    A deny must be the load-brake rule, name each of `names`, no `lacks` pattern, read no load average, and start no uname."""
    fake = fake or LB_IDLE

    def check():
        if want == "allow":
            got, reason, side = lb_required_run("pytest -q", lb_fake("darwin"), agent=agent)
            if got == "error":
                return False, reason
            if got != "deny" or not LB_SHELL_RULE.search(reason):
                return False, "scope: 'pytest -q' on a plain local darwin host is %s, want a load-brake refusal: %s" % (got, reason[:100])
        got, reason, side = lb_required_run(command, fake, background, agent, remote, env, files)
        if got == "error":
            return False, reason
        if got != want:
            return False, "%r at %s is %s, want %s: %s" % (command, lb_cpu_text(fake), got, want, reason[:120])
        if want == "allow":
            return True, "allow as wanted"
        if not LB_SHELL_RULE.search(reason):
            return False, "%r is refused, but not by load-brake: %s" % (command, reason[:120])
        for pattern in names:
            if not pattern.search(reason):
                return False, "the reason does not match %r: %s" % (pattern.pattern[:30], reason[:120])
        for pattern in lacks:
            if pattern.search(reason):
                return False, "the reason matches %r, which it must not: %s" % (pattern.pattern[:30], reason[:120])
        if agent is None and (side.get("reads") or side.get("served", {}).get("loadavg")):   # an agent's call reads the load for its own CPU Full rule
            return False, "the required branch read the load (reader runs %s, load average reads %s)" % (
                side.get("reads"), side.get("served", {}).get("loadavg"))
        if any("uname" in child for child in side.get("children", [])):
            return False, "the required branch started uname, the platform is sys.platform: %s" % side["children"]
        return True, "deny as wanted"
    return check


LB_REQUIRED_NAMES = (LB_QUEUE_RUN,)
# Test runners and build tools of the brief, each as a separate case so one missing word shows by name.
LB_REQUIRED_REFUSE = ("pytest -q", "GUARD_FAMILY=load-brake python3 hooks/test_guard.py", "python3 -m unittest discover -s lint", "swift test", "swift build",
                    "cargo build", "cargo test", "go test ./...", "make", "make test", "xcodebuild -scheme App test",
                    "make ui-test", "make build", "make merge test", "node --test", "bash tests/run.sh", "verdict pytest -q", "GUARD_FAMILY=load-brake verdict python3 hooks/test_guard.py",
                    "red-run 0934d9f -- pytest -q", "red-run 0934d9f --add tests/x.py -- swift test", "caffeinate pytest -q",
                    "caffeinate -i make test", "caffeinate -t 3600 swift build")
for _command in LB_REQUIRED_REFUSE:
    lb_add("foreground %r at an idle CPU (0.03 per CPU): refused by load-brake, names compile-queue run, says nothing of the CPU or "
           "a CI push, reads no load" % _command,
           lb_required_check(_command, "deny", names=LB_REQUIRED_NAMES, lacks=LB_REQUIRED_LACKS))
lb_add("foreground 'pytest -q' at 3.9 per CPU (under Busy): refused by load-brake, names compile-queue run, no CPU, reads no load",
       lb_required_check("pytest -q", "deny", LB_CPU_UNDER, names=LB_REQUIRED_NAMES, lacks=LB_REQUIRED_LACKS))
lb_add("foreground 'pytest -q' at 4.1 per CPU (over Busy): refused with the required reason, not the CPU one: names compile-queue "
       "run, no CPU, reads no load",
       lb_required_check("pytest -q", "deny", LB_CPU_OVER, names=LB_REQUIRED_NAMES, lacks=LB_REQUIRED_LACKS))
lb_add("background 'pytest -q' at an idle CPU: refused by load-brake, names compile-queue run, no CPU",
       lb_required_check("pytest -q", "deny", background=True, names=LB_REQUIRED_NAMES, lacks=LB_REQUIRED_LACKS))
lb_add("an agent's 'pytest -q' at an idle CPU: refused by load-brake, names compile-queue run, no CPU",
       lb_required_check("pytest -q", "deny", agent=LB_AGENT, names=LB_REQUIRED_NAMES, lacks=LB_REQUIRED_LACKS))
lb_add("foreground 'pytest -q' at an idle CPU: the refusal says to start the queued run in the background, names no 540 s cap",
       lb_required_check("pytest -q", "deny", names=LB_REQUIRED_NAMES + (LB_BACKGROUND,), lacks=LB_REQUIRED_LACKS))
# A queued run, lint, installers, CI job, the queuing tools and recovery commands are allowed at idle.
for _command in ("compile-queue run -- pytest -q", "GUARD_FAMILY=load-brake compile-queue run -- python3 hooks/test_guard.py",
                 "compile-queue run --wait 600 --work test -- swift test", "verdict compile-queue run -- pytest -q",
                 "ruff check .", "eslint .", "mypy .", "shellcheck x.sh", "make lint", "npm run lint", "pre-commit run --all-files",
                 "pip install x", "npm ci", "brew install x", "bin/ci-job checks --step x", "bin/sim-test x", "bin/ios-ship x",
                 "merge 12 --ready", "git status", "gh pr view 1", "npx tsc --noEmit", "tsc --noEmit", "make phone", "make testflight",
                 "make merge", 'make merge ARGS="12 --confirm"',
                 "compile-queue run -- red-run 0934d9f -- pytest -q", "red-run 0934d9f -- compile-queue run -- pytest -q",
                 "caffeinate compile-queue run -- pytest -q",
                 "compile-queue run -- caffeinate -i pytest -q", "caffeinate -i git status", "red-run 0934d9f -- ruff check ."):
    lb_add("%r at an idle CPU: allowed (a queued run, wrapped or not, lint, an installer, ci-job, a type check, a queuing tool or its make target, or a recovery command)" % _command,
           lb_required_check(_command, "allow"))
for _label, _fake, _kinds in (("a cloud session", LB_IDLE, {"remote": "true"}), ("CI (CI=true)", LB_IDLE, {"env": {"CI": "true"}}),
                              ("GitHub Actions (GITHUB_ACTIONS=true)", LB_IDLE, {"env": {"GITHUB_ACTIONS": "true"}}),
                              ("a checkout with no bin/compile-queue", lb_fake("darwin", no_queue_bin=True), {}),
                              ("linux", lb_fake("linux"), {}), ("win32", lb_fake("win32"), {})):
    lb_add("'pytest -q' at an idle CPU in %s: allowed, the queue is off there and the guard fails open" % _label,
           lb_required_check("pytest -q", "allow", _fake, **_kinds))
lb_add("'pytest -q' at 4.1 per CPU on linux (no CPU row): allowed, no load read",
       lb_required_check("pytest -q", "allow", lb_fake("linux", load5=61.5)))
lb_add("'pytest -q' at 4.1 per CPU on win32 (no load average to read): allowed, the per-call brake judges no Windows CPU",
       lb_required_check("pytest -q", "allow", lb_fake("win32", load5=61.5, no_loadavg=True)))
# A BROWSER RUN GOES THROUGH THE QUEUE (owner, 00:39 and 13:04 CST Dec 31 2026). A headless Chrome binary, inline launch code, or
# `node|python|bash FILE` where FILE, or a file it imports or sources by a literal path (one hop), launches Chromium. The code is
# masked first, so a launch named in a string or a comment is no launch. Each launch carries both keychain switches, so the
# browser-keychain rule stays quiet and only the queue decides.
LB_LAUNCH = "await chromium.launch({ args: ['--use-mock-keychain', '--password-store=basic'] });\n"
LB_SHOT = "import { chromium } from 'playwright';\n" + LB_LAUNCH
LB_PY_SHOT = ("from playwright.sync_api import sync_playwright\n"
              "with sync_playwright() as p:\n"
              "    p.chromium.launch(args=['--use-mock-keychain', '--password-store=basic'])\n")
LB_SWITCHES = "--headless=new --use-mock-keychain --password-store=basic"
LB_BROWSER_REFUSE = (
    ("node shot.mjs", {"shot.mjs": LB_SHOT}),
    ("python3 shot.py", {"shot.py": LB_PY_SHOT}),
    ("node run.mjs", {"run.mjs": "import { go } from './lib/open.mjs';\nawait go();\n", "lib/open.mjs": LB_SHOT}),
    ("bash run.sh", {"run.sh": ". ./lib.sh\nshot\n", "lib.sh": "shot() { chrome %s about:blank; }\n" % LB_SWITCHES}),
    ('node -e "require(\'playwright\').chromium.launch({args:[\'--use-mock-keychain\',\'--password-store=basic\']})"', {}),
    ("chrome %s --screenshot about:blank" % LB_SWITCHES, {}),
    ('"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" %s about:blank' % LB_SWITCHES, {}),
)
for _command, _files in LB_BROWSER_REFUSE:
    lb_add("browser run %r at an idle CPU: refused by load-brake, names compile-queue run" % _command,
           lb_required_check(_command, "deny", names=LB_REQUIRED_NAMES, lacks=(LB_CPU_WORD,), files=_files))
LB_BROWSER_ALLOW = (
    ("compile-queue run -- node shot.mjs", {"shot.mjs": LB_SHOT}),
    ("bin/shoot --config shoot.json --out out", {"bin/shoot": "#!/usr/bin/env node\n" + LB_SHOT}),
    ("node skills/waiting-page/check_designs.mjs", {"skills/waiting-page/check_designs.mjs": LB_SHOT}),
    ("grep chromium.launch shot.mjs", {"shot.mjs": LB_SHOT}),
    ("chrome --version", {}),
    ("node text.mjs", {"text.mjs": "// chromium.launch() in a comment\n"
                                   "const a = 'chromium.launch()';\n"
                                   "const b = \"/* chromium.launch()\";\n"
                                   "const c = `\n// ${1}\nchromium.launch()\n`;\n"
                                   "const d = \"Don't\";\n"}),
    ("python3 text.py", {"text.py": "# chromium.launch()\nx = 'chromium.launch() #'\ny = \"\"\"\np.chromium.launch()\n\"\"\"\n"}),
    ("node two.mjs", {"two.mjs": "import './one.mjs';\n", "one.mjs": "import './far.mjs';\n", "far.mjs": LB_SHOT}),
)
for _command, _files in LB_BROWSER_ALLOW:
    lb_add("control, %r at an idle CPU: allowed (queued, a queuing or exempt tool, no launch in code, or two hops away)" % _command,
           lb_required_check(_command, "allow", files=_files))
LB_REVIEW = (
    # No size limit: a script over 1,000,000 bytes is read like any other, so its browser launch is found.
    ("a very large script that starts a browser", "node big.mjs", {"big.mjs": LB_SHOT + "//" + "x" * 1000000 + "\n"}, "deny"),
    ("a commented-out import is not followed", "node off.mjs",
     {"off.mjs": "// import './open.mjs';\n/* import './open.mjs'; */\n", "open.mjs": LB_SHOT}, "allow"),
    ("a shell script that only calls shoot", "bash s.sh",
     {"s.sh": "bin/shoot --config shoot.json --out out\n", "bin/shoot": "#!/usr/bin/env node\n" + LB_SHOT}, "allow"),
    ("a shell script that only calls check_designs.mjs", "bash s.sh",
     {"s.sh": "node skills/waiting-page/check_designs.mjs\n", "skills/waiting-page/check_designs.mjs": LB_SHOT}, "allow"),
    ("a syntax check runs nothing", "node --check shot.mjs", {"shot.mjs": LB_SHOT}, "allow"),
    ("a syntax check runs nothing", "bash -n run.sh", {"run.sh": "chrome %s about:blank\n" % LB_SWITCHES}, "allow"),
    ("webkit is a browser too", "playwright screenshot -b webkit about:blank a.png", {}, "deny"),
    ("webkit is a browser too", "playwright pdf --browser=webkit about:blank a.pdf", {}, "deny"),
)
for _why, _command, _files, _want in LB_REVIEW:
    lb_add("review case, %r at an idle CPU: %s (%s)" % (_command, "allowed" if _want == "allow" else "refused, names compile-queue run", _why),
           lb_required_check(_command, _want, names=LB_REQUIRED_NAMES if _want == "deny" else (), files=_files))
# The busy-CPU read of lint, installers and a CI job is unchanged: refused at 4.1 per CPU, naming the CPU, never as a required run.
for _command in ("ruff check .", "mypy .", "make lint", "npm run lint", "pip install x", "npm ci", "brew install x"):
    lb_add("%r at 4.1 per CPU: refused by load-brake for the CPU, names compile-queue run (lint and installers stay busy-only)" % _command,
           lb_shell_check(_command, "deny", LB_SHELL_CPU_OVER, names=(LB_COMPILE_QUEUE, LB_CPU_WORD), lacks=(LB_CI_PUSH,)))
for _command in (LB_LOAD_SWEEP_CALL, "compile-queue run -- pytest -q", "merge --help", "bin/ci-job checks --plan",
                 "bin/cheap-lints --diff main", "git status", "gh pr view 1"):
    lb_add("%r at 4.1 per CPU: allowed, a recovery or tool command is never refused here" % _command,
           lb_shell_check(_command, "allow", LB_SHELL_CPU_OVER))
lb_add("an agent's 'bin/cheap-lints --diff main' at 4.1 per CPU: allowed",
       lb_shell_check("bin/cheap-lints --diff main", "allow", LB_SHELL_CPU_OVER, agent=LB_AGENT))
lb_add("'pytest' named inside an echo string at 4.1 per CPU: allowed, a string is no command",
       lb_shell_check('echo "run pytest"', "allow", LB_SHELL_CPU_OVER))
lb_add("'pytest' after a # comment at 4.1 per CPU: allowed, a comment is no command",
       lb_shell_check("echo hi # pytest -q", "allow", LB_SHELL_CPU_OVER))
lb_add("'pytest' in a heredoc body at 4.1 per CPU: allowed, a body is no command",
       lb_shell_check("cat <<'EOF'\npytest -q\nEOF", "allow", LB_SHELL_CPU_OVER))
# CI JOB AND THE CPU BUSY LIMIT (owner, 23:48 CST Dec 9 2026, "every heavy command"). `ci-job <job>` runs a job's suites, so it is
# heavy at Busy, and its remedy is the CI push (the web runs the job) or the wait, never compile-queue run (decision
# machine-load-brake). `verdict` hides nothing, so `verdict bin/ci-job <job>` is the same run. `ci-job --lint` waits for the CPU
# inside itself, and `ci-job --plan` runs nothing: both are allowed.
LB_CI_JOB_NAMES = (LB_CI_PUSH, LB_WAIT_LOAD, LB_CPU_WORD)
# A full lint that the load brake lets through is refused by agent-full-lint, the session's own call too (owner, 15:42 CST
# Dec 24, 2026; decision lanes-run-no-full-ci-job). The refusal is not the brake's.
LB_FULL_LINT = (re.compile(r"^agent-full-lint: "),)
LB_NOT_BRAKE = (re.compile(r"^load-brake: "),)
for _command in ("bin/ci-job checks", "bin/ci-job lane --pinned", "verdict bin/ci-job checks"):
    lb_add("%r at 4.1 per CPU: refused by load-brake, names the CI push and the wait, not compile-queue run" % _command,
           lb_shell_check(_command, "deny", LB_SHELL_CPU_OVER, names=LB_CI_JOB_NAMES, lacks=(LB_COMPILE_QUEUE,)))
lb_add("'bin/ci-job checks' in the background at 4.1 per CPU: refused by load-brake, names the CI push and the wait, "
       "not compile-queue run",
       lb_shell_check("bin/ci-job checks", "deny", LB_SHELL_CPU_OVER, background=True, names=LB_CI_JOB_NAMES,
                      lacks=(LB_COMPILE_QUEUE,)))
# A CHAIN OF HEAVY PARTS. The CI push is the remedy only when every heavy part of the call is a `ci-job <job>` run, in any
# order. A local suite part (pytest, swift) anywhere in the chain gets compile-queue run instead. Both orders and both joiners
# (&& and ;) are pinned, so the remedy cannot read the first heavy part alone.
LB_CHAIN_LOCAL = ("bin/ci-job checks --step x && pytest -q", "pytest -q && bin/ci-job checks --step x",
                  "bin/ci-job checks --step x; swift test", "swift test; bin/ci-job checks --step x")
for _command in LB_CHAIN_LOCAL:
    lb_add("%r at 4.1 per CPU: refused by load-brake, names compile-queue run, no CI push and no CPU (a local suite part is in the chain)"
           % _command,
           lb_required_check(_command, "deny", LB_SHELL_CPU_OVER, names=LB_REQUIRED_NAMES, lacks=LB_REQUIRED_LACKS))
for _command in ("bin/ci-job checks && bin/ci-job lane --pinned", "bin/ci-job checks; bin/ci-job lane --pinned"):
    lb_add("%r at 4.1 per CPU: refused by load-brake, names the CI push and the wait, not compile-queue run (every part is a ci-job run)"
           % _command,
           lb_shell_check(_command, "deny", LB_SHELL_CPU_OVER, names=LB_CI_JOB_NAMES, lacks=(LB_COMPILE_QUEUE,)))
# A LAUNCHED CI JOB (owner, 18:06 CST Dec 7 2026: follow what the repo does, not a word-anywhere match). The command word is
# resolved through the command wrappers (verdict, env, time, nice, timeout), and an interpreter that runs a script (python3,
# bash) is caught by the script check (CHECK_SCRIPT_TAIL). Those forms are refused at Busy with the CI push remedy. Exempt: the
# --lint and --plan forms, and read-only parts (cat, grep, git log), so reading the file stays allowed. A chain with another
# heavy part keeps the compile-queue remedy. `caffeinate`, `xargs` and `sh -c` are out of scope (the known gap `bash -c` has).
LB_LAUNCHED_CI = ("python3 bin/ci-job checks", "python3 -I bin/ci-job checks", "bash bin/ci-job checks")
for _command in LB_LAUNCHED_CI:
    lb_add("%r at 4.1 per CPU: refused by load-brake, names the CI push and the wait, not compile-queue run (a launched ci-job run)"
           % _command,
           lb_shell_check(_command, "deny", LB_SHELL_CPU_OVER, names=LB_CI_JOB_NAMES, lacks=(LB_COMPILE_QUEUE,)))
lb_add("'python3 bin/ci-job x --step y && pytest' at 4.1 per CPU: refused by load-brake, names compile-queue run, no CI push and no CPU (a local part is in the chain)",
       lb_required_check("python3 bin/ci-job x --step y && pytest", "deny", LB_SHELL_CPU_OVER, names=LB_REQUIRED_NAMES,
                         lacks=LB_REQUIRED_LACKS))
lb_add("'python3 bin/ci-job --lint' at 4.1 per CPU: the brake lets it through, and agent-full-lint refuses it",
       lb_shell_check("python3 bin/ci-job --lint", "deny", LB_SHELL_CPU_OVER, rule=LB_FULL_LINT[0], lacks=LB_NOT_BRAKE))
for _command in ("python3 bin/ci-job --plan", "python3 bin/ci-job checks --plan",
                 "python3 -c 'print(1)'", "python3 script.py"):
    lb_add("%r at 4.1 per CPU: allowed (a --lint or --plan form, or a launcher with no ci-job word)" % _command,
           lb_shell_check(_command, "allow", LB_SHELL_CPU_OVER))
lb_add("'env X=1 bin/ci-job checks' at 4.1 per CPU: refused by load-brake, names the CI push and the wait, not compile-queue run "
       "(a wrapper resolves to the ci-job run)",
       lb_shell_check("env X=1 bin/ci-job checks", "deny", LB_SHELL_CPU_OVER, names=LB_CI_JOB_NAMES, lacks=(LB_COMPILE_QUEUE,)))
for _command in ("cat bin/ci-job", "grep -n x bin/ci-job", "git log -- bin/ci-job"):
    lb_add("%r at 4.1 per CPU: allowed (a read-only or git command is never a ci-job run)" % _command,
           lb_shell_check(_command, "allow", LB_SHELL_CPU_OVER))
for _command in ("bin/ci-job --lint", "bin/ci-job checks --lint"):
    lb_add("%r at 4.1 per CPU: the brake lets it through, and agent-full-lint refuses it" % _command,
           lb_shell_check(_command, "deny", LB_SHELL_CPU_OVER, rule=LB_FULL_LINT[0], lacks=LB_NOT_BRAKE))
lb_add("'bin/ci-job checks --plan' at 4.1 per CPU: allowed (a plan runs nothing)",
       lb_shell_check("bin/ci-job checks --plan", "allow", LB_SHELL_CPU_OVER))
# A quote or a comment mark before the heavy command: the scanner reads the segments, so pytest after them is still heavy.
lb_add("'echo \"# x\"; pytest -q' at 4.1 per CPU: refused by load-brake, a hash in quotes is no comment",
       lb_required_check('echo "# x"; pytest -q', "deny", LB_SHELL_CPU_OVER, names=LB_REQUIRED_NAMES))
lb_add("'echo \"it\'s\"; pytest -q' at 4.1 per CPU: refused by load-brake, a lone quote in text is no string",
       lb_required_check('echo "it\'s"; pytest -q', "deny", LB_SHELL_CPU_OVER, names=LB_REQUIRED_NAMES))
# The recovery controls of the merge and git kinds, the merge form that opens a ready pass and a plain git read.
lb_add("'merge 4491 --ready' at 4.1 per CPU: allowed, the merge tool is recovery",
       lb_shell_check("merge 4491 --ready", "allow", LB_SHELL_CPU_OVER))
lb_add("'git rev-parse HEAD' at 4.1 per CPU: allowed, git is recovery",
       lb_shell_check("git rev-parse HEAD", "allow", LB_SHELL_CPU_OVER))
lb_add("'run pytest' inside a git commit message at 4.1 per CPU: allowed",
       lb_shell_check('git commit -m "run pytest"', "allow", LB_SHELL_CPU_OVER))

# CPU FULL (owner, 23:48 CST Dec 9 2026; decision machine-load-brake). At the Full limit (load-per-cpu-full-darwin, 8.0 per
# CPU) a running agent's shell and file-write calls are refused, as at memory or disk Full. The orchestrator is never braked
# here: its own calls are the recovery path. 121.5 on 15 CPUs is 8.1 per CPU; 118.5 is 7.9, over Busy but under Full.
LB_CPU_FULL_AGENT_WRITES = (("Bash", {"command": "echo hi"}),
                            ("Write", {"file_path": "{cwd}/notes.txt", "content": "a"}))
for _tool, _given in LB_CPU_FULL_AGENT_WRITES:
    lb_add("an agent's %s at 8.1 per CPU (15 CPUs): full, refused, names the CPU reading and tells the agent to stop" % _tool,
           lb_call_check(_tool, _given, "deny", LB_CPU_FULL_OVER, agent=LB_AGENT, names=(LB_CPU_WORD, LB_STOP_AGENT)))
    lb_add("the orchestrator's %s at 8.1 per CPU (15 CPUs): never braked, allowed" % _tool,
           lb_call_check(_tool, _given, "allow", LB_CPU_FULL_OVER, scope=False))
    lb_add("an agent's %s at 7.9 per CPU (15 CPUs): under Full, allowed" % _tool,
           lb_call_check(_tool, _given, "allow", LB_CPU_FULL_UNDER, agent=LB_AGENT))

# A LINT START AT THE FULL DISK. `merge --lane-lint` already refuses at a full disk inside the merge tool, before it makes
# its lint tree (merge/test_lane_lint.py), so no guard case pins it here. A direct `bin/ci-job --lint` has no disk floor
# anywhere, so a background one is refused by the brake at a full disk. The lint start reads disk and memory, never
# the load average (decision machine-load-brake).
LB_CI_LINT_BG = {"command": "bin/ci-job --lint", "run_in_background": True}
LB_LANE_LINT_BG = {"command": "merge --lane-lint brake-reads-load-before-lint", "run_in_background": True}  # no time limit, so check-timeout passes the call
# The offer line the refusal ends with, read from the constant the guard emits (override.offer), never copied here.
LB_OVERRIDE_LINE = re.compile(re.escape(_lb_override.offer("load-brake")))
LB_LOAD_RULE = re.compile(r"^load-brake: ")
LB_LOAD_CITE = re.compile(r"machine-load-brake")
LB_SWEEP = re.compile(r"sweep\.py")   # the disk refusal names the sweep that frees space
lb_add("bin/ci-job --lint, background, 3.1 GB free of 926 GB: full, refused, names the disk, the sweep and the override line",
       lb_decision_check("Bash", lb_reading(disk_free_gb=3.1, disk_total_gb=926.0), "deny",
                         (LB_LOAD_RULE, LB_LOAD_CITE, LB_SWEEP, LB_OVERRIDE_LINE, lb_gb(3.1, 926)),
                         tool_input=LB_CI_LINT_BG))
lb_add("bin/ci-job --lint, background, normal reading: the brake reads once and lets it through, and agent-full-lint refuses it",
       lb_decision_check("Bash", LB_NORMAL, "deny", LB_FULL_LINT, tool_input=LB_CI_LINT_BG, reads=1, lacks=LB_NOT_BRAKE))
lb_add("merge --lane-lint, background, normal reading: allowed, the reader runs once",
       lb_decision_check("Bash", LB_NORMAL, "allow", tool_input=LB_LANE_LINT_BG, reads=1))
lb_add("a Bash call that is no lint start, 97.2% memory and 3.1 GB free of 926 GB: allowed, and the reader does not run",
       lb_decision_check("Bash", lb_reading(memory_pct=97.2, disk_free_gb=3.1, disk_total_gb=926.0), "allow",
                         tool_input={"command": "echo hi"}, reads=0))
lb_add("a Bash call that quotes bin/ci-job --lint in an echo, at a full disk: allowed, and the reader does not run",
       lb_decision_check("Bash", lb_reading(disk_free_gb=3.1, disk_total_gb=926.0), "allow",
                         tool_input={"command": 'echo "bin/ci-job --lint"'}, reads=0))

# A LINT START THAT NO run_in_background FLAG MARKS. A trailing `&` in a foreground call starts the lint in the background
# all the same, and a lint wrapped in `bash -c`, `sh -c` or a subshell is still a lint start. The brake judges each at a
# full disk, as it judges a plain background lint start, with one read. A `#` or an apostrophe inside quotes keeps its
# own meaning, so the lint after it is still judged. A lint named only in a trailing comment is no start.
LB_DISK_FULL = lb_reading(disk_free_gb=3.1, disk_total_gb=926.0)
LB_LINT_FULL_NAMES = (LB_LOAD_RULE, LB_LOAD_CITE, LB_SWEEP, LB_OVERRIDE_LINE, lb_gb(3.1, 926))


def lb_full_scope(reading, inner):
    """An allow at a full disk means something only when the reading the case forces is full. Its free space must sit
    under the full point, checked first, so a case whose reading drifts to a normal disk fails on its scope, not on the
    allow."""
    def check():
        free, total = reading["disk_free_gb"], reading["disk_total_gb"]
        point = lb_full_point(total)
        if not free < point:
            return False, "scope: %.2f GB free of %.0f GB is not under the full point %.2f GB" % (free, total, point)
        return inner()
    return check


lb_add("foreground, bin/ci-job --lint & echo $!, full disk: refused, names the disk, the sweep and the override line",
       lb_decision_check("Bash", LB_DISK_FULL, "deny", LB_LINT_FULL_NAMES,
                         tool_input={"command": "bin/ci-job --lint & echo $!"}))
lb_add('bash -c "bin/ci-job --lint", background, full disk: refused, names the disk, the sweep and the override line',
       lb_decision_check("Bash", LB_DISK_FULL, "deny", LB_LINT_FULL_NAMES,
                         tool_input={"command": 'bash -c "bin/ci-job --lint"', "run_in_background": True}))
lb_add("sh -c 'merge --lane-lint 9', background, full disk: refused, names the disk, the sweep and the override line",
       lb_decision_check("Bash", LB_DISK_FULL, "deny", LB_LINT_FULL_NAMES,
                         tool_input={"command": "sh -c 'merge --lane-lint 9'", "run_in_background": True}))  # no time limit, so check-timeout passes the call
lb_add("(cd W && bin/ci-job --lint), background, full disk: refused, names the disk, the sweep and the override line",
       lb_decision_check("Bash", LB_DISK_FULL, "deny", LB_LINT_FULL_NAMES,
                         tool_input={"command": "(cd W && bin/ci-job --lint)", "run_in_background": True}))
lb_add('echo "#"; bin/ci-job --lint, background, full disk: refused, names the disk (a hash in quotes is no comment)',
       lb_decision_check("Bash", LB_DISK_FULL, "deny", LB_LINT_FULL_NAMES,
                         tool_input={"command": 'echo "#"; bin/ci-job --lint', "run_in_background": True}))
lb_add("echo \"it's\"; bin/ci-job --lint, background, full disk: refused, names the disk (a lone quote in text is no string)",
       lb_decision_check("Bash", LB_DISK_FULL, "deny", LB_LINT_FULL_NAMES,
                         tool_input={"command": "echo \"it's\"; bin/ci-job --lint", "run_in_background": True}))
lb_add("echo hi # bin/ci-job --lint, background, full disk: allowed, and the reader does not run",
       lb_full_scope(LB_DISK_FULL, lb_decision_check("Bash", LB_DISK_FULL, "allow",
                                                     tool_input={"command": "echo hi # bin/ci-job --lint",
                                                                 "run_in_background": True}, reads=0)))

# THE ALLOW SIDE OF THE `&` GATE (decision machine-load-brake: "A foreground lint with no `&` is no start and reads
# nothing."). A foreground lint at a full disk is allowed, and the reader does not run. A `>&` or `&&` cuts no
# background list. `echo hi & ...` is refused by detached-launch, not by the brake, so its case pins only that the
# brake does not refuse it. A foreground `merge --lane-lint` with a time limit is refused by check-timeout at any limit.
# With no limit it is allowed (ruling own-896-897-glued-amp-b).
lb_add("foreground, bin/ci-job --lint, full disk: the brake does not read, and agent-full-lint refuses it",
       lb_full_scope(LB_DISK_FULL, lb_decision_check("Bash", LB_DISK_FULL, "deny", LB_FULL_LINT,
                                                     tool_input={"command": "bin/ci-job --lint"}, reads=0, lacks=LB_NOT_BRAKE)))
lb_add("foreground, bin/ci-job --lint 2>&1, full disk: the brake does not read, and agent-full-lint refuses it",
       lb_full_scope(LB_DISK_FULL, lb_decision_check("Bash", LB_DISK_FULL, "deny", LB_FULL_LINT,
                                                     tool_input={"command": "bin/ci-job --lint 2>&1"}, reads=0, lacks=LB_NOT_BRAKE)))
lb_add("foreground, echo hi & bin/ci-job --lint, full disk: refused by detached-launch and not the load brake, the reader does not run",
       lb_full_scope(LB_DISK_FULL, lb_decision_check("Bash", LB_DISK_FULL, "deny", (re.compile(r"^detached-launch: "),),
                                                     tool_input={"command": "echo hi & bin/ci-job --lint"}, reads=0,
                                                     lacks=(LB_LOAD_RULE, LB_LOAD_CITE))))
lb_add("foreground, bin/ci-job --lint && echo ok, full disk: the brake does not read, and agent-full-lint refuses it",
       lb_full_scope(LB_DISK_FULL, lb_decision_check("Bash", LB_DISK_FULL, "deny", LB_FULL_LINT,
                                                     tool_input={"command": "bin/ci-job --lint && echo ok"}, reads=0, lacks=LB_NOT_BRAKE)))
lb_add("foreground, merge --lane-lint 9, full disk: allowed (no time limit, so check-timeout passes it), the load brake does not refuse it, and the reader does not run",
       lb_full_scope(LB_DISK_FULL, lb_decision_check("Bash", LB_DISK_FULL, "allow",
                                                     tool_input={"command": "merge --lane-lint 9"}, reads=0)))

# LINUX MEMORY (decision machine-load-brake). On Linux the
# reader reads memory from /proc/meminfo, so memory over 90% refuses a background Agent start and a background lint start
# (merge --lane-lint, bin/ci-job --lint), locally and in a cloud session. Memory at 50% allows both. An unreadable
# meminfo is unread and counts as normal, and a full disk still refuses through it. The fake host serves the file.
LB_MEM96 = lb_names("memory", "96.0", "96")
LB_MEM_LINUX_NAMES = LB_MEM96 + (LB_LOAD_RULE, LB_LOAD_CITE, LB_OVERRIDE_LINE)
LB_BRAKE_NAMES_DISK = (lb_gb(3.1, 926), LB_LOAD_CITE)
lb_add("linux, local, Agent run_in_background true, memory 96%: full, refused, names the memory and the override line",
       lb_decision_check("Agent", None, "deny", LB_MEM_LINUX_NAMES, background=True,
                         fake=lb_fake("linux", memory=96.0)))
lb_add("linux, local, merge --lane-lint background, memory 96%: full, refused, names the memory and the override line",
       lb_decision_check("Bash", None, "deny", LB_MEM_LINUX_NAMES, tool_input=LB_LANE_LINT_BG,
                         fake=lb_fake("linux", memory=96.0)))
lb_add("linux, local, bin/ci-job --lint background, memory 96%: full, refused, names the memory and the override line",
       lb_decision_check("Bash", None, "deny", LB_MEM_LINUX_NAMES, tool_input=LB_CI_LINT_BG,
                         fake=lb_fake("linux", memory=96.0)))
lb_add("linux, local, Agent run_in_background true, memory 50%: allowed",
       lb_decision_check("Agent", None, "allow", background=True, fake=lb_fake("linux", memory=50.0)))
lb_add("linux, local, merge --lane-lint background, memory 50%: allowed, the reader runs once",
       lb_decision_check("Bash", None, "allow", tool_input=LB_LANE_LINT_BG, fake=lb_fake("linux", memory=50.0),
                         reads=1))
lb_add("linux, local, bin/ci-job --lint background, memory 50%: the brake lets it through, and agent-full-lint refuses it",
       lb_decision_check("Bash", None, "deny", LB_FULL_LINT, tool_input=LB_CI_LINT_BG, fake=lb_fake("linux", memory=50.0),
                         reads=1, lacks=LB_NOT_BRAKE))
# Between busy and full: a lint start is judged on full only, so memory over 80% and up to 90% passes it.
lb_add("linux, local, bin/ci-job --lint background, memory 90%: the brake lets it through, and agent-full-lint refuses it",
       lb_decision_check("Bash", None, "deny", LB_FULL_LINT, tool_input=LB_CI_LINT_BG, fake=lb_fake("linux", memory=90.0),
                         reads=1, lacks=LB_NOT_BRAKE))
lb_add("foreground, bin/ci-job --lint & echo $!, linux, local, memory 96%: refused, names the memory and the override line",
       lb_decision_check("Bash", None, "deny", LB_MEM_LINUX_NAMES, tool_input={"command": "bin/ci-job --lint & echo $!"},
                         fake=lb_fake("linux", memory=96.0)))
lb_add("linux, local, Agent run_in_background true, meminfo unreadable at 96%: unread, allowed",
       lb_decision_check("Agent", None, "allow", background=True,
                         fake=lb_fake("linux", memory=96.0, meminfo="unreadable")))
lb_add("linux, local, Agent run_in_background true, meminfo unreadable and 3.1 GB free of 926 GB: the disk still refuses",
       lb_decision_check("Agent", None, "deny", LB_BRAKE_NAMES_DISK, background=True,
                         fake=lb_fake("linux", memory=96.0, meminfo="unreadable", disk_free=3.1, disk_total=926.0)))
lb_add("linux, cloud, Agent run_in_background true, memory 96%: full, refused, names the memory",
       lb_decision_check("Agent", None, "deny", LB_MEM_LINUX_NAMES, background=True, remote="true",
                         fake=lb_fake("linux", memory=96.0)))
lb_add("linux, cloud, merge --lane-lint background, memory 96%: full, refused, names the memory",
       lb_decision_check("Bash", None, "deny", LB_MEM_LINUX_NAMES, tool_input=LB_LANE_LINT_BG, remote="true",
                         fake=lb_fake("linux", memory=96.0)))
lb_add("linux, cloud, bin/ci-job --lint background, memory 96%: full, refused, names the memory",
       lb_decision_check("Bash", None, "deny", LB_MEM_LINUX_NAMES, tool_input=LB_CI_LINT_BG, remote="true",
                         fake=lb_fake("linux", memory=96.0)))
lb_add("linux, cloud, Agent run_in_background true, memory 50%: allowed, and the reader runs once (the disk read)",
       lb_decision_check("Agent", None, "allow", background=True, remote="true",
                         fake=lb_fake("linux", memory=50.0), reads=1))

# CLOUD. With CLAUDE_CODE_REMOTE=true, a new Agent, Task or Workflow start is refused at a full disk (free space under
# the full point, which each case reads from guard.py rather than copying) or at memory over 90%. A cloud lane that fills the disk makes its writes fail,
# so the start is what gets stopped. Busy never brakes a cloud start. A running agent is never stopped, and
# reads no load. Allowed calls run end to end, so their file writes are checked too.
LB_CLOUD = "true"
def lb_sweep_text():
    """guard.LOAD_SWEEP, the whole sweep command a refusal must name. None when guard holds no such name."""
    return getattr(_load_guard_module(), "LOAD_SWEEP", None)


class LB_SWEEP_NAMED:
    """A refusal's reason holds guard.LOAD_SWEEP whole, read at each check. A bare `sweep.py` does not match."""
    pattern = "guard.LOAD_SWEEP"

    def search(self, text):
        sweep = lb_sweep_text()
        return bool(sweep) and sweep in text


LB_SWEEP = LB_SWEEP_NAMED()
LB_WAIT = re.compile(r"wait", re.I)   # and it never tells the session to wait
LB_CLOUD_STARTS = (("Agent", True, "run_in_background true"), ("Agent", None, "run_in_background left out"),
                   ("Agent", False, "run_in_background false"), ("Task", True, "run_in_background true"),
                   ("Task", None, "run_in_background left out"), ("Task", False, "run_in_background false"),
                   ("Workflow", None, "no run_in_background field"))


def lb_full_point(total):
    """The full point of a disk of `total` GB, in GB: the smaller of LOAD_FULL_DISK_SHARE percent of it and
    LOAD_FULL_DISK_GB. Read from guard.py at each call, so a changed constant moves every case with it."""
    guard = _load_guard_module()
    return min(total * guard.LOAD_FULL_DISK_SHARE / 100.0, guard.LOAD_FULL_DISK_GB)


def lb_cloud_disk_check(tool, free, total, want, side, tool_input=None, background=None, memory=None, fake=False,
                        reads=1, names=(), lacks=(), agent=None, disk_paths=None, disk_reads=None, remote=LB_CLOUD,
                        ruled_point=None):
    """A cloud call on a disk of `total` GB with `free` GB free. `side` is "under" or "above": where the free space
    must sit against the full point. That is checked first, so a case whose numbers drift past the point fails on its
    scope, not on the verdict. `ruled_point` (GB), when given, is the point the case reads against, as a literal: a
    moved share then fails on the verdict, not on the scope. `memory` None leaves memory unread.
    `fake` runs the real reader on a linux host."""
    def check():
        point = lb_full_point(total) if ruled_point is None else ruled_point
        where = "under" if free < point else "above"
        if where != side:
            return False, "scope: %.2f GB free of %.0f GB is %s the full point %.2f GB, the case wants %s" % (
                free, total, where, point, side)
        spec_fake = lb_fake("linux", disk_total=total, disk_free=free) if fake else None
        reading = None if fake else dict(LB_NORMAL, memory_pct=memory, disk_free_gb=free, disk_total_gb=total)
        return lb_decision_check(tool, reading, want, names=names, background=background, tool_input=tool_input,
                                 reads=reads, lacks=lacks, fake=spec_fake, agent=agent, remote=remote,
                                 disk_paths=disk_paths, disk_reads=disk_reads)()
    return check


CLOUD_VALUES =((None, False), ("true", True), ("TRUE", False), ("True", False), ("1", False), ("", False),
                ("false", False), (" true", False))
for _tool, _bg, _say in (("Agent", False, "run_in_background false"),
                         ("Agent", None, "run_in_background left out"),
                         ("Task", True, "run_in_background true"),
                         ("Task", False, "run_in_background false"),
                         ("Task", None, "run_in_background left out")):
    lb_add("cloud: %s, memory 99%%, disk 500 GB free of 926 GB, %s: refused, names the memory (owner, 2026-11-19 "
           "21:30 CST, confirmed 22:25 CST)" % (_tool, _say),
           lb_decision_check(_tool, lb_reading(memory_pct=99.0), "deny", LB_MEM99, background=_bg, reads=None,
                             remote=LB_CLOUD))
lb_add("cloud: start_session, memory 99%, disk 1.0 GB free of 926 GB: allowed, nothing written",
       lb_decision_check("mcp__ccd_session__start_session", LB_ALL_HIGH, "allow", reads=None, remote=LB_CLOUD))
for _tool in ("Agent", "Task"):
    lb_add("cloud: %s, memory 85.5%%, run_in_background true: busy, allowed" % _tool,
           lb_decision_check(_tool, lb_reading(memory_pct=85.5), "allow", background=True, reads=None,
                             remote=LB_CLOUD))
lb_add("cloud: an agent's Bash, memory 99%, disk 1.0 GB free of 926 GB: allowed, nothing written",
       lb_decision_check("Bash", LB_ALL_HIGH, "allow", tool_input={"command": "echo hi"}, agent=LB_AGENT,
                         reads=None, remote=LB_CLOUD))
# An agent's Agent call is a start call, not a running agent's write, so memory over 90% refuses it.
lb_add("cloud: an agent's Agent call, memory 97.2%: refused, names the memory (owner, 2026-11-19 21:30 CST, confirmed "
       "22:25 CST)",
       lb_decision_check("Agent", lb_reading(memory_pct=97.2), "deny", LB_MEM_FULL, agent=LB_AGENT, reads=None,
                         remote=LB_CLOUD))
# A cloud reader takes the /proc/meminfo path on any reported platform (guard_load_brake.py's _read_memory tests is_cloud() before
# the darwin arm), so this host reads meminfo, not the darwin counter. The fake serves both sources the same 97.2%, so
# this case does not show which source was read. It pins that a cloud start at memory over 90% is refused.
lb_add("cloud: Agent, a host that reports darwin reads /proc/meminfo, memory 97.2%, run_in_background false: refused, "
       "names the memory "
       "(owner, 2026-11-19 21:30 CST, confirmed 22:25 CST)",
       lb_decision_check("Agent", None, "deny", LB_MEM_FULL, background=False, fake=lb_fake("darwin", memory=97.2),
                         reads=None, remote=LB_CLOUD))
# A cloud start at a full disk is refused. Memory is forced unread here, so the disk alone trips (a cloud host's memory
# is read from /proc/meminfo; the cloud cases of that read are in the LINUX MEMORY block).
# The refusal names the disk reading and the sweep command, and never tells the session to wait.
for _tool, _bg, _say in LB_CLOUD_STARTS:
    lb_add("cloud: %s, %s, memory unread, disk 4.0 GB free of 252 GB (under the full point): refused, names the disk "
           "and sweep.py, never says wait" % (_tool, _say),
           lb_cloud_disk_check(_tool, 4.0, 252.0, "deny", "under", background=_bg,
                               names=(lb_gb(4.0, 252.0), LB_SWEEP), lacks=(LB_WAIT,)))
lb_add("cloud: Agent, run_in_background left out, memory unread, disk 2.0 GB free of 30 GB (under the 15% share, 4.5 GB): "
       "refused, names the disk and sweep.py, never says wait",
       lb_cloud_disk_check("Agent", 2.0, 30.0, "deny", "under", names=(lb_gb(2.0, 30.0), LB_SWEEP),
                           lacks=(LB_WAIT,), ruled_point=4.5))
lb_add("cloud: Agent, linux disk 3.1 GB free of 926 GB, run_in_background true, the real reader: refused, names the "
       "disk and sweep.py, never says wait",
       lb_cloud_disk_check("Agent", 3.1, 926.0, "deny", "under", background=True, fake=True,
                           names=(lb_gb(3.1, 926.0), LB_SWEEP), lacks=(LB_WAIT,)))
# The disk path. The probe records each path shutil.disk_usage is asked for. A cloud start reads the
# root folder's drive, once. A local start reads the home folder's drive, once.
lb_add("cloud: Agent, run_in_background true, disk 4.0 GB free of 252 GB, the real reader: the one disk read is \"/\"",
       lb_cloud_disk_check("Agent", 4.0, 252.0, "deny", "under", background=True, fake=True, disk_paths=["/"],
                           disk_reads=1, names=(lb_gb(4.0, 252.0), LB_SWEEP), lacks=(LB_WAIT,)))
lb_add("cloud: Workflow, disk 4.0 GB free of 252 GB, the real reader: a start reads the disk once",
       lb_cloud_disk_check("Workflow", 4.0, 252.0, "deny", "under", fake=True, disk_reads=1,
                           names=(lb_gb(4.0, 252.0), LB_SWEEP), lacks=(LB_WAIT,)))
lb_add("local: Agent, run_in_background true, disk 4.0 GB free of 252 GB, the real reader: the one disk read is "
       "the home folder's drive",
       lb_cloud_disk_check("Agent", 4.0, 252.0, "deny", "under", background=True, fake=True, remote=None,
                           disk_paths=lambda: [os.path.expanduser("~")], disk_reads=1,
                           names=(lb_gb(4.0, 252.0),)))
# Above the full point a cloud start passes at busy when memory is unread. Memory over 90% refuses it (the cases above).
# These do not pin the read.
for _tool, _bg, _say in LB_CLOUD_STARTS:
    lb_add("cloud: %s, %s, memory unread, disk 6.0 GB free of 252 GB (above the full point): allowed" % (_tool, _say),
           lb_cloud_disk_check(_tool, 6.0, 252.0, "allow", "above", background=_bg, reads=None))
lb_add("cloud: Agent, run_in_background true, memory unread, disk 10.0 GB free of 252 GB (busy, above the full point): "
       "allowed", lb_cloud_disk_check("Agent", 10.0, 252.0, "allow", "above", background=True, reads=None))
lb_add("cloud: Workflow, memory unread, disk 10.0 GB free of 252 GB (busy, above the full point): allowed",
       lb_cloud_disk_check("Workflow", 10.0, 252.0, "allow", "above", reads=None))
lb_add("cloud: Agent, memory unread, disk 500 GB free of 926 GB: allowed",
       lb_cloud_disk_check("Agent", 500.0, 926.0, "allow", "above", reads=None))
lb_add("cloud: Agent, memory unread, disk 3.5 GB free of 60 GB (under the 5 GB full point, 15% of the disk being 9 GB): "
       "refused, names the disk and sweep.py, never says wait",
       lb_cloud_disk_check("Agent", 3.5, 60.0, "deny", "under", names=(lb_gb(3.5, 60.0), LB_SWEEP),
                           lacks=(LB_WAIT,), ruled_point=5.0))
# Only the exact value "true" is cloud: the other values keep the local brake, so the refusal still stands.
for _remote in ("1", "TRUE", ""):
    lb_add("CLAUDE_CODE_REMOTE=%r is local: Agent, memory 97.2%%, run_in_background false: full, refused" % _remote,
           lb_decision_check("Agent", lb_reading(memory_pct=97.2), "deny", LB_MEM_FULL, background=False,
                             remote=_remote))


def cloud_name_check():
    """guard_core.is_cloud exists and returns True only for exactly "true", read from the environment at each call."""
    import importlib
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    core = importlib.import_module("guard_core")
    helper = getattr(core, "is_cloud", None)
    if not callable(helper):
        return False, "guard_core has no is_cloud: the cloud check has no one home yet"
    for value, want in CLOUD_VALUES:
        with mock.patch.dict(os.environ):
            if value is None:
                os.environ.pop("CLAUDE_CODE_REMOTE", None)
            else:
                os.environ["CLAUDE_CODE_REMOTE"] = value
            got = helper()
        if got is not want:
            return False, "is_cloud() with CLAUDE_CODE_REMOTE=%r gave %r, want %r" % (value, got, want)
    return True, 'True for exactly "true", False for the other values and when unset'


def cloud_one_home_check():
    """guard_load_brake.py holds guard_core's is_cloud: the brake reads the one cloud check."""
    import importlib
    _load_guard_module()  # a fresh load: guard's import chain binds guard_load_brake, the module read below
    core = importlib.import_module("guard_core")
    helper = getattr(core, "is_cloud", None)
    if not callable(helper):
        return False, "guard_core has no is_cloud: the cloud check has no one home yet"
    brake = importlib.import_module("guard_load_brake")
    got = getattr(brake, "is_cloud", None)
    if got is not helper:
        return False, "guard_load_brake does not hold guard_core.is_cloud (it holds %r)" % (got,)
    return True, "guard_load_brake holds guard_core.is_cloud"


lb_add('cloud check: guard_core.is_cloud exists and is True only for exactly "true"', cloud_name_check)
lb_add("cloud check: guard_load_brake holds guard_core.is_cloud, one home", cloud_one_home_check)


# A CLOUD SESSION. With CLAUDE_CODE_REMOTE "true", a start call is refused at a full disk or at memory over 90%, and
# reads the disk and memory once. A running agent's call skips the brake and reads no load. Only the exact value
# "true" is a cloud session. Unset and "false" are local and keep the brake. Every label names CLAUDE_CODE_REMOTE, so
# MUTATE_ONLY=CLAUDE_CODE_REMOTE runs this section alone.
LB_FULL_READING = lb_reading(memory_pct=97.2)   # a full machine: memory over 90%


def lb_hit_check(which, tool, reading, tool_input, remote=None, deny=None, reads=1, agent=None):
    """A direct call of load_hit (which "load_hit") or running_agent_hit (which "running_agent_hit") on the call's
    own payload, under a forced reading and `remote`. `deny` is None for the empty pair ("", ""), or the patterns
    the refusal's reason must name. `reads` is how many times the reader ran across the probe's two calls."""
    key = "hit" if which == "load_hit" else "running"

    def check():
        got, reason, side = lb_run(tool, {"mode": "hit", "reading": reading}, tool_input, agent=agent,
                                   remote=remote)
        if got == "error":
            return False, reason
        called, pair = side.get("reads"), side.get(key)
        if pair is None:
            return False, "guard.py defines no %s" % which
        if not isinstance(pair, list) or len(pair) != 2:
            return False, "%s returned %r, want a pair" % (which, pair)
        if deny is None:
            if pair != ["", ""]:
                return False, "%s returned %r, want the empty pair: %s" % (which, pair, pair[0][:90])
        else:
            if not pair[0]:
                return False, "%s returned the empty pair, want a refusal" % which
            for pattern in deny:
                if not pattern.search(pair[0]):
                    return False, "the reason does not name the reading (%s): %s" % (
                        pattern.pattern[:30], pair[0][:100])
        if called != reads:
            return False, "%s as wanted, but the reader ran %s time(s), want %d" % (which, called, reads)
        return True, "%s as wanted, the reader ran %d time(s)" % (which, called)
    return check


# A foreground trailing `&` starts a lint the same way. The brake's own call (load_hit) refuses it at a full disk, so
# the case does not depend on another rule that also refuses a detached merge.
lb_add("foreground, merge --lane-lint 9 &, full disk: the brake's own call refuses, names the disk and the sweep, the "
       "reader runs once",
       lb_hit_check("load_hit", "Bash", LB_DISK_FULL, {"command": "merge --lane-lint 9 &"},
                    deny=(lb_gb(3.1, 926), LB_SWEEP), reads=1))
lb_add("foreground, merge --lane-lint 9 &, memory 96%: the brake's own call refuses, names the memory, the reader runs once",
       lb_hit_check("load_hit", "Bash", lb_reading(memory_pct=96.0), {"command": "merge --lane-lint 9 &"},
                    deny=LB_MEM96, reads=1))
# A LINT START BEHIND A LAUNCHER. `python3 bin/merge --lane-lint N & echo $!` and `setsid bin/ci-job --lint & echo $!` run a
# lint in the background as `bin/ci-job --lint & echo $!` does, so a full machine refuses each one, with one read. A
# foreground call with no `&` starts no lint, so it reads nothing. The launcher is what each case varies.
# `python3` reaches no other refusal, so its cases judge the whole guard. `setsid` is refused by detached-launch on its
# own, so its cases judge the brake's own call (load_hit), as the `merge --lane-lint 9 &` cases above do.
LB_PY_MERGE_BG = {"command": "python3 bin/merge --lane-lint 12 & echo $!"}   # no time limit, so check-timeout passes the call
LB_SETSID_CI_BG = {"command": "setsid bin/ci-job --lint & echo $!"}
lb_add("python3 bin/merge --lane-lint 12 & echo $!, full disk: refused, names the disk, the sweep and the override line",
       lb_decision_check("Bash", LB_DISK_FULL, "deny", LB_LINT_FULL_NAMES, tool_input=LB_PY_MERGE_BG))
lb_add("linux, local, python3 bin/merge --lane-lint 12 & echo $!, memory 96%: full, refused, names the memory and the override line",
       lb_decision_check("Bash", None, "deny", LB_MEM_LINUX_NAMES, tool_input=LB_PY_MERGE_BG,
                         fake=lb_fake("linux", memory=96.0)))
lb_add("setsid bin/ci-job --lint & echo $!, full disk: the brake's own call refuses, names the disk and the sweep, the reader runs once",
       lb_hit_check("load_hit", "Bash", LB_DISK_FULL, LB_SETSID_CI_BG, deny=(lb_gb(3.1, 926), LB_SWEEP), reads=1))
lb_add("setsid bin/ci-job --lint & echo $!, memory 96%: the brake's own call refuses, names the memory, the reader runs once",
       lb_hit_check("load_hit", "Bash", lb_reading(memory_pct=96.0), LB_SETSID_CI_BG, deny=LB_MEM96, reads=1))
# Green controls: python3 on a normal machine is allowed. reads=None, since a lint start may read once.
lb_add("linux, local, python3 bin/merge --lane-lint 12 & echo $!, memory 50%: allowed (control)",
       lb_decision_check("Bash", None, "allow", tool_input=LB_PY_MERGE_BG, fake=lb_fake("linux", memory=50.0),
                         reads=None))
lb_add("setsid bin/ci-job --lint, foreground with no &, full disk: the brake's own call returns the empty pair, the reader does not run",
       lb_hit_check("load_hit", "Bash", LB_DISK_FULL, {"command": "setsid bin/ci-job --lint"}, reads=0))

# Cloud: a start call reads the disk and memory once, and its pair is empty only at a disk that is not full and memory
# not over 90%. A running agent's call reads nothing.
lb_add("CLAUDE_CODE_REMOTE=true, Agent run_in_background true, memory 97.2%: load_hit refuses, names the memory, "
       "the reader runs once (owner, 2026-11-19 21:30 CST, confirmed 22:25 CST)",
       lb_hit_check("load_hit", "Agent", LB_FULL_READING, lb_lane_input("Agent", True), remote="true", reads=1,
                    deny=LB_MEM_FULL))
lb_add("CLAUDE_CODE_REMOTE=true, Workflow, memory 97.2%: load_hit refuses, names the memory, the reader runs once "
       "(owner, 2026-11-19 21:30 CST, confirmed 22:25 CST)",
       lb_hit_check("load_hit", "Workflow", LB_FULL_READING, lb_lane_input("Workflow"), remote="true", reads=1,
                    deny=LB_MEM_FULL))
lb_add("CLAUDE_CODE_REMOTE=true, an agent's Bash, memory 97.2%: running_agent_hit returns the empty pair, "
       "the reader never runs",
       lb_hit_check("running_agent_hit", "Bash", LB_FULL_READING, {"command": "echo hi"}, remote="true", reads=0,
                    agent=LB_AGENT))
lb_add("CLAUDE_CODE_REMOTE=true, Agent run_in_background true, disk 1.0 GB free of 926 GB, memory 99%: refused, "
       "names the disk and sweep.py, the reader runs once",
       lb_decision_check("Agent", LB_ALL_HIGH, "deny", names=(lb_gb(1.0, 926.0), LB_SWEEP), lacks=(LB_WAIT,),
                         tool_input=lb_lane_input("Agent", True), remote="true"))
lb_add("CLAUDE_CODE_REMOTE=true, Workflow, disk 1.0 GB free of 926 GB, memory 99%: refused, names the disk and "
       "sweep.py, the reader runs once",
       lb_decision_check("Workflow", LB_ALL_HIGH, "deny", names=(lb_gb(1.0, 926.0), LB_SWEEP), lacks=(LB_WAIT,),
                         remote="true"))
for _tool, _given in LB_WRITES:   # the agent's Bash is the first of these
    lb_add("CLAUDE_CODE_REMOTE=true, an agent's %s, full reading: allowed, the reader never runs" % _tool,
           lb_no_read_check(_tool, _given, agent=LB_AGENT, remote="true"))

# Local: unset and "false" keep the brake, so each full reading is still refused, and the reader runs once.
for _remote, _say in ((None, "unset"), ("false", "false")):
    lb_add("CLAUDE_CODE_REMOTE %s, Agent run_in_background true, memory 97.2%%: load_hit refuses, names the memory"
           % _say,
           lb_hit_check("load_hit", "Agent", LB_FULL_READING, lb_lane_input("Agent", True), remote=_remote,
                        deny=LB_MEM_FULL))
    lb_add("CLAUDE_CODE_REMOTE %s, Workflow, memory 97.2%%: load_hit refuses, names the memory" % _say,
           lb_hit_check("load_hit", "Workflow", LB_FULL_READING, lb_lane_input("Workflow"), remote=_remote,
                        deny=LB_MEM_FULL))
    lb_add("CLAUDE_CODE_REMOTE %s, an agent's Bash, memory 97.2%%: running_agent_hit refuses, names the memory, "
           "tells the agent to stop" % _say,
           lb_hit_check("running_agent_hit", "Bash", LB_FULL_READING, {"command": "echo hi"}, remote=_remote,
                        deny=LB_MEM_FULL + (LB_STOP_AGENT,), agent=LB_AGENT))
    lb_add("CLAUDE_CODE_REMOTE %s, Agent run_in_background true, memory 97.2%%: refused, names the memory, "
           "one read" % _say,
           lb_decision_check("Agent", LB_FULL_READING, "deny", LB_MEM_FULL, background=True, remote=_remote))
    lb_add("CLAUDE_CODE_REMOTE %s, Workflow, memory 97.2%%: refused, names the memory" % _say,
           lb_decision_check("Workflow", LB_FULL_READING, "deny", LB_MEM_FULL, remote=_remote))
    lb_add("CLAUDE_CODE_REMOTE %s, an agent's Bash, memory 97.2%%: refused, names the memory, tells the agent to stop"
           % _say,
           lb_decision_check("Bash", LB_FULL_READING, "deny", LB_MEM_FULL + (LB_STOP_AGENT,),
                             tool_input={"command": "echo hi"}, agent=LB_AGENT, remote=_remote))

for _short, _tool in LB_TOOLS:
    lb_add("%s with the real reader starts no child process" % _short,
           lb_real_children_check(_tool), real=True)
lb_add("Agent with run_in_background false, the real reader, starts no child process",
       lb_real_children_check("Agent", background=False), real=True)
lb_add("the real reader starts no child process", lb_reader(lb_reader_children), real=True)
lb_add("the real reader writes no file", lb_reader(lb_reader_files), real=True)
lb_add("the real reader returns readings in range, and on Windows and Mac reads memory and disk, with no cpu_pct key",
       lb_reader(lb_reader_shape), real=True)


def lb_live_waits_check(tool):
    """A start call on the live judge, with no stub reading, makes no sleep: the CPU read's 200 ms wait."""
    def check():
        got, reason, side = lb_run(tool, {"mode": "judge"}, lb_lane_input(tool))
        if got == "error":
            return False, reason
        if not side.get("had_reader"):
            return False, "the guard has no read_load, so no real reading was taken"
        if side.get("sleeps"):
            return False, "%s slept %d time(s), want none" % (got, side["sleeps"])
        return True, "%s, no sleep" % got
    return check


def lb_live_times_check():
    """On Windows, no start call on the live judge makes a GetSystemTimes call, the CPU tick read."""
    if sys.platform != "win32":
        return SKIP, "GetSystemTimes is the Windows CPU tick read, so this runs on Windows only"
    for _short, tool in LB_TOOLS:
        got, reason, side = lb_run(tool, {"mode": "judge"}, lb_lane_input(tool))
        if got == "error":
            return False, reason
        if not side.get("had_reader"):
            return False, "the guard has no read_load, so no real reading was taken"
        if side.get("GetSystemTimes"):
            return False, "%s made %d GetSystemTimes call(s), want none" % (_short, side["GetSystemTimes"])
    return True, "no GetSystemTimes call on any start call"


for _short, _tool in LB_TOOLS:
    lb_add("%s on the live judge makes no sleep, so no 200 ms CPU wait" % _short,
           lb_live_waits_check(_tool), real=True)
lb_add("Windows: no start call on the live judge makes a GetSystemTimes call", lb_live_times_check, real=True)


# A SESSION TAGGED cs-build:lane (ruling own-1163-tags-removed-everywhere). The load brake reads no session tag: such a
# session's own shell or file write runs at a full machine, as an untagged session's does. Its heavy shell command is
# refused as any caller's, and its agents are braked as any agents.
LB_LANE = role_call("g1", ["cs-build:lane", "cs-repo:o/r"])   # the tagged record, as its transcript holds it
LB_OWN = ROLE_ENV                          # the env that names it: CLAUDE_CODE_REMOTE_SESSION_ID=cse_ROLEOWN01
LB_LANE_BASH = {"command": "echo hi"}
LB_BUSY = lb_reading(memory_pct=85.5)      # busy on memory: over 80%, not over 90%

for _tool, _given in (("Bash", LB_LANE_BASH), ("Write", {"file_path": "{cwd}/notes.txt", "content": "a"})):
    for _say, _fake in (("memory 97.2%", None), ("8.1 per CPU (15 CPUs)", LB_CPU_FULL_OVER)):
        lb_add("a session tagged cs-build:lane runs its own %s at %s: full, allowed, the reader runs 0 times"
               % (_tool, _say),
               lb_decision_check(_tool, LB_FULL_READING, "allow", tool_input=_given, fake=_fake, own_env=LB_OWN,
                                 transcript=LB_LANE, reads=0))
lb_add("a lane's 'pytest -q', 4.1 per CPU (15 CPUs): refused by load-brake as a required run, names compile-queue run",
       lb_call_check("Bash", {"command": "pytest -q"}, "deny", LB_SHELL_CPU_OVER, names=(LB_COMPILE_QUEUE,),
                     lacks=(LB_CPU_WORD,), loaded=True, scope=False, own_env=LB_OWN, transcript=LB_LANE))
lb_add("a lane's 'pytest -q', 3.9 per CPU: under Busy, still refused as a required run, names compile-queue run",
       lb_call_check("Bash", {"command": "pytest -q"}, "deny", LB_CPU_UNDER, names=(LB_COMPILE_QUEUE,),
                     lacks=(LB_CPU_WORD,), loaded=True, scope=False, own_env=LB_OWN, transcript=LB_LANE))

# An agent of a tagged session makes an agent's call, so it reads the load once, as any agent's write does.
lb_add("a lane session's agent Bash (agent_id set), memory 85.5%: busy, allowed, the reader runs once",
       lb_decision_check("Bash", LB_BUSY, "allow", tool_input=LB_LANE_BASH, agent=LB_AGENT, own_env=LB_OWN,
                         transcript=LB_LANE))
lb_add("a lane session's agent Bash (agent_id set), memory 97.2%: full, refused by the agent's stop, "
       "the reader runs once",
       lb_decision_check("Bash", LB_FULL_READING, "deny", LB_MEM_FULL + (LB_STOP_AGENT,), tool_input=LB_LANE_BASH,
                         agent=LB_AGENT, own_env=LB_OWN, transcript=LB_LANE))

# CRITICAL PRESSURE HOLDS HEAVY WORK AND STOPS NOBODY (owner, 16:46 CST Dec 24 2026, the ruling quoted at "a running agent goes
# on" above). A running agent goes on. A background lint start passes and waits inside. An agent's `ci-job <job>` run and
# installer, which wait for nothing, are refused one by one with no order to stop. The other Full readings stop an agent as before.
LB_CRITICAL = lb_reading(memory_critical=True)   # pressure critical, memory 40%, a free disk and an unread CPU
LB_STOP = (re.compile(r"Stop this agent"),)


def lb_agent_heavy_check(command, names=(), main_allowed=True, main_command=None, reading=LB_CRITICAL, word=LB_PRESSURE[0]):
    """An agent's `command` at critical pressure alone (or under `reading`, naming `word`) is refused by load-brake, names it and each of `names`, and gives no
    order to stop. With `main_allowed`, the orchestrator's same call passes, as before; `main_command` is that call where another
    rule refuses `command` itself. The read count is not judged: the agent's
    Full check and the heavy-command check may each read."""
    tool_input = {"command": command}
    agent = lb_decision_check("Bash", reading, "deny", (LB_LOAD_RULE, word) + names, tool_input=tool_input,
                              agent=LB_AGENT, lacks=LB_STOP, reads=None)
    main = lb_decision_check("Bash", reading, "allow",
                             tool_input={"command": main_command} if main_command else tool_input, reads=None)

    def check():
        ok, note = agent()
        if not ok or not main_allowed:
            return ok, note
        ok, note = main()
        return ok, note if ok else "the orchestrator's own call: " + note
    return check


lb_add("an agent's shell at 97.2% and critical pressure: stopped for the percent, and the text names no pressure",
       lb_decision_check("Bash", lb_reading(memory_pct=97.2, memory_critical=True), "deny", lb_names("memory", "97.2"),
                         tool_input={"command": "ls"}, agent=LB_AGENT, lacks=LB_PRESSURE))
lb_add("bin/ci-job --lint, background, critical pressure only: the brake reads once and lets it through, and agent-full-lint refuses it",
       lb_decision_check("Bash", LB_CRITICAL, "deny", LB_FULL_LINT, tool_input=LB_CI_LINT_BG, reads=1, lacks=LB_NOT_BRAKE))
lb_add("an agent's 'bin/ci-job checks' at critical pressure, CPU idle: refused, names the pressure; the orchestrator's passes",
       lb_agent_heavy_check("bin/ci-job checks", main_command="bin/ci-job checks --step x"))
lb_add("an agent's 'npm ci' at critical pressure: refused, names compile-queue run, no order to stop",
       lb_agent_heavy_check("npm ci", names=(LB_COMPILE_QUEUE,), main_allowed=False))

# COMPRESSED MEMORY AT 40% HOLDS NEW HEAVY WORK (owner, 01:02 CST Dec 31 2026, "ok let's do 40%"; decision machine-load-brake).
# It refuses a Workflow, an explicit background agent and an agent's heavy command. It stops no running agent, and a session
# start and an Agent call that leaves run_in_background out pass.
LB_SQUEEZED = lb_reading(compressed_pct=40.0)
LB_COMPRESSED = re.compile(r"compressed memory", re.I)
lb_add("Workflow at compressed memory 40%: refused, names compressed memory and no critical pressure",
       lb_decision_check("Workflow", LB_SQUEEZED, "deny", (LB_LOAD_RULE, LB_COMPRESSED), lacks=LB_PRESSURE))
lb_add("Agent, run_in_background true, at compressed memory 40%: refused, names compressed memory",
       lb_decision_check("Agent", LB_SQUEEZED, "deny", (LB_LOAD_RULE, LB_COMPRESSED), background=True, lacks=LB_PRESSURE))
lb_add("Workflow at compressed memory 39.9%: allowed",
       lb_decision_check("Workflow", lb_reading(compressed_pct=39.9), "allow"))
lb_add("Agent, run_in_background left out, at compressed memory 97%: allowed",
       lb_decision_check("Agent", lb_reading(compressed_pct=97.0), "allow"))
lb_add("start_session at compressed memory 97%: allowed",
       lb_decision_check("mcp__ccd_session__start_session", lb_reading(compressed_pct=97.0), "allow"))
lb_add("an agent's shell at compressed memory 97%: allowed, a running agent goes on",
       lb_decision_check("Bash", lb_reading(compressed_pct=97.0), "allow", tool_input={"command": "ls"}, agent=LB_AGENT, reads=None))
lb_add("an agent's 'bin/ci-job checks' at compressed memory 40%, CPU idle: refused, names it; the orchestrator's passes",
       lb_agent_heavy_check("bin/ci-job checks", main_command="bin/ci-job checks --step x", reading=LB_SQUEEZED, word=LB_COMPRESSED))


def lb_spy_control_check():
    """The spy counts one open of the path it watches, so a check that counts opens sees one when it happens."""
    def check():
        got, reason, side = lb_run(None, {"mode": "selfcheck_open"}, tool_input={}, transcript=LB_LANE, spy=True)
        if got == "error":
            return False, reason
        if side.get("opened") != 1:
            return False, "the spy counted %s open(s) of the transcript, want 1" % side.get("opened")
        return True, "the spy counts one open"
    return check


lb_add("probe control: the transcript spy counts one open of the transcript", lb_spy_control_check())


def shard_split_check():
    """GUARD_SHARD: the n shards of a list are disjoint, hold every item, and differ in size by one at most;
    "<i>-<n>" reads as "<i>/<n>", and a malformed value stops the run."""
    for size in (0, 1, 7, 3900):
        items = list(range(size))
        for n in range(1, 6):
            shards = [shard_of(items, (i, n)) for i in range(1, n + 1)]
            if sorted(sum(shards, [])) != items or max(map(len, shards)) - min(map(len, shards)) > 1:
                return False, "%d items in %d shards split as %s" % (size, n, [len(x) for x in shards])
    for good, want in (("1/3", (1, 3)), ("1-3", (1, 3)), ("2-3", (2, 3))):
        try:
            got = parse_shard(good)
        except SystemExit:
            return False, "GUARD_SHARD=%r was refused, want %r" % (good, want)
        if got != want:
            return False, "GUARD_SHARD=%r read as %r, want %r" % (good, got, want)
    for bad in ("0/2", "3/2", "1", "1/0", "a/b", "1/2/3", " 1/2", "01/2",
                "0-2", "3-2", "1-0", "a-b", "1-2-3", " 1-2", "1-2 ", "1-", "-2", "1/2-3", "1-2/3", "01-2"):
        try:
            parse_shard(bad)
        except SystemExit:
            continue
        return False, "GUARD_SHARD=%r was accepted" % bad
    if parse_shard("") != (1, 1) or parse_shard("2/3") != (2, 3):
        return False, "parse_shard misread an empty or a well-formed value"
    return True, "shards of 0 to 3900 items in 1 to 5 shards are disjoint and whole; i-n reads as i/n; bad values stop"


LOG_CHECKS_EXTRA.append(("GUARD_SHARD: the shards are disjoint and hold every case", shard_split_check))
LOG_FAMILY["GUARD_SHARD: the shards are disjoint and hold every case"] = "misc"
FIXTURELESS_CHECKS.add(shard_split_check)


# The runner must fail a case whose printed reason leads with another rule. The check below runs this runner
# in a child on the real section files plus one probe section. The probe's two cases name a stand-in guard (add's `guard`),
# a script that prints `records-page-ready: x` for the wrong-rule probe and `records-page: x` for the control. The child
# runs only the two probes (MUTATE_ONLY). The check runs that child once per GUARD_RULE_EXACT value: exact, unset and
# report. It is a log check in every run, beside shard_split_check.
RULE_EXACT_PROBE = "rule-exact probe"
RULE_EXACT_WRONG = RULE_EXACT_PROBE + ": a reason that leads with records-page-ready fails a case that wants records-page"
RULE_EXACT_CONTROL = RULE_EXACT_PROBE + " control: a reason that leads with records-page passes"
# decide runs every judged case through the load-brake probe, which loads the guard and calls its main(), so the stand-in
# has main() too, the shape hooks/guard.py has. A stand-in with only module-level code makes the probe exit 1, an error.
RULE_EXACT_STAND_IN = (
    "import json, sys\n"
    "def main():\n"
    "    command = str(json.loads(sys.stdin.read() or '{}').get('tool_input', {}).get('command', ''))\n"
    "    reason = 'records-page: x' if 'right-rule' in command else 'records-page-ready: x'\n"
    "    print(json.dumps({'hookSpecificOutput': {'permissionDecision': 'deny', 'permissionDecisionReason': reason}}))\n"
    "if __name__ == '__main__':\n"
    "    main()\n"
)


def rule_exact_probe_section(stand_in):
    """The probe section the child loads: two Bash cases judged by the stand-in, one wrong, one right."""
    return (
        "# section 99990\n"
        "FAMILY = \"misc\"\n"
        "add(%r, \"deny\", \"records-page\", guard=%r, command=\"wrong-rule probe\")\n"
        "add(%r, \"deny\", \"records-page\", guard=%r, command=\"right-rule probe\")\n"
    ) % (RULE_EXACT_WRONG, stand_in, RULE_EXACT_CONTROL, stand_in)
RULE_EXACT_LABEL = "GUARD_RULE_EXACT: exact fails a case whose reason leads with another rule, and passes the control"


def rule_exact_selftest_check():
    """Exact matching, read by one child run of the probe section for each GUARD_RULE_EXACT value: exact, the unset
    default, and report. The wrong-rule probe must FAIL under exact and under the default, and must PASS under report,
    which fails no rule check. The report must name the mismatch in all three runs, and the control must PASS in all
    three. section_child_run strips every GUARD_ key from the environment and sets only the ones it is given, so the
    default run has no GUARD_RULE_EXACT key at all. The stand-in must judge the wrong-rule probe deny, so a red names
    the rule gap and nothing else."""
    folder = tempfile.mkdtemp(dir=ROOT)
    stand_in = os.path.join(folder, "rule-exact-stand-in.py")
    with open(stand_in, "w", encoding="utf-8") as f:
        f.write(RULE_EXACT_STAND_IN)
    sections = os.path.join(folder, "sections")
    os.mkdir(sections)
    build_with_extra("s99990-rule-exact-probe.py", rule_exact_probe_section(stand_in))(sections)

    def probe_run(rule_exact):
        """The probe section's child with GUARD_RULE_EXACT set to rule_exact, or unset when it is None.
        -> (lines, wrong, control, problem): the two probes' verdict lines, and problem "" when the child gave
        one verdict per probe."""
        extra = {"MUTATE_ONLY": RULE_EXACT_PROBE}
        if rule_exact is not None:
            extra["GUARD_RULE_EXACT"] = rule_exact
        rc, out = section_child_run(sections, family="misc", extra_env=extra)
        if rc is None:
            return [], "", "", "the child run did not end within 300 s"
        lines = out.splitlines()
        wrong = [line for line in lines if line[:4] in ("PASS", "FAIL") and RULE_EXACT_WRONG in line]
        control = [line for line in lines if line[:4] in ("PASS", "FAIL") and RULE_EXACT_CONTROL in line]
        if len(wrong) != 1 or len(control) != 1:
            return [], "", "", ("the child gave %d wrong-rule and %d control verdict lines, want 1 each; its last line: %s"
                                % (len(wrong), len(control), (lines or [""])[-1][:100]))
        return lines, wrong[0], control[0], ""

    # (label, the GUARD_RULE_EXACT value or None for unset, whether the wrong-rule probe passes, the cause a red names)
    modes = (
        ("GUARD_RULE_EXACT=exact", "exact", False, "exact does not fail a reason that leads with another rule"),
        ("GUARD_RULE_EXACT unset", None, False,
         "the default does not match exactly, so a flipped default goes silent"),
        ("GUARD_RULE_EXACT=report", "report", True, "report fails no rule check, so a rule mismatch fails no case"),
    )
    for label, rule_exact, wrong_passes, cause in modes:
        lines, wrong, control, problem = probe_run(rule_exact)
        if problem:
            return False, "%s: %s" % (label, problem)
        if "deny" not in wrong.split("(want")[0]:
            return False, "%s: the stand-in did not judge the wrong-rule probe as deny: %s" % (label, wrong[:110])
        mismatch = [line for line in lines if line.startswith("rule-mismatch") and RULE_EXACT_WRONG in line]
        if not mismatch or "records-page-ready" not in mismatch[0]:
            return False, ("%s: the report names no mismatch for the wrong-rule probe, so the detector is not in this run"
                           % label)
        if not control.startswith("PASS"):
            return False, "%s: the control probe, whose reason leads with its own rule, did not pass: %s" % (
                label, control[:110])
        if wrong.startswith("PASS") != wrong_passes:
            return False, "%s: the wrong-rule probe %s: %s" % (
                label, "failed" if wrong_passes else "passed", cause)
    return True, ("exact and the default fail the wrong-rule probe, report passes it, and each names the mismatch; "
                  "the control passes in all three")


LOG_CHECKS_EXTRA.append((RULE_EXACT_LABEL, rule_exact_selftest_check))
LOG_FAMILY[RULE_EXACT_LABEL] = "misc"
FIXTURELESS_CHECKS.add(rule_exact_selftest_check)


# =========================================================================== MEMORY POINTS (owner 16:41 CST Dec 10 2026)
# Memory is judged at two points in every brake mode: busy over 80% and full over 90% (owner, "I'd prefer 80% and 90%"; the
# mode does not move them). Each point is a row of hooks/limits.json, `memory-busy` and `memory-full`, owner-cited, so the
# brake reads its limit from the file and holds no copy. The cases pin each point under, at and over, and prove the brake
# reads the row: a case's own limits file moves the point, and the judge follows it.
LB_MEM_BUSY_OVER = lb_names("memory", "80.1", "80")
LB_MEM_FULL_OVER = lb_names("memory", "90.1", "90")
LB_WRITE = {"file_path": "{cwd}/notes.txt", "content": "a"}


def lb_row_rows(row_id, value):
    """The real limits rows with `row_id` set to `value`: the case's own limits file (lb_run's limits_rows)."""
    return [dict(row, value=value) if row.get("id") == row_id else row for row in lb_limit_rows()]


lb_add("Workflow at memory 79.9%: not busy, allowed (under the busy point, 80%)",
       lb_decision_check("Workflow", lb_reading(memory_pct=79.9), "allow"))
lb_add("an agent's Write at memory 89.9%: busy, not full, allowed (under the full point, 90%)",
       lb_decision_check("Write", lb_reading(memory_pct=89.9), "allow", tool_input=LB_WRITE, agent=LB_AGENT))
lb_add("an agent's Write at memory 90.1%: full, refused, names the memory",
       lb_decision_check("Write", lb_reading(memory_pct=90.1), "deny", names=LB_MEM_FULL_OVER, tool_input=LB_WRITE,
                         agent=LB_AGENT))
lb_add("memory-busy row at 70: a Workflow at memory 70.1% is busy, refused, names the memory (the judge reads the row)",
       lb_decision_check("Workflow", lb_reading(memory_pct=70.1), "deny", names=lb_names("memory", "70.1", "70"),
                         limits_rows=lb_row_rows("memory-busy", 70.0)))
lb_add("memory-busy row at 70: a Workflow at memory 70.0% is not over the point, allowed",
       lb_decision_check("Workflow", lb_reading(memory_pct=70.0), "allow", limits_rows=lb_row_rows("memory-busy", 70.0)))
lb_add("memory-busy row at 80 (the file's own value): a Workflow at memory 75.0% is not busy, allowed (control)",
       lb_decision_check("Workflow", lb_reading(memory_pct=75.0), "allow", limits_rows=lb_row_rows("memory-busy", 80.0)))
lb_add("memory-full row at 85: an agent's Write at memory 85.1% is full, refused, names the memory (the judge reads the row)",
       lb_decision_check("Write", lb_reading(memory_pct=85.1), "deny", names=lb_names("memory", "85.1", "85"),
                         tool_input=LB_WRITE, agent=LB_AGENT, limits_rows=lb_row_rows("memory-full", 85.0)))
lb_add("memory-full row at 85: an agent's Write at memory 85.0% is not over the point, allowed",
       lb_decision_check("Write", lb_reading(memory_pct=85.0), "allow", tool_input=LB_WRITE, agent=LB_AGENT,
                         limits_rows=lb_row_rows("memory-full", 85.0)))


# A BROKEN LIMITS FILE NEVER TURNS MEMORY OFF. When hooks/limits.json cannot be read, memory is still refused at its points (busy
# over 80%, full over 90%: the last-known values), so a machine at 96% memory is refused at Full and one at 85.5% at Busy (busy and
# not full: 91% would be full). A row that cannot be read is never read as "no point", which would let memory through (main refused
# at 95 through a constant).
LB_BROKEN_LIMITS = "{not json"
lb_add("a broken limits file: an agent's Write at memory 96% is still refused as full, names the memory (a broken row never turns memory off)",
       lb_decision_check("Write", lb_reading(memory_pct=96.0), "deny", names=lb_names("memory", "96.0", "96"),
                         tool_input=LB_WRITE, agent=LB_AGENT, limits_rows=LB_BROKEN_LIMITS))
lb_add("a broken limits file: a Workflow at memory 85.5% is still refused as busy, not full, names the memory (a broken row never turns memory off)",
       lb_decision_check("Workflow", lb_reading(memory_pct=85.5), "deny", names=LB_MEM_BUSY, limits_rows=LB_BROKEN_LIMITS))


# =========================================================================== BRAKE MODES (decision machine-load-brake, the modes)
# The owner's mode is a file: <config dir>/state/brake-mode.json = {"mode": "light" | "normal" | "turbo", "until": ISO time or
# null}. Light allows a third less CPU load than normal (factor 2/3 of the Busy and Full rows), turbo a quarter more (factor 1.25;
# owner, 16:08 CST Dec 10 2026). Memory and disk never change (the MEMORY POINTS block). A missing, unreadable or corrupt file, an
# expired `until` and a cloud session read normal. The clock is the injected LOCAL_TIME_NOW (hooks/local_time.py), so the
# expiry cases do not read the real date. The cases below pin each mode's limits under, at and over, the reads of the mode file,
# and the fallback and cloud rules. Each refusal names its mode ("mode light", "mode turbo"), never a bare CPU word.
LB_CLOCK = "2099-01-01T00:00:00+00:00"        # the injected now: a year the real clock is not in
LB_LIVE_UNTIL = "2100-01-01T00:00:00+00:00"   # later than LB_CLOCK: the mode is live
LB_EXPIRED_UNTIL = "2098-12-31T00:00:00+00:00"  # earlier than LB_CLOCK, later than the real date: expired under LB_CLOCK only
LB_MODE_LIGHT = re.compile(r"\bmode light\b", re.I)
LB_MODE_TURBO = re.compile(r"\bmode turbo\b", re.I)
LB_FACTOR_IDS = ("load-per-cpu-light-factor-darwin", "load-per-cpu-turbo-factor-darwin")
LB_LIGHT_OVER_BUSY = lb_fake("darwin", load5=45.0)          # 3.0 per CPU on 15: over light Busy (2.667), under normal Busy (4.0)
LB_LIGHT_UNDER_BUSY = lb_fake("darwin", load5=39.9)         # 2.66 per CPU: under light Busy
LB_LIGHT_EDGE_OVER_BUSY = lb_fake("darwin", load5=40.05)    # 2.67 per CPU: over light Busy
LB_LIGHT_AT_BUSY = lb_fake("darwin", load5=4.0 * 2 / 3, cpus=1)   # exactly 4.0 * 2/3 per CPU (one CPU): at light Busy
LB_TURBO_OVER_NORMAL = lb_fake("darwin", load5=67.5)        # 4.5 per CPU: over normal Busy (4.0), under turbo Busy (5.0)
LB_TURBO_UNDER_BUSY = lb_fake("darwin", load5=74.85)        # 4.99 per CPU: under turbo Busy
LB_TURBO_AT_BUSY = lb_fake("darwin", load5=75.0)            # 5.0 per CPU: at turbo Busy, over it
LB_LIGHT_OVER_FULL = lb_fake("darwin", load5=81.0)          # 5.4 per CPU: over light Full (5.333), under normal Full (8.0)
LB_TURBO_OVER_NORMAL_FULL = lb_fake("darwin", load5=135.0)  # 9.0 per CPU: over normal Full (8.0), under turbo Full (10.0)
LB_HEAVY = {"command": "ruff check ."}   # a busy-only heavy command: a build or test run is refused at any load
LB_ECHO = {"command": "echo hi"}


def lb_mode(mode, until=None):
    """The mode file a case seeds: `mode` and `until` (None: no end), as the owner's switch writes it."""
    return {"mode": mode, "until": until, "id": "lb-owner", "at": LB_CLOCK}


def lb_factor_missing_rows():
    """The real limits rows without the two mode factor rows: the limits file of the fallback case."""
    return [row for row in lb_limit_rows() if row.get("id") not in LB_FACTOR_IDS]


lb_add("light, 3.0 per CPU, heavy lint: refused, names the CPU and mode light (light Busy is 2.667)",
       lb_call_check("Bash", LB_HEAVY, "deny", LB_LIGHT_OVER_BUSY, names=(LB_COMPILE_QUEUE, LB_CPU_WORD, LB_MODE_LIGHT),
                     lacks=(LB_CI_PUSH,), mode=lb_mode("light"), clock=LB_CLOCK))
lb_add("normal, 3.0 per CPU, heavy lint: allowed (control: normal Busy is 4.0)",
       lb_call_check("Bash", LB_HEAVY, "allow", LB_LIGHT_OVER_BUSY))
lb_add("normal, 4.5 per CPU, heavy lint: refused (control: over normal Busy, 4.0)",
       lb_call_check("Bash", LB_HEAVY, "deny", LB_TURBO_OVER_NORMAL, names=(LB_CPU_WORD,)))
lb_add("turbo, 4.5 per CPU, heavy lint: allowed (turbo Busy is 5.0)",
       lb_call_check("Bash", LB_HEAVY, "allow", LB_TURBO_OVER_NORMAL, mode=lb_mode("turbo"), clock=LB_CLOCK))
lb_add("light, 2.66 per CPU, heavy lint: allowed, under light Busy",
       lb_call_check("Bash", LB_HEAVY, "allow", LB_LIGHT_UNDER_BUSY, mode=lb_mode("light"), clock=LB_CLOCK))
lb_add("light, 2.67 per CPU, heavy lint: refused, over light Busy by 0.003, names mode light",
       lb_call_check("Bash", LB_HEAVY, "deny", LB_LIGHT_EDGE_OVER_BUSY, names=(LB_CPU_WORD, LB_MODE_LIGHT), lacks=(LB_CI_PUSH,),
                     mode=lb_mode("light"), clock=LB_CLOCK))
lb_add("light, 4.0 * 2/3 per CPU exactly, heavy lint: refused, at the light Busy limit (at is over)",
       lb_call_check("Bash", LB_HEAVY, "deny", LB_LIGHT_AT_BUSY, names=(LB_CPU_WORD, LB_MODE_LIGHT), lacks=(LB_CI_PUSH,),
                     mode=lb_mode("light"), clock=LB_CLOCK))
lb_add("turbo, 4.99 per CPU, heavy lint: allowed, under turbo Busy",
       lb_call_check("Bash", LB_HEAVY, "allow", LB_TURBO_UNDER_BUSY, mode=lb_mode("turbo"), clock=LB_CLOCK))
lb_add("turbo, 5.0 per CPU, heavy lint: refused, at turbo Busy (at is over), names mode turbo",
       lb_call_check("Bash", LB_HEAVY, "deny", LB_TURBO_AT_BUSY, names=(LB_CPU_WORD, LB_MODE_TURBO), lacks=(LB_CI_PUSH,),
                     mode=lb_mode("turbo"), clock=LB_CLOCK))
for _tool, _given in LB_CPU_FULL_AGENT_WRITES:
    lb_add("light, an agent's %s at 5.4 per CPU: full, refused, names the CPU and mode light, tells the agent to stop" % _tool,
           lb_call_check(_tool, _given, "deny", LB_LIGHT_OVER_FULL, agent=LB_AGENT, names=(LB_CPU_WORD, LB_MODE_LIGHT, LB_STOP_AGENT),
                         mode=lb_mode("light"), clock=LB_CLOCK))
    lb_add("normal, an agent's %s at 5.4 per CPU: under normal Full (8.0), allowed (control)" % _tool,
           lb_call_check(_tool, _given, "allow", LB_LIGHT_OVER_FULL, agent=LB_AGENT))
    lb_add("turbo, an agent's %s at 9.0 per CPU: under turbo Full (10.0), allowed" % _tool,
           lb_call_check(_tool, _given, "allow", LB_TURBO_OVER_NORMAL_FULL, agent=LB_AGENT, mode=lb_mode("turbo"), clock=LB_CLOCK))
    lb_add("normal, an agent's %s at 9.0 per CPU: over normal Full (8.0), refused (control)" % _tool,
           lb_call_check(_tool, _given, "deny", LB_TURBO_OVER_NORMAL_FULL, agent=LB_AGENT, names=(LB_CPU_WORD, LB_STOP_AGENT)))
lb_add("one mode read per brake read: an agent's echo at 2.66 per CPU under light opens the mode file once, reads the load once",
       lb_call_check("Bash", LB_ECHO, "allow", LB_LIGHT_UNDER_BUSY, agent=LB_AGENT, mode=lb_mode("light"), clock=LB_CLOCK, opened=1))
lb_add("light, a live until (2100), 3.0 per CPU, heavy lint: refused, names mode light",
       lb_call_check("Bash", LB_HEAVY, "deny", LB_LIGHT_OVER_BUSY, names=(LB_CPU_WORD, LB_MODE_LIGHT), lacks=(LB_CI_PUSH,),
                     mode=lb_mode("light", LB_LIVE_UNTIL), clock=LB_CLOCK))
lb_add("light, an expired until (2098, expired at 2099), 3.0 per CPU, heavy lint: allowed, the mode reads normal",
       lb_call_check("Bash", LB_HEAVY, "allow", LB_LIGHT_OVER_BUSY, mode=lb_mode("light", LB_EXPIRED_UNTIL), clock=LB_CLOCK))
lb_add("light, a corrupt mode file, 3.0 per CPU, heavy lint: allowed, a corrupt file reads normal",
       lb_call_check("Bash", LB_HEAVY, "allow", LB_LIGHT_OVER_BUSY, mode="{not json", clock=LB_CLOCK))
lb_add("light, the light factor row missing, 4.5 per CPU, heavy lint: refused at the normal Busy limit (never ok)",
       lb_call_check("Bash", LB_HEAVY, "deny", LB_TURBO_OVER_NORMAL, names=(LB_CPU_WORD,), lacks=(LB_CI_PUSH,),
                     mode=lb_mode("light"), clock=LB_CLOCK, limits_rows=lb_factor_missing_rows()))

# CLOUD CPU (owner, 00:09 CST Dec 23 2026, "cpu brake was intended to be built on cloud"; decision machine-load-brake). The limit is
# the row load-per-cpu-cloud. The mechanism cases inject a fixture row of 3.0: under the darwin 4.0, so a brake that reads another
# platform's row allows the 3.5 they refuse. The shipped-row cases read hooks/limits.json as it is, at the owner's 4.0 (15:50 CST
# Dec 23 2026, "C then"). A cloud host reports linux.
LB_CLOUD_LIMIT, LB_CLOUD_FULL_LIMIT = 3.0, 6.0
LB_NO_QUOTA_LINE = "max 100000\n"   # cgroup v2: no quota
LB_OPEN_PR = re.compile(r"open pull request", re.I)
LB_PUSH_WORD = re.compile(r"\b[Pp]ush\b")
LB_TURBO_WORDS = re.compile(r"brake turbo", re.I)


def lb_cloud_host(load5, cpus=4, affinity=None, cpu_max=LB_NO_QUOTA_LINE, **changes):
    return lb_fake("linux", load5=load5, cpus=cpus, affinity=affinity, cpu_max=cpu_max, **changes)


LB_CLOUD_OVER = lb_cloud_host(14.0)    # 3.5 per CPU on 4
LB_CLOUD_UNDER = lb_cloud_host(10.0)   # 2.5 per CPU on 4
LB_CLOUD_OVER_FULL = lb_cloud_host(36.0)   # 9.0 per CPU on 4: over the fixture Full row and the Mac's
LB_CLOUD_AT_SHIPPED = lb_cloud_host(16.0)      # 4.0 per CPU on 4: at the shipped cloud row
LB_CLOUD_UNDER_SHIPPED = lb_cloud_host(15.6)   # 3.9 per CPU on 4


def lb_no_cloud_rows():
    """The real limits rows, less any cloud row they come to hold."""
    return [row for row in lb_limit_rows() if row.get("platform") != "cloud"]


def lb_cloud_rows(*extra):
    """lb_no_cloud_rows plus the fixture cloud Busy and Full rows and `extra`."""
    return lb_no_cloud_rows() + [lb_cpu_row(LB_CLOUD_LIMIT, row_id="load-per-cpu-cloud", platform="cloud"),
                                 lb_cpu_row(LB_CLOUD_FULL_LIMIT, row_id="load-per-cpu-full-cloud", platform="cloud")] + list(extra)


def lb_cloud_shell(command, want, fake, rows=lb_cloud_rows, remote="true", agent=None, names=(), lacks=(), mode=None, loaded=False):
    """lb_call_check for a Bash call of `command`, in a cloud session unless `remote` is None. The limits file is read when the
    case runs."""
    def check():
        return lb_call_check("Bash", {"command": command}, want, fake, agent=agent, names=names, lacks=lacks, scope=False,
                             remote=remote, limits_rows=rows(), mode=mode, clock=LB_CLOCK, loaded=loaded)()
    return check


def lb_cloud_spawn(want, fake, rows=lb_cloud_rows, remote="true", background=True, names=(), lacks=(), tool="Agent"):
    """A start of `tool` under the real reader on the fake host `fake`."""
    def check():
        return lb_decision_check(tool, None, want, names=names, lacks=lacks, background=background, fake=fake,
                                 remote=remote, limits_rows=rows())()
    return check


lb_add("cloud: 'pytest -q' at 3.5 per CPU over the cloud row: refused for the CPU, the push offer needs an open pull request, "
       "no brake turbo", lb_cloud_shell("pytest -q", "deny", LB_CLOUD_OVER, names=(LB_CPU_WORD, LB_PUSH_WORD, LB_OPEN_PR),
                                        lacks=(LB_TURBO_WORDS,)))
lb_add("cloud: 'bin/ci-job checks' at 3.5 per CPU: refused, the push remedy needs an open pull request",
       lb_cloud_shell("bin/ci-job checks", "deny", LB_CLOUD_OVER, names=(LB_CPU_WORD, LB_PUSH_WORD, LB_OPEN_PR),
                      lacks=(LB_TURBO_WORDS,)))
lb_add("cloud: Agent, run_in_background true, 3.5 per CPU over the cloud row: refused for the CPU, no brake turbo",
       lb_cloud_spawn("deny", LB_CLOUD_OVER, names=(LB_CPU_WORD,), lacks=(LB_TURBO_WORDS,)))
lb_add("cloud: 'pytest -q', 64 CPUs, affinity 4, quota 8, load 14: judged on 4 CPUs, refused",
       lb_cloud_shell("pytest -q", "deny", lb_cloud_host(14.0, cpus=64, affinity=4, cpu_max="800000 100000\n"),
                      names=(LB_CPU_WORD,)))
lb_add("cloud: 'pytest -q', affinity 4, quota 2, load 7: judged on the 2 CPUs of the quota, refused",
       lb_cloud_shell("pytest -q", "deny", lb_cloud_host(7.0, cpu_max="200000 100000\n"), names=(LB_CPU_WORD,)))
lb_add("cloud: 'pytest -q', no /sys/fs/cgroup/cpu.max, 64 CPUs, affinity 4, load 14: no error, judged on the affinity, refused",
       lb_cloud_shell("pytest -q", "deny", lb_cloud_host(14.0, cpus=64, affinity=4, cpu_max=None), names=(LB_CPU_WORD,)))
lb_add("turbo, a turbo file in a cloud session, 3.5 per CPU, heavy lint: refused at the cloud row, a cloud session reads no mode",
       lb_cloud_shell("ruff check .", "deny", LB_CLOUD_OVER, names=(LB_CPU_WORD,), lacks=(LB_MODE_TURBO, LB_TURBO_WORDS),
                      rows=lambda: lb_cloud_rows(lb_cpu_row(1.25, row_id="load-per-cpu-turbo-factor-cloud", platform="cloud",
                                                            unit="factor of the CPU Busy and Full limits")),
                      mode=lb_mode("turbo")))
# Controls.
lb_add("cloud control: 'pytest -q' at 2.5 per CPU, under the cloud row: allowed",
       lb_cloud_shell("pytest -q", "allow", LB_CLOUD_UNDER))
lb_add("cloud control: 'pytest -q' at 3.5 per CPU with no cloud row: allowed",
       lb_cloud_shell("pytest -q", "allow", LB_CLOUD_OVER, rows=lb_no_cloud_rows))
lb_add("cloud control: Agent, run_in_background true, 3.5 per CPU with no cloud row: allowed",
       lb_cloud_spawn("allow", LB_CLOUD_OVER, rows=lb_no_cloud_rows))
lb_add("cloud control: 'pytest -q' with an unreadable load and a cloud row: allowed",
       lb_cloud_shell("pytest -q", "allow", lb_cloud_host(14.0, no_loadavg=True)))
lb_add("cloud control: Agent, run_in_background left out, 3.5 per CPU: allowed, a foreground start passes busy",
       lb_cloud_spawn("allow", LB_CLOUD_OVER, background=None))
lb_add("cloud control: Agent, run_in_background true, memory 85.5%, 2.5 per CPU: allowed, memory busy still refuses no cloud start",
       lb_cloud_spawn("allow", lb_cloud_host(10.0, memory=85.5)))
lb_add("local linux control: 'pytest -q' at 9.0 per CPU with a cloud row: allowed, no CPU row judges a local Linux session",
       lb_cloud_shell("pytest -q", "allow", LB_CLOUD_OVER_FULL, remote=None, loaded=True))
lb_add("local linux control: Agent, run_in_background true, 9.0 per CPU with a cloud row: allowed",
       lb_cloud_spawn("allow", LB_CLOUD_OVER_FULL, remote=None))
for _command in ("git push origin HEAD:lb-branch", "rm -rf /tmp/lb-scratch"):
    lb_add("cloud control: a running agent's %r at 9.0 per CPU, over the cloud Busy and Full rows: allowed" % _command,
           lb_cloud_shell(_command, "allow", LB_CLOUD_OVER_FULL, agent=LB_AGENT))
# The shipped row: each start the brake holds, at the owner's number and just under it, with no injected row.
for _want, _fake, _load, _names in (("deny", LB_CLOUD_AT_SHIPPED, "4.0", (LB_CPU_WORD,)),
                                    ("allow", LB_CLOUD_UNDER_SHIPPED, "3.9", ())):
    _say = "refused for the CPU" if _want == "deny" else "allowed"
    lb_add("shipped cloud row: 'pytest -q' at %s per CPU: %s" % (_load, _say),
           lb_cloud_shell("pytest -q", _want, _fake, rows=lb_limit_rows, names=_names))
    lb_add("shipped cloud row: Agent, run_in_background true, at %s per CPU: %s" % (_load, _say),
           lb_cloud_spawn(_want, _fake, rows=lb_limit_rows, names=_names))
    lb_add("shipped cloud row: Workflow at %s per CPU: %s" % (_load, _say),
           lb_cloud_spawn(_want, _fake, rows=lb_limit_rows, names=_names, background=None, tool="Workflow"))
lb_add("light, memory 90.1% (over the full point), an agent's Write: full, refused, the mode changes no memory point",
       lb_decision_check("Write", lb_reading(memory_pct=90.1), "deny", names=LB_MEM_FULL_OVER, tool_input=LB_WRITE, agent=LB_AGENT,
                         mode=lb_mode("light"), clock=LB_CLOCK))
lb_add("turbo, memory 90.1% (over the full point), an agent's Write: full, refused, the mode changes no memory point",
       lb_decision_check("Write", lb_reading(memory_pct=90.1), "deny", names=LB_MEM_FULL_OVER, tool_input=LB_WRITE, agent=LB_AGENT,
                         mode=lb_mode("turbo"), clock=LB_CLOCK))
lb_add("light, memory 85.5% (busy, not full), an agent's Write: allowed (control: busy does not stop an agent's write)",
       lb_decision_check("Write", lb_reading(memory_pct=85.5), "allow", tool_input=LB_WRITE, agent=LB_AGENT,
                         mode=lb_mode("light"), clock=LB_CLOCK))


# =========================================================================== agent role model
#
# Rule agent-role-model (decision agent-model-cap). Three parts, one reader of the table:
#   1. A spawn whose model ranks above its role's row is denied. The row is read at each spawn from
#      the pointer checkout's docs/decisions/agent-model-cap.md, so the guard holds no copy of it.
#   2. A spawn with no model, whose role has no `model:` pin in the pointer's agents/<file>.md, is
#      denied when CLAUDE_CODE_SUBAGENT_MODEL is unset or empty in the guard's environment.
#   3. A decision file that cannot be read fails open: the spawn passes, and guard.log gets one
#      unread line.
# The pointer is the checkout the owner's global rules name. The cases that judge the owner's rows
# name the real checkout (REPO), so they judge the rows the owner set. Opus is never this rule's
# deny: an Opus spawn above its row is refused under agent-model-cap (rule 9d, item 127 pick a).
