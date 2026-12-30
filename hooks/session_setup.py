#!/usr/bin/env python3
"""session-setup: set up the untracked state of a checkout from the steps its repo names in .session-setup.json.

  session-setup start  [--tree PATH]            run the foreground steps, start the rest in one detached runner; exits 0
  session-setup run    [--tree PATH] [--wait]   run every step to its end; --wait first waits for a run that works
  session-setup report [--tree PATH]            sum the clone's create log per kind: calls, and files for fresh and reused
  session-setup create [--tree PATH] [--base head]
                                                answer a WorktreeCreate hook: make the worktree and print its path;
                                                --base head cuts a new branch from HEAD of the payload's checkout

Why it is shaped so: decision `worktree-setup-is-per-repo`. `start` and `create` read one JSON payload on stdin when stdin
is not a terminal; its `cwd` wins over --tree. The process's own folder never names the tree.

State, in the tree's git dir under session-setup/: `lock`, `<slug>.started` and `<slug>.log` for each step, and
`<slug>.clone` while a folder is copied. A runner holds the lock, and on POSIX each step's child inherits it, so no second install starts while the first one's child lives.
On Windows a child cannot keep its parent's byte lock: a runner that is killed frees it while its child may still run.

In a `main` checkout no step runs and nothing is written.
"""
import contextlib
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

import _nowindow
import file_lock
import git_reads
import utf8_streams
from shared_names import WORKTREE_BRANCH_PREFIX

PREFIX = "session-setup: "
STEPS_FILE = ".session-setup.json"
STATE_DIR = "session-setup"
ADD_LOCK = "session-setup-add.lock"
INCLUDE_FILE = ".worktreeinclude"
NESTED = "SESSION_SETUP_NESTED"
KINDS = ("worktree", "cloud-clone")
FIELDS = {"name": str, "kinds": list, "run": list, "done": str, "input": str, "clone": str, "background": bool}
NAME_CHARS = re.compile(r"[A-Za-z0-9._/-]+")
# What git sets for a hook it runs. Each overrides `git -C <tree>`, so main could be read as a worktree, or a step could
# write another checkout's index.
GIT_LOCATION_VARS = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY",
                     "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_PREFIX", "GIT_NAMESPACE", "GIT_IMPLICIT_WORK_TREE",
                     "GIT_GRAFT_FILE", "GIT_SHALLOW_FILE", "GIT_REPLACE_REF_BASE", "GIT_NO_REPLACE_OBJECTS")
# git's own stop for a fetch that stalls over HTTP: below this many bytes a second for this many seconds
LOW_SPEED = {"GIT_HTTP_LOW_SPEED_LIMIT": "1000", "GIT_HTTP_LOW_SPEED_TIME": "20"}
USAGE = "usage: session-setup start|run|create|report [--tree PATH] [--wait] [--base head]"
CREATE_LOG = "create.log"
CREATE_LOG_MAX = 256 * 1024  # bytes, about 2,000 lines; then the log moves to `.old`, so it and its twin stay small.  # time-pinned-ok: a size cap, not a time
# Launchers that sit between Claude Code and this process: the host is the first ancestor that is none of them.
LAUNCHERS = frozenset(("sh", "bash", "dash", "zsh", "env", "cmd", "powershell", "pwsh", "conhost", "git-bash"))
HOST_CLIMB = 8  # parents read at most, so a loop in the table ends


def say(text, stream=None):
    print(PREFIX + text, file=stream or sys.stdout, flush=True)


# ------------------------------------------------------------------ the tree and its kind

class Tree:
    """A checkout: its top folder, its git dir, the common git dir, and its kind (worktree, cloud-clone or main)."""

    def __init__(self, top, git_dir, common):
        self.top, self.git_dir, self.common = top, git_dir, common
        if os.path.normcase(git_dir) != os.path.normcase(common):
            self.kind = "worktree"
        else:
            from shared_names import is_cloud  # loaded only for a checkout that is no worktree
            self.kind = "cloud-clone" if is_cloud() else "main"
        # The main checkout that a worktree belongs to; None where the common git dir is not a checkout's `.git`.
        self.main = os.path.dirname(common) if os.path.basename(common) == ".git" else None

    def state_path(self, name):
        return os.path.join(self.git_dir, STATE_DIR, name)


def locate(where):
    """The Tree that holds the folder `where`, or None when it is no checkout."""
    if not where or not os.path.isdir(where):
        return None
    done = git_reads._git(os.path.abspath(where), "rev-parse", "--path-format=absolute", "--show-toplevel", "--git-dir",
                          "--git-common-dir")
    if done is None or done.returncode != 0:
        return None
    lines = done.stdout.splitlines()
    if len(lines) != 3 or not all(lines):
        return None
    return Tree(*(os.path.realpath(line) for line in lines))


def read_payload():
    """The hook's JSON object on stdin, or {} at a terminal and for empty or unreadable text."""
    try:
        if sys.stdin is None or sys.stdin.isatty():
            return {}
        data = json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))
    except (OSError, ValueError, AttributeError):
        return {}
    return data if isinstance(data, dict) else {}


def place(payload, flag):
    """The folder that names the tree: the payload's `cwd`, else --tree."""
    cwd = payload.get("cwd")
    return cwd if isinstance(cwd, str) and cwd else flag


