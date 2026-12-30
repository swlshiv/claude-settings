#!/usr/bin/env python3
"""At SubagentStop, stops processes the finished agent left running in its worktree, and removes other idle agent worktrees. When a check cannot tell, it keeps.

Design: docs/decisions/agent-end-reap-stops-leftovers.md.

Reads one hook payload on stdin. SubagentStop names the agent by `agent_id`. The harness names
that agent's worktree `.claude/worktrees/agent-<agent_id>` under the primary checkout. A workflow
agent's worktree is `wf_<run>-<n>` instead (`workflow_tree`).
Only SubagentStop names a target (WorktreeRemove stays
unwired). The target must have the `.claude/worktrees/<name>` shape and must not be a primary checkout.

A process is stopped only when all of these answer a confirmed yes:
- its cwd sits inside the target worktree
- no live session has a cwd inside the target (`git_reads.worktree_live_session`)
- the root of its in-worktree process tree is orphaned: climb from the process through each
  live parent whose cwd is also inside the target, then `sweep.is_orphan` on the last one.
  A live parent outside the target (a harness, a terminal) means keep.
- it is owned by the current user (`sweep.is_current_user_process`)
- the ending agent has no background task of its own still running (`own_task_running`): the payload's
  `background_tasks` lists a `shell` or `monitor` entry with status `running`, and the agent's transcript
  (`agent_transcript_path`) holds its launch line, "Command running in background with ID: <id>" or "...
  was moved to the background (ID: <id>)". The harness wakes the agent on that task's notice, so it has
  not finished, and a Windows orphan read cannot tell this case (a dead parent reads as orphaned). A
  missing list reads as nothing running. A listed candidate with an unreadable transcript keeps. Cost: at
  most one transcript read per stop, none when nothing would be reaped. Accepted gap (owner, 14:00 CST
  Nov 30, 2026, question 14 option a): one own running task keeps every reap candidate at that stop, and an
  agent that truly finishes while its own task runs on is kept at its stop; on Windows nothing later
  reaps it, since Windows reads no marker and the sweep skips `.claude/worktrees`.

Any read that cannot tell means keep. One signal, by pid, through `sweep.send_signal`.

Build folders (docs/decisions/build-dirs-reaped-at-agent-end.md): the ending agent's own tree keeps
its build folders, since a finished agent is often resumed there. A later agent end reaps them once the
tree is idle 30 minutes. The worktree stage gives each other agent tree (`sweep._is_agent_worktree`) it keeps a
build pass when that tree and its newest uncommitted change are idle AGENT_END_IDLE_SECONDS or more,
it holds no lock other than a Claude agent lock, has no live session, and no process has a cwd anywhere in it (`build_keep`). A build runs from the worktree root,
so a cwd check on the folder alone is not enough. The pass renames each build folder
(`sweep.DEFAULT_BUILD_DIRS` plus `buildDirs`) to a sibling trash name, then starts a detached child that
deletes the trash, and leftover trash names go with it. The hook never waits for the child. A folder
with a process cwd inside, a link, or any unreadable read stays. A tree the stage deadline does not
reach keeps its folders. A tree the stage removes whole needs no pass. One stage runs per repository
(`one_stage_per_repo`), it reads push state once for all its trees, and it runs no patch read.

Worktrees (docs/decisions/when-a-worktree-may-be-removed.md): when the checks above hold for the whole worktree,
the hook KEEPS the ending agent's own worktree, with the row reason OWN_TREE_REASON; a later agent end
removes it once idle 30 minutes. Unpushed commits on it are pushed to their archive ref at once
(`sweep.archive_own_tree`; the row's `archive` or `notArchived`); no other tree is archived here. It removes every other agent
worktree idle 30 minutes or more that `sweep.decide_agent_end_worktree` clears: clean (no dirty or
untracked file), no process inside, no live lock, HEAD on a remote-tracking ref. A tree it cannot
prove keeps. One lock and its processes are the exception (decision `when-a-worktree-may-be-removed`): a
tree locked by this session's host is unlocked and removed only when the agent is
proven finished (`agent_finished`: its own SubagentStop row is in the payload log and newer than its
agent transcript, it is not listed as running in `background_tasks`, and the transcript is idle 30
minutes or more) and the tree is clean and pushed. A process inside keeps the tree unless
`sweep.host_child_stops` proves each one the agent's own: it holds the agent marker, the exec-time
`CLAUDE_AGENT_ID` equal to the 17-hex id in the tree's basename (`sweep.agent_mark`), or it holds none
and a marked process in the tree descends from it (a background job's `( )` subshell is a fork, so
unmarked). Another agent's marker, or an unmarked process no marked one descends from, keeps the tree.
The unlock comes first (`sweep.unlock_for_removal`); a failed one stops nothing. Pids are signalled
deepest first, the process table is read again until it is empty or a read shows no pid of the first read gone
since the read before; a new pid never counts as progress (`stop_and_settle`), and a pid still alive, or a failed read, puts the lock back (the row's `relocked`
says whether it took) and keeps the tree, with the cause as the reason. A tree kept for another reason has no
process stopped by this stage; `handle` may already have signalled `_decide`'s orphan pids in it. The stage sets no time limit of its own (decision `hang-stop`): it ends when the queue is
done, and the app's own limit for a command hook (600 s, `hooks/limits.json` row `command-hook-timeout`; we set none) stops a hang.

A SubagentStop with a readable agent transcript also appends one token line to `state/agent-end-tokens.jsonl`
(`log_tokens`).

Every run appends the raw payload and the decisions to
`${CLAUDE_CONFIG_DIR:-~/.claude}/state/agent-end-payloads.jsonl`, so the payload fields the docs
leave unmeasured get measured. The file keeps the last 200 lines. Always exits 0: exit 2 on SubagentStop keeps the agent running.
"""
import contextlib
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "hooks"))
sys.path.insert(0, HERE)
import git_reads  # noqa: E402
import sweep  # noqa: E402
try:
    import _nowindow  # the one home of a no-window child start (hooks/_nowindow.py)
