#!/usr/bin/env python3
"""Cases for hooks/ci_wake.py. Standard library only, and no test runner.

Run it from the repository root:

    python hooks/test_ci_wake.py                    every case
    python hooks/test_ci_wake.py <case_name>...     only the named `case_` functions, on the same fixtures
    python hooks/test_ci_wake.py --list             the names

The hook is a PostToolUse command hook for the Bash and PowerShell tools, registered with
`asyncRewake: true`. Claude Code runs it in the background. Exit 2 wakes the session, and its
stderr shows as a system reminder. Every case but the `watch_run` cases runs the real hook as a
subprocess, with the hook JSON on stdin and its stdout and stderr written to files. The `watch_run`
cases import the module and swap its `gh`, `time`, `subprocess` and `shutil` for fakes: no gh runs
and no wait is real.

Decision ci-wait-reads-run-status, section "The CI wake-up":
- A ready call starts a watch: the shell `gh pr ready <N>`, or a GitHub MCP update_pull_request call
  with draft false. So does a push that moves the head of an open draft PR's branch, and a
  `gh pr create --draft` (or the MCP create_pull_request with draft true) that made the PR. The watch
  reads the head the push printed (git's `old..new branch -> branch` line on stderr), never an older one.
  Any other push starts none, and makes at most one gh call: the PR read by branch. A push git refused
  (`! [rejected]`) starts none.
- A `git push` run with run_in_background gets no output, so the hook takes the pushed branch's local tip at launch,
  re-reads the PR's head on the pauses schedule until it equals that tip, then watches as for a foreground push. A
  refspec whose local source does not resolve starts none.
- Each `gh pr ready` in one command gets its own watch, in one process. The hook prints one
  verdict line per PR, then exits 2 once. A red line is followed by its detail lines: the failing
  lines of the first red job (at most 12, each at most 200 characters), or one `log unread:` line.
- Text inside quotes, inside a heredoc body, or after an unquoted `#` is no command. A lone quote
  in earlier text does not hide a later `gh pr ready`. A `#` inside quotes is no comment.
- A failed job wakes the watch at the first status read that shows it, while the run goes on. The
  line names the failed jobs known so far.
- The watch has its own deadline. A run still pending at the deadline wakes with exit 2 and a
  "still running" line.
- One watcher runs per PR. A second watcher for the same PR exits 0 with no output and no watch.
  A killed watcher, or a finished one, releases the PR.
- Any uncaught error exits 2 with one "unknown" line, never exit 1.
- A head that no run can start for wakes once, exit 2, with one CI line on the head sha7. That line is
  what closes the CI wait in the transcript. An unreadable workflow list writes no such line.
- `merge N --confirm` on a merged PR watches the push run of the merge commit, not the PR head. The
  merge tool's verdict on that commit (merge/merge_main_run.py main_run_verdict, faked by VERDICT_LAUNCHER here)
  decides the wake: exit 2 with the line `main run <sha9>: <outcome>` for green and the five outcomes that need a
  person, exit 0 with no output for no verdict, carried and superseded. An unmerged PR on a base with no merge_queue rule reads
  the PR once and the base's rules once, and starts no run watch. A merge that is not `--confirm` reads
  nothing. An open PR on a base with a merge_queue rule is watched on its merge_group run (the queue cases).

Decision ci-wait-reads-run-status ("CI waits read the run status"): the hook never runs
`gh run watch` (one watch made 131 API calls in 60 s). `watch_run` reads `gh run view <id> --json
status` at once, then every 30 s for 4 minutes, then at growing gaps of 120 s at most, and returns when
the status is `completed`, when a job has failed, or when the deadline passes (55 minutes): its last
pause ends at the deadline, never past it. The status read also asks for the run's jobs
(`--json status,jobs`), so a poll is still one call. Its jobs answer the failed-job wake without a second read. A call made at its deadline
or past it makes no read and returns at once. A failed or non-JSON read gets one retry after the
STATUS_PAUSE pause (decision ci-wait-reads-run-status). A second failed read raises Unknown, so the wake
line is `CI unknown`. A status that is not `completed` (in_progress, queued) means read again.

Verdict line, exit 2: `CI <green|red|cancelled> on <sha7>: <failing job names>`.
A cancelled run beside a run of the same name that ran, on the same head, reads as the ran one,
in either list order, completed or in progress (merge/merge.py Host.judge_runs). A cancelled
run with no such twin reads cancelled.
Unreadable gh: gh not on PATH, exit non-zero, or output that is not JSON. For a `gh pr ready`
that could start a watch, exit 2 with one line `CI unknown on <sha>: <reason>`. Never a silent exit 0.

Seams under test:
- CI_WAKE_MODULE: the module under test (default hooks/ci_wake.py beside this file).
- CI_WAKE_LOCK_DIR: the folder that holds the per-PR watch locks. Each case sets its own.
- CI_WAKE_DEADLINE: the watch budget in seconds. Unset, the hook uses its own default.
- The checkout: the folder the hook runs in holds the repo's .github/workflows/*.yml. A run_hook case gets its folder
  with checkout= (default CHECKOUT_DEFINES, the repo defines the rollup job; CHECKOUT_NO_JOB; CHECKOUT_NO_FOLDER for no
  .github folder). For wait_for, the cwd it is given is that folder; wait_for_on_fakes takes checkout= and passes one.
  The discriminator reads the files from the checkout only and makes no GitHub read for them.
  The checkout root is the nearest folder at or above the cwd that holds `.git` (a folder, or a file in a worktree).
  The root's workflow files decide; no folder above that root is read. A cwd with no `.git` above it is its own root.
- `watch_run(run_id, cwd, deadline)` keeps its signature (deadline: a time.monotonic() value). It
  reads through the module's `gh()`, reads the clock with the module's `time.monotonic`, pauses
  with the module's `time.sleep`, and makes no direct `subprocess` call.
- `wait_for(sha, cwd, deadline)` keeps its signature (deadline: a time.monotonic() value). Its gh reads
  go through the module's `gh()`, it reads the clock with the module's `time.monotonic`, and it pauses
  with the module's `time.sleep`. The pace and deadline cases run it in process on a fake clock.
- `time.sleep` in the hook process: a case run through FAST_SLEEP_LAUNCHER caps it at 0.05 s, so the
  30 s status pause costs 0.05 s there. Every pause of the hook must go through `time.sleep`.

The gh stub: a `gh` launcher in a temp folder, the only PATH entry for these cases, so no real gh
is ever reached. On Windows the launcher is `gh.cmd`, and a list-form subprocess call of "gh"
skips a .cmd stand-in (decision windows-list-argv-skips-shim). So the hook
must find gh with shutil.which. The stub answers `gh api repos/O/R/pulls/N` and
`gh api -X GET repos/O/R/pulls -F head=OWNER:BRANCH -f state=open` (it refuses any argument holding `&`) in the REST field names only (the cloud proxy
refuses GraphQL: every `gh pr ...` call and `gh api graphql` exit 1 with the proxy's 403 text), and the --json forms of `run list --commit SHA` and `run view <id>` from a JSON fixture. `run view`
prints only the fields `--json` names. `run watch` exits 1: the hook must never run it. The stub
writes every call to its own file beside the log (one file per call, so parallel calls never share one).
A run marked in_progress_at_list reads in progress at `run list` and as its fixture says at
`run view`. A run with ping_on_status_read: its status read (`run view <id> --json status`) first
connects to the localhost port in GH_STUB_READY_PORT, so a case can wait for that read with one
accept() and no polling. A run with fail_status_read: that read exits 1. A run with in_progress_reads N: its first N
`run view <id>` reads (any --json fields, counted from the call log) show it in progress with no
conclusion, and later reads show the fixture: a run that ends only after N reads. A run with
early_status S shows S (such as queued) in place of in_progress for those N reads. A run with
appears_at_list N: `run list` leaves it out until the Nth `run list` call of the case (counted from the call
log, all PRs together). A run with unfinished_to_list N: `run list` shows it in progress, with no
conclusion, up to the Nth `run list` call, and as its fixture says after. Fixture mode "error"
makes every call fail with exit 1. Mode "garbage" makes every call print non-JSON with exit 0.
A prs, runs or workflows entry with a `repo` field answers only a call that reaches that repo: a call
with its own -R or --repo (any spelling gh takes), else a PR URL selector's repo, else GH_REPO, else the
fixture's `cwd_repo`. An entry with no
`repo` answers every call. `workflows` is the `gh workflow list` answer (one active `checks` workflow
when absent); without --all only active entries answer. The fixture key `workflow_list` ("error",
"garbage" or "empty") changes that one call and no other. "empty" prints nothing and exits 0: the answer
gh 2.89.0 gives for a repo with no workflow. The fixture key `list_error_from` N makes every `run list`
from the Nth call of the case on exit 1 (HTTP 403), so a re-list can be refused after a judged run.
A gh api call that sends a non-GET method exits 1 and prints nothing on stdout. It writes one stderr line that
names the call, as `method_of` reads the method gh sends (a field flag with no --method GET is a POST). The
fixture key `api_writes_ok` is the only opt-in, for a case that truly writes. The run then reads every case's
call log once at the end and fails one check per distinct such call, with its count across the run, so a read
that forgets --method GET is red in any case, not only the case that checks it.

Draft run, then the real run: `gh pr create --draft` makes a run
whose jobs all skip, and `gh pr ready` makes the real run seconds later. A hook that lists the head
once waits on the draft run, reads it as skipped, and prints "CI red ...: workflow checks"
(judge_runs' "skipped, no job ran") before the real run shows. The cases below use these rules:
- A run that ends skipped is no run, whether the list showed it skipped or in progress.
- While no run that ran has been judged, the hook lists the head again, at most once per 30 s
  (STATUS_PAUSE). It keeps listing until its deadline: the last pause ends at the deadline.
  No list comes after the deadline. A list made at the deadline after that pause is allowed.
- A head with no real run at the deadline wakes with `CI unknown`, never red or green.
- A real run that failed still reads red, with its own failing job names.
- Green needs a completed `checks` run whose `all-jobs-passed` job passed (REQUIRED_CHECK), in a repo whose workflow
  files define that job. A repo whose workflow files define no such job (or have no .github/workflows folder) reads green
  by the run conclusions, as main does. The repo is the checkout the hook runs in, read from disk, with no GitHub read. A draft-era run
  (a `checks` run with that job skipped, or a green lane-touched-tests run) is never the green result: the
  watch keeps waiting for the real run, and a red job still wakes at once.
- After the first judged run, the hook re-lists the head once at once. A run visible at that re-list is
  judged too. Every later list is 30 s or more after the one before it, so a stream of new runs costs
  one list per 30 s.

Repo rules, each pinned by a case below:
- A GH_REPO set in the command (`export GH_REPO=o/r`, `$env:GH_REPO = ...`) names the repo of the hook's
  own gh calls, as a command prefix does.
- Every gh call of a watch passes the PR's repo as -R, the same one each time. A watch that reads runs
  from the folder's repo finds none, and says "no run yet" for a PR whose CI passed.
- A repo with no active workflow starts no watch: no output, exit 0, no run read. The hook asks
  `gh workflow list -R <repo>` for that.
- A repo with an active workflow and no run on the head still wakes "CI unknown on <sha7>: no run
  yet" at the deadline. That is the real alert.
- A failed `gh workflow list` read is not "no workflows": the watch runs as it does today.

Cloud route (ci-wake-mcp-ready): a GitHub MCP update_pull_request call with draft false marks a PR
ready. It starts a watch on the PR's own repo, from the owner and repo of tool_input. A call with no
draft field, or with draft true, starts none.

Scratch files live in one temp directory, removed at exit.
"""

import atexit
import contextlib
import importlib.util
import io
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import types
import unittest
from datetime import datetime, timezone
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lint"))
import _test_git  # noqa: E402,F401  test-run signing opt-out (lint/_test_git.py)
import _test_temp  # noqa: E402,F401  drops the caller's MAILBOX_REPO, so no run reaches the real mail repo
sys.path.insert(0, os.path.join(HERE, "..", "testing"))
import cost_probe  # noqa: E402  the shared cost counters (testing/cost_probe.py)
sys.path.insert(0, HERE)
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "testing"))
from claim_line import claim_line  # noqa: E402  the merge tool's claim line (testing/claim_line.py)
from required_check import REQUIRED_CHECK  # noqa: E402  the one home of the required check name (hooks/required_check.py)
# Absolute: each case runs the hook with its own temp folder as cwd, so a relative path breaks there.
MODULE = os.path.abspath(os.environ.get("CI_WAKE_MODULE") or os.path.join(HERE, "ci_wake.py"))
PY = sys.executable
TIMEOUT = 30  # seconds; a hook that hangs fails its case, it does not stall the run
SHA = "9f3c2a1b7d4e5f60718293a4b5c6d7e8f9012345"
SHA7 = SHA[:7]
SHA_B = "1a2b3c4d5e6f708192a3b4c5d6e7f80910111213"  # the head of PR 13
SHA7_B = SHA_B[:7]

TMP = tempfile.mkdtemp(prefix="ci-wake-test-")
atexit.register(shutil.rmtree, TMP, True)
BIN = os.path.join(TMP, "bin")
os.makedirs(BIN)
EMPTY_HOME = os.path.join(TMP, "home")  # an empty folder for HOME and USERPROFILE: gh() reads ~/.claude/bin/gh from HOME
os.makedirs(EMPTY_HOME)

STUB_SRC = r'''
import json, os, socket, sys, time

def flag(args, name):
    for i, a in enumerate(args):
        if a == name and i + 1 < len(args):
            return args[i + 1]
        if a.startswith(name + "="):
            return a[len(name) + 1:]
    return None

def is_repo_flag(a):
    """True for one argv token that names a repo: -R or --repo (the value is the next token), or a token
    that carries its value, as -Ro/r, -R=o/r and --repo=o/r do."""
    return a in ("-R", "--repo") or a.startswith("--repo=") or (a.startswith("-R") and not a.startswith("--"))

def strip_repo(args):
    """The words of one gh call without its repo flag and value, so the verb, the id and the key read the
    same wherever the flag sits. log_call keeps the raw argv: the -R check reads that."""
    out, skip = [], False
    for a in args:
        if skip:
            skip = False
        elif a in ("-R", "--repo"):
            skip = True
        elif not is_repo_flag(a):
            out.append(a)
    return out

def api_repo(args):
    """The repo in the path of a `gh api repos/OWNER/REPO/...` call, else None. A {owner}/{repo} placeholder
    names none: gh fills it from the folder."""
    plain = strip_repo(args)
    path = next((a for a in plain[1:] if a.startswith("repos/")), "") if plain[:1] == ["api"] else ""
    parts = path.split("/")
    if len(parts) > 2 and parts[0] == "repos" and "{" not in parts[1] + parts[2]:
        return parts[1] + "/" + parts[2].split("?")[0]
    return None

def method_of(args):
    """The HTTP method gh sends for a `gh api` call. An explicit -X or --method names it, in any case, and
    -XGET, --method=GET and -X=GET count too. With no explicit method, a field flag (-f, -F, --field,
    --raw-field, --input) makes it a POST, and no field makes it a GET, as gh picks it."""
    for i, a in enumerate(args):
        if a in ("-X", "--method") and i + 1 < len(args):
            return args[i + 1].upper()
        if a.startswith("--method="):
            return a[len("--method="):].upper()
        if a.startswith("-X") and not a.startswith("--") and len(a) > 2:
            return a[2:].lstrip("=").upper()
    for a in args:
        if a in ("-f", "-F", "--field", "--raw-field", "--input") or a.startswith(
                ("--field=", "--raw-field=", "--input=")) or (
                a[:2] in ("-f", "-F") and not a.startswith("--") and len(a) > 2):
            return "POST"
    return "GET"

def repo_of(args):
    """The repo a gh call names with its own flag, in any spelling gh takes, or None."""
    if api_repo(args):
        return api_repo(args)
    for i, a in enumerate(args):
        if a in ("-R", "--repo"):
            if i + 1 < len(args):
                return args[i + 1]
        elif a.startswith("--repo="):
            return a[len("--repo="):]
        elif a.startswith("-R") and not a.startswith("--"):
            return a[3:] if a.startswith("-R=") else a[2:]
    return None

def call_repo(args, fx):
    """The repo a gh call reaches, as gh picks it: its own -R or --repo or the repo in its api path,
    else GH_REPO, else the folder's repo: the fixture's folder_repos entry for the name of the folder gh runs in,
    else its cwd_repo."""
    named = repo_of(args)
    if named:
        return named
    folder = os.path.basename(os.getcwd())
    return os.environ.get("GH_REPO") or fx.get("folder_repos", {}).get(folder) or fx.get("cwd_repo", "")

def here(entry, args, fx):
    """True when a gh call reaches a fixture entry. An entry with no repo is in every repo."""
    if entry.get("repo") is None:
        return True
    return entry["repo"] == call_repo(args, fx)

DEFAULT_WORKFLOWS = [{"id": 1, "name": "checks", "path": ".github/workflows/checks.yml", "state": "active"}]

# The gh api flags that take a value. The word loop of main skips the value after each one.
API_VALUE_FLAGS = ("-X", "--method", "-f", "-F", "--field", "--raw-field", "--input", "-H", "--header",
                   "-q", "--jq", "--hostname")

_SEQ = [0]

def call_files(base):
    """The finished call files of one log, oldest first. The name starts with the time, zero padded."""
    folder, name = os.path.split(base)
    return sorted(os.path.join(folder, n) for n in os.listdir(folder)
                  if n.startswith(name + ".") and n.endswith(".json"))

def log_call(args):
    """One call, one file. The line is written under a .part name and renamed once whole, so a
    reader never sees half of one. A shared append lost lines when two processes wrote at once on
    Windows (CI run 38484705402 lost 2 of 8 calls)."""
    base = os.environ["GH_STUB_LOG"]
    while True:
        _SEQ[0] += 1
        stem = "%s.%020d.%d.%d" % (base, time.time_ns(), os.getpid(), _SEQ[0])
        try:
            fd = os.open(stem + ".part", os.O_WRONLY | os.O_CREAT | os.O_EXCL)
            break
        except FileExistsError:
            continue
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(json.dumps(args) + "\n")
    for _ in range(100):
        try:
            os.replace(stem + ".part", stem + ".json")
            return
        except PermissionError:   # Windows: a scanner may hold the new file for a moment
            time.sleep(0.02)
    raise OSError("gh stub: could not finish the call file " + stem)

def read_log(base):
    out = []
    for path in call_files(base):
        with open(path, encoding="utf-8") as f:
            out.append(json.loads(f.read()))
    return out

def view(r, listed, n=1):
    """One run as `gh --json` prints it. listed: the `run list` form, which has no jobs; n: the
    number of that `run list` call. A run marked in_progress_at_list reads in progress there, and as
    its fixture says at `run view`. So does a run with unfinished_to_list >= n."""
    hidden = listed and (bool(r.get("in_progress_at_list")) or n <= r.get("unfinished_to_list", 0))
    out = {"databaseId": r["databaseId"], "name": r["name"], "workflowName": r["workflowName"],
           "headSha": r["headSha"], "event": r["event"],
           "status": "in_progress" if hidden else r["status"],
           "conclusion": None if hidden else r["conclusion"]}
    if "headBranch" in r:   # a merge_group run names its queue branch, gh-readonly-queue/main/pr-<n>-<sha>
        out["headBranch"] = r["headBranch"]
    if "createdAt" in r:
        out["createdAt"] = r["createdAt"]
    if not listed:
        out["jobs"] = r["jobs"]
    return out

def listed_view(r, args, n):
    """A run as `run list` prints it: createdAt only when --json asks for it, as gh does."""
    out = view(r, True, n)
    if "createdAt" not in (args[args.index("--json") + 1].split(",") if "--json" in args else ()):
        out.pop("createdAt", None)
    return out

def views_of(key):
    """How many `run view <key>` calls the log holds, this one too (log_call ran first). Each gh
    call is a new process, so the log is the only count that outlives one."""
    return sum(1 for a in read_log(os.environ["GH_STUB_LOG"]) if strip_repo(a)[:3] == ["run", "view", key])

def lists_of():
    """How many `run list` calls the log holds, this one too, as views_of counts."""
    return sum(1 for a in read_log(os.environ["GH_STUB_LOG"]) if strip_repo(a)[:2] == ["run", "list"])

def ready_ping():
    port = os.environ.get("GH_STUB_READY_PORT")
    if port:
        socket.create_connection(("127.0.0.1", int(port)), timeout=10).close()

def rest_pr(p):
    """One fixture PR as the REST pulls API prints it: REST names only, no GraphQL name. A merged PR (merge_commit_sha
    set in the fixture) reads closed, with merged true and its merge commit's sha."""
    merged = bool(p.get("merge_commit_sha"))
    return {"number": p["number"], "draft": p["isDraft"], "state": "closed" if merged else p["state"].lower(),
            "html_url": p["url"], "head": {"ref": p["headRefName"], "sha": p["headRefOid"]}, "base": {"ref": p.get("base", "main")},
            "merged": merged, "merged_at": "2026-12-05T23:00:00Z" if merged else None,
            "merge_commit_sha": p.get("merge_commit_sha")}

def job_log(job_id, fx):
    """The job log read, `repos/O/R/actions/jobs/<id>/logs`: the fixture's text for that job (job_logs, keyed by the
    job id as a string). A job with no text prints nothing and exits 0. The fixture key log_error makes it refused."""
    if fx.get("log_error"):
        sys.stderr.write("HTTP 403: Resource not accessible by integration\n")
        return 1
    sys.stdout.write(fx.get("job_logs", {}).get(job_id, ""))
    return 0

def pull_number(plain):
    """The PR number of a `gh api repos/O/R/pulls/N` call, in its plain words, whichever repo the path names: the
    {owner}/{repo} placeholder (a call with no URL) or the PR's own repo (the watch's later reads). Else None."""
    if plain[:1] != ["api"] or len(plain) < 2:
        return None
    parts = plain[1].split("/")
    return parts[4] if len(parts) == 5 and parts[0] == "repos" and parts[3] == "pulls" else None

def list_branch(plain):
    """The head branch a `pulls` list read names (its head=OWNER:BRANCH field), else None."""
    for w in plain:
        if w.startswith("head="):
            return w.partition(":")[2]
    return None

def head_reads(p):
    """The reads of PR p so far, by its number or by its head branch, this one too (log_call ran first). The first read of a
    watch is by branch, its re-reads are by number, so both count toward head_until_read."""
    n = 0
    for a in read_log(os.environ["GH_STUB_LOG"]):
        plain = strip_repo(a)
        if pull_number(plain) == str(p["number"]) or list_branch(plain) == p["headRefName"]:
            n += 1
    return n

def pr_head_at(p):
    """A PR as its head reads at its read count (head_reads): head_before until head_until_read, then headRefOid. A PR with
    no head_until_read reads its headRefOid at every read."""
    if p.get("head_until_read") and head_reads(p) < p["head_until_read"]:
        return dict(p, headRefOid=p["head_before"])
    return p

def rest(path, full, args, fx):
    """The pulls endpoints: `repos/O/R/pulls/N`, and `repos/O/R/pulls` with fields head=OWNER:BRANCH, state=open.
    And the job log of `repos/O/R/actions/jobs/<id>/logs`."""
    parts = path.split("/")
    if len(parts) == 7 and parts[0] == "repos" and parts[3:5] == ["actions", "jobs"] and parts[6] == "logs":
        return job_log(parts[5], fx)
    if len(parts) == 6 and parts[0] == "repos" and parts[3:5] == ["rules", "branches"]:
        if fx.get("rules_error"):   # the rules read is refused: a 502, as the proxy answers it
            sys.stderr.write("HTTP 502: Bad Gateway\n")
            return 1
        sys.stdout.write(json.dumps(fx.get("branch_rules", [])) + "\n")   # the base's rules: none unless the case names some
        return 0
    if len(parts) < 4 or parts[0] != "repos" or parts[3] != "pulls":
        sys.stderr.write("stub gh: unsupported api path: %s\n" % full)
        return 1
    mine = [p for p in fx["prs"] if here(p, args, fx)]
    if len(parts) == 5:
        hits = [p for p in mine if str(p["number"]) == parts[4]]
        if not hits:
            sys.stdout.write('{"message":"Not Found","status":"404"}\n')
            sys.stderr.write("gh: Not Found (HTTP 404)\n")
            return 1
        hit = pr_head_at(hits[0])
        # Every read of this PR counts, in either path form (the placeholder read at launch, then the PR's own repo).
        reads = sum(1 for a in read_log(os.environ["GH_STUB_LOG"]) if pull_number(strip_repo(a)) == parts[4])
        if hit.get("merged_at_read") and reads >= hit["merged_at_read"]:   # the queue merged it at that read
            hit = dict(hit, merge_commit_sha=hit["merged_commit"])
        if hit.get("turns_ready_at_read") and reads >= hit["turns_ready_at_read"]:   # its author marks it ready at that read
            hit = dict(hit, isDraft=False)
        if hit.get("closes_at_read") and reads >= hit["closes_at_read"]:   # it is closed at that read
            hit = dict(hit, state="CLOSED")
        sys.stdout.write(json.dumps(rest_pr(hit)) + "\n")
        return 0
    if len(parts) == 6 and parts[5] == "files":
        hits = [p for p in mine if str(p["number"]) == parts[4]]
        names = hits[0].get("files", []) if hits else []
        sys.stdout.write(json.dumps([{"filename": n, "status": "added"} for n in names]) + "\n")
        return 0
    query = {}
    for i, a in enumerate(args):
        if a in ("-f", "-F") and i + 1 < len(args) and "=" in args[i + 1]:
            k, v = args[i + 1].split("=", 1)
            query[k] = v
    head = query.get("head", "")
    owner, _, branch = head.partition(":")
    # a {owner} placeholder is the folder's owner; the stub holds one repo per entry
    want = [p for p in mine if p["headRefName"] == branch and query.get("state") == "open"
            and p["state"] == "OPEN" and (owner.startswith("{") or not call_repo(args, fx)
                                    or owner == call_repo(args, fx).split("/")[0])]
    # A PR whose head reads as head_before until its head_until_read-th read (the push cases; pr_head_at counts them).
    seen = [pr_head_at(p) for p in want]
    sys.stdout.write(json.dumps([rest_pr(p) for p in seen]) + "\n")
    return 0

def main(args):
    log_call(args)
    with open(os.environ["GH_STUB_FIXTURE"], encoding="utf-8") as f:
        fx = json.load(f)
    if fx.get("mode") == "error":
        sys.stderr.write("HTTP 401: Bad credentials\n")
        return 1
    if fx.get("mode") == "garbage":
        sys.stdout.write("<html>not json</html>\n")
        return 0
    amp = [a for a in args if "&" in a]
    if amp:  # cmd.exe behind a .cmd launcher reads `&` as a command separator
        sys.stderr.write("'state' is not recognized as an internal or external command: %r\n" % amp)
        return 1
    plain = strip_repo(args)
    obj = plain[0] if plain else ""
    verb = plain[1] if len(plain) > 1 else ""
    key = plain[2] if len(plain) > 2 else ""
    if obj == "pr" or (obj == "api" and verb == "graphql"):
        # The cloud proxy refuses every GraphQL call: `gh pr view|list|checks|status` and `gh api graphql`.
        sys.stderr.write("GitHub GraphQL is not available from Claude Code sessions; use the REST API (HTTP 403)\n")
        return 1
    if obj == "api" and method_of(args) != "GET" and not fx.get("api_writes_ok"):
        # A read that gh sends as a POST (a field flag with no --method GET) fails in every case. Only a case
        # that truly writes sets api_writes_ok in its fixture.
        sys.stderr.write("stub gh: a gh api call that sends a non-GET method needs api_writes_ok in its fixture: %s\n"
                         % " ".join(args))
        return 1
    if obj == "api":
        words, skip = [], False
        for a in plain[1:]:
            if skip:
                skip = False
            elif a in API_VALUE_FLAGS:
                skip = True
            elif not a.startswith("-"):
                words.append(a)
        return rest(words[0] if words else "", words[0] if words else "", args, fx)
    if obj == "run" and verb == "list":
        commit = flag(args, "--commit")
        n = lists_of()
        if fx.get("sweep_at_list"):   # the session's folder is swept while the watch waits
            import shutil
            shutil.rmtree(fx["sweep_at_list"], ignore_errors=True)
        if fx.get("list_error_from") and n >= fx["list_error_from"]:   # the lists from that call on are refused
            sys.stderr.write("HTTP 403: Forbidden\n")
            return 1
        event = flag(args, "--event")
        hits = [r for r in fx["runs"] if here(r, args, fx) and (commit is None or r["headSha"].startswith(commit))
                and (event is None or r["event"] == event) and r.get("appears_at_list", 1) <= n]
        sys.stdout.write(json.dumps([listed_view(r, args, n) for r in hits]) + "\n")
        return 0
    if obj == "workflow" and verb == "list":
        if fx.get("workflow_list") == "error":
            sys.stderr.write("HTTP 401: Bad credentials\n")
            return 1
        if fx.get("workflow_list") == "garbage":
            sys.stdout.write("<html>not json</html>\n")
            return 0
        if fx.get("workflow_list") == "empty_stderr":
            sys.stderr.write("warning: the workflow answer is not complete\n")
            return 0   # exit 0 and 0 bytes on stdout, with a message on stderr: not a repo with no workflow
        if fx.get("workflow_list") == "empty":
            return 0   # gh 2.89.0 prints 0 bytes and exits 0 for a repo with no workflow, not "[]"
        # gh lists the active workflows unless --all; the fixture's repo field is not gh's, so it is dropped
        wf = [{k: v for k, v in w.items() if k != "repo"} for w in fx.get("workflows", DEFAULT_WORKFLOWS)
              if here(w, args, fx) and ("--all" in args or w.get("state") == "active")]
        fields = flag(args, "--json")
        if fields:
            wf = [{k: v for k, v in w.items() if k in fields.split(",")} for w in wf]
        sys.stdout.write(json.dumps(wf) + "\n")
        return 0
    if obj == "run" and verb == "watch":
        sys.stderr.write("stub gh: the hook must not run `gh run watch`\n")
        return 1
    if obj == "run" and verb == "view":
        hits = [r for r in fx["runs"] if here(r, args, fx) and str(r["databaseId"]) == key]
        if not hits:
            sys.stderr.write("could not find any workflow run with id %s\n" % key)
            return 1
        r = hits[0]
        fields = flag(args, "--json")
        poll = fields is not None and set(fields.split(",")) in ({"status"}, {"status", "jobs"})
        if poll and r.get("fail_status_read"):
            sys.stderr.write("HTTP 502: Bad Gateway\n")
            return 1
        if poll and r.get("ping_on_status_read"):
            ready_ping()
        if views_of(key) <= r.get("in_progress_reads", 0):
            r = dict(r, status=r.get("early_status", "in_progress"), conclusion=None)
        out = view(r, False)
        if fields:
            out = {k: v for k, v in out.items() if k in fields.split(",")}
        sys.stdout.write(json.dumps(out) + "\n")
        return 0
    sys.stderr.write("stub gh: unsupported: %s\n" % " ".join(args))
    return 1

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
'''


def write_stub():
    stub_py = os.path.join(TMP, "gh_stub.py")
    with open(stub_py, "w", encoding="utf-8") as f:
        f.write(STUB_SRC)
    launcher = os.path.join(BIN, "gh")
    with open(launcher, "w", encoding="utf-8", newline="\n") as f:
        f.write('#!/bin/sh\nexec "%s" "%s" "$@"\n' % (PY, stub_py))
    os.chmod(launcher, 0o755)
    with open(os.path.join(BIN, "gh.cmd"), "w", encoding="utf-8", newline="") as f:
        f.write('@echo off\r\n"%s" "%s" %%*\r\n' % (PY, stub_py))


def link_git():
    """The cases run with the stub folder as the only PATH entry, and the empty-selector read runs git.
    On Windows the launcher is git.cmd, as for gh."""
    real = shutil.which("git")
    with open(os.path.join(BIN, "git.cmd"), "w", encoding="utf-8", newline="") as f:
        f.write('@echo off\r\n"%s" %%*\r\n' % real)
    launcher = os.path.join(BIN, "git")
    with open(launcher, "w", encoding="utf-8", newline="\n") as f:
        f.write('#!/bin/sh\nexec "%s" "$@"\n' % real)
    os.chmod(launcher, 0o755)


write_stub()
link_git()
sys.path.insert(0, TMP)
import gh_stub as GH  # the stand-in's own log reader: one home for the call-file format


FLUSH_SRC = r'''
import runpy, sys

class FlakyFlush(object):
    """A stderr whose flush raises. Writes pass through, so the hook's own lines still arrive."""
    def __init__(self, real):
        self._real = real
        self.buffer = real.buffer

    def write(self, text):
        return self._real.write(text)

    def flush(self):
        raise OSError("stderr flush failed (test)")

sys.stderr = FlakyFlush(sys.stderr)
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
'''
FLUSH_LAUNCHER = os.path.join(TMP, "flaky_flush.py")
with open(FLUSH_LAUNCHER, "w", encoding="utf-8") as f:
    f.write(FLUSH_SRC)

FAST_SLEEP_SRC = r'''
import runpy, sys, time

_real_sleep = time.sleep
# A cap, not a no-op: the 30 s status pause costs 0.05 s, and a negative sleep still raises.
time.sleep = lambda seconds: _real_sleep(min(seconds, 0.05))
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
'''
FAST_SLEEP_LAUNCHER = os.path.join(TMP, "fast_sleep.py")
with open(FAST_SLEEP_LAUNCHER, "w", encoding="utf-8") as f:
    f.write(FAST_SLEEP_SRC)

# The merge tool's verdict on a merge commit (main_run_verdict, merge/merge_main_run.py, loaded as merge._mr), faked. The
# hook reaches the merge tool through guard_merge.merge_module(), which caches one module, so this launcher replaces
# main_run_verdict on merge._mr before the hook runs: main_run_judged reads the name from that module's own globals. Each call is logged (its string arguments, whether the gated run had completed, and the
# answer). The answer is the outcome from the env, except where the real tool would read unknown:
# - MAIN_VERDICT_RUN: a run id. Until that run has completed, as the stub reports it, the answer is unknown. The run
#   completed once the stub has shown it past its in_progress_reads (the same reads the stub counts).
# - MAIN_VERDICT_STILL_CALLS: the first N calls answer unknown (a covering run still going), then the outcome.
# - MAIN_VERDICT_RATE_CALLS: the first N calls answer unknown with MAIN_VERDICT_RATE_LINE, the line the merge tool gives when
#   its own read is refused by a rate limit (the line carries the rate-limit text).
# MAIN_VERDICT_FAST caps the hook's sleeps, as FAST_SLEEP does, so a re-read schedule costs no real wait.
VERDICT_SRC = r'''
import json, os, runpy, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(sys.argv[1])))
import file_lock
import gh_stub
import guard_merge

merge = guard_merge.merge_module()
_real_sleep = time.sleep
HOSTS = []   # the Host of each call, kept alive so that no later Host reuses its id

def _append(path, text):
    """One whole line at the end of a log that the watch's threads share: on Windows an append is a seek and then a
    write, so two writers can overwrite each other. file_lock waits in the system, never in the patched time.sleep."""
    held = file_lock.wait_lock(path + ".lock")
    try:
        with open(path, "a", encoding="utf-8") as f:
            f.write(text)
    finally:
        os.close(held)

def _sleep(seconds):
    # The argument is logged before any cap, so a case reads the schedule the hook asked for, whatever FAST cuts.
    if os.environ.get("MAIN_VERDICT_SLEEPS"):
        _append(os.environ["MAIN_VERDICT_SLEEPS"],
                json.dumps({"caller": sys._getframe(1).f_code.co_name, "seconds": seconds}) + "\n")
    _real_sleep(min(seconds, 0.05) if os.environ.get("MAIN_VERDICT_FAST") else seconds)

time.sleep = _sleep

def run_done(run_id):
    """True when the run has completed as the stub reports it now: its fixture status is completed, and the stub has
    shown it past its in_progress_reads (each `run view <id>` the hook made is one read the stub counted)."""
    with open(os.environ["GH_STUB_FIXTURE"], encoding="utf-8") as f:
        runs = json.load(f)["runs"]
    run = next((r for r in runs if str(r["databaseId"]) == str(run_id)), None)
    if run is None or run.get("status") != "completed":
        return False
    views = sum(1 for c in gh_stub.read_log(os.environ["GH_STUB_LOG"])
                if gh_stub.strip_repo(c)[:3] == ["run", "view", str(run_id)])
    return views > run.get("in_progress_reads", 0)

def fake_main_run_verdict(*args, **kwargs):
    strings = [a for a in args if isinstance(a, str)] + [v for v in kwargs.values() if isinstance(v, str)]
    host = args[0] if args else None   # the merge tool's Host: a fresh one per read, or its GETs answer from memory
    HOSTS.append(host)
    log = os.environ["MAIN_VERDICT_LOG"]
    before = 0
    if os.path.isfile(log):
        with open(log, encoding="utf-8") as f:
            before = sum(1 for x in f if x.strip())
    gate = os.environ.get("MAIN_VERDICT_RUN") or ""
    done = run_done(gate) if gate else True
    still = before < int(os.environ.get("MAIN_VERDICT_STILL_CALLS") or 0)
    rate = before < int(os.environ.get("MAIN_VERDICT_RATE_CALLS") or 0)
    if not done or still:
        outcome, line = merge.RUN_UNKNOWN, os.environ["MAIN_VERDICT_STILL_LINE"]
    elif rate:
        outcome, line = merge.RUN_UNKNOWN, os.environ["MAIN_VERDICT_RATE_LINE"]
    else:
        outcome, line = os.environ["MAIN_VERDICT_OUTCOME"], os.environ["MAIN_VERDICT_LINE"]
    _append(log, json.dumps({"args": strings, "run_done": done, "answer": outcome, "host": id(host),
                             "ignore": sorted(getattr(host, "ignore", None) or {})}) + "\n")
    return outcome, line

merge._mr.main_run_verdict = fake_main_run_verdict

_real_load_config = merge.load_config
def counted_load_config(*args, **kwargs):
    # One line per read of a merge config, in MAIN_VERDICT_CONFIG_LOG: a case counts the reads a watch makes.
    if os.environ.get("MAIN_VERDICT_CONFIG_LOG"):
        _append(os.environ["MAIN_VERDICT_CONFIG_LOG"], "read\n")
    return _real_load_config(*args, **kwargs)
merge.load_config = counted_load_config
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
'''
VERDICT_LAUNCHER = os.path.join(TMP, "main_run_verdict_fake.py")
with open(VERDICT_LAUNCHER, "w", encoding="utf-8") as f:
    f.write(VERDICT_SRC)


def pr(number, draft=False, branch="hook-wave-2", sha=SHA, repo=None, merge_commit=None):
    out = {"number": number, "isDraft": draft, "headRefName": branch, "headRefOid": sha,
           "state": "OPEN",
           "url": "https://github.com/%s/pull/%d" % (repo or "swlshiv/claude-settings", number)}
    if repo:
        out["repo"] = repo   # answers only a gh call that reaches this repo (the stub's here())
    if merge_commit:   # a merged PR: its state is MERGED, and merge_commit is the sha the merge put on the base branch
        out.update(state="MERGED", merge_commit_sha=merge_commit)
    return out


def job(name, conclusion):
    return {"name": name, "conclusion": conclusion, "status": "completed"}


def run(run_id, name, conclusion, jobs, in_progress_at_list=False, sha=SHA,
        status="completed", ping=False, fail_status=False, in_progress_reads=0,
        appears_at_list=1, unfinished_to_list=0, early_status=None, event="pull_request"):
    out = {"databaseId": run_id, "name": name, "workflowName": name, "headSha": sha,
           "event": event, "headBranch": "feature", "status": status, "conclusion": conclusion,
           "jobs": jobs, "in_progress_at_list": in_progress_at_list}
    if appears_at_list > 1:
        out["appears_at_list"] = appears_at_list
    if unfinished_to_list:
        out["unfinished_to_list"] = unfinished_to_list
    if ping:
        out["ping_on_status_read"] = True
    if fail_status:
        out["fail_status_read"] = True
    if in_progress_reads:
        out["in_progress_reads"] = in_progress_reads
    if early_status:
        out["early_status"] = early_status
    return out


def fixture(prs=(), runs=(), mode="ok", **extra):
    """extra: cwd_repo (the folder's repo, for a call with no -R), workflows, workflow_list (the failure switch)."""
    return dict({"mode": mode, "prs": list(prs), "runs": list(runs)}, **extra)


# The merge queue. A base with a merge_queue rule queues a merge; the queue runs a merge_group run for each queued PR, on
# a branch named gh-readonly-queue/main/pr-<n>-<head sha>. The watch of a queued PR reads those runs, not the PR head's.
MERGE_QUEUE_RULES = [{"type": "merge_queue", "parameters": {"merge_method": "MERGE"}}]
OTHER_RULES = [{"type": "required_status_checks", "parameters": {"required_status_checks": []}}]   # no queue in it
GROUP_SHA = "7c8d9e0f1a2b3c4d5e6f708192a3b4c5d6e7f809"   # the commit the queue built for the group


def group_run(run_id, number, conclusion, jobs, status="completed", created="2999-01-01T00:00:00Z"):
    """The merge_group run the queue made for PR `number`, on that PR's queue branch. created: its createdAt; the default
    is after any watch's launch, so the run is this queueing's and no case reads the real date."""
    out = run(run_id, "checks", conclusion, jobs, sha=GROUP_SHA, status=status, event="merge_group")
    out["headBranch"] = "gh-readonly-queue/main/pr-%d-%s" % (number, SHA)
    out["createdAt"] = created
    return out


def flip_pr(number, merged_at):
    """A PR that reads open until its `merged_at`-th REST read of it, then reads merged at MERGE_SHA (the queue merged it)."""
    return dict(pr(number), merged_at_read=merged_at, merged_commit=MERGE_SHA)


def bash(command, background=False):
    tool_input = {"command": command}
    if background:
        tool_input["run_in_background"] = True   # the Bash call the harness runs in the background
    return {"tool_name": "Bash", "tool_input": tool_input}


def powershell(command):
    return {"tool_name": "PowerShell", "tool_input": {"command": command}}


READY = [pr(12)]
TWO_PRS = [pr(12), pr(13, branch="second-branch", sha=SHA_B)]
GREEN = run(901, "checks", "success", [job("lint", "success"), job("unit", "success"), job(REQUIRED_CHECK, "success")])
RED = run(902, "checks", "failure",
          [job("lint", "success"), job("unit", "failure"), job("e2e", "failure")])
RED_B = run(911, "checks", "failure", [job("unit", "failure")], sha=SHA_B)
CANCEL_903 = run(903, "checks", "cancelled", [job("unit", "cancelled")])
RAN_904 = run(904, "checks", "success", [job("unit", "success"), job(REQUIRED_CHECK, "success")])
CANCEL_905 = run(905, "checks", "cancelled", [job("unit", "cancelled")])
INPROG_906 = run(906, "checks", "success", [job("unit", "success"), job(REQUIRED_CHECK, "success")],
                 in_progress_at_list=True)
LATE_906 = run(906, "checks", "success", [job("unit", "success"), job(REQUIRED_CHECK, "success")],
               in_progress_at_list=True,
               in_progress_reads=2)  # in progress for 2 reads of `run view`, completed at the 3rd
LATE_907 = run(907, "codeql", "success", [job("scan", "success")], in_progress_at_list=True,
               in_progress_reads=3)  # in progress for 3 reads, completed at the 4th
PENDING = run(908, "checks", None, [], status="in_progress")  # never ends: only the deadline wakes the hook
HOLD = run(909, "checks", None, [], status="in_progress", ping=True)  # a live watcher: its status read pings, then it pauses
BAD_STATUS = run(912, "checks", "success", [job("unit", "success")], fail_status=True)  # its status read exits 1
QUEUED_913 = run(913, "checks", "success", [job("unit", "success"), job(REQUIRED_CHECK, "success")], in_progress_reads=2,
                 early_status="queued")  # queued for 2 reads of `run view`, completed at the 3rd
# The draft PR's run: every job skipped. DRAFT_LIVE lists with no conclusion at the first list, and ends
# skipped. DRAFT_DONE lists skipped from the first list.
DRAFT_LIVE = run(920, "checks", "skipped", [job("unit", "skipped")], unfinished_to_list=1)
DRAFT_DONE = run(921, "checks", "skipped", [job("unit", "skipped")])
# A draft-era run that ends success: on a draft, the nightly-skip and push-skip jobs still run and pass, while
# the rollup skips with the real jobs. It is not the CI result of the ready head. LANE_GREEN is a green
# lane-touched-tests run on the same draft head: a green run of another workflow, never the CI result either.
DRAFT_RAN = run(990, "checks", "success", [job("nightly-skip", "success"), job("push-skip", "success"),
                                           job("unit", "skipped"), job(REQUIRED_CHECK, "skipped")])
LANE_GREEN = run(991, "lane-touched-tests", "success", [job("lane-touched-tests", "success")])
# A head whose runs carry no all-jobs-passed job at all: its verdict reads from the run conclusions, as main reads them.
NO_ROLLUP_GREEN = run(992, "checks", "success", [job("lint", "success"), job("unit", "success")])
NO_ROLLUP_RED = run(995, "checks", "failure", [job("lint", "success"), job("unit", "failure")])


def workflow_text(jobs):
    """A minimal workflow file that defines each named job: plain YAML, one key per job under `jobs:`."""
    return "name: checks\non: [pull_request, push]\njobs:\n" + "".join(
        "  %s:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo ok\n" % name for name in jobs)


# The checkout the hook reads its workflow files from: the folder it runs in (a run_hook case folder, or the cwd given
# to wait_for). A checkout maps each file name under .github/workflows/ to its text, or is None for no .github folder.
# The default defines the rollup job, as every repo the rule was written for does, so the rollup cases keep their
# verdicts. A case for another repo passes checkout= explicitly.
CHECKOUT_DEFINES = {"checks.yml": workflow_text([REQUIRED_CHECK, "unit"])}   # the repo defines the rollup job
CHECKOUT_NO_JOB = {"checks.yml": workflow_text(["lint", "unit"])}            # its workflows define no rollup job
CHECKOUT_NO_FOLDER = None                                                      # no .github folder at all
# The stamp on origin's main that a merge-watch case reads (merge/merge_main_run.py main_run_judged): merge.ignoreChecks names the pages
# run, which the verdict leaves out. UNREADABLE_MERGE_CONFIG is a file the merge tool cannot read.
# defaultBranch is set in the stamp: without it load_config asks gh for the default branch, and the stub gh has no such path.
PAGES_MERGE_CONFIG = json.dumps({"defaultBranch": "main",
                          "merge": {"ignoreChecks": [{"name": "pages", "reason": "the pages site is written by its own workflow"}]}})
UNREADABLE_MERGE_CONFIG = "{ this stamp is not json"


def late(run_id, appears, conclusion="success", jobs=None):
    """The real run of `gh pr ready`, which the lists before list number `appears` do not show. It
    lists in progress when it first shows, and its first status read is in progress too."""
    jobs = jobs or [job("lint", "success"), job("unit", "success"), job(REQUIRED_CHECK, "success")]
    return run(run_id, "checks", conclusion, jobs, appears_at_list=appears, unfinished_to_list=appears,
               in_progress_reads=1)


# A poll reads the run's jobs with its status, so a job
# that shows failed wakes the watch at that poll, while the run goes on. The red line names the failed jobs known so far.
# Its detail lines: the failing lines of the first red job's log (at most 12, each at most 200 characters), or one
# `log unread: <reason>` line. The job log is read once per watch.
LOG_UNIT = "\n".join(
    ["2026-11-23T16:02:10.1111111Z ##[group]Run python3 hooks/test_unit.py",
     "2026-11-23T16:02:11.2222222Z Running unit tests",
     "2026-11-23T16:02:12.3333333Z \x1b[31mFAIL\x1b[0m test_unit.py::test_one",
     "2026-11-23T16:02:12.4444444Z E   AssertionError: expected 3",
     "2026-11-23T16:02:12.5555555Z Error: boom at line 9",
     "2026-11-23T16:02:12.6666666Z ##[error]Process completed with exit code 1."]
    + ["2026-11-23T16:02:13.%07dZ FAIL test_unit.py::case_%02d" % (i, i) for i in range(20)]
    + ["2026-11-23T16:02:14.0000000Z ERROR " + "x" * 400]) + "\n"
LOG_E2E = "\n".join(
    ["2026-11-23T16:03:01.0000000Z \x1b[31mFAIL\x1b[0m test_e2e.py::test_two e2e-only-marker",
     "2026-11-23T16:03:01.1000000Z ERROR e2e-only-marker again"]) + "\n"
LOG_NOISE = "2026-11-23T16:02:10.0000000Z building the wheel\n2026-11-23T16:02:11.0000000Z done\n"
TIMESTAMP = re.compile(r"\d{4}-\d{2}-\d{2}T\d")


def job_row(name, conclusion, job_id):
    """A job as `gh run view --json jobs` gives it. A job with no conclusion is still running."""
    return {"name": name, "conclusion": conclusion, "status": "completed" if conclusion else "in_progress",
            "databaseId": job_id, "id": job_id}


def jobs_reply(status, jobs):
    """One poll answer, as `gh run view <id> --json status,jobs` prints it for a run in `status`."""
    return (0, json.dumps({"status": status, "conclusion": None, "jobs": jobs}) + "\n", "")


LOGGED_RED = run(951, "checks", "failure",
                 [job_row("lint", "success", 1001), job_row("unit", "failure", 1002), job_row("e2e", "failure", 1003)])
LIVE_RED = run(952, "checks", None,
               [job_row("lint", "success", 1001), job_row("unit", "failure", 1002), job_row("e2e", None, 1003)],
               status="in_progress")   # the run never completes: only a failed job or the deadline ends the watch
CANCELLED_LOGGED = run(953, "checks", "cancelled", [job_row("unit", "cancelled", 1005)])
# A run that failed a job while it is in progress, and a newer run of its name that only the re-list shows. The newer
# run's one job is e2e, so a verdict that reads its jobs names e2e, not unit.
RUNNING_FAILED = run(971, "checks", None,
                     [job_row("lint", "success", 1011), job_row("unit", "failure", 1012), job_row("e2e", None, 1013)],
                     status="in_progress")
NEWER_RUNNING = run(972, "checks", None, [job_row("e2e", None, 1021)], status="in_progress", appears_at_list=2)
TIMED_OUT_BUILD = run(961, "checks", "failure", [job_row("lint", "success", 1031), job_row("build", "timed_out", 1032)])
STARTUP_FAILED = run(962, "checks", "startup_failure", [])
# The rollup job's log holds only its own verdict. The log reader keeps this line, so it would reach the wake if read.
ROLLUP_LOG = "2026-11-23T16:05:00.0000000Z ##[error]rollup-only-marker: all-jobs-passed failed\n"


PUSH_FORMS = [
    "git push",
    "git push origin hook-wave-2",
    "git push -u origin hook-wave-2",
    "git push origin HEAD:hook-wave-2",
    "git push origin HEAD",
    "git push origin refs/heads/hook-wave-2",
    "git push --force-with-lease origin hook-wave-2",
    "git -C sub push origin hook-wave-2",
    "git add -A && git commit -m ci && git push origin HEAD:hook-wave-2",
]

# Commands that start no watch, though they name a merge: a merge without --confirm, or a `--confirm` that is only text
# (quoted, a heredoc body, a comment). Each is run with a ready PR, a merged PR and a green run in the fixture.
NON_CONFIRM_FORMS = [
    "merge 4399 --fast-checks",
    "merge 4399",
    "echo \"merge 4399 --confirm\"",
    "echo 'merge 4399 --confirm'",
    "# merge 4399 --confirm",
    "cat <<'EOF'\nmerge 4399 --confirm\nEOF",
    "ls -la",
    # The confirm word with no --confirm. The confirm row's shell prefilter exits before python on these
    # (lint/test_hook_platform_exit.py pins that), and the hook itself makes no watch of them either way.
    "git log --grep=confirm",
    "echo confirmed",
]

# A merge that lands on main (`merge N --confirm`). The watch reads the push run of the merge commit, not the PR head.
MERGE_SHA = "5e6f7a8b9c0d1e2f3a4b5c6d7e8f9a0b1c2d3e4f"
SHA9 = MERGE_SHA[:9]
MERGE_CMD = "merge 4399 --confirm"
MERGED_PR = pr(4399, merge_commit=MERGE_SHA)
# A push run's all-jobs-passed job is skipped, never passed: only the run's own completion or a failed job can end the watch.
PUSH_GREEN = run(930, "checks", "success", [job("lint", "success"), job("unit", "success"), job(REQUIRED_CHECK, "skipped")],
                 sha=MERGE_SHA, event="push")
PUSH_HOLD = run(932, "checks", None, [], status="in_progress", ping=True, sha=MERGE_SHA, event="push")
PUSH_RUNNING = run(931, "checks", None, [], status="in_progress", sha=MERGE_SHA, event="push")
PUSH_RED = run(933, "checks", "failure", [job("lint", "success"), job("unit", "failure"), job(REQUIRED_CHECK, "skipped")],
               sha=MERGE_SHA, event="push")


# A push run whose job failed while the run goes on: in progress for its first two status reads, completed at the third.
PUSH_FAILED_RUNNING = run(941, "checks", "failure",
                          [job("lint", "success"), job("unit", "failure"), job(REQUIRED_CHECK, "skipped")],
                          in_progress_at_list=True, in_progress_reads=2, sha=MERGE_SHA, event="push")
# The push run a newer push cancelled before any job started (one concurrency group for the push runs of main).
PUSH_CANCELLED = run(950, "checks", "cancelled", [job("unit", "cancelled")], sha=MERGE_SHA, event="push")
# The covering run's line, as merge.py words it while that run goes on (a cancelled run's verdict, or a run in progress).
COVER_STILL = ("main run %s: unknown. run 950 was cancelled before any job started, and run 951 (now in_progress) replaced "
               "it, so this commit has no verdict of its own; run 951 covers it, and reads: run 951 (attempt 1) is still "
               "in_progress, so it has no verdict yet" % SHA9)
RUN_STILL = "main run %s: unknown. run 941 (attempt 1) is still in_progress, so it has no verdict yet" % SHA9


def merge_sha(i):
    """The sha of the i-th merge commit: MERGE_SHA moved by i, so each merge has its own push run."""
    return "%040x" % (int(MERGE_SHA, 16) + i)


def merge_tool_outcome(name):
    """One main-run outcome word, read by its constant name from the merge tool (merge/merge.py RUN_*); None when the
    tool does not load. The words are never copied into this file."""
    import guard_merge
    return getattr(guard_merge.merge_module(), name, None)


def verdict_env(outcome, line, run=None, still_calls=0, still_line=None, fast=False, rate_calls=0, rate_line=None):
    """The fake merge verdict of one hook run (VERDICT_LAUNCHER): the outcome and line it answers once it may, the run
    whose completion gates it (run), the number of calls that read unknown first (still_calls, with still_line), the
    number that read unknown with the rate-limit line first (rate_calls, with rate_line), the cap on the hook's sleeps
    (fast), and the log of its calls."""
    folder = tempfile.mkdtemp(prefix="verdict-", dir=TMP)
    return {"MAIN_VERDICT_OUTCOME": outcome, "MAIN_VERDICT_LINE": line,
            "MAIN_VERDICT_LOG": os.path.join(folder, "calls.jsonl"),
            "MAIN_VERDICT_RUN": str(run or ""), "MAIN_VERDICT_STILL_CALLS": str(still_calls),
            "MAIN_VERDICT_STILL_LINE": still_line or "main run %s: unknown. still going" % SHA9,
            "MAIN_VERDICT_RATE_CALLS": str(rate_calls), "MAIN_VERDICT_RATE_LINE": rate_line or "",
            "MAIN_VERDICT_SLEEPS": os.path.join(folder, "sleeps.jsonl"),
            "MAIN_VERDICT_CONFIG_LOG": os.path.join(folder, "config-reads.txt"),
            "MAIN_VERDICT_FAST": "1" if fast else ""}


def config_reads(env):
    """How many times the run that `env` belongs to read a merge config (the launcher's counted_load_config)."""
    path = env["MAIN_VERDICT_CONFIG_LOG"]
    if not os.path.isfile(path):
        return 0
    with open(path, encoding="utf-8") as f:
        return sum(1 for line in f if line.strip())


def verdict_records(env):
    """Each call the fake verdict took in the run that `env` belongs to, in order: {args, run_done, answer, host}."""
    path = env["MAIN_VERDICT_LOG"]
    if not os.path.isfile(path):
        return []
    return [json.loads(x) for x in read_text(path).splitlines() if x.strip()]


def verdict_calls(env):
    """The string arguments of each call the fake verdict took, in order."""
    return [rec["args"] for rec in verdict_records(env)]


def fresh_host_per_read(env):
    """True when the verdict was asked two or more times and each ask got a Host the earlier asks did not get. The merge
    tool's Host memoises its GETs, so a kept Host answers a re-read with the run state of the first read."""
    hosts = [rec["host"] for rec in verdict_records(env)]
    return len(hosts) >= 2 and len(set(hosts)) == len(hosts)


def reread_sleeps(env, caller="watch_merge"):
    """The sleeps the launcher logged, in order: those of the caller named (the merge watch's, by default: watch_merge, not
    wait_for), or every sleep for caller None. The argument is what the hook asked for, before the launcher caps it."""
    path = env["MAIN_VERDICT_SLEEPS"]
    if not os.path.isfile(path):
        return []
    recs = [json.loads(x) for x in read_text(path).splitlines() if x.strip()]
    return [rec["seconds"] for rec in recs if caller is None or rec["caller"] == caller]


def merge_line(outcome, sha=MERGE_SHA):
    """The line the merge tool gives for an outcome, in its form `main run <sha9>: <outcome>. <detail>`."""
    detail = "run 933 is the first red run after a green one: `gh run rerun 933 --failed` re-runs its failed jobs"
    return "main run %s: %s. %s" % (sha[:9], outcome, detail)


def first_line(res):
    """The first output line of a run, or "" when it printed none."""
    return res.lines[0] if res.lines else ""


def pr_reads(res, number):
    """The REST reads of pull request `number` (`api repos/O/R/pulls/<n>`), in order."""
    return [c for c in api_reads(res) if c.split()[0].endswith("/pulls/%d" % number)]


def expect_main_run_wake(label, res, outcome, sha=MERGE_SHA):
    """One wake: exit 2, and its first line is the verdict line `main run <sha9>: <outcome>`."""
    want = "main run %s: %s" % (sha[:9], outcome)
    check("%s: exit 2, first line is the verdict line %r" % (label, want),
          res.rc == 2 and not res.hung and first_line(res).startswith(want), why(res))


def merge_watch_footprint(label, res, run_ids, sha=MERGE_SHA, number=4399):
    """What a watch on a merge commit reads: one REST read of PR `number`, one status read per push run of the merge
    commit (`run_ids`, as strings), no run watch, and the run list for the merge commit's sha, at most twice."""
    lists = [c for c in map(GH.strip_repo, res.calls) if c[:2] == ["run", "list"]]
    check("%s: one REST read of PR %d" % (label, number), len(pr_reads(res, number)) == 1, why(res))
    check("%s: status reads are %s, no run watch" % (label, run_ids),
          sorted(watched(res)) == sorted(run_ids) and run_watches(res) == [], why(res))
    check("%s: run list for the merge commit, at most twice" % label,
          bool(lists) and all(sha in c for c in lists) and len(lists) <= 2, why(res))


FAILS = []
COUNT = [0]
SKIPPED = []  # labels of the checks that cannot run on this platform, named in the end-of-run summary
CALL_LOGS = []  # (the fixture's api_writes_ok, the call log) of every case, swept once at the end of the run
LINE = re.compile(r"^CI (green|red|cancelled|unknown|none) on (\S+?): ?(.*)$")


def check(label, ok, detail=""):
    COUNT[0] += 1
    if ok:
        print("PASS  " + label)
        return
    FAILS.append(label)
    print("FAIL  %s  [%s]" % (label, detail) if detail else "FAIL  " + label)


class Result:
    def __init__(self, rc, out, err, calls, hung, elapsed):
        self.rc, self.out, self.err, self.calls, self.hung = rc, out, err, calls, hung
        self.elapsed = elapsed
        self.lines = [x for x in (out + "\n" + err).splitlines() if x.strip()]


def read_text(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def read_calls(log):
    return GH.read_log(log)


def checkout_folder(checkout, prefix="checkout-", git=None, stamp=None):
    """A folder of this run that holds `checkout` under .github/workflows/, or no .github folder when `checkout` is None.
    git: None for no `.git` marker, "dir" for a `.git` folder, "file" for a `.git` file (a worktree's).
    stamp: the text of .github/stamp.json on the folder's origin main, or None (see write_origin_main; it replaces git).
    Each run_hook case folder and each in-process wait takes its checkout from here (one home)."""
    folder = tempfile.mkdtemp(prefix=prefix, dir=TMP)
    write_checkout(folder, checkout, None if stamp is not None else git)
    if stamp is not None:
        write_origin_main(folder, stamp)
    return folder


def git_run(cwd, *args):
    """One git command in `cwd`, with the caller's GIT_* variables dropped so the folder is its own repo. -> its stdout, stripped."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    p = subprocess.run(["git", *args], cwd=cwd, env=env, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       encoding="utf-8")
    return p.stdout.strip()


def write_origin_main(folder, stamp):
    """Make `folder` a git checkout whose origin's main holds .github/stamp.json = `stamp` (text), next to its workflow files.
    The merge tool reads the stamp on origin's main (merge/merge_main_run.py main_run_judged): merge.ignoreChecks, or an unknown when the
    text is not readable. The origin is a bundle file of this run. Git reads a bundle in process, so the hook's fetch starts
    no sh and no git-upload-pack, which a folder origin needs and the stub PATH cannot always supply (Git for Windows)."""
    bundles = tempfile.mkdtemp(prefix="origin-", dir=TMP)
    git_run(folder, "init", "-q")
    git_run(folder, "symbolic-ref", "HEAD", "refs/heads/main")
    os.makedirs(os.path.join(folder, ".github"), exist_ok=True)
    with open(os.path.join(folder, ".github", "stamp.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(stamp)
    git_run(folder, "add", ".github")
    git_run(folder, "-c", "user.name=ci-wake-test", "-c", "user.email=ci-wake-test@example.invalid",
            "-c", "commit.gpgsign=false", "commit", "-q", "-m", "stamp")
    bundle = os.path.join(bundles, "origin.bundle")
    git_run(folder, "bundle", "create", bundle, "main")
    git_run(folder, "remote", "add", "origin", bundle)
    git_run(folder, "fetch", "-q", "origin")
    # origin/HEAD names the default branch, so default_branch reads it here, not gh (the stub gh has no repos/{owner}/{repo} path).
    git_run(folder, "remote", "set-head", "origin", "main")


def write_checkout(folder, checkout, git=None):
    """Make the existing `folder` a checkout: the `.git` marker `git` names, and `checkout`'s files under .github/workflows/."""
    if git == "dir":
        os.makedirs(os.path.join(folder, ".git"))
    elif git == "file":
        with open(os.path.join(folder, ".git"), "w", encoding="utf-8") as f:
            f.write("gitdir: ../.git/worktrees/case\n")
    if checkout is not None:
        flow = os.path.join(folder, ".github", "workflows")
        os.makedirs(flow)
        for name, text in checkout.items():
            with open(os.path.join(flow, name), "wb") as f:   # bytes pass as they are, for a file that is not UTF-8
                f.write(text if isinstance(text, bytes) else text.encode("utf-8"))


def nested_folder(root, sub):
    """The folder `sub` ("hooks", or "a/b") under `root`, made here: a cwd in it is a subfolder of the checkout at `root`."""
    folder = os.path.join(root, *sub.split("/"))
    os.makedirs(folder)
    return folder


def new_case(scen, checkout=CHECKOUT_DEFINES, stamp=None):
    case = checkout_folder(checkout, prefix="case-", stamp=stamp)   # the hook runs in this folder, so its .github folder is the checkout
    fixture_path = os.path.join(case, "fixture.json")
    log = os.path.join(case, "gh.log")
    with open(fixture_path, "w", encoding="utf-8") as f:
        json.dump(scen, f)
    CALL_LOGS.append((bool(scen.get("api_writes_ok")), log))
    return case, fixture_path, log


def home_env():
    """HOME and USERPROFILE at EMPTY_HOME, for a mock.patch.dict over os.environ in an in-process case. On a Mac,
    resolve_program finds ~/.claude/bin/gh (the App shim) from HOME, so a caller's real home would reach the real shim."""
    return {"HOME": EMPTY_HOME, "USERPROFILE": EMPTY_HOME}


def base_env(search, fixture_path, log, lock, extra):
    # Drop every spelling of PATH and of the home variables first: on Windows os.environ keys are case-insensitive.
    # Drop CI_WAKE_* from the caller's shell too, so only the case sets the seams.
    env = {k: v for k, v in os.environ.items()
           if k.upper() not in ("PATH", "HOME", "USERPROFILE", "HOMEDRIVE", "HOMEPATH")
           and not k.startswith("CI_WAKE_") and k.upper() != "GH_REPO"}
    env.update(home_env(), PATH=search, GH_STUB_FIXTURE=fixture_path, GH_STUB_LOG=log, CI_WAKE_LOCK_DIR=lock)
    env.update(extra or {})
    return env


def run_hook(payload, scen, path="stub", extra=None, lock=None, stdin=None, module=None,
             launcher=None, checkout=CHECKOUT_DEFINES, stamp=None):
    """Run the real hook once and wait for it. path "stub": PATH is the stub folder only.
    path "missing": PATH is empty. lock: the watch-lock folder (default: this case's folder).
    stdin: raw text for stdin, in place of the JSON of payload. module: a copy of the hook to
    run instead. launcher: a script that runs the module with a changed stderr, given the module.
    checkout: the workflow files of the folder the hook runs in (see CHECKOUT_DEFINES).
    stamp: the text of the stamp on that folder's origin main (write_origin_main). A run with the merge verdict launcher gets
    PAGES_MERGE_CONFIG unless a stamp is given: the merge tool reads merge.ignoreChecks from it."""
    if stamp is None and launcher == VERDICT_LAUNCHER:
        stamp = PAGES_MERGE_CONFIG
    case, fixture_path, log = new_case(scen, checkout, stamp)
    search = BIN
    if path == "missing":
        search = os.path.join(case, "empty")
        os.makedirs(search)
    env = base_env(search, fixture_path, log, lock or case, extra)
    payload = dict(payload or {})
    payload.setdefault("cwd", case)
    text = stdin if stdin is not None else json.dumps(payload)
    out_p, err_p = os.path.join(case, "out.txt"), os.path.join(case, "err.txt")
    start = time.monotonic()
    # Output goes to files, not pipes: a killed hook can leave a stub child that holds pipes open.
    with open(out_p, "w", encoding="utf-8") as fo, open(err_p, "w", encoding="utf-8") as fe:
        try:
            cmd = [PY, launcher, module or MODULE] if launcher else [PY, module or MODULE]
            p = subprocess.run(cmd, input=text, stdout=fo, stderr=fe, encoding="utf-8",
                               env=env, cwd=case, timeout=TIMEOUT)
            rc, hung = p.returncode, False
        except subprocess.TimeoutExpired:
            rc, hung = None, True
    elapsed = time.monotonic() - start
    return Result(rc, read_text(out_p), read_text(err_p), read_calls(log), hung, elapsed)


def start_watcher(payload, scen, extra=None, launcher=None):
    """Start the real hook and return without waiting. launcher: as for run_hook (the merge verdict launcher gets PAGES_MERGE_CONFIG). -> (process, lock folder)."""
    case, fixture_path, log = new_case(scen, stamp=PAGES_MERGE_CONFIG if launcher == VERDICT_LAUNCHER else None)
    env = base_env(BIN, fixture_path, log, case, extra)
    payload = dict(payload)
    payload.setdefault("cwd", case)
    cmd = [PY, launcher, MODULE] if launcher else [PY, MODULE]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, env=env, cwd=case, encoding="utf-8")
    try:
        proc.stdin.write(json.dumps(payload))
        proc.stdin.close()
    except OSError:
        pass
    return proc, case


POLL_FIELDS = (frozenset(["status"]), frozenset(["status", "jobs"]))   # a poll: today's read, or the same read with its jobs


def poll_fields(args):
    """The fields of a `run view <id> --json <fields>` call, as a set, else None. The -R of the call is dropped first.
    A call that names databaseId is wait_for's judged read, not a poll."""
    plain = GH.strip_repo(list(args))
    if plain[:2] != ["run", "view"] or len(plain) < 5 or plain[3] != "--json":
        return None
    return frozenset(plain[4].split(","))


def is_poll(args, run_id=None):
    """True for one status read of a watch (POLL_FIELDS), of run_id when given. Each poll is one such call, so the
    count of these calls is the read count of the schedule."""
    plain = GH.strip_repo(list(args))
    return poll_fields(plain) in POLL_FIELDS and (run_id is None or plain[2] == run_id)


def watched(res):
    """The ids of the runs the hook waited on: one status read (is_poll) each. The -R of a call is not compared:
    GH.strip_repo drops it, so the check reads the same wherever -R sits."""
    return [GH.strip_repo(c)[2] for c in res.calls if is_poll(c)]


def log_reads(res):
    """The job-log reads of a hook run: `gh api repos/O/R/actions/jobs/<id>/logs`, or a run view that asks for a log
    (`--log`, `--log-failed`). The cost cases count them: at most one per watch (decision ci-wait-reads-run-status)."""
    found = []
    for c in res.calls:
        plain = GH.strip_repo(c)
        if any(a.startswith("repos/") and "/actions/jobs/" in a and a.endswith("/logs") for a in plain) \
                or any(a.startswith("--log") for a in plain):
            found.append(plain)
    return found


def run_watches(res):
    """Every `gh run watch` call. The decision ci-wait-reads-run-status allows none."""
    return [c for c in res.calls if GH.strip_repo(c)[:2] == ["run", "watch"]]


def count(res, *prefix):
    return sum(1 for c in res.calls if GH.strip_repo(c)[:len(prefix)] == list(prefix))


def wake_groups(res):
    """-> [(verdict, sha, names, detail lines)] for the output of one hook run, or None when it is not a wake. A CI
    line starts a group. A line that is not a CI line belongs to the red group just before it: its failing lines, or
    one `log unread:` line. Any other detail line (after a green, cancelled, unknown or none line, or first) makes the
    output None. So a second CI line for one PR still fails the shape, as a closing line beside a red one does."""
    groups = []
    for line in res.lines:
        m = LINE.match(line.strip())
        if m:
            groups.append((m.group(1), m.group(2), m.group(3).strip(), []))
        elif groups and groups[-1][0] == "red":
            groups[-1][3].append(line.strip())
        else:
            return None
    return groups


def verdict_of(res):
    """(verdict, sha, names) when the output is one CI line, which a red line may carry detail lines after, else None."""
    groups = wake_groups(res)
    return groups[0][:3] if groups is not None and len(groups) == 1 else None


def verdicts_of(res):
    """[(verdict, sha, names)] for each CI line, or None when the output is not a list of CI lines."""
    groups = wake_groups(res)
    return None if groups is None else [g[:3] for g in groups]


def details_of(res):
    """The detail lines of the one red wake in res (its failing lines, or its `log unread:` line), else None."""
    groups = wake_groups(res)
    return groups[0][3] if groups is not None and len(groups) == 1 and groups[0][0] == "red" else None


def why(res):
    return "rc=%s hung=%s elapsed=%.1fs lines=%r calls=%d" % (
        res.rc, res.hung, res.elapsed, " | ".join(res.lines[:2])[:160], len(res.calls))


def expect_verdict(label, res, verdict, names_in=(), names_out=(), sha7=SHA7):
    v = verdict_of(res)
    sha_ok = verdict == "unknown" or (v is not None and v[1] == sha7)
    check("%s: exit 2, one CI %s line" % (label, verdict),
          res.rc == 2 and not res.hung and v is not None and v[0] == verdict and sha_ok, why(res))
    for name in names_in:
        check("%s: line names %s" % (label, name), v is not None and name in v[2], why(res))
    for name in names_out:
        check("%s: line does not name %s" % (label, name), v is not None and name not in v[2], why(res))


def expect_silent(label, res):
    check("%s: exit 0, no output" % label, res.rc == 0 and not res.hung and res.lines == [], why(res))


def expect_closing_line(label, res, sha7=SHA7):
    """A head with no CI to wait for wakes once: exit 2, and one CI line on the head sha7. The line reads
    `CI none on <sha7>: no workflow starts for this head`, true with no active workflow and with active workflows that
    none start for the head, never green: a green line would say CI passed. The line reaches
    the transcript only through that exit-2 wake, and the Stop cases read whether a none line closes the wait."""
    v = verdict_of(res)
    check("%s: exit 2, one CI none line on sha7 (the wake line)" % label,
          res.rc == 2 and not res.hung and v is not None and v[0] == "none" and v[1] == sha7
          and "no workflow starts for this head" in v[2], why(res))


def expect_no_watch(label, res):
    check("%s: no wait on a run (no status read, no run watch)" % label,
          watched(res) == [] and run_watches(res) == [], why(res))


def expect_no_gh(label, res):
    check("%s: no gh call" % label, res.calls == [], why(res))


def expect_watch(label, res, ids):
    """The status reads, as ids: one read per run for a run that is completed at its first read, and
    one more id per read for a run still in progress (in_progress_reads). The run list is read at most
    twice (no polling): one list, then the at-once re-list after the first judged run. No `gh run watch`."""
    check("%s: status reads are %s, runs listed at most twice, no run watch" % (label, ids),
          sorted(watched(res)) == sorted(ids) and run_watches(res) == []
          and count(res, "run", "list") <= 2, why(res))


def guard_silent(label, command, scen=None, tool=bash):
    """A command that must start no watch and make no gh call."""
    res = run_hook(tool(command), scen or fixture(READY, [GREEN]))
    expect_silent(label, res)
    expect_no_gh(label, res)


def watch_pr12(label, command):
    """A command that must watch PR 12 once and wake with its green verdict."""
    res = run_hook(bash(command), fixture(READY, [GREEN]))
    expect_verdict(label, res, "green")
    expect_watch(label, res, ["901"])


def case_one_watcher_per_pr():
    """A live watcher holds PR 12. A second one exits at once. A killed or finished watcher
    releases PR 12. The handshake is one accept() on a localhost port the stub connects to, at the
    first watcher's first status read. The watcher then pauses 30 s with the lock held, and the
    case kills it."""
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    srv.settimeout(20)
    proc, lock = None, None
    try:
        proc, lock = start_watcher(bash("gh pr ready 12"), fixture(READY, [HOLD]),
                                   extra={"GH_STUB_READY_PORT": str(srv.getsockname()[1])})
        try:
            conn, _ = srv.accept()
            conn.close()
            reached = True
        except OSError:
            reached = False
        check("first watcher reached its first status read (handshake within 20 s)", reached,
              "no connection from the stub")
        if reached:
            second = run_hook(bash("gh pr ready 12"), fixture(READY, [GREEN]), lock=lock)
            check("second watcher for PR 12 while the first is live: exit 0, no output",
                  second.rc == 0 and not second.hung and second.lines == [], why(second))
            check("second watcher for PR 12 while the first is live: no wait on a run, exits at once",
                  watched(second) == [] and run_watches(second) == [] and second.elapsed < 5, why(second))
    finally:
        if proc is not None:
            proc.kill()
            proc.wait()
        srv.close()
    after_kill = run_hook(bash("gh pr ready 12"), fixture(READY, [GREEN]), lock=lock)
    expect_verdict("watcher after the first was killed (its lock is released)", after_kill, "green")
    after_end = run_hook(bash("gh pr ready 12"), fixture(READY, [GREEN]), lock=lock)
    expect_verdict("watcher after the previous one ended (lock released on exit)", after_end, "green")


def case_skipped_only_head_is_no_run_yet():
    """A head whose only run is skipped (a draft PR's skipped run) is no run yet: one pause,
    one re-list, then unknown "no run yet". It is never read as red."""
    skipped = run(910, "checks", "skipped", [job("unit", "skipped")])
    res = run_hook(bash("gh pr ready 12"), fixture(READY, [skipped]), extra={"CI_WAKE_DEADLINE": "4"})
    expect_verdict("head whose only run is skipped", res, "unknown")
    v = verdict_of(res)
    check("head whose only run is skipped: the line says no run yet",
          v is not None and "no run yet" in v[2], why(res))
    check("head whose only run is skipped: run list read twice (one pause, then re-list)",
          count(res, "run", "list") == 2, why(res))


def case_draft_pr_starts_no_watch():
    """gh pr ready on a PR whose view says isDraft true starts no watch: silent, no run read."""
    res = run_hook(bash("gh pr ready 12"), fixture([pr(12, draft=True)], [GREEN]))
    expect_silent("gh pr ready 12, PR isDraft true", res)
    expect_no_watch("gh pr ready 12, PR isDraft true", res)
    check("gh pr ready 12, PR isDraft true: no run list read", count(res, "run", "list") == 0,
          why(res))


def case_import_error_wakes_unknown():
    """A copy of the hook with no guard_core.py beside it. An import error must end in one
    unknown line and exit 2, never a traceback and exit 1."""
    folder = tempfile.mkdtemp(prefix="ci-wake-solo-", dir=TMP)
    copy = os.path.join(folder, "ci_wake.py")
    shutil.copy(MODULE, copy)
    res = run_hook(bash("gh pr ready 12"), fixture(READY, [GREEN]), module=copy)
    expect_verdict("import error: guard_core.py missing beside the hook", res, "unknown")


def case_final_flush_error_wakes_unknown():
    """stderr whose flush raises. The final flush must end in a wake with an unknown line, not a
    crash."""
    res = run_hook(bash("gh pr ready 12"), fixture(READY, [GREEN]), launcher=FLUSH_LAUNCHER)
    unknown = []
    for line in res.lines:
        m = LINE.match(line.strip())
        if m and m.group(1) == "unknown":
            unknown.append(line)
    check("final flush raises: exit 2, not a crash", res.rc == 2 and not res.hung, why(res))
    check("final flush raises: no traceback on stderr", "Traceback" not in res.err, why(res))
    check("final flush raises: one CI unknown line", len(unknown) == 1, why(res))


# (the call with a redirect, the plain call whose answer it must give). A redirect is the shell's, never gh's: its words name
# no PR, no repo and no branch, and the `&` of `2>&1` or `>&2` ends no command.
REDIRECTED_READY = [
    ("gh pr ready 2>&1", "gh pr ready"),
    ("gh pr ready >/dev/null", "gh pr ready"),
    ("gh pr ready > /dev/null", "gh pr ready"),
    ("gh pr ready 2>>log", "gh pr ready"),
    ("gh pr ready &>log", "gh pr ready"),
    ("gh pr ready 2>&1 | tail -3", "gh pr ready"),
    ('gh pr ready > "$f"', "gh pr ready"),
    ("gh pr ready 2>&1 12", "gh pr ready 12"),
    ("gh pr ready >&2 12", "gh pr ready 12"),
    ("gh pr ready > /dev/null hook-wave-2", "gh pr ready hook-wave-2"),
    ("gh pr ready hook-wave-2 > /dev/null", "gh pr ready hook-wave-2"),
    ("gh pr ready 12 > /dev/null -R o/r", "gh pr ready 12 -R o/r"),
    ("gh pr ready > /dev/null -R o/r", "gh pr ready -R o/r"),
    ("gh pr ready -R o/r 2> err.log", "gh pr ready -R o/r"),
    ("gh pr ready 2>&1 -R o/r 12", "gh pr ready 12 -R o/r"),
    ("gh pr ready --undo 2>&1", "gh pr ready --undo"),
    ("gh pr ready 2>&1 --undo", "gh pr ready --undo"),
    ("gh pr ready 5>log", "gh pr ready"),   # here bash reads 5 as the file descriptor
    ("gh pr ready 5 2>log", "gh pr ready 5"),
]
# A real separator beside a redirect, or `|&`, still ends a command: the ready call after it is read.
SEPARATED_BESIDE_REDIRECT = [
    "cmd >&2 & gh pr ready 5",
    "a &> f & gh pr ready 5",
    "x |& tail; gh pr ready 5",
    "echo x\\>& gh pr ready 5",   # after an escaped > the & is bash's separator
]
REDIRECTED_MERGE_READY = [
    ("merge 5 --ready 2>&1", "merge 5 --ready"),
    ("merge 5 --ready >/dev/null", "merge 5 --ready"),
    ("merge 5 2>&1 --ready", "merge 5 --ready"),
    ("merge --ready 2>&1 5", "merge --ready 5"),
    ("merge 2>&1 5 --ready", "merge 5 --ready"),
    ("merge 5 --ready&>log", "merge 5 --ready"),
    ("merge --ready 5&>log", "merge --ready 5"),
    ("merge 5 --ready>log", "merge 5 --ready"),   # a word that is not all digits ends before the redirect
    ("merge 5 --ready>>log", "merge 5 --ready"),
    ("merge 5 --ready>&2", "merge 5 --ready"),
]
REDIRECTED_DRAFT_CREATE = [
    ("gh pr create --draft 2>&1", "gh pr create --draft"),
    ("gh pr create 2>&1 --draft", "gh pr create --draft"),
    ("gh pr create --draft&>log", "gh pr create --draft"),
    ("gh pr create --draft>log", "gh pr create --draft"),
]
# Read at launch from the command and a local repo, so these run against a tip_checkout with a github.com origin.
REDIRECTED_BACKGROUND_PUSH = [
    ("git push origin hook-wave-2 >/dev/null 2>&1", "git push origin hook-wave-2"),
    ("git push origin 2>&1", "git push origin"),
    ("git push 2>&1", "git push"),
]


def case_background_separator_starts_each_watch():
    """A single `&` separates commands too: each gh pr ready after it gets its own watch in the
    same process. A redirect is no separator and no argument: each call that starts a watch (ready, merge --ready, draft
    create, background push) reads as it does without the redirect (the rows above)."""
    res = run_hook(bash("gh pr ready 12 & gh pr ready 13"), fixture(TWO_PRS, [GREEN, RED_B]))
    vs = verdicts_of(res)
    check("gh pr ready 12 & gh pr ready 13: one process, one CI line per PR (12 green, 13 red)",
          res.rc == 2 and not res.hung and vs is not None
          and sorted((v[0], v[1]) for v in vs) == sorted([("green", SHA7), ("red", SHA7_B)]),
          why(res))
    check("gh pr ready 12 & gh pr ready 13: reads the status of runs 901 and 911, one each, no run watch",
          sorted(watched(res)) == ["901", "911"] and run_watches(res) == [], why(res))
    watch_pr12("gh pr ready 12 2>&1: the redirect starts one watch", "gh pr ready 12 2>&1")
    # A single & inside quotes or after a comment opener is no separator (guards for the fix).
    guard_silent("single & inside double quotes is no separator", 'echo "a & gh pr ready 12"')
    guard_silent("single & inside single quotes is no separator", "echo 'a & gh pr ready 12'")
    guard_silent("single & after an unquoted # is comment text", "echo ok # a & gh pr ready 12")
    mod = ci_wake_module()

    def same_as_plain(rows, read):
        for redirected, plain in rows:
            got, want = read(redirected), read(plain)
            check("%s: reads as `%s`" % (redirected, plain), got == want, "got=%r want=%r" % (got, want))

    same_as_plain(REDIRECTED_READY, lambda c: mod.triggers(c, False))
    same_as_plain(REDIRECTED_READY[:1], lambda c: mod.triggers(c, True))   # the PowerShell tool
    check("a quoted > is part of the branch name, no redirect", mod.triggers("gh pr ready 'a>b'", False) == [("a>b", "")],
          "got=%r" % (mod.triggers("gh pr ready 'a>b'", False),))
    for command in ('gh pr ready "a>b"', "gh pr ready a\\>b"):
        got = mod.triggers(command, False)
        check("%s: a quoted or escaped > stays in the branch name" % command, got == [("a>b", "")], "got=%r" % (got,))
    for command in SEPARATED_BESIDE_REDIRECT:
        got = mod.triggers(command, False)
        check("%s: the ready call after the separator is read" % command, got == [("5", "")], "got=%r" % (got,))
    folder, _tip = tip_checkout()
    git_run(folder, "remote", "add", "origin", "https://github.com/o/r.git")
    url = "https://github.com/o/r/pull/12"
    same_as_plain(REDIRECTED_MERGE_READY, lambda c: mod.merge_ready_calls(c, folder))
    same_as_plain(REDIRECTED_DRAFT_CREATE, lambda c: mod.draft_calls(c, False, {"stdout": url}, folder))
    same_as_plain(REDIRECTED_BACKGROUND_PUSH, lambda c: mod.background_pushes(c, False, folder))
    for command in ('merge 5 "--ready>log"', "merge 5 --ready\\>log"):   # one word to bash, and it is not --ready
        got = mod.merge_ready_calls(command, folder)
        check("%s: a quoted or escaped > starts no watch" % command, got == [], "got=%r" % (got,))
    # A plain call that reads as nothing would make its row's equality empty.
    for rows, read in ((REDIRECTED_MERGE_READY, lambda c: mod.merge_ready_calls(c, folder)),
                       (REDIRECTED_DRAFT_CREATE, lambda c: mod.draft_calls(c, False, {"stdout": url}, folder)),
                       (REDIRECTED_BACKGROUND_PUSH, lambda c: mod.background_pushes(c, False, folder))):
        for _redirected, plain in rows:
            check("%s: the plain call names a watch" % plain, read(plain) != [], "got=[]")


def case_lock_folder_unusable_wakes_unknown():
    """The lock folder is a file. The OSError at the lock must end in one unknown line, no watch."""
    blocker = os.path.join(TMP, "lock-folder-is-a-file")
    with open(blocker, "w", encoding="utf-8") as f:
        f.write("not a folder\n")
    res = run_hook(bash("gh pr ready 12"), fixture(READY, [GREEN]), lock=blocker)
    expect_verdict("lock folder is a file (OSError at the lock)", res, "unknown")
    expect_no_watch("lock folder is a file", res)


def case_draft_run_then_real_run():
    """The draft run skips, and the real run comes after it. The hook never reads red for the
    skipped run: it waits on the real run and reports that run's result. Rows marked (control) list
    the real run at the first list, so no second list is needed. FAST_SLEEP_LAUNCHER: the pauses
    between lists cost 0.05 s."""
    fast = dict(launcher=FAST_SLEEP_LAUNCHER)
    ready = bash("gh pr ready 12")
    res = run_hook(ready, fixture(READY, [DRAFT_DONE, GREEN]))
    expect_verdict("draft run listed skipped beside a real run (control)", res, "green")
    expect_watch("draft run listed skipped beside a real run (control)", res, ["901"])
    res = run_hook(ready, fixture(READY, [DRAFT_LIVE, INPROG_906]), **fast)
    expect_verdict("draft run running at the list, real run listed with it (control)", res, "green")
    # The first list shows only the draft run, still running. The real run lists second.
    label = "draft run running at the first list, real run listed second"
    res = run_hook(ready, fixture(READY, [DRAFT_LIVE, late(922, 2)]), **fast)
    expect_verdict(label, res, "green")
    check("%s: waited on the real run (922) and listed again" % label,
          "922" in watched(res) and count(res, "run", "list") >= 2, why(res))
    res = run_hook(ready, fixture(READY, [DRAFT_LIVE, late(922, 2, "failure", RED["jobs"])]), **fast)
    expect_verdict("draft run running at the first list, real run listed second and failed", res, "red",
                   names_in=["unit", "e2e"], names_out=["lint", "workflow"])


def case_real_run_listed_late():
    """The real run is not in the first lists. It shows at list 3, so a hook that lists twice and
    gives up ends in `CI unknown ... no run yet`. It lists again and judges the run it finds."""
    for label, runs in (("no run at the first two lists, the real run at the third", [late(923, 3)]),
                        ("draft run listed skipped, the real run at the third list",
                         [DRAFT_DONE, late(923, 3)])):
        res = run_hook(bash("gh pr ready 12"), fixture(READY, runs), launcher=FAST_SLEEP_LAUNCHER)
        expect_verdict(label, res, "green")
        check("%s: waited on the real run (923) after 3 lists" % label,
              "923" in watched(res) and count(res, "run", "list") >= 3, why(res))


def case_real_failed_run_beside_a_draft_run_is_red():
    """Control: a skipped draft run does not hide a real failure, so the verdict still reads from the real run."""
    res = run_hook(bash("gh pr ready 12"), fixture(READY, [DRAFT_DONE, RED]))
    expect_verdict("draft run listed skipped beside a failed real run (control)", res, "red",
                   names_in=["unit", "e2e"], names_out=["lint", "workflow"])
    expect_watch("draft run listed skipped beside a failed real run (control)", res, ["902"])


def case_draft_run_ending_skipped_is_no_run_yet():
    """The draft run is still running at the first list and ends skipped, and no real run comes. A
    real clock and a 4 s deadline: it ends in `CI unknown`, near the deadline. Never red ("CI red
    ...: workflow checks"), never green. At most one list at the start and one at the deadline."""
    label = "head whose draft run ends skipped, no real run by the deadline"
    res = run_hook(bash("gh pr ready 12"), fixture(READY, [DRAFT_LIVE]), extra={"CI_WAKE_DEADLINE": "4"})
    expect_verdict(label, res, "unknown")
    check("%s: wakes near its deadline (3.5 s to 15 s)" % label, 3.5 <= res.elapsed < 15, why(res))
    check("%s: run list read at most twice" % label, count(res, "run", "list") <= 2, why(res))


def case_draft_era_runs_are_never_green():
    """A head whose only completed runs are draft-era runs never reads green. The draft's checks run ends success with
    its all-jobs-passed job skipped, and a green lane-touched-tests run is no CI result either. The wait keeps listing
    until its deadline, so the line is not green and the wait ends at the deadline. Fake clock: the verdict depends on
    the deadline. The checkout defines the all-jobs-passed job, so the rollup rule applies, and a lane-touched-tests run
    alone is never green. Control: the draft-era run beside a completed checks run whose all-jobs-passed job passed is green.
    The draft head watch (any_run) settles on any run, so there the verdict itself must see that a head with only the
    dynamic run (a PR that conflicts with its base gets no checks run) has no checks: not green, and the line says so.
    Control: the same dynamic run beside a passed checks run is green. A checkout with no workflow files (a repo whose
    only CI is GitHub's default CodeQL setup) has no checks run to miss: there the passed dynamic run alone is green."""
    for label, runs in (("draft-era checks run alone", [DRAFT_RAN]),
                        ("green lane-touched-tests run alone", [LANE_GREEN]),
                        ("draft-era checks run beside a green lane-touched-tests run", [DRAFT_RAN, LANE_GREEN])):
        raised, clock, calls, deadline = wait_for_on_fakes(runs, 100, line=True, checkout=CHECKOUT_DEFINES)
        detail = wait_detail(raised, clock, calls, deadline) + " line=%r" % clock.line
        check("%s: the line is not CI green" % label, not str(clock.line).startswith("CI green"), detail)
        check("%s: the wait keeps listing and ends at its deadline" % label, abs(clock.now - deadline) < 1e-6, detail)
    raised, clock, calls, deadline = wait_for_on_fakes([DRAFT_RAN, GREEN], 3600, line=True, checkout=CHECKOUT_DEFINES)
    detail = wait_detail(raised, clock, calls, deadline) + " line=%r" % clock.line
    check("control: draft-era run beside a checks run with all-jobs-passed passed reads CI green",
          str(clock.line).startswith("CI green on"), detail)
    dynamic = run(994, "Copilot code review", "success", [job("Agent", "success")], event="dynamic")
    check("dynamic run alone: the run is not the checks workflow", dynamic["name"] != GREEN["name"], dynamic["name"])
    for label, runs, green in (("dynamic run alone", [dynamic], False),
                               ("control: dynamic run beside a passed checks run", [dynamic, GREEN], True)):
        raised, clock, calls, deadline = wait_for_on_fakes(runs, 100, line=True, any_run=True, asked_only=True)
        detail = wait_detail(raised, clock, calls, deadline) + " line=%r" % clock.line
        got = str(clock.line)
        if green:
            check("%s, draft watch: CI green on the head" % label, got.startswith("CI green on %s" % SHA7), detail)
        else:
            check("%s, draft watch: the line is not CI green and says no checks ran" % label,
                  not got.startswith("CI green") and re.search(r"(?i)\bno\b.*\bchecks\b", got) is not None, detail)
    raised, clock, calls, deadline = wait_for_on_fakes([dynamic], 100, line=True, any_run=True, asked_only=True,
                                                        checkout=CHECKOUT_NO_FOLDER)
    detail = wait_detail(raised, clock, calls, deadline) + " line=%r" % clock.line
    check("dynamic run alone, checkout with no workflow files, draft watch: CI green on the head",
          str(clock.line).startswith("CI green on %s" % SHA7), detail)


def no_rollup_scope(label, fixture):
    """Scope before subject: the fixture's jobs carry no REQUIRED_CHECK name, so the case tests the no-rollup rule."""
    names = [j["name"] for j in fixture["jobs"]]
    check("%s: no job of the head is named %s" % (label, REQUIRED_CHECK), REQUIRED_CHECK not in names, repr(names))


def case_checks_run_without_a_rollup_job_reads_its_run_conclusion():
    """(a) A checkout whose workflow files define no all-jobs-passed job, and a head whose checks run carries none: the
    verdict reads from the run conclusions, as main reads them. A passed checks run reads CI green at the second run list
    (the at-once re-list after the first judged run). A checkout with no .github folder at all reads the same way.
    Control: on a defining checkout, a failed all-jobs-passed job still reads CI red and names it, on a fake clock with
    no deadline in reach."""
    no_rollup_scope("checks run with success, no rollup job", NO_ROLLUP_GREEN)
    for label, checkout in (("checkout with no rollup job", CHECKOUT_NO_JOB),
                            ("checkout with no .github folder", CHECKOUT_NO_FOLDER)):
        raised, clock, calls, deadline = wait_for_on_fakes([NO_ROLLUP_GREEN], 100, line=True, checkout=checkout)
        detail = wait_detail(raised, clock, calls, deadline) + " line=%r" % clock.line
        check("%s: the line is CI green on the head" % label, str(clock.line).startswith("CI green on %s" % SHA7), detail)
        lists = [t for t, a in calls if a[:2] == ["run", "list"]]
        check("%s: two run lists, the at-once re-list included" % label, len(lists) == 2, detail)
    rollup_failed = run(993, "checks", "failure", [job("unit", "success"), job(REQUIRED_CHECK, "failure")])
    raised, clock, calls, deadline = wait_for_on_fakes([rollup_failed], 3600, line=True, checkout=CHECKOUT_DEFINES)
    detail = wait_detail(raised, clock, calls, deadline) + " line=%r" % clock.line
    check("control: a failed all-jobs-passed job reads CI red and names it",
          str(clock.line).startswith("CI red on") and REQUIRED_CHECK in str(clock.line), detail)


def case_checks_run_without_a_rollup_job_that_failed_is_red():
    """(b) Control: on a checkout that defines no all-jobs-passed job, a checks run with no such job that failed reads CI
    red and names its failed job, and names no job that passed. Fake clock, no deadline in reach."""
    no_rollup_scope("checks run with a failed job, no rollup job", NO_ROLLUP_RED)
    raised, clock, calls, deadline = wait_for_on_fakes([NO_ROLLUP_RED], 3600, line=True, checkout=CHECKOUT_NO_JOB)
    detail = wait_detail(raised, clock, calls, deadline) + " line=%r" % clock.line
    check("checks run with no all-jobs-passed job and a failed unit job: the line is CI red and names unit only",
          str(clock.line).startswith("CI red on %s" % SHA7) and "unit" in str(clock.line)
          and "lint" not in str(clock.line), detail)


def case_no_rollup_line_never_names_a_job_the_repo_lacks():
    """(d) On a checkout that defines no all-jobs-passed job, the verdict line names no such job, whatever the wait ends
    in. The line is read from a passed checks run with no such job. The wait runs on a fake clock, so its end is
    synthetic. A line that names the rollup job, a job this repo does not have, fails the case."""
    no_rollup_scope("checks run with success, no rollup job (line text)", NO_ROLLUP_GREEN)
    raised, clock, calls, deadline = wait_for_on_fakes([NO_ROLLUP_GREEN], 100, line=True, checkout=CHECKOUT_NO_JOB)
    detail = wait_detail(raised, clock, calls, deadline) + " line=%r" % clock.line
    check("no-rollup checkout: a verdict line is printed", clock.line is not None, detail)
    line = str(clock.line)
    check("no-rollup checkout: the verdict line names no rollup job, by word or by job name",
          "rollup" not in line.lower() and REQUIRED_CHECK not in line, detail)


def case_a_defining_checkout_never_reads_a_run_without_the_rollup_job_green():
    """(e) On a checkout whose workflow files define the all-jobs-passed job, a head with one passed checks run that
    carries no such job is never green: the wait keeps listing to its deadline, and the line is not CI green. The rule
    holds for the defining checkout only, so this case pins the side the builder must not loosen. Fake clock."""
    no_rollup_scope("checks run with success, no rollup job, defining checkout", NO_ROLLUP_GREEN)
    raised, clock, calls, deadline = wait_for_on_fakes([NO_ROLLUP_GREEN], 100, line=True, checkout=CHECKOUT_DEFINES)
    detail = wait_detail(raised, clock, calls, deadline) + " line=%r" % clock.line
    check("defining checkout: a passed run with no rollup job is not CI green",
          not str(clock.line).startswith("CI green"), detail)
    check("defining checkout: the wait ends at its deadline", abs(clock.now - deadline) < 1e-6, detail)


def case_the_checkout_read_makes_no_github_call():
    """The discriminator reads the checkout's workflow files from disk, and makes no GitHub read for them. Pin: on each
    checkout the in-process watch makes only run list and run view calls. The subprocess watch, on the no-job checkout,
    makes no call that reads a repo or workflow file (a contents path, an actions/workflows path, a .github or .yml
    name, or a workflow view). A builder that asks GitHub for the workflow files fails here."""
    reads = {("run", "list"), ("run", "view")}
    for label, checkout in (("defining", CHECKOUT_DEFINES), ("no-job", CHECKOUT_NO_JOB),
                            ("no-folder", CHECKOUT_NO_FOLDER)):
        raised, clock, calls, deadline = wait_for_on_fakes([NO_ROLLUP_GREEN], 100, line=True, checkout=checkout)
        kinds = sorted({tuple(a[:2]) for _, a in calls})
        check("%s checkout: the watch reads runs only (calls %r)" % (label, kinds), set(kinds) <= reads,
              wait_detail(raised, clock, calls, deadline))
    res = run_hook(bash("gh pr ready 12"), fixture(READY, [NO_ROLLUP_GREEN]), checkout=CHECKOUT_NO_JOB,
                   extra={"CI_WAKE_DEADLINE": "4"})
    file_reads = [c for c in res.calls if is_file_read(c)]
    check("no-job checkout, subprocess watch: no call reads a repo or workflow file (%r)" % file_reads,
          not file_reads, why(res))
    check("no-job checkout, subprocess watch: the run list was read (the pin is not vacuous)",
          count(res, "run", "list") >= 1, why(res))


def is_file_read(argv):
    """True for a gh call that reads a repo or workflow file, by its path or its verb."""
    text = " ".join(argv)
    return (any(part in text for part in ("contents", "actions/workflows", ".github", ".yml", ".yaml"))
            or list(argv[:2]) == ["workflow", "view"])


# The cwd of these cases is a subfolder of a checkout: one level down, and two levels down (see the docstring on the root).
SUBFOLDERS = ("hooks", "a/b")


def case_a_subfolder_of_a_defining_checkout_settles_as_its_root_does():
    """F2. The watcher decides "this repo defines the rollup job" from the checkout that holds the cwd, not the cwd folder
    alone. The checkout's workflow files define all-jobs-passed. A draft-era checks run (rollup skipped) beside a green
    lane-touched-tests run is not CI green with cwd at the checkout root: the wait keeps listing to its deadline. With cwd
    in a subfolder of that checkout, the wait ends with the same line at the same time. Fake clock, 100 s budget."""
    runs = [DRAFT_RAN, LANE_GREEN]
    root = checkout_folder(CHECKOUT_DEFINES, git="dir")
    _, root_clock, root_calls, root_deadline = wait_for_on_fakes(runs, 100, line=True, cwd=root)
    root_detail = wait_detail(None, root_clock, root_calls, root_deadline) + " line=%r" % root_clock.line
    check("checkout root: the line is not CI green", not str(root_clock.line).startswith("CI green"), root_detail)
    check("checkout root: the wait ends at its deadline", abs(root_clock.now - root_deadline) < 1e-6, root_detail)
    for sub in SUBFOLDERS:
        raised, clock, calls, deadline = wait_for_on_fakes(runs, 100, line=True, cwd=nested_folder(root, sub))
        detail = wait_detail(raised, clock, calls, deadline) + " line=%r" % clock.line
        check("cwd in %s: the line is not CI green" % sub, not str(clock.line).startswith("CI green"), detail)
        check("cwd in %s: the wait ends at its deadline" % sub, abs(clock.now - deadline) < 1e-6, detail)
        check("cwd in %s: the line is the checkout root's line" % sub, clock.line == root_clock.line, detail)


def case_a_worktree_subfolder_settles_as_its_checkout_root_does():
    """F2, a worktree: the checkout root holds a `.git` file, not a folder. The same wanted result as the case above, with
    cwd in "hooks": not CI green, the checkout root's line, and the wait ends at its deadline. Fake clock, 100 s budget."""
    runs = [DRAFT_RAN, LANE_GREEN]
    root = checkout_folder(CHECKOUT_DEFINES, git="file")
    _, root_clock, _, _ = wait_for_on_fakes(runs, 100, line=True, cwd=root)
    raised, clock, calls, deadline = wait_for_on_fakes(runs, 100, line=True, cwd=nested_folder(root, "hooks"))
    detail = wait_detail(raised, clock, calls, deadline) + " line=%r" % clock.line
    check("worktree, cwd in hooks: the line is not CI green", not str(clock.line).startswith("CI green"), detail)
    check("worktree, cwd in hooks: the wait ends at its deadline", abs(clock.now - deadline) < 1e-6, detail)
    check("worktree, cwd in hooks: the line is the checkout root's line", clock.line == root_clock.line, detail)


def case_a_subfolder_of_a_checkout_with_no_rollup_job_reads_run_conclusions():
    """F2 control. A subfolder of a checkout whose workflow files define no all-jobs-passed job, or of a checkout with no
    .github folder, reads the run conclusions as its root does: a passed checks run with no rollup job is CI green on the
    head. Fake clock, 100 s budget."""
    for label, checkout in (("no-job checkout", CHECKOUT_NO_JOB), ("no-.github checkout", CHECKOUT_NO_FOLDER)):
        root = checkout_folder(checkout, git="dir")
        for sub in SUBFOLDERS:
            raised, clock, calls, deadline = wait_for_on_fakes([NO_ROLLUP_GREEN], 100, line=True,
                                                               cwd=nested_folder(root, sub))
            detail = wait_detail(raised, clock, calls, deadline) + " line=%r" % clock.line
            check("control: %s, cwd in %s: the line is CI green on the head" % (label, sub),
                  str(clock.line).startswith("CI green on %s" % SHA7), detail)


def case_a_no_job_checkout_nested_in_a_defining_one_is_read_alone():
    """F2 pin: no checkout above the cwd's own root is read. An outer checkout defines all-jobs-passed. A no-job checkout,
    with its own `.git` folder, sits inside it. With cwd in that inner checkout, and in a folder below it, a passed checks
    run with no rollup job is CI green, as the inner checkout's files say. A walk that reaches the outer checkout's
    workflow files waits instead. Fake clock, 100 s budget."""
    outer = checkout_folder(CHECKOUT_DEFINES, git="dir")
    inner = nested_folder(outer, "vendor/inner")
    write_checkout(inner, CHECKOUT_NO_JOB, git="dir")
    for where, cwd in (("the inner root", inner), ("a folder below the inner root", nested_folder(inner, "hooks"))):
        raised, clock, calls, deadline = wait_for_on_fakes([NO_ROLLUP_GREEN], 100, line=True, cwd=cwd)
        detail = wait_detail(raised, clock, calls, deadline) + " line=%r" % clock.line
        check("nested no-job checkout, cwd in %s: the line is CI green on the head" % where,
              str(clock.line).startswith("CI green on %s" % SHA7), detail)


# F3: the forms of a workflow file that decide whether it defines the rollup job. Each row: (label, file name, file text,
# whether the file defines the rollup job). The name is the constant the rule reads (merge.py ROLLUP_JOB is this one).
F3_FORMS = [
    ("a comment line holds the name", "checks.yml",
     "name: checks\non: pull_request\njobs:\n  # %s:\n  lint:\n    runs-on: ubuntu-latest\n" % REQUIRED_CHECK, False),
    ("a run script body holds the name", "checks.yml",
     "name: checks\non: pull_request\njobs:\n  lint:\n    runs-on: ubuntu-latest\n    steps:\n"
     "      - run: |\n          echo ok\n          name: %s\n" % REQUIRED_CHECK, False),
    ("a quoted run string holds the name", "checks.yml",
     "name: checks\non: pull_request\njobs:\n  lint:\n    runs-on: ubuntu-latest\n    steps:\n"
     "      - run: echo \"%s:\"\n" % REQUIRED_CHECK, False),
    ("a single-quoted job key", "checks.yml",
     "name: checks\non: pull_request\njobs:\n  '%s':\n    runs-on: ubuntu-latest\n" % REQUIRED_CHECK, True),
    ("a double-quoted job key", "checks.yml",
     "name: checks\non: pull_request\njobs:\n  \"%s\":\n    runs-on: ubuntu-latest\n" % REQUIRED_CHECK, True),
    ("CRLF line ends", "checks.yml",
     "name: checks\r\non: pull_request\r\njobs:\r\n  %s:\r\n    runs-on: ubuntu-latest\r\n" % REQUIRED_CHECK, True),
    ("a .yaml file", "checks.yaml", workflow_text([REQUIRED_CHECK]), True),
    ("a job whose name property is the rollup name", "checks.yml",
     "name: checks\non: pull_request\njobs:\n  gate:\n    name: %s\n    runs-on: ubuntu-latest\n" % REQUIRED_CHECK, True),
    ("a lone quote in text before the jobs block", "checks.yml",
     "name: checks\ndescription: it's the checks run\non: pull_request\njobs:\n  %s:\n    runs-on: ubuntu-latest\n"
     % REQUIRED_CHECK, True),
    ("a comment opener in a quoted string before the jobs block", "checks.yml",
     "name: \"checks # not a comment\"\non: pull_request\njobs:\n  %s:\n    runs-on: ubuntu-latest\n" % REQUIRED_CHECK, True),
    ("a comment after the jobs key", "checks.yml",
     "name: checks\non: pull_request\njobs:  # the jobs\n  %s:\n    runs-on: ubuntu-latest\n" % REQUIRED_CHECK, True),
    ("a UTF-8 BOM before the name line", "checks.yml",
     "\ufeffname: checks\non: pull_request\njobs:\n  %s:\n    runs-on: ubuntu-latest\n" % REQUIRED_CHECK, True),
    ("a UTF-8 BOM before the jobs key", "checks.yml",
     "\ufeffjobs:\n  %s:\n    runs-on: ubuntu-latest\n" % REQUIRED_CHECK, True),
]


def case_rollup_name_forms_in_a_workflow_file():
    """F3. Wanted: a job key or a `name:` property of a job under `jobs:` counts as defining the rollup job, in any quoting,
    in CRLF line ends, in a .yaml file, after a lone quote, after a comment opener inside a quoted string, after a comment
    on the jobs line, and behind a UTF-8 BOM. The name counts nowhere in a comment, a run script body or a quoted run
    string. job_named (the text) and defines_job (the checkout folder holding the file) must agree on each row.
    The BOM row before the jobs key is the one a fix must reach. No clock: a file read."""
    mod = ci_wake_module()
    for label, filename, text, defines in F3_FORMS:
        wanted = "defines the rollup job" if defines else "defines no job"
        got_text = bool(mod.job_named(text, REQUIRED_CHECK))
        check("job_named, %s: %s" % (label, wanted), got_text == defines, "got %r" % got_text)
        got_file = bool(mod.defines_job(checkout_folder({filename: text}), REQUIRED_CHECK))
        check("defines_job, %s: %s" % (label, wanted), got_file == defines, "got %r" % got_file)


def case_the_real_checks_run_is_read_after_a_draft_era_run():
    """The draft's checks run ends success and is listed first. The real run shows only at the third list, after the
    at-once re-list. Green waits for the real run: the hook reads it, and prints one green line for one wake. On main
    the draft-era run is judged green at the first list, and the real run is never read. Control: the same real run
    listed with a skipped draft run reads green (case_draft_run_then_real_run)."""
    label = "draft-era checks run listed first, real checks run with all-jobs-passed passed at the third list"
    res = run_hook(bash("gh pr ready 12"), fixture(READY, [DRAFT_RAN, late(994, 3)]), launcher=FAST_SLEEP_LAUNCHER)
    check("%s: the hook read the real run (994) before any green" % label, "994" in watched(res), why(res))
    expect_verdict(label, res, "green")


def case_a_failed_job_still_wakes_beside_a_draft_era_run():
    """Control: the real run is in progress with its unit job failed, and it is listed first. The
    draft-era run is listed after it. The watch wakes at the first poll that shows the failed job, reads no other run,
    and prints a red line that names unit. Never green."""
    label = "in-progress checks run with a failed unit job, draft-era run listed after it (control)"
    res = run_hook(bash("gh pr ready 12"), fixture(READY, [RUNNING_FAILED, DRAFT_RAN]), launcher=FAST_SLEEP_LAUNCHER)
    expect_verdict(label, res, "red", names_in=["unit"], names_out=["e2e", "lint"])
    check("%s: one status read, of the failed run (971), and none of the draft-era run" % label,
          watched(res) == ["971"], why(res))


def case_run_visible_at_the_at_once_relist_is_judged():
    """The first real run is judged, and wait_for re-lists at once. A run visible at that re-list is judged
    too: a hook that returns after the first judged run never reads it, and says green while it goes on. The
    control lists both runs at the first list, and passes either way. The red row shows the second run (a
    different workflow name, so judge_runs keeps both) only at the second list, the at-once re-list after the
    first run has ended. FAST_SLEEP_LAUNCHER: the pauses cost 0.05 s."""
    fast = dict(launcher=FAST_SLEEP_LAUNCHER, extra={"CI_WAKE_DEADLINE": "15"})
    ready = bash("gh pr ready 12")
    together = run(932, "codeql", "failure", [job("scan", "failure")])
    later = run(932, "codeql", "failure", [job("scan", "failure")], appears_at_list=2,
                unfinished_to_list=2, in_progress_reads=1)
    res = run_hook(ready, fixture(READY, [GREEN, together]), **fast)
    label = "two real runs listed together, the second failed (control)"
    expect_verdict(label, res, "red", names_in=["scan"], names_out=["lint", "unit"])
    check("%s: reads the second run (932)" % label, "932" in watched(res), why(res))
    res = run_hook(ready, fixture(READY, [GREEN, later]), **fast)
    label = "second real run listed at the second list, after the first ended"
    check("%s: reads the second run (932) and lists again" % label,
          "932" in watched(res) and count(res, "run", "list") >= 2, why(res))
    expect_verdict(label, res, "red", names_in=["scan"], names_out=["lint", "unit"])


def case_the_at_once_relist_judges_the_newest_run_of_a_name():
    """The at-once re-list can show a newer run of the same name as a run already judged. judge_runs keeps the
    first run of each name in list order, which is newest first, so the newer run must be judged in place of the
    green one. Control: both runs listed at the first list, newest first, judge red. Red row: the newer run
    shows only at the re-list, after the green run was judged, and the verdict must still be red."""
    ok = run(100, "CI", "success", [job("lint", "success"), job("unit", "success")])
    late_fail = run(101, "CI", "failure", [job("unit", "failure")], appears_at_list=2,
                    unfinished_to_list=2, in_progress_reads=1)
    together = run(101, "CI", "failure", [job("unit", "failure")])
    res = run_hook(bash("gh pr ready 12"), fixture(READY, [together, ok]), extra={"CI_WAKE_DEADLINE": VERDICT_DEADLINE},
                   launcher=FAST_SLEEP_LAUNCHER)
    expect_verdict("both CI runs listed at once, the newer one failed (control)", res, "red",
                   names_in=["unit"], names_out=["lint"])
    res = run_hook(bash("gh pr ready 12"), fixture(READY, [late_fail, ok]), extra={"CI_WAKE_DEADLINE": VERDICT_DEADLINE},
                   launcher=FAST_SLEEP_LAUNCHER)
    label = "newer CI run shows only at the at-once re-list, after the green run was judged"
    check("%s: reads the newer run (101)" % label, "101" in watched(res), why(res))
    expect_verdict(label, res, "red")


def case_failed_re_list_keeps_the_judged_verdict():
    """A red run is judged, then the at-once re-list is refused (HTTP 403). The hook still says red with its failing
    jobs. A red line states a failure the hook read, and no run the refused list could have shown undoes it. A green
    line would claim the whole head passed, so a green run reads unknown instead (the case after this one).
    Control: the same run with no refusal."""
    res = run_hook(bash("gh pr ready 12"), fixture(READY, [RED]), extra={"CI_WAKE_DEADLINE": VERDICT_DEADLINE})
    expect_verdict("red run, no refusal (control)", res, "red", names_in=["unit", "e2e"], names_out=["lint"])
    res = run_hook(bash("gh pr ready 12"), fixture(READY, [RED], list_error_from=2),
                   extra={"CI_WAKE_DEADLINE": VERDICT_DEADLINE})
    label = "red run judged, then the at-once re-list is refused"
    check("%s: reads run 902 and lists twice" % label, "902" in watched(res) and count(res, "run", "list") == 2,
          why(res))
    expect_verdict(label, res, "red", names_in=["unit", "e2e"], names_out=["lint"])


def case_failed_re_list_after_a_green_run_is_unknown():
    """A green run is judged, and then the at-once re-list is refused (HTTP 403). The re-list could have shown a
    red or a still-running run, and a green line would say the whole head passed. So the verdict is `CI unknown`,
    as for any read that could not run. Control: the same green run with no refusal reads green."""
    res = run_hook(bash("gh pr ready 12"), fixture(READY, [GREEN]), extra={"CI_WAKE_DEADLINE": VERDICT_DEADLINE})
    expect_verdict("green run, no refusal (control)", res, "green")
    res = run_hook(bash("gh pr ready 12"), fixture(READY, [GREEN], list_error_from=2),
                   extra={"CI_WAKE_DEADLINE": VERDICT_DEADLINE})
    label = "green run judged, then the at-once re-list is refused"
    check("%s: reads run 901 and lists twice" % label, "901" in watched(res) and count(res, "run", "list") == 2,
          why(res))
    expect_verdict(label, res, "unknown")


def case_green_run_judged_past_the_deadline_is_not_green():
    """A green run ends at the deadline, so its jobs read is at the deadline too: no time is left for the at-once
    re-list, and wait_for returns after the one judged run. A red run that shows only at a later list (codeql) is
    then unread, and a line that says CI green would hide it. The line must be unknown, or the re-list must run and
    find the red run. Scope first: the green run's jobs read is at the deadline, so the case reaches that branch.
    Control: a red run that ends at the deadline, with no later run, stays red with its failing jobs. The status
    reads are 30 s apart, so the last one is at 90 s and the run ends at the 100 s deadline."""
    budget = 100
    later_red = run(931, "codeql", "failure", [job("scan", "failure")], appears_at_list=2)
    label = "green run ends at the deadline, a red run shows only at a later list"
    raised, clock, calls, deadline = wait_for_on_fakes([GREEN, later_red], budget, ends_at={901: budget}, line=True)
    detail = wait_detail(raised, clock, calls, deadline) + " line=%r" % clock.line
    jobs_reads = [t for t, a in calls if a[:3] == ["run", "view", "901"] and "databaseId" in " ".join(a)]
    check("%s: the green run's jobs read is at or past the deadline (scope)" % label,
          bool(jobs_reads) and jobs_reads[-1] >= deadline - 1e-6, detail)
    check("%s: the line is not CI green, the later run is unread" % label,
          not str(clock.line).startswith("CI green"), detail)

    label = "red run ends at the deadline, no later run (control)"
    raised, clock, calls, deadline = wait_for_on_fakes([RED], budget, ends_at={902: budget}, line=True)
    detail = wait_detail(raised, clock, calls, deadline) + " line=%r" % clock.line
    check("%s: the line is CI red, naming unit and e2e, not lint" % label,
          str(clock.line).startswith("CI red") and "unit" in clock.line and "e2e" in clock.line
          and "lint" not in clock.line, detail)


def refused_new_run():
    """A run that first shows at the at-once re-list, completed, whose jobs read is refused (HTTP 403)."""
    return dict(run(931, "codeql", "success", [job("scan", "success")], appears_at_list=2), refuse_jobs_read=True)


def case_refused_re_list_view_keeps_a_judged_red():
    """A red run is judged, then the at-once re-list finds a new run whose jobs read is refused (HTTP 403). The
    refused read cannot undo the judged red run: a red run stays red, whatever the list hid (wait_for's docstring).
    Before the deadline, and past it, where the re-list is the one list left. Scope first: the refused read is
    reached at the re-list. Control: the same refusal after a green run is unknown (the next case)."""
    for where, budget, ends_at in (("before the deadline", 3600, None), ("past the deadline", 100, {902: 100})):
        label = "red run judged %s, the re-list's new run has a refused jobs read" % where
        raised, clock, calls, deadline = wait_for_on_fakes([RED, refused_new_run()], budget, ends_at=ends_at, line=True)
        detail = wait_detail(raised, clock, calls, deadline) + " line=%r" % clock.line
        refused = [t for t, a in calls if a[:3] == ["run", "view", "931"] and "databaseId" in " ".join(a)]
        check("%s: the new run's jobs read is reached (scope)" % label, bool(refused), detail)
        check("%s: the line is CI red, naming unit and e2e" % label,
              str(clock.line).startswith("CI red") and "unit" in clock.line and "e2e" in clock.line, detail)


def case_refused_re_list_view_after_a_green_run_is_unknown():
    """Control. A green run is judged, then the same refused read at the re-list. The unread list could hold a red
    or a running run, so the line is CI unknown, never CI green. Before the deadline, and past it."""
    for where, budget, ends_at in (("before the deadline", 3600, None), ("past the deadline", 100, {901: 100})):
        label = "green run judged %s, the re-list's new run has a refused jobs read (control)" % where
        raised, clock, calls, deadline = wait_for_on_fakes([GREEN, refused_new_run()], budget, ends_at=ends_at, line=True)
        detail = wait_detail(raised, clock, calls, deadline) + " line=%r" % clock.line
        refused = [t for t, a in calls if a[:3] == ["run", "view", "931"] and "databaseId" in " ".join(a)]
        check("%s: the new run's jobs read is reached (scope)" % label, bool(refused), detail)
        check("%s: the line is CI unknown, never CI green" % label, str(clock.line).startswith("CI unknown"), detail)


def case_new_runs_on_every_list_are_paced_after_the_at_once_relist():
    """A stream: each list shows one more run that ended. wait_for re-lists once at once after the first
    judged run; from then on each list is 30 s or more after the one before it, so the stream costs one gh
    list per 30 s, not one per run at +0 s. Only the pace is checked: a run first shown after the re-list is
    not judged here."""
    stream = [run(940 + k, "checks", "success", [job("unit", "success"), job(REQUIRED_CHECK, "success")],
                  appears_at_list=k + 1)
              for k in range(12)]
    raised, clock, calls, deadline = wait_for_on_fakes(stream, 3600)
    times = list_times(calls)
    detail = wait_detail(raised, clock, calls, deadline)
    check("stream of 12 runs, one per list: no exception", raised is None, detail)
    check("stream of 12 runs, one per list: lists are 30 s or more apart after the at-once re-list, "
          "%d lists" % len(times), lists_paced(calls, deadline, stream), detail)


# watch_run, in process, on fakes (decision ci-wait-reads-run-status). No gh runs and no wait is real.
T0 = 1000.0   # where the fake clock starts


class FakeTime:
    """The module's `time`. It moves only when the code sleeps. A loop that never ends fails
    after 400 sleeps, so it cannot hang the run. probe(clock), when given, runs before each sleep moves the clock,
    so a case reads the state the watch holds at that moment."""

    def __init__(self, probe=None):
        self.now, self.sleeps, self.probe = T0, [], probe

    def monotonic(self):
        return self.now

    def time(self):
        return self.now

    def sleep(self, seconds):
        if self.probe is not None:
            self.probe(self)
        self.sleeps.append(seconds)
        if len(self.sleeps) > 400:
            raise AssertionError("runaway wait: 400 sleeps")
        self.now += max(seconds, 0)


def status_reply(status):
    return (0, json.dumps({"status": status}) + "\n", "")


def watch_run_on_fakes(replies, budget):
    """Run watch_run(7, cwd, deadline) in process. The module's `gh` is scripted: one
    (rc, stdout, stderr) per call, the last repeats, or a function of the clock's time that
    returns one. Its `time` is the fake clock. Its `subprocess`
    and `shutil` are fakes that record a direct call (the old `gh run watch` path) and start nothing.
    budget: seconds from the clock's start to the deadline.
    -> (module, exception or None, clock, gh calls [(time, args)], direct subprocess calls)."""
    spec = importlib.util.spec_from_file_location("ci_wake_under_test", MODULE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    clock, calls, direct = FakeTime(), [], []

    def fake_gh(args, cwd, timeout=None):
        calls.append((clock.now, list(args)))
        if len(calls) > 400:
            raise AssertionError("runaway reads: 400 gh calls")
        if callable(replies):
            return replies(clock.now)
        return replies[min(len(calls), len(replies)) - 1]

    class Proc:
        returncode, args = 0, []

        def wait(self, timeout=None):
            return 0

        def communicate(self, *a, **kw):
            return b"", b""

        def poll(self):
            return 0

        def kill(self):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def popen(argv, *a, **kw):
        direct.append(list(argv)[1:])
        return Proc()

    def run_(argv, *a, **kw):
        popen(argv)
        return types.SimpleNamespace(returncode=0, stdout=b"", stderr=b"", args=argv)

    fake_subprocess = types.SimpleNamespace(Popen=popen, run=run_, DEVNULL=-3, PIPE=-1, STDOUT=-2,
                                            TimeoutExpired=subprocess.TimeoutExpired)
    fake_shutil = types.SimpleNamespace(which=lambda name, *a, **kw: "gh-fake")
    deadline = clock.now + budget
    with mock.patch.object(mod, "time", clock), mock.patch.object(mod, "gh", fake_gh), \
            mock.patch.object(mod, "subprocess", fake_subprocess), mock.patch.object(mod, "shutil", fake_shutil), \
            mock.patch.dict(os.environ, home_env()):
        try:
            mod.watch_run(7, os.getcwd(), deadline)
            raised = None
        except Exception as e:   # Unknown is the one the cases look for
            raised = e
    return mod, raised, clock, calls, direct


def read_times(calls):
    return [t for t, a in calls if is_poll(a, "7")]


def only_polls(calls, n):
    """True when the watch made exactly n gh calls, and each one is a poll read of run 7 (is_poll)."""
    return len(calls) == n and all(is_poll(a, "7") for _, a in calls)


def spaced(times, gap=30):
    return all(b - a >= gap for a, b in zip(times, times[1:]))


def watch_detail(raised, clock, calls, direct):
    return "raised=%r gh=%r direct=%r sleeps=%r" % (raised, [" ".join(a) for _, a in calls], direct, clock.sleeps)


def case_watch_run_reads_the_status_until_completed():
    """in_progress, in_progress, completed: three reads of `run view 7 --json status`, 30 s or more
    apart, the first before any pause, none after `completed`. Never `gh run watch`, direct or by gh()."""
    label = "watch_run, in_progress twice then completed"
    mod, raised, clock, calls, direct = watch_run_on_fakes(
        [status_reply("in_progress"), status_reply("in_progress"), status_reply("completed")], 3600)
    times, detail = read_times(calls), watch_detail(raised, clock, calls, direct)
    check("%s: returns, no exception" % label, raised is None, detail)
    check("%s: never starts `gh run watch`" % label,
          direct == [] and not any(a[:2] == ["run", "watch"] for _, a in calls), detail)
    check("%s: makes three poll reads of run 7 (status), and no other gh call" % label,
          only_polls(calls, 3), detail)
    check("%s: reads at least 30 s apart" % label, len(times) == 3 and spaced(times), detail)
    check("%s: the first read comes before any pause" % label, times[:1] == [T0], detail)


def case_watch_run_completed_at_the_first_read_does_not_pause():
    label = "watch_run, completed at the first read"
    mod, raised, clock, calls, direct = watch_run_on_fakes([status_reply("completed")], 3600)
    check("%s: one read, no pause, no exception, no `gh run watch`" % label,
          raised is None and only_polls(calls, 1) and clock.sleeps == [] and direct == [],
          watch_detail(raised, clock, calls, direct))


def case_watch_run_returns_at_the_deadline():
    """The run never completes. watch_run returns, no exception, with its last pause ending at the
    deadline: not before it, not past it. Reads stay 30 s or more apart."""
    for budget in (100, 10):
        label = "watch_run, always in_progress, deadline in %d s" % budget
        mod, raised, clock, calls, direct = watch_run_on_fakes([status_reply("in_progress")], budget)
        times, detail = read_times(calls), watch_detail(raised, clock, calls, direct)
        check("%s: returns, no exception, no `gh run watch`" % label, raised is None and direct == [], detail)
        check("%s: returns at the deadline, not before it and not past it" % label,
              abs(clock.now - (T0 + budget)) < 1e-6, "%s now=%.1f" % (detail, clock.now - T0))
        check("%s: only status reads, at least 30 s apart" % label,
              len(times) >= 1 and len(times) == len(calls) and spaced(times), detail)
        if budget == 100:
            check("%s: keeps reading while the run is in progress (3 reads or more)" % label,
                  len(times) >= 3, detail)


def case_watch_run_at_or_past_the_deadline_reads_nothing():
    """A call made at its deadline (budget 0) or past it (budget below 0) makes no read and returns
    at once, though the run is in progress: the clock does not move, so no pause either."""
    for budget in (0, -30):
        label = "watch_run, always in_progress, deadline already passed (%d s)" % budget
        mod, raised, clock, calls, direct = watch_run_on_fakes([status_reply("in_progress")], budget)
        detail = watch_detail(raised, clock, calls, direct)
        check("%s: returns, no exception, no `gh run watch`" % label, raised is None and direct == [], detail)
        check("%s: makes no gh call, so no `run view` read" % label, calls == [], detail)
        check("%s: returns at once, the clock does not move" % label, clock.now == T0, detail)


def case_watch_run_failed_read_is_unknown_after_one_retry():
    """A failed read, or one that is not JSON, is read once more after the 30 s pause. A second
    failed read ends the wait: Unknown, and no third read of that failure."""
    rows = (
        ("gh exits 1 at the first read", [(1, "", "HTTP 401: Bad credentials")], 2),
        ("gh prints non-JSON at the first read", [(0, "<html>not json</html>", "")], 2),
        ("gh exits 1 at the second read", [status_reply("in_progress"), (1, "", "HTTP 502: Bad Gateway")], 3),
    )
    for label, replies, reads in rows:
        mod, raised, clock, calls, direct = watch_run_on_fakes(replies, 3600)
        detail = watch_detail(raised, clock, calls, direct)
        check("watch_run, %s: raises Unknown" % label, isinstance(raised, mod.Unknown), detail)
        check("watch_run, %s: %d reads (one retry), no `gh run watch`" % (label, reads),
              len(calls) == reads and direct == [], detail)
        check("watch_run, %s: the retry comes 30 s or more after the failed read" % label,
              spaced(read_times(calls)), detail)


def case_watch_run_retries_a_failed_read_once_and_goes_on():
    """A failed read, then `completed`: the retry succeeds, so watch_run returns with no exception
    after two reads, 30 s apart. A failed read, then queued, then `completed`: it reads on."""
    rows = (
        ("failed then completed", [(1, "", "HTTP 502: Bad Gateway"), status_reply("completed")], 2),
        ("failed, queued, then completed",
         [(1, "", "HTTP 502: Bad Gateway"), status_reply("queued"), status_reply("completed")], 3),
    )
    for label, replies, reads in rows:
        mod, raised, clock, calls, direct = watch_run_on_fakes(replies, 3600)
        detail = watch_detail(raised, clock, calls, direct)
        check("watch_run, %s: returns, no exception, no `gh run watch`" % label,
              raised is None and direct == [], detail)
        check("watch_run, %s: %d status reads, 30 s or more apart" % (label, reads),
              only_polls(calls, reads) and spaced(read_times(calls)), detail)


def case_watch_run_reads_past_a_queued_status():
    """queued, queued, completed: three reads, 30 s or more apart, and a return after the third.
    `queued` is not `completed`, so the wait goes on."""
    mod, raised, clock, calls, direct = watch_run_on_fakes(
        [status_reply("queued"), status_reply("queued"), status_reply("completed")], 3600)
    detail = watch_detail(raised, clock, calls, direct)
    check("watch_run, queued twice then completed: returns, no exception", raised is None, detail)
    check("watch_run, queued twice then completed: three status reads, 30 s or more apart",
          only_polls(calls, 3) and spaced(read_times(calls)), detail)


def case_watch_run_retry_never_reads_or_pauses_past_the_deadline():
    """A failed read with the deadline 10 s away: the retry pause ends at the deadline at the latest,
    and no gh call comes at or after it. Whether watch_run raises Unknown or returns is not pinned."""
    budget = 10
    mod, raised, clock, calls, direct = watch_run_on_fakes([(1, "", "HTTP 502: Bad Gateway")], budget)
    detail = watch_detail(raised, clock, calls, direct) + " now=%.1f" % (clock.now - T0)
    check("watch_run, failed read, deadline in %d s: the clock never passes the deadline" % budget,
          clock.now <= T0 + budget, detail)
    check("watch_run, failed read, deadline in %d s: no gh call at or after the deadline" % budget,
          all(t < T0 + budget for t, _ in calls) and len(calls) >= 1, detail)


# watch_run back-off: reads come 30 s apart up to and including the read at BACKOFF_FLAT s after the
# first read, then each gap grows, to BACKOFF_CAP s at most. The watch still ends at WATCH_BUDGET.
BACKOFF_FLAT = 240    # 4 min: nine reads, at 0, 30, ... 240 s
BACKOFF_CAP = 120     # s
WATCH_BUDGET = 3300   # 55 min, the hook's default budget
FLAT_READS = WATCH_BUDGET // 30   # the reads of a never-ending run at a flat 30 s gap


def never_ending_run(budget=WATCH_BUDGET):
    """-> (module, clock, gh calls, [read times as seconds after the first read], [gaps])."""
    mod, raised, clock, calls, direct = watch_run_on_fakes([status_reply("in_progress")], budget)
    rel = [round(t - T0, 6) for t in read_times(calls)]
    return mod, clock, calls, rel, [b - a for a, b in zip(rel, rel[1:])]


def case_watch_run_reads_30_s_apart_for_the_first_four_minutes():
    """The first nine reads sit at 0, 30, ... 240 s. The gap after the read at 240 s is longer
    than 30 s: the boundary is exact, and a flat 30 s gap forever fails the second check."""
    label = "watch_run, never completes, 55 min budget"
    mod, clock, calls, rel, gaps = never_ending_run()
    detail = "reads at %r" % rel[:14]
    check("%s: the first nine reads are 30 s apart, at 0 to 240 s" % label,
          rel[:9] == [30.0 * i for i in range(9)], detail)
    check("%s: the gap after the read at 240 s is longer than 30 s" % label,
          len(rel) > 9 and rel[9] - rel[8] > 30, detail)


def case_watch_run_gaps_grow_to_a_cap():
    label = "watch_run, never completes, 55 min budget"
    mod, clock, calls, rel, gaps = never_ending_run()
    detail = "distinct gaps %r in %d reads" % (sorted({round(g, 1) for g in gaps}), len(rel))
    check("%s: no gap is shorter than the one before it" % label, gaps == sorted(gaps), detail)
    check("%s: no gap is longer than %d s" % (label, BACKOFF_CAP), max(gaps) <= BACKOFF_CAP + 1e-6, detail)
    check("%s: the gaps grow past 30 s, to 90 s or more" % label, max(gaps) >= 90, detail)


def case_watch_run_back_off_keeps_the_deadline_and_cuts_the_reads():
    """The default budget stays 55 min. A never-ending run ends exactly at its deadline, with no read at
    or after it, in the flat phase (250) and in the growth phase (400, 1000, 3300). Over the 55 min the
    watch reads at most half as often as a flat 30 s gap does."""
    for budget in (250, 400, 1000, WATCH_BUDGET):
        label = "watch_run, never completes, deadline in %d s" % budget
        mod, clock, calls, rel, gaps = never_ending_run(budget)
        detail = "end=%.1f reads=%d last=%r" % (clock.now - T0, len(rel), rel[-3:])
        check("%s: ends at the deadline, not before it and not past it" % label,
              abs(clock.now - (T0 + budget)) < 1e-6, detail)
        check("%s: no read at or after the deadline" % label, all(t < budget for t in rel), detail)
    check("the hook's default budget is %d s (55 min)" % WATCH_BUDGET, mod.DEFAULT_DEADLINE == WATCH_BUDGET,
          "DEFAULT_DEADLINE=%r" % mod.DEFAULT_DEADLINE)
    check("watch_run, never completes, 55 min budget: at most %d reads (half of %d at a flat 30 s)"
          % (FLAT_READS // 2, FLAT_READS), len(rel) <= FLAT_READS // 2, "reads=%d" % len(rel))


def case_watch_run_completed_wakes_on_the_next_read():
    """The status turns `completed` at a moment between two reads: in the flat phase (5, 100), just
    after the read at 240 s (241), and deep in the growth phase (1000, 2500). The watch ends at the
    first read that sees it: on the schedule a never-ending run keeps, with no pause after that read,
    and no later than the gap that was running."""
    _, _, _, baseline, _ = never_ending_run()
    for flip in (5, 100, 241, 1000, 2500):
        label = "watch_run, completed %d s after the first read" % flip
        mod, raised, clock, calls, direct = watch_run_on_fakes(
            lambda now, flip=flip: status_reply("completed" if now - T0 >= flip else "in_progress"), WATCH_BUDGET)
        rel = [round(t - T0, 6) for t in read_times(calls)]
        detail = watch_detail(raised, clock, calls, direct) + " reads=%r" % rel[-3:]
        check("%s: returns, no exception" % label, raised is None, detail)
        check("%s: ends at the first read at or after the flip, with no pause after it" % label,
              rel != [] and rel[-1] >= flip and (len(rel) < 2 or rel[-2] < flip)
              and abs(clock.now - T0 - rel[-1]) < 1e-6, detail)
        check("%s: every read is on the schedule of a never-ending run" % label,
              rel == baseline[:len(rel)], detail)
        check("%s: wakes no later than %d s after the flip" % (label, BACKOFF_CAP),
              rel != [] and rel[-1] - flip <= BACKOFF_CAP, detail)


def case_failed_job_wakes_the_watch_at_the_poll_that_shows_it():
    """case 1, on fakes: a run that never completes. Its unit job fails 90 s after the first poll, and the poll at 90 s
    shows it. watch_run returns there: the reads are the schedule's 0, 30, 60 and 90 s, no read after, no pause after.
    Old code reads on to the deadline, since it judges a run only at its end."""
    label = "case 1: watch_run, a job fails at 90 s, the run never completes"
    flip = 90

    def replies(now):
        failed = now - T0 >= flip
        return jobs_reply("in_progress", [job_row("lint", "success", 1001),
                                          job_row("unit", "failure" if failed else None, 1002),
                                          job_row("e2e", None, 1003)])

    mod, raised, clock, calls, direct = watch_run_on_fakes(replies, WATCH_BUDGET)
    rel = [round(t - T0, 6) for t in read_times(calls)]
    detail = watch_detail(raised, clock, calls, direct) + " reads=%r" % rel[-3:]
    check("%s: returns, no exception, no `gh run watch`" % label, raised is None and direct == [], detail)
    check("%s: the last read is the poll at 90 s, and the watch ends there" % label,
          rel == [0.0, 30.0, 60.0, 90.0] and abs(clock.now - T0 - flip) < 1e-6, detail)


# wait_for, in process, on fakes: the pace and the deadline of the run lists. The module's `gh` answers
# `run list` (by the number of the call, as the stub does) and `run view`. Its `time` is the fake clock.
def ci_wake_module():
    """A fresh load of the module under test, for the in-process cases (one home of the load)."""
    spec = importlib.util.spec_from_file_location("ci_wake_under_test", MODULE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def runs_gh(runs, clock, calls, ends_at=None, routes=None, asked_only=False, jobs=None, job_pages=100):
    """The fake `gh` of the run reads, on the fake clock: `run list` (filtered by `--event` when it is given) and `run view`,
    each answered from `runs` as the stub answers them. calls: the list each call is appended to, as (time, args).
    ends_at: {run id: seconds from the clock's start}, as wait_for_on_fakes reads it. routes: answers any other call first
    with a (rc, stdout, stderr), or None to fall through to the run reads. asked_only: `run view` prints only the
    fields its --json names, as gh does. jobs: {run id: the run's jobs as `queue_job` makes them, or a (rc, stdout, stderr)
    that every read of them gets}, answered at repos/O/R/actions/runs/<id>/jobs as they stand on the fake clock, in pages
    of job_pages; a read with no --paginate gets the first page only."""
    def as_of_clock(r, out):
        end = (ends_at or {}).get(r["databaseId"])
        if end is not None and clock.now - T0 < end:
            return dict(out, status="in_progress", conclusion=None)
        return out

    def fake_gh(args, cwd, timeout=None):
        calls.append((clock.now, list(args)))
        if len(calls) > 400:
            raise AssertionError("runaway reads: 400 gh calls")
        if routes is not None:
            got = routes(args)
            if got is not None:
                return got
        read = jobs_read(args)
        if jobs is not None and read in jobs:
            held = jobs[read]
            if isinstance(held, tuple):
                return held
            rows = [job_as_of(j, clock.now - T0) for j in held]
            pages = [{"total_count": len(rows), "jobs": rows[i:i + job_pages]} for i in range(0, len(rows), job_pages)]
            if "--paginate" not in args:
                pages = pages[:1]
            return 0, json.dumps(pages if "--slurp" in args else pages[0]) + "\n", ""
        if args[:2] == ["run", "list"]:
            n = sum(1 for _, a in calls if a[:2] == ["run", "list"])
            event = args[args.index("--event") + 1] if "--event" in args else None
            shown = [as_of_clock(r, GH.listed_view(r, args, n)) for r in runs
                     if r.get("appears_at_list", 1) <= n and (event is None or r["event"] == event)]
            return 0, json.dumps(shown) + "\n", ""
        if args[:2] == ["run", "view"]:
            hits = [r for r in runs if str(r["databaseId"]) == args[2]]
            if hits:
                if hits[0].get("refuse_jobs_read") and "databaseId" in " ".join(args):
                    return 1, "", "HTTP 403: Resource not accessible by integration"
                out = as_of_clock(hits[0], GH.view(hits[0], False))
                if asked_only:
                    asked = args[args.index("--json") + 1].split(",")
                    out = {k: v for k, v in out.items() if k in asked}
                fields = args[args.index("--json") + 1].split(",") if "--json" in args else None
                return 0, json.dumps({k: v for k, v in out.items() if not fields or k in fields}) + "\n", ""
        return 1, "", "stub gh: unsupported: %s" % " ".join(args)
    return fake_gh


def watch_merge_on_fakes(states, runs, rules, budget, lock_dir, number="4399", ends_at=None, background=False, probe=None, events=None,
                         refuse_events_once_at=None, events_page_size=100, refused=None,
                         merged_at=None, jobs=None, job_pages=100, bodies=None):
    """Run watch_merge(number) in process on the fake clock and the fake gh. states: the PR as each REST read of it finds
    it (the last state repeats). merged_at: from that many seconds on the clock, a read finds MERGED_PR instead.
    runs: the fixture runs, read as runs_gh reads them. rules: the base's rules, read at
    repos/O/R/rules/branches/main. budget: seconds from the clock's start to the deadline. background: the hook was
    backgrounded, so the queue wait runs to the deadline. The folder is a checkout with its workflows. probe: see FakeTime.
    events: the PR's issue events, repos/O/R/issues/N/events: [(event, seconds from the clock's start)], oldest first. A
    read shows those whose time the clock has reached (a negative time is before the watch began). "refused": the read
    fails with a 502. None: the fake knows no events read, so it fails too. refuse_events_once_at: the first events read
    at or after that many seconds fails with a 502, and no other; refused, a list, gets that read's time.
    events_page_size: the events come in pages of this size; a read with no --paginate gets the first page only.
    -> (module, the line watch_merge returned or None, clock, gh calls [(time, args)], deadline)."""
    mod = ci_wake_module()
    clock, calls = FakeTime(probe), []
    deadline = clock.now + budget
    refused = [] if refused is None else refused

    def pr_and_rules(args):
        if args[:1] != ["api"] or len(args) < 2:
            return None
        if args[1].endswith("/rules/branches/main"):
            return 0, json.dumps(rules) + "\n", ""
        if args[1].endswith("/pulls/" + number):
            reads = sum(1 for _, a in calls if len(a) > 1 and a[0] == "api" and a[1].endswith("/pulls/" + number))
            state = states[min(reads, len(states)) - 1]
            if merged_at is not None and clock.now - T0 >= merged_at:
                state = MERGED_PR
            return 0, json.dumps(GH.rest_pr(state)) + "\n", ""
        if events is not None and args[1].split("?")[0].endswith("/issues/%s/events" % number):
            once = refuse_events_once_at is not None and not refused and clock.now - T0 >= refuse_events_once_at
            if once:
                refused.append(clock.now - T0)
            if events == "refused" or once:
                return 1, "", "HTTP 502: Bad Gateway"
            shown = [{"id": i + 1, "event": name, "created_at": fake_time_text(at)}
                     for i, (name, at) in enumerate(events) if at <= clock.now - T0]
            pages = [shown[i:i + events_page_size] for i in range(0, len(shown), events_page_size)] or [[]]
            if "--paginate" not in args:
                pages = pages[:1]
            return 0, json.dumps(pages if "--slurp" in args else sum(pages, [])) + "\n", ""
        other = args[1].rsplit("/", 1)[-1]
        if bodies and other in bodies and args[1].endswith("/pulls/" + other):
            if bodies[other] is None:
                return 1, "", "HTTP 502: Bad Gateway"
            return 0, json.dumps(dict(GH.rest_pr(pr(int(other))), body=bodies[other])) + "\n", ""
        return None

    fake_gh = runs_gh(runs, clock, calls, ends_at, routes=pr_and_rules, jobs=jobs, job_pages=job_pages)
    fake_shutil = types.SimpleNamespace(which=lambda name, *a, **kw: None)
    folder = checkout_folder(CHECKOUT_DEFINES)
    with mock.patch.object(mod, "time", clock), mock.patch.object(mod, "gh", fake_gh), \
            mock.patch.object(mod, "shutil", fake_shutil):
        line = mod.watch_merge(number, "", folder, deadline, lock_dir, background=background)
    return mod, line, clock, calls, deadline


def locks_held(lock_dir):
    """The names (without .lock) of the lock files in lock_dir that another open handle holds now. A new handle asks for
    each lock without waiting, so a lock this process holds through its own handle refuses it, as it refuses a second
    watch. It keeps no lock: the probe drops each one at once."""
    held = []
    for name in sorted(os.listdir(lock_dir)) if os.path.isdir(lock_dir) else []:
        if not name.endswith(".lock"):
            continue
        fd = os.open(os.path.join(lock_dir, name), os.O_RDWR)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                fcntl.flock(fd, fcntl.LOCK_UN)
        except OSError:
            held.append(name[:-len(".lock")])
        finally:
            os.close(fd)
    return held


def pair_on_fakes(number, pr_at, reads_ready, background_call, foreground_call, lock_dir, runs, ends_at=None, rules=None):
    """Two watch calls on one PR, in process on the fake clock and the fake gh, as two hook calls run in two processes. The
    background call starts at the clock's start: background_call(mod, folder, deadline). pr_at(t): the PR that the REST reads
    of PR `number` find t seconds after the clock's start. reads_ready(pr): True once the foreground call's state holds. The
    foreground call, foreground_call(mod, folder, deadline), starts inside the first read that finds that state, while the
    background call waits there, so the foreground takes its lock first. Each call gets WATCH_BUDGET from its own start.
    runs and ends_at: as runs_gh reads them. rules: the base's rules, read at repos/O/R/rules/branches/main.
    -> (the background call's result, the foreground call's result or None, the clock, [(seconds, locks held)] at each sleep)."""
    mod = ci_wake_module()
    probes = []
    clock = FakeTime(probe=lambda c: probes.append((c.now - T0, locks_held(lock_dir))))
    calls, started, out = [], [False], {}
    folder = checkout_folder(CHECKOUT_DEFINES)

    def route(args):
        if args[:1] == ["workflow"]:
            return 0, json.dumps([{"id": 1, "state": "active"}]) + "\n", ""   # no_workflows reads only that the list is not empty
        if args[:1] != ["api"] or len(args) < 2:
            return None
        if args[1].endswith("/rules/branches/main"):
            return 0, json.dumps(rules or []) + "\n", ""
        if args[1].endswith("/pulls/" + number):
            now_pr = pr_at(clock.now - T0)
            if not started[0] and reads_ready(now_pr):
                started[0] = True
                out["foreground"] = foreground_call(mod, folder, clock.now + WATCH_BUDGET)
            return 0, json.dumps(GH.rest_pr(now_pr)) + "\n", ""
        return None

    fake_gh = runs_gh(list(runs), clock, calls, ends_at=ends_at, routes=route)
    with mock.patch.object(mod, "time", clock), mock.patch.object(mod, "gh", fake_gh):
        out["background"] = background_call(mod, folder, clock.now + WATCH_BUDGET)
    return out.get("background"), out.get("foreground"), clock, probes


def wait_for_on_fakes(runs, budget, ends_at=None, line=False, checkout=CHECKOUT_DEFINES, cwd=None, sha=SHA, push=False,
                      any_run=False, asked_only=False):
    """Run wait_for(SHA, cwd, deadline) in process, with cwd a folder holding `checkout` (see CHECKOUT_DEFINES), or the
    `cwd` given (a subfolder of a checkout, for the checkout-root cases).
    budget: seconds from the clock's start to the deadline. -> (exception or None, clock, gh calls [(time, args)], deadline). shutil is a fake with
    no gh, so a read that bypasses the module's `gh()` ends as Unknown and reaches no real gh.
    ends_at: {run id: seconds from the clock's start}. Until then such a run lists and reads in progress
    with no conclusion; from then on it reads as its fixture says. line: also set clock.result (what
    wait_for returned) and clock.line (the line the hook prints for it). A run with refuse_jobs_read: its
    `run view ... jobs` read exits 1 with HTTP 403. Its status read does not. any_run: passed to wait_for (the draft
    head watch). asked_only: see runs_gh."""
    mod = ci_wake_module()
    clock, calls = FakeTime(), []
    fake_gh = runs_gh(runs, clock, calls, ends_at, asked_only=asked_only)
    fake_shutil = types.SimpleNamespace(which=lambda name, *a, **kw: None)
    deadline = clock.now + budget
    clock.result, clock.line = None, None
    with mock.patch.object(mod, "time", clock), mock.patch.object(mod, "gh", fake_gh), \
            mock.patch.object(mod, "shutil", fake_shutil), mock.patch.dict(os.environ, home_env()):
        try:
            clock.result = mod.wait_for(sha, cwd or checkout_folder(checkout), deadline, push=push, any_run=any_run)
            raised = None
        except Exception as e:
            raised = e
    if line:
        clock.line = verdict_line(mod, raised, clock.result)
    return raised, clock, calls, deadline


def verdict_line(mod, raised, result):
    """The line the hook prints for one outcome: "CI unknown" when wait_for raised, else the verdict of its runs."""
    if raised is not None:
        return "CI unknown: %s" % raised
    try:
        return mod.verdict(SHA, result)
    except mod.Unknown as e:
        return "CI unknown: %s" % e


def list_times(calls):
    return [t for t, a in calls if a[:2] == ["run", "list"]]


def judged_read(args, runs):
    """True for the judged read (`run view <id> --json databaseId,...,jobs`) of a run that ran: the judgement that
    wait_for makes before it lists again. A poll read carries jobs too, but names no databaseId, so it is not one."""
    if args[:2] != ["run", "view"] or "--json" not in args:
        return False
    fields = args[args.index("--json") + 1].split(",")
    if "databaseId" not in fields or "jobs" not in fields:
        return False
    hits = [r for r in runs if str(r["databaseId"]) == args[2]]
    return bool(hits) and hits[0]["conclusion"] not in (None, "skipped")


AT_ONCE = 1   # s: a list this close after a judged jobs read is the at-once re-list


def lists_paced(calls, deadline, runs, gap=30):
    """The pace of wait_for's lists. One list may come at once (within AT_ONCE s of a judged jobs read): the
    re-list after the first judged run, once per wait. That list is the reference for the next one. Every
    other list is `gap` s or more after the list before it. The list made at the deadline, after the last
    pause was cut short, is the one other exception."""
    last, judged_at, used, paced = None, None, False, True
    for t, a in calls:
        if judged_read(a, runs):
            judged_at = t
        elif a[:2] == ["run", "list"]:
            if not used and judged_at is not None and t - judged_at <= AT_ONCE:
                used = True
            elif last is not None and not (t - last >= gap or abs(t - deadline) < 1e-6):
                paced = False
            last, judged_at = t, None
    return paced


def wait_detail(raised, clock, calls, deadline):
    return "raised=%r lists_at=%r end=%.1f deadline=%.1f gh=%r" % (
        raised, [round(t - T0, 1) for t in list_times(calls)], clock.now - T0, deadline - T0,
        [" ".join(a[:3]) for _, a in calls])


def case_wait_for_lists_again_until_a_real_run_shows():
    """wait_for: the real run (922) shows at list 3, after a draft run listed skipped. wait_for lists
    again, 30 s or more apart, and reads that run. Main lists twice, 20 s apart, and gives up."""
    label = "wait_for, draft run skipped, real run at the third list"
    runs = [DRAFT_DONE, run(922, "checks", "success", [job("unit", "success"), job(REQUIRED_CHECK, "success")],
                            appears_at_list=3)]
    raised, clock, calls, deadline = wait_for_on_fakes(runs, 3600)
    times, detail = list_times(calls), wait_detail(raised, clock, calls, deadline)
    check("%s: returns, no exception" % label, raised is None, detail)
    check("%s: lists 3 times or more, the first at once" % label, len(times) >= 3 and times[0] == T0, detail)
    check("%s: lists 30 s or more apart, but one re-list at once after the judged run" % label,
          lists_paced(calls, deadline, runs), detail)
    check("%s: reads the real run (922)" % label,
          any(a[:3] == ["run", "view", "922"] for _, a in calls), detail)


def case_wait_for_lists_until_the_deadline_and_no_further():
    """wait_for: only a skipped draft run, so no real run, ever. It keeps listing, 30 s or more apart,
    and its last pause ends at the deadline: no list after the deadline, no pause past it. A deadline
    10 s away (budget 10): the one pause is cut to 10 s, so the wait never outlasts the deadline."""
    for budget in (100, 10):
        label = "wait_for, only a skipped draft run, deadline in %d s" % budget
        raised, clock, calls, deadline = wait_for_on_fakes([DRAFT_DONE], budget)
        times, detail = list_times(calls), wait_detail(raised, clock, calls, deadline)
        check("%s: ends at the deadline, not before it and not past it" % label,
              abs(clock.now - deadline) < 1e-6, detail)
        check("%s: no list after the deadline" % label, all(t <= deadline + 1e-6 for t in times), detail)
        check("%s: lists 30 s or more apart (no judged run, so no re-list at once)" % label,
              lists_paced(calls, deadline, [DRAFT_DONE]), detail)
        if budget == 100:
            check("%s: keeps listing until the deadline (3 lists or more)" % label, len(times) >= 3, detail)


def case_wait_for_lists_back_off_like_the_status_reads():
    """A head with only a skipped draft run is listed until the deadline. The lists follow the schedule of
    the status reads (30 s apart to 240 s, then growing to 120 s at most) and are at most half as many
    as a flat 30 s gap makes. The one list made at the deadline is the only extra."""
    label = "wait_for, only a skipped draft run, 55 min budget"
    _, _, _, baseline, _ = never_ending_run()
    raised, clock, calls, deadline = wait_for_on_fakes([DRAFT_DONE], WATCH_BUDGET)
    rel = [round(t - T0, 6) for t in list_times(calls)]
    before = [t for t in rel if t < WATCH_BUDGET]
    gaps = [b - a for a, b in zip(before, before[1:])]
    detail = wait_detail(raised, clock, calls, deadline)[:300] + " distinct gaps %r" % sorted({round(g, 1) for g in gaps})
    check("%s: ends at the deadline, with no list after it" % label,
          abs(clock.now - deadline) < 1e-6 and all(t <= WATCH_BUDGET for t in rel), detail)
    check("%s: at most %d lists (half of %d at a flat 30 s)" % (label, FLAT_READS // 2, FLAT_READS),
          len(rel) <= FLAT_READS // 2, "lists=%d" % len(rel))
    check("%s: the lists come at the times of the status reads" % label,
          before == baseline[:len(before)] and len(before) >= 9, detail)
    check("%s: the gaps grow to 90 s or more, never past %d s" % (label, BACKOFF_CAP),
          gaps != [] and 90 <= max(gaps) <= BACKOFF_CAP + 1e-6, detail)


def case_lists_paced_takes_one_at_once_relist_per_wait():
    """The pace check itself, on fixed call lists (no gh, no clock). One list may come at once after a judged
    jobs read; a skipped read between the judged read and that list does not change it (probe: a judged,
    skipped, at-once order is no pace break). A second at-once list, or a list at once after the first, is
    a pace break."""
    listed = ["run", "list", "--commit", SHA]
    judged = ["run", "view", "930", "--json", "databaseId,name,status,conclusion,jobs"]
    skipped = ["run", "view", "931", "--json", "databaseId,name,status,conclusion,jobs"]
    probe_runs = [run(930, "checks", "success", [job("unit", "success")]),
                  run(931, "checks", "skipped", [job("unit", "skipped")])]
    rows = (
        ("judged, skipped, at-once list, then 30 s", True,
         [(0, listed), (30, listed), (30, judged), (30, skipped), (30, listed), (60, listed)]),
        ("at-once list after a judged read, then 30 s", True,
         [(0, listed), (0, judged), (0, listed), (30, listed)]),
        ("second at-once list after the first", False,
         [(0, listed), (0, judged), (0, listed), (0, judged), (0, listed)]),
        ("at-once list after the first one was used", False,
         [(0, listed), (30, listed), (30, judged), (30, listed), (30, judged), (30, listed)]),
        ("two lists 10 s apart", False, [(0, listed), (10, listed)]),
    )
    for label, want, calls in rows:
        got = lists_paced(calls, 3600, probe_runs)
        check("lists_paced, %s: %s" % (label, "paced" if want else "a pace break"), got == want,
              "got %r" % got)


# The watch names the PR's repo on every gh call and gives that repo's verdict. The rows put the PR in
# one repo and the session folder in another. A run read that drops -R searches the folder's repo, finds
# no run, and the hook says "no run yet" for a PR whose CI passed.
# Every case runs the real hook. The cases that wait to a deadline use CI_WAKE_DEADLINE 4, so a wrong
# answer ends in seconds. A verdict case uses 15 s: once the deadline has passed, watch_run makes no status
# read (by design), so a tight deadline under a slow stub start would drop the status-read check.
VERDICT_DEADLINE = "15"
REPO_APP = "shivinate7/home"            # the PR's repo
REPO_HOME = "shivinate7/home-archive"   # the folder's repo: no workflow files


def wf(state="active", repo=None):
    """One entry of `gh workflow list --json`, as the fixture holds it."""
    out = {"id": 1, "name": "checks", "path": ".github/workflows/checks.yml", "state": state}
    if repo:
        out["repo"] = repo
    return out


def in_repo(entry, repo):
    """A copy of a run fixture that exists only in repo."""
    return dict(entry, repo=repo)


def case_wrong_repo_every_gh_call_names_the_pr_repo():
    """The watch passes the PR's -R on every gh call, and its verdict is that repo's own. The folder's
    repo (cwd_repo) holds no run, so a call that drops -R reads nothing and the hook says "no run yet".
    The rows spell the flag both ways and cover a green and a red run."""
    rows = (
        ("--repo, green", "--repo", GREEN, "green", [], ["901"]),
        ("-R, green", "-R", GREEN, "green", [], ["901"]),
        ("--repo, red", "--repo", RED, "red", ["unit", "e2e"], ["902"]),
    )
    for name, spelling, ran, want, names, ids in rows:
        label = "wrong repo, %s" % name
        fx = fixture([pr(214, repo=REPO_APP)], [in_repo(ran, REPO_APP)], cwd_repo=REPO_HOME,
                     workflows=[wf(repo=REPO_APP)])
        res = run_hook(bash("gh pr ready 214 %s %s" % (spelling, REPO_APP)), fx,
                       extra={"CI_WAKE_DEADLINE": VERDICT_DEADLINE})
        expect_verdict(label, res, want, names_in=names)
        check("%s: every gh call passes -R %s" % (label, REPO_APP),
              bool(res.calls) and all(GH.repo_of(c) == REPO_APP for c in res.calls), why(res))
        expect_watch(label, res, ids)


def case_repo_without_ci_starts_no_watch():
    """A repo with no active workflow starts no watch: it wakes once with its CI line (exit 2, on the head
    sha7), and makes no run read. The rows: no repo flag (the incident form), no workflows, and only a
    disabled workflow. The --repo rows also check that the hook asked the PR's repo for its workflows."""
    rows = (
        ("no repo flag, no workflows", "gh pr ready 7", [], False),
        ("--repo, no workflows", "gh pr ready 7 --repo " + REPO_HOME, [], True),
        ("--repo, only a disabled workflow", "gh pr ready 7 --repo " + REPO_HOME,
         [wf(state="disabled_manually", repo=REPO_HOME)], True),
    )
    for name, command, workflows, asks in rows:
        label = "no CI, %s" % name
        fx = fixture([pr(7, repo=REPO_HOME)], [], cwd_repo=REPO_HOME, workflows=workflows)
        res = run_hook(bash(command), fx, extra={"CI_WAKE_DEADLINE": "4"})
        expect_closing_line(label, res)
        expect_no_watch(label, res)
        check("%s: no run list or run view call" % label,
              count(res, "run", "list") == 0 and count(res, "run", "view") == 0, why(res))
        if asks:
            check("%s: workflow list reads -R %s" % (label, REPO_HOME),
                  any(GH.strip_repo(c)[:2] == ["workflow", "list"] and GH.repo_of(c) == REPO_HOME
                      for c in res.calls), why(res))


def case_workflows_but_no_run_on_head_still_says_no_run_yet():
    """Pins existing behaviour (a control). A repo with an active workflow and no run on the head is the
    real alert: the hook waits to its deadline and wakes "CI unknown on <sha7>: no run yet"."""
    fx = fixture([pr(214, repo=REPO_APP)], [], cwd_repo=REPO_APP, workflows=[wf(repo=REPO_APP)])
    res = run_hook(bash("gh pr ready 214 --repo " + REPO_APP), fx, extra={"CI_WAKE_DEADLINE": "4"})
    label = "workflows, no run on the head (control)"
    expect_verdict(label, res, "unknown")
    v = verdict_of(res)
    check("%s: the line says no run yet, on sha7" % label,
          v is not None and v[1] == SHA7 and "no run yet" in v[2], why(res))
    check("%s: wakes at its deadline (3.5 s to 15 s)" % label, 3.5 <= res.elapsed < 15, why(res))


def case_failed_workflow_read_is_not_no_workflows():
    """Pins existing behaviour (a control). A failed `gh workflow list` read is not "no workflows": the watch
    runs as it does today, so a red run still wakes the session with its failing jobs. Rows: exit 1, non-JSON.
    The red verdict is the only CI line: a closing CI line written beside it is a second group, which wake_groups
    reads as a second wake, so it fails here. An unknown read writes no closing line."""
    for name, switch in (("exit 1", "error"), ("non-JSON", "garbage")):
        label = "workflow list %s, red run (control)" % name
        fx = fixture([pr(214, repo=REPO_APP)], [in_repo(RED, REPO_APP)], cwd_repo=REPO_APP,
                     workflows=[wf(repo=REPO_APP)], workflow_list=switch)
        res = run_hook(bash("gh pr ready 214 --repo " + REPO_APP), fx, extra={"CI_WAKE_DEADLINE": VERDICT_DEADLINE})
        expect_verdict(label, res, "red", names_in=["unit", "e2e"])
        expect_watch(label, res, ["902"])


def case_empty_workflow_list_is_no_workflows():
    """A repo with no workflow starts no watch, and wakes once with its CI line. The answer that shows it is
    gh 2.89.0's, probed on shivinate7/session-mailbox (REST total_count 0, no .github/workflows): `gh workflow
    list --json id` writes 0 bytes to stdout and exits 0. It does not write "[]". A repo with a workflow prints
    a JSON list. An empty answer is no workflow, so the hook must not read it as unknown and watch. Rows: no
    repo flag, --repo."""
    rows = (
        ("no repo flag", "gh pr ready 7", False),
        ("--repo", "gh pr ready 7 --repo " + REPO_HOME, True),
    )
    for name, command, asks in rows:
        label = "empty workflow list, %s" % name
        fx = fixture([pr(7, repo=REPO_HOME)], [], cwd_repo=REPO_HOME, workflow_list="empty")
        res = run_hook(bash(command), fx, extra={"CI_WAKE_DEADLINE": "4"})
        check("%s: the hook reads the workflow list" % label, count(res, "workflow", "list") >= 1, why(res))
        if asks:
            check("%s: the list reads -R %s" % (label, REPO_HOME),
                  any(GH.strip_repo(c)[:2] == ["workflow", "list"] and GH.repo_of(c) == REPO_HOME
                      for c in res.calls), why(res))
        expect_closing_line(label, res)
        expect_no_watch(label, res)
        check("%s: no run list or run view call" % label,
              count(res, "run", "list") == 0 and count(res, "run", "view") == 0, why(res))


def case_workflow_list_with_stderr_is_unknown():
    """An answer with exit 0, 0 bytes on stdout and a message on stderr is not the answer of a repo with no
    workflow. It is unknown, so the watch runs and the one line is the red verdict. A none line beside it
    would make two lines, and verdict_of would fail it."""
    fx = fixture([pr(214, repo=REPO_APP)], [in_repo(RED, REPO_APP)], cwd_repo=REPO_APP,
                 workflow_list="empty_stderr")
    res = run_hook(bash("gh pr ready 214 --repo " + REPO_APP), fx, extra={"CI_WAKE_DEADLINE": VERDICT_DEADLINE})
    label = "workflow list exit 0, empty stdout, message on stderr"
    expect_verdict(label, res, "red", names_in=["unit", "e2e"])
    expect_watch(label, res, ["902"])


def case_pr_adding_a_workflow_file_is_not_no_ci():
    """A PR whose own diff adds a .github/workflows file has CI on its head, though the default branch has no
    active workflow. The watch runs and reads that head's red run. The PR's file list is the fixture's `files`
    key, answered for the REST route repos/O/R/pulls/N/files."""
    p = dict(pr(214, repo=REPO_APP), files=[".github/workflows/ci.yml"])
    fx = fixture([p], [in_repo(RED, REPO_APP)], cwd_repo=REPO_APP, workflows=[])
    res = run_hook(bash("gh pr ready 214 --repo " + REPO_APP), fx, extra={"CI_WAKE_DEADLINE": VERDICT_DEADLINE})
    label = "PR adds a workflow file, no active workflow on the default branch"
    expect_verdict(label, res, "red", names_in=["unit", "e2e"])
    expect_watch(label, res, ["902"])


def file_read_of(call, number):
    """True when a gh call reads the file list of pull request <number>: `gh api repos/O/R/pulls/<n>/files`."""
    plain = GH.strip_repo(call)
    return plain[:1] == ["api"] and any(
        re.fullmatch(r"repos/[^/]+/[^/]+/pulls/%d/files" % number, a) for a in plain[1:])


def case_pr_file_list_read_as_get_so_no_workflow_repo_says_ci_none():
    """The PR's file list is read as a GET. `gh api` sends a POST once a field flag is given with no --method
    (`-F per_page=100`), and GitHub answers a POST to that route with 404. The hook then cannot tell whether the
    PR adds a workflow, so it counts the PR as adding one and watches a head with no CI: it prints "CI unknown on
    <sha7>: no run yet" where it must print "CI none". A POST here is refused by the stub, and the run fails for it.
    Rows: a PR that changes src/app.py, and a PR with no changed files (the empty state). In each row the
    watch stops at the CI none line, with no run list and no run view."""
    rows = (
        ("src/app.py changed", ["src/app.py"]),
        ("no changed files", []),
    )
    for name, files in rows:
        label = "PR file list as GET, no workflow repo, %s" % name
        p = dict(pr(7, repo=REPO_HOME), files=files)
        fx = fixture([p], [], cwd_repo=REPO_HOME, workflow_list="empty")
        res = run_hook(bash("gh pr ready 7"), fx, extra={"CI_WAKE_DEADLINE": "4"})
        check("%s: scope, the hook reads the workflow list" % label, count(res, "workflow", "list") >= 1, why(res))
        reads = [c for c in res.calls if file_read_of(c, 7)]
        check("%s: the file list is read once" % label, len(reads) == 1, why(res))
        sent = GH.method_of(reads[0]) if len(reads) == 1 else "no read"
        check("%s: that read is a GET (sent %s)" % (label, sent), sent == "GET", why(res))
        expect_closing_line(label, res)
        check("%s: no run list or run view call" % label,
              count(res, "run", "list") == 0 and count(res, "run", "view") == 0, why(res))


# Selector forms that leave the repo out of the hook's own parse. The PR lives in REPO_APP, and the folder
# is REPO_HOME, which has no workflow. Each form must give the PR's verdict, and every gh call after the
# pr view must name REPO_APP with -R, taken from the PR's own url field.
URL_APP = "https://github.com/%s/pull/214" % REPO_APP


def after_pr_view(res):
    """The gh calls made after the watch's PR read (gh api), in order. [] when there is none."""
    idx = next((i for i, c in enumerate(res.calls) if GH.strip_repo(c)[:1] == ["api"]), None)
    return [] if idx is None else res.calls[idx + 1:]


def pins_pr_repo_after_pr_view(label, command, pr_fields=None, background=False):
    """Run the hook from the folder, with the PR in REPO_APP (pr_fields: the PR as the stub reads it, by default ready).
    background: the call ran in the background, so the watch's PR reads follow the schedule. The verdict must be the PR's
    green run. The gh calls after the pr view must include a workflow list and a run list, and each must carry -R REPO_APP."""
    fx = fixture([pr_fields or pr(214, repo=REPO_APP)], [in_repo(GREEN, REPO_APP)], cwd_repo=REPO_HOME,
                 workflows=[wf(repo=REPO_APP)])
    res = run_hook(bash(command, background=background), fx, extra={"CI_WAKE_DEADLINE": VERDICT_DEADLINE},
                   launcher=FAST_SLEEP_LAUNCHER if background else None)
    expect_verdict(label, res, "green")
    after = after_pr_view(res)
    kinds = [GH.strip_repo(c)[:2] for c in after]
    check("%s: after its pr view, the watch makes a workflow list and a run list" % label,
          ["workflow", "list"] in kinds and ["run", "list"] in kinds, why(res))
    check("%s: every gh call after pr view passes -R %s" % (label, REPO_APP),
          bool(after) and all(GH.repo_of(c) == REPO_APP for c in after), why(res))
    expect_watch(label, res, ["901"])


def case_url_selector_pins_pr_repo_on_later_calls():
    """A URL selector with no -R names the PR's own repo on every later call. Two rows: a foreground call on a ready PR,
    and a background call on a PR that reads draft at its first read and ready at its second, so the watch's later PR
    reads come from the schedule. They name the URL's repo, never the folder's."""
    pins_pr_repo_after_pr_view("URL selector, no -R", "gh pr ready " + URL_APP)
    pins_pr_repo_after_pr_view("background URL selector, no -R, PR ready at its second read", "gh pr ready " + URL_APP,
                               pr_fields=dict(pr(214, draft=True, repo=REPO_APP), turns_ready_at_read=2), background=True)


def case_gh_repo_prefix_pins_pr_repo_on_later_calls():
    pins_pr_repo_after_pr_view("GH_REPO prefix", "GH_REPO=%s gh pr ready 214" % REPO_APP)


def case_attached_short_repo_flag_pins_pr_repo_on_later_calls():
    pins_pr_repo_after_pr_view("attached -R, -Ro/r", "gh pr ready 214 -R%s" % REPO_APP)


def case_equals_short_repo_flag_pins_pr_repo_on_later_calls():
    pins_pr_repo_after_pr_view("-R=o/r", "gh pr ready 214 -R=%s" % REPO_APP)


def case_folder_without_workflows_still_watches_the_pr_repo():
    """The folder's repo has no workflow and the PR's repo has one. The watch must still run, and report
    the PR repo's verdict. The run here is red, so an empty folder cannot pass for it."""
    fx = fixture([pr(214, repo=REPO_APP)], [in_repo(RED, REPO_APP)], cwd_repo=REPO_HOME,
                 workflows=[wf(repo=REPO_APP)])
    res = run_hook(bash("gh pr ready " + URL_APP), fx, extra={"CI_WAKE_DEADLINE": VERDICT_DEADLINE})
    label = "folder without workflows, PR repo with a red run"
    expect_verdict(label, res, "red", names_in=["unit", "e2e"])
    expect_watch(label, res, ["902"])


def case_exported_gh_repo_names_the_pr_repo():
    """The hook reads GH_REPO only as a prefix of the `gh pr ready` command. `export GH_REPO=o/r` (bash) and
    `$env:GH_REPO = "o/r"` (PowerShell) set it for gh in the shell, not for the hook. The hook's own gh calls
    then go to the folder's repo, which holds no PR here, and it says nothing. Controls: the prefix form, and
    a GH_REPO already in the hook's own environment (gh reads it for every call). Both controls pass either way."""
    fx = fixture([pr(214, repo=REPO_APP)], [in_repo(GREEN, REPO_APP)], cwd_repo=REPO_HOME,
                 workflows=[wf(repo=REPO_APP)])
    rows = (
        ("GH_REPO prefix (control)", bash("GH_REPO=%s gh pr ready 214" % REPO_APP), {}),
        ("GH_REPO in the hook's environment (control)", bash("gh pr ready 214"), {"GH_REPO": REPO_APP}),
        ("export GH_REPO, bash", bash("export GH_REPO=%s && gh pr ready 214" % REPO_APP), {}),
        ("$env:GH_REPO, PowerShell", powershell('$env:GH_REPO = "%s"; gh pr ready 214' % REPO_APP), {}),
    )
    for label, payload, env in rows:
        res = run_hook(payload, fx, extra=dict({"CI_WAKE_DEADLINE": VERDICT_DEADLINE}, **env))
        check("%s: the watch reads run 901 in %s" % (label, REPO_APP), "901" in watched(res), why(res))
        expect_verdict(label, res, "green")


def case_callers_gh_repo_never_reaches_the_hook_or_the_stub():
    """A GH_REPO in the shell that starts this suite names no repo for a case: base_env drops it, so the hook's gh calls
    and the stub's here() see the folder's repo. The test sets a decoy itself and restores the caller's value."""
    fx = fixture([pr(214, repo=REPO_HOME)], [in_repo(GREEN, REPO_HOME)], cwd_repo=REPO_HOME,
                 workflows=[wf(repo=REPO_HOME)])
    prior = os.environ.get("GH_REPO")
    os.environ["GH_REPO"] = REPO_APP
    try:
        res = run_hook(bash("gh pr ready 214"), fx, extra={"CI_WAKE_DEADLINE": VERDICT_DEADLINE})
    finally:
        if prior is None:
            os.environ.pop("GH_REPO", None)
        else:
            os.environ["GH_REPO"] = prior
    label = "caller's GH_REPO set to %s" % REPO_APP
    expect_verdict(label, res, "green")


def case_gh_repo_values_the_hook_cannot_read_fall_back_to_the_folder():
    """A GH_REPO the hook cannot expand (`$repo`, `$REPO`, `$(x)`, a backtick) names no repo, so the hook's own
    gh calls go to the folder's repo, as with no GH_REPO. `$null` clears it, and so does `Remove-Item Env:GH_REPO`
    after a set. `unset OTHER` leaves GH_REPO set (control). The folder holds one open PR in the fallback rows, so a
    wrong repo finds nothing. Scope first (the PR read's path), then the verdict."""
    home = fixture([pr(214, repo=REPO_HOME)], [in_repo(GREEN, REPO_HOME)], cwd_repo=REPO_HOME,
                   workflows=[wf(repo=REPO_HOME)])
    app = fixture([pr(214, repo=REPO_APP)], [in_repo(GREEN, REPO_APP)], cwd_repo=REPO_HOME,
                  workflows=[wf(repo=REPO_APP)])
    folder, app_path = "repos/{owner}/{repo}/pulls/214", "repos/%s/pulls/214" % REPO_APP
    rows = (
        ("$env:GH_REPO = $repo", powershell('$env:GH_REPO = $repo; gh pr ready 214'), home, folder),
        ("export GH_REPO=$REPO", bash("export GH_REPO=$REPO && gh pr ready 214"), home, folder),
        ("export GH_REPO=$(x)", bash("export GH_REPO=$(x) && gh pr ready 214"), home, folder),
        ("export GH_REPO=`x`", bash("export GH_REPO=`x` && gh pr ready 214"), home, folder),
        ("$env:GH_REPO = $null", powershell('$env:GH_REPO = $null; gh pr ready 214'), home, folder),
        ("$env:GH_REPO set, then Remove-Item Env:GH_REPO",
         powershell('$env:GH_REPO = "%s"; Remove-Item Env:GH_REPO; gh pr ready 214' % REPO_APP), home, folder),
        ("export GH_REPO, then unset OTHER (control: stays set)",
         bash("export GH_REPO=%s && unset OTHER && gh pr ready 214" % REPO_APP), app, app_path),
    )
    for label, payload, fx, path in rows:
        res = run_hook(payload, fx, extra={"CI_WAKE_DEADLINE": VERDICT_DEADLINE})
        where = "the folder's repo" if path == folder else REPO_APP
        check("%s: the PR read goes to %s" % (label, where), api_reads(res)[:1] == [path],
              "%r; %s" % (api_reads(res), why(res)))
        expect_verdict(label, res, "green")
        expect_watch(label, res, ["901"])


def case_exported_gh_repo_is_cleared_by_unset_and_empty_export():
    """An exported GH_REPO lasts until the command clears it. `unset GH_REPO` and `export GH_REPO=` (empty)
    clear it, so the hook's own gh calls go to the folder's repo, which holds no PR here, and it says nothing.
    The PowerShell form `${env:GH_REPO} = "o/r"` sets it, as `$env:GH_REPO = ...` does."""
    fx = fixture([pr(214, repo=REPO_APP)], [in_repo(GREEN, REPO_APP)], cwd_repo=REPO_HOME,
                 workflows=[wf(repo=REPO_APP)])
    rows = (
        ("export GH_REPO, then unset GH_REPO", bash("export GH_REPO=%s && unset GH_REPO && gh pr ready 214"
                                                    % REPO_APP), "clear"),
        ("export GH_REPO, then export GH_REPO= (empty)", bash("export GH_REPO=%s && export GH_REPO= && gh pr ready 214"
                                                              % REPO_APP), "clear"),
        ("${env:GH_REPO} = o/r, PowerShell", powershell('${env:GH_REPO} = "%s"; gh pr ready 214' % REPO_APP), "set"),
    )
    for label, payload, want in rows:
        res = run_hook(payload, fx, extra={"CI_WAKE_DEADLINE": VERDICT_DEADLINE})
        if want == "clear":
            check("%s: the PR read names no repo (the folder's)" % label,
                  api_reads(res)[:1] == ["repos/{owner}/{repo}/pulls/214"], "%r; %s" % (api_reads(res), why(res)))
            expect_silent(label, res)
            expect_no_watch(label, res)
        else:
            check("%s: the PR read names %s" % (label, REPO_APP),
                  api_reads(res)[:1] == ["repos/%s/pulls/214" % REPO_APP], "%r; %s" % (api_reads(res), why(res)))
            expect_verdict(label, res, "green")
            expect_watch(label, res, ["901"])


def api_reads(res):
    """The words after `api` of every `gh api` call (path, then fields), in order."""
    return [" ".join(c[1:]) for c in map(GH.strip_repo, res.calls) if c[:1] == ["api"] and len(c) > 1]


def graphql_calls(res):
    """Every call the proxy refuses: any `gh pr ...` and `gh api graphql`."""
    return [c for c in map(GH.strip_repo, res.calls) if c[:1] == ["pr"] or c[:2] == ["api", "graphql"]]


def case_pr_read_is_rest_for_every_selector():
    """The PR read goes by `gh api repos/.../pulls`, never `gh pr view`: the cloud proxy refuses GraphQL.
    Rows: number, url, branch, branch with -R, and the empty selector (the folder's branch). The stub
    refuses GraphQL and answers REST names only, so a hook on the GraphQL path wakes unknown."""
    branch = "hook-wave-2"
    folder = tempfile.mkdtemp(prefix="repo-", dir=TMP)
    subprocess.run(["git", "init", "-q", "-b", branch], cwd=folder, check=True)
    rows = (
        ("number", "gh pr ready 12", "repos/{owner}/{repo}/pulls/12"),
        ("url", "gh pr ready " + URL_APP, "repos/%s/pulls/214" % REPO_APP),
        ("branch", "gh pr ready " + branch, "-X GET repos/{owner}/{repo}/pulls -F head={owner}:%s -f state=open" % branch),
        ("branch with -R", "gh pr ready %s -R %s" % (branch, REPO_APP),
         "-X GET repos/%s/pulls -F head=%s:%s -f state=open" % (REPO_APP, REPO_APP.split("/")[0], branch)),
        ("empty selector", "gh pr ready", "-X GET repos/{owner}/{repo}/pulls -F head={owner}:%s -f state=open" % branch),
    )
    for name, command, path in rows:
        label = "REST read, %s selector" % name
        prs = [pr(214, repo=REPO_APP, branch=branch)] if "214" in path or "-R" in command else [pr(12, branch=branch)]
        fx = fixture(prs, [in_repo(GREEN, REPO_APP)] if "-R" in command or "214" in path else [GREEN],
                     cwd_repo=REPO_APP if "214" in path else "", workflows=[wf(repo=REPO_APP)] if "214" in path else None)
        if fx["workflows"] is None:
            del fx["workflows"]
        res = run_hook(dict(bash(command), cwd=folder), fx, extra={"CI_WAKE_DEADLINE": VERDICT_DEADLINE})
        expect_verdict(label, res, "green")
        check("%s: reads %s" % (label, path), api_reads(res)[:1] == [path], "%r; %s" % (api_reads(res), why(res)))
        check("%s: no gh pr call, no graphql" % label, graphql_calls(res) == [], why(res))
        expect_watch(label, res, ["901"])


def case_draft_and_missing_pr_start_no_watch_by_rest():
    """A draft PR (REST `draft` true) and a PR that does not exist (404, or an empty branch list) start no
    watch and print nothing, for each selector form."""
    branch = "hook-wave-2"
    folder = tempfile.mkdtemp(prefix="repo-", dir=TMP)
    subprocess.run(["git", "init", "-q", "-b", branch], cwd=folder, check=True)
    for selector in ("12", branch, ""):
        command = "gh pr ready" + (" " + selector if selector else "")
        label = "REST draft PR, selector %r" % selector
        res = run_hook(dict(bash(command), cwd=folder), fixture([pr(12, draft=True, branch=branch)], [GREEN]))
        expect_silent(label, res)
        expect_no_watch(label, res)
        check("%s: read by gh api, no run list" % label,
              len(api_reads(res)) == 1 and count(res, "run", "list") == 0 and graphql_calls(res) == [], why(res))
    for selector in ("99", "no-such-branch", ""):
        command = "gh pr ready" + (" " + selector if selector else "")
        label = "REST no PR, selector %r" % selector
        res = run_hook(dict(bash(command), cwd=folder), fixture([pr(12, branch="other-branch")], [GREEN]))
        expect_silent(label, res)
        expect_no_watch(label, res)
        check("%s: read by gh api, no run list" % label,
              len(api_reads(res)) == 1 and count(res, "run", "list") == 0 and graphql_calls(res) == [], why(res))


def case_empty_selector_without_a_branch_is_unknown():
    """`gh pr ready` on a detached HEAD names no branch: unknown, never a guessed PR."""
    folder = tempfile.mkdtemp(prefix="repo-", dir=TMP)
    subprocess.run(["git", "init", "-q"], cwd=folder, check=True)
    with open(os.path.join(folder, "f"), "w") as f:
        f.write("x")
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "add", "f"], cwd=folder, check=True)
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"], cwd=folder, check=True)
    subprocess.run(["git", "checkout", "-q", "--detach"], cwd=folder, check=True)
    res = run_hook(dict(bash("gh pr ready"), cwd=folder), fixture(READY, [GREEN]))
    expect_verdict("empty selector on a detached HEAD", res, "unknown")
    check("empty selector on a detached HEAD: no PR read", api_reads(res) == [], why(res))


def case_hash_number_selector_reads_the_number_route():
    """read_pr must strip a `#` before it tests the selector for digits. Without that, a quoted "#12" takes
    the branch route (head=owner:#12), finds no PR, and starts no watch. The selector is quoted on purpose:
    an unquoted `#` starts a shell comment, so neither the hook nor gh sees a selector there. Each row checks
    the route first, then the verdict. `gh pr ready 12` is the control."""
    rows = (
        ("gh pr ready 12 (control)", "gh pr ready 12", READY, [GREEN], "repos/{owner}/{repo}/pulls/12"),
        ('gh pr ready "#12"', 'gh pr ready "#12"', READY, [GREEN], "repos/{owner}/{repo}/pulls/12"),
        ('gh pr ready "#12" -R o/r', 'gh pr ready "#12" -R %s' % REPO_APP, [pr(12, repo=REPO_APP)],
         [in_repo(GREEN, REPO_APP)], "repos/%s/pulls/12" % REPO_APP),
    )
    for label, command, prs, runs, path in rows:
        res = run_hook(bash(command), fixture(prs, runs), extra={"CI_WAKE_DEADLINE": VERDICT_DEADLINE})
        check("%s: reads the PR by number, %s" % (label, path), api_reads(res)[:1] == [path],
              "%r; %s" % (api_reads(res), why(res)))
        expect_verdict(label, res, "green")
        expect_watch(label, res, ["901"])


def load_module():
    spec = importlib.util.spec_from_file_location("ci_wake_under_test", MODULE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def case_read_pr_maps_rest_fields():
    """read_pr gives the watch the names it reads (number, isDraft, headRefName, headRefOid, state, url)
    from the REST names (number, draft, head.ref, head.sha, state + merged, html_url), and baseRefName from base.ref,
    absent when the answer names no base. A host-qualified repo reads with --hostname. In process, on a fake gh."""
    mod = load_module()
    rest_pr = {"number": 7, "draft": True, "state": "closed", "merged": True, "html_url": "https://github.com/o/r/pull/7",
               "head": {"ref": "topic", "sha": SHA}, "base": {"ref": "release"}}
    seen = []

    def fake_gh(args, cwd, timeout=None):
        seen.append(args)
        return 0, json.dumps(rest_pr), ""

    with mock.patch.object(mod, "gh", fake_gh):
        got = mod.read_pr("7", "ghe.example.com/o/r", None)
    check("read_pr maps the REST names",
          got == dict({"number": 7, "isDraft": True, "headRefName": "topic", "headRefOid": SHA, "state": "MERGED",
                       "url": "https://github.com/o/r/pull/7"}, baseRefName="release"), repr(got))
    check("read_pr: a host-qualified repo reads repos/o/r with --hostname",
          seen == [["api", "repos/o/r/pulls/7", "--hostname", "ghe.example.com"]], repr(seen))
    open_pr = dict(rest_pr, draft=False, state="open", merged=False)
    with mock.patch.object(mod, "gh", lambda a, c, timeout=None: (0, json.dumps([open_pr]), "")):
        got = mod.read_pr("topic", "o/r", None)
    check("read_pr: a branch list answers its first PR as OPEN, not a draft",
          got["state"] == "OPEN" and got["isDraft"] is False and got["headRefOid"] == SHA, repr(got))
    for name, base in (("no base key", {}), ("a null base", {"base": None}), ("a base with no ref", {"base": {}})):
        answer = dict({k: v for k, v in rest_pr.items() if k != "base"}, **base)
        with mock.patch.object(mod, "gh", lambda a, c, timeout=None: (0, json.dumps(answer), "")):
            got = mod.read_pr("7", "o/r", None)
        check("read_pr: an answer with %s names no baseRefName" % name, "baseRefName" not in got, repr(got))


def case_gh_json_passes_its_timeout_to_gh():
    """gh_json hands its one gh read the timeout it is given, and gh's own default (READ_TIMEOUT) when it is given
    none, so a caller with a bound of its own is not held to gh's.
    The errors it raises do not change with a timeout. In process, on a fake gh that keeps gh's own default."""
    mod = load_module()
    seen = []
    reply = [0, json.dumps({"ok": True}), ""]

    def fake_gh(args, cwd, timeout=mod.READ_TIMEOUT):
        seen.append(timeout)
        return tuple(reply)

    def call(*extra, **kw):
        del seen[:]
        try:
            with mock.patch.object(mod, "gh", fake_gh):
                return mod.gh_json(["api", "repos/o/r/pulls/7"], None, *extra, **kw), None
        except Exception as e:
            return None, e

    got, err = call()
    check("gh_json with no timeout reads with READ_TIMEOUT, as before",
          got == {"ok": True} and seen == [mod.READ_TIMEOUT], "got=%r seen=%r err=%r" % (got, seen, err))
    got, err = call(timeout=5)
    check("gh_json(timeout=5) reads with a 5 s timeout",
          got == {"ok": True} and seen == [5], "got=%r seen=%r err=%r" % (got, seen, err))
    reply[:] = [1, "", "gh: Not Found (HTTP 404)"]
    got, err = call(gone="http 404", timeout=5)
    check("gh_json(timeout=5): a 404 read still raises NoPR", isinstance(err, mod.NoPR), "err=%r" % (err,))
    got, err = call(timeout=5)
    check("gh_json(timeout=5): a failed read with no `gone` text still raises Unknown",
          isinstance(err, mod.Unknown), "err=%r" % (err,))


def write_gh_stub(path, who):
    """A POSIX sh gh stand-in at path. It prints which stub ran and the CLAUDECODE it was given."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write('#!/bin/sh\necho "%s CLAUDECODE=${CLAUDECODE-unset}"\n' % who)
    os.chmod(path, 0o755)


def case_gh_call_runs_the_app_shim_not_a_gh_on_path_with_claudecode_set():
    """The watch's gh call runs the App shim at HOME/.claude/bin/gh, not a gh earlier on PATH, and the child gets CLAUDECODE=1
    when the caller has none (the shim steps aside without it). hooks/test_nowindow.py pins resolve_program, which finds the
    shim; this pins the call that uses it. POSIX only: resolve_program skips the shim on Windows. In process, on two stub
    folders: HOME's shim, and a gh on PATH."""
    label = "gh call with HOME's shim and a gh on PATH"
    if os.name == "nt":
        SKIPPED.append(label)   # the shim is not looked up on Windows: named in the end-of-run summary, not counted as a pass
        print("SKIP  %s: not run on Windows, where the shim is not looked up" % label)
        return
    home, other = os.path.join(TMP, "shim-home"), os.path.join(TMP, "shim-path")
    write_gh_stub(os.path.join(home, ".claude", "bin", "gh"), "shim")
    write_gh_stub(os.path.join(other, "gh"), "path")
    mod = load_module()
    with mock.patch.dict(os.environ, {"HOME": home, "PATH": other + os.pathsep + os.environ.get("PATH", "")}):
        os.environ.pop("CLAUDECODE", None)
        rc, out, err = mod.gh(["api", "x"], None)
    got = out.strip()
    check("%s: the shim ran, not the gh on PATH" % label, got.startswith("shim "),
          "got=%r rc=%r err=%r" % (got, rc, err))
    check("%s: the child has CLAUDECODE=1 when the caller has none" % label, got.endswith("CLAUDECODE=1"),
          "got=%r" % got)


MCP_READY = "mcp__github__update_pull_request"   # the cloud's ready route: draft false marks a PR ready


def mcp_update(pull, owner, repo, draft=None):
    """The PostToolUse payload of the GitHub MCP update call. draft None: the call sets no draft field.
    tool_input keys as hooks/guard.py reads them for this tool: owner, repo, pullNumber, draft."""
    args = {"owner": owner, "repo": repo, "pullNumber": pull}
    if draft is not None:
        args["draft"] = draft
    return {"tool_name": MCP_READY, "tool_input": args}


def case_mcp_ready_call_starts_the_watch():
    """The MCP update with draft false marks its PR ready. Its watch reads the PR's own repo (owner and
    repo of tool_input), not the folder's (cwd_repo), and each gh call names that repo. The shell
    `gh pr ready` on the same fixture is the green control: only the payload differs."""
    owner, name = REPO_APP.split("/")
    fx = fixture([pr(214, repo=REPO_APP)], [in_repo(GREEN, REPO_APP)], cwd_repo=REPO_HOME,
                 workflows=[wf(repo=REPO_APP)])
    control = run_hook(bash("gh pr ready 214 --repo %s" % REPO_APP), fx,
                       extra={"CI_WAKE_DEADLINE": VERDICT_DEADLINE})
    expect_verdict("control: shell gh pr ready 214 --repo, green", control, "green")
    expect_watch("control: shell gh pr ready 214 --repo", control, ["901"])

    res = run_hook(mcp_update(214, owner, name, draft=False), fx,
                   extra={"CI_WAKE_DEADLINE": VERDICT_DEADLINE})
    expect_verdict("MCP update_pull_request, draft false, green", res, "green")
    expect_watch("MCP update_pull_request, draft false", res, ["901"])
    check("MCP update_pull_request, draft false: every gh call passes -R %s" % REPO_APP,
          bool(res.calls) and all(GH.repo_of(c) == REPO_APP for c in res.calls), why(res))


def case_mcp_update_that_does_not_mark_ready_starts_nothing():
    """An MCP update with no draft field, or with draft true, is no ready call: the hook exits 0 with no
    output and makes no gh call. The decision comes from tool_input alone."""
    for label, draft in (("no draft field", None), ("draft true", True)):
        res = run_hook(mcp_update(12, "shivinate7", "claude-settings", draft=draft), fixture(READY, [GREEN]))
        expect_silent("MCP update_pull_request, %s: starts nothing" % label, res)
        expect_no_gh("MCP update_pull_request, %s" % label, res)
# What one CI wake costs. main() runs in process with the watch stubbed, so cost_probe.children() counts each child it
# starts. The status reads run on the fake clock of watch_run_on_fakes. A watch writes one lock file per PR, and a
# second watch of that PR writes nothing. A never-completing run reads its status at each pause point to the budget,
# which ends before the settings.json row's timeout.

def case_push_to_an_open_draft_pr_watches_the_pushed_head():
    """A push that moves the head of an open draft PR's branch starts that PR's watch, on the head the push printed: the
    run of the new sha is the one read (GREEN, on SHA), and the line names its sha7. Each row is an explicit-branch form
    of the push. A bare `git push` is no row: a checkout with no .git does not say its branch, and the push line does.
    The red row: the same PR with a red run on the pushed head wakes red."""
    fx = fixture([pr(12, draft=True)], [GREEN])
    for command in PUSH_BRANCH_FORMS:
        res = run_hook(push_payload(command, push_line(OLD_PUSH_SHA, SHA)), fx, extra={"CI_WAKE_DEADLINE": VERDICT_DEADLINE})
        expect_verdict("push to a draft PR, %s: green" % command, res, "green")
        check("push to a draft PR, %s: a draft's green line names no merge step" % command,
              "run merge" not in first_line(res), why(res))
        expect_watch("push to a draft PR, %s" % command, res, ["901"])
    res = run_hook(push_payload("git push origin hook-wave-2", push_line(OLD_PUSH_SHA, SHA)),
                   fixture([pr(12, draft=True)], [RED]), extra={"CI_WAKE_DEADLINE": VERDICT_DEADLINE})
    expect_verdict("push to a draft PR, red run on the pushed head", res, "red", names_in=("unit",))
    expect_watch("push to a draft PR, red run", res, ["902"])


def case_push_to_a_draft_pr_watches_the_pushed_head_not_the_prs_old_one():
    """The PR's read still shows its old head, where a red run sits (OLD_RED). The push line says the branch moved to SHA,
    so the watch reads the run of SHA: green, named sha7. A watch of the old head would read OLD_RED and wake red on the
    old sha7, so the verdict and its sha tell the two apart."""
    res = run_hook(push_payload("git push origin hook-wave-2", push_line(OLD_PUSH_SHA, SHA)),
                   fixture([pr(12, draft=True, sha=OLD_PUSH_SHA)], [GREEN, OLD_RED]),
                   extra={"CI_WAKE_DEADLINE": VERDICT_DEADLINE})
    expect_verdict("push, PR read on the old head: green on the pushed head", res, "green")
    expect_watch("push, PR read on the old head", res, ["901"])
    # A git read of the push that goes silent is stopped on a hang, so it ends as Unknown. It still starts the git that
    # shutil.which finds, which is how a Windows git.cmd launcher is reached.
    mod = ci_wake_module()
    sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "testing"))
    sys.path.append(os.path.dirname(os.path.abspath(__file__)))
    import _nowindow
    import silent_child as stand_in  # a silent, idle child that a hang stop must end (testing/silent_child.py)
    programs = []

    def picks(argv):
        if "rev-list" not in argv:
            return False
        programs.append(argv[0])
        return True

    import limits
    real, windows = _nowindow.run, []

    def run(argv, *args, **kwargs):
        windows.append((kwargs.get("hang"), kwargs.get("timeout")))
        return real(argv, *args, **kwargs)

    with mock.patch.object(_nowindow, "run", run):
        mod.git_read(["rev-parse", "--git-dir"], os.path.dirname(os.path.abspath(__file__)), "git dir read")
    check("git read in the hook: the hook's silence window and no total limit",
          windows == [(limits.limit("hook-read-silence-seconds"), None)], windows)
    with stand_in.silent_child(_nowindow, picks, SHA + "\n") as reached:
        try:
            read = mod.local_commit("HEAD", os.getcwd(), "git tip read")
        except mod.Unknown as e:
            read = e
    check("silent git read: scope, the rev-list start was picked", bool(reached), "no start was picked")
    check("silent git read: stopped on a hang and raised Unknown", isinstance(read, mod.Unknown), read)
    check("silent git read: it starts the git that shutil.which finds", programs == [shutil.which("git")], programs)


def case_rejected_push_of_a_draft_pr_branch_starts_no_watch():
    """git refuses a push that is not a fast-forward: its line is `! [rejected]`, with no range, and no commit reaches the
    branch. The hook starts no watch and reads no run. Control: the same draft PR with a push that lands watches."""
    fx = fixture([pr(12, draft=True)], [GREEN])
    res = run_hook(push_payload("git push origin hook-wave-2", rejected_line()), fx)
    expect_silent("rejected push of a draft PR's branch", res)
    expect_no_watch("rejected push of a draft PR's branch", res)
    control = run_hook(push_payload("git push origin hook-wave-2", push_line(OLD_PUSH_SHA, SHA)), fx,
                       extra={"CI_WAKE_DEADLINE": VERDICT_DEADLINE})
    expect_verdict("control: the same draft PR, a push that lands", control, "green")


def case_gh_pr_create_draft_watches_the_pr_its_output_names():
    """A `gh pr create --draft` whose stdout names the new PR's URL starts that PR's watch: green on its head. Control: the
    same command with no URL in its output (gh stopped before it made the PR) starts no watch and makes no gh call."""
    fx = fixture([pr(12, draft=True)], [GREEN])
    res = run_hook(push_payload(CREATE_DRAFT_CMD, stdout=PR_URL_LINE), fx, extra={"CI_WAKE_DEADLINE": VERDICT_DEADLINE})
    expect_verdict("gh pr create --draft, output names PR 12", res, "green")
    expect_watch("gh pr create --draft, output names PR 12", res, ["901"])
    control = run_hook(push_payload(CREATE_DRAFT_CMD, stderr="error: could not create the pull request\n"), fx)
    expect_silent("control: gh pr create --draft, no URL in its output", control)
    expect_no_gh("control: gh pr create --draft, no URL in its output", control)


def case_push_then_create_draft_in_one_command_watches_the_pr_once():
    """`git push -u origin hook-wave-2 && gh pr create --draft`: the push line and the create's URL both name PR 12. One
    watcher for the PR, one CI line, one status read of the run. The lock keeps a second watch of the PR silent."""
    command = "git push -u origin hook-wave-2 && " + CREATE_DRAFT_CMD
    res = run_hook(push_payload(command, stderr=push_line(OLD_PUSH_SHA, SHA), stdout=PR_URL_LINE),
                   fixture([pr(12, draft=True)], [GREEN]), extra={"CI_WAKE_DEADLINE": VERDICT_DEADLINE})
    expect_verdict("push then create --draft, one command", res, "green")
    check("push then create --draft, one command: exactly one CI line",
          len(verdicts_of(res) or []) == 1, why(res))
    expect_watch("push then create --draft, one command", res, ["901"])


def case_mcp_create_draft_true_watches_the_pr_and_names_its_repo():
    """The GitHub MCP create_pull_request with draft true makes a draft PR, and its watch reads the PR's own repo (the owner
    and repo of tool_input), with each gh call naming it. The shell `gh pr create --draft --repo` on the same fixture is the
    green control: only the payload differs."""
    owner, name = REPO_APP.split("/")
    fx = fixture([pr(214, draft=True, repo=REPO_APP)], [in_repo(GREEN, REPO_APP)], cwd_repo=REPO_HOME,
                 workflows=[wf(repo=REPO_APP)])
    control = run_hook(push_payload("gh pr create --draft --repo %s" % REPO_APP, stdout=URL_APP + "\n"), fx,
                       extra={"CI_WAKE_DEADLINE": VERDICT_DEADLINE})
    expect_verdict("control: shell gh pr create --draft --repo", control, "green")
    expect_watch("control: shell gh pr create --draft --repo", control, ["901"])

    res = run_hook(mcp_create(owner, name, draft=True), fx, extra={"CI_WAKE_DEADLINE": VERDICT_DEADLINE})
    expect_verdict("MCP create_pull_request, draft true, green", res, "green")
    expect_watch("MCP create_pull_request, draft true", res, ["901"])
    check("MCP create_pull_request, draft true: every gh call passes -R %s" % REPO_APP,
          bool(res.calls) and all(GH.repo_of(c) == REPO_APP for c in res.calls), why(res))


def case_push_with_no_open_pr_costs_one_gh_read_and_writes_no_lock():
    """Cost of a push that starts no watch: one gh call (the PR read by branch), no run read, and no file in the lock folder,
    so no watcher ever held the PR. The fixture has no open PR on hook-wave-2, so the one read finds none."""
    lock = tempfile.mkdtemp(prefix="push-lock-", dir=TMP)
    res = run_hook(push_payload("git push origin hook-wave-2", push_line(OLD_PUSH_SHA, SHA)),
                   fixture([MERGED_PR], [GREEN]), lock=lock)
    expect_silent("push with no open PR: cost case", res)
    check("push with no open PR: one gh call, the PR read by branch", branch_read_only(res) and len(res.calls) == 1,
          why(res))
    expect_no_watch("push with no open PR: cost case", res)
    check("push with no open PR: no file written in the lock folder", os.listdir(lock) == [],
          "lock folder holds %r" % os.listdir(lock))


# A head whose workflows cannot start a run for it. The workflow shapes are those of the owner's child repos: a
# dispatch-only checks workflow beside a pages workflow that runs on a push to main (home, ios-adblock, degen), a
# dispatch-only checks workflow alone (q_max), and a checks workflow on pull_request (banchi, mailaudit). The checkout
# is a git repo whose HEAD is the PR's head (or the merge commit), so the workflows are tracked at that sha.
PAGES_FLOW = "name: pages\non:\n  push:\n    branches: [main]\njobs: {}\n"
DISPATCH_FLOW = "name: checks\n# pull_request: and push: are off\non:\n  workflow_dispatch:\njobs: {}\n"
HOME_FLOWS = {"checks.yml": DISPATCH_FLOW, "pages.yml": PAGES_FLOW}
DISPATCH_ONLY = {"checks.yml": 'name: checks\n"on": [workflow_dispatch]\njobs: {}\n'}
NO_IGNORE_CONFIG = json.dumps({"defaultBranch": "main", "merge": {"ignoreChecks": []}})


def flow(on):
    """A workflow file whose `on:` block is `on`."""
    return "name: checks\n%s\njobs: {}\n" % on


def commit_on(folder, flows):
    """A commit on HEAD of the fixture checkout `folder` whose workflow files are `flows`. -> its sha. HEAD stays."""
    was = git_run(folder, "rev-parse", "HEAD")
    shutil.rmtree(os.path.join(folder, ".github", "workflows"))
    write_checkout(folder, flows)
    git_run(folder, "add", "-A", ".github")
    git_run(folder, "-c", "user.name=ci-wake-test", "-c", "user.email=ci-wake-test@example.invalid",
            "-c", "commit.gpgsign=false", "commit", "--allow-empty", "-q", "-m", "flows")
    sha = git_run(folder, "rev-parse", "HEAD")
    git_run(folder, "reset", "-q", "--soft", was)
    return sha


def head_checkout(flows, stamp=PAGES_MERGE_CONFIG, base_flows=None, base="main"):
    """-> (folder, sha): a checkout whose HEAD commit tracks `flows` and `stamp`, and that commit's sha. Its origin/main
    is HEAD, or with `base_flows` an earlier commit that tracks those: origin/<base> then holds `base_flows`, and a
    `base` other than main leaves origin/main at HEAD. base=None, a PR answer that names no base: `base_flows` go to
    origin/release and origin/main stays at HEAD."""
    folder = checkout_folder(flows if base_flows is None else base_flows, stamp=stamp)
    if base_flows is not None:
        before = git_run(folder, "rev-parse", "HEAD")
        git_run(folder, "reset", "-q", "--soft", commit_on(folder, flows))
        if base != "main":
            git_run(folder, "update-ref", "refs/remotes/origin/" + (base or "release"), before)
            git_run(folder, "update-ref", "refs/remotes/origin/main", "HEAD")
    return folder, git_run(folder, "rev-parse", "HEAD")


def ready_at_head(flows, runs_green=True, files=(), base_flows=None, base="main"):
    """`gh pr ready 12` in a checkout at the PR's head. -> (the result, the head's sha7). runs_green: the head has a
    green run; else it has none, as a head no workflow starts for."""
    folder, sha = head_checkout(flows, base_flows=base_flows, base=base)
    p = dict(pr(12, sha=sha), files=list(files), base=base)
    runs = [dict(GREEN, headSha=sha)] if runs_green else []
    res = run_hook(dict(bash("gh pr ready 12"), cwd=folder), fixture([p], runs),
                   extra={"CI_WAKE_DEADLINE": VERDICT_DEADLINE if runs_green else "4"})
    return res, sha[:7]


def case_head_that_no_workflow_starts_for_closes_the_wait():
    """No tracked workflow at the head has a pull_request or pull_request_target trigger, or a push trigger that
    matches the PR's branch (hook-wave-2), and no workflow at origin/<base> has a pull_request or pull_request_target
    trigger: no run can start, so the ready and draft watches close with the no-CI line. The workflow list still shows
    an active workflow."""
    rows = (
        ("dispatch checks and a pages push to main", HOME_FLOWS),
        ("a quoted key and a flow list, dispatch only", DISPATCH_ONLY),
        ("push to another branch only", {"checks.yml": flow("on:\n  push:\n    branches:\n      - 'release/**'")}),
    )
    for name, flows in rows:
        label = "no run can start, %s" % name
        res, sha7 = ready_at_head(flows, runs_green=False)
        expect_closing_line(label, res, sha7)
        expect_no_watch(label, res)
    # The base differs from the head and still starts nothing for it: a push trigger of the base does not count, and
    # the base read is the PR's own base, not main.
    rows = (
        ("the base runs pages on a push", DISPATCH_ONLY, HOME_FLOWS, "main"),
        ("base release is dispatch only, main has pull_request", DISPATCH_ONLY, DISPATCH_ONLY, "release"),
    )
    for name, flows, base_flows, base in rows:
        label = "no run can start, %s" % name
        folder, sha = head_checkout(flows, base_flows=base_flows, base=base)
        if base != "main":   # origin/main gets a pull_request file: a read of main in place of the base keeps watching
            git_run(folder, "update-ref", "refs/remotes/origin/main",
                    commit_on(folder, {"checks.yml": flow("on:\n  pull_request:")}))
        res = run_hook(dict(bash("gh pr ready 12"), cwd=folder), fixture([dict(pr(12, sha=sha), base=base)], []),
                       extra={"CI_WAKE_DEADLINE": "4"})
        sha7 = sha[:7]
        expect_closing_line(label, res, sha7)
        expect_no_watch(label, res)
    folder, sha = head_checkout(HOME_FLOWS)
    res = run_hook(dict(push_payload("git push origin hook-wave-2", push_line(OLD_PUSH_SHA, sha)), cwd=folder),
                   fixture([pr(12, draft=True, sha=sha)], []), extra={"CI_WAKE_DEADLINE": "4"})
    label = "no run can start, a push to a draft PR"
    expect_closing_line(label, res, sha[:7])
    expect_no_watch(label, res)


def case_head_that_a_workflow_may_start_for_is_still_watched():
    """The other side of the no-CI close: a trigger that covers the head, or an `on:` the reader cannot read, keeps the
    watch, and the head's green run wakes."""
    rows = (
        ("pull_request with types, and a push to main", {"checks.yml": flow(
            "on:\n  pull_request:\n    types: [opened, synchronize, reopened, ready_for_review]\n"
            "  push:\n    branches: [main]\n  workflow_dispatch:"), "pages.yml": PAGES_FLOW}),
        ("pull_request with a base filter and paths", {"checks.yml": flow(
            'on:\n  push:\n    branches: [main]\n    paths:\n      - "src/**"\n  pull_request:\n    branches: [main]'),
            "pages.yml": PAGES_FLOW}),
        ("pull_request_target", {"checks.yml": flow("on:\n  pull_request_target:")}),
        ("push with no branch filter", {"checks.yml": flow("on: [push, workflow_dispatch]")}),
        ("push whose pattern matches the branch", {"checks.yml": flow("on:\n  push:\n    branches: ['hook-*']")}),
        ("an on: map in braces", {"checks.yml": flow("on: {push: {}}"), "pages.yml": PAGES_FLOW}),
        ("a second file that is not UTF-8", {"checks.yml": DISPATCH_FLOW, "other.yml": b"on: \xff\xfe\n"}),
    )
    for name, flows in rows:
        label = "a run may start, %s" % name
        res, sha7 = ready_at_head(flows)
        expect_verdict(label, res, "green", sha7=sha7)
        expect_watch(label, res, ["901"])
    # The head is dispatch only, but GitHub reads the pull_request triggers from the merge ref and the base side: a
    # branch cut before the base gained them still gets a run.
    for name, base_on, base in (("pull_request", "on:\n  pull_request:", "main"),
                                ("pull_request_target", "on: [pull_request_target]", "main"),
                                ("pull_request, a base that is not main", "on:\n  pull_request:", "release")):
        label = "a run may start, origin/%s has %s" % (base, name)
        res, sha7 = ready_at_head(DISPATCH_ONLY, base_flows={"checks.yml": flow(base_on)}, base=base)
        expect_verdict(label, res, "green", sha7=sha7)
        expect_watch(label, res, ["901"])
    folder, sha = head_checkout(DISPATCH_ONLY, base_flows={"checks.yml": flow("on:\n  pull_request:")})
    res = run_hook(dict(push_payload("git push origin hook-wave-2", push_line(OLD_PUSH_SHA, sha)), cwd=folder),
                   fixture([pr(12, draft=True, sha=sha)], [dict(GREEN, headSha=sha)]),
                   extra={"CI_WAKE_DEADLINE": VERDICT_DEADLINE})
    label = "a run may start, a push to a draft PR, origin/main has pull_request"
    expect_verdict(label, res, "green", sha7=sha[:7])
    expect_watch(label, res, ["901"])
    # The answer names no base, so which base to read is unknown: origin/main is dispatch only and origin/release has
    # pull_request.
    label = "a run may start, the PR answer names no base"
    res, sha7 = ready_at_head(DISPATCH_ONLY, base_flows={"checks.yml": flow("on:\n  pull_request:")}, base=None)
    expect_verdict(label, res, "green", sha7=sha7)
    expect_watch(label, res, ["901"])
    # The head's own diff adds a workflow, which the checkout does not show yet.
    label = "dispatch only in the checkout, the PR adds a workflow file"
    res, sha7 = ready_at_head(HOME_FLOWS, files=[".github/workflows/ci.yml"])
    expect_verdict(label, res, "green", sha7=sha7)
    expect_watch(label, res, ["901"])


def merge_at_head(flows, stamp, run_name, deadline):
    """`merge 4399 --confirm` in a checkout at the merge commit, with one green push run of `run_name`, or none when
    run_name is None. -> (the result, the merge sha, the fake verdict's env)."""
    folder, sha = head_checkout(flows, stamp)
    outcome = merge_tool_outcome("RUN_GREEN")
    env = verdict_env(outcome, merge_line(outcome, sha))
    runs = [run(940, run_name, "success", [job("lint", "success")], sha=sha, event="push")] if run_name else []
    res = run_hook(dict(bash(MERGE_CMD), cwd=folder), fixture([pr(4399, merge_commit=sha)], runs),
                   extra=dict(env, CI_WAKE_DEADLINE=deadline), launcher=VERDICT_LAUNCHER)
    return res, sha, env


def case_merge_with_no_push_run_to_wait_for_closes():
    """No workflow outside merge.ignoreChecks runs on a push to the base: the merge watch waits for no run and wakes
    with no unknown line. It ends silent, or with a CI none line."""
    rows = (
        ("only pages runs on main, and pages is ignored", HOME_FLOWS, PAGES_MERGE_CONFIG, "pages"),
        ("dispatch only, nothing ignored", DISPATCH_ONLY, NO_IGNORE_CONFIG, None),
        ("push to another branch only", {"checks.yml": flow("on:\n  push:\n    branches: [release]")},
         NO_IGNORE_CONFIG, None),
    )
    for name, flows, stamp, run_name in rows:
        label = "merge, %s" % name
        res, sha, env = merge_at_head(flows, stamp, run_name, "4")
        v = verdict_of(res)
        check("%s: silent, or one CI none line" % label,
              not res.hung and (res.rc == 0 and res.lines == [] or res.rc == 2 and v is not None and v[0] == "none"),
              why(res))
        check("%s: no run list or run view" % label, count(res, "run") == 0, why(res))
        check("%s: the merge tool is not asked" % label, verdict_calls(env) == [], why(res))


def case_merge_with_a_push_run_on_the_base_is_still_watched():
    """The other side: a push to the base starts a workflow that merge.ignoreChecks does not name."""
    checks = flow("on:\n  pull_request:\n  push:\n    branches: ['main']")
    rows = (
        ("checks and pages run on main", {"checks.yml": checks, "pages.yml": PAGES_FLOW}, PAGES_MERGE_CONFIG, "checks"),
        ("only pages runs on main, and pages is not ignored", HOME_FLOWS, NO_IGNORE_CONFIG, "pages"),
    )
    for name, flows, stamp, run_name in rows:
        label = "merge, %s" % name
        res, sha, env = merge_at_head(flows, stamp, run_name, VERDICT_DEADLINE)
        expect_main_run_wake(label, res, merge_tool_outcome("RUN_GREEN"), sha)
        merge_watch_footprint(label, res, ["940"], sha=sha)


class CostTests(unittest.TestCase):
    """What one CI wake costs (rule outcomes-mechanize-rules)."""

    @classmethod
    def setUpClass(cls):
        cls.folder = os.path.join(TMP, "cost")  # a subfolder of this run's TMP: the run removes TMP, not this
        os.makedirs(cls.folder, exist_ok=True)
        cls.mod = load_module()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.folder, ignore_errors=True)

    def test_each_gh_pr_ready_gets_one_watch_and_the_hook_starts_no_child(self):
        watched = []

        def fake_watch(selector, repo, cwd, deadline, lock_dir):
            watched.append(selector)
            return None

        payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": "gh pr ready 12 && gh pr ready 13"},
                              "cwd": self.folder})
        out = io.StringIO()
        with cost_probe.children() as log, mock.patch.object(sys, "stdin", io.StringIO(payload)), \
                mock.patch.object(self.mod, "watch_pr", fake_watch), contextlib.redirect_stdout(out):
            code = self.mod.main()
        self.assertEqual(code, 0)
        self.assertEqual(len(watched), 2, "one watch per gh pr ready in the command; got %r" % watched)
        self.assertEqual(log.argvs, [], "the watches run in this process and start no child; got %r" % log.argvs)

    def test_an_mcp_ready_call_gets_one_watch_and_a_call_without_draft_false_gets_none(self):
        watched = []

        def fake_watch(selector, repo, cwd, deadline, lock_dir):
            watched.append((selector, repo))
            return None

        def payload(draft):
            tool_input = {"owner": "o", "repo": "r", "pullNumber": 12}
            if draft is not None:
                tool_input["draft"] = draft
            return json.dumps({"tool_name": "mcp__github__update_pull_request", "tool_input": tool_input,
                               "cwd": self.folder})

        out = io.StringIO()
        with cost_probe.children() as log, mock.patch.object(self.mod, "watch_pr", fake_watch), \
                contextlib.redirect_stdout(out):
            for draft in (False, None, True):
                with mock.patch.object(sys, "stdin", io.StringIO(payload(draft))):
                    self.mod.main()
                    if draft is False:
                        ready = list(watched)
        self.assertEqual(ready, [("12", "o/r")], "one MCP ready call, one watch on its own PR; got %r" % ready)
        self.assertEqual(watched, ready, "a call with draft absent or true starts no watch; got %r" % watched)
        self.assertEqual(log.argvs, [], "the MCP watch runs in this process and starts no child; got %r" % log.argvs)

    def test_one_watch_writes_one_lock_file_and_leaves_it_and_a_second_watch_of_the_pr_writes_none(self):
        # The one lock of a PR is a file named by its url. The watch leaves the file in place: the lock is the open
        # descriptor, and the file stays. A second watch of the same PR is refused by that lock and writes nothing.
        mod = load_module()
        pr = {"number": 12, "url": "https://github.com/o/r/pull/12", "headRefOid": "a" * 40, "isDraft": False}
        lock_name = "https_github.com_o_r_pull_12.lock"
        lock_dir = os.path.join(self.folder, "lock-one-watch")
        waits = []

        def fake_wait(sha, cwd, deadline, repo="", any_run=False):
            waits.append(sha)
            return []

        with mock.patch.object(mod, "read_pr", lambda selector, repo, cwd: dict(pr)), \
                mock.patch.object(mod, "no_workflows", lambda cwd, repo: False), \
                mock.patch.object(mod, "wait_for", fake_wait), \
                mock.patch.object(mod, "verdict", lambda sha, runs: "green"):
            try:
                first = mod.watch_pr("12", "o/r", None, 1000.0, lock_dir)
                after_first = cost_probe.snapshot(lock_dir)
                left_first = cost_probe.leftovers(lock_dir)
                second = mod.watch_pr("12", "o/r", None, 1000.0, lock_dir)
                after_second = cost_probe.snapshot(lock_dir)
                left_second = cost_probe.leftovers(lock_dir)
            finally:
                for fd in mod.HELD:
                    os.close(fd)
        self.assertEqual(first, "green", "the first watch runs and returns its verdict; got %r" % first)
        self.assertEqual(cost_probe.written({}, after_first), [lock_name],
                         "one watch writes one lock file; got %r" % cost_probe.written({}, after_first))
        self.assertEqual(left_first, [lock_name], "the watch leaves its lock file in place; got %r" % left_first)
        self.assertEqual(len(waits), 1, "only the first watch reads the runs; got %d reads" % len(waits))
        self.assertIsNone(second, "a second watch of the same PR starts no watch; got %r" % second)
        self.assertEqual(cost_probe.written(after_first, after_second), [],
                         "the second watch of the same PR writes no file; got %r"
                         % cost_probe.written(after_first, after_second))
        self.assertEqual(left_second, [lock_name], "still one lock file after the second watch; got %r" % left_second)

    def test_a_never_completing_run_reads_its_status_35_times_to_the_default_budget(self):
        budget = self.mod.DEFAULT_DEADLINE
        mod, raised, clock, calls, direct = watch_run_on_fakes([status_reply("in_progress")], budget)
        reads = read_times(calls)
        walk, t, gaps = 0, 0.0, mod.pauses()
        while t < budget:  # the schedule: a read at each pause point before the deadline
            walk += 1
            t += next(gaps)
        self.assertEqual(len(reads), walk,
                         "one read at each pause point before the deadline: %d reads, schedule says %d"
                         % (len(reads), walk))
        self.assertEqual(len(reads), 35, "a %d s watch that never completes reads 35 times; got %d"
                         % (budget, len(reads)))
        self.assertAlmostEqual(clock.now - T0, budget, places=6, msg="the watch ends at its deadline")

    def test_a_failed_job_ends_the_status_reads_at_the_poll_that_shows_it(self):
        # Case 1, cost: the poll that shows the failed job is the last read. A run that never completes, with a unit job
        # that fails at 90 s, makes 4 reads (0, 30, 60, 90 s), not the reads of a watch that runs to its deadline.
        def replies(now):
            failed = now - T0 >= 90
            return jobs_reply("in_progress", [job_row("unit", "failure" if failed else None, 1002)])

        mod, raised, clock, calls, direct = watch_run_on_fakes(replies, self.mod.DEFAULT_DEADLINE)
        reads = read_times(calls)
        self.assertIsNone(raised, "watch_run returns with no exception; got %r" % raised)
        self.assertEqual(len(reads), 4, "the failed job's poll is the last read, at 90 s: 4 reads; got %d" % len(reads))
        self.assertAlmostEqual(clock.now - T0, 90, places=6, msg="the watch ends at the poll that shows the failure")

    def test_a_head_with_only_draft_era_runs_lists_no_more_than_the_status_schedule(self):
        # Decision ci-wait-reads-run-status, Cost: a head whose runs are all draft-era is listed on the status schedule,
        # and once at the deadline, never more: the 35 reads of a never-completing run, plus that one list. Each run is
        # read for its jobs once, not once per list, so the new wait adds no read past the cap.
        budget = self.mod.DEFAULT_DEADLINE
        runs = [DRAFT_RAN, LANE_GREEN]
        raised, clock, calls, deadline = wait_for_on_fakes(runs, budget)
        lists, gaps, walk, t = list_times(calls), self.mod.pauses(), 0, 0.0
        while t < budget:
            walk += 1
            t += next(gaps)
        self.assertIsNotNone(raised, "a head with no passed checks run ends at its deadline; wait_for returned a verdict")
        self.assertLessEqual(len(lists), walk + 1, "%d lists in a %d s wait: the status schedule is %d, plus the "
                             "list at the deadline" % (len(lists), budget, walk))
        for r in runs:
            reads = sum(1 for _, a in calls if judged_read(a, runs) and a[2] == str(r["databaseId"]))
            self.assertLessEqual(reads, 1, "run %s is read for its jobs %d times; once is the cost" % (r["databaseId"], reads))

    def test_the_default_budget_ends_before_the_hook_is_killed(self):
        row = cost_probe.settings_timeout("ci_wake.py")
        self.assertIsNotNone(row, "settings.json has a hook row for ci_wake.py")
        self.assertLess(self.mod.DEFAULT_DEADLINE, row,
                        "the watch budget %s s ends before the row timeout %s s" % (self.mod.DEFAULT_DEADLINE, row))

    def test_a_background_ready_call_on_a_draft_reads_its_pr_no_more_than_the_schedule_allows(self):
        """The cost of the background ready wait (rule outcomes-mechanize-rules): a backgrounded `gh pr ready 12` on a PR
        that stays draft reads the PR on the pauses schedule until the watch's own deadline. The most reads that allows is
        the schedule's count, pr_read_schedule: one at launch, one after each gap, and one at the deadline. The reads never
        exceed that, the last one is at the deadline, and no run is read."""
        code, emitted, clock, calls = main_on_fakes(bash("gh pr ready 12", background=True), lambda n: pr(12, draft=True))
        reads = pr_read_times(calls)
        schedule = pr_read_schedule(self.mod)
        self.assertEqual((code, emitted), (0, []))
        self.assertGreater(len(reads), 1, "reads=%r" % reads)
        self.assertLessEqual(len(reads), len(schedule), "reads=%r schedule=%r" % (reads, schedule))
        self.assertEqual(reads[-1:], [WATCH_BUDGET], "the last read is at the deadline, reads=%r" % reads)
        self.assertEqual([a for _, a in calls if a[:1] == ["run"]], [], "no run is read")


def post_read_faults(calls, opt_in):
    """The gh api calls in calls that send a non-GET method, unless the case set api_writes_ok. A read that gh sends
    as a POST (a field flag with no --method GET) is one of them. No calls, or an opted-in case, give none."""
    if opt_in:
        return []
    return [c for c in calls if GH.strip_repo(c)[:1] == ["api"] and GH.method_of(c) != "GET"]


def check_api_reads():
    """Sweep every case's call log once, at the end of the run. A gh api call that sends a non-GET method, in a case
    without api_writes_ok, fails one check per distinct call, with its count across the run. The run is red for it,
    even where the hook's own verdict does not change with the stub's refusal."""
    total, faults = 0, {}
    for opt_in, log in CALL_LOGS:
        calls = read_calls(log)
        total += sum(1 for c in calls if GH.strip_repo(c)[:1] == ["api"])
        for c in post_read_faults(calls, opt_in):
            argv = "gh " + " ".join(c)
            faults[argv] = faults.get(argv, 0) + 1
    if not faults:
        check("gh api calls: %d in the run, none sent a non-GET method without api_writes_ok" % total, True)
    for argv, n in faults.items():
        check("gh api call sent a non-GET method with no api_writes_ok (%d in the run): %s" % (n, argv), False)


def stub_once(args, fixture_obj):
    """One run of the stub on a folder that no case registers, so its call is never swept. -> (exit code, stdout, calls)."""
    folder = tempfile.mkdtemp(prefix="stub-", dir=TMP)
    fixture_path, log = os.path.join(folder, "fixture.json"), os.path.join(folder, "gh.log")
    with open(fixture_path, "w", encoding="utf-8") as f:
        json.dump(fixture_obj, f)
    env = base_env(BIN, fixture_path, log, folder, None)
    p = subprocess.run([PY, os.path.join(TMP, "gh_stub.py")] + args, env=env, capture_output=True,
                       encoding="utf-8", timeout=TIMEOUT)
    return p.returncode, p.stdout, read_calls(log)


def case_api_reads_are_gets_unless_the_case_opts_in():
    """A gh api call that sends a non-GET method is a fault unless its case sets api_writes_ok. The stub refuses it, and
    post_read_faults judges the same argv list that check_api_reads sweeps. Rows: a POST in each spelling gh takes, and
    an explicit non-GET method. The GET spellings pass. An empty call list is no fault."""
    path = "repos/%s/pulls/7/files" % REPO_HOME
    posts = (
        ("a field flag -F", ["api", path, "-F", "per_page=100"]),
        ("an attached -Ffield", ["api", path, "-Fper_page=100"]),
        ("--field=", ["api", path, "--field=per_page=100"]),
        ("--input", ["api", path, "--input", "body.json"]),
        ("an explicit -X POST", ["api", "-X", "POST", path]),
    )
    gets = (
        ("--method GET with a field", ["api", "--method", "GET", path, "-F", "per_page=100"]),
        ("-XGET with a field", ["api", "-XGET", path, "-F", "per_page=100"]),
        ("--method=GET with -f", ["api", "--method=GET", path, "-f", "per_page=100"]),
        ("no field", ["api", path]),
    )
    check("an empty call list is no fault", post_read_faults([], False) == [], repr(post_read_faults([], False)))
    for name, args in posts:
        label = "%s is a fault without api_writes_ok" % name
        rc, out, calls = stub_once(args, fixture([]))
        check("%s: the stub logs the call" % label, calls == [args], repr(calls))
        check("%s: the stub refuses it, exit 1 and no output" % label, rc == 1 and out == "", "rc=%s out=%r" % (rc, out))
        check("%s: the sweep judges it a fault" % label, post_read_faults([args], False) == [args])
        check("%s: with api_writes_ok the sweep passes it" % label, post_read_faults([args], True) == [])
        rc_ok, _, _ = stub_once(args, fixture([], api_writes_ok=True))
        check("%s: with api_writes_ok the stub answers it, exit 0" % label, rc_ok == 0, "rc=%s" % rc_ok)
    for name, args in gets:
        label = "%s is a GET" % name
        rc, _, _ = stub_once(args, fixture([]))
        check("%s: the stub answers it, exit 0" % label, rc == 0, "rc=%s" % rc)
        check("%s: the sweep passes it" % label, post_read_faults([args], False) == [])


def case_failed_job_wakes_a_run_still_going():
    """case 1: a run that never completes, with its unit job failed, wakes the watch at once. The red line names the
    failed job and not the job still running. Old code waits to the deadline and says CI unknown, still running. The
    4 s deadline is a hang guard only: no verdict here depends on elapsed time."""
    res = run_hook(bash("gh pr ready 12"), fixture(READY, [LIVE_RED], job_logs={"1002": LOG_UNIT}),
                   extra={"CI_WAKE_DEADLINE": "4"})
    check("case 1: the watch polled the run (scope)", len(watched(res)) >= 1, why(res))
    expect_verdict("case 1: run still going, unit job failed: CI red at the poll", res, "red",
                   names_in=["unit"], names_out=["e2e", "lint"])


def case_failed_job_wake_carries_the_first_red_jobs_failing_lines():
    """case 2: two failed jobs in a run that has ended. The red line names both. Its detail lines are the failing lines of
    the first red job's log: at most 12, each at most 200 characters, with no escape code and no timestamp, and no line
    of the second job's log. Noise lines are not kept. Every detail check needs a detail line, so none passes vacuously."""
    res = run_hook(bash("gh pr ready 12"), fixture(READY, [LOGGED_RED], job_logs={"1002": LOG_UNIT, "1003": LOG_E2E}))
    label = "case 2: red run, two failed jobs, the first job's log has failing lines"
    expect_verdict(label, res, "red", names_in=["unit", "e2e"], names_out=["lint"])
    check("%s: the first red job's log was read (scope)" % label, len(log_reads(res)) >= 1, why(res))
    d = details_of(res) or []
    check("%s: 1 to 12 detail lines (the log has 25 matches)" % label, 1 <= len(d) <= 12, "details=%r" % d[:3])
    check("%s: each detail line is at most 200 characters (the log has a 400-character match)" % label,
          bool(d) and all(len(x) <= 200 for x in d), "lengths=%r" % [len(x) for x in d])
    check("%s: no escape code is left in a detail line" % label,
          bool(d) and not any("\x1b" in x or "[31m" in x for x in d), "details=%r" % d[:3])
    check("%s: no timestamp is left in a detail line" % label,
          bool(d) and not any(TIMESTAMP.match(x) for x in d), "details=%r" % d[:3])
    check("%s: the coloured FAIL line is kept, stripped" % label,
          any("FAIL test_unit.py::test_one" in x for x in d), "details=%r" % d[:3])
    check("%s: an AssertionError line and a ##[error] line are kept" % label,
          any("AssertionError: expected 3" in x for x in d) and any("##[error]Process completed" in x for x in d),
          "details=%r" % d[:3])
    check("%s: group and noise lines are not kept" % label,
          bool(d) and not any("Running unit tests" in x or "##[group]" in x for x in d), "details=%r" % d[:3])
    check("%s: no line of the second red job's log" % label,
          bool(d) and not any("e2e-only-marker" in x for x in d), "details=%r" % d[:3])


def case_failed_job_log_unread_still_wakes_with_one_line():
    """case 3: the first red job's log is refused, empty, or has no failing line. The wake still fires: the red line, then
    exactly one `log unread: <reason>` line, and no line of the second red job's log. Each row reads one log. The rule
    pinned: a red wake always has at least one detail line, failing lines or this one."""
    rows = (
        ("the log read is refused", dict(log_error=True)),
        ("the first red job's log is empty, the second's has lines", dict(job_logs={"1003": LOG_E2E})),
        ("the first red job's log has no failing line", dict(job_logs={"1002": LOG_NOISE, "1003": LOG_E2E})),
    )
    for name, extra in rows:
        label = "case 3: %s" % name
        res = run_hook(bash("gh pr ready 12"), fixture(READY, [LOGGED_RED], **extra))
        expect_verdict(label, res, "red", names_in=["unit"])
        check("%s: one log read (scope)" % label, len(log_reads(res)) == 1, why(res))
        d = details_of(res) or []
        check("%s: exactly one detail line, `log unread: <reason>`, with a reason" % label,
              len(d) == 1 and d[0].startswith("log unread: ") and d[0][len("log unread: "):].strip() != "",
              "details=%r" % d)
        check("%s: no line of the second red job's log" % label,
              bool(d) and not any("e2e-only-marker" in x for x in d), "details=%r" % d)


def case_refused_job_log_naming_the_escape_flag_is_read_once_more_with_it():
    """A job-log read that gh refuses for terminal escape sequences, the refusal naming --allow-escape-sequences, is read once
    more with that flag, and the failing lines of the retried read show. The first read never sends the flag, since an older
    gh rejects it as unknown. In process, on a fake gh that refuses until the flag is given. The other refusals are read once:
    case 3's refused row."""
    label = "job log refused for escape sequences"
    refusal = "gh: the response contains terminal escape sequences; pass --allow-escape-sequences to output it anyway"
    mod = load_module()
    calls = []

    def fake_gh(args, cwd, timeout=None):
        calls.append(list(args))
        if "--allow-escape-sequences" in args:
            return 0, LOG_UNIT, ""
        return 1, "", refusal

    runs = [{"name": "checks", "status": "completed", "conclusion": "failure", "jobs": [job_row("unit", "failure", 1002)]}]
    with mock.patch.object(mod, "gh", fake_gh):
        lines = mod.detail_lines(runs, None, "o/r")
    check("%s: the first read sends no flag" % label,
          len(calls) >= 1 and "--allow-escape-sequences" not in calls[0], "calls=%r" % calls)
    check("%s: read once more with the flag" % label,
          len(calls) == 2 and "--allow-escape-sequences" in calls[1], "calls=%r" % calls)
    check("%s: the failing lines of the retried read show" % label,
          any("test_unit.py::test_one" in x for x in lines), "lines=%r" % lines[:2])


def case_green_and_cancelled_wakes_read_no_job_log():
    """case 4, controls: a green run and a cancelled run wake as today, with one line and no job-log read. Only a failed
    job is a trigger for the log read."""
    res = run_hook(bash("gh pr ready 12"), fixture(READY, [GREEN]))
    expect_verdict("case 4: green run (control)", res, "green")
    check("case 4: green run: no job-log read", log_reads(res) == [], why(res))
    res = run_hook(bash("gh pr ready 12"), fixture(READY, [CANCELLED_LOGGED], job_logs={"1005": LOG_UNIT}))
    expect_verdict("case 4: cancelled run, its job cancelled (control)", res, "cancelled")
    check("case 4: cancelled run: no job-log read", log_reads(res) == [], why(res))
    check("case 4: cancelled run: the wake is one line, no detail", len(res.lines) == 1, why(res))


def case_one_job_log_read_per_watch_with_two_red_jobs():
    """case 5, cost: two red jobs in one watch make one job-log read, the first red job's (at most one log read per
    watch)."""
    res = run_hook(bash("gh pr ready 12"), fixture(READY, [LOGGED_RED], job_logs={"1002": LOG_UNIT, "1003": LOG_E2E}))
    reads = log_reads(res)
    check("case 5: one job-log read for two red jobs", len(reads) == 1,
          "log reads=%r" % [" ".join(c) for c in reads])
    check("case 5: the read is the first red job's log (job 1002)",
          any(any("/actions/jobs/1002/logs" in a for a in c) for c in reads), why(res))


def case_failed_job_wakes_once_and_exits():
    """case 6, controls: a red run wakes once, with one CI line and exit 2. A run still going with a failed job stops its
    watch at that job's poll: one poll, then the wake, no second poll (the poll is one read, not a loop)."""
    res = run_hook(bash("gh pr ready 12"), fixture(READY, [LOGGED_RED], job_logs={"1002": LOG_UNIT}))
    check("case 6: a red run: exit 2, one CI line (control)", res.rc == 2 and len(wake_groups(res) or []) == 1, why(res))
    res = run_hook(bash("gh pr ready 12"), fixture(READY, [LIVE_RED], job_logs={"1002": LOG_UNIT}),
                   extra={"CI_WAKE_DEADLINE": "4"})
    check("case 6: a run still going with a failed job: one poll (control)", len(watched(res)) == 1, why(res))


def case_failed_job_then_newer_run_listed_is_never_green():
    """A run has a failed job while it is in progress. At the re-list a newer run of its name is in progress, and the
    failed run is listed beside it, in either order. The wake is never `CI green` and never says `no failing jobs`:
    it is the red line for the failed job (unit, not the newer run's e2e), or the watch keeps waiting (unknown). The
    4 s deadline is a hang guard only: no verdict here depends on elapsed time."""
    orders = (("listed newer run first", [NEWER_RUNNING, RUNNING_FAILED]),
              ("listed failed run first", [RUNNING_FAILED, NEWER_RUNNING]))
    for order, runs in orders:
        label = "failed run 971 beside newer run 972, %s" % order
        res = run_hook(bash("gh pr ready 12"), fixture(READY, runs, job_logs={"1012": LOG_UNIT}),
                       extra={"CI_WAKE_DEADLINE": "4"})
        check("%s: the watch polled run 971 (scope)" % label, "971" in watched(res), why(res))
        check("%s: two run lists, the re-list shows run 972 (scope)" % label, count(res, "run", "list") == 2, why(res))
        v = verdict_of(res)
        check("%s: one CI line, exit 2" % label, res.rc == 2 and not res.hung and v is not None, why(res))
        check("%s: the line is not CI green" % label, v is not None and v[0] != "green", why(res))
        check("%s: no line says no failing jobs" % label,
              not any("no failing jobs" in x for x in res.lines), why(res))
        if v is not None and v[0] == "red":
            check("%s: the red line names the failed job, unit" % label, "unit" in v[2], why(res))
            check("%s: the red line does not name run 972's job, e2e" % label, "e2e" not in v[2], why(res))


def case_rollup_job_listed_first_reads_the_real_failed_jobs_log():
    """The run's jobs list the merge tool's rollup job (ROLLUP_JOB) as failed, before a real failed job. The detail
    lines come from the real failed job's log, read once. The rollup's log is never read into the wake. The rollup name
    is read from the merge tool, not copied here."""
    from guard_merge import merge_module
    merge = merge_module()
    rollup = getattr(merge, "ROLLUP_JOB", None) if merge is not None else None
    check("rollup job name loads from the merge tool (scope)", isinstance(rollup, str) and rollup != "",
          "rollup=%r" % (rollup,))
    if not (isinstance(rollup, str) and rollup):
        return
    rollup_first = run(981, "checks", "failure",
                       [job_row(rollup, "failure", 1010), job_row("unit", "failure", 1002), job_row("lint", "success", 1001)])
    res = run_hook(bash("gh pr ready 12"), fixture(READY, [rollup_first], job_logs={"1010": ROLLUP_LOG, "1002": LOG_UNIT}))
    label = "rollup job failed and listed before the real failed job"
    expect_verdict(label, res, "red", names_in=["unit"])
    check("%s: one job-log read (scope)" % label, len(log_reads(res)) == 1, why(res))
    check("%s: the log read is job 1002's, the real failed job, not the rollup's 1010" % label,
          any(any("/actions/jobs/1002/logs" in a for a in c) for c in log_reads(res)), why(res))
    d = details_of(res) or []
    check("%s: a detail line is a failing line of the real job's log (FAIL test_unit.py::test_one)" % label,
          any("FAIL test_unit.py::test_one" in x for x in d), "details=%r" % d[:3])
    check("%s: no detail line comes from the rollup's log (rollup-only-marker)" % label,
          bool(d) and not any("rollup-only-marker" in x for x in d), "details=%r" % d[:3])


def case_timed_out_job_names_its_conclusion_in_the_detail():
    """A red run whose jobs have no failure conclusion, but one timed_out job. Its detail line names that conclusion
    and the job, and never says `no failed job` while a timed-out job exists."""
    res = run_hook(bash("gh pr ready 12"), fixture(READY, [TIMED_OUT_BUILD]))
    label = "run with a timed_out job and no failure conclusion"
    expect_verdict(label, res, "red", names_in=["build"])
    d = details_of(res) or []
    check("%s: a detail line names the job and the conclusion, build and timed_out" % label,
          any("build" in x and "timed_out" in x for x in d), "details=%r" % d[:3])
    check("%s: no detail line says no failed job" % label,
          not any("no failed job" in x for x in d), "details=%r" % d[:3])


def case_startup_failure_run_names_its_conclusion_in_the_detail():
    """A red run with no jobs, concluded startup_failure. Its detail line names that conclusion."""
    res = run_hook(bash("gh pr ready 12"), fixture(READY, [STARTUP_FAILED]))
    label = "run concluded startup_failure with no jobs"
    expect_verdict(label, res, "red", names_in=["workflow checks"])
    d = details_of(res) or []
    check("%s: a detail line names the conclusion, startup_failure" % label,
          any("startup_failure" in x for x in d), "details=%r" % d[:3])


def case_failed_job_push_run_waits_for_completion_then_carried_is_silent():
    """A push run with a failed job, still in progress: the watch reads the run until it completes, and asks the merge
    tool only once the run has completed (no verdict while it goes on). A carried red, asked after completion, is silent."""
    carried = merge_tool_outcome("RUN_CARRIED")
    if carried is None:
        check("merge tool loads for the carried word", False, "guard_merge.merge_module() is None")
        return
    env = verdict_env(carried, merge_line(carried), run=941, still_line=RUN_STILL, fast=True)
    res = run_hook(bash(MERGE_CMD), fixture([MERGED_PR], [PUSH_FAILED_RUNNING]), extra=env, launcher=VERDICT_LAUNCHER)
    records = verdict_records(env)
    check("failed-job push run, carried: the merge tool is asked, and only after the run completed (%d asks)" % len(records),
          records != [] and all(r["run_done"] for r in records), "records=%r %s" % (records, why(res)))
    expect_silent("failed-job push run, carried after completion: exit 0, no output", res)
    check("failed-job push run, carried: the watch read the run past its two in-progress reads",
          set(watched(res)) == {"941"} and len(watched(res)) >= 3, why(res))


def case_failed_job_push_run_waits_for_completion_then_new_break_wakes_with_its_line():
    """A push run with a failed job, still in progress: no wake and no verdict until the run completes. Then the merge
    tool's new break decides: exit 2, the verdict line first, with its rerun detail."""
    new = merge_tool_outcome("RUN_NEW_BREAK")
    if new is None:
        check("merge tool loads for the new break word", False, "guard_merge.merge_module() is None")
        return
    env = verdict_env(new, merge_line(new), run=941, still_line=RUN_STILL, fast=True)
    res = run_hook(bash(MERGE_CMD), fixture([MERGED_PR], [PUSH_FAILED_RUNNING]), extra=env, launcher=VERDICT_LAUNCHER)
    records = verdict_records(env)
    check("failed-job push run, new break: the merge tool is asked, and only after the run completed (%d asks)" % len(records),
          records != [] and all(r["run_done"] for r in records), "records=%r %s" % (records, why(res)))
    expect_main_run_wake("failed-job push run, new break after completion", res, new)
    check("failed-job push run, new break: the line keeps the rerun detail",
          "gh run rerun 933 --failed" in first_line(res), why(res))


def case_cancelled_push_run_waits_for_its_covering_run_before_it_speaks():
    """A push run a newer push cancelled, its covering run not yet done. Two kinds of unknown answer: the covering run still
    going, and the merge tool's own read refused by a rate limit (its line carries the rate-limit text, with both rate-limit
    texts in turn). The watch does not wake on either; it asks again on the pauses schedule. Then the outcome decides:
    superseded is silent, a new break wakes once with its line."""
    superseded, new = merge_tool_outcome("RUN_SUPERSEDED"), merge_tool_outcome("RUN_NEW_BREAK")
    unknown = merge_tool_outcome("RUN_UNKNOWN")
    primary, secondary = rate_line(RATE_PRIMARY), rate_line(RATE_SECONDARY)
    if None in (superseded, new, unknown, primary, secondary):
        check("merge tool loads for the superseded, new break and unknown words and the rate lines", False,
              "guard_merge.merge_module() is None")
        return
    kinds = (("still going", dict(still_calls=2, still_line=COVER_STILL)),
             ("read rate limited, primary text", dict(rate_calls=2, rate_line=primary)),
             ("read rate limited, secondary text", dict(rate_calls=2, rate_line=secondary)))
    for kind, unknown_calls in kinds:
        for final, wakes in ((superseded, False), (new, True)):
            label = "cancelled push run, covering run %s, then %s" % (kind, final)
            env = verdict_env(final, merge_line(final), fast=True, **unknown_calls)
            res = run_hook(bash(MERGE_CMD), fixture([MERGED_PR], [PUSH_CANCELLED]), extra=env, launcher=VERDICT_LAUNCHER)
            answers = [r["answer"] for r in verdict_records(env)]
            check("%s: asked again while unknown (twice), then the outcome: %r" % (label, answers),
                  len(answers) >= 3 and answers[:2] == [unknown, unknown] and answers[-1] == final, why(res))
            check("%s: each ask gets a fresh Host (%d asks)" % (label, len(answers)), fresh_host_per_read(env), why(res))
            if wakes:
                expect_main_run_wake(label, res, final)
            else:
                expect_silent(label, res)


def case_merge_verdict_other_unknown_wakes_at_once():
    """Control for the rate-limit re-read: a main-run unknown whose line is not a rate-limit read (the covering run is
    absent from the page) wakes once, at its first answer. The watch asks the merge tool once and sleeps no re-read."""
    unknown = merge_tool_outcome("RUN_UNKNOWN")
    if unknown is None:
        check("merge tool loads for the unknown word", False, "guard_merge.merge_module() is None")
        return
    label = "main run unknown, not rate limited, no covering run on the page"
    env = verdict_env(unknown, "main run %s: unknown. no run of this commit is on the page" % SHA9, fast=True)
    res = run_hook(bash(MERGE_CMD), fixture([MERGED_PR], [PUSH_RED]), extra=env, launcher=VERDICT_LAUNCHER)
    expect_main_run_wake(label, res, unknown)
    check("%s: the merge tool is asked once" % label, len(verdict_calls(env)) == 1, "asks=%r" % (verdict_calls(env),))
    check("%s: no re-read sleep is asked for" % label, reread_sleeps(env) == [], "sleeps=%r" % (reread_sleeps(env),))


def case_cancelled_push_run_covering_run_still_going_at_the_deadline_wakes_unknown():
    """The covering run still going at the watch's deadline: the merge tool is asked again and again until the
    deadline, then the watch wakes once with `main run <sha9>: unknown`. The budget is VERDICT_DEADLINE, not a few seconds:
    the budget runs from the hook's start, so hook startup under load must not use up the window the re-reads need."""
    unknown, superseded = merge_tool_outcome("RUN_UNKNOWN"), merge_tool_outcome("RUN_SUPERSEDED")
    if None in (unknown, superseded):
        check("merge tool loads for the unknown and superseded words", False, "guard_merge.merge_module() is None")
        return
    env = verdict_env(superseded, merge_line(superseded), still_calls=10 ** 6, still_line=COVER_STILL, fast=True)
    res = run_hook(bash(MERGE_CMD), fixture([MERGED_PR], [PUSH_CANCELLED]), extra=dict(env, CI_WAKE_DEADLINE=VERDICT_DEADLINE),
                   launcher=VERDICT_LAUNCHER)
    expect_main_run_wake("covering run still going at the deadline", res, unknown)
    answers = [r["answer"] for r in verdict_records(env)]
    check("covering run still going at the deadline: asked again before the deadline (%d asks)" % len(answers),
          len(answers) >= 2 and set(answers) == {unknown}, why(res))
    check("covering run still going at the deadline: each re-read gets a fresh Host (%d asks)" % len(answers),
          fresh_host_per_read(env), why(res))


def case_merge_watch_rereads_sleep_on_the_pauses_schedule():
    """The merge watch's verdict re-reads sleep on the pauses schedule: the sleep before each re-read is the next pause.
    That is the cost claim (one verdict read per pause, at most 36 in the 3300 s budget). The budget is WATCH_BUDGET, so no
    deadline cuts a sleep short. The merge tool answers unknown ten times, then a new break. The launcher logs each sleep
    argument before its cap, so the argument the hook asked for is what this case reads."""
    import itertools
    new = merge_tool_outcome("RUN_NEW_BREAK")
    if new is None:
        check("merge tool loads for the new break word", False, "guard_merge.merge_module() is None")
        return
    env = verdict_env(new, merge_line(new), still_calls=10, still_line=COVER_STILL, fast=True)
    res = run_hook(bash(MERGE_CMD), fixture([MERGED_PR], [PUSH_CANCELLED]), extra=dict(env, CI_WAKE_DEADLINE=str(WATCH_BUDGET)),
                   launcher=VERDICT_LAUNCHER)
    expected = list(itertools.islice(ci_wake_module().pauses(), 10))
    got = reread_sleeps(env)
    check("merge watch: each verdict re-read sleeps the next pause (10 re-reads)",
          got == expected, "got=%r want=%r %s" % (got, expected, why(res)))
    check("merge watch: one verdict read per re-read, the eleventh the break (%d asks)" % len(verdict_records(env)),
          len(verdict_records(env)) == 11, why(res))
    expect_main_run_wake("merge watch, re-reads on the pauses, then the break", res, new)


def case_merge_watch_lists_follow_the_pauses_until_its_push_run_shows():
    """A merge commit whose push run shows only at the 11th list. Until it shows, the watch lists on the pauses schedule
    (30 s apart through 240 s, then the growing gaps); then it watches that run, and makes one list at once after its first
    judged read. Read on the fake clock, so no real wait."""
    import itertools
    gaps = list(itertools.islice(ci_wake_module().pauses(), 10))
    expected = [0.0] + list(itertools.accumulate(gaps))   # the times of lists 1 to 11
    late = run(960, "checks", "success", [job("lint", "success"), job("unit", "success"), job(REQUIRED_CHECK, "skipped")],
               sha=MERGE_SHA, event="push", appears_at_list=11, unfinished_to_list=11, in_progress_reads=1)
    raised, clock, calls, deadline = wait_for_on_fakes([late], WATCH_BUDGET, sha=MERGE_SHA, push=True)
    lists = [round(t - T0, 6) for t in list_times(calls)]
    detail = wait_detail(raised, clock, calls, deadline)[:300]
    check("merge watch: the first 11 list reads come at the pauses schedule", lists[:11] == [round(x, 6) for x in expected],
          "want %r %s" % ([round(x, 6) for x in expected], detail))
    check("merge watch: the push run is read once it shows, and no run watch is started",
          {a[2] for _, a in calls if a[:2] == ["run", "view"]} == {"960"} and not any(a[:2] == ["run", "watch"] for _, a in calls),
          detail)
    check("merge watch: at most one list after the 11th (the at-once re-list)", len(lists) <= 12, detail)


def case_merge_watch_takes_one_lock_file():
    """A merge watch takes one lock file, named by its repo and merge sha, in its lock folder: the cost the record names.
    A second watch of the same sha exits at once (case_one_watcher_per_merge_sha)."""
    green = merge_tool_outcome("RUN_GREEN")
    if green is None:
        check("merge tool loads for the green word", False, "guard_merge.merge_module() is None")
        return
    lock = tempfile.mkdtemp(prefix="merge-lock-", dir=TMP)
    env = verdict_env(green, merge_line(green))
    res = run_hook(bash(MERGE_CMD), fixture([MERGED_PR], [PUSH_GREEN]), extra=env, lock=lock, launcher=VERDICT_LAUNCHER)
    names = sorted(n for n in os.listdir(lock) if n.endswith(".lock"))
    check("merge watch: one lock file in its lock folder (%r)" % names, len(names) == 1, why(res))
    check("merge watch: the watch ran to its verdict (one merge-tool ask)", len(verdict_calls(env)) == 1, why(res))


class MergeToolHost:
    """The Host seam that merge_main_run.py's main_run_verdict reads: `api` for the base branch's runs (one page), `pages` for a
    run's jobs. BASE_EVENTS is the merge tool's own map (Host.BASE_EVENTS). A refused read answers with its code and text,
    as Host.api's does, so the verdict reads it as unknown."""

    def __init__(self, runs, jobs=None, refuse=None):
        import guard_merge
        self.BASE_EVENTS = guard_merge.merge_module().Host.BASE_EVENTS
        self.ignore = {}
        self.runs, self.jobs, self.refuse = runs, jobs or {}, refuse

    def api(self, rel, *extra, method="GET", fields=None, **kw):
        if self.refuse:
            return 1, self.refuse
        return 0, json.dumps({"workflow_runs": self.runs})

    def pages(self, rel, key=None, fields=None, **kw):
        return self.jobs.get(int(rel.split("/")[2]), [])


def workflow_run(run_id, sha, status="in_progress", conclusion=None):
    """A push run of the checks workflow on `sha`, as the runs page of the base branch lists it."""
    return {"id": run_id, "name": "checks", "path": ".github/workflows/checks.yml", "event": "push", "head_sha": sha,
            "status": status, "conclusion": conclusion, "run_attempt": 1}


def case_the_still_going_line_is_the_merge_tools_wording():
    """ci_wake's RUN_STILL_GOING reads the unknown line that merge_main_run.py's main_run_verdict gives while a run goes on. The
    case builds the real lines from the real verdict, on a fake Host, for the three shapes of that line: a run in progress,
    a cancelled run whose covering run is in progress (the verdict recurses into the covering run), and a red run whose
    push run before it is still going (the verdict cannot tell a new red from a carried one). The pattern matches each of
    them. A refused read is a different unknown, and the pattern does not match it."""
    import guard_merge
    merge = guard_merge.merge_module()
    if merge is None:
        check("merge tool loads for the still-going wording", False, "guard_merge.merge_module() is None")
        return
    pattern = ci_wake_module().RUN_STILL_GOING
    sha_run, sha_cover, sha_cancel = "9a8b7c6d" + "0" * 32, "1f2e3d4c" + "5" * 32, "6b7a8f9e" + "1" * 32
    sha_red, sha_before = "7c6d5e4f" + "3" * 32, "8d7e6f50" + "4" * 32
    cancelled_job = {"id": 1, "name": "unit", "status": "completed", "conclusion": "cancelled", "steps": []}
    failed_job = {"id": 2, "name": "unit", "status": "completed", "conclusion": "failure", "steps": []}
    cases = (
        ("a run in progress", MergeToolHost([workflow_run(3001, sha_run)]), sha_run),
        ("a cancelled run whose covering run is in progress",
         MergeToolHost([workflow_run(3012, sha_cover), workflow_run(3011, sha_cancel, "completed", "cancelled")],
                       jobs={3011: [cancelled_job]}), sha_cancel),
        ("a red run whose push run before it is in progress",
         MergeToolHost([workflow_run(4001, sha_red, "completed", "failure"), workflow_run(4000, sha_before)],
                       jobs={4001: [failed_job]}), sha_red),
    )
    for label, host, sha in cases:
        outcome, line = merge.main_run_verdict(host, sha)
        check("%s: the merge tool reads unknown" % label, outcome == merge.RUN_UNKNOWN, line)
        check("%s: RUN_STILL_GOING matches the merge tool's line" % label,
              pattern.search(line) is not None, "line=%r" % line)
    host = MergeToolHost([], refuse="HTTP 403: Resource not accessible by integration")
    outcome, line = merge.main_run_verdict(host, sha_run)
    check("a refused read: the merge tool reads unknown", outcome == merge.RUN_UNKNOWN, line)
    check("a refused read: RUN_STILL_GOING does not match its line", pattern.search(line) is None, "line=%r" % line)


# A push or a create that starts a draft PR's watch. The payload carries the shell's result: git writes a push's refs to
# stderr, gh writes a create's PR URL to stdout. The old head is the branch's head before the push.
OLD_PUSH_SHA = "6e0d4c3b2a1f0e9d8c7b6a5f4e3d2c1b0a9f8e7d"
OLD_RED = run(996, "checks", "failure", [job("unit", "failure")], sha=OLD_PUSH_SHA)   # a red run on the old head
PUSH_BRANCH_FORMS = [
    "git push origin hook-wave-2",
    "git push -u origin hook-wave-2",
    "git push origin HEAD:hook-wave-2",
    "git push --force-with-lease origin hook-wave-2",
    "git push origin refs/heads/hook-wave-2",
    "git add -A && git commit -m ci && git push origin HEAD:hook-wave-2",
    "git -C sub push origin hook-wave-2",
]
CREATE_DRAFT_CMD = 'gh pr create --draft --title "Lane" --body "x"'
PR_URL_LINE = "https://github.com/swlshiv/claude-settings/pull/12\n"
MCP_CREATE = "mcp__github__create_pull_request"   # the cloud's create route: draft true makes a draft PR


def push_line(old, new, branch="hook-wave-2"):
    """git's line for a push that moved `branch` from old to new, as it prints it on stderr (shortened shas)."""
    return "   %s..%s  %s -> %s\n" % (old[:7], new[:7], branch, branch)


def rejected_line(branch="hook-wave-2"):
    """git's output for a push the remote refused: a `! [rejected]` line with no range, and no commit reached it."""
    return (" ! [rejected]        %s -> %s (non-fast-forward)\n"
            "error: failed to push some refs to 'origin'\n") % (branch, branch)


def push_payload(command, stderr="", stdout="", tool="Bash"):
    """The PostToolUse payload of a shell call and its result: the command, and the stdout and stderr git or gh wrote."""
    return {"tool_name": tool, "tool_input": {"command": command},
            "tool_response": {"stdout": stdout, "stderr": stderr, "interrupted": False}}


def branch_read_only(res):
    """True when the hook made at most one gh call, and it was a read of pulls by head (the PR read by branch), not a
    run read: a push that starts no watch costs one lookup, and no run is read."""
    plain = [GH.strip_repo(c) for c in res.calls]
    return len(plain) <= 1 and all("pulls" in " ".join(c) and any(a.startswith("head=") for a in c) for c in plain)


def mcp_create(owner, repo, draft, number=214):
    """The PostToolUse payload of the GitHub MCP create_pull_request call and its result: the PR object, with its
    number, html_url, draft and head ref. Its tool_response shape is an assumption (see the test report)."""
    args = {"owner": owner, "repo": repo, "title": "Lane", "head": "hook-wave-2", "base": "main", "draft": draft}
    result = {"number": number, "html_url": "https://github.com/%s/%s/pull/%d" % (owner, repo, number),
              "draft": draft, "head": {"ref": "hook-wave-2"}}
    return {"tool_name": MCP_CREATE, "tool_input": args, "tool_response": result}


def case_push_with_no_open_draft_pr_starts_no_watch_and_reads_one_pr():
    """A push that starts no watch, in any form, makes at most one gh call, and that call is the PR read by branch
    (`pulls`, head=). Two fixtures. No open PR on hook-wave-2 (a merged PR only): the push is silent. A ready PR on
    hook-wave-2: its push is silent too, as today, since only a draft PR's push starts a watch. The push output names
    hook-wave-2, so a hook that read the branch from it would find the PR, and a silent result shows it chose not to watch.
    A merge that is not `--confirm` still makes no gh call, so NON_CONFIRM_FORMS keeps expect_no_gh."""
    push_out = push_line(OLD_PUSH_SHA, SHA)
    for label, scen in (("no open PR", fixture([MERGED_PR], [GREEN, PUSH_GREEN])),
                        ("ready PR", fixture([pr(12), MERGED_PR], [GREEN, PUSH_GREEN]))):
        for command in PUSH_FORMS:
            res = run_hook(push_payload(command, push_out), scen)
            expect_silent("%s starts no watch: %s" % (label, command), res)
            check("%s: %s makes at most one gh call, the PR read by branch" % (label, command),
                  branch_read_only(res), why(res))
        res = run_hook(powershell("git push origin hook-wave-2"), scen)
        expect_silent("%s, PowerShell push starts no watch" % label, res)
        check("%s, PowerShell push makes at most one gh call, the PR read by branch" % label,
              branch_read_only(res), why(res))
    scen = fixture([pr(12), MERGED_PR], [GREEN, PUSH_GREEN])
    for command in NON_CONFIRM_FORMS:
        res = run_hook(bash(command), scen)
        expect_silent("starts no watch: %s" % command, res)
        expect_no_gh("starts no watch: %s" % command, res)
    res = run_hook(powershell("merge 4399 --fast-checks"), scen)
    expect_silent("PowerShell merge without --confirm starts no watch", res)
    expect_no_gh("PowerShell merge without --confirm starts no watch", res)


# A background `git push` (run_in_background). The PostToolUse hook gets no output for it, so the payload names no pushed
# ref. The hook takes the pushed branch's local tip at launch, re-reads the PR's head on the pauses schedule until the head
# equals that tip, then watches the tip's run as a foreground push does. In the first case the PR's head lags the push.
BG_PUSHES = [
    "git push origin hook-wave-2",
    "git push -u origin hook-wave-2",
    "git push origin HEAD:hook-wave-2",
    "( export GH_TOKEN=x; git push origin hook-wave-2 )",   # a subshell's closing `)` is no refspec
    "( export GH_TOKEN=x; git push origin hook-wave-2)",    # glued, it is no part of the branch name
]
BG_OLD_READS = 10     # the PR's reads (its first by branch, then by number) show its old head at reads 1 to 10, the tip from 11
BG_DEADLINE = "200"   # seconds: above the longest pause (BACKOFF_CAP), so no pause is cut short by the deadline
BG_CUT = "3"          # seconds: a watch that never sees its tip ends at this deadline


def tip_checkout(branch="hook-wave-2"):
    """A checkout (its workflow files, CHECKOUT_DEFINES) that is a git repo, with `branch` naming its one commit: the local
    tip that a background push reads at launch. -> (folder, the tip's full sha)."""
    folder = checkout_folder(CHECKOUT_DEFINES, prefix="tip-")
    git_run(folder, "init", "-q")
    git_run(folder, "add", ".github")
    git_run(folder, "-c", "user.name=ci-wake-test", "-c", "user.email=ci-wake-test@example.invalid",
            "-c", "commit.gpgsign=false", "commit", "-q", "-m", "tip")
    git_run(folder, "branch", branch)
    return folder, git_run(folder, "rev-parse", "--verify", branch + "^{commit}")


def background_push(command, folder):
    """The PostToolUse payload of `command` run in the background, in `folder`. Its streams are empty, so the payload
    names no pushed ref."""
    return dict(bash(command, background=True), cwd=folder,
                tool_response={"stdout": "", "stderr": "", "interrupted": False})


def is_pr_read(plain, number=12, branch="hook-wave-2"):
    """True for a read of PR `number` by its number, or of the open PR of head `branch` by its list (head=OWNER:BRANCH).
    The words are the ones the fixture's head_reads counts (GH.pull_number, GH.list_branch): read_pr sends the list call as
    `api -X GET repos/O/R/pulls -F head=...`, so the path is not always the second word."""
    if plain[:1] != ["api"]:
        return False
    if GH.pull_number(plain) == str(number):
        return True
    return GH.list_branch(plain) == branch and any(w.startswith("repos/") and w.split("/")[3:] == ["pulls"] for w in plain)


def pr_reads_before_watch(res):
    """The reads of the PR made before the watch's first run call: the first by branch, the re-reads by number."""
    n = 0
    for c in map(GH.strip_repo, res.calls):
        if c[:1] == ["run"]:
            break
        n += is_pr_read(c)
    return n


# The claim step of `merge N --confirm`: it pushes a claim commit on the PR head, prints this line and merges nothing. The
# hook starts the watch of that head from the printed line. SHA is the claim commit, OLD_PUSH_SHA the head under it.
CLAIM_OUTPUT = claim_line(12, "hook-wave-2", SHA) + " (the claim step's cite)"
OLD_GREEN = dict(GREEN, databaseId=997, headSha=OLD_PUSH_SHA)   # the green run of the head under the claim commit


def claim_payload(command="merge 12 --confirm", output=CLAIM_OUTPUT):
    """The PostToolUse payload of a confirm whose output is `output`."""
    return push_payload(command, stdout="merge: reading the run.\n%s\n" % output)


def run_claim(prs, runs, payload=None, **how):
    return run_hook(payload or claim_payload(), fixture(prs, runs), launcher=FAST_SLEEP_LAUNCHER,
                    extra=dict({"CI_WAKE_DEADLINE": BG_DEADLINE}, **how.pop("extra", {})), **how)


def case_claim_line_of_a_confirm_wakes_on_the_new_head():
    """The claim line in the output of a confirm call starts a watch of the claim head: a green run wakes with the CI line
    on that head and `run merge 12 --confirm`. The line is what starts it, so the `make merge` form, which is no merge call
    to the recogniser, starts it too. The PR is read in the folder of its merge call, and in the shell's folder when the
    line came from no merge call."""
    for command in ("merge 12 --confirm", 'make merge ARGS="12 --confirm"', "verdict merge 12 --confirm"):
        label = "claim line of %s" % command
        res = run_claim([pr(12)], [GREEN], claim_payload(command))
        expect_verdict(label, res, "green")
        check("%s: the green line ends with run merge 12 --confirm --head <claim head>" % label,
              first_line(res).endswith("; run merge 12 --confirm --head " + SHA), why(res))
        expect_watch(label, res, ["901"])

    for command in ("cd {base}/clone && merge 12 --confirm", "merge -C {base}/clone 12 --confirm"):
        res = folder_case(command, claim=CLAIM_OUTPUT)[0]
        expect_verdict("claim line of %s: the clone's folder is read" % command, res, "green")
    command = 'make merge ARGS="12 --confirm"'
    res = folder_case(command, claim=claim_line(12, "hook-wave-2", SHA_B))[0]
    expect_verdict("claim line of %s: the session's folder is read" % command, res, "red", sha7=SHA7_B)


def case_claim_watch_waits_for_the_pr_to_show_the_claim_head():
    """The PR's first reads still show the head under the claim commit, which is green. The watch reads the PR until it shows
    the claim head, so no wake names the old head."""
    label = "claim line, PR read lags"
    lagging = dict(pr(12), head_before=OLD_PUSH_SHA, head_until_read=3)
    res = run_claim([lagging], [GREEN, OLD_GREEN])
    expect_verdict(label, res, "green")
    check("%s: no line names the old head" % label, not any(OLD_PUSH_SHA[:7] in line for line in res.lines), why(res))
    expect_watch(label, res, ["901"])


def case_claim_watch_of_a_red_claim_run_wakes_red_with_no_next_step():
    label = "claim line, red run on the claim head"
    res = run_claim([pr(12)], [RED])
    expect_verdict(label, res, "red", names_in=("unit",))
    check("%s: no next step" % label, not any("run merge" in line for line in res.lines), why(res))


def case_claim_watch_starts_while_the_ready_watch_holds_the_pr():
    """A ready watch of the PR, older than the claim commit, holds the PR's lock. The claim watch holds its own head, so it
    still starts. The control shows the lock is held: a `gh pr ready 12` on the same lock folder ends silent."""
    label = "claim line while the PR's ready lock is held"
    lock_dir = tempfile.mkdtemp(prefix="claim-lock-", dir=TMP)
    check("%s: the case takes the PR's ready lock" % label, ci_wake_module().lock_pr(
        {"url": pr(12)["url"], "number": 12}, lock_dir), lock_dir)
    held = run_hook(bash("gh pr ready 12"), fixture(READY, [GREEN]), lock=lock_dir)
    expect_silent("control: gh pr ready 12 finds that lock held", held)
    res = run_claim([pr(12)], [GREEN], lock=lock_dir)
    expect_verdict(label, res, "green")


def case_output_that_is_no_claim_step_starts_no_claim_watch():
    """Controls, green on the old code. A refused confirm and a claim line on a PR that is merged end silent. A call with no
    confirm word that reads the line from a file, and a confirm call that holds it mid-line, make no gh call."""
    refused = claim_payload(output="merge: refused: the run of this head is red.")
    res = run_claim([pr(12)], [GREEN], refused)
    expect_silent("refused confirm", res)
    expect_no_watch("refused confirm", res)
    res = run_claim([pr(12, merge_commit=MERGE_SHA)], [GREEN], checkout=None)
    expect_silent("claim line, PR already merged", res)
    expect_no_watch("claim line, PR already merged", res)
    for label, payload in (("a file that quotes the claim line", claim_payload("cat bg.log")),
                           ("the claim line mid-line", claim_payload("grep -n confirm bg.log", "3:" + CLAIM_OUTPUT))):
        res = run_claim([pr(12)], [GREEN], payload)
        expect_silent(label, res)
        expect_no_gh(label, res)


def case_background_push_watches_the_tip_once_the_pr_head_shows_it():
    """A `git push` run in the background starts its draft PR's watch on the local tip of the pushed branch. The hook takes
    the tip at launch, re-reads the PR's head on the pauses schedule until the head equals the tip, then watches the tip's
    run as a foreground push does. The PR's reads show the old head (OLD_PUSH_SHA, with a red run OLD_RED on it) at reads 1
    to 10 and the tip from read 11, so a watch that takes the first head read wakes red on the old sha7. The sleeps before
    the re-reads are the first ten gaps of pauses(). Red today: a push with no output starts no watch."""
    import itertools
    expected = list(itertools.islice(ci_wake_module().pauses(), BG_OLD_READS))
    for command in BG_PUSHES:
        label = "background %s" % command
        folder, tip = tip_checkout()
        env = dict(verdict_env("", "", fast=True), CI_WAKE_DEADLINE=BG_DEADLINE)   # the sleep log and cap; no merge verdict asked
        lagging = dict(pr(12, draft=True, sha=tip), head_before=OLD_PUSH_SHA, head_until_read=BG_OLD_READS + 1)
        res = run_hook(background_push(command, folder), fixture([lagging], [dict(GREEN, headSha=tip), OLD_RED]),
                       extra=env, launcher=VERDICT_LAUNCHER)
        expect_verdict(label, res, "green", sha7=tip[:7])
        expect_watch(label, res, ["901"])
        check("%s: the PR is read until it shows the tip, at least %d reads before the watch" % (label, BG_OLD_READS + 1),
              pr_reads_before_watch(res) >= BG_OLD_READS + 1, why(res))
        got = reread_sleeps(env, caller="read_until")
        check("%s: the pauses asked for are the first %d gaps of pauses()" % (label, BG_OLD_READS),
              got[:BG_OLD_READS] == expected, "got=%r want=%r" % (got[:BG_OLD_READS], expected))


def case_background_push_whose_tip_never_reaches_the_pr_ends_silent():
    """Control, green on the old code: a background push whose tip never shows on the PR ends silent, with no output and no
    run read, as the CI-wait decision (ci-wait-reads-run-status) says: the watch ends silent when the deadline passes. The PR
    keeps its old head (OLD_PUSH_SHA, with the red run OLD_RED on it), and the tip's run is green in the fixture. A watch that
    took the tip's run without the PR's head showing the tip would wake green on the tip, which the PR does not yet show, so
    the case goes red for that watch."""
    folder, tip = tip_checkout()
    fx = fixture([pr(12, draft=True, sha=OLD_PUSH_SHA)], [OLD_RED, dict(GREEN, headSha=tip)])
    res = run_hook(background_push("git push origin hook-wave-2", folder), fx, launcher=FAST_SLEEP_LAUNCHER,
                   extra={"CI_WAKE_DEADLINE": BG_CUT})
    expect_silent("background push, tip never on the PR", res)
    expect_no_watch("background push, tip never on the PR", res)


def case_background_push_that_starts_no_watch():
    """Control, green on the old code: a background push the hook cannot watch starts no watch: no output and no run read.
    A source that is not a local ref makes at most one gh call, the PR read by branch. A push after a commit in the same
    command (the tip moves) or after `cd -` (the folder moves) makes no gh call at all: the walk stops before any read. The
    PR's head is the tip and its run is green, so a walk that goes on past either break would watch and wake green."""
    folder, tip = tip_checkout()

    def fire(command):
        return run_hook(background_push(command, folder), fixture([pr(12, draft=True, sha=tip)], [dict(GREEN, headSha=tip)]),
                        launcher=FAST_SLEEP_LAUNCHER, extra={"CI_WAKE_DEADLINE": BG_CUT})

    for command in ("git push origin no-such-branch:hook-wave-2", "git push -u origin no-such-branch:hook-wave-2"):
        label = "background %s" % command
        res = fire(command)
        expect_silent(label, res)
        expect_no_watch(label, res)
        check("%s: at most one gh call, the PR read by branch" % label, branch_read_only(res), why(res))
    for command in ("git commit -m x && git push origin hook-wave-2", "cd - && git push origin hook-wave-2"):
        label = "background %s" % command
        res = fire(command)
        expect_silent(label, res)
        expect_no_watch(label, res)
        expect_no_gh(label, res)


def case_merge_verdict_host_holds_the_ignore_list_read_from_origin_main():
    """The merge watch's verdict Host carries merge.ignoreChecks from the stamp on origin's main: the fake verdict logs the
    ignore list it was handed, and the list holds `pages`, so a pages run is left out of the verdict (merge/merge.py
    main_run_judged). The verdict is asked once, for the merge commit."""
    env = verdict_env(merge_tool_outcome("RUN_GREEN"), merge_line(merge_tool_outcome("RUN_GREEN")))
    res = run_hook(bash(MERGE_CMD), fixture([MERGED_PR], [PUSH_GREEN]), extra=env, launcher=VERDICT_LAUNCHER, stamp=PAGES_MERGE_CONFIG)
    recs = verdict_records(env)
    check("merge watch, stamp names pages: the verdict is asked once", len(recs) == 1, why(res))
    check("merge watch, stamp names pages: the verdict's Host ignores pages, read from origin's main",
          bool(recs) and "pages" in recs[0]["ignore"], why(res))


def case_merge_watch_unreadable_merge_config_wakes_once_as_unknown_with_no_verdict_call():
    """The stamp on origin's main is not JSON, so the merge tool cannot read merge.ignoreChecks. The watch wakes once, exit 2,
    on the line `main run <sha9>: unknown.`, and the merge tool's verdict is never asked: a verdict with the pages run in it
    could read green for a red checks run."""
    env = verdict_env(merge_tool_outcome("RUN_GREEN"), merge_line(merge_tool_outcome("RUN_GREEN")))
    res = run_hook(bash(MERGE_CMD), fixture([MERGED_PR], [PUSH_GREEN]), extra=env, launcher=VERDICT_LAUNCHER, stamp=UNREADABLE_MERGE_CONFIG)
    check("merge watch, unreadable stamp: exit 2 with one line, and that line is unknown for the merge commit",
          res.rc == 2 and not res.hung and len(res.lines) == 1 and first_line(res).startswith("main run %s: unknown." % SHA9), why(res))
    check("merge watch, unreadable stamp: the merge tool's verdict is never asked", verdict_records(env) == [], why(res))


def case_hung_pages_run_beside_green_checks_run_ends_green_and_reads_the_config_once():
    """A pages run of the merge commit that hangs (in progress, never completing) beside a green checks run. merge.ignoreChecks
    names pages, so the watch leaves that run out of its wait and of its verdict: the checks run ends the watch green, which
    wakes once with the green verdict line (exit 2), and not unknown at the deadline the hung run would reach. The verdict is
    asked three times (two still going), each with pages ignored, and the merge config is read once for the watch, not once
    per verdict read."""
    green = merge_tool_outcome("RUN_GREEN")
    if green is None:
        check("merge tool loads for the green word", False, "guard_merge.merge_module() is None")
        return
    hung = run(935, "pages", None, [], status="in_progress", sha=MERGE_SHA, event="push")
    # The still-going line the fake gives twice before its answer. The checks run is complete; the fake's still calls are what is counted.
    still = "main run %s: unknown. run 930 (attempt 1) is still in_progress, so it has no verdict yet" % SHA9
    env = verdict_env(green, merge_line(green), still_calls=2, still_line=still, fast=True)
    res = run_hook(bash(MERGE_CMD), fixture([MERGED_PR], [PUSH_GREEN, hung]), extra=dict(env, CI_WAKE_DEADLINE="8"),
                   launcher=VERDICT_LAUNCHER)
    expect_main_run_wake("hung pages run beside a green checks run", res, green)
    check("hung pages run beside a green checks run: only the checks run is watched, the pages run never is",
          watched(res) == [str(PUSH_GREEN["databaseId"])], why(res))
    recs = verdict_records(env)
    check("hung pages run beside a green checks run: the verdict is asked three times (two still going)",
          len(recs) == 3, why(res))
    check("hung pages run beside a green checks run: every verdict read leaves pages out",
          bool(recs) and all("pages" in r["ignore"] for r in recs), why(res))
    check("hung pages run beside a green checks run: the merge config is read once for the watch, not once per read",
          config_reads(env) == 1, "reads=%d %s" % (config_reads(env), why(res)))


def case_merge_confirm_watches_the_push_run_of_the_merge_commit():
    """`merge N --confirm` on a merged PR watches the push run of the merge commit, not the PR head: one REST read of
    the PR, one status read of the push run, and the merge tool judges the merge commit's sha. A green push run wakes once
    with the green verdict line (exit 2), though its all-jobs-passed job is skipped on a push."""
    shapes = [(bash, MERGE_CMD), (bash, "~/.claude/bin/merge 4399 --confirm"), (powershell, MERGE_CMD)]
    for tool, command in shapes:
        label = "%s (%s tool)" % (command, "PowerShell" if tool is powershell else "Bash")
        env = verdict_env(merge_tool_outcome("RUN_GREEN"), merge_line(merge_tool_outcome("RUN_GREEN")))
        res = run_hook(tool(command), fixture([MERGED_PR], [PUSH_GREEN]), extra=env, launcher=VERDICT_LAUNCHER)
        merge_watch_footprint(label, res, [str(PUSH_GREEN["databaseId"])])
        expect_main_run_wake("%s: a green push run wakes once with the green line" % label, res,
                             merge_tool_outcome("RUN_GREEN"))
        calls = verdict_calls(env)
        check("%s: the merge tool judges the merge commit's sha, once" % label,
              len(calls) == 1 and MERGE_SHA in calls[0] and SHA not in calls[0], "calls=%r %s" % (calls, why(res)))


def case_each_main_run_outcome_wakes_or_stays_silent():
    """The merge tool's main-run outcomes, read by constant name, split into the six that wake (green, and the five that
    need a person) and the three that end silently (no verdict, carried, superseded). Every outcome sits in exactly one
    set. A wake is exit 2 with the verdict line first. A silent outcome is exit 0 with no output."""
    import guard_merge
    merge = guard_merge.merge_module()
    if merge is None:
        check("merge tool loads for the outcome words", False, "guard_merge.merge_module() is None")
        return
    wake = [merge_tool_outcome(n) for n in ("RUN_GREEN", "RUN_FIRST_RED", "RUN_NEW_BREAK", "RUN_UNKNOWN", "RUN_CLEARED",
                                            "RUN_DID_NOT_CLEAR")]
    silent = [merge_tool_outcome(n) for n in ("RUN_NO_VERDICT", "RUN_CARRIED", "RUN_SUPERSEDED")]
    outcomes = getattr(merge, "RUN_OUTCOMES", ())
    check("main-run outcomes: the wake and silent sets together are RUN_OUTCOMES, with no overlap",
          sorted(wake + silent) == sorted(outcomes) and not set(wake) & set(silent),
          "wake=%r silent=%r outcomes=%r" % (wake, silent, outcomes))
    for outcome in wake:
        label = "main run outcome %r" % outcome
        env = verdict_env(outcome, merge_line(outcome))
        res = run_hook(bash(MERGE_CMD), fixture([MERGED_PR], [PUSH_RED]), extra=env, launcher=VERDICT_LAUNCHER)
        expect_main_run_wake(label, res, outcome)
        merge_watch_footprint(label, res, [str(PUSH_RED["databaseId"])])
        if outcome == merge.RUN_FIRST_RED:
            check("%s: the line names the re-run command" % label,
                  "gh run rerun 933 --failed" in first_line(res), why(res))
        check("%s: the merge tool judges the merge commit's sha, once" % label,
              len(verdict_calls(env)) == 1 and MERGE_SHA in verdict_calls(env)[0], why(res))
    for outcome in silent:
        label = "main run outcome %r" % outcome
        env = verdict_env(outcome, merge_line(outcome))
        res = run_hook(bash(MERGE_CMD), fixture([MERGED_PR], [PUSH_GREEN]), extra=env, launcher=VERDICT_LAUNCHER)
        expect_silent("%s: exit 0, no output" % label, res)
        merge_watch_footprint(label, res, [str(PUSH_GREEN["databaseId"])])
        check("%s: the merge tool judges the merge commit's sha, once" % label,
              len(verdict_calls(env)) == 1 and MERGE_SHA in verdict_calls(env)[0], why(res))


def case_carried_merges_stay_silent_and_a_new_break_wakes_once():
    """Three merges onto a red main, each carried (the red name is an older merge's), stay silent. The next merge's run
    adds a new red name: that one wakes, once. A wake is per break, not per merge."""
    carried, new = merge_tool_outcome("RUN_CARRIED"), merge_tool_outcome("RUN_NEW_BREAK")
    if carried is None or new is None:
        check("merge tool loads for the carried and new break words", False, "guard_merge.merge_module() is None")
        return
    results = []
    for i, outcome in enumerate([carried, carried, carried, new]):
        sha = merge_sha(i)
        number = 4400 + i
        scen = fixture([pr(number, merge_commit=sha)],
                       [run(940 + i, "checks", "failure", [job("unit", "failure")], sha=sha, event="push")])
        env = verdict_env(outcome, merge_line(outcome, sha))
        res = run_hook(bash("merge %d --confirm" % number), scen, extra=env, launcher=VERDICT_LAUNCHER)
        results.append(res)
        merge_watch_footprint("merge %d" % number, res, [str(940 + i)], sha=sha, number=number)
        check("merge %d: the merge tool judges its own merge commit, once" % number,
              len(verdict_calls(env)) == 1 and sha in verdict_calls(env)[0], why(res))
        if outcome == new:
            expect_main_run_wake("merge %d (new break)" % number, res, outcome, sha)
        else:
            expect_silent("merge %d (carried): exit 0, no output" % number, res)
    check("four merges onto the red main: exactly one wake, the new break",
          sum(1 for r in results if r.rc == 2) == 1, "rcs=%r" % [r.rc for r in results])


def case_push_run_still_going_at_the_deadline_wakes_unknown():
    """A merge's push run still going at the watch's deadline wakes once, exit 2, with the verdict line of outcome
    unknown. The deadline is 4 s here."""
    unknown = merge_tool_outcome("RUN_UNKNOWN")
    if unknown is None:
        check("merge tool loads for the unknown word", False, "guard_merge.merge_module() is None")
        return
    env = dict(verdict_env(unknown, merge_line(unknown)), CI_WAKE_DEADLINE="4")
    res = run_hook(bash(MERGE_CMD), fixture([MERGED_PR], [PUSH_RUNNING]), extra=env, launcher=VERDICT_LAUNCHER)
    expect_main_run_wake("push run still going at the deadline", res, unknown)
    check("push run still going at the deadline: the one status read is of the push run",
          sorted(watched(res)) == ["931"] and run_watches(res) == [], why(res))


def case_merge_in_a_checkout_with_no_workflows_starts_no_watch():
    """A merge in a checkout with no .github folder has no push run to watch. The watch reads the PR, then stops at the
    workflow check: no run list or run view, no merge-tool verdict, and exit 0 with no output. The fixture holds a red push
    run, which a watch that went on would wake on."""
    new = merge_tool_outcome("RUN_NEW_BREAK")
    if new is None:
        check("merge tool loads for the new break word", False, "guard_merge.merge_module() is None")
        return
    env = verdict_env(new, merge_line(new))
    res = run_hook(bash(MERGE_CMD), fixture([MERGED_PR], [PUSH_RED]), extra=env, launcher=VERDICT_LAUNCHER,
                   checkout=CHECKOUT_NO_FOLDER)
    expect_silent("merge in a checkout with no workflows: exit 0, no output", res)
    check("merge in a checkout with no workflows: no run list or run view", count(res, "run") == 0, why(res))
    check("merge in a checkout with no workflows: the merge tool is not asked", verdict_calls(env) == [], why(res))


def case_merge_watch_waits_for_every_push_run_of_the_merge_commit():
    """push_done ends the wait only when every push run of the merge commit has completed. One push run completed and one
    going: the wait ends after the going run completes. A going run still going at the deadline ends the wait in Unknown,
    never on the completed run alone (a wait that ends on any completed run returns it as a verdict)."""
    jobs = [job("lint", "success"), job("unit", "success"), job(REQUIRED_CHECK, "skipped")]
    done = run(601, "checks", "success", jobs, sha=MERGE_SHA, event="push")
    going = run(602, "checks", "success", jobs, sha=MERGE_SHA, event="push")
    raised, clock, calls, deadline = wait_for_on_fakes([done, going], WATCH_BUDGET, ends_at={602: 400}, sha=MERGE_SHA,
                                                        push=True)
    waited = clock.now - T0
    check("two push runs, one going: the wait ends after the going run completes (ended at %.0f s, it completes at 400 s)"
          % waited, raised is None and waited >= 400, "raised=%r waited=%.0f" % (raised, waited))
    raised, clock, calls, deadline = wait_for_on_fakes([done, going], WATCH_BUDGET, ends_at={602: 5000}, sha=MERGE_SHA,
                                                        push=True)
    check("two push runs, one still going at the deadline: the wait ends in Unknown, not on the completed run alone",
          raised is not None and "still going" in str(raised), "raised=%r" % (raised,))


def case_confirm_of_a_pr_not_merged_starts_no_watch():
    """`merge N --confirm` whose PR is still open (the merge did not land: "Nothing was merged") and whose base has no
    merge_queue rule, with no rules at all and with other rules: one REST read of the PR, one read of the base's rules,
    no run read, no run watch, no merge-tool verdict, and exit 0 with no output."""
    for label, rules in (("no rules", []), ("other rules, no merge_queue", OTHER_RULES)):
        env = verdict_env("unused", "unused")
        res = run_hook(bash(MERGE_CMD), fixture([pr(4399)], [PUSH_GREEN], branch_rules=rules),
                       extra=env, launcher=VERDICT_LAUNCHER)
        expect_silent("merge 4399 --confirm, PR still open, %s" % label, res)
        check("merge 4399 --confirm, PR still open, %s: one REST read of the PR" % label,
              len(pr_reads(res, 4399)) == 1, why(res))
        check("merge 4399 --confirm, PR still open, %s: one read of the base's rules" % label,
              len([c for c in api_reads(res) if "rules/branches" in c]) == 1, why(res))
        check("merge 4399 --confirm, PR still open, %s: no run read, no run watch" % label,
              count(res, "run") == 0 and run_watches(res) == [], why(res))
        check("merge 4399 --confirm, PR still open, %s: the merge tool is not asked" % label,
              verdict_calls(env) == [], why(res))


def case_queued_pr_red_group_run_wakes_red_with_its_failed_job():
    """PR open on a base with a merge_queue rule, and the queue's merge_group run for the PR is red: the watch wakes red,
    once, and names that run's failed job. Decoys must neither wake nor be named: a red group run for a PR whose number
    starts with the same digits (its branch has a `-` right after the number, so it does not match), one for PR 77, and
    a red pull_request run on the PR head."""
    own = group_run(1101, 4399, "failure", [job("queue-unit", "failure"), job("lint", "success")])
    prefix = group_run(1102, 43990, "failure", [job("prefix-unit", "failure")])
    other = group_run(1103, 77, "failure", [job("other-pr-unit", "failure")])
    head = run(1104, "checks", "failure", [job("head-unit", "failure")])
    res = run_hook(bash(MERGE_CMD), fixture([pr(4399)], [prefix, other, head, own], branch_rules=MERGE_QUEUE_RULES))
    out = "\n".join(res.lines)
    check("queued PR, red group run: one read of the base's rules",
          len([c for c in api_reads(res) if "rules/branches" in c]) == 1, why(res))
    check("queued PR, red group run: exit 2, first line is a red CI line",
          res.rc == 2 and not res.hung and first_line(res).startswith("CI red"), why(res))
    check("queued PR, red group run: the wake names the group run's failed job", "queue-unit" in out, why(res))
    for name in ("prefix-unit", "other-pr-unit", "head-unit"):
        check("queued PR, red group run: the wake does not name decoy job %s" % name, name not in out, why(res))


def case_queued_pr_the_queue_merges_wakes_run_merge_confirm():
    """PR open on a base with a merge_queue rule, its group run still going. The PR reads merged at its second REST read,
    as the queue merges it: the watch wakes once, exit 2, on a line that says merged, names the merge commit, and names
    `run merge 4399 --confirm`, which finishes the merge. FAST_SLEEP_LAUNCHER caps the 30 s pauses."""
    group = group_run(1301, 4399, None, [], status="in_progress")
    res = run_hook(bash(MERGE_CMD), fixture([flip_pr(4399, 2)], [group], branch_rules=MERGE_QUEUE_RULES),
                   launcher=FAST_SLEEP_LAUNCHER)
    out = "\n".join(res.lines)
    check("queued PR, merged by the queue: one read of the base's rules, and the PR read again after its first read",
          len([c for c in api_reads(res) if "rules/branches" in c]) == 1 and len(pr_reads(res, 4399)) >= 2, why(res))
    check("queued PR, merged by the queue: exit 2, first line says merged",
          res.rc == 2 and not res.hung and "merged" in first_line(res), why(res))
    check("queued PR, merged by the queue: the line names the merge commit and run merge 4399 --confirm",
          MERGE_SHA[:7] in out and "run merge 4399 --confirm" in out, why(res))
    check("queued PR, merged by the queue: the command carries the PR's own head, not the merge commit",
          first_line(res).endswith(": run merge 4399 --confirm --head " + SHA), why(res))

    res = run_hook(bash(MERGE_CMD), fixture([dict(flip_pr(4399, 2), headRefOid=None)], [group], branch_rules=MERGE_QUEUE_RULES),
                   launcher=FAST_SLEEP_LAUNCHER)
    check("queued PR, merged, head not read: the line is the old text, with no --head",
          first_line(res) == "PR 4399 merged as %s: run merge 4399 --confirm" % SHA9, why(res))


def case_queued_pr_still_queued_at_the_deadline_wakes_still_queued():
    """PR open on a base with a merge_queue rule, its group run still going at the deadline. On the fake clock the watch
    wakes `still queued` once the budget is spent. Its waits follow the pauses schedule (the first gap is STATUS_PAUSE),
    it starts no child process, and it writes at most one file, its lock."""
    group = group_run(1201, 4399, None, [], status="in_progress")
    lock_dir = tempfile.mkdtemp(prefix="queue-lock-", dir=TMP)
    before = cost_probe.snapshot(lock_dir)
    with cost_probe.children() as log:
        mod, line, clock, calls, deadline = watch_merge_on_fakes(
            [pr(4399)], [group], MERGE_QUEUE_RULES, WATCH_BUDGET, lock_dir)
    wrote = cost_probe.written(before, cost_probe.snapshot(lock_dir))
    check("queued PR, still queued at the deadline: one wake that says still queued",
          line is not None and "still queued" in line, "line=%r" % (line,))
    check("queued PR, still queued at the deadline: the watch waited to the deadline on the fake clock",
          clock.now >= deadline, "now=%r deadline=%r" % (clock.now, deadline))
    check("queued PR, still queued at the deadline: the first wait is the pauses schedule's first gap",
          clock.sleeps[:1] == [mod.STATUS_PAUSE], "sleeps=%r" % (clock.sleeps[:3],))
    check("queued PR, still queued at the deadline: no child process started", log.argvs == [], "argvs=%r" % (log.argvs,))
    check("queued PR, still queued at the deadline: writes at most its one lock file", len(wrote) <= 1,
          "wrote=%r" % (wrote,))


# The PR's issue events that the merge queue writes. A merge writes the removed one too.
ADDED, REMOVED = "added_to_merge_queue", "removed_from_merge_queue"


def says_dropped(line):
    """True when a wake line says a PR left the merge queue unmerged: dropped or ejected, and names the merge queue."""
    return bool(line) and "merge queue" in line.lower() and re.search(r"drop|eject", line, re.I) is not None


def check_dropped(label, line):
    check("%s: the wake says PR 4399 was dropped or ejected from the merge queue" % label,
          says_dropped(line) and "4399" in line, "line=%r" % (line,))


def check_no_drop(label, line):
    check("%s: no line says the PR was dropped or ejected" % label, not says_dropped(line), "line=%r" % (line,))


def fake_time_text(at):
    """GitHub's timestamp of `at` seconds from the fake clock's start."""
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(T0 + at))


def queued_watch(runs, events, states=None, background=False, **fake):
    """watch_merge of the queued PR on a base with a merge queue, on fakes, with its issue events.
    fake: more of watch_merge_on_fakes' events options. -> (line, seconds spent)."""
    lock_dir = tempfile.mkdtemp(prefix="queue-lock-", dir=TMP)
    _, line, clock, _, _ = watch_merge_on_fakes(states or [pr(4399)], runs, MERGE_QUEUE_RULES, WATCH_BUDGET, lock_dir,
                                               background=background, events=events, **fake)
    return line, clock.now - T0


def case_queued_pr_with_no_group_run_gives_up_before_the_deadline():
    """PR open on a base with a merge_queue rule, and no merge_group run for it: the watch lists the runs, then returns no
    line before the deadline. The window's length is the builder's choice; this asserts only that it ends early.
    When the PR's events show it removed from the queue (a merge conflict makes no run), it wakes as dropped, also when
    the removal is on a later events page, or comes after one refused events read (a closed PR included). An add and removal from long before
    the confirm, with nothing since (it enqueued nothing), wakes no drop; a removal seconds before the watch does."""
    lock_dir = tempfile.mkdtemp(prefix="queue-lock-", dir=TMP)
    _, line, clock, calls, deadline = watch_merge_on_fakes([pr(4399)], [], MERGE_QUEUE_RULES, WATCH_BUDGET, lock_dir)
    lists = [a for _, a in calls if a[:2] == ["run", "list"]]
    check("queued PR, no group run: the watch lists the runs before it gives up", len(lists) >= 1,
          "calls=%r" % ([a[:2] for _, a in calls],))
    check("queued PR, no group run: returns no line", line is None, "line=%r" % (line,))
    check("queued PR, no group run: gives up before the deadline", clock.now < deadline,
          "now=%r deadline=%r" % (clock.now, deadline))
    line, _ = queued_watch([], [(ADDED, -5), (REMOVED, 20)])
    check_dropped("queued PR, no group run, removed from the queue", line)
    line, _ = queued_watch([], [(ADDED, -5)])
    check_no_drop("queued PR, no group run, still queued by its events", line)
    line, _ = queued_watch([], "refused")
    check("queued PR, no group run, events read refused: returns no line, as before", line is None, "line=%r" % (line,))
    line, _ = queued_watch([], [(ADDED, -600), (REMOVED, -300)])
    check_no_drop("queued PR, foreground confirm, removed only long before the watch began", line)
    line, _ = queued_watch([], [(ADDED, -60), (REMOVED, -3)])
    check_dropped("queued PR, foreground confirm, removed seconds before the watch began", line)
    line, _ = queued_watch([], [(ADDED, -5), (REMOVED, 20)], events_page_size=1)
    check_dropped("queued PR, removal on the second events page", line)
    refused = []
    line, _ = queued_watch([], [(ADDED, -5), (REMOVED, 300)], refuse_events_once_at=120, refused=refused)
    check("queued PR, one events read refused after 120 s: the fake refused one read before the removal",
          len(refused) == 1 and refused[0] < 300, "refused at %r" % (refused,))
    check_dropped("queued PR, shown queued, then one events read refused, then removed", line)
    refused = []
    line, _ = queued_watch([], [(ADDED, -5), (REMOVED, 10)], states=[pr(4399), dict(pr(4399), state="CLOSED")],
                           refuse_events_once_at=10, refused=refused)
    check("queued PR, closed unmerged: the fake refused the one events read that first could show the removal",
          len(refused) == 1, "refused at %r" % (refused,))
    check_dropped("queued PR, shown queued, closed unmerged, one events read refused", line)


def queued_confirm_on_fakes(background):
    """A confirm of a queued PR on a base with a merge queue. The queue's group run shows at the sixth `run list` (150 s on
    the pauses schedule), and the PR reads open at its first nine reads and merged at the tenth (300 s)."""
    group = group_run(1801, 4399, "success", [job("unit", "success")])
    group["appears_at_list"] = 6
    lock_dir = tempfile.mkdtemp(prefix="queue-lock-", dir=TMP)
    return watch_merge_on_fakes([pr(4399)] * 9 + [MERGED_PR], [group], MERGE_QUEUE_RULES, WATCH_BUDGET, lock_dir,
                                background=background)


def case_background_queued_confirm_waits_past_the_queue_window_for_the_merge():
    """A backgrounded confirm on a base with a merge queue waits to its deadline, not the 120 s queue window. The group run
    shows at 150 s, after the window, and the PR merges at 300 s: the watch wakes `merged as` with the merge commit's sha,
    at 300 s. With no group run, a removal from the queue after the watch began wakes as dropped; one from before it, with
    nothing since, does not (a re-queue may not show yet). A PR that reads merged wakes `merged as` though removed, also when the removal shows
    1 s before the deadline and the merge reads just after it."""
    _, line, clock, calls, deadline = queued_confirm_on_fakes(background=True)
    check("queued PR, backgrounded confirm, group run shows at 150 s: the wake is merged as the merge commit",
          line is not None and line.startswith("PR 4399 merged as " + MERGE_SHA[:9]), "line=%r" % (line,))
    check("queued PR, backgrounded confirm: the wake comes at the merge's read, 300 s after the start",
          clock.now - T0 == 300, "ended at %r s" % (clock.now - T0))
    line, _ = queued_watch([], [(ADDED, -60), (REMOVED, 150)], background=True)
    check_dropped("queued PR, backgrounded confirm, no group run, removed after the watch began", line)
    line, _ = queued_watch([], [(ADDED, -600), (REMOVED, -300)], background=True)
    check_no_drop("queued PR, backgrounded confirm, removed only before the watch began", line)
    line, _ = queued_watch([], [(ADDED, -60), (REMOVED, 30)], states=[pr(4399), pr(4399), MERGED_PR], background=True)
    check("queued PR, removed from the queue by its own merge: the wake is merged as the merge commit",
          line is not None and line.startswith("PR 4399 merged as " + MERGE_SHA[:9]), "line=%r" % (line,))
    line, spent = queued_watch([], [(ADDED, -5), (REMOVED, WATCH_BUDGET - 1)], merged_at=WATCH_BUDGET + 0.5)
    check("queued PR, its own merge's removal 1 s before the deadline: the wake is merged as, not dropped",
          line is not None and line.startswith("PR 4399 merged as " + MERGE_SHA[:9]), "line=%r after %r s" % (line, spent))


def case_foreground_queued_confirm_gives_up_at_the_queue_window():
    """A foreground confirm on a base with a merge queue keeps the 120 s queue window. The group run shows at 150 s, after
    the window, so the watch gives up at 120 s with no line."""
    _, line, clock, calls, deadline = queued_confirm_on_fakes(background=False)
    check("queued PR, foreground confirm, group run shows at 150 s: no line", line is None, "line=%r" % (line,))
    check("queued PR, foreground confirm: gives up at the 120 s queue window", clock.now - T0 == 120,
          "ended at %r s" % (clock.now - T0))


def case_background_queued_confirm_takes_the_queue_lock_when_a_group_run_shows():
    """A backgrounded confirm on a base with a merge queue holds no queue lock while no group run has shown. The group run
    shows at the sixth list (150 s), and the watch takes the queue lock on that list, holding it to the merge. The probe reads
    the locks at each sleep: none before 150 s, the queue lock from 150 s on."""
    group = group_run(1801, 4399, "success", [job("unit", "success")])
    group["appears_at_list"] = 6
    lock_dir = tempfile.mkdtemp(prefix="queue-lock-", dir=TMP)
    probes = []
    _, line, clock, calls, deadline = watch_merge_on_fakes(
        [pr(4399)] * 9 + [MERGED_PR], [group], MERGE_QUEUE_RULES, WATCH_BUDGET, lock_dir, background=True,
        probe=lambda c: probes.append((c.now - T0, locks_held(lock_dir))))
    before = [held for t, held in probes if t < 150]
    after = [held for t, held in probes if t >= 150]
    check("queued PR, backgrounded confirm: no lock is held before the group run shows (%d sleeps before 150 s)" % len(before),
          bool(before) and all(held == [] for held in before), "held=%r" % (before,))
    check("queued PR, backgrounded confirm: the queue lock is held from the list that shows the group run (150 s)",
          bool(after) and all(any(n.startswith("queue-") for n in held) for held in after), "held=%r" % (after,))


def case_foreground_queued_confirm_takes_the_queue_lock_at_its_first_poll():
    """Control for the backgrounded queued confirm: a foreground confirm on a base with a merge queue takes the queue lock at
    its first poll (0 s), before any group run shows, as the watch always has. No group run here, so the watch gives up at
    the 120 s window."""
    lock_dir = tempfile.mkdtemp(prefix="queue-lock-", dir=TMP)
    probes = []
    watch_merge_on_fakes([pr(4399)], [], MERGE_QUEUE_RULES, WATCH_BUDGET, lock_dir,
                         probe=lambda c: probes.append((c.now - T0, locks_held(lock_dir))))
    first = probes[0] if probes else (None, [])
    check("queued PR, foreground confirm: the queue lock is held at the first poll (%r s)" % (first[0],),
          first[0] == 0 and any(n.startswith("queue-") for n in first[1]), "probes=%r" % (probes[:2],))


def case_queued_pr_closed_unmerged_wakes_with_the_eject_cause():
    """PR closed and not merged on a base with a merge_queue rule, and its merge_group run failed (the queue ejected it):
    the watch wakes once, exit 2, on a line that says the PR was ejected and names the group run's failed job. A failed
    group run for PR 77 is a decoy: its job is never named."""
    own = group_run(1401, 4399, "failure", [job("queue-unit", "failure"), job("lint", "success")])
    decoy = group_run(1402, 77, "failure", [job("other-pr-unit", "failure")])
    closed = dict(pr(4399), state="CLOSED")
    env = verdict_env("unused", "unused")
    res = run_hook(bash(MERGE_CMD), fixture([closed], [decoy, own], branch_rules=MERGE_QUEUE_RULES),
                   extra=env, launcher=VERDICT_LAUNCHER)
    out = "\n".join(res.lines)
    check("queued PR, closed unmerged: exit 2, one line that says the PR was ejected",
          res.rc == 2 and not res.hung and "eject" in first_line(res).lower(), why(res))
    check("queued PR, closed unmerged: the eject line names the group run's failed job", "queue-unit" in out, why(res))
    check("queued PR, closed unmerged: the eject line does not name the decoy's job", "other-pr-unit" not in out, why(res))


def case_queued_pr_already_merged_at_watch_start_watches_main():
    """PR already merged when the watch starts, on a base with a merge_queue rule: the queue, or the `merge N --confirm`
    that starts this watch, merged it before the first read. The after-merge confirm starts the main watch: its push run
    on main is judged, and a green verdict wakes once with the green line (exit 2). The fake merge verdict is green."""
    env = verdict_env(merge_tool_outcome("RUN_GREEN"), merge_line(merge_tool_outcome("RUN_GREEN")))
    res = run_hook(bash(MERGE_CMD), fixture([MERGED_PR], [PUSH_GREEN], branch_rules=MERGE_QUEUE_RULES),
                   extra=env, launcher=VERDICT_LAUNCHER)
    check("queued PR, already merged at watch start: the PR is read first",
          len(pr_reads(res, 4399)) >= 1, why(res))
    expect_main_run_wake("queued PR, already merged at watch start", res, merge_tool_outcome("RUN_GREEN"))
    check("queued PR, already merged at watch start: the merge tool judges the merge commit's sha, once",
          len(verdict_calls(env)) == 1 and MERGE_SHA in verdict_calls(env)[0], why(res))
    check("queued PR, already merged at watch start: no line says merged as",
          "merged as" not in "\n".join(res.lines), why(res))


def case_queued_pr_watch_judges_the_newest_group_run_only():
    """A PR re-queued after an ejection: its older merge_group run is completed red, and its newer run is still going.
    `run list` lists newest first, and the newer run is listed first here. The watch judges the newest run only, so it
    wakes on nothing before the deadline and wakes `still queued` there: the older run's red line and its failed job
    never appear. A newest run cancelled with the PR open and removed from the queue wakes as dropped at the poll that
    shows the removal. A removal followed by a new add, or a refused events read, stays `still queued`. A newest run
    still going on a PR removed from the queue that then reads closed unmerged wakes as dropped. A red or cancelled run
    that an earlier queueing made, long before the watch, neither wakes nor ends it; a red one made seconds before it
    does wake."""
    newer = group_run(1602, 4399, None, [], status="in_progress")
    older = group_run(1601, 4399, "failure", [job("queue-unit", "failure")])
    for conclusion in ("failure", "cancelled"):
        stale = group_run(1600, 4399, conclusion, [job("queue-unit", conclusion)], created=fake_time_text(-600))
        line, spent = queued_watch([stale], [(ADDED, -900), (REMOVED, -500), (ADDED, -5), (REMOVED, 90)])
        label = "re-queued PR, only the earlier queueing's %s group run" % conclusion
        check_dropped("%s, then dropped again" % label, line)
        check("%s: its failed job is never named" % label, "queue-unit" not in (line or ""), "line=%r" % (line,))
        check("%s: the watch ends at the new removal, 90 s" % label, 90 <= spent <= 120, "ended at %r s" % (spent,))
    mine = group_run(1603, 4399, "failure", [job("queue-unit", "failure")], created=fake_time_text(-3))
    line, _ = queued_watch([mine], [(ADDED, -5)])
    check("queued PR, red group run of this queueing, created seconds before the watch: the wake is red",
          line is not None and line.startswith("CI red") and "queue-unit" in line, "line=%r" % (line,))
    lock_dir = tempfile.mkdtemp(prefix="queue-lock-", dir=TMP)
    _, line, clock, calls, deadline = watch_merge_on_fakes(
        [pr(4399)], [newer, older], MERGE_QUEUE_RULES, WATCH_BUDGET, lock_dir)
    check("queued PR, older red and newer running group run: the wake is still queued at the deadline",
          line is not None and "still queued" in line, "line=%r" % (line,))
    check("queued PR, older red and newer running group run: the older run's failed job is never named",
          "queue-unit" not in (line or ""), "line=%r" % (line,))
    cancelled = group_run(1602, 4399, "cancelled", [])
    line, spent = queued_watch([cancelled, older], [(ADDED, -5), (REMOVED, 90)])
    check_dropped("queued PR, newest group run cancelled, removed from the queue", line)
    check("queued PR, newest group run cancelled, removed at 90 s: the wake comes at that poll, not at the deadline",
          90 <= spent <= 120, "ended at %r s" % (spent,))
    closing = [pr(4399), pr(4399), dict(pr(4399), state="CLOSED")]
    line, _ = queued_watch([newer], [(ADDED, -5), (REMOVED, 0)], states=closing)
    check_dropped("queued PR, running group run, removed from the queue, then closed unmerged", line)
    line, _ = queued_watch([newer], [(ADDED, -5)], states=closing)
    check_no_drop("queued PR, running group run, closed unmerged with no removal", line)
    for label, events in (("removed, then added again", [(ADDED, -5), (REMOVED, 20), (ADDED, 25)]),
                          ("events read refused", "refused")):
        line, _ = queued_watch([newer], events)
        check_no_drop("queued PR, running group run, %s" % label, line)
        check("queued PR, running group run, %s: the wake is still queued" % label,
              line is not None and "still queued" in line, "line=%r" % (line,))


def case_queued_pr_group_run_red_before_the_deadline_wakes_red_not_still_queued():
    """A PR queued, its group run going at the watch's last read before the deadline (elapsed 3270 s) and completed red at
    3290 s, before the deadline. The read at the deadline (3300 s) sees the completed red run: the wake is red with its
    failed job, and never `still queued`. The watch must read the run before it gives up. A red group run whose PR was
    also removed from the queue (the usual ejection) keeps its red line."""
    group = group_run(1701, 4399, "failure", [job("queue-unit", "failure")])
    lock_dir = tempfile.mkdtemp(prefix="queue-lock-", dir=TMP)
    _, line, clock, calls, deadline = watch_merge_on_fakes(
        [pr(4399)], [group], MERGE_QUEUE_RULES, WATCH_BUDGET, lock_dir, ends_at={1701: 3290})
    check("queued PR, group run red 10 s before the deadline: the wake is red",
          line is not None and line.startswith("CI red"), "line=%r" % (line,))
    check("queued PR, group run red 10 s before the deadline: the red wake names the run's failed job",
          "queue-unit" in (line or ""), "line=%r" % (line,))
    check("queued PR, group run red 10 s before the deadline: the wake is not still queued",
          "still queued" not in (line or ""), "line=%r" % (line,))
    line, _ = queued_watch([group], [(ADDED, -5), (REMOVED, 0)])
    check("queued PR, red group run and removed from the queue: the wake is still the red line, with the failed job",
          line is not None and line.startswith("CI red") and "queue-unit" in line, "line=%r" % (line,))


# A queue run that one dead job holds (decision ci-wait-reads-run-status). The times below are seconds on the fake clock.
STUCK_REPO = "swlshiv/claude-settings"
JOBS_ROUTE = re.compile(r"^repos/[^/]+/[^/]+/actions/runs/(\d+)/jobs\?per_page=100$")
NEVER_STARTED = "0001-01-01T00:00:00Z"   # the start GitHub gives a CI step that has not run
HELD_ID, DEAD_JOB, DEAD_STEP = 2001, "test (windows)", "Session start notice suite"
AHEAD_SHA, MIDDLE_SHA, OWN_SHA = "a" * 40, "c" * 40, "b" * 40
CANCEL_LINE = "gh api -X POST repos/%s/actions/runs/%d/cancel" % (STUCK_REPO, HELD_ID)
UNKNOWN_AT_DEADLINE = "PR 4399 still queued at the deadline. Whether a job is stuck is unknown: "


def jobs_read(args):
    """The run id of a `gh api .../actions/runs/<id>/jobs` read, else None."""
    if args[:1] != ["api"]:
        return None
    return next((int(m.group(1)) for m in map(JOBS_ROUTE.match, args[1:]) if m), None)


def ci_step(name, start, end=None, conclusion="success"):
    """A CI step that starts at `start` (None: it never starts) and ends at `end` (None: it never ends)."""
    return {"name": name, "start": start, "end": end, "conclusion": conclusion}


def queue_job(job_id, name, steps, end=None, queued=False, conclusion="success"):
    return {"id": job_id, "name": name, "steps": steps, "end": end, "queued": queued, "conclusion": conclusion}


def done_job(job_id, name="lint", end=-650, conclusion="success"):
    return queue_job(job_id, name, [ci_step("Run " + name, end - 30, end, conclusion)], end=end, conclusion=conclusion)


def job_as_of(job, elapsed):
    """One job as the REST jobs list prints it `elapsed` seconds into the watch."""
    steps = []
    for number, step in enumerate(job["steps"], 1):
        # copy-of: tests/guard/s43884-run-cancel.py: two fakes of the jobs read, in two test files; no product module holds its keys
        row = {"name": step["name"], "number": number, "status": "pending", "conclusion": None,
               "started_at": NEVER_STARTED, "completed_at": None}
        if step["start"] is not None and step["start"] <= elapsed:
            row.update(status="in_progress", started_at=fake_time_text(step["start"]))
            if step["end"] is not None and step["end"] <= elapsed:
                row.update(status="completed", conclusion=step["conclusion"], completed_at=fake_time_text(step["end"]))
        steps.append(row)
    done = job["end"] is not None and job["end"] <= elapsed
    # copy-of: tests/guard/s43884-run-cancel.py: two fakes of the jobs read, in two test files; no product module holds its keys
    return {"id": job["id"], "name": job["name"], "head_branch": "gh-readonly-queue/main/pr-4399-" + SHA,
            "status": "completed" if done else "queued" if job["queued"] else "in_progress",
            "conclusion": job["conclusion"] if done else None,
            "started_at": fake_time_text(-800), "completed_at": fake_time_text(job["end"]) if done else None,
            "steps": [] if job["queued"] else steps}


def queue_entry(run_id, number, conclusion=None, head=GROUP_SHA, base=SHA, created=-5000):
    """The queue run of PR `number`: still going with no conclusion. head: the commit the queue built. base: the sha its
    branch ends in, the head of the entry ahead."""
    out = group_run(run_id, number, conclusion, [], status="completed" if conclusion else "in_progress",
                    created=fake_time_text(created))
    out.update(headSha=head, headBranch="gh-readonly-queue/main/pr-%d-%s" % (number, base))
    return out


def reference(seconds, job=DEAD_JOB, step=DEAD_STEP, conclusion="success"):
    """The jobs of an earlier green run whose `step` of `job` took `seconds`."""
    return [queue_job(7, job, [ci_step(step, -20000, -20000 + seconds, conclusion)], end=-20000 + seconds)]


def dead_job(job=DEAD_JOB, step=DEAD_STEP, start=-660, extra=(), job_id=160826038100):
    return queue_job(job_id, job, [ci_step("Set up job", start - 20, start), ci_step(step, start)] + list(extra))


def stuck_world(held=None, green=None):
    """-> (runs, jobs) of the Dec 26 shape: the watched run waits for one job whose `run:` step began at -660. The newest
    green run lacks that job; the one before it ran the step in 741 s. held: the held run's jobs. green: the earlier green
    runs' jobs, newest first."""
    held = [done_job(101), dead_job()] if held is None else held
    green = [[done_job(8, end=-5500)], reference(741)] if green is None else green
    runs, jobs = [queue_entry(HELD_ID, 4399, created=-700)], {HELD_ID: held}
    for i, rows in enumerate(green):
        runs.append(queue_entry(1900 - i, 3000 + i, "success"))
        jobs[1900 - i] = rows
    return runs, jobs


@contextlib.contextmanager
def session_env(cloud=None):
    """This session's id is `session_<cloud>`, or none: the caller's own id never reaches a case."""
    with mock.patch.dict(os.environ):
        os.environ.pop("CLAUDE_CODE_REMOTE_SESSION_ID", None)
        os.environ.pop("CLAUDE_CODE_HOST_SESSION_ID", None)
        if cloud:
            os.environ["CLAUDE_CODE_REMOTE_SESSION_ID"] = "cse_" + cloud
        yield


def stuck_watch(runs, jobs, cloud=None, **fake):
    """watch_merge of the queued PR with the runs' jobs. -> (line, seconds spent, gh calls [(seconds, args)])."""
    lock_dir = tempfile.mkdtemp(prefix="queue-lock-", dir=TMP)
    with session_env(cloud):
        _, line, clock, seen, _ = watch_merge_on_fakes([pr(4399)], runs, MERGE_QUEUE_RULES, WATCH_BUDGET, lock_dir,
                                                       jobs=jobs, events=[(ADDED, -900)], **fake)
    return line, clock.now - T0, [(at - T0, args) for at, args in seen]


def reads_of(calls, run_id=None):
    """The times of the jobs reads, of one run or of any."""
    return [at for at, args in calls if jobs_read(args) is not None and run_id in (None, jobs_read(args))]


def job_line(job=DEAD_JOB, step=DEAD_STEP, start=-660, took=741):
    import local_time
    since = local_time.central_hhmm(datetime.fromtimestamp(T0 + start, timezone.utc))
    return "Job: %s (160826038100). CI step: %s, since %s. It took %d s in the last green run that ran it." % (
        job, step, since, took)


def own_wake(job=None):
    return "\n".join([
        "PR 4399 is stuck in the merge queue: run %d waits for one job, and that job looks dead." % HELD_ID,
        job or job_line(),
        "1. Cancel the run: " + CANCEL_LINE,
        "2. When the run has ended, queue it again: run merge 4399 --confirm --head " + SHA,
        "This watch has ended. If you do not cancel, set one check-in for PR 4399."])


def cancel_verdict(jobs, at):
    """The run-cancel guard's answer on these jobs, `at` seconds into the watch: None when it allows the cancel."""
    import guard_run_cancel
    import local_time
    now = datetime.fromtimestamp(T0 + at, timezone.utc)
    with mock.patch.object(local_time, "clock", lambda: now):
        return guard_run_cancel.verdict_of(str(HELD_ID), [job_as_of(j, at) for j in jobs], STUCK_REPO, TMP)


def case_queue_run_held_by_a_run_step_wakes_once():
    """The Dec 26 shape: all other jobs ended long ago and one `run:` step stands past its time in the newest green run
    that ran it plus HANG_SECONDS_DEFAULT. The watch wakes once, with the job, the step and both acts, from a jobs read of
    the held run made at that poll. The run-cancel guard allows the cancel on the same jobs. A held run with a failed job
    gives the cancel, names that job and says to fix it, and no re-queue line."""
    runs, jobs = stuck_world()
    line, spent, calls = stuck_watch(runs, jobs)
    check("dead run: step: the wake is the job, the step and both acts, exactly", line == own_wake(), "line=%r" % (line,))
    check("dead run: step: it wakes only after the step stood 741 + 600 s, within two poll gaps of that",
          681 <= spent <= 681 + 250, "ended at %r s, line=%r" % (spent, line))
    check("dead run: step: the last jobs read is of the held run, at the poll that wakes",
          reads_of(calls)[-1:] == [spent] and reads_of(calls, HELD_ID)[-1:] == [spent],
          "reads=%r ended=%r" % (reads_of(calls), spent))
    check("dead run: step: the run-cancel guard allows the cancel on these jobs",
          "looks dead" in (line or "") and cancel_verdict(jobs[HELD_ID], spent) is None, "line=%r" % (line,))
    runs, jobs = stuck_world(held=[done_job(101, "unit-red", conclusion="failure"), done_job(102), dead_job()])
    line, _, _ = stuck_watch(runs, jobs)
    check("dead run beside a failed job: the wake says the job looks dead and gives the cancel",
          "looks dead" in (line or "") and CANCEL_LINE in (line or ""), "line=%r" % (line,))
    check("dead run beside a failed job: the wake names the failed job and says to fix it",
          "unit-red" in (line or "") and re.search(r"\bfix", line or "", re.I) is not None, "line=%r" % (line,))
    check("dead run beside a failed job: no re-queue command",
          "looks dead" in (line or "") and "--confirm" not in line, "line=%r" % (line,))


def case_queue_run_held_by_a_uses_step_wakes_once():
    """The Dec 25 shape: the standing CI step is a `uses:` step. The job's name holds `#`, quotes and spaces, its later
    steps carry the start GitHub gives a step that never ran, and it is on the second page of the jobs list."""
    job, step = 'test (win "slow" #2)', "Run actions/checkout@v4"
    held = [done_job(101), dead_job(job, step, extra=[ci_step("Run tests # all", None), ci_step("Post job", None)])]
    runs, jobs = stuck_world(held=held, green=[reference(20, job, step)])
    line, _, _ = stuck_watch(runs, jobs, job_pages=1)
    check("dead uses: step on the second jobs page: the wake is the job, the step and both acts, exactly",
          line == own_wake(job_line(job, step, took=20)), "line=%r" % (line,))


def case_green_pr_behind_a_stuck_run_names_its_session():
    """The watched PR's own run is green and the run of the entry directly ahead is held by a dead job. The watch names
    that PR, its session and the run, and says not to cancel. The session is read from the `Session:` line or from a plain
    session link. No session, or a refused read of that PR, is said as such. The same session owning both PRs, or a PR two
    places behind, gets no stuck wake. A text that names another session and only links this one still wakes."""
    def watch(body, middle=False, held=None, cloud=None):
        runs = [queue_entry(HELD_ID, 4397, head=AHEAD_SHA, created=-700), queue_entry(1800, 3000, "success")]
        jobs = {HELD_ID: held or [done_job(101), dead_job()], 1800: reference(741), 2003: [done_job(10)]}
        base = AHEAD_SHA
        if middle:
            runs.append(queue_entry(2002, 4398, "success", head=MIDDLE_SHA, base=AHEAD_SHA))
            jobs[2002] = [done_job(9)]
            base = MIDDLE_SHA
        runs.append(queue_entry(2003, 4399, "success", head=OWN_SHA, base=base))
        return stuck_watch(runs, jobs, cloud=cloud, bodies={"4397": body})

    def ahead_reads(calls):
        return len([a for _, a in calls if len(a) > 1 and a[0] == "api" and a[1].endswith("/pulls/4397")])

    first = ("PR 4399 is green and waits behind PR 4397 in the merge queue: run %d of PR 4397 waits for one job, "
             "and that job looks dead." % HELD_ID)
    link = "https://claude.ai/code/session_abc123"
    mail = "Mail the session of PR 4397. Session: %s. Do not cancel its run." % link
    last = "This watch has ended: set one check-in for PR 4399."
    for label, body in (("Session: line", "Fix a thing.\n\nSession: %s\n" % link),
                        ("plain session link", "Made in %s today.\n" % link)):
        line, _, calls = watch(body)
        check("behind a dead run, %s: the wake names the PR ahead, its run, its job and its session" % label,
              line == "\n".join([first, job_line(), mail, last]), "line=%r" % (line,))
        check("behind a dead run, %s: one read of the PR ahead" % label, ahead_reads(calls) == 1,
              "reads=%d" % ahead_reads(calls))
    line, _, _ = watch("No session here.")
    check("behind a dead run, no session in the text: the wake says so",
          line == "\n".join([first, job_line(), "The text of PR 4397 names no session. Do not cancel its run.", last]),
          "line=%r" % (line,))
    line, _, _ = watch(None)
    lines = (line or "").split("\n")
    check("behind a dead run, the read of the PR ahead refused: the session is unknown, with the reason",
          len(lines) == 4 and lines[:2] == [first, job_line()] and lines[3] == last
          and lines[2].startswith("The session of PR 4397 is unknown: ") and "502" in lines[2]
          and lines[2].endswith("Do not cancel its run."), "line=%r" % (line,))
    line, _, _ = watch("Session: " + link, held=[done_job(101, "unit-red", conclusion="failure"), dead_job()])
    check("behind a dead run beside a failed job: the wake names the failed job and no re-queue command",
          "looks dead" in (line or "") and "unit-red" in line and "--confirm" not in line, "line=%r" % (line,))
    line, _, calls = watch("Session: " + link, cloud="abc123")
    check("behind a dead run this session owns: the PR ahead is read, and this watch stays quiet",
          ahead_reads(calls) >= 1 and "looks dead" not in (line or ""), "reads=%d line=%r" % (ahead_reads(calls), line))
    line, _, _ = watch("Session: %s\n\nAsked for by https://claude.ai/code/session_def456.\n" % link, cloud="def456")
    check("behind a dead run, the text names another session and links this one: the wake names that session",
          line == "\n".join([first, job_line(), mail, last]), "line=%r" % (line,))
    line, _, _ = watch("Session: " + link, middle=True)
    check("two places behind a dead run: no stuck wake",
          "still queued at the deadline" in (line or "") and "looks dead" not in line, "line=%r" % (line,))


def check_quiet(label, line, calls, merged=False):
    """A control: the watch read the held run's jobs, and woke for no stuck job."""
    check("%s: the watch read the held run's jobs" % label, reads_of(calls, HELD_ID) != [], "line=%r" % (line,))
    start = "PR 4399 merged as " if merged else "PR 4399 still queued at the deadline"
    check("%s: no stuck wake" % label, (line or "").startswith(start) and "looks dead" not in line, "line=%r" % (line,))


def case_queue_run_with_more_than_one_job_to_wait_for_wakes_nobody():
    """Exactly one job must be unfinished, in progress, beside a completed one: two jobs in progress (also with the
    second on the second jobs page), one in progress and one queued, and a run with a single job wake nobody."""
    second = dead_job("test (macos)", job_id=7001)
    queued = queue_job(7002, "test (macos)", [], queued=True)
    green = [reference(741) + reference(741, job="test (macos)")]
    for label, held, pages in (("two jobs in progress", [done_job(101), dead_job(), second], 100),
                               ("the second unfinished job on page 2", [done_job(101), dead_job(), second], 2),
                               ("one in progress, one queued", [done_job(101), dead_job(), queued], 100),
                               ("a run with one job", [dead_job()], 100)):
        runs, jobs = stuck_world(held=held, green=green)
        line, _, calls = stuck_watch(runs, jobs, job_pages=pages)
        check_quiet(label, line, calls)


def case_queue_run_where_something_moved_in_the_window_wakes_nobody():
    """Nothing may have moved for HANG_SECONDS_DEFAULT: the last job ended a CI step, or another job ended, 100 s before
    the watch began, while an older step stands far past its reference. The run ends at 400 s, inside the window."""
    moved = queue_job(160826038100, DEAD_JOB, [ci_step(DEAD_STEP, -900, 400), ci_step("Beside it", -200, -100)], end=400)
    stale = queue_job(160826038100, DEAD_JOB, [ci_step(DEAD_STEP, -900, 400)], end=400)
    for label, held in (("the last job ended a step inside the window", [done_job(101), moved]),
                        ("another job ended inside the window", [done_job(101, end=-100), stale])):
        runs, jobs = stuck_world(held=held, green=[reference(10)])
        line, _, calls = stuck_watch(runs, jobs, ends_at={HELD_ID: 400}, merged_at=450)
        check_quiet(label, line, calls, merged=True)


def case_queue_run_whose_step_is_within_its_green_time_wakes_nobody():
    """Each standing step must have stood longer than its green time plus HANG_SECONDS_DEFAULT. A step that stands 2300 s
    with a green time of 1832 s wakes nobody, though the newest green run skipped it (a skipped step is no reference).
    Of two steps standing side by side, one past its reference and one not, neither wakes."""
    held = queue_job(160826038100, DEAD_JOB, [ci_step(DEAD_STEP, -700, 1600)], end=1600)
    runs, jobs = stuck_world(held=[done_job(101), held], green=[reference(0, conclusion="skipped"), reference(1832)])
    line, _, calls = stuck_watch(runs, jobs, ends_at={HELD_ID: 1600}, merged_at=1650)
    check_quiet("2300 s step, green 1832 s, newest green run skipped it", line, calls, merged=True)
    held = queue_job(160826038100, DEAD_JOB, [ci_step(DEAD_STEP, -700), ci_step("Long one", -700)])
    both = queue_job(7, DEAD_JOB, [ci_step(DEAD_STEP, -20000, -19990), ci_step("Long one", -20000, -14000)], end=-14000)
    runs, jobs = stuck_world(held=[done_job(101), held], green=[[both]])
    line, _, calls = stuck_watch(runs, jobs)
    check_quiet("two steps side by side, one within its green time", line, calls)


def case_queue_run_with_no_reference_says_unknown_at_the_deadline():
    """No green run holds the standing step (a failed step of a green job is none): no wake, and the deadline line says
    why. With more green runs than the watch can read by the deadline, the line gives how many it read of how many. A
    standing step with no reference that then ends does not hold the search: a later step that hangs still wakes."""
    runs, jobs = stuck_world(green=[reference(741, step="Another step"), reference(741, conclusion="failure"),
                                    reference(741, job="another job")])
    line, spent, _ = stuck_watch(runs, jobs)
    check("no reference in any green run: the deadline line names the step and the job",
          line == UNKNOWN_AT_DEADLINE + "no green queue run in the list ran CI step %s of job %s" % (DEAD_STEP, DEAD_JOB)
          and spent >= WATCH_BUDGET, "line=%r spent=%r" % (line, spent))
    runs, jobs = stuck_world(green=[[done_job(8, end=-5500)]] * 60)
    line, _, calls = stuck_watch(runs, jobs)
    read = len({jobs_read(a) for _, a in calls if jobs_read(a) not in (None, HELD_ID)})
    check("search unfinished at the deadline: the line gives the count read, and claims no read it did not make",
          0 < read < 60 and (line or "").startswith(UNKNOWN_AT_DEADLINE) and "%d of 60" % read in line
          and "no green queue run in the list ran" not in line, "line=%r read=%d" % (line, read))
    held = queue_job(160826038100, DEAD_JOB, [ci_step("New step", -700, 200), ci_step(DEAD_STEP, 200)])
    runs, jobs = stuck_world(held=[done_job(101), held], green=[reference(10)] + [[done_job(8, end=-5500)]] * 60)
    line, spent, _ = stuck_watch(runs, jobs)
    check("the step with no reference ends and a later step hangs: the watch reads the held run again and wakes",
          line == own_wake(job_line(start=200, took=10)), "line=%r spent=%r" % (line, spent))


def case_unread_jobs_say_unknown_at_the_deadline():
    """A jobs read that is refused, is no JSON or has the wrong shape, and a refused read of a green run: no wake, the read
    is tried again, and the deadline line says unknown with the reason. A green run that is refused at every read does not
    hold the search: the reference in an older green run is still read."""
    for label, run_id, bad, why_holds in (
            ("held run refused", HELD_ID, (1, "", "HTTP 502: Bad Gateway"), "502"),
            ("held run not JSON", HELD_ID, (0, "<html>no</html>\n", ""), "JSON"),
            ("held run of the wrong shape", HELD_ID, (0, '{"message": "no"}\n', ""), ""),
            ("green run refused", 1900, (1, "", "HTTP 502: Bad Gateway"), "502")):
        runs, jobs = stuck_world(green=[reference(741)])
        jobs[run_id] = bad
        line, spent, calls = stuck_watch(runs, jobs)
        check("jobs read, %s: the deadline line says unknown, with the reason" % label,
              (line or "").startswith(UNKNOWN_AT_DEADLINE) and len(line) > len(UNKNOWN_AT_DEADLINE) and why_holds in line
              and spent >= WATCH_BUDGET, "line=%r spent=%r" % (line, spent))
        check("jobs read, %s: it is tried again" % label, len(reads_of(calls, run_id)) > 1,
              "reads=%r" % (reads_of(calls, run_id),))
    runs, jobs = stuck_world(green=[reference(741), reference(741)])
    jobs[1900] = (1, "", "HTTP 502: Bad Gateway")
    line, _, calls = stuck_watch(runs, jobs)
    check("newest green run refused at every read: the older one gives the reference and the watch wakes",
          line == own_wake(), "line=%r reads=%d" % (line, len(reads_of(calls, 1900))))


def case_queue_run_jobs_reads_cost():
    """The cost: at most one jobs read per poll, none before the held run is 600 s old, at most about one each 600 s while
    two jobs are unfinished, no child process, and no file but the lock."""
    runs, jobs = stuck_world(held=[done_job(101), dead_job(), dead_job("test (macos)", job_id=7001)])
    runs[0]["createdAt"] = fake_time_text(-100)
    lock_dir = tempfile.mkdtemp(prefix="queue-lock-", dir=TMP)
    before = cost_probe.snapshot(lock_dir)
    with cost_probe.children() as log, session_env():
        _, _, _, seen, _ = watch_merge_on_fakes([pr(4399)], runs, MERGE_QUEUE_RULES, WATCH_BUDGET, lock_dir,
                                                jobs=jobs, events=[(ADDED, -900)])
    wrote = cost_probe.written(before, cost_probe.snapshot(lock_dir))
    reads = reads_of([(at - T0, a) for at, a in seen])
    check("jobs cost, two unfinished jobs: read, and first only when the run is 600 s old",
          reads != [] and reads[0] >= 500, "reads=%r" % (reads,))
    check("jobs cost, two unfinished jobs: at most 6 reads in the watch, one per poll",
          0 < len(reads) <= 6 and len(set(reads)) == len(reads), "reads=%r" % (reads,))
    check("jobs cost: no child process and at most the one lock file", reads != [] and log.argvs == [] and len(wrote) <= 1,
          "reads=%r argvs=%r wrote=%r" % (reads, log.argvs, wrote))
    runs, jobs = stuck_world()
    _, _, calls = stuck_watch(runs, jobs)
    reads = reads_of(calls)
    check("jobs cost, a dead job: at most one jobs read per poll", reads != [] and len(set(reads)) == len(reads),
          "reads=%r" % (reads,))


def case_failed_rules_read_stays_silent_for_an_open_pr_and_a_merged_pr_keeps_today_s_watch():
    """The base's rules read is refused with HTTP 502. An OPEN PR stays silent, as on main: no `unknown` wake. A MERGED PR
    keeps today's watch: the merge tool judges its push run, and a green verdict wakes once with the green line (exit 2)."""
    env = verdict_env("unused", "unused")
    res = run_hook(bash(MERGE_CMD), fixture([pr(4399)], [], rules_error=True), extra=env, launcher=VERDICT_LAUNCHER)
    expect_silent("queued PR, failed rules read, PR open", res)
    env = verdict_env(merge_tool_outcome("RUN_GREEN"), merge_line(merge_tool_outcome("RUN_GREEN")))
    res = run_hook(bash(MERGE_CMD), fixture([MERGED_PR], [PUSH_GREEN], rules_error=True),
                   extra=env, launcher=VERDICT_LAUNCHER)
    expect_main_run_wake("merged PR, failed rules read, green push run", res, merge_tool_outcome("RUN_GREEN"))
    check("merged PR, failed rules read: the merge tool judges the push run, as today",
          len(verdict_calls(env)) == 1, why(res))


def case_merge_watch_that_ends_green_costs_one_pr_read_and_its_status_reads():
    """The cost of a merge watch that ends green (rule outcomes-mechanize-rules, record: one REST read of the PR; one
    status read of the push run, which completes at its first read so no pause runs; at most one judged run read; no run
    watch; no job-log read; at most two run lists; one merge-tool verdict). The merge tool's own reads are pinned by
    its MainRunVerdict tests, not here."""
    env = verdict_env(merge_tool_outcome("RUN_GREEN"), merge_line(merge_tool_outcome("RUN_GREEN")))
    res = run_hook(bash(MERGE_CMD), fixture([MERGED_PR], [PUSH_GREEN]), extra=env, launcher=VERDICT_LAUNCHER)
    check("merge watch, green: one REST read of the PR", len(pr_reads(res, 4399)) == 1, why(res))
    check("merge watch, green: one status read of the push run", watched(res) == ["930"], why(res))
    check("merge watch, green: at most two run views (the status read and one judged read)",
          count(res, "run", "view") <= 2, why(res))
    check("merge watch, green: no run watch, no job-log read", run_watches(res) == [] and log_reads(res) == [], why(res))
    check("merge watch, green: at most two run lists", count(res, "run", "list") <= 2, why(res))
    check("merge watch, green: one merge-tool verdict", len(verdict_calls(env)) == 1, why(res))


def case_one_watcher_per_merge_sha():
    """A live push watch on a merge commit holds that sha: a second merge watch on the same sha exits at once, and a
    killed or finished watch releases it. The handshake is the holder's first status read, which pings the port. The
    same pattern as case_one_watcher_per_pr, keyed by the merge commit's sha."""
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    srv.settimeout(20)
    proc, lock = None, None
    holder_env = verdict_env(merge_tool_outcome("RUN_GREEN"), merge_line(merge_tool_outcome("RUN_GREEN")))
    try:
        proc, lock = start_watcher(bash(MERGE_CMD), fixture([MERGED_PR], [PUSH_HOLD]), launcher=VERDICT_LAUNCHER,
                                   extra=dict(holder_env, GH_STUB_READY_PORT=str(srv.getsockname()[1])))
        try:
            conn, _ = srv.accept()
            conn.close()
            reached = True
        except OSError:
            reached = False
        check("first merge watch reached its first status read (handshake within 20 s)", reached,
              "no connection from the stub")
        if reached:
            second = run_hook(bash(MERGE_CMD), fixture([MERGED_PR], [PUSH_GREEN]), lock=lock,
                              launcher=VERDICT_LAUNCHER, extra=verdict_env("unused", "unused"))
            check("second merge watch on the same sha: exit 0, no output",
                  second.rc == 0 and not second.hung and second.lines == [], why(second))
            check("second merge watch on the same sha: no status read, exits at once",
                  watched(second) == [] and run_watches(second) == [] and second.elapsed < 5, why(second))
    finally:
        if proc is not None:
            proc.kill()
            proc.wait()
        srv.close()
    after = run_hook(bash(MERGE_CMD), fixture([MERGED_PR], [PUSH_GREEN]), lock=lock, launcher=VERDICT_LAUNCHER,
                     extra=verdict_env(merge_tool_outcome("RUN_GREEN"), merge_line(merge_tool_outcome("RUN_GREEN"))))
    check("merge watch after the holder was killed (its lock is released): status read of the push run",
          watched(after) == ["930"], why(after))


# The rate-limit reads (decision ci-wait-reads-run-status). The values are written here, not read from the hook: a name
# missing from the hook fails a case, not a crash.
RATE_PRIMARY = "gh: API rate limit exceeded for user ID 1234. (HTTP 403)"
RATE_SECONDARY = "gh: You have exceeded a secondary rate limit. Please wait a few minutes before you try again. (HTTP 403)"


def rate_line(text):
    """The merge tool's verdict line for a main-run read that a rate limit refused: main_run_verdict collapses the refusal's
    whitespace and ends the line with UNKNOWN_CITE, after the outcome word. Both are read from the merge tool by name.
    None when the tool does not load."""
    import guard_merge
    merge = guard_merge.merge_module()
    if merge is None:
        return None
    return "main run %s: %s. %s %s" % (SHA9, merge.RUN_UNKNOWN, " ".join(text.split()), merge.UNKNOWN_CITE)



def pr_read_times(calls):
    """The times of each REST read of PR 12 in a fake-gh call log, relative to the clock's start."""
    return [t - T0 for t, a in calls if a[:1] == ["api"] and len(a) > 1 and a[1].endswith("/pulls/12")]


def pr_read_schedule(mod, deadline=WATCH_BUDGET):
    """The times, from the clock's start, of the PR reads a watch that never ends early makes: one at launch, then one
    after each `pauses` gap, and one at the deadline. The most reads a background ready call on a draft can make."""
    gaps = mod.pauses()
    times, t = [0.0], 0.0
    while t < deadline:
        t = min(t + next(gaps), deadline)
        times.append(t)
    return times


def main_on_fakes(payload, pr_at, runs=(), budget=WATCH_BUDGET, rate_limited_reads=0):
    """Run the hook's main() in process, as one hook call, on the fake clock and the fake gh. payload: the hook's stdin
    without its cwd (a checkout with its workflows is given). pr_at(n): the PR that REST read n of PR 12 finds, n counting
    every read from 1, the failed ones too. rate_limited_reads: the first that many reads of PR 12 fail with the primary
    rate-limit text. runs: the fixture runs, as runs_gh reads them. budget: seconds from the clock's start to the deadline.
    -> (exit code, the lines the hook emitted, clock, gh calls [(time, args)])."""
    mod = ci_wake_module()
    clock, calls, emitted, reads = FakeTime(), [], [], [0]

    def route(args):
        if args[:1] == ["workflow"]:
            return 0, json.dumps([{"id": 1, "state": "active"}]) + "\n", ""   # no_workflows reads only that the list is not empty
        if args[:1] == ["api"] and len(args) > 1 and args[1].endswith("/pulls/12"):
            reads[0] += 1
            if reads[0] <= rate_limited_reads:
                return 1, "", RATE_PRIMARY
            return 0, json.dumps(GH.rest_pr(pr_at(reads[0]))) + "\n", ""
        return None

    def fake_emit(lines):
        got = [x for x in lines if x]
        emitted.extend(got)
        return 2 if got else 0

    fake_gh = runs_gh(list(runs), clock, calls, routes=route)
    fake_shutil = types.SimpleNamespace(which=lambda name, *a, **kw: None)
    env = dict(home_env(), CI_WAKE_DEADLINE=str(budget), CI_WAKE_LOCK_DIR=tempfile.mkdtemp(prefix="main-lock-", dir=TMP))
    text = json.dumps(dict(payload, cwd=checkout_folder(CHECKOUT_DEFINES)))
    with mock.patch.object(mod, "time", clock), mock.patch.object(mod, "gh", fake_gh), \
            mock.patch.object(mod, "shutil", fake_shutil), mock.patch.object(mod, "emit", fake_emit), \
            mock.patch.object(sys, "stdin", io.StringIO(text)), mock.patch.dict(os.environ, env):
        code = mod.main()
    return code, emitted, clock, calls


def case_watch_run_rate_limited_reads_keep_going_to_the_deadline():
    """Every status read fails with the primary rate-limit text. A rate-limited read does not end the wait: the watch keeps
    reading on the pauses schedule until a read works or the deadline passes. At the deadline it is Unknown, and its reason
    names the rate limit. Reads stay 30 s or more apart, and none falls at or past the deadline."""
    label = "watch_run, every status read rate limited (primary text)"
    mod, raised, clock, calls, direct = watch_run_on_fakes([(1, "", RATE_PRIMARY)], 3600)
    times, detail = read_times(calls), watch_detail(raised, clock, calls, direct)
    check("%s: ends in Unknown, and the reason names the rate limit" % label,
          isinstance(raised, mod.Unknown) and "rate limit" in str(raised), detail)
    check("%s: keeps reading past the second read" % label, len(times) > 2, detail)
    check("%s: the clock ends at the deadline, where the last pause ends" % label, clock.now == T0 + 3600, detail)
    check("%s: reads stay 30 s or more apart" % label, spaced(times), detail)
    check("%s: no read at or past the deadline" % label, all(t < T0 + 3600 for t in times), detail)


def case_watch_run_secondary_rate_limit_then_a_good_read_completes():
    """Three status reads fail with the secondary rate-limit text, then one reads completed. The wait does not end at the
    first failure: the watch returns with no Unknown after four status reads of run 7 and no other gh call."""
    label = "watch_run, three secondary rate-limit reads, then completed"
    replies = [(1, "", RATE_SECONDARY)] * 3 + [status_reply("completed")]
    mod, raised, clock, calls, direct = watch_run_on_fakes(replies, 3600)
    detail = watch_detail(raised, clock, calls, direct)
    check("%s: returns, no Unknown" % label, raised is None, detail)
    check("%s: four status reads of run 7, and no other gh call" % label, only_polls(calls, 4), detail)


def case_foreground_ready_rate_limited_pr_read_keeps_reading_then_green():
    """A foreground `gh pr ready 12` whose first two PR reads fail with the primary rate limit. The watch keeps reading the
    PR until a read works (the third, which reads ready), then watches the head: the line is green on sha7."""
    code, emitted, clock, calls = main_on_fakes(bash("gh pr ready 12"), lambda n: pr(12, draft=(n < 3)), runs=[GREEN],
                                                rate_limited_reads=2)
    label = "gh pr ready 12, PR reads rate limited twice"
    check("%s: exit 2, the green CI line on sha7" % label,
          code == 2 and bool(emitted) and emitted[0].startswith("CI green on %s" % SHA7), "code=%r lines=%r" % (code, emitted))
    check("%s: the PR is read three times" % label, len(pr_read_times(calls)) == 3,
          "reads=%r" % pr_read_times(calls))


def case_background_ready_on_a_draft_reads_the_pr_to_the_deadline_then_ends_silent():
    """A backgrounded `gh pr ready 12` on a PR that stays draft: the watch re-reads the PR on the pauses schedule until the
    watch's own deadline, then ends silent. Its reads are the schedule (pr_read_schedule), and it reads no run."""
    label = "background gh pr ready 12, PR stays draft"
    code, emitted, clock, calls = main_on_fakes(bash("gh pr ready 12", background=True), lambda n: pr(12, draft=True),
                                                runs=[GREEN])
    reads, schedule = pr_read_times(calls), pr_read_schedule(ci_wake_module())
    check("%s: exit 0, no output" % label, code == 0 and emitted == [], "code=%r lines=%r" % (code, emitted))
    check("%s: the PR is read at each schedule time, to the deadline" % label, reads == schedule,
          "reads=%r schedule=%r" % (reads, schedule))
    check("%s: the watch ends at the deadline, %d s after its start" % (label, WATCH_BUDGET),
          clock.now == T0 + WATCH_BUDGET, "ended at %r s" % (clock.now - T0))
    check("%s: no run is read" % label, not any(a[:1] == ["run"] for _, a in calls),
          "calls=%r" % [a for _, a in calls])


def case_background_ready_that_reads_ready_after_600_s_is_watched():
    """A backgrounded `gh pr ready 12` on a PR that reads draft until its first read at or after 1300 s, then ready. The
    wait does not end at 600 s: the watch reads the PR ready, watches the head, and wakes the green CI line on sha7."""
    schedule = pr_read_schedule(ci_wake_module())
    ready_read = next(n for n, t in enumerate(schedule, 1) if t >= 1300)
    label = "background gh pr ready 12, PR ready at read %d (%d s)" % (ready_read, schedule[ready_read - 1])
    code, emitted, clock, calls = main_on_fakes(bash("gh pr ready 12", background=True),
                                                lambda n: pr(12, draft=(n < ready_read)), runs=[GREEN])
    check("%s: exit 2, the green CI line on sha7" % label,
          code == 2 and bool(emitted) and emitted[0].startswith("CI green on %s" % SHA7), "code=%r lines=%r" % (code, emitted))


def case_background_ready_watches_the_head_once_the_pr_reads_ready():
    """A backgrounded `gh pr ready 12` on a PR that reads draft at its first two reads: the watch re-reads the PR on the
    pauses schedule until its third read, which reads ready, then watches the head. Run 901 is green, so the line is the
    green CI line on sha7, and run 901 is the only run read."""
    label = "background gh pr ready 12, PR ready at its third read"
    res = run_hook(bash("gh pr ready 12", background=True), fixture([dict(pr(12, draft=True), turns_ready_at_read=3)], [GREEN]),
                   launcher=FAST_SLEEP_LAUNCHER)
    check("%s: exit 2, the green CI line on sha7" % label,
          res.rc == 2 and not res.hung and first_line(res).startswith("CI green on %s" % SHA7), why(res))
    check("%s: the PR is read three times" % label, len(pr_reads(res, 12)) == 3, why(res))
    check("%s: run 901 is the only run watched" % label, watched(res) == [str(GREEN["databaseId"])], why(res))


def case_background_ready_ends_silent_when_the_pr_closes():
    """A backgrounded `gh pr ready 12` on a PR that is closed at its second read: the watch ends silent at that read, with
    no run listed and no run watched. Two rows: a PR closed while still draft, and a PR that reads ready and closed at its
    second read (a closed PR that is not draft ends silent too)."""
    rows = [("background gh pr ready 12, PR closed at its second read, still draft",
             dict(pr(12, draft=True), closes_at_read=2)),
            ("background gh pr ready 12, PR ready and closed at its second read",
             dict(pr(12, draft=True), turns_ready_at_read=2, closes_at_read=2))]
    for label, fields in rows:
        res = run_hook(bash("gh pr ready 12", background=True), fixture([fields], [GREEN]), launcher=FAST_SLEEP_LAUNCHER)
        expect_silent(label, res)
        check("%s: the PR is read exactly twice" % label, len(pr_reads(res, 12)) == 2, why(res))
        check("%s: no run is listed or watched" % label, count(res, "run", "list") == 0 and watched(res) == [], why(res))


def case_ready_green_line_carries_the_head_and_stall_watch_reads_it():
    """The next step of a green line is a command the merge tool accepts: it carries the full head (`--head`, merge.py
    CONFIRM_NEEDS_HEAD). stall_watch reads the PR number and short sha back from that line, and still from the line with no
    head, which running sessions hold in their transcripts."""
    res = run_hook(bash("gh pr ready 12"), fixture(READY, [GREEN]))
    expect_verdict("gh pr ready 12 (green)", res, "green")
    check("gh pr ready 12 (green): the line ends with the next step, run merge 12 --confirm --head <full head>",
          first_line(res).endswith("; run merge 12 --confirm --head " + SHA), why(res))
    expect_watch("gh pr ready 12", res, ["901"])
    import stall_watch
    old = "CI green on %s: no failing jobs; run merge 12 --confirm" % SHA7
    for label, line in (("with no head", old), ("with --head", old + " --head " + SHA)):
        events = stall_watch.verdict_events(line)
        check("stall_watch reads PR 12 and the sha from the green line %s" % label,
              ("green", "12", SHA7) in events, "events=%r" % (events,))


def swept_run(label, payload, prs, runs, deadline=BG_DEADLINE, **extra):
    """Run the hook in a checkout folder of its own that the first `gh run list` removes. -> the result."""
    work = checkout_folder(CHECKOUT_DEFINES, prefix="swept-", git="dir")
    res = run_hook(dict(payload, cwd=work), fixture(prs, runs, sweep_at_list=work, **extra), launcher=FAST_SLEEP_LAUNCHER,
                   extra={"CI_WAKE_DEADLINE": deadline})
    check("%s: the folder was removed during the watch" % label, not os.path.exists(work), why(res))
    return res


def names_the_repo(call, slug="swlshiv/claude-settings"):
    """True when this gh call reaches `slug` by its own words, whatever folder it runs in."""
    if call[:1] == ["api"]:
        return any(a.startswith("repos/%s/" % slug) for a in call)
    return any(a in ("-R", "--repo") and call[i + 1:i + 2] == [slug] for i, a in enumerate(call))


def case_a_watch_goes_on_after_its_folder_is_removed():
    """A helper's worktree is swept while the watch waits (banchi: `gh run view failed: FileNotFoundError`). The head and
    the repo are known by then, so gh runs from a folder that stays, with the repo named: a green run wakes green with the
    next step, a red one red with its log line, and a queued PR still wakes on its merge. A draft-era run stays no result:
    the removed workflow files must not turn it green."""
    if sys.platform == "win32":
        SKIPPED.append("a removed folder: Windows keeps the folder a process runs in")
        return
    res = swept_run("swept, green run", bash("gh pr ready 12"), READY, [GREEN])
    expect_verdict("swept, green run", res, "green")
    check("swept, green run: the next step is still named, with the head",
          first_line(res).endswith("; run merge 12 --confirm --head " + SHA), why(res))
    lists = [i for i, c in enumerate(res.calls) if GH.strip_repo(c)[:2] == ["run", "list"]]
    after = res.calls[lists[0] + 1:] if lists else []
    check("swept, green run: every gh call after the removal names the repo",
          bool(after) and all(names_the_repo(c) for c in after), "after=%r" % (after[:4],))

    res = swept_run("swept, red run", bash("gh pr ready 12"), READY, [RED])
    expect_verdict("swept, red run", res, "red", names_in=("unit",))
    check("swept, red run: the failed job's log is still read, from the PR's repo",
          len(log_reads(res)) == 1 and names_the_repo(log_reads(res)[0]), "reads=%r" % (log_reads(res),))

    res = swept_run("swept, draft-era run only", bash("gh pr ready 12"), READY, [DRAFT_RAN], deadline=BG_CUT)
    check("swept, draft-era run only: unknown for no passed rollup job, never green",
          first_line(res) == "CI unknown on %s: no run with a passed rollup job yet" % SHA7, why(res))

    group = group_run(1301, 4399, None, [], status="in_progress")
    res = swept_run("swept, queued PR", bash(MERGE_CMD), [flip_pr(4399, 2)], [group], branch_rules=MERGE_QUEUE_RULES)
    check("swept, queued PR: the queue's merge still wakes, with the command and the head",
          first_line(res) == "PR 4399 merged as %s: run merge 4399 --confirm --head %s" % (SHA9, SHA), why(res))


def case_a_call_whose_folder_is_gone_never_reads_another_folders_repo():
    """The folder of a `gh pr ready 12` is gone before the first read. Only the folder could say which repo PR 12 is in, so
    the line is unknown: no read falls back to the repo of the folder the hook process runs in. Control: the same call
    that names its repo is watched."""
    gone = os.path.join(TMP, "swept-before-the-watch")
    res = run_hook(dict(bash("gh pr ready 12"), cwd=gone), fixture(READY, [GREEN], cwd_repo="swlshiv/claude-settings"))
    check("folder gone, no repo named: exit 2, one unknown line",
          res.rc == 2 and not res.hung and len(res.lines) == 1 and first_line(res).startswith("CI unknown on "), why(res))
    res = run_hook(dict(bash("gh pr ready 12 -R swlshiv/claude-settings"), cwd=gone), fixture(READY, [GREEN]))
    expect_verdict("folder gone, repo named (control)", res, "green")


def case_background_merge_ready_watches_the_head_then_says_the_next_step():
    """A backgrounded `merge 12 --ready` on a PR that reads draft at its first read and ready at its second: the watch
    re-reads the PR on the pauses schedule, then watches the head. Green wakes with the CI line and the next step, `run merge
    12 --confirm`, for a repo of the merge grant only: a PR of any other repo gets the plain green line."""
    label = "background merge 12 --ready, PR ready at its second read"
    moved = dict(pr(12, draft=True), turns_ready_at_read=2, head_before=OLD_PUSH_SHA, head_until_read=2)
    res = run_hook(bash("merge 12 --ready", background=True), fixture([moved], [GREEN]), launcher=FAST_SLEEP_LAUNCHER)
    check("%s: the next step carries the head that was watched, not the launch head" % label,
          first_line(res).endswith("; run merge 12 --confirm --head " + SHA), why(res))
    check("%s: exit 2, the green CI line on sha7 names the next step" % label,
          res.rc == 2 and not res.hung and first_line(res).startswith("CI green on %s" % SHA7)
          and first_line(res).count("run merge 12 --confirm") == 1, why(res))
    for repo, granted in (("compassdc/q_max", True), ("example-org/example-repo", False)):
        url = "https://github.com/%s/pull/12" % repo
        res = run_hook(bash("merge 12 --ready", background=True),
                       fixture([dict(pr(12, draft=True), url=url, turns_ready_at_read=2)], [GREEN]), launcher=FAST_SLEEP_LAUNCHER)
        line = first_line(res)
        check("%s: a PR of %s %s the next step" % (label, repo, "names" if granted else "does not name"),
              res.rc == 2 and not res.hung and line.startswith("CI green on %s" % SHA7)
              and ("run merge" in line) == granted, why(res))


def case_background_merge_confirm_waits_for_the_merge_then_judges_main():
    """A backgrounded `merge 4399 --confirm` on a base with no merge queue: the PR reads open at its first read and merged
    at its second. The watch waits for MERGED inside the window, then runs the merge watch: the merge tool judges the merge
    commit once, and a new break wakes with its verdict line."""
    new = merge_tool_outcome("RUN_NEW_BREAK")
    if new is None:
        check("merge tool loads for the new break word", False, "guard_merge.merge_module() is None")
        return
    label = "background merge 4399 --confirm, PR merged at its second read"
    env = verdict_env(new, merge_line(new), fast=True)
    res = run_hook(bash(MERGE_CMD, background=True), fixture([flip_pr(4399, 2)], [PUSH_RED]), extra=env,
                   launcher=VERDICT_LAUNCHER)
    expect_main_run_wake(label, res, new)
    check("%s: the merge tool judges the merge commit's sha, once" % label,
          len(verdict_calls(env)) == 1 and MERGE_SHA in verdict_calls(env)[0], why(res))


def case_background_ready_on_a_draft_holds_no_lock_then_the_foreground_ready_wakes_once():
    """A backgrounded `gh pr ready 12` on a draft holds no lock while it waits. The PR reads ready at 1300 s, and a foreground
    `gh pr ready 12` starts then: it takes the PR's lock and watches with its own budget. The background call finds that lock
    held when it reads ready, so it ends silent. The run is green at 3400 s, past the background call's deadline (3300 s), so
    only a watch with its own deadline wakes green. One wake in total."""
    label = "background ready on a draft, foreground ready at 1300 s, run green at 3400 s"
    lock_dir = tempfile.mkdtemp(prefix="ready-pair-lock-", dir=TMP)
    bg, fg, clock, probes = pair_on_fakes(
        "12", lambda t: pr(12, draft=t < 1300), lambda p: not p["isDraft"],
        lambda mod, folder, deadline: mod.watch_pr("12", "", folder, deadline, lock_dir, background=True),
        lambda mod, folder, deadline: mod.watch_pr("12", "", folder, deadline, lock_dir),
        lock_dir, [GREEN], ends_at={GREEN["databaseId"]: 3400})
    early = [held for t, held in probes if t < 1300]
    check("%s: no lock is held while the PR reads draft (%d sleeps)" % (label, len(early)),
          bool(early) and all(held == [] for held in early), "held=%r" % (early,))
    check("%s: the foreground call wakes the green CI line on sha7" % label,
          fg is not None and fg.startswith("CI green on %s" % SHA7), "background=%r foreground=%r" % (bg, fg))
    check("%s: the background call ends silent" % label, bg is None, "background=%r" % (bg,))
    check("%s: one wake in total" % label, [x is not None for x in (bg, fg)].count(True) == 1,
          "background=%r foreground=%r" % (bg, fg))
    check("%s: the foreground watch ran past the background deadline (%d s), on its own budget" % (label, WATCH_BUDGET),
          clock.now - T0 > WATCH_BUDGET, "ended at %r s" % (clock.now - T0))


def case_background_confirm_on_an_open_pr_holds_no_lock_then_the_foreground_confirm_wakes_once():
    """A backgrounded `merge 4399 --confirm` on a base with no merge queue holds no lock while its PR reads open: the merge
    commit's lock alone decides. The PR reads merged at 300 s, and a foreground confirm starts then: it takes the merge
    commit's lock and judges main. The background call finds that lock held, so it ends silent. One wake in total: the
    foreground call's main-run line. The merge tool's own reads are faked here (green)."""
    import guard_merge
    label = "background confirm on an open PR, foreground confirm once the PR reads merged (300 s)"
    merge = guard_merge.merge_module()
    if merge is None:
        check("%s: the merge tool loads" % label, False, "guard_merge.merge_module() is None")
        return
    lock_dir = tempfile.mkdtemp(prefix="confirm-pair-lock-", dir=TMP)
    green_line = "main run %s: green. (the merge tool's verdict, faked for this case)" % SHA9
    with mock.patch.object(merge, "main_run_ignored", lambda sha, cwd: (set(), None)), \
            mock.patch.object(merge, "main_run_judged", lambda sha, cwd, ignore=None: (merge.RUN_GREEN, green_line)):
        bg, fg, clock, probes = pair_on_fakes(
            "4399", lambda t: MERGED_PR if t >= 300 else pr(4399), lambda p: p["state"] == "MERGED",
            lambda mod, folder, deadline: mod.watch_merge("4399", "", folder, deadline, lock_dir, background=True),
            lambda mod, folder, deadline: mod.watch_merge("4399", "", folder, deadline, lock_dir),
            lock_dir, [PUSH_GREEN])
    open_probes = [held for t, held in probes if t < 300]
    check("%s: no lock is held while the PR reads open (%d sleeps)" % (label, len(open_probes)),
          bool(open_probes) and all(held == [] for held in open_probes), "held=%r" % (open_probes,))
    check("%s: the foreground call wakes the main-run line" % label, fg == green_line,
          "background=%r foreground=%r" % (bg, fg))
    check("%s: the background call ends silent" % label, bg is None, "background=%r" % (bg,))


REPO_SESSION, REPO_CLONE, REPO_TWIN = "o/session", "o/clone", "o/twin"
# The name of the folder gh runs in picks the repo it reads (folder_repos). "my clone" is a path with a space.
FOLDER_REPOS = {"session": REPO_SESSION, "clone": REPO_CLONE, "my clone": REPO_CLONE, "twin": REPO_TWIN}


CD_BASE = []   # the one folder tree of the cd cases, built at its first use: no case writes into it
TWIN_SHA = "a1" * 20   # the merge commit of the twin's merged pull request


def cd_base():
    """The base folder of the cd cases: the session's own folder, two clones, a clone below another folder, and a path
    with a space. Each is a checkout whose origin's main holds the merge config, which the merge watch reads."""
    if not CD_BASE:
        base = tempfile.mkdtemp(prefix="cd-", dir=TMP)
        for name in ("session", "clone", "my clone", "twin", "work/clone"):
            folder = os.path.join(base, *name.split("/"))
            os.makedirs(folder)
            write_checkout(folder, CHECKOUT_DEFINES)
            write_origin_main(folder, PAGES_MERGE_CONFIG)
        CD_BASE.append(base)
    return CD_BASE[0]


def folder_case(command, claim=None):
    """Run `command` (with {base} for cd_base) from the session folder. PR 12 is red in the session's repo and green in
    the clone's. The confirm cases' pull request is open in the session's and merged in the clone's and the twin's.
    PR 5 is green in the clone's
    and red in the twin's. So each wake names the folder gh read. `claim` is a claim line that the call printed.
    -> (the result, the fake verdict's env)."""
    base = cd_base()
    # {native} is that folder as the platform writes it, for a case that quotes it, so a backslash stays.
    command = command.replace("{native}", base)
    prs = [pr(12, sha=SHA_B, repo=REPO_SESSION), pr(12, repo=REPO_CLONE),
           pr(4399, repo=REPO_SESSION), pr(4399, repo=REPO_CLONE, merge_commit=MERGE_SHA),
           pr(4399, repo=REPO_TWIN, merge_commit=TWIN_SHA),
           pr(5, repo=REPO_CLONE), pr(5, sha=SHA_B, repo=REPO_TWIN)]
    runs = [in_repo(RED_B, REPO_SESSION), in_repo(GREEN, REPO_CLONE), in_repo(RED_B, REPO_TWIN),
            in_repo(PUSH_GREEN, REPO_CLONE), in_repo(dict(PUSH_GREEN, databaseId=934, headSha=TWIN_SHA), REPO_TWIN)]
    green = merge_tool_outcome("RUN_GREEN")
    env = verdict_env(green, merge_line(green))
    # Forward slashes in the command: Bash drops each unquoted backslash of a native Windows path. cwd stays native.
    payload = dict(bash(command.replace("{base}", base.replace(os.sep, "/"))), cwd=os.path.join(base, "session"))
    launcher = VERDICT_LAUNCHER if "4399" in command else None
    if claim:
        payload = dict(claim_payload(payload["tool_input"]["command"], claim), cwd=payload["cwd"])
        env, launcher = dict(env, CI_WAKE_DEADLINE=BG_DEADLINE), FAST_SLEEP_LAUNCHER
    res = run_hook(payload, fixture(prs, runs, folder_repos=FOLDER_REPOS), extra=env, launcher=launcher)
    return res, env


# A `cd` that `&&` joins to the call: the call runs only when that `cd` ran, so its folder is known.
AND_PREFIXES = (
    ("git fetch && cd", "git fetch && cd {base}/clone && "),
    ("mkdir && cd", "mkdir -p {base}/clone && cd {base}/clone && "),
    ("git fetch && cd && relative cd", "git fetch && cd {base}/work && cd clone && "),
)


def expect_two_folders(label, command, verdicts):
    """One wake for each of two calls: `verdicts` holds the (colour, sha7) that each call's folder gives."""
    res = folder_case(command)[0]
    vs = verdicts_of(res)
    check(label, res.rc == 2 and not res.hung and vs is not None and sorted((v[0], v[1]) for v in vs) == sorted(verdicts),
          why(res))


def case_the_watch_reads_the_folder_the_call_runs_in():
    """A `cd` ahead of a merge or ready call, and a merge call's own -C, name the folder the watch reads. A move that
    does not reach the call, or that cannot be told, leaves the session's folder."""
    ready_rows = (
        ("cd, then merge --ready", "cd {base}/clone && merge 12 --ready"),
        ("cd, then verdict merge --ready", "cd {base}/clone && verdict merge 12 --ready"),
        ("quoted cd to a path with a space, then merge --ready", 'cd "{base}/my clone" && merge 12 --ready'),
        ("cd, then gh pr ready", "cd {base}/clone && gh pr ready 12"),
        ("cd, then a relative merge -C", "cd {base}/work && merge -C clone 12 --ready"),
        ("quoted cd to a native path, then merge --ready", 'cd "{native}/clone" && merge 12 --ready'),
        ("cd and gh pr ready in a subshell", "(cd {base}/clone && gh pr ready 12)"),
        ("a case that closed, then cd on its own line", "case x in\n  y)\n    echo\n    ;;\nesac\ncd {base}/clone\nmerge 12 --ready"),
        ("a function body that closed, then cd on its own line", "go() {\n  echo\n}\ncd {base}/clone\nmerge 12 --ready"),
    )
    for name, command in ready_rows:
        expect_verdict("%s: the clone's folder is read" % name, folder_case(command)[0], "green")
    for name, command in (("cd, then merge --confirm", "cd {base}/clone && merge 4399 --confirm"),
                          ("merge -C, then --confirm", "merge -C {base}/clone 4399 --confirm")):
        expect_main_run_wake("%s: the clone's folder is read" % name, folder_case(command)[0],
                             merge_tool_outcome("RUN_GREEN"))

    for form, prefix in AND_PREFIXES:
        for call in ("merge 12 --ready", "gh pr ready 12"):
            expect_verdict("%s && %s: the clone's folder is read" % (form, call), folder_case(prefix + call)[0], "green")
        expect_main_run_wake("%s && merge --confirm: the clone's folder is read" % form,
                             folder_case(prefix + "merge 4399 --confirm")[0], merge_tool_outcome("RUN_GREEN"))
    for name, command in (
            ("a doubted cd, then a sure cd", "true && cd {base}/work; cd {base}/clone && merge 12 --ready"),
            ("cd after a lone &", "sleep 1 & cd {base}/clone && merge 12 --ready"),
            ("cd and merge --ready in a subshell", "(cd {base}/clone && merge 12 --ready)")):
        expect_verdict("%s: the clone's folder is read" % name, folder_case(command)[0], "green")
    expect_main_run_wake("cd and merge --confirm in a subshell: the clone's folder is read",
                         folder_case("(cd {base}/clone && merge 4399 --confirm)")[0], merge_tool_outcome("RUN_GREEN"))
    expect_verdict("merge --ready in a subshell with no cd: the session's folder is read",
                   folder_case("(merge 12 --ready)")[0], "red", sha7=SHA7_B)
    expect_two_folders("a merge --ready after a subshell's cd and call: each call reads its own folder",
                       "(cd {base}/clone && merge 5 --ready); merge 12 --ready", [("green", SHA7), ("red", SHA7_B)])
    expect_two_folders("two cds and two calls in one && chain: each call reads its own folder",
                       "cd {base}/clone && merge 12 --ready && cd {base}/twin && merge 5 --ready",
                       [("green", SHA7), ("red", SHA7_B)])

    res, _env = folder_case("cd {base}/clone && merge 5 --ready; cd {base}/twin && merge 5 --ready")
    vs = verdicts_of(res)
    check("merge 5 --ready in two folders: one wake per folder, the clone's green and the twin's red",
          res.rc == 2 and not res.hung and vs is not None
          and sorted((v[0], v[1]) for v in vs) == sorted([("green", SHA7), ("red", SHA7_B)]), why(res))
    res, env = folder_case("merge -C {base}/clone 4399 --confirm; merge -C {base}/twin 4399 --confirm")
    judged = sorted(word for call in verdict_calls(env) for word in call if word in (MERGE_SHA, TWIN_SHA))
    check("merge 4399 --confirm in two folders: the merge tool judges each folder's merge commit, once",
          res.rc == 2 and not res.hung and judged == sorted([MERGE_SHA, TWIN_SHA]), "judged=%r %s" % (judged, why(res)))

    # Controls: the session's folder is read, so PR 12 is red.
    session_rows = (
        ("no cd", "merge 12 --ready"),
        ("cd after the call", "merge 12 --ready; cd {base}/clone"),
        ("cd in a subshell", "(cd {base}/clone); merge 12 --ready"),
        ("cd in a pipe", "cd {base}/clone | cat; merge 12 --ready"),
        ("cd to an unset variable", 'cd "$CI_WAKE_UNSET" && merge 12 --ready'),
        ("cd that may not have run", "false && cd {base}/clone; merge 12 --ready"),
        ("cd after ||", "true || cd {base}/clone && merge 12 --ready"),
        ("|| after a cd that && joins", "git fetch && cd {base}/clone || merge 12 --ready"),
        ("& after a cd that && joins", "git fetch && cd {base}/clone & merge 12 --ready"),
        ("cd inside an if", "if x; then cd {base}/clone; fi; merge 12 --ready"),
        ("cd in a case arm on its own line", "case x in\n  y)\n    cd {base}/clone\n    ;;\nesac\nmerge 12 --ready"),
        ("cd in the body of a function that nothing calls", "go() {\n  cd {base}/clone\n}\nmerge 12 --ready"),
        ("cd in the body of a `function` that nothing calls", "function go {\n  cd {base}/clone\n}\nmerge 12 --ready"),
        ("cd to a folder that does not exist", "cd {base}/gone; merge 12 --ready"),
        ("quoted cd", 'echo "cd {base}/clone" && merge 12 --ready'),
        ("cd in a heredoc body", "cat <<'EOF'\ncd {base}/clone\nEOF\nmerge 12 --ready"),
        ("no cd, gh pr ready", "gh pr ready 12"),
        ("cd, then gh pr ready -R: the flag wins", "cd {base}/clone && gh pr ready 12 -R " + REPO_SESSION),
    )
    for name, command in session_rows:
        expect_verdict("%s: the session's folder is read" % name, folder_case(command)[0], "red", sha7=SHA7_B)

    # In a `$( )` the closing paren ends the flag's word. No watch and the clone's folder are both right; the session's is not.
    res = folder_case("x=$(cd {base}/clone && merge 12 --ready)")[0]
    vs = verdicts_of(res)
    check("cd and merge --ready in a command substitution: the session's folder is not read",
          not res.hung and vs is not None and all((v[0], v[1]) == ("green", SHA7) for v in vs), why(res))


def case_merge_dash_c_resolves_its_value_as_a_cd_does():
    """Git Bash names a Windows folder /c/...: guard_core.shell_abs reads it for a `cd`, and so for a `merge -C` value.
    The stand-in resolves one such name to the clone, so the case runs on each platform."""
    import guard_core
    base = cd_base()
    session, clone = os.path.join(base, "session"), os.path.join(base, "clone")
    real = guard_core.shell_abs
    with mock.patch.object(guard_core, "shell_abs", lambda path, at: clone if path == "/c/there" else real(path, at)):
        found = ci_wake_module().merge_ready_calls("merge -C /c/there 12 --ready", session)
    check("merge -C /c/there --ready: the watch reads the folder that a cd to it names", found == [("12", clone)],
          "found=%r want the folder %r" % (found, clone))


# Two threads of one process reach each of the fake verdict's three logs together. The open of an append is replaced by
# the one Windows makes: a seek to the end, then a write, as two steps (no O_APPEND). The first writer waits for the
# second between the two, at most 1 s, so a second writer that is not held out seeks to the same end.
TWO_WRITERS_SRC = r"""
import builtins, os, threading, time
import guard_merge
merge = guard_merge.merge_module()
merge.load_config.__globals__["_real_load_config"] = lambda *args, **kwargs: None   # only the log line is under test
logs = ("MAIN_VERDICT_LOG", "MAIN_VERDICT_SLEEPS", "MAIN_VERDICT_CONFIG_LOG")
meet = {os.environ[name]: threading.Barrier(2) for name in logs}
_open = builtins.open

class SeekThenWrite:
    def __init__(self, path):
        self.barrier, self.fd = meet[path], os.open(path, os.O_WRONLY | os.O_CREAT)
    def fileno(self):
        return self.fd
    def write(self, text):
        os.lseek(self.fd, 0, os.SEEK_END)
        try:
            self.barrier.wait(1)
        except threading.BrokenBarrierError:
            pass
        os.write(self.fd, text.encode("utf-8"))
    def flush(self):
        pass
    def __enter__(self):
        return self
    def __exit__(self, *exc):
        os.close(self.fd)

def windows_open(path, mode="r", *args, **kwargs):
    return SeekThenWrite(path) if mode == "a" and path in meet else _open(path, mode, *args, **kwargs)

builtins.open = windows_open

def work():
    merge._mr.main_run_verdict(None, "sha")
    time.sleep(0)
    merge.load_config()

threads = [threading.Thread(target=work) for _ in range(2)]
for t in threads:
    t.start()
for t in threads:
    t.join()
"""


def case_the_fake_verdicts_logs_keep_both_lines_of_two_threads():
    """A watch of two merges runs two threads in one process (ci_wake.main). Each log of the fake verdict keeps the line
    of each, where an append is a seek and then a write (Windows)."""
    folder = tempfile.mkdtemp(prefix="writers-", dir=TMP)
    script = os.path.join(folder, "two_writers.py")
    with open(script, "w", encoding="utf-8") as f:
        f.write(TWO_WRITERS_SRC)
    env = verdict_env(merge_tool_outcome("RUN_GREEN"), "line")
    child = subprocess.run([PY, VERDICT_LAUNCHER, script], cwd=folder, capture_output=True, text=True,
                           env=dict(os.environ, PYTHONPATH=os.path.dirname(MODULE), **env))

    def lines(name):
        path = env[name]
        return len([x for x in read_text(path).splitlines() if x.strip()]) if os.path.isfile(path) else 0

    for label, name in (("call", "MAIN_VERDICT_LOG"), ("sleep", "MAIN_VERDICT_SLEEPS"),
                        ("config read", "MAIN_VERDICT_CONFIG_LOG")):
        check("fake verdict, two threads: the %s log keeps both lines" % label,
              child.returncode == 0 and lines(name) == 2,
              "lines=%d rc=%d err=%r" % (lines(name), child.returncode, child.stderr[-300:]))


def case_names():
    return sorted(name for name, value in globals().items() if name.startswith("case_") and callable(value))


def main(args=()):
    """Every case, or only the `case_` functions that `args` names. `--list` prints the names and runs none."""
    if list(args) == ["--list"]:
        print("\n".join(case_names()))
        return 0
    unknown = [name for name in args if name not in case_names()]
    if unknown:
        print("unknown case name, so nothing ran: %s (--list prints the names)" % ", ".join(unknown))
        return 2
    hook_exists = os.path.isfile(MODULE)
    check("module under test exists (missing module = red for this reason)", hook_exists, MODULE)
    if args:
        for name in args:
            globals()[name]()
        return finish()

    # Watch starts: only gh pr ready.
    case_ready_green_line_carries_the_head_and_stall_watch_reads_it()

    res = run_hook(powershell("gh pr ready 12"), fixture(READY, [GREEN]))
    expect_verdict("PowerShell tool, gh pr ready 12 (green)", res, "green")
    expect_watch("PowerShell tool, gh pr ready 12", res, ["901"])

    # The cloud's ready route (ci-wake-mcp-ready): an MCP update with draft false starts a watch; one
    # with no draft field, or draft true, starts none.
    case_mcp_ready_call_starts_the_watch()
    case_mcp_update_that_does_not_mark_ready_starts_nothing()
    case_push_to_an_open_draft_pr_watches_the_pushed_head()
    case_push_to_a_draft_pr_watches_the_pushed_head_not_the_prs_old_one()
    case_rejected_push_of_a_draft_pr_branch_starts_no_watch()
    case_gh_pr_create_draft_watches_the_pr_its_output_names()
    case_push_then_create_draft_in_one_command_watches_the_pr_once()
    case_mcp_create_draft_true_watches_the_pr_and_names_its_repo()
    case_push_with_no_open_pr_costs_one_gh_read_and_writes_no_lock()

    # The claim step of a confirm: the printed line starts the watch of the claim head.
    case_claim_line_of_a_confirm_wakes_on_the_new_head()
    case_claim_watch_waits_for_the_pr_to_show_the_claim_head()
    case_claim_watch_of_a_red_claim_run_wakes_red_with_no_next_step()
    case_claim_watch_starts_while_the_ready_watch_holds_the_pr()
    case_output_that_is_no_claim_step_starts_no_claim_watch()

    # Two gh pr ready calls in one command: one process, one verdict line per PR, one wake.
    res = run_hook(bash("gh pr ready 12 && gh pr ready 13"), fixture(TWO_PRS, [GREEN, RED_B]))
    vs = verdicts_of(res)
    check("gh pr ready 12 && gh pr ready 13: one process, two CI lines, exit 2",
          res.rc == 2 and not res.hung and vs is not None and len(vs) == 2, why(res))
    check("gh pr ready 12 && gh pr ready 13: one line per PR (12 green on sha7, 13 red on sha7)",
          vs is not None and sorted((v[0], v[1]) for v in vs) == sorted([("green", SHA7), ("red", SHA7_B)]),
          why(res))
    check("gh pr ready 12 && gh pr ready 13: the green line names its own PR's next step, the red one names none",
          [x.rsplit("; ", 1)[-1] for x in res.lines if "run merge" in x] == ["run merge 12 --confirm --head " + SHA], why(res))
    check("gh pr ready 12 && gh pr ready 13: reads the status of runs 901 and 911, one each, no run watch",
          sorted(watched(res)) == ["901", "911"] and run_watches(res) == [], why(res))
    check("gh pr ready 12 && gh pr ready 13: run list read at most four times (one list and one re-list per PR)",
          count(res, "run", "list") <= 4, why(res))

    # A push starts no watch unless its output names the new head and a draft PR is open for the branch. A merge that is
    # not a --confirm starts none either.
    case_push_with_no_open_draft_pr_starts_no_watch_and_reads_one_pr()

    res = run_hook(bash("git push origin hook-wave-2 && gh pr ready 12"), fixture(READY, [GREEN]))
    expect_verdict("push, then gh pr ready 12: verdict for PR 12", res, "green")
    expect_watch("push, then gh pr ready 12: watches PR 12 only", res, ["901"])
    check("push, then gh pr ready 12: no pr list call (the push is not read)",
          count(res, "pr", "list") == 0, why(res))

    # No watch and no gh call. Each row: (row id, tool payload, the PRs the stub holds).
    # The row id prints on FAIL. Quoted, heredoc and comment spellings are checked below.
    NO_WATCH_ROWS = (
        ("git push, only a draft PR", bash("git push origin hook-wave-2"), [pr(12, draft=True)]),
        ("git push, no PR for this branch (a ready PR on another branch)",
         bash("git push origin hook-wave-2"), [pr(12, branch="other-branch")]),
        ("git push, no PR at all", bash("git push origin hook-wave-2"), []),
        ("ls -la", bash("ls -la"), READY),
        ("git status", bash("git status"), READY),
        ("trigger text inside a quoted commit message",
         bash('git commit -m "note: gh pr ready 12 later"'), READY),
        ("trigger text inside a quoted echo", bash('echo "git push origin hook-wave-2"'), READY),
        ("non-Bash, non-PowerShell tool carrying a trigger command",
         {"tool_name": "Edit", "tool_input": {"command": "gh pr ready 12"}}, READY),
    )
    for label, payload, prs in NO_WATCH_ROWS:
        res = run_hook(payload, fixture(prs, [GREEN]))
        expect_silent(label, res)
        expect_no_watch(label, res)
        expect_no_gh(label, res)

    # Quotes, heredoc bodies, comments. The record: none of these starts a watch.
    guard_silent("gh pr ready inside double quotes", 'echo "gh pr ready 12"')
    guard_silent("gh pr ready inside single quotes", "echo 'gh pr ready 12'")
    guard_silent("gh pr ready inside a heredoc body", "cat <<'EOF'\ngh pr ready 12\nEOF")
    guard_silent("gh pr ready inside a multi-line double-quoted string",
                 'echo "first line\ngh pr ready 12\nlast line"')
    guard_silent("gh pr ready after an unquoted #", "echo ok # gh pr ready 12")
    guard_silent("gh pr ready in a PowerShell here-string", "Write-Output @'\ngh pr ready 12\n'@",
                 tool=powershell)
    res = run_hook(bash("cat <<'EOF'\ngh pr ready 12\nEOF\ngh pr ready 13"), fixture(TWO_PRS, [GREEN, RED_B]))
    vs = verdicts_of(res)
    check("heredoc body ignored, gh pr ready 13 after the delimiter still watches",
          res.rc == 2 and vs is not None and [(v[0], v[1]) for v in vs] == [("red", SHA7_B)]
          and sorted(watched(res)) == ["911"] and run_watches(res) == [], why(res))

    # A lone quote, a # inside quotes, and a multi-line quote do not hide a later gh pr ready.
    watch_pr12("lone quote in earlier text: gh pr ready 12 still watches", "echo don't && gh pr ready 12")
    watch_pr12("# inside double quotes is no comment", 'echo "see #12" && gh pr ready 12')
    watch_pr12("comment openers inside single quotes", "echo '// /*' && gh pr ready 12")
    watch_pr12("multi-line quoted text, then gh pr ready 12 still watches",
               'echo "one\ntwo" && gh pr ready 12')
    watch_pr12("trailing # after a real trigger", "gh pr ready 12 # watch PR 12")

    # Verdicts.
    res = run_hook(bash("gh pr ready 12"), fixture(READY, [RED]))
    expect_verdict("red run", res, "red", names_in=["unit", "e2e"], names_out=["lint"])

    res = run_hook(bash("gh pr ready 12"), fixture(READY, [CANCEL_903, RAN_904]))
    expect_verdict("cancelled twin listed first beside a ran run", res, "green", names_out=["unit"])

    res = run_hook(bash("gh pr ready 12"), fixture(READY, [RAN_904, CANCEL_903]))
    expect_verdict("cancelled twin listed second beside a ran run", res, "green", names_out=["unit"])

    res = run_hook(bash("gh pr ready 12"), fixture(READY, [CANCEL_903, INPROG_906]))
    expect_verdict("cancelled twin beside an in-progress ran run", res, "green")
    expect_watch("cancelled twin beside an in-progress ran run", res, ["906"])

    res = run_hook(bash("gh pr ready 12"), fixture(READY, [CANCEL_905]))
    expect_verdict("cancelled run with no twin", res, "cancelled")

    # Two runs that end only after several reads (906 after 2, 907 after 3): each is read again until
    # it completes, 3 and 4 status reads. A hook that stops after one read gets 1 and 1, and a
    # "still running" line, because the stub shows the run in progress at the final read too.
    res = run_hook(bash("gh pr ready 12"), fixture(READY, [LATE_906, LATE_907]),
                   launcher=FAST_SLEEP_LAUNCHER)
    expect_verdict("two in-progress runs, both waited on until each completes", res, "green")
    expect_watch("two in-progress runs, both waited on until each completes", res,
                 ["906"] * 3 + ["907"] * 4)

    # Own deadline: a run still pending at the deadline wakes with a still-running line.
    res = run_hook(bash("gh pr ready 12"), fixture(READY, [PENDING]), extra={"CI_WAKE_DEADLINE": "1"})
    v = verdict_of(res)
    check("deadline 1 s, run still pending: exit 2, one unknown line with sha7 and 'still running'",
          res.rc == 2 and not res.hung and v is not None and v[0] == "unknown" and v[1] == SHA7
          and "still running" in v[2], why(res))
    check("deadline 1 s, run still pending: wakes at its deadline (under 6 s): the 30 s pause stops at the deadline",
          not res.hung and res.elapsed < 6, "elapsed=%.1f s; the run never ends" % res.elapsed)

    # Decision ci-wait-reads-run-status: a failed status read is retried once, then the wait ends as
    # unknown (decision ci-wait-reads-run-status). FAST_SLEEP_LAUNCHER: the retry pause costs 0.05 s.
    res = run_hook(bash("gh pr ready 12"), fixture(READY, [BAD_STATUS]), launcher=FAST_SLEEP_LAUNCHER)
    expect_verdict("status read exits 1", res, "unknown")
    check("status read exits 1: two status reads (one retry), no run watch",
          watched(res) == ["912", "912"] and run_watches(res) == [], why(res))

    # A run queued for two reads is read again until it completes: three status reads, then green.
    res = run_hook(bash("gh pr ready 12"), fixture(READY, [QUEUED_913]), launcher=FAST_SLEEP_LAUNCHER)
    expect_verdict("run queued for two reads, then completed", res, "green")
    expect_watch("run queued for two reads, then completed", res, ["913"] * 3)

    # One watcher per PR.
    case_one_watcher_per_pr()

    # Unreadable gh: never a silent exit 0 for a command that could start a watch.
    res = run_hook(bash("gh pr ready 12"), fixture(READY, [GREEN]), path="missing")
    expect_verdict("gh not on PATH, gh pr ready", res, "unknown")
    expect_no_watch("gh not on PATH, gh pr ready", res)

    res = run_hook(bash("gh pr ready 12"), fixture(READY, [GREEN], mode="error"))
    expect_verdict("gh exits non-zero, gh pr ready", res, "unknown")

    res = run_hook(bash("gh pr ready 12"), fixture(READY, [GREEN], mode="garbage"))
    expect_verdict("gh prints non-JSON, gh pr ready", res, "unknown")

    res = run_hook(bash("git push origin hook-wave-2"), fixture(READY, [GREEN], mode="error"))
    expect_silent("gh exits non-zero, git push: no watch, no read", res)
    expect_no_gh("gh exits non-zero, git push", res)

    res = run_hook(bash("ls -la"), fixture(READY, [GREEN]), path="missing")
    expect_silent("gh not on PATH, ls -la (no gh needed)", res)

    # Any uncaught error exits 2 with one unknown line, never exit 1.
    res = run_hook(None, fixture(READY, [GREEN]), stdin="[" * 200000)
    expect_verdict("uncaught error: nested JSON on stdin (RecursionError)", res, "unknown")

    res = run_hook({"tool_name": "Bash", "tool_input": "ls -la"}, fixture(READY, [GREEN]))
    expect_verdict("uncaught error: tool_input is not an object", res, "unknown")

    case_skipped_only_head_is_no_run_yet()
    case_draft_pr_starts_no_watch()
    case_import_error_wakes_unknown()
    case_final_flush_error_wakes_unknown()
    case_background_separator_starts_each_watch()
    case_background_push_watches_the_tip_once_the_pr_head_shows_it()
    case_background_push_whose_tip_never_reaches_the_pr_ends_silent()
    case_background_push_that_starts_no_watch()
    case_lock_folder_unusable_wakes_unknown()
    case_the_watch_reads_the_folder_the_call_runs_in()
    case_merge_dash_c_resolves_its_value_as_a_cd_does()
    case_the_fake_verdicts_logs_keep_both_lines_of_two_threads()

    # Decision ci-wait-reads-run-status: watch_run on fakes.
    case_watch_run_reads_the_status_until_completed()
    case_watch_run_completed_at_the_first_read_does_not_pause()
    case_watch_run_returns_at_the_deadline()
    case_watch_run_at_or_past_the_deadline_reads_nothing()
    case_watch_run_failed_read_is_unknown_after_one_retry()
    case_watch_run_retries_a_failed_read_once_and_goes_on()
    case_watch_run_reads_past_a_queued_status()
    case_watch_run_retry_never_reads_or_pauses_past_the_deadline()
    case_watch_run_reads_30_s_apart_for_the_first_four_minutes()
    case_watch_run_gaps_grow_to_a_cap()
    case_watch_run_back_off_keeps_the_deadline_and_cuts_the_reads()
    case_watch_run_completed_wakes_on_the_next_read()

    # A draft run that skips, then the real run.
    case_draft_run_then_real_run()
    case_real_run_listed_late()
    case_real_failed_run_beside_a_draft_run_is_red()
    case_draft_run_ending_skipped_is_no_run_yet()
    case_draft_era_runs_are_never_green()
    case_checks_run_without_a_rollup_job_reads_its_run_conclusion()
    case_checks_run_without_a_rollup_job_that_failed_is_red()
    case_no_rollup_line_never_names_a_job_the_repo_lacks()
    case_a_defining_checkout_never_reads_a_run_without_the_rollup_job_green()
    case_the_checkout_read_makes_no_github_call()
    case_a_subfolder_of_a_defining_checkout_settles_as_its_root_does()
    case_a_worktree_subfolder_settles_as_its_checkout_root_does()
    case_a_subfolder_of_a_checkout_with_no_rollup_job_reads_run_conclusions()
    case_a_no_job_checkout_nested_in_a_defining_one_is_read_alone()
    case_rollup_name_forms_in_a_workflow_file()
    case_the_real_checks_run_is_read_after_a_draft_era_run()
    case_a_failed_job_still_wakes_beside_a_draft_era_run()
    case_run_visible_at_the_at_once_relist_is_judged()
    case_the_at_once_relist_judges_the_newest_run_of_a_name()
    case_failed_re_list_keeps_the_judged_verdict()
    case_failed_re_list_after_a_green_run_is_unknown()
    case_green_run_judged_past_the_deadline_is_not_green()
    case_refused_re_list_view_keeps_a_judged_red()
    case_refused_re_list_view_after_a_green_run_is_unknown()
    case_new_runs_on_every_list_are_paced_after_the_at_once_relist()
    case_wait_for_lists_again_until_a_real_run_shows()
    case_wait_for_lists_until_the_deadline_and_no_further()
    case_wait_for_lists_back_off_like_the_status_reads()
    case_lists_paced_takes_one_at_once_relist_per_wait()

    # The repo flag, the no-CI repo, the real alert, and a failed workflow read.
    case_wrong_repo_every_gh_call_names_the_pr_repo()
    case_repo_without_ci_starts_no_watch()
    case_workflows_but_no_run_on_head_still_says_no_run_yet()
    case_failed_workflow_read_is_not_no_workflows()
    case_empty_workflow_list_is_no_workflows()
    case_pr_file_list_read_as_get_so_no_workflow_repo_says_ci_none()
    case_workflow_list_with_stderr_is_unknown()
    case_pr_adding_a_workflow_file_is_not_no_ci()

    # Selector forms that leave the repo blank, and the folder without workflows.
    case_url_selector_pins_pr_repo_on_later_calls()
    case_gh_repo_prefix_pins_pr_repo_on_later_calls()
    case_attached_short_repo_flag_pins_pr_repo_on_later_calls()
    case_equals_short_repo_flag_pins_pr_repo_on_later_calls()
    case_folder_without_workflows_still_watches_the_pr_repo()
    case_callers_gh_repo_never_reaches_the_hook_or_the_stub()
    case_exported_gh_repo_names_the_pr_repo()
    case_exported_gh_repo_is_cleared_by_unset_and_empty_export()
    case_gh_repo_values_the_hook_cannot_read_fall_back_to_the_folder()

    # The PR read is REST: the proxy refuses GraphQL.
    case_pr_read_is_rest_for_every_selector()
    case_draft_and_missing_pr_start_no_watch_by_rest()
    case_empty_selector_without_a_branch_is_unknown()
    case_read_pr_maps_rest_fields()
    case_gh_json_passes_its_timeout_to_gh()
    case_gh_call_runs_the_app_shim_not_a_gh_on_path_with_claudecode_set()
    case_hash_number_selector_reads_the_number_route()
    case_api_reads_are_gets_unless_the_case_opts_in()

    # The failed-job wake: cases 1 to 6.
    case_failed_job_wakes_the_watch_at_the_poll_that_shows_it()
    case_failed_job_wakes_a_run_still_going()
    case_failed_job_wake_carries_the_first_red_jobs_failing_lines()
    case_failed_job_log_unread_still_wakes_with_one_line()
    case_refused_job_log_naming_the_escape_flag_is_read_once_more_with_it()
    case_green_and_cancelled_wakes_read_no_job_log()
    case_one_job_log_read_per_watch_with_two_red_jobs()
    case_failed_job_wakes_once_and_exits()
    case_failed_job_then_newer_run_listed_is_never_green()
    case_rollup_job_listed_first_reads_the_real_failed_jobs_log()
    case_timed_out_job_names_its_conclusion_in_the_detail()
    case_startup_failure_run_names_its_conclusion_in_the_detail()
    # The merge: `merge N --confirm` watches the push run of the merge commit, and the merge tool judges it.
    case_merge_confirm_watches_the_push_run_of_the_merge_commit()
    case_merge_verdict_host_holds_the_ignore_list_read_from_origin_main()
    case_merge_watch_unreadable_merge_config_wakes_once_as_unknown_with_no_verdict_call()
    case_hung_pages_run_beside_green_checks_run_ends_green_and_reads_the_config_once()
    case_each_main_run_outcome_wakes_or_stays_silent()
    case_carried_merges_stay_silent_and_a_new_break_wakes_once()
    case_push_run_still_going_at_the_deadline_wakes_unknown()
    case_confirm_of_a_pr_not_merged_starts_no_watch()
    case_queued_pr_red_group_run_wakes_red_with_its_failed_job()
    case_queued_pr_the_queue_merges_wakes_run_merge_confirm()
    case_queued_pr_still_queued_at_the_deadline_wakes_still_queued()
    case_queued_pr_with_no_group_run_gives_up_before_the_deadline()
    case_background_queued_confirm_waits_past_the_queue_window_for_the_merge()
    case_foreground_queued_confirm_gives_up_at_the_queue_window()
    case_background_queued_confirm_takes_the_queue_lock_when_a_group_run_shows()
    case_foreground_queued_confirm_takes_the_queue_lock_at_its_first_poll()
    case_queued_pr_closed_unmerged_wakes_with_the_eject_cause()
    case_queued_pr_already_merged_at_watch_start_watches_main()
    case_queued_pr_watch_judges_the_newest_group_run_only()
    case_queued_pr_group_run_red_before_the_deadline_wakes_red_not_still_queued()
    case_queue_run_held_by_a_run_step_wakes_once()
    case_queue_run_held_by_a_uses_step_wakes_once()
    case_green_pr_behind_a_stuck_run_names_its_session()
    case_queue_run_with_more_than_one_job_to_wait_for_wakes_nobody()
    case_queue_run_where_something_moved_in_the_window_wakes_nobody()
    case_queue_run_whose_step_is_within_its_green_time_wakes_nobody()
    case_queue_run_with_no_reference_says_unknown_at_the_deadline()
    case_unread_jobs_say_unknown_at_the_deadline()
    case_queue_run_jobs_reads_cost()
    case_failed_rules_read_stays_silent_for_an_open_pr_and_a_merged_pr_keeps_today_s_watch()
    case_merge_in_a_checkout_with_no_workflows_starts_no_watch()
    case_merge_watch_waits_for_every_push_run_of_the_merge_commit()
    case_merge_watch_that_ends_green_costs_one_pr_read_and_its_status_reads()
    case_one_watcher_per_merge_sha()
    case_failed_job_push_run_waits_for_completion_then_carried_is_silent()
    case_failed_job_push_run_waits_for_completion_then_new_break_wakes_with_its_line()
    case_cancelled_push_run_waits_for_its_covering_run_before_it_speaks()
    case_cancelled_push_run_covering_run_still_going_at_the_deadline_wakes_unknown()
    case_merge_verdict_other_unknown_wakes_at_once()
    case_merge_watch_rereads_sleep_on_the_pauses_schedule()
    case_merge_watch_lists_follow_the_pauses_until_its_push_run_shows()
    case_merge_watch_takes_one_lock_file()
    case_the_still_going_line_is_the_merge_tools_wording()
    case_watch_run_rate_limited_reads_keep_going_to_the_deadline()
    case_watch_run_secondary_rate_limit_then_a_good_read_completes()
    case_foreground_ready_rate_limited_pr_read_keeps_reading_then_green()
    case_background_ready_on_a_draft_reads_the_pr_to_the_deadline_then_ends_silent()
    case_background_ready_that_reads_ready_after_600_s_is_watched()
    case_background_ready_watches_the_head_once_the_pr_reads_ready()
    case_background_ready_ends_silent_when_the_pr_closes()
    case_background_merge_ready_watches_the_head_then_says_the_next_step()
    case_background_merge_confirm_waits_for_the_merge_then_judges_main()
    case_a_watch_goes_on_after_its_folder_is_removed()
    case_a_call_whose_folder_is_gone_never_reads_another_folders_repo()
    case_background_ready_on_a_draft_holds_no_lock_then_the_foreground_ready_wakes_once()
    case_background_confirm_on_an_open_pr_holds_no_lock_then_the_foreground_confirm_wakes_once()

    case_head_that_no_workflow_starts_for_closes_the_wait()
    case_head_that_a_workflow_may_start_for_is_still_watched()
    case_merge_with_no_push_run_to_wait_for_closes()
    case_merge_with_a_push_run_on_the_base_is_still_watched()

    if not cost_probe.run_class(CostTests):
        FAILS.append("CostTests")
    return finish()


def finish():
    """The end of a run, whole or named: the sweep of the gh calls, then the counts. -> the exit code."""
    check_api_reads()

    print()
    print("%d checks, %d failed" % (COUNT[0], len(FAILS)))
    if SKIPPED:
        print("%d case(s) not run on this platform: %s" % (len(SKIPPED), "; ".join(SKIPPED)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
