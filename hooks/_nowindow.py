"""One home for starting a child process with no console window.

Why: console windows kept popping into the foreground on
Windows when a hook, mod or tool started a helper program. Every product file that starts a child
process calls the wrappers here, never `subprocess` directly. lint/check_no_window_spawn.py scans for
a raw call. hooks/test_nowindow.py pins this contract.

Each wrapper is a drop-in for the `subprocess` function of the same name. On Windows it ORs
CREATE_NO_WINDOW into the caller's `creationflags` and keeps every flag the caller passed. Elsewhere
it adds nothing. On Windows, when the caller gives no stdin and no input, the child inherits this process's
stdin only when it is a pipe or a file. A console stdin, or one that cannot be read, becomes an empty stdin: a
no-window child cannot use an inherited console stdin, and its own subprocess calls fail with WinError 6. The
platform is read at call time, and the wrapper looks up `subprocess.<name>` at call time too, so a test patch
on `subprocess.<name>` sees the call.

A PowerShell start (powershell or pwsh, with or without .exe or a folder; a list or a string command) also gets
`-NonInteractive` (every platform) and `-WindowStyle Hidden` (Windows only: PowerShell 7 on Linux and macOS rejects it) written right after the program, each only when the caller has not passed it.
They land before -File, -Command and -EncodedCommand, so they reach PowerShell and never the script. The caller's list is
never changed. Any other start passes through as it came. lint/check_no_window_spawn.py reads PowerShell text for a start that
shows a window; this is the helper's side of the same rule.

Limit: on Windows, when the wrapper sets stdin, Python hands the child the caller's own stdout and stderr
when the caller redirects neither (subprocess fills all three standard handles once one is set). Where that
output lands under the flag is unmeasured. A site that must show a child's output on the caller's terminal
carries a `# nowindow: <reason>` marker and calls `subprocess` itself.
"""
import contextlib
import io
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import threading

CREATE_NO_WINDOW = 0x08000000  # subprocess has no such name on a non-Windows runner

# The hang stop's one home (decision hang-stop): the words of bin/verdict's HANG line, the pattern that reads it, and the default stop time.
# bin/verdict prints the line, bin/ci-job and merge/merge.py read it; none copies a word of it.
HANG_SECONDS_DEFAULT = 600  # seconds of no output and no CPU before a CI or lane lint step is stopped; bin/ci-job gives it to each step that has no value of its own
HANG_WORDS = "no output or CPU for"
REPEAT_WORDS = "only repeated lines for"  # the stop on output that keeps arriving with no new line in it
HANG_EXIT = 124  # the exit code of a step the hang stop ended
HANG_LINE = re.compile(r"HANG .+ rc=%d (?:%s|%s) \d+s, stopped \(\d+(?:\.\d+)?s\) log=" % (HANG_EXIT, re.escape(HANG_WORDS), re.escape(REPEAT_WORDS)))  # only verdict's own line: the fixed words after the step name


def hang_line(shown, rc, seconds, took, log, words=HANG_WORDS):
    """The one HANG line bin/verdict prints when it stops a step. HANG_LINE reads it; `rc` is HANG_EXIT, `took` is the run's time as text, such as 61.2s,
    and `words` is HANG_WORDS or REPEAT_WORDS."""
    return f"HANG {shown} rc={rc} {words} {seconds}s, stopped ({took}) log={log}"


POWERSHELLS = ("powershell", "pwsh")
PS_STYLES = ("hidden", "normal", "minimized", "maximized")
PS_ENDS_OPTIONS = ("file", "command", "encodedcommand")  # PowerShell reads what follows as the script or its text
PS_WORD = re.compile(r'(?:"[^"]*"|[^\s"])+')  # one word of a command string: a double-quoted part may hold spaces


def _program_name(program):
    """The lower-case name of a program: the text after the last slash or backslash, without a .exe ending. "" when it is not text."""
    try:
        text = os.fsdecode(program)
    except TypeError:
        return ""
    name = text.replace("\\", "/").rsplit("/", 1)[-1].lower()
    return name[:-4] if name.endswith(".exe") else name


def _ps_option(arg):
    """The lower-case option name of a PowerShell argument written -name, /name or -name:value; "" when it is not an option."""
    text = str(arg)
    if len(text) < 2 or text[0] not in "-/":
        return ""
    return text[1:].partition(":")[0].lower()


def _ps_prefix(name, full, shortest):
    """True when name is a prefix of the option `full` at least `shortest` characters long (PowerShell takes any unambiguous prefix)."""
    return shortest <= len(name) <= len(full) and full.startswith(name)


def _ps_holds_flags(args):
    """(non_interactive, window_style): the PowerShell options in args[1:] before -File, -Command or -EncodedCommand, since what
    follows those belongs to the script. -w is PowerShell's short -WindowStyle only with a window style after it (pwsh reads a
    bare -w as -WorkingDirectory)."""
    non_interactive = window_style = False
    for i, arg in enumerate(args[1:], 1):
        name = _ps_option(arg)
        if name and any(_ps_prefix(name, full, 1) for full in PS_ENDS_OPTIONS):
            break
        value = str(arg).partition(":")[2] if ":" in str(arg) else (str(args[i + 1]) if i + 1 < len(args) else "")
        if _ps_prefix(name, "noninteractive", 3):
            non_interactive = True
        elif _ps_prefix(name, "windowstyle", 2) or (name == "w" and value.lower() in PS_STYLES):
            window_style = True
    return non_interactive, window_style


def _ps_missing(non_interactive, window_style):
    """The PowerShell arguments to add for the flags the caller has not passed."""
    extra = []
    if not non_interactive:
        extra.append("-NonInteractive")
    # PowerShell 7 on Linux and macOS rejects -WindowStyle ("not implemented on this platform"), so only Windows gets it.
    if not window_style and (sys.platform == "win32" or os.name == "nt"):
        extra += ["-WindowStyle", "Hidden"]
    return extra


def _hidden_command(text):
    """text with the PowerShell flags written after its first word, when that word is a PowerShell and the flags are missing; else text."""
    words = list(PS_WORD.finditer(text))
    if not words or _program_name(words[0].group().replace('"', "")) not in POWERSHELLS:
        return text
    extra = _ps_missing(*_ps_holds_flags([word.group().replace('"', "") for word in words]))
    if not extra:
        return text
    end = words[0].end()
    return text[:end] + " " + " ".join(extra) + text[end:]


def hidden_args(args):
    """args, or a new list with the PowerShell flags put right after the program when args start a PowerShell and lack them. A string
    command is read word by word; a PowerShell one comes back as a new string, any other as it came."""
    if isinstance(args, str):
        return _hidden_command(args)
    if not isinstance(args, (list, tuple)) or not args or _program_name(args[0]) not in POWERSHELLS:
        return args
    extra = _ps_missing(*_ps_holds_flags(args))
    return [args[0], *extra, *args[1:]] if extra else args