except ImportError:  # a hook never dies for a missing helper (it lands a moment after the hook in an install)
    _nowindow = subprocess

AGENT_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
MAX_LOG_LINES = 200  # the payload log keeps the last 200 runs
LOG_RETRY_SECONDS = 0.02  # pause between two tries at the lock or the read; file_lock.replace_file pauses on its own  # time-pinned-ok: the caller's deadline ends the wait
CURSOR_MAX_CHARS = 4096  # the cursor file holds one path; a longer read is cut


class LogWaitTimeout(OSError):
    """A log() call waited past its give_up_at for the lock, the read or the replace."""


def log_path() -> str:
    return os.path.join(git_reads.config_dir(), "state", "agent-end-payloads.jsonl")


def cursor_path(root: str) -> str:
    """The one-line file, beside the payload log, that holds where the last worktree stage of repo ROOT stopped."""
    key = hashlib.sha1(os.path.normcase(os.path.realpath(root)).encode("utf-8", "replace")).hexdigest()[:16]
    return os.path.join(git_reads.config_dir(), "state", "agent-end-cursor-%s.txt" % key)


def _tree_key(path: str) -> str:
    return os.path.normcase(os.path.realpath(path))


def read_cursor(root: str):
    """The tree path the last stage of ROOT stopped at, or None when the file is missing or unreadable."""
    try:
        with open(cursor_path(root), encoding="utf-8", errors="replace") as handle:
            return handle.read(CURSOR_MAX_CHARS).strip() or None
    except OSError:
        return None


def write_cursor(root: str, last: str) -> None:
    """Replace ROOT's cursor with the one path LAST. A failed write leaves the old cursor and raises nothing."""
    path = cursor_path(root)
    temp = "%s.%d.tmp" % (path, os.getpid())
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(temp, "w", encoding="utf-8") as handle:
            handle.write(last[:CURSOR_MAX_CHARS] + "\n")
        os.replace(temp, path)
    except OSError:
        try:
            os.remove(temp)
        except OSError:
            pass


def resume_after_cursor(queue: list, cursor):
    """QUEUE (git's list order) rotated to start past the tree CURSOR names. A cursor that is None or names
    no tree in QUEUE leaves git's order from the top."""
    if cursor is None:
        return queue
    for i, entry in enumerate(queue):
        if _tree_key(entry["path"]) == cursor:
            return queue[i + 1:] + queue[:i + 1]
    return queue


@contextlib.contextmanager
def _log_lock(path: str, deadline: float):
    """Hold an exclusive lock on `<log>.lock` so parallel hook runs take turns. `fcntl.flock` on
    POSIX, `msvcrt.locking` on Windows, both non-blocking and tried every LOG_RETRY_SECONDS until
    DEADLINE (a `time.monotonic` time), then LogWaitTimeout. The body never runs without the lock.
    (`msvcrt.LK_LOCK` gives up after about 10 s on its own, so it is not used.)"""
    with open(path + ".lock", "a+") as handle:
        win = sys.platform.startswith("win")
        if win:
            import msvcrt
        else:
            import fcntl
        while True:
            try:
                if win:
                    handle.seek(0)
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:  # held by another run
                if time.monotonic() >= deadline:
                    raise LogWaitTimeout("lock not taken before the deadline")
                time.sleep(LOG_RETRY_SECONDS)
        try:
            yield
        finally:
            if win:
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(handle, fcntl.LOCK_UN)


DROPS_MAX_BYTES = 256 * 1024  # the drops file moves to `<drops>.old` at this size


def drops_path() -> str:
    return os.path.join(git_reads.config_dir(), "state", "agent-end-drops.jsonl")


def append_bounded(path: str, line: str, max_bytes: int) -> None:
    """Append LINE to PATH. At MAX_BYTES or more PATH first moves to `<path>.old`, replacing any old one.
    A failed rename is swallowed and the file keeps growing until it works."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    try:
        if os.path.getsize(path) >= max_bytes:
            os.replace(path, path + ".old")  # the one rotation: the next append starts a fresh file
    except OSError:  # best effort: no file yet, or the rename is refused; the append still runs
        pass
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(line + "\n")


def tokens_path() -> str:
    return os.path.join(git_reads.config_dir(), "state", "agent-end-tokens.jsonl")


def brief_round(brief: str):
    """"fix-verifier" for a brief with a fix verifier marker, else the N of its `Round N of 3` marker, else None.
    A builder's `Try N of 3` is no round. The markers are the guard's own; the guard reads
    `Round N of 3 (fix check)` as round N, so this reads the suffix behind the guard's line-start round row."""
    # Imported here, so a missing hook costs the token line and nothing else.
    from guard_agent_spawn import marker_scan
    from shared_names import BRIEF_MARKERS, FIX_CHECK_MARKER  # glossary-ok: the name is the code's own
    found = marker_scan(brief)
    suffix = r"[ \t]*\(" + re.escape(FIX_CHECK_MARKER) + r"\)"  # glossary-ok: the name is the code's own
    if any(kind == "fixcheck" for kind, _ in found) or any(  # glossary-ok: the name is the code's own
            re.search(rx + suffix, brief) for kind, rx, position in BRIEF_MARKERS
            if kind == "round" and position == "line-start"):
        return "fix-verifier"
    return next((int(n) for kind, n in found if kind == "round"), None)


