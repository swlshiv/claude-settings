"""The temporary-tree family of the merge tool (decision merge-split-by-family): the worktrees a run makes and drops, and the sweep of what dead runs left.

merge/merge.py loads this file at its end, by path, as a new module for each copy of merge.py (`load_family`), so two copies of merge.py hold two copies of this code. It keeps each name here: `name = _tr.name`.
Each name that merge.py binds is read here as `_m.<name>` and never imported. `_m` is a view of that copy's own globals, set before this file runs. A patch of merge.<name> then reaches this code, and no copy reads another's names.
A name defined here is called here by its own name, so a test patches it as merge._tr.<name>; merge.py's own callers read the rebound merge.<name>. The exceptions are kernel_thread, add_worktree and drop_worktree: a test patches each on merge, so this file reads them as `_m.<name>`.
This file never imports merge: under the guard the merge module is named merge_tool, so that import would load a second copy.
"""
_m = globals()["_m"]  # set by merge.py's load_family before this file runs; read as a global so that a static check sees it bound

LANE_LINT_LOCK_MARK = ", lane lint"  # the lock reason of a lane lint's tree: `merge tool, pid N, lane lint`; other_lane_lint_pids reads it
# A lock reason is `merge tool, pid N`, or `merge tool, pid N, lane lint` for a lane lint's tree.
MERGE_LOCK = _m.re.compile(r"merge tool, pid (\d+)(?:" + _m.re.escape(LANE_LINT_LOCK_MARK) + ")?")
# A run folder in the temp folder names its maker's pid: ci-job-lint-<pid>-, ci-job-pin-<pid>-<sha7>-, mutate_guard_<pid>-.
# A folder from before the pid was added has no digits and a dash at that place, so it never matches.
RUN_FOLDER = _m.re.compile(r"(?:ci-job-lint-(\d+)-|ci-job-pin-(\d+)-[0-9a-f]{7}-|mutate_guard_(\d+)-)")


def _descends_from(sweep, pid, owner):
    """True when OWNER is PID's parent or an ancestor, None when the chain cannot be settled, else False. A holder is its folder's
    owner's child (red-run's test command, a lint's subprocess), so this is how an unreadable pid is tied to one folder. The chain cannot
    be settled when a parent cannot be read, or when it revisits a pid: on Windows a parent number can be reused, so a loop is a stale
    read and the owner may still sit above it."""
    seen = set()
    for _ in range(sweep.MAX_CLIMB):
        if pid == owner:
            return True
        if pid <= 1:
            return False
        if pid in seen:
            return None
        seen.add(pid)
        pid = sweep._parent_pid(pid)
        if pid is None:
            return None
    return None


RUN_COPY = _m.re.compile(r"(\d+)-[0-9a-f]{32}")  # the run folder lint/_test_temp.py makes, and bin/red-run's copy: <pid>-<uuid>


def folder_owner(path):
    """The pid a run folder is named for, or None when its name carries none (RUN_FOLDER, RUN_COPY)."""
    name = _m.os.path.basename(_m.os.path.normpath(path))
    m = RUN_COPY.fullmatch(name) or RUN_FOLDER.match(name)
    return int(next(g for g in m.groups() if g)) if m else None


PF_KTHREAD = 0x200000  # the kernel's flag word bit for a kernel thread (linux/sched.h)


def kernel_thread(pid, proc="/proc"):
    """True when PID is a Linux kernel thread (PF_KTHREAD in field 9 of PROC/<pid>/stat). False when the stat cannot be read, so a pid never
    proven a kernel thread stays a possible holder; macOS and Windows have no PROC and read False. A kernel thread's cwd is unreadable to a
    non-root user and it descends from kthreadd (pid 2), so unskipped it would tie to a folder named for pid 2 and cost one `ps` per climb step."""
    try:
        with open(_m.os.path.join(proc, str(pid), "stat"), encoding="utf-8", errors="replace") as f:
            text = f.read()
        # comm (field 2) may hold spaces and parentheses: fields 3 onward start after the last ")". Flags is field 9, the seventh of those.
        return bool(int(text.rsplit(")", 1)[1].split()[6]) & PF_KTHREAD)
    except (OSError, ValueError, IndexError):
        return False