# ------------------------------------------------------------------ the steps file

class BadSteps(Exception):
    """A steps file that runs no step. The message says why."""


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower())


def _inner_path(value):
    """True for a relative path that names something below the tree, with no `..`."""
    parts = value.replace("\\", "/").split("/")
    return not (os.path.isabs(value) or os.path.splitdrive(value)[0] or parts[0] == "" or ".." in parts
                or os.path.normpath(value) == os.curdir)


def normal(rel):
    return os.path.normcase(os.path.normpath(rel))


def _check_step(step):
    if not isinstance(step, dict):
        raise BadSteps("a step is not an object")
    for field, value in step.items():
        if field not in FIELDS:
            raise BadSteps("unknown field %r in a step" % field)
        if not isinstance(value, FIELDS[field]) or value == "" or value == []:
            raise BadSteps("field %r has a wrong type or is empty" % field)
    for field in ("name", "kinds", "run"):
        if field not in step:
            raise BadSteps("a step has no %r" % field)
    if not all(kind in KINDS for kind in step["kinds"]):
        raise BadSteps("`kinds` holds only %s" % " and ".join(KINDS))
    if not all(isinstance(arg, str) for arg in step["run"]) or not step["run"][0]:
        raise BadSteps("`run` is a list of arguments")
    for field in ("done", "input", "clone"):
        if field in step and not _inner_path(step[field]):
            raise BadSteps("%r is a path inside the tree: %s" % (field, step[field]))
    if "input" in step and "done" not in step:
        raise BadSteps("`input` needs `done`")
    if "clone" in step and "input" not in step:
        raise BadSteps("`clone` needs `input` and `done`")
    if "input" in step and normal(step["done"]) == normal(step["input"]):
        raise BadSteps("`done` and `input` are one file: %s" % step["done"])


def read_steps(top):
    """Every step of the steps file of the tree at `top`, in file order; [] with no steps file."""
    try:
        with open(os.path.join(top, STEPS_FILE), "rb") as handle:
            data = json.loads(handle.read().decode("utf-8-sig"))
    except FileNotFoundError:
        return []
    except (OSError, ValueError, RecursionError) as error:
        raise BadSteps("unreadable: %s" % error)
    if not isinstance(data, dict) or set(data) != {"steps"} or not isinstance(data["steps"], list):
        raise BadSteps('the file is {"steps": [...]} and nothing else')
    seen, folders = set(), {}  # folders: (kind, clone folder) -> the step that names it
    for step in data["steps"]:
        _check_step(step)
        if slug(step["name"]) in seen:
            raise BadSteps("two steps share the name %r" % slug(step["name"]))
        seen.add(slug(step["name"]))
        for kind in set(step["kinds"]) if "clone" in step else ():
            # the second step would take the first one's folder for a person's own install, and never run
            first = folders.setdefault((kind, normal(step["clone"])), step["name"])
            if first != step["name"]:
                raise BadSteps("steps %r and %r name one `clone` folder" % (first, step["name"]))
    return data["steps"]


def load_steps(tree):
    """The steps of this tree's kind."""
    return [step for step in read_steps(tree.top) if tree.kind in step["kinds"]]


# ------------------------------------------------------------------ what a step owes

def linked(top, rel):
    """True when a part of `rel` under `top` is a link or a junction, so a write there lands somewhere else."""
    path = os.path.normpath(os.path.join(top, rel))
    return os.path.normcase(os.path.realpath(path)) != os.path.normcase(path)


def digest_of(path):
    """What a `done` file holds for the lockfile at `path`, or None when it cannot be read."""
    try:
        with open(path, "rb") as handle:
            return (hashlib.sha256(handle.read()).hexdigest() + "\n").encode("ascii")
    except OSError:
        return None


def holds(path, content):
    try:
        with open(path, "rb") as handle:
            return handle.read(len(content) + 1) == content
    except OSError:
        return False


def log_path(tree, step):
    return tree.state_path(slug(step["name"]) + ".log")


def marker_path(tree, step):
    return tree.state_path(slug(step["name"]) + ".started")


def state(tree, step):
    """("complete", None), ("refused", why) or ("owed", the input's digest or None)."""
    done, source, clone = step.get("done"), step.get("input"), step.get("clone")
    # Without `input` the step makes `done` itself, and it may well be a link (a venv's python): only its folder counts.
    for rel in (clone, done if source else done and os.path.dirname(done)):
        if rel and linked(tree.top, rel):
            return "refused", "%s is a link or lies behind one" % rel
    if source and not os.path.realpath(os.path.join(tree.top, source)).startswith(os.path.join(tree.top, "")):
        return "refused", "the input %s leads out of the tree" % source
    digest = None
    if source:
        digest = digest_of(os.path.join(tree.top, source))
        if digest is None:
            return "refused", "the input %s cannot be read" % source
    started = os.path.exists(marker_path(tree, step))
    if done and not started:
        target = os.path.join(tree.top, done)
        if holds(target, digest) if source else os.path.isfile(target):
            return "complete", None
    why = unignored(tree, step)  # ahead of the own install: a tracked file makes the folder in every new tree
    if why:
        return "refused", why
    if clone and not started and os.path.isdir(os.path.join(tree.top, clone)) \
            and not os.path.lexists(os.path.join(tree.top, done)):
        return "complete", None  # a person's own install
    return "owed", digest