def transcript_usage(path: str):
    """`(brief, model, new_tokens, peak_context)` from one pass over an agent transcript, or None when it
    holds no usage. One message spans several lines that repeat its usage, so usage counts once per
    message id."""
    brief, model, usage = None, None, {}
    with open(path, encoding="utf-8", errors="replace") as handle:
        for number, line in enumerate(handle):
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            message = entry.get("message") if isinstance(entry, dict) else None
            if not isinstance(message, dict):
                continue
            if entry.get("type") == "user" and brief is None:
                content = message.get("content")
                if isinstance(content, list):
                    content = "\n".join(str(block.get("text", "")) for block in content if isinstance(block, dict))
                brief = content if isinstance(content, str) else ""
            elif (entry.get("type") == "assistant" and message.get("model") != "<synthetic>"
                    and isinstance(message.get("usage"), dict)):
                usage[message.get("id") or number] = message["usage"]
                model = message.get("model") or model
    if not usage:
        return None
    new, peak = 0, 0
    for counts in usage.values():
        sent = (counts.get("input_tokens") or 0) + (counts.get("cache_creation_input_tokens") or 0)
        new += sent + (counts.get("output_tokens") or 0)
        peak = max(peak, sent + (counts.get("cache_read_input_tokens") or 0))
    return brief or "", model, new, peak


def log_tokens(raw: str) -> None:
    """Append the token line of the ended agent: no brief text and no path. No transcript or no usage writes
    nothing. Cost, record and reader: decision agent-end-reap-stops-leftovers, The token log."""
    payload = json.loads(raw)
    if payload.get("hook_event_name") != "SubagentStop":
        return
    path = payload.get("agent_transcript_path")
    read = transcript_usage(path) if isinstance(path, str) and path else None
    if read is None:
        return
    brief, model, new, peak = read
    log_path = tokens_path()
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    with open(log_path, "a", encoding="utf-8") as handle:
        handle.write(json.dumps({
            "at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "agent": payload.get("agent_id"),
            "type": payload.get("agent_type"), "round": brief_round(brief), "model": model,
            "new_tokens": new, "peak_context": peak}) + "\n")


def log(record: dict, replace_run=None, give_up_at=None):
    """Append one line and keep only the last MAX_LOG_LINES. The log is the evidence for the hook
    fields the docs leave open (docs/decisions/agent-end-reap-stops-leftovers.md).
    Parallel runs take turns on a lock file, because writers lost rows without it. The temp name
    carries the pid. The replace can raise PermissionError while the destination is held (seen on
    Windows), so it retries on every platform; a permanent refusal costs the whole wait.
    The lock wait, the read and the replace share one deadline: GIVE_UP_AT (a `time.monotonic` time), or none
    when the caller gives none. With none, a held lock or a refused read waits until the holder lets go; the
    hook sets no time limit of its own, and the app's own limit for a command hook (row `command-hook-timeout`
    of hooks/limits.json) is the hang stop (decision hang-stop).
    REPLACE_RUN names a start row written earlier by this run; the last line is replaced only
    when it carries that run id, so another agent's row is never dropped.
    Only the new row can drop, never a row the log holds. It drops when:
    - the lock or the replace waits past GIVE_UP_AT (LogWaitTimeout)
    - a read of the log is refused with PermissionError until GIVE_UP_AT (LogWaitTimeout)
    - a read of the log fails with any other OSError but a missing file; the row drops at once
    - the folder, the lock file or the temp file cannot be written
    - the replace is refused with an OSError other than PermissionError
    A read refused with PermissionError is retried every LOG_RETRY_SECONDS until GIVE_UP_AT, and the
    replace is retried until then too, so a refusal that passes lets the row land.
    A drop does not raise out of log(), so the hook's exit stays 0. A record that cannot be serialised
    raises before any write, and no drop row is written for it. A drop goes as one JSON line (`at`, `run`,
    `error`) to the drops file, drops_path(), and then to stderr. The append comes first, so a closed
    stderr (OSError or ValueError) cannot stop it. The append is best effort: if it fails too, nothing
    more is written. It shares the `state/` folder with the log, so a folder that cannot be written, or a
    full disk, fails both and leaves stderr as the only report.
    Cost: one append, only on a failed write, plus one rename when the drops file is DROPS_MAX_BYTES
    (256 KiB) or more; a write that lands writes nothing extra.
    Bound: that rename moves the drops file to `<drops>.old`, replacing any old one, so the two files
    hold at most about 512 KiB. A failed rename is swallowed and the file keeps growing until it works.
    A read that stays refused leaves the log as it is: the row is not written. A drop shows in the daily
    note's drops line, which reads the current drops file only, unless the `state/` folder cannot be
    written, or the row moved to `.old` before the note read the file."""
    deadline = math.inf if give_up_at is None else give_up_at
    path = log_path()
    at = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    line = json.dumps(dict(record, at=at)) + "\n"
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with _log_lock(path, deadline):
            while True:
                try:
                    with open(path, encoding="utf-8") as handle:
                        kept = handle.readlines()[-(MAX_LOG_LINES - 1):]
                    break
                except FileNotFoundError:
                    kept = []  # no log yet
                    break
                except PermissionError as exc:  # held a moment: retried like the replace
                    if time.monotonic() >= deadline:
                        raise LogWaitTimeout("payload log read refused until the deadline: %r" % exc)
                    time.sleep(LOG_RETRY_SECONDS)
                # any other OSError propagates, so the log is never rewritten short
            if replace_run and kept and ('"run": "%s"' % replace_run) in kept[-1]:
                kept = kept[:-1]  # our own start row: the finished row takes its place
            temp = "%s.%d.tmp" % (path, os.getpid())
            with open(temp, "w", encoding="utf-8") as handle:
                handle.writelines(kept + [line])
            import file_lock  # lazy: only a write reaches here
            try:
                file_lock.replace_file(temp, path, give_up_at=deadline)  # a reader never sees half a file
            except PermissionError as exc:
                raise LogWaitTimeout("payload log replace refused until the deadline: %r" % exc)
    except Exception as exc:
        try:
            run = record.get("run")
            drop = json.dumps({"at": at, "run": run if isinstance(run, str) else None, "error": repr(exc)})
            append_bounded(drops_path(), drop, DROPS_MAX_BYTES)
        except Exception:  # best effort: the stderr line below stays
            pass
        try:
            print("agent_end_reap: payload log write failed: %r" % exc, file=sys.stderr)
        except (OSError, ValueError):  # a closed stderr must not raise out of log(); the drop row is already written
            pass


