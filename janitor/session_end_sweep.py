#!/usr/bin/env python3
"""At SessionEnd, runs janitor/sweep.py on the ending session's repository, to remove finished branches and worktrees. Always exits 0, so it never delays the end of the session.

Reads one JSON object on stdin (the SessionEnd hook payload: `cwd` is the ending session's own
working directory). Resolves the git repository that `cwd` sits in -- the PRIMARY checkout, not
a linked worktree's own path, see `git_reads.primary_checkout`'s own docstring for why that
distinction matters -- and runs `janitor/sweep.py <that root> --confirm --session-end` there. The
run judges branches and worktrees in that repository only, stops proven dead-rooted servers rooted in
that repository only, and skips the loose-process report. Other repositories' dead servers wait for
the daily job. Always exits 0.

FAILS OPEN, ON PURPOSE. This script's own job is to let the session end; it is never the thing
that decides whether a branch or a worktree is reapable. Every way this script itself can go
wrong -- unreadable stdin, a payload that is not the SessionEnd shape, a `cwd` that names no
directory or no repository, a missing janitor/sweep.py, a sweep call that raises or hangs -- is
caught here and answered by doing nothing and exiting 0. A hook that can refuse the end of a
session is worse than the leak it guards against.

FAILS OPEN IS NOT FAILS PERMISSIVE ON THE REAP DECISION ITSELF. This script never lowers the
bar `janitor/sweep.py` and `hooks/git_reads.py` already hold for what counts as reapable -- an
unreadable branch, worktree, or opt-out file still means KEEP, inside the sweep, exactly as it
does when the sweep runs by hand. "Fails open" here is about THIS SCRIPT's own exit code, never
about the sweep's keep-or-reap answer. The two directions are opposite on purpose: a hook that
cannot finish must let the session go; a sweep that cannot read its subject must leave it alone.

The sweep itself decides `--confirm`, because the owner chose an automatic sweep with a
per-repository opt-out (`.claude/janitor.json`). This hook adds no new judgment call: it locates
the one repository the ending session touched, and calls the same program a person would call
by hand.
"""
import json
import math
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.realpath(__file__))
REPO_ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO_ROOT, "hooks"))
import git_reads  # noqa: E402
try:
    import limits  # the one home of the fixed limits (hooks/limits.py)
except Exception:  # a hook never dies for a missing helper; with no rows, the budget is unreadable and no sweep runs
    limits = None
try:
    import proc_env  # the one home of the exec-environment tag read (hooks/proc_env.py)
except ImportError:  # a hook never dies for a missing helper; with no read, the reap stops nothing
    proc_env = None
try:
    import _nowindow  # the one home of a no-window child start (hooks/_nowindow.py)
except ImportError:  # a hook never dies for a missing helper (it lands a moment after the hook in an install)
    _nowindow = subprocess

# Overridable by environment, so a test fixture can point at a fake sweep without editing this file.
SWEEP_PATH = os.environ.get("JANITOR_SWEEP_PATH") or os.path.join(HERE, "sweep.py")

# NO environment seam for elapsed time, on purpose. A hook that deletes branches unattended must
# never let an inherited shell variable change its own timing: `elapsed_seconds` reaches `handle`
# only as an explicit argument (see `handle` and `main` below), which a test can pass directly by
# calling the function in-process. There is no name here for an environment to carry.


# The total-time cap `hooks/git_reads.py._git` keeps for this hook's reads (`reads_bounded` with no argument). A plain constant, not a read of the
# real file: IT MUST STAY IN SYNC BY HAND with `git_reads._git`'s `timeout=`. HookBudgetFitsUnderItsHostCeiling
# reads `git_reads._git`'s own source and goes red when the two drift apart. `hooks/swlshiv_precompaction.py` reads it as the cap on its
# SessionEnd pointer write.
GUARD_GIT_CALL_TIMEOUT_SECONDS = 10.0


# THE TIME THIS HOOK HAS. The app kills a SessionEnd hook at its own timeout, and no hook may raise that past
# the row `session-end-hook-timeout-most` of hooks/limits.json (the docs' 60 s). settings.json's SessionEnd
# entry carries that same number, and HookBudgetFitsUnderItsHostCeiling pins the two to the row. This module
# types no time of its own (decision `hang-stop`): its ceiling, the exit margin it keeps under the ceiling
# (row `session-end-exit-margin`, the shell and interpreter start and the exit that `elapsed_seconds` does not
# see) and the least sweep worth starting (row `session-end-min-useful-sweep`) are all read from the rows.
# The sweep gets the whole time that is left under the ceiling less the margin. A row that cannot be read
# leaves None, and a None leaves no sweep: the hook still exits 0 (module docstring above).
CEILING_ROW = "session-end-hook-timeout-most"
EXIT_MARGIN_ROW = "session-end-exit-margin"


