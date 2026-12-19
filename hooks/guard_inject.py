"""The guard's prior-work block: it writes the hits of a prior-work search into a build spawn's prompt
(rule spawn-searches-existing-builds, decision of the same name).

This family refuses nothing. guard_handoff.audit_flag_clear_after_allow calls `inject(payload)` once judge() has let a call
through, and prints the rewrite it leaves in guard_core.CALL_INPUT. The words searched are those of the session's own
`bin/item-search --prior-work` run that backs the brief, never words picked from the brief.

Cost, only on an Agent or Task spawn of a role that must name prior work: one backward read of the transcript. A cold run
starts one process (bin/item-search, which starts its own) and writes one cache file and one lock file, which it removes.
A run in the last ten minutes with the same words starts no process and reads one file.
"""
# INSTALL_ID = "uninstalled"

import json
import os
import sys
import time

import cut_list
import guard_core
from guard_merge import _brief_text, prior_work_lines, spawn_role_of
from guard_shared_tree import session_id_of

MARK = "Prior-work hits, run by the guard (the spawner did not write this):"
STOP = "If a hit covers your task, stop and report it instead of building."
NO_HITS = "no hits for these words"
NOT_FINISHED = "search not finished: run bin/item-search --prior-work %s yourself"
CLOSEST_PREFIXES = ("closest step: ", "closest record: ")
SHOWN_HITS = 10
TIMEOUT_SECONDS = 90.0      # time-pinned-ok: a hang guard on one search and on the wait for it; a spawn passes past it
CACHE_SECONDS = 600         # time-pinned-ok: only how old a hit list a spawn may read; it stops and refuses nothing
LOCK_STALE_SECONDS = 120    # time-pinned-ok: frees a lock a killed hook left; above the timeout, so it has no live holder
WAIT_STEP_SECONDS = 0.1     # time-pinned-ok: only how often a waiting spawn looks for the other's result
CACHE_FOLDER = "prior-work-hits"   # in the git folder of the payload's cwd


def _search_claims():
    """lint/search_claims.py, the one home of the reader of a --prior-work run and of its printed lines."""
    lint = guard_core.lint_dir()
    if lint not in sys.path:
        sys.path.insert(0, lint)
    import search_claims
    return search_claims


def _backing_words(payload, prompt):
    """The words of the newest --prior-work run of this session (or of its agents) that backs the brief, as the spawn rule
    judges a named line (search_claims.prior_run_backs); () when there is none or the transcript cannot be read."""
    transcript = payload.get("transcript_path")
    if not isinstance(transcript, str) or not os.path.isfile(transcript):
        return ()
    search_claims = _search_claims()
    brief = _brief_text(prompt)
    named = " ".join(held for kind, held in prior_work_lines(prompt) if kind == "named")
    runs = []
    try:
        if not search_claims.prior_run_in_session(
                transcript, lambda found: search_claims.prior_run_backs(found[-1:], [brief], named),
                session_id_of(payload), runs):
            return ()
    except OSError:
        return ()
    return runs[-1].literal


def _report(out):
    """The block's lines for one run's output, or None when it is no finished --prior-work run. The hit lines are read by
    position, between the sources line and the total line, since each source prints a shape of its own."""
    search_claims = _search_claims()
    sources = search_claims.SOURCES_RE.findall(out)
    last = None
    for last in search_claims.ITEM_LAST_RE.finditer(out):
        pass
    lines = out.splitlines()
    start = next((i for i, line in enumerate(lines) if search_claims.SOURCES_RE.match(line)), None)
    if start is None or last is None:
        return None
    end = next((i for i in range(start + 1, len(lines))
                if lines[i].startswith(CLOSEST_PREFIXES) or search_claims.SOURCES_RE.match(lines[i])), len(lines))
    body = lines[start + 1:end]
    unknown = [line for line in body if line.startswith("unknown: ")]
    hits = [line for line in body if not line.startswith(("unknown: ", "unreadable: "))]
    del hits[-1:]   # the total line: _print_prior prints it right after the last hit
    searched, total = (int(number) for number in sources[-1])
    count = int(last.group("count"))
    report = ["sources searched: %d/%d" % (searched, total)] + unknown
    if searched < total:
        labels = search_claims.UNKNOWN_RE.findall("\n".join(unknown)) or ["a source"]
        report += ["list incomplete: %s was not read" % label.strip() for label in labels]
    shown = cut_list.render(hits, SHOWN_HITS)[:-1]
    report += shown
    if count > len(shown):
        report.append(cut_list.total_line(len(shown), count))
    report += [line for line in lines[end:] if line.startswith(CLOSEST_PREFIXES)]
    if not count:
        report.append(NO_HITS)
    return report


def _timeout():
    try:
        return float(os.environ.get("CLAUDE_PRIOR_HITS_TIMEOUT") or TIMEOUT_SECONDS)
    except ValueError:
        return TIMEOUT_SECONDS