def is_agent_worktree_shape(path: str) -> bool:
    """True when PATH is `<something>/.claude/worktrees/<name>`."""
    parts = os.path.normpath(path).replace("\\", "/").rstrip("/").split("/")
    return len(parts) >= 3 and parts[-3] == ".claude" and parts[-2] == "worktrees" and bool(parts[-1])


def workflow_tree(primary: str, transcript):
    """The `.claude/worktrees/wf_<run>-<n>` tree of PRIMARY that is the ending workflow agent's own, else None.
    The agent's TRANSCRIPT (`agent_transcript_path`) lies in `subagents/workflows/<run>/`, and the
    `.meta.json` beside it names the agent's own tree, `worktreePath`, only when it has one. The payload
    cwd is no proof: an agent can stand in a sibling's folder."""
    if not isinstance(transcript, str) or not transcript.endswith(".jsonl"):
        return None
    folders = os.path.normpath(transcript).replace("\\", "/").split("/")[-4:-1]
    if len(folders) != 3 or folders[:2] != ["subagents", "workflows"]:
        return None
    try:
        with open(transcript[:-len(".jsonl")] + ".meta.json", encoding="utf-8") as handle:
            meta = json.load(handle)
        own = meta.get("worktreePath") if isinstance(meta, dict) else None
        if not isinstance(own, str) or not sweep._is_agent_worktree(primary, own):
            return None
        name = os.path.basename(os.path.realpath(own))
    except (OSError, ValueError):
        return None
    if not sweep.WF_TREE_NAME_RE.fullmatch(name) or name.rsplit("-", 1)[0] != folders[2]:
        return None
    return os.path.join(primary, ".claude", "worktrees", name)


def target_worktree(payload: dict):
    """The agent worktree this payload names, or None."""
    event = payload.get("hook_event_name")
    if event == "SubagentStop":
        agent_id, cwd = payload.get("agent_id"), payload.get("cwd")
        if not isinstance(agent_id, str) or not AGENT_ID.match(agent_id) or not isinstance(cwd, str):
            return None
        primary = git_reads.primary_checkout(cwd)
        if not primary:
            return None
        path = os.path.join(primary, ".claude", "worktrees", "agent-" + agent_id)
        if not os.path.isdir(path):
            path = workflow_tree(primary, payload.get("agent_transcript_path"))
    else:
        return None
    if not isinstance(path, str) or not is_agent_worktree_shape(path) or not os.path.isdir(path):
        return None
    return path


def tree_root_orphaned(pid: int, target: str, cwd_of=None):
    """True when the root of PID's in-TARGET process tree is orphaned. False when a live parent
    outside TARGET holds the tree. None when a read could not tell."""
    cwd_of = cwd_of or sweep.process_cwd
    current = pid
    for _ in range(sweep.MAX_CLIMB):
        orphan = sweep.is_orphan(current)
        if orphan is not False:
            return orphan
        parent = sweep._parent_pid(current)
        cwd = cwd_of(parent) if parent else None
        if cwd is None:
            return None
        if not sweep._cwd_under_checkout(cwd, target):
            return False
        current = parent
    return None


OWN_TASK_TYPES = ("shell", "monitor")  # `background_tasks` types a launching agent owns; the agent-run types are not
# The two launch lines the harness writes into the launching agent's transcript, ID after the phrase.
LAUNCH_ID = re.compile(r"(?:Command running in background with ID: |was moved to the background \(ID: )([A-Za-z0-9_-]+)")


def own_task_running(payload):
    """True when a background task the ending agent launched is still listed as running: the harness
    wakes the agent on that task's notice, so the agent has not finished. False when the payload lists
    no running `shell` or `monitor` task (a missing list reads as nothing running) or none of them is
    in the agent's transcript. None when a task is listed and the transcript cannot be read.
    `background_tasks` is session-wide and has no owner field, so the owner is the transcript: it holds
    a launch line with the task's id."""
    tasks = payload.get("background_tasks") if isinstance(payload, dict) else None
    if not isinstance(tasks, list):
        return False
    listed = {task["id"] for task in tasks if isinstance(task, dict) and task.get("type") in OWN_TASK_TYPES
              and task.get("status") == "running" and isinstance(task.get("id"), str)}
    if not listed:
        return False
    path = payload.get("agent_transcript_path")
    if not isinstance(path, str) or not path:
        return None
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            text = handle.read()
    except (OSError, ValueError):
        return None
    return any(found in listed for found in LAUNCH_ID.findall(text))


def decide(target: str, payload=None):
    """Return (reason, decisions). REASON is set when nothing in TARGET may be touched. PAYLOAD is the
    SubagentStop payload; without it no own-task read runs."""
    return _decide(target, payload)


def cwd_reader():
    """`(pids, cwd_of)` for every process but this one, or None when the enumeration failed.
    CWD_OF(pid) is that pid's cwd, or None when its own read failed. The batch table is the run's
    shared read (`sweep.shared_process_table`)."""
    pids = sweep.list_all_pids()
    if pids is None:
        return None
    cwd_of = sweep.process_cwd
    if sys.platform == "darwin":
        # One `lsof` for every pid: 1,300 per-pid reads at 27 ms add up to about 35 s.
        # A failed batch keeps everything; it never falls back to per-pid reads.
        table = sweep._all_cwds_macos()
        if table is None:
            return None
        cwd_of = sweep._first_cwd_by_pid(table).get
    return [pid for pid in pids if pid != os.getpid()], cwd_of


def all_cwds():
    """Every readable process cwd, or None when the enumeration failed."""
    read = cwd_reader()
    if read is None:
        return None
    pids, cwd_of = read
    return [cwd for cwd in map(cwd_of, pids) if cwd is not None]


