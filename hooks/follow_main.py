#!/usr/bin/env python3
"""The main follower: each checkout that <config dir>/follow-main.txt lists follows its origin/main (decision
follow-main-checkouts, which holds the triggers, the cost and the limits).

`start` runs at a local session's startup or resume, and hooks/stale_install.py calls `prompt` at a prompt. Each starts
one detached `run`. A prompt reads files only: no git start, no network call (decision stale-install-cost).

`run`, under one lock per machine, does this for each listed checkout: it fetches origin main, moves a build worktree in
the user's cache folder to that commit, moves the checkout forward when clean_forward.py may, and runs the build
worktree's `tools/after-main <sha> --into <checkout>`. The checkout's own state never stops the build. An
"after-main: held " line of that script names a folder it left alone.

The list and the state are per machine. No list, or an empty one, means nothing to do and nothing said. Heavy imports
are inside the functions, so a machine with no list pays one failed open.
"""
import json
import os
import sys
import time

from shared_names import config_dir, is_cloud, user_cache_folder

LIST_NAME = "follow-main.txt"
STATE_NAME = "follow-main-state.json"
SEEN_NAME = "follow-main-seen"
LOCK_NAME = "follow-main.lock"
UNRECORDED_NAME = "unrecorded"  # in the cache folder, so it can be written when the config folder cannot
SEEN_KEEP = 100  # one line per session and result printed
CAUSE_MAX = 300  # time-pinned-ok: a length that only changes how much of a cause a person reads
HELD_PREFIX = "after-main: held "
FAIL_PREFIX = "after-main: FAIL"
PREFIX = "claude-settings: main follower: "


def listed():
    """The checkout paths as the list file writes them, or [] with no file."""
    try:
        with open(os.path.join(config_dir(), LIST_NAME), encoding="utf-8") as handle:
            return [line.strip() for line in handle if line.strip()]
    except FileNotFoundError:
        return []


def top_of(path):
    """The folder a list line names: `~` and a relative line are read against home, whatever folder a hook runs in."""
    return os.path.join(os.path.expanduser("~"), os.path.expanduser(path))


def _cache():
    return os.path.join(user_cache_folder(), "claude-settings", "follow-main")


def _unrecorded():
    """Why the last run could not write its state, or None."""
    try:
        with open(os.path.join(_cache(), UNRECORDED_NAME), encoding="utf-8") as handle:
            return handle.read().strip()
    except OSError:
        return None


def load_state():
    """({path: entry}, readable). A missing file is an empty, readable state."""
    try:
        with open(os.path.join(config_dir(), STATE_NAME), encoding="utf-8") as handle:
            state = json.load(handle)
        if isinstance(state, dict) and all(isinstance(entry, dict) for entry in state.values()):
            return state, True
    except FileNotFoundError:
        return {}, True
    except (OSError, ValueError):
        pass
    return {}, False


