#!/usr/bin/env python3
"""After the shell ready command `gh pr ready <N>` (Bash or PowerShell), or an `mcp__github__update_pull_request` call with `draft` false, waits for CI on that PR head. Then wakes the session with one line: green, red, cancelled or unknown, with the names of failing jobs. After `merge <N> --confirm` it watches the push run of the commit the merge put on main, and wakes only when the merge tool's verdict on that run needs a person (see Merge watch).

PostToolUse hook for the Bash and PowerShell tools and for the GitHub MCP `update_pull_request` tool,
registered with `asyncRewake: true`. Two calls start a watch: `gh pr ready <N>`, and an MCP `update_pull_request`
with `draft` false (the cloud's ready route, since `gh pr ready` gets 403 in cloud; route pr-ready-gh-cli-cloud;
decision ci-wait-reads-run-status, The CI wake-up). The MCP call names its PR by `owner`, `repo` and `pullNumber` in tool_input.
A call with `draft` absent or true starts none. Each `gh pr ready` in a command gets its own watch, in this one
process. A push command starts none; the merge that lands on main starts the merge watch below. Per PR it reads the head once. It lists that head's runs until a run settles the
wait (`settled`), waits on it, lists once more at once for a late run, and prints one line. The checkout the hook runs
in decides what settles: when its .github/workflows files define the rollup job (`all-jobs-passed`, merge.py ROLLUP_JOB;
a local file read, no GitHub call), a run settles the wait when it is red, still going, or completed with that job
passed. A skipped draft run, a run whose rollup job is skipped or absent (a draft-era run, or a ready run that lacks
it), and a green run of another workflow settle nothing, so green never comes from them. When the checkout defines no
such job, or has no workflows folder, any run that ran settles the wait and the verdict reads from the run conclusions:

    CI <green|red|cancelled> on <sha7>: <failing job names>
    CI unknown on <sha7 or PR>: <reason>        (also "still running" at the deadline)

A job of the run that has failed ends the wait at the poll that shows it, while the run goes on: the line is then red,
and names the failed jobs known so far. A red line is followed by up to MAX_DETAIL lines: the failing lines of the
first failed job's log (merge.py `failing_log_lines`, each cut to DETAIL_WIDTH characters, timestamp and colour codes
removed), or one `log unread: <reason>` line when that log could not be read or holds no failing line.
Then it exits 2 once, which wakes the session. A repo with no active workflow, whose PR adds no
.github/workflows file, has no CI to wait for, so it wakes with `CI none on <sha7>: no active workflow`. The
Stop check closes its CI wait on that line from the transcript (stall_watch `open_ci_wait`), and makes one `gh` read of
the PR's state only when a numbered wait is left open with a check-in not yet fired (stall_watch `stop`). A workflow
list with stderr output reads unknown, and the watch runs. It prints nothing and exits 0 when no watch starts, for a
draft or when another watcher already holds every PR it would watch. Any error exits 2 with an unknown
line, never 1. It lists runs, and reads a run's status and jobs (one `gh` child per poll; API requests per poll unmeasured), 30 s apart for the first 4 minutes, then at
gaps that grow to 120 s (`pauses`). One extra list comes at once after the first judged run, to catch a
run that shows late (debt ci-wake-lists-runs-once). It never loops on a red run. Cost: no more status reads than that
schedule, plus one job-log read per watch, made only for a red wake (the first failed job's log).

Merge watch. `merge <N> --confirm` (the one recogniser is stall_watch `ci_events`) starts a watch of the merge's own push
run. It reads the PR once, by REST: a PR that is not MERGED, or has no merge commit, starts no watch and makes no run read.
A checkout with no workflow file starts none either (a local read). The merge commit's sha holds one per-sha lock, so a
second watcher on it exits at once. It lists that commit's runs with the ready watch's poll schedule and deadline, and
ends when every push run of the commit has completed (a failed job in a run that goes on ends nothing: the merge tool
reads no verdict from an incomplete run). The rollup job (`all-jobs-passed`) is skipped on a push, so `settled` never ends
this watch. It then calls the merge tool's `main_run_verdict` in this process and exits 2 with its
line (`main run <sha9>: <outcome>. <detail>`) for every outcome but green, no verdict, carried and superseded, which exit
0 with no output. An unknown that says a run is still going (the judged run, its covering run when a newer push cancelled
it, or the run before it) is read again on the `pauses` schedule until the deadline; any other unknown wakes at once.
The deadline wakes `main run <sha9>: unknown`. Cost: one REST read of the PR, the run list (on the
`pauses` schedule until a push run shows, then once more at once), one status read and one view per push run, then the
verdict's own reads (merge.py `main_run_verdict`), made once, and again on each pause while a run it reads is still going
(at most one per pause up to the deadline: 8 at 30 s, then gaps growing to 120 s, about 35 reads in 3300 s). It reads no
job log itself. The process is the one a ready watch is.

Seams: CI_WAKE_DEADLINE, the watch budget in seconds (default DEFAULT_DEADLINE, under the hook
timeout in settings.json). CI_WAKE_LOCK_DIR, the folder of the per-PR lock files.
The cancelled-twin rule is merge.py's `Host.judge_runs`, loaded through guard_merge.merge_module.

The Stop-side read (`head_state`, for lint/report_guard.py after a push): one read of a pushed head's CI state,
in a Stop hook that is already running. It starts no watch, timer or process of its own. Cost per head: at most 2
gh processes (the open PR of the branch, then the head's runs), plus 1 more when the run list is empty (the
workflow list), plus 1 local process to name a short head on main. The path-filter read, paid only when the run list
is empty, adds 2 git processes plus 1 per workflow file read, and stops at the first workflow that runs. A PR read that
lags the push adds 1 git process, to read the pushed head direct.
Budget: HEAD_READ seconds for each read, HEAD_TOTAL for all of a Stop's push reads. The review-record check of the
same Stop spends its own budget (REVIEW_CHECK_BUDGET in lint/report_guard.py), and the report_guard Stop entry in
settings.json times out at 600 s. The seam is `Budget(total, per_read, clock)`: a test passes a clock it controls, so the budget is
proved without real time.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.realpath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

# The sibling modules (guard_core, guard_env, guard_merge, _nowindow) load inside main() and gh(), so a
# failed import ends in an unknown line, never a traceback and exit 1.

MCP_READY_TOOL = "mcp__github__update_pull_request"   # the cloud's ready route: draft false marks a PR ready
# The word every shell ready call carries, as written (`gh pr ready`). The hook's own check, ready_call and
# the `if` filters on its Bash and PowerShell rows in settings.json (`Bash(*ready*)`) all read it, so a call
# the hook acts on is a call the filter starts it for.
READY_WORD = "ready"
# The word every `merge <N> --confirm` call carries, as the filter reads it. The `if` filters on the Bash and PowerShell
# rows (`Bash(*confirm*)`) and the hook's own text check read it. That the call is a merge is stall_watch `ci_events`' reading.
CONFIRM_WORD = "confirm"
# merge.py main_run_verdict words an unknown that a run still going causes `run N (attempt A) is still <status>, so ...`
# (the judged run, or the run before it); a covering run's line repeats those words. A refused read says none of it.
RUN_STILL_GOING = re.compile(r"\bis still \S+, so\b")
DEFAULT_DEADLINE = 3300   # seconds; the hook timeout in settings.json is 3600
STATUS_PAUSE = 30         # seconds between two reads in the first BACKOFF_FLAT seconds, and before a retry
BACKOFF_FLAT = 240        # seconds the gap stays STATUS_PAUSE
BACKOFF_CAP = 120         # seconds, the longest gap
READ_TIMEOUT = 60         # seconds for each gh read
POLL_FIELDS = "status,jobs"   # one poll: the status, and the jobs that show a failure while the run goes on
MAX_DETAIL = 12           # failing lines after a red line
DETAIL_WIDTH = 200        # characters of one failing line
ANSI = re.compile(r"\x1b\[[0-9;]*m")
HEAD_READ = 8             # seconds for each read of head_state
HEAD_TOTAL = 20           # seconds for the push reads of one Stop only; the Stop entry in settings.json times out at 600 s
MAIN_BRANCHES = ("main", "master")   # a push here has no PR to read: the head's runs are read direct
RUN_FIELDS = "databaseId,name,status,conclusion,workflowName,headSha,event"
GOOD = ("success", "skipped", "neutral")
REPO_FLAGS = ("-R", "--repo")
PR_URL = re.compile(r"^https?://([^/]+)/([^/]+/[^/]+)/pull/(\d+)")
# A word-internal apostrophe (don't) opens no quote. Masked here, so split_segments does not read it as one.
APOSTROPHE = re.compile(r"(?<=[A-Za-z])'(?=[A-Za-z])")
HELD = []   # open lock files, kept until the process ends: the OS drops the locks then, kill included


NO_CI_LINE = "CI none on %s: no active workflow"   # CI_VERDICT in stall_watch closes the Stop wait on it


class Unknown(Exception):
    """A read that could not run. The message is the reason."""


class NoPR(Exception):
    """The number names no pull request: no watch, not an unknown."""


def emit(lines):
    if not lines:
        return 0
    try:
        # A line may hold line breaks (a red wake and its failing lines): each part is one output line.
        sys.stderr.buffer.write("".join(" ".join(part.split())[:300] + "\n" for x in lines for part in x.split("\n")).encode("utf-8", "replace"))
        sys.stderr.buffer.flush()
    except Exception:
        pass
    return 2


def gh(args, cwd, timeout=READ_TIMEOUT):
    """-> (rc, stdout, stderr). gh is found with shutil.which: a list-form call of a bare "gh"
    misses a .cmd launcher on Windows. A timeout kills gh and never waits on its pipes."""
    try:
        import _nowindow  # the one home of a no-window child start
    except ImportError:  # a hook never dies for a missing helper (it lands a moment after the hook in an install)
        _nowindow = subprocess
    exe = shutil.which("gh")
    if exe is None:
        raise Unknown("gh is not on PATH")
    try:
        p = _nowindow.Popen([exe, *args], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, cwd=cwd)
        out, err = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        p.kill()
        raise Unknown("gh %s timed out" % " ".join(args[:2]))
    except OSError as e:
        raise Unknown("gh %s failed: %s" % (" ".join(args[:2]), type(e).__name__))
    return p.returncode, out.decode("utf-8", "replace"), err.decode("utf-8", "replace")


def gh_json(args, cwd, gone="", timeout=READ_TIMEOUT):
    """-> the JSON gh prints. gone: text in a failed read's output that means the PR does not exist (NoPR).
    timeout: seconds for the one gh read; swlshiv_precompaction's goal-order reminder passes a short one."""
    rc, out, err = gh(args, cwd, timeout)
    if rc != 0:
        if gone and gone in (out + err).lower():
            raise NoPR()
        raise Unknown("gh %s exited %d: %s" % (" ".join(args[:2]), rc, (err or out).strip()))
    try:
        return json.loads(out)
    except ValueError:
        raise Unknown("gh %s printed non-JSON" % " ".join(args[:2]))


