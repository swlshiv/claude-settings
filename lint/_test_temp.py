"""The test temp-file standard for lint/ suites (decision test-temp-standard).

One temp root for this repo, one run folder per test run named `<pid>-<UUID>`, and a sweep of
sibling run folders: one whose pid is dead goes after an hour, and one whose pid is alive goes
after a day. The sweep keeps a folder that a live process holds, whatever its age: bin/red-run's
copy is a run folder, and its test command runs inside it. hooks/test_guard.py keeps the same root
and name, so each sweep also cleans the other's crashed runs.

run_folder also removes its folder when the process that made it exits. SIGKILL, os._exit and an
unhandled SIGTERM run no exit step, so those folders stay the sweep's job, after the hour above.

Importing this module drops MAILBOX_REPO from the process environment, so no suite, and no hook a suite starts, reaches the caller's mail repo.
It also sets SESSION_STATE_WAIT, so a hook a suite starts waits for its state writer (hooks/session_state.py): a suite that sets its own
MAILBOX_REPO then has no live writer in a temp folder it removes.
"""
import atexit
import contextlib
import os
import re
import shutil
import stat
import sys
import tempfile
import time
import uuid
import importlib.util

os.environ.pop("MAILBOX_REPO", None)  # settings.json sets it in each session, and the sweep and the state hooks delete and push refs there
os.environ["SESSION_STATE_WAIT"] = "1"  # WAIT_VAR in hooks/session_state.py; a literal, since this helper imports no hooks module

TEMP_ROOT = os.path.join(tempfile.gettempdir(), "claude-settings-test-temp")
RUN_FOLDER_RE = re.compile(r"[0-9]+-[0-9a-f]{32}")
MAX_AGE = 24 * 60 * 60  # a live run's folder
DEAD_MAX_AGE = 60 * 60  # a folder whose run is dead


def pid_alive(pid):
    """False only when no process has this pid. A pid we cannot tell reads alive, so its folder keeps the day limit."""
    if sys.platform == "win32":
        import ctypes
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        h = k.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION; os.kill(pid, 0) is CTRL_C_EVENT there
        if not h:
            return ctypes.get_last_error() == 5  # access denied: it exists
        code = ctypes.c_ulong()
        ok = k.GetExitCodeProcess(h, ctypes.byref(code))
        k.CloseHandle(h)
        return not ok or code.value == 259  # STILL_ACTIVE
    try:
        # system-home: a test helper that imports no hooks module; a pid it cannot tell reads alive, so its folder keeps the day limit
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except (PermissionError, OverflowError, ValueError, OSError):
        return True
    return True


# realpath, not abspath: the installer lands this file as a link under ~/.claude/lint, where merge/ is not landed or a stale copy sits.
# realpath follows the link into the pinned checkout, which holds the current merge tool.
MERGE_TOOL = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "merge", "merge.py")
_MERGE = []  # [the merge tool's module, or None when it did not load]: loaded once, at the first folder the sweep would remove


_CALL_ERROR_REPORTED = []  # empty until this process has printed its one line about a merge tool call error


def held(path):
    """True when a live process holds `path` (merge.py held_by_live_process, the one reader of that hold), and when that cannot be read:
    the merge tool did not load (an import error, or a SystemExit), or its call raised an error. Unknown keeps the folder, never raises:
    a removed copy kills a running red-run, and a raise would fail the import of each test module that calls run_folder() at import.
    An OSError (the process state cannot be read) is normal and silent. Any other error from the call (a TypeError from a stale signature,
    a bug in the tool) also keeps the folder, and prints one line to stderr per process, so a stale tool shows in every run's output.
    A stderr that cannot be written (closed, broken pipe) loses that line and changes nothing else.
    One exception: on Windows an unreadable pid whose chain stays unsettled holds nothing here (windows_settled_only), or no stale folder would ever go."""
    if not _MERGE:
        try:
            spec = importlib.util.spec_from_file_location("merge_tool", MERGE_TOOL)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            _MERGE.append(module)
        except (Exception, SystemExit):  # a tool that exits at import is unloadable too
            _MERGE.append(None)
    if _MERGE[0] is None:
        return True
    try:
        return bool(_MERGE[0].held_by_live_process(path, windows_settled_only=True))
    except OSError:
        return True
    except Exception as exc:
        if not _CALL_ERROR_REPORTED:
            _CALL_ERROR_REPORTED.append(True)
            try:
                print("_test_temp: merge tool held_by_live_process raised %s: %s; the run folder was kept" % (type(exc).__name__, exc),
                      file=sys.stderr)
            except (OSError, ValueError):  # a closed or broken stderr must not turn the keep-the-folder answer into a raise
                pass
        return True


