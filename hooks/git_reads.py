"""The git and session reads the guard and the janitor share: one `git` call, the primary
checkout, a tree's status, the default branch, a branch's proof of survival, a worktree's lock
and whether a live session stands in it. The roadmap build also imports it for `github_repo`, the one
reading of a checkout's GitHub repo, which the guard shares.

The janitor (janitor/sweep.py, janitor/session_end_sweep.py) imports this file and no guard module,
so its start-up never loads the guard. guard_core.py imports it by name, and a test or the janitor
that patches one of these names patches it here, on the one object every reader calls. Standard
library only, plus `_nowindow` and `shared_names`, and it imports no guard module.
"""
import calendar
import contextlib
import functools
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import time
import zlib
try:
    import _nowindow  # the one home of a no-window child start; a flat hooks/ file, also a guard-set member (the install lists name it)
except ImportError:  # install-hooks-whole: the install lists land the helper with the guard; a failed landing or an older install can lack it, and the guard still judges
    _nowindow = subprocess
# A timeout ends git's whole process tree (a git child can keep the pipe open on Windows). Plain subprocess.run takes no `tree`, so the fallback passes none.
_TREE = {} if _nowindow is subprocess else {"tree": True}

from shared_names import config_dir  # noqa: E402  the one home, shared with the config watch


class Hung(Exception):
    """A read the hang stop ended: its words name the silence window."""


def _until_hang(args, hang, env):
    """`args` with no time limit, stopped only on a hang (_nowindow.run_until_hang, decision hang-stop), in the shape _nowindow.run returns.
    Raises Hung when the stop ended it. stderr goes to a file of its own, so a caller still reads git's `fatal:` line."""
    with getattr(_nowindow, "temp_file", tempfile.TemporaryFile)() as err:
        code, out, stopped = _nowindow.run_until_hang(args, hang, env=env, stdin=subprocess.DEVNULL, stderr=err)
        if stopped:
            raise Hung("stopped on a hang: %s %d s, or only repeated lines as long" % (_nowindow.HANG_WORDS, hang))
        err.seek(0)
        return subprocess.CompletedProcess(args, code, out, err.read().decode("utf-8", errors="replace"))


def _temp_file_failed(done):
    """True when the hang stop's temp file may have failed the read, not git: a 128 with no `fatal:` line, or a full disk."""
    err = done.stderr or ""
    if isinstance(err, bytes):
        err = err.decode("utf-8", "replace")
    return (done.returncode == 128 and not err.strip()) or (done.returncode != 0 and "No space left on device" in err)


READ_TOTAL_SECONDS = 10  # time-pinned-ok: with no hang stop, one git read keeps the total-time cap it had
READ_SILENCE_ROW = "hook-read-silence-seconds"  # the row of hooks/limits.json that holds a hook read's silence window
_process_bound = None  # (timeout, hang) for a read that names neither, inside `reads_bounded`; None in a hook


@contextlib.contextmanager
def reads_bounded(timeout=None, hang=None):
    """Inside the block, a read that names no `timeout` and no `hang` takes these. For a process outside a hook, whose reads
    reach `_git` through helpers. With neither argument the read keeps the total-time cap in `_git`."""
    global _process_bound
    before, _process_bound = _process_bound, (timeout, hang)
    try:
        yield
    finally:
        _process_bound = before


def _default_bound():
    """(timeout, hang) for a read that names neither: what `reads_bounded` set, else the hook's silence window, read at call
    time. (None, None) when there is no hang check or the row cannot be read: `_git` then caps the read on total time."""
    if _process_bound is not None:
        return _process_bound
    try:
        if _nowindow is not subprocess and os.path.isfile(_nowindow.VERDICT_PATH):
            import limits
            return None, limits.limit(READ_SILENCE_ROW)
    except Exception:
        pass
    return None, None


def silence_window():
    """The `hang=` for a read that a caller starts itself with `_nowindow.run`: what `reads_bounded` set, else the hook's
    silence window, else (no hang check, or no row) the default stop. None, no stop, on an install with no _nowindow."""
    if _nowindow is subprocess:
        return None
    hang = _default_bound()[1]
    return _nowindow.hang_seconds_default() if hang is None else hang


def ready_start_needs() -> float:
    """Seconds one full hang stop takes: the silence window, then bin/verdict's tick and TERM grace. 0 where no hang check runs or
    the stop is off, since the deadline is then the only stop. A ready mark asks for it before each read, and a judge call
    keeps it for the work after the call (limits.judge_seconds_left)."""
    window = silence_window()
    if not window or not os.path.isfile(_nowindow.VERDICT_PATH):  # silence_window is None where there is no _nowindow
        return 0.0
    verdict = _nowindow.load_verdict()
    return window + verdict.hang_tick(window) + verdict.TERM_GRACE


def _git(where: str, *args, stdin=None, timeout=None, env=None, why=None, hang=None, capped=True, binary=False):
    """One git read on `where`. `stdin` is text fed to git (a `--stdin` read); None leaves stdin alone. `env` is the child's
    environment; None inherits ours. `why` is a list: a read that raised appends the exception to it, so a caller can name
    the cause. `hang`: N seconds of no output and no CPU that end the read (0: no stop); it takes the place of `timeout`.
    `timeout`: the seconds the read may run in all. A read that names neither takes `_default_bound` (decision hang-stop).
    `capped=False`: where no default bound applies, the read runs uncapped instead of on the 10 s cap.
    `binary=True`: `stdin`, stdout and stderr are bytes.
    A read that is stopped is None. An install with no _nowindow has no hang stop, and a read with `hang` runs uncapped.
    The hang stop writes to temp files. The read runs on pipes instead where one cannot be made (a full disk) or there is no
    bin/verdict, and once more on pipes where `_temp_file_failed`. A pipe read takes `timeout`, else the 10 s cap, else
    (`capped=False`) uncapped."""
    named = hang is not None  # the caller's own hang= runs as _until_hang; a default window runs as _nowindow.run(hang=)
    pipe_timeout = timeout  # the bound of this read where no hang stop applies
    if pipe_timeout is None and capped:
        pipe_timeout = READ_TOTAL_SECONDS
    if timeout is None and hang is None:
        timeout, hang = _default_bound()
        if timeout is None and hang is None:
            timeout = pipe_timeout
    extra = dict(_TREE) if stdin is None else {"input": stdin, **_TREE}
    if env is not None:
        extra["env"] = env
    def read(timeout, extra):  # one call for both reads, so a mutant of it reaches both
        if binary:
            return _nowindow.run(["git", "-C", where, *args], capture_output=True, timeout=timeout, **extra)
        return _nowindow.run(
            ["git", "-C", where, *args], capture_output=True, encoding="utf-8", errors="replace", timeout=timeout, **extra
        )

    try:
        if hang and _nowindow is not subprocess:
            # A stand-in for _nowindow need hold only `run` and `run_until_hang`, so a git that cannot start is named as itself.
            verdict = getattr(_nowindow, "VERDICT_PATH", None)
            if verdict is None or os.path.isfile(verdict):
                try:
                    if named and stdin is None and not binary:
                        got = _until_hang(["git", "-C", where, *args], hang, env)
                    else:
                        got = read(None, {**extra, "hang": hang})  # no time limit
                    if not _temp_file_failed(got):
                        return got
                except getattr(_nowindow, "NoTempFile", ()):  # raised before git starts
                    pass
            timeout = pipe_timeout  # no hang stop, or its temp file failed the read
        return read(timeout, extra)
    except Exception as error:
        if isinstance(error, getattr(_nowindow, "ChildHung", ())):
            error = Hung(str(error))
        if why is not None:
            why.append(error)
        return None


def rev_input(revs, excluded=()):
    """The input of a `--stdin` revision read (`git log --stdin`, `git rev-list --stdin`): each of `revs` on a line, then each of
    `excluded` as `^rev`. The one home for a list of revisions of unbounded length: naming them as arguments passes the
    32,767-character Windows command line once a clone holds some 800 of them, and git never starts. Any git call whose
    revision count grows with the repo takes this input and `--stdin`, never the list as arguments."""
    return "".join(["%s\n" % rev for rev in revs] + ["^%s\n" % rev for rev in excluded])


# The markers in a git directory of an operation git stopped in the middle: the refs, and the state folders of a
# rebase (`rebase-apply` also holds a stopped `am`). Read by hooks/guard_shared_tree.py and janitor/sweep.py.
CONFLICT_STATE_REFS = ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "REBASE_HEAD")
REBASE_STATE_DIRS = ("rebase-merge", "rebase-apply")

FETCH_LOCK_LOSS = "cannot lock ref"  # git's text when another fetch into the same checkout moved a ref between this fetch's read and its write
FETCH_LOCK_PAUSE = 2  # seconds before the one retry of a fetch that lost the ref lock


def retry_lock_loss(args, run, where=None, time_left=None):
    """-> run(), a tuple (exit code, *output texts) of the git call whose words are `args`. A fetch that fails with "cannot lock ref" (another session
    fetching into the same checkout) runs once more after FETCH_LOCK_PAUSE seconds. No other git call does: a push that says the same is not safe to
    repeat. Any other failure returns as it is. The one home of that retry.
    When the retry also fails on a lock file git names, and `where` (the folder the fetch ran in) is given, a dead lock is cleared
    (`_clear_dead_ref_locks`: a killed git left it) and the fetch runs again, while a pass cleared one.
    `time_left` gives the seconds a caller's deadline leaves: with none left, nothing is retried or cleared.
    Cost: none on a run that loses no lock; one more `git fetch` start and one pause on a lost one. Processes are read
    (`git_processes`) only after the second loss, and only for a lock that is empty and old enough."""
    def lost(result):
        return (args[:1] == ("fetch",) and result[0] and FETCH_LOCK_LOSS in "".join(result[1:])
                and (time_left is None or time_left() > 0))

    result = run()
    if lost(result):
        time.sleep(FETCH_LOCK_PAUSE)
        result = run()
        tried = set()
        # Ends with no count: each pass must remove a lock `tried` does not hold, and a lock made during the call is too young to remove.
        while where is not None and lost(result) and _clear_dead_ref_locks(where, "".join(result[1:]), tried):
            result = run()
    return result


_REF_LOCK_NAMED = re.compile(r"Unable to create '(.+?\.lock)': File exists")
_REPARSE_POINT = 0x400  # a Windows junction: lstat does not call it a link