def _decide(target: str, payload=None):
    primary = sweep._is_primary_checkout(target)
    if primary is None:
        return "unreadable-subject: " + sweep.NO_PRIMARY, []
    if primary:
        return "primary-checkout", []
    live = git_reads.worktree_live_session(target, absent_is_out=True)
    if live is None:
        return "unreadable-subject: " + sweep.NO_SESSIONS, []
    if live:
        return "live-session", []
    read = cwd_reader()
    if read is None:
        return "unreadable-subject: " + sweep.NO_PROCESSES, []
    pids, cwd_of = read
    decisions = []
    own = []  # the own-task read, made at the first reap candidate and shared by the rest of the run
    for pid in pids:
        cwd = cwd_of(pid)
        if cwd is None or not sweep._cwd_under_checkout(cwd, target):
            continue
        base = {"pid": pid, "cwd": cwd, "command": sweep.process_command(pid)}
        orphan = tree_root_orphaned(pid, target, cwd_of)
        if orphan is None:
            decisions.append(dict(base, action="keep", reason="unreadable-subject: " + sweep.NO_PARENT))
            continue
        if not orphan:
            decisions.append(dict(base, action="keep", reason="not-orphaned"))
            continue
        owner = sweep.is_current_user_process(pid)
        if owner is None:
            decisions.append(dict(base, action="keep", reason="unreadable-subject: " + sweep.NO_OWNER))
            continue
        if not owner:
            decisions.append(dict(base, action="keep", reason="not-current-user"))
            continue
        if not own:
            own.append(own_task_running(payload))
        if own[0] is None:
            decisions.append(dict(base, action="keep", reason="unreadable-subject: " + sweep.NO_TASK))
            continue
        if own[0]:
            decisions.append(dict(base, action="keep", reason="agent-task-running"))
            continue
        decisions.append(dict(base, action="reap", reason="agent-ended"))
    return None, decisions


# The check is inlined on purpose: the child runs after the rename, and `rmtree` refusing a
# top-level junction is a stdlib promise, not ours. The child cannot import sweep.
DELETE_CHILD = ("import os, shutil, stat, sys\n"
                "def link(p):\n"
                "    try: st = os.lstat(p)\n"
                "    except OSError: return True\n"
                "    return os.path.islink(p) or bool(getattr(st, 'st_file_attributes', 0)"
                " & getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0))\n"
                "for p in sys.argv[1:]:\n"
                "    if not link(p): shutil.rmtree(p, ignore_errors=True)\n")

trash_name, is_trash_name = sweep.trash_name, sweep.is_trash_name  # one home: sweep.py


def reap_build_dirs(target: str, cwds, stop_at=None):
    """Rename each proven build folder in TARGET to a trash name, then start one detached child
    that deletes those and every leftover trash name. Returns the folders renamed. The caller has
    proven the worktree checks; this proves the folder checks: no link, no process cwd inside. The
    scan runs to its end, or stops at STOP_AT (a `time.monotonic` time) when the caller passes one."""
    root = os.path.dirname(os.path.dirname(os.path.dirname(target)))
    names = sweep.build_dir_names(sweep.read_optout(root))
    if names is None:  # bad file: nothing, defaults included
        return []
    if sweep.is_link(target):  # a link as the worktree would send the rename and delete elsewhere
        return []
    builds, trash = sweep.scan_worktree(target, names, stop_at)

    def busy(folder):
        return any(sweep._cwd_under_checkout(c, folder) for c in cwds)

    doomed = [t for t in trash if not busy(t)]
    renamed = []
    for folder in builds:
        if busy(folder):
            continue
        new = trash_name(folder)
        try:
            os.rename(folder, new)
        except OSError:
            continue  # a failed rename keeps the folder
        renamed.append(folder)
        doomed.append(new)
    if doomed:
        try:
            _nowindow.Popen([sys.executable, "-c", DELETE_CHILD, *doomed], stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=True)
        except OSError:
            pass  # the trash stays; a later reap or the janitor deletes it
    return renamed


OWN_TREE_REASON = "own tree: kept for 30 idle min"  # decision when-a-worktree-may-be-removed (own tree waits 30 idle min); a later agent end removes it


def _skipped(rel: str, names) -> bool:
    """True when REL (a path under the tree, `/`-separated) is inside a build folder or trash name."""
    parts = rel.strip("/").split("/")
    return any(p in names or sweep.is_trash_name(p) for p in parts) or any(
        rel.strip("/") == n or rel.startswith(n + "/") for n in names if "/" in n)


def _newest_under(folder: str, path: str, names, deadline: float):
    """Newest mtime of the files under FOLDER (None when it holds none), links not followed, build
    folders and trash names skipped. Folder mtimes do not count: creating a build folder moves its
    parent's. Raises OSError when a read failed or DEADLINE (a `time.monotonic` time) cut the walk."""
    failed, newest = [], None
    for dirpath, dirnames, filenames in os.walk(folder, onerror=failed.append):
        if time.monotonic() > deadline:
            raise OSError("walk cut short by the deadline")
        rel = os.path.relpath(dirpath, path).replace(os.sep, "/")
        dirnames[:] = [d for d in dirnames if d != ".git" and not _skipped(rel + "/" + d, names)]
        for name in filenames:
            found = os.lstat(os.path.join(dirpath, name)).st_mtime
            newest = found if newest is None else max(newest, found)
    if failed:
        raise failed[0]
    return newest


def changed_paths(path: str):
    """The paths `git status` lists as changed or untracked in PATH, relative and `/`-separated, or
    None when it cannot be read. `-z` gives each path exactly, with no quoting. `--untracked-files=normal`
    overrides the repository's `status.showUntrackedFiles`, so untracked files always show; a
    folder of only untracked files shows as the folder."""
    answer = git_reads._git(path, "status", "--porcelain", "-z", "--untracked-files=normal")
    if answer is None or answer.returncode != 0:
        return None
    fields, paths = answer.stdout.split("\0"), []
    rename_source = False
    for field in fields:
        if rename_source:  # `-z` puts a rename's source path in the next field
            rename_source = False
            continue
        if len(field) < 4:
            continue
        paths.append(field[3:])
        rename_source = field[0] in "RC"
    return paths