def _start(args, kwargs):
    """(args, kwargs) with the PowerShell flags put into the command a wrapper was given, passed as the first argument or as `args=`."""
    if args:
        return (hidden_args(args[0]), *args[1:]), kwargs
    if "args" in kwargs:
        return args, dict(kwargs, args=hidden_args(kwargs["args"]))
    return args, kwargs


VERDICT_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "bin", "verdict")


def _load_script(name, path):
    """A script with no .py name, as a module. Compiled here, with no import loader. A loader can cache bytecode beside the script
    (hooks/launch_guard.py patches get_code to write one), and the install test reads a bin/__pycache__ as a file that did not land."""
    import types

    module = types.ModuleType(name)
    module.__file__ = path
    with open(path, "rb") as handle:
        code = compile(handle.read(), path, "exec", dont_inherit=True)
    exec(code, module.__dict__)
    return module


def load_verdict():
    """bin/verdict as a module, loaded by path since it has no .py name: the one home of the hang check, for a caller that watches
    its own child under it (bin/hang-shell, merge/merge.py)."""
    return _load_script("verdict", VERDICT_PATH)


def load_sim_lease(hooks=None):
    """bin/sim-lease as a module: the one loader for the guard (hooks/guard_simulator.py) and the compile queue. `hooks` is the
    folder bin/ sits beside (guard_core.HOOKS_HOME), for a caller that may load this file from hooks/guard.d/<id>/."""
    bin_dir = os.path.join(hooks, "..", "bin") if hooks else os.path.dirname(VERDICT_PATH)
    return _load_script("sim_lease", os.path.join(bin_dir, "sim-lease"))


# The disk stop's one home (decision machine-load-brake, a running job stops on a full disk): the words of the DISK line, the pattern
# that reads it, and the watch that bin/verdict and hooks/compile_queue.py run_cmd tick in their wait loops. A reader of the HANG
# line reads the DISK line too, through stop_line or is_stop_line.
DISK_TICK = 1.0  # seconds between two reads of the drives: the shipped value of the row disk-watch-seconds (disk_tick_seconds)
DISK_EXIT = 28  # the exit code of a run the disk stop ended (ENOSPC's number)
DISK_NEST_ENV = "VERDICT_DISK_NEST"  # set for the child of a wrapper that can stop it, so a wrapper inside does not watch
DISK_WORDS = "under the stop floor"
DISK_LINE = re.compile(r"DISK \w+: \d+\.\d GB free of \d+ GB, %s" % re.escape(DISK_WORDS))
# A word the recovery read (hooks/guard_stream.py recovery_act) can hit, tested on the argv before that module is loaded.
_RECOVERY_HINT = re.compile(r"git|merge|ci-job|sweep")


def disk_line(drive, free, total):
    """The one DISK line a wrapper prints when it stops a run. DISK_LINE reads it."""
    from guard_load_brake import LOAD_SWEEP  # lazy: the brake is loaded only by a run that watches
    return (f"DISK {drive}: {free:.1f} GB free of {total:.0f} GB, {DISK_WORDS}: sweep with {LOAD_SWEEP} (preview first, then add --confirm). "
            "This run was stopped, so run it again after that (decision machine-load-brake, a running job stops on a full disk)")


def stop_line(rc, lines):
    """The HANG or DISK line among `lines` of a run that ended with `rc`, without its newline, else None. Each line counts only
    with its own exit code, so a log line shaped like one is not read as a stop."""
    pattern = {HANG_EXIT: HANG_LINE, DISK_EXIT: DISK_LINE}.get(rc)
    return next((line.rstrip("\n") for line in lines if pattern.match(line)), None) if pattern else None


def is_stop_line(text):
    """True when `text` holds a HANG or DISK line, with any prefix such as ci-job's `unknown <step>: `. No flag lifts either."""
    return bool(HANG_LINE.search(text) or DISK_LINE.search(text))


def disk_tick_seconds():
    """Seconds between two reads of the drives: the row disk-watch-seconds of hooks/limits.json, or the shipped DISK_TICK when the row
    cannot be read. Read by a watch that is on, never at import: every hook imports this module."""
    try:
        import limits
        return float(limits.limit("disk-watch-seconds"))
    except Exception:
        return DISK_TICK


class DiskWatch:
    """The watch of one wrapped run over the drives of guard_load_brake.disk_floor. A run is stopped when a drive is under the floor
    and its free space fell since this watch last read it: a first read, a flat or rising drive and an unread drive stop nothing.
    Off in CI and inside a wrapper that can stop. A recovery act (hooks/guard_stream.py recovery_act) is read and never stopped.
    A fault in a read or in the recovery read stops nothing.
    The caller reads every `tick_s` seconds. A stop ends the whole tree at once (kill_tree_now).
    Cost per read: two disk_usage calls, no process and no file. A watch that is on reads hooks/limits.json once, for `tick_s`. The
    first read loads the brake's modules (about 0.2 s once)."""

    def __init__(self, argv):
        self.argv = list(argv)
        ci = "true" in (os.environ.get("CI"), os.environ.get("GITHUB_ACTIONS"))
        self.on = not ci and not os.environ.get(DISK_NEST_ENV)
        self.tick_s = disk_tick_seconds() if self.on else None
        self.free = {}  # drive -> GB free at the last read of it
        self._spared = None

    def spared(self):
        """True when this run is never stopped. Read once, and only for a run whose words could name a recovery act."""
        if self._spared is None:
            self._spared = False
            if _RECOVERY_HINT.search(" ".join(self.argv)):
                try:
                    from guard_stream import recovery_act
                    self._spared = recovery_act(self.argv)
                except Exception:
                    self._spared = True  # unknown: never stop what may be a recovery act
        return self._spared

    def child_env(self, env):
        """`env` for the child, with the nested marker when this watch can stop the child."""
        if self.on and not self.spared():
            env[DISK_NEST_ENV] = "1"
        return env

    def read(self):
        """One read of the floor. -> (guard_load_brake.DiskFloor, [(drive, free, total) under the floor and lower than at the last read])."""
        import guard_load_brake
        floor = guard_load_brake.disk_floor()
        fell = []
        for drive, free, total, under in floor.reads:
            if under and drive in self.free and free < self.free[drive]:
                fell.append((drive, free, total))
            self.free[drive] = free
        return floor, fell

    def tick(self):
        """One tick of a wait loop: the DISK line when the run is to stop now, else None."""
        if not self.on:
            return None
        try:
            fell = self.read()[1]
            return disk_line(*fell[0]) if fell and not self.spared() else None
        except Exception:  # the brake's rule: a reading that fails reads as normal
            return None


def _stdin_is_data():
    """True when this process's stdin is a pipe or a file: data a child may read, valid with no console."""
    try:
        mode = os.fstat(0).st_mode
    except (OSError, ValueError):
        return False
    return stat.S_ISFIFO(mode) or stat.S_ISREG(mode)


