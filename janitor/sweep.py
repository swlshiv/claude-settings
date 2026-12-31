#!/usr/bin/env python3
"""The machine-wide janitor sweep.

Governed by janitor-one-machine-wide-sweep. Reaps local branches that hold no unique work
(also an only-copy one, once origin holds it) and removes git worktrees that no session still uses, across every repository the sweep is
pointed at, or discovers. Removal limits: when-a-worktree-may-be-removed. The orphan stop:
sweep-stops-proven-orphans.

Every keep-or-reap boolean comes from hooks/git_reads.py's own primitives (`resolve_default_base`,
`session_is_live`, the `branch_*` tests, `worktree_locked`, `porcelain`): dirty, locked, live,
ancestor, cherry, remote-contains. Never
re-derive one here; a second copy of that logic is the outcome to avoid. This module keeps only
orchestration: which repositories, which branches, which order, the preview report, the
tombstone, and the one-year purge.

Preview is the default. The run fetches and prunes remote-tracking refs; no branch or worktree is
deleted until `--confirm` is passed. The sweep deletes old session-state refs of MAILBOX_REPO (`state_ref_pass`). Its only
other push to a remote is to `archive/` on a repository's own origin: unless
`--no-archive-branches`, a full `--confirm` run with no deadline pushes each idle only-copy branch that has no worktree
before it deletes it (`_archive_free_branches`); a full
`--confirm` run with no deadline pushes a dirty tree's state, or a worktree's unpushed commits, before it removes that
tree (`archive_dirty_tree`, `_archive_unpushed`), and the agent-end reap pushes the ended agent's own unpushed
commits (`archive_own_tree`). The one program it can
stop is an orphaned TCP listener inside a repository this sweep already covers, once every read on it is a confirmed "yes, reap": it is orphaned (a per-OS read);
no live Claude session has a cwd in the same checkout (git_reads.py's own oracle); the current user
owns it. An unreadable answer to any one of the three means KEEP. `--confirm` signals a reapable
pid by NUMBER alone, never by a name or a command-line pattern, and never escalates past that
one signal.

Before a worktree is removed, the sweep also checks for ANY process (not only a listener) whose
cwd sits inside it, and keeps the worktree, naming the pids, when one is found. On Windows,
`git worktree remove` against a directory a live process holds open does a PARTIAL delete
(files gone, an empty directory left, the worktree still registered). Refusing to call it at all
keeps that state from happening.

Usage:
    python3 janitor/sweep.py [ROOT ...]                 # preview a sweep of the named roots
    python3 janitor/sweep.py --discover DIR              # preview a sweep of DIR's own checkouts
    python3 janitor/sweep.py ROOT --confirm              # actually reap, no deadline
    python3 janitor/sweep.py ROOT --confirm --deadline-seconds N
                                                         # the SessionEnd run: judge no tree later
                                                         # than N minus the tail row (session-end-min-useful-sweep) from the
                                                         # start of the pass. Only a run with this
                                                         # flag has a budget
    python3 janitor/sweep.py --purge                     # preview which tombstones are past a year
    python3 janitor/sweep.py --purge --confirm           # actually drop tombstones past a year

With no ROOT and no `--discover`, the sweep reads `janitor.roots` from this repository's own
settings.json. Absent, it discovers under every one of `~/Developer`, `~/Clones`, `~/src`,
`~/code`, and `~/repos` that exists on this machine, combined into one list. Present but
malformed, not a list of strings, the sweep refuses to discover
anything and says why. It never guesses at a wish it cannot read. `--discover DIR` bypasses
`janitor.roots` and the default list entirely. Discovery lists a directory's immediate children
whose `.git` is a DIRECTORY (an ordinary checkout), never a FILE (a linked worktree of some other
checkout): a linked worktree's branches already belong to its primary checkout's sweep, and
sweeping it a second time as its own "repository" would apply the keep rule against the wrong
tree entirely.
"""
import argparse
import bisect
import calendar
import concurrent.futures
import contextlib
import hashlib
import json
import math
import os
import plistlib
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from collections import Counter
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.realpath(__file__))
REPO_ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO_ROOT, "hooks"))
import git_reads  # noqa: E402  (the preview cache patches the reads where they live; no guard module loads)
import cut_list  # noqa: E402  the one home of a cut list's total line (hooks/cut_list.py)
import shared_names  # noqa: E402  the one home of the cloud test (hooks/shared_names.py)
import limits  # noqa: E402  the one home of the fixed limits (hooks/limits.py)
try:
    import proc_env  # the one home of the exec-environment tag read (hooks/proc_env.py)
except ImportError:  # a hook never dies for a missing helper; with no read, no pid is marked and nothing is stopped
    proc_env = None
try:
    import _nowindow  # the one home of a no-window child start (hooks/_nowindow.py)
except ImportError:  # a hook never dies for a missing helper (it lands a moment after the hook in an install)
    _nowindow = subprocess
try:
    import temp_sweep  # the Windows temp-folder step (janitor/temp_sweep.py)
except ImportError:  # guard.py imports this file for its sim-boot refusal; a missing step must not break it
    temp_sweep = None

OPTOUT_FILENAME = os.path.join(".claude", "janitor.json")
DEFAULT_PROTECTED_PREFIXES = ("backup/",)
TOMBSTONE_REF_PREFIX = "refs/janitor/reaped/"
TOMBSTONE_TTL_DAYS = 365  # time-pinned-ok: the owner's ruled restore window for a reaped branch (decision janitor-one-machine-wide-sweep); no outside system sets it
TOMBSTONE_TTL_MS = TOMBSTONE_TTL_DAYS * 24 * 60 * 60 * 1000
# The per-OS process reads the dead ref lock check shares (hooks/git_reads.py).
_process_cwd_linux = git_reads._process_cwd_linux
_process_cwd_windows = git_reads._process_cwd_windows
_toolhelp_process_entries = git_reads._toolhelp_process_entries


# ------------------------------------------------------------------ discovery


def discover_repos(root: str):
    """Return ROOT's immediate children that are ordinary checkouts (`.git` a directory).

    A linked worktree's `.git` is a FILE naming its own admin directory, so it never matches
    here; only a primary checkout does. Sorted for a stable, readable report.
    """
    if not root or not os.path.isdir(root):
        return []
    found = []
    for name in sorted(os.listdir(root)):
        path = os.path.join(root, name)
        if os.path.isdir(os.path.join(path, ".git")):
            found.append(path)
    return found


def discover_repos_multi(roots):
    """Combine `discover_repos` across every root in ROOTS into one de-duplicated, sorted list.
    A default or configured root LIST then behaves like one search, instead of stopping at the
    first root that happens to exist."""
    found = set()
    for root in roots:
        found.update(discover_repos(root))
    return sorted(found)


# ------------------------------------------------------------------ `janitor.roots` (settings.json)
#
# `janitor.roots`, inside THIS repository's own settings.json, read as DATA (json.load) and
# never executed. ABSENT (no settings.json, no `janitor` object, or no `roots` key inside it)
# states nothing. The caller then falls back to `default_discover_roots()`.
#
# PRESENT but malformed states a wish this function cannot read. "Malformed" means not a list,
# or a list holding a non-string. This is the same direction `load_optout` above already takes
# for `.claude/janitor.json`. Guessing wrong costs branches or checkouts that never get swept,
# and nobody notices. Refusing costs one rerun after the owner fixes the file.

def _scratch_workspace_root_candidates():
    """Claude Desktop's scratch-workspace root, one per platform. macOS:
    `~/Library/Application Support/Claude/scratch-workspaces`. Windows:
    `%APPDATA%\\Claude\\scratch-workspaces`, with APPDATA read from the environment, never a
    hardcoded user. Linux: none, because that layout is unmeasured and no path is guessed (the
    direction `load_janitor_roots_setting` takes for any wish it cannot read).

    Those leaves hold scratch files, not checkouts, so `discover_repos` (an immediate child whose
    `.git` is a directory) finds nothing there today. The root is still added: a linked worktree
    left behind there is then covered the day it appears, at no cost while it is empty."""
    if sys.platform == "darwin":
        return ("~/Library/Application Support/Claude/scratch-workspaces",)
    if sys.platform.startswith("win"):
        appdata = os.environ.get("APPDATA")
        if not appdata:
            return ()
        return (os.path.join(appdata, "Claude", "scratch-workspaces"),)
    return ()


DEFAULT_DISCOVER_ROOT_CANDIDATES = (
    ("~/Developer", "~/Clones", "~/src", "~/code", "~/repos") + _scratch_workspace_root_candidates()
)


def default_discover_roots():
    """Every one of DEFAULT_DISCOVER_ROOT_CANDIDATES that exists on this machine, in that fixed
    order. Clones can be split across several of these directories, so it does not stop at the
    first hit.

    `os.path.normpath` is applied to each candidate. Each is written POSIX-style, like
    `~/Developer`, and `os.path.expanduser` replaces only the leading `~`. On Windows the result
    then mixes both separators in one path, which plain string equality sees as a different path
    from the same directory built with `os.path.join`. `discover_repos_multi` de-duplicates with
    a `set()`, a plain string match, so `normpath` fixes every candidate once, where they all
    pass.
    """
    return [os.path.normpath(path)
            for path in (os.path.expanduser(c) for c in DEFAULT_DISCOVER_ROOT_CANDIDATES)
            if os.path.isdir(path)]


def default_settings_path() -> str:
    return os.path.join(REPO_ROOT, "settings.json")


def load_janitor_roots_setting(settings_path=None):
    """Return (roots, ok).

    `roots` is None when the `janitor.roots` key is ABSENT: the caller then falls back to
    `default_discover_roots()`. `roots` is the configured list, each entry `os.path.expanduser`
    -ed, when the key is present and well shaped.

    `ok` is False when settings.json exists but cannot be parsed as one JSON object. It is also
    False when the top-level `janitor` value is present but is not an object. It is False too
    when `janitor.roots` IS present but is not a list of strings. In every one of those cases
    the caller refuses to discover anything rather than trust a default it was not asked for.
    """
    path = settings_path or default_settings_path()
    if not os.path.isfile(path):
        return None, True
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except Exception:
        return None, False
    if not isinstance(data, dict):
        return None, False
    janitor_cfg = data.get("janitor")
    if janitor_cfg is None:
        return None, True
    if not isinstance(janitor_cfg, dict):
        return None, False
    if "roots" not in janitor_cfg:
        return None, True
    roots = janitor_cfg["roots"]
    if not isinstance(roots, list) or not all(isinstance(item, str) for item in roots):
        return None, False
    return [os.path.expanduser(item) for item in roots], True


# ------------------------------------------------------------------ the opt-out file
#
# `.claude/janitor.json`, inside the repository, read as DATA (json.load) and never executed.
# Absent means swept, with the default protected prefix `backup/` alone. `"sweep": false` opts
# the whole repository out. `"protectedPrefixes"` adds more prefixes beside `backup/`.
#
# A present file that cannot be parsed is an UNREADABLE subject, same direction as refusal 7: the
# sweep does not know what this repository asked for, so it reaps nothing here rather than guess
# that an unreadable "no" meant "yes".


def load_optout(root: str):
    """Return (sweep_enabled, protected_prefixes, ok).

    ok is False when the file exists but could not be read as one JSON object, or when a key it
    DOES hold is not shaped the way that key means: a `sweep` value that is not a boolean, or a
    `protectedPrefixes` value that is not a list of strings. In every one of those cases the
    caller refuses the whole repository rather than trust a default.

    A key that is ABSENT is different: an absent key states nothing, and the owner's choice was
    auto-on, so the default still applies. But a key that IS present and malformed states a
    wish the sweep cannot read. Guessing at that wish is the one error that costs work: guess
    wrong on `sweep` and a repository that opted out gets swept and loses branches; guess wrong
    on `protectedPrefixes` and a repository silently protects nothing. Refusing the repository
    costs one rerun after the owner fixes the file. Guessing costs branches that do not come
    back.
    """
    return _optout_fields(read_optout(root))


def _optout_fields(data):
    """(sweep_enabled, protected_prefixes, ok) from `read_optout`'s dict (None means unreadable)."""
    if data is None:
        return False, (), False
    sweep_enabled = data.get("sweep", True)
    prefixes = list(DEFAULT_PROTECTED_PREFIXES)
    for item in data.get("protectedPrefixes", []):
        if item:
            prefixes.append(item)
    return sweep_enabled, tuple(prefixes), True