def _lstat_or_missing(full: str):
    """`os.lstat(FULL)`, or None when FULL does not exist. Any other failure raises: an unreadable
    path is never read as deleted."""
    try:
        return os.lstat(full)
    except FileNotFoundError:
        return None


def edit_idle(path: str, deadline: float):
    """Seconds since the newest change among the changed and untracked paths of PATH, or None when
    a read failed or DEADLINE (a `time.monotonic` time) cut a walk short. The admin-file idle clock
    misses edits that are not committed or staged. A file counts by its own mtime, an untracked
    folder by the newest file under it. A deleted path counts by the own mtime of its nearest
    existing parent folder, since the delete moved it. Build folders and trash names are skipped.
    `git status` touches no working-tree mtime, so this read may follow it. No such path: infinity."""
    rels = changed_paths(path)
    if rels is None:
        return None
    names = sweep.build_dir_names(sweep.read_optout(
        os.path.dirname(os.path.dirname(os.path.dirname(path))))) or set(sweep.DEFAULT_BUILD_DIRS)
    newest = None
    try:
        for rel in rels:
            if _skipped(rel, names):
                continue
            full = os.path.join(path, rel.rstrip("/"))
            info = _lstat_or_missing(full)
            if info is None:  # a deleted path: the own mtime of its nearest existing parent
                while info is None and os.path.dirname(full) != full:
                    full = os.path.dirname(full)
                    info = _lstat_or_missing(full)
                if info is None:
                    return None
                found = info.st_mtime
            elif os.path.isdir(full) and not sweep.is_link(full):
                found = _newest_under(full, path, names, deadline)
            else:
                found = info.st_mtime
            if found is not None:
                newest = found if newest is None else max(newest, found)
    except OSError:
        return None
    return float("inf") if newest is None else time.time() - newest


