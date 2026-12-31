#!/usr/bin/env python3
"""After a shell ready command, `gh pr ready <N>` or `merge <N> --ready` (Bash or PowerShell), or an `mcp__github__update_pull_request` call with `draft` false, waits for CI on that PR head; a push to an open draft PR's branch, or a create of a draft PR, waits the same way (see Draft watch). Then wakes the session with one line: green, red, cancelled or unknown, with the names of failing jobs. After `merge <N> --confirm` it watches the push run of the commit the merge put on main, and wakes when the merge tool's verdict on that run is green or needs a person (see Merge watch). A confirm that only pushed a claim commit prints the claim line, which starts the watch of that head instead (see Claim watch).

PostToolUse hook for the Bash and PowerShell tools and for the GitHub MCP `update_pull_request` and `create_pull_request`
tools, registered with `asyncRewake: true`. Three calls start a ready watch: `gh pr ready <N>`, `merge <N> --ready`, and an MCP `update_pull_request`
with `draft` false (the cloud's ready route, since `gh pr ready` gets 403 in cloud; route pr-ready-gh-cli-cloud;
decision ci-wait-reads-run-status, The CI wake-up). The MCP call names its PR by `owner`, `repo` and `pullNumber` in tool_input.
A call with `draft` absent or true starts none. A shell ready or confirm call is read in the folder its command runs in
(the line's `cd`s that surely ran before it, then a merge call's own -C or --repo-dir), else, when that folder cannot be told, in the hook's `cwd`.
`merge <N> --ready` is the merge tool's ready route: the watch reads PR <N> in the checkout the call acts in, and its
green line ends with `run merge <N> --confirm --head <the head watched>`. Each ready call in a command gets its own watch, in this one
process. The merge that lands on main starts the merge watch below. Per PR it reads the head once. It lists that head's runs until a run settles the
wait (`settled`), waits on it, lists once more at once for a late run, and prints one line. The checkout the hook runs
in decides what settles: when its .github/workflows files define the rollup job (`all-jobs-passed`, merge.py ROLLUP_JOB;
a local file read, no GitHub call), a run settles the wait when it is red, still going, or completed with that job
passed. A skipped draft run, a run whose rollup job is skipped or absent (a draft-era run, or a ready run that lacks
it), and a green run of another workflow settle nothing, so green never comes from them. When the checkout defines no
such job, or has no workflows folder, any run that ran settles the wait and the verdict reads from the run conclusions. On any ready or draft
watch, a head whose only runs are dynamic and passed, in a checkout with workflow files, is unknown (no checks ran, `checks_missing`):

    CI <green|red|cancelled> on <sha7>: <failing job names>
    CI unknown on <sha7 or PR>: <reason>        (also "still running" at the deadline)

A job of the run that has failed ends the wait at the poll that shows it, while the run goes on: the line is then red,
and names the failed jobs known so far. A red line is followed by up to MAX_DETAIL lines: the failing lines of the
first failed job's log (merge.py `failing_log_lines`, each cut to DETAIL_WIDTH characters, timestamp and colour codes
removed), or one `log unread: <reason>` line when that log could not be read or holds no failing line.
Then it exits 2 once, which wakes the session.
Swept folder. The watched call's folder may be removed while the watch waits (a helper's worktree). What the waits read from
its files is read first (ROLLUP_DEFINED, FLOWS_HELD), and a gh call that names its repo then runs from the temp folder. A call
that names no repo is not run, and reads unknown: it never takes another folder's repo. A repo with no active workflow, whose PR adds no
.github/workflows file, has no CI to wait for, so it wakes with `CI none on <sha7>: no workflow starts for this head`. So does a head
for which the tracked workflows, at the head and at origin/<base>, all read and can start no run (`no_run_can_start`). The
Stop check closes its CI wait on that line from the transcript (stall_watch `open_ci_wait`), and reads a PR's state with
`gh`, at most twice, only for a check-in not yet fired or a desktop Auto-fix ask (stall_watch `stop`). A workflow
list with stderr output reads unknown, and the watch runs. It prints nothing and exits 0 when no watch starts, for a
foreground ready call on a draft or when another watcher already holds every PR it would watch. Any error exits 2 with an unknown
line, never 1. It lists runs, and reads a run's status and jobs (one `gh` child per poll; API requests per poll unmeasured), 30 s apart for the first 4 minutes, then at
gaps that grow to 120 s (`pauses`). One extra list comes at once after the first judged run, to catch a
run that shows late (debt ci-wake-lists-runs-once). It never loops on a red run. Cost: no more status reads than that
schedule, plus one job-log read per watch, made only for a red wake (the first failed job's log).

Background ready. A Bash or PowerShell call with `run_in_background: true` runs this hook at launch, when the PR may
still read draft. For `gh pr ready <N>` and `merge <N> --ready` the watch then waits with no lock: it reads the PR again on
the `pauses` schedule (`read_until`) until it reads ready, takes the PR's lock then, and watches its head as above. A lock
already held then ends it silent. Two launches may both poll (the reads are cheap), and a foreground retry after a refused
ready call is never left at a lock a waiting watch holds. It polls the PR's own repo (the one its URL names), not the folder's. It ends silent when the PR closes, or when the
watch's own deadline passes with the PR still draft: one PR read at launch, then one per `pauses` gap, the last at the deadline (a
rate-limited read waits to the deadline, then is unknown). A foreground ready call on a draft stays silent at once. A backgrounded
`merge <N> --confirm` on a base with no merge queue waits the same way for MERGED, with no lock (the merge commit's own lock, below,
decides), then runs the merge watch.

Background push. A backgrounded `git push` has no output at launch, so `background_pushes` reads it from the command and the
local repo: each pushed branch, the folder, the local tip of the source and the remote's URL. For an open draft PR the watch
reads the PR with no lock, at launch and then per `pauses` gap, until its head is that tip, then watches it as the draft watch
does. A ready PR, or no PR, is silent. It ends silent when the PR closes or the deadline passes first (a refused push). An
up-to-date push matches at once and watches the head again. Not watched: `--all`, `--mirror`, a delete, a tags-only push; a
folder, branch or source the hook cannot resolve (a variable, a substitution, a glob); a folder move push_target does not
read (pushd, sl, `cd -`); and, in the same command, a push after a git call that may move the tip (a subcommand in neither
STILL_GIT nor guard_checkout's READ_ONLY_GIT_WORDS).

Rate limit. Every gh read of the watch but the verdict's own (the merge tool's reads in `main_run_judged`, see the merge watch)
goes through `gh_read`. A read that GitHub refuses with a primary or secondary rate limit
(merge.py RATE_LIMIT, the one home of the text) is never the failed read: it is read again on the `pauses` schedule until one
works or the deadline passes, and then the line is unknown and names the rate limit (`RateLimited`). Any other failed read
keeps its one retry (`watch_run`). The job-log read of a red wake is the one gh read that does not wait: the red line stands,
and a refused log is one `log unread` line. A log read that gh refuses for terminal escape sequences, naming
`--allow-escape-sequences`, is read once more with that flag (ESCAPE_FLAG; never sent up front, since an older gh rejects it);
the colour codes are stripped after the read. Cost: while a rate limit lasts, at most one more read per `pauses` gap, up to the deadline.
gh is started through `_nowindow.resolve_program`, so a read goes through the App shim ~/.claude/bin/gh and spends the App
login's limit (see `gh`).

Draft watch. Three calls start the same watch on an open draft PR (`draft_calls`, `mcp_draft_calls`, and `background_pushes`
above): a `git push` whose output
shows a ref moved (`stall_watch.pushed_refs`, stdout and stderr), a `gh pr create --draft` whose stdout names the PR's
URL, and an MCP `create_pull_request` with `draft` true. A foreground push reads the PR once, by the pushed branch; a ready
or absent PR is silent. It watches the sha the push printed, made full by the PR's head or a local `git rev-list`
(`pushed_head`). The rollup job is skipped on a draft, so any run that ran settles the wait: green when every one completed
and none is red, and unknown (no checks ran) when every one is a dynamic run in a checkout with workflow files. Its lock is per PR and sha, so a later
push gets its own watch. A cancelled verdict for a head the PR no longer has prints nothing. Cost: one python start per matched call, one REST read per pushed branch, then the ready watch's
reads; one lock file per PR and sha.

Merge watch. `merge <N> --confirm` (the one recogniser is stall_watch `ci_events`) starts a watch of the merge's own push
run. It reads the PR once, by REST, and the base's rules once. A base with a merge_queue rule is watched on the PR's
merge_group runs (`watch_queue`: one PR read and one run list per `pauses` gap, plus at most one read of the PR's issue
events per poll, none while the newest group run is still going except on a closed PR and before `still queued` (one API
request per 100 events), and one more PR read, REMOVAL_SETTLE later, when they show a removal; wakes on a merge during the
watch, on a red group run with its failed jobs (ejected, when the PR is closed unmerged), on a PR dropped from the queue unmerged (a removal from before
the launch is ignored, and so is a red group run created before it; a foreground confirm also counts either one up to
REMOVAL_LOOKBACK before it), and `still queued` at
the deadline; ends silent when QUEUE_WINDOW from launch passes with no group run and no events that show the PR queued,
or, for a background confirm, when neither shows by the deadline; wakes once when one job that looks dead holds the PR's
group run, or the run of the entry directly ahead while the PR's own is green (`StuckJob`, `stuck_lines`); a
foreground confirm takes the queue lock at once, a background one when a group run shows or it wakes on a drop). On that base a PR already MERGED at the watch's first read is the after-merge confirm: it starts the main watch below.
Otherwise a PR that is not MERGED, or has no merge commit, starts no watch and makes no run read (a backgrounded confirm waits
for MERGED first, with no lock, see Background ready).
A checkout with no workflow file starts none either (a local read), and neither does a merge commit that starts no
watched push run (`no_run_can_start`, after the config read): its own files start none, and either the base's tip starts none or
the head of the push that covers it does (`main_run_covering`, asked only when the tip does start one; no head listed yet
keeps the watch). The merge commit's sha holds one per-sha lock, so a
second watcher on it exits at once. It lists that commit's runs with the ready watch's poll schedule and deadline, and
ends when every push run of the commit has completed, except a run whose name merge.ignoreChecks holds (the pages run: the
merge tool leaves it out of its verdict, so a hung one holds no wake). A failed job in a run that goes on ends nothing: the merge tool
reads no verdict from an incomplete run. The rollup job (`all-jobs-passed`) is skipped on a push, so `settled` never ends
this watch. Before the wait it reads merge.ignoreChecks from the merge config on origin's main once (`main_run_ignored`; a merge config that cannot be read wakes at once as
`main run <sha9>: unknown`). It then calls the merge tool's `main_run_judged` (`main_run_verdict` on a Host that carries that list,
so a green pages run never stands in for the checks run) in this process and exits 2 with its
line (`main run <sha9>: <outcome>. <detail>`) for every outcome but no verdict, carried and superseded, which exit
0 with no output. A green verdict wakes once, with its line. No `CI` line starts it, so the Stop check's CI wait is neither
closed nor opened by it. An unknown that says a run is still going (a run of the push, its covering run when a newer push cancelled
it, or the run before it) is read again on the `pauses` schedule until the deadline, and so is one whose line is a GitHub rate
limit (merge.py RATE_LIMIT: the merge tool's own read ran out its retries); any other unknown wakes at once.
The deadline wakes `main run <sha9>: unknown`. Cost: one REST read of the PR (a background confirm on a base with no queue reads it once per pause until it merges) and one of the base's rules, the run list (on the
`pauses` schedule until a push run shows, then once more at once; a merge commit that lists no push run is, from the second such list on, also asked each pause
for the run that covers it, at one runs read per event of events.json and one compare read), one status read and one view per push run, then the
verdict's own reads (merge/merge_main_run.py `main_run_verdict`), made once, and again on each pause while a run it reads is still going or a rate limit refused it
(at most one per pause up to the deadline: 8 at 30 s, then gaps growing to 120 s, about 35 reads in 3300 s). The read of the merge config is one `git fetch` of main and one file read per
watch, not per verdict read. It reads no job log itself. The process is the one a ready watch is. The stuck-job judge
of the queue watch reads nothing until the watched run is HANG_SECONDS_DEFAULT old, then at most one jobs read per poll
(one request per 100 jobs): the watched run again when a wake can next be due, one green run per poll while a step has no
reference time, and one PR read for a wake about the entry ahead. It writes no file and starts no process of its own.

Claim watch. A confirm that pushes a claim commit merges nothing and prints MERGE_CLAIM_PUSHED_LINE (hooks/shared_names.py).
That line, at the start of an output line of a call whose command holds the confirm word, starts the watch; the command's
shape does not matter (`make merge ARGS="7 --confirm"`). It is the ready watch pinned to the printed sha, and it replaces
the merge watch of that PR: the PR is read (`read_until`) until it shows that head, so a lagging read never wakes on the
head under the claim. Its lock is the draft watch's, per PR and sha, so an older ready watch of the PR does not stop it. A
PR that is not open starts none. Not watched: a confirm run in the background (no output at launch), and a PR of another
repo than the folder the merge call runs in (merge_calls; the shell's folder when it reads no merge call). Cost: no process
start of its own; the confirm call's hook process lives as long as a ready watch, with its reads and its lock file.

Seams: CI_WAKE_DEADLINE, the watch budget in seconds (default DEFAULT_DEADLINE, under the hook
timeout in settings.json). CI_WAKE_LOCK_DIR, the folder of the per-PR lock files.
The cancelled-twin rule is merge.py's `Host.judge_runs`, loaded through guard_merge.merge_module.
"""
import functools
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.realpath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
try:
    from shared_names import NEXT_STEP_HEAD, SHELL_TOOLS  # the one home of the next step's head and of the shell tool names