def held_by_live_process(path, owner=None, windows_settled_only=False, unsettled=None):
    """True when a live process has its working folder, or an open file, in PATH or under it, or when that cannot be read (unknown keeps the folder,
    except an unreadable pid whose chain stays unsettled on Windows under windows_settled_only, below).
    The working folder comes from the janitor's `sweep.processes_in`, the one reader of it. That reader skips open files, so on Linux each
    /proc/<pid>/fd link is read here too: a child that outlives a dead launcher can hold a file in the folder while its cwd is elsewhere.
    An unreadable pid (its cwd or fd list cannot be read) keeps the folder only when it is below OWNER (the pid the folder is named for; the owner's own cwd is no hold) and is no
    kernel thread (kernel_thread): the other unreadable pids (pid 1, another user's) are no holder of this folder. OWNER defaults to the pid in the folder's name
    (folder_owner). A folder with no owner pid keeps for no unreadable pid.
    One call reads the pid-to-parent table once (sweep.parent_table_once): every climb of its unreadable pids reads that one table, never a fresh walk per step.
    windows_settled_only (every production caller sets it: the test-temp sweep and both scratch cleaners): on Windows an unreadable pid holds only when its
    chain settles at OWNER, because there almost every such chain ends at an exited parent and counts as a holder, so a stale folder was never removed.
    Off Windows the flag changes nothing. Left unset, an unsettled chain also holds.
    UNSETTLED, a list, collects each live unreadable pid that windows_settled_only dropped because its chain did not settle. It changes no verdict.
    A caller whose removal of PATH then leaves something behind reads it to name the debt WINDOWS_DEAD_PID_DEBT (sweep_dead_folders, sweep_dead_trees)."""
    owner = folder_owner(path) if owner is None else owner
    if owner is not None and owner <= 1:
        owner = None  # init is every process's ancestor, so it ties none of them to this folder
    _m.sys.path.insert(0, _m.os.path.join(_m.os.path.dirname(_m.os.path.abspath(__file__)), "..", "janitor"))
    try:
        import sweep  # janitor/sweep.py
        inside, unreadable = sweep.processes_in(path)
    except Exception:
        return True
    if inside is None or inside:
        return True
    unreadable = set(unreadable)
    base = _m.os.path.realpath(path)
    try:
        pids = [n for n in _m.os.listdir("/proc") if n.isdigit()]
    except OSError:
        pids = None  # no /proc (macOS, Windows): the working-folder read above is all there is
    for pid in pids or ():
        try:
            links = [_m.os.path.join("/proc", pid, "fd", n) for n in _m.os.listdir(_m.os.path.join("/proc", pid, "fd"))]
        except OSError:
            unreadable.add(int(pid))  # ended, or another user's process: the owner test below sorts it
            continue
        for link in links:
            try:
                target = _m.os.readlink(link)
            except OSError:
                continue
            if target == base or target.startswith(base + _m.os.sep):
                return True
    if owner is None:
        return False
    settled_only = windows_settled_only and _m.os.name == "nt"
    try:
        with sweep.parent_table_once():
            dropped = []
            for pid in unreadable:
                if pid == owner or _m.kernel_thread(pid):
                    continue
                chain = _descends_from(sweep, pid, owner)
                if chain is True and _m.pid_alive(pid):  # a pid that ended since the read holds nothing
                    return True
                if chain is None and _m.pid_alive(pid):
                    if not settled_only:
                        return True
                    dropped.append(pid)
            if unsettled is not None:
                unsettled.extend(dropped)
            return False
    except Exception:
        return True


WINDOWS_DEAD_PID_DEBT = "windows-merge-dead-pid-trees"  # the debt record a partial removal names when it rested on an unsettled refused pid