def _flags(kwargs):
    if sys.platform == "win32" or os.name == "nt":
        kwargs["creationflags"] = kwargs.get("creationflags", 0) | CREATE_NO_WINDOW
        if kwargs.get("stdin") is None and kwargs.get("input") is None and not _stdin_is_data():
            # The child has no console, so an inherited console stdin is an invalid handle there, and its own
            # subprocess calls fail with WinError 6. An empty stdin is valid. input= sets stdin itself.
            kwargs["stdin"] = subprocess.DEVNULL
    return kwargs


def _run_is_patched():
    """True when `subprocess.run` is not the standard library's own function. The real run's globals are the subprocess module's dict. A wrapper
    made with functools.wraps copies `__module__` but keeps the globals of the module that defined it, and a Mock or partial has none. Read when
    the call runs, not against a copy taken at import: a stand-in in place before this module loads would otherwise be taken for the real run, and
    the tree path would start the real program past it."""
    return getattr(subprocess.run, "__globals__", None) is not vars(subprocess)


def run(*args, tree=False, hang=None, **kwargs):
    """subprocess.run through the wrappers. `tree=True`, on Windows and with a timeout, ends the child's whole process tree when the timeout
    fires: subprocess.run kills the child alone, and its own children then point at a dead parent that taskkill /T can no longer walk from.
    Elsewhere, with no timeout, and while `subprocess.run` is patched, `tree` changes nothing: a faked run sees every call.

    `hang=N` (decision hang-stop): no time limit, and `timeout` is ignored. The child and its tree are stopped, raising ChildHung, after N seconds
    with no new output and no CPU in the tree, or with output lines that keep arriving for N seconds with none new (CPU does not count then);
    0 is no stop. A temp file that cannot be made raises NoTempFile before the child starts. Output is what stdout and stderr capture (capture_output or PIPE): output sent
    elsewhere is not seen, so such a child is judged by its CPU alone. A copy of hooks/ with no bin/verdict has no hang check, and runs with no limit."""
    args, kwargs = _start(args, kwargs)
    if hang is not None:
        kwargs.pop("timeout", None)
        if _run_is_patched() or not os.path.isfile(VERDICT_PATH):
            return subprocess.run(*args, **_flags(kwargs))
        return _run_hang(hang, *args, **kwargs)
    if tree and os.name == "nt" and kwargs.get("timeout") is not None and not _run_is_patched():
        return _run_tree(*args, **kwargs)
    return subprocess.run(*args, **_flags(kwargs))


TREE_REAP = 5  # seconds the call waits after a cut for the child's pipes to close: an orphan that kept a pipe must not hold the caller


def _reap(proc, exc=None):
    """Waits at most TREE_REAP seconds for proc's pipes to close after it was killed, and gives `exc` the output read so far.
    The pipes are left open when it times out: Windows reader threads hold them, and a close would wait for the orphan."""
    try:
        out, err = proc.communicate(timeout=TREE_REAP)
    except subprocess.TimeoutExpired:
        return
    if exc is not None:
        exc.stdout, exc.stderr = out, err


def _run_tree(*args, input=None, capture_output=False, check=False, timeout=None, **kwargs):
    """subprocess.run with a Popen of its own, so the tree can be ended while the child is alive. Same arguments, result and errors as subprocess.run."""
    kwargs = _flags(dict(kwargs, input=input))
    del kwargs["input"]
    if input is not None:
        if kwargs.get("stdin") is not None:
            raise ValueError("stdin and input arguments may not both be used.")
        kwargs["stdin"] = subprocess.PIPE
    if capture_output:
        if kwargs.get("stdout") is not None or kwargs.get("stderr") is not None:
            raise ValueError("stdout and stderr arguments may not be used with capture_output.")
        kwargs["stdout"] = kwargs["stderr"] = subprocess.PIPE
    proc = subprocess.Popen(*args, **kwargs)
    try:
        out, err = proc.communicate(input, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        if proc.poll() is None:
            taskkill_tree(proc.pid)  # while the child lives: its children still point at it
        proc.kill()
        _reap(proc, exc)
        raise
    except BaseException:
        proc.kill()
        _reap(proc)
        raise
    if check and proc.returncode:
        raise subprocess.CalledProcessError(proc.returncode, proc.args, output=out, stderr=err)
    return subprocess.CompletedProcess(proc.args, proc.returncode, out, err)


class ChildHung(subprocess.TimeoutExpired):
    """run(hang=N) stopped its child. `timeout` is N, `output` and `stderr` are the bytes read before the stop, and `words` is HANG_WORDS or REPEAT_WORDS."""

    words = HANG_WORDS

    def __str__(self):
        return "stopped on a hang: %s %d s" % (self.words, self.timeout)


class NoTempFile(OSError):
    """The hang stop's temp file could not be made or filled (a full disk). No child was started, so a caller may run it another way."""


def temp_file(data=b""):
    """A temp file of the hang stop that holds `data`, at its start. Unbuffered, so a failed write raises here and not at the close."""
    try:
        file = tempfile.TemporaryFile(buffering=0)
        try:
            left = memoryview(data)
            while left:
                left = left[file.write(left):]
            file.seek(0)
        except OSError:
            file.close()
            raise
    except OSError as error:
        raise NoTempFile(*error.args) from error
    return file


def _run_hang(hang, *args, input=None, capture_output=False, check=False, **kwargs):
    """run(hang=N): subprocess.run's arguments, result and errors. The child writes to temp files, not pipes, so the stop can read how far the
    output has grown, and a grandchild that keeps a stream open holds nothing up."""
    decode = {k: kwargs.get(k) for k in ("encoding", "errors")}
    text = any(decode.values()) or kwargs.get("text") or kwargs.get("universal_newlines")
    if input is not None and kwargs.get("stdin") is not None:
        raise ValueError("stdin and input arguments may not both be used.")
    if capture_output:
        if kwargs.get("stdout") is not None or kwargs.get("stderr") is not None:
            raise ValueError("stdout and stderr arguments may not be used with capture_output.")
        kwargs["stdout"] = kwargs["stderr"] = subprocess.PIPE
    data = input
    if input is not None and text:
        encoded = io.BytesIO()
        writer = io.TextIOWrapper(encoded, **decode)
        writer.write(input)
        writer.flush()
        data = encoded.getvalue()
    with temp_file() as out, temp_file() as err, temp_file(data or b"") as feed:
        taken = {name: file for name, file in (("stdout", out), ("stderr", err)) if kwargs.get(name) == subprocess.PIPE}
        kwargs.update(taken)
        if input is not None:
            kwargs["stdin"] = feed
        elif kwargs.get("stdin") == subprocess.PIPE:
            kwargs["stdin"] = subprocess.DEVNULL  # run() with a pipe and no input closes it at once
        proc, code, stopped = _watch(hang, (out, err), *args, **kwargs)

        def read(name):
            if name not in taken:
                return None
            taken[name].seek(0)
            return taken[name].read()

        got = [read("stdout"), read("stderr")]
    if stopped:
        hung = ChildHung(proc.args, hang, output=got[0], stderr=got[1])
        hung.words = stopped
        raise hung
    if text:
        got = [None if data is None else io.TextIOWrapper(io.BytesIO(data), **decode).read() for data in got]
    if check and code:
        raise subprocess.CalledProcessError(code, proc.args, output=got[0], stderr=got[1])
    return subprocess.CompletedProcess(proc.args, code, *got)


def _has_console():
    """True when this Windows process is attached to a console (a hidden one counts). False elsewhere, or when the read fails."""
    try:
        import ctypes
        return bool(ctypes.windll.kernel32.GetConsoleCP())
    except (AttributeError, OSError, ImportError):
        return False


def Popen(*args, share_console=False, **kwargs):
    """subprocess.Popen through the wrapper. `share_console=True` is for a child the caller must signal with CTRL_BREAK_EVENT: CREATE_NO_WINDOW
    gives a child its own console, and a CTRL_BREAK reaches only a group on the caller's console. On Windows, when the caller has a console, that
    child inherits it (no window opens, because the console already exists) and gets no flag from here. With no console on the caller, or off
    Windows, it starts as any other wrapper child does."""
    if share_console and (sys.platform == "win32" or os.name == "nt") and _has_console():
        return subprocess.Popen(*args, **kwargs)
    args, kwargs = _start(args, kwargs)
    return subprocess.Popen(*args, **_flags(kwargs))


def spawn_detached(argv, cwd=None, pass_fds=()):
    """Start `argv` with none of this process's streams, so it outlives the caller's end (a hook's). POSIX: a session of its
    own, and it inherits `pass_fds`. Windows: a process group of its own, out of the caller's job where the job allows.
    Returns the Popen."""
    options = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=cwd)
    if os.name != "nt":
        return Popen(argv, start_new_session=True, pass_fds=tuple(pass_fds), **options)
    group = subprocess.CREATE_NEW_PROCESS_GROUP
    try:
        return Popen(argv, creationflags=group | 0x01000000, **options)  # CREATE_BREAKAWAY_FROM_JOB
    except OSError:  # the job this process is in allows no breakaway
        return Popen(argv, creationflags=group, **options)