except ImportError:  # a failed import ends in an unknown line, as below
    NEXT_STEP_HEAD, SHELL_TOOLS = "", ("Bash", "PowerShell")

# The sibling modules (guard_core, guard_env, guard_merge, _nowindow) load inside main() and gh(), so a
# failed import ends in an unknown line, never a traceback and exit 1.

MCP_READY_TOOL = "mcp__github__update_pull_request"   # the cloud's ready route: draft false marks a PR ready
# The word every shell ready call carries, as written (`gh pr ready`, `merge N --ready`). The hook's own check, ready_call and
# the `if` filters on its Bash and PowerShell rows in settings.json (`Bash(*ready*)`) all read it, so a call
# the hook acts on is a call the filter starts it for.
READY_WORD = "ready"
READY_FLAG = "--" + READY_WORD   # `merge <N> --ready`, the merge tool's ready route
# The word every `merge <N> --confirm` call carries, as the filter reads it. The `if` filters on the Bash and PowerShell
# rows (`Bash(*confirm*)`) and the hook's own text check read it. That the call is a merge is stall_watch `ci_events`' reading.
CONFIRM_WORD = "confirm"
# The words the draft route reads, as the `if` filters on its settings.json rows hold them (`Bash(*push*)`, `Bash(*create*)`).
PUSH_WORD = "push"
CREATE_WORD = "create"
# merge/merge_main_run.py main_run_verdict words an unknown that a run still going causes `run N (attempt A) is still <status>, so ...`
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
ESCAPE_FLAG = "--allow-escape-sequences"   # gh 2.105 refuses a response with terminal escapes, naming this flag; an older gh rejects it as unknown
RUN_FIELDS = "databaseId,name,status,conclusion,workflowName,headSha,event"
DYNAMIC_EVENT = "dynamic"   # a run GitHub starts itself (code review, pages, Dependabot): no workflow file of the head ran
QUEUE_WINDOW = 120        # seconds a foreground confirm's merge_group run may take to show before the watch gives up, unless the PR's events show it queued (a background one waits to the deadline)
QUEUE_ADDED, QUEUE_REMOVED = "added_to_merge_queue", "removed_from_merge_queue"   # the queue's PR issue events
REMOVAL_SETTLE = 5        # seconds: a merge writes the removed event too, up to a second before the PR reads merged
REMOVAL_LOOKBACK = 60     # seconds: a foreground confirm's hook starts after the call, so its own removal may come before that start
GOOD = ("success", "skipped", "neutral")
# The git subcommands that move no local branch. Any other git call before a backgrounded push, in the same command, may
# change the tip after the hook has read it at launch.
# These and guard_checkout's READ_ONLY_GIT_WORDS.
STILL_GIT = ("add", "config", "fetch", "ls-remote", PUSH_WORD, "remote")
REPO_FLAGS = ("-R", "--repo")
PR_URL = re.compile(r"^https?://([^/]+)/([^/]+/[^/]+)/pull/(\d+)")
# A word-internal apostrophe (don't) opens no quote. Masked here, so split_segments does not read it as one.
APOSTROPHE = re.compile(r"(?<=[A-Za-z])'(?=[A-Za-z])")
STUCK_PAREN = re.compile(r"(?<![$<>=\w])\((?=[A-Za-z])|(?<=[\w-])\)(?=$|[\s;&|<>)\d])")
# The head of a shell function: `name()` or `function name`. Its body may not run here.
FUNCTION_HEAD = re.compile(r"\s*(?:function\s+[\w.-]+(?:\s*\(\s*\))?|[\w.-]+\s*\(\s*\))")
HELD = []   # open lock files, kept until the process ends: the OS drops the locks then, kill included
READ_DEADLINE = [None]   # the deadline main() sets for every gh read of the process (gh_read); None: a read never waits out a rate limit
FULL_SHA = re.compile(r"[0-9a-f]{40}")
# What the waits read from a checkout's files, read once while the folder is there: a swept folder answers nothing, and the
# walk up from it (checkout_root) would read another checkout.
ROLLUP_DEFINED = {}   # (cwd, job name) -> defines_job
FLOWS_HELD = {}       # cwd -> checkout_flows


NO_CI_LINE = "CI none on %s: no workflow starts for this head"   # CI_VERDICT in stall_watch closes the Stop wait on it


class Unknown(Exception):
    """A read that could not run. The message is the reason."""


class RateLimited(Unknown):
    """A read that GitHub's rate limit refused at each try until the deadline. The message names the rate limit."""


class Hung(Unknown):
    """A read the hang stop ended (decision hang-stop). A caller with more reads ends its group on it, and not on a failed read."""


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


def gone(cwd):
    """True when `cwd` names a folder that is not there. None is the process's own folder, never gone."""
    return bool(cwd) and not os.path.isdir(cwd)


def names_repo(args):
    """True when this gh call names its repo by its own words, so the folder it runs in changes nothing."""
    if args[:1] == ["api"]:
        return any(a.startswith("repos/") and "{owner}" not in a for a in args)
    return any(a in REPO_FLAGS and value for a, value in zip(args, args[1:]))


def gh(args, cwd, timeout=READ_TIMEOUT, hang=None):
    """-> (rc, stdout, stderr). gh is found with `_nowindow.resolve_program`, the one home of the lookup (stall_watch pr_state
    reads it too): it returns the App shim ~/.claude/bin/gh when that exists, so a read spends the App login's limit, not the
    owner's; else it finds a .cmd launcher that a list-form call of a bare "gh" misses on Windows. The shim steps aside when
    CLAUDECODE is unset, and whether a hook process has it set is unmeasured, so the child gets CLAUDECODE=1 when it is absent.
    No other variable is changed. A timeout kills gh and never waits on its pipes.
    `hang=N` (decision hang-stop): no total time, and `timeout` is ignored. A gh that is silent and idle for N seconds is
    stopped and raises Hung."""
    try:
        import _nowindow  # the one home of a no-window child start
    except ImportError:  # a hook never dies for a missing helper (it lands a moment after the hook in an install)
        _nowindow = subprocess
    resolve = getattr(_nowindow, "resolve_program", None)
    exe = resolve("gh") if resolve else shutil.which("gh")
    if exe is None or exe == "gh":   # resolve_program gives the bare name back when PATH holds no gh
        raise Unknown("gh is not on PATH")
    env = None if "CLAUDECODE" in os.environ else dict(os.environ, CLAUDECODE="1")
    if gone(cwd):   # a swept folder: only a call that names its repo runs, from a folder that stays
        if not names_repo(args):
            raise Unknown("gh %s not run: the folder %s is gone and the call names no repo" % (" ".join(args[:2]), cwd))
        cwd = tempfile.gettempdir()
    try:
        if hang is not None and _nowindow is not subprocess:
            p = _nowindow.run([exe, *args], hang=hang, stdin=subprocess.DEVNULL, capture_output=True, cwd=cwd, env=env)
            out, err = p.stdout, p.stderr
        else:
            p = _nowindow.Popen([exe, *args], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE, cwd=cwd, env=env)
            out, err = p.communicate(timeout=timeout)
    except getattr(_nowindow, "ChildHung", ()) as e:
        raise Hung("gh %s %s" % (" ".join(args[:2]), e))
    except subprocess.TimeoutExpired:
        p.kill()
        raise Unknown("gh %s timed out" % " ".join(args[:2]))
    except OSError as e:
        raise Unknown("gh %s failed: %s" % (" ".join(args[:2]), type(e).__name__))
    return p.returncode, out.decode("utf-8", "replace"), err.decode("utf-8", "replace")


def rate_limited(out, err):
    """True when a failed read's text is a GitHub rate limit, primary or secondary. The pattern is merge.py's RATE_LIMIT, the
    one home of it. An unloadable merge tool names none, so a failed read is then one that keeps its single retry."""
    from guard_merge import merge_module
    merge = merge_module()
    pattern = getattr(merge, "RATE_LIMIT", None) if merge is not None else None
    return pattern is not None and bool(pattern.search(err) or pattern.search(out))


def rate_limited_verdict(line, merge):
    """True when the merge tool's unknown line (`main_run_judged`) names a GitHub rate limit. The line has its whitespace collapsed
    and merge.py's UNKNOWN_CITE and its `main run <sha9>: unknown. ` lead added, and RATE_LIMIT is anchored on the read's own text,
    so both are cut before the search."""
    pattern = getattr(merge, "RATE_LIMIT", None)
    if pattern is None:
        return False
    detail = line.replace(merge.UNKNOWN_CITE, "").strip()
    detail = re.sub(r"^main run \S+: %s\. " % re.escape(merge.RUN_UNKNOWN), "", detail)
    return bool(pattern.search(detail))


def gh_read(args, cwd, timeout=READ_TIMEOUT, deadline=None, hang=None):
    """-> (rc, stdout, stderr) as gh() gives them, with one difference: a read refused by a rate limit is never the failed
    read. It is read again after each `pauses` gap until one works or the deadline passes, and then raises RateLimited.
    The last pause ends at the deadline and no read is made at or past it. deadline: the caller's, else READ_DEADLINE (set by
    main(), so a read with no deadline of its own waits to the process's); with neither, a rate limit is a failed read.
    The one helper of the watch's gh reads, so a read of any kind never turns a rate limit into a wrong line.
    hang: see gh."""
    deadline = READ_DEADLINE[0] if deadline is None else deadline
    gaps = None
    while True:
        rc, out, err = gh(args, cwd, timeout) if hang is None else gh(args, cwd, hang=hang)
        if rc == 0 or deadline is None or not rate_limited(out, err):
            return rc, out, err
        gaps = gaps or pauses()
        left = deadline - time.monotonic()
        if left > 0:
            time.sleep(min(next(gaps), left))
        if deadline - time.monotonic() <= 0:
            raise RateLimited("gh %s was refused by a GitHub rate limit until the deadline: %s"
                              % (" ".join(args[:2]), (err or out).strip()))