def unignored(tree, step):
    """Why git does not ignore the step's `done` or `clone`, else None. A tracked path is not ignored."""
    asked = {}  # what git is asked -> the step's own words
    if step.get("done"):
        asked["./" + step["done"]] = step["done"]
    if step.get("clone"):  # the slash lets a `dir/` pattern match before the folder exists
        asked["./" + step["clone"].rstrip("/\\") + "/"] = step["clone"]
    if not asked:
        return None
    ignored = git_reads._git(tree.top, "check-ignore", "-z", "--stdin", stdin="".join(path + "\0" for path in asked))
    if ignored is None or ignored.returncode not in (0, 1):
        return "git did not say whether it ignores %s" % " and ".join(asked.values())
    said = set(ignored.stdout.split("\0"))
    for path, rel in asked.items():
        if path not in said:
            return "%s is not a path that git ignores" % rel
    # check-ignore calls a folder ignored even when a file in it was added by force
    if step.get("clone"):
        tracked = git_reads._git(tree.top, "ls-files", "-z", "--", ":(literal)" + step["clone"])
        if tracked is None or tracked.returncode != 0:
            return "git did not say what it tracks in %s" % step["clone"]
        if tracked.stdout:
            return "%s holds files that git tracks" % step["clone"]
    return None


# ------------------------------------------------------------------ running a step

def step_env():
    env = dict(os.environ, PYTHONUNBUFFERED="1")  # a Python step's output reaches its log as it is printed
    env.pop(NESTED, None)
    return env


def run_child(argv, tree, log, lock_fd):
    """One child of a step, in the tree, under the hang stop. -> None when it passed, else what happened."""
    with contextlib.redirect_stdout(sys.stderr):  # the hang stop's own lines: `create` keeps stdout for the path
        code, stopped = _nowindow.run_logged(argv, log, cwd=tree.top, env=step_env(), pass_fds=(lock_fd,))
    if stopped:
        return "stopped on a hang"
    return "exit %d" % code if code else None


def temp_path(tree, step):
    return tree.state_path(slug(step["name"]) + ".clone")


def remove_temp(path):
    """Remove the clone's temporary folder in the state folder, never through a link."""
    if os.path.isdir(path) and not os.path.islink(path):
        shutil.rmtree(path, ignore_errors=True)
    elif os.path.lexists(path):
        os.remove(path)


def can_clone_file(source, target):
    """macOS: True when clonefile(2) clones `source` to `target`, which is removed again. `cp -c` copies the bytes in full
    where the file system cannot clone, and a full copy is not wanted."""
    import ctypes
    try:
        libc = ctypes.CDLL(None, use_errno=True)
        if libc.clonefile(os.fsencode(source), os.fsencode(target), 0) != 0:
            return False
    except (OSError, AttributeError):
        return False
    os.remove(target)
    return True


def main_is_ready(tree, step, digest):
    """True when the main checkout's install of this step matches this tree's lockfile."""
    main = Tree(tree.main, tree.common, tree.common)
    folder = os.path.join(tree.main, step["clone"])
    return (os.path.isdir(folder) and not linked(tree.main, step["clone"])
            and digest_of(os.path.join(tree.main, step["input"])) == digest
            and holds(os.path.join(tree.main, step["done"]), digest)
            and not os.path.exists(marker_path(main, step)))


def clone_from_main(tree, step, digest, log, lock_fd):
    """True when the step's `clone` folder was copied from main, copy-on-write, in place of its run. The copy is made in
    the state folder and renamed in one step, so the folder is whole or absent. Main is only read."""
    if tree.kind != "worktree" or not tree.main or os.name == "nt":
        return False
    target = os.path.join(tree.top, os.path.normpath(step["clone"]))
    temp = temp_path(tree, step)
    # What a removal left would take the copy inside it
    if os.path.lexists(temp) or os.path.lexists(target) or not main_is_ready(tree, step, digest):
        return False
    try:
        os.makedirs(os.path.dirname(target), exist_ok=True)
        source = os.path.join(tree.main, os.path.normpath(step["clone"]))
        if sys.platform == "darwin":
            if not can_clone_file(os.path.join(tree.main, step["done"]), temp):
                return False
            argv = ["cp", "-c", "-R", source, temp]
        else:
            argv = ["cp", "--reflink=always", "-R", source, temp]
        failed = run_child(argv, tree, log, lock_fd)
        if not failed and main_is_ready(tree, step, digest) and not os.path.lexists(target):
            os.rename(temp, target)
            return True
    except OSError as error:
        log.write(("session-setup: the clone failed: %s\n" % error).encode("utf-8", "replace"))
    remove_temp(temp)
    return False