def _dead_lock_stat(common: str, path: str):
    """`path`'s lstat when it may be a dead ref lock: under `common`/refs/remotes with no link on the way, a regular empty
    file older than _nowindow.HANG_SECONDS_DEFAULT (a git silent and idle that long is stopped as hung, so it has no working
    owner). None otherwise, and for any failed read."""
    try:
        REF_LOCK_DEAD_SECONDS = _nowindow.HANG_SECONDS_DEFAULT
        parts, folder = [], path
        while True:
            folder, name = os.path.split(folder)
            if not name:
                return None
            parts.insert(0, name)
            if os.path.samefile(folder, common):
                break
        if parts[:2] != ["refs", "remotes"] or ".." in parts:
            return None
        for part in parts:
            folder = os.path.join(folder, part)
            info = os.lstat(folder)
            if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & _REPARSE_POINT:
                return None
        if not stat.S_ISREG(info.st_mode) or info.st_size or time.time() - info.st_mtime <= REF_LOCK_DEAD_SECONDS:
            return None
        return info
    except Exception:
        return None


def _may_be_held(processes, roots, mtime: float) -> bool:
    """True when a git process of `processes` may hold a lock last written at `mtime`: it started no later, or at a time
    not known, and it works in one of `roots`, or in a folder not known."""
    for cwd, start in processes:
        if start is not None and start > mtime:
            continue
        if cwd is None:
            return True
        folder = os.path.realpath(cwd)
        for root in roots:
            identity = _path_identity(root)
            if identity is None and _folder_is_gone(root):
                continue  # a worktree whose folder is gone, still registered
            if _under_by_identity(folder, identity) is not False:
                return True
    return False