def gh_json(args, cwd, gone="", timeout=READ_TIMEOUT, deadline=None, hang=None):
    """-> the JSON gh prints. gone: text in a failed read's output that means the PR does not exist (NoPR).
    timeout: seconds for the one gh read. hang: see gh; a hook passes its silence window.
    deadline: see gh_read."""
    rc, out, err = gh_read(args, cwd, timeout, deadline, hang)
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
    gets one retry after the pause (never past the deadline); a second failure raises Unknown. A read that a rate limit
    refused is no failed read: gh_read reads it again on `pauses` until one works, and past the deadline raises RateLimited."""
    def read():
        args = ["run", "view", str(run_id), *(["-R", repo] if repo else []), "--json", POLL_FIELDS]
        try:
            return gh_json(args, cwd, deadline=deadline)
        except RateLimited:
            raise
        except Unknown:
            time.sleep(max(0, min(STATUS_PAUSE, deadline - time.monotonic())))
            if deadline - time.monotonic() <= 0:
                raise
            return gh_json(args, cwd, deadline=deadline)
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
        elif not a.startswith("-") and a not in ("(", ")"):   # a subshell's paren, spaced off by _spaced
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


def _split_line(command, powershell, drop_bodies):
    """-> (segments, ends): the simple commands of a shell command line. A heredoc body and text after `#` are none, quoted
    text stays whole (split_segments), a lone apostrophe in a word opens no quote, and a lone `&` ends a command
    (guard_env). The `&` of a redirect (guard_core REDIRECT_JOINT) ends none: it is hidden from the split and put back, so
    each segment stays the command's own text (push_target finds a segment by it). ends is what closed each segment, as
    split_segments gives it, and `&` for a lone `&`. drop_bodies reads the command
    without its heredoc bodies."""
    import guard_core
    from guard_env import _ampersand_split
    guard_core.POWERSHELL_CALL[0] = powershell
    text = APOSTROPHE.sub("\x01", drop_bodies(command))
    hide = lambda m: "\x02" if m.group() == "&" else m.group()
    segments, ends, split_ends = [], [], []
    for s, end in zip(guard_core.split_segments(text, split_ends), split_ends):
        parts = [p.replace("\x02", "&") for p in _ampersand_split(guard_core.REDIRECT_JOINT.sub(hide, s))]
        segments += parts
        ends += ["&"] * (len(parts) - 1) + [end]
    return segments, ends


def shell_segments(command, powershell):
    """The simple commands of a shell command line (`_split_line`), with the body of a heredoc that a shell or an
    interpreter runs kept in view."""
    import guard_core
    return _split_line(command, powershell, guard_core.strip_heredoc_bodies)[0]


LIST_ENDS = (";", "\n", "&")   # what ends an and-or list; `||` also ends an `&&` chain within one


def _background_subshells(segments, ends):
    """-> (segments, ends) for the folder walk: a list that a lone `&` ends runs in a subshell, so it is put in one."""
    walked, walked_ends, first = list(segments), list(ends), None
    for at, segment in enumerate(segments):
        if first is None and segment.strip():
            first = at
        if ends[at] not in LIST_ENDS:
            continue
        if ends[at] == "&" and first is not None:
            walked[first] = "( " + walked[first]
            walked[at] += " )"
            walked_ends[at] = ";"
        if segment.strip():   # an empty part after `&&` or `|` continues the list on the next line
            first = None
    return walked, walked_ends


def _open_substitutions(segments):
    """-> segments for the folder walk: one that leaves a `$(` open starts at it, as the subshell it is, so a `cd`
    there places the calls inside the substitution."""
    import guard_core
    walked = []
    for segment in segments:
        opens = []
        for index, char, quote in guard_core.walk_quotes(segment):
            if not quote and char == "(":
                opens.append(index)
            elif not quote and char == ")" and opens:
                opens.pop()
        cut = next((at for at in reversed(opens) if segment[:at].endswith("$") and segment[at + 1:at + 2] != "("), None)
        walked.append(segment if cut is None else "( " * (opens.index(cut) + 1) + segment[cut + 1:])   # a paren open ahead of it stays open
    return walked


def _sure_folders(segments, ends, folders, powershell):
    """-> the folder of each segment, or None where a `cd` ahead of it may not have run. `folders` is the walk's folder
    before each segment, then the one after the last. A `cd` places the rest of its own `&&` chain, since that runs only
    when the `cd` ran. It places what follows the chain only when it surely ran: not after `||`, not in a compound body
    (a `case` arm and a function body included), and after nothing in the chain that may fail."""
    import guard_core
    found = []
    here = later = False   # is the folder in doubt: in this chain, and after it
    may_fail = False       # something ahead in this chain may have failed or not run
    before, groups, compounds = "", [], []
    braces, function_head = [], False   # each open `{`: True for a function body; a head whose `{` is yet to come
    for at, (segment, end) in enumerate(zip(segments, ends)):
        marks = [char for _, char, quote in guard_core.walk_quotes(segment) if not quote and char in "()"]
        groups += [(here, later)] * marks.count("(")
        found.append(None if here else folders[at])
        if not segment.strip():
            continue
        tokens = guard_core.segment_tokens(segment) or []
        word = tokens[0] if tokens else ""
        head = FUNCTION_HEAD.match(segment)
        opens = bool(head or word == "{") and segment[head.end() if head else 0:].lstrip().startswith("{")
        function_head = bool(head) or (function_head and word == "{")
        if opens:
            braces.append(function_head)
            if function_head:
                compounds.append(True)
            function_head = False
        elif word == "}" and braces and braces.pop() and compounds:
            compounds.pop()
        if word in ("if", "for", "while", "until", "select"):
            compounds.append(False)
        elif word == "case":
            compounds.append(True)
        elif word in guard_core.BRANCH_KEYWORDS and compounds:
            compounds[-1] = True
        elif word in ("fi", "done", "esac") and compounds:
            compounds.pop()
        move = guard_core._segment_cd_move(tokens) if tokens else None
        if not powershell and "|" in (before, end):
            move = None   # a pipe's part is a subshell
        if isinstance(move, str):
            absolute = move == "" or os.path.isabs(os.path.expanduser(move))
            if before == "||":
                here = later = True
            else:
                here = here and not absolute
                later = here or may_fail or word in guard_core.BRANCH_KEYWORDS or any(compounds)
        trusted = isinstance(move, str) and folders[at + 1] is not None and not marks
        assigned = bool(tokens) and all(guard_core.ASSIGNMENT.match(t) and "$(" not in t and "`" not in t for t in tokens)
        may_fail = may_fail or before == "||" or not (trusted or assigned)
        for _ in range(marks.count(")")):
            if groups:
                here, later = groups.pop()
        if end in LIST_ENDS or end == "||":
            here = later
        if end in LIST_ENDS:
            may_fail = False
        before = end
    return found


@functools.lru_cache(maxsize=1)   # the readers of one hook run share one walk
def placed_segments(command, powershell, cwd):
    """-> ((segment, folder), ...): each simple command of the line with the folder the shell is in when it runs, or None
    when that cannot be told: an unread variable, a folder that does not exist, a `cd` that may not have run. One walk of
    the whole line (guard_core dirs_before_segments), then one pass for the doubt (`_sure_folders`). Every heredoc body is
    left out, since a shell that reads one is a shell of its own, whose `cd` moves nothing here."""
    import guard_core
    segments, ends = _split_line(command, powershell,
                                 lambda text: guard_core._drop_heredoc_bodies(text) if "<<" in text else text)
    opened = _open_substitutions(segments)
    walked, walked_ends = _background_subshells(opened, ends)
    folders = [where for where, _ in guard_core.dirs_before_segments(walked + [""], cwd, walked_ends + [""])]
    return tuple(zip(segments, _sure_folders(opened, ends, folders, powershell)))


def with_folders(found, placed, cwd):
    """-> [(call, folder)] for the calls in `found`: each folder that `placed`, a list of (call, folder), holds for one,
    once; cwd for a call it holds none for (a call in a heredoc body that a shell runs)."""
    pairs = dict.fromkeys((call, folder) for call, folder in placed if call in found)
    seen = {call for call, _ in pairs}
    pairs.update(dict.fromkeys((call, cwd) for call in found if call not in seen))
    return list(pairs)


def _ready_calls(segments):
    """-> [(position, (selector, repo))], one per `gh pr ready` among the segments."""
    from guard_core import segment_tokens, strip_redirections
    from guard_merge import gh_call_of
    found = []
    exported = ""   # GH_REPO set earlier in the command text, for every later gh call
    for at, segment in enumerate(segments):
        segment = strip_redirections(_spaced(segment))
        rest = gh_call_of(segment)
        tokens = segment_tokens(segment) or []
        call = None
        if rest is not None:
            call = ready_call(rest, prefix_repo(tokens, exported))
        else:
            new = exported_repo(tokens)
            exported = exported if new is None else new
        if call:
            found.append((at, call))
    return found


def triggers(command, powershell):
    """-> [(selector, repo)], one per `gh pr ready` in the command. Reads the text only. A heredoc
    body, quoted text and text after `#` is no command (split_segments drops comments and keeps
    quotes whole); a lone apostrophe in a word opens no quote. A lone `&` ends a command too
    (shell_segments). A redirect and its target are no argument (guard_core strip_redirections)."""
    return [call for _, call in _ready_calls(shell_segments(command, powershell))]


def ready_folders(command, powershell, cwd):
    """-> [(selector, repo, folder)]: the calls `triggers` reads, each with the folder gh runs in (placed_segments), else cwd."""
    found = triggers(command, powershell)
    if not found:
        return []
    line = placed_segments(command, powershell, cwd)
    placed = [(call, line[at][1] or cwd) for at, call in _ready_calls([segment for segment, _ in line])]
    return [(*call, folder) for call, folder in with_folders(found, placed, cwd)]


def _spaced(command):
    """`command` with a space inside each parenthesis that sticks to a word, so `(merge 5 --ready)` reads as the call it
    is. A shell reads both alike."""
    return STUCK_PAREN.sub(lambda m: "( " if m.group() == "(" else " )", command)


def _merge_words(text, powershell, flag):
    """-> [(number, words)], one per `merge <number>` call in the text that holds `flag`. The words are read as
    stall_watch `ci_events` reads a merge call, so quoted text, a heredoc body, a comment and a `command -v` lookup hold
    none."""
    from guard_core import resolve_command
    import stall_watch
    found = []
    for shell_words in stall_watch.shell_calls(_spaced(text), keep_quoted=True, powershell=powershell):   # keep_quoted: a quoted -C value stays
        start = resolve_command(shell_words)   # `verdict merge 5 --ready` runs merge
        if start is None:
            continue
        words = shell_words[start:]
        if not stall_watch.merge_word(words[0]) or flag not in words or stall_watch.lookup_prefix(shell_words[:start]):
            continue
        number = stall_watch.pr_ref(words[1:])
        if number.isdigit():
            found.append((number, words))
    return found


def _merge_folders(numbers, command, powershell, cwd, flag):
    """-> [(number, folder)] for the merge calls of `numbers` that hold `flag`. folder is where the call's command runs
    (placed_segments), moved by its -C or --repo-dir value. It is cwd when the folder cannot be told: a relative value
    under an unknown shell folder, or a value that names no folder (a shell variable)."""
    if not numbers:
        return []
    import guard_core
    import stall_watch
    placed = []
    for segment, where in placed_segments(command, powershell, cwd):
        if flag not in segment:
            continue
        for number, words in _merge_words(segment, powershell, flag):
            chosen = stall_watch.flag_value(words, ("-C", "--repo-dir"))
            folder = where
            if chosen:
                named = guard_core.shell_abs(chosen, where)   # read as a `cd` value is: Git Bash names C:\ as /c/
                folder = named if named and os.path.isdir(named) else None
            placed.append((number, folder or cwd))
    return with_folders(numbers, placed, cwd)


def merge_ready_calls(command, cwd, tool_name="Bash"):
    """-> [(number, folder)], one per `merge <N> --ready` and folder in the shell command: the merge tool marks PR <N>
    ready, as `gh pr ready <N>` does. `ci_events` drops this call, since --ready merges nothing. folder: see
    _merge_folders."""
    powershell = tool_name == "PowerShell"
    numbers = [number for number, _ in _merge_words(command, powershell, READY_FLAG)]
    return _merge_folders(numbers, command, powershell, cwd, READY_FLAG)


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


def streams(reply):
    """-> (stdout, stderr) of a shell call's tool_response: a dict with those keys, or the output as one text."""
    if isinstance(reply, dict):
        return str(reply.get("stdout") or ""), str(reply.get("stderr") or "")
    return (reply if isinstance(reply, str) else ""), ""