def _run_search(words, cwd, timeout):
    """The output of one finished search of `words` in `cwd`, or None. The tool is the one beside the lint folder the
    guard reads, so it matches the reader above."""
    import subprocess
    import _nowindow  # the one home of a no-window child start
    tool = os.environ.get("CLAUDE_PRIOR_HITS_TOOL") or os.path.join(os.path.dirname(guard_core.lint_dir()), "bin", "item-search")
    try:
        done = _nowindow.run([sys.executable, tool, "--prior-work", *words], cwd=cwd, stdin=subprocess.DEVNULL,
                             capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    return done.stdout if done.returncode == 0 and _report(done.stdout) is not None else None


def _age(path):
    """Seconds since `path` was written; 0 when it cannot be read."""
    try:
        return time.time() - os.path.getmtime(path)
    except OSError:
        return 0


def _remove(path):
    """True when `path` was removed."""
    try:
        os.remove(path)
        return True
    except OSError:
        return False


def _cache_folder(cwd):
    """The cache folder in the git folder of `cwd`, made when absent; None with no git folder or one that cannot be written."""
    search_claims = _search_claims()
    git = search_claims._git_dir(search_claims._repo_of(cwd))
    if not git:
        return None
    folder = os.path.join(git, CACHE_FOLDER)
    try:
        os.makedirs(folder, exist_ok=True)
    except OSError:
        return None
    return folder


def _read_cache(path):
    """The saved output at `path`, or None when there is none, it is over CACHE_SECONDS old or it cannot be read."""
    try:
        if time.time() - os.path.getmtime(path) > CACHE_SECONDS:
            return None
        with open(path, encoding="utf-8") as handle:
            return str(json.load(handle)["out"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _write_cache(folder, path, out):
    """Drop the folder's old files, then write `out` to `path` whole, by a temporary file and a rename."""
    temp = "%s.%d.tmp" % (path, os.getpid())
    try:
        for name in os.listdir(folder):
            if name.endswith((".json", ".tmp")) and _age(os.path.join(folder, name)) > CACHE_SECONDS:
                _remove(os.path.join(folder, name))
        with open(temp, "w", encoding="utf-8") as handle:
            json.dump({"out": out}, handle)
        os.replace(temp, path)
    except OSError:
        _remove(temp)


def _search(words, cwd):
    """The output of a search of `words`, from the cache or from one run, or None when none finished. Spawns with the same
    words run it once: the first holds `<key>.lock`, and the others wait for its cache file."""
    import hashlib
    timeout = _timeout()
    folder = _cache_folder(cwd)
    if not folder:
        return _run_search(words, cwd, timeout)
    key = hashlib.sha1(" ".join(sorted(words)).encode("utf-8")).hexdigest()
    cache, lock = os.path.join(folder, key + ".json"), os.path.join(folder, key + ".lock")
    deadline = time.monotonic() + timeout
    while True:
        out = _read_cache(cache)
        if out is not None:
            return out
        try:
            os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            break
        except FileExistsError:
            if _age(lock) > LOCK_STALE_SECONDS and _remove(lock):
                continue
            if time.monotonic() >= deadline:
                return None
            time.sleep(WAIT_STEP_SECONDS)
        except OSError:
            return _run_search(words, cwd, timeout)
    try:
        out = _read_cache(cache)   # another spawn may have written it between the read above and the lock
        if out is None:
            out = _run_search(words, cwd, timeout)
            if out is not None:
                _write_cache(folder, cache, out)
        return out
    finally:
        _remove(lock)


def inject(payload) -> None:
    """Leave in guard_core.CALL_INPUT the spawn's prompt with the block after it, when `payload` is a spawn that must name
    prior work and a run of this session backs its brief. A prompt that already holds the block's first line gets no second
    one. A payload with no cwd names no repo, so no search runs. A search that does not finish still adds a block that says so."""
    from guard_rule9 import SPAWN_TOOLS  # lazy: a later family
    tool_input = payload.get("tool_input")
    if payload.get("tool_name") not in SPAWN_TOOLS or not isinstance(tool_input, dict):
        return
    prompt = tool_input.get("prompt")
    if not isinstance(prompt, str) or not prompt.strip() or MARK in (line.strip() for line in prompt.splitlines()):
        return
    role = spawn_role_of(tool_input)
    if role in guard_core.PRIOR_WORK_EXEMPT_ROLES:
        return
    from blind_brief import is_blind  # the one home of the blind tag
    if is_blind(prompt, role):
        return
    cwd = payload.get("cwd")
    if not isinstance(cwd, str) or not cwd:
        return
    words = _backing_words(payload, prompt)
    if not words:
        return
    out = _search(words, cwd)
    report = _report(out) if out is not None else None
    searched = " ".join(words)
    block = [MARK, "words searched: " + searched] + (report or [NOT_FINISHED % searched]) + [STOP]
    guard_core.CALL_INPUT["prompt"] = prompt + "\n\n" + "\n".join(block)