def run_step(tree, step, digest, lock_fd):
    """Run one owed step under the held lock. -> (True, what it did) or (False, what failed)."""
    marker = marker_path(tree, step)
    try:
        with open(log_path(tree, step), "w+b", buffering=0) as log:  # unbuffered: the child writes the same file
            open(marker, "w").close()
            done = step.get("done") and os.path.join(tree.top, step["done"])
            how = "ran"
            remove_temp(temp_path(tree, step))  # left by a killed run
            if step.get("clone") and clone_from_main(tree, step, digest, log, lock_fd):
                how = "cloned from the main checkout"
            else:
                argv = list(step["run"])
                if not any(sep in argv[0] for sep in {os.sep, "/"}):
                    argv[0] = _nowindow.resolve_program(argv[0])  # a .cmd shim on Windows, Git's bash
                elif os.name == "nt":
                    argv[0] = os.path.join(tree.top, argv[0])  # Windows reads a relative program from our folder, not the child's
                failed = run_child(argv, tree, log, lock_fd)
                if failed:
                    log.write(("session-setup: %s\n" % failed).encode("utf-8"))
                    return False, "failed (%s)" % failed
            if digest:
                if linked(tree.top, step["done"]):
                    return False, "failed (%s is now behind a link)" % step["done"]
                os.makedirs(os.path.dirname(done), exist_ok=True)
                with open(done, "wb") as handle:
                    handle.write(digest)
            elif done and not os.path.isfile(done):
                return False, "failed (it passed but left no %s)" % step["done"]
            os.remove(marker)
            return True, how
    except OSError as error:
        with contextlib.suppress(OSError), open(log_path(tree, step), "ab") as log:
            log.write(("session-setup: %s\n" % error).encode("utf-8", "replace"))
        return False, "failed (%s)" % error


def run_and_report(tree, step, lock_fd, stream=None):
    """Read what the step owes now that the lock is held, run it, and print its line. -> False on a failure or refusal."""
    kind, detail = state(tree, step)
    if kind == "complete":
        return True
    if kind == "refused":
        say("%s: refused: %s" % (step["name"], detail), stream)
        return False
    ok, what = run_step(tree, step, detail, lock_fd)
    say("%s: %s%s" % (step["name"], what, "" if ok else ", log " + log_path(tree, step)), stream)
    return ok


# ------------------------------------------------------------------ the commands

def lock_path(tree):
    return tree.state_path("lock")


def spawn_runner(tree, lock_fd):
    """Start the detached runner of the background steps. It holds none of this process's streams, and it outlives a
    hook's end. On POSIX it takes over `lock_fd`; on Windows it takes the lock itself once this process lets go."""
    argv = [sys.executable, os.path.abspath(__file__), "runner", "--tree", tree.top]
    if os.name != "nt":
        argv += ["--lock-fd", str(lock_fd)]
    _nowindow.spawn_detached(argv, cwd=tree.top, pass_fds=(lock_fd,))


def start(tree, stream=None):
    """The foreground steps here, the background steps in the runner. Prints a line for each step that is not complete."""
    if tree.kind == "main":
        return
    try:
        steps = load_steps(tree)
    except BadSteps as error:
        say("no step runs, %s: %s" % (STEPS_FILE, error), stream)
        return
    owed = []
    for step in steps:
        kind, detail = state(tree, step)
        if kind == "refused":
            say("%s: refused: %s" % (step["name"], detail), stream)
        elif kind == "owed":
            owed.append(step)
    if not owed:
        return
    lock_fd = file_lock.try_lock(lock_path(tree))
    if lock_fd is None:
        for step in owed:
            say("%s: not started, another run works on this tree, log %s" % (step["name"], log_path(tree, step)), stream)
        return
    try:
        for step in owed:
            if not step.get("background"):
                run_and_report(tree, step, lock_fd, stream)
        later = [step for step in owed if step.get("background") and state(tree, step)[0] == "owed"]
        if not later:
            return
        for step in later:  # emptied now, so a reader never follows the log of an earlier run
            open(log_path(tree, step), "wb").close()
        try:
            spawn_runner(tree, lock_fd)
        except OSError as error:
            for step in later:
                say("%s: failed (the runner did not start: %s)" % (step["name"], error), stream)
            return
        for step in later:
            say("%s: started in the background, log %s" % (step["name"], log_path(tree, step)), stream)
    finally:
        os.close(lock_fd)


def runner(tree, lock_fd):
    """The detached runner: every owed background step, in file order, under the lock."""
    if lock_fd is None:
        lock_fd = file_lock.wait_lock(lock_path(tree))
    for step in load_steps(tree):
        if step.get("background"):
            run_and_report(tree, step, lock_fd)


def run_all(tree, wait):
    """Every step of this kind to its end. -> the exit code: 0 only when each one is complete."""
    if tree.kind == "main":
        say("%s is a main checkout: nothing runs here" % tree.top)
        return 0
    try:
        steps = load_steps(tree)
    except BadSteps as error:
        say("no step runs, %s: %s" % (STEPS_FILE, error))
        return 1
    if not steps:
        return 0
    lock_fd = file_lock.try_lock(lock_path(tree))
    if lock_fd is None:
        if not wait:
            say("another run works on this tree; --wait waits for it")
            return 1
        say("waiting for another run on this tree", sys.stderr)
        lock_fd = file_lock.wait_lock(lock_path(tree))
    try:
        results = [run_and_report(tree, step, lock_fd) for step in steps]
    finally:
        os.close(lock_fd)
    return 0 if all(results) else 1


# ------------------------------------------------------------------ create