def draft_calls(command, powershell, reply, cwd):
    """-> [(selector, repo, (branch, pushed sha, folder))], the draft watches a shell call may start: one per ref a `git push`
    moved (selector ""), and one per PR URL a `gh pr create --draft` printed (the other three ""). A dry run is no push, and
    output with no moved ref or URL names nothing. folder is where the last push ran (its `git -C`), for `pushed_head`."""
    from guard_core import _segment_git_c_target, segment_tokens, strip_redirections
    from guard_merge import gh_call_of, git_call_of
    import stall_watch
    out, err = streams(reply)
    folders, creates = [], 0
    for segment in shell_segments(command, powershell):
        git = git_call_of(segment)
        if git and git[0] == PUSH_WORD and not {"-n", "--dry-run"} & set(git[1]):
            folders.append(_segment_git_c_target(segment_tokens(segment)))
        rest = gh_call_of(strip_redirections(segment))   # `--draft&>log` is --draft, then a redirect
        if rest and rest[:2] == ["pr", CREATE_WORD] and stall_watch.draft_flag(rest[2:]):
            creates += 1
    calls = []
    if folders:
        folder = os.path.join(cwd or os.getcwd(), folders[-1]) if folders[-1] else cwd
        if folder and not os.path.isdir(folder):
            folder = cwd
        calls = [("", repo or "", (branch, sha, folder)) for repo, sha, branch in stall_watch.pushed_refs(err + "\n" + out)]
    urls = [m.group(0) for m in (stall_watch.PR_FULL_URL.fullmatch(line.strip()) for line in out.splitlines()) if m]
    return calls + [(url, "", ("", "", "")) for url in urls[:creates]]


def background_pushes(command, powershell, cwd):
    """-> [("", repo, (branch, tip, folder))], one per branch a backgrounded `git push` sends, in draft_calls' form, tip the
    full sha of the pushed source. All is read at launch from the command and the local repo, with the guard's push readers.
    A push that cannot be resolved gives nothing (module docstring, Background push)."""
    from guard_checkout import READ_ONLY_GIT_WORDS
    from guard_core import _segment_cd_move, _segment_cd_target, segment_tokens
    from guard_merge import _UNPLAIN_REV, git_call_of
    from guard_push_delete import push_destinations, push_refspecs, push_target
    import stall_watch
    calls = []
    for segment in shell_segments(command, powershell):
        git = git_call_of(segment)
        if git is None:
            tokens = segment_tokens(segment) or []
            if _segment_cd_move(tokens) is not None and _segment_cd_target(tokens) is None:
                break   # a folder move push_target does not read (pushd, sl, `cd -`): the push's folder is unknown
            continue
        if git[0] not in STILL_GIT + READ_ONLY_GIT_WORDS:
            break
        if git[0] != PUSH_WORD or {"-n", "--dry-run"} & set(git[1]):
            continue
        folder, overrides = push_target(segment, command, cwd or os.getcwd())
        named = push_refspecs(git[1])
        if named is None or not folder or not os.path.isdir(folder):
            continue
        remote, specs = named
        for spec, branch in zip(specs or [""], push_destinations(git[1], folder, overrides)):
            source = spec.lstrip("+").partition(":")[0]
            source = "HEAD" if source in ("", "@") else source
            if not branch or _UNPLAIN_REV.search(branch) or _UNPLAIN_REV.search(source):
                continue
            tip = local_commit(source, folder, "git tip read")
            if not tip:
                continue
            url = git_read(["remote", "get-url", "--push", remote or "origin"], folder, "git remote read")
            found = stall_watch.GITHUB_REMOTE.match(url.stdout.strip() if url.returncode == 0 else remote)
            calls.append(("", found.group(1) if found else "", (branch, tip, folder)))
    return calls


def mcp_draft_calls(tool_input, reply):
    """-> [(number, repo, ("", "", ""))] for an MCP create_pull_request with draft true whose result names the PR, else [].
    The repo is tool_input's owner and repo. The number comes from the result's `html_url` or `url`, whether the result is
    an object, a JSON text, or a list of text blocks."""
    if not isinstance(tool_input, dict) or tool_input.get("draft") is not True:
        return []
    owner, repo = tool_input.get("owner"), tool_input.get("repo")
    if not (isinstance(owner, str) and owner and isinstance(repo, str) and repo):
        return []
    if isinstance(reply, dict) and isinstance(reply.get("content"), list):
        reply = reply["content"]
    if isinstance(reply, list):
        reply = "".join(str(b.get("text") or "") for b in reply if isinstance(b, dict))
    text = reply if isinstance(reply, str) else json.dumps(reply)
    url = r'"(?:html_url|url)"\s*:\s*"https://github\.com/%s/%s/pull/(\d+)"' % (re.escape(owner), re.escape(repo))
    found = re.search(url, text, re.I)
    return [(found.group(1), "%s/%s" % (owner, repo), ("", "", ""))] if found else []


def lock_pr(pr, lock_dir):
    """Take the one lock of this PR for the life of the process. False when another watcher holds it."""
    return lock_key(str(pr.get("url") or pr["number"]), lock_dir)


def lock_key(name, lock_dir):
    """Take the lock file named for `name` (a PR's url, or a merge's repo and sha) for the life of the process. False when another watcher holds it."""
    key = re.sub(r"[^A-Za-z0-9._-]+", "_", name)
    import file_lock  # the one home of the OS file lock (hooks/file_lock.py)
    fd = file_lock.try_lock(os.path.join(lock_dir, key + ".lock"))
    if fd is None:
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
    """True when job_defined reads true, or cannot tell (a folder that was gone before the first read included): the stricter
    rule then holds for the watch. Read once per folder and name (ROLLUP_DEFINED)."""
    if (cwd, name) not in ROLLUP_DEFINED:
        ROLLUP_DEFINED[cwd, name] = job_defined(cwd, name) is not False or gone(cwd)
    return ROLLUP_DEFINED[cwd, name]


def checkout_flows(cwd):
    """True when the checkout at `cwd` has workflow files (guard_merge `has_workflows`), or the folder was gone before the
    first read. Read once per folder (FLOWS_HELD)."""
    if cwd not in FLOWS_HELD:
        from guard_merge import has_workflows
        FLOWS_HELD[cwd] = gone(cwd) or has_workflows(checkout_root(cwd))
    return FLOWS_HELD[cwd]


def rollup_name(merge):
    """The rollup job's name: merge.py ROLLUP_JOB, else the required check."""
    from required_check import REQUIRED_CHECK   # a sibling loads inside the function, as guard_merge does
    return getattr(merge, "ROLLUP_JOB", None) or REQUIRED_CHECK


def read_checkout(cwd):
    """Reads what a PR watch takes from the checkout's files, before its first wait."""
    from guard_merge import merge_module
    merge = merge_module()
    if merge is not None:
        defines_job(cwd, rollup_name(merge))
        checkout_flows(cwd)


def job_defined(cwd, name):
    """-> True when a workflow file under the checkout root of `cwd` (checkout_root) in .github/workflows defines a job called `name` (its key under `jobs:`, or its
    `name:` property), None when no file read defines it and a folder or file cannot be read, so that cannot be told. False
    for a checkout with no such folder, or with files that define no such job. A local read, no GitHub call. A line
    scan, stdlib only: lint/workflow_steps.py job_block reads jobs at 2 spaces only, and another repo may indent otherwise. A key
    counts only at the job indent under a column-0 `jobs:` line, so a comment, a string or a script body holding the
    name matches nothing."""
    folder = os.path.join(checkout_root(cwd), ".github", "workflows")
    try:
        names = sorted(n for n in os.listdir(folder) if n.endswith((".yml", ".yaml")))
    except FileNotFoundError:
        return False
    except OSError:
        return None
    unread = False
    for n in names:
        try:
            with open(os.path.join(folder, n), encoding="utf-8") as f:
                text = f.read()
        except (OSError, UnicodeError):
            unread = True
            continue
        if job_named(text, name):
            return True
    return None if unread else False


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
    rollup = getattr(merge, "ROLLUP_JOB", None)
    if not defines_job(cwd, rollup_name(merge)):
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


def checks_missing(runs, cwd):
    """True when every run is a dynamic run that judges neither red nor pending, and the checkout at `cwd` has workflow
    files (checkout_flows): a checks run was due and none ran. A checkout with none (only CI is a dynamic
    run) misses nothing."""
    from guard_merge import merge_module
    merge = merge_module()
    return (merge is not None and all(r.get("event") == DYNAMIC_EVENT for r in runs)
            and not any(judge(merge, runs)) and checkout_flows(cwd))