def build_keep(entry: dict, idle, deadline: float):
    """`(reason, cwds)`: why the other agent tree ENTRY keeps its build folders (None when every
    check gives a confirmed yes), and every process cwd read for the pass. IDLE is the tree's
    admin-file idle read, taken before any `git status`. The cwds are read last, after the edit
    walk, so a build started during the hook keeps. The reap stops no process in this tree, so any
    process with a cwd anywhere in it keeps every folder: a build runs from the worktree root."""
    path = entry["path"]
    if idle is None:
        return "unreadable-subject: idle", None
    if idle < sweep.AGENT_END_IDLE_SECONDS:
        return "recently-active: git activity %d minutes ago" % (idle // 60), None
    # The live host holds an agent lock on every agent tree all session, so that lock says nothing
    # about activity. Any other lock (a person's, empty or unknown text) keeps.
    holder = entry.get("locked_reason")
    if holder is not None and not sweep.AGENT_LOCK_RE.match(holder):
        return "locked: %s" % (holder or "locked"), None
    live = git_reads.worktree_live_session(path)
    if live is None:
        return "unreadable-subject: session", None
    if live:
        return "live-session", None
    edited = edit_idle(path, deadline)
    if edited is None:
        return "unreadable-subject: edits", None
    if edited < sweep.AGENT_END_IDLE_SECONDS:
        return "recently-edited: newest uncommitted change %d minutes ago" % (edited // 60), None
    cwds = all_cwds()
    if cwds is None:
        return "unreadable-subject: processes", None
    if any(sweep._cwd_under_checkout(c, path) for c in cwds):
        return "process-in-worktree", cwds
    if sweep.table_is_shared():
        # The shared read may be old, and the caller renames folders next: read again, fresh.
        with sweep.fresh_process_reads():
            again = all_cwds()
        if again is None:
            return "unreadable-subject: processes", None
        if any(sweep._cwd_under_checkout(c, path) for c in again):
            return "process-in-worktree", again
        cwds = again
    return None, cwds


def stop_rows():
    """`{agent id: (POSIX time, payload)}` of each agent's newest SubagentStop row in the payload log,
    or None when the log cannot be read. One parse of the log. A row counts when its `raw` payload
    parses to a SubagentStop for that `agent_id` and its `at` (as `log()` stamps it) parses; a row
    with no readable time never counts. The log keeps the last 200 runs, so an agent whose row the
    cap cut reads as not stopped."""
    try:
        with open(log_path(), encoding="utf-8") as handle:
            lines = handle.readlines()
    except OSError:
        return None
    found = {}
    for line in lines:
        try:
            row = json.loads(line)
            raw = row.get("raw")
            payload = json.loads(raw) if isinstance(raw, str) else None
            when = _row_time(row.get("at"))
        except (ValueError, AttributeError, TypeError, OverflowError):
            continue
        if (isinstance(payload, dict) and payload.get("hook_event_name") == "SubagentStop"
                and isinstance(payload.get("agent_id"), str)):
            agent = payload["agent_id"]
            if agent not in found or when >= found[agent][0]:
                found[agent] = (when, payload)
    return found


def stopped_agents():
    """`{agent id: POSIX time of its newest SubagentStop row}` from the payload log, or None when the
    log cannot be read (a view of `stop_rows`)."""
    rows = stop_rows()
    return None if rows is None else {agent: row[0] for agent, row in rows.items()}


def _row_time(stamp):
    """POSIX time of a payload-log `at` stamp (`%Y-%m-%dT%H:%M:%S%z`). Raises ValueError or TypeError
    for a stamp that is missing or malformed."""
    from datetime import datetime
    return datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%S%z").timestamp()


def agent_finished(payload, path: str, stopped) -> bool:
    """True when the agent that owns the tree at PATH is proven finished, by all of: STOPPED (from
    `stopped_agents`) holds a SubagentStop row of its own that is not older than its agent
    transcript (an older row is from before the agent was resumed); the payload's `background_tasks`
    is a list of dicts and none lists this agent (`id` is the agent id) as running; `transcript_path`
    names a `.jsonl`; and `<transcript minus .jsonl>/subagents/agent-<id>.jsonl` exists and has been
    idle AGENT_END_IDLE_SECONDS. A missing or malformed field, or an unreadable file, is False.
    Why the stop row: `background_tasks` omits a running agent in a quiet gap (decision
    when-a-worktree-may-be-removed, "A finished agent's tree"). The row's `at` has whole seconds, so
    the transcript time is cut to whole seconds before the compare."""
    if not isinstance(payload, dict) or not stopped:
        return False
    name = os.path.basename(os.path.normpath(path))
    if not name.startswith("agent-") or name[len("agent-"):] not in stopped:
        return False
    agent = name[len("agent-"):]
    tasks = payload.get("background_tasks")
    if not isinstance(tasks, list) or not all(isinstance(t, dict) for t in tasks):
        return False
    if any(t.get("id") == agent and t.get("status") == "running" for t in tasks):
        return False
    transcript = payload.get("transcript_path")
    if not isinstance(transcript, str) or not transcript.endswith(".jsonl"):
        return False
    record = os.path.join(transcript[:-len(".jsonl")], "subagents", "agent-%s.jsonl" % agent)
    try:
        if not os.path.isfile(record):
            return False
        written = os.path.getmtime(record)
    except OSError:
        return False
    return time.time() - written >= sweep.AGENT_END_IDLE_SECONDS and stopped[agent] >= int(written)


def host_is_session_root(decision: dict) -> bool:
    """True when the host a host-lock decision names is this session's own `claude` process or
    descends from it (`guard_kill.session_root_pid`, `pid_is_owned`). The decision already proved
    the host an ancestor of this hook (`sweep.own_agent_lock_verdict`); this is the second read, so a
    root it can find must agree. It vetoes only a root it finds: with none (0), the ancestry proof
    stands alone. Any failed read, or a missing helper, is False."""
    found = sweep.AGENT_LOCK_RE.match(decision.get("lock_reason") or "")
    if not found:
        return False
    host = int(found.group(1))
    try:
        import guard_kill
        root = guard_kill.session_root_pid()
        if not root or host == root:
            return True
        return guard_kill.pid_is_owned(host, root) is True
    except Exception:
        return False


SETTLE_POLL_SECONDS = 0.1  # pause between two reads of the process table while a stopped process exits


def stop_and_settle(path: str, decision: dict, deadline: float):
    """Called only after the unlock succeeded (`sweep.unlock_for_removal`). Signal each pid in
    DECISION["stop_pids"], deepest first, then re-read `sweep.processes_in` until it is empty. The
    settle ends on an event, never on a clock. It tracks only the pids of the first read. A re-read
    where none of them has gone since the read before shows no progress, so a process that ignores
    its stop ends the wait. A pid that first shows after the first read is never progress, so a
    survivor that spawns fresh children cannot keep the settle going. The first read only sets the
    baseline, because a signal takes a moment to land. Nothing is judged clear while any pid lives:
    only an empty table returns None. DEADLINE (a
    `time.monotonic` time) is the stage's own end, which the caller sets. Returns None when the table
    came back empty, else the keep reason that names the cause: a process still alive after a read
    with no progress or at the stage's end, or a failed read of the process table. The tree stays
    either way, and the caller puts its lock back. A process that needs more than one poll to exit
    keeps its tree for this run, and a later agent end tries again. Settling reads the process
    table, never `pid_alive`: a stopped child nobody has waited on is a zombie, which `pid_alive`
    still reads as alive and `processes_in` does not list."""
    decision["signalled"] = [sweep.send_signal(pid) for pid in decision["stop_pids"]]
    tracked = None  # pids of the first read
    before = None  # tracked pids alive at the read before
    while True:
        with sweep.fresh_process_reads():
            inside, _unreadable = sweep.processes_in(path)
        if inside is not None and not inside:
            return None
        if inside is None:
            return "unreadable-subject: the process table after the stop"
        if tracked is None:
            tracked = set(inside)
        alive = tracked & set(inside)
        if alive == before or time.monotonic() >= deadline:
            return "process-inside: pid %s still alive after the stop" % ", ".join(
                str(pid) for pid in sorted(inside))
        before = alive
        time.sleep(SETTLE_POLL_SECONDS)


def _repo_of(target: str) -> str:
    """The primary checkout of TARGET, `<repo>/.claude/worktrees/<name>`."""
    return os.path.dirname(os.path.dirname(os.path.dirname(target)))


def archive_own(root: str, own: str, entries) -> dict:
    """`sweep.archive_own_tree` for the tree of ENTRIES at OWN (a normalised real path); `{}` when none is."""
    mine = next((e for e in entries or [] if os.path.normcase(os.path.realpath(e["path"])) == own), None)
    return {} if mine is None else sweep.archive_own_tree(root, mine)


def one_stage_per_repo(target: str, payload=None):
    """`reap_worktrees` for TARGET's repository, unless another agent end's stage of it is running: then only
    TARGET's row and a skip row. TARGET's unpushed commits are pushed either way. The lock is tried once, so no run waits, and the kernel frees it when its
    holder is killed. The file sits beside the repo's cursor. No deadline: decision hang-stop."""
    path = cursor_path(_repo_of(target))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    try:
        with _log_lock(path, -math.inf):  # a deadline already past: one try
            return reap_worktrees(target, math.inf, payload)
    except LogWaitTimeout:
        root, own = _repo_of(target), os.path.normcase(os.path.realpath(target))
        return [{"path": target, "action": "keep", "reason": OWN_TREE_REASON, "buildDirsKept": OWN_TREE_REASON,
                 **archive_own(root, own, sweep.parse_worktree_list(root))},
                {"action": "keep", "reason": "skipped: another stage of this repo is running"}]


def reap_worktrees(target: str, deadline: float, payload=None):
    """Keep TARGET (the ending agent's own worktree and its build folders; a later agent end removes
    them once idle) and remove every other finished agent worktree (`sweep._is_agent_worktree`) of its
    repository, idle 30 minutes or more, that `sweep.decide_agent_end_worktree` clears. Each other
    tree it keeps gets a build pass when `build_keep` clears it. PAYLOAD is the SubagentStop
    payload: a tree whose agent it proves finished (`agent_finished`) may lose its host lock, and the
    processes it holds that carry the agent's marker are stopped (`stop_and_settle`) before the
    removal; any pid left alive keeps the tree. Returns one row for TARGET, one per
    other tree decided, plus one row when DEADLINE (a `time.monotonic` time) cut the stage short. A tree's row carries `buildDirs` (folders renamed)
    or `buildDirsKept` (why not)."""
    rows = [{"path": target, "action": "keep", "reason": OWN_TREE_REASON,
             "buildDirsKept": OWN_TREE_REASON}]
    root = _repo_of(target)
    entries = sweep.parse_worktree_list(root)
    if entries is None:
        return rows + [{"action": "keep", "reason": "unreadable-subject: the worktree list"}]
    own = os.path.normcase(os.path.realpath(target))
    queue = [e for e in entries if os.path.normcase(os.path.realpath(e["path"])) != own
             and sweep._is_agent_worktree(root, e["path"])]
    # The budget can cut a run short, so each run resumes past the last tree the previous run judged and kept: every
    # tree gets judged within a few runs, and the order changes no tree's keep-or-remove verdict.
    queue = resume_after_cursor(queue, read_cursor(root))
    last_kept = None  # newest tree judged that stays; a reaped tree is gone and cannot name the cursor
    sweep._LIVE_HEADS = {}  # one remote listing per remote for the whole stage
    stopped = stopped_agents()  # one read of the payload log for the stage
    written = None  # the cursor this run last wrote
    try:
        if queue:
            sweep.prime_pushed(root, queue)  # one push-state read for every tree's HEAD
        rows[0].update(archive_own(root, own, entries))
        for done, entry in enumerate(queue):
            if time.monotonic() > deadline:
                rows.append({"action": "keep", "reason": "budget: %d trees not reached" % (len(queue) - done)})
                break
            # Idle is read once, before `git status` in the decision can rewrite the index.
            entry = dict(entry, finished=entry.get("locked_reason") is not None
                         and agent_finished(payload, entry["path"], stopped))  # file reads: no index
            entry = dict(entry, idle=sweep.worktree_idle_seconds(entry["path"]))
            decision = sweep.decide_agent_end_worktree(root, entry, sweep.AGENT_END_IDLE_SECONDS)
            if decision["action"] == "reap" and decision.get("host_lock") and not host_is_session_root(decision):
                decision.update(action="keep", reason="unreadable-subject: the session's host")
                for field in ("stop_pids", "unlock"):
                    decision.pop(field, None)
            if decision["action"] == "reap" and decision.get("stop_pids"):
                # The unlock and its lock re-read come first: a failed one stops nothing.
                if not sweep.unlock_for_removal(root, entry["path"], decision):
                    decision.pop("stop_pids", None)
                    if decision["action"] == "reap":
                        decision.update(action="keep", reason="unreadable-subject: the unlock failed")
                else:
                    why = stop_and_settle(entry["path"], decision, deadline)
                    if why is not None:
                        decision["relocked"] = sweep.relock_worktree(root, entry["path"], decision)
                        decision.update(action="keep", reason=why)
                        decision.pop("unlock", None)
            if decision["action"] == "reap":
                sweep.remove_worktree(root, entry["path"], decision)
            elif time.monotonic() > deadline:
                decision["buildDirsKept"] = "budget"
            else:
                kept, cwds = build_keep(entry, entry["idle"], deadline)
                if kept:
                    decision["buildDirsKept"] = kept
                else:
                    decision["buildDirs"] = reap_build_dirs(entry["path"], cwds, deadline)
            rows.append(decision)
            if decision["action"] != "reap" or decision.get("error"):  # a failed removal leaves the tree on disk
                last_kept = _tree_key(entry["path"])
            # Written as the run goes, so a killed run resumes past its last kept tree. A run that kept no tree
            # leaves the old cursor: it still marks where to resume.
            if last_kept != written:
                write_cursor(root, last_kept)
                written = last_kept
    finally:
        sweep._LIVE_HEADS = None
    return rows


def handle(raw: str):
    try:
        payload = json.loads(raw)
    except Exception:
        return {"raw": raw, "target": None}
    if not isinstance(payload, dict):
        return {"raw": raw, "target": None}
    target = target_worktree(payload)
    record = {"raw": raw, "target": target}
    if not target:
        return record
    with sweep.shared_process_table():  # one batch cwd read for the whole run; a removal reads fresh
        reason, decisions = _decide(target, payload)
        for decision in decisions:
            if decision["action"] == "reap":
                decision["signalled"] = sweep.send_signal(decision["pid"])
        # claudePid: whether the harness sets CLAUDE_PID in a SubagentStop hook's env is not measured.
        record.update(reason=reason, decisions=decisions, claudePid=os.environ.get("CLAUDE_PID"))
        if reason is None:
            # No stage deadline: the stage ends when its queue is done (decision hang-stop).
            record["worktrees"] = one_stage_per_repo(target, payload)
    return record


def main() -> int:
    try:
        raw = sys.stdin.read()
    except Exception:
        raw = ""
    run = "%d-%d" % (os.getpid(), time.time_ns())
    log({"raw": raw, "run": run, "state": "started"})  # a run the hook timeout kills leaves this row
    try:
        log_tokens(raw)  # before the reap, so a run the hook timeout kills there still has its line
    except Exception:  # fail open: the line is lost, the reap and the hook's exit 0 are not
        pass
    try:
        record = handle(raw)
    except Exception as exc:
        record = {"raw": raw, "error": repr(exc)}
    log(dict(record, run=run, state="done"), replace_run=run)
    return 0


if __name__ == "__main__":
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main())