def sweep_dead_folders(temp, names=None):
    """Remove each ci-job-lint, ci-job-pin and mutate_guard folder directly in TEMP whose name carries a dead pid: a run that died left it.
    A live pid and a name with no pid stay, and so does a folder a live process holds (held_by_live_process).
    The hold read is settled-only on Windows: an unreadable pid holds a folder only when its chain settles at the dead owner, else no stale folder would ever go.
    A folder that stays after the removal, with an unsettled refused pid behind the read, prints one line naming it and the debt: on Windows a live process's working folder survives rmtree.
    NAMES is TEMP's listing when the caller has read it."""
    if names is None:
        try:
            names = _m.os.listdir(temp)
        except OSError:
            return
    for name in names:
        m = RUN_FOLDER.match(name)
        path = _m.os.path.join(temp, name)
        unsettled = []
        if m and _m.os.path.isdir(path) and not _m.os.path.islink(path) and not _m.pid_alive(int(next(g for g in m.groups() if g))) and not held_by_live_process(path, windows_settled_only=True, unsettled=unsettled):
            _m.shutil.rmtree(path, ignore_errors=True)
            if unsettled and _m.os.path.exists(path):
                _m.say(f"merge: could not remove {path}: it stays, and a process it could not read, with a parent chain it could not climb, was alive ... {WINDOWS_DEAD_PID_DEBT}")