def registered(main, path):
    """True when git lists a worktree at `path`, on disk or not."""
    done = git_reads._git(main, "worktree", "list", "--porcelain")
    want = os.path.normcase(os.path.realpath(path))
    return bool(done) and any(os.path.normcase(os.path.realpath(line[len("worktree "):])) == want
                              for line in done.stdout.splitlines() if line.startswith("worktree "))


@contextlib.contextmanager
def environment(extra):
    """`extra` in this process's environment for the block only, so no step or hook inherits it."""
    before = {name: os.environ.get(name) for name in extra}
    os.environ.update(extra)
    try:
        yield
    finally:
        for name, value in before.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


def fetched_base(main):
    """What a new branch is cut from: origin's default branch, fetched now or as last fetched; HEAD with neither."""
    name = git_reads.resolve_default_base(main)
    branch = name[len("origin/"):] if name and name.startswith("origin/") else None
    with environment(LOW_SPEED), contextlib.redirect_stdout(sys.stderr):
        fetched = git_reads.fetch_remote(main, "origin", hang=_nowindow.hang_seconds_default(),
                                         branches=(branch,) if branch else ())
    if not fetched:
        say("the fetch failed, so the last fetched default branch is used", sys.stderr)
    name = git_reads.resolve_default_base(main)
    if name and name.startswith("origin/"):
        return name
    say("no default branch of origin, so the branch is cut from HEAD", sys.stderr)
    return "HEAD"


def _sweep():
    """The janitor's module, the one home of the agent-tree rules and the agent lock form; None where it cannot load."""
    try:
        janitor = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "janitor")
        if janitor not in sys.path:
            sys.path.append(janitor)
        import sweep
        return sweep
    except Exception as error:
        say("the janitor's rules did not load, so no tree is reused or locked: %s: %s" % (type(error).__name__, error),
            sys.stderr)
        return None


def _agent_end_reap():
    """The janitor's agent-end module, the one home of the finished-agent proof; None where it cannot load. `_sweep` loads first."""
    if _sweep() is None:
        return None
    try:
        import agent_end_reap
        return agent_end_reap
    except Exception as error:
        say("the agent-end rules did not load, so no live-locked tree is reused: %s: %s" % (type(error).__name__, error),
            sys.stderr)
        return None


def _quiet(main, *args):
    """git's stdout when it exited 0, else None."""
    done = git_reads._git(main, *args)
    return done.stdout.strip() if done is not None and done.returncode == 0 else None


def head_of(tree):
    """The commit HEAD names in `tree`, or None."""
    return _quiet(tree.top, "rev-parse", "--verify", "--quiet", "HEAD^{commit}")


def _git_in(main, args, what):
    """One git run that may rewrite a tree, as `add_worktree` runs its add. True when it exited 0; a failure is said on stderr."""
    try:
        with contextlib.redirect_stdout(sys.stderr):
            done = _nowindow.run(["git", "-C", main, *args], env=dict(os.environ, **{NESTED: "1"}),
                                 stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", errors="replace",
                                 hang=_nowindow.hang_seconds_default())
    except (_nowindow.ChildHung, OSError) as error:
        say("%s failed: %s" % (what, error), sys.stderr)
        return False
    sys.stderr.write(done.stdout + done.stderr)
    if done.returncode:
        say("%s failed (exit %d)" % (what, done.returncode), sys.stderr)
    return done.returncode == 0


def claim_agent_tree(main, path, branch, base, session=None, outcome=None):
    """Make `path` out of one finished agent tree of this clone instead of a fresh checkout, so only the files that differ
    from `base` are written. Called with the add lock held. The tree is the first one the reaper's own agent-end decision
    clears to remove with no process to stop and no host lock, and that keeps no ignored file the reaper would keep. A stale
    agent lock is lifted. Then: `git worktree move`, `git switch --no-track -c`. The old branch stays as it is, for the
    janitor's branch pass, as after a reap. A tree under a live host lock is claimed too when its agent is proven finished
    in SESSION: its newest SubagentStop payload (one read of the payload log, only when a locked tree is kept by the first decision) passes
    `agent_end_reap.agent_finished`, lists no running task of its own, and has this session's id; and the host is this
    session's own root (`agent_end_reap.host_is_session_root`). True when claimed; False when nothing was claimed (the caller adds a fresh tree);
    None when a failed switch left the tree at `path` on its old branch, which must not be handed out. A claim sets
    OUTCOME["old_head"] to the claimed tree's HEAD, for the create log.
    Cost: one worktree list, the reads of each candidate until the first claim, one move, one switch, and, when a locked
    candidate is kept by the first decision, one payload-log read and a second decision for it."""
    sweep = _sweep()
    entries = sweep.parse_worktree_list(main) if sweep else None
    sha = _quiet(main, "rev-parse", "--verify", "--quiet", base + "^{commit}")
    if not entries or sha is None:
        return False
    here = os.path.normcase(os.path.realpath(path))
    reap = rows = None  # the payload log, read once and only for a locked candidate the first decision kept
    for entry in entries:
        old = entry["path"]
        if (entry["bare"] or entry["prunable"] or not os.path.isdir(old) or os.path.normcase(os.path.realpath(old)) == here
                or not sweep._is_agent_worktree(main, old)):
            continue
        decision = sweep.decide_agent_end_worktree(main, entry, sweep.AGENT_END_IDLE_SECONDS)
        if decision["action"] != "reap" and entry.get("locked_reason") and session:
            if reap is None:
                reap = _agent_end_reap() or False
                rows = reap.stop_rows() if reap else None
            if reap and rows:
                stop = rows.get(os.path.basename(os.path.normpath(old))[len("agent-"):])
                if _finished_in_session(reap, stop, old, rows, session):
                    entry = dict(entry, finished=True)
                    decision = sweep.decide_agent_end_worktree(main, entry, sweep.AGENT_END_IDLE_SECONDS)
        if decision["action"] != "reap" or decision.get("stop_pids"):
            continue
        if decision.get("host_lock") and not (entry.get("finished") and reap and reap.host_is_session_root(decision)):
            continue
        if sweep._ignored_keep(main, old) is not None:
            continue
        # The first candidate that passes is the only one tried: a failed move or switch falls back to a fresh add.
        if not sweep.unlock_for_removal(main, old, decision):
            return False

        def relock(where):
            return decision.get("unlocked") and sweep.relock_worktree(main, where, decision)

        if not _git_in(main, ["worktree", "move", old, path], "git worktree move"):
            relock(old)
            return False
        old_head = _quiet(path, "rev-parse", "--verify", "--quiet", "HEAD^{commit}")
        if _git_in(path, ["switch", "--no-track", "-c", branch, sha], "git switch"):
            if outcome is not None:
                outcome["old_head"] = old_head
            return True
        if _git_in(main, ["worktree", "move", path, old], "git worktree move back"):
            relock(old)
            return False
        say("the tree %s was moved to %s and could not be switched or moved back: it is still on branch %s"
            % (old, path, entry["branch"]), sys.stderr)
        return None
    return False