def call(*args, **kwargs):
    args, kwargs = _start(args, kwargs)
    return subprocess.call(*args, **_flags(kwargs))


def check_call(*args, **kwargs):
    args, kwargs = _start(args, kwargs)
    return subprocess.check_call(*args, **_flags(kwargs))


def check_output(*args, **kwargs):
    args, kwargs = _start(args, kwargs)
    had_stdin = kwargs.get("stdin") is not None
    kwargs = _flags(kwargs)
    if not had_stdin and kwargs.get("stdin") is subprocess.DEVNULL and "input" in kwargs and kwargs["input"] is None:
        del kwargs["input"]  # check_output turns input=None into "", which subprocess refuses beside _flags' stdin
    return subprocess.check_output(*args, **kwargs)


def resolve_program(name, env=None):
    """The real program to start for the bare `name`, by full path: the one home of the lookup for merge/merge.py's sh() and lint/report_guard.py's gh reads.

    On Windows CreateProcess appends only .exe and never reads PATHEXT, so a bare `gh` misses a `gh.cmd` shim that is ahead on PATH (a test's stand-in
    gh): shutil.which covers that. A program found as a .cmd or .bat starts through cmd.exe, which reads & | < > ^ % in an argument as its own syntax:
    a caller that can meet such text in an argument quotes it itself. For `bash`, Windows also lists C:\\Windows\\System32 ahead of Git's own bin on PATH, and that folder holds the WSL launcher
    stub, not Git Bash (decision windows-bash-may-be-wsl-stub), so bash comes from hooks/git_bash.py, the one home of that
    lookup. With no Git Bash, `bash` comes back as Git's usual install path, never the launcher. On POSIX this is plain shutil.which. For any other
    program `name` itself comes back when PATH holds no such program, so the start fails the way a bare name does."""
    env = env or os.environ
    if name == "gh" and os.name != "nt":  # the gh shim (bin/gh, decision gh-api-budget): found whatever PATH says, so a hook or tool reaches it
        shim = os.path.join(env.get("HOME") or os.path.expanduser("~"), ".claude", "bin", "gh")
        if os.path.isfile(shim) and os.access(shim, os.X_OK):
            return shim
    if name == "bash" and os.name == "nt":
        from git_bash import find_git_bash  # hooks/git_bash.py, beside this file
        found = find_git_bash(nt=True, environ=env)
        if found:
            return found
        # No Git Bash: Git's usual install path, which holds no file, so the start fails and names it. A bare "bash" would
        # start the System32 launcher.
        return os.path.abspath(os.path.join(env.get("ProgramFiles", r"C:\Program Files"), "Git", "bin", "bash.exe"))
    return shutil.which(name, path=env.get("PATH")) or name


def pid_running(pid):
    """Whether the process `pid` runs: True, False, or None when the read proves nothing. The one home of that answer: each caller
    decides what None means for it. Cost: one signal or one handle, no process and no file."""
    return _pid_running_windows(pid) if os.name == "nt" else _pid_running_posix(pid)


def _pid_running_windows(pid):
    """os.kill(pid, 0) is CTRL_C_EVENT here, so the process is opened and its exit code read: an ended process stays openable while a
    handle to it is open. 259 (STILL_ACTIVE) is running. An open that fails with error 87 finds no process; with error 5 (access
    denied) the process exists. Own kernel32 with use_last_error, so the error code read is this call's."""
    try:
        import ctypes
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        handle = k.OpenProcess(WIN_QUERY_LIMITED, False, pid)
        if not handle:
            return {87: False, 5: True}.get(ctypes.get_last_error())
        code = ctypes.c_ulong()
        ok = k.GetExitCodeProcess(handle, ctypes.byref(code))
        k.CloseHandle(handle)
        return code.value == 259 if ok else None
    except Exception:
        return None


def _pid_running_posix(pid):
    """A pid of 0 or less names a process group, so it is never signalled. EPERM means another user's process, which exists."""
    if pid <= 0:
        return None
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except (OSError, OverflowError):
        return None
    return True


def descendants(pid):
    """The pids below `pid`, children first, read once from the process table (Linux /proc, else `ps -A`). [] when the table cannot be read.
    Own reader: hooks/guard_kill.py imports this module, so it cannot be the home of a reader this module calls."""
    table = {}
    try:
        if sys.platform.startswith("linux"):
            for name in os.listdir("/proc"):
                try:
                    with open("/proc/%s/stat" % name, "rb") as handle:
                        data = handle.read().decode("utf-8", "replace")
                    table[int(name)] = int(data[data.rindex(")") + 2:].split()[1])
                except (OSError, ValueError, IndexError):
                    continue  # not a pid, or it ended during the read
        else:
            for line in run(["ps", "-A", "-o", "pid=,ppid="], capture_output=True, text=True, timeout=10).stdout.splitlines():
                fields = line.split()
                if len(fields) == 2 and all(f.isdigit() for f in fields):
                    table[int(fields[0])] = int(fields[1])
    except (OSError, subprocess.SubprocessError):
        return []
    found, frontier = [], [pid]
    while frontier:
        frontier = [p for parent in frontier for p, pp in table.items() if pp == parent and p not in found and p != pid]
        found += frontier
    return found