def pauses():
    """The one schedule of the watch's reads and lists: STATUS_PAUSE gaps through BACKOFF_FLAT seconds,
    then each gap grows by STATUS_PAUSE up to BACKOFF_CAP, and never shrinks."""
    for _ in range(BACKOFF_FLAT // STATUS_PAUSE):
        yield STATUS_PAUSE
    gap = STATUS_PAUSE
    while True:
        gap = min(BACKOFF_CAP, gap + STATUS_PAUSE)
        yield gap


def watch_run(run_id, cwd, deadline, repo="", early=True):
    """Read `gh run view <id> --json status,jobs` until the status is `completed`, a job has failed (unless early is
    false), or the deadline passes. -> True when a job failed while the run still goes (the wake need not wait for the
    run's end), else None.
    Reads follow `pauses`, and the last pause ends at the deadline. No `gh run watch` (decision ci-wait-reads-run-status). A failed or non-JSON read
    gets one retry after the pause (never past the deadline); a second failure raises Unknown."""
    def read():
        args = ["run", "view", str(run_id), *(["-R", repo] if repo else []), "--json", POLL_FIELDS]
        try:
            return gh_json(args, cwd)
        except Unknown:
            time.sleep(max(0, min(STATUS_PAUSE, deadline - time.monotonic())))
            if deadline - time.monotonic() <= 0:
                raise
            return gh_json(args, cwd)
    gaps = pauses()
    while deadline - time.monotonic() > 0:  # at or past the deadline: no read, no pause
        got = read()
        if got.get("status") == "completed":
            return
        if early and any(j.get("conclusion") == "failure" for j in got.get("jobs") or []):
            return True
        left = deadline - time.monotonic()
        gap = next(gaps)
        if left <= gap:  # the last pause is clamped to the deadline, and the wait ends there
            time.sleep(max(0, left))
            return
        time.sleep(gap)


def ready_call(rest, env_repo=""):
    """-> (selector, repo) for the args of a `gh pr ready` call, else None. The repo is the -R or
    --repo value (`-R o/r`, `-Ro/r`, `-R=o/r`, `--repo o/r`, `--repo=o/r`), else env_repo (GH_REPO)."""
    if rest[:2] != ["pr", READY_WORD] or any(a in ("--undo", "-h", "--help") for a in rest):
        return None
    pos, repo, i = [], env_repo, 2
    while i < len(rest):
        a = rest[i]
        if a in REPO_FLAGS and i + 1 < len(rest):
            repo, i = rest[i + 1], i + 1
        elif a.startswith("--repo="):
            repo = a[7:]
        elif a.startswith("-R") and not a.startswith("--"):
            repo = a[2:].lstrip("=")
        elif not a.startswith("-"):
            pos.append(a)
        i += 1
    return (pos[0] if pos else ""), repo


def exported_repo(tokens):
    """The GH_REPO a segment sets for the shell, "" when it clears it, None when it leaves it alone:
    `export GH_REPO=o/r` (an empty value clears), `unset GH_REPO` (bash), `$env:GH_REPO = o/r` or
    `${env:GH_REPO} = o/r` (PowerShell, any case), `Remove-Item Env:GH_REPO` or `ri` (clears). The
    hook reads text only, so a value it cannot expand (`$var`, `$null`, `$(...)`, a backtick) names
    no repo: "" too, and the folder's repo is used."""
    def value(v):
        return "" if "$" in v or "`" in v else v
    if tokens[:1] == ["export"]:
        vals = [t[8:] for t in tokens[1:] if t.startswith("GH_REPO=")]
        return value(vals[-1]) if vals else None
    if tokens[:1] == ["unset"]:
        return "" if "GH_REPO" in tokens[1:] else None
    if tokens[:1] and tokens[0].lower() in ("remove-item", "ri"):
        return "" if any(re.match(r"env:\\?gh_repo$", t, re.I) for t in tokens[1:]) else None
    m = tokens and re.match(r"\$(?:env:gh_repo|\{env:gh_repo\})(=.*)?$", tokens[0], re.I)
    if m:
        if m.group(1):
            return value(m.group(1)[1:])
        if tokens[1:2] == ["="]:
            return value(tokens[2]) if len(tokens) > 2 else ""
    return None


def prefix_repo(tokens, exported=""):
    """The GH_REPO a gh call's own `GH_REPO=o/r` prefix sets (the last one wins), else `exported`, the GH_REPO an earlier
    segment set. `tokens` is the whole segment, prefix and command word included."""
    from guard_core import resolve_command
    env = [t[8:] for t in tokens[:resolve_command(tokens) or 0] if t.startswith("GH_REPO=")]
    return env[-1] if env else exported


def triggers(command, powershell):
    """-> [(selector, repo)], one per `gh pr ready` in the command. Reads the text only. A heredoc
    body, quoted text and text after `#` is no command (split_segments drops comments and keeps
    quotes whole); a lone apostrophe in a word opens no quote. A lone `&` ends a command too
    (guard_env's quote-aware split); the `&` of `2>&1` leaves the call whole."""
    import guard_core
    from guard_core import segment_tokens
    from guard_env import _ampersand_split
    from guard_merge import gh_call_of
    guard_core.POWERSHELL_CALL[0] = powershell
    text = APOSTROPHE.sub("\x01", guard_core.strip_heredoc_bodies(command))
    found = []
    exported = ""   # GH_REPO set earlier in the command text, for every later gh call
    for segment in (p for s in guard_core.split_segments(text) for p in _ampersand_split(s)):
        rest = gh_call_of(segment)
        tokens = segment_tokens(segment) or []
        call = None
        if rest is not None:
            call = ready_call(rest, prefix_repo(tokens, exported))
        else:
            new = exported_repo(tokens)
            exported = exported if new is None else new
        if call:
            found.append(call)
    return found


def mcp_ready_calls(tool_input):
    """-> [(selector, repo)] for a GitHub MCP update_pull_request call that marks a PR ready, else [].
    Only `draft` false is a ready call: an absent or true `draft` starts none. The PR is the owner, repo
    and pullNumber of tool_input, in the same form `gh pr ready <N> --repo <owner>/<repo>` gives
    (guard.py reads the same keys). A call that names no PR starts none."""
    if not isinstance(tool_input, dict) or tool_input.get("draft") is not False:
        return []
    owner, repo, number = tool_input.get("owner"), tool_input.get("repo"), tool_input.get("pullNumber")
    if not (isinstance(owner, str) and owner and isinstance(repo, str) and repo):
        return []
    if isinstance(number, bool) or not (isinstance(number, int) or (isinstance(number, str) and number.isdigit())):
        return []
    return [(str(number), "%s/%s" % (owner, repo))]


def lock_pr(pr, lock_dir):
    """Take the one lock of this PR for the life of the process. False when another watcher holds it."""
    return lock_key(str(pr.get("url") or pr["number"]), lock_dir)


def lock_key(name, lock_dir):
    """Take the lock file named for `name` (a PR's url, or a merge's repo and sha) for the life of the process. False when another watcher holds it."""
    key = re.sub(r"[^A-Za-z0-9._-]+", "_", name)
    os.makedirs(lock_dir, exist_ok=True)
    fd = os.open(os.path.join(lock_dir, key + ".lock"), os.O_CREAT | os.O_RDWR)
    try:
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        os.close(fd)
        return False
    HELD.append(fd)
    return True


def judged_red(runs):
    """True when judge_runs finds a red run among `runs`. An unloadable merge tool judges nothing red."""
    from guard_merge import merge_module
    merge = merge_module()
    return merge is not None and bool(judge(merge, runs)[0])


def early_red(run):
    """True for a run that goes on (not completed) with a job that has failed: red already."""
    return run.get("status") != "completed" and any(j.get("conclusion") == "failure" for j in run.get("jobs") or [])


def judge(merge, runs):
    """-> (red, pending) as judge_runs gives them, with a run that goes on and has a failed job judged red, not pending."""
    red, pending = merge.Host.judge_runs([dict(r, status="completed", conclusion="failure") if early_red(r) else r for r in runs])
    for r in runs:
        # judge_runs keeps one run per name, the newest. A failed run that a newer run of its name hides (one still going)
        # must stay red: a green line would claim the failed job passed.
        newest = next(x for x in runs if x["name"] == r["name"])
        if early_red(r) and newest.get("status") != "completed" \
                and not any(t.startswith("workflow %s: " % r["name"]) for t in red):
            red.append("workflow %s: failure" % r["name"])
    return red, pending


def checkout_root(cwd):
    """The nearest folder at or above `cwd` that holds `.git` (a folder, or the file of a worktree), or `cwd` itself when no
    folder above it does. The walk stops at that folder: a parent checkout above it is never read. File reads only."""
    start = os.path.abspath(cwd or os.getcwd())
    here = start
    while True:
        if os.path.exists(os.path.join(here, ".git")):
            return here
        parent = os.path.dirname(here)
        if parent == here:
            return start
        here = parent


def defines_job(cwd, name):
    """True when a workflow file under the checkout root of `cwd` (checkout_root) in .github/workflows defines a job called `name` (its key under `jobs:`, or its
    `name:` property), or when that cannot be told (an unreadable folder or file): the stricter rule then holds. False
    for a checkout with no such folder, or with files that define no such job. A local read, no GitHub call. A line
    scan, stdlib only: lint/workflow_steps.py is the repo's step parser, but a hook imports nothing from lint/. A key
    counts only at the job indent under a column-0 `jobs:` line, so a comment, a string or a script body holding the
    name matches nothing."""
    folder = os.path.join(checkout_root(cwd), ".github", "workflows")
    try:
        names = sorted(n for n in os.listdir(folder) if n.endswith((".yml", ".yaml")))
    except FileNotFoundError:
        return False
    except OSError:
        return True
    for n in names:
        try:
            with open(os.path.join(folder, n), encoding="utf-8") as f:
                text = f.read()
        except (OSError, UnicodeError):
            return True
        if job_named(text, name):
            return True
    return False


def job_named(text, name):
    """True when the workflow `text` has a job keyed `name`, or a job with a `name: <name>` property (see defines_job)."""
    text = text.lstrip("\ufeff")   # a UTF-8 BOM would hide the first column-0 key
    in_jobs, job_indent, body_indent = False, None, None
    key = re.compile(r"""^(\s+)(["']?)%s\2\s*:\s*(#.*)?$""" % re.escape(name))
    prop = re.compile(r"""^\s+name\s*:\s*(["']?)%s\1\s*(#.*)?$""" % re.escape(name))
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(line) - len(line.lstrip(" "))
        if indent == 0:
            in_jobs = bool(re.match(r"jobs\s*:\s*(#.*)?$", line))
            job_indent = body_indent = None
            continue
        if not in_jobs:
            continue
        if job_indent is None:
            job_indent = indent
        if indent == job_indent:
            body_indent = None
            if key.match(line):
                return True
        elif indent > job_indent:
            if body_indent is None:
                body_indent = indent
            if indent == body_indent and prop.match(line):
                return True
    return False


def settled(runs, cwd=None):
    """True when `runs` may end the wait: a run is red (a failed job included), a run is still going (an unknown line, never
    green), or a completed run has its rollup job (merge.py ROLLUP_JOB, the one home of the name) passed. A head whose runs
    are all draft-era (a checks run whose rollup job is skipped or absent, a green run of another workflow) is none of these:
    the real run is still to come, so the wait keeps listing. That holds only when the checkout at `cwd` defines the rollup
    job (defines_job): a checkout with no such job, or no workflows folder, settles on any run that ran, and verdict reads the
    run conclusions. An unloadable merge tool settles at once: verdict raises Unknown."""
    from guard_merge import merge_module
    merge = merge_module()
    if merge is None:
        return True
    from required_check import REQUIRED_CHECK   # a sibling loads inside the function, as guard_merge does
    rollup = getattr(merge, "ROLLUP_JOB", None)
    if not defines_job(cwd, rollup or REQUIRED_CHECK):
        return bool(runs)
    red, pending = judge(merge, runs)
    return bool(red or pending) or any(
        r.get("status") == "completed" and any(j.get("name") == rollup and j.get("conclusion") == "success" for j in r.get("jobs") or [])
        for r in runs)


def push_done(runs, cwd=None):
    """True when every push run of a merge commit has completed. A failed job in a run that goes on does not end it: the
    merge tool reads no verdict from a run that is not complete. Never `settled`: the rollup job is skipped on a push, so
    no push run has it passed."""
    return bool(runs) and all(r.get("status") == "completed" for r in runs)


def wait_for(sha, cwd, deadline, repo="", push=False):
    """List the head's runs, watch each one (not a cancelled twin), then read each with its jobs.
    A run that ends skipped is no run: the draft PR's run skips, and the run of `gh pr ready`
    comes after it. While no run that ran is judged, list again, `pauses` apart; the last
    pause ends at the deadline, with one list there. After the first run that ran is judged,
    list once more at once, even when the deadline has passed, and judge any run not yet read there, then
    return. The re-list past the deadline may add one list call plus one view per new run. A run still going at the re-list reads as pending, so Unknown. The runs come back
    newest first, as judge_runs reads them: the re-list's runs go ahead of the runs read before,
    so a newer run of a name outranks the older one. A refused re-list list or view returns the runs already
    judged only when they judge red: a red run stays red. Otherwise it raises Unknown, as a refused first
    list does, since the unread list could hold a red or a running run (rule verification-report-unknown-reads). A run that first shows after the re-list is not judged (debt ci-wake-lists-runs-once).
    Runs that `settled` does not accept (draft-era runs only) end no wait and start no at-once re-list: the lists follow `pauses`,
    each run is viewed once, and the deadline ends in Unknown. The rollup job's name is merge.py ROLLUP_JOB, read from the runs' own jobs; whether the
    checkout defines it is read from its workflow files (`defines_job`): no GitHub read.
    push: the sha is a merge commit on main (watch_merge). A run that ends skipped is a run there (a push-skip run: the merge
    tool judges it `no verdict`), and `push_done` ends the wait in place of `settled`. The deadline then ends in Unknown."""
    extra = ["-R", repo] if repo else []
    list_args = ["run", "list", "--commit", sha, "--limit", "100", *extra, "--json", RUN_FIELDS]
    gaps = pauses()
    seen, viewed, relisted, failed_early = set(), [], False, False
    while True:
        try:
            listed = gh_json(list_args, cwd)
        except Unknown:
            if viewed and judged_red(viewed):
                return viewed   # the at-once re-list failed: a red run stays red, whatever the list hid
            raise   # no run judged yet, or the judged runs are not red: a green line would claim the unread list passed
        skipped = () if push else ("skipped",)
        runs = [r for r in listed if r["conclusion"] not in skipped]
        live = {r["name"] for r in runs if r["conclusion"] != "cancelled"}
        fresh = [r for r in runs if r["databaseId"] not in seen
                 and not (r["conclusion"] == "cancelled" and r["name"] in live)]   # a cancelled twin: judge_runs reads the run that ran
        for r in fresh:
            if failed_early:
                break   # a job failed in a run that goes on: no other run is waited on, each is only read once below
            failed_early = bool(watch_run(r["databaseId"], cwd, deadline, repo, early=not push))
        try:
            got = [gh_json(["run", "view", str(r["databaseId"]), *extra, "--json", "databaseId,name,status,conclusion,jobs"], cwd)
                   for r in fresh]
        except Unknown:
            if viewed and judged_red(viewed):
                return viewed   # a refused view in a later list: a red run stays red, as for a refused list
            raise   # a first-list view, or judged runs that are not red: unread runs could be red or running
        seen.update(r["databaseId"] for r in fresh)
        ran = [r for r in got if r.get("conclusion") not in skipped]   # it ended skipped: no run
        viewed = ran + viewed   # newest first: gh lists newest first, and a later list shows newer runs
        done = push_done if push else settled
        if ran and not relisted and done(viewed, cwd):
            relisted = True
            continue   # the first settled run: list once more at once for a later one, even at the deadline
        if viewed and done(viewed, cwd):
            return viewed
        left = deadline - time.monotonic()
        if left <= 0:
            # a viewed run left unsettled: on a defining checkout only, or for a push, a run still going
            raise Unknown("the push run is still going" if push and viewed else "no run with a passed rollup job yet" if viewed else "no run yet")
        time.sleep(min(next(gaps), left))


def verdict(sha, runs):
    from guard_merge import merge_module
    merge = merge_module()
    if merge is None:
        raise Unknown("the merge tool (judge_runs) could not be loaded")
    early = any(early_red(r) for r in runs)
    red, pending = judge(merge, runs)
    if pending and not early:   # a red run stays red, whatever else still runs
        raise Unknown("still running: " + ", ".join(pending))
    if not red:
        return "CI green on %s: no failing jobs" % sha[:7]
    names, cancelled = [], True
    for text in red:
        run = next((r for r in sorted(runs, key=lambda x: not early_red(x)) if text.startswith("workflow %s: " % r["name"])), None)   # a failed run before the newer run of its name that hides it
        if run is None:
            names.append(text)
            cancelled = False
            continue
        cancelled = cancelled and run["conclusion"] == "cancelled"
        failed_now = early_red(run)   # its other jobs still run: only the failed ones are red so far
        jobs = [j["name"] for j in run.get("jobs") or []
                if (j.get("conclusion") == "failure" if failed_now else j.get("conclusion") not in GOOD)]
        names.extend(jobs or ["workflow " + run["name"]])
    return "CI %s on %s: %s" % ("cancelled" if cancelled else "red", sha[:7], ", ".join(dict.fromkeys(names)))


def first_failed_job(runs, rollup=None):
    """-> (name, job id) of the first failed job of the runs, newest run first, else None. The rollup job (merge.py
    ROLLUP_JOB, passed as `rollup`) is skipped: it logs only its own verdict."""
    for run in runs:
        for j in run.get("jobs") or []:
            if j.get("conclusion") == "failure" and j.get("name") != rollup:
                return j.get("name") or "?", j.get("databaseId") or j.get("id")
    return None


def unlogged_cause(runs, rollup=None):
    """-> the `log unread` line for a red run with no failed job: the first job that ended badly (timed_out and the like) with
    its conclusion, else the first red run's own conclusion (startup_failure), else a plain no-failed-job line."""
    for run in runs:
        for j in run.get("jobs") or []:
            if j.get("conclusion") not in GOOD + (None, "failure", "cancelled") and j.get("name") != rollup:
                return "log unread: job %s concluded %s" % (j.get("name") or "?", j["conclusion"])
    for run in runs:
        if run.get("status") == "completed" and run.get("conclusion") not in GOOD:
            return "log unread: workflow %s concluded %s, with no failed job" % (run.get("name") or "?", run.get("conclusion"))
    return "log unread: no failed job in the run"


def detail_lines(runs, cwd, repo):
    """-> the lines after a red line: the failing lines of the first failed job's log, else one `log unread: <reason>`
    line. This is the watch's one log read. A refused or empty read is unknown, never clear. The lines come from
    merge.py `failing_log_lines`, the one home of the log reader, with timestamp and colour codes removed."""
    from guard_merge import merge_module
    merge = merge_module()
    rollup = getattr(merge, "ROLLUP_JOB", None) if merge is not None else None
    job = first_failed_job(runs, rollup)
    if job is None:
        return [unlogged_cause(runs, rollup)]
    name, job_id = job
    slug, tail = repo_route(repo)
    try:
        rc, out, err = gh(["api", "-X", "GET", "repos/%s/actions/jobs/%s/logs" % (slug, job_id), *tail], cwd)
        if rc != 0:
            return ["log unread: reading the log of job %s failed: %s" % (name, (err or out).strip() or "gh exited %d" % rc)]
        if merge is None:
            return ["log unread: the merge tool (failing_log_lines) could not be loaded"]
        lines = []
        for raw, _parsed in merge.failing_log_lines(out, detail=True):
            text = ANSI.sub("", merge.LOG_PREFIX.sub("", raw, count=1)).strip()
            if text:
                lines.append(text[:DETAIL_WIDTH])
    except Unknown as e:
        return ["log unread: %s" % e]
    return lines[:MAX_DETAIL] or ["log unread: the log of job %s has no failing line" % name]


def no_workflows(cwd, repo, timeout=READ_TIMEOUT):
    """True only when `gh workflow list` reads cleanly and shows no active workflow: no CI, so no
    watch. gh 2.89.0 prints 0 bytes and exits 0 for a repo with no workflow, never "[]", so empty output
    with exit 0 and nothing on stderr counts as none. A failed, non-JSON or noisy read is unknown, not
    "no workflows" (the watch runs)."""
    try:
        rc, out, err = gh(["workflow", "list", *(["-R", repo] if repo else []), "--json", "id"], cwd, timeout)
        return rc == 0 and (not out.strip() and not err.strip() or bool(out.strip()) and json.loads(out) == [])
    except (Unknown, ValueError):
        return False


def repo_route(repo):
    """-> (slug, gh api tail) for a repo of the form [HOST/]OWNER/REPO, else gh fills {owner}/{repo} from the folder."""
    parts = repo.split("/") if repo else []
    host, slug = (parts[0], "/".join(parts[1:])) if len(parts) == 3 else ("", repo or "{owner}/{repo}")
    return slug, (["--hostname", host] if host else [])


def adds_workflow(pr, repo, cwd):
    """True when the PR's own files touch .github/workflows, or the file list cannot be read in full: the PR's head
    has CI that the default branch's workflow list does not show. One page of 100 files; a full page may hide it."""
    slug, tail = repo_route(repo)
    try:
        files = gh_json(["api", "--method", "GET", "repos/%s/pulls/%s/files" % (slug, pr["number"]), "-F", "per_page=100", *tail], cwd)
    except (Unknown, NoPR):
        return True
    return not isinstance(files, list) or len(files) >= 100 or any(
        str(f.get("filename", "")).startswith(".github/workflows/") for f in files if isinstance(f, dict))


def pr_state(p):
    """A REST pull request's state: OPEN, CLOSED or MERGED. The list endpoint has `merged_at` only, so either marks a
    merge. The one home of that reading: pr_fields and swlshiv_precompaction's goal read call it."""
    return "MERGED" if p.get("merged") or p.get("merged_at") else p["state"].upper()


def pr_fields(p, merge=False):
    """A REST pull request as the dict the watch reads: number, isDraft, headRefName, headRefOid, state
    (OPEN, CLOSED, MERGED) and url. merge adds mergeCommitSha: the commit a merge put on the base branch, else None."""
    out = {"number": p["number"], "isDraft": bool(p.get("draft")), "headRefName": p["head"]["ref"],
           "headRefOid": p["head"]["sha"], "url": p["html_url"], "state": pr_state(p)}
    if merge:
        out["mergeCommitSha"] = p.get("merge_commit_sha")
    return out


def current_branch(cwd, timeout=READ_TIMEOUT):
    """The folder's branch, for `gh pr ready` with no selector and for a push of `HEAD` (lint/report_guard.py, which
    passes a timeout from its Budget). A detached HEAD names none."""
    try:
        import _nowindow
    except ImportError:
        _nowindow = subprocess
    exe = shutil.which("git")  # a bare "git" misses a .cmd launcher on Windows, as for gh
    if exe is None:
        raise Unknown("git branch read failed: git is not on PATH")
    try:
        p = _nowindow.run([exe, "symbolic-ref", "--short", "-q", "HEAD"], cwd=cwd, stdin=subprocess.DEVNULL,
                          capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise Unknown("git branch read failed: %s" % type(e).__name__)
    if p.returncode != 0 or not p.stdout.strip():
        raise Unknown("no branch is checked out")
    return p.stdout.strip()


def read_pr(selector, repo, cwd, merge=False, timeout=READ_TIMEOUT):
    """The PR a `gh pr ready` selector names, by REST: `gh pr view` is GraphQL, which the cloud proxy (route
    graphql-gh-api-cloud) refuses. selector: a number, a PR url, a branch, or "" for the folder's branch. repo is
    [HOST/]OWNER/REPO, else gh fills {owner}/{repo} from the folder. NoPR when none is found."""
    m = PR_URL.match(selector)
    if m:
        repo, selector = repo_of_url(selector), m.group(3)
    slug, tail = repo_route(repo)
    base = "repos/%s/pulls" % slug
    if selector[:1] == "#" and selector[1:].isdigit():
        selector = selector[1:]   # `gh pr ready "#12"` names PR 12, as gh reads it
    if selector.isdigit():
        return pr_fields(gh_json(["api", base + "/" + selector, *tail], cwd, gone="http 404", timeout=timeout), merge)
    head = selector or current_branch(cwd)
    if ":" not in head:
        head = slug.split("/")[0] + ":" + head
    # Fields, not a query string: a `&` in an argument is a command separator to cmd.exe behind a .cmd
    # launcher. -F fills a {owner} placeholder inside its value; -f does not.
    found = gh_json(["api", "-X", "GET", base, "-F", "head=" + head, "-f", "state=open", *tail], cwd, timeout=timeout)
    if not found:
        raise NoPR()
    return pr_fields(found[0], merge)


def repo_of_url(url):
    """The `[HOST/]OWNER/REPO` of a pull request url, for -R; "" when the url names none."""
    m = PR_URL.match(url or "")
    return "" if m is None else m.group(2) if m.group(1) == "github.com" else m.group(1) + "/" + m.group(2)


class Budget:
    """The time one Stop may spend on gh reads: `per_read` seconds for each, `total` for all, counted on `clock`
    (default time.monotonic). A test passes a clock it moves by hand. `next_timeout` is the timeout of the next
    read; it raises Unknown once the total is spent, so a spent budget is an unknown read, never green."""

    def __init__(self, total=HEAD_TOTAL, per_read=HEAD_READ, clock=time.monotonic):
        self.total, self.per_read, self.clock = total, per_read, clock
        self.end = clock() + total

    def next_timeout(self):
        left = self.end - self.clock()
        if left <= 0:
            raise Unknown("the %g s read budget is spent" % self.total)
        return min(self.per_read, left)


def git_out(args, cwd, timeout, what):
    """-> (returncode, stdout) of one local git read in the folder, the one home of the Stop-side git reads. Not
    git_reads._git: that one has a fixed 10 s timeout and returns None on failure, and these reads need the Budget's
    timeout and a raised Unknown. A raised Unknown when the read itself failed (the tool is missing, timed out or could not start); `what` names the
    read in that message."""
    try:
        import _nowindow
    except ImportError:
        _nowindow = subprocess
    exe = shutil.which("git")
    if exe is None:
        raise Unknown("git read of %s failed: git is not on PATH" % what)
    try:
        p = _nowindow.run([exe, *args], cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                          timeout=timeout)
    except subprocess.TimeoutExpired:
        raise Unknown("git read of %s timed out" % what)
    except OSError as e:
        raise Unknown("git read of %s failed: %s" % (what, type(e).__name__))
    return p.returncode, p.stdout


def commit_read(ref, cwd, timeout=HEAD_READ):
    """The full commit hash `ref` names in the folder, "" when the read ran and no ref names a commit, and a raised
    Unknown when the read itself failed (the tool is missing, timed out or could not start)."""
    code, out = git_out(["rev-parse", "--verify", "-q", ref + "^{commit}"], cwd, timeout, ref)
    out = out.strip()
    return out if code == 0 and re.fullmatch(r"[0-9a-f]{40}", out) else ""


def commit_of(ref, cwd, timeout=HEAD_READ):
    """The full commit hash `ref` names in the folder, or "" when the tool is missing, fails, or names no commit."""
    try:
        return commit_read(ref, cwd, timeout)
    except Unknown:
        return ""


WORKFLOW_DIR = ".github/workflows"
NO_PUSH_EVENTS = ("workflow_dispatch", "schedule")   # events that start no run for a push


def _glob_regex(pattern):
    """A workflow path-filter pattern as a regex, per GitHub's filter pattern cheat sheet: `*` is zero or more
    characters but `/`, `**` is zero or more of any character (`**/` also matches no folder, but only at the pattern
    start or after a `/`), `?` and `+` are zero or one and one or more of the character before them, `[...]` is one
    listed letter, digit or range, and `\\` escapes the next character. Raises _Unparsed for a form whose meaning is unsure (a `?` or `+` after no plain character, an
    open or odd bracket, a trailing `\\`), so the run stays due rather than a guessed reading dropping it."""
    parts, quantifiable, i = [], False, 0
    while i < len(pattern):
        c = pattern[i]
        if pattern.startswith("**/", i) and (i == 0 or pattern[i - 1] == "/"):
            parts.append("(?:.*/)?")
            quantifiable, i = False, i + 3
        elif pattern.startswith("**", i):
            parts.append(".*")
            quantifiable, i = False, i + 2
        elif c == "*":
            parts.append("[^/]*")
            quantifiable, i = False, i + 1
        elif c in "?+":
            if not quantifiable:
                raise _Unparsed(pattern)
            parts[-1] = "(?:%s)%s" % (parts[-1], c)
            quantifiable, i = False, i + 1
        elif c == "[":
            j = pattern.find("]", i)
            if j < 0 or not re.fullmatch(r"(?:[a-z]-[a-z]|[A-Z]-[A-Z]|[0-9]-[0-9]|[A-Za-z0-9])+", pattern[i + 1:j]):
                raise _Unparsed(pattern)
            parts.append(pattern[i:j + 1])
            quantifiable, i = False, j + 1
        elif c == "\\":
            if i + 1 == len(pattern):
                raise _Unparsed(pattern)
            parts.append(re.escape(pattern[i + 1]))
            quantifiable, i = True, i + 2
        else:
            parts.append(re.escape(c))
            quantifiable, i = True, i + 1
    try:
        return re.compile("".join(parts) + r"\Z")
    except re.error:
        raise _Unparsed(pattern) from None


def _path_passes(path, patterns):
    """True when a filter's pattern list lets `path` through: the last pattern that matches decides, and `!` negates."""
    passed = False
    for pattern in patterns:
        negated = pattern.startswith("!")
        if _glob_regex(pattern[1:] if negated else pattern).match(path):
            passed = not negated
    return passed


def _unquote(word):
    word = word.strip()
    return word[1:-1] if len(word) > 1 and word[0] == word[-1] and word[0] in "'\"" else word


def _outside_quotes(raw):
    """-> (index, char) of each character of a workflow line that no quoted string holds. A quote opens only where a
    value starts (after a space, `[`, `{`, `,` or the line start), so a lone apostrophe inside a word is text. Not
    actions/ci-alarm/clear_rule.py's `strip_comment`: that one reads a lone apostrophe as a quote, and hooks/ stays
    stdlib-only and loads in the Stop hook. The quote characters themselves are not yielded."""
    quote = None
    for i, ch in enumerate(raw):
        before = raw[i - 1] if i else " "
        if quote:
            if ch == quote and not (quote == '"' and before == "\\"):
                quote = None
        elif ch in "'\"" and before in " \t[{,":
            quote = ch
        else:
            yield i, ch


def _strip_comment(raw):
    """A workflow line without its comment: a `#` at a line start or after a space ends the line, unless a quoted
    string holds it (see `_outside_quotes`)."""
    for i, ch in _outside_quotes(raw):
        if ch == "#" and (i == 0 or raw[i - 1] in " \t"):
            return raw[:i].rstrip()
    return raw.rstrip()


def _split_flow(text):
    """The items of a flow list's inner text, split at each comma no quoted string holds."""
    items, start = [], 0
    for i, ch in _outside_quotes(text):
        if ch == ",":
            items.append(text[start:i])
            start = i + 1
    items.append(text[start:])
    return [w for w in items if w.strip()]


def _scalar(word):
    """One filter pattern as written, quoted or plain. Raises _Unparsed for a plain scalar this reader cannot read
    exactly: a block scalar (`|`, `>`), an anchor (`&a`) or an alias (`*a`), which YAML resolves elsewhere, a tag
    (`!x`), and a null spelling (`null`, `Null`, `NULL`, `~`). A plain scalar cannot start with `*` in YAML, so any such
    start is read as an alias. A quoted empty string raises too: an empty pattern matches no file, so a filter of it
    would read as "no run" where GitHub reads no filter or an unsure one. A quoted tag-like or null-like word is a
    string, so it is read as written."""
    word = word.strip()
    if word[:1] in ("'", '"'):
        text = _unquote(word)
        if not text:
            raise _Unparsed(word)
        return text
    if word[:1] in ("|", ">", "&", "*", "!") or word in ("null", "Null", "NULL", "~"):
        raise _Unparsed(word)
    return word


def _workflow_lines(text):
    """-> [(indent, content)] of a workflow's non-blank lines, comments dropped (see `_strip_comment`)."""
    lines = []
    for raw in text.splitlines():
        content = _strip_comment(raw)
        if content.strip():
            lines.append((len(content) - len(content.lstrip()), content.strip()))
    return lines


class _Unparsed(Exception):
    """A filter form this reader does not parse: the run stays due."""


def _filter_list(block, key):
    """The patterns of `key:` in a push block's lines ([(indent, content)]), or None when the key is absent. Reads a
    flow list (`[a, b]`, on one line or spread over lines), a lone scalar and a block list (`- a`). Raises _Unparsed
    for a flow list that never closes, a block list item with its value on the next line, a line under the key that
    is no list item, a key that yields no item (its items all commented out, an empty flow list, or the next key follows it),
    and a scalar `_scalar` does not read. A list item is `-` then a space or a tab."""
    for n, (indent, content) in enumerate(block):
        head, colon, rest = content.partition(":")
        if head.strip() != key or not colon:
            continue
        rest = rest.strip()
        if rest.startswith("["):
            text, later = rest, iter(block[n + 1:])
            while not text.endswith("]"):
                nxt = next(later, None)
                if nxt is None:
                    raise _Unparsed(key)
                text += " " + nxt[1]
            flow = [_scalar(w) for w in _split_flow(text[1:-1])]
            if not flow:
                raise _Unparsed(key)
            return flow
        if rest:
            return [_scalar(rest)]
        items = []
        for deeper, line in block[n + 1:]:
            is_item = line[0] == "-" and line[1:2] in ("", " ", "\t")
            if deeper < indent or (deeper == indent and not is_item):
                break
            if line == "-" or deeper > indent and not is_item:
                raise _Unparsed(key)
            if is_item:
                items.append(_scalar(line[1:]))
        if not items:
            raise _Unparsed(key)
        return items
    return None


def workflow_runs_for(text, files):
    """False only when a workflow's `on:` block reads cleanly and no push of `files` starts a run of it: it has no
    event but workflow_dispatch and schedule, or its push event carries a `paths` or `paths-ignore` filter that every
    file fails. A form this reader does not parse (a flow map, a key it does not know, an unsure filter pattern) reads
    True, so a run stays due.
    Stdlib only: CI and the Stop hook have no YAML parser."""
    lines = _workflow_lines(text)
    start = next((n for n, (i, c) in enumerate(lines) if i == 0 and re.match(r"""["']?on["']?\s*:""", c)), None)
    if start is None:
        return True
    inline = lines[start][1].partition(":")[2].strip()
    if inline:
        words = set(re.findall(r"[\w-]+", inline))
        return inline.startswith("{") or bool(words - set(NO_PUSH_EVENTS))
    body = []
    for indent, content in lines[start + 1:]:
        if indent == 0:
            break
        body.append((indent, content))
    if not body:
        return True
    base = body[0][0]
    if body[0][1].startswith("- "):
        return _sequence_runs(body, base)
    events, push_block, in_push = [], [], False
    for indent, content in body:
        if indent == base and not content.startswith("- "):
            name, _, rest = content.partition(":")
            events.append(_unquote(name))
            in_push = _unquote(name) == "push"
            if in_push and rest.strip():
                return True
        elif in_push:
            push_block.append((indent, content))
    if any(e not in NO_PUSH_EVENTS and e != "push" for e in events):
        return True
    if "push" not in events:
        return False
    try:
        paths, ignore = _filter_list(push_block, "paths"), _filter_list(push_block, "paths-ignore")
        if (paths is None) == (ignore is None):
            return True
        if paths is not None:
            return any(_path_passes(f, paths) for f in files)
        return any(not _path_passes(f, ignore) for f in files)
    except _Unparsed:
        return True


def _sequence_runs(body, base):
    """An `on:` block written as a block sequence (`- push`): False only when every item is a plain event name and
    none starts a run for a push. An item it cannot read, a line that is no item, or a deeper line reads True."""
    events = []
    for indent, content in body:
        name = _unquote(content[2:]) if indent == base and content.startswith("- ") else ""
        if not re.fullmatch(r"[\w-]+", name):
            return True
        events.append(name)
    return any(e not in NO_PUSH_EVENTS for e in events)


def push_may_start_run(full, old, cwd, budget):
    """False only when the workflow files at the pushed head all read cleanly and none can start a run for the files
    the push changed (`old..full`): a push no path filter matches starts no run, so none is due. Any read that fails,
    no workflow file, or a push with no `old` head (a new branch) reads True, so a run stays due. Cost: 2 git
    processes plus 1 per workflow file read; the reads stop at the first workflow that runs."""
    if not old:
        return True
    try:
        code, out = git_out(["diff", "--name-only", "--no-renames", "-z", old, full], cwd, budget.next_timeout(), "the push's files")
        files = [f for f in out.split("\0") if f]
        if code != 0:
            return True
        code, out = git_out(["ls-tree", "--name-only", "--full-tree", "-z", full, WORKFLOW_DIR + "/"], cwd, budget.next_timeout(),
                            "the workflow files")
        names = [n for n in out.split("\0") if n.endswith((".yml", ".yaml"))]
        if code != 0 or not names:
            return True
        for name in names:
            code, text = git_out(["show", "%s:%s" % (full, name)], cwd, budget.next_timeout(), name)
            if code != 0 or workflow_runs_for(text, files):
                return True
        return False
    except Unknown:
        return True


def head_state(sha, branch, cwd, budget=None, old=None):
    """-> (state, detail) for a head pushed to `branch`; sha may be short. One read, no wait. old is the head the
    remote held before the push (the push's ref line), or None.
    state: "none" (no CI to wait for: no open PR, a draft PR, a head the PR has moved past, a repo with no
    workflows, read once when the run list is empty, or a push no workflow path filter matches), "green",
    "pending" (a run has not ended, or a ready PR has no run yet), "red" (a run ended not green), or "unknown"
    (a read failed or ran out of budget). A push to main reads the head's runs direct. A ready PR's runs drop
    skipped ones as `wait_for` does, then judge_runs judges the rest (the cancelled-twin rule is its own)."""
    budget = budget or Budget()
    try:
        full, main = sha, branch in MAIN_BRANCHES
        if main:
            full = commit_of(sha, cwd, budget.next_timeout()) or sha
        else:
            try:
                pr = read_pr(branch, "", cwd, timeout=budget.next_timeout())
            except NoPR:
                return "none", "no open PR"
            if pr.get("isDraft"):
                return "none", "draft PR"
            if pr["headRefOid"].startswith(sha):
                full = pr["headRefOid"]
            elif old and pr["headRefOid"].startswith(old):
                # The PR read lags the push: it still names the head before it, so the pushed head is read direct.
                full = commit_of(sha, cwd, budget.next_timeout()) or sha
            else:
                return "none", "the PR head has moved past %s" % sha[:7]
        args = ["run", "list", "--commit", full, "--limit", "100", "--json", RUN_FIELDS]
        runs = [r for r in gh_json(args, cwd, timeout=budget.next_timeout()) if r["conclusion"] != "skipped"]
        if not runs:
            # No run is listed: either the repo has no CI (nothing to wait for) or the run has not started.
            if no_workflows(cwd, "", budget.next_timeout()):
                return "none", "the repo has no workflows"
            if not push_may_start_run(full, old, cwd, budget):
                return "none", "no workflow path filter matches the push"
            return ("unknown", "no run is listed for a push to %s" % branch) if main else ("pending", "no run yet")
        from guard_merge import merge_module
        merge = merge_module()
        if merge is None:
            raise Unknown("the merge tool (judge_runs) could not be loaded")
        red, pending = merge.Host.judge_runs(runs)
        if red:
            return "red", ", ".join(red)
        if pending:
            return "pending", ", ".join(pending)
        return "green", ""
    except NoPR:
        return "none", "no open PR"
    except Unknown as e:
        return "unknown", str(e)
    except Exception as e:
        return "unknown", "%s: %s" % (type(e).__name__, e)


def watch_pr(selector, repo, cwd, deadline, lock_dir):
    """-> one output line, or None when no watch starts."""
    ident = "PR" + selector if selector else "PR"
    try:
        pr = read_pr(selector, repo, cwd)
        ident = pr["headRefOid"][:7]
        repo = repo_of_url(pr.get("url")) or repo   # the PR's own repo, whatever form named it
        if pr.get("isDraft"):
            return None   # gh pr ready did not take: a draft runs no CI
        if not lock_pr(pr, lock_dir):
            return None
        if no_workflows(cwd, repo) and not adds_workflow(pr, repo, cwd):
            return NO_CI_LINE % ident   # no CI to wait for; the line closes the Stop's CI wait
        runs = wait_for(pr["headRefOid"], cwd, deadline, repo)
        line = verdict(pr["headRefOid"], runs)
        if line.startswith("CI red "):
            line = "\n".join([line, *detail_lines(runs, cwd, repo)])
        return line
    except NoPR:
        return None
    except Unknown as e:
        return "CI unknown on %s: %s" % (ident, e)
    except Exception as e:
        return "CI unknown on %s: %s: %s" % (ident, type(e).__name__, e)


def merge_calls(command, tool_name, cwd):
    """-> the PR numbers of each `merge <N> --confirm` in the shell command, as stall_watch `ci_events` reads them: the one
    recogniser of that call (a quoted or heredoc `--confirm`, a check mode and an unknown flag are no merge there). A
    `gh pr merge` is one of its events too, so only a number is kept: a branch or an empty ref names no PR to read."""
    import stall_watch
    record = {"type": "assistant", "cwd": cwd, "message": {"content": [
        {"type": "tool_use", "id": "ci_wake", "name": tool_name, "input": {"command": command}}]}}
    found = [e[1] for e in stall_watch.ci_events(record) if e[0] == "merge" and e[3] == "now" and e[4] is True and e[1].isdigit()]
    return list(dict.fromkeys(found))


def watch_merge(number, repo, cwd, deadline, lock_dir):
    """-> the one output line of a merge watch, or None when it starts no watch or the verdict needs no person. The PR is
    read once by REST: only a MERGED PR with a merge commit sha is watched (a refused or unlanded confirm reads open)."""
    ident = "PR" + number
    try:
        pr = read_pr(number, repo, cwd, merge=True)
        sha =pr.get("mergeCommitSha")
        if pr["state"] != "MERGED" or not isinstance(sha, str) or not sha:
            return None
        ident = sha[:9]
        repo = repo_of_url(pr.get("url")) or repo
        from guard_merge import has_workflows, merge_module
        if not has_workflows(checkout_root(cwd)):
            return None   # no CI in this checkout: no push run to wait for
        merge = merge_module()
        if merge is None:
            raise Unknown("the merge tool (main_run_verdict) could not be loaded")
        if not lock_key("merge-%s-%s" % (repo or pr["url"], sha), lock_dir):
            return None
        wait_for(sha, cwd, deadline, repo, push=True)
        gaps = pauses()
        while True:
            # A fresh Host each read: Host memoizes its GETs, so a kept one would answer the same run state again.
            # Host(cwd=cwd) is how `merge --main-run` builds it (merge.py main): the folder's repo, no ignore list.
            outcome, line = merge.main_run_verdict(merge.Host(cwd=cwd), sha)
            left = deadline - time.monotonic()
            if outcome != merge.RUN_UNKNOWN or not RUN_STILL_GOING.search(line) or left <= 0:
                break   # any other unknown (a refused read, no run on the page) wakes at once
            time.sleep(min(next(gaps), left))   # a run the verdict reads (this one, its covering run, the one before) is still going
        silent = (merge.RUN_GREEN, merge.RUN_NO_VERDICT, merge.RUN_CARRIED, merge.RUN_SUPERSEDED)
        return None if outcome in silent else line
    except NoPR:
        return None
    except Unknown as e:
        return "main run %s: unknown. %s" % (ident, e)
    except Exception as e:
        return "main run %s: unknown. %s: %s" % (ident, type(e).__name__, e)


def main():
    data = json.load(sys.stdin)
    if not isinstance(data, dict) or data.get("tool_name") not in ("Bash", "PowerShell", MCP_READY_TOOL):
        return 0
    cwd = data.get("cwd") if isinstance(data.get("cwd"), str) and os.path.isdir(data["cwd"]) else None
    merges = []
    if data["tool_name"] == MCP_READY_TOOL:
        calls = mcp_ready_calls(data.get("tool_input"))
    else:
        command = data["tool_input"]["command"]
        if READY_WORD not in command and CONFIRM_WORD not in command:
            return 0   # no `gh pr ready` or `merge --confirm` can hide here: no import, so a broken install wakes no `ls`
        calls = triggers(command, data["tool_name"] == "PowerShell") if READY_WORD in command else []
        merges = merge_calls(command, data["tool_name"], cwd) if CONFIRM_WORD in command else []
    if not calls and not merges:
        return 0
    try:
        budget = float(os.environ.get("CI_WAKE_DEADLINE") or DEFAULT_DEADLINE)
    except ValueError:
        budget = DEFAULT_DEADLINE
    deadline = time.monotonic() + budget
    lock_dir = os.environ.get("CI_WAKE_LOCK_DIR") or os.path.join(tempfile.gettempdir(), "ci-wake-locks")
    from guard_merge import merge_module
    merge_module()   # load once here, before the threads
    lines = [None] * (len(calls) + len(merges))

    def work(i, selector, repo):
        lines[i] = watch_pr(selector, repo, cwd, deadline, lock_dir)

    def work_merge(i, number):
        lines[i] = watch_merge(number, "", cwd, deadline, lock_dir)

    threads = [threading.Thread(target=work, args=(i, *call), daemon=True) for i, call in enumerate(calls)]
    threads += [threading.Thread(target=work_merge, args=(len(calls) + i, n), daemon=True) for i, n in enumerate(merges)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return emit([x for x in lines if x])


if __name__ == "__main__":
    try:
        code = main()
        if code:
            sys.stderr.flush()   # only after a write: a broken stderr must not wake a silent run
    except BaseException as e:   # never exit 1: an unread CI is an unknown, not a silent failure
        code = emit(["CI unknown on ?: %s: %s" % (type(e).__name__, e)])
    os._exit(code)   # a daemon thread or a killed gh child must not hold the process open