def _finished_in_session(reap, stop, path, rows, session):
    """True when STOP, the newest SubagentStop row of the agent that owns `path`, proves it finished (`agent_finished`),
    names no running task of its own (True or None keeps the tree), and carries SESSION."""
    if not stop or not isinstance(stop[1], dict) or stop[1].get("session_id") != session:
        return False
    stopped = {agent: row[0] for agent, row in rows.items()}
    return reap.agent_finished(stop[1], path, stopped) and reap.own_task_running(stop[1]) is False


def add_worktree(tree, path, branch, base, claim=False, session=None, outcome=None):
    """`git worktree add` for `path`, one at a time in a clone: an add can read a sibling's half-written admin files and
    die. git's output, and that of the repo's post-checkout hook, goes to stderr. With `claim`, a finished agent tree is
    claimed for a new branch first (`claim_agent_tree`). OUTCOME, when given, is filled for the create log: `existing` set
    when a sibling made the tree, `old_head` when a tree was claimed. False when the tree at `path` must not be handed out."""
    main = tree.main
    lock_fd = file_lock.wait_lock(os.path.join(tree.common, ADD_LOCK))
    try:
        if os.path.isdir(path) and registered(main, path):  # a sibling with the same name made it while this one waited
            if outcome is not None:
                outcome["existing"] = True
            return True
        have = git_reads._git(main, "rev-parse", "--verify", "--quiet", "refs/heads/" + branch)
        if have is not None and have.returncode == 0:
            args = [path, branch]
        else:
            if claim:
                claimed = claim_agent_tree(main, path, branch, base, session, outcome)
                if claimed is None:
                    return False
                if claimed:
                    return True
            args = ["--no-track", "-b", branch, path, base]
        # Temp files, not pipes: a process the post-checkout hook leaves running must not hold this one.
        with contextlib.redirect_stdout(sys.stderr):  # the hang stop's own lines
            done = _nowindow.run(["git", "-C", main, "worktree", "add", *args], env=dict(os.environ, **{NESTED: "1"}),
                                 stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", errors="replace",
                                 hang=_nowindow.hang_seconds_default())
        sys.stderr.write(done.stdout + done.stderr)
        if done.returncode:
            say("git worktree add failed (exit %d)" % done.returncode, sys.stderr)
    except _nowindow.ChildHung as error:
        sys.stderr.write("".join(part.decode("utf-8", "replace") for part in (error.output, error.stderr) if part))
        say("git worktree add was %s" % error, sys.stderr)
    except OSError as error:
        say("git worktree add failed: %s" % error, sys.stderr)
    finally:
        os.close(lock_fd)
    return True


def _process_names():
    """{pid: (ppid, executable name)} for this machine, or None when it could not be read. One snapshot or one `ps`."""
    try:
        if sys.platform.startswith("win"):
            return {pid: (ppid, name) for pid, ppid, name in git_reads._toolhelp_process_entries(names=True)} or None
        done = _nowindow.run(["ps", "-axo", "pid=,ppid=,comm="], capture_output=True, text=True,
                             stdin=subprocess.DEVNULL, hang=_nowindow.hang_seconds_default())
        table = {}
        for line in done.stdout.splitlines():
            fields = line.split(None, 2)
            if len(fields) == 3 and fields[0].isdigit() and fields[1].isdigit():
                table[int(fields[0])] = (int(fields[1]), fields[2])
        return table if done.returncode == 0 and table else None
    except Exception:
        return None