def wait_for(sha, cwd, deadline, repo="", push=False, ignore=(), any_run=False, cover=None):
    """List the head's runs, watch each one (not a cancelled twin), then read each with its jobs.
    A run that ends skipped is no run: every job of it skipped, and the real run is still to come.
    While no run that ran is judged, list again, `pauses` apart; the last pause ends at the deadline, with one list there. After the first run that ran is judged,
    list once more at once, even when the deadline has passed, and judge any run not yet read there, then
    return. The re-list past the deadline may add one list call plus one view per new run. A run still going at the re-list reads as pending, so Unknown. The runs come back
    newest first, as judge_runs reads them: the re-list's runs go ahead of the runs read before,
    so a newer run of a name outranks the older one. A refused re-list list or view returns the runs already
    judged only when they judge red: a red run stays red. Otherwise it raises Unknown, as a refused first
    list does, since the unread list could hold a red or a running run (rule verification-report-unknown-reads). A run that first shows after the re-list is not judged (debt ci-wake-lists-runs-once).
    Runs that `settled` does not accept (draft-era runs only) end no wait and start no at-once re-list: the lists follow `pauses`,
    each run is viewed once, and the deadline ends in Unknown. The rollup job's name is merge.py ROLLUP_JOB, read from the runs' own jobs; whether the
    checkout defines it is read from its workflow files (`defines_job`): no GitHub read.
    push: the sha is a merge commit on main (watch_merge). Only a run of event `push` counts there, in each list. A run that ends skipped is a run there (a push-skip run: the merge
    tool judges it `no verdict`), and `push_done` ends the wait in place of `settled`. The deadline then ends in Unknown.
    ignore: the run names merge.ignoreChecks holds (the pages run). Such a run is no run here: it is neither listed for a view nor waited on, so a pages run that hangs holds no
    wake, and the merge tool leaves it out of its verdict the same way.
    any_run: the sha is a draft PR's head, where the rollup job may be skipped: any run that ran settles the wait.
    A settled head that `checks_missing` accepts ends in Unknown (not for a push).
    cover: -> (head sha, why) of the run that covers `sha` (merge.py `main_run_covering`). It is asked from the second list that shows no run (for a push, no push run), once per pause; a head it names is listed and watched in place of `sha`,
    and the wait ends after that one watch: the caller's verdict then reads the covering run until it completes."""
    extra = ["-R", repo] if repo else []
    list_args = ["run", "list", "--commit", sha, "--limit", "100", *extra, "--json", RUN_FIELDS]
    gaps = pauses()
    seen, viewed, relisted, failed_early = set(), [], False, False
    empty, why, covered = 0, "", False
    while True:
        try:
            listed = gh_json(list_args, cwd, deadline=deadline)
        except Unknown:
            if viewed and judged_red(viewed):
                return viewed   # the at-once re-list failed: a red run stays red, whatever the list hid
            raise   # no run judged yet, or the judged runs are not red: a green line would claim the unread list passed
        skipped = () if push else ("skipped",)
        # A merge commit also lists its queue's merge_group run, which is no run of the push: main_run_verdict judges event `push` alone.
        runs = [r for r in listed if r["conclusion"] not in skipped and r["name"] not in ignore and (not push or r.get("event") == "push")]
        if cover and not runs and not seen:
            empty += 1
            if empty > 1:   # the first empty list is the usual one of a run that has not shown yet
                head, why = cover()
                if head:
                    list_args[list_args.index(sha)] = head
                    cover, covered = None, True
                    continue
        live = {r["name"] for r in runs if r["conclusion"] != "cancelled"}
        fresh = [r for r in runs if r["databaseId"] not in seen
                 and not (r["conclusion"] == "cancelled" and r["name"] in live)]   # a cancelled twin: judge_runs reads the run that ran
        for r in fresh:
            if failed_early:
                break   # a job failed in a run that goes on: no other run is waited on, each is only read once below
            failed_early = bool(watch_run(r["databaseId"], cwd, deadline, repo, early=not push))
        try:
            got = [gh_json(["run", "view", str(r["databaseId"]), *extra, "--json", "databaseId,name,status,conclusion,jobs"], cwd, deadline=deadline) | {"event": r.get("event")}
                   for r in fresh]
        except Unknown:
            if viewed and judged_red(viewed):
                return viewed   # a refused view in a later list: a red run stays red, as for a refused list
            raise   # a first-list view, or judged runs that are not red: unread runs could be red or running
        seen.update(r["databaseId"] for r in fresh)
        ran = [r for r in got if r.get("conclusion") not in skipped]   # it ended skipped: no run
        viewed = ran + viewed   # newest first: gh lists newest first, and a later list shows newer runs
        if covered and viewed:
            return viewed   # the covering run has been watched once: the verdict says whether it still goes, and the caller reads that again
        done = push_done if push else (lambda got_runs, _cwd: bool(got_runs)) if any_run else settled
        if ran and not relisted and done(viewed, cwd):
            relisted = True
            continue   # the first settled run: list once more at once for a later one, even at the deadline
        if viewed and done(viewed, cwd):
            if not push and checks_missing(viewed, cwd):
                raise Unknown("no checks ran, only dynamic runs: the PR may conflict with its base")
            return viewed
        left = deadline - time.monotonic()
        if left <= 0:
            # a viewed run left unsettled: on a defining checkout only, or for a push, a run still going
            raise Unknown("the push run is still going" if push and viewed else "no run with a passed rollup job yet" if viewed else f"no run yet ({why})" if why else "no run yet")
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
        args = ["api", "-X", "GET", "repos/%s/actions/jobs/%s/logs" % (slug, job_id), *tail]
        rc, out, err = gh(args, cwd)
        if rc != 0 and ESCAPE_FLAG in out + err:   # the refusal names the flag: read once more with it, never up front. ANSI is stripped below
            rc, out, err = gh([args[0], ESCAPE_FLAG, *args[1:]], cwd)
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


def no_workflows(cwd, repo):
    """True only when `gh workflow list` reads cleanly and shows no active workflow: no CI, so no
    watch. gh 2.89.0 prints 0 bytes and exits 0 for a repo with no workflow, never "[]", so empty output
    with exit 0 and nothing on stderr counts as none. A failed, non-JSON or noisy read is unknown, not
    "no workflows" (the watch runs)."""
    try:
        rc, out, err = gh_read(["workflow", "list", *(["-R", repo] if repo else []), "--json", "id"], cwd)
        return rc == 0 and (not out.strip() and not err.strip() or bool(out.strip()) and json.loads(out) == [])
    except RateLimited:
        raise   # the list was never read, so "no workflow" cannot be told: unknown names the rate limit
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
    except RateLimited:
        raise   # the file list was never read: unknown names the rate limit
    except (Unknown, NoPR):
        return True
    return not isinstance(files, list) or len(files) >= 100 or any(
        str(f.get("filename", "")).startswith(".github/workflows/") for f in files if isinstance(f, dict))


# The base the two merge-only reads (`queues`, `watch_merge`) take when a PR answer names none. Both read a merge that
# `merge <N> --confirm` made, and the merge commit itself names no branch. The ready and draft watch takes no default.
MERGE_BASE_DEFAULT = "main"


def pr_state(p):
    """A REST pull request's state: OPEN, CLOSED or MERGED. The list endpoint has `merged_at` only, so either marks a
    merge. The one home of that reading: pr_fields and swlshiv_precompaction's goal read call it."""
    return "MERGED" if p.get("merged") or p.get("merged_at") else p["state"].upper()


def pr_fields(p, merge=False):
    """A REST pull request as the dict the watch reads: number, isDraft, headRefName, headRefOid, state
    (OPEN, CLOSED, MERGED), url and baseRefName, which is absent when the answer names no base: no reader of the ready or draft
    watch may guess one. merge adds mergeCommitSha: the commit a merge put on the base branch, else None."""
    out = {"number": p["number"], "isDraft": bool(p.get("draft")), "headRefName": p["head"]["ref"],
           "headRefOid": p["head"]["sha"], "url": p["html_url"], "state": pr_state(p)}
    if merge:
        out["mergeCommitSha"] = p.get("merge_commit_sha")
    name = (p.get("base") or {}).get("ref")
    if name:
        out["baseRefName"] = name
    return out


def open_pulls(repo, cwd, per_page, hang=None):
    """The open pull requests of `repo` ("[HOST/]OWNER/REPO", None: the folder's), newest first, as pr_fields dicts: one
    REST read of one page of at most `per_page`."""
    slug, tail = repo_route(repo)
    found = gh_json(["api", "repos/%s/pulls?state=open&per_page=%d" % (slug, per_page), *tail], cwd, hang=hang)
    return [pr_fields(p) for p in found]


def git_read(args, cwd, what, **how):
    """One git child, windowless as gh()'s is. Raises Unknown, worded `<what> failed: <cause>`, when git cannot run.
    how: more subprocess.run arguments."""
    try:
        import _nowindow
    except ImportError:
        _nowindow = subprocess
    exe = shutil.which("git")  # a bare "git" misses a .cmd launcher on Windows, as for gh
    if exe is None:
        raise Unknown("%s failed: git is not on PATH" % what)
    if _nowindow is subprocess:
        bound = {"timeout": READ_TIMEOUT}  # no hang stop to use
    else:
        import git_reads  # the one home of the hook's silence window
        bound = {"hang": git_reads.silence_window()}
    try:
        return _nowindow.run([exe, *args], cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, text=True, **bound, **how)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise Unknown("%s failed: %s" % (what, type(e).__name__))


def branch_matches(branch, patterns):
    """True when GitHub's filter `patterns` select `branch`, in order, a `!` pattern taking it out again. None when a pattern
    holds a form this does not read (`?`, `+`, `[`, `\\`)."""
    hit = False
    for pattern in patterns:
        wanted, glob = (False, pattern[1:]) if pattern.startswith("!") else (True, pattern)
        if re.search(r"[?+\[\\]", glob):
            return None
        form = "".join(".*" if part == "**" else "[^/]*" if part == "*" else re.escape(part)
                       for part in re.split(r"(\*\*|\*)", glob))
        if re.fullmatch(form, branch):
            hit = wanted
    return hit


def push_starts(filters, branch):
    """False only when the `push` filters, as workflow_steps.ci_triggers reads them, keep out a push to `branch`. A
    `paths` filter keeps nothing out here."""
    if "unread" in filters:
        return True
    if "branches" in filters:
        return branch_matches(branch, filters["branches"]) is not False
    if "branches-ignore" in filters:
        return branch_matches(branch, filters["branches-ignore"]) is not True
    return not ("tags" in filters or "tags-ignore" in filters)   # tag filters alone: no branch push starts it


def no_run_can_start(sha, cwd, branch, base="", merged=False, ignore=()):
    """True only when the workflow files that commit `sha` tracks all read, and none of them starts a run: for a PR head,
    none has a pull_request or pull_request_target trigger, or a push trigger that covers `branch`, and no file at
    origin/`base` has a pull_request or pull_request_target trigger (GitHub reads those from the merge ref and the base,
    so a branch cut before the base gained one still gets a run). merged: `sha` is a merge commit, so only a push to the
    base `branch` counts, and a workflow whose name `ignore` holds does not. False for a commit that tracks no workflow file
    (no_workflows decides there) and for every read that cannot run: the commit or origin/`base` is not in the clone at
    `cwd`, a file is not UTF-8, an `on:` has a shape that is not read. Local git reads only."""
    lint = os.path.join(HERE, "..", "lint")
    try:
        if lint not in sys.path:
            sys.path.append(lint)
        from workflow_steps import ci_block, ci_triggers, uncommented   # the one home of the trigger reader
        root = checkout_root(cwd)
        as_utf8 = {"encoding": "utf-8", "errors": "replace"}

        def workflows(rev):
            """(path, text) of each workflow file that `rev` tracks. Raises when one cannot be read."""
            listed = git_read(["ls-tree", "-z", "--name-only", rev, "--", ".github/workflows/"], root, "workflow list", **as_utf8)
            if listed.returncode != 0:
                raise Unknown("workflow list failed")
            for path in listed.stdout.split("\0"):
                if not path.endswith((".yml", ".yaml")):
                    continue
                read = git_read(["cat-file", "blob", "%s:%s" % (rev, path)], root, "workflow read", **as_utf8)
                if read.returncode != 0 or "\ufffd" in read.stdout:
                    raise Unknown("workflow read failed")
                yield path, "\n".join(uncommented(read.stdout.lstrip("\ufeff")))

        flows = list(workflows(sha))
        if not flows:
            return False
        for path, text in flows:
            name = (ci_block(text, "name") or ("", []))[0].strip("\"'") or path
            if merged and name in ignore:
                continue
            push = {}
            events = ci_triggers(text, push)
            if events is None or "push" in events and push_starts(push, branch):
                return False
            if not merged and ("pull_request" in events or "pull_request_target" in events):
                return False
        if merged:
            return True
        if not base:
            return False
        for path, text in workflows("refs/remotes/origin/" + base):
            events = ci_triggers(text, {})
            if events is None or "pull_request" in events or "pull_request_target" in events:
                return False
        return True
    except Exception:
        return False   # not told: the watch runs


def local_commit(rev, folder, what):
    """The full sha of the commit `rev` names in `folder`, else "". No `^{commit}` in the argument: a git found as a .cmd
    starts through cmd.exe, which drops the `^` (_nowindow.resolve_program). `rev-list` peels a tag to its commit."""
    p = git_read(["rev-list", "-n", "1", rev, "--"], folder, what)
    return p.stdout.strip() if p.returncode == 0 else ""


def pushed_head(short, head, folder):
    """The full sha of the commit a push printed as `short`: the PR's read head when it is that commit, else the local
    object (the PR read can lag the push). `gh run list --commit` takes a full sha, so `short` stays only when both miss."""
    if head.startswith(short):
        return head
    return local_commit(short, folder, "git head read") or short


def current_branch(cwd):
    """The folder's branch, for `gh pr ready` with no selector. A detached HEAD names none."""
    p = git_read(["symbolic-ref", "--short", "-q", "HEAD"], cwd, "git branch read")
    if p.returncode != 0 or not p.stdout.strip():
        raise Unknown("no branch is checked out")
    return p.stdout.strip()