def sweep_dead_trees(root):
    """Remove each locked worktree of ROOT in the temp folder whose lock reason is `merge tool, pid N` with N dead: a merge run that died left it.
    The tree is this tool's own, so it is dropped with force, as drop_worktree does. A live pid, an unreadable pid and any other lock stay.
    The trees are the merge-wt- ones this module makes and the merge-fresh- ones merge/launch.py makes. Run folders of dead runs go too (sweep_dead_folders).
    Then each merge-wt- and merge-fresh- folder still there, of any repo, goes when it has the tool's shape (`shape` and `holds` below), its run is
    gone and it holds no only copy (decision `leftover-temp-reap`):
    the pid in the tree's lock is dead, or, with no lock, nothing in the folder was written for one day. A tree git still knows must be clean, at a
    commit a remote has, and goes through drop_worktree. A tree git no longer knows has no such proof and goes with its files: the tool makes each tree as
    a detached checkout of a commit the repo holds, and writes no work there. A lock of another kind, a live process inside, a link, and a folder that
    cannot be read or removed stay. A git timeout in that second pass ends the pass, keeps the folder and returns."""
    # Clock: the folder listing, each hold read and each rmtree here run on a ready hook's budget (guard_merge.ready_hook_budget) when add_worktree
    # is reached from a ready page read, but none is bounded by _READ_DEADLINE, which only bounds the reads that go through sh().
    temp = _m.os.path.realpath(_m.tempfile.gettempdir())
    prefixes = ("merge-wt-", "merge-fresh-")  # add_worktree's and merge/launch.py's folders
    shape = _m.re.compile("(?:" + "|".join(prefixes) + ")[a-z0-9_]{8}")  # a prefix and mkdtemp's 8 characters
    holds = {"tree", "base-stamp.json"}  # all a maker puts in its folder; the second is the file merge_records.base_stamp_config writes  # glossary-ok: the stamp tool in actions/stamp, not a Verified line
    def untouched(path, cutoff):
        """True when nothing at or under PATH was written since CUTOFF. A link is not followed. Raises OSError on a part it cannot read."""
        todo = [path]
        while todo:
            p = todo.pop()
            if _m.os.lstat(p).st_mtime > cutoff:
                return False
            if _m.os.path.isdir(p) and _m.os.path.realpath(p) == p:
                with _m.os.scandir(p) as entries:
                    todo.extend(e.path for e in entries)
        return True

    def registration(wt):
        """-> the git dir that registers the worktree WT, or None when no git knows it. Read as files, with no git start. Raises when that cannot be told."""
        try:
            with open(_m.os.path.join(wt, ".git"), encoding="utf-8") as f:
                text = f.read().strip()
            if not text.startswith("gitdir: "):
                raise ValueError(text)
            gitdir = _m.os.path.normpath(_m.os.path.join(wt, text[len("gitdir: "):]))
            _m.os.stat(gitdir)
        except FileNotFoundError:
            return None
        return gitdir

    def sweep_folder(path, cutoff):
        wt = _m.os.path.join(path, "tree")
        # realpath differs for a link and a Windows junction, which rmtree and the reads here would otherwise go through
        if any(_m.os.path.lexists(p) and _m.os.path.realpath(p) != p for p in (path, wt)) or not _m.os.path.isdir(path):
            return
        if not set(_m.os.listdir(path)) <= holds:  # someone else's folder under the prefix: a .git of its own, or any other file
            return
        gitdir, reason, pid = registration(wt), None, None
        if gitdir:
            try:
                with open(_m.os.path.join(gitdir, "locked"), encoding="utf-8") as f:
                    reason = f.read().strip()
            except FileNotFoundError:
                pass
        if reason is not None:
            m = MERGE_LOCK.fullmatch(reason)
            if not m or _m.pid_alive(int(m.group(1))):
                return
            pid = int(m.group(1))
        elif not untouched(path, cutoff):
            return
        unsettled = []
        if held_by_live_process(path, pid, windows_settled_only=True, unsettled=unsettled):
            return
        if not gitdir:
            _m.shutil.rmtree(path, ignore_errors=True)
            return
        code, changes = _m.git(wt, "--no-optional-locks", "status", "--porcelain", "--untracked-files=all")
        if code or changes.strip():
            return
        code, refs = _m.git(wt, "for-each-ref", "--count=1", "--contains", "HEAD", "refs/remotes/")
        if code or not refs.strip():
            return
        common = _m.os.path.dirname(_m.os.path.dirname(gitdir))  # <common git dir>/worktrees/<name>
        _m.drop_worktree(common, path, wt, debt=WINDOWS_DEAD_PID_DEBT if unsettled else None)

    try:
        names = _m.os.listdir(temp)
    except OSError:
        return
    sweep_dead_folders(temp, names)
    c, out = _m.git(root, "worktree", "list", "--porcelain")
    path = None
    for line in [] if c else out.splitlines():
        if line.startswith("worktree "):
            path = _m.os.path.realpath(line[len("worktree "):])
        elif line.startswith("locked") and path:
            m = MERGE_LOCK.fullmatch(line[len("locked"):].strip())
            tmp = _m.os.path.dirname(path)
            unsettled = []
            if (m and _m.os.path.basename(path) == "tree" and _m.os.path.basename(tmp).startswith(prefixes)
                    and _m.os.path.dirname(tmp) == temp and not _m.pid_alive(int(m.group(1))) and not held_by_live_process(tmp, int(m.group(1)), windows_settled_only=True, unsettled=unsettled)):  # settled-only on Windows, else an unsettled chain would keep every stale tree
                _m.drop_worktree(root, tmp, path, debt=WINDOWS_DEAD_PID_DEBT if unsettled else None)  # a refusal names the debt only when an unsettled refused pid stood behind the hold read
    here = _m.os.path.dirname(_m.os.path.abspath(__file__))
    _m.sys.path[:0] = [_m.os.path.join(here, "..", "janitor"), _m.os.path.join(here, "..", "lint")]
    try:
        import sweep  # janitor/sweep.py
        import _test_temp  # lint/_test_temp.py
    except Exception:
        return  # no process reader or no age: nothing can be proven unheld
    # A folder with no lock names no pid, so only its age says its run is gone. The age is the one past which a run folder is dead
    # whatever its pid (decision test-temp-standard): far past any run, so one between its mkdtemp and its `worktree add` stays.
    cutoff = _m.time.time() - _test_temp.MAX_AGE
    with sweep.shared_process_table():  # macOS: one lsof for all the folders
        for name in names:
            if shape.fullmatch(name):
                try:
                    sweep_folder(_m.os.path.join(temp, name), cutoff)
                except (OSError, ValueError):
                    pass  # unreadable: it stays, and the merge goes on
                except _m.subprocess.TimeoutExpired:  # git() past a ready-page deadline (NotStarted too) or stopped on a hang
                    break  # the folder stays and the caller's work goes on