def read_optout(root: str):
    """The one reader of `.claude/janitor.json`: its keys as a dict ({} when the file is absent),
    or None when the file is unreadable or a key it holds is mis-shaped (`sweep` or `noArchive` not a
    boolean, `protectedPrefixes`, `huskNames` or `buildDirs` not a list of strings). The retired
    `archiveDirtyPublic` key is not read, whatever it holds: every repository archives a dirty tree.
    `load_optout` and `find_husks` both read through this."""
    path = os.path.join(root, OPTOUT_FILENAME)
    if not os.path.isfile(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except Exception:
        return None
    if not isinstance(data, dict):
        return None
    if "noArchive" in data and not isinstance(data["noArchive"], bool):
        return None
    if "sweep" in data and not isinstance(data["sweep"], bool):
        return None
    for key in ("protectedPrefixes", "huskNames", "buildDirs"):
        if key in data and (not isinstance(data[key], list)
                            or not all(isinstance(item, str) for item in data[key])):
            return None
    return data


# ------------------------------------------------------------------ reading a repository's state


def list_local_branches(where: str):
    """Return every local branch's short name, or None when the read failed."""
    answer = git_reads._git(where, "for-each-ref", "--format=%(refname:short)", "refs/heads")
    if answer is None or answer.returncode != 0:
        return None
    return [line.strip() for line in answer.stdout.splitlines() if line.strip()]


def merged_batch(where: str, base: str):
    """The local branches already in BASE, from ONE `for-each-ref --merged`: {"base": BASE,
    "names": the branch names, "tips": their commit ids}. None when the read failed. A branch is in
    the batch exactly when `merge-base --is-ancestor <branch> BASE` would say yes. It proves "in
    main" for every branch and every worktree HEAD at once. What it does not hold is asked of the
    repository one by one (`cherry`), and a read that fails keeps."""
    answer = git_reads._git(where, "for-each-ref", "--merged=" + base,
                        "--format=%(objectname) %(refname:short)", "refs/heads")
    if answer is None or answer.returncode != 0:
        return None
    names, tips = set(), set()
    for line in answer.stdout.splitlines():
        sha, _, name = line.strip().partition(" ")
        if sha and name:
            names.add(name)
            tips.add(sha)
    return {"base": base, "names": names, "tips": tips}


def _unmerged_heads(where: str, entries, base: str):
    """The HEADs of ENTRIES (`parse_worktree_list`) that hold a commit BASE lacks, from ONE `rev-list`, or
    None when the read failed. A HEAD git no longer has is not in the set, so its tree is judged by its own reads."""
    heads = sorted({e["head"] for e in entries if e.get("head") and e["head"].strip("0")})
    if not heads:
        return set()
    answer = git_reads._git(where, "rev-list", "--ignore-missing", "--stdin", stdin=git_reads.rev_input(heads, [base]))
    if answer is None or answer.returncode != 0:
        return None
    return set(answer.stdout.split()).intersection(heads)


def _is_linked_worktree(path: str) -> bool:
    """True when PATH's own git directory is not the clone's common one, read from files with no git process. False for a
    primary checkout and for a layout the files do not give: the caller then asks git (`_is_primary_checkout`)."""
    common = git_reads._common_dir_from_files(path)
    try:
        named = git_reads._first_line(os.path.join(path, ".git"))  # a primary checkout's `.git` folder raises here
    except (OSError, UnicodeDecodeError):
        return False
    own = os.path.realpath(os.path.join(path, named[len("gitdir: "):].strip()))
    return common is not None and os.path.normcase(own) != os.path.normcase(common)


def _short_branch_ref(ref: str) -> str:
    prefix = "refs/heads/"
    return ref[len(prefix):] if ref.startswith(prefix) else ref


def parse_worktree_list(where: str):
    """Return every registered worktree of `where`'s clone as a dict, or None when unreadable.

    Same block shape git_reads.worktree_locked already parses (`--porcelain`, blocks separated by a
    blank line); this reads the whole listing instead of one target, because the sweep needs the
    full set: which branch each worktree holds (for the checked-out refusal) and which path to
    decide on next.
    """
    answer = git_reads._git(where, "worktree", "list", "--porcelain")
    if answer is None or answer.returncode != 0:
        return None
    entries = []
    for block in answer.stdout.split("\n\n"):
        lines = block.splitlines()
        if not lines or not lines[0].startswith("worktree "):
            continue
        entry = {
            "path": lines[0][len("worktree "):].strip(),
            "branch": None,
            "bare": False,
            "detached": False,
            "locked_reason": None,
            "prunable": False,
            "head": None,
        }
        for line in lines[1:]:
            if line.startswith("branch "):
                entry["branch"] = _short_branch_ref(line[len("branch "):].strip())
            elif line.startswith("HEAD "):
                entry["head"] = line[len("HEAD "):].strip()
            elif line == "bare":
                entry["bare"] = True
            elif line == "detached":
                entry["detached"] = True
            elif line == "prunable" or line.startswith("prunable "):
                entry["prunable"] = True
            elif line == "locked" or line.startswith("locked "):
                entry["locked_reason"] = line[len("locked"):].strip() or "locked"
        entries.append(entry)
    return entries


# ------------------------------------------------------------------ the branch keep rule
#
# The REAP-OR-KEEP answer is git_reads.branch_proof(where, base, branch) alone, the same three tests
# git_reads.branch_is_empty runs: ancestor, then cherry-empty, then remote-contains, any one passing
# proves the work survives the branch, None (any test could not be read) means keep. Its answer
# is also the label of the test that passed. The refusals ahead of it (default branch, protected
# prefix, checked out) are the only things added here, and they can only turn a reap into a keep.


def decide_branch(where: str, base: str, branch: str, protected_prefixes, checked_out_branches,
                  batch=None):
    """Return one decision dict: {"name", "action": "reap"|"keep", "reason"}. BATCH
    (`merged_batch`) answers the ancestor test for every branch at once; None reads it per branch."""
    if branch in ("main", "master"):
        return {"name": branch, "action": "keep", "reason": "default-branch"}
    for prefix in protected_prefixes:
        if branch.startswith(prefix):
            return {"name": branch, "action": "keep", "reason": "protected-prefix:" + prefix}
    if branch in checked_out_branches:
        return {"name": branch, "action": "keep", "reason": "checked-out"}
    label = git_reads.branch_proof(where, base, branch,
                               None if batch is None else branch in batch["names"])
    if label is None:
        return {"name": branch, "action": "keep", "reason": "unreadable-subject: " + NO_MERGED}
    if label is False:
        return {"name": branch, "action": "keep", "reason": "only-copy"}
    if label == "on-remote" and _fetch_throttled(where):
        # A throttled run skipped the fetch, so the remote-tracking refs may be 10 minutes old and
        # an on-remote read could name a head the remote has since lost. A branch merged into the
        # base (ancestor, cherry-empty) needs no remote read and still goes.
        return {"name": branch, "action": "keep", "reason": "unreadable-subject: fetch throttled"}
    return {"name": branch, "action": "reap", "reason": label}


# ------------------------------------------------------------------ the worktree keep rule
#
# Every boolean (dirty, locked, live) is git_reads' own primitive (git_reads.porcelain,
# git_reads.worktree_locked, git_reads.worktree_live_session), read in the order
# guard_core.worktree_remove_subject uses. This function adds only the "which one refused" label.
# The "never touch the primary checkout" exclusion is decided in `sweep_repo`, before
# `decide_worktree` is called, by `_is_primary_checkout` below.


def _is_primary_checkout(entry_path: str):
    """True when `entry_path` IS the repository's one primary checkout, False for a linked
    worktree, None when the read failed.

    Ask git which path is primary; never compare against the `root` argument. `sweep_repo` can be
    called with a linked worktree's own path, and the real primary checkout would then stop
    matching `root`, stop being excluded, and be judged like any worktree. Git's own refusal to
    remove a main working tree is not a guard this program may lean on
    (verification-recovery-independent-of-state).

    Every worktree of one clone shares one git directory (`--git-common-dir`). The primary
    checkout is the one worktree whose OWN git directory (`--git-dir`) equals it. A linked
    worktree's own git directory is `<common>/worktrees/<name>`, so the two never match. This is
    the read `hooks/git_reads.py.is_worktree` makes, run here per entry.
    """
    answer = git_reads._git(entry_path, "rev-parse", "--git-dir", "--git-common-dir")
    if answer is None or answer.returncode != 0:
        return None
    lines = answer.stdout.splitlines()
    if len(lines) < 2:
        return None
    try:
        own = os.path.normcase(os.path.realpath(os.path.join(entry_path, lines[0].strip())))
        common = os.path.normcase(os.path.realpath(os.path.join(entry_path, lines[1].strip())))
    except Exception:
        return None
    return own == common


# Claude Code names an agent's worktree `agent-<id>` for an Agent tool agent and `wf_<run>-<n>` for a
# workflow agent, and its lock holds the same name. The `wf_` form has one home, here.
WF_TREE_NAME_RE = re.compile(r"wf_[0-9a-f]+-[0-9a-f]+-\d+")
AGENT_LOCK_RE = re.compile(r"^claude agent (?:agent-[\w-]+|" + WF_TREE_NAME_RE.pattern
                           + r") \(pid (\d+)(?: start (.+))?\)$")
LOCK_DATE_FORMAT = "%a %b %d %H:%M:%S %Y"  # the date form of a lock's start, in UTC


def _ticks_lock_stale(pid: int, ticks: int):
    """The `stale_agent_lock_verdict` answer for a lock `(pid N start S)` whose S is clock ticks since
    boot, the harness's own form (measured: host pid 159 holds start 181, field 22 of /proc/159/stat).
    Linux only: True when pid N is gone or its field 22 is not S (the pid was reused), False when it is
    S. None where /proc cannot answer, on any other platform too, since its unit there is unmeasured:
    the host is then unproven, and the caller keeps the tree and stops nothing."""
    if not sys.platform.startswith("linux"):
        return None
    try:
        return _proc_start_ticks(pid) != ticks
    except (FileNotFoundError, ProcessLookupError):
        return True
    except (OSError, ValueError, IndexError):
        return None


def _proc_start_ticks(pid: int) -> int:
    """Field 22 of /proc/PID/stat: PID's start in clock ticks since boot. Raises where it cannot be read."""
    with open("/proc/%d/stat" % pid, encoding="utf-8") as handle:
        text = handle.read()
    return int(text.rsplit(")", 1)[1].split()[22 - 3])  # fields after ')' start at field 3


def stale_agent_lock_verdict(reason: str):
    """True when REASON is a claude agent lock that may go. Three forms: the Agent tool's own
    lock `claude agent agent-<id> (pid N start <date>)`, the harness's live form
    `claude agent agent-<id> (pid N start <ticks>)` (S is clock ticks since boot; Linux only,
    `_ticks_lock_stale`), and `claude agent agent-<id> (pid N)` with no start time. N is the HOST
    claude process, not the agent.
    A workflow agent's lock is the same three forms with `wf_<run>-<n>` for `agent-<id>`.
    A lock goes when N is dead; with a start time, also when N is alive with another start time (pid
    reuse). LIMIT: with no start time there is no pid-reuse check, so a dead host whose pid a live
    process now holds keeps its lock. False when the holder still runs, or the reason is any other
    lock. None when the start time or the process read could not tell. Only True lets a lock go."""
    found = AGENT_LOCK_RE.match(reason or "")
    if not found:
        return False
    pid, start = int(found.group(1)), found.group(2)
    if start is not None and start.isdigit():  # the harness's live form: clock ticks since boot
        return _ticks_lock_stale(pid, int(start))
    locked_ms = None
    if start is not None:
        try:
            # The lock's date is UTC, so it is read with timegm, never mktime.
            locked_ms = calendar.timegm(time.strptime(start, LOCK_DATE_FORMAT)) * 1000
        except Exception:
            return None
    actual = git_reads._process_start_ms(pid)
    if actual is git_reads.PROCESS_START_UNREADABLE:
        return None
    if actual is None:
        return True
    if locked_ms is None:
        return False
    return abs(actual - locked_ms) > git_reads.SESSION_LIVE_TOLERANCE_MS


def _unread_lock_start(reason: str) -> str:
    """The phrase for an agent lock REASON whose `stale_agent_lock_verdict` is None: NO_LOCK when its
    start date cannot be parsed, else NO_PROCESSES, since the process's start time was not read."""
    start = AGENT_LOCK_RE.match(reason).group(2)
    if start is not None and not start.isdigit():
        try:
            time.strptime(start, LOCK_DATE_FORMAT)
        except ValueError:
            return NO_LOCK
    return NO_PROCESSES


def finish_gated_lock_verdict(reason: str, finished: bool):
    """`stale_agent_lock_verdict`, except that a live-form lock (start S in clock ticks) whose host
    is gone reads as held unless FINISHED, the proof that the agent finished (`agent_finished`). A
    dead host names no process to rule out, so a shell the agent left may still be in its tree.
    The date-form lock and the lock with no start time keep their own verdict."""
    stale = stale_agent_lock_verdict(reason)
    if stale is True and not finished:
        found = AGENT_LOCK_RE.match(reason or "")
        if found and (found.group(2) or "").isdigit():
            return False
    return stale


MAX_CLIMB = 64  # fixed depth bound against a pid cycle, never a real tree this deep


def _parent_pid(pid: int):
    """The parent pid of PID, or None when it cannot be read."""
    if sys.platform.startswith("win"):
        return _parent_pid_windows(pid)
    try:
        answer = _nowindow.run(["ps", "-o", "ppid=", "-p", str(pid)],
                               capture_output=True, text=True, timeout=5)
        return int(answer.stdout.strip()) if answer.returncode == 0 else None
    except Exception:
        return None


def _started_later(parent_start: int, child_start: int) -> bool:
    """True when the process named as a parent started after its child, so it is not the parent:
    Windows keeps the number of an ended parent and may give it to a new process."""
    gap_ms = parent_start - child_start
    if sys.platform.startswith("win"):
        return gap_ms > 0  # Windows stores each start in milliseconds
    # The POSIX read is whole seconds, and Linux `ps` adds them to a boot time it reads again on each run, so a true
    # parent can read one step after its child.
    return gap_ms > limits.limit("ps-lstart-step") * 1000


def own_agent_lock_verdict(reason: str):
    """True when REASON is an Agent-tool lock whose live holder is this process or one of its
    ancestors (the calling session's own Claude process). False for any other reason, or a holder
    outside the ancestry. A parent number counts only when that process started no later than its
    child (`_started_later`). None when a pid or start read could not tell. The caller still owns the
    clean, merged, idle, session and process checks: this reads the holder only. Cost: one parent read
    and one start read per step of the climb (on macOS and Linux each is a `ps` run)."""
    found = AGENT_LOCK_RE.match(reason or "")
    if not found:
        return False
    alive = stale_agent_lock_verdict(reason)
    if alive is not False:
        return None if alive is None else False
    holder = int(found.group(1))
    current = os.getpid()
    started = git_reads._process_start_ms(current)
    for _ in range(MAX_CLIMB):
        if current == holder:
            return True
        if current <= 1:
            return False
        parent = _parent_pid(current)
        if parent is None:  # Windows still names a parent that has ended: the ancestry ends there, and nothing was unread
            return None if pid_alive(current) else False
        parent_started = git_reads._process_start_ms(parent)
        if parent_started is None:  # the parent is not running: the ancestry ends
            return False
        if git_reads.PROCESS_START_UNREADABLE in (started, parent_started):
            return None
        if started is None or _started_later(parent_started, started):
            return False
        current, started = parent, parent_started
    return None


def _own_lock_ready(where: str, path: str, batch, idle):
    """True when a tree held by the caller's own agent lock may go: merged into the default
    branch, and idle AGENT_END_IDLE_SECONDS even under --attended. IDLE is the read taken before
    any `git status`, which can rewrite the index. None when the merged read failed; an
    unread IDLE is False."""
    if idle is None or idle < AGENT_END_IDLE_SECONDS:
        return False
    return _merged_read(where, path, batch)


_LIVE_HEADS = None  # a dict while `main` runs: one ls-remote per remote per repository per run


def _common_dir_key(path: str):
    common = git_reads._git(path, "rev-parse", "--path-format=absolute", "--git-common-dir")
    if common is None or common.returncode != 0 or not common.stdout.strip():
        return None
    return os.path.normcase(common.stdout.strip())


def _session_end_bound(seconds):
    """The `git_reads` bound arguments of a read whose SessionEnd run keeps a total-time limit of `seconds`. That run, inside
    `reads_bounded` with no argument, and a copy with no hang check have no default stop. Every other run names no bound,
    so its read stops on a hang (decision hang-stop)."""
    return {"timeout": seconds} if git_reads._default_bound() == (None, None) else {}


def _live_remote_heads(path: str):
    """The SHAs of every head the repository's remotes list NOW (`git ls-remote --heads`, which
    moves no ref; the run's own `fetch --prune` is `_fetch_prune`), or None when any read failed.
    A head whose commit this clone lacks is dropped, because `rev-list` fails on an unknown SHA.
    A dropped head can sit above a commit the clone has, so dropping it can only make a tree read
    unpushed, and an unpushed tree is kept unless it is merged. Local refs/remotes/* are not used: they lag the remote."""
    key = _common_dir_key(path)
    if key is None:
        return None
    if _LIVE_HEADS is not None and _LIVE_HEADS.get((key, "throttled")):
        return None  # a fetch within the window: no ls-remote either; every tree then reads unsettled and is kept
    if _LIVE_HEADS is not None and key in _LIVE_HEADS:
        return _LIVE_HEADS[key]
    shas = set()
    remotes = git_reads._git(path, "remote")
    if remotes is None or remotes.returncode != 0:
        shas = None
    else:
        for remote in remotes.stdout.split():
            listed = git_reads.ls_remote_heads(path, remote)
            if listed is None:
                shas = None
                break
            shas.update(listed)
    if shas:
        held = git_reads._git(path, "cat-file", "--batch-check", stdin="".join(sha + "\n" for sha in sorted(shas)))
        if held is None or held.returncode != 0:
            shas = None
        else:
            shas -= {line.split()[0] for line in held.stdout.splitlines() if line.endswith(" missing")}
    if _LIVE_HEADS is not None:
        _LIVE_HEADS[key] = shas
    return shas


def _unpushed_among(path: str, heads, live):
    """The subset of HEADS (commit SHAs) with a commit no head in LIVE reaches, or None when git
    could not tell: ONE `rev-list --stdin` for all of HEADS. rev-list names every commit
    reachable from HEADS and not from LIVE; a head is pushed exactly when it is not named."""
    heads = sorted(set(heads))
    if not heads:
        return set()
    if not live:  # no remote head at all: nothing is pushed, and no walk is needed to say so
        return set(heads)
    answer = git_reads._git(
        path, "rev-list", "--stdin",
        stdin="".join(h + "\n" for h in heads) + "--not\n" + "".join(sha + "\n" for sha in sorted(live)),
        **_session_end_bound(30))
    if answer is None or answer.returncode != 0:
        return None
    named = set(answer.stdout.split())
    return {h for h in heads if h in named}


def _pushed_cache(path: str):
    """This run's {commit SHA: pushed?} for the repository PATH is in, or None with no run."""
    if _LIVE_HEADS is None:
        return None
    key = _common_dir_key(path)
    return None if key is None else _LIVE_HEADS.setdefault((key, "pushed"), {})


def prime_pushed(root: str, entries):
    """Settle every worktree HEAD of ROOT's repository in one rev-list, so `fully_pushed` does
    not run one per tree (measured: the per-tree reads are why a sweep outran its 25 s). Only
    inside a `main` run. A failed read caches nothing: each tree then asks for itself."""
    cache = _pushed_cache(root)
    live = _live_remote_heads(root) if cache is not None else None
    if live is None:
        return
    heads = {e["head"] for e in entries
             if not e.get("bare") and e.get("head") and set(e["head"]) != {"0"}}
    unpushed = _unpushed_among(root, heads - set(cache), live)
    if unpushed is not None:
        cache.update({h: h not in unpushed for h in heads if h not in cache})


def fully_pushed(path: str):
    """True when every commit on HEAD is reachable from a head the remote lists now (a detached
    HEAD counts too), False when one is not, None when git could not tell: ls-remote failed
    or rev-list failed. A live SHA missing locally is dropped, not unreadable. Every reap needs it, not only a
    stale agent lock: a lane always commits, and a detached HEAD has no branch to tombstone.
    HEAD is read now; `prime_pushed` may already have settled that commit this run."""
    live = _live_remote_heads(path)
    if live is None:
        return None
    head = git_reads._git(path, "rev-parse", "HEAD")
    if head is None or head.returncode != 0 or not head.stdout.strip():
        return None
    head = head.stdout.strip()
    cache = _pushed_cache(path)
    if cache is not None and head in cache:
        return cache[head]
    unpushed = _unpushed_among(path, [head], live)
    if unpushed is None:
        return None
    if cache is not None:
        cache[head] = head not in unpushed
    return head not in unpushed


STRICT_IDLE_SECONDS = 60 * 60  # a tree needs 1 hour of git quiet
# A pushed, clean, NOT merged tree is removable once it is idle this long
# (when-a-worktree-may-be-removed).
STRICT_UNMERGED_IDLE_SECONDS = 24 * 60 * 60


def worktree_idle_seconds(path: str, now=None):
    """Seconds since the newest git activity in worktree PATH, or None when it cannot be read.
    NOW is the clock in epoch seconds; None means the clock at the call.
    Activity is the newest mtime of the worktree's own admin files: index, HEAD, logs/HEAD under
    `.git/worktrees/<name>`. HEAD must exist; a missing index or log is skipped."""
    answer = git_reads._git(path, "rev-parse", "--absolute-git-dir")
    if answer is None or answer.returncode != 0 or not answer.stdout.strip():
        return None
    admin = answer.stdout.strip()
    try:
        newest = os.stat(os.path.join(admin, "HEAD")).st_mtime
    except OSError:
        return None
    for name in ("index", os.path.join("logs", "HEAD")):
        try:
            newest = max(newest, os.stat(os.path.join(admin, name)).st_mtime)
        except OSError:
            pass
    return (time.time() if now is None else now) - newest


UNMERGED_REASON = "unmerged: HEAD has a commit the default branch lacks"

# What a failed read could not read. A keep from such a read says which one (`_blind`).
NO_STATUS = "git status could not be read"
NO_IGNORED = "git status --ignored could not be read"
NO_IDLE = "the idle time could not be read"
NO_PUSHED = "the pushed check could not be read"
NO_MERGED = "the merged check could not be read"
NO_TRACKING = "the remote-tracking refs could not be read"
NO_DIRTY = "the dirty files could not be read"
NO_UNPUSHED = "the unpushed commits could not be read"
UNMERGED_PATH = "the index holds an unmerged path"
NO_STOPPED = "the markers of a stopped operation could not be read"
NO_HIDDEN = "the files under assume-unchanged or skip-worktree could not be read"
NO_PRIMARY = "the primary checkout could not be read"
NO_SESSIONS = "the session records could not be read"
NO_PROCESSES = "the process table could not be read"
NO_PARENT = "the parent process could not be read"
NO_OWNER = "the process owner could not be read"
NO_UNCOMMITTED = "the uncommitted work could not be read"
NO_FOLDER = "the folder could not be listed"
NO_LOCK = "the lock could not be read"
NO_OPTOUT = "the opt-out file could not be read"
NO_TASK = "the agent's background task list could not be read"


def _blind(path: str, what: str):
    """The keep decision for tree PATH after a failed read, WHAT naming it (one of the `NO_` phrases)."""
    return {"path": path, "action": "keep", "reason": "unreadable-subject: " + what}


def _is_blind(reason: str) -> bool:
    """True for the reason of a keep that a failed read made, named or not."""
    return reason.startswith("unreadable-subject")


# {tree path: the tracked files not on disk at its last `_hidden_edit_keep` listing}. `remove_worktree` takes
# the entry: the listing it asks for just before a remove then tells what that remove deleted, at no git start.
_MISSING_AT_LISTING = {}


def _hidden_edit_keep(path: str):
    """The keep decision for tree PATH when a file under assume-unchanged or skip-worktree is on disk and
    differs from its index entry, so git status does not show the edit, or when a read failed. Else None.
    The same listing fills _MISSING_AT_LISTING."""
    # Without the setting, git shows no skip-worktree bit on a present file outside a sparse cone.
    listed = git_reads._git(path, "-c", "sparse.expectFilesOutsideOfPatterns=true",
                            "ls-files", "-v", "-s", "--deleted", "-z", binary=True)
    if listed is None or listed.returncode != 0:
        return _blind(path, NO_HIDDEN)
    differs, files = [], {}  # FILES: {name: blob} of the flagged regular files on disk
    gone = _MISSING_AT_LISTING[path] = set()
    for record in listed.stdout.split(b"\0"):
        head, _, raw = record.partition(b"\t")
        parts = head.decode("ascii", "replace").split()
        if len(parts) == 4 and parts[0] in ("R", "r"):
            gone.add(raw)
        if len(parts) != 4 or not (parts[0].islower() or parts[0] == "S"):  # lowercase: assume-unchanged
            continue
        mode, blob, name = parts[1], parts[2], os.fsdecode(raw)
        full = os.path.join(path, name)
        try:
            kind = os.lstat(full).st_mode
            if mode == "120000" and stat.S_ISLNK(kind):
                target = os.fsencode(os.readlink(full))
                made = hashlib.new("sha256" if len(blob) == 64 else "sha1", b"blob %d\0" % len(target) + target)
                if made.hexdigest() != blob:
                    differs.append(name)
            elif mode.startswith("100") and stat.S_ISREG(kind):
                files[name] = blob
            elif not (mode == "160000" and stat.S_ISDIR(kind) and not os.listdir(full)):
                differs.append(name)  # another type than the index holds
        except (FileNotFoundError, NotADirectoryError):
            continue
        except OSError:
            return _blind(path, NO_HIDDEN)
    if files:
        # One run, with the filters and line endings of each path applied. A name that could end or open a
        # line of the input is C-quoted.
        asked = b"".join(
            (b'"%s"' % raw.replace(b"\\", b"\\\\").replace(b'"', b'\\"').replace(b"\n", b"\\n").replace(b"\r", b"\\r")
             if raw.startswith(b'"') or b"\n" in raw or b"\r" in raw else raw) + b"\n"
            for raw in map(os.fsencode, files))
        hashed = git_reads._git(path, "hash-object", "--stdin-paths", stdin=asked, binary=True)
        made = [] if hashed is None or hashed.returncode != 0 else hashed.stdout.decode("ascii", "replace").split()
        if len(made) != len(files):
            return _blind(path, NO_HIDDEN)
        differs += [name for (name, blob), got in zip(files.items(), made) if got != blob]
    if not differs:
        return None
    return {"path": path, "action": "keep", "reason":
            "hidden-edit: %s differs from the index under assume-unchanged or skip-worktree" % min(differs)}


def _merged_read(where: str, path: str, batch=None):
    """True when HEAD in PATH holds no commit the default branch lacks, by ancestry or by patch
    (docs/decisions/branch-redundant-by-patch.md). False when it holds one. None
    when git could not tell. HEAD is read in the worktree itself, never in WHERE. One home: the
    strict keep and the unpushed keep both ask it. BATCH (`merged_batch`) holds the commits that
    are in the default branch: a HEAD in it is merged with no further read. Any other HEAD is
    asked of git as before (ancestry, then patch), and the default branch is read once. A BATCH of
    only `{"patch": False}` holds no commits and asks for ancestry alone (agent end)."""
    patch = (batch or {}).get("patch", True)
    if batch is not None and patch:
        head = git_reads._git(path, "rev-parse", "HEAD")
        if head is None or head.returncode != 0 or not head.stdout.strip():
            return None
        if head.stdout.strip() in batch["tips"]:
            return True
        base = batch["base"]
    else:
        base = git_reads.resolve_default_base(where)
    if base is None:
        return None
    merged = git_reads.branch_is_ancestor(path, base, "HEAD")
    if merged is False and patch:
        merged = git_reads.branch_cherry_empty(path, base, "HEAD")
    return merged


def _strict_keep(where: str, path: str, idle, batch=None, fast=False):
    """The keep decision a run adds unless a person passed --attended, or None when the tree is merged and idle.
    Merged: HEAD holds no commit the default branch lacks, by ancestry or by patch
    (docs/decisions/branch-redundant-by-patch.md). Pushed alone is not merged,
    except after STRICT_UNMERGED_IDLE_SECONDS: the caller already kept an unpushed tree, so an
    unmerged tree here is pushed. FAST: no push was read, so an unmerged tree is always kept."""
    merged = _merged_read(where, path, batch)
    if merged is None:
        return _blind(path, NO_MERGED)
    if not merged:
        if fast:
            return {"path": path, "action": "keep",
                    "reason": UNMERGED_REASON}
        if idle is None:
            return _blind(path, NO_IDLE)
        if idle >= STRICT_UNMERGED_IDLE_SECONDS:
            return None
        return {"path": path, "action": "keep",
                "reason": UNMERGED_REASON}
    if idle is None:
        return _blind(path, NO_IDLE)
    if idle < STRICT_IDLE_SECONDS:
        return {"path": path, "action": "keep",
                "reason": "recently-active: git activity %d minutes ago" % (idle // 60)}
    return None


AGENT_IDLE_SECONDS = 4 * 60 * 60  # a finished agent's tree needs 4 hours of quiet


def _is_agent_worktree(where: str, path: str) -> bool:
    """True when PATH is an agent's worktree: `<WHERE>/.claude/worktrees/agent-*` or
    `wf_<run>-<n>`, directly under that folder."""
    def norm(p):
        return os.path.normcase(os.path.realpath(p))
    parent, name = os.path.split(norm(path))
    return (parent == norm(os.path.join(where, ".claude", "worktrees"))
            and (name.startswith("agent-") or WF_TREE_NAME_RE.fullmatch(name) is not None))


def _under_worktrees(where: str, path: str) -> bool:
    """True when PATH sits directly under `<WHERE>/.claude/worktrees/`."""
    home = os.path.join(where, ".claude", "worktrees")
    return os.path.normcase(os.path.dirname(os.path.realpath(path))) == os.path.normcase(os.path.realpath(home))


def _agent_rule_keep(kept: dict, idle):
    """The agent rule (when-a-worktree-may-be-removed). It ADDS removals to the older unattended
    rulings and never narrows them. The caller runs it for an agent's tree (`_is_agent_worktree`)
    that those rulings keep (KEPT is their decision), after the clean, lock, session and
    live-ls-remote reads passed. Returns a keep decision, or None when the tree may go: idle 4
    hours, and HEAD on a remote-tracking ref (`git branch -r --contains`). A keep that came from
    a failed read (`unreadable-subject`, an unreadable idle time included) stays, and so does a
    failed read here."""
    path = kept["path"]
    if _is_blind(kept["reason"]):
        return kept
    if idle < AGENT_IDLE_SECONDS:
        return {"path": path, "action": "keep",
                "reason": "recently-active: git activity %d minutes ago" % (idle // 60)}
    return _remote_tracking_keep(path)


def _remote_tracking_keep(path: str):
    """A keep decision unless HEAD of PATH is on a remote-tracking ref (`git branch -r --contains`),
    else None. A failed read keeps. One home: the agent rule and the agent-end rule both ask it."""
    contains = git_reads._git(path, "branch", "-r", "--contains", "HEAD")
    if contains is None or contains.returncode != 0:
        return _blind(path, NO_TRACKING)
    if not contains.stdout.strip():
        return {"path": path, "action": "keep",
                "reason": "unpushed: HEAD is on no remote-tracking ref"}
    return None


def _stopped_work(path: str):
    """`(why, merge_heads)` from the marker files in PATH's git directory, with no git start. WHY names a stopped
    operation or a held autostash that keeps the tree, or is "". MERGE_HEADS holds the commits of an open merge.
    None when a read failed."""
    try:
        admin = git_reads.checkout_git_dir(path)
        if admin is None:
            return None
        names = set(os.listdir(admin))
        merge_heads = []
        if "MERGE_HEAD" in names:
            with open(os.path.join(admin, "MERGE_HEAD"), encoding="ascii") as handle:
                merge_heads = handle.read().split()
            if not merge_heads or not all(map(git_reads._is_hex_id, merge_heads)):
                return None
    except (OSError, UnicodeDecodeError):
        return None
    why = ""
    # REBASE_HEAD can outlive its rebase, so only the state folders say one is open.
    refs = [ref[:-len("_HEAD")].lower().replace("_", "-") for ref in git_reads.CONFLICT_STATE_REFS
            if ref in names and ref not in ("MERGE_HEAD", "REBASE_HEAD")]
    if names.intersection(git_reads.REBASE_STATE_DIRS):
        am = os.path.exists(os.path.join(admin, "rebase-apply", "applying"))
        why = "an am is in progress" if am else "a rebase is in progress"
    elif refs:
        why = "a %s is in progress" % refs[0]
    elif "sequencer" in names:  # a series of picks or reverts, between two commits
        why = "a cherry-pick or revert series is in progress"
    elif "BISECT_LOG" in names:
        why = "a bisect is in progress"
    elif "MERGE_AUTOSTASH" in names:
        why = "a merge autostash is held"
    return why, merge_heads


def _held_by_stopped_work(root: str):
    """`{branch: operation}` for each branch that a stopped rebase or bisect holds, in any worktree of ROOT's
    clone, or None when a marker could not be read. `git branch -D` refuses such a branch, and neither
    `git worktree list` nor `%(worktreepath)` names it: both read that worktree as detached. File reads only."""
    common = git_reads.git_common_dir(root)
    if common is None:
        return None
    held = {}
    try:
        linked = os.path.join(common, "worktrees")
        admins = [common] + ([os.path.join(linked, name) for name in os.listdir(linked)]
                             if os.path.isdir(linked) else [])
        for admin in admins:
            for marker, operation in (("rebase-merge/head-name", "a stopped rebase"),
                                      ("rebase-apply/head-name", "a stopped rebase"),
                                      ("rebase-merge/update-refs", "a stopped rebase"),
                                      ("BISECT_START", "a stopped bisect")):
                try:
                    with open(os.path.join(admin, *marker.split("/")), encoding="utf-8",
                              errors="surrogateescape") as handle:
                        lines = handle.read().splitlines()
                except (FileNotFoundError, NotADirectoryError):
                    continue
                for line in lines:  # `update-refs` holds object ids between its refs: they name no branch
                    held[_short_branch_ref(line.strip())] = operation
    except OSError:
        return None
    return held


def _idle_then_dirty(entry: dict, attended: bool):
    """(idle, path, dirty) for ENTRY. Idle is read first: `git status` can rewrite the index and
    make every tree look active."""
    idle = worktree_idle_seconds(entry["path"]) if not attended else None
    path = entry["path"]
    dirty = git_reads.porcelain(path)
    return idle, path, dirty


AGENT_TREE_ID_RE = re.compile(r"^agent-([0-9a-f]{17})$")


def agent_tree_id(path: str):
    """The 17-hex agent id in the basename of PATH (`agent-<id>`), or None for any other name."""
    match = AGENT_TREE_ID_RE.match(os.path.basename(os.path.normpath(path)))
    return match.group(1) if match else None


def agent_mark(pid: int):
    """The agent id PID holds in its exec-time environment (`CLAUDE_AGENT_ID`, the agent marker the
    stall-watch hook writes in front of a background agent Bash call), or None when it holds none or
    the read cannot tell (`proc_env.entry_value`: Linux reads /proc/<pid>/environ; other platforms
    read nothing)."""
    if proc_env is None:
        return None
    return proc_env.entry_value(pid, proc_env.AGENT_TAG_NAME)


def host_child_stops(pids, host: int, tree: str, protected=(), agent_id=None):
    """The pids to stop so that every pid in PIDS (processes with a cwd in TREE) goes, deepest
    first, or None when any of them is not proven the agent's own. Proof per pid in PIDS: it holds
    AGENT_ID as its agent marker (`agent_mark`), or it holds none and a pid in PIDS that does is its
    descendant. A background job's `( )` subshell is such a pid: a fork, so unmarked, while the
    processes it execs are marked. The descendants are found by climbing parents (`_parent_pid`)
    from each marked pid, at most MAX_CLIMB steps, stopping at PID 1, HOST or a pid already seen. The
    parent is any pid: an orphan sits under PID 1, not under HOST. Cost: one `ps` read per ancestor
    climbed from a marked pid, none for an unmarked pid. A missing AGENT_ID, another agent's marker,
    a pid in PROTECTED (this process and its ancestors) or an unmarked pid no marked pid descends
    from makes the whole answer None: one pid not proven keeps the tree, and nothing is stopped."""
    if not agent_id:
        return None
    members = list(pids)
    if any(pid in protected for pid in members):
        return None
    marked, unmarked = [], []
    for pid in members:
        mark = agent_mark(pid)
        if mark == agent_id:
            marked.append(pid)
        elif mark is None:
            unmarked.append(pid)
        else:
            return None
    above = {}  # pid -> its parent, for each pid a climb read: the known part of the tree
    reached = set()  # the ancestors the climbs passed
    for pid in marked:
        current = pid
        for _ in range(MAX_CLIMB):
            if current in above:  # an earlier climb already read from here
                break
            parent = _parent_pid(current)
            if parent is None:
                break
            above[current] = parent
            if parent <= 1 or parent == host:
                break
            reached.add(parent)
            current = parent
    if any(pid not in reached for pid in unmarked):
        return None

    def height(pid):
        steps = 0
        for _ in range(MAX_CLIMB):
            pid = above.get(pid)
            if pid is None:
                break
            steps += 1
        return steps

    return sorted(members, key=lambda member: -height(member))


def _own_chain_pids():
    """This process and its ancestors: pids a stop list must never hold."""
    chain, current = set(), os.getpid()
    for _ in range(MAX_CLIMB):
        if current is None or current <= 0 or current in chain:
            break
        chain.add(current)
        current = _parent_pid(current)
    return chain


def decide_worktree(where: str, entry: dict, attended: bool = False, agent_rule: bool = True,
                    batch=None, fast: bool = False, own_lock_rule: bool = True,
                    finished_host_lock: bool = False):
    """Return one decision dict: {"path", "action": "reap"|"keep", "reason"}. Strict by default: a
    worktree also needs to be merged and idle 1 hour, so a stale installed job fails safe.
    ATTENDED (a person's run) skips those two keeps. AGENT_RULE (on by default) lets a clean,
    fully pushed agent's tree (`_is_agent_worktree`) go after 4 idle hours even when those two
    keeps hold it. BATCH (`merged_batch`) is the one read that says which commits are in the
    default branch. FAST reads no remote and no push state here: the tree goes only when its HEAD is
    in the default branch (and idle 1 hour, unless attended), and with no BATCH nothing is
    proven, so it stays. One exception: ENTRY["pushed_head"] is a commit the fast sweep's one read
    proved on a remote, set only for an unlocked, clean, unmerged agent tree idle 4 hours, ATTENDED or not;
    the merged and idle keeps are skipped, and `remove_worktree` keeps the tree if HEAD left that commit.
    OWN_LOCK_RULE (on by default) frees the calling session's own agent
    lock once the tree is clean, merged, idle 30 minutes and unused; the agent-end reap turns it off.
    FINISHED_HOST_LOCK (off by default; only the agent-end reap sets it, for a tree whose agent is
    proven finished) lets a live agent lock pass when its holder is this process's own ancestor
    (`own_agent_lock_verdict`, the calling session's host). A tree it passes still needs every other
    check. A process inside keeps it unless `host_child_stops` proves every one the agent's own by
    its marker (the id in the tree's basename): then it is `reap` with `stop_pids` for the caller
    to signal before the removal. With no process inside it is `reap` with `unlock` and
    `host_lock` set. ENTRY["archive_dirty"] (absent by default; only a sweep run with no deadline sets it)
    lets a dirty tree through every check above and below as if clean, then asks `_dirty_verdict`: a
    tree that passes is `reap` with a `dirty_plan`, and `archive_dirty_tree` archives it before the
    removal. With it absent, a dirty tree is kept as `dirty`. An open merge makes a tree dirty, and any other
    stopped operation keeps it (`_stopped_work`).
    ENTRY["archive_unpushed"] (absent by default; set with `archive_dirty`) lets an unlocked tree directly
    under `.claude/worktrees/` with unpushed commits pass, clean or (under `archive_dirty`) dirty, once idle 4 hours (agent tree) or 24 (any other),
    ATTENDED or not: after the live-session and process checks, `_unpushed_verdict` makes it a keep, or a `reap`
    with `unpushed_head` for the caller to archive before it judges the tree again.
    ENTRY["restore_cut_short"] (absent by default; a confirmed sweep sets it): a dirty tree that passes every other check gets
    the files a cut-short remove deleted back first (`_restore_cut_short`), and is judged again."""
    lock_idle = None  # an agent lock's idle is read even when attended, and before any status
    if AGENT_LOCK_RE.match(entry.get("locked_reason") or ""):
        lock_idle = entry["idle"] if "idle" in entry else worktree_idle_seconds(entry["path"])
    # A finished agent's host lock passes the lock check below by hiding the lock from it; the
    # holder is kept for the unlock.
    host_lock, host_holder, host_ours = False, None, False
    if finished_host_lock and entry.get("locked_reason") is not None:
        host_holder = entry["locked_reason"]
        host_ours = own_agent_lock_verdict(host_holder)
        host_lock = host_ours is True
        if host_lock:
            entry = dict(entry, locked_reason=None)
    if entry.get("archive_unpushed") and "idle" not in entry:  # read before any status, attended or not
        entry = dict(entry, idle=worktree_idle_seconds(entry["path"]))
    if "idle" in entry:  # a pass's sort read it before any status ran: one read per tree
        idle, path = (None if attended else entry["idle"]), entry["path"]
        dirty = git_reads.porcelain(path)
    else:
        idle, path, dirty = _idle_then_dirty(entry, attended)
    stopped = None if dirty is None else _stopped_work(path)
    if stopped and stopped[1] and not dirty:
        dirty = ["an open merge"]  # git status can be empty; only the archive keeps MERGE_HEAD
    dirty_tree = bool(entry.get("archive_dirty") and dirty)
    if dirty_tree:
        dirty = []

    def going(decision):
        # Asked only of a tree that would otherwise go, so a kept tree costs nothing.
        return (_hidden_edit_keep(path) if decision["action"] == "reap" else None) or decision

    def settle(decision):
        if dirty_tree and entry.get("restore_cut_short") and _restore_cut_short(where, entry, True):
            return decide_worktree(where, dict(entry, restore_cut_short=False), attended, agent_rule, batch,
                                   fast, own_lock_rule)
        return going(_dirty_verdict(where, entry, path, decision) if dirty_tree else decision)

    if dirty is not None and stopped is None:
        return _blind(path, NO_STOPPED)
    if stopped and stopped[0]:
        return {"path": path, "action": "keep", "reason": "stopped: " + stopped[0]}
    if dirty is None:
        return _blind(path, NO_STATUS)
    if dirty:
        return {"path": path, "action": "keep", "reason": "dirty"}
    # One read for the git-ignored entries: a tree holding one outside the throwaway set stays
    # (decided 12:24 CST Nov 30, 2026). Every route that removes a tree judges through this function.
    kept_ignored = _ignored_keep(where, path)
    if kept_ignored:
        return kept_ignored
    # The lock comes from the entry `parse_worktree_list` read once for the pass, not a fresh
    # `worktree list` per tree (measured: one of the reads that made a sweep outrun its 25 s).
    # `remove_worktree` still has git refuse a locked tree.
    stale_agent_lock = False
    own_lock = False
    if entry.get("locked_reason") is not None:
        holder = entry.get("locked_reason") or "locked"
        stale_agent_lock = finish_gated_lock_verdict(holder, finished_host_lock)
        if stale_agent_lock is not True:
            own = own_lock_rule and own_agent_lock_verdict(holder)
            ready = False
            if own is True and (not fast or batch is not None):
                ready = _own_lock_ready(where, path, batch, lock_idle)
            own_lock = ready is True
            if not own_lock:
                unread = (_unread_lock_start(holder) if stale_agent_lock is None
                          else NO_PARENT if own is None or host_ours is None
                          else NO_IDLE if own is True and lock_idle is None
                          else NO_MERGED if ready is None else None)
                return {"path": path, "action": "keep",
                        "reason": "locked: %s%s" % (holder, "; " + unread if unread else "")}
    # This verdict has the dirty, locked and unmerged keeps, so a record whose folder is gone stands in no tree.
    live = git_reads.worktree_live_session(path, absent_is_out=True)
    if live is None:
        return _blind(path, NO_SESSIONS)
    if live:
        return {"path": path, "action": "keep", "reason": "live-session"}
    to_archive = False
    pushed = True if fast else fully_pushed(path)
    if pushed is None:
        return _blind(path, NO_PUSHED)
    if not pushed:
        # Unpushed is only a loss when the default branch lacks the work. A squash merge leaves
        # a lane's own commit on no remote branch, though its patch is on main. Only when the
        # repository has a remote: with none, nothing is pushed, so every worktree is kept.
        remotes = git_reads._git(where, "remote")
        has_remote = remotes is not None and remotes.returncode == 0 and remotes.stdout.strip()
        merged = _merged_read(where, path, batch) if has_remote else False
        if merged is None:
            return _blind(path, NO_MERGED)
        if not merged:
            need = AGENT_IDLE_SECONDS if _is_agent_worktree(where, path) else STRICT_UNMERGED_IDLE_SECONDS
            to_archive = bool(entry.get("archive_unpushed") and entry.get("locked_reason") is None
                              and _under_worktrees(where, path) and (entry.get("idle") or 0) >= need)
            if not to_archive:
                return {"path": path, "action": "keep",
                        "reason": "unpushed: HEAD has a commit on no remote branch"}
    if to_archive:
        pass  # the merged, pushed and idle keeps judge the tree again once its commits are archived
    elif fast and entry.get("pushed_head"):
        pass  # `_sweep_repo` proved the idle floor and the push before it set this
    elif fast:
        if batch is None:
            return _blind(path, NO_MERGED)
        kept = _strict_keep(where, path, float("inf") if attended else idle, batch, fast=True)
        if kept:
            return kept
    elif not attended:
        kept = _strict_keep(where, path, idle, batch)
        if kept and agent_rule and _is_agent_worktree(where, path):
            kept = _agent_rule_keep(kept, idle)
        if kept:
            return kept
    # The pre-removal process check. ANY process at all, not only a listener -- a plain shell
    # sitting in this worktree is just as much a reason `git worktree remove` must not run as a
    # live Claude session is.
    #
    # A single PID whose own cwd read fails is OUT OF SCOPE, not a keep
    # (sweep-stops-proven-orphans): keeping on it would refuse to reap anything on a
    # machine where many processes belong to another account. Same on POSIX and Windows: both
    # dispatch through `process_cwd`. Only the WHOLE enumeration failing (`processes_in`
    # returning `(None, None)`) means keep-everything.
    inside, _unreadable = processes_in_before_removal(path, recheck_inside=host_lock)
    if inside is None:
        return _blind(path, NO_PROCESSES)
    if inside and host_lock:
        stops = host_child_stops(inside, int(AGENT_LOCK_RE.match(host_holder).group(1)), path,
                                 _own_chain_pids(), agent_tree_id(path))
        if stops is not None:
            return settle({"path": path, "action": "reap", "stop_pids": stops, "unlock": True,
                           "host_lock": True, "lock_reason": host_holder,
                           "reason": "removable: finished agent's marked processes stopped, host lock lifted"})
    if inside:
        return {"path": path, "action": "keep", "reason": process_inside_reason(inside)}
    if host_lock:
        return settle({"path": path, "action": "reap", "unlock": True, "host_lock": True,
                       "lock_reason": host_holder, "reason": "removable: finished agent, host lock lifted"})
    if stale_agent_lock or own_lock:
        return settle({"path": path, "action": "reap",
                       "reason": "removable: " + ("stale agent lock" if stale_agent_lock else "own agent lock"),
                       "unlock": True, "lock_reason": holder})
    if to_archive:
        return going(_unpushed_verdict(where, entry, path, {"path": path, "action": "reap"}))
    return settle({"path": path, "action": "reap", "reason": "removable"})


# At agent end, ANOTHER finished agent's tree needs 30 minutes of quiet
# (when-a-worktree-may-be-removed). AGENT_IDLE_SECONDS (4 hours) stays the janitor's floor.
AGENT_END_IDLE_SECONDS = 30 * 60


def decide_agent_end_worktree(where: str, entry: dict, min_idle=None):
    """The keep-or-reap decision for one agent's tree (`_is_agent_worktree`) at agent end. MIN_IDLE is
    the seconds of git quiet the tree needs (None: none). Idle is read first, or taken from
    ENTRY["idle"] when the caller read it: `git status` can rewrite the index and make every tree
    look active. ENTRY["finished"] says the caller proved the agent finished
    (`agent_end_reap.agent_finished`): only then may a live host lock pass, and only then may a
    process inside be marked for a stop (`decide_worktree`: `host_child_stops`). Any process inside
    that is not proven the agent's own keeps the tree. The rest is
    `decide_worktree` with the person's run flag, which skips its merged and idle keeps and keeps
    the clean, lock, session, live-ls-remote and process checks. Then HEAD must be on a
    remote-tracking ref. It runs no patch read (`git cherry`), so a squash-merged tree on no remote
    head waits for the full sweep. Any failed read keeps. A tree an earlier remove left half done
    (`_restore_cut_short`) gets its deleted tracked files back first, when no lock, session or
    process holds it, so it can be decided again."""
    path = entry["path"]
    if min_idle is not None:
        idle = entry["idle"] if "idle" in entry else worktree_idle_seconds(path)
        if idle is None:
            return _blind(path, NO_IDLE)
        if idle < min_idle:
            return {"path": path, "action": "keep",
                    "reason": "recently-active: git activity %d minutes ago" % (idle // 60)}
    _restore_cut_short(where, entry)
    decision = decide_worktree(where, entry, attended=True, own_lock_rule=False, batch={"patch": False},
                               finished_host_lock=bool(entry.get("finished")))
    if decision["action"] != "reap":
        return decision
    return _remote_tracking_keep(path) or decision


# ------------------------------------------------------------------ orphaned TCP listeners
#
# See the module docstring for the shape of the rule.
# Every function below is read-only until `send_signal` and `reap_listener`, at the very end of
# this section: everything before that point only LOOKS, on this one machine, and touches
# nothing.
#
# Every OS-specific read below answers three things, never two, the same shape guard.py's own
# `_process_start_ms` already established: a confirmed answer (True/False), or `None` when the
# read itself could not tell. `None` is never coerced into a confident answer by this file. A
# caller that receives `None` from any of these always keeps, never reaps -- see
# CLAUDE.md's "report a read that could not run as unknown, never as clear or broken", which
# states it for every read.


def list_listeners():
    """Return every `[{"pid", "port"}]` this machine currently has a process LISTENing on a TCP
    port for, or `None` when the enumeration itself failed (no per-OS tool answered at all).
    Stdlib subprocess calls and, on Windows, `ctypes` only -- no psutil."""
    if sys.platform == "darwin":
        return _list_listeners_lsof()
    if sys.platform.startswith("linux"):
        listeners = _list_listeners_ss()
        return listeners if listeners is not None else _list_listeners_lsof()
    if sys.platform.startswith("win"):
        return _list_listeners_windows()
    return None


def _port_from_address(address: str):
    """Parse the port out of an lsof/ss-style "host:port" address, including a bracketed IPv6
    host (`[::]:8000`) and a trailing state annotation ss sometimes appends. `None` when the
    text does not end in a parseable port."""
    if not address or ":" not in address:
        return None
    port_text = address.rsplit(":", 1)[-1].split()[0]
    try:
        return int(port_text)
    except ValueError:
        return None


def _list_listeners_lsof():
    """macOS (and Linux's own fallback): `lsof -nP -iTCP -sTCP:LISTEN -F pn`. `-F pn` prints one
    `p<pid>` line per process, followed by one `n<name>` line per matching socket of that same
    process -- so the last `p` line seen names the owner of every `n` line that follows it,
    until the next `p`. lsof's own exit code is 1, with empty output, when nothing at all
    matches; that is a confirmed empty answer, not a read failure."""
    try:
        answer = _nowindow.run(
            ["lsof", "-nP", "-iTCP", "-sTCP:LISTEN", "-F", "pn"],
            capture_output=True, text=True, timeout=10,
        )
    except Exception:
        return None
    if answer.returncode not in (0, 1):
        return None
    listeners = []
    pid = None
    for line in answer.stdout.splitlines():
        if not line:
            continue
        tag, value = line[0], line[1:]
        if tag == "p":
            try:
                pid = int(value)
            except ValueError:
                pid = None
        elif tag == "n" and pid is not None:
            port = _port_from_address(value)
            if port is not None:
                listeners.append({"pid": pid, "port": port})
    return listeners


_SS_PID_RE = re.compile(r"pid=(\d+)")


def _list_listeners_ss():
    """Linux: `ss -ltnp`. Its "Process" column reads like `users:(("python3",pid=1234,fd=6))`;
    the pid is pulled out with a regex, not a full parse. `None` when `ss` itself is missing or
    refuses to run, so the caller falls back to lsof."""
    try:
        answer = _nowindow.run(["ss", "-ltnp"], capture_output=True, text=True, timeout=10)
    except Exception:
        return None
    if answer.returncode != 0:
        return None
    listeners = []
    for line in answer.stdout.splitlines():
        if not line.startswith("LISTEN"):
            continue
        columns = line.split()
        if len(columns) < 4:
            continue
        port = _port_from_address(columns[3])
        match = _SS_PID_RE.search(line)
        if port is None or not match:
            continue
        listeners.append({"pid": int(match.group(1)), "port": port})
    return listeners


def _tcp_table_windows(address_family: int):
    """One call to `GetExtendedTcpTable(TCP_TABLE_OWNER_PID_LISTENER)`, for AF_INET or
    AF_INET6, returning every LISTENing row's (pid, port). Two calls (this function, called
    once per family by `_list_listeners_windows`) because IPv4 and IPv6 use two different row
    layouts (`MIB_TCPROW_OWNER_PID` vs `MIB_TCP6ROW_OWNER_PID`); skipping IPv6 would miss a
    listener bound to `[::]`. `None` when the API itself refuses (the first, sizing call answers
    neither 0 nor `ERROR_INSUFFICIENT_BUFFER`, or the second, real call does not answer 0)."""
    import ctypes

    MIB_TCP_STATE_LISTEN = 2
    ERROR_INSUFFICIENT_BUFFER = 122
    iphlpapi = ctypes.windll.iphlpapi

    size = ctypes.c_ulong(0)
    ret = iphlpapi.GetExtendedTcpTable(None, ctypes.byref(size), False, address_family, 3, 0)
    if ret not in (0, ERROR_INSUFFICIENT_BUFFER):
        return None
    buf = ctypes.create_string_buffer(size.value)
    ret = iphlpapi.GetExtendedTcpTable(buf, ctypes.byref(size), False, address_family, 3, 0)
    if ret != 0:
        return None

    num_entries = ctypes.cast(buf, ctypes.POINTER(ctypes.c_ulong))[0]
    row_offset = ctypes.sizeof(ctypes.c_ulong)
    listeners = []
    if address_family == 2:  # AF_INET
        class Row(ctypes.Structure):
            _fields_ = [("dwState", ctypes.c_ulong), ("dwLocalAddr", ctypes.c_ulong),
                        ("dwLocalPort", ctypes.c_ulong), ("dwRemoteAddr", ctypes.c_ulong),
                        ("dwRemotePort", ctypes.c_ulong), ("dwOwningPid", ctypes.c_ulong)]
    else:  # AF_INET6 == 23
        class Row(ctypes.Structure):
            _fields_ = [("ucLocalAddr", ctypes.c_ubyte * 16), ("dwLocalScopeId", ctypes.c_ulong),
                        ("dwLocalPort", ctypes.c_ulong), ("ucRemoteAddr", ctypes.c_ubyte * 16),
                        ("dwRemoteScopeId", ctypes.c_ulong), ("dwRemotePort", ctypes.c_ulong),
                        ("dwState", ctypes.c_ulong), ("dwOwningPid", ctypes.c_ulong)]
    rows = ctypes.cast(
        ctypes.byref(buf, row_offset), ctypes.POINTER(Row * num_entries)
    )[0] if num_entries else []
    for row in rows:
        if row.dwState != MIB_TCP_STATE_LISTEN:
            continue
        port_be = row.dwLocalPort & 0xFFFF
        port = ((port_be & 0xFF) << 8) | (port_be >> 8)
        listeners.append({"pid": row.dwOwningPid, "port": port})
    return listeners


def _list_listeners_windows():
    """ctypes `GetExtendedTcpTable`, IPv4 then IPv6. `None` only when BOTH families fail to
    answer at all (a partial answer, one family real and the other refused, still reports the
    family that worked rather than throw it away -- an enumeration failure on one family is not
    proof the other's answer is wrong)."""
    ipv4 = _tcp_table_windows(2)
    ipv6 = _tcp_table_windows(23)
    if ipv4 is None and ipv6 is None:
        return None
    return (ipv4 or []) + (ipv6 or [])


def process_cwd(pid: int):
    """Return PID's current working directory, or `None` when it could not be read (pid gone,
    access denied, or -- Windows -- the undocumented PEB read below refused). Never raises."""
    if sys.platform == "darwin":
        return _process_cwd_macos(pid)
    if sys.platform.startswith("linux"):
        return _process_cwd_linux(pid)
    if sys.platform.startswith("win"):
        return _process_cwd_windows(pid)
    return None


def _process_cwd_macos(pid: int):
    """`git_reads._process_cwd_lsof`, the per-pid read.
    In a preview the one cwd table answers it (the first cwd line of PID, as lsof would print)."""
    if _RUN is not None:
        table = _all_cwds_macos()
        if table is not None:
            return _memo("cwd-by-pid", lambda: _first_cwd_by_pid(table)).get(pid)
    return git_reads._process_cwd_lsof(pid)


def process_command(pid: int):
    """Best-effort, display-only. Never used to decide reap-or-keep
    (verification-never-dry-run-refusal-list) -- the preview shows it so a human can recognise the
    program, and a signal is still sent by pid number alone."""
    if sys.platform == "darwin":
        return _process_command_posix(pid)
    if sys.platform.startswith("linux"):
        return _process_command_linux(pid) or _process_command_posix(pid)
    if sys.platform.startswith("win"):
        return _process_command_windows(pid)
    return None


def _process_command_posix(pid: int):
    row = _ps_row(pid)
    if row is not _NO_TABLE:
        return (row[2].strip() or None) if row else None
    try:
        answer = _nowindow.run(
            ["ps", "-o", "command=", "-p", str(pid)], capture_output=True, text=True, timeout=5,
        )
    except Exception:
        return None
    if answer.returncode != 0:
        return None
    text = answer.stdout.strip()
    return text or None


def _process_command_linux(pid: int):
    try:
        with open("/proc/%d/cmdline" % pid, "rb") as handle:
            raw = handle.read()
    except Exception:
        return None
    parts = [part.decode("utf-8", "replace") for part in raw.split(b"\x00") if part]
    return " ".join(parts) or None


def _process_command_windows(pid: int):
    """`QueryFullProcessImageNameW`, a DOCUMENTED API (unlike the cwd read above): this reports
    the executable's own path, not its argv, because getting a full command line reliably needs
    the same undocumented PEB reach this file already limits to one read (cwd). The image path
    is enough for a human reading the preview to recognise the program."""
    import ctypes
    import ctypes.wintypes as wintypes

    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    kernel32 = ctypes.windll.kernel32
    kernel32.OpenProcess.restype = ctypes.c_void_p
    kernel32.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    kernel32.QueryFullProcessImageNameW.argtypes = [
        ctypes.c_void_p, ctypes.c_ulong, ctypes.c_wchar_p, ctypes.POINTER(wintypes.DWORD),
    ]
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return None
    try:
        size = wintypes.DWORD(32768)
        buf = ctypes.create_unicode_buffer(size.value)
        ok = kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size))
        if not ok:
            return None
        return buf.value or None
    finally:
        kernel32.CloseHandle(handle)


def is_orphan(pid: int):
    """True when PID is confirmed orphaned. False when it is confirmed NOT orphaned (a real
    parent pid was read, and that parent is alive with no later creation time than PID's own).
    None when some read along the way could not tell -- reported as `unreadable-subject` by
    every caller in this file, never coerced into a confident answer either way.

    POSIX: PID's own PPid is 1 (`/proc/PID/status` on Linux, `ps -o ppid=` on macOS). A
    subreaper (`PR_SET_CHILD_SUBREAPER`) adopts with ITS OWN pid, never 1, so this stays
    stricter than "parent is dead" on purpose: a subreaper is not treated as orphaned.

    Windows never re-parents an orphan: the recorded ParentProcessId either names a dead
    process, or names a LIVE one that was created AFTER this pid (the pid was reused once the
    real parent exited). Either shape means orphaned. A live parent created BEFORE this pid,
    the ordinary shape, means not."""
    if sys.platform == "darwin":
        row = _ps_row(pid)
        if row is not _NO_TABLE:
            return _ppid_is_init(row[0] if row else "")
        return _is_orphan_posix_ppid(["ps", "-o", "ppid=", "-p", str(pid)])
    if sys.platform.startswith("linux"):
        return _is_orphan_linux(pid)
    if sys.platform.startswith("win"):
        return _is_orphan_windows(pid)
    return None


def _is_orphan_linux(pid: int):
    try:
        with open("/proc/%d/status" % pid, encoding="utf-8") as handle:
            for line in handle:
                if line.startswith("PPid:"):
                    try:
                        return int(line.split(":", 1)[1].strip()) == 1
                    except ValueError:
                        return None
    except Exception:
        return None
    return None  # no `PPid:` line at all: the format did not match what this read expects


def _is_orphan_posix_ppid(argv):
    try:
        answer = _nowindow.run(argv, capture_output=True, text=True, timeout=5)
    except Exception:
        return None
    if answer.returncode != 0:
        return None
    return _ppid_is_init(answer.stdout)


def _ppid_is_init(text: str):
    text = text.strip()
    if not text:
        return None
    try:
        return int(text) == 1
    except ValueError:
        return None


def _is_orphan_windows(pid: int):
    """`OpenProcess` success alone (git_reads' own oracle, built for a different question) cannot
    tell "parent is dead" from "parent is running" here. `git_reads._process_start_ms_windows`
    answers a real creation time for a pid that has ALREADY EXITED while anything still holds a
    handle open to it (a `subprocess.Popen` not yet garbage-collected is enough), because
    Windows keeps the process object alive as a zombie until every handle closes.
    `_process_running_windows` below checks `GetExitCodeProcess` for `STILL_ACTIVE`, which a
    zombie never answers, before anything is trusted as alive."""
    parent_pid = _parent_pid_windows(pid)
    if parent_pid is None:
        return None
    running = _process_running_windows(parent_pid)
    if running is None:
        return None
    if not running:
        return True  # parent CONFIRMED not running (dead, or a zombie no one can act through)
    # The parent IS genuinely running -- but it could be an UNRELATED process that received
    # this same pid after the real parent exited and was fully reaped (Windows never blocks
    # pid reuse the way a zombie blocks it). Creation-time order is what tells the two apart.
    child_start = git_reads._process_start_ms_windows(pid)
    if child_start is None or child_start is git_reads.PROCESS_START_UNREADABLE:
        return None  # can't confirm the child's OWN start either, so no comparison is possible
    parent_start = git_reads._process_start_ms_windows(parent_pid)
    if parent_start is None or parent_start is git_reads.PROCESS_START_UNREADABLE:
        return None  # already confirmed running, above -- an unreadable start here is a race
    return parent_start > child_start  # parent created AFTER this pid: a recycled, unrelated pid


def _process_running_windows(pid: int):
    """True when PID answers `GetExitCodeProcess` with `STILL_ACTIVE` (259): genuinely
    running right now, not a zombie. False when `OpenProcess` fails with error 87 (no such
    process at all) or `GetExitCodeProcess` answers a real exit code (a zombie: it exited, but
    something still holds a handle open, so its pid has not been recycled yet). None when the
    read could not tell (access denied, or any other unexpected error). `_is_orphan_windows` reads
    this and not _nowindow.pid_running, which answers access denied as running: there the question stays open."""
    import ctypes

    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    STILL_ACTIVE = 259
    kernel32 = ctypes.windll.kernel32
    kernel32.OpenProcess.restype = ctypes.c_void_p
    kernel32.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
    kernel32.GetExitCodeProcess.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong)]
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return False if ctypes.GetLastError() == 87 else None
    try:
        code = ctypes.c_ulong()
        if not kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
            return None
        return code.value == STILL_ACTIVE
    finally:
        kernel32.CloseHandle(handle)


_PARENT_TABLE = []  # [] outside a `parent_table_once` scope; inside, [None] until the first read, then [{pid: parent}]


@contextlib.contextmanager
def parent_table_once():
    """Within this scope the Windows parent read (`_parent_pid_windows`) walks the process table once, at its first read, and answers
    every later read from that table: one climb of many pids costs one walk, not one per step. The table is a snapshot, so a pid that
    exits mid-scope still answers; the callers already treat a reused parent number as unknown. Off Windows the scope changes nothing."""
    previous = _PARENT_TABLE[:]
    _PARENT_TABLE[:] = [None]
    try:
        yield
    finally:
        _PARENT_TABLE[:] = previous


def _parent_pid_windows(pid: int):
    """One `Process32First`/`Process32Next` walk of a `CreateToolhelp32Snapshot(
    TH32CS_SNAPPROCESS)` table, the same table `_list_all_pids_windows` below walks for every
    pid at once. `None` when the pid is not found in the table at all (it exited between being
    listed and being asked about here) or the snapshot itself could not be taken.
    Inside a `parent_table_once` scope the walk is made once and kept."""
    if _PARENT_TABLE:
        if _PARENT_TABLE[0] is None:
            table = {}
            for entry_pid, entry_ppid in _toolhelp_process_entries():
                table.setdefault(entry_pid, entry_ppid)  # the first row of a pid wins, as the plain walk below returns it
            _PARENT_TABLE[0] = table
        return _PARENT_TABLE[0].get(pid)
    for entry_pid, entry_ppid in _toolhelp_process_entries():
        if entry_pid == pid:
            return entry_ppid
    return None


def list_all_pids():
    """Return EVERY pid on this machine right now, or `None` when the enumeration itself
    failed. Used only by `processes_in`'s pre-removal check: if the enumeration fails, KEEP
    everything and remove no worktree."""
    if sys.platform == "darwin" or sys.platform.startswith("linux"):
        return _list_all_pids_posix()
    if sys.platform.startswith("win"):
        return _list_all_pids_windows()
    return None


def _list_all_pids_posix():
    if sys.platform.startswith("linux"):
        try:
            return [int(name) for name in os.listdir("/proc") if name.isdigit()]
        except Exception:
            return None
    if sys.platform == "darwin" and _RUN is not None:
        table = _ps_table()
        if table is not None:
            return list(table)
    try:
        answer = _nowindow.run(["ps", "-axo", "pid="], capture_output=True, text=True, timeout=10)
    except Exception:
        return None
    if answer.returncode != 0:
        return None
    pids = []
    for line in answer.stdout.splitlines():
        line = line.strip()
        if line.isdigit():
            pids.append(int(line))
    return pids


def _list_all_pids_windows():
    pids = [pid for pid, _ppid in _toolhelp_process_entries()]
    return pids or None  # an empty snapshot on a real machine means the snapshot call failed


def is_current_user_process(pid: int):
    """True when PID is owned by the account running this sweep. False when it is confirmed
    owned by someone else. None when the read could not tell -- reported as
    `unreadable-subject`, same as every other tri-state read in this file."""
    if sys.platform == "darwin":
        row = _ps_row(pid)
        if row is not _NO_TABLE:
            return _uid_is_mine(row[1] if row else "")
        return _is_current_user_posix_uid(["ps", "-o", "uid=", "-p", str(pid)])
    if sys.platform.startswith("linux"):
        return _is_current_user_linux(pid)
    if sys.platform.startswith("win"):
        return _is_current_user_windows(pid)
    return None


def _is_current_user_linux(pid: int):
    try:
        uid = os.stat("/proc/%d" % pid).st_uid
    except Exception:
        return None
    try:
        return uid == os.getuid()
    except AttributeError:
        return None  # no os.getuid at all: not this platform's real shape


def _is_current_user_posix_uid(argv):
    try:
        answer = _nowindow.run(argv, capture_output=True, text=True, timeout=5)
    except Exception:
        return None
    if answer.returncode != 0:
        return None
    return _uid_is_mine(answer.stdout)


def _uid_is_mine(text: str):
    text = text.strip()
    if not text:
        return None
    try:
        uid = int(text)
    except ValueError:
        return None
    try:
        return uid == os.getuid()
    except AttributeError:
        return None


def _is_current_user_windows(pid: int):
    """`OpenProcessToken` + `GetTokenInformation(TokenUser)` on PID, compared to the same read
    on this sweep's own process. Both sides are converted to a `ConvertSidToStringSidW` string
    rather than compared as raw SIDs, so the comparison is a plain string equality, not a
    binary-buffer one."""
    mine = _token_user_sid_windows(None)
    theirs = _token_user_sid_windows(pid)
    if mine is None or theirs is None:
        return None
    return mine == theirs


def _token_user_sid_windows(pid):
    """PID's own TokenUser SID string, or -- PID `None` -- this sweep's OWN process's SID
    string. `None` on any failure: PEB-adjacent reads on someone else's process routinely
    refuse for the same access-control reason `_process_cwd_windows` does, and that refusal is
    itself the signal that a process is not ours. `is_current_user_process` treats `None` as
    unreadable, not as a guessed "yes"."""
    import ctypes

    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    TOKEN_QUERY = 0x0008
    TOKEN_USER = 1
    kernel32 = ctypes.windll.kernel32
    advapi32 = ctypes.windll.advapi32

    # Same measured overflow this file's own `_process_cwd_windows` comment names: a real SID
    # pointer, read out of the TOKEN_USER buffer below, is a full heap address and routinely
    # exceeds ctypes' untyped default of `c_int`. Every handle/pointer here is typed explicitly.
    kernel32.OpenProcess.restype = ctypes.c_void_p
    kernel32.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
    kernel32.GetCurrentProcess.restype = ctypes.c_void_p
    advapi32.OpenProcessToken.argtypes = [
        ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_void_p),
    ]
    advapi32.GetTokenInformation.argtypes = [
        ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_ulong,
        ctypes.POINTER(ctypes.c_ulong),
    ]
    advapi32.ConvertSidToStringSidW.argtypes = [
        ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p),
    ]
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]

    if pid is None:
        process_handle = kernel32.GetCurrentProcess()
        owns_handle = False
    else:
        process_handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        owns_handle = True
        if not process_handle:
            return None
    try:
        token = ctypes.c_void_p()
        if not advapi32.OpenProcessToken(process_handle, TOKEN_QUERY, ctypes.byref(token)):
            return None
        try:
            size = ctypes.c_ulong(0)
            advapi32.GetTokenInformation(token, TOKEN_USER, None, 0, ctypes.byref(size))
            if size.value == 0:
                return None
            buf = ctypes.create_string_buffer(size.value)
            if not advapi32.GetTokenInformation(token, TOKEN_USER, buf, size.value,
                                                 ctypes.byref(size)):
                return None
            sid_ptr = ctypes.cast(buf, ctypes.POINTER(ctypes.c_void_p))[0]  # TOKEN_USER.Sid
            if not sid_ptr:
                return None
            sid_string_ptr = ctypes.c_void_p()
            if not advapi32.ConvertSidToStringSidW(sid_ptr, ctypes.byref(sid_string_ptr)):
                return None
            try:
                return ctypes.wstring_at(sid_string_ptr)
            finally:
                kernel32.LocalFree(sid_string_ptr)
        finally:
            kernel32.CloseHandle(token)
    finally:
        if owns_handle:
            kernel32.CloseHandle(process_handle)