def _row_seconds(row_id):
    """The value of limits row ROW_ID as a float, or None when it cannot be read (no `limits` module, a
    missing id, a malformed row or file)."""
    try:
        return float(limits.limit(row_id))
    except Exception:
        return None


def _row_budget():
    """The ceiling less the exit margin (`limits.hook_budget`), or None when either row cannot be read."""
    try:
        return limits.hook_budget(EXIT_MARGIN_ROW, CEILING_ROW)
    except Exception:
        return None


SESSION_END_CEILING_SECONDS = _row_seconds(CEILING_ROW)
SESSION_END_BUDGET_SECONDS = _row_budget()
MIN_USEFUL_SWEEP_SECONDS = _row_seconds(getattr(limits, "MIN_USEFUL_SWEEP_ROW", None))  # the id has one home, hooks/limits.py; no `limits` leaves no row and None


def seconds_left(elapsed_seconds):
    """Seconds of the hook's budget (the ceiling less the exit margin) left after `elapsed_seconds`, or None
    when the budget cannot be read. A negative answer is an overspent budget, and is not None."""
    if SESSION_END_BUDGET_SECONDS is None:
        return None
    return SESSION_END_BUDGET_SECONDS - elapsed_seconds


def remaining_sweep_timeout_seconds(elapsed_seconds):
    """How much of the sweep's own subprocess.run timeout to give it, given `elapsed_seconds`
    already spent since this hook started: everything the budget has left, with no cap of its own.
    Returns None when what is left does not clear MIN_USEFUL_SWEEP_SECONDS, or when either row cannot
    be read: the caller must not run the sweep at all in that case. A sweep the harness kills part way
    is worse than a sweep that never started.

    AN ELAPSED READING THIS FUNCTION CANNOT TRUST IS ALSO "TOO LITTLE TIME LEFT" (PR #84 review).
    Negative, non-finite (`nan`/`inf`), or otherwise non-numeric `elapsed_seconds` is refused the
    same way an elapsed_seconds so large it eats the whole ceiling is refused: this function
    hands out real time only when it can actually measure how much is left, never when handed a
    number it cannot make sense of. A caller that cannot supply a trustworthy elapsed reading
    gets the same answer as a caller that ran out of budget: None, sweep nothing."""
    if (
        not isinstance(elapsed_seconds, (int, float))
        or isinstance(elapsed_seconds, bool)
        or not math.isfinite(elapsed_seconds)
        or elapsed_seconds < 0
        or MIN_USEFUL_SWEEP_SECONDS is None
    ):
        return None
    remaining = seconds_left(elapsed_seconds)
    if remaining is None or remaining < MIN_USEFUL_SWEEP_SECONDS:
        return None
    return remaining


# THE SCRATCHPAD REAP (decision agent-end-reap-stops-what-a-finished-agent-left). A server a lane
# agent left behind sits in the session's scratchpad, parent init, holding the session's tag in its
# exec environment. It is stopped here, at session end, and not at agent end: the session and its
# agents share one scratchpad and no agent marker existed, so an agent-end reap would stop a live server
# of the session or of a sibling lane. Its own two reads (one `ps`, one cwd table) end at the time the
# hook has left, so the sweep below still gets what remains; any failed read keeps.


def _orphan_pids(timeout=None):
    """Pids whose parent is init, from ONE `ps` that ends at TIMEOUT seconds (None: no bound of its own),
    or [] when it could not answer."""
    try:
        answer = _nowindow.run(["ps", "-axo", "pid=,ppid="], capture_output=True, text=True,
                               timeout=timeout)
    except Exception:
        return []
    pids = []
    for line in answer.stdout.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[0].isdigit() and parts[1] == "1" and int(parts[0]) != 1:
            pids.append(int(parts[0]))
    return pids if answer.returncode == 0 else []