def host_process():
    """The pid of the process that started this hook: the first ancestor that is no shell or launcher. None when the
    climb could not read a parent."""
    table = _process_names()
    pid = os.getpid()
    for _ in range(HOST_CLIMB):
        row = table.get(pid) if table else None
        if row is None:
            return None
        pid = row[0]
        parent = table.get(pid)
        if pid <= 1 or parent is None:
            return None
        name = os.path.basename(parent[1].strip()).lower()
        if name.endswith(".exe"):
            name = name[:-4]
        if name not in LAUNCHERS:
            return pid
    return None


def lock_for_host(main, path, name):
    """Lock the tree handed out as the Agent tool does, `claude agent <name> (pid N start <date>)`, with N the host claude
    process, so the reaper reads the lock as live while the host runs and as stale after. Only an agent name has this form.
    An existing lock stays, unless it is a stale agent lock. One stderr line when no lock is made."""
    sweep = _sweep()
    if sweep is None:
        return
    host = host_process()
    start = git_reads._process_start_ms(host) if host else None
    if not isinstance(start, int) or isinstance(start, bool):
        say("the host process was not found, so the tree is not locked", sys.stderr)
        return
    reason = "claude agent %s (pid %d start %s)" % (name, host, time.strftime(sweep.LOCK_DATE_FORMAT, time.gmtime(start / 1000)))
    if not sweep.AGENT_LOCK_RE.match(reason):
        return  # a person's own worktree name: the reaper reads no lock of that form
    if _quiet(main, "worktree", "lock", "--reason", reason, path) is not None:
        return
    held = next((e["locked_reason"] for e in sweep.parse_worktree_list(main) or []
                 if os.path.normcase(os.path.realpath(e["path"])) == os.path.normcase(os.path.realpath(path))), None)
    if held and sweep.stale_agent_lock_verdict(held) is True:
        if _quiet(main, "worktree", "unlock", path) is not None and _quiet(main, "worktree", "lock", "--reason", reason, path) is not None:
            return
    if held and sweep.stale_agent_lock_verdict(held) is False:
        return  # a live host holds it
    say("the tree is not locked: git did not take the lock", sys.stderr)


def copy_included(main, path):
    """Copy into the new tree each file of main that .worktreeinclude matches and git ignores, with its mode. An existing
    file stays. No content is ever printed."""
    if not os.path.isfile(os.path.join(main, INCLUDE_FILE)):
        return
    listed = git_reads._git(main, "ls-files", "-z", "--others", "--ignored", "--exclude-from=" + INCLUDE_FILE)
    if listed is None or listed.returncode != 0:
        say("%s was not read, so no file is copied" % INCLUDE_FILE, sys.stderr)
        return
    if not listed.stdout:
        return
    ignored = git_reads._git(main, "check-ignore", "-z", "--stdin", stdin=listed.stdout)
    if ignored is None or ignored.returncode not in (0, 1):
        say("git did not say which files it ignores, so no file is copied", sys.stderr)
        return
    try:  # main's copy comes with a clone, and a file here first would pass for a person's own install
        clones = [normal(step["clone"]) for step in read_steps(path) if "clone" in step]
    except BadSteps:
        clones = []  # `start` says so
    for rel in filter(None, ignored.stdout.split("\0")):
        if any(normal(rel) == clone or normal(rel).startswith(clone + os.sep) for clone in clones):
            continue
        source, target = os.path.join(main, rel), os.path.join(path, rel)
        if rel.endswith("/") or rel.startswith(".claude/worktrees/") or not os.path.isfile(source) or os.path.lexists(target):
            continue
        folder = os.path.dirname(target)
        if linked(path, os.path.dirname(rel) or os.curdir):
            say("%s not copied: its folder in the new tree is a link" % rel, sys.stderr)
            continue
        try:
            os.makedirs(folder, exist_ok=True)
            mode = os.stat(source).st_mode & 0o7777
            with open(source, "rb") as read:
                handle = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), mode)
                with os.fdopen(handle, "wb") as write:
                    shutil.copyfileobj(read, write)
            os.chmod(target, mode)  # the umask may have narrowed it
        except OSError as error:
            say("%s not copied: %s" % (rel, error.strerror), sys.stderr)


def log_create(tree, name, path, kind, old_head, base):
    """Append one line to the clone's create log. Never fails `create` and never prints: a failed write is dropped, and a
    failed count read logs `files: null`. At most one git read: the changed paths for a reused tree, the tracked files for a fresh one."""
    try:
        files = 0
        if kind == "reused":
            out = _quiet(path, "diff", "--name-only", old_head, base) if old_head else None
            files = len(out.splitlines()) if out is not None else None
        elif kind == "fresh":
            out = _quiet(path, "ls-files")
            files = len(out.splitlines()) if out is not None else None
        reap = _agent_end_reap()
        if reap is None:
            return
        line = json.dumps({"at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "name": name,
                           "kind": kind, "files": files})
        reap.append_bounded(os.path.join(tree.common, STATE_DIR, CREATE_LOG), line, CREATE_LOG_MAX)
    except Exception:
        pass