def _cwd_under_checkout(cwd: str, checkout_path: str) -> bool:
    """True when CWD sits at or under CHECKOUT_PATH, matched as a normalised path PREFIX.

    `os.path.realpath` first, never `git_reads._path_identity`'s `os.stat`-based fallback: a worktree
    that has ALREADY been removed has nothing left to `os.stat`, and `realpath` degrades to a
    plain normalised string for the part that is gone. `normpath` alone is not enough while the
    checkout DOES exist: on Windows a path can arrive through a SHORT (8.3) component
    (`SHIVAM~1`) while `git worktree list` reports the LONG form for the same directory, and
    `normpath` never expands an 8.3 name. `realpath` resolves both to one spelling."""
    try:
        cwd_norm = os.path.normcase(os.path.realpath(cwd)) + os.sep
        target_norm = os.path.normcase(os.path.realpath(checkout_path)) + os.sep
    except Exception:
        return False
    return cwd_norm.startswith(target_norm)


def _matching_checkout(cwd: str, checkout_paths):
    """The DEEPEST entry of CHECKOUT_PATHS that CWD sits under, or `None` when it sits under
    none of them. Agent worktrees sit under `.claude/worktrees/` INSIDE the primary checkout,
    and `parse_worktree_list` names the primary first, so taking the first match would judge a
    listener in an agent worktree against the primary checkout and its live session."""
    matches = [path for path in checkout_paths if _cwd_under_checkout(cwd, path)]
    if not matches:
        return None
    return max(matches, key=lambda path: len(os.path.normcase(os.path.realpath(path))))


def _under_agent_worktree(cwd: str) -> bool:
    """True when CWD sits under a `.claude/worktrees/<name>` checkout. No session record names a
    agent, so the sweep cannot tell a running agent's worktree from an ended one. It leaves
    those folders to janitor/agent_end_reap.py (agent-end-reap-stops-leftovers),
    which runs when the harness says the agent ended."""
    parts = os.path.normcase(os.path.realpath(cwd)).replace("\\", "/").split("/")
    claude, worktrees = os.path.normcase(".claude"), os.path.normcase("worktrees")
    return any(parts[i] == claude and parts[i + 1] == worktrees and parts[i + 2]
               for i in range(len(parts) - 2))


def find_swept_listeners(checkout_paths):
    """Return `[{"pid", "port", "cwd", "checkout"}]` for every TCP listener whose cwd sits
    under one of CHECKOUT_PATHS (this repository's primary checkout plus every worktree
    `parse_worktree_list` named, including an already-removed one). A listener outside every
    one of them is left out entirely -- it is never even reported, let alone acted on, because
    this sweep has no standing to decide anything about a program outside the repositories it
    covers. `None` only when the machine-wide listener enumeration itself failed; a listener
    whose OWN cwd could not be read is instead left out silently, the same as one outside every
    checkout, because a cwd this sweep cannot read cannot be matched to a checkout it covers
    either -- it is not evidence of anything, in either direction."""
    listeners = list_listeners()
    if listeners is None:
        return None
    found = []
    for entry in listeners:
        cwd = process_cwd(entry["pid"])
        if cwd is None or _under_agent_worktree(cwd):
            continue
        checkout = _matching_checkout(cwd, checkout_paths)
        if checkout is None:
            continue
        found.append({"pid": entry["pid"], "port": entry["port"], "cwd": cwd,
                      "checkout": checkout})
    return found


def decide_listener(entry: dict):
    """Return one decision dict: {"pid", "port", "cwd", "checkout", "command", "action":
    "reap"|"keep", "reason"}. ENTRY is one of `find_swept_listeners`'s own results, already
    matched to a checkout this sweep covers.

    Reapable only when ALL of these answer a confirmed yes, in this order: orphaned; the checkout
    holds no uncommitted work; no process but the listener (or its own descendants) has a cwd in
    it; no live Claude session has a cwd in the same checkout (git_reads.py's own tested oracle,
    reused verbatim, never re-derived here); owned by the current user. Because the dirty and
    process checks run first, a session record whose folder is gone reads as not in the checkout
    (`absent_is_out`). Any `None` along the way means keep, reported as `unreadable-subject: <what>`."""
    pid = entry["pid"]
    base = dict(entry, command=process_command(pid))

    orphan = is_orphan(pid)
    if orphan is None:
        return {**base, "action": "keep", "reason": "unreadable-subject: " + NO_PARENT}
    if not orphan:
        return {**base, "action": "keep", "reason": "not-orphaned"}

    dirty = read_dirty(entry["checkout"])
    if dirty is None:
        return {**base, "action": "keep", "reason": "unreadable-subject: " + NO_STATUS}
    if dirty:
        return {**base, "action": "keep", "reason": "dirty"}
    inside, _unreadable = processes_in(entry["checkout"])
    if inside is None:
        return {**base, "action": "keep", "reason": "unreadable-subject: " + NO_PROCESSES}
    others = _pids_but_listener(inside, pid)
    if others:
        return {**base, "action": "keep", "reason": process_inside_reason(others)}

    live = git_reads.worktree_live_session(entry["checkout"], absent_is_out=True)
    if live is None:
        return {**base, "action": "keep", "reason": "unreadable-subject: " + NO_SESSIONS}
    if live:
        return {**base, "action": "keep", "reason": "live-session"}

    owner = is_current_user_process(pid)
    if owner is None:
        return {**base, "action": "keep", "reason": "unreadable-subject: " + NO_OWNER}
    if not owner:
        return {**base, "action": "keep", "reason": "not-current-user"}

    return {**base, "action": "reap", "reason": "orphaned-listener"}


DEAD_ROOTED_EXTENSIONS = (".py", ".sh", ".js", ".mjs", ".ts")
_ARGV_PATH_RE = re.compile(r"(?:[A-Za-z]:)?[\\/][^\s'\"]+")


def _project_ancestor(path: str):
    """The nearest EXISTING ancestor of PATH that carries `.git` or `.claude`, looking at most
    12 levels up, or `None`. `None` too when PATH's own parent directory still exists: a
    script missing from a live directory is not a deleted tree. A deleted checkout leaves no
    `.git` of its own, so the test asks whether the ground it stood on is still a project."""
    probe = os.path.dirname(path)
    if os.path.isdir(probe):
        return None
    levels = 0
    while True:
        if os.path.isdir(probe):
            if os.path.exists(os.path.join(probe, ".git")) or \
                    os.path.isdir(os.path.join(probe, ".claude")):
                return probe
            levels += 1
            if levels > 12:
                return None
        parent = os.path.dirname(probe)
        if parent == probe:
            return None
        probe = parent


def find_dead_rooted():
    """Return one decision dict per process whose argv names a script file
    (`DEAD_ROOTED_EXTENSIONS`) that no longer exists, whose parent directory is also
    missing, and whose nearest existing ancestor carries `.git` or `.claude` (a deleted
    checkout or worktree). `None` when the machine pid enumeration failed.
    Decision: {"pid", "command", "missing", "home", "action": "reap"|"keep", "reason"}.
    Reap only when `is_orphan` and `is_current_user_process` both answer a confirmed yes;
    `None` from either is a keep that names that read.

    The argv is the subject here, so `process_command` decides WHICH processes qualify. It never
    decides reap-or-keep: that stays with the two reads and a pid-only signal."""
    pids = list_all_pids()
    if pids is None:
        return None
    found = []
    for pid in pids:
        if pid == os.getpid():
            continue
        command = process_command(pid)
        if not command:
            continue
        hit = None
        for raw in _ARGV_PATH_RE.findall(command):
            if raw.lower().endswith(DEAD_ROOTED_EXTENSIONS) and not os.path.exists(raw):
                home = _project_ancestor(raw)
                if home:
                    hit = (raw, home)
                    break
        if hit is None:
            continue
        base = {"pid": pid, "command": command, "missing": hit[0], "home": hit[1]}
        orphan = is_orphan(pid)
        owner = is_current_user_process(pid) if orphan else None
        if orphan is None:
            found.append({**base, "action": "keep", "reason": "unreadable-subject: " + NO_PARENT})
        elif orphan and owner is None:
            found.append({**base, "action": "keep", "reason": "unreadable-subject: " + NO_OWNER})
        elif not orphan:
            found.append({**base, "action": "keep", "reason": "not-orphaned"})
        elif not owner:
            found.append({**base, "action": "keep", "reason": "not-current-user"})
        else:
            found.append({**base, "action": "reap", "reason": "dead-rooted-server"})
    return found


def print_dead_rooted_report(decisions, out=sys.stdout):
    print("", file=out)
    print("== dead-rooted servers ==", file=out)
    if decisions is None:
        print("  UNREADABLE -- the machine pid enumeration failed; none examined", file=out)
        return
    for d in decisions:
        print("  server    %-4s pid=%-8s %-50s %s" % (
            "REAP" if d["action"] == "reap" else "KEEP", d["pid"], d["missing"], d["reason"]),
            file=out)
    print("  dead-rooted servers examined: %d" % len(decisions), file=out)


# ------------------------------------------------------------------ orphans left in a deleted test folder
#
# A killed test run can leave a shell or a Python process that loops for ever in a folder since removed.


def _start_identity(pid: int):
    """A value that changes when PID is reused, or None when it cannot be read. Linux reads /proc, so no
    process starts; elsewhere `git_reads._process_start_ms`."""
    if sys.platform.startswith("linux"):
        try:
            return _proc_start_ticks(pid)
        except (OSError, ValueError, IndexError):
            return None
    start = git_reads._process_start_ms(pid)
    return None if start is git_reads.PROCESS_START_UNREADABLE else start


def _folder_is_gone(path: str) -> bool:
    """True only when PATH is proven missing; a read that fails for another reason is not proof."""
    # macOS reads names through `lsof`, which escapes a byte its locale cannot print (`\xc3\xa9`, `^X`,
    # `\\`), so such a path is not the folder's name. The /proc and Windows reads give the real name.
    if sys.platform == "darwin" and ("\\" in path or "^" in path):
        return False
    try:
        os.stat(path)
    except FileNotFoundError:
        return True
    except OSError:
        return False
    return False


def find_stray_test_processes():
    """One dict {"pid", "start", "cwd"} per orphan of the current user whose working folder was under the
    test temp root and is gone. Any read that cannot be made leaves the process out, so it is kept."""
    root = os.path.join(os.path.realpath(tempfile.gettempdir()), "claude-settings-test-temp")
    if sys.platform == "darwin":
        cwds = _all_cwds_macos() or []  # one `lsof` for every process
    else:
        cwds = [(pid, process_cwd(pid)) for pid in _run_pids() or []]
    found = []
    for pid, cwd in cwds:
        if not cwd or not _cwd_under_checkout(cwd, root) or not _folder_is_gone(cwd):
            continue
        start = _start_identity(pid)  # read first, so the two checks below are about this same process
        if start is not None and is_orphan(pid) is True and is_current_user_process(pid) is True:
            found.append({"pid": pid, "start": start, "cwd": cwd})
    return found


def stray_test_pass(confirm: bool):
    """Prints, and with CONFIRM signals, each stray test process. Returns the ones signalled."""
    print("")
    print("== orphans in deleted test folders ==")
    signalled = []
    for d in find_stray_test_processes():
        if not confirm:
            print("  WOULD reap pid=%d %s" % (d["pid"], d["cwd"]))
            continue
        if _past_deadline():
            continue
        # A pid can be reused, and the shared cwd table may be older than the start identity: read this
        # one folder again, then the identity, so both are about the process that gets the signal.
        cwd = process_cwd(d["pid"])
        if cwd != d["cwd"] or not _folder_is_gone(cwd) or _start_identity(d["pid"]) != d["start"]:
            continue
        reap_listener(d)
        if "error" in d:
            print("  FAILED pid=%d %s (%s)" % (d["pid"], d["cwd"], d["error"]))
        else:
            print("  REAPED pid=%d %s" % (d["pid"], d["cwd"]))
            signalled.append(d)
    return signalled


# ------------------------------------------------------------------ the simulator tier
#
# docs/decisions/sweep-shuts-down-idle-simulators.md. One home for "idle": `sim_keep_code` is the
# test; the guard's reuse rule (hooks/guard.py) imports it from here.
SIM_IDLE_SECONDS = 3600
SIM_SHUTDOWN_CAP = 4  # per run; the rest wait for the next run
_SIM_APP_RE = re.compile(r"^\S*/Simulator\.app/Contents/MacOS/Simulator(?:\s|$)")
_XCODE_APP_RE = re.compile(r"^\S*/Xcode[^/]*\.app/Contents/MacOS/Xcode(?:\s|$)")


def sim_available():
    return not sys.platform.startswith("win") and shutil.which("xcrun") is not None


def sim_read_devices():
    """Every simulator as {udid, name, state, deviceTypeIdentifier, runtime}; None if unreadable."""
    try:
        answer = _nowindow.run(["xcrun", "simctl", "list", "devices", "--json"],
                                capture_output=True, text=True)
        if answer.returncode != 0:
            return None
        groups = json.loads(answer.stdout)["devices"]
        return [{**d, "runtime": runtime} for runtime, rows in groups.items() for d in rows]
    except Exception:
        return None


def sim_read_boots(record_path):
    """{udid: {"at": epoch seconds or None when unreadable, "pid", "start"}} from the NEWEST line
    per UDID. "pid" and "start" name the boot's launchd_sim; either is None when the line has none."""
    boots = {}
    try:
        with open(record_path, encoding="utf-8") as handle:
            for line in handle:
                try:
                    row = json.loads(line)
                    udid = row["udid"]
                except Exception:
                    continue
                try:
                    at = calendar.timegm(time.strptime(row["at"], "%Y-%m-%dT%H:%M:%SZ"))
                except Exception:
                    at = None
                boots[udid] = {"at": at, "pid": row.get("launchd_pid"),
                               "start": row.get("launchd_start")}
    except OSError:
        pass
    return boots


def _sim_live_launchd(table, udid):
    """(pid, ps lstart text) of UDID's live launchd_sim; (None, None) when not found or unreadable."""
    pids = sorted(pid for pid, (_, _, cmd) in table.items() if "launchd_sim" in cmd and udid in cmd)
    if len(pids) != 1:  # none, or two: no single launchd_sim is this boot, so unclear
        return None, None
    try:
        answer = _nowindow.run(["ps", "-o", "pid=,lstart=", "-p", str(pids[0])],
                                capture_output=True, text=True, timeout=30, env=_ps_env())
        if answer.returncode == 0:
            for line in answer.stdout.splitlines():
                parts = line.strip().split(None, 1)
                if len(parts) == 2 and parts[0] == str(pids[0]):
                    return pids[0], parts[1].strip()
    except Exception:
        pass
    return pids[0], None


def _sim_device_tree(table, udid):
    """The pids of UDID's launchd_sim and every descendant."""
    tree = {pid for pid, (_, _, cmd) in table.items() if "launchd_sim" in cmd and udid in cmd}
    grew = True
    while grew:
        grew = False
        for pid, (ppid, _, _) in table.items():
            if pid not in tree and ppid.isdigit() and int(ppid) in tree:
                tree.add(pid)
                grew = True
    return tree


def sim_lock_held(state_dir, udid, now):
    """True when a run holds UDID's lock folder, read as bin/sim-test's try_dir reads it: the pid in its file pid is alive, or
    there is no pid yet and the folder is under 60 s old. A lock that cannot be read counts as held."""
    lock = os.path.join(state_dir, "sim-test.lock." + udid)
    try:
        with open(os.path.join(lock, "pid"), encoding="utf-8") as handle:
            pid = handle.read().strip()
    except FileNotFoundError:
        pid = ""
    except Exception:
        return True
    if pid:
        return pid.isdecimal() and not _owner_dead(int(pid))
    try:
        return now - os.stat(lock).st_mtime < 60
    except FileNotFoundError:
        return False
    except OSError:
        return True


def sim_keep_code(device, boots, table, now, state_dir=None):
    """None when DEVICE is idle (ruling 2, every test), else the code naming why it is not. STATE_DIR holds the lock folders.
    DEVICE must have a line in BOOTS. TABLE is the `_read_ps_table` answer, or None when unreadable."""
    if table is None:
        return "process-table-unreadable"
    commands = [cmd for _, _, cmd in table.values()]
    if any(_SIM_APP_RE.match(c) for c in commands):
        return "simulator-app-running"
    if any(_XCODE_APP_RE.match(c) for c in commands):
        return "xcode-running"
    record = boots[device["udid"]]
    if record["at"] is None:
        return "start-time-unreadable"
    if now - record["at"] < SIM_IDLE_SECONDS:
        return "booted-recently"
    # The newest record must be THIS boot: a device booted again by hand has a new launchd_sim.
    if _sim_live_launchd(table, device["udid"]) != (record["pid"], record["start"]) \
            or record["start"] is None:
        return "boot-record-mismatch"
    own = _sim_device_tree(table, device["udid"])
    needles = (device["udid"], device["name"], "booted")
    for pid, (_, _, cmd) in table.items():
        if pid not in own and any(n in cmd for n in needles):
            return "held-by-process"
    # A hold whose command names no device is seen only here.
    if sim_lock_held(state_dir or os.path.join(git_reads.config_dir(), "state"), device["udid"], now):
        return "held-by-lock"
    return None


def sim_tier(confirm, record_path=None):
    """One decision per recorded UDID that is booted: {"udid", "name", "action": "shutdown"|"keep",
    "reason"}. A shutdown is one `xcrun simctl shutdown <UDID>`, run only under CONFIRM. Any read
    that failed keeps. [] when there is no xcrun or the platform is Windows."""
    if not sim_available():
        return []
    record_path = record_path or os.path.join(git_reads.config_dir(), "state", "sim-boots.jsonl")
    boots = sim_read_boots(record_path)
    if not boots:
        return []
    devices = sim_read_devices()
    table = _read_ps_table()
    now = time.time()
    out, planned = [], 0
    for udid in boots:
        dev = next((d for d in devices or () if d["udid"] == udid), None)
        if devices is not None and (dev is None or dev["state"] != "Booted"):
            continue
        code = "simctl-unreadable" if devices is None else sim_keep_code(dev, boots, table, now, os.path.dirname(record_path))
        if code is None and planned >= SIM_SHUTDOWN_CAP:
            code = "run-cap-reached"
        decision = {"udid": udid, "name": dev["name"] if dev else "", "action": "keep",
                    "reason": code or "idle"}
        if code is None:
            planned += 1
            decision["action"] = "shutdown"
            if confirm:
                try:
                    run = _nowindow.run(["xcrun", "simctl", "shutdown", udid],
                                         capture_output=True, text=True)
                    if run.returncode != 0:
                        decision["error"] = "exit %d" % run.returncode
                except Exception as exc:
                    decision["error"] = type(exc).__name__
        out.append(decision)
    return out