def read_pr(selector, repo, cwd, merge=False, branch="", deadline=None):
    """The PR a `gh pr ready` selector names, by REST: `gh pr view` is GraphQL, which the cloud proxy (route
    graphql-gh-api-cloud) refuses. selector: a number, a PR url, a branch, or "" for the folder's branch. repo is
    [HOST/]OWNER/REPO, else gh fills {owner}/{repo} from the folder. branch: read the open PR of that head branch, whatever
    the name looks like. NoPR when none is found. deadline: where a rate-limited read stops waiting (gh_read), else the process's."""
    m = PR_URL.match(selector)
    if m:
        repo, selector = repo_of_url(selector), m.group(3)
    slug, tail = repo_route(repo)
    base = "repos/%s/pulls" % slug
    if selector[:1] == "#" and selector[1:].isdigit():
        selector = selector[1:]   # `gh pr ready "#12"` names PR 12, as gh reads it
    if selector.isdigit():
        return pr_fields(gh_json(["api", base + "/" + selector, *tail], cwd, gone="http 404", deadline=deadline), merge)
    head = branch or selector or current_branch(cwd)
    if ":" not in head:
        head = slug.split("/")[0] + ":" + head
    # Fields, not a query string: a `&` in an argument is a command separator to cmd.exe behind a .cmd
    # launcher. -F fills a {owner} placeholder inside its value; -f does not.
    found = gh_json(["api", "-X", "GET", base, "-F", "head=" + head, "-f", "state=open", *tail], cwd, deadline=deadline)
    if not found:
        raise NoPR()
    return pr_fields(found[0], merge)


def repo_of_url(url):
    """The `[HOST/]OWNER/REPO` of a pull request url, for -R; "" when the url names none."""
    m = PR_URL.match(url or "")
    return "" if m is None else m.group(2) if m.group(1) == "github.com" else m.group(1) + "/" + m.group(2)


def read_until(pr, done, repo, cwd, deadline, merge=False):
    """-> the PR once `done(pr)` holds, else None: the PR closed unmerged, or the deadline passed. `pr` is the read that did
    not hold. It is read again by its number in `repo` after each `pauses` gap, and once at the deadline. A closed PR is never
    returned, whatever `done` says of it. A refused read raises Unknown. A rate-limited one waits (gh_read) only to the
    deadline, and then raises RateLimited: the PR was never read, so the line is unknown, not silence."""
    gaps = pauses()
    while True:
        if pr["state"] == "CLOSED":
            return None
        if done(pr):
            return pr
        left = deadline - time.monotonic()
        if pr["state"] != "OPEN" or left <= 0:
            return None
        time.sleep(min(next(gaps), left))
        pr = read_pr(str(pr["number"]), repo, cwd, merge=merge, deadline=deadline)


def claim_heads(reply):
    """-> {number: sha} for each claim line that starts an output line of the call's reply."""
    from shared_names import MERGE_CLAIM_PUSHED_READ
    return {m.group(1): m.group(2) for text in streams(reply) for m in re.finditer(MERGE_CLAIM_PUSHED_READ, text, re.M)}


def head_flag(sha):
    """The next step's head for `sha`; "" for a head that was not read in full, never a guess."""
    return NEXT_STEP_HEAD % sha if NEXT_STEP_HEAD and isinstance(sha, str) and FULL_SHA.fullmatch(sha) else ""


def watch_pr(selector, repo, cwd, deadline, lock_dir, draft=None, background=False, claim=""):
    """-> one output line, or None when no watch starts. draft is None for a ready call. For a draft watch it is (branch,
    pushed sha, folder): branch and sha are a push's, "" for a create, whose selector names the PR. background: the call ran
    in the background, so the PR may not show its work yet: the watch reads the PR again (`read_until`) with no lock until it
    reads ready (a ready call) or its head is the pushed sha (a push), and takes the lock only then. It ends silent when the PR
    closes, the deadline passes, or the lock is held.
    claim is the full sha a confirm's claim step pushed (see Claim watch): the head is that sha, never the one the PR reads first."""
    branch, pushed, folder = draft or ("", "", None)
    ident = pushed[:7] if pushed else "PR" + selector if selector else "PR"
    try:
        read_checkout(cwd)
        # A push names its PR by the branch alone: the selector is "", which read_pr would take for the folder's branch.
        pr = read_pr(selector, repo, cwd, branch=branch) if branch else read_pr(selector, repo, cwd)
        if claim:
            if pr["state"] != "OPEN":
                return None
            sha = claim
        elif draft is None:
            sha = pr["headRefOid"]
        elif pr.get("isDraft"):
            sha = pushed_head(pushed, pr["headRefOid"], folder) if pushed else pr["headRefOid"]
        else:
            return None   # a ready PR: a push to it starts no watch
        ident = sha[:7]
        repo = repo_of_url(pr.get("url")) or repo   # the PR's own repo, whatever form named it
        next_step = ""
        if draft is None:   # read before the first wait: this hook's tree or the checkout may be removed while it waits
            try:
                from shared_names import NEXT_STEP_SUFFIX
                from stall_watch import merge_granted  # the one reading of the merge grant
                if merge_granted(repo, cwd):
                    next_step = NEXT_STEP_SUFFIX % pr["number"]
            except Exception:  # an unread grant or switch names no next step
                pass
        if draft is not None and background:   # the push may not have landed yet
            pr = read_until(pr, lambda p: p["headRefOid"] == sha, repo, cwd, deadline)
            if pr is None or not pr.get("isDraft"):
                return None
        if claim:   # the PR read can lag the claim push
            pr = read_until(pr, lambda p: p["headRefOid"] == sha, repo, cwd, deadline)
            if pr is None or pr["state"] != "OPEN":
                return None
        if draft is None and pr.get("isDraft") and not background:
            return None   # gh pr ready did not take: a draft runs no CI
        if draft is None and pr.get("isDraft"):   # background: wait with no lock, so a foreground retry after a refused ready is not left at it
            pr = read_until(pr, lambda p: not p["isDraft"], repo, cwd, deadline)
            if pr is None:
                return None
            sha = pr["headRefOid"]
            ident = sha[:7]
        # A ready watch holds its PR. A draft or claim watch holds one head, so a later push is watched while this one waits.
        if not (lock_pr(pr, lock_dir) if draft is None and not claim else lock_key("%s-%s" % (pr.get("url") or pr["number"], sha[:7]), lock_dir)):
            return None
        head, base = pr.get("headRefName"), pr.get("baseRefName")   # a field not read: the watch runs
        if (no_workflows(cwd, repo) or head and base and no_run_can_start(sha, cwd, head, base)) and not adds_workflow(pr, repo, cwd):
            return NO_CI_LINE % ident   # no CI to wait for; the line closes the Stop's CI wait
        runs = wait_for(sha, cwd, deadline, repo, any_run=draft is not None)
        line = verdict(sha, runs)
        if draft is None and line.startswith("CI green "):   # a ready PR's green: say the next step
            line += next_step + head_flag(sha) if next_step else ""
        if draft is not None and line.startswith("CI cancelled ") \
                and not read_pr(str(pr["number"]), repo, cwd)["headRefOid"].startswith(sha):
            return None   # a newer push cancelled these runs: its own watch reports the new head
        if line.startswith("CI red "):
            line = "\n".join([line, *detail_lines(runs, cwd, repo)])
        return line
    except NoPR:
        return None
    except Unknown as e:
        return "CI unknown on %s: %s" % (ident, e)
    except Exception as e:
        return "CI unknown on %s: %s: %s" % (ident, type(e).__name__, e)


def watch_merge_ready(number, folder, deadline, lock_dir, background=False):
    """-> the one output line of the watch a `merge <number> --ready` starts, or None when it starts none. It is the ready
    watch (`watch_pr`, background as it takes it)."""
    return watch_pr(number, "", folder, deadline, lock_dir, background=True) if background \
        else watch_pr(number, "", folder, deadline, lock_dir)


def merge_calls(command, tool_name, cwd):
    """-> [(number, folder)] for each `merge <N> --confirm` in the shell command, folder as `_merge_folders` reads it. The
    numbers are those stall_watch `ci_events` reads: the one recogniser of that call (a quoted or heredoc `--confirm`, a
    check mode and an unknown flag are no merge there). A `gh pr merge` is one of its events too, so only a number is
    kept: a branch or an empty ref names no PR to read."""
    import stall_watch
    record = {"type": "assistant", "cwd": cwd, "message": {"content": [
        {"type": "tool_use", "id": "ci_wake", "name": tool_name, "input": {"command": _spaced(command)}}]}}
    found = [e[1] for e in stall_watch.ci_events(record) if e[0] == "merge" and e[3] == "now" and e[4] is True and e[1].isdigit()]
    return _merge_folders(list(dict.fromkeys(found)), command, tool_name == "PowerShell", cwd, "--" + CONFIRM_WORD)


def queues(pr, repo, cwd):
    """True when the PR's base branch has a merge_queue rule: one REST read of the base's rules."""
    slug, tail = repo_route(repo)
    try:
        rules = gh_json(["api", "repos/%s/rules/branches/%s" % (slug, pr.get("baseRefName") or MERGE_BASE_DEFAULT), *tail], cwd)
    except RateLimited:
        raise   # the rules were never read: unknown names the rate limit, not a silent end at the deadline
    except Unknown:
        return False   # a refused read leaves the watch as it was before queues: an open PR is silent, a merged one watches its push run
    return isinstance(rules, list) and any(isinstance(r, dict) and r.get("type") == "merge_queue" for r in rules)


def epoch(text):
    """-> the epoch seconds of a GitHub timestamp."""
    return datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp()


def red_run(run):
    """True when a run completed red."""
    return run["status"] == "completed" and run["conclusion"] not in GOOD + ("cancelled",)


def group_runs(repo, cwd):
    """-> the repo's newest 100 merge_group runs, every PR's: one run list."""
    return gh_json(["run", "list", "--event", "merge_group", "--limit", "100", *(["-R", repo] if repo else []),
                    "--json", RUN_FIELDS + ",headBranch,createdAt"], cwd)


def queue_runs(listed, number, since=None):
    """-> the runs of PR `number` among `listed` (group_runs), newest first. The queue names each run's branch
    gh-readonly-queue/<base>/pr-<n>-<sha>; the `-` after the number keeps pr-43990- out of pr-4399-. since: a red run
    created before this epoch second is from an earlier queueing, so it is left out."""
    mine = re.compile(r"^gh-readonly-queue/[^/]+/pr-%s-" % re.escape(number))
    return [r for r in listed if mine.match(r.get("headBranch") or "")
            and not (since is not None and red_run(r) and r.get("createdAt") and epoch(r["createdAt"]) < int(since))]


def queue_removed(number, repo, cwd, since=None):
    """-> True when the PR's latest merge-queue event is a removal, False when it is an add, None when neither shows or
    the read failed. since: a removal before this epoch second is from an earlier queueing, so None. The events come
    oldest first, so every page is read."""
    slug, tail = repo_route(repo)
    try:
        pages = gh_json(["api", "repos/%s/issues/%s/events?per_page=100" % (slug, number), "--paginate", "--slurp", *tail], cwd)
        last = [e for page in pages for e in page if e.get("event") in (QUEUE_ADDED, QUEUE_REMOVED)][-1:]
        if not last:
            return None
        if last[0]["event"] == QUEUE_ADDED:
            return False
        if since is not None and epoch(last[0]["created_at"]) < int(since):
            return None
        return True
    except RateLimited:
        raise
    except (Unknown, NoPR, AttributeError, KeyError, TypeError, ValueError):
        return None


def run_jobs(run_id, repo, cwd):
    """-> every job of the run, CI steps included: one paginated REST read. Raises Unknown when it cannot run or has another
    shape. guard_run_cancel.read_jobs makes the same read through the merge tool's Host and turns each error into a reason,
    so a rate limit would not be waited out as gh_read does."""
    slug, tail = repo_route(repo)
    pages = gh_json(["api", "repos/%s/actions/runs/%s/jobs?per_page=100" % (slug, run_id), "--paginate", "--slurp", *tail], cwd)
    try:
        jobs = [job for page in pages for job in page["jobs"]]
        for job in jobs:
            job["name"], job["status"], job["id"], [(step["name"], step["status"]) for step in job["steps"]]
    except (KeyError, TypeError):
        raise Unknown("the jobs read of run %s has an unexpected shape" % run_id)
    return jobs