def report(tree, stream=None):
    """Print the clone's create log summed per kind: calls, and for fresh and reused the total and mean files. Exit 0."""
    out = stream or sys.stdout
    counts = {}
    try:
        with open(os.path.join(tree.common, STATE_DIR, CREATE_LOG), encoding="utf-8") as handle:
            for text in handle:
                try:
                    row = json.loads(text)
                except ValueError:
                    continue
                if isinstance(row, dict) and isinstance(row.get("kind"), str):
                    calls, files, counted = counts.get(row["kind"], (0, 0, 0))
                    n = row.get("files")
                    ok = isinstance(n, int) and not isinstance(n, bool)
                    counts[row["kind"]] = (calls + 1, files + (n if ok else 0), counted + ok)
    except OSError:
        pass
    if not counts:
        say("no create log yet for this clone: no calls to report", out)
        return 0
    for kind in ("fresh", "reused", "existing"):
        if kind in counts:
            calls, files, counted = counts[kind]
            extra = ""
            if kind != "existing":
                extra = ", files total %d, mean %.1f" % (files, files / counted if counted else 0)
            say("%s: %d calls%s" % (kind, calls, extra), out)
    return 0


def create(payload, flag, base_head=False):
    """Answer a WorktreeCreate hook. stdout holds the path and nothing else; a failed step never fails the creation.
    A new branch is cut from origin's default branch, or from HEAD of the payload's checkout with `base_head`."""
    name = payload.get("name")
    if not isinstance(name, str) or not NAME_CHARS.fullmatch(name) or name.startswith("/") or ".." in name:
        say("bad worktree name %r" % name, sys.stderr)
        return 1
    tree = locate(place(payload, flag))
    if tree is None or not tree.main:
        say("no checkout to make a worktree of", sys.stderr)
        return 1
    main = os.path.realpath(tree.main)
    path = os.path.normpath(os.path.join(main, ".claude", "worktrees", name))
    known = registered(main, path)
    kind, outcome, base = "existing", {}, None
    if not (known and os.path.isdir(path)):
        if known:  # deleted by hand: drop git's record of it
            git_reads._git(main, "worktree", "prune")
        base = head_of(tree) if base_head else None
        if base_head and base is None:
            say("HEAD of the checkout was not read, so the branch is cut from origin's default branch", sys.stderr)
        base = base or fetched_base(main)
        if add_worktree(tree, path, WORKTREE_BRANCH_PREFIX + name, base, claim=True,
                        session=payload.get("session_id"), outcome=outcome) is False:
            return 1
        if not (os.path.isdir(path) and registered(main, path)):
            say("git did not make the worktree at %s" % path, sys.stderr)
            return 1
        kind = "existing" if outcome.get("existing") else "reused" if "old_head" in outcome else "fresh"
    try:
        log_create(tree, name, path, kind, outcome.get("old_head"), base)
        made = locate(path)
        lock_for_host(main, path, name)
        copy_included(main, path)
        if made:
            start(made, sys.stderr)
    except Exception as error:  # the tree is there: the hook must still get its path
        say("setup of the new tree failed: %s: %s" % (type(error).__name__, error), sys.stderr)
    print(path, flush=True)
    return 0


# ------------------------------------------------------------------ the call

def parse(argv):
    """(command, {"--tree": .., "--lock-fd": .., "--wait": bool}), or None for a bad call."""
    if not argv or argv[0] not in ("start", "run", "create", "runner", "report"):
        return None
    options = {"--tree": None, "--lock-fd": None, "--wait": False, "--base": None}
    rest = list(argv[1:])
    while rest:
        flag, joined, value = rest.pop(0).partition("=")
        if flag == "--wait" and not joined:
            options[flag] = True
        elif flag in ("--tree", "--lock-fd", "--base") and (joined or rest):
            options[flag] = value if joined else rest.pop(0)
        else:
            return None
    if options["--base"] is not None and (argv[0] != "create" or options["--base"] != "head"):
        return None
    return argv[0], options


def main(argv):
    utf8_streams.force_utf8_streams(errors="replace")
    parsed = parse(argv)
    if parsed is None:
        print(USAGE, file=sys.stderr)
        return 0 if argv[:1] == ["start"] else 2
    command, options = parsed
    for name in GIT_LOCATION_VARS:
        os.environ.pop(name, None)
    flag = options["--tree"]
    if command == "create":
        try:
            return create(read_payload(), flag, options["--base"] == "head")
        except Exception as error:  # no tree yet: once it is there, `create` catches its own
            say("no worktree made: %s: %s" % (type(error).__name__, error), sys.stderr)
            return 1
    if command == "runner":
        tree = locate(flag)
        if tree and tree.kind != "main":
            runner(tree, int(options["--lock-fd"]) if options["--lock-fd"] else None)
        return 0
    if command == "report":
        tree = locate(flag)
        if tree is None:
            say("no checkout named: give --tree a folder of one")
            return 1
        return report(tree)
    if command == "start":
        if os.environ.get(NESTED):
            return 0
        try:
            tree = locate(place(read_payload(), flag))
            if tree:
                start(tree)
        except Exception as error:  # a session start is never failed
            say("setup did not run: %s: %s" % (type(error).__name__, error))
        return 0
    tree = locate(flag)
    if tree is None:
        say("no checkout named: give --tree a folder of one")
        return 1
    return run_all(tree, options["--wait"])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