def print_sim_report(decisions, confirm, out=sys.stdout):
    if not decisions:
        return
    print("", file=out)
    print("== simulators ==", file=out)
    for d in decisions:
        verb = ("STOP" if confirm else "WOULD STOP") if d["action"] == "shutdown" else "KEEP"
        print("  simulator %-10s %s %-24s %s%s" % (
            verb, d["udid"], d["name"], d["reason"],
            " FAILED " + d["error"] if d.get("error") else ""), file=out)


def _on_windows():
    return sys.platform.startswith("win")


def temp_pass(confirm):
    """The session temp-folder step: removes the temp folder of a session idle over 24 hours (preview
    without CONFIRM), under the Windows temp root and the POSIX `claude-<uid>` root. Every OS. It
    stops at the sweep deadline. Returns the number of failures: folders it could not remove or
    folders it could not read."""
    if temp_sweep is None:
        return 0
    print("")
    print("== session temp folders ==")
    temp_sweep.past_deadline = _past_deadline
    return temp_sweep.run(confirm)


# A killed test or mutation run leaks its folder in the temp folder. Two kinds leak, and each name
# carries its owner's pid: `mutate_guard_<pid>-<rand>` (the work folder of hooks/mutate_guard.py) and
# `claude-settings-test-temp/<pid>-<32 hex>` (the run folder of lint/_test_temp.py). The hyphen after
# the pid keeps the older pid-less `mutate_guard_<rand>` names from matching: those stay kept.
LEFTOVER_TEMP_MIN_AGE = 60 * 60  # a folder this young may belong to a run still starting or ending
LEFTOVER_TEMP_PATTERNS = (
    (None, re.compile(r"mutate_guard_([0-9]+)-[0-9a-z_]+")),
    ("claude-settings-test-temp", re.compile(r"([0-9]+)-[0-9a-f]{32}")),
)


def _pid_running_windows(pid: int):
    """_nowindow.pid_running, the one pid answer. With no helper, or one older than it, this file's own read."""
    read = getattr(_nowindow, "pid_running", None)
    return read(pid) if read else _process_running_windows(pid)


def _owner_dead(pid: int) -> bool:
    """True only when PID is proven gone. Any read that cannot tell means alive: a folder with an
    unproven owner stays, and so does one whose pid a live process has since reused."""
    if pid <= 0:  # os.kill(0, 0) signals a whole process group, never one process
        return False
    if sys.platform.startswith("win"):
        return _pid_running_windows(pid) is False
    try:
        # system-home: the sweep's POSIX reads work with no hooks/_nowindow.py beside them
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    except Exception:
        return False
    return False


def _open_file_holders(path: str):
    """Pids with an open file at or under PATH, or `None` when that cannot be read. Linux reads each
    `/proc/<pid>/fd`; macOS asks `lsof +D`. Windows has no read here, so its holders are cwd-only."""
    if sys.platform.startswith("win"):
        return []
    if sys.platform.startswith("linux"):
        pids = list_all_pids()
        if pids is None:
            return None
        holders = []
        for pid in pids:
            fd_dir = "/proc/%d/fd" % pid
            try:
                links = [os.readlink(os.path.join(fd_dir, fd)) for fd in os.listdir(fd_dir)]
            except OSError:
                continue  # the process ended, or is not ours to read: out of scope, as in `processes_in`
            if any(_cwd_under_checkout(link, path) for link in links if link.startswith(os.sep)):
                holders.append(pid)
        return holders
    try:
        answer = _nowindow.run(["lsof", "-Fp", "+D", path], capture_output=True, text=True)
    except Exception:
        return None
    if answer.returncode not in (0, 1):
        return None
    return [int(line[1:]) for line in answer.stdout.splitlines() if line[1:].isdigit() and line[0] == "p"]


def _open_files_under(roots):
    """`[(pid, name)]` for every open file at or under each of ROOTS from ONE `lsof -Fpn +D A +D B ...`
    (one `+D` per folder, so no folder outside the list is scanned), or `None` when that cannot be
    read. macOS only: the caller reads other systems per folder. No open file is exit code 1 with
    nothing printed, which is a clear read. Exit code 1 with a message on stderr and no open file
    listed (a folder that went missing, a usage error, a warning) is not a clear read: it is `None`."""
    argv = ["lsof", "-Fpn"]
    for root in roots:
        argv += ["+D", root]
    try:
        answer = _nowindow.run(argv, capture_output=True, text=True)
    except Exception:
        return None
    if answer.returncode not in (0, 1):
        return None
    if answer.returncode == 1 and answer.stderr.strip() and not answer.stdout.strip():
        return None
    found = []
    pid = None
    for line in answer.stdout.splitlines():
        if line.startswith("p"):
            pid = int(line[1:]) if line[1:].isdigit() else None
        elif line.startswith("n") and pid is not None:
            found.append((pid, line[1:]))
    return found


def _busy_reason(inside, holders):
    """A reason string when a live process has its cwd or an open file inside the folder, or when that
    cannot be read; `None` when none does. INSIDE and HOLDERS are the two reads' pid lists (None: failed)."""
    if inside is None:
        return "the process list could not be read"
    if holders is None:
        return "the open files could not be read"
    pids = sorted(set(inside) | set(holders))
    if pids:
        return "process %d is running inside it" % pids[0]
    return None


def _live_process_inside(path: str):
    """A reason string when a live process has its cwd or an open file inside PATH, or when that
    cannot be read; `None` when none does. Removing a folder under a running process breaks it, so
    a read that fails keeps the folder."""
    inside, _unreadable = processes_in(path)
    return _busy_reason(inside, _open_file_holders(path) if inside is not None else [])


def _busy_reasons(paths):
    """`{path: reason or None}` for leftover candidates, with one cwd table and, on macOS, ONE
    open-files read for all the folders (a read per folder cost a `lsof +D` start each)."""
    answers = {}
    waiting = []
    for path in paths:
        inside, _unreadable = processes_in(path)
        if inside is None or inside:
            answers[path] = _busy_reason(inside, [])
        elif sys.platform == "darwin" and not os.path.exists(path):
            answers[path] = None  # gone: no holder, and one such folder would make `lsof +D` fail for the whole batch
        else:
            waiting.append(path)
    if waiting and sys.platform == "darwin":
        table = _open_files_under(waiting)
        if table is None and len(waiting) > 1:
            # one unreadable folder fails the whole batch: judge each folder alone, so only that one stays unknown
            for path in waiting:
                answers.update(_busy_reasons([path]))
            return answers
        for path in waiting:
            holders = None if table is None else [pid for pid, name in table if _cwd_under_checkout(name, path)]
            answers[path] = _busy_reason([], holders)
    else:
        for path in waiting:
            answers[path] = _busy_reason([], _open_file_holders(path))
    return answers