class StuckJob:
    """Judges whether one job that looks dead holds a queue run (decision ci-wait-reads-run-status). One per watch, reset
    when the watched run changes. All three must hold: the run is in progress, one job is not completed, it is in progress
    and another completed; no job ended and no CI step of that job started or ended for more than HANG_SECONDS_DEFAULT;
    and each CI step of it in progress stood longer than its time in the newest green queue run that ran it, plus the same.
    `unknown` is why the last look could not judge, else "". At most one jobs read per look. While green runs are read
    for a reference, the watched run is still read once per HANG_SECONDS_DEFAULT, and a green run whose read failed waits
    behind those tried less often."""

    def __init__(self):
        self.reset(None)

    def reset(self, run_id):
        from _nowindow import HANG_SECONDS_DEFAULT  # the one hang definition (decision hang-stop)
        self.window = HANG_SECONDS_DEFAULT
        self.run_id = run_id
        self.due_at = 0           # the epoch second before which the held run is not read again
        self.held_at = 0          # the epoch second of the last read of the held run, tried or done
        self.standing = []        # (job name, step name, start) of the steps to compare, once nothing moved for the window
        self.moved = 0
        self.refs, self.seen = {}, set()   # {(job, step): seconds} from the green runs read, and their ids
        self.tries = {}           # {green run id: reads tried}
        self.failed = self.unknown = self.refusal = ""   # refusal: why the last failed green read failed
        self.mine = False         # the stuck run is this session's own PR: that PR's watch speaks

    def missing(self):
        return [(job, step) for job, step, _ in self.standing if (job, step) not in self.refs]

    def due(self):
        return max([self.moved] + [start + self.refs[job, step] for job, step, start in self.standing]) + self.window

    def look(self, run, listed, repo, cwd):
        """-> {job, id, step, start, took, failed: names of the failed jobs} of a job that looks dead, else None. `run` is
        the watched run and `listed` the run list it came from."""
        if run["databaseId"] != self.run_id:
            self.reset(run["databaseId"])
        if self.mine or run.get("status") != "in_progress" or not run.get("createdAt") \
                or time.time() < epoch(run["createdAt"]) + self.window:
            return None
        greens = sorted((r for r in listed if r.get("status") == "completed" and r.get("conclusion") == "success"
                         and r.get("workflowName") == run.get("workflowName")), key=lambda r: r["databaseId"], reverse=True)
        unread = sorted((r["databaseId"] for r in greens if r["databaseId"] not in self.seen),
                        key=lambda i: self.tries.get(i, 0))   # stable: newest first among equals
        # the standing step can end during a search, so the held run is read again each window
        search = bool(self.missing() and unread) and time.time() < self.held_at + self.window
        hit = None
        try:
            if search:
                self.tries[unread[0]] = self.tries.get(unread[0], 0) + 1
                self.read_green(unread[0], repo, cwd)
            elif time.time() >= self.due_at:
                self.held_at = time.time()
                hit = self.read_held(run_jobs(run["databaseId"], repo, cwd))
            else:
                return None   # nothing read: the last answer stands
            self.failed = ""
        except RateLimited:
            raise
        except (Unknown, AttributeError, KeyError, TypeError, ValueError) as e:
            self.failed = str(e) or type(e).__name__
            if search:
                self.refusal = self.failed
        self.unknown = self.failed
        if not self.unknown and self.missing():
            job, step = self.missing()[0]
            read = len([r for r in greens if r["databaseId"] in self.seen])
            refused_only = read < len(greens) and all(r["databaseId"] in self.seen or r["databaseId"] in self.tries
                                                      for r in greens)
            self.unknown = ("no green queue run in the list ran CI step %s of job %s" % (step, job) if read == len(greens)
                            else self.refusal if refused_only and self.refusal
                            else "read %d of %d green queue runs, and none of them ran CI step %s of job %s"
                            % (read, len(greens), step, job))
        return hit

    def read_green(self, run_id, repo, cwd):
        """Keeps the time of each CI step of the run that succeeded and has both times: the reference of that step."""
        for job in run_jobs(run_id, repo, cwd):
            for step in job["steps"]:
                if step.get("conclusion") == "success" and step.get("started_at") and step.get("completed_at"):
                    self.refs.setdefault((job["name"], step["name"]), int(epoch(step["completed_at"]) - epoch(step["started_at"])))
        self.seen.add(run_id)
        if self.standing and not self.missing():
            self.due_at = self.due()

    def read_held(self, jobs):
        """Judges one read of the watched run's jobs, and sets when the next one can tell something new."""
        now = time.time()
        self.standing, self.due_at = [], now + self.window
        unfinished = [job for job in jobs if job["status"] != "completed"]
        if len(unfinished) != 1 or len(jobs) < 2 or unfinished[0]["status"] != "in_progress":
            return None
        job = unfinished[0]
        ends = [other.get("completed_at") for other in jobs if other is not job]
        ends += [step.get(key) for step in job["steps"] for key in ("started_at", "completed_at")]
        self.moved = max((epoch(text) for text in ends if text), default=now)
        if now - self.moved <= self.window:
            self.due_at = self.moved + self.window
            return None
        self.standing = [(job["name"], step["name"], epoch(step["started_at"]))
                         for step in job["steps"] if step["status"] == "in_progress"]
        if not self.standing or self.missing():
            return None
        if now <= self.due():
            self.due_at = self.due()
            return None
        self.due_at = now   # a hit this session does not report is judged again at the next look
        _, step, start = min(self.standing, key=lambda row: row[2])
        return {"job": job["name"], "id": job["id"], "step": step, "start": start, "took": self.refs[job["name"], step],
                "failed": [j["name"] for j in jobs if j["status"] == "completed" and j.get("conclusion") not in GOOD]}


def ahead(run, listed):
    """-> the unfinished run of the queue entry directly ahead of `run`, else None: a queue branch ends in that entry's head."""
    sha = (run.get("headBranch") or "").rsplit("-", 1)[-1]
    going = [r for r in listed if r.get("headSha") == sha and r.get("status") == "in_progress"]
    return max(going, key=lambda r: r["databaseId"], default=None)


def stuck_lines(number, pr, run, hit, repo, cwd):
    """-> the wake of a queue run that a job which looks dead holds, as `\n`-joined lines, or None when the run is of the
    entry ahead and this session opened that PR. For the entry ahead it reads that PR once, for its session."""
    import local_time  # the one home of the clock's text
    slug, tail = repo_route(repo)
    owner = re.match(r"gh-readonly-queue/[^/]+/pr-(\d+)-", run["headBranch"]).group(1)
    since = local_time.central_hhmm(datetime.fromtimestamp(hit["start"], timezone.utc))
    job = "Job: %s (%s). CI step: %s, since %s. It took %d s in the last green run that ran it." % (
        hit["job"], hit["id"], hit["step"], since, hit["took"])
    failed = ", ".join(hit["failed"])
    if owner == str(number):
        lines = ["PR %s is stuck in the merge queue: run %s waits for one job, and that job looks dead."
                 % (number, run["databaseId"]), job]
        cancel = " ".join(["gh api -X POST repos/%s/actions/runs/%s/cancel" % (slug, run["databaseId"]), *tail])
        if failed:
            lines += ["Failed in this run: %s. Fix that red before you queue the PR again." % failed,
                      "Cancel the run: " + cancel]
        else:
            lines += ["1. Cancel the run: " + cancel,
                      "2. When the run has ended, queue it again: run merge %s --confirm%s"
                      % (number, head_flag(pr.get("headRefOid")))]
        return "\n".join(lines + ["This watch has ended. If you do not cancel, set one check-in for PR %s." % number])
    try:
        import own_session  # the one reader of the session a PR's text names
        body = gh_json(["api", "repos/%s/pulls/%s" % (slug, owner), *tail], cwd).get("body")
        named = own_session.body_session(body)
        if named and own_session.own_session_line() == own_session.BODY_LINE_LEAD + named:
            return None   # the session it names, not one it only links: that PR's own watch speaks
        who = ("Mail the session of PR %s. Session: %s. Do not cancel its run." % (owner, named) if named
               else "The text of PR %s names no session. Do not cancel its run." % owner)
    except RateLimited:
        raise
    except (Unknown, AttributeError) as e:
        who = "The session of PR %s is unknown: %s. Do not cancel its run." % (owner, " ".join(str(e).split())[:160])
    lines = ["PR %s is green and waits behind PR %s in the merge queue: run %s of PR %s waits for one job, and that job looks dead."
             % (number, owner, run["databaseId"], owner), job]
    if failed:
        lines.append("Failed in that run too: %s." % failed)
    return "\n".join(lines + [who, "This watch has ended: set one check-in for PR %s." % number])


def watch_queue(pr, number, repo, cwd, deadline, lock_dir, background=False, since=None):
    """-> the one wake line of a PR on a base with a merge queue, or None when no watch starts. Each poll, on the `pauses`
    schedule, lists the repo's merge_group runs once, then reads the PR again. A job that looks dead (StuckJob) in the PR's
    own run, or, while that run is green, in the run of the entry directly ahead, wakes once (`stuck_lines`). A PR that merges while watched wakes
    `merged as <sha>` (`watch_merge` sends a PR already merged at its first read to the main watch, not here). A group run that completed red wakes red with
    its failed jobs, and says ejected when the PR is closed unmerged. With no red run, a PR whose events show it removed
    from the queue (`queue_removed`) and that still reads unmerged wakes `dropped`; the events are not read while the
    newest group run is still going, except on a closed PR and before `still queued`. A failed events read keeps the last
    answer. Otherwise a closed PR, or an open one with no group run inside QUEUE_WINDOW whose events do not show it queued,
    ends silent. background: the confirm ran in the
    background, so its PR may not be queued yet: a run that never shows is waited on to the deadline, not QUEUE_WINDOW,
    and then ends silent. since: see queue_removed and queue_runs.
    The queue lock is taken at the first poll for a foreground confirm, and for a background one only when a group run
    shows or it wakes on a drop. The deadline wakes `still queued` once a group run or a queued event has shown."""
    gaps = pauses()
    window = deadline if background else time.monotonic() + QUEUE_WINDOW
    locked = False
    queued = False   # the last events answer: a failed read says nothing, so it must not end the watch
    stuck = StuckJob()
    while True:
        sha = pr.get("mergeCommitSha")
        if pr["state"] == "MERGED" and isinstance(sha, str) and sha:
            return "PR %s merged as %s: run merge %s --confirm%s" % (number, sha[:9], number, head_flag(pr.get("headRefOid")))
        if not locked and not background:
            if not lock_key("queue-%s-%s" % (repo or pr["url"], number), lock_dir):
                return None
            locked = True
        listed = group_runs(repo, cwd)
        runs = queue_runs(listed, number, since)
        if not locked and runs:   # background: nothing is held until a group run shows
            if not lock_key("queue-%s-%s" % (repo or pr["url"], number), lock_dir):
                return None
            locked = True
        red = max(runs, key=lambda r: r["databaseId"], default=None)   # the newest run only: an older ejection's red run is stale
        if red is not None and red_run(red):
            viewed = [gh_json(["run", "view", str(red["databaseId"]), *(["-R", repo] if repo else []), "--json",
                               "databaseId,name,status,conclusion,jobs"], cwd)]
            line = verdict(red["headSha"], viewed)
            if line.startswith("CI red "):
                line = ("PR %s ejected from the merge queue: %s" % (number, line) if pr["state"] == "CLOSED"
                        else "%s (merge queue, PR %s)" % (line, number))
                return "\n".join([line, *detail_lines(viewed, cwd, repo)])
        left = deadline - time.monotonic()
        going = red is not None and red["status"] != "completed"
        removed = None
        if pr["state"] != "MERGED" and (not going or left <= 0 or pr["state"] == "CLOSED"):   # a closed PR may end the watch now
            removed = queue_removed(number, repo, cwd, since)
        if removed is not None:
            queued = not removed
        if removed:
            time.sleep(REMOVAL_SETTLE)   # never cut at the deadline: a merge's own removal would read as a drop
            pr = read_pr(number, repo, cwd, merge=True)
            if pr["state"] == "MERGED":
                continue
            if not locked and not lock_key("queue-%s-%s" % (repo or pr["url"], number), lock_dir):
                return None
            return "PR %s dropped from the merge queue, not merged" % number
        if pr["state"] == "CLOSED":
            ended = removed is not None or not queued or left <= 0   # only a failed read of a queued PR earns another poll
        else:
            ended = not queued and not runs and window - time.monotonic() <= 0
        if ended:
            return None   # closed with no drop to report, or never queued
        watched = None
        if pr["state"] == "OPEN" and red is not None:
            mine = [r for r in runs if r["headSha"] == red["headSha"]]
            going_on = [r for r in mine if r["status"] == "in_progress"]
            if going_on:
                watched = max(going_on, key=lambda r: r["databaseId"])
            elif all(r["status"] == "completed" and r["conclusion"] in GOOD for r in mine):
                watched = ahead(red, listed)
        hit = stuck.look(watched, listed, repo or repo_of_url(pr.get("url")), cwd) if watched is not None else None
        if hit is not None:
            woke = stuck_lines(number, pr, watched, hit, repo or repo_of_url(pr.get("url")), cwd)
            if woke is not None:
                return woke
            stuck.mine = True
        if left <= 0:
            line = "PR %s still queued at the deadline" % number
            if watched is not None and stuck.unknown and not stuck.mine:
                line += ". Whether a job is stuck is unknown: %s" % stuck.unknown
            return line
        time.sleep(min(next(gaps), left))
        pr = read_pr(number, repo, cwd, merge=True)