def _clear_dead_ref_locks(where: str, said: str, tried: set) -> int:
    """Remove each dead ref lock that git's output `said` names in the clone of `where`, and say so on stderr. -> the count
    removed. `tried` holds the paths this call has tried, a failed remove too, so none is tried twice. Any failed read keeps the lock.
    Only an ordinary clone is covered (a `.git` whose parent is a listed checkout): a submodule or a separate git folder
    lists its git folder, not the working folder, so a git at work there would go unseen."""
    cleared = 0
    try:
        common = git_common_dir(where)
        checkouts = clone_checkouts(where)
        if not common or checkouts is None or os.path.basename(common) != ".git":
            return 0
        parent = _path_identity(os.path.dirname(common))
        if parent is None or parent not in map(_path_identity, checkouts):
            return 0
        processes = None
        for named in dict.fromkeys(_REF_LOCK_NAMED.findall(said)):
            path = os.path.abspath(os.path.join(where, named))
            seen = None if path in tried else _dead_lock_stat(common, path)
            if seen is None:
                continue
            if processes is None:
                processes = git_processes()
                if processes is None:
                    break
            if _may_be_held(processes, [common, *checkouts], seen.st_mtime):
                continue
            now = _dead_lock_stat(common, path)  # read again: another run may have cleared it, and a new git made one
            if now is None or (now.st_ino, now.st_mtime_ns) != (seen.st_ino, seen.st_mtime_ns):
                continue
            tried.add(path)
            try:
                os.remove(path)
            except OSError:
                continue
            cleared += 1
            sys.stderr.write("ref-lock: cleared %s (empty, %d min old)\n" % (path, (time.time() - now.st_mtime) // 60))
    except Exception:
        pass  # a failed read keeps the lock: the fetch's own failure is what the caller reads
    return cleared


# Flags that keep the fetch to tracking refs only: no tags, no FETCH_HEAD, no background gc. All three need git 2.29.
_FETCH_QUIET_FLAGS = ("--no-tags", "--no-write-fetch-head", "--no-auto-maintenance")
_GIT_USAGE_EXIT = 129


def fetch_remote(where: str, remote: str, timeout=None, prune: bool = False, hang=None, branches=()) -> bool:
    """True when `git fetch --quiet <remote>` ran in `where` and succeeded: the remote's tracking refs now match the
    remote. The fetch writes tracking refs only (no tags, no FETCH_HEAD, no gc). A git older than 2.29 refuses those
    flags with a usage error, and the fetch then runs once more without them. A prompt is switched off, so a remote that
    wants a login fails at once, not at a stop. `prune` also deletes the tracking refs of branches the remote no
    longer has (`--prune`), for a caller that must not trust a ref the remote dropped. A refused, failed or stopped
    fetch is False. `timeout` and `hang` are `_git`'s. `branches` names the only branches to fetch; none named fetches
    what the remote is configured for."""
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never")
    for flags in (_FETCH_QUIET_FLAGS, ()):
        done = _git(where, "fetch", "--quiet", *(("--prune",) if prune else ()), *flags, remote, *branches, env=env, timeout=timeout, hang=hang)
        if done is None:
            return False
        if done.returncode != _GIT_USAGE_EXIT:
            return done.returncode == 0
    return False


def _ls_remote(where: str, remote: str, *refs):
    """(sha, ref) of each live branch of `remote`, those of `refs` when any is named; None when the read failed."""
    done = _git(where, "ls-remote", "--heads", remote, *refs, env=dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never"))
    if done is None or done.returncode != 0:
        return None
    return [(fields[0], fields[1]) for fields in (line.split() for line in done.stdout.splitlines()) if len(fields) == 2]


def ls_remote_heads(where: str, remote: str):
    """The branch-head shas of `remote`'s live branches (`git ls-remote --heads <remote>`), read in `where`; the clone
    need not hold them. None when the read failed or was stopped, so a caller can tell an empty remote from no answer. A
    prompt is switched off, as in `fetch_remote`. The read takes `_git`'s default bound."""
    found = _ls_remote(where, remote)
    return None if found is None else [sha for sha, _ref in found]


def ls_remote_branches(where: str, remote: str, names):
    """{branch: head sha} of those of `names` that `remote` has, from one `git ls-remote`; None as in
    `ls_remote_heads`."""
    found = _ls_remote(where, remote, *("refs/heads/" + name for name in names))
    if found is None:
        return None
    return {ref[len("refs/heads/"):]: sha for sha, ref in found if ref.startswith("refs/heads/")}


def held_commits(where: str, shas):
    """The shas of `shas` that the clone in `where` holds as commits, in order (one `git cat-file --batch-check`).
    A failed read gives none."""
    if not shas:
        return []
    done = _git(where, "cat-file", "--batch-check", stdin="".join(sha + "\n" for sha in shas))
    if done is None or done.returncode != 0:
        return []
    held = []
    for sha, line in zip(shas, done.stdout.splitlines()):
        if line.split()[1:2] == ["commit"]:
            held.append(sha)
    return held


def is_worktree(where: str):
    """True in a linked worktree, False in an ordinary checkout, None when unknown.

    A worktree is the tree whose git directory differs from the repository's common git directory.
    On this machine an ordinary checkout answers `.git` to both questions, while a linked
    worktree answers `<repo>/.git/worktrees/<name>` and `<repo>/.git`.
    """
    if not where or not os.path.isdir(where):
        return None
    top = _git(where, "rev-parse", "--show-toplevel")
    if top is None or top.returncode != 0 or not top.stdout.strip():
        return None
    root = top.stdout.strip()
    answer = _git(root, "rev-parse", "--git-dir", "--git-common-dir")
    if answer is None or answer.returncode != 0:
        return None
    lines = answer.stdout.splitlines()
    if len(lines) < 2:
        return None
    own = os.path.normcase(os.path.realpath(os.path.join(root, lines[0].strip())))
    common = os.path.normcase(os.path.realpath(os.path.join(root, lines[1].strip())))
    return own != common


# The common-directory answers of ONE guard call, keyed by the resolved start path. None means off: the janitor, the
# merge tool and the lints import this file too, run long, and delete worktrees, so they never memoize. Only the guard's
# `main()` turns it on (`memo_common_dir`), for its own one-call process, so a cwd or clone change between calls
# cannot serve a stale value.
_common_dir_memo = None


def memo_common_dir():
    """Turn on the per-process memo of `_common_dir` answers. The guard's `main()` calls it once per hook process."""
    global _common_dir_memo
    if _common_dir_memo is None:
        _common_dir_memo = {}


def _common_dir(where: str):
    """`_read_common_dir` through the guard's per-call memo, when the guard turned it on. Only a read that answered is
    kept, so a git that failed once is asked again."""
    memo = _common_dir_memo
    if memo is None or not where:
        return _read_common_dir(where)
    try:
        key = os.path.normcase(os.path.realpath(where))
    except Exception:
        return _read_common_dir(where)
    if key not in memo:
        found = _read_common_dir(where)
        if not found:
            return found
        memo[key] = found
    return memo[key]


# Git environment variables that move the git directory, the tree or the common directory. With one set, the files below
# are not the answer, so the reader asks git. GIT_CEILING_DIRECTORIES stops git's search above a folder, and
# GIT_OBJECT_DIRECTORY moves the object store that git checks, so with either set git can refuse what the files accept.
_GIT_LOCATION_ENV = ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_CEILING_DIRECTORIES", "GIT_OBJECT_DIRECTORY")
# Config keys that make a checkout's layout something the files do not give: core.bare true (a bare clone), core.worktree
# set (a tree elsewhere), extensions.worktreeConfig true (a per-worktree config that can set either), and
# extensions.refstorage set to anything but files (reftable keeps HEAD out of its HEAD file, which holds a stub).
# Section -> key.
_CONFIG_NOT_BY_FILE = {"core": ("bare", "worktree"), "extensions": ("worktreeconfig", "refstorage")}
_CONFIG_TRUE = ("", "true", "yes", "on", "1")  # a key with no `=` is true in git config


def _first_line(path: str) -> str:
    with open(path, encoding="utf-8") as handle:
        return handle.readline(4096).strip()


def checkout_git_dir(top: str):
    """The git directory the `.git` entry of checkout top TOP names, with no git start: the folder itself, or what a
    `gitdir: <path>` file points at. None for another file; OSError or UnicodeDecodeError when it cannot be read."""
    dot = os.path.join(top, ".git")
    if os.path.isdir(dot):
        return dot
    first = _first_line(dot)
    if not first.startswith("gitdir: "):
        return None  # git wants `gitdir:` and a space; `gitdir:<path>` is not a gitfile
    return os.path.join(top, first[len("gitdir: "):].strip())


def _section_header(line: str):
    """Split a config header line into (lowercased section name, the text after its `]`), or None when the header is
    malformed (no closing `]`, or no section name, as in `[ ]` and `[`). A `]` inside a quoted subsection does not close it."""
    in_quote = False
    index = 1
    while index < len(line):
        char = line[index]
        if in_quote and char == "\\":
            index += 1
        elif char == '"':
            in_quote = not in_quote
        elif char == "]" and not in_quote:
            names = line[1:index].split(None, 1)
            if not names:
                return None
            return names[0].lower(), line[index + 1:].strip()
        index += 1
    return None


def _config_keys(path: str, missing_ok: bool = False):
    """The set of layout keys the config file PATH sets: "bare" when core.bare is true, "worktree" for any core.worktree,
    "worktreeconfig" when extensions.worktreeConfig is true, "refstorage" when extensions.refstorage is not files. A
    `bare = false` line, which `git init` writes, is not one.
    A key written after the `]` of a header line (`[core] bare = true`) counts as on its own line.
    None when the file cannot be read or has a malformed section header; a file that is not there reads as empty when
    MISSING_OK. One file read, no git."""
    try:
        with open(path, encoding="utf-8") as handle:
            lines = handle.read(1 << 20).splitlines()
    except FileNotFoundError:
        return set() if missing_ok else None
    except (OSError, UnicodeDecodeError):
        return None
    found = set()
    section = ""
    for line in lines:
        line = line.strip()
        if line.startswith("["):
            header = _section_header(line)
            if header is None:
                return None  # git refuses this config: the files do not answer
            section, line = header
        key, _equals, value = line.partition("=")
        key = key.strip().lower()
        if key in _CONFIG_NOT_BY_FILE.get(section, ()):
            word = value.split("#")[0].split(";")[0].strip().strip('"').lower()
            if key == "worktree" or (word != "files" if key == "refstorage" else word in _CONFIG_TRUE):
                found.add(key)
    return found


def _config_names_other_layout(common: str, git_dir: str) -> bool:
    """True when the files do not give the layout: COMMON's config sets core.bare true or core.worktree, or cannot be read;
    or it sets extensions.worktreeConfig true and the checkout's own `config.worktree` (GIT_DIR/config.worktree: a linked
    worktree's gitdir, or the common directory for the primary) sets core.bare true or core.worktree, or cannot be read.
    A missing `config.worktree` is an empty one."""
    keys = _config_keys(os.path.join(common, "config"))
    if keys is None or keys & {"bare", "worktree"}:
        return True
    if "worktreeconfig" in keys:
        own = _config_keys(os.path.join(git_dir, "config.worktree"), missing_ok=True)
        return own is None or bool(own & {"bare", "worktree"})
    return False


def _is_hex_id(text: str) -> bool:
    """True when TEXT is a full object id: 40 (sha1) or 64 (sha256) lowercase hex digits."""
    return len(text) in (40, 64) and all(char in "0123456789abcdef" for char in text)


def _head_ok(git_dir: str) -> bool:
    """True when GIT_DIR/HEAD is what git accepts as a HEAD: `ref: <name>`, or a full hex object id (a detached HEAD)."""
    try:
        head = _first_line(os.path.join(git_dir, "HEAD"))
    except (OSError, UnicodeDecodeError):
        return False
    return head.startswith("ref: ") or _is_hex_id(head)


def _is_git_dir(path: str) -> bool:
    """True when PATH holds what makes a folder a git directory: a valid HEAD file (`_head_ok`), an `objects` folder and a
    `refs` folder. A stub `.git` folder with only a config, or with an empty HEAD, is not one."""
    return _head_ok(path) and os.path.isdir(os.path.join(path, "objects")) and os.path.isdir(os.path.join(path, "refs"))


def _common_dir_from_files(where: str):
    """The realpath'd git common directory of the checkout that holds `where`, read from files alone, or None when the
    files do not answer and git must be asked (the caller falls back; None here is never "no repo"). No git is spawned.

    The checkout top is the nearest folder at or above `where` with a `.git` entry. A `.git` folder is the git
    directory; a `.git` file names it as `gitdir: <path>` (relative to the top, or a drive form), and that directory's
    `commondir` file names the common one, relative to it (no file: the git directory is its own common one). The
    common directory must be a real git directory (`_is_git_dir`). A stub `.git` folder, a folder that is itself a git
    directory (a bare repository) and any layout the files do not give fall back to git. Kept apart from
    guard_checkout._git_common_dir: that one reads a known checkout root for the guard, checks no config, and answers ''
    where this answers None. It predates this reader and stays."""
    if any(os.environ.get(name) for name in _GIT_LOCATION_ENV) or not os.path.isdir(where):
        return None
    try:
        folder = os.path.realpath(where)
        if ".git" in folder.replace("\\", "/").split("/"):
            return None  # inside a git directory: git has no toplevel there
        while not os.path.exists(os.path.join(folder, ".git")):
            if _is_git_dir(folder):
                return None  # a bare repository, or inside one: the outer .git is not its answer
            parent = os.path.dirname(folder)
            if parent == folder:
                return None  # no checkout above: a bare repository or no repository, git tells which
            folder = parent
        git_dir = checkout_git_dir(folder)
        if git_dir is None or not os.path.isdir(git_dir) or not _head_ok(git_dir):
            return None  # a linked worktree's admin folder with no valid HEAD: git refuses it
        common = git_dir
        try:
            common = os.path.join(git_dir, _first_line(os.path.join(git_dir, "commondir")))
        except FileNotFoundError:
            pass  # no commondir: the git directory is its own common one
        except OSError:
            return None  # a commondir that cannot be read (a folder, no access): git decides
        common = os.path.realpath(common)
        if not _is_git_dir(common) or _config_names_other_layout(common, os.path.realpath(git_dir)):
            return None
        return common
    except Exception:
        return None  # any failure reading the files falls back to git; a raise here would fail the guard open


def _in_no_checkout(where: str) -> bool:
    """True when no folder at or above `where` holds a `.git` entry and no git location variable is set, so a git read
    there can only say that it is in no checkout."""
    if any(os.environ.get(name) for name in _GIT_LOCATION_ENV):
        return False
    try:
        folder = os.path.realpath(where)
        while not os.path.exists(os.path.join(folder, ".git")):
            parent = os.path.dirname(folder)
            if parent == folder:
                return True
            folder = parent
    except Exception:
        pass  # unread: the read keeps its default bound
    return False


def _read_common_dir(where: str):
    """Return the absolute, realpath'd git COMMON directory for `where`, or None when it could
    not be read. The checkout's files give it with no git start (`_common_dir_from_files`). Where they do not, git
    answers: `git rev-parse --show-toplevel` answers `where` itself when `where` sits inside
    an ordinary checkout, but it answers the WORKTREE's own path when `where` sits inside a
    linked worktree. `git rev-parse --git-common-dir` names the ONE `.git` directory every
    worktree of a clone shares. Two `_git` calls, on purpose: the toplevel, then
    `--git-common-dir` run FROM that toplevel.

    The one read `primary_checkout` and `git_common_dir` both build on, so the two never drift
    apart (CLAUDE.md, "building-allow-list-is-the-constant").
    """
    by_file = _common_dir_from_files(where)
    if by_file:
        return by_file
    # In no checkout the read is capped on pipes: the hang stop writes temp files, and an agent's allowed MCP call writes
    # no file (decision agent-no-remote-tools, Cost).
    cap = {"timeout": 10} if _in_no_checkout(where) else {}  # time-pinned-ok: main's cap, on a read that only says no
    top = _git(where, "rev-parse", "--show-toplevel", **cap)
    if top is None or top.returncode != 0:
        return None
    toplevel = top.stdout.strip()
    if not toplevel:
        return None
    common = _git(toplevel, "rev-parse", "--git-common-dir")
    if common is None or common.returncode != 0:
        return None
    common_dir = common.stdout.strip()
    if not common_dir:
        return None
    try:
        return os.path.realpath(os.path.join(toplevel, common_dir))
    except Exception:
        return None


def primary_checkout(where: str):
    """Return the PRIMARY checkout that `where` belongs to, or None when it could not be read.

    The common directory's parent (`dirname`) is always the primary checkout, ordinary checkout
    or linked worktree alike.

    The one read for callers that name a remedy (`janitor/install_launchd.py`) or sweep the right
    repository (`janitor/session_end_sweep.py`) (CLAUDE.md, "building-allow-list-is-the-constant").
    """
    common_dir = _common_dir(where)
    if not common_dir:
        return None
    primary = os.path.dirname(common_dir)
    if not primary or not os.path.isdir(primary):
        return None
    return primary


def git_common_dir(where: str):
    """Return the absolute git common directory for `where`, or None when it could not be read.

    This is the directory every worktree of the clone shares, so a record written here survives
    the removal of any one worktree. See `agent_home_record_path`.
    """
    return _common_dir(where)


def _has_git_above(where: str) -> bool:
    """True when `where` or a folder above it holds a `.git` entry. A stat walk, no git spawn, so a
    call outside every repository spends no git read. `GIT_DIR` set in the environment counts."""
    if os.environ.get("GIT_DIR"):
        return True
    folder = os.path.realpath(where)
    while True:
        if os.path.exists(os.path.join(folder, ".git")):
            return True
        parent = os.path.dirname(folder)
        if parent == folder:
            return False
        folder = parent


# A branch name git refuses (control or space characters, ~ ^ : ? * [ \, "..", "@{", "//", a leading or trailing "/" or ".",
# a ".lock" end, a component that starts with "."): a HEAD that names one is not a branch to read from a file.
_BAD_BRANCH_NAME = re.compile(r"[\x00-\x20\x7f~^:?*\[\\]|\.\.|@\{|//|^[/.]|[/.]$|/\.|\.lock(/|$)|^@$")
_HEAD_UNREAD = object()  # `_head_branch` found no HEAD it can read as git does


def _head_branch(git_dir: str, common: str):
    """The branch ref `refs/heads/<name>` that GIT_DIR/HEAD names, None for a detached HEAD (a full hex id), or
    `_HEAD_UNREAD` for any other HEAD (a ref outside refs/heads, a stub, an odd file), where git must say. COMMON is the
    common directory that holds the branch refs. A HEAD file of more than one line is unread: git lists no branch for it.
    A branch whose loose ref file is itself a symref (`ref: ...`) is unread: git lists the branch it points at, and
    following it by hand would copy git's resolution. Symrefs are always loose, so packed-refs needs no check."""
    with open(os.path.join(git_dir, "HEAD"), encoding="utf-8") as handle:
        text = handle.read(4097).strip()
    if "\n" in text or len(text) > 4096:
        return _HEAD_UNREAD
    if _is_hex_id(text):
        return None
    name = text[len("ref: refs/heads/"):] if text.startswith("ref: refs/heads/") else ""
    if not name or _BAD_BRANCH_NAME.search(name):
        return _HEAD_UNREAD
    try:
        with open(os.path.join(common, "refs", "heads", *name.split("/")), encoding="utf-8") as handle:
            if handle.read(4).startswith("ref:"):
                return _HEAD_UNREAD
    except FileNotFoundError:
        pass  # packed or unborn: no loose file to be a symref
    return "refs/heads/" + name


def _ref_from_files(common: str, ref: str):
    """The full object id of REF, from its loose file or else packed-refs, or None when neither gives one."""
    try:
        text = _first_line(os.path.join(common, *ref.split("/")))
    except FileNotFoundError:
        text = ""
        try:
            with open(os.path.join(common, "packed-refs"), encoding="utf-8") as handle:
                for line in handle:
                    sha, _space, name = line.strip().partition(" ")
                    if name == ref:
                        text = sha
                        break
        except FileNotFoundError:
            pass
    return text if _is_hex_id(text) else None


def ref_from_files(top: str, ref: str):
    """The commit REF names in TOP's clone, read from its loose file or packed-refs, or None. No git is spawned."""
    try:
        common = _common_dir_from_files(top)
        return None if common is None else _ref_from_files(common, ref)
    except Exception:
        return None  # an unread file is no answer, never a wrong one


def ref_absent(top: str, ref: str) -> bool:
    """True when the files show that TOP's clone holds no REF. False when it holds one, or only git can tell. No git is
    spawned."""
    try:
        common = _common_dir_from_files(top)
        keys = None if common is None else _config_keys(os.path.join(common, "config"))
        if keys is None or "refstorage" in keys or os.path.exists(os.path.join(common, *ref.split("/"))):
            return False
        return _ref_from_files(common, ref) is None
    except Exception:
        return False


def tips_from_files(top: str, ref: str):
    """(the commit of TOP's branch, the commit of REF), read from files alone, or None: a detached or unborn HEAD, no
    REF, or a layout or file that only git can read. No git is spawned."""
    try:
        common = _common_dir_from_files(top)
        keys = None if common is None else _config_keys(os.path.join(common, "config"))
        if keys is None or "refstorage" in keys:
            return None
        branch = _head_branch(checkout_git_dir(top), common)
        if branch is None or branch is _HEAD_UNREAD:
            return None
        tips = _ref_from_files(common, branch), _ref_from_files(common, ref)
        return None if None in tips else tips
    except Exception:
        return None  # an unread file is no answer, never a wrong one


def loose_descends(top: str, tip: str, base: str) -> bool:
    """True when BASE is TIP or an ancestor of it, as the loose commit files show: the commits made in this clone since
    BASE. False means "not shown", never "not an ancestor": a packed commit is not read, so the walk ends where the loose
    files do (git's gc keeps them few). No git is spawned."""
    try:
        common = _common_dir_from_files(top)
        waiting, seen = [tip], set()
        while waiting:
            sha = waiting.pop()
            if sha == base:
                return True
            if sha in seen:
                continue
            seen.add(sha)
            try:
                with open(os.path.join(common, "objects", sha[:2], sha[2:]), "rb") as handle:
                    body = zlib.decompress(handle.read(1 << 16))
            except FileNotFoundError:
                continue
            header = body.partition(b"\0")[2].partition(b"\n\n")[0]
            waiting.extend(line[len(b"parent "):].decode("ascii") for line in header.split(b"\n")
                           if line.startswith(b"parent "))
    except Exception:
        pass  # unread: not shown
    return False


def _linked_root(admin: str):
    """The root of the linked worktree whose admin folder is ADMIN, from its `gitdir` file (the path of that worktree's
    `.git` file), or None when the file does not give one as git reads it: empty, several lines, relative, or a path that
    does not end in `/.git` (git then answers the cwd). Trailing whitespace and CRLF go, as git trims them."""
    with open(os.path.join(admin, "gitdir"), encoding="utf-8") as handle:
        text = handle.read(8192).rstrip()
    root = text[:-len("/.git")] if text.endswith("/.git") else ""
    return root if root and "\n" not in text and os.path.isabs(root) else None


def _worktrees_from_files(where: str):
    """`clone_worktrees` read from files alone, or None when the files do not give git's answer and git must be asked.
    No git is spawned. The common directory comes from `_common_dir_from_files`, which already falls back for a git
    location variable (`_GIT_LOCATION_ENV`), a bare repository and core.worktree. Here a common directory not named
    `.git`, a reftable repository, and a `config.worktree` of any checkout that sets core.bare or core.worktree also
    fall back, as does a linked worktree whose `gitdir` file or HEAD the files do not give. A prunable worktree (its
    folder deleted) stays in the list, as in git's. Primary first, then the linked worktrees by name."""
    try:
        common = _common_dir_from_files(where)
        if not common or os.path.basename(common) != ".git":
            return None  # git names the primary as the common directory minus `/.git`
        keys = _config_keys(os.path.join(common, "config"))
        if keys is None or "refstorage" in keys:
            return None
        folder = os.path.join(common, "worktrees")
        admins = [os.path.join(folder, name) for name in sorted(os.listdir(folder))] if os.path.isdir(folder) else []
        if any(_config_names_other_layout(common, git_dir) for git_dir in [common] + admins):
            return None
        pairs = [(os.path.dirname(common), _head_branch(common, common))]
        for admin in admins:
            pairs.append((_linked_root(admin), _head_branch(admin, common)))
        if any(root is None or branch is _HEAD_UNREAD for root, branch in pairs):
            return None
        return [(os.path.realpath(root), branch) for root, branch in pairs]
    except Exception:
        return None  # any failure reading the files falls back to git


def clone_worktrees(where: str):
    """Return [(root, branch ref)] for every checkout of the clone that `where` sits in, the primary
    and each linked worktree, roots realpath'd. The ref is `refs/heads/<name>`, or None for a
    detached HEAD. [] when no `.git` sits at or above `where`, with no git call: there is no clone
    to list. The files give the list with no git start (`_worktrees_from_files`). Where they do not,
    one `git worktree list` call answers, and None when git gives no answer (no git, a git too old
    for `-z`) or lists nothing. A bare entry has no tree and is left out."""
    if not where or not os.path.isdir(where) or not _has_git_above(where):
        return []
    by_file = _worktrees_from_files(where)
    if by_file:
        return by_file
    answer = _git(where, "worktree", "list", "--porcelain", "-z")
    if answer is None or answer.returncode != 0:
        return None
    entries = []
    for field in answer.stdout.split("\0"):
        if field.startswith("worktree "):
            entries.append([field[len("worktree "):], None])
        elif field.startswith("branch ") and entries:
            entries[-1][1] = field[len("branch "):]
        elif field == "bare" and entries:
            entries.pop()
    try:
        return [(os.path.realpath(root), branch) for root, branch in entries if root] or None
    except Exception:
        return None


def clone_checkouts(where: str):
    """Return the root of every checkout of the clone that `where` sits in, realpath'd, or None
    when `clone_worktrees` has no answer."""
    found = clone_worktrees(where)
    return [root for root, _branch in found] if found else None


def _inside_work_tree(where: str):
    """True inside a git working tree, False when git says this is no git tree, None when git
    gives no answer at all (git missing, a timeout, a crash).
    """
    if not where:
        return False
    answer = _git(where, "rev-parse", "--is-inside-work-tree")
    if answer is None:
        return None
    if answer.returncode == 0:
        return answer.stdout.strip() == "true"
    return False


def porcelain(where: str, pathspecs=(), ignored: bool = False):
    """Return the lines of `git status --porcelain`, or None when it cannot be read."""
    args = ["--no-optional-locks", "status", "--porcelain"]  # a read must not refresh (rewrite) the index
    if ignored:
        args.append("--ignored")
    if pathspecs:
        args.append("--")
        args.extend(pathspecs)
    answer = _git(where, *args)
    if answer is None or answer.returncode != 0:
        return None
    return [line for line in answer.stdout.splitlines() if line.strip()]


def stash_stack(where: str):
    """Return the lines of `git stash list`, or None when it cannot be read."""
    answer = _git(where, "stash", "list")
    if answer is None or answer.returncode != 0:
        return None
    return [line for line in answer.stdout.splitlines() if line.strip()]


# ------------------------------------------------------------------ a branch's only copy
#
# `git branch -d/-D <name>` throws away a branch pointer. The FILES never move, so this is not a
# working-tree read at all: the subject is the WORK the branch names, and the question is whether
# that work exists anywhere else.
#
# Resolve the base in this order: `origin/HEAD` when it resolves, then `origin/main`, `origin/master`,
# local `main`, local `master`. None answering is UNREADABLE, never a silent pass and never a silent deny:
# a repository with no default branch this rule can find is one this rule cannot judge.
#
# THREE TESTS, ANY ONE PASSING PROVES THE WORK SURVIVES the branch:
#   ancestor       `git merge-base --is-ancestor <branch> <base>`. The branch's tip is already
#                  reachable from the base, commit id for commit id.
#   cherry-empty   `git cherry <base> <branch>` prints a `+` for every commit NOT already on the
#                  base by PATCH id, so no `+` line means every commit's content is already
#                  there, even after a rebase changed every commit id.
#   remote-contains a remote-tracking ref's history already contains the branch's tip, so a
#                  clone elsewhere holds the same commit.
# Any one of the three failing to ANSWER (not "false", but "git could not tell") makes the whole
# read unreadable, because a read that skipped a test it could not run is a guess, not a proof.
def read_default_base(where: str, remote: str = "origin"):
    """Return (short ref name, `<remote>/HEAD`'s short name), each None when git does not answer.

    The order is `<remote>/HEAD` when it resolves, then `<remote>/main`, then
    `<remote>/master`, then local `main`, then local `master`. The first that resolves wins; the
    rest are never tried. A dangling `<remote>/HEAD` falls through. The second value is the name
    the symbolic ref holds, even when that branch does not verify or a later read failed; it is ""
    when the ref is unset. A name is None when git could not run: unreadable, never "does not
    exist". The push guard reads the PUSHED remote here; the branch-delete rule and the sweep
    read `origin`.
    """
    candidates = [remote + "/main", remote + "/master", "main", "master"]
    # No --short: a local branch or tag named `<remote>/<default>` makes git print the ambiguous
    # `remotes/<remote>/<default>`. The full ref strips to the name with no such ambiguity.
    named = _git(where, "symbolic-ref", "-q", "refs/remotes/" + remote + "/HEAD")
    if named is None:  # git could not run: unreadable
        return None, None
    full_head = named.stdout.strip() if named.returncode == 0 else ""
    head = full_head.removeprefix("refs/remotes/")
    if head == full_head or not head.startswith(remote + "/"):
        head = ""
    if head:
        candidates.insert(0, head)
    for name in candidates:
        full = ("refs/remotes/" if name.startswith(remote + "/") else "refs/heads/") + name
        live = _git(where, "rev-parse", "--verify", "--quiet", full + "^{commit}")
        if live is None:  # git could not run: unreadable, never "does not exist"
            return None, head
        if live.returncode == 0:
            return name, head
    return None, head


def resolve_default_base(where: str, remote: str = "origin"):
    """The short ref name of the default branch, or None when none answers (`read_default_base`)."""
    return read_default_base(where, remote)[0]


def last_commit_epoch(where: str, pathspec: str):
    """The commit time, in epoch seconds, of the newest commit that touches `pathspec` on any local
    branch, any remote-tracking branch or HEAD. One `git log -1` call, and no read of the default
    branch: a commit pushed to any branch counts. None when git does not answer, or when no such
    commit exists (an unknown file): the caller cannot tell the two apart and fails open."""
    answer = _git(where, "log", "-1", "--format=%ct", "--branches", "--remotes", "HEAD", "--", pathspec)
    if answer is None or answer.returncode != 0:
        return None
    try:
        return int(answer.stdout.strip())
    except ValueError:
        return None


# The repo's layout extras file, from its root. lint/layout.json "extras" holds the same path; the guard reads this
# literal so a lane create_session reads one file, not the layout file too.
LAYOUT_EXTRAS = (".claude", "layout-extras.json")
_READ_EXTRAS = object()


def origin_slug(url):
    """`owner/name` from the last two segments of an origin URL's path, `.git` and a trailing slash stripped, or None.
    The host is never read: the cloud proxy serves `http://local_proxy@127.0.0.1:<port>/git/<owner>/<name>`.
    `scheme://host[:port]/path` keeps the path; scp `user@host:path` (a colon before the first slash) keeps what
    follows the colon; a POSIX path with no scheme is the path itself."""
    if not isinstance(url, str):
        return None
    url = url.strip().replace("\\", "/")  # a Windows path (`D:\\a\\owner\\name.git`) is a path, not an scp `host:path`
    if "://" in url:
        path = url.split("://", 1)[1].partition("/")[2]
    elif len(url) > 2 and url[0].isalpha() and url[1] == ":" and url[2] == "/":  # a drive letter, not an scp host
        path = url[2:]
    elif ":" in url.partition("/")[0]:
        path = url.partition(":")[2]
    else:
        path = url
    segments = [part for part in path.split("/") if part]  # an empty part, as from a trailing slash, is dropped
    if len(segments) < 2:
        return None
    owner, name = segments[-2], segments[-1]
    if name.endswith(".git"):
        name = name[:-4]
    return "%s/%s" % (owner, name) if owner and name else None


@functools.lru_cache(maxsize=None)
def checkout_repo(root):
    """github_repo(root), read once per process. A guard process judges one call, and the lane hits block
    may ask for the calling checkout's repo more than once, so a second ask starts no second git."""
    return github_repo(root)


def github_repo(root, extras=_READ_EXTRAS, hang=None, failed=None):
    """The `owner/name` of the GitHub repo of the checkout at `root`, as written, or None. A string under the extras'
    "github" key wins; else the origin is read and parsed (`origin_slug`). The roadmap build passes the extras it
    already found; the guard passes none, so this reads the "roadmap" object of `root`'s layout extras file: one
    file read. The origin costs one git start, and only when the extras name no repo. `hang` goes to that read (`_git`).
    `failed`, a list, gets True when that read failed, so a caller can tell it from an origin that is not GitHub's."""
    if extras is _READ_EXTRAS:
        try:
            with open(os.path.join(root, *LAYOUT_EXTRAS), encoding="utf-8") as handle:
                extras = json.load(handle).get("roadmap")
        except Exception:  # no file, or one that does not parse: the origin decides
            extras = None
    if isinstance(extras, dict) and isinstance(extras.get("github"), str):
        return extras["github"]
    done = _git(str(root), "remote", "get-url", "origin", **({"hang": hang} if hang is not None else {}))
    if done is None or done.returncode != 0:
        if failed is not None:
            failed.append(True)
        return None
    return origin_slug(done.stdout)


def is_shallow(where: str, **read):
    """True in a shallow clone, False in a full one, None when git could not tell. The one home of the
    shallow probe: a shallow clone cuts history, so an ancestry exit 1 there proves nothing. `read` goes to `_git`
    (`timeout`, `why`, `hang`)."""
    answer = _git(where, "rev-parse", "--is-shallow-repository", **read)
    if answer is None or answer.returncode != 0:
        return None
    text = answer.stdout.strip()
    return True if text == "true" else False if text == "false" else None


def branch_ancestry(where: str, base: str, branch: str, timeout=None, hang=None):
    """(answer, cause): `answer` is True when `branch`'s tip is already reachable from `base`, False when it plainly is
    not, None when the question could not be answered. `cause` is "" for True and False. For None it is one plain phrase:
    the cap a read hit ("timed out after N s"; the shallow probe says "the shallow
    check timed out after N s"), a hang the stop ended, a git that did not run ("git could not start: <exception name>"), git's own exit
    ("git exited <rc>: <git's `fatal:` line, else its first stderr line>", with a shallow clone's hint when the clone is
    shallow), a shallow clone that cut the history, or a shallow check that did not answer.

    `--is-ancestor` exits 1 both for "not an ancestor" and for a shallow clone that cut the history
    between the two, so a shallow clone's exit 1 is unknown, never False. The shallow probe runs only
    on that exit or on an exit 128, so an ancestor answer costs no extra process. A probe that fails is unknown too.
    `timeout` and `hang` bound each of the two reads (see _git); with neither, each takes `_git`'s default bound, and runs uncapped where there is none.
    The helper never fetches: guards call it, and a read must not change the clone."""
    raised = []
    read = {"timeout": timeout, "why": raised, "capped": False, **({"hang": hang} if hang is not None else {})}
    answer = _git(where, "merge-base", "--is-ancestor", branch, base, **read)
    if answer is None:
        if raised and isinstance(raised[0], subprocess.TimeoutExpired):
            return None, "timed out after %g s" % raised[0].timeout
        if raised and isinstance(raised[0], Hung):
            return None, str(raised[0])
        return None, ("git could not start: " + type(raised[0]).__name__) if raised else "git could not start"
    if answer.returncode == 0:
        return True, ""
    if answer.returncode == 1:
        shallow = is_shallow(where, **read)
        if shallow is False:
            return False, ""
        if shallow is True:
            return None, "a shallow clone: run `git fetch --unshallow`"
        if raised and isinstance(raised[0], subprocess.TimeoutExpired):
            return None, "the shallow check timed out after %g s" % raised[0].timeout
        if raised and isinstance(raised[0], Hung):
            return None, "the shallow check " + str(raised[0])
        return None, "the shallow check did not answer"
    lines = (answer.stderr or "").strip().splitlines()
    fatal = [line for line in lines if line.startswith("fatal:")]
    said = (fatal or lines)[:1]
    cause = "git exited %d%s" % (answer.returncode, ": " + said[0].strip() if said else "")
    if answer.returncode == 128 and is_shallow(where, **read) is True:  # a shallow clone's missing history exits 128
        cause += " (a shallow clone: run `git fetch --unshallow`)"
    return None, cause


def branch_is_ancestor(where: str, base: str, branch: str, timeout=None, hang=None):
    """True when `branch`'s tip is already reachable from `base`, False when it plainly is not,
    None when the question could not be answered (an unresolvable revision, a git that would not
    run, or a shallow clone). branch_ancestry says which. `timeout` and `hang` are passed on."""
    return branch_ancestry(where, base, branch, timeout=timeout, hang=hang)[0]


def origin_base(where: str, typed: str, hang=None):
    """(branch, said) for a base a person typed to a command (`bin/cheap-lints`, `bin/ci-job --base`, `bin/ste-changed`).
    Only an `origin/` prefix is dropped. `branch` is "main" or a branch of origin, as typed, and `said` is "". A commit id
    on origin/main gives "main", and `said` is the one line the command prints. Else `branch` is None and `said` says why:
    a read that failed is named, never guessed. `hang` stops each git read on a hang (see _git). No fetch."""
    name = typed.removeprefix("origin/")
    if name == "main":  # no read: a checkout with no origin/main keeps main
        return name, ""
    read = {"timeout": None, "hang": hang}
    ref = _git(where, "show-ref", "--verify", "--quiet", "refs/remotes/origin/" + name, **read)
    if ref is None or ref.returncode not in (0, 1):
        return None, "the branches of origin could not be read"
    if ref.returncode == 0:
        return name, ""
    missing = "it is no branch of origin and no commit on origin/main"
    if not re.fullmatch("[0-9a-fA-F]{4,64}", name):
        return None, missing
    commit = _git(where, "rev-parse", "--verify", "--quiet", name + "^{commit}", **read)
    if commit is None or commit.returncode not in (0, 1):
        return None, "the commit %s could not be read" % name
    sha = commit.stdout.strip()
    if not sha.startswith(name.lower()):  # no such commit, or a local ref whose name looks like an id
        return None, missing
    on_main, cause = branch_ancestry(where, "refs/remotes/origin/main", sha, hang=hang)
    if on_main is None:
        return None, "whether it is on origin/main is not read: " + cause
    if not on_main:
        return None, missing
    return "main", "base %s is a commit on origin/main: comparing with origin/main" % name


def branch_cherry_empty(where: str, base: str, branch: str):
    """True when `git cherry <base> <branch>` prints no `+` line: every commit's PATCH already
    sits on the base, even one a rebase or a cherry-pick gave a new commit id. None when the
    read failed."""
    answer = _git(where, "cherry", base, branch)
    if answer is None or answer.returncode != 0:
        return None
    return not any(line.startswith("+") for line in answer.stdout.splitlines())


def branch_on_remote(where: str, branch: str):
    """True when some remote-tracking ref's history already contains `branch`'s tip, False when
    none does, None when the read failed."""
    answer = _git(
        where, "for-each-ref", "--contains", branch, "--format=%(refname)", "refs/remotes"
    )
    if answer is None or answer.returncode != 0:
        return None
    return bool(answer.stdout.strip())


def branch_proof(where: str, base: str, branch: str, ancestor=None):
    """The first of the three tests that proves `branch`'s work survives it: "ancestor",
    "cherry-empty" or "on-remote", in that order. False when none does (the branch holds the only
    copy). None when any one test could not be read. ANCESTOR is the answer a caller already holds
    for the first test (one batched read for many branches): True or False; None reads it here."""
    if ancestor is None:
        ancestor = branch_is_ancestor(where, base, branch)
    if ancestor is None:
        # A shallow clone's cut ancestry proves nothing: it is "not proven", as a full clone's exit 1 is, so the
        # cherry and on-remote tests still decide. Any other unknown (a failed read) stays unknown.
        if is_shallow(where) is not True:
            return None
        ancestor = False
    if ancestor:
        return "ancestor"
    cherry_empty = branch_cherry_empty(where, base, branch)
    if cherry_empty is None:
        return None
    if cherry_empty:
        return "cherry-empty"
    on_remote = branch_on_remote(where, branch)
    if on_remote is None:
        return None
    return "on-remote" if on_remote else False


def branch_is_empty(where: str, base: str, branch: str):
    """True when `branch` holds no work absent elsewhere, False when it holds the only copy,
    None when any one of the three tests could not be read."""
    proof = branch_proof(where, base, branch)
    return None if proof is None else bool(proof)


# ------------------------------------------------------------------ a worktree of pushed copies
#
# A worktree whose branch ref moved under its index shows staged files that equal an older commit,
# so `git status` is dirty although every byte already sits in a pushed commit. The record is the
# decision when-a-worktree-may-be-removed.
#
# TRUE only when ALL hold; a read that fails is None, anything else False:
#   - no untracked file, and no unmerged path;
#   - `git rev-list HEAD --not --remotes` is empty: local refs only, no fetch, no network;
#   - each dirty path's index entry AND worktree content equal that path's entry (mode and blob, or
#     its absence for a deletion) in ONE candidate commit, and that commit is on a remote-tracking
#     ref. Candidates: HEAD, HEAD's merge-base with the default branch, HEAD's reflog (capped).
#     A blob found only in a local-only commit never counts.
# No `--find-object` and no history walk: the candidate set is bounded.
#
# COST, per call, and only on `git worktree remove` with a dirty tree: at most 14 fixed git process
# starts, then one `ls-tree` per candidate tried (stops once every path matched; at most
# 2 + BASE_COPY_REFLOG_CAP) and one `for-each-ref --contains` per candidate a match uses. Files
# written: none. No timer, no log, no long-lived process.
BASE_COPY_REFLOG_CAP = 20
BASE_COPY_PATH_CAP = 200  # one command line carries the paths; more than this is not judged


def _z_names(answer):
    """NUL-split names of a `-z` read, or None when the read failed."""
    if answer is None or answer.returncode != 0:
        return None
    return [name for name in answer.stdout.split("\0") if name]


def _tree_entries(where: str, rev: str, paths):
    """{path: (mode, blob)} for PATHS in commit REV (a missing path is absent), None on failure.
    Literal pathspecs: a name holding a glob character names only itself."""
    answer = _git(where, "--literal-pathspecs", "ls-tree", "-r", "-z", "--full-name", rev, "--", *paths)
    if answer is None or answer.returncode != 0:
        return None
    entries = {}
    for record in answer.stdout.split("\0"):
        head, _, name = record.partition("\t")
        parts = head.split()
        if len(parts) == 3 and name:
            entries[name] = (parts[0], parts[2])
    return entries


def _index_entries(where: str, paths):
    """{path: (mode, blob)} of PATHS in the index, None on failure or when a path is unmerged."""
    answer = _git(where, "--literal-pathspecs", "ls-files", "-s", "-z", "--full-name", "--", *paths)
    if answer is None or answer.returncode != 0:
        return None
    entries = {}
    for record in answer.stdout.split("\0"):
        head, _, name = record.partition("\t")
        parts = head.split()
        if len(parts) == 3 and name:
            if parts[2] != "0" or name in entries:
                return None
            entries[name] = (parts[0], parts[1])
    return entries


def _worktree_entries(where: str, paths):
    """{path: (mode, blob) or None} for the worktree content of PATHS (None: file deleted).
    False when a path is a link or a directory (not judged), None when the read failed."""
    entries, hashed = {}, []
    for path in paths:
        full = os.path.join(where, path)
        if not os.path.lexists(full):
            entries[path] = None
        elif os.path.islink(full) or not os.path.isfile(full):
            return False
        else:
            hashed.append(path)
    if hashed:
        answer = _git(where, "hash-object", "--", *hashed)
        if answer is None or answer.returncode != 0:
            return None
        blobs = answer.stdout.split()
        if len(blobs) != len(hashed):
            return None
        for path, blob in zip(hashed, blobs):
            executable = os.stat(os.path.join(where, path)).st_mode & 0o100
            entries[path] = ("100755" if executable else "100644", blob)
    return entries


def dirty_paths_are_pushed_copies(where: str, lines):
    """True when every dirty path of the worktree at WHERE equals a copy held by a pushed commit
    (see the block comment above), False when one does not or the tree is not judged, None when a
    read failed. LINES are the `git status --porcelain` lines the caller already holds."""
    for line in lines:
        if line.startswith("?? ") or "U" in line[:2] or line[:2] in ("AA", "DD"):
            return False
    unpushed = _git(where, "rev-list", "HEAD", "--not", "--remotes")
    if unpushed is None or unpushed.returncode != 0:
        return None
    if unpushed.stdout.strip():
        return False
    staged = _z_names(_git(where, "diff-index", "--cached", "--name-only", "-z", "HEAD"))
    edited = _z_names(_git(where, "diff-files", "--name-only", "-z"))
    if staged is None or edited is None:
        return None
    paths = sorted(set(staged) | set(edited))
    # A name git printed that this decode altered cannot be looked up again, so it proves nothing.
    if not paths or len(paths) > BASE_COPY_PATH_CAP or any("�" in path for path in paths):
        return False
    index = _index_entries(where, paths)
    if index is None:
        return None
    changed = _worktree_entries(where, [p for p in paths if p in set(edited)])
    if changed is None:
        return None
    if changed is False:
        return False
    # What the worktree holds: the index entry, unless the file differs from the index.
    held = {p: (index.get(p), changed[p] if p in changed else index.get(p)) for p in paths}
    if any(entry and entry[0] == "160000" for pair in held.values() for entry in pair):
        return False  # a submodule is not a blob
    head = _git(where, "rev-parse", "HEAD")
    if head is None or head.returncode != 0:
        return None
    candidates = [head.stdout.strip()]
    base = resolve_default_base(where)
    if base:
        merged = _git(where, "merge-base", "HEAD", base)
        if merged is not None and merged.returncode == 0 and merged.stdout.strip():
            candidates.append(merged.stdout.strip())
    reflog = _git(where, "log", "-g", "--format=%H", "-n", str(BASE_COPY_REFLOG_CAP), "HEAD")
    if reflog is not None and reflog.returncode == 0:
        candidates.extend(reflog.stdout.split())
    remaining, tried = set(paths), set()
    for commit in candidates:
        if not remaining:
            break
        if commit in tried:
            continue
        tried.add(commit)
        tree = _tree_entries(where, commit, sorted(remaining))
        if tree is None:
            continue
        matched = {p for p in remaining if held[p][0] == held[p][1] == tree.get(p)}
        if not matched:
            continue
        on_remote = branch_on_remote(where, commit)
        if on_remote is None:
            return None
        if on_remote:
            remaining -= matched
    return not remaining


def worktree_locked(where: str, target: str):
    """True when TARGET is registered as a locked worktree, False when it is registered and
    unlocked, None when the registration cannot be read, or TARGET is not a registered worktree
    of this clone at all (an unreadable state: nothing here says the removal is safe)."""
    answer = _git(where, "worktree", "list", "--porcelain")
    if answer is None or answer.returncode != 0:
        return None
    try:
        target_real = os.path.normcase(os.path.realpath(target))
    except Exception:
        return None
    for block in answer.stdout.split("\n\n"):
        lines = block.splitlines()
        if not lines or not lines[0].startswith("worktree "):
            continue
        path = lines[0][len("worktree "):].strip()
        if os.path.normcase(os.path.realpath(path)) != target_real:
            continue
        return any(line == "locked" or line.startswith("locked ") for line in lines[1:])
    return None


# Liveness reads `~/.claude/sessions/*.json` (or `${CLAUDE_CONFIG_DIR}/sessions`, the same
# override `config_dir` already answers for the frozen-path rule). A missing directory is a real,
# readable answer: zero sessions have ever recorded liveness here, so nothing stands in any tree.
# A directory that exists but cannot be LISTED is unreadable, and a bad individual record is
# skipped rather than treated as a read failure, so one corrupt file cannot make an otherwise
# readable directory look unreadable.
#
# On Windows a session record's `startedAt` is written 1.7 to 3.2 seconds after the
# kernel's own process-creation time. A correct read can fall outside a 5-second window under
# load, so the tolerance widens to 60 seconds on every platform.
SESSION_LIVE_TOLERANCE_MS = 60000

# `_process_start_ms` returns this sentinel, never `None`, when the read itself could not tell
# whether the process is alive or dead. `None` stays reserved for a CONFIRMED dead pid, so a
# caller can never coerce "I could not tell" into "it is dead."
PROCESS_START_UNREADABLE = object()


def session_records(strict=False):
    """Return this machine's session records, or None when the session directory exists but
    cannot be listed at all. A record file that cannot be read or parsed is left out; with `strict`,
    it too gives None, for a caller that must not take a hidden record for no record."""
    folder = os.path.join(config_dir(), "sessions")
    if not os.path.isdir(folder):
        return []
    try:
        names = os.listdir(folder)
    except Exception:
        return None
    records = []
    for name in names:
        if not name.endswith(".json"):
            continue
        try:
            with open(os.path.join(folder, name), encoding="utf-8") as handle:
                record = json.load(handle)
            if strict and not isinstance(record, dict):
                return None
            records.append(record)
        except Exception:
            if strict:
                return None
            continue  # one bad record does not make the whole directory unreadable
    return records


def _process_start_ms_windows(pid: int):
    """Windows arm of `_process_start_ms`. Only called when `sys.platform` says Windows, so the
    Windows-only `ctypes` import stays out of every Linux check run.

    `OpenProcess` with `PROCESS_QUERY_LIMITED_INFORMATION` (0x1000) asks for the least a read
    needs. A NULL handle is read through `GetLastError`. Code 87 (`ERROR_INVALID_PARAMETER`)
    means no process at all exists at this pid, the CONFIRMED dead case, matched to
    `_process_start_ms`'s existing `None` contract. Code 5 (`ERROR_ACCESS_DENIED`) means the
    process exists but this read cannot see into it. Any other code is also unreadable: this
    function never guesses a code it has not measured into a definite dead or alive answer.

    A valid handle's `GetProcessTimes` creation FILETIME is UTC-anchored by definition, so no
    zone is assumed and `_process_start_ms` needs no `ps` zone override on Windows.

    A valid handle is not proof of life: `GetExitCodeProcess` is read too, and any code but
    STILL_ACTIVE (259) is a confirmed dead process (`None`), while a failed read of the code is
    unreadable.

    Cost on the reference machine: 0.137 ms per call.
    """
    import ctypes
    import ctypes.wintypes

    kernel32 = ctypes.windll.kernel32
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        error = ctypes.GetLastError()
        if error == 87:  # ERROR_INVALID_PARAMETER: no such process
            return None
        return PROCESS_START_UNREADABLE  # 5 (ERROR_ACCESS_DENIED) or any other code
    try:
        creation = ctypes.wintypes.FILETIME()
        exit_time = ctypes.wintypes.FILETIME()
        kernel_time = ctypes.wintypes.FILETIME()
        user_time = ctypes.wintypes.FILETIME()
        ok = kernel32.GetProcessTimes(
            handle, ctypes.byref(creation), ctypes.byref(exit_time),
            ctypes.byref(kernel_time), ctypes.byref(user_time),
        )
        if not ok:
            return PROCESS_START_UNREADABLE
        # An exited process stays openable while any handle to its pid is open, and GetProcessTimes still answers for it: only its
        # exit code tells it is dead. STILL_ACTIVE (259) is live; a failed read of the code is unreadable, never dead.
        code = ctypes.c_ulong()
        if not kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
            return PROCESS_START_UNREADABLE
        if code.value != 259:  # STILL_ACTIVE
            return None
        value = (creation.dwHighDateTime << 32) | creation.dwLowDateTime
        return value // 10000 - 11644473600000
    finally:
        kernel32.CloseHandle(handle)


def _process_start_ms(pid: int):
    """Return a live process's start time in epoch milliseconds. Return `None` when the pid is
    CONFIRMED not running (dead). Return `PROCESS_START_UNREADABLE` when the read could not
    tell either way. A caller must never fold the third state into the second: an unreadable
    read is not proof of death.

    POSIX: `ps -o lstart=` prints a wall-clock time with no zone marker. `mktime` would have to
    guess the zone's offset, and it guesses wrong in the repeated hour of a fall-back night: both
    01:30s print the same text. So `ps` is run with `TZ=UTC0`, which makes it print UTC. UTC has
    no repeated hour, so the text names one instant, and `calendar.timegm` reads it with no
    guess. `mktime` on that text is the trap now: it would read UTC as local time. `LC_ALL=C`
    keeps the day and month names English, so `strptime` can parse them.

    Windows has no such trap: see `_process_start_ms_windows`, called below when `sys.platform`
    says Windows.
    """
    if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0:
        return None
    if sys.platform.startswith("win"):
        return _process_start_ms_windows(pid)
    try:
        answer = _nowindow.run(
            ["ps", "-o", "lstart=", "-p", str(pid)], capture_output=True, text=True, timeout=5,
            env=dict(os.environ, TZ="UTC0", LC_ALL="C"),
        )
    except Exception:
        return PROCESS_START_UNREADABLE  # exec failed or timed out, not a dead-pid answer
    if answer.returncode != 0:
        # `ps` answers exit code 1 with empty stdout for "no such pid": CONFIRMED dead. Any
        # other nonzero code is a read failure, not a death, and stays unreadable.
        if answer.returncode == 1 and not answer.stdout.strip():
            return None
        return PROCESS_START_UNREADABLE
    text = answer.stdout.strip()
    if not text:
        return None
    try:
        parsed = time.strptime(text, "%a %b %d %H:%M:%S %Y")
        return calendar.timegm(parsed) * 1000
    except Exception:
        return PROCESS_START_UNREADABLE  # output that does not parse is not a death either


def _process_cwd_lsof(pid: int):
    """`lsof -a -p PID -d cwd -Fn`: one `n<path>` line for the cwd file descriptor alone (`-d
    cwd`), `-a` ANDs that with `-p PID`. Exit code 1 with empty output means lsof found no such
    fd (pid gone, or this read is not allowed to see it) -- unreadable, not a path."""
    try:
        answer = _nowindow.run(
            ["lsof", "-a", "-p", str(pid), "-d", "cwd", "-Fn"],
            capture_output=True, text=True, timeout=10,  # time-pinned-ok: moved as it was, one per-pid cwd read
        )
    except Exception:
        return None
    if answer.returncode not in (0, 1):
        return None
    for line in answer.stdout.splitlines():
        if line.startswith("n"):
            return line[1:]
    return None


def _process_cwd_linux(pid: int):
    """`/proc/PID/cwd` is a symlink to the process's cwd. A cwd whose directory has since been
    unlinked reads back with a literal ` (deleted)` suffix, stripped here so the path still
    matches the worktree it names: the process is still THERE, the directory entry is just
    gone."""
    try:
        raw = os.readlink("/proc/%d/cwd" % pid)
    except Exception:
        return None
    suffix = " (deleted)"
    if raw.endswith(suffix):
        raw = raw[: -len(suffix)]
    return raw or None


def _process_cwd_windows(pid: int):
    """ponytail: the PEB offsets below are UNDOCUMENTED and 64-bit-process-only
    (github.com/giampaolo/psutil/issues/51, github.com/raskrebs/sonar/pull/57). Any failure at
    any step answers `None`, never a guess. Upgrade path: `psutil.Process(pid).cwd()` the day
    this repository allows a third-party dependency; this function exists because the sweep is
    stdlib+ctypes only.

    `OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ)` -> `NtQueryInformationProcess`
    for the PEB address -> `ReadProcessMemory` of `PEB.ProcessParameters` (offset 0x20 on
    64-bit) -> `ReadProcessMemory` of that struct's `CurrentDirectory.DosPath`, a
    `UNICODE_STRING` (offset 0x38), whose `Buffer` is read once more for the actual text."""
    import ctypes

    PROCESS_QUERY_INFORMATION = 0x0400
    PROCESS_VM_READ = 0x0010
    kernel32 = ctypes.windll.kernel32
    ntdll = ctypes.windll.ntdll

    # Type every handle and pointer explicitly: ctypes assumes a 32-bit `c_int` for any argument
    # or return value it is not told the type of, which truncates (going IN) or raises
    # `OverflowError` (coming OUT) on a 64-bit PEB address or heap pointer.
    kernel32.OpenProcess.restype = ctypes.c_void_p
    kernel32.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
    ntdll.NtQueryInformationProcess.restype = ctypes.c_long
    ntdll.NtQueryInformationProcess.argtypes = [
        ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_ulong, ctypes.c_void_p,
    ]
    kernel32.ReadProcessMemory.restype = ctypes.c_int
    kernel32.ReadProcessMemory.argtypes = [
        ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
        ctypes.POINTER(ctypes.c_size_t),
    ]
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]

    handle = kernel32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
    if not handle:
        return None
    try:
        class ProcessBasicInformation(ctypes.Structure):
            _fields_ = [("Reserved1", ctypes.c_void_p), ("PebBaseAddress", ctypes.c_void_p),
                        ("Reserved2", ctypes.c_void_p * 2), ("UniqueProcessId", ctypes.c_void_p),
                        ("Reserved3", ctypes.c_void_p)]

        pbi = ProcessBasicInformation()
        status = ntdll.NtQueryInformationProcess(
            handle, 0, ctypes.byref(pbi), ctypes.sizeof(pbi), None
        )
        if status != 0 or not pbi.PebBaseAddress:
            return None

        params_addr = ctypes.c_void_p()
        ok = kernel32.ReadProcessMemory(
            handle, ctypes.c_void_p(pbi.PebBaseAddress + 0x20), ctypes.byref(params_addr),
            ctypes.sizeof(params_addr), None,
        )
        if not ok or not params_addr.value:
            return None

        class UnicodeString(ctypes.Structure):
            _fields_ = [("Length", ctypes.c_ushort), ("MaximumLength", ctypes.c_ushort),
                        ("Buffer", ctypes.c_void_p)]

        current_directory = UnicodeString()
        ok = kernel32.ReadProcessMemory(
            handle, ctypes.c_void_p(params_addr.value + 0x38), ctypes.byref(current_directory),
            ctypes.sizeof(current_directory), None,
        )
        if not ok or not current_directory.Buffer or current_directory.Length <= 0:
            return None

        text_buf = ctypes.create_unicode_buffer(current_directory.Length // 2)
        ok = kernel32.ReadProcessMemory(
            handle, ctypes.c_void_p(current_directory.Buffer), text_buf,
            current_directory.Length, None,
        )
        if not ok:
            return None
        return text_buf.value or None
    except Exception:
        return None
    finally:
        kernel32.CloseHandle(handle)


def _toolhelp_process_entries(names: bool = False):
    """Every (pid, ppid) pair, or (pid, ppid, executable name) with `names`, on this machine right now, via one `CreateToolhelp32Snapshot`.
    Empty (never `None`) when the snapshot itself could not be taken -- callers that need to
    distinguish "empty" from "unreadable" wrap this, this generator itself just stops."""
    import ctypes

    class ProcessEntry32(ctypes.Structure):
        _fields_ = [
            ("dwSize", ctypes.c_ulong), ("cntUsage", ctypes.c_ulong),
            ("th32ProcessID", ctypes.c_ulong), ("th32DefaultHeapID", ctypes.c_void_p),
            ("th32ModuleID", ctypes.c_ulong), ("cntThreads", ctypes.c_ulong),
            ("th32ParentProcessID", ctypes.c_ulong), ("pcPriClassBase", ctypes.c_long),
            ("dwFlags", ctypes.c_ulong), ("szExeFile", ctypes.c_char * 260),
        ]

    TH32CS_SNAPPROCESS = 0x00000002
    kernel32 = ctypes.windll.kernel32
    kernel32.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
    kernel32.CreateToolhelp32Snapshot.argtypes = [ctypes.c_ulong, ctypes.c_ulong]
    kernel32.Process32First.argtypes = [ctypes.c_void_p, ctypes.POINTER(ProcessEntry32)]
    kernel32.Process32Next.argtypes = [ctypes.c_void_p, ctypes.POINTER(ProcessEntry32)]
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    snapshot = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    invalid_handle = (1 << (8 * ctypes.sizeof(ctypes.c_void_p))) - 1  # INVALID_HANDLE_VALUE
    if not snapshot or snapshot == invalid_handle:
        return
    try:
        entry = ProcessEntry32()
        entry.dwSize = ctypes.sizeof(ProcessEntry32)
        if not kernel32.Process32First(snapshot, ctypes.byref(entry)):
            return
        while True:
            row = (entry.th32ProcessID, entry.th32ParentProcessID)
            yield row + (entry.szExeFile.decode("utf-8", "replace"),) if names else row
            if not kernel32.Process32Next(snapshot, ctypes.byref(entry)):
                return
    finally:
        kernel32.CloseHandle(snapshot)


def _process_cwd(pid: int):
    """PID's working folder, or None when it could not be read."""
    if sys.platform.startswith("win"):
        return _process_cwd_windows(pid)
    if sys.platform.startswith("linux"):
        return _process_cwd_linux(pid)
    return _process_cwd_lsof(pid)


def _is_git_name(name: str) -> bool:
    name = os.path.basename(name.strip()).lower()
    if name.endswith(".exe"):
        name = name[:-4]
    return name == "git" or name.startswith("git-")


def _git_pids():
    """The pid of each live process that runs git or a `git-*` program, or None when the listing failed."""
    try:
        if sys.platform.startswith("win"):
            rows = list(_toolhelp_process_entries(names=True))
            return [pid for pid, _ppid, name in rows if _is_git_name(name)] if rows else None
        if sys.platform.startswith("linux"):
            pids = []
            for entry in os.listdir("/proc"):
                if entry.isdigit():
                    try:
                        with open("/proc/%s/comm" % entry, encoding="utf-8", errors="replace") as handle:
                            if _is_git_name(handle.read()):
                                pids.append(int(entry))
                    except (FileNotFoundError, ProcessLookupError):
                        continue  # it ended after the listing
            return pids
        answer = _nowindow.run(["ps", "-axo", "pid=,comm="], capture_output=True, encoding="utf-8", errors="replace",
                               timeout=10)  # time-pinned-ok: one process listing, and a stopped one keeps the lock
        rows = [line.split(None, 1) for line in answer.stdout.splitlines()]
        if answer.returncode != 0 or not rows:
            return None
        return [int(row[0]) for row in rows if len(row) == 2 and _is_git_name(row[1])]
    except Exception:
        return None


def _named_git_dirs(pid: int, cwd):
    """The git dirs on disk that PID names by `--git-dir`, with None for one that cannot be read for certain. Empty when it names
    none. Windows has no cheap read of the arguments. The arguments are never printed or logged."""
    git_dirs = []
    try:
        if sys.platform.startswith("win"):
            return git_dirs
        exact = sys.platform.startswith("linux")
        if exact:
            with open("/proc/%d/cmdline" % pid, "rb") as handle:
                words = handle.read().decode("utf-8", "replace").split("\0")
        else:  # `ps` joins the arguments with spaces, so a path that holds one reads as several words
            words = _nowindow.run(["ps", "-o", "command=", "-p", str(pid)], capture_output=True, encoding="utf-8",
                                  errors="replace", timeout=5).stdout.rstrip("\n").split(" ")  # time-pinned-ok: one per-pid read
        for at, word in enumerate(words):
            if word != "--git-dir" and not word.startswith("--git-dir="):
                continue
            joined = word != "--git-dir"
            value = word[len("--git-dir="):] if joined else words[at + 1]
            if value[:1] in ('"', "'", "$"):
                continue  # shell text inside a longer argument, such as a helper script's "$1": it names no folder
            folder = os.path.join(cwd or "", value) if cwd or os.path.isabs(value) else ""
            if exact:
                if os.path.isdir(folder):
                    git_dirs.append(folder)
                continue
            # certain: a git dir, and no join with the words that follow is a folder too
            certain = os.path.isfile(os.path.join(folder, "HEAD"))
            longer = folder
            for more in words[at + (1 if joined else 2):]:
                longer += " " + more
                certain = certain and not os.path.isdir(longer)
            git_dirs.append(folder if certain else None)
    except Exception:
        git_dirs.append(None)
    return git_dirs


def git_processes():
    """[(folder or None, start in epoch seconds or None)] of each live git process, or None when they could not be listed.
    A process has one more row for each git dir it names by `--git-dir`, with no folder when that one is not certain. Cost: one listing, then per git process
    a start read, a folder read and, off Windows, an argument read."""
    pids = _git_pids()
    if pids is None:
        return None
    rows = []
    for pid in pids:
        started = _process_start_ms(pid)
        if started is None:
            continue  # it ended after the listing
        start = None if started is PROCESS_START_UNREADABLE else started / 1000.0
        cwd = _process_cwd(pid)
        rows.append((cwd, start))
        for named in _named_git_dirs(pid, cwd):
            rows.append((named, start))
    return rows


def session_is_live(record):
    """True when the record's process id is alive AND its recorded start time still matches
    that live process's own start time, within a tolerance for the read's own granularity.
    False when the pid is CONFIRMED dead, or the record itself is malformed. None when the
    liveness read could not tell either way (`_process_start_ms` returned
    `PROCESS_START_UNREADABLE`), which a caller must treat as "cannot tell," never as False.

    A recycled pid then cannot inherit a dead session's claim. The process at that pid today
    started at a different moment than the one the record names.

    The tolerance is one-sided. `actual` (read now, fixed forever once the kernel records a
    process's creation FILETIME) more than the tolerance AHEAD of `started` (written 1.7-3.2s
    later by `Date.now()`) is the recycled-pid signature -- but a clock stepping
    BACKWARDS between those two original measurements produces the exact same shape for a
    process that never died: `started` reads too small because it was captured after the step.
    The two are indistinguishable from this reading alone, so that direction answers None
    (cannot tell), never a confident False. The other direction (`started` far AHEAD of
    `actual`) has no such legitimate reading -- `started` is always written strictly after
    `actual` -- so it stays a confident False, unchanged."""
    if not isinstance(record, dict):
        return False
    pid = record.get("pid")
    started = record.get("startedAt")
    if not isinstance(started, (int, float)) or isinstance(started, bool):
        return False
    actual = _process_start_ms(pid)
    if actual is PROCESS_START_UNREADABLE:
        return None
    if actual is None:
        return False
    diff = actual - started
    if diff > SESSION_LIVE_TOLERANCE_MS:
        return None
    return diff >= -SESSION_LIVE_TOLERANCE_MS


def _path_identity(path: str):
    """A key identifying PATH's underlying file, stable across different path spellings of one
    physical location (a Windows `subst` drive or a mapped network drive against its UNC or
    local equivalent). `None` when the identity itself could not be read.

    `os.path.realpath` does not reliably canonicalise such a spelling to the same
    string as its equivalent -- mapping drive `T:` to a UNC share left `realpath` naming
    the UNC path for one spelling and the local path for the other, so they never compared
    equal as strings. `os.stat`'s `(st_dev, st_ino)` agreed for both. That pair, not the path
    string, is the identity this function reports."""
    try:
        info = os.stat(path)
        return (info.st_dev, info.st_ino)
    except Exception:
        return None


def _under_by_identity(cwd_resolved: str, target_identity):
    """True when some ancestor of CWD_RESOLVED (itself included) is the same underlying file as
    TARGET_IDENTITY. False when every ancestor's own identity resolves and none matches. None
    when TARGET_IDENTITY itself is unreadable, or some ancestor's identity could not be read
    without another ancestor already matching -- that leaves the question open, never "no"."""
    if target_identity is None:
        return None
    ancestor = cwd_resolved
    unresolved = False
    while True:
        identity = _path_identity(ancestor)
        if identity is None:
            unresolved = True
        elif identity == target_identity:
            return True
        parent = os.path.dirname(ancestor)
        if parent == ancestor:
            break
        ancestor = parent
    return None if unresolved else False


def _folder_is_gone(path: str) -> bool:
    """True only when PATH is confirmed absent: `os.stat` says PATH is not there (FileNotFoundError,
    NotADirectoryError) while its PARENT exists and is a folder. A missing parent reads as unknown, never
    "gone": `os.stat` reports it the same way whether the folders were removed or a drive or mount is gone.
    Every other error (permission, a symlink loop, an I/O or stale-handle fault) is unknown too."""
    try:
        os.stat(path)
    except (FileNotFoundError, NotADirectoryError):
        parent = os.path.dirname(path)
        return parent != path and os.path.isdir(parent)
    except Exception:
        return False
    return False


def worktree_live_session(target: str, absent_is_out: bool = False):
    """True when a live session's cwd sits at or under TARGET. False when every session under
    TARGET is confirmed not live, or none has a cwd under TARGET at all. None when the session
    directory itself could not be read. None also when some session's cwd sits under TARGET,
    but its own liveness read came back unreadable rather than confirmed dead. None also when a
    record's cwd cannot be MATCHED against TARGET at all: neither the string compare nor the
    file-identity fallback (`_under_by_identity`) could tell, so it might be an unmatched
    spelling of a live session's own worktree.

    A record with an unreadable liveness read is never dropped by `continue` as though it were
    confirmed dead. Doing so would fold "could not tell" back into "not live," the exact defect
    this read exists to avoid.

    ABSENT_IS_OUT (off by default) reads a record whose cwd folder is confirmed gone (`_folder_is_gone`)
    as not under TARGET, so a session that outlived its folder no longer keeps every tree. Only a caller
    that also keeps a dirty, locked or unmerged tree may set it: the answer feeds a removal that cannot be
    undone, and a moved folder reads the same way as a removed one. An unreadable TARGET stays None."""
    records = session_records()
    if records is None:
        return None
    try:
        target_resolved = os.path.realpath(target)
    except Exception:
        return None
    target_real = os.path.normcase(target_resolved) + os.sep
    target_identity = _path_identity(target_resolved)
    saw_unreadable = False
    for record in records:
        if not isinstance(record, dict):
            continue
        cwd = record.get("cwd")
        if not isinstance(cwd, str) or not cwd:
            continue
        try:
            cwd_resolved = os.path.realpath(cwd)
        except Exception:
            continue
        cwd_real = os.path.normcase(cwd_resolved) + os.sep
        under = cwd_real.startswith(target_real)
        if not under:
            # The string spellings differ. Before concluding "not under," check whether they
            # are two spellings of the one physical location (see `_path_identity`).
            under = _under_by_identity(cwd_resolved, target_identity)
            if under is None and absent_is_out and target_identity is not None and _folder_is_gone(cwd_resolved):
                under = False
        if under is None:
            saw_unreadable = True
            continue
        if not under:
            continue
        live = session_is_live(record)
        if live is True:
            return True
        if live is None:
            saw_unreadable = True
    return None if saw_unreadable else False