def find_leftover_temp(temp_root: str, now: float):
    """One decision per folder that names an owner pid: reap when the owner is dead, the folder is
    over LEFTOVER_TEMP_MIN_AGE old and no live process runs inside it, else keep. A link, a file and
    any other name are never listed. One pass reads the cwd table once and the open files once."""
    decisions = []
    candidates = []  # decisions whose folder still needs the process read
    for sub, pattern in LEFTOVER_TEMP_PATTERNS:
        parent = temp_root if sub is None else os.path.join(temp_root, sub)
        if sub is not None and is_link(parent):  # listdir would follow it out of the temp root
            continue
        try:
            names = sorted(os.listdir(parent))
        except OSError:
            continue
        for name in names:
            found = pattern.fullmatch(name)
            path = os.path.join(parent, name)
            if not found or is_link(path):
                continue
            try:
                info = os.lstat(path)
            except OSError:
                continue
            if not stat.S_ISDIR(info.st_mode):
                continue
            age = now - info.st_mtime
            pid = int(found.group(1))
            if age <= LEFTOVER_TEMP_MIN_AGE:
                action, reason = "keep", "under an hour old"
            elif not _owner_dead(pid):
                action, reason = "keep", "owner pid %d is alive" % pid
            else:
                action, reason = None, "owner pid %d is dead, idle %d min" % (pid, age // 60)
            decision = {"path": path, "action": action, "reason": reason}
            decisions.append(decision)
            if action is None:
                candidates.append(decision)
    if candidates:
        with shared_process_table():
            busy = _busy_reasons([d["path"] for d in candidates])
        for decision in candidates:
            why = busy[decision["path"]]
            decision["action"], decision["reason"] = ("keep", why) if why else ("reap", decision["reason"])
    return decisions


def leftover_temp_pass(confirm: bool):
    """The leftover temp-folder step: removes each dead-owner folder over an hour old (preview
    without CONFIRM). Returns the number of folders it could not remove."""
    print("")
    print("== leftover temp folders ==")
    failures = 0
    for decision in find_leftover_temp(tempfile.gettempdir(), time.time()):
        if decision["action"] != "reap":
            continue
        if not confirm:
            print("  WOULD reap %s (%s)" % (decision["path"], decision["reason"]))
        elif _past_deadline():
            print("  keep       %s (not reaped: deadline)" % decision["path"])
        else:
            with fresh_process_reads():  # a removal never rests on the pass's older read
                busy = _live_process_inside(decision["path"])
            if busy:
                print("  keep       %s (not reaped: %s)" % (decision["path"], busy))
                continue
            try:
                shutil.rmtree(decision["path"])
                print("  REAPED     %s (%s)" % (decision["path"], decision["reason"]))
            except OSError as err:
                failures += 1
                print("  FAILED     %s (%s)" % (decision["path"], err))
    return failures


# Xcode writes one folder per project under DerivedData, named for the project and holding an info.plist whose
# `WorkspacePath` is the project it built. Once that project is gone the folder is regenerable build output
# (decision gone-workspace-derived-data). A read that cannot tell keeps the folder.
DERIVED_DATA_ENV = "JANITOR_DERIVED_DATA"
DERIVED_DATA_IDLE_SECONDS = 60 * 60


def derived_data_root() -> str:
    """The folder whose subfolders the pass judges: the env override, else Xcode's own."""
    given = os.environ.get(DERIVED_DATA_ENV)
    if given:
        return given
    return os.path.join(os.path.expanduser("~"), "Library", "Developer", "Xcode", "DerivedData")


def _derived_workspace(folder: str):
    """`(workspace_path, None)`, or `(None, reason)` when the folder's info.plist does not name one."""
    plist = os.path.join(folder, "info.plist")
    try:
        info = os.lstat(plist)
    except FileNotFoundError:
        return None, "no info.plist, so its workspace is unknown"
    except OSError as err:
        return None, "info.plist unreadable (%s), so its workspace is unknown" % type(err).__name__
    if not stat.S_ISREG(info.st_mode):
        return None, "info.plist is not a plain file, so its workspace is unknown"
    try:
        with open(plist, "rb") as handle:
            data = plistlib.load(handle)
    except Exception as err:  # a malformed plist raises many types; every one means unknown
        return None, "info.plist unreadable (%s), so its workspace is unknown" % type(err).__name__
    path = data.get("WorkspacePath") if isinstance(data, dict) else None
    if not isinstance(path, str) or not os.path.isabs(path):
        return None, "info.plist names no absolute WorkspacePath, so its workspace is unknown"
    return path, None


def _workspace_gone(path: str):
    """`(gone, reason)`. Gone only when the path is plain (no NUL byte, no `..`), its first two components
    exist (an unmounted `/Volumes/X` does not), no existing ancestor is a link whose target is missing (the
    target may sit on an unmounted volume), and the first component that does not exist is absent. Any other
    error is unknown. The path is never normalized, so `..` cannot hide a link."""
    if "\x00" in path:
        return False, "the workspace path holds a NUL byte, so its workspace is unknown"
    # On Windows the drive (`C:` or a UNC share) leads the path, so the walk starts at drive + sep; on POSIX
    # the drive is "" and the root is "/".
    drive, rest = os.path.splitdrive(path)
    root = drive + os.sep
    parts = [p for p in rest.split(os.sep) if p]
    if ".." in parts:
        return False, "the workspace path holds .., so its workspace is unknown"
    anchor = root + os.sep.join(parts[:2])
    try:
        os.stat(anchor)
    except (FileNotFoundError, NotADirectoryError):
        return False, "its volume %s is not mounted, so its workspace is unknown" % anchor
    except OSError as err:
        return False, "the volume read failed (%s), so its workspace is unknown" % type(err).__name__
    here = root
    for part in parts:
        here = os.path.join(here, part)
        try:
            os.lstat(here)
        except (FileNotFoundError, NotADirectoryError):
            return True, "its workspace is gone"
        except OSError as err:
            return False, "the workspace read failed (%s), so its workspace is unknown" % type(err).__name__
        # is_link also sees a Windows junction, which S_ISLNK does not.
        if is_link(here):
            try:
                os.stat(here)
            except (FileNotFoundError, NotADirectoryError):
                return False, "%s is a link to a missing target, so its workspace is unknown" % here
            except OSError as err:
                return False, "the link read failed (%s), so its workspace is unknown" % type(err).__name__
    return False, "its workspace still exists"


def _derived_judge(folder: str, now: float):
    """`{"action": "keep"|None, "reason", "unknown"}` from the reads that cost one stat or one plist read.
    None means every cheap check passed, and the session and process reads still decide."""
    if is_link(folder):
        return {"action": "keep", "reason": "a link; never followed", "unknown": False}
    workspace, why = _derived_workspace(folder)
    if workspace is None:
        return {"action": "keep", "reason": why, "unknown": True}
    gone, why = _workspace_gone(workspace)
    if not gone:
        return {"action": "keep", "reason": why, "unknown": "unknown" in why}
    try:
        newest = max(os.lstat(folder).st_mtime, os.lstat(os.path.join(folder, "info.plist")).st_mtime)
    except OSError:
        return {"action": "keep", "reason": "the idle read failed, so its age is unknown", "unknown": True}
    idle = now - newest
    if idle < DERIVED_DATA_IDLE_SECONDS:
        return {"action": "keep", "reason": "idle %d min, under an hour" % (max(idle, 0) // 60), "unknown": False}
    return {"action": None, "reason": "workspace gone, idle %d min" % (idle // 60), "unknown": False}


def _tree_bytes(path: str) -> int:
    """Disk bytes under PATH from one walk that follows no link. An entry the walk cannot read adds nothing."""
    total = 0
    for dirpath, dirnames, filenames in os.walk(path, followlinks=False):
        for name in dirnames + filenames:
            try:
                info = os.lstat(os.path.join(dirpath, name))
            except OSError:
                continue
            total += getattr(info, "st_blocks", 0) * 512 or info.st_size
    return total


def _human_bytes(count: float) -> str:
    for unit in ("B", "KB", "MB"):
        if count < 1024:
            return "%d B" % count if unit == "B" else "%.1f %s" % (count, unit)
        count /= 1024.0
    return "%.1f GB" % count


@contextlib.contextmanager
def _session_records_once():
    """Reads the session records on the first ask and answers every later ask from that read, so one pass
    reads the folder once, not once per candidate. The preview cache (`_begin_preview_cache`) does the same
    for a preview only."""
    real = git_reads.session_records
    held = []

    def once():
        if not held:
            held.append(real())
        return held[0]

    git_reads.session_records = once
    try:
        yield
    finally:
        git_reads.session_records = real


def find_derived_data(root: str, now: float):
    """One decision per real subfolder of ROOT, or `None` when ROOT cannot be listed (a missing root is `[]`).
    A file in ROOT is no folder and gets no row. One batch reads the processes inside the folders that pass
    every cheap check."""
    try:
        names = sorted(os.listdir(root))
    except (FileNotFoundError, NotADirectoryError):
        return []
    except OSError:
        return None
    decisions = []
    candidates = []
    with _session_records_once():
        for name in names:
            path = os.path.join(root, name)
            if not is_link(path):
                try:
                    if not stat.S_ISDIR(os.lstat(path).st_mode):
                        continue
                except OSError:
                    continue
            try:
                judged = _derived_judge(path, now)
            except (ValueError, OSError) as err:  # one folder's odd read keeps that folder, never the pass
                judged = {"action": "keep", "unknown": True,
                          "reason": "the read failed (%s), so its workspace is unknown" % type(err).__name__}
            decision = {"path": path, "name": name, **judged}
            decisions.append(decision)
            if decision["action"] is None:
                # absent_is_out: one record whose cwd folder is gone would otherwise keep every folder as
                # unknown. The flag is allowed for a caller that also keeps dirty, locked or unmerged trees;
                # nothing here is a worktree, and the process read below backs the answer.
                live = git_reads.worktree_live_session(path, absent_is_out=True)
                if live is None:
                    decision.update(action="keep", reason="the session read failed, so its sessions are unknown",
                                    unknown=True)
                elif live:
                    decision.update(action="keep", reason="a live session has its cwd inside")
                else:
                    candidates.append(decision)
    if candidates:
        with fresh_process_reads(), shared_process_table():  # a removal rests on a read taken now
            busy = _busy_reasons([d["path"] for d in candidates])
        for decision in candidates:
            why = busy[decision["path"]]
            if why:
                decision.update(action="keep", reason=why, unknown="could not be read" in why)
            else:
                decision["action"] = "reap"
    return decisions


def derived_data_pass(confirm: bool) -> int:
    """The Xcode DerivedData step: removes each folder whose workspace is gone and that nothing uses (preview
    without CONFIRM). Prints a row per folder and one summary line. Returns the number of folders it could not
    remove."""
    decisions = find_derived_data(derived_data_root(), time.time())
    if decisions is None:
        print("")
        print("== Xcode DerivedData ==")
        print("  derived-data  UNKNOWN -- the root could not be listed; nothing removed")
        return 0
    if not decisions:
        return 0
    print("")
    print("== Xcode DerivedData ==")
    failures = 0
    reaped = 0
    total = 0
    for d in decisions:
        if d["action"] != "reap":
            print("  derived-data  KEEP  %s  %s" % (d["name"], d["reason"]))
            continue
        if confirm and _past_deadline():
            print("  derived-data  KEEP  %s  not removed: deadline" % d["name"])
            continue
        size = _tree_bytes(d["path"])
        line = "  derived-data  REAP  %s  %s, %s" % (d["name"], d["reason"], _human_bytes(size))
        if confirm:
            try:
                shutil.rmtree(d["path"])  # never follows a link inside
            except OSError as err:
                # Windows has no open-file read (`_open_file_holders`), so a file held open shows up only here,
                # as a sharing violation. The folder is in use: keep it, it is not a failure.
                if getattr(err, "winerror", None) == 32:
                    print("  derived-data  KEEP  %s  a live process holds a file inside it" % d["name"])
                    continue
                failures += 1
                print("%s  [ERROR: remove failed: %s]" % (line, err))
                continue
        print(line)
        reaped += 1
        total += size
    unknown = sum(1 for d in decisions if d["action"] == "keep" and d["unknown"])
    print("  derived-data: %d folder%s %s, %s; %d kept as unknown (no info.plist, or no workspace read)"
          % (reaped, "" if reaped == 1 else "s", "reaped" if confirm else "to reap", _human_bytes(total),
             unknown))
    return failures


# A Claude Code Bash call starts every command as `zsh -c 'source ~/.claude/shell-snapshots/...
# && <command>'`, so that path sits in the argv of the process and stays there after the
# session is gone. Measured on this machine: 10 live processes carry it, read in 0.03 s.
SESSION_MARK = os.path.join(".claude", "shell-snapshots")


# Within `_sweep_roots`, the loose-process report and the stray test process pass share one pid list.
_PID_SHARE = None  # {} while a run shares it; its "pids" key holds the read, None if it failed


@contextlib.contextmanager
def shared_pid_list():
    """Within the block, `_run_pids` reads the machine pid list once, at its first call."""
    global _PID_SHARE
    outer, _PID_SHARE = _PID_SHARE, {}
    try:
        yield
    finally:
        _PID_SHARE = outer


def _run_pids():
    """The run's shared pid list when one is active (`shared_pid_list`), else one read."""
    if _PID_SHARE is None:
        return list_all_pids()
    if "pids" not in _PID_SHARE:
        _PID_SHARE["pids"] = list_all_pids()
    return _PID_SHARE["pids"]


def find_loose_processes():
    """Return one dict per ORPHANED process whose argv contains a shell-snapshots path, or `None`
    when the pid enumeration failed. REPORT ONLY: nothing here, and nothing in `main`, signals
    one. Dict: {"pid", "command", "orphan", "owner"}; `orphan` and `owner` are True or None
    (unreadable). A process that is not an orphan (a live session's shell wrapper) is left
    out, and so is a process of another user. An unreadable owner or orphan read is listed."""
    pids = _run_pids()
    if pids is None:
        return None
    found = []
    for pid in pids:
        command = process_command(pid)
        if not command or SESSION_MARK not in command or pid == os.getpid():
            continue
        owner = is_current_user_process(pid)
        if owner is False:
            continue
        orphan = is_orphan(pid)
        if orphan is False:
            continue
        found.append({"pid": pid, "command": command, "owner": owner, "orphan": orphan})
    return found


def print_loose_processes_report(found, out=sys.stdout):
    print("", file=out)
    print("== loose processes (report only, never stopped) ==", file=out)
    if found is None:
        print("  UNREADABLE -- the machine pid enumeration failed; none examined", file=out)
        return
    for d in found:
        print("  process   pid=%-8s orphan=%-7s owner=%-7s %.70s" % (
            d["pid"], {True: "yes", False: "no"}.get(d["orphan"], "unknown"),
            "me" if d["owner"] else "unknown", d["command"]), file=out)
    print("  loose processes listed: %d (%d with an unreadable owner)" % (
        len(found), sum(1 for d in found if d["owner"] is None)), file=out)


# ------------------------------------------------------------------ the per-run read cache
#
# A preview reads the same machine facts again and again: one `lsof` table per worktree judged,
# one `ps` call per pid, one `git worktree list` per worktree, one session-record read per
# worktree. Measured on a real machine: 67 of 70 s. `_RUN` is a dict only while a PREVIEW runs
# (`main` sets it, without --confirm and outside --tier1); every read below then happens once.
# A run that acts is never cached this way: the re-check right before a delete must see the machine
# as it is NOW. It shares one cwd table instead (`shared_process_table`) and reads a fresh one
# before each removal. Direct callers (the tests, other scripts) see `_RUN is None` and read fresh.
_RUN = None
_NO_TABLE = object()  # `_ps_row`: no table to read, so the caller runs its own per-pid read
_WORKTREE_LIST_ARGS = ("worktree", "list", "--porcelain")


_RUN_LOCK = threading.RLock()  # `_pmap` workers share the cache: each read still happens once
_POOL = None  # the per-branch and per-worktree reads of ONE repository
_ROOT_POOL = None  # whole repositories; a separate pool, so a repository never waits on itself
PREVIEW_WORKERS = 8
# Windows stays serial: its ctypes reads set argtypes on the shared `kernel32` object (and rebuild
# a Structure class) on every call, so two threads in them break each other. Measured on CI.
PREVIEW_THREADS = not sys.platform.startswith("win")
PREVIEW_ROOT_WORKERS = 4


def _memo(key, compute):
    if _RUN is None:
        return compute()
    with _RUN_LOCK:
        if key not in _RUN:
            _RUN[key] = compute()
        return _RUN[key]


def _pmap(fn, items, acts, pool=None):
    """`map(fn, items)` in order. In a preview the calls run on a few threads, because the
    per-branch and per-worktree reads are many separate `git` runs that nothing can share. ACTS
    is True when the caller acts on each result (confirm): that always gets the lazy `map`,
    whatever the pool state, so each decision still comes before the act that follows it."""
    items = list(items)
    pool = pool or _POOL
    if acts or pool is None or len(items) < 2:
        return map(fn, items)
    return pool.map(fn, items)


def _ps_env():
    return {**os.environ, "LC_ALL": "C"}  # lstart text must not depend on the caller's locale


def _read_ps_table():
    """`{pid: (ppid, uid, command)}` (strings) from ONE `ps`, or None when it could not answer."""
    try:
        answer = _nowindow.run(["ps", "-axo", "pid=,ppid=,uid=,command="],
                                capture_output=True, text=True, timeout=30, env=_ps_env())
    except Exception:
        return None
    if answer.returncode != 0:
        return None
    table = {}
    for line in answer.stdout.splitlines():
        parts = line.split(None, 3)
        if len(parts) >= 3 and parts[0].isdigit():
            table[int(parts[0])] = (parts[1], parts[2], parts[3] if len(parts) > 3 else "")
    return table if table else None  # an empty table is a failed read, never "no process"


def _ps_table():
    return _memo("ps", _read_ps_table)


def _ps_row(pid: int):
    """PID's (ppid, uid, command) row; None when PID is not in the table (what a failed per-pid
    `ps -p` answers); `_NO_TABLE` when this run has no table (cache off, or `ps` failed)."""
    if _RUN is None or sys.platform != "darwin":
        return _NO_TABLE  # Linux and Windows keep their own reads
    table = _ps_table()
    return _NO_TABLE if table is None else table.get(pid)


def _begin_preview_cache():
    """Start the per-run cache and wrap the two reads that repeat per worktree. Returns the
    undo function."""
    global _RUN, _POOL, _ROOT_POOL
    _RUN = {}
    if PREVIEW_THREADS:
        _POOL = concurrent.futures.ThreadPoolExecutor(max_workers=PREVIEW_WORKERS)
        _ROOT_POOL = concurrent.futures.ThreadPoolExecutor(max_workers=PREVIEW_ROOT_WORKERS)
    real_git, real_records = git_reads._git, git_reads.session_records

    def run_git(where, *args, **read):  # a read's own `timeout`, `why`, `env` or `stdin` must reach the real reader
        if args == _WORKTREE_LIST_ARGS:
            return _memo(("git", where), lambda: real_git(where, *args, **read))
        return real_git(where, *args, **read)

    git_reads._git = run_git
    git_reads.session_records = lambda: _memo("sessions", real_records)

    def undo():
        global _RUN, _POOL, _ROOT_POOL
        for pool in (_POOL, _ROOT_POOL):
            if pool is not None:
                pool.shutdown()
        _POOL = _ROOT_POOL = None
        _RUN = None
        git_reads._git, git_reads.session_records = real_git, real_records
    return undo


def _first_cwd_by_pid(table):
    found = {}
    for pid, cwd in table:
        found.setdefault(pid, cwd)
    return found


# A run that acts shares ONE cwd table (`shared_process_table`): every judgement reads it, and only
# a removal (or a stop) takes a fresh read first, so a process that enters a folder after the first
# read still keeps it. A table that failed stays failed for the run: every judgement then keeps.
_CWD_SHARE = None  # {} while a run shares its table; its "table" key holds the read, None if it failed


@contextlib.contextmanager
def shared_process_table():
    """Within the block, the cwd table is read once and shared (macOS). Nested blocks share the outer one."""
    global _CWD_SHARE
    with _RUN_LOCK:
        outer = _CWD_SHARE is not None
        if not outer:
            _CWD_SHARE = {}
    try:
        yield
    finally:
        if not outer:
            with _RUN_LOCK:
                _CWD_SHARE = None


def table_is_shared() -> bool:
    """True when a judgement reads a shared cwd table, so a removal must take a fresh read first."""
    return sys.platform == "darwin" and _RUN is None and _CWD_SHARE is not None


@contextlib.contextmanager
def fresh_process_reads():
    """Within the block, every cwd read is its own, not the run's shared one: a removal's check, and
    a settle loop that waits on a stopped process. The shared read stays as it was."""
    global _CWD_SHARE
    with _RUN_LOCK:
        saved, _CWD_SHARE = _CWD_SHARE, None
    try:
        yield
    finally:
        with _RUN_LOCK:
            _CWD_SHARE = saved


def _all_cwds_macos(timeout=None):
    """The cwd table: the run's shared read when one is active (`shared_process_table`), else one read."""
    if _RUN is not None:
        return _memo("cwds", _read_all_cwds_macos)
    with _RUN_LOCK:
        share = _CWD_SHARE
        if share is None:
            return _read_all_cwds_macos(timeout)
        if "table" not in share:
            share["table"] = _read_all_cwds_macos(timeout)
        return share["table"]


def _read_all_cwds_macos(timeout=None):
    """Every process's cwd as [(pid, cwd)], from ONE `lsof -d cwd -Fpn` (the per-pid read cost
    about 25 s per call on a real machine). `None` when lsof could not answer: any exit code
    but 0 or 1 (1 means some process was not readable, the same out-of-scope case as a
    per-pid `None`). An EMPTY table is also `None`: lsof printed nothing, which cannot be
    "no process anywhere"."""
    try:
        answer = _nowindow.run(["lsof", "-d", "cwd", "-Fpn"], capture_output=True, text=True,
                                timeout=timeout)
    except Exception:
        return None
    if answer.returncode not in (0, 1):
        return None
    table = []
    pid = None
    for line in answer.stdout.splitlines():
        if line.startswith("p"):
            pid = int(line[1:]) if line[1:].isdigit() else None
        elif line.startswith("n") and pid is not None:
            table.append((pid, line[1:]))
    # A running machine always has processes; an empty table is a failed read, not "nobody".
    return table or None


def processes_in_before_removal(path: str, recheck_inside: bool = False):
    """`processes_in` for a judgement that may end in a removal. A run that shares its table judges
    from the shared read; a clear answer (no process inside) is then read again fresh, because a
    removal must not rest on an old read. A process found inside keeps the tree on the shared read
    alone, unless RECHECK_INSIDE: the caller will stop those pids, so it needs them fresh too. A
    failed read is `(None, None)` and keeps."""
    inside, unreadable = processes_in(path)
    if inside is None or (inside and not recheck_inside) or not table_is_shared():
        return inside, unreadable
    with fresh_process_reads():
        return processes_in(path)


def processes_in(path: str):
    """Return `(inside_pids, unreadable_pids)`, both lists (possibly empty), for the pre-removal
    check in `decide_worktree`. `inside_pids` is `None` (with `unreadable_pids` also `None`)
    when the pid ENUMERATION itself failed: keep everything and remove no worktree.

    A single pid whose OWN cwd cannot be read is OUT OF SCOPE, never a reason to keep
    (sweep-stops-proven-orphans). `unreadable_pids` is still returned, so a caller
    MAY report how many were skipped, but `decide_worktree` does not let it block a removal.
    Identical on POSIX and Windows: both dispatch through this same `process_cwd`."""
    if sys.platform == "darwin":
        table = _all_cwds_macos()
        if table is None:
            return None, None
        return [pid for pid, cwd in table if _cwd_under_checkout(cwd, path)], []
    pids = list_all_pids()
    if pids is None:
        return None, None
    inside = []
    unreadable = []
    for pid in pids:
        cwd = process_cwd(pid)
        if cwd is None:
            unreadable.append(pid)
            continue
        if _cwd_under_checkout(cwd, path):
            inside.append(pid)
    return inside, unreadable


def read_dirty(where: str, pathspecs=()):
    """The `git status --porcelain` lines of WHERE (limited to PATHSPECS), or None when they cannot be read (a read
    that raises included)."""
    try:
        return git_reads.porcelain(where, pathspecs)
    except Exception:
        return None


def process_inside_reason(pids) -> str:
    return "process-inside: pid %s" % ", ".join(str(p) for p in sorted(pids))


def _descends_from(pid: int, ancestor: int) -> bool:
    """True when ANCESTOR is on PID's parent chain. A parent or a start time that cannot be read ends the climb, and so
    does a parent that started after its child (`_started_later`): not a descendant. A pid with no start to read is not
    compared: the next parent read ends the climb."""
    current, started = pid, git_reads._process_start_ms(pid)
    for _ in range(MAX_CLIMB):
        current = _parent_pid(current)
        if current is None or current <= 0:
            return False
        parent_started = git_reads._process_start_ms(current)
        if git_reads.PROCESS_START_UNREADABLE in (started, parent_started):
            return False
        if started is not None and parent_started is not None and _started_later(parent_started, started):
            return False
        started = parent_started
        if current == ancestor:
            return True
    return False


def _pids_but_listener(inside, listener_pid: int):
    """INSIDE without the listener and its own descendants: the processes that still keep the checkout."""
    return [p for p in inside if p != listener_pid and not _descends_from(p, listener_pid)]


# ------------------------------------------------------------------ acting on a reapable listener
#
# Reached only from `sweep_repo`'s own `if confirm and decision["action"] == "reap":` check,
# exactly the shape branches and worktrees already use. A signal is sent by PID NUMBER alone,
# never by a name or a command-line pattern (CLAUDE.md: "Never kill a process you did not
# start. Treat `pkill -f` and `lsof -t` as machine-wide.") -- every pid reaching `send_signal`
# already passed `decide_listener`'s full keep-or-reap rule; this function does no matching of
# its own, and escalates nothing on its own past this one signal.


def send_signal(pid: int) -> bool:
    """POSIX: SIGTERM. Windows: `TerminateProcess` by pid (never `taskkill /IM`, which matches
    by NAME). Return True only when the signal was actually delivered -- not proof of death,
    only of delivery; the grace-period check after it is the read that answers death."""
    if sys.platform.startswith("win"):
        return _terminate_windows(pid)
    try:
        os.kill(pid, signal.SIGTERM)
        return True
    except Exception:
        return False


def _terminate_windows(pid: int) -> bool:
    import ctypes

    PROCESS_TERMINATE = 0x0001
    kernel32 = ctypes.windll.kernel32
    kernel32.OpenProcess.restype = ctypes.c_void_p
    kernel32.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
    kernel32.TerminateProcess.argtypes = [ctypes.c_void_p, ctypes.c_uint]
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    handle = kernel32.OpenProcess(PROCESS_TERMINATE, False, pid)
    if not handle:
        return False
    try:
        return bool(kernel32.TerminateProcess(handle, 1))
    finally:
        kernel32.CloseHandle(handle)


def pid_alive(pid: int) -> bool:
    """Observational only, run AFTER a signal has already been sent, to REPORT whether it took
    -- never consulted beforehand to decide reap-or-keep (CLAUDE.md: "a recovery control must
    not depend on the state it recovers"). POSIX: `os.kill(pid, 0)` -- `ProcessLookupError`
    means gone, `PermissionError` means alive but not ours. Windows: reuses
    `_pid_running_windows` (a zombie -- an already-exited pid some other handle still
    holds open -- must read as gone here too, the same as everywhere else in this file)."""
    if sys.platform.startswith("win"):
        return _pid_running_windows(pid) is True
    try:
        # system-home: the sweep's POSIX reads work with no hooks/_nowindow.py beside them
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except Exception:
        return False


def reap_listener(decision: dict):
    if not send_signal(decision["pid"]):
        decision["error"] = "signal could not be sent"


LISTENER_GRACE_PERIOD_SECONDS = 3  # ponytail: fixed, not a flag. Add --grace-period the day a
                                    # real server needs longer than 3s to flush and exit on SIGTERM.


# ------------------------------------------------------------------ the tombstone


def default_restore_log_path() -> str:
    return os.path.join(git_reads.config_dir(), "janitor", "restore-log.jsonl")


def default_run_log_path() -> str:
    return os.environ.get("JANITOR_RUN_LOG") or os.path.join(
        git_reads.config_dir(), "state", "janitor-runs.jsonl")


def _removed_count(decisions):
    return sum(1 for d in decisions if d["action"] == "reap" and not d.get("error"))


# The newest lines are the only ones a reader needs (the preview's "last --confirm run" line); at one
# line per repository per run, 2000 lines is months of daily runs. A root's newest line outlives the
# cut, up to MAX_RUN_LOG_ROOTS of them: a machine has tens of roots, and without the bound a log of
# one-off roots would never shrink.
MAX_RUN_LOG_LINES = 2000
MAX_RUN_LOG_ROOTS = 200
# Guards one append-then-trim (read the file, rewrite it) against another thread of this process doing
# the same, so a trim never drops a line a second append just wrote. A sweep run does not contend:
# `_pmap` with acts runs its roots one at a time.
_RUN_LOG_LOCK = threading.Lock()


def run_log_key(root: str) -> str:
    """One spelling of a root for the run log: the writer's trim, the preview's reader and its lookup all
    compare roots through this, so a symlinked or differently cased path finds its line."""
    return os.path.normcase(os.path.realpath(root))


def append_run_log(path: str, results):
    """One JSON line per repository, so a run's yield is readable later. Keeps the last
    MAX_RUN_LOG_LINES lines. Never fails the sweep: the reaping is done by now, and a log that
    cannot be written is only a missing line."""
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        lines = []
        for result in results:
            try:
                free = shutil.disk_usage(result["root"]).free
            except OSError:
                free = None  # unknown, never a made-up number
            lines.append(json.dumps({
                "root": result["root"], "free_bytes": free,
                "worktrees_removed": _removed_count(result["worktrees"]),
                "branches_reaped": _removed_count(result["branches"]),
                "time_ms": int(time.time() * 1000),
            }))
        with _RUN_LOG_LOCK:
            with open(path, "a", encoding="utf-8") as handle:
                handle.write("\n".join(lines) + "\n")
            with open(path, encoding="utf-8") as handle:
                kept = handle.readlines()
            if len(kept) > MAX_RUN_LOG_LINES:
                temp = "%s.%d.tmp" % (path, os.getpid())
                try:
                    with open(temp, "w", encoding="utf-8") as handle:
                        handle.writelines(_trim_run_log(kept))
                    os.replace(temp, path)
                except OSError as exc:  # the log stays as it was, untrimmed
                    try:
                        os.remove(temp)
                    except OSError:
                        pass
                    print("janitor: run log not trimmed (%s)" % exc)
    except (OSError, ValueError) as exc:
        print("janitor: run log not written (%s)" % exc)


def _trim_run_log(lines):
    """The last MAX_RUN_LOG_LINES of LINES, plus the newest MAX_RUN_LOG_ROOTS of the lines that are a
    root's newest and fall before the cut, in file order. The preview reads one line per root, so a
    root that has not run lately keeps its line. The result never exceeds the two bounds added."""
    cut = len(lines) - MAX_RUN_LOG_LINES
    newest = {}
    keys = {}
    for number, text in enumerate(lines):
        try:
            root = json.loads(text)["root"]
            if root not in keys:
                keys[root] = run_log_key(root)
            newest[keys[root]] = number
        except (ValueError, KeyError, TypeError, OSError):
            continue
    keep = set(sorted(number for number in newest.values() if number < cut)[-MAX_RUN_LOG_ROOTS:])
    return [text for number, text in enumerate(lines) if number >= cut or number in keep]


def read_last_runs(path: str):
    """The newest run-log line for each root, as {run_log_key(root): line}. One read of PATH.
    A missing file is {}. An unreadable file raises OSError; a line that is not JSON is skipped."""
    last = {}
    keys = {}
    try:
        with open(path, encoding="utf-8") as handle:
            for text in handle:
                try:
                    row = json.loads(text)
                    if row["root"] not in keys:
                        keys[row["root"]] = run_log_key(row["root"])
                    last[keys[row["root"]]] = row
                except (ValueError, KeyError, TypeError, OSError):
                    continue
    except FileNotFoundError:
        pass
    return last


def last_run_line(last, root: str, path: str) -> str:
    """The preview's one line about a root's last --confirm run. LAST is read_last_runs' answer, or an
    exception that read raised."""
    if isinstance(last, Exception):
        return "last --confirm run: unknown (%s)" % type(last).__name__
    row = last.get(run_log_key(root))
    if row is None:
        return "last --confirm run: none in %s" % path
    try:
        import local_time
        at = datetime.fromtimestamp(int(row["time_ms"]) / 1000, timezone.utc)
        when = local_time.line(lambda: at).split(None, 2)[2]  # the date, time, zone name and offset
        return "last --confirm run: %s, %s worktrees removed, %s branches reaped" % (
            when, row["worktrees_removed"], row["branches_reaped"])
    except (KeyError, TypeError, ValueError, OverflowError, OSError) as err:
        return "last --confirm run: unknown (%s)" % type(err).__name__


def append_restore_log(path: str, repo: str, branch: str, commit: str):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    line = json.dumps({
        "repo": repo, "branch": branch, "commit": commit,
        "time_ms": int(time.time() * 1000),
    })
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(line + "\n")


def reap_branch(root: str, branch: str, decision: dict, restore_log_path: str, expected=None):
    """Write the tombstone, log it, THEN delete. In that order: a delete that ran before its
    tombstone landed could lose the branch's only pointer to work the log has not recorded yet.
    EXPECTED is the only commit the branch may be deleted at, when the caller has one: the tip is compared
    with it, and again just before the delete, and any other read makes DECISION a keep."""
    def moved(read):
        if expected is None or (read is not None and read.returncode == 0 and read.stdout.strip() == expected):
            return False
        decision.update(action="keep", reason="the branch is not at the archived commit")
        return True

    tip = git_reads._git(root, "rev-parse", "refs/heads/" + branch)
    if moved(tip):
        return
    if tip is None or tip.returncode != 0:
        decision["error"] = "could not resolve the branch tip; branch left alone"
        return
    commit = tip.stdout.strip()
    tomb = git_reads._git(root, "update-ref", TOMBSTONE_REF_PREFIX + branch, commit)
    if tomb is None or tomb.returncode != 0:
        decision["error"] = "tombstone write failed; branch NOT deleted"
        return
    append_restore_log(restore_log_path, root, branch, commit)
    if expected is not None and moved(git_reads._git(root, "rev-parse", "refs/heads/" + branch)):
        return
    delete = git_reads._git(root, "branch", "-D", branch)
    if delete is None or delete.returncode != 0:
        decision["error"] = "delete failed after the tombstone landed: %s" % (
            delete.stderr.strip() if delete is not None else "git gave no answer"
        )


REMOVAL_MARKER = "claude-removal-started"  # in the tree's admin dir; a finished remove deletes that dir


def _admin_dir(path: str):
    """The absolute git admin dir of worktree PATH (`.git/worktrees/<name>`), or None. The same read
    as `worktree_idle_seconds`, kept apart so the sweep-fast lane's edits there do not collide."""
    answer = git_reads._git(path, "rev-parse", "--absolute-git-dir")
    if answer is None or answer.returncode != 0 or not answer.stdout.strip():
        return None
    return answer.stdout.strip()


def _restore_cut_short(where: str, entry: dict, full_sweep: bool = False):
    """`git_reads._git` stops `git worktree remove` (at 10 s in the SessionEnd run, else on a hang), which
    can leave a tree half deleted. `remove_worktree` writes REMOVAL_MARKER before each remove. When
    the marker is there and the dirty lines are only deleted tracked files and untracked paths, with
    one deletion or more, this writes the missing files back from the index (`checkout-index` without
    -f never overwrites a file that exists) and returns True. The tree is then judged on what is left.
    Untracked paths are expected: with `.gitignore` deleted, the folders it ignored show. No --force
    anywhere.
    LIMIT: when the cut-short remove already deleted the tree's `.git` file, git cannot read the
    tree, so it is kept as unreadable and needs a person.
    A marker can stay on a tree a person then changes, so the write-back runs only when the lock,
    session and process checks that `decide_worktree` runs after its clean check would pass. With
    FULL_SWEEP, an archive opt-out and a hidden edit stop it too: the sweep would keep that tree.
    Any failed read writes nothing."""
    path = entry["path"]
    admin = _admin_dir(path)
    if not admin or not os.path.isfile(os.path.join(admin, REMOVAL_MARKER)):
        return
    dirty = git_reads.porcelain(path)
    if (not dirty or not all(line.startswith((" D ", "??")) for line in dirty)
            or not any(line.startswith(" D ") for line in dirty)):
        return
    locked = git_reads.worktree_locked(where, path)
    if locked is None or (locked and finish_gated_lock_verdict(
            entry.get("locked_reason") or "", bool(entry.get("finished"))) is not True):
        return
    if git_reads.worktree_live_session(path) is not False:
        return
    inside, _unreadable = processes_in_before_removal(path)
    if inside != []:
        return
    if full_sweep and (_archive_opt_out(where, path)[0] or _hidden_edit_keep(path)):
        return
    git_reads._git(path, "checkout-index", "--all", "--quiet")  # the decide that follows reads the result
    return True


def _drop_marker_of_intact_tree(path: str, marker: str, before):
    """After a remove that failed: delete MARKER when the remove deleted no tracked file, BEFORE being
    the tracked files already missing then. A failed read, or a tree with no `.git`, keeps it."""
    if not os.path.lexists(os.path.join(path, ".git")):
        return  # git would answer for the repository above this folder
    listed = git_reads._git(path, "ls-files", "-z", "--deleted", binary=True)
    if listed is None or listed.returncode != 0 or set(listed.stdout.split(b"\0")) - before - {b""}:
        return
    try:
        os.remove(marker)
    except OSError:
        pass


_LOCK_UNREADABLE = object()


def _name_archive(decision: dict):
    """End the reason of a keep for a tree already archived with where the archive is. The one home of
    those words: the sweep pass and `remove_worktree` call it on their final DECISION, and a second
    call adds nothing."""
    if decision["action"] != "keep" or not decision.get("archive_ref"):
        return
    words = "; the archive stays at %s" % decision["archive_ref"]
    if not decision["reason"].endswith(words):
        decision["reason"] += words


def _lock_unlockable(root: str, path: str, decision: dict):
    """Re-read the lock of this one tree just before `git worktree unlock`: an agent may have
    taken a live lock since the pass listed it. True when the lock is gone, or is still the very
    lock that was judged stale, so the removal goes ahead; otherwise False, and DECISION becomes a
    keep. A lock that changed since the read is kept, even a stale one.
    LIMIT: git has no compare-and-unlock, so a lock taken between this read and the unlock is still
    cleared."""
    named = os.path.normcase(os.path.realpath(path))
    found = [e for e in parse_worktree_list(root) or []
             if os.path.normcase(os.path.realpath(e["path"])) == named]
    reason = found[0]["locked_reason"] if found else _LOCK_UNREADABLE
    if reason is None:
        decision.pop("unlock", None)  # nobody holds a lock now: nothing to take off
        return True
    if (reason is not _LOCK_UNREADABLE and reason == decision.get("lock_reason")
            and (stale_agent_lock_verdict(reason) is True
                 or own_agent_lock_verdict(reason) is True)):
        return True
    decision.pop("unlock", None)
    decision["action"] = "keep"
    decision["reason"] = ("unreadable-subject: " + NO_LOCK if reason is _LOCK_UNREADABLE
                          else "locked: %s" % reason)
    return False


def unlock_for_removal(root: str, path: str, decision: dict):
    """The first half of `remove_worktree`: re-read the lock and lift it, never with `--force`. True
    when the tree is now unlocked (DECISION["unlocked"] is set), or needed no unlock. False when the
    re-read or the unlock failed: DECISION then says why (a keep, or an error) and the lock stays.
    The agent-end reap calls it before it stops any process, so a failed unlock stops nothing."""
    if not decision.get("unlock"):
        return True
    if decision.get("unlocked"):
        return True
    if not _lock_unlockable(root, path, decision):
        return False
    if decision.get("unlock"):  # not when the lock was gone already
        unlocked = git_reads._git(root, "worktree", "unlock", path)
        if unlocked is None or unlocked.returncode != 0:
            decision["error"] = "unlock failed: %s" % (
                unlocked.stderr.strip() if unlocked is not None else "git gave no answer")
            return False
        decision["unlocked"] = True
    return True


def clear_tree_leftover(path: str):
    """Clear the folder `git worktree remove` left behind after it exited 0. None when the folder is gone, else
    the reason it stays; nothing escapes as an exception. A folder that is itself a link is refused, and so is a
    folder holding a real file anywhere: only links and empty folders are a leftover, a file may be the owner's.
    The one delete is `shutil.rmtree`, which unlinks a junction or symlink inside and never follows it, as
    `reap_husk` relies on, so no second link-safe deleter is built here."""
    try:
        if is_link(path):
            return "the leftover folder is a link, not cleared: %s" % path
        held = _first_real_file(path)
        if held is not None:
            return "the leftover folder holds a real file, not cleared: %s" % held
        shutil.rmtree(path)
    except OSError as exc:
        return "the leftover folder was not cleared: %s" % exc
    return None


def _first_real_file(folder: str):
    """The first entry under FOLDER that is neither a folder nor a link `shutil.rmtree` skips, else None. Only a
    symlink or a junction is skipped: `shutil.rmtree` enters every other folder, a cloud placeholder or other reparse
    folder included, so this walk enters it too. An entry that cannot be read counts as a real file."""
    with os.scandir(folder) as entries:
        for entry in entries:
            try:
                st = os.lstat(entry.path)
            except OSError:
                return entry.path
            if _is_symlink_or_junction(st):
                continue
            if not stat.S_ISDIR(st.st_mode):
                return entry.path
            found = _first_real_file(entry.path)
            if found is not None:
                return found
    return None


def relock_worktree(root: str, path: str, decision: dict):
    """Put back the lock `unlock_for_removal` took off, so the tree is no less guarded than before.
    True when git took it. `remove_worktree` keeps its own inline copy of this command: the relock
    mutant in janitor/mutate_sweep.py anchors on those lines."""
    relock = git_reads._git(root, "worktree", "lock", "--reason",
                            decision.get("lock_reason") or "locked", path)
    return relock is not None and relock.returncode == 0


def remove_worktree(root: str, path: str, decision: dict):
    _remove_worktree(root, path, decision)
    _name_archive(decision)


def _remove_worktree(root: str, path: str, decision: dict):
    if decision.get("force_dirty") and not dirty_tree_unchanged(root, path, decision):
        decision.update(action="keep", reason="dirty: the tree changed after the archive")
        for key in ("dirty_plan", "force_dirty"):
            decision.pop(key, None)
        return
    if decision.get("unpushed_head") and _head_of(path) != decision["unpushed_head"]:
        decision.update(action="keep", reason="unpushed: HEAD moved after the archive")
        return
    if decision.get("pushed_head") and _head_of(path) != decision["pushed_head"]:
        decision.update(action="keep", reason="unpushed: HEAD moved after the push-state read")
        return
    hidden = _hidden_edit_keep(path)
    gone = _MISSING_AT_LISTING.pop(path, set())  # missing before the remove
    if hidden:
        if decision.get("unlocked"):  # the agent-end reap lifted the lock before it stopped processes
            decision["relocked"] = relock_worktree(root, path, decision)
        decision.update(action="keep", reason=hidden["reason"])
        for key in ("dirty_plan", "force_dirty"):
            decision.pop(key, None)
        return
    if not unlock_for_removal(root, path, decision):
        return
    admin = _admin_dir(path)
    if admin:
        try:
            with open(os.path.join(admin, REMOVAL_MARKER), "w", encoding="utf-8") as handle:
                handle.write("%d\n" % int(time.time()))
        except OSError:
            pass  # no marker: a cut-short remove is kept as dirty, as before
    # One --force, only for a dirty tree `archive_dirty_tree` proved safe: git then lets the tree go
    # with its modified, untracked and ignored files. It still refuses a locked tree.
    forced = ("--force",) if decision.get("force_dirty") else ()
    answer = git_reads._git(root, "worktree", "remove", *forced, path)
    if answer is None or answer.returncode != 0:
        decision["error"] = "remove failed: %s" % (
            answer.stderr.strip() if answer is not None else
            "git gave no answer (cut short at its time limit, or git did not start); a later "
            "agent end or full sweep finishes a cut-short remove"
        )
        if admin:
            _drop_marker_of_intact_tree(path, os.path.join(admin, REMOVAL_MARKER), gone)
        if decision.get("unlock"):
            # The lock came off for this removal only. Put it back, so the worktree is no
            # less guarded than before, and say which way it went.
            relock = git_reads._git(root, "worktree", "lock", "--reason",
                                decision.get("lock_reason") or "locked", path)
            decision["error"] += "; lock %s" % (
                "restored" if relock is not None and relock.returncode == 0 else "NOT restored")
        return
    # git exits 0 yet leaves a folder that holds only a junction (it neither follows nor removes one). The tree is
    # gone as far as git is concerned, so a failed clear is a `leftover`, never an `error`: an error keeps the branch.
    if os.path.lexists(path):
        leftover = clear_tree_leftover(path)
        if leftover:
            decision["leftover"] = leftover


# ------------------------------------------------------------------ archiving a dirty tree
#
# when-a-worktree-may-be-removed, "A dirty tree". A dirty tree that passes every other removal check
# is archived, and only then removed. `_dirty_verdict` judges it (a keep, or a reap with a plan);
# `archive_dirty_tree` runs the plan just before the removal. The archive is one commit of the dirty
# state on top of HEAD, built in a temp index so the tree's own index, branch and files do not move.
# It goes to `archive/<branch>` on the tree's own origin, and the tree goes only when the remote ref
# reads back as the pushed commit. A preview judges and prints; it pushes nothing.

NO_ARCHIVE_MARKER = ".no-archive"
ARCHIVE_REF_PREFIX = "refs/heads/archive/"
ARCHIVE_NAME_TRIES = 20  # `archive/<branch>`, then `-1` to `-19`: the suffix hooks/guard_push_delete.py ARCHIVE_COPY_SUFFIX reads
ARCHIVE_PERSONAL_SHAPES = ("email", "address")  # SECRET_SHAPES kinds that name a person, not a credential: no keep
ARCHIVE_SCAN_FILE_BYTES = 1 << 20  # a file over this is not read and its tree is kept, unless HEAD holds its path
# The cap for a path HEAD holds. A large tracked file is ordinary work, and HEAD's version excuses its old matches. A
# large new file is more likely data, and every match in it keeps the tree.
ARCHIVE_SCAN_HELD_FILE_BYTES = 4 << 20
ARCHIVE_SCAN_TOTAL_BYTES = 32 << 20  # the bytes read from one tree's files; the file past it is not read
ARCHIVE_ALWAYS_NEW_SHAPES = ("private-key",)  # the shape matches the header line only, and the key body below can be long
ARCHIVE_HELD_LINES_AFTER = 5  # time-pinned-ok: a count of lines under a match, set by no outside system: `password: |` puts its value below the name
# A run of at most this many lines is looked up in a set of HEAD's runs of the same length; a longer one is searched
# for in HEAD's whole text. A set holds HEAD's text once for each line of its run length, so a long length costs more
# memory than the few matches that long can save in time.
ARCHIVE_HELD_SET_LINES = 12  # time-pinned-ok: a count of lines, set by no outside system
# A line that ends, before trailing space or a comment, in a mark that puts the value below it. The `:` of a URL's
# `://` is not one.
ARCHIVE_VALUE_BELOW_RE = re.compile(r"(?:[|>][-+]?|[(\[{=\\]|:(?!//|#))(?=\s*(?:$|#|//|/\*|--\s))")
ARCHIVE_IDENT = {"GIT_AUTHOR_NAME": "janitor sweep", "GIT_AUTHOR_EMAIL": "janitor@localhost.invalid",
                 "GIT_COMMITTER_NAME": "janitor sweep", "GIT_COMMITTER_EMAIL": "janitor@localhost.invalid"}
_SECRET_SHAPES = {}  # the lazy import of the one home of the token shapes, skills/waiting-page/export_page.py


def _git_long(path: str, args, env=None, stdin=None):
    """One git run in PATH, for the reads and writes that outlast the bound of a `git_reads._git` read. A prompt
    never opens. No bound of ours: the caller's hook or Bash timeout stops a hang. None when git did not run."""
    try:
        return _nowindow.run(
            ["git", "-C", path, *args], capture_output=True, encoding="utf-8", errors="replace",
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never", **(env or {})},
            **({} if stdin is None else {"input": stdin}))
    except Exception:
        return None


def _git_ok(path: str, args, env=None, stdin=None):
    """The stdout of `_git_long`, or None when it failed."""
    done = _git_long(path, args, env, stdin)
    return done.stdout if done is not None and done.returncode == 0 else None


def _secret_shapes():
    """`(SECRET_SHAPES, NO_SECRET_MATCH)` from export_page.py, loaded once; None when that file cannot load.
    Loaded here, not at the top: guard.py imports this file, and the page code is not the guard's."""
    if "loaded" not in _SECRET_SHAPES:
        found = None
        try:
            import importlib.util
            spec = importlib.util.spec_from_file_location(
                "export_page", os.path.join(REPO_ROOT, "skills", "waiting-page", "export_page.py"))
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            found = (module.SECRET_SHAPES, getattr(module, "NO_SECRET_MATCH", {}))
        except Exception:
            found = None
        _SECRET_SHAPES["loaded"] = found
    return _SECRET_SHAPES["loaded"]


def _held_matcher(text: str, held: str):
    """A test of a match in TEXT: True when HELD holds, as one run of whole lines, the lines the match touches
    and the ARCHIVE_HELD_LINES_AFTER lines after them (fewer at the end of TEXT). False when the last line it
    touches opens a value that continues below (ARCHIVE_VALUE_BELOW_RE), at any distance. Each pair of first
    and last line is judged once."""
    breaks = [found.start() for found in re.finditer("\n", text)]
    ended = lambda lines: lines if lines.endswith("\n") else lines + "\n"
    held = ended(held)
    padded = "\n" + held  # built once: a search per long run reads it
    starts = [0] + [found.end() for found in re.finditer("\n", held)]  # of each line of HELD, then its end
    judged, windows = {}, {}

    def in_held(run):
        count = run.count("\n")
        if count > ARCHIVE_HELD_SET_LINES:
            return "\n" + run in padded
        if count not in windows:
            # the set keeps each run's own text, so a hash collision excuses nothing
            windows[count] = {held[begin:end] for begin, end in zip(starts, starts[count:])}
        return run in windows[count]

    def holds(match):
        pair = (bisect.bisect_left(breaks, match.start()),
                bisect.bisect_left(breaks, max(match.start(), match.end() - 1)))
        if pair not in judged:
            first, last = pair
            start_of = lambda line: breaks[line - 1] + 1 if line else 0
            after = last + ARCHIVE_HELD_LINES_AFTER
            run = text[start_of(first):breaks[after] + 1] if after < len(breaks) else text[start_of(first):]
            line = text[start_of(last):breaks[last] if last < len(breaks) else len(text)]
            judged[pair] = (not any(line.count(quote) % 2 for quote in ('"""', "'''"))
                            and not ARCHIVE_VALUE_BELOW_RE.search(line)
                            and in_held(ended(run)))
        return judged[pair]

    return holds


def _token_kind(added_text: str, held=None):
    """The kind of the first token shape in ADDED_TEXT, '' when none, None when the shapes cannot load. HELD is
    HEAD's text of the same file: a match it already holds (`_held_matcher`) does not count, save for a shape of
    ARCHIVE_ALWAYS_NEW_SHAPES. With HELD, CRLF reads as LF in both texts: a checkout may write CRLF where the blob
    holds LF."""
    loaded = _secret_shapes()
    if loaded is None:
        return None
    shapes, no_secret = loaded
    if held is not None:
        added_text, held = (text.replace("\r\n", "\n") for text in (added_text, held))
    holds = None if held is None else _held_matcher(added_text, held)
    for name, shape in shapes:
        if name in ARCHIVE_PERSONAL_SHAPES:
            continue
        skip = no_secret.get(name, lambda match: False)
        old = None if name in ARCHIVE_ALWAYS_NEW_SHAPES else holds
        # the held test first: a skip can read the rest of the match's line, and the held test is judged once a line
        if any(not (old and old(match)) and not skip(match)
               for match in shape.finditer(added_text)):
            return name
    return ""


def _blob_reads(path: str, blobs, cap):
    """`{sha: bytes}` for the index blobs BLOBS (`(name, sha)` pairs), read in two git runs: the sizes, then
    the content of each blob under the cap of any of its names. CAP gives a name's cap, and is asked only for a
    blob over ARCHIVE_SCAN_FILE_BYTES. A sha past the cap is left out. None when a read failed."""
    names = {}
    for name, sha in blobs:
        names.setdefault(sha, []).append(name)
    shas = sorted(names)
    if not shas:
        return {}
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}

    def run(mode, wanted):
        done = _nowindow.run(["git", "--no-replace-objects", "-C", path, "cat-file", mode], input=("\n".join(wanted) + "\n").encode("ascii"),
                             capture_output=True, env=env)
        return done.stdout if done.returncode == 0 else None

    try:
        sizes = run("--batch-check", shas)
        if sizes is None:
            return None
        small = []
        for line in sizes.decode("ascii", "replace").splitlines():
            sha, kind, size = (line.split() + ["", "", ""])[:3]
            if kind != "blob":
                return None
            if int(size) <= ARCHIVE_SCAN_FILE_BYTES or any(int(size) <= cap(name) for name in names[sha]):
                small.append(sha)
        data = run("--batch", small) if small else b""
        if data is None:
            return None
        at, found = 0, {}
        while at < len(data):
            end = data.index(b"\n", at)
            sha, _kind, size = data[at:end].decode("ascii").split()
            found[sha] = data[end + 1:end + 1 + int(size)]
            at = end + 1 + int(size) + 1
        return found
    except Exception:
        return None


def _head_blobs(path: str, head: str):
    """`{name: sha}` for the regular files commit HEAD holds; empty when the read failed."""
    listed = _git_ok(path, ["--no-replace-objects", "ls-tree", "-r", "-z", "--full-tree", head])
    found = {}
    for entry in (listed or "").split("\0"):
        meta, _, name = entry.partition("\t")
        parts = meta.split()
        if len(parts) == 3 and parts[0] in ("100644", "100755"):
            found[name] = parts[2]
    return found


def _content_scan(path: str, head: str, names, blobs=(), fresh=()):
    """`(kind, name)` for the first file whose content holds a token shape, `("unscanned", (name, cap))` for the
    first one not read (over the size caps, not a regular file, unreadable), `("", None)` when all were read and clean,
    `(None, None)` when the shapes cannot load. NAMES are paths under PATH: the untracked files and the changed
    tracked files the archive would hold, read whole as bytes, binary or not, and matched as latin-1: the shapes
    are ASCII. BLOBS are `(name, sha)` pairs, the index blobs that differ from HEAD, read from git under the same
    caps. A file's cap goes by its path, never its blob: ARCHIVE_SCAN_HELD_FILE_BYTES when HEAD holds the path, else
    ARCHIVE_SCAN_FILE_BYTES. A link is not followed: its target text is scanned, as git stores it. A match that
    commit HEAD's version of the same path already holds does not count (`_token_kind`), unless the path is in FRESH,
    the untracked files. A HEAD version counts toward the total cap, and one that is not read excuses nothing."""
    if _secret_shapes() is None:
        return None, None
    total = 0
    in_head, held = None, {}  # both read only once a file holds a shape

    def head_blobs():
        nonlocal in_head
        if in_head is None:
            in_head = _head_blobs(path, head)
        return in_head

    def cap(name):
        # a failed listing is empty, so it never raises the cap
        return ARCHIVE_SCAN_HELD_FILE_BYTES if name in head_blobs() else ARCHIVE_SCAN_FILE_BYTES

    def over(name, size):
        # HEAD is listed only for a file over the lower cap
        return size > ARCHIVE_SCAN_FILE_BYTES and size > cap(name)

    def unscanned(name):
        return "unscanned", (name, cap(name))

    def held_text(name):
        nonlocal total
        if name not in held:
            sha = head_blobs().get(name)
            read = None if sha is None else _blob_reads(path, [(name, sha)], cap)
            content = None if read is None else read.get(sha)
            if content is not None and total + len(content) <= ARCHIVE_SCAN_TOTAL_BYTES:
                total += len(content)
                held[name] = content.decode("latin-1")
            else:
                held[name] = None
        return held[name]

    def new_kind(name, text):
        kind = _token_kind(text)
        if not kind or not head or name in fresh:
            return kind
        return _token_kind(text, held_text(name))

    for name in sorted(names):
        full = os.path.join(path, name)
        try:
            info = os.lstat(full)
            if stat.S_ISLNK(info.st_mode):
                text = os.readlink(full)
            elif not stat.S_ISREG(info.st_mode) or over(name, info.st_size):
                return unscanned(name)
            else:
                total += info.st_size
                if total > ARCHIVE_SCAN_TOTAL_BYTES:
                    return unscanned(name)
                limit = ARCHIVE_SCAN_FILE_BYTES if info.st_size <= ARCHIVE_SCAN_FILE_BYTES else cap(name)
                with open(full, "rb") as handle:
                    text = handle.read(limit + 1).decode("latin-1")
        except OSError:
            return unscanned(name)
        kind = new_kind(name, text)
        if kind:
            return kind, name
    read = _blob_reads(path, blobs, cap)
    for name, sha in sorted(blobs):
        content = None if read is None else read.get(sha)
        total += 0 if content is None else len(content)
        # a blob read for a held path may be over the cap of a new path that shares it
        if content is None or over(name, len(content)) or total > ARCHIVE_SCAN_TOTAL_BYTES:
            return unscanned(name)
        kind = new_kind(name, content.decode("latin-1"))
        if kind:
            return kind, name
    return "", None


def _names_secret_file(name: str):
    """True when the basename NAME is a secret file name (hooks/guard_env.py, the one home); None when the guard module cannot load."""
    try:
        import guard_env
        return guard_env.names_secret_file(name)
    except Exception:
        return None


def _build_excludes(path: str, optout):
    """The folders the archive leaves out, as paths under PATH with `/`: every build folder and trash
    folder `scan_worktree` finds for `build_dir_names`, git-ignored or not. A folder that holds a file
    git tracks stays in, so an edit to tracked work is never dropped. None when a read failed."""
    names = build_dir_names(optout)
    if names is None:
        return None
    builds, trash = scan_worktree(path, names)
    rels = sorted({os.path.relpath(folder, path).replace(os.sep, "/") for folder in builds + trash})
    if not rels:
        return []
    indexed = _git_ok(path, ["ls-files", "-z", "--cached", "--", *[":(literal)" + rel for rel in rels]])
    committed = _git_ok(path, ["ls-tree", "-r", "--name-only", "-z", "HEAD", "--", *rels])
    if indexed is None or committed is None:
        return None
    tracked = {name for name in (indexed + committed).split("\0") if name}
    return [rel for rel in rels if not any(name == rel or name.startswith(rel + "/") for name in tracked)]


def _specs(excludes):
    return [".", *[":(exclude,literal)" + rel for rel in excludes]]


def _dirty_reads(path: str, excludes):
    """What the archive would hold, from git, outside EXCLUDES: `(untracked, changed, gitlinks, staged, stages)`.
    UNTRACKED: the untracked paths git does not ignore (a nested repository ends in `/`). CHANGED: `(status, path)`
    of the files on disk against HEAD, renames split. GITLINKS: the submodule paths. STAGED: `(status, path, sha)`
    of the index against HEAD, the new blob's sha being "" for a delete; empty when the index equals HEAD.
    STAGES: `(path, stage, sha)` of every unmerged path, which STAGED leaves out. None when any read failed."""
    specs = _specs(excludes)
    others = _git_ok(path, ["ls-files", "-z", "--others", "--exclude-standard", "--", *specs])
    status = _git_ok(path, ["diff", "HEAD", "--name-status", "-z", "--no-renames", "--no-ext-diff", "--", *specs])
    indexed = _git_ok(path, ["ls-files", "-s", "-z"])
    cached = _git_ok(path, ["diff", "--cached", "--raw", "--no-abbrev", "-z", "--no-renames", "--no-ext-diff", "HEAD", "--", *specs])
    if others is None or status is None or indexed is None or cached is None:
        return None
    fields = [item for item in status.split("\0") if item]
    changed = list(zip(fields[0::2], fields[1::2]))
    gitlinks = [entry.split("\t", 1)[1] for entry in indexed.split("\0") if entry.startswith("160000 ") and "\t" in entry]
    stages = []
    for meta, tab, name in (entry.partition("\t") for entry in indexed.split("\0")):
        parts = meta.split()
        if tab and len(parts) == 3 and parts[2] != "0":
            stages.append((name, parts[2], parts[1]))
    staged, items = [], [item for item in cached.split("\0") if item]
    for meta, name in zip(items[0::2], items[1::2]):
        parts = meta.lstrip(":").split()
        if len(parts) != 5:
            return None
        if parts[4][0] == "U":
            continue
        staged.append((parts[4][0], name, "" if parts[4][0] == "D" else parts[3]))
    return [item for item in others.split("\0") if item], changed, gitlinks, staged, stages


def _merge_keep(path: str, merge_heads, stages):
    """`(code, why)`, as `_leaks`: clean only when the archive can give the open merge back. Each of MERGE_HEADS must be
    in a branch origin lists now, and each side of a conflict (stage 2, stage 3) must be what HEAD, or the one merge
    head, holds at that path, so that merging again makes it."""
    if not merge_heads:
        return ("keep", UNMERGED_PATH) if stages else ("", "")
    live = git_reads.ls_remote_heads(path, "origin")
    if live is None:
        return "keep", "origin's branches could not be read"
    beyond = git_reads._git(path, "rev-list", "--ignore-missing", "--max-count=1", "--stdin",
                            stdin=git_reads.rev_input(merge_heads, live), capped=False)
    if beyond is None or beyond.returncode != 0:
        return "unreadable", NO_UNPUSHED
    if beyond.stdout.strip():
        return "keep", "origin does not hold the merge head"
    if not stages:
        return "", ""
    if len(merge_heads) != 1:
        return "keep", UNMERGED_PATH
    for stage, rev in (("2", "HEAD"), ("3", merge_heads[0])):
        listed = _git_ok(path, ["ls-tree", "-r", "-z", "--full-tree", rev])
        if listed is None:
            return "unreadable", NO_DIRTY
        held = {name: meta.split()[2] for meta, tab, name in (item.partition("\t") for item in listed.split("\0")) if tab}
        for name, at, sha in stages:
            if at == stage and held.get(name) != sha:
                return "keep", "a conflict stage of %s is in neither parent" % name
    return "", ""


def _leaks(path: str, head: str, untracked, changed, staged, conflicted=()):
    """`(code, why)` for what the archive push would send: the dirty files and their names, and every commit of
    HEAD (the sha the caller read, and the only one it may build on) that origin's branches lack, merges included (`_unpushed_leaks`). CODE is "unreadable" (a read failed, WHY names it),
    "keep" (WHY is the reason), or "" (clean). Run by the judge and again by the archive just before it builds the
    commit."""
    new_names = untracked + [name for status, name, *_ in changed + staged if status == "A"] + sorted(set(conflicted))
    names = untracked + [name for status, name in changed if status != "D"]
    blobs = [(name, sha) for status, name, sha in staged if status != "D"]
    code, why = _file_leaks(path, head, new_names, names, blobs, set(untracked))
    if code:
        return code, why
    if not head:
        return "unreadable", NO_UNPUSHED
    heads = git_reads.ls_remote_heads(path, "origin")
    if heads is None:  # no push can be checked against a remote that does not answer
        return "keep", "origin's branches could not be read"
    return _unpushed_leaks(path, head, heads)


def _file_leaks(path: str, head: str, new_names, names, blobs, fresh=()):
    """`(code, why)`, as `_leaks`, for files: the secret names and token shapes in NEW_NAMES, and the content of
    NAMES (files on disk) and BLOBS (`(name, sha)` pairs) under `_content_scan`'s caps, against commit HEAD."""
    for name in new_names:
        secret = _names_secret_file(os.path.basename(name))
        if secret is None:
            return "unreadable", NO_DIRTY
        if secret:
            return "keep", "secret-named file %s" % name
    kind, found = _content_scan(path, head, names, blobs, fresh)
    if kind is None:
        return "unreadable", NO_DIRTY
    if kind == "unscanned":
        name, cap = found
        return "keep", ("file %s was not scanned (over %d bytes, over %d in all, or not readable)"
                        % (name, cap, ARCHIVE_SCAN_TOTAL_BYTES))
    if kind:
        return "keep", "a %s shape in file %s" % (kind, found)
    kind = _token_kind("\n".join(new_names))
    if kind is None:
        return "unreadable", NO_DIRTY
    return ("keep", "a %s shape in a file name" % kind) if kind else ("", "")


def _tree_leaks(path: str, head: str, trees):
    """`_file_leaks` for every name and blob a tree of TREES adds or changes against commit HEAD: what the
    archive push would send, read from the trees it pushes."""
    new_names, blobs = set(), set()
    for tree in trees:
        listed = _git_ok(path, ["--no-replace-objects", "diff-tree", "-r", "-z", "--raw", "--no-abbrev",
                                "--no-renames", head, tree])
        if listed is None:
            return "unreadable", NO_DIRTY
        items = [item for item in listed.split("\0") if item]
        for meta, name in zip(items[0::2], items[1::2]):
            parts = meta.lstrip(":").split()
            if len(parts) != 5:
                return "unreadable", NO_DIRTY
            if parts[4] == "A":
                new_names.add(name)
            if parts[4] != "D":
                blobs.add((name, parts[3]))
    return _file_leaks(path, head, sorted(new_names), [], blobs)


def _archive_name(entry: dict):
    """The name under `archive/` for ENTRY's tree: its branch, or for a detached HEAD the folder's name."""
    return entry.get("branch") or os.path.basename(os.path.normpath(entry["path"]))


def _archive_opt_out(where: str, path: str):
    """`(keep, optout)`. KEEP is the decision when PATH's dirty state may not be archived (an opt-out, or
    one that could not be read), else None. OPTOUT is the repository's, for the caller's excludes."""
    def keep(why):
        return {"path": path, "action": "keep", "reason": "dirty: " + why}

    if os.path.lexists(os.path.join(path, NO_ARCHIVE_MARKER)):
        return keep("%s file in the tree root" % NO_ARCHIVE_MARKER), None
    optout = read_optout(where)
    if optout is None:
        return _blind(path, NO_OPTOUT), None
    if optout.get("noArchive") is True:
        return keep("noArchive is set for this repository"), None
    return None, optout


def _dirty_verdict(where: str, entry: dict, path: str, decision: dict):
    """DECISION, a reap that held for a dirty tree, becomes a keep (`dirty: <why>`) or carries its plan:
    `dirty_plan` "archive" (with `archive_branch`) or "none" (only build output is dirty), and `force_dirty`,
    which `remove_worktree` turns into one --force. Every read here is repeated by `archive_dirty_tree` just
    before the act. The checks run cheapest first."""
    def keep(why):
        return {"path": path, "action": "keep", "reason": "dirty: " + why}

    branch = _archive_name(entry)
    opted_out, optout = _archive_opt_out(where, path)
    if opted_out:
        return opted_out
    excludes = _build_excludes(path, optout)
    reads = None if excludes is None else _dirty_reads(path, excludes)
    if reads is None:
        return _blind(path, NO_DIRTY)
    untracked, changed, gitlinks, staged, stages = reads
    if gitlinks or any(name.endswith("/") for name in untracked):
        return keep("a submodule or a nested repository holds work the archive cannot copy")
    stopped = _stopped_work(path)
    if stopped is None:
        return _blind(path, NO_STOPPED)
    merge_heads = stopped[1]
    code, why = _merge_keep(path, merge_heads, stages)
    if code == "unreadable":
        return _blind(path, why)
    if code:
        return keep(why)
    if not untracked and not changed and not staged and not merge_heads:
        decision.update(dirty_plan="none", force_dirty=True,
                        reason="removable: dirty with build output only, nothing to archive")
        return decision
    code, why = _leaks(path, _head_of(path), untracked, changed, staged, [name for name, _at, _sha in stages])
    if code == "unreadable":
        return _blind(path, why)
    if code:
        return keep(why)
    decision.update(dirty_plan="archive", archive_branch=branch, force_dirty=True,
                    reason="removable: dirty tree, archive/%s first, then removed" % branch)
    return decision


def _state_tree(path: str, excludes):
    """The tree object of PATH's dirty state: the files on disk of every path the index holds, git-ignored or
    not, plus every untracked file git does not ignore, outside EXCLUDES. Built in a temp index from the tree
    of PATH's index, which carries no assume-unchanged or skip-worktree bit, so the tree's index, branch and
    files do not move. None on a failed read."""
    index_tree = _index_tree(path)
    if index_tree is None:
        return None
    indexed = _git_ok(path, ["ls-files", "-z", "--cached"])
    held = _git_ok(path, ["ls-tree", "-r", "-z", "--name-only", index_tree])
    if indexed is None or held is None:
        return None
    # `write-tree` leaves out an intent-to-add path, and `add -A` skips it when git ignores it.
    omitted = [name for name in sorted(set(indexed.split("\0")) - set(held.split("\0")))
               if os.path.islink(os.path.join(path, name)) or os.path.isfile(os.path.join(path, name))]
    folder = tempfile.mkdtemp(prefix="janitor-archive-")
    try:
        env = {"GIT_INDEX_FILE": os.path.join(folder, "index")}
        if _git_ok(path, ["read-tree", index_tree], env) is None:
            return None
        if _git_ok(path, ["add", "-A", "--", *_specs(excludes)], env) is None:
            return None
        if omitted and _git_ok(path, ["add", "-f", "--", *[":(literal)" + name for name in omitted]], env) is None:
            return None
        written = _git_ok(path, ["write-tree"], env)
        return written.strip() if written else None
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def _index_tree(path: str):
    """The tree object of PATH's own index, an unmerged path left out. None on a failed read."""
    written = _git_ok(path, ["write-tree"])
    if written and written.strip():
        return written.strip()
    # git writes no tree from a conflicted index: drop its unmerged paths in a copy.
    unmerged = _git_ok(path, ["ls-files", "-u", "-z"])
    if not unmerged:
        return None
    names = {entry.partition("\t")[2] for entry in unmerged.split("\0") if entry}
    folder = tempfile.mkdtemp(prefix="janitor-archive-")
    try:
        index = os.path.join(folder, "index")
        shutil.copyfile(os.path.join(git_reads.checkout_git_dir(path), "index"), index)
        env = {"GIT_INDEX_FILE": index}
        if _git_ok(path, ["update-index", "-z", "--force-remove", "--stdin"], env,
                   "".join(name + "\0" for name in sorted(names))) is None:
            return None
        written = _git_ok(path, ["write-tree"], env)
        return written.strip() if written and written.strip() else None
    except (OSError, UnicodeDecodeError, TypeError):
        return None
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def _fingerprint(path: str, excludes):
    """What the archive holds of PATH now (`_state_words`), read again. None on a failed read, or a stopped operation
    that keeps the tree. Two equal fingerprints mean nothing the archive holds changed between them."""
    stopped = _stopped_work(path)
    if stopped is None or stopped[0]:
        return None
    unmerged = _git_ok(path, ["ls-files", "-u", "-z"]) if stopped[1] else ""
    state, index = _state_tree(path, excludes), _index_tree(path)
    if state is None or index is None or unmerged is None:
        return None
    return _state_words(state, index, stopped[1], unmerged)


def _state_words(state: str, index: str, merge_heads, unmerged: str):
    """One string for the tree of the files on disk, the tree of the index, and, in an open merge, the merge heads and
    the `ls-files -u -z` text."""
    return " ".join([state, index, *merge_heads, unmerged])


def dirty_tree_unchanged(root: str, path: str, decision: dict):
    """True when PATH still holds what `archive_dirty_tree` proved safe to lose: the fingerprint it took, or
    for plan "none" no change and no untracked file outside the build folders. `remove_worktree` asks it right
    before its --force, so a file written after the archive keeps the tree."""
    optout = read_optout(root)
    excludes = None if optout is None else _build_excludes(path, optout)
    if excludes is None:
        return False
    if decision.get("dirty_plan") == "none":
        reads = _dirty_reads(path, excludes)
        return reads is not None and not reads[0] and not reads[1] and not reads[3] and _stopped_work(path) == ("", [])
    return decision.get("archive_state") is not None and _fingerprint(path, excludes) == decision["archive_state"]


def _remote_ref(path: str, ref: str):
    """The sha origin holds at REF, "" when origin has no such ref, None when the read failed."""
    try:
        code, listed, stopped = _nowindow.run_until_hang(
            ["git", "-C", path, "ls-remote", "origin", ref],
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"},
            stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        return None
    if code != 0 or stopped:
        return None
    for line in listed.splitlines():
        sha, _, name = line.partition("\t")
        if name == ref:
            return sha
    return ""


def _push(path: str, *args):
    """One `git push` in PATH, stopped only on a hang (decision `hang-stop`). No annotated tag and no submodule goes
    with it, since nothing scanned them. `(True, "")`, `(False, why)` when git refused, or None when git gave no
    answer or was stopped."""
    try:
        code, out, stopped = _nowindow.run_until_hang(
            ["git", "-C", path, "push", "--porcelain", "--no-verify", "--no-follow-tags", "--recurse-submodules=no",
             *args], env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"},
            stdin=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    except Exception:
        return None
    if stopped:
        return None
    lines = [line for line in out.strip().splitlines() if line != "Done"]
    return code == 0, "" if code == 0 else (lines[-1] if lines else "git refused")


NO_ANSWER = "git gave no answer"  # a push that got none: the free-branch archive then pushes nothing more in that repository


def _name_leak(name: str):
    """`(code, why)`, as `_leaks`, for the branch or folder NAME that an archive push would publish."""
    kind = _token_kind(name)
    if kind is None:
        return "unreadable", NO_UNPUSHED
    return ("keep", "a %s shape in the branch name" % kind) if kind else ("", "")


def _masked(line: str) -> str:
    """LINE with each token shape in it, and the rest of that word, replaced, so that the report never prints a
    token-shaped name whole. Some shapes match only a label, such as `password=`; the value follows it."""
    loaded = _secret_shapes()
    for name, shape in loaded[0] if loaded else ():
        if name not in ARCHIVE_PERSONAL_SHAPES:
            line = re.sub("(%s)\\S*" % re.escape("[%s]" % name), r"\1", shape.sub("[%s]" % name, line))
    return line


def _push_archive(path: str, branch: str, sha: str):
    """Push commit SHA to `archive/<BRANCH>` on PATH's origin and read the ref back. A ref of that name whose commit
    SHA contains is moved forward, never forced. Any other commit keeps the name, so `-1`, `-2` and on are tried.
    `(archive/<name>, None)` when origin holds SHA there, else `(None, why)`. Nothing is pushed unless origin's one
    push URL is its fetch URL: the secret scan and the read-back read the fetch URL. A BRANCH that holds a
    token shape is not pushed (`_name_leak`)."""
    code, why = _name_leak(branch)
    if code:
        return None, "archive push refused: " + why
    fetched = git_reads._git(path, "remote", "get-url", "origin")
    pushed_to = git_reads._git(path, "remote", "get-url", "--push", "--all", "origin")
    if fetched is None or fetched.returncode != 0 or pushed_to is None or pushed_to.returncode != 0:
        return None, "archive push failed: origin's URLs could not be read"
    if pushed_to.stdout.splitlines() != fetched.stdout.splitlines():
        return None, "archive push refused: origin's push URL differs from its fetch URL"
    for attempt in range(ARCHIVE_NAME_TRIES):
        name = branch if attempt == 0 else "%s-%d" % (branch, attempt)
        ref = ARCHIVE_REF_PREFIX + name
        # A lease on no value only creates the ref: a plain push would fast-forward an older archive of that name.
        spec = "%s:%s" % (sha, ref)
        pushed = _push(path, "--force-with-lease=%s:" % ref, "origin", spec)
        if pushed is None:
            return None, "archive push failed: " + NO_ANSWER
        if pushed[0]:
            break
        taken = _remote_ref(path, ref)
        if not taken:  # origin has no such name (or would not say): the push failed for another reason
            return None, "archive push failed: %s" % pushed[1]
        if _git_ok(path, ["--no-replace-objects", "merge-base", "--is-ancestor", taken, sha]) is not None:
            pushed = _push(path, "origin", spec)  # a plain push: git refuses it unless it is a fast-forward
            if pushed is None:
                return None, "archive push failed: " + NO_ANSWER
            if pushed[0]:
                break
    else:
        return None, "archive push failed: archive/%s to -%d are all taken" % (branch, ARCHIVE_NAME_TRIES - 1)
    shown = ref[len("refs/heads/"):]
    if _remote_ref(path, ref) != sha:
        return None, "archive read-back did not match: %s is not the pushed commit" % shown
    return shown, None


# ------------------------------------------------------------------ archiving unpushed commits
#
# when-a-worktree-may-be-removed, "Unpushed commits". The commits go to `archive/<branch>` (`_push_archive`) once
# every line, file name and message they add has passed the secret checks.


def _unpushed_leaks(path: str, head: str, remote_shas):
    """`_leaks` for the commits HEAD holds and no sha of REMOTE_SHAS reaches: the file names they add or change
    (secret names and token shapes), their messages, and the lines each one adds, a merge's own lines (in no parent) included. Removed and context
    lines are not scanned."""
    def log(*args):
        try:
            with tempfile.TemporaryFile() as revs:  # a file: the remote's head list can pass the argument limit
                revs.write(git_reads.rev_input([head], remote_shas).encode("ascii"))
                revs.seek(0)
                code, out, stopped = _nowindow.run_until_hang(
                    ["git", "--no-replace-objects", "-C", path, "log", "--ignore-missing", "--stdin", "--root",
                     *args], stdin=revs, stderr=subprocess.DEVNULL)
        except Exception:
            return None
        return out if code == 0 and not stopped else None

    messages = log("--format=%B")
    names = log("--format=", "--cc", "--name-only", "-z", "--no-renames", "--diff-filter=d")
    patch = log("--format=", "-p", "--cc", "--text", "--no-color", "--no-ext-diff", "--no-textconv",
                "--submodule=short", "-M")
    if messages is None or names is None or patch is None:
        return "unreadable", NO_UNPUSHED
    for name in (item.lstrip("\n") for item in names.split("\0")):
        secret = _names_secret_file(os.path.basename(name)) if name else False
        if secret is None:
            return "unreadable", NO_UNPUSHED
        if secret:
            return "keep", "secret-named file %s" % name
    if len(patch) > ARCHIVE_SCAN_TOTAL_BYTES:
        return "keep", "the diff was not scanned (over %d bytes)" % ARCHIVE_SCAN_TOTAL_BYTES
    added, columns = [messages, names.replace("\0", "\n")], 0  # columns: one per parent, inside a hunk
    for line in patch.split("\n"):  # not splitlines: a `\r` inside an added line must not cut it from its `+`
        if line.startswith("@@"):
            columns = len(line) - len(line.lstrip("@")) - 1
        elif line.startswith("diff "):
            columns = 0
        elif not columns and line.startswith("Binary files "):  # a merge's combined diff shows no bytes, --text or not
            return "keep", "a binary file in a merge commit was not scanned"
        elif columns and line.startswith("+" * columns):
            added.append(line[columns:])
    kind = _token_kind("\n".join(added))
    if kind is None:
        return "unreadable", NO_UNPUSHED
    return ("keep", "a %s shape in an unpushed commit" % kind) if kind else ("", "")


def _head_of(path: str) -> str:
    """The sha of HEAD in PATH, "" when the read failed. A read that stops on a hang."""
    head = git_reads._git(path, "rev-parse", "HEAD", capped=False)
    return head.stdout.strip() if head is not None and head.returncode == 0 else ""


def _origin_heads(path: str):
    """`{ref: sha}` for the branches origin lists now, or None when the read failed."""
    listed = git_reads._git(path, "ls-remote", "--heads", "origin", capped=False,
                            env=dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never"))
    if listed is None or listed.returncode != 0:
        return None
    return dict(line.split("\t", 1)[::-1] for line in listed.stdout.splitlines() if "\t" in line)


def _unpushed_verdict(where: str, entry: dict, path: str, decision: dict):
    """DECISION, a reap that held for a tree with unpushed commits, becomes a keep (`unpushed: <why>`) or carries
    `unpushed_head` (the commit scanned, and the only one the caller may push) and `archive_branch`."""
    def keep(why):
        return {"path": path, "action": "keep", "reason": "unpushed: " + why}

    if os.path.lexists(os.path.join(path, NO_ARCHIVE_MARKER)):
        return keep("%s file in the tree root" % NO_ARCHIVE_MARKER)
    optout = read_optout(where)
    if optout is None:
        return _blind(path, NO_OPTOUT)
    if optout.get("noArchive") is True:
        return keep("noArchive is set for this repository")
    heads = _origin_heads(path)
    head = _head_of(path)
    if heads is None:
        return _blind(path, NO_PUSHED)
    if not head:
        return _blind(path, NO_UNPUSHED)
    branch = entry.get("branch")
    if branch and "refs/heads/" + branch in heads:
        return keep("origin already has a branch %s" % branch)
    code, why = _unpushed_leaks(path, head, heads.values())
    if code == "unreadable":
        return _blind(path, why)
    if code:
        return keep(why)
    name = _archive_name(entry)
    decision.update(unpushed_head=head, archive_branch=name,
                    reason="removable: unpushed commits, archive/%s first, then removed" % name)
    return decision


def _archive_unpushed(path: str, decision: dict, judge_again):
    """Push DECISION's `unpushed_head`, then turn DECISION, in place, into what JUDGE_AGAIN says of the tree now
    that origin holds that commit. A failed push is a keep."""
    sha = decision["unpushed_head"]
    ref, why = _push_archive(path, decision["archive_branch"], sha)
    if ref is None:
        decision.pop("unpushed_head")
        decision.update(action="keep", reason="unpushed: " + why)
        return
    cache = _pushed_cache(path)
    if cache is not None:
        cache[sha] = True  # this run's listing of origin predates the push
    again = judge_again()
    decision.clear()
    decision.update(again, archive_ref=ref)
    if again["action"] == "reap":
        decision.update(unpushed_head=sha, reason="removable: unpushed commits archived to %s, then removed" % ref)


def archive_own_tree(where: str, entry: dict):
    """At agent end: push the ended agent's own unpushed commits to their archive ref, under the sweep's secret
    checks, and leave the tree. Dirty files are neither pushed nor touched. A Claude agent lock (its host's) does not stop the push; any other lock does. Returns
    `{"archive": ref}`, `{"notArchived": why}`, or `{}` when there is nothing to push or a live session stands
    in the tree. A tree whose HEAD is on a remote-tracking ref costs one local read and no network."""
    path = entry["path"]
    if _remote_tracking_keep(path) is None:
        return {}
    if git_reads.porcelain(path) is None:
        return {"notArchived": "unpushed: git status could not be read"}
    live = git_reads.worktree_live_session(path, absent_is_out=True)
    if live is None:
        return {"notArchived": "unpushed: the live sessions could not be read"}
    if live:
        return {}
    pushed = fully_pushed(path)
    if pushed is None:
        return {"notArchived": "unpushed: the remote's branches could not be read"}
    if pushed:
        return {}
    merged = _merged_read(where, path)
    if merged is None:
        return {"notArchived": "unpushed: whether HEAD is merged could not be read"}
    if merged:
        return {}
    locked = entry.get("locked_reason")
    if locked is not None and not AGENT_LOCK_RE.match(locked):
        return {"notArchived": "locked: %s" % locked}
    decision = _unpushed_verdict(where, entry, path, {"path": path, "action": "reap"})
    if decision["action"] != "reap":
        return {"notArchived": decision["reason"]}
    ref, why = _push_archive(path, decision["archive_branch"], decision["unpushed_head"])
    return {"archive": ref} if ref else {"notArchived": why}


# ------------------------------------------------------------------ archiving a branch with no worktree
#
# Rule `shared-trees-archive-then-delete`: a local branch that is the only copy of its commits, checked out nowhere,
# goes to `archive/<branch>` and is then deleted. A full run with no deadline does this unless `--no-archive-branches`.
# `_free_branch_verdict` reads no commit; `_archive_free_branches` scans, pushes and cuts, longest idle first.
# Cost per repository with a candidate: one `ls-remote`, and for each candidate one `remote get-url`, one
# `for-each-ref`, one `rev-parse`, one `ls-tree` and three `git log` runs; for each archived branch also the push and
# read-back of `_push_archive` and the four starts of the cut. No file beyond the cut's tombstone and restore log line.

ARCHIVE_BRANCH_CAP = 50  # time-pinned-ok: a count of branches archived in one repository in one run, set by no outside system


def _only_copy_keep(branch: str, why: str):
    return {"name": branch, "action": "keep", "reason": "only-copy: " + why}


def _free_branch_verdict(root: str, base: str, branch: str, origin_heads):
    """The decision for a free only-copy BRANCH before its commits are read: a keep, or a `reap` that carries
    `idle_seconds`, which `_archive_free_branches` still has to scan and push. ORIGIN_HEADS() is `_origin_heads`,
    read once for the repository."""
    def keep(why):
        return _only_copy_keep(branch, why)

    default = base[len("origin/"):] if base.startswith("origin/") else base
    if branch.startswith("archive/"):
        return keep("an archive/ branch")
    if branch == default:
        return keep("it is the default branch")
    primary = git_reads.primary_checkout(root)
    if primary is None:
        return keep(NO_PRIMARY)
    opted_out, _optout = _archive_opt_out(root, primary)
    if opted_out:
        return keep(opted_out["reason"].split(": ", 1)[1])
    common = git_reads.git_common_dir(root)
    try:
        # The branch's reflog file, by its time: an empty log counts, and a commit's date says nothing of the branch.
        idle = time.time() - os.stat(os.path.join(common or "", "logs", "refs", "heads", *branch.split("/"))).st_mtime
    except OSError:
        return keep("no reflog file, so its idle time is unknown")
    if common is None or idle < STRICT_UNMERGED_IDLE_SECONDS:
        return keep("idle under %d hours" % (STRICT_UNMERGED_IDLE_SECONDS // 3600))
    url = git_reads._git(root, "remote", "get-url", "origin")
    if url is None or url.returncode != 0:
        return keep("no origin remote could be read")
    heads = origin_heads()
    if heads is None:
        return keep("origin's branches could not be read")
    if "refs/heads/" + branch in heads:
        return keep("origin already has a branch %s" % branch)
    upstream = git_reads._git(root, "for-each-ref", "--format=%(upstream:remotename)%09%(upstream:remoteref)",
                              "refs/heads/" + branch)
    if upstream is None or upstream.returncode != 0:
        return keep("its upstream could not be read")
    remote, _, ref = upstream.stdout.strip().partition("\t")
    if remote == "origin" and ref != "refs/heads/" + default and ref in heads:
        return keep("its upstream branch %s is on origin" % ref)
    return {"name": branch, "action": "reap", "reason": "archive: archive/%s first, then deleted" % branch,
            "idle_seconds": idle}


def cut_at(root: str, branch: str, commit: str, decision: dict, restore_log_path: str, prefix: str):
    """`reap_branch`, only when BRANCH still reads as COMMIT, the commit archived. Else DECISION is a keep,
    and its reason starts with PREFIX."""
    reap_branch(root, branch, decision, restore_log_path, expected=commit)
    if decision["action"] == "keep":
        decision["reason"] = "%s: %s" % (prefix, decision["reason"])


def _archive_free_branches(root: str, candidates, confirm: bool, origin_heads, restore_log_path: str):
    """Turn each of CANDIDATES (`_free_branch_verdict`'s `reap` dicts) into what happened, in place, longest idle
    first: the secret checks of `_unpushed_leaks`, the push and read-back of `_push_archive`, then the cut. A preview
    (no CONFIRM) scans every one and pushes nothing. Returns `(left by the cap, kept by the secret checks)`."""
    archived = capped = refused = 0
    silent = False
    for decision in sorted(candidates, key=lambda d: (-d["idle_seconds"], d["name"])):
        branch = decision["name"]

        def keep(why):
            decision.update(_only_copy_keep(branch, why))

        if silent:
            keep("not pushed: an earlier push in this repository got no answer")
            continue
        if confirm and archived >= ARCHIVE_BRANCH_CAP:
            capped += 1
            keep("over the cap of %d archived branches a run" % ARCHIVE_BRANCH_CAP)
            continue
        tip = git_reads._git(root, "rev-parse", "refs/heads/" + branch + "^{commit}")
        if tip is None or tip.returncode != 0:
            keep("the branch tip could not be read")
            continue
        sha = tip.stdout.strip()
        marked = git_reads._git(root, "ls-tree", "--full-tree", "--name-only", sha, "--", NO_ARCHIVE_MARKER)
        if marked is None or marked.returncode != 0:
            keep("its tip commit could not be read")
            continue
        if marked.stdout.strip():
            keep("its tip commit holds %s" % NO_ARCHIVE_MARKER)
            continue
        code, why = _name_leak(branch)
        if not code:
            code, why = _unpushed_leaks(root, sha, origin_heads().values())
        if code:
            refused += 1
            keep(why)
            continue
        if not confirm:
            continue
        ref, why = _push_archive(root, branch, sha)
        if ref is None:
            silent = why.endswith(NO_ANSWER)
            keep(why)
            continue
        archived += 1
        decision["reason"] = "archived: %s holds it, then deleted" % ref
        cut_at(root, branch, sha, decision, restore_log_path, "only-copy")
        if decision["action"] == "keep":
            decision["reason"] += "; the archive stays at %s" % ref
    return capped, refused


def _merge_message(path: str, branch: str, head: str, merge_heads, index_commit: str, stages):
    """The archive commit's message for a stopped merge: the commits, and restore commands that run as printed, the
    first in a clone, the rest in the folder it makes."""
    merged = " ".join(merge_heads)
    # git refuses histories with no merge base unless told; a failed read prints the flag, which is then harmless
    related = all(_git_ok(path, ["--no-replace-objects", "merge-base", head, other]) for other in merge_heads)
    # AUTO_MERGE comes from the ort strategy only, and a recorded resolution would change the files the patch reads
    git = "git -c rerere.enabled=false" if stages else "git"
    strategy = "-s ours " if not stages else "-s ort " if len(merge_heads) == 1 else ""
    flags = ("" if related else "--allow-unrelated-histories ") + strategy
    lines = ["Dirty state of %s, a stopped merge of %s into %s, archived by the janitor sweep before the tree was removed"
             % (branch, merged, head), "",
             "To restore, fetch origin, and run the first in the clone, the rest in <dir>. <archive> is this commit.",
             "`git worktree add --detach <dir> %s`" % head,
             "`%s merge --no-commit --no-ff %s%s`" % (git, flags, merged)]
    if stages:
        # `git restore --source` stops on an unmerged path the source lacks. A patch from the merge's own tree
        # (AUTO_MERGE) changes the files only, so the conflict stages stay.
        lines += ["`git diff-tree -r -p --binary --output=janitor-restore.patch AUTO_MERGE <archive>`",
                  "`git apply --allow-empty --whitespace=nowarn janitor-restore.patch`",
                  "`git clean -fqx -- janitor-restore.patch`"]
        if index_commit:
            lines.append("These commands do not bring back changes you staged beside the conflict. They are in the tree of "
                         "<archive>^2, which is the index without the conflicted paths.")
    else:
        lines += ["`git restore --source=%s --staged --worktree -- :/`" % ("<archive>^2" if index_commit else head),
                  "`git restore --source=<archive> --worktree -- :/`"]
    return "\n".join(lines)


def archive_dirty_tree(root: str, path: str, decision: dict):
    """Run DECISION's `dirty_plan` just before the removal. True when the tree may be removed (the archive
    is proven, or nothing needs one). Otherwise DECISION is a keep, and nothing was removed. Archive: the
    judge's secret checks run again, then on the two trees built to be pushed (`_tree_leaks`); the state commit goes to `archive/<branch>` on origin, `-1`, `-2` and on
    when that name is taken, with the staged index as a second parent when it differs from HEAD, and each
    MERGE_HEAD of a stopped merge as a parent after it; the remote
    ref must read back as the pushed sha. DECISION["archive_state"] is the fingerprint `remove_worktree`
    checks again right before the removal."""
    def keep(why):
        decision.update(action="keep", reason="dirty: " + why)
        for key in ("dirty_plan", "force_dirty"):
            decision.pop(key, None)
        return False

    optout = read_optout(root)
    excludes = None if optout is None else _build_excludes(path, optout)
    reads = None if excludes is None else _dirty_reads(path, excludes)
    if reads is None:
        decision.update(_blind(path, NO_DIRTY))
        return False
    untracked, changed, _gitlinks, staged, stages = reads
    stopped = _stopped_work(path)
    if stopped is None:
        decision.update(_blind(path, NO_STOPPED))
        return False
    why, merge_heads = stopped
    if decision["dirty_plan"] == "none":
        same = not untracked and not changed and not staged and not why and not merge_heads
        return True if same else keep("the tree changed after it was judged")
    if why:
        return keep(why)
    code, why = _merge_keep(path, merge_heads, stages)
    if code == "unreadable":
        decision.update(_blind(path, why))
        return False
    if code:
        return keep(why)
    unmerged = _git_ok(path, ["ls-files", "-u", "-z"]) if merge_heads else ""
    scanned = _head_of(path)
    code, why = _leaks(path, scanned, untracked, changed, staged, [name for name, _at, _sha in stages])
    if code == "unreadable":
        decision.update(_blind(path, why))
        return False
    if code:
        return keep(why)
    tree, index_tree = _state_tree(path, excludes), _index_tree(path)
    head = _git_ok(path, ["rev-parse", "HEAD", "HEAD^{tree}"])
    if tree is None or index_tree is None or unmerged is None or head is None or len(head.split()) != 2:
        return keep("could not read the dirty state to archive")
    head_commit, head_tree = head.split()
    if head_commit != scanned:
        return keep("HEAD moved after the secret check")
    code, why = _tree_leaks(path, head_commit, (tree, index_tree))
    if code == "unreadable":
        decision.update(_blind(path, why))
        return False
    if code:
        return keep(why)
    state_words = _state_words(tree, index_tree, merge_heads, unmerged)
    if tree == head_tree and index_tree == head_tree and not merge_heads:
        decision["reason"] = "removable: dirty, and the state holds nothing beyond HEAD"
        decision["archive_state"] = state_words
        return True
    branch = decision["archive_branch"]
    parents, index_commit = ["-p", head_commit], ""
    if index_tree != head_tree:  # the staged blobs are not in the files on disk: keep them as a second parent
        staged_commit = _git_ok(path, ["-c", "commit.gpgsign=false", "commit-tree", index_tree, "-p", head_commit, "-m",
                                       "Staged state of %s, archived by the janitor sweep" % branch], ARCHIVE_IDENT)
        if not staged_commit or not staged_commit.strip():
            return keep("could not write the archive commit")
        index_commit = staged_commit.strip()
        parents += ["-p", index_commit]
    for merged in merge_heads:
        parents += ["-p", merged]
    message = (_merge_message(path, branch, head_commit, merge_heads, index_commit, stages) if merge_heads
               else "Dirty state of %s, archived by the janitor sweep before the tree was removed" % branch)
    made = _git_ok(path, ["-c", "commit.gpgsign=false", "commit-tree", tree, *parents, "-m", message], ARCHIVE_IDENT)
    if not made or not made.strip():
        return keep("could not write the archive commit")
    shown, why = _push_archive(path, branch, made.strip())
    if shown is None:
        return keep(why)
    decision.update(archive_ref=shown, archive_state=state_words,
                    reason="removable: dirty tree archived to %s, then removed" % shown)
    return True


# ------------------------------------------------------------------ the purge
#
# Age comes from the restore log's OWN time_ms field, never from the tombstone ref's mtime (an
# mtime changes for reasons unrelated to the reap: a repack, a filesystem touch, a clone).


def read_restore_log(path: str):
    if not os.path.isfile(path):
        return []
    entries = []
    with open(path, "r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                entries.append(json.loads(line))
            except Exception:
                continue  # one bad line does not make the rest of the log unreadable
    return entries


def purge_tombstones(restore_log_path: str, confirm: bool, now_ms=None):
    """Return one decision dict per log entry: {"repo", "branch", "action": "purge"|"keep",
    "reason"}. With confirm, a "purge" decision also drops that repository's tombstone ref."""
    now_ms = now_ms if now_ms is not None else int(time.time() * 1000)
    decisions = []
    entries = read_restore_log(restore_log_path)

    def row_key(e):
        # The same repository can be spelled many ways in the log (slashes, case, 8.3 names).
        repo = e.get("repo")
        if not isinstance(repo, str) or not repo:
            return None
        branch = e.get("branch")
        return (os.path.normcase(os.path.realpath(repo)), branch.lower() if isinstance(branch, str) else branch, e.get("commit"))

    unexpired = {row_key(e) for e in entries
                 if isinstance(e.get("time_ms"), (int, float)) and not isinstance(e.get("time_ms"), bool)
                 and now_ms - e["time_ms"] < TOMBSTONE_TTL_MS}
    for entry in entries:
        repo = entry.get("repo")
        branch = entry.get("branch")
        when = entry.get("time_ms")
        commit = entry.get("commit")
        if not isinstance(repo, str) or not repo or not isinstance(branch, str) or not branch \
                or not isinstance(commit, str) or not commit \
                or not isinstance(when, (int, float)) or isinstance(when, bool):
            decisions.append({"repo": repo, "branch": branch, "action": "keep",
                               "reason": "unreadable-entry"})
            continue
        age_ms = now_ms - when
        if age_ms < TOMBSTONE_TTL_MS:
            decisions.append({"repo": repo, "branch": branch, "action": "keep",
                               "reason": "not yet %d days (%d days old)" % (TOMBSTONE_TTL_DAYS, age_ms // 86400000)})
            continue
        decision = {"repo": repo, "branch": branch, "action": "purge",
                     "reason": "past %d days (%d days old)" % (TOMBSTONE_TTL_DAYS, age_ms // 86400000)}
        decisions.append(decision)
        if confirm:
            # The ref is keyed by branch name, so a later reap of the same name overwrites it.
            # Drop it only while it still holds THIS entry's commit; the old-value argument
            # makes git refuse on a mismatch. A mismatch keeps the ref and is not an error.
            ref = TOMBSTONE_REF_PREFIX + branch
            # One commit can have two log rows (a branch reaped twice at one tip). The ref stays
            # while any unexpired row for the same repo, branch and commit still needs it.
            if row_key(entry) in unexpired:
                decision["reason"] += "; ref kept: an unexpired entry names the same commit"
                continue
            held = git_reads._git(repo, "rev-parse", "-q", "--verify", ref)
            if held is None or held.returncode not in (0, 1) or (
                    held.returncode == 1 and held.stderr.strip()):
                # Exit 1 with empty stderr means the ref is gone. Any other failure, exit 1 with a
                # message included (a broken ref), is not an answer: keep the ref.
                decision["error"] = "ref read failed: %s" % (
                    held.stderr.strip() if held is not None else "git gave no answer")
                continue
            if held.returncode == 1 or held.stdout.strip() != commit:
                if held.returncode == 0:
                    decision["reason"] += "; ref kept: it holds a younger restore point"
                continue
            dropped = git_reads._git(repo, "update-ref", "-d", ref, commit)
            if dropped is None or dropped.returncode != 0:
                decision["error"] = "drop failed: %s" % (
                    dropped.stderr.strip() if dropped is not None else "git gave no answer"
                )
    return decisions


# ------------------------------------------------------------------ sweeping one repository


def prune_registrations(root: str, confirm: bool):
    """Stale worktree registrations, named by `git worktree prune -n -v`. Under `confirm`, runs
    `git worktree prune` and nothing else. Returns {"names": [...], "error": str|None}; `names`
    is None when git could not answer, and then nothing is pruned."""
    preview = git_reads._git(root, "worktree", "prune", "-n", "-v")
    if preview is None or preview.returncode != 0:
        return {"names": None, "error": "git worktree prune -n gave no answer"}
    names = [line.strip() for line in (preview.stdout + preview.stderr).splitlines()
             if line.strip()]
    result = {"names": names, "error": None}
    if confirm and names:
        done = git_reads._git(root, "worktree", "prune")
        if done is None or done.returncode != 0:
            result["error"] = "prune failed: %s" % (
                done.stderr.strip() if done is not None else "git gave no answer")
    return result


def is_link(path) -> bool:
    """True for a symlink or a Windows reparse point (a junction, which `os.path.islink`
    never reports). True when the path cannot be read: it is not ours to delete."""
    try:
        st = os.lstat(path)
    except OSError:
        return True
    if os.path.islink(path):
        return True
    return bool(hasattr(st, "st_file_attributes")
                and st.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def husk_verdict(root: str, path: str, entries, names):
    """One folder's verdict, or None when it is not a husk candidate. A husk is a real folder
    directly under `<root>/.claude/worktrees/` that git does not list as a worktree, is not
    empty, and holds only entries named in `huskNames`. Returns {"path", "action":
    "husk"|"keep", "reason"}. A live session or any process inside is "keep": a supervisor
    there would only recreate it. An unreadable folder or check is "keep" too. The folder's
    parent must be the repository's own `.claude/worktrees`, not a link out of it. The check
    sees a process by its cwd only: a process outside the folder that holds a file inside is
    not seen."""
    own_base = os.path.join(os.path.realpath(root), ".claude", "worktrees")
    if os.path.normcase(os.path.realpath(os.path.dirname(path))) != os.path.normcase(own_base):
        return None
    if is_link(path) or not os.path.isdir(path):
        return None
    registered = {os.path.normcase(os.path.realpath(e["path"])) for e in entries}
    if os.path.normcase(os.path.realpath(path)) in registered:
        return None
    try:
        contents = os.listdir(path)
    except OSError:
        return _blind(path, NO_FOLDER)
    if not contents or not set(contents) <= set(names):
        return None
    live = git_reads.worktree_live_session(path)
    inside, _ = processes_in_before_removal(path)
    if live is None:
        return _blind(path, NO_SESSIONS)
    if inside is None:
        return _blind(path, NO_PROCESSES)
    if live:
        return {"path": path, "action": "keep", "reason": "live-session"}
    if inside:
        return {"path": path, "action": "keep", "reason": process_inside_reason(inside)}
    return {"path": path, "action": "husk", "reason": "only " + ", ".join(sorted(contents))}


def find_husks(root: str, entries, names):
    """Every husk verdict under `<root>/.claude/worktrees/` (none when `names` is empty).
    None when the folder cannot be read: the scan is unknown, never zero."""
    base = os.path.join(root, ".claude", "worktrees")
    if not names or not os.path.isdir(base):
        return []
    try:
        listing = sorted(os.listdir(base))
    except OSError:  # unreadable folder: unknown, the run goes on
        return None
    verdicts = (husk_verdict(root, os.path.join(base, n), entries, names) for n in listing)
    return [v for v in verdicts if v]


def find_strays(root: str, entries):
    """Absolute paths of the entries directly under `<root>/.claude/worktrees/` that git does
    not register as a worktree: a leftover folder, a stray file, a backup. LISTED, never
    deleted. A husk (a folder of only `huskNames`) is one of them until it is reaped."""
    base = os.path.join(root, ".claude", "worktrees")
    if not os.path.isdir(base):
        return []
    try:
        names = sorted(os.listdir(base))
    except OSError as exc:  # unreadable folder: no strays listed, the sweep goes on
        print("janitor: worktrees folder unreadable (%s)" % exc)
        return None
    registered = {os.path.normcase(os.path.realpath(e["path"])) for e in entries}
    return [p for p in (os.path.join(base, n) for n in names)
            if os.path.normcase(os.path.realpath(p)) not in registered]


def reap_husk(root: str, decision: dict, names):
    """Delete one proven husk. The proof is run again right before the delete, because the
    folder may have changed since the preview. `shutil.rmtree` never follows a link inside, and
    a folder that is itself a link is refused. Any error keeps the folder and is reported."""
    path = decision["path"]
    entries = parse_worktree_list(root)
    if entries is None:
        decision["error"] = "worktree list unreadable"
        return
    again = husk_verdict(root, path, entries, names)
    if again is None or again["action"] != "husk":
        decision["action"] = "keep"
        decision["reason"] = "changed before delete: " + (again["reason"] if again else "no longer a husk")
        return
    try:
        shutil.rmtree(path)
    except OSError as exc:
        decision["error"] = "delete failed: %s" % exc


# ------------------------------------------------------------------ build folders and their trash
#
# docs/decisions/build-dirs-reaped-at-agent-end.md. The agent-end reap renames a proven build folder to a
# trash name, and a detached child deletes it. The pattern and the scan live here, one home: the reap
# (agent_end_reap.py) and the sweep below both call them.

DEFAULT_BUILD_DIRS = ("native/build", ".build", "DerivedData")
# The one home for package and tool-cache folder names. Only `_ignored_keep` reads it, to tell a throwaway
# ignored entry from one worth keeping (decision when-a-worktree-may-be-removed). The build reap never reads
# it, so it never deletes these folders from a live tree.
# Not in DEFAULT_BUILD_DIRS because the agent-end build reap deletes those names from live trees, and packages
# must survive in a live tree. That split is the machine lane's pick (12:19 CST Nov 30), not an owner word.
# The three tool caches join it by the Sim Manager's pick (13:56 CST Nov 30, undoable, not an owner word).
PACKAGE_DIRS = ("node_modules", "__pycache__", ".venv", ".ruff_cache", ".mypy_cache", ".pytest_cache")
# Named ignored files that are throwaway, matched as a path from the tree root (same pick). A nested
# `.claude/worktrees/` is not listed, so it keeps its tree.
THROWAWAY_PATHS = (".claude/settings.local.json",)
# An env file is throwaway only on an allow list, case-sensitive: exactly `.env`, or `.env.` plus one of `local`,
# `development`, `test`, `production` or `staging`, optionally followed by `.local`. Narrower than the guard's `.env`
# prefix test on purpose: `.env.bak`, `.env.save`, `.envelope.xlsm` and a `.env-archive/` folder are the owner's files
# and keep the tree, since a backup of secrets may be the only copy (machine lane's pick, undoable, not an owner word).
ENV_THROWAWAY_RE = re.compile(r"^\.env(\.(?:local|development|test|production|staging)(\.local)?)?$")
TRASH_RE = re.compile(r"^.+\.reap-trash-[0-9a-f]{12}$")


def trash_name(folder: str) -> str:
    """The sibling path a reap renames FOLDER to."""
    return "%s.reap-trash-%s" % (folder, uuid.uuid4().hex[:12])


def is_trash_name(basename: str) -> bool:
    return bool(TRASH_RE.match(basename))


def build_dir_names(optout):
    """The folder names a reap deletes: the defaults plus `buildDirs`. None (delete nothing) when
    the opt-out file is unreadable or mis-shaped."""
    return None if optout is None else set(DEFAULT_BUILD_DIRS) | set(optout.get("buildDirs", []))


IGNORED_SHOWN = 3  # ignored entries a keep reason names before its total line


# The `stat` module defines this tag on Windows builds only; the literal is the Windows mount-point tag, so POSIX
# can import this file. A POSIX `lstat` result has no `st_reparse_tag`, so the tag test is False there.
MOUNT_POINT_TAG = getattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", 0xA0000003)


def _is_symlink_or_junction(st) -> bool:
    """True when the `os.lstat` result ST is a symlink or a Windows junction (a mount-point reparse point).
    `os.path.islink` and `S_ISLNK` miss a junction on newer Python, and `is_link` also reads other reparse points."""
    return stat.S_ISLNK(st.st_mode) or (getattr(st, "st_reparse_tag", 0) == MOUNT_POINT_TAG)


def _links_outside_tree(tree: str, parts) -> bool:
    """True when the entry at TREE/PARTS is a symlink or a Windows junction whose target resolves outside TREE, a
    dangling target included. A link is a pointer, so its target is not the tree's to keep. `is_link` is not used:
    it reads an unreadable path as a link, and here an unreadable path is judged by name. The target is inside
    when it or one of its parents is the tree's own folder by file identity (`os.path.samefile`), not by
    spelling: on a case-blind file system a target spelled in another letter case is still inside, and
    `realpath` does not fold that case. A parent that does not exist, as in a dangling target, cannot be the
    tree. A target that cannot be resolved is not outside: the name decides."""
    link = os.path.join(tree, *parts)
    try:
        if not _is_symlink_or_junction(os.lstat(link)):
            return False
        probe = os.path.realpath(link)
        while True:
            if os.path.exists(probe) and os.path.samefile(probe, tree):
                return False
            above = os.path.dirname(probe)
            if above == probe:
                return True
            probe = above
    except (OSError, ValueError):
        return False


def _is_throwaway_ignored(entry: str, names, tree=None) -> bool:
    """True when the git-ignored ENTRY (a status path, a folder with a trailing `/`) is build output,
    a package or cache folder, a reap trash folder, or an env file. With TREE given, an entry that is a
    symlink or Windows junction to a target outside TREE is throwaway whatever its name (owner, 17:02 CST Dec 4 2026,
    Q106a).
    A name with `/` matches the path from
    the tree root. A bare name matches any one folder in the path. NAMES is the set `build_dir_names`
    gives, plus the package, cache and named-path sets. An env file is throwaway by `ENV_THROWAWAY_RE`, tested
    here and not in the guard. A path that cannot be read as a plain name is not throwaway."""
    if len(entry) >= 2 and entry[0] == entry[-1] == '"':
        entry = entry[1:-1]
    parts = [part for part in entry.rstrip("/").split("/") if part]
    if not parts:
        return False
    if tree is not None and _links_outside_tree(tree, parts):
        return True
    whole = "/".join(parts)
    for name in names:
        if "/" in name:
            if whole == name or whole.startswith(name.rstrip("/") + "/"):
                return True
        elif name in parts:
            return True
    if any(is_trash_name(part) for part in parts):
        return True
    return bool(ENV_THROWAWAY_RE.match(parts[-1]))


def _ignored_keep(where: str, path: str):
    """The keep decision for a clean tree PATH that holds a git-ignored entry outside the throwaway set,
    else None. One `git status --porcelain --ignored` read. A failed read keeps. An unreadable opt-out
    file leaves only the package and cache names throwaway, so an ignored build folder keeps (the safe side).
    Throwaway also: `PACKAGE_DIRS` (with the tool caches), `THROWAWAY_PATHS` and `ENV_THROWAWAY_RE` env files
    (Sim Manager picks, 13:56 CST Nov 30, undoable, not owner words). A nested `.claude/worktrees/` keeps."""
    lines = git_reads.porcelain(path, ignored=True)
    if lines is None:
        return _blind(path, NO_IGNORED)
    ignored = [line[3:] for line in lines if line.startswith("!! ")]
    if not ignored:
        return None
    build_names = build_dir_names(read_optout(where))
    names = set(PACKAGE_DIRS) | set(THROWAWAY_PATHS) | (build_names or set())
    outside = [entry for entry in ignored if not _is_throwaway_ignored(entry, names, path)]
    if not outside:
        return None
    return {"path": path, "action": "keep", "reason": "ignored-kept: " + cut_list.joined(outside, IGNORED_SHOWN)}


def scan_worktree(wt: str, names, stop_at=None):
    """`(builds, trash)`: the real folders under WT named in NAMES, and the trash names. A name with
    `/` matches one path under WT. A bare name matches at any depth. A link is never listed and
    never walked. A folder the walk could not read, or the time STOP_AT cut off, is not listed:
    unlisted means keep."""
    builds, trash = [], []
    for dirpath, dirnames, _ in os.walk(wt):
        if stop_at is not None and time.monotonic() > stop_at:
            break
        walk = []
        for d in dirnames:
            full = os.path.join(dirpath, d)
            if d == ".git" or is_link(full):
                continue
            if is_trash_name(d):
                trash.append(full)
            elif d in names or os.path.relpath(full, wt).replace(os.sep, "/") in names:
                builds.append(full)
            else:
                walk.append(d)
        dirnames[:] = walk
    return builds, trash


def untrash_name(basename: str):
    """The folder name a reap renamed to BASENAME, or None when BASENAME is no trash name."""
    return basename.rsplit(".reap-trash-", 1)[0] if is_trash_name(basename) else None


def has_nested_git(path: str):
    """True when a nested repo sits anywhere under the folder PATH: a `.git` folder, file or link, or a bare
    repo (a folder holding `HEAD`, `objects` and `refs`). False when none does, None when a folder under it
    could not be read. A nested repo or a linked worktree's pointer file holds work the parent repo's status
    reads as one untracked line. The walk stops at the first hit and follows no link."""
    unreadable = []
    for _, dirnames, filenames in os.walk(path, followlinks=False, onerror=unreadable.append):
        if (".git" in dirnames or ".git" in filenames
                or ("HEAD" in filenames and "objects" in dirnames and "refs" in dirnames)):
            return True
    return None if unreadable else False


def _trash_siblings(parent: str, base: str, original: str):
    """The other trash names beside BASE that a reap made from ORIGINAL, or None when PARENT cannot be listed."""
    try:
        names = os.listdir(parent)
    except OSError:
        return None
    return [n for n in names if n != base and untrash_name(n) == original]


def _own_trash_lines(parent: str, base: str, original: str, lines):
    """The status LINES that belong to the trash folder BASE, or None when git cannot say: the path prefix
    read or the sibling listing failed. A line under the trash name is its own. A tracked file the rename
    moved away from the original name is listed as deleted there, and belongs to the trash folder that now
    holds that file. Sibling trash folders from one original name list their moved files under the same
    original name, so a deletion whose file sits in a sibling and not in BASE is the sibling's. A line it
    cannot place (untracked, quoted, renamed, not a deletion, outside the original name) stays BASE's: it keeps,
    never drops."""
    answer = git_reads._git(parent, "rev-parse", "--show-prefix")
    if answer is None or answer.returncode != 0:
        return None
    prefix = answer.stdout.strip()
    own_dir, original_dir = prefix + base + "/", prefix + original + "/"
    siblings = None
    mine = []
    for line in lines:
        text = line[3:]
        if (line[:2] == "??" or text.startswith(own_dir) or text == own_dir[:-1] or text.startswith('"')
                or " -> " in text or not text.startswith(original_dir) or "D" not in line[:2]):
            mine.append(line)
            continue
        rel = text[len(original_dir):]
        if os.path.lexists(os.path.join(parent, base, rel)):
            mine.append(line)
            continue
        if siblings is None:
            siblings = _trash_siblings(parent, base, original)
            if siblings is None:
                return None
        if not any(os.path.lexists(os.path.join(parent, n, rel)) for n in siblings):
            mine.append(line)
    return mine


def trash_dirty(path: str):
    """True when the trash folder PATH holds work, False when it holds none, None when git cannot say.
    The reap renames a build folder whole and deletes it whatever it holds (decision
    build-dirs-reaped-at-agent-end), so an untracked path under the trash name is build output, not work.
    What is work is a path git tracks: a staged or changed file, or a tracked file the rename moved away
    from the build name (listed as deleted there), judged on this folder's own lines only. A nested repo
    anywhere inside is work too: the parent repo cannot see it. The read is limited to the trash
    name and the name it had before the rename."""
    parent, base = os.path.split(os.path.normpath(path))
    original = untrash_name(base)
    if original is None:
        return None
    lines = read_dirty(parent, (base, original))
    if lines is not None:
        lines = _own_trash_lines(parent, base, original, lines)
    if lines is not None and any(line[:2] != "??" for line in lines):
        return True
    nested = has_nested_git(path)
    if nested:
        return True
    return None if lines is None or nested is None else False


def trash_verdict(path: str):
    """`(delete, reason)` for one trash folder. Keep on uncommitted work, a live session, a process
    inside, or any read that cannot tell. Because the dirty and process checks run here, a session
    record whose folder is gone reads as not in the folder (`absent_is_out`)."""
    if is_link(path) or not os.path.isdir(path):
        return False, "not a real folder"
    dirty = trash_dirty(path)
    inside, _ = processes_in_before_removal(path)
    live = git_reads.worktree_live_session(path, absent_is_out=True)
    if dirty is None:
        return False, "unreadable-subject: " + NO_UNCOMMITTED
    if live is None:
        return False, "unreadable-subject: " + NO_SESSIONS
    if inside is None:
        return False, "unreadable-subject: " + NO_PROCESSES
    if dirty:
        return False, "dirty"
    if live:
        return False, "live-session"
    if inside:
        return False, process_inside_reason(inside)
    return True, "leftover trash"


def find_trash(root: str, entries):
    """Every trash folder in a registered, non-primary worktree directly under
    `<root>/.claude/worktrees/`, as {"path", "action": "trash"|"keep", "reason"}."""
    base = os.path.normcase(os.path.join(os.path.realpath(root), ".claude", "worktrees"))
    found = []
    for entry in entries:
        path = entry["path"]
        if (entry.get("bare") or os.path.normcase(os.path.dirname(os.path.realpath(path))) != base
                or _is_primary_checkout(path) is not False or is_link(path)):
            continue
        for folder in scan_worktree(path, set())[1]:
            delete, reason = trash_verdict(folder)
            found.append({"path": folder, "action": "trash" if delete else "keep", "reason": reason})
    return found


def reap_trash(decision: dict):
    """Delete one trash folder, proven again right before. `rmtree` never follows a link inside."""
    delete, reason = trash_verdict(decision["path"])
    if not delete:
        decision["action"], decision["reason"] = "keep", "changed before delete: " + reason
        return
    try:
        shutil.rmtree(decision["path"])
    except OSError as exc:
        decision["error"] = "delete failed: %s" % exc


def _is_toplevel(path: str) -> bool:
    """True when the VCS says PATH is its own repository's top level."""
    answer = git_reads._git(path, "rev-parse", "--show-toplevel")
    return (answer is not None and answer.returncode == 0 and os.path.normcase(
        os.path.realpath(answer.stdout.strip())) == os.path.normcase(os.path.realpath(path)))


MODES = ("full", "tier1", "branches")


# Only the SessionEnd run has a deadline. session_end_sweep.py kills its sweep after the time its
# hook has left (the ceiling and margin rows of hooks/limits.json) and passes that number as
# `--deadline-seconds N`. The pass judges trees until N minus a tail after it started, with no cap
# of its own: it uses the time left. The tail is the row `session-end-min-useful-sweep`, the least
# time a sweep needs to finish its pass, which the branch, leftover-folder and listener work that
# follows the last judged tree needs too, so the kill never lands part way (a sweep cut part way is
# worse than none). A row that cannot be read leaves no time to judge (decision hang-stop: this
# module types no time of its own). The scheduled job and a person's run have no deadline. A tree the
# pass did not reach is kept ("not judged: deadline") and the next run judges it.
DEADLINE_TAIL_ROW = limits.MIN_USEFUL_SWEEP_ROW  # the id has one home, hooks/limits.py
_now = time.monotonic  # `main` reads it at a pass's start; the cases replace it with their own clock
_DEADLINE = None  # a `_now()` time while `main` runs; None means no deadline
_ARCHIVE_BRANCHES = False  # True while a `main` run without `--no-archive-branches` runs; the SessionEnd run never sets it
_LAST_RUN = None  # a function while a preview prints its report: a root to its last --confirm run line


def _judge_seconds(n: float) -> float:
    """Seconds after a pass starts that it may judge trees, given N seconds left: N less the tail row.
    A NaN or a tail that cannot be read is no time left, never no deadline."""
    try:
        tail = float(limits.limit(DEADLINE_TAIL_ROW))
    except Exception:
        return 0
    return 0 if n != n else n - tail


def _past_deadline() -> bool:
    return _DEADLINE is not None and _now() >= _DEADLINE


def _same_folder(a: str, b: str) -> bool:
    return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


def _oldest_idle_first(entries):
    """ENTRIES with the longest-idle tree first: the likeliest removals come before the deadline.
    A tree whose idle time cannot be read goes last; it is kept either way. Each entry keeps its
    read as "idle", and `decide_worktree` uses it: one idle read per tree per pass. The clock is
    read once, so every idle counts from the same instant; equal idles sort by path. The order
    then depends on the trees alone, not on when each was read. The clock is read before the
    loop, so a tree's stored idle can be slightly lower than a read at its own turn; every
    removal needs idle at or above a threshold, so this can only keep a tree a pass longer,
    never remove one sooner."""
    idle = {}
    now = time.time()
    for e in entries:  # a read past the deadline never starts; that tree is "not judged"
        idle[e["path"]] = (None if e.get("bare") or _past_deadline()
                           else worktree_idle_seconds(e["path"], now))
    return sorted((dict(e, idle=idle[e["path"]]) for e in entries),
                  key=lambda e: (idle[e["path"]] is None, -(idle[e["path"]] or 0), e["path"]))


FETCH_THROTTLE_SECONDS = 600  # one fetch and one ls-remote per repository per 10 minutes


def _fetch_record_path(key: str) -> str:
    return os.path.join(git_reads.config_dir(), "state", "sweep-fetch",
                        hashlib.sha256(key.encode("utf-8")).hexdigest()[:32])


def _fetch_throttled(root: str) -> bool:
    """True when the SessionEnd run (the only one with a deadline) fetched this clone less than
    FETCH_THROTTLE_SECONDS ago. The record is one file per clone, keyed by its common git dir,
    holding wall-clock Unix seconds. A missing, corrupt, non-finite or future record reads as
    "fetch now". The scheduled job and a person's run are never throttled. Decided once per
    clone per run, so `_live_remote_heads` agrees with `_fetch_prune`."""
    if _DEADLINE is None or _LIVE_HEADS is None:
        return False
    key = _common_dir_key(root)
    if key is None:
        return False
    if (key, "throttled") not in _LIVE_HEADS:
        try:
            with open(_fetch_record_path(key), encoding="utf-8") as handle:
                age = time.time() - float(handle.read().strip())
            _LIVE_HEADS[(key, "throttled")] = math.isfinite(age) and 0 <= age < FETCH_THROTTLE_SECONDS
        except (OSError, ValueError):
            _LIVE_HEADS[(key, "throttled")] = False
    return _LIVE_HEADS[(key, "throttled")]


def _record_fetch(root: str) -> None:
    """Keep the time of a fetch that succeeded; a failed fetch is retried next run. An
    unwritable state folder only loses the throttle."""
    key = _common_dir_key(root)
    if key is None:
        return
    try:
        path = _fetch_record_path(key)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(repr(time.time()))
    except OSError:
        pass


def _fetch_prune(root: str, why=None) -> bool:
    """`git fetch --prune --no-tags` in ROOT, so the pushed and merged reads see the remote as it
    is now: its current default branch, and no tracking ref for a head deleted there. It moves
    only remote-tracking refs, so a preview runs it too. True when it succeeded. A failed fetch
    does not stop the run: the reads that follow keep each tree they cannot settle. It stops on a
    hang. In the SessionEnd run each fetch's limit is 10 s, or the time left to the run's deadline when that is less.
    A lost ref lock is retried, and a dead one cleared (git_reads.retry_lock_loss); no fetch starts with no time left.
    A failed fetch appends one line to the list WHY, git's own error when git gave one."""
    if _fetch_throttled(root):
        return True  # fetched within the window: the remote-tracking refs are fresh enough
    why = [] if why is None else why

    def time_left():
        return 10 if _DEADLINE is None else min(10, _DEADLINE - _now())

    failed = (1, "no time was left before the deadline")

    def once():
        nonlocal failed
        left = time_left()
        if left <= 0:
            return failed  # the retry's pause can use up the deadline: keep what git said before it
        done = git_reads._git(  # prompts off: an unattended run never waits on a login window
            root, "fetch", "--prune", "--no-tags",
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"}, **_session_end_bound(left))
        if done is None:
            return 1, "git gave no answer"
        if done.returncode:
            failed = done.returncode, done.stderr
        return done.returncode, done.stderr

    code, said = git_reads.retry_lock_loss(("fetch",), once, root, time_left)
    if code == 0:
        _record_fetch(root)
    else:
        why.append(" ".join(said.split()) or "exit %d" % code)
    return code == 0


def sweep_repo(root: str, confirm: bool, restore_log_path: str, mode: str = "full",
               attended: bool = False, own_lock_rule: bool = True):
    """One repository (`_sweep_repo`), with one cwd table shared by every tree it judges."""
    with shared_process_table():
        return _sweep_repo(root, confirm, restore_log_path, mode, attended, own_lock_rule)


def _sweep_repo(root, confirm, restore_log_path, mode, attended, own_lock_rule):
    """One repository. `mode` "full" is the whole sweep. "tier1" acts for real, with no
    --confirm, and only on stale registrations and husks: no worktree, branch or process work.
    "branches" reaps branches only (preview without --confirm), removes no worktree, and holds
    every branch any worktree has checked out. "fast" judges worktrees only, with no fetch and no
    branch work: a tree goes only when its HEAD is already in the default branch, or it is an unlocked,
    clean agent tree idle 4 hours whose HEAD one live remote read proves pushed. The default branch must be a
    remote-tracking ref. `own_lock_rule` False keeps a tree
    that the caller's own agent lock holds (decide_worktree), for a caller still reading its tree.
    `_ARCHIVE_BRANCHES` archives and cuts the free only-copy branches, in a "full" run with no deadline."""
    if mode == "tier1":
        confirm = True
    result = {"root": root, "refused": None, "branches": [], "worktrees": [], "listeners": [],
              "pruned": None, "husks": [], "strays": [], "trash": []}

    optout = read_optout(root)  # once: protected prefixes and huskNames both come from it
    sweep_enabled, protected_prefixes, optout_ok = _optout_fields(optout)
    if not optout_ok:
        result["refused"] = "unreadable-optout"
        return result
    if not sweep_enabled:
        result["refused"] = "opted-out"
        return result

    if mode not in ("tier1", "fast") and not _past_deadline():
        why = []
        if not _fetch_prune(root, why):
            result["fetch_failed"] = "; ".join(why)
    base = git_reads.resolve_default_base(root)
    if base is None and mode != "tier1":
        result["refused"] = "no-default-base"
        return result
    if mode == "fast" and not base.startswith("origin/"):
        # A local default branch may hold work no remote has: "in main" is no proof of a copy.
        result["refused"] = "no-remote-default-base"
        return result
    # One read for every "is it in main?" below. None (tier1, or a read that failed) leaves each
    # decision to ask git for itself, except in "fast", which keeps what it cannot prove.
    batch = None if mode == "tier1" else merged_batch(root, base)

    # Before the worktree list is read, so a pruned registration is not judged as a worktree.
    # "branches" and "fast" prune nothing: a stale registration then keeps its branch held.
    if mode not in ("branches", "fast"):
        result["pruned"] = prune_registrations(root, confirm)

    # The agent rule (when-a-worktree-may-be-removed) is the remover of finished agent trees in
    # every repo: the sweep never runs code a repository supplies, so no repo script replaces it.
    agent_rule = mode == "full" and not attended

    entries = parse_worktree_list(root)
    if entries is None:
        result["refused"] = "unreadable-worktree-list"
        return result

    if mode == "branches" and not entries:
        # No worktree list means no branch is held; refuse rather than reap on that.
        result["refused"] = "unreadable-worktree-list"
        return result

    if result["pruned"] and result["pruned"]["names"] and not result["pruned"]["error"]:
        # Confirm prunes these before anything else is judged; a preview must predict that run.
        # A failed real prune leaves them registered, so they stay.
        entries = [e for e in entries if not e["prunable"]]

    branches = [] if mode in ("tier1", "fast") else list_local_branches(root)
    if branches is None:
        result["refused"] = "unreadable-branch-list"
        return result

    # Worktrees go first: a branch stays held while ANY entry that is not removed holds it. An
    # entry is removed in THIS run (confirm), or would be (preview: action reap). A removal
    # that failed (decision["error"]) keeps its entry. A primary checkout is never removed.
    removed = set()
    holder_sessions = {}  # path -> session read taken just before confirm removed that tree

    # A dirty tree and unpushed commits are archived only by a full run with no deadline: a push has
    # no place in the SessionEnd budget.
    archive_dirty = mode == "full" and _DEADLINE is None

    def judge(entry):
        """The decision for one entry, or None when none is ever recorded against it."""
        if entry.get("bare"):
            return None
        # Past the deadline no git read starts in a tree's folder, the primary-checkout read
        # included. ROOT is the primary checkout in a SessionEnd run: it gets no decision.
        if _past_deadline() and _same_folder(entry["path"], root):
            return None
        if _past_deadline():
            return {"path": entry["path"], "action": "keep", "reason": "not judged: deadline"}
        is_primary = _is_primary_checkout(entry["path"])
        if is_primary is True:
            return None  # the clone's one primary checkout: no decision is ever recorded
        if is_primary is None:
            # Could not tell whether this IS the primary checkout. Rule 7's direction: an
            # unreadable subject means keep, never a guess that it is safe to evaluate.
            return _blind(entry["path"], NO_PRIMARY)
        if archive_dirty:
            entry = dict(entry, archive_dirty=True, archive_unpushed=True)
        return decide_worktree(root, entry, attended, agent_rule, batch, mode == "fast", own_lock_rule)

    to_judge = entries
    if mode == "fast" and not _past_deadline():
        # One read finds every tree whose HEAD is not in the default branch, and each is kept here, except an
        # unlocked, clean, idle agent tree that is pushed. `decide_worktree` would run `git cherry` on it, which reads every
        # commit the default branch gained since.
        # A read that failed proves no tree is in it, so every linked tree is kept.
        unmerged = _unmerged_heads(root, entries, base)
        early = [e for e in entries if (unmerged is None or e.get("head") in unmerged) and _is_linked_worktree(e["path"])]
        why = "unreadable-subject: " + NO_MERGED if unmerged is None else UNMERGED_REASON
        # A merge's sweep runs from a linked worktree; the agent trees lie under the primary checkout.
        home = (git_reads.primary_checkout(root) if early else None) or root
        agents = [] if unmerged is None else [
            e for e in early if e.get("head") and e.get("locked_reason") is None and _is_agent_worktree(home, e["path"])]
        # Only a tree that could go is worth a remote read. ROOT is the caller's own tree. Idle first: a
        # young tree costs no status read.
        agents = [e for e in agents if not _past_deadline() and not _same_folder(e["path"], root)
                  and (worktree_idle_seconds(e["path"]) or 0) >= AGENT_IDLE_SECONDS
                  and git_reads.porcelain(e["path"]) == []]
        # The push state, read once for the repository and only when a tree could use it. Held here, not in
        # the run's cache: merge's in-process sweep has none, and a failed read must not be asked per tree.
        live = _live_remote_heads(root) if agents else None
        unpushed = None if live is None else _unpushed_among(root, [e["head"] for e in agents], live)
        unknown = {e["path"] for e in agents} if unpushed is None else set()
        proven = {} if unpushed is None else {e["path"]: e["head"] for e in agents if e["head"] not in unpushed}
        early = [e for e in early if e["path"] not in proven]
        result["worktrees"] += [{"path": e["path"], "action": "keep",
                                 "reason": "unreadable-subject: push state unknown" if e["path"] in unknown else why}
                                for e in early]
        kept_early = {e["path"] for e in early}
        to_judge = [dict(e, pushed_head=proven[e["path"]]) if e["path"] in proven else e
                    for e in entries if e["path"] not in kept_early]
    if confirm:  # `decide_worktree` uses it only on a dirty tree a full sweep may archive
        to_judge = [dict(e, restore_cut_short=True) for e in to_judge]
    judged = _oldest_idle_first(to_judge) if mode in ("full", "fast") else []
    if judged and mode == "full" and not _past_deadline():
        prime_pushed(root, judged)
    for entry, decision in zip(judged, _pmap(judge, judged, confirm)):
        if decision is None:
            continue
        if decision["action"] == "keep" and _is_blind(decision["reason"]) and _fetch_throttled(root):
            decision["reason"] += ": fetch throttled"  # no fetch and no ls-remote ran this window
        result["worktrees"].append(decision)
        if entry.get("pushed_head"):
            decision["pushed_head"] = entry["pushed_head"]  # `remove_worktree` reads HEAD against it
        if confirm and decision.get("unpushed_head") and not _past_deadline():
            # The second judgment keeps the archive flags: without them a dirty tree reads as plain dirty.
            _archive_unpushed(entry["path"], decision, lambda: decide_worktree(
                root, dict(entry, archive_dirty=True, archive_unpushed=True), attended, agent_rule, batch,
                own_lock_rule=own_lock_rule))
        if confirm and decision["action"] == "reap":
            if _past_deadline():
                decision.update(action="keep", reason="not removed: deadline")
            elif decision.get("dirty_plan") and not archive_dirty_tree(root, entry["path"], decision):
                pass  # the archive failed or the tree changed: DECISION is a keep, nothing was removed
            else:
                if entry.get("branch"):
                    # The removal deletes the folder, and a session read needs it. Read the
                    # holder's session now, last before the delete, so the branch cut can use it.
                    holder_sessions[entry["path"]] = git_reads.worktree_live_session(entry["path"])
                remove_worktree(root, entry["path"], decision)
        _name_archive(decision)  # a keep from any step above: an archive, the deadline or the removal
        gone = decision["action"] == "reap"
        gone = gone and not decision.get("error")
        if gone:
            removed.add(entry["path"])
        # An archived tree's branch holds commits the default branch lacks, so the branch pass would keep it.
        branch = entry.get("branch")
        if (confirm and gone and decision.get("unpushed_head") and branch in branches
                and branch not in ("main", "master") and not branch.startswith(tuple(protected_prefixes))
                and holder_sessions.get(entry["path"]) is False):
            cut = {"name": branch, "action": "reap", "reason": "archived to " + decision["archive_ref"]}
            cut_at(root, branch, decision["unpushed_head"], cut, restore_log_path, "unpushed")
            result["branches"].append(cut)
            branches.remove(branch)

    checked_out_branches = {e["branch"] for e in entries
                            if e.get("branch") and e["path"] not in removed}

    # The trees this run removed (or would remove) release their branch. Each tree's session was
    # read before this point, and a session can start in a tree after that read, so a branch cut
    # reads every such holder's session again (see `judge_branch`).
    released_holders = {}
    for e in entries:
        if e.get("branch") and e["path"] in removed:
            released_holders.setdefault(e["branch"], []).append(e["path"])

    archiving = _ARCHIVE_BRANCHES and archive_dirty
    listed = []  # one `ls-remote` for the repository, read for the first branch that needs it

    def origin_heads():
        if not listed:
            listed.append(_origin_heads(root))
        return listed[0]

    stopped = []  # one read of the stopped operations, for the first branch that could go

    def held_keep(b, decision):
        """DECISION, or a keep when a stopped operation holds B, or could: `git branch -D` would refuse it,
        after an only-copy one was already pushed."""
        only_copy = decision["reason"] == "only-copy"
        if not (decision["action"] == "reap" or (archiving and only_copy)):
            return decision
        if not stopped:
            stopped.append(_held_by_stopped_work(root))
        held = stopped[0]
        if held is None:
            why = ("only-copy: " if only_copy else "unreadable-subject: ") + NO_STOPPED
        elif b in held:
            why = "%s: %s holds it" % ("only-copy" if only_copy else "checked-out", held[b])
        else:
            return decision
        return {"name": b, "action": "keep", "reason": why}

    def judge_branch(b):
        # The clock is read before the decision starts and again after it: a reap follows at
        # once, so a decision that ended past the deadline is not reaped.
        late = {"name": b, "action": "keep", "reason": "not judged: deadline"}
        if _past_deadline():
            return late
        decision = held_keep(b, decide_branch(root, base, b, protected_prefixes, checked_out_branches, batch))
        if archiving and decision["reason"] == "only-copy":
            decision = _free_branch_verdict(root, base, b, origin_heads)
        if decision["action"] == "reap":
            # Cut only when every holder reads dead. True (live) and None (unknown) both keep.
            # A tree this run removed carries the read taken just before its delete. A tree
            # still on disk (preview) is read now. A tree gone before this run is not read.
            for holder in released_holders.get(b, ()):
                if holder in holder_sessions:
                    live = holder_sessions[holder]
                elif os.path.exists(holder):
                    live = git_reads.worktree_live_session(holder)
                else:
                    continue
                if live is not False:
                    return {"name": b, "action": "keep", "reason": "checked-out: session read again"}
        return late if decision["action"] == "reap" and _past_deadline() else decision

    for branch, decision in zip(branches, _pmap(
            judge_branch,
            branches, confirm)):
        if "idle_seconds" in decision:  # acted on below, with the others: the longest idle goes first
            result["branches"].append(decision)
            continue
        result["branches"].append(decision)
        if confirm and decision["action"] == "reap":
            reap_branch(root, branch, decision, restore_log_path)

    if archiving:
        result["archive_left"] = _archive_free_branches(
            root, [d for d in result["branches"] if "idle_seconds" in d], confirm, origin_heads, restore_log_path)

    if mode in ("branches", "fast"):
        result["strays_unscanned"] = True  # an empty husk or stray list is not a count of zero
        result["unscanned_mode"] = mode
        return result

    # Past the deadline the folder scans and their reaps wait for the next run. An unscanned
    # folder is unknown (None), never zero.
    husk_names = optout.get("huskNames", [])
    result["husks"] = None if _past_deadline() else find_husks(root, entries, husk_names)
    if confirm:
        for decision in result["husks"] or []:
            if decision["action"] == "husk":
                if _past_deadline():
                    decision.update(action="keep", reason="not reaped: deadline")
                else:
                    reap_husk(root, decision, husk_names)

    result["trash"] = None if _past_deadline() else find_trash(root, entries)
    if confirm:
        for decision in result["trash"] or []:
            if decision["action"] == "trash":
                if _past_deadline():
                    decision.update(action="keep", reason="not reaped: deadline")
                else:
                    reap_trash(decision)

    result["strays"] = find_strays(root, entries)  # after the husk reap: a deleted husk is gone

    if mode == "tier1":
        return result

    checkout_paths = [root] + [e["path"] for e in entries if not e.get("bare")]
    if _past_deadline():
        result["listeners"] = None  # not read; the report says UNREADABLE, the next run reads
        return result
    listener_entries = find_swept_listeners(checkout_paths)
    if listener_entries is None:
        result["listeners"] = None  # the machine-wide listener enumeration itself failed
    else:
        for entry in listener_entries:
            decision = decide_listener(entry)
            result["listeners"].append(decision)
            if confirm and decision["action"] == "reap":
                if _past_deadline():
                    decision.update(action="keep", reason="not reaped: deadline")
                else:
                    reap_listener(decision)

    return result


# ------------------------------------------------------------------ reporting


def print_sweep_report(results, confirm: bool, out=sys.stdout):
    mode = "CONFIRM: reaping for real" if confirm else "PREVIEW: no branch or worktree is deleted"
    print("janitor sweep -- %s" % mode, file=out)

    branch_counts = Counter()
    worktree_counts = Counter()
    listener_counts = Counter()
    husk_counts = Counter()
    refused_repos = []
    unreadable_listener_repos = []

    for result in results:
        print("", file=out)
        print("== %s ==" % result["root"], file=out)
        if _LAST_RUN:
            print("  %s" % _LAST_RUN(result["root"]), file=out)
        if result.get("fetch_failed"):
            print("  fetch     git fetch failed: %s" % result["fetch_failed"], file=out)
        if result["refused"]:
            refused_repos.append((result["root"], result["refused"]))
            print("  REFUSED: %s -- reaps nothing in this repository" % result["refused"],
                  file=out)
            continue
        pruned = result.get("pruned")
        has_prune = pruned and (pruned["names"] is None or pruned["names"])
        if not result["branches"] and not result["worktrees"] and not result["listeners"] \
                and not has_prune and result.get("husks", []) == [] and result.get("strays", []) == []:  # None is unknown
            print("  nothing to examine", file=out)
        if pruned and pruned["names"] is None:
            print("  prune     UNREADABLE -- %s; nothing pruned" % pruned["error"], file=out)
        elif pruned:
            for name in pruned["names"]:
                line = "  prune     %-5s %s" % ("PRUNE" if confirm else "WOULD", name)
                if pruned["error"]:
                    line += "  [ERROR: %s]" % pruned["error"]
                print(line, file=out)
        if result.get("husks") is None:
            print("  husk      UNKNOWN -- the husk scan could not read the worktrees folder, or "
                  "the deadline came first", file=out)
        if result.get("trash", []) is None:
            print("  trash     UNKNOWN -- not scanned: deadline", file=out)
        for h in result.get("husks") or []:
            husk_counts[h["action"]] += 1
            tag = "KEEP" if h.get("error") else {"husk": "REAP" if confirm else "WOULD"}.get(
                h["action"], "KEEP")
            line = "  husk      %-5s %-60s %s" % (tag, h["path"], h["reason"])
            if h.get("error"):
                line += "  [ERROR: %s]" % h["error"]
            print(line, file=out)
        for t in result.get("trash") or []:
            tag = "KEEP" if t["action"] == "keep" or t.get("error") else ("REAP" if confirm else "WOULD")
            print("  trash     %-5s %-60s %s%s" % (tag, t["path"], t["reason"],
                                                   "  [ERROR: %s]" % t["error"] if t.get("error") else ""),
                  file=out)
        if result.get("strays") is None:
            print("  stray     UNKNOWN -- the stray scan could not read the worktrees folder",
                  file=out)
        for stray in result.get("strays") or []:
            print("  stray     KEEP  %-60s not a registered worktree; never deleted"
                  % os.path.basename(stray), file=out)
        for b in result["branches"]:
            branch_counts[(b["action"], b["reason"].split(":", 1)[0])] += 1
            tag = "REAP" if b["action"] == "reap" else "KEEP"
            line = "  branch    %-4s %-40s %s" % (tag, b["name"], b["reason"])
            if b.get("error"):
                line += "  [ERROR: %s]" % b["error"]
            print(_masked(line), file=out)
        capped, refused = result.get("archive_left", (0, 0))
        if capped or refused:
            print("  archive   %d left by the cap of %d a run; %d kept by the secret checks, scanned again next run"
                  % (capped, ARCHIVE_BRANCH_CAP, refused), file=out)
        for w in result["worktrees"]:
            worktree_counts[(w["action"], w["reason"].split(":", 1)[0].split(";", 1)[0])] += 1
            tag = "REAP" if w["action"] == "reap" else "KEEP"
            line = "  worktree  %-4s %-60s %s" % (tag, w["path"], w["reason"])
            if w.get("error"):
                line += "  [ERROR: %s]" % w["error"]
            print(_masked(line), file=out)
        if result["listeners"] is None:
            unreadable_listener_repos.append(result["root"])
            print("  listener  UNREADABLE -- the machine-wide listener enumeration failed; "
                  "no listener in this repository was examined", file=out)
        else:
            for entry in result["listeners"]:
                listener_counts[(entry["action"], entry["reason"].split(":", 1)[0])] += 1
                tag = "REAP" if entry["action"] == "reap" else "KEEP"
                line = "  listener  %-4s pid=%-8s port=%-6s %-50s %s" % (
                    tag, entry["pid"], entry["port"], entry.get("cwd") or "?", entry["reason"],
                )
                if entry.get("command"):
                    line += "  [%s]" % entry["command"]
                if entry.get("error"):
                    line += "  [ERROR: %s]" % entry["error"]
                print(line, file=out)

    print("", file=out)
    print("== summary ==", file=out)
    if refused_repos:
        for repo, reason in refused_repos:
            print("  repository refused: %s (%s)" % (repo, reason), file=out)
    else:
        print("  repositories refused: 0", file=out)
    total_branches = sum(branch_counts.values())
    print("  local branches examined: %d" % total_branches, file=out)
    for (action, reason), n in sorted(branch_counts.items()):
        print("    %-5s %-20s %d" % (action, reason, n), file=out)
    total_worktrees = sum(worktree_counts.values())
    print("  worktrees examined: %d" % total_worktrees, file=out)
    for (action, reason), n in sorted(worktree_counts.items()):
        print("    %-5s %-20s %d" % (action, reason, n), file=out)
    total_listeners = sum(listener_counts.values())
    print("  TCP listeners examined: %d" % total_listeners, file=out)
    for (action, reason), n in sorted(listener_counts.items()):
        print("    %-5s %-20s %d" % (action, reason, n), file=out)
    unscanned = next(("unknown (not scanned in %s mode)" % r.get("unscanned_mode")
                      for r in results if r.get("strays_unscanned")), None)
    partial = " (a refused repository was not scanned)" if any(r.get("refused") for r in results) else ""
    if any(r.get("husks") is None and not r.get("refused") for r in results):
        print("  leftover folders: unknown (folder unreadable, or the deadline came first)",
              file=out)
    elif unscanned:
        print("  leftover folders: %s" % unscanned, file=out)
    elif any(r.get("refused") for r in results) and not sum(husk_counts.values()):
        print("  leftover folders: unknown (a refused repository was not scanned)", file=out)
    else:
        print("  leftover folders: %d, kept: %d%s"
              % (husk_counts["husk"], husk_counts["keep"], partial), file=out)
    if any(r.get("strays") is None and not r.get("refused") for r in results):
        print("  strays under .claude/worktrees (kept): unknown (folder unreadable)", file=out)
    elif unscanned:
        print("  strays under .claude/worktrees (kept): %s" % unscanned, file=out)
    elif any(r.get("refused") for r in results) and not any(r.get("strays") for r in results):
        print("  strays under .claude/worktrees (kept): unknown (a refused repository was not scanned)", file=out)
    else:
        print("  strays under .claude/worktrees (kept): %d%s"
              % (sum(len(r.get("strays") or []) for r in results), partial), file=out)
    print("  stale worktree registrations: %d" % sum(
        len(r["pruned"]["names"] or []) for r in results if r.get("pruned")), file=out)
    if unreadable_listener_repos:
        print("  repositories with an unreadable listener enumeration: %d"
              % len(unreadable_listener_repos), file=out)


def reaped_listener_decisions(results):
    """Every listener decision, across RESULTS, that was signalled for real (action "reap",
    and its repository's listener enumeration was readable in the first place). Used by `main`
    to run the grace-period check exactly once, after every repository's signal has already
    been sent -- not once per repository, which would multiply the wait."""
    found = []
    for result in results:
        if result["refused"] or result["listeners"] is None:
            continue
        for entry in result["listeners"]:
            if entry["action"] == "reap":
                found.append(entry)
    return found


def print_grace_period_report(reaped, out=sys.stdout):
    """Wait `LISTENER_GRACE_PERIOD_SECONDS`, once, then report which signalled pids are still
    alive. This sweep never escalates past the one signal it already sent -- it only reports."""
    if not reaped:
        return
    print("", file=out)
    print("waiting %.0fs, then checking every signalled process ..."
          % LISTENER_GRACE_PERIOD_SECONDS, file=out)
    time.sleep(LISTENER_GRACE_PERIOD_SECONDS)
    still_alive = [d for d in reaped if pid_alive(d["pid"])]
    if still_alive:
        print("  STILL ALIVE after the grace period (never escalated further):", file=out)
        for d in still_alive:
            print("    pid=%s port=%s %s" % (d["pid"], d.get("port", "-"),
                                            d.get("cwd") or d.get("missing") or "?"), file=out)
    else:
        print("  every signalled process is gone.", file=out)


def print_purge_report(decisions, confirm: bool, out=sys.stdout):
    mode = "CONFIRM: dropping tombstones for real" if confirm else "PREVIEW: nothing is dropped"
    print("janitor purge -- %s" % mode, file=out)
    counts = Counter()
    for d in decisions:
        counts[d["action"]] += 1
        tag = "PURGE" if d["action"] == "purge" else "KEEP "
        line = "  %s %-30s %-40s %s" % (tag, d.get("repo"), d.get("branch"), d["reason"])
        if d.get("error"):
            line += "  [ERROR: %s]" % d["error"]
        print(line, file=out)
    print("", file=out)
    print("tombstones examined: %d, purge: %d, keep: %d"
          % (len(decisions), counts.get("purge", 0), counts.get("keep", 0)), file=out)


# ------------------------------------------------------------------ CLI


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="The machine-wide janitor sweep. Preview by default; --confirm to reap."
    )
    parser.add_argument("roots", nargs="*", help="repository roots to sweep")
    parser.add_argument("--discover", metavar="DIR",
                         help="sweep DIR's own checkouts, used only when no ROOT is given")
    parser.add_argument("--confirm", action="store_true",
                         help="actually delete branches, worktrees and leftover folders (husks), or drop tombstones")
    parser.add_argument("--attended", action="store_true",
                         help="a person's run: skip the merged and idle-1-hour keeps. Without "
                              "it, --confirm removes a worktree only when it is both")
    parser.add_argument("--deadline-seconds", type=float, metavar="N",
                         help="the SessionEnd run only: N is the time left before the caller kills "
                              "this sweep. The budget counts from the start of the pass: it "
                              "judges no tree later than N minus the row %s of hooks/limits.json "
                              "from then. Only a run with this flag has a budget "
                              "(session_end_sweep.py passes it). Without it there is none: the "
                              "scheduled job and a person's run, with or without --confirm, judge "
                              "every tree" % DEADLINE_TAIL_ROW)
    parser.add_argument("--archive-branches", action=argparse.BooleanOptionalAction, default=True,
                         help="on by default: push each local branch with no worktree that is the only copy of its commits, "
                              "idle 24 hours, to archive/<branch> on origin, then delete it. A full run with no "
                              "deadline only; a preview names them and pushes nothing")
    parser.add_argument("--purge", action="store_true",
                         help="purge tombstones past a year instead of sweeping")
    parser.add_argument("--restore-log", metavar="PATH",
                         help="override the restore log path (default: under the config dir)")
    parser.add_argument("--root", metavar="PATH",
                         help="sweep the one repository PATH belongs to (PATH may be a linked "
                              "worktree or a folder inside it); adds to any ROOT given")
    parser.add_argument("--session-end", action="store_true", dest="session_end",
                         help="the SessionEnd run only: judges branches and worktrees in its "
                              "own repository only, stops proven dead-rooted servers rooted "
                              "in that repository only (the scheduled job stops them in every "
                              "repository), and skips the loose-process report")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--tier1", action="store_true",
                       help="only stale registrations and husks. The one mode that acts "
                            "without --confirm: it removes only proven junk, and a hook "
                            "runs it. No worktree, branch or process work")
    modes.add_argument("--branches", action="store_true",
                       help="only branches: reap those with no unique work, removing no "
                            "worktree; a preview without --confirm")
    modes.add_argument("--fast", action="store_true",
                       help="only worktrees whose branch is already in the default branch, and idle, "
                            "pushed agent trees (one remote read); no fetch and no branch work; "
                            "a preview without --confirm")
    parser.add_argument("--settings-path", metavar="PATH",
                         help="testing only: overrides the settings.json read for janitor.roots")
    args = parser.parse_args(argv)

    restore_log_path = args.restore_log or default_restore_log_path()

    if args.purge:
        decisions = purge_tombstones(restore_log_path, args.confirm)
        print_purge_report(decisions, args.confirm)
        return 0

    roots = [os.path.abspath(r) for r in args.roots]
    if args.root:
        primary = git_reads.primary_checkout(os.path.abspath(args.root))
        if primary is not None and not (
                _is_toplevel(primary) and os.path.normcase(os.path.realpath(
                    git_reads.git_common_dir(primary) or "")) == os.path.normcase(os.path.realpath(
                        git_reads.git_common_dir(os.path.abspath(args.root)) or "-"))):
            primary = None  # a submodule or a separate git dir: dirname(common dir) is wrong
        if primary is None:
            print("janitor: %s is not inside a repository" % args.root, file=sys.stderr)
            return 1
        roots.append(primary)
    if not roots:
        if args.discover:
            discover_root = os.path.abspath(args.discover)
            roots = discover_repos(discover_root)
            if not roots:
                print("janitor: no repositories found under %s" % discover_root, file=sys.stderr)
                return 1
        else:
            configured, ok = load_janitor_roots_setting(args.settings_path)
            if not ok:
                print(
                    "janitor: refusing to discover -- settings.json's janitor.roots is "
                    "malformed. Fix it, or pass ROOT/--discover explicitly", file=sys.stderr,
                )
                return 1
            search_roots = configured if configured is not None else default_discover_roots()
            roots = discover_repos_multi(search_roots)
            if not roots:
                where = ", ".join(search_roots) if search_roots else \
                    "any default root (~/Developer, ~/Clones, ~/src, ~/code, ~/repos)"
                print("janitor: no repositories found under %s" % where, file=sys.stderr)
                return 1

    mode = ("tier1" if args.tier1 else "branches" if args.branches
            else "fast" if args.fast else "full")
    global _LIVE_HEADS, _DEADLINE
    global _ARCHIVE_BRANCHES
    _ARCHIVE_BRANCHES = args.archive_branches and not args.session_end
    undo = _begin_preview_cache() if not args.confirm and mode != "tier1" else (lambda: None)
    _LIVE_HEADS = {}
    # Only a run given `--deadline-seconds N` has a deadline: the SessionEnd run. The scheduled
    # job and a person's run judge everything. A NaN is no
    # time left, never no deadline: it compares false against every clock reading.
    n = args.deadline_seconds
    _DEADLINE = None if n is None else _now() + _judge_seconds(n)
    try:
        with shared_process_table():  # the whole run reads the cwd table once
            return _sweep_roots(args, roots, restore_log_path, mode)
    finally:
        _LIVE_HEADS = _DEADLINE = None
        _ARCHIVE_BRANCHES = False
        undo()



STATE_WAITING_DAYS = 30  # time-pinned-ok: triage's pick (decision session-state-ref, "Expiry")
STATE_DAYS = 7  # time-pinned-ok: the age of any other state ref (the same section)
STATE_PUSH_REFS = 50  # deletes in one push, so the argv stays under Windows' limit


def state_ref_pass(confirm, settings_path=None):
    """Deletes the old session-state refs of MAILBOX_REPO (decision session-state-ref, "Expiry"): a `waiting` ref
    STATE_WAITING_DAYS days after its record's `at`, any other ref STATE_DAYS days after it, and a ref with no readable
    record as another ref, by its commit date. Never in the cloud, whose git proxy refuses a ref delete. Each delete
    names the sha that was read (--force-with-lease), so a ref that moved stays. A preview (no CONFIRM) deletes
    nothing. A failure prints its own unknown line and never changes the sweep's exit code. MAILBOX_REPO unset (the
    daily job gets no settings.json `env`) reads that file's `env.MAILBOX_REPO`; set and empty turns the pass off.
    Cost: one settings read when unset, one fetch into the mailbox cache, one for-each-ref, and one push for each STATE_PUSH_REFS old refs; no file outside the cache."""
    import mail  # here: only the full run reads the mailbox
    import session_state
    env = dict(os.environ)
    if shared_names.is_cloud() or env.get("MAILBOX_REPO") == "":
        return
    mine = "refs/sweep/state/"  # apart from the refs the writer of this machine keeps in the same cache
    old = []
    try:
        remote = env.get("MAILBOX_REPO")
        if remote is None:
            path = settings_path or default_settings_path()
            if not os.path.isfile(path):
                return
            with open(path, "r", encoding="utf-8") as handle:
                settings = json.load(handle)
            block = settings.get("env") if isinstance(settings, dict) else None
            remote = block.get("MAILBOX_REPO") if isinstance(block, dict) else None
            if not remote or not isinstance(remote, str):
                return
            env["MAILBOX_REPO"] = remote  # the git calls read the address here
        cache = mail.cache_path(env)
        mail.ensure_cache(cache)
        mail.must(["fetch", "--quiet", "--no-tags", "--prune", remote,
                   "+%s*:%s*" % (session_state.REF_PREFIX, mine)], env, cache)
        rows = mail.must(["for-each-ref",
                          "--format=%(refname)%00%(objectname)%00%(committerdate:unix)%00%(contents)%00", mine],
                         env, cache).split("\0")
        now = datetime.now(timezone.utc)
        for name, sha, committed, message in zip(*[iter(rows)] * 4):
            record = session_state.parse(message) or {}
            written = session_state.instant(record.get("at")) or datetime.fromtimestamp(int(committed), timezone.utc)
            days = STATE_WAITING_DAYS if record.get("state") == "waiting" else STATE_DAYS
            if (now - written).total_seconds() > days * 86400:
                old.append((session_state.REF_PREFIX + name.strip()[len(mine):], sha))
        if not old:
            return
        print("")
        print("== old session-state refs ==")
        for start in range(0, len(old), STATE_PUSH_REFS):
            batch = old[start:start + STATE_PUSH_REFS]
            if not confirm:
                for ref, _ in batch:
                    print("  WOULD delete %s" % ref)
                continue
            args = ["push", "--porcelain"] + ["--force-with-lease=%s:%s" % row for row in batch] + [remote]
            code, out, err = mail.git(args + [":" + ref for ref, _ in batch], env, cache)
            for line in out.splitlines():
                if line.startswith(("-", "!")):
                    print("  %s" % line.replace("\t", " "))
            if code and not any(line.startswith("!") for line in out.splitlines()):
                print("  unknown: %s" % mail.reason(err))
    except (mail.MailError, OSError, ValueError) as error:
        print("\njanitor: session-state refs unknown (%s)" % error)


def github_origin(root):
    """True when the origin of the checkout at `root` is on github.com. Any other origin, and a read that fails, is False: the idle red pass runs only where `gh` can answer."""
    done = git_reads._git(root, "remote", "get-url", "origin")
    return done is not None and done.returncode == 0 and "github.com" in done.stdout


def draft_idle_pass(results, confirm):
    """The idle red pull request step (the rule is in merge/idle_prs.py): once for each swept repository with a GitHub origin, runs the merge tool's own `merge --draft-idle`
    (found beside this file, never the repository's copy: the sweep runs no code a repository supplies), which returns each non-draft pull request whose head is red
    and idle 2 hours to draft, with one comment. A preview (no CONFIRM) only says it would run it, and drafts nothing. A run that fails prints its own unknown line and
    never changes the sweep's exit code. Cost: one git read of the origin for each repository; each GitHub repository starts one merge process (stopped only on a
    hang) that makes one list read and, for each open pull request, the runs and head reads. No file is written here, and no process is kept."""
    tool = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "merge", "merge.py")  # realpath: the install links this file and lands no merge/
    todo = [r["root"] for r in results if not r.get("refused") and github_origin(r["root"])]
    if not todo or not os.path.isfile(tool):
        return
    print("")
    print("== idle red pull requests ==")
    for root in todo:
        if not confirm:
            print("  WOULD run merge --draft-idle in %s" % root)
            continue
        try:
            done = _nowindow.run([sys.executable, tool, "-C", root, "--draft-idle"], capture_output=True, text=True,
                                 encoding="utf-8", errors="replace",
                                 **({} if _nowindow is subprocess else {"hang": _nowindow.hang_seconds_default()}))
            lines, code = (done.stdout + done.stderr).splitlines(), done.returncode
        except Exception as e:  # a hang or a tool that cannot start: unknown, never a clear
            lines, code = ["unknown (%s)" % type(e).__name__], 1
        print("  %s%s" % (root, "" if code == 0 else ": unknown, exit %d" % code))
        for line in lines:
            print("    " + line)


@shared_pid_list()
def _sweep_roots(args, roots, restore_log_path, mode):
    def one(root):
        result = sweep_repo(root, args.confirm, restore_log_path, mode, args.attended)
        if args.confirm:  # one line per repository, as each finishes
            append_run_log(default_run_log_path(), [result])
        return result

    results = list(_pmap(
        one,
        roots, args.confirm or mode == "tier1", _ROOT_POOL))
    global _LAST_RUN
    if not args.confirm and mode != "tier1":  # a preview: one read of the run log, not one per root
        run_log = default_run_log_path()
        try:
            last = read_last_runs(run_log)
        except OSError as err:
            last = err
        _LAST_RUN = lambda root: last_run_line(last, root, run_log)  # noqa: E731
    try:
        print_sweep_report(results, args.confirm or mode == "tier1")
    finally:
        _LAST_RUN = None
    if args.confirm:
        if any(_removed_count(r["worktrees"]) + _removed_count(r["branches"]) for r in results):
            try:
                free = min(shutil.disk_usage(r["root"]).free for r in results)
                print("  free disk: %.1f GB" % (free / 2 ** 30))
            except (OSError, ValueError):
                print("  free disk: unknown")
    if mode != "full":
        return 0
    if _past_deadline():
        print("\njanitor: past the time budget; dead-rooted, loose-process and simulator "
              "reads not run (the next run does them)")
        return 0
    dead = find_dead_rooted()
    print_dead_rooted_report(dead)
    # SessionEnd skips the loose-process report: the hook discards its output.
    session_end = getattr(args, "session_end", False)
    if not session_end and not _past_deadline():
        print_loose_processes_report(find_loose_processes())
    reaped = reaped_listener_decisions(results) if args.confirm else []
    if args.confirm:
        for d in dead or []:
            if session_end and not _cwd_under_checkout(d["home"], roots[0]):
                continue  # another repository's dead server waits for the daily job
            if d["action"] == "reap" and d["pid"] not in {r["pid"] for r in reaped}:
                if _past_deadline():
                    break  # the next run reaps it
                reap_listener(d)
                reaped.append(d)
    if not session_end and not _past_deadline():  # machine-wide: the scheduled job and a person's run
        reaped += stray_test_pass(args.confirm)
    if args.confirm:
        print_grace_period_report(reaped)
    if not _past_deadline():
        print_sim_report(sim_tier(args.confirm), args.confirm)
    failed = 0
    if not session_end and not _past_deadline():  # machine-wide: the scheduled job and a person's run
        failed += leftover_temp_pass(args.confirm)
    if not session_end and not _past_deadline():  # machine-wide, like the leftover temp step
        failed += derived_data_pass(args.confirm)
    if not _past_deadline():
        failed += temp_pass(args.confirm)
    if not session_end and not _past_deadline():  # the daily job and a person's run, not the SessionEnd hook
        draft_idle_pass(results, args.confirm)
    if not session_end and not _past_deadline():
        state_ref_pass(args.confirm, args.settings_path)
    return 1 if failed else 0


if __name__ == "__main__":
    # Not a hook: a read stops on a hang. The SessionEnd run, under that event's cap, keeps the total-time cap.
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    bound = {} if "--session-end" in sys.argv[1:] else {"hang": _nowindow.hang_seconds_default()}
    with git_reads.reads_bounded(**bound):
        sys.exit(main())