def reap_scratchpad(hook, left=None) -> None:
    """Stop each PPID-1 process that holds the payload's session tag and has its cwd inside the
    payload's `scratchpad_dir`. LEFT is the seconds the hook has left (None: no bound on its reads).
    No `scratchpad_dir`, no `session_id`, or any failed read: stop nothing. Never raises."""
    session, scratch = hook.get("session_id"), hook.get("scratchpad_dir")
    if proc_env is None or not isinstance(session, str) or not session \
            or not isinstance(scratch, str) or not scratch or sys.platform.startswith("win"):
        return
    try:
        import sweep  # lazy: only a session with a scratchpad pays the import
        root = os.path.realpath(scratch)
        if os.path.dirname(root) == root:
            return
        tagged = [pid for pid in _orphan_pids(left) if proc_env.holds_session_tag(pid, session) is True]   # None (unreadable) keeps the process
        if not tagged:
            return
        if sys.platform == "darwin":
            table = sweep._read_all_cwds_macos(timeout=left)
            cwds = {} if table is None else sweep._first_cwd_by_pid(table)
        else:
            cwds = {pid: sweep.process_cwd(pid) for pid in tagged}
        for pid in tagged:
            cwd = os.path.realpath(cwds[pid]) if cwds.get(pid) else None
            if cwd and (cwd == root or cwd.startswith(root + os.sep)):
                sweep.send_signal(pid)
    except Exception:
        return


def handle(hook, start=None, elapsed_seconds=None) -> None:
    """Run the sweep for the repository `hook` names, or do nothing. Never raises.

    `start` is the `time.monotonic()` reading this hook's own process began at; `main` passes
    the real one, taken before stdin is even read, so the elapsed time computed below counts the
    whole run, not just the part inside this function. A caller that omits it (direct unit-
    testing of this function, for example) gets one taken right here instead.

    `elapsed_seconds`, when given, is used INSTEAD of measuring `start`: an explicit argument a
    test can pass by calling this function in-process, never an environment variable a hook that
    is live on this machine would otherwise have to trust (PR #84 review: a test seam that
    production reads from the environment is a control surface, not a seam). `main` never passes
    it; only tests do."""
    if start is None:
        start = time.monotonic()
    if not isinstance(hook, dict):
        return
    if hook.get("hook_event_name") != "SessionEnd":
        return
    reap_scratchpad(hook, seconds_left(time.monotonic() - start))  # before the repo checks: it needs no repository
    cwd = hook.get("cwd")
    if not isinstance(cwd, str) or not cwd or not os.path.isdir(cwd):
        return

    # `git_reads.primary_checkout` resolves `cwd` to the PRIMARY checkout, never a linked worktree's
    # own path. Sweeping a linked worktree path directly would be wrong two ways at once: the
    # linked worktree's `.claude/janitor.json` may not be the one the repository's owner set,
    # and `janitor/sweep.py`'s own "never touch the primary checkout" exclusion compares against
    # the root IT was given -- pass it a worktree path and the primary checkout stops being
    # excluded, and could itself be evaluated as a removable worktree entry. See
    # `janitor/sweep.py`'s discovery docstring for the same reasoning applied to `--discover`.
    try:
        root = git_reads.primary_checkout(cwd)
    except Exception:
        root = None
    if not root:
        return  # unreadable, or cwd names no repository at all: nothing to sweep

    if not os.path.isfile(SWEEP_PATH):
        return  # the sweep this checkout ships is missing; nothing runs, nothing is denied

    if elapsed_seconds is None:
        elapsed_seconds = time.monotonic() - start
    sweep_timeout = remaining_sweep_timeout_seconds(elapsed_seconds)
    if sweep_timeout is None:
        # too little of this hook's own budget is left: a sweep the harness kills part way
        # through is worse than a sweep that never started (module docstring above)
        return

    try:
        _nowindow.run(
            [sys.executable, SWEEP_PATH, root, "--confirm", "--session-end",
             "--deadline-seconds", str(sweep_timeout)],  # the only run with a deadline
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            timeout=sweep_timeout,  # nothing reads the sweep's output; a pipe would outlive a kill on Windows
        )
    except Exception:
        # Covers subprocess.TimeoutExpired (the sweep hung) and every other way the call could
        # fail (the interpreter vanished, the sweep raised past its own top level, ...). A
        # nonzero return code from a sweep that ran and finished is ALSO ignored here on
        # purpose: this hook reports nothing back to the transcript either way, the same as
        # every other silent Stop/SessionStart hook in settings.json.
        pass


def main() -> None:
    start = time.monotonic()
    try:
        raw = sys.stdin.read()
    except Exception:
        return
    try:
        hook = json.loads(raw)
    except Exception:
        return
    try:
        handle(hook, start)
    except Exception:
        return


if __name__ == "__main__":
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    try:
        with git_reads.reads_bounded():  # the total-time cap on each read, which this hook's budget is sized on
            main()
    except Exception:
        pass
    sys.exit(0)