def _is_link(info):
    """True for a symlink or a Windows junction, given an lstat result: a chmod or a walk through either reaches a target outside the run folder."""
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_reparse_tag", 0))


def _clear_read_only_and_retry(func, path, *_):
    """rmtree's error step. On Windows a read-only file (git objects) fails its delete with WinError 5, so clear the bit and retry that one
    entry. Elsewhere only a folder's own mode blocks a delete and a chmod could reach a hard link's other name, so nothing is retried. A link is
    left alone. A failed retry is swallowed, so rmtree goes on to the next entry."""
    if sys.platform != "win32":
        return
    try:
        info = os.lstat(path)
        if not _is_link(info):
            os.chmod(path, stat.S_IMODE(info.st_mode) | stat.S_IWRITE)
            func(path)
    except OSError:
        pass


def rmtree_quiet(path):
    """Remove `path` and never raise; what it cannot remove stays for the next sweep. The one home for the sweep and the exit step."""
    try:
        if sys.version_info >= (3, 12):
            shutil.rmtree(path, onexc=_clear_read_only_and_retry)
        else:
            shutil.rmtree(path, onerror=_clear_read_only_and_retry)
    except OSError:
        pass


def sweep(temp_root, own, now=None):
    """Remove each sibling run folder under `temp_root` whose mtime is over an hour old and whose pid is dead, or over a day old, unless a live
    process holds it (`held`). `own` stays."""
    now = time.time() if now is None else now
    try:
        names = os.listdir(temp_root)
    except OSError:
        return
    for name in names:
        path = os.path.join(temp_root, name)
        if path == own or not RUN_FOLDER_RE.fullmatch(name) or not os.path.isdir(path):
            continue
        try:
            age = now - os.path.getmtime(path)
        except OSError:
            continue
        if (age > MAX_AGE or (age > DEAD_MAX_AGE and not pid_alive(int(name.split("-", 1)[0])))) and not held(path):
            rmtree_quiet(path)


def open_up(path):
    """Give the owner full access to `path`, and say whether that worked. A link (see `_is_link`) is left alone and reads False."""
    try:
        info = os.lstat(path)
        if _is_link(info):
            return False
        os.chmod(path, stat.S_IMODE(info.st_mode) | stat.S_IRWXU)
    except OSError:
        return False
    return True


def remove_at_exit(folder, pid):
    """Remove `folder` if this is the process `pid` that made it: a forked child inherits the exit step while its parent still uses the folder.
    It never raises, and what it cannot remove is left to the sweep. testing/tracked_tree.py rm_tree does not serve here: it fails on a
    read-only subfolder on POSIX, and its chmod follows a symlink."""
    if os.getpid() != pid:
        return
    try:
        rmtree_quiet(folder)
        if not os.path.lexists(folder) or not open_up(folder):
            return
        for root, dirs, files in os.walk(folder):  # top down, so each folder is opened before the walk reads it
            dirs[:] = [name for name in dirs if open_up(os.path.join(root, name))]
            if sys.platform == "win32":  # only there does a read-only file block its delete; elsewhere a chmod could reach a hard link's other name
                for name in files:
                    open_up(os.path.join(root, name))
        rmtree_quiet(folder)
    except Exception:  # an exit step that raises prints a traceback over the run's own result
        pass


def run_folder(temp_root=TEMP_ROOT):
    """Make this run's folder, sweep old siblings, and return the folder. The folder goes when this process exits, so another process may
    use it only while this one lives."""
    os.makedirs(temp_root, exist_ok=True)
    own = os.path.join(temp_root, "%d-%s" % (os.getpid(), uuid.uuid4().hex))
    os.makedirs(own)
    atexit.register(remove_at_exit, os.path.abspath(own), os.getpid())  # absolute: the process may change folder before it exits
    sweep(temp_root, own)
    return own


CONFIG_VAR = "CLAUDE_CONFIG_DIR"


@contextlib.contextmanager
def isolated_config(run):
    """Point CLAUDE_CONFIG_DIR at a fresh folder under the run folder `run`, so a case never reads the real ~/.claude. It yields the folder.
    On exit, also when the block raises, the variable goes back to its old value, or is removed if it was unset. It sets neither HOME nor
    USERPROFILE: the folder is removed with the run folder, not here."""
    folder = tempfile.mkdtemp(prefix="config-", dir=run)
    prior = os.environ.get(CONFIG_VAR)
    os.environ[CONFIG_VAR] = folder
    try:
        yield folder
    finally:
        if prior is None:
            os.environ.pop(CONFIG_VAR, None)
        else:
            os.environ[CONFIG_VAR] = prior