def _write(name, text):
    import file_lock
    path = os.path.join(config_dir(), name)
    temp = "%s.%d" % (path, os.getpid())
    with open(temp, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    try:
        file_lock.replace_file(temp, path)
    except OSError:
        os.remove(temp)
        raise


def _one_line(text):
    return " ".join(str(text).split())[:CAUSE_MAX]


def spawn():
    import _nowindow
    _nowindow.spawn_detached([sys.executable, os.path.abspath(__file__), "run"], cwd=os.path.expanduser("~"))


# ------------------------------------------------------------------ the prompt

def _seen():
    try:
        with open(os.path.join(config_dir(), SEEN_NAME), encoding="utf-8") as handle:
            return handle.read().splitlines()
    except FileNotFoundError:
        return []


def prompt(payload):
    """The lines for one local prompt: each result or bad list line this session has not had, once. Starts a runner when
    a listed checkout's origin/main names a commit the state has not acted on; after a run that could not be recorded,
    once per session and commit."""
    paths = listed()
    if not paths:
        return []
    import git_reads
    from clean_forward import REF  # the one home of the ref a checkout follows
    state, readable = load_state()
    session = _one_line(payload.get("session_id") or "")
    found, moved = [], []  # found: (mark, line); moved: "path commit"
    unrecorded = _unrecorded()
    if unrecorded is not None:
        found.append(("unrecorded", "%s cannot be written (%s)"
                      % (os.path.join(config_dir(), STATE_NAME), unrecorded)))
    elif not readable:
        found.append(("state", "%s cannot be read; the next run writes it again"
                      % os.path.join(config_dir(), STATE_NAME)))
    for path in paths:
        top = top_of(path)
        if not os.path.exists(os.path.join(top, ".git")):
            found.append(("bad %s" % path, "%s in %s is not a git checkout" % (path, LIST_NAME)))
            continue
        entry = state.get(path, {})
        tip = git_reads.ref_from_files(top, REF)
        if tip is not None and tip != entry.get("commit"):
            moved.append("%s %s" % (path, tip))
        if entry.get("result") in ("held", "failed"):
            log = " (log %s)" % entry["log"] if entry.get("log") else ""
            found.append(("%s %s" % (entry.get("since"), path), "%s at %s: %s: %s%s" % (
                path, str(entry.get("commit"))[:7], entry["result"], entry.get("cause"), log)))
    if not found:
        if moved:
            spawn()
        return []
    seen = _seen()
    lines, new = [], []
    for mark, line in found:
        key = "%s\t%s" % (session, mark)
        if key not in seen:
            new.append(key)
            lines.append(PREFIX + line)
    if moved and unrecorded is not None:
        # The state will not stop the next prompt from starting a runner, so this mark does.
        key = "%s\trun %s" % (session, " ".join(moved))
        if key in seen:
            moved = []
        else:
            new.append(key)
    if new:
        try:
            _write(SEEN_NAME, "".join(key + "\n" for key in (seen + new)[-SEEN_KEEP:]))
        except OSError:
            if unrecorded is not None:
                moved = []  # no mark can be kept, so no runner: it would start at every prompt
    if moved:
        spawn()
    return lines


# ------------------------------------------------------------------ the runner

class Failed(Exception):
    """A step of one checkout's run failed; the text is the cause."""


def _git(where, *args, env=None):
    """The finished git command, or raises Failed. A stopped or unstartable git is named."""
    import git_reads
    why = []
    done = git_reads._git(where, *args, env=env, why=why)
    if done is None:
        raise Failed("git %s did not run: %s" % (args[0], why[0] if why else "unknown"))
    return done


def _git_out(where, *args):
    done = _git(where, *args)
    if done.returncode != 0:
        lines = done.stderr.strip().splitlines()
        raise Failed("git %s failed: %s" % (args[0], lines[-1] if lines else "exit %d" % done.returncode))
    return done.stdout.strip()


def _fetch(top):
    import git_reads
    from clean_forward import REF
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never")

    def once():
        done = _git(top, "fetch", "--quiet", "origin", "+refs/heads/main:" + REF, env=env)
        return done.returncode, done.stderr

    code, said = git_reads.retry_lock_loss(("fetch",), once, where=top)
    if code != 0:
        lines = said.strip().splitlines()
        named = [line for line in lines if line.startswith("fatal:")]
        raise Failed("fetch of origin main failed: %s" % (named or lines[::-1] or ["exit %d" % code])[0])


def _build_tree(top, tree, sha):
    """Moves the build worktree to `sha`, making it when missing or broken. It is this follower's own, so a forced
    checkout loses nothing; the build's untracked outputs stay as its cache."""
    if os.path.exists(os.path.join(tree, ".git")):
        if _git(tree, "checkout", "--quiet", "--force", "--detach", sha).returncode == 0:
            return
    if os.path.isdir(tree):
        import shutil
        shutil.rmtree(tree)
    # --force: a removed cache folder leaves the worktree registered.
    _git_out(top, "worktree", "add", "--quiet", "--force", "--detach", tree, sha)


def _move(top, sha):
    """Fast-forwards a checkout on main when clean_forward.py may. -> why it does not hold `sha`, or None."""
    import clean_forward

    def holds():
        return _git(top, "merge-base", "--is-ancestor", sha, "HEAD").returncode == 0

    head = _git(top, "symbolic-ref", "--quiet", "--short", "HEAD")
    branch = head.stdout.strip() if head.returncode == 0 else None
    if branch != "main":  # clean_forward moves any branch behind main; a listed checkout moves only on main
        if holds():
            return None
        return "detached HEAD" if branch is None else "branch %s, not main" % branch
    text = clean_forward.forward({"cwd": top, "session_id": "", "transcript_path": None}, prompt=False)
    if holds():
        return None
    _, marker, reason = (text or "").partition("not fast-forwarded: ")
    if marker:
        return reason
    # clean_forward says nothing for this.
    return "branch main has commits origin/main lacks, or did not read"


def _follow(path, sha_holder, log):
    """One checkout's run. -> (result, cause). `sha_holder` takes the commit as soon as it is known."""
    import _nowindow
    from clean_forward import REF
    top = top_of(path)
    _fetch(top)
    sha = sha_holder["commit"] = _git_out(top, "rev-parse", "--verify", REF + "^{commit}")
    tree = log[:-len(".log")]
    _build_tree(top, tree, sha)
    hold = _move(top, sha)
    hang = _nowindow.hang_seconds_default()
    with open(log, "w", encoding="utf-8") as handle:
        sha_holder["log"] = log
        code, stopped = _nowindow.run_logged(
            [os.path.join(tree, "tools", "after-main"), sha, "--into", top], handle, hang=hang, cwd=tree)
    with open(log, encoding="utf-8", errors="replace") as handle:
        lines = [line.rstrip() for line in handle if line.strip()]
    held = [line[len(HELD_PREFIX):] for line in lines if line.startswith(HELD_PREFIX)]
    if hold:
        held.insert(0, "checkout not moved: " + hold)
    if stopped:
        return "failed", "; ".join(["after-main was stopped on a hang: %s %d s" % (stopped, hang)] + held)
    if code != 0:
        named = ([line for line in lines if line.startswith(FAIL_PREFIX)]
                 or [line for line in lines if not line.startswith(HELD_PREFIX)])
        return "failed", "; ".join([(named or ["after-main exit %d" % code])[-1]] + held)
    if held:
        return "held", "; ".join(held)
    return "done", ""


def _entry(path, before):
    """The state entry of one checkout after its run. `since` marks a run of held or failed results with one cause, so a
    session prints it once; a success ends it."""
    import hashlib
    import git_reads
    from clean_forward import REF
    cache = _cache()
    name = "%s-%s" % (os.path.basename(os.path.normpath(path)), hashlib.sha256(path.encode("utf-8")).hexdigest()[:8])
    log = os.path.join(cache, name + ".log")
    got = {}
    try:
        os.makedirs(cache, exist_ok=True)
        result, cause = _follow(path, got, log)
    except Exception as error:  # every failure is recorded, never silent
        result, cause = "failed", str(error)
        # The log holds after-main's output when that ran, else the cause.
        if "log" not in got:
            try:
                with open(log, "w", encoding="utf-8") as handle:
                    handle.write(cause + "\n")
                got["log"] = log
            except OSError:
                pass
    # The commit a prompt compares with, also when the fetch failed: one failure starts no runner at every prompt.
    commit = got.get("commit") or git_reads.ref_from_files(top_of(path), REF)
    entry = {"commit": commit, "result": result, "time": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    if result != "done":
        cause = _one_line(cause)
        same = before.get("result") == result and before.get("cause") == cause
        entry.update(cause=cause, log=got.get("log", ""), since=before.get("since") if same else time.time_ns())
    return entry


def run():
    paths = listed()
    if not paths:
        return
    import file_lock
    marker = os.path.join(_cache(), UNRECORDED_NAME)
    try:
        lock = file_lock.try_lock(os.path.join(config_dir(), LOCK_NAME))
        if lock is None:
            return  # a runner is at work
        try:
            before, _ = load_state()
            state = {path: _entry(path, before.get(path, {})) for path in paths
                     if os.path.exists(os.path.join(top_of(path), ".git"))}
            _write(STATE_NAME, json.dumps(state, indent=1) + "\n")
        finally:
            os.close(lock)
    except OSError as error:  # a detached runner has no reader: the next prompt tells it
        os.makedirs(_cache(), exist_ok=True)
        with open(marker, "w", encoding="utf-8") as handle:
            handle.write(_one_line(error) + "\n")
        raise
    if os.path.exists(marker):
        os.remove(marker)


def main(argv):
    try:
        if is_cloud():
            return 0
        if argv == ["run"]:
            run()
        elif argv == ["start"]:
            sys.stdin.buffer.read()  # the payload is not needed; drain it so the caller's write never blocks
            if listed():
                spawn()
    except Exception as error:  # advisory: a start never fails for it
        print(PREFIX + "not run (%s)" % _one_line(error))
    return 0


if __name__ == "__main__":
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch
    utf8_streams.force_utf8_streams()
    sys.exit(main(sys.argv[1:]))