TOOL_TIMEOUT = 5  # seconds for one ps call, so a read cannot hang its caller
CPU_TIME = re.compile(r"(?:(?:(\d+)-)?(\d+):)?(\d+):(\d+(?:\.\d+)?)$")
PS_DOWN = "(ps did not answer"


def run_text(args, timeout=TOOL_TIMEOUT):
    """The stdout of one run of `args`, or "(<program> did not answer: <error>)" when it could not run."""
    try:
        return run(args, capture_output=True, text=True, errors="replace", timeout=timeout).stdout
    except Exception as exc:
        return "(%s did not answer: %s)\n" % (os.path.basename(args[0]), type(exc).__name__)


def cpu_seconds(text):
    """Seconds in a ps `time` field, [[dd-]hh:]mm:ss[.cc]; 0 when it does not read."""
    m = CPU_TIME.match(text)
    if not m:
        return 0.0
    days, hours, mins, secs = m.groups()
    return int(days or 0) * 86400 + int(hours or 0) * 3600 + int(mins) * 60 + float(secs)


WIN_UNREADABLE = "?"  # the stat of a Windows row whose CPU could not be read (access denied); the row's time is 0
WIN_PROCESS_SNAPSHOT = 0x2  # TH32CS_SNAPPROCESS
WIN_QUERY_LIMITED = 0x1000  # PROCESS_QUERY_LIMITED_INFORMATION: enough for GetProcessTimes, and granted for a process of the same user
WIN_JOB_ACCOUNTING = 1  # JobObjectBasicAccountingInformation
_WIN = {}  # the one typed kernel32 (and its structures), made on first use