def add_worktree(root, head):
    """Make a detached, locked worktree at `head`. -> (tmp, wt). The one home of the temporary tree: open_worktree and lane_lint call it."""
    sweep_dead_trees(root)
    tmp = _m.os.path.realpath(_m.tempfile.mkdtemp(prefix="merge-wt-"))  # /var is a symlink on macOS
    wt = _m.os.path.join(tmp, "tree")
    c, out = _m.git(root, "worktree", "add", "-q", "--detach", "--lock", "--reason", f"merge tool, pid {_m.os.getpid()}", wt, head)  # a locked tree survives the janitor sweep
    if c:
        _m.shutil.rmtree(tmp, ignore_errors=True)
        raise _m.Stop("cannot make the worktree: " + out)
    return tmp, wt

def add_lane_lint_worktree(root, head):
    """add_worktree, then the lock reason gains LANE_LINT_LOCK_MARK so another lane lint can see this one. git has no relabel of a lock, and a
    `worktree unlock` then `lock` leaves the tree open to the janitor between them, so the reason file of the tree is replaced in one rename: the tree stays locked throughout.
    A failed relabel leaves the first reason, and this lint unseen, which only costs the other lint its hint. Tests patch add_worktree(root, head), so the reason is no argument of it."""
    tmp, wt = _m.add_worktree(root, head)
    c, gitdir = _m.git(wt, "rev-parse", "--absolute-git-dir")
    if not c:
        try:
            lock = _m.os.path.join(gitdir, "locked")
            with open(lock + ".new", "w", encoding="utf-8") as f:
                f.write(f"merge tool, pid {_m.os.getpid()}{LANE_LINT_LOCK_MARK}")
            _m.os.replace(lock + ".new", lock)
        except OSError:
            pass
    return tmp, wt


def other_lane_lint_pids(root):
    """-> the pids, other than this run's, of live lane lints that hold a locked merge-wt- tree of this clone: a lint that is running. A lint that waits for the CPU has made no tree yet, so it is not seen.
    Reads one `git worktree list`; a lint in another clone, container or cloud session is not seen. A read that fails sees none."""
    temp = _m.os.path.realpath(_m.tempfile.gettempdir())
    c, out = _m.git(root, "worktree", "list", "--porcelain")
    if c:
        return []
    pids, path = [], None
    for line in out.splitlines():
        if line.startswith("worktree "):
            path = _m.os.path.realpath(line[len("worktree "):])
        elif line.startswith("locked") and path:
            m = MERGE_LOCK.fullmatch(line[len("locked"):].strip())
            tmp = _m.os.path.dirname(path)
            if (m and line.rstrip().endswith(LANE_LINT_LOCK_MARK) and _m.os.path.basename(path) == "tree" and _m.os.path.basename(tmp).startswith("merge-wt-")
                    and _m.os.path.dirname(tmp) == temp and int(m.group(1)) != _m.os.getpid() and _m.pid_alive(int(m.group(1)))):
                pids.append(int(m.group(1)))
    return pids

def drop_worktree(root, tmp, wt, debt=None):
    """Remove the tree WT and its folder TMP. -> True when the folder is gone. False, after one line naming the tree, git's exit code and the first
    line of its output, when git refused the removal of a tree that was there or the folder stays: a caller must not read that tree as swept.
    DEBT, a debt record name, ends that refusal line when given (sweep_dead_trees, for a removal that rested on an unsettled refused pid)."""
    was_there = _m.os.path.exists(wt)  # git refuses a tree that is already gone, and that is no failure
    _m.git(root, "worktree", "unlock", wt)
    code, out = _m.git(root, "worktree", "remove", "--force", wt)
    _m.git(root, "worktree", "prune")
    _m.shutil.rmtree(tmp, ignore_errors=True)
    left = _m.os.path.exists(tmp)
    if (code and was_there) or left:
        first = out.splitlines()[0] if out.strip() else "no output"
        _m.say(f"merge: could not remove the worktree {_m.os.path.basename(tmp)}: git worktree remove exited {code}: {first}"
            + (f". The folder {tmp} stays." if left else ".")
            + (f" ... {debt}" if debt else ""))
        return False
    return True