def watch_merge(number, repo, cwd, deadline, lock_dir, background=False):
    """-> the one output line of a merge watch, or None when it starts no watch or the verdict needs no person. The PR is
    read once by REST. On a base with no merge queue, a MERGED PR with a merge commit sha is watched (a refused or
    unlanded confirm reads open). A PR that is not MERGED is not watched, unless the confirm ran in the background: its
    first read comes at launch, so the watch reads the PR again (`read_until`) with no lock, once per pause to the deadline,
    until it reads MERGED. The merge commit's own lock then decides. On a queue base, a PR that is not MERGED is watched (`watch_queue`), and one already MERGED
    at the first read is the after-merge confirm: it starts the main watch."""
    ident = "PR" + number
    since = time.time() - (0 if background else REMOVAL_LOOKBACK)   # before the first read: a later removal is this confirm's
    try:
        flows = checkout_flows(cwd)   # read before the first wait
        pr = read_pr(number, repo, cwd, merge=True)
        sha = pr.get("mergeCommitSha")
        merged = pr["state"] == "MERGED" and isinstance(sha, str) and bool(sha)
        if pr["state"] == "MERGED" and not merged:
            return None
        repo = repo_of_url(pr.get("url")) or repo
        read_repo = repo
        if queues(pr, repo, cwd) and not merged:
            return watch_queue(pr, number, repo, cwd, deadline, lock_dir, background, since)
        # On a queue base a PR already merged at this first read is the after-merge confirm (a PR just enqueued cannot merge
        # before the read: the queue runs its group checks first), so it is watched like a merge on a base with no queue.
        if not merged:
            if not background or pr["state"] != "OPEN":
                return None
            pr = read_until(pr, lambda p: p["state"] == "MERGED" and bool(p.get("mergeCommitSha")), read_repo, cwd, deadline, merge=True)
            if pr is None:
                return None
            sha = pr["mergeCommitSha"]
        ident = sha[:9]
        from guard_merge import merge_module
        if not flows:
            return None   # no CI in this checkout: no push run to wait for
        merge = merge_module()
        if merge is None:
            raise Unknown("the merge tool (main_run_verdict) could not be loaded")
        if not lock_key("merge-%s-%s" % (repo or pr["url"], sha), lock_dir):
            return None
        ignore, line = merge.main_run_ignored(sha, cwd)
        if ignore is None:
            return line   # the merge config cannot be read: no run can be left out of the verdict, so wake at once as unknown
        base = pr.get("baseRefName") or MERGE_BASE_DEFAULT
        starts_none = lambda rev: no_run_can_start(rev, cwd, base, merged=True, ignore=set(ignore))
        if starts_none(sha):
            # a later merge of the same push may start the run that covers this one; the base's tip (fetched above) is read first, so a repo with no push run costs no API read
            if starts_none("refs/remotes/origin/" + base):
                return None   # no push to the base starts a run that the verdict reads
            head = merge.main_run_covering(sha, cwd, ignore)[0]
            if head and starts_none(head):
                return None
        wait_for(sha, cwd, deadline, repo, push=True, ignore=set(ignore), cover=lambda: merge.main_run_covering(sha, cwd, ignore))
        gaps = pauses()
        while True:
            # A fresh Host each read: Host memoizes its GETs, so a kept one would answer the same run state again.
            # main_run_judged is how `merge --main-run` reads it: the folder's repo, with the merge config's merge.ignoreChecks (read once above), so a green pages run never stands in for the checks run.
            outcome, line = merge.main_run_judged(sha, cwd, ignore=ignore)
            left = deadline - time.monotonic()
            # the verdict's reads are the merge tool's own: their retries can run out in a rate limit
            if outcome != merge.RUN_UNKNOWN or left <= 0 or not (RUN_STILL_GOING.search(line) or rate_limited_verdict(line, merge)):
                break   # any other unknown (a refused read, no run on the page) wakes at once
            time.sleep(min(next(gaps), left))   # a run the verdict reads (this one, its covering run, the one before) is still going, or a rate limit refused a read
        silent = (merge.RUN_NO_VERDICT, merge.RUN_CARRIED, merge.RUN_SUPERSEDED)
        return None if outcome in silent else line
    except NoPR:
        return None
    except Unknown as e:
        return "main run %s: unknown. %s" % (ident, e)
    except Exception as e:
        return "main run %s: unknown. %s: %s" % (ident, type(e).__name__, e)


def preload(merge):
    """Loads what a watch imports only after its wait, while the tree it runs from is there: on Windows merge/install_from_main.sh
    `prune_trees` holds no folder for a live process, and removes it after two later installs. A load that fails is left to the read
    that needs it."""
    try:
        import file_lock  # noqa: F401  lock_key takes the main watch's lock after the wait
    except Exception:
        pass
    try:
        if merge is not None:
            merge.load_clear_rule()
    except Exception:
        pass


def main():
    data = json.load(sys.stdin)
    if not isinstance(data, dict):
        return 0
    if data.get("tool_name") not in SHELL_TOOLS + (MCP_READY_TOOL,):
        from guard_merge import CREATE_PR_MCP_TOOL   # the one home of the MCP create tool's name
        if data.get("tool_name") != CREATE_PR_MCP_TOOL:
            return 0
    # A folder that is gone stays named: gh then refuses a call with no repo, and never reads the process folder's repo.
    cwd = data.get("cwd") if isinstance(data.get("cwd"), str) and data["cwd"] else None
    calls, merges, ready_merges, drafts, claims = [], [], [], [], []
    background = False   # a shell call run in the background: its PR is read at launch, before the call has done its work
    if data["tool_name"] == MCP_READY_TOOL:
        calls = [(selector, repo, None, cwd) for selector, repo in mcp_ready_calls(data.get("tool_input"))]
    elif data["tool_name"] not in SHELL_TOOLS:   # the MCP create
        drafts = mcp_draft_calls(data.get("tool_input"), data.get("tool_response"))
    else:
        command, reply = data["tool_input"]["command"], data.get("tool_response")
        background = data["tool_input"].get("run_in_background") is True
        pushed = PUSH_WORD in command and (background or any("->" in text for text in streams(reply)))
        created = CREATE_WORD in command
        if not (READY_WORD in command or CONFIRM_WORD in command or pushed or created):
            return 0   # no call that starts a watch can hide here: no import, so a broken install wakes no `ls`
        ready = ready_folders(command, data["tool_name"] == "PowerShell", cwd) if READY_WORD in command else []
        calls = [(selector, repo, None, folder) for selector, repo, folder in ready]
        ready_merges = merge_ready_calls(command, cwd, data["tool_name"]) if READY_FLAG in command else []
        merges = merge_calls(command, data["tool_name"], cwd) if CONFIRM_WORD in command else []
        folders = dict(merges)   # the folder of a claim: its merge call's, else (`make merge`) the call's own
        claims = [(n, sha, folders.get(n, cwd)) for n, sha in claim_heads(reply).items()] if CONFIRM_WORD in command else []
        merges = [m for m in merges if m[0] not in [c[0] for c in claims]]   # a claim step merged nothing
        if pushed or created:
            powershell = data["tool_name"] == "PowerShell"   # a backgrounded call has no output to read
            drafts = background_pushes(command, powershell, cwd) if background else draft_calls(command, powershell, reply, cwd)
    calls += [(selector, repo, draft, cwd) for selector, repo, draft in drafts]
    if not calls and not merges and not ready_merges and not claims:
        return 0
    try:
        budget = float(os.environ.get("CI_WAKE_DEADLINE") or DEFAULT_DEADLINE)
    except ValueError:
        budget = DEFAULT_DEADLINE
    deadline = time.monotonic() + budget
    lock_dir = os.environ.get("CI_WAKE_LOCK_DIR") or os.path.join(tempfile.gettempdir(), "ci-wake-locks")
    from guard_merge import merge_module
    preload(merge_module())   # load once here, before the threads
    lines = [None] * (len(calls) + len(merges) + len(ready_merges) + len(claims))

    wait = {"background": True} if background else {}   # the PR may not show the call's work yet

    def work(i, selector, repo, draft, folder):
        lines[i] = watch_pr(selector, repo, folder, deadline, lock_dir, *([draft] if draft else []), **wait)

    def work_merge(i, number, folder):
        lines[i] = watch_merge(number, "", folder, deadline, lock_dir, **wait)

    def work_ready_merge(i, number, folder):
        lines[i] = watch_merge_ready(number, folder, deadline, lock_dir, **wait)

    def work_claim(i, number, sha, folder):
        lines[i] = watch_pr(number, "", folder, deadline, lock_dir, claim=sha)

    threads = [threading.Thread(target=work, args=(i, *call), daemon=True) for i, call in enumerate(calls)]
    threads += [threading.Thread(target=work_merge, args=(len(calls) + i, *call), daemon=True)
                for i, call in enumerate(merges)]
    threads += [threading.Thread(target=work_ready_merge, args=(len(calls) + len(merges) + i, *call), daemon=True)
                for i, call in enumerate(ready_merges)]
    threads += [threading.Thread(target=work_claim, args=(len(lines) - len(claims) + i, *call), daemon=True)
                for i, call in enumerate(claims)]
    READ_DEADLINE[0] = deadline   # every gh read of the watch waits out a rate limit to this deadline (gh_read)
    try:
        for t in threads:
            t.start()
        for t in threads:
            t.join()
    finally:
        READ_DEADLINE[0] = None
    return emit([x for x in lines if x])


if __name__ == "__main__":
    try:
        import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
        utf8_streams.force_utf8_streams()
        code = main()
        if code:
            sys.stderr.flush()   # only after a write: a broken stderr must not wake a silent run
    except BaseException as e:   # never exit 1: an unread CI is an unknown, not a silent failure
        code = emit(["CI unknown on ?: %s: %s" % (type(e).__name__, e)])
    os._exit(code)   # a daemon thread or a killed gh child must not hold the process open