# kernel32 is typed again in hooks/compile_queue.py `_WinTimes`, on purpose: that class joins the calling process to a job and follows each descendant's own
# handle (IsProcessInJob, exit codes): about 100 lines of other shape, so the move is a lane of its own, not a few lines here.
def _win_api():
    """(kernel32, Entry, Accounting) for the Windows reads below, with every handle call typed so a handle is not cut to an int. Own copy of
    kernel32: the argtypes set here must not change the shared windll's."""
    if not _WIN:
        import ctypes
        from ctypes import wintypes

        class Entry(ctypes.Structure):  # PROCESSENTRY32W
            _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                        ("th32DefaultHeapID", ctypes.c_void_p), ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                        ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD),
                        ("szExeFile", wintypes.WCHAR * 260)]

        class Accounting(ctypes.Structure):  # JOBOBJECT_BASIC_ACCOUNTING_INFORMATION
            _fields_ = [("TotalUserTime", ctypes.c_longlong), ("TotalKernelTime", ctypes.c_longlong),
                        ("ThisPeriodTotalUserTime", ctypes.c_longlong), ("ThisPeriodTotalKernelTime", ctypes.c_longlong),
                        ("TotalPageFaultCount", wintypes.DWORD), ("TotalProcesses", wintypes.DWORD),
                        ("ActiveProcesses", wintypes.DWORD), ("TotalTerminatedProcesses", wintypes.DWORD)]

        k = ctypes.WinDLL("kernel32", use_last_error=True)
        h = ctypes.c_void_p
        k.CreateToolhelp32Snapshot.restype, k.CreateToolhelp32Snapshot.argtypes = h, [wintypes.DWORD, wintypes.DWORD]
        for name in ("Process32FirstW", "Process32NextW"):
            fn = getattr(k, name)
            fn.restype, fn.argtypes = wintypes.BOOL, [h, ctypes.POINTER(Entry)]
        k.OpenProcess.restype, k.OpenProcess.argtypes = h, [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        k.GetProcessTimes.restype = wintypes.BOOL
        k.GetProcessTimes.argtypes = [h] + [ctypes.POINTER(wintypes.FILETIME)] * 4
        k.CloseHandle.restype, k.CloseHandle.argtypes = wintypes.BOOL, [h]
        k.CreateJobObjectW.restype, k.CreateJobObjectW.argtypes = h, [h, wintypes.LPCWSTR]
        k.AssignProcessToJobObject.restype, k.AssignProcessToJobObject.argtypes = wintypes.BOOL, [h, h]
        k.TerminateJobObject.restype, k.TerminateJobObject.argtypes = wintypes.BOOL, [h, wintypes.UINT]
        k.WaitForSingleObject.restype, k.WaitForSingleObject.argtypes = wintypes.DWORD, [h, wintypes.DWORD]
        k.WaitForMultipleObjects.restype = wintypes.DWORD
        k.WaitForMultipleObjects.argtypes = [wintypes.DWORD, ctypes.POINTER(h), wintypes.BOOL, wintypes.DWORD]
        k.PeekNamedPipe.restype = wintypes.BOOL
        k.PeekNamedPipe.argtypes = [h, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
        k.QueryInformationJobObject.restype = wintypes.BOOL
        k.QueryInformationJobObject.argtypes = [h, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p]
        _WIN.update(k=k, Entry=Entry, Accounting=Accounting)
    return _WIN["k"], _WIN["Entry"], _WIN["Accounting"]


def win_process_table():
    """(rows, kids, note) as proc_table gives them, read on Windows with ctypes: a Toolhelp32 snapshot for each pid's parent, and
    GetProcessTimes for its CPU (user + kernel), written as [hh:]mm:ss.fff so cpu_seconds reads it. Windows has no zombie, so stat is "S";
    a pid whose CPU cannot be read keeps its row with stat WIN_UNREADABLE and time 0. A process created before its parent is not its child
    (the parent's pid was reused), so it is left out of kids. The live processes only: the CPU of one that has ended is in job_cpu.
    note is "(Toolhelp did not answer: ...)" when the snapshot cannot be taken.
    Cost: one snapshot and one handle open and close for each process on the machine, no process started."""
    import ctypes
    from ctypes import wintypes
    try:
        k, Entry, _ = _win_api()
        snap = k.CreateToolhelp32Snapshot(WIN_PROCESS_SNAPSHOT, 0)
        if snap is None or snap == ctypes.c_void_p(-1).value:
            raise ctypes.WinError(ctypes.get_last_error())
    except (OSError, AttributeError) as exc:
        return {}, {}, "(Toolhelp did not answer: %s)" % type(exc).__name__

    def read(pid):
        """(the pid's CPU as a ps-style time text, its creation time), each None when it cannot be read."""
        handle = k.OpenProcess(WIN_QUERY_LIMITED, False, pid)
        if not handle:
            return None, None
        try:
            made, gone, kernel, user = (wintypes.FILETIME() for _ in range(4))
            if not k.GetProcessTimes(handle, made, gone, kernel, user):
                return None, None
            ticks = sum((t.dwHighDateTime << 32) | t.dwLowDateTime for t in (kernel, user))  # 100 ns each
            born = (made.dwHighDateTime << 32) | made.dwLowDateTime
        finally:
            k.CloseHandle(handle)
        secs = ticks / 1e7
        return "%d:%02d:%06.3f" % (secs // 3600, secs % 3600 // 60, secs % 60), born

    pairs = []
    try:
        entry = Entry()
        entry.dwSize = ctypes.sizeof(Entry)
        ok = k.Process32FirstW(snap, ctypes.byref(entry))
        while ok:
            pairs.append((entry.th32ProcessID, entry.th32ParentProcessID))
            ok = k.Process32NextW(snap, ctypes.byref(entry))
    finally:
        k.CloseHandle(snap)
    rows, kids, born = {}, {}, {}
    for pid, ppid in pairs:
        text, born[pid] = read(pid)
        rows[str(pid)] = [str(pid), str(ppid), "S" if text else WIN_UNREADABLE, text or "0:00:00"]
    for pid, ppid in pairs:
        if born.get(ppid) is None or born[pid] is None or born[ppid] <= born[pid]:  # an unread time cannot rule a child out
            kids.setdefault(str(ppid), []).append(str(pid))
    return rows, kids, ""


def warm_job_api():
    """Windows: does the one-time ctypes import and typing that put_in_job and job_cpu need (12 ms cold), so the caller runs it before it starts the child.
    Nothing is raised: a failure leaves put_in_job to fail the same way, and job_cpu to read None. No-op elsewhere."""
    if os.name == "nt":
        try:
            _win_api()
        except (OSError, AttributeError, ImportError):
            pass


def _new_job_holding(k, handle):
    """The one home of making a Job Object: a new job, with no limit, that holds the process `handle`. -> the job handle, or None when the job
    could not be made or the process not assigned (a job that cannot nest). Cost: two kernel calls."""
    job = k.CreateJobObjectW(None, None)
    if not job:
        return None
    if not k.AssignProcessToJobObject(job, handle):
        k.CloseHandle(job)
        return None
    return job


def put_in_job(proc):
    """Windows: puts the Popen `proc` in a new Job Object, so job_cpu can read the CPU of its whole tree, the processes that have ended
    and those whose parent ended included. It sets no limit (no kill-on-close): the job ends nothing, and a process that outlives the
    caller runs on. Call it right after Popen: a process proc started before this call is not in the job. Stores the job on proc.
    -> True when proc is in the job; False when the job could not be made or proc not assigned (a job that cannot nest, or no Windows),
    so job_cpu reads None. Cost: two kernel calls, no process."""
    proc.job = None
    if os.name != "nt":
        return False
    try:
        job = _new_job_holding(_win_api()[0], int(proc._handle))
        proc.job = job
        return job is not None
    except (OSError, AttributeError, ValueError, TypeError):
        return False


WIN_SHELL_ACCESS = 0x0100 | 0x0001 | 0x00100000 | WIN_QUERY_LIMITED  # PROCESS_SET_QUOTA | PROCESS_TERMINATE | SYNCHRONIZE, and the time read: join a job, end it, wait on it
WIN_WAIT_ONLY = 0x00100000 | WIN_QUERY_LIMITED  # SYNCHRONIZE and the time read: enough to wait on the launcher
WIN_LAUNCHERS = ("bash.exe", "sh.exe")  # Git for Windows' bin\ launchers: each starts the real shell as its child, and ending one leaves that shell running
WIN_INFINITE = 0xFFFFFFFF
SHELL_JOB_READY = "ready"  # the first word of the keeper's one line on its stdout: the shell is in the job
SHELL_JOB_RELEASE = b"release"  # what the shell writes to the keeper's stdin when the original ended on its own


def _release_waiting(stdin_fd=0):
    """True when the keeper's stdin pipe holds the release word. A peek: it consumes nothing and needs no reader thread. Written before
    the shell ended, the bytes stay in the pipe, so the keeper reads them after the shell's death."""
    import ctypes
    import msvcrt
    k = _win_api()[0]
    buf = ctypes.create_string_buffer(len(SHELL_JOB_RELEASE))
    got = ctypes.c_uint32(0)
    if not k.PeekNamedPipe(msvcrt.get_osfhandle(stdin_fd), buf, len(buf), ctypes.byref(got), None, None):
        return False
    return buf.raw[:got.value] == SHELL_JOB_RELEASE


def _creation_time(k, handle):
    """The process's creation time (a FILETIME as one int), or None when it cannot be read."""
    from ctypes import wintypes
    made, gone, kernel, user = (wintypes.FILETIME() for _ in range(4))
    if not k.GetProcessTimes(handle, made, gone, kernel, user):
        return None
    return (made.dwHighDateTime << 32) | made.dwLowDateTime


def _launcher_of(k, shell, winpid):
    """A handle (wait and time read) on the Git launcher that started the shell `winpid`, or None. The launcher is the shell's parent
    when its image is one of WIN_LAUNCHERS and it is older than the shell (a younger one holds a reused pid). The harness ends the shell
    by ending that launcher, and the launcher's end leaves the shell running, so the keeper waits on both."""
    import ctypes
    Entry = _win_api()[1]
    snap = k.CreateToolhelp32Snapshot(WIN_PROCESS_SNAPSHOT, 0)
    if snap is None or snap == ctypes.c_void_p(-1).value:
        return None
    try:
        entry = Entry()
        entry.dwSize = ctypes.sizeof(Entry)
        found, names = None, {}
        ok = k.Process32FirstW(snap, ctypes.byref(entry))
        while ok:
            names[entry.th32ProcessID] = entry.szExeFile.lower()
            if entry.th32ProcessID == winpid:
                found = entry.th32ParentProcessID
            ok = k.Process32NextW(snap, ctypes.byref(entry))
    finally:
        k.CloseHandle(snap)
    if found is None or names.get(found) not in WIN_LAUNCHERS:
        return None
    parent = k.OpenProcess(WIN_WAIT_ONLY, False, found)
    if not parent:
        return None
    born, shell_born = _creation_time(k, parent), _creation_time(k, shell)
    if born is None or shell_born is None or born > shell_born:
        k.CloseHandle(parent)
        return None
    return parent


def keep_shell_job(winpid, stdin_fd=0, out=None):
    """Windows: the shell-job keeper (decision windows-shell-job-keeper). Puts the shell `winpid` in a new job with no limit, prints one line that starts
    with SHELL_JOB_READY, then waits until the shell ends, or the Git launcher that started it ends (_launcher_of). If the shell wrote
    SHELL_JOB_RELEASE to stdin first (the original ended on its own), it exits and kills nothing: a daemon the original started runs on.
    Otherwise the shell was ended from outside, and it ends the job, so each child and grandchild of the shell ends with it. The shell
    starts the keeper before it joins the job, so the keeper is not in it; a keeper that dies early kills nothing. -> 0 once the shell
    ended; 1 with an `error` line when the job could not be made, and the shell then runs the original unchanged. Cost: one process for
    the life of the shell, a process snapshot at its start, a few kernel calls, no file, no thread."""
    out = out or sys.stdout
    launcher = None
    try:
        import ctypes
        k = _win_api()[0]
        shell = k.OpenProcess(WIN_SHELL_ACCESS, False, int(winpid))
        job = _new_job_holding(k, shell) if shell else None
        if job:
            try:
                launcher = _launcher_of(k, shell, int(winpid))
            except (OSError, AttributeError, ValueError, TypeError):
                launcher = None  # the keeper then watches the shell alone
    except (OSError, AttributeError, ValueError, TypeError, ImportError) as exc:
        job, shell = None, None
        reason = type(exc).__name__
    else:
        reason = "no process" if not shell else "no job"
    if not job:
        print("error " + reason, file=out, flush=True)
        return 1
    print(SHELL_JOB_READY, file=out, flush=True)
    if launcher:
        handles = (ctypes.c_void_p * 2)(shell, launcher)
        k.WaitForMultipleObjects(2, handles, False, WIN_INFINITE)
    else:
        k.WaitForSingleObject(shell, WIN_INFINITE)
    if not _release_waiting(stdin_fd):
        k.TerminateJobObject(job, 1)
    return 0


def job_cpu(proc):
    """Windows: CPU seconds (user + kernel) that every process the job of `proc` ever held has used, the ended ones included. None when
    there is no job (put_in_job gave False, or never ran) or the read fails: an unknown, never a count of zero. Cost: one kernel call."""
    job = getattr(proc, "job", None)
    if not job or os.name != "nt":
        return None
    try:
        import ctypes
        k, _, Accounting = _win_api()
        info = Accounting()
        if not k.QueryInformationJobObject(job, WIN_JOB_ACCOUNTING, ctypes.byref(info), ctypes.sizeof(info), None):
            return None
        return (info.TotalUserTime + info.TotalKernelTime) / 1e7
    except (OSError, AttributeError, ValueError, TypeError):
        return None


def proc_table(timeout=TOOL_TIMEOUT, runner=None):
    """(rows, kids, note) from one ps call: rows is {pid: [pid, ppid, stat, time]}, kids {ppid: [pid]}.
    note is the text of a ps that gave no answer, else ''. `runner(args, timeout)` stands in for run_text (a caller's own seam).
    On Windows, with no runner, it comes from win_process_table: there is no ps there. With no runner, a PATH with no ps takes /bin/ps."""
    if runner is None and os.name == "nt":
        return win_process_table()
    args = ["ps", "-axo", "pid=,ppid=,stat=,time="]
    if runner is None and not shutil.which("ps"):
        args[0] = "/bin/ps"  # an unanswered ps switches every hang stop off
    out = (runner or run_text)(args, timeout)
    if out.startswith(PS_DOWN):
        return {}, {}, out.strip()
    rows, kids = {}, {}
    for line in out.splitlines():
        p = line.split()
        if len(p) >= 4:
            rows[p[0]] = p
            kids.setdefault(p[1], []).append(p[0])
    return rows, kids, ""


def reaped_seconds(pid):
    """CPU seconds of the children that process pid has already waited for (cutime + cstime in /proc/PID/stat). It catches a
    chain of short children that ps never shows alive at a sample. 0 where /proc is absent or the read fails."""
    try:
        with open("/proc/%s/stat" % pid) as f:
            text = f.read()
        fields = text[text.rindex(")") + 2:].split()
        return (int(fields[13]) + int(fields[14])) / os.sysconf("SC_CLK_TCK")
    except (OSError, ValueError, IndexError, AttributeError):
        return 0.0


def reaped_readable():
    """True where a tree's CPU counts the short children that have ended: where reaped_seconds can read (the /proc stat file exists), and
    on Windows, where the sample reads the tree's CPU from its Job Object (job_cpu), which keeps the time of an ended process."""
    return os.name == "nt" or os.path.exists("/proc/self/stat")


def tree_cpu(table, pid, own=False, reaped=None):
    """{pid: CPU seconds} for every process under pid in a proc_table, each with the time of the children it has reaped
    (reaped_seconds; `reaped(pid)` stands in for it, a caller's own seam). pid's own time is left out unless `own`, its reaped
    children's time is in: a builtin loop in the stall watch's job shell, with no child, is no sign of work, a child that ended is.
    Verdict passes own=True: its child's own time is the work. Cost: one /proc read for each process under pid and one for pid, no process."""
    rows, kids, _ = table
    reaped = reaped or reaped_seconds
    root = str(pid)
    cpu, stack = {root: reaped(pid) + (cpu_seconds(rows[root][3]) if own and root in rows else 0.0)}, list(kids.get(root, []))
    while stack:
        cur = stack.pop()
        if cur not in cpu:
            cpu[cur] = cpu_seconds(rows[cur][3]) + reaped(cur)
            stack.extend(kids.get(cur, []))
    return cpu


def cpu_advanced(seen, cpu):
    """True when a process in cpu has more CPU seconds than in seen (a new one counts from 0)."""
    return any(secs > seen.get(p, 0.0) for p, secs in cpu.items())


def kill_tree(proc, sig, known=()):
    """Send `sig` to `proc` and to every process below it, and to each pid in `known`. -> the pids it reached, to pass as `known` to a later
    call, because a child that has exited leaves its own children with no parent to find them by. The caller leaves the child in the caller's
    own process group, so a KILL to that group reaches it with no handler; this reaches the tree when only the caller is signalled.
    Windows has no process group to signal: while proc has not ended, taskkill_tree ends proc and its children (a root that ended leaves its
    pid free for another process, so none is sent), then proc gets terminate (or kill for SIGKILL). It returns [], as it reaches no pid it can
    pass on: a child that has exited leaves its own children unreached, and only a Job Object could (debt win-orphans-dead-parent)."""
    if not hasattr(os, "killpg"):
        if os.name == "nt" and proc.poll() is None:
            taskkill_tree(proc.pid)
        proc.kill() if sig == getattr(signal, "SIGKILL", None) else proc.terminate()
        return []
    pids = ([proc.pid] if proc.returncode is None else []) + descendants(proc.pid)
    pids += [p for p in known if p not in pids]
    for pid in pids:
        try:
            os.kill(pid, sig)
        except OSError:
            pass
    return pids


def kill_tree_now(proc):
    """End `proc` and every process below it at once: no TERM and no grace, so none runs a handler or cleans up. For the disk stop
    (decision machine-load-brake, a running job stops on a full disk); the hang stop and a forwarded signal keep TERM, then KILL.
    POSIX: each process is stopped with SIGSTOP, which none can catch, the root first, and the process table is read again until it
    names no new one, so none starts or restarts another. Only then is each killed, children first: no parent is gone while a child
    of it is still to be found. A process whose parent had already ended is out of reach, as for kill_tree.
    Windows: kill_tree's forced tree kill (taskkill /F /T), which has no grace (debt win-orphans-dead-parent).
    Cost on POSIX: two reads of the process table (one `ps` each off Linux), or one more for each round that finds a new process."""
    if not hasattr(os, "killpg"):
        kill_tree(proc, getattr(signal, "SIGKILL", signal.SIGTERM))
        return
    held = []
    try:
        found = [proc.pid] if proc.returncode is None else []  # a reaped root's pid may be another process's now
        while found:
            for pid in found:
                held.append(pid)
                with contextlib.suppress(OSError):
                    os.kill(pid, signal.SIGSTOP)
            found = [pid for pid in descendants(proc.pid) if pid not in held]
    finally:  # a process this stopped is never left stopped
        for pid in reversed(held):
            with contextlib.suppress(OSError):
                os.kill(pid, signal.SIGKILL)


def taskkill_tree(pid, timeout=5):
    """Ends `pid` and its children with `taskkill /F /T /PID`, best effort, through run() so the console stays hidden. The one home of the
    Windows tree kill: Popen.kill ends only the child, and a grandchild (ssh, a nested install) would keep running. Nothing is raised:
    a missing taskkill, or one past `timeout` seconds, leaves the caller to end the leader itself. Windows only; elsewhere there is no taskkill."""
    try:
        run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        pass


def end_on_signals():
    """TERM and HUP end the run as SystemExit, the path INT takes as a KeyboardInterrupt, so the caller's `finally` runs and its folders go.
    A second signal while it cleans up is ignored. Where handlers cannot be set (another thread), nothing changes."""
    def stop(sig, frame):
        for n in nums:
            signal.signal(n, signal.SIG_IGN)
        raise SystemExit(128 + sig)
    nums = [getattr(signal, n) for n in ("SIGTERM", "SIGHUP") if hasattr(signal, n)]  # Windows has no SIGHUP
    try:
        for n in nums:
            signal.signal(n, stop)
    except ValueError:
        pass


@contextlib.contextmanager
def forward_signals(proc, names=("SIGTERM", "SIGHUP"), grace=5, received=None, tree=True):
    """While the block runs, each signal in `names` that reaches this process goes to `proc` and the processes below it (kill_tree).
    A caller killed alone would leave them running. The block keeps waiting on `proc`, so its own clean-up runs once it ends; a process
    still alive `grace` seconds after the signal is killed; with `grace=None` none is, for a child that bounds its own clean-up. Handlers are restored on exit.
    With `tree=False` a signal goes to `proc` alone, so the children it starts to clean up are not signalled; the KILL of a `proc` that is alive after `grace` still ends the tree.
    `received` is a list: each signal that arrived is appended to it, so a caller can take it itself once the handlers are back.
    A non-main thread and Windows keep the default handling."""
    nums = [getattr(signal, n) for n in names if hasattr(signal, n)]
    timers = []
    def forward(sig, frame):
        if received is not None:
            received.append(sig)
        if proc.returncode is not None:
            return  # reaped: its pid may be reused
        if tree:
            reached = kill_tree(proc, sig)
        else:
            reached = []
            proc.send_signal(sig)
        if grace is None:
            return
        timer = threading.Timer(grace, kill_tree, (proc, getattr(signal, "SIGKILL", signal.SIGTERM), reached))
        timer.daemon = True
        timer.start()
        timers.append(timer)
    try:
        before = {n: signal.signal(n, forward) for n in nums} if hasattr(os, "killpg") else {}
    except ValueError:
        before = {}
    try:
        yield
    finally:
        for n, handler in before.items():
            signal.signal(n, handler)
        for timer in timers:
            timer.cancel()


def hang_seconds_default():
    """N for a caller that watches its own child: $VERDICT_HANG_SECONDS when it is set (0 turns the stop off, a value that is no
    whole number turns it off and says so), else HANG_SECONDS_DEFAULT."""
    if "VERDICT_HANG_SECONDS" in os.environ and os.path.isfile(VERDICT_PATH):
        return load_verdict().hang_seconds()
    return HANG_SECONDS_DEFAULT


def run_until_hang(args, hang=None, cwd=None, env=None, stdin=None, stderr=None):
    """Run `args` with no time limit, stopped only on a hang: no new stdout and no CPU in its tree for `hang` seconds, or stdout lines that keep
    arriving for `hang` seconds with none new (bin/verdict hang_wait, the one home of the check). `hang` None reads hang_seconds_default; 0 is no stop. stdout is read back from a temp file; `stderr` is a file, None
    (ours) or subprocess.STDOUT (into the same file, in order). -> (exit code, stdout text, HANG_WORDS or REPEAT_WORDS when the stop ended the run, else False). A hang ends the tree
    with exit HANG_EXIT. A SIGTERM or SIGHUP sent to the caller ends the child's tree first and then reaches the caller."""
    hang = hang_seconds_default() if hang is None else hang
    with temp_file() as out:
        _, code, stopped = _watch(hang, out, args, cwd=cwd, env=env, stdin=stdin, stdout=out, stderr=stderr)
        out.seek(0)
        return code, out.read().decode("utf-8", errors="replace"), stopped


def run_logged(args, log, hang=None, cwd=None, env=None, pass_fds=()):
    """run_until_hang, with stdout and stderr written live into `log` (a file that `open` made, so it has a name) for a reader that follows
    it. -> (exit code, the stop's words when it ended the run, else False). `pass_fds` are descriptors the child inherits (POSIX only)."""
    extra = {"pass_fds": tuple(pass_fds)} if pass_fds and os.name != "nt" else {}
    hang = hang_seconds_default() if hang is None else hang
    _, code, stopped = _watch(hang, log, args, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, **extra)
    return code, stopped


def _watch(hang, output, *args, **kwargs):
    """Popen(*args, **kwargs) under the hang stop at N = `hang`, the child's output being the growth of `output` (an open file, or a tuple of them).
    -> (proc, exit code, the stop's HANG words when it ended the run, else False)."""
    watcher = load_verdict()
    warm_job_api()
    proc = Popen(*args, **kwargs)
    put_in_job(proc)
    received = []
    try:
        with forward_signals(proc, received=received):
            code, stopped = watcher.hang_wait(proc, output, hang)
    except BaseException:  # Ctrl-C to the caller alone leaves the child's tree running
        kill_tree(proc, getattr(signal, "SIGKILL", signal.SIGTERM))
        proc.kill()
        raise
    if received:
        signal.raise_signal(received[0])
    words = stopped is not None and (stopped[2] if len(stopped) > 2 else HANG_WORDS)  # a repeat stop's sample carries its words third
    return proc, code, words


if __name__ == "__main__":
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    if len(sys.argv) == 3 and sys.argv[1] == "--shell-job" and os.name == "nt":
        sys.exit(keep_shell_job(sys.argv[2]))
    sys.exit(2)
