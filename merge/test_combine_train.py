#!/usr/bin/env python3
"""Fixture suite for merge/combine_train.py, the dry combine-train tool (roadmap step combine-train-tool).

Run: python3 merge/test_combine_train.py

The tool is dry: temp trees and `git merge-tree`. It never runs `git push`, `gh pr ready` or `gh pr merge`.
These cases hold that with a `git` and a `gh` first on PATH that log every call and refuse push, ready and
merge. The fast checks reach ci-job through merge.CI_JOB, which these cases point at a fake ci-job, so no
real lint runs. Every fixture repo is a clone of a seed repo under this run's folder (test-temp-standard).
The PATH shims are Python scripts with a shebang line, so these cases run on POSIX.

The contract these cases read (the tool's own output; the labels are exact):
  main(argv, clock=None) -> exit code, printing to stdout. argv: --queue FILE --root DIR [--lint].
  clock: a callable returning seconds, injected for tests; the tool never reads the real clock for a number.
  queue FILE: {"prs": [{"number": N, "head": SHA}, ...] in priority order,
               "batches": [{"name": B, "state": "in-ci" | "next-in-line" | "queued", "members": [N, ...]}, ...]}
  line 1: a header that names the readings used ((a) to (f)), no push, and dry. It does not begin with "batch".
  per batch: a line that begins `batch NAME` and names its members as #N tokens in order. Then these
    lines, each starting at the line's beginning: `members in: N`, `members left out: N`,
    `clash rate: N/M` (or `clash rate: n/a (reason)`), N the members left out, M the pairs tried (a merge with main is no pair),
    `dry rounds: N`, `dry-round minutes: X`, `lint minutes: X` (`unknown` when the lint cannot finish), `CI minutes: X`.
    A left-out member names its PR number and its conflicting paths; a member that clashes with main reads `(clash with main)`.
  a fast check with no home: `unknown (fast-checks-before-ready not landed)`.
  a git that is not on PATH: exit 2, one `unknown` line that names git, no traceback.
  exit: 0 ok, 1 something left out or a failed check, 2 unknown or cannot run.
  --build (roadmap step combine-train-build): with --name NAME, the members fold into the local branch
    merge.integration_branch(NAME), built from the newest origin/main: one `git merge --no-ff` per member, in queue order.
    The members are merge.reviewed_read's rows whose act is `lane lint` (a head with no proof yet; a `batch` row holds a lint PASS and merges alone), the front PR (the first such row) left out. A run with no
    --queue reads them.
    A member's live head is the ref GitHub serves a pull head at, refs/pull/N/head on origin. A member whose live head is not
    its queued head, or that clashes with the newest main, leaves by name (`left out #N: ...`, with its paths); no conflict is
    fixed by hand. With fewer than two members left, the run prints `merge alone`, builds nothing, and exits 3. The run prints the integration PR's freeze block, from merge.BATCH_BEGIN to
    merge.BATCH_END: the body the PR carries (ruling own-811-c-marker-line, the combined PR's marker line). It pushes nothing
    and makes no gh pr create, ready or merge call.
  A member whose live head has a run with a failed job leaves by name with that job; one whose runs cannot be read leaves, named unknown.
    Under merge.requiredChecks "none" no run is read and no member leaves for its runs; under "first-proof" the runs are read as usual.
    A job that merge.ignoreChecks names does not leave a member, and a --queue --build judges its members' runs too (BatchMemberOwnRunGreen).
"""
import ast
import atexit
import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.append(os.path.join(os.path.dirname(HERE), "lint"))  # append: no lint module shadows one this suite imports
sys.path.append(os.path.join(os.path.dirname(HERE), "testing"))  # append: no testing module shadows one this suite imports
import _test_git  # noqa: E402,F401  test-run signing opt-out for the fixture commits (lint/_test_git.py)
import _test_temp  # noqa: E402  test-temp-standard: the run folder's one home (lint/_test_temp.py)
import merge_tool_copy  # noqa: E402  the merge tool's source files: merge.py and each merge/merge_*.py (testing/merge_tool_copy.py)
import merge  # noqa: E402  merge.CI_JOB is the one home of a ci-job run; these cases point it at a fake
sys.path.append(os.path.join(os.path.dirname(HERE), "hooks"))  # append: the fetch retry's home (hooks/git_reads.py)
import git_reads  # noqa: E402  the one home of the fetch retry on a lost ref lock
import lock_fetch  # noqa: E402  scripted answers for a fetch child (testing/lock_fetch.py)
from batch_history import (RecordedHost, block_pr, checks_run, folding_history, head_of, integration_pr, lane_pr, member, measures,  # noqa: E402
                           served_history, verdict_of)  # the one home of the batch-verdict fakes (testing/batch_history.py)

TOOL = os.path.join(HERE, "combine_train.py")
MERGE_PY = os.path.join(HERE, "merge.py")
MERGE_QUEUE_PY = os.path.join(HERE, "merge_queue.py")  # the queue family (decision merge-split-by-family): queue_hint lives here
READY = ["STE lint", "split guard", "cost pins", "scaffold", "debt retire", "open-PR clash"]
GIT_WRAPPERS = {"merge_tree", "conflicting_files", "ci_job_run", "ready_job_groups", "integration_branch", "freeze_lines", "reviewed_read", "Host", "ready_batch_numbers", "mutate_load_per_cpu", "parse_freeze", "is_integration_pr", "integration_carriers", "CI_SCOPE"}  # the merge.py names the tool may reach; ready_job_groups splits the ready checks by job, no run; integration_branch and freeze_lines are the one home of the integration branch name and the freeze body (coordinator pick, rule building-one-home-per-capability); reviewed_read (merge/merge_pr_ledger.py) is the queue's reader, and Host is the host it reads through, as the --reviewed path builds it (merge.py:7746); ready_batch_numbers is the one home of the ready filter, which the hint reads too; mutate_load_per_cpu is the one load reader the verdict's load input takes (the verdict reads no count: decision session-tiers, item 2); parse_freeze is a pure body parser: it reads the text it is given, with no git, no run and no merge act; is_integration_pr and integration_carriers are the one home of an integration PR and of the lanes an open one carries (the open-batch read of read_measures); CI_SCOPE is the one home of the scope script's path, which --own reads
NO_HOME = "unknown (fast-checks-before-ready not landed)"
SIX = ["members in", "members left out", "clash rate", "dry-round minutes", "lint minutes", "CI minutes"]
PASS_WORD = re.compile(r"(?<!not a )(?<!not )(?<!no )\b(?:pass(?:es|ed)?|ok)\b", re.I)  # a claim of pass ("pass", "passed", "ok"), not "not a pass" or "not ok"
CALLER_ENV = ("GH_REPO", "CLAUDE_CODE_REMOTE", "CLAUDE_CODE_REMOTE_SESSION_ID", "CLAUDE_CODE_SESSION_ID")  # the caller's env that merge.py reads for a repo or a session role; run_tool strips these and GITHUB_*

os.environ.update(LC_ALL="C", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull,
                  GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")

_RUN = []


def run_folder():
    """This run's one folder (test-temp-standard), made on the first request and removed when the process exits."""
    if not _RUN:
        _RUN.append(_test_temp.run_folder())
        atexit.register(shutil.rmtree, _RUN[0], True)
    return _RUN[0]


def scratch(prefix):
    """A new empty folder under this run's folder. Every helper below takes its folders from here."""
    return tempfile.mkdtemp(prefix=prefix, dir=run_folder())


FAKE_CI_JOB = '''import json, os, sys
args = sys.argv[1:]
log = os.environ.get("FAKE_CI_LOG")
if log:
    with open(log, "a", encoding="utf-8") as f:
        f.write(json.dumps(args) + "\\n")
steps = [args[i + 1] for i in range(len(args) - 1) if args[i] == "--step"]
job = args[0] if args else ""
known = os.environ.get("FAKE_CI_JOB_STEPS")  # JSON {job: [steps]}: a step that job does not hold is unknown, as bin/ci-job reads it
if known:
    held = json.loads(known).get(job, [])
    for s in steps:
        if s not in held:
            print("unknown " + s + ": no step of job " + repr(job))
            sys.exit(2)
mode = os.environ.get("FAKE_CI_MODE", "pass")
if mode == "unknown":
    print("unknown " + (steps[0] if steps else "checks") + ": cannot run here")
    sys.exit(2)
if mode == "fail" and steps:
    print("FAIL " + steps[0] + ": fake failure")
    sys.exit(1)
for s in steps:
    print("PASS " + s)
sys.exit(0)
'''

_FAKE = []


def fake_ci_job():
    """The fake bin/ci-job: logs its argv, then passes, fails or cannot run, as FAKE_CI_MODE says."""
    if not _FAKE:
        path = os.path.join(run_folder(), "fake_ci_job.py")
        with open(path, "w", encoding="utf-8") as f:
            f.write(FAKE_CI_JOB)
        _FAKE.append(path)
    return _FAKE[0]


SHIM = '''import json, os, sys
LOG = %(log)r
REAL = %(real)r
REFUSE = %(refuse)r
args = sys.argv[1:]
name = os.path.basename(sys.argv[0])
with open(LOG, "a", encoding="utf-8") as f:
    f.write(json.dumps([name] + args) + "\\n")
if name == "git" and not any(v in args for v in REFUSE):
    os.execv(REAL, [REAL] + args)
sys.stderr.write("refused by the test shim\\n")
sys.exit(1)
'''


GH_SHIM = '''import json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
args = sys.argv[1:]
with open(os.path.join(HERE, "calls.jsonl"), "a", encoding="utf-8") as f:
    f.write(json.dumps(["gh"] + args) + "\\n")
with open(os.path.join(HERE, "runs.json"), encoding="utf-8") as f:
    table = json.load(f)
heads = table["heads"]  # {sha: [job]}, a job is {"name", "status", "conclusion", "run"}; a head it does not list has no runs
named = sorted(set(re.findall(r"\\b[0-9a-f]{40}\\b", " ".join(args))))  # every head a call names: in its route, its query or a -f field
if any(s in table["unreadable"] for s in named):
    sys.stdout.write(json.dumps({"message": "Not Found"}))
    sys.exit(1)


def reply(body):
    if "-i" in args:
        sys.stdout.write("HTTP/2 200 OK\\r\\ncontent-type: application/json\\r\\n\\r\\n")
    sys.stdout.write(json.dumps(body))
    sys.exit(0)


def check_run(i, j):
    return {"id": i, "name": j["name"], "status": j["status"], "conclusion": j.get("conclusion"),
            "details_url": f"https://github.com/example/repo/actions/runs/{j['run']}/job/{i}"}


route = args[1] if args[:1] == ["api"] and len(args) > 1 else ""
if route.endswith("/rules/branches/main"):
    reply(table.get("rules", []))  # the base's rules: none by default, so no merge queue; a queue case serves its merge_queue rule (served_queue)
if route.endswith("/pulls") and "state=open" in args:
    reply(table.get("open", []))  # the open pull list: none by default, so no open integration PR (served_history serves a case's own)
if route == "graphql" and table.get("graphql"):
    sys.stdout.write(table["graphql"][1])  # a case's GraphQL reply, [exit code, text] (queue_reply, QUEUE_FAILED)
    sys.exit(table["graphql"][0])
m = re.search(r"/commits/([0-9a-f]{40})/(check-runs|status)$", route)
if m:
    rows = heads.get(m.group(1), [])
    if m.group(2) == "status":
        reply({"total_count": 0, "statuses": []})
    reply({"total_count": len(rows), "check_runs": [check_run(i, j) for i, j in enumerate(rows, 1)]})
if args[:2] == ["run", "list"] and "--commit" in args:
    jobs = heads.get(args[args.index("--commit") + 1], [])
    runs = {}
    for j in jobs:
        runs.setdefault(j["run"], []).append(j)
    out = []
    for run, js in runs.items():
        done = all(j["status"] == "completed" for j in js)
        conc = None
        if done:
            cs = [j["conclusion"] for j in js]
            conc = "failure" if any(c in ("failure", "timed_out") for c in cs) else "cancelled" if "cancelled" in cs else "success"
        status = "completed" if done else next(j["status"] for j in js if j["status"] != "completed")
        out.append({"status": status, "conclusion": conc, "name": "ci", "workflowDatabaseId": 1, "databaseId": run,
                    "createdAt": "2026-11-20T00:00:00Z", "event": "pull_request"})
    sys.stdout.write(json.dumps(out))
    sys.exit(0)
m = re.search(r"/actions/runs/(\\d+)/jobs$", route)
if m:
    found = [j for rows in heads.values() for j in rows if j["run"] == int(m.group(1))]
    reply({"total_count": len(found), "jobs": [{"id": i, "name": j["name"], "status": j["status"], "conclusion": j.get("conclusion")} for i, j in enumerate(found, 1)]})
sys.stderr.write("refused by the test shim\\n")
sys.exit(1)
'''


def queue_reply(nodes):
    """The GraphQL reply of the merge queue read (Host.queue_order), as the shim serves it. `nodes` is [(position, PR number)] in the reply's own
    order, so a case can send them out of position order. -> (exit code, text)."""
    body = {"data": {"repository": {"mergeQueue": {"entries": {"nodes": [{"position": p, "pullRequest": {"number": n}} for p, n in nodes]}}}}}
    return 0, json.dumps(body)


def queue_in_order(order):
    """queue_reply for PR numbers `order`, the front first: position 1 is order[0]."""
    return queue_reply([(i + 1, n) for i, n in enumerate(order)])


QUEUE_FAILED = (1, "gh: could not read the merge queue\n")  # a failed read: exit 1 and a text no network check reads as one (merge.is_net)


def served_queue(order=None, failed=False):
    """write_shims kwargs for a base with a merge queue: its merge_queue rule (MERGE_QUEUE), and the queue read's reply: `order` (PR numbers,
    front first), or a failed read when `failed`."""
    return {"rules": [MERGE_QUEUE], "graphql": QUEUE_FAILED if failed else queue_in_order(order or [])}


def write_shims(refuse=("push",), heads=None, unreadable=(), names=("git", "gh"), rules=None, open_pulls=None, graphql=None):
    """A folder with a `git` and a `gh`. Each logs its call as a JSON list in calls.jsonl. git forwards every call but those naming a word of
    `refuse` (default `push`), which it refuses. gh answers the reads of a head's own runs (GH_SHIM) from `heads` ({sha: [job]}; a head it does
    not list has no runs), answers the base's rules with `rules` and the open pull list with `open_pulls` (both [] by default: no merge queue, no
    open integration PR), answers a GraphQL call with `graphql` ([exit code, text]) when one is given, fails every call naming a sha in
    `unreadable`, and refuses any other call. -> (folder, log path)."""
    folder = scratch("shims-")
    log = os.path.join(folder, "calls.jsonl")
    with open(os.path.join(folder, "runs.json"), "w", encoding="utf-8") as f:
        json.dump({"heads": heads or {}, "unreadable": list(unreadable), "rules": rules or [], "open": open_pulls or [], "graphql": graphql}, f)
    body = SHIM % {"log": log, "real": shutil.which("git") or "/usr/bin/git", "refuse": tuple(refuse)}
    for name in names:
        path = os.path.join(folder, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write("#!%s\n%s" % (sys.executable, GH_SHIM if name == "gh" else body))
        os.chmod(path, 0o755)
    return folder, log


def strip_caller_env():
    """Delete from os.environ the names merge.py reads from the caller (CALLER_ENV and GITHUB_*). Run it under a patch.dict of os.environ, which restores them."""
    for name in list(os.environ):
        if name.startswith("GITHUB_") or name in CALLER_ENV:
            del os.environ[name]


def calls(log):
    """Each JSON line of a call log as a list (the program's name, then its arguments). A missing log is no calls."""
    try:
        with open(log, encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]
    except FileNotFoundError:
        return []


def step_names(argv):
    """The --step names of one ci-job argv (a list), in order."""
    return [argv[i + 1] for i in range(len(argv) - 1) if argv[i] == "--step"]


def git(cwd, *args):
    r = subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def git_ok(cwd, *args):
    rc, out = git(cwd, *args)
    if rc:
        raise RuntimeError("git %s failed in %s: %s" % (" ".join(args), cwd, out.strip()))
    return out


def write(repo, path, text):
    full = os.path.join(repo, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


OWN_ID = "local_11111111-2222-3333-4444-555555555555"  # this session's id in the --own cases: fixed digits, never a real session's
OTHER_ID = "local_99999999-8888-7777-6666-555555555555"
OWN_BODY = "Session: " + OWN_ID
SCOPE_SCRIPT = """#!/usr/bin/env bash
# A stand-in for main's .github/scripts/ci-scope.sh: a path named everything.txt turns every job flag on (the real script does for a path its table does not name).
JOBS="checks_windows checks_macos"
v=false
case "$SCOPE_FILES" in *everything.txt*) v=true ;; esac
for j in $JOBS code; do echo "$j=$v" >> "$GITHUB_OUTPUT"; done
"""
OWN_FILES = {".github/scripts/ci-scope.sh": SCOPE_SCRIPT}


def make_repo(files, checks=None):
    """A seed repo whose `main` holds `files` ({path: text}), and a root clone of it, so origin/main is set.
    `checks` is merge.readyChecks in .github/stamp.json on main; None leaves that key out. -> the root path."""
    base = scratch("repo-")
    seed, root = os.path.join(base, "seed"), os.path.join(base, "root")
    git_ok(base, "init", "-q", "-b", "main", seed)
    cfg = {"defaultBranch": "main", "merge": {}}
    if checks is not None:
        cfg["merge"]["readyChecks"] = list(checks)
    write(seed, ".github/stamp.json", json.dumps(cfg))
    for path, text in {**OWN_FILES, **files}.items():
        write(seed, path, text)
    git_ok(seed, "add", "-A")
    git_ok(seed, "commit", "-q", "-m", "main")
    git_ok(base, "clone", "-q", seed, root)
    return root


def add_pr(root, number, edits):
    """A commit on branch pr-N, from origin/main in `root`, with `edits` ({path: text}). -> the head sha."""
    git_ok(root, "checkout", "-q", "-B", "pr-%d" % number, "origin/main")
    for path, text in edits.items():
        write(root, path, text)
    git_ok(root, "add", "-A")
    git_ok(root, "commit", "-q", "-m", "pr %d" % number)
    return git_ok(root, "rev-parse", "HEAD").strip()


def advance_main(root, edits):
    """A commit on the seed's main (the repo `root` was cloned from), then a fetch: origin/main moves, and root's own main does not.
    -> the new origin/main sha."""
    seed = git_ok(root, "config", "--get", "remote.origin.url").strip()
    for path, text in edits.items():
        write(seed, path, text)
    git_ok(seed, "add", "-A")
    git_ok(seed, "commit", "-q", "-m", "main moves")
    git_ok(root, "fetch", "-q", "origin")
    return git_ok(root, "rev-parse", "origin/main").strip()


def queue_file(prs, batches):
    """A queue file. prs: [(number, head sha)] in priority order. batches: [(name, state, [members])]."""
    path = os.path.join(scratch("queue-"), "queue.json")
    doc = {"prs": [{"number": n, "head": h} for n, h in prs],
           "batches": [{"name": b, "state": s, "members": list(m)} for b, s, m in batches]}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(doc, f)
    return path


def ticking_clock(step=60.0):
    """A fake clock: each read advances `step` seconds. Never the real clock."""
    now = [0.0]

    def clock():
        now[0] += step
        return now[0]
    return clock


def run_tool(queue, root, mode="pass", lint=False, clock=None, ci_job=None, shims=None, job_steps=None, extra=(), reviewed=None, caller_env=None):
    """Run the tool in-process: main() with merge.CI_JOB at the fake ci-job (or `ci_job`), FAKE_CI_MODE set, and the folder
    `shims` first on PATH. `job_steps` ({job: [steps]}) is the steps each job holds: the fake reads a step another job holds as unknown.
    None lets every step through. `extra` is more argv (the --build cases). `queue` None omits --queue; `reviewed` stands in for
    merge.reviewed_read for the run. `caller_env` is set after the caller's own environment is stripped. A run with no `shims` gets a gh shim that answers no run for any head, so a read of a member's
    runs never reaches the real gh. -> (exit code, stdout, stderr, ci_calls), where each ci-job argv is a list.
    A flag the tool does not know ends the run with argparse's exit 2 and its message on stderr: the case reads that run, it does not crash."""
    import combine_train  # the tool; imported here so a missing tool fails the case that runs it, not the whole suite
    log = os.path.join(scratch("ci-"), "ci-calls.jsonl")
    env = {"FAKE_CI_MODE": mode, "FAKE_CI_LOG": log}
    if job_steps is not None:
        env["FAKE_CI_JOB_STEPS"] = json.dumps(job_steps)
    if shims is None:
        shims = write_shims(names=("gh",))[0]
    if shims:
        env["PATH"] = shims + os.pathsep + os.environ.get("PATH", "")
    argv = (["--queue", queue] if queue is not None else []) + ["--root", root] + (["--lint"] if lint else []) + list(extra)
    out, err = io.StringIO(), io.StringIO()
    try:
        with unittest.mock.patch.dict(os.environ, env), \
                unittest.mock.patch.object(merge, "CI_JOB", ci_job or fake_ci_job()), \
                unittest.mock.patch.object(merge, "reviewed_read", reviewed or merge.reviewed_read), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            strip_caller_env()  # the caller's environment, stripped for this run only (patch.dict restores it)
            os.environ.update(caller_env or {})
            rc = combine_train.main(argv, clock=clock)
    except SystemExit as e:  # argparse exits on a flag it does not know: the run ended, and its output says so
        rc = e.code
    return rc, out.getvalue(), err.getvalue(), calls(log)


BUILD_NAME = "combine"  # the --name the build cases pass; the branch the build makes is merge.integration_branch(BUILD_NAME)
BUILD_ARGS = ["--build", "--name", BUILD_NAME]
BUILD_BATCH = "Q"  # the queued batch the build folds
TWELVE = list(range(101, 113))  # full size: 12 members; the last one (112) is the member the moved-head and clash cases change
LEFT_OUT = re.compile(r"^\s*left out #(\d+)\b")


def add_members(root, numbers):
    """One real PR per number, each adding its own file on origin/main. -> [(number, head sha)] in queue order."""
    return [(n, add_pr(root, n, {"f%d.txt" % n: "%d\n" % n})) for n in numbers]


def publish_pull(root, numbers):
    """Serve each PR's head at refs/pull/N/head on the fixture origin, the ref GitHub serves a pull head at. The build reads the live head there."""
    if not numbers:
        return
    seed = git_ok(root, "config", "--get", "remote.origin.url").strip()
    git_ok(seed, "fetch", "-q", "--no-tags", root, *["+refs/heads/pr-%d:refs/pull/%d/head" % (n, n) for n in numbers])


def move_pr(root, number, edits):
    """A new commit on PR `number`, served as its live head. The queued head stays its ancestor. -> the new head sha."""
    git_ok(root, "checkout", "-q", "pr-%d" % number)
    for path, text in edits.items():
        write(root, path, text)
    git_ok(root, "add", "-A")
    git_ok(root, "commit", "-q", "-m", "pr %d moves" % number)
    publish_pull(root, [number])
    return git_ok(root, "rev-parse", "HEAD").strip()


def build_queue(root, heads):
    """The queue file: `heads` as one queued batch. Each head is served on the origin, where the build reads the live head."""
    publish_pull(root, [n for n, _ in heads])
    return queue_file(heads, [(BUILD_BATCH, "queued", [n for n, _ in heads])])


def run_build(root, queue, shims=None, bodies=None):
    """The --build --own run over the queued members of the queue file `queue`, each with this session's link and the queued head. `bodies` is {number: text}, added
    under the link in that member's body. -> run_tool's four values."""
    with open(queue, encoding="utf-8") as f:
        doc = json.load(f)
    members = [m for b in doc["batches"] if b["state"] == "queued" for m in b["members"]]
    heads = {p["number"]: p["head"] for p in doc["prs"]}
    stub = reviewed_stub([(n, "lane lint") for n in members], heads, bodies={n: "%s\n\n%s" % (OWN_BODY, (bodies or {}).get(n, "")) for n in members})
    return run_reviewed_build(root, stub, members, shims=shims)


FRONT = 101  # the first batch row: the front PR, which merges alone and is no member (ruling 10:23 CST Nov 20)
MEMBERS = list(range(102, 112))  # ten batch rows behind the front, counted without the front
BATCH_ROWS = [(n, "lane lint") for n in [FRONT] + MEMBERS]  # eleven lane lint rows (heads with no proof yet), so the build runs under either reading of the count
OTHER_ROWS = [(112, "batch"), (113, "none"), (114, "blocked on #111")]  # rows whose act is not lane lint: a batch row holds a lint PASS and merges alone; each has a real head, so one folded in shows as a second parent
STACKED_BASE = "pr-99"  # a base ref that no open fixture PR holds as its head: a stacked PR on it reads act lane lint, not blocked on #N
STACKED = {101: STACKED_BASE, 106: STACKED_BASE}  # lane lint rows whose pull's base ref is not main: the lowest one takes the front slot on old code, the other sits mid-list
NO_PULL = 110  # a lane lint row in the middle of the twelve with no pull behind it: the reader names it, and the build exits 2 with no branch


def reviewed_stub(rows, heads, bases=None, no_pull=(), fail=None, bodies=None):
    """A stand-in for merge.reviewed_read (merge/merge_pr_ledger.py), with its signature. `rows` is [(number, act)] in number order, and `heads`
    {number: sha}, the heads the fixture serves. `bases` is {number: base ref} for each pull whose base is not main (default: main).
    `no_pull` numbers keep their ledger row but get no pull. `fail` is an exception the read raises before it fills anything. `bodies` is {number: pull request body}.
    It fills `ledger` with one row per pull request, with the keys the reader gives
    (number, act, owner, ageHours, red, blockedOn), and returns (lines, pulls, totals) with the pulls it read. Each call is kept in `.calls`."""
    def stub(h, cfgrel=None, facts=None, ledger=None):
        stub.calls.append(cfgrel)
        if fail is not None:
            raise fail
        if ledger is not None:
            ledger.extend({"number": n, "act": act, "owner": "batch runner" if act == "batch" else "lane", "ageHours": 1.0, "red": False,
                           "blockedOn": int(act.split("#")[1]) if act.startswith("blocked on") else None} for n, act in rows)
        pulls = [{"number": n, "head": {"sha": heads[n], "ref": "pr-%d" % n}, "base": {"ref": (bases or {}).get(n, "main")}, "draft": True,
                  "created_at": "2026-11-20T00:00:00Z", "updated_at": "2026-11-20T00:00:00Z", "labels": [], "body": (bodies or {}).get(n, "")} for n, _act in rows if n not in no_pull]
        lines = ["#%d pr-%d %s: %s" % (n, n, heads[n][:9], act) for n, act in rows]
        return lines, pulls, ["longest wait from a done record: 0.0h", "open PRs with no next act: 0"]
    stub.calls = []
    return stub


def run_reviewed_build(root, stub, own, shims=None, session=None, extra=(), caller_env=None):
    """The --build --own run over the listed `own` numbers, as the session `session` (default OWN_ID; "": a session with no id); `stub` stands in for
    merge.reviewed_read. -> run_tool's four values."""
    env = {"CLAUDE_CODE_HOST_SESSION_ID": OWN_ID if session is None else session}
    with unittest.mock.patch.dict(os.environ, env):
        return run_tool(None, root, clock=ticking_clock(), shims=shims, reviewed=stub, extra=BUILD_ARGS + ["--own"] + [str(n) for n in own] + list(extra), caller_env=caller_env)


def reviewed_fixture(rows, bases=None, no_pull=(), jobs=None, unreadable=(), files=None, served=None, bodies=None, edits=None):
    """A repo whose origin serves a head for each (number, act) of `rows`, and the stub of merge.reviewed_read over them. `jobs` is
    {number: [job]}: the runs of that member's head, which the gh shim serves. `unreadable` numbers whose runs the shim fails. `files`
    replace main's files (the stamp). `served` is more write_shims kwargs (served_queue: a merge queue). `bodies` is {number: body}; `edits` is {number: {path: text}},
    more files that PR adds. Every body names this session unless `bodies` says else. -> {root, heads, stub, shims, log, own}, `own` being every number
    but the lowest, the list the session names."""
    root = make_repo({"README.md": "x\n", **(files or {})}, checks=READY)
    numbers = [n for n, _act in rows]
    heads = {n: add_pr(root, n, {"f%d.txt" % n: "%d\n" % n, **(edits or {}).get(n, {})}) for n in numbers}
    publish_pull(root, numbers)
    stub = reviewed_stub(rows, heads, bases, no_pull=no_pull, bodies={n: OWN_BODY for n in numbers} if bodies is None else bodies)
    shims, log = write_shims(heads={heads[n]: list(js) for n, js in (jobs or {}).items()}, unreadable=[heads[n] for n in unreadable], **(served or {}))
    return {"root": root, "heads": heads, "stub": stub, "shims": shims, "log": log, "own": sorted(numbers)[1:]}


def build_run(fx, own=None):
    """The --own build over a reviewed_fixture, of `own` (default fx["own"]). -> (exit code, stdout, stderr, first-parent chain of the batch or None)."""
    base = git_ok(fx["root"], "rev-parse", "origin/main").strip()
    rc, out, err, _ci = run_reviewed_build(fx["root"], fx["stub"], fx["own"] if own is None else own, shims=fx["shims"])
    return rc, out, err, first_parent_chain(fx["root"], merge.integration_branch(BUILD_NAME), base)


def left_out_lines(out):
    """-> {member number: its line} for each `left out #N` line of a run."""
    found = {}
    for line in out.splitlines():
        m = LEFT_OUT.match(line)
        if m:
            found[int(m.group(1))] = line.strip()
    return found


def shown(out, err):
    """The last line a run printed, for a failure message: stdout, else stderr. argparse puts its refusal last."""
    lines = (out or err or "").strip().splitlines()
    return lines[-1][:160] if lines else "(no output)"


def branch_exists(root, branch):
    return git(root, "rev-parse", "--verify", "-q", "refs/heads/" + branch)[0] == 0


def first_parent_chain(root, branch, base):
    """-> the merges from `base` up the first parents of `branch`, oldest first, as (sha, first parent, second parent or None).
    None when `branch` does not exist."""
    rc, out = git(root, "rev-list", "--first-parent", "--parents", "%s..%s" % (base, branch))
    if rc:
        return None
    rows = [line.split() for line in out.splitlines() if line.strip()]
    return [(r[0], r[1] if len(r) > 1 else None, r[2] if len(r) > 2 else None) for r in reversed(rows)]


def printed_block(out):
    """-> (begin markers, end markers, block text). The block runs from the printed begin marker to the end marker. It is the freeze block
    the PR carries, and merge.parse_freeze reads nothing else of a body. The text is None unless the markers make exactly one pair."""
    lines = [line.rstrip("\r") for line in out.splitlines()]
    begins = [i for i, line in enumerate(lines) if line == merge.BATCH_BEGIN]
    ends = [i for i, line in enumerate(lines) if line == merge.BATCH_END]
    one_pair = len(begins) == 1 and len(ends) == 1 and ends[0] > begins[0]
    return len(begins), len(ends), "\n".join(lines[begins[0]:ends[0] + 1]) if one_pair else None


BATCH_RE = re.compile(r"^\s*batch\s+([^\s:(,]+)", re.I)


def batch_blocks(text):
    """-> (names in print order, {name: its lines}). A block starts at its `batch NAME` line and runs to the next one."""
    order, blocks, current = [], {}, None
    for line in text.splitlines():
        m = BATCH_RE.match(line)
        if m:
            current = m.group(1)
            order.append(current)
            blocks[current] = [line]
        elif current is not None:
            blocks[current].append(line)
    return order, blocks


def header_members(block):
    """The member numbers on a batch's header line, in the order printed."""
    return [int(n) for n in re.findall(r"#(\d+)", block[0])]


def value(block, label):
    """The text after `label:` on the first line of `block` that starts with that label, or None."""
    pat = re.compile(r"^\s*" + re.escape(label) + r"\s*[:=]\s*(.*?)\s*$", re.I)
    for line in block:
        m = pat.match(line)
        if m:
            return m.group(1)
    return None


def number_of(text):
    """The leading number of a value as a float, or None when it does not start with one."""
    m = re.match(r"^(\d+(?:\.\d+)?)\b", text or "")
    return float(m.group(1)) if m else None


def label_index(block, label):
    pat = re.compile(r"^\s*" + re.escape(label) + r"\s*[:=]", re.I)
    for i, line in enumerate(block):
        if pat.match(line):
            return i
    return None


def claims_pass(text):
    """The lines of `text` that claim a pass. A line that says not a pass, or no pass, is no claim."""
    return [line for line in text.splitlines() if PASS_WORD.search(line)]


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def imported_names(path):
    """The top-level module names a file imports, read from its AST."""
    names = set()
    for node in ast.walk(ast.parse(read(path))):
        if isinstance(node, ast.Import):
            names.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module.split(".")[0])
    return names


def merge_names_used(path):
    """The merge.py names a file reaches: `from merge import X`, and `merge.X` for `import merge`. Read from the AST."""
    tree = ast.parse(read(path))
    aliases, names = set(), set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == "merge":
            names.update(a.name for a in node.names)
        elif isinstance(node, ast.Import):
            aliases.update(a.asname or a.name for a in node.names if a.name == "merge")
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in aliases:
            names.add(node.attr)
    return names


def assert_six_in_order(test, block, name):
    idx = [label_index(block, label) for label in SIX]
    missing = [label for label, i in zip(SIX, idx) if i is None]
    test.assertFalse(missing, "batch %s lacks the number line(s): %s" % (name, ", ".join(missing)))
    test.assertEqual(idx, sorted(idx), "batch %s prints its six numbers out of the order the brief gives" % name)


def function_of(parent, node):
    """The name of the function a node sits in, or <module>. `parent` maps each node to its parent."""
    while node in parent:
        node = parent[node]
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            return node.name
    return "<module>"


class Controls(unittest.TestCase):
    """Green on the old code too. They prove the fixtures and the boundary, so a red elsewhere is the tool's and not the harness's."""

    def test_control_two_heads_editing_one_line_conflict_in_git(self):
        root = make_repo({"x.txt": "line a\n"})
        one = add_pr(root, 1, {"x.txt": "line b\n"})
        two = add_pr(root, 2, {"x.txt": "line c\n"})
        rc, out = git(root, "merge-tree", "--write-tree", "--name-only", "--no-messages", one, two)
        self.assertEqual(rc, 1, "git merge-tree of two heads that edit one line must exit 1 (conflict): %s" % out.strip())
        self.assertIn("x.txt", out, "the conflict must name x.txt")

    def test_control_merge_py_imports_the_tool_only_inside_combine_hint(self):
        """merge.py reaches the combine train only inside combine_hint, lazily. A merge decision never depends on the dry tool, so no import of it may
        sit at module level or in another function, in merge.py or in a family file. Read with ast: an import in any function but combine_hint, or at module level, is a failure."""
        def names_tool(node):
            if isinstance(node, ast.Import):
                return any(a.name.split(".")[0] == "combine_train" for a in node.names)
            return isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0] == "combine_train"

        imports = []  # (file, line, function) of each import of the tool in a merge tool source
        for rel, text in merge_tool_copy.source_texts(os.path.dirname(HERE)):
            tree = ast.parse(text, rel)
            parent = {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}
            imports += [(rel, node.lineno, function_of(parent, node)) for node in ast.walk(tree) if names_tool(node)]
        self.assertIn(("merge/merge.py", "combine_hint"), [(rel, where) for rel, _line, where in imports],
                      "scope: merge.py imports the tool in no function but combine_hint, so this control reads the wrong place: %s" % imports)
        outside = [(rel, line, where) for rel, line, where in imports if (rel, where) != ("merge/merge.py", "combine_hint")]
        self.assertEqual(outside, [], "a merge tool source imports the tool outside merge.py's combine_hint, at (file, line, function): %s" % outside)


    def test_control_pass_reader_sees_the_tool_pass_word_ok(self):
        self.assertTrue(claims_pass("batch Q (queued, folded): #3\nround 1, leading tip #3: fast checks ok"),
                        "claims_pass does not read 'fast checks ok' as a pass claim, so the no-pass asserts miss the tool's pass wording")

    def test_control_pass_reader_skips_not_ok(self):
        self.assertEqual(claims_pass("round 1, leading tip #3: fast checks not ok"), [],
                         "claims_pass reads 'not ok' as a pass claim")


class ToolReadsTheFreezeThroughParse(unittest.TestCase):
    """combine_train reads the Lane and Dropped lines of an integration PR through merge.parse_freeze, the one home of the freeze grammar. A copy of
    the grammar in the tool drifts from the merge tool's reader, so integration_counts calls merge.parse_freeze and keeps no Lane or Dropped pattern."""

    def test_integration_counts_reads_through_parse_freeze_and_keeps_no_pattern_of_its_own(self):
        tree = ast.parse(read(TOOL))
        found = [node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name == "integration_counts"]
        self.assertEqual(len(found), 1, "scope: combine_train names no integration_counts reader, so this case reads nothing")
        calls = [n for n in ast.walk(found[0]) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "parse_freeze"
                 and isinstance(n.func.value, ast.Name) and n.func.value.id == "merge"]
        self.assertTrue(calls, "integration_counts does not call merge.parse_freeze, so the freeze grammar has a second home in the tool")
        own = [n.lineno for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value.startswith(("Lane:", "Dropped:"))]
        self.assertEqual(own, [], "combine_train keeps a Lane or Dropped pattern of its own, at lines %s, so the freeze grammar has a second home" % own)


class NoPushNoReadyNoMerge(unittest.TestCase):
    def test_full_run_makes_no_git_push_and_no_gh_pr_ready_or_pr_merge_call(self):
        root = make_repo({"README.md": "x\n"}, checks=READY)
        heads = [(101, add_pr(root, 101, {"f101.txt": "1\n"})),
                 (102, add_pr(root, 102, {"x.txt": "line b\n"})),
                 (103, add_pr(root, 103, {"x.txt": "line c\n"}))]
        queue = queue_file(heads, [("B1", "in-ci", [101]), ("B2", "queued", [102, 103])])
        shims, shim_log = write_shims()
        rc, out, err, ci = run_tool(queue, root, clock=ticking_clock(), shims=shims)
        shim = calls(shim_log)
        git_calls = [c[1:] for c in shim if c[0] == "git"]
        self.assertTrue(git_calls, "the tool made no git call, so the no-push check below proves nothing")
        self.assertTrue(ci, "the tool never reached the fast checks, so this is not a full run")
        self.assertEqual([a for a in git_calls if "push" in a], [], "the tool ran git push")
        gh_calls = [c[1:] for c in shim if c[0] == "gh"]
        self.assertEqual([a for a in gh_calls if a[:2] == ["pr", "ready"]], [], "the tool ran gh pr ready")
        self.assertEqual([a for a in gh_calls if a[:2] == ["pr", "merge"]], [], "the tool ran gh pr merge")


class FrozenBatches(unittest.TestCase):
    def test_frozen_batches_keep_their_member_lists_after_a_fold(self):
        root = make_repo({"README.md": "x\n"}, checks=READY)
        heads = [(n, add_pr(root, n, {"f%d.txt" % n: "%d\n" % n})) for n in range(101, 107)]
        queue = queue_file(heads, [("B1", "in-ci", [101, 102]), ("B2", "next-in-line", [103]),
                                   ("B3", "queued", [104, 105]), ("B4", "queued", [106])])
        rc, out, err, ci = run_tool(queue, root, clock=ticking_clock())
        order, blocks = batch_blocks(out)
        self.assertIn("B1", blocks, "no batch B1 line in the output: %r" % order)
        self.assertIn("B2", blocks, "no batch B2 line in the output: %r" % order)
        self.assertEqual(len(order), 3, "two frozen batches and one fold of the queued ones make 3 batch lines, got %r" % order)
        self.assertEqual(header_members(blocks["B1"]), [101, 102], "the in-ci batch B1 changed after the fold")
        self.assertEqual(header_members(blocks["B2"]), [103], "the next-in-line batch B2 changed after the fold")
        self.assertEqual(value(blocks["B1"], "members left out"), "0", "the in-ci batch B1 lost a member")
        self.assertEqual(value(blocks["B2"], "members left out"), "0", "the next-in-line batch B2 lost a member")
        folded = [n for n in order if n not in ("B1", "B2")][0]
        self.assertEqual(sorted(header_members(blocks[folded])), [104, 105, 106],
                         "the queued batches must fold into one batch of members 104, 105 and 106")


class FoldRounds(unittest.TestCase):
    """Clean members fold pairwise in rounds: ceil(log2 n) rounds and n-1 merges. One member makes no round and no merge."""

    def _fold(self, members, rounds):
        root = make_repo({"README.md": "x\n"}, checks=READY)
        heads = [(n, add_pr(root, n, {"f%d.txt" % n: "%d\n" % n})) for n in range(1, members + 1)]
        queue = queue_file(heads, [("Q", "queued", list(range(1, members + 1)))])
        rc, out, err, ci = run_tool(queue, root, clock=ticking_clock())
        order, blocks = batch_blocks(out)
        self.assertEqual(order, ["Q"], "one queued batch of %d members must print one batch line, got %r" % (members, order))
        block = blocks["Q"]
        self.assertEqual(number_of(value(block, "members in")), members, "members in for %d members" % members)
        self.assertEqual(number_of(value(block, "dry rounds")), rounds, "dry rounds for %d clean members" % members)
        self.assertEqual(value(block, "members left out"), "0", "a clean fold of %d members left one out" % members)
        clash = value(block, "clash rate") or ""
        if members > 1:
            self.assertEqual(clash, "0/%d" % (members - 1), "a clean fold of %d members makes %d merges and none clash" % (members, members - 1))
        else:
            self.assertTrue(clash.startswith("n/a"), "one member makes no merge, so its clash rate is n/a, not 0: %r" % clash)
        return ci, block

    def test_eight_members_fold_in_three_rounds(self):
        ci, block = self._fold(8, 3)
        self.assertGreaterEqual(len([c for c in ci if "checks" in c]), 3, "the fast checks must run each round: 3 rounds")
        self.assertGreater(number_of(value(block, "dry-round minutes")) or 0, 0, "the dry-round minutes come from the injected clock and must be measured")

    def test_five_members_fold_in_three_rounds(self):
        self._fold(5, 3)

    def test_one_member_makes_no_round(self):
        self._fold(1, 0)


class SixNumbers(unittest.TestCase):
    def test_each_batch_prints_the_six_numbers_in_order_with_unmeasured_ones_named(self):
        root = make_repo({"x.txt": "line a\n", "README.md": "x\n"}, checks=READY)
        heads = [(1, add_pr(root, 1, {"x.txt": "line b\n"})),
                 (2, add_pr(root, 2, {"x.txt": "line c\n"})),
                 (3, add_pr(root, 3, {"f3.txt": "3\n"}))]
        queue = queue_file(heads, [("R", "in-ci", [3]), ("Q", "queued", [1, 2])])
        rc, out, err, ci = run_tool(queue, root, clock=ticking_clock())
        order, blocks = batch_blocks(out)
        self.assertEqual(sorted(order), ["Q", "R"], "each batch must print its own line: got %r" % order)
        q, r = blocks["Q"], blocks["R"]
        assert_six_in_order(self, q, "Q")
        assert_six_in_order(self, r, "R")
        self.assertEqual(value(q, "CI minutes"), "n/a (dry run)", "CI minutes is never measured in a dry run")
        self.assertEqual(value(r, "CI minutes"), "n/a (dry run)", "CI minutes is never measured in a dry run")
        self.assertEqual(value(q, "lint minutes"), "n/a (not run)", "lint minutes without --lint must say not run")
        self.assertEqual(number_of(value(q, "members in")), 2, "batch Q members in")
        self.assertEqual(number_of(value(q, "members left out")), 1, "batch Q members left out: one of the two clashing members")
        self.assertEqual(value(q, "clash rate"), "1/1", "batch Q clash rate: one merge tried, and it left one out")
        self.assertGreater(number_of(value(q, "dry-round minutes")) or 0, 0, "batch Q dry-round minutes come from the injected clock")
        r_clash = value(r, "clash rate") or ""
        self.assertTrue(r_clash.startswith("n/a"), "batch R has one member, no pair tried: its clash rate is n/a, never 0: %r" % r_clash)

    def test_lint_minutes_measured_only_when_the_lint_flag_is_given(self):
        root = make_repo({"README.md": "x\n"}, checks=READY)
        heads = [(3, add_pr(root, 3, {"f3.txt": "3\n"})), (4, add_pr(root, 4, {"f4.txt": "4\n"}))]
        queue = queue_file(heads, [("Q", "queued", [3, 4])])
        rc, out, err, ci = run_tool(queue, root, clock=ticking_clock())
        self.assertEqual(value(batch_blocks(out)[1]["Q"], "lint minutes"), "n/a (not run)", "no --lint: lint minutes must say not run")
        self.assertEqual([c for c in ci if "--lint" in c], [], "no --lint: the tool must not run the lint")
        rc, out, err, ci = run_tool(queue, root, lint=True, clock=ticking_clock())
        lint = value(batch_blocks(out)[1]["Q"], "lint minutes") or ""
        self.assertIsNotNone(number_of(lint), "--lint on a passing lint: lint minutes must be a measured number, got %r" % lint)
        self.assertEqual(len([c for c in ci if "--lint" in c]), 1, "--lint: one lint call for the one batch, on its final tree")

    def test_header_line_names_the_readings_no_push_and_dry(self):
        root = make_repo({"README.md": "x\n"}, checks=READY)
        heads = [(3, add_pr(root, 3, {"f3.txt": "3\n"}))]
        queue = queue_file(heads, [("Q", "queued", [3])])
        rc, out, err, ci = run_tool(queue, root, clock=ticking_clock())
        header = (out.splitlines() or [""])[0].lower()
        for word in ("reading", "no push", "dry"):
            self.assertIn(word, header, "the first line must name the readings used, no push and dry; it lacks %r: %r" % (word, header))


class FastChecks(unittest.TestCase):
    def test_no_home_prints_unknown_exits_2_and_claims_no_pass(self):
        root = make_repo({"README.md": "x\n"})
        heads = [(3, add_pr(root, 3, {"f3.txt": "3\n"}))]
        queue = queue_file(heads, [("Q", "queued", [3])])
        rc, out, err, ci = run_tool(queue, root, clock=ticking_clock())
        self.assertIn(NO_HOME, out, "a fast check with no home must print: %s" % NO_HOME)
        self.assertEqual(claims_pass(out), [], "a fast check with no home must not claim pass")
        self.assertEqual(rc, 2, "an unknown fast check must exit 2")

    def test_check_that_cannot_run_exits_2_and_claims_no_pass(self):
        root = make_repo({"README.md": "x\n"}, checks=READY)
        heads = [(3, add_pr(root, 3, {"f3.txt": "3\n"}))]
        queue = queue_file(heads, [("Q", "queued", [3])])
        rc, out, err, ci = run_tool(queue, root, mode="unknown", clock=ticking_clock())
        self.assertIn("unknown", out.lower(), "a check that cannot run must read unknown")
        self.assertEqual(claims_pass(out), [], "a check that cannot run must not claim pass")
        self.assertEqual(rc, 2, "a check that cannot run must exit 2")

    def test_missing_ci_job_exits_2_and_claims_no_pass(self):
        root = make_repo({"README.md": "x\n"}, checks=READY)
        heads = [(3, add_pr(root, 3, {"f3.txt": "3\n"}))]
        queue = queue_file(heads, [("Q", "queued", [3])])
        absent = os.path.join(scratch("absent-"), "bin", "ci-job")
        rc, out, err, ci = run_tool(queue, root, ci_job=absent, clock=ticking_clock())
        self.assertEqual(claims_pass(out), [], "a fast check whose ci-job cannot run must not claim pass")
        self.assertEqual(rc, 2, "a fast check whose ci-job cannot run must exit 2")

    def test_failed_check_names_its_step_and_exits_1(self):
        root = make_repo({"README.md": "x\n"}, checks=READY)
        heads = [(3, add_pr(root, 3, {"f3.txt": "3\n"}))]
        queue = queue_file(heads, [("Q", "queued", [3])])
        rc, out, err, ci = run_tool(queue, root, mode="fail", clock=ticking_clock())
        self.assertIn("FAIL", out, "a failed fast check must print FAIL")
        self.assertIn(READY[0], out, "a failed fast check must name its step: %s" % READY[0])
        self.assertEqual(rc, 1, "a failed fast check must exit 1")


class FastChecksByJob(unittest.TestCase):
    """A qualified ready check (`<job>:<step>`) runs in its own job's ci-job run, and the bare ones in job checks. Each run names only its own steps."""
    QUALIFIED = "checks-rest:project-ops skill scaffold suite"
    JOB_STEPS = {"checks": ["STE lint", "split guard"], "checks-rest": ["project-ops skill scaffold suite"]}

    def _run_one_member(self, checks, job_steps):
        root = make_repo({"README.md": "x\n"}, checks=checks)
        heads = [(3, add_pr(root, 3, {"f3.txt": "3\n"}))]
        queue = queue_file(heads, [("Q", "queued", [3])])
        return run_tool(queue, root, clock=ticking_clock(), job_steps=job_steps)

    def test_qualified_check_runs_in_its_own_job_and_the_fold_passes(self):
        rc, out, err, ci = self._run_one_member(["STE lint", self.QUALIFIED], self.JOB_STEPS)
        self.assertTrue(ci, "the tool never reached ci-job, so this proves nothing")
        self.assertEqual(sorted(c[0] for c in ci), ["checks", "checks-rest"],
                         "ci-job ran for jobs %r; a qualified ready check needs its own ci-job run for its job, one run per job of readyChecks"
                         % [c[0] for c in ci])
        by_job = {c[0]: step_names(c) for c in ci}
        self.assertEqual(by_job["checks"], ["STE lint"], "the checks job's ci-job run must name only its own bare step, not the qualified one")
        self.assertEqual(by_job["checks-rest"], ["project-ops skill scaffold suite"],
                         "the checks-rest job's ci-job run must name only its own step, as bare name")
        self.assertEqual(rc, 0, "a fold whose both job runs pass must exit 0, got %r" % rc)
        self.assertTrue(any("fast checks ok" in line for line in out.splitlines()),
                        "a fold whose both job runs pass must print fast checks ok: %s" % out)

    def test_bare_only_ready_checks_run_one_checks_job_run_and_pass(self):
        rc, out, err, ci = self._run_one_member(READY[:2], {"checks": READY[:2]})
        self.assertTrue(ci, "the tool never reached ci-job, so this proves nothing")
        self.assertEqual([(c[0], step_names(c)) for c in ci], [("checks", READY[:2])],
                         "bare-only ready checks must run one ci-job run for job checks with all of them")
        self.assertEqual(rc, 0, "bare-only ready checks that pass must exit 0, got %r" % rc)
        self.assertTrue(any("fast checks ok" in line for line in out.splitlines()),
                        "bare-only ready checks that pass must print fast checks ok: %s" % out)


class LintMinutes(unittest.TestCase):
    def test_lint_that_cannot_finish_prints_unknown_not_an_elapsed_time(self):
        root = make_repo({"README.md": "x\n"}, checks=READY)
        heads = [(3, add_pr(root, 3, {"f3.txt": "3\n"})), (4, add_pr(root, 4, {"f4.txt": "4\n"}))]
        queue = queue_file(heads, [("Q", "queued", [3, 4])])
        rc, out, err, ci = run_tool(queue, root, mode="unknown", lint=True, clock=ticking_clock(step=0.001))
        order, blocks = batch_blocks(out)
        self.assertEqual(order, ["Q"], "one queued batch must print one batch line, got %r" % order)
        lint = value(blocks["Q"], "lint minutes") or ""
        self.assertTrue(lint.startswith("unknown"),
                        "a lint that cannot finish is unmeasured: its minutes must print unknown, not an elapsed time: %r" % lint)


class FetchLockLoss(unittest.TestCase):
    """combine_train.git's fetch loses a ref lock to another session's fetch: one retry, and no other."""

    def test_a_fetch_retries_one_lost_ref_lock_and_no_other_failure(self):
        import combine_train  # imported here, as run_tool does
        for name, replies, code, tries in (("lock then pass", ("lock", "ok"), 0, 2), ("two lost locks", ("lock", "lock"), 1, 2),
                                           ("another failure", ("other",), 128, 1)):
            with self.subTest(name):
                fetches, stub = lock_fetch.scripted(replies, combine_train._nowindow.run)
                with unittest.mock.patch.object(combine_train._nowindow, "run", stub), \
                        unittest.mock.patch.object(git_reads, "FETCH_LOCK_PAUSE", 0):
                    answer = combine_train.git(HERE, "fetch", "-q", "origin")
                self.assertEqual((answer[0], len(fetches)), (code, tries), "%s: (exit code, fetches)" % name)
                self.assertEqual(answer[2], lock_fetch.ANSWERS[replies[-1]][1].strip(), "%s: not git's last error text" % name)


class MissingGit(unittest.TestCase):
    """A git that is not on PATH is a run that cannot start: exit 2, and one unknown line that names git, with no traceback."""

    def _run_without_git(self):
        root = make_repo({"README.md": "x\n"}, checks=READY)
        heads = [(3, add_pr(root, 3, {"f3.txt": "3\n"}))]
        queue = queue_file(heads, [("Q", "queued", [3])])
        env = dict(os.environ, PATH=scratch("no-git-"))  # an empty folder on PATH: no git
        return subprocess.run([sys.executable, TOOL, "--queue", queue, "--root", root], capture_output=True, text=True, env=env)

    def test_missing_git_exits_2(self):
        r = self._run_without_git()
        self.assertEqual(r.returncode, 2, "a git that cannot start is cannot-run: exit 2, got %d" % r.returncode)

    def test_missing_git_prints_no_traceback(self):
        r = self._run_without_git()
        self.assertNotIn("Traceback", r.stderr, "a missing git escapes as a Python traceback; it must print one unknown line")

    def test_missing_git_refusal_is_one_unknown_line_naming_git(self):
        r = self._run_without_git()
        refusal = [line for line in r.stdout.splitlines() if line.startswith("unknown") and "git" in line]
        self.assertTrue(refusal, "a missing git must print one unknown line that names git: stdout %r" % r.stdout)


class ClashLeavesByName(unittest.TestCase):
    def test_clashing_member_leaves_by_name_with_its_conflicting_path(self):
        root = make_repo({"x.txt": "line a\n"}, checks=READY)
        heads = [(1, add_pr(root, 1, {"x.txt": "line b\n"})), (2, add_pr(root, 2, {"x.txt": "line c\n"}))]
        queue = queue_file(heads, [("Q", "queued", [1, 2])])
        rc, out, err, ci = run_tool(queue, root, clock=ticking_clock())
        order, blocks = batch_blocks(out)
        self.assertEqual(order, ["Q"], "one queued batch must print one batch line, got %r" % order)
        block = blocks["Q"]
        self.assertEqual(number_of(value(block, "members left out")), 1, "one of the two clashing members must be left out")
        named = [line for line in block if re.search(r"#2\b", line) and "x.txt" in line]
        self.assertTrue(named, "the left-out member must be named by PR number (#2) with its conflicting path (x.txt): %r" % block)


class RetryBranch(unittest.TestCase):
    """A later side of several members that clashes as a group is retried one member at a time, so only the clashing member leaves.
    This reaches the retry branch of Fold.pair: deleting that branch turns this case red."""

    def test_clashing_group_retries_each_member_and_only_the_clashing_one_leaves(self):
        root = make_repo({"x.txt": "line a\n", "README.md": "x\n"}, checks=READY)
        heads = [(1, add_pr(root, 1, {"x.txt": "line 1\n"})),
                 (2, add_pr(root, 2, {"f2.txt": "2\n"})),
                 (3, add_pr(root, 3, {"x.txt": "line 3\n"})),
                 (4, add_pr(root, 4, {"f4.txt": "4\n"}))]
        queue = queue_file(heads, [("Q", "queued", [1, 2, 3, 4])])
        rc, out, err, ci = run_tool(queue, root, clock=ticking_clock())
        order, blocks = batch_blocks(out)
        self.assertEqual(order, ["Q"], "one queued batch must print one batch line, got %r" % order)
        block = blocks["Q"]
        self.assertEqual(header_members(block), [1, 2, 4],
                         "the group #3 #4 clashes with #1 #2 on #3, so its retry must keep #4 and leave #3: the batch must fold to #1 #2 #4")
        self.assertEqual(number_of(value(block, "members left out")), 1, "one member leaves: only the clashing #3, not the group")
        named = [line for line in block if re.search(r"left out #3\b", line) and "x.txt" in line]
        self.assertTrue(named, "the left-out #3 must name its conflicting path x.txt: %r" % block)


class ClashRate(unittest.TestCase):
    def test_clash_rate_is_members_left_out_over_pairs_tried(self):
        root = make_repo({"x.txt": "line a\n", "README.md": "x\n"}, checks=READY)
        heads = [(1, add_pr(root, 1, {"x.txt": "line 1\n"})),
                 (2, add_pr(root, 2, {"x.txt": "line 2\n"})),
                 (3, add_pr(root, 3, {"x.txt": "line 3\n"})),
                 (4, add_pr(root, 4, {"f4.txt": "4\n"}))]
        queue = queue_file(heads, [("Q", "queued", [1, 2, 3, 4])])
        rc, out, err, ci = run_tool(queue, root, clock=ticking_clock())
        order, blocks = batch_blocks(out)
        self.assertEqual(order, ["Q"], "one queued batch must print one batch line, got %r" % order)
        block = blocks["Q"]
        self.assertEqual(number_of(value(block, "members left out")), 2, "#2 and #3 clash with #1, so 2 members are left out")
        self.assertEqual(value(block, "clash rate"), "2/5",
                         "the clash rate must be members left out over pairs tried (2 of 5), not every conflicting merge (3)")


class MainClash(unittest.TestCase):
    """Each queued member is merge-tested against origin/main before it pairs (reading f). A member that clashes with main leaves by name,
    with its paths and `(clash with main)`, and its merges with main are no pair tried. origin/main moves after the PRs are cut, so
    a tool that read root's own main would not see the clash."""

    def _main_moved_past_pr1(self):
        root = make_repo({"x.txt": "line a\n", "README.md": "x\n"}, checks=READY)
        heads = [(1, add_pr(root, 1, {"x.txt": "line b\n"})),
                 (2, add_pr(root, 2, {"f2.txt": "2\n"})),
                 (3, add_pr(root, 3, {"f3.txt": "3\n"}))]
        advance_main(root, {"x.txt": "line m\n"})
        return root, queue_file(heads, [("Q", "queued", [1, 2, 3])])

    def test_member_that_clashes_with_main_leaves_by_name_with_its_path(self):
        root, queue = self._main_moved_past_pr1()
        rc, out, err, ci = run_tool(queue, root, clock=ticking_clock())
        order, blocks = batch_blocks(out)
        self.assertEqual(order, ["Q"], "one queued batch must print one batch line, got %r" % order)
        named = [line for line in blocks["Q"] if re.search(r"left out #1\b", line) and "x.txt" in line and "(clash with main)" in line]
        self.assertTrue(named, "#1 clashes with main on x.txt: it must leave by name with its path and (clash with main): %r" % blocks["Q"])

    def test_merges_with_main_are_not_pairs_tried(self):
        root, queue = self._main_moved_past_pr1()
        rc, out, err, ci = run_tool(queue, root, clock=ticking_clock())
        order, blocks = batch_blocks(out)
        self.assertEqual(order, ["Q"], "one queued batch must print one batch line, got %r" % order)
        self.assertEqual(value(blocks["Q"], "clash rate"), "0/1",
                         "the only pair tried is #2 with #3, and it is clean: the merge of #1 with main must not count as a pair")

    def test_header_names_reading_f(self):
        root, queue = self._main_moved_past_pr1()
        rc, out, err, ci = run_tool(queue, root, clock=ticking_clock())
        header = (out.splitlines() or [""])[0]
        self.assertIn("(f)", header, "the header must name reading (f), the test of each member against main: %r" % header)


class ExitCodes(unittest.TestCase):
    def test_exit_0_when_members_fold_clean_and_checks_pass(self):
        root = make_repo({"README.md": "x\n"}, checks=READY)
        heads = [(n, add_pr(root, n, {"f%d.txt" % n: "%d\n" % n})) for n in (1, 2, 3)]
        queue = queue_file(heads, [("Q", "queued", [1, 2, 3])])
        rc, out, err, ci = run_tool(queue, root, clock=ticking_clock())
        order, blocks = batch_blocks(out)
        self.assertEqual(order, ["Q"], "a clean run must still print its batch line: got %r" % order)
        self.assertTrue(ci, "a clean run with a home for the checks must run them")
        self.assertEqual(rc, 0, "clean members with passing checks must exit 0")

    def test_exit_1_when_a_member_is_left_out(self):
        root = make_repo({"x.txt": "line a\n"}, checks=READY)
        heads = [(1, add_pr(root, 1, {"x.txt": "line b\n"})), (2, add_pr(root, 2, {"x.txt": "line c\n"}))]
        queue = queue_file(heads, [("Q", "queued", [1, 2])])
        rc, out, err, ci = run_tool(queue, root, clock=ticking_clock())
        self.assertEqual(rc, 1, "a member left out must exit 1")

    def test_exit_2_when_the_queue_file_is_missing(self):
        self.assertTrue(os.path.exists(TOOL), "the tool file is absent, so this run proves nothing: %s" % TOOL)
        root = make_repo({"README.md": "x\n"}, checks=READY)
        absent = os.path.join(scratch("absent-"), "queue.json")
        r = subprocess.run([sys.executable, TOOL, "--queue", absent, "--root", root], capture_output=True, text=True)
        self.assertEqual(r.returncode, 2, "a queue file that cannot be read is cannot-run: exit 2, got %d" % r.returncode)
        self.assertIn(absent, r.stdout + r.stderr, "a missing queue file must be named in the refusal")


class EmptyQueue(unittest.TestCase):
    def test_empty_queue_prints_a_header_and_no_batch_and_exits_0(self):
        root = make_repo({"README.md": "x\n"}, checks=READY)
        queue = queue_file([], [])
        rc, out, err, ci = run_tool(queue, root, clock=ticking_clock())
        self.assertTrue(out.strip(), "an empty queue must still print the header line; the tool printed nothing")
        self.assertEqual(batch_blocks(out)[0], [], "an empty queue has no batch to print")
        self.assertEqual(rc, 0, "an empty queue has nothing left out and nothing failed: exit 0")


class MergeWrapperOnly(unittest.TestCase):
    def test_tool_reaches_merge_py_only_through_the_git_wrapper_and_the_one_ci_job_run(self):
        self.assertTrue(os.path.exists(TOOL), "the tool file is absent: %s" % TOOL)
        used = merge_names_used(TOOL)
        self.assertTrue(used, "the tool uses no merge.py helper, so its dry folds do not go through merge.merge_tree")
        self.assertTrue(used & {"merge_tree", "conflicting_files"},
                        "the dry folds must use merge.merge_tree or merge.conflicting_files, it uses %s" % sorted(used))
        self.assertLessEqual(used, GIT_WRAPPERS,
                             "the tool reaches into merge.py beyond the git wrapper and the one ci-job run: %s" % sorted(used - GIT_WRAPPERS))


class BuildControls(unittest.TestCase):
    """Green on the old code too: the fixtures fold the way the dry run reads them, so a red elsewhere is the build's."""

    def test_control_twelve_member_queue_folds_clean_in_the_dry_run(self):
        root = make_repo({"README.md": "x\n"}, checks=READY)
        queue = build_queue(root, add_members(root, TWELVE))
        rc, out, err, _ci = run_tool(queue, root, clock=ticking_clock())
        self.assertIn("members in: 12", out, "the dry run does not read 12 members in: %s" % shown(out, err))
        self.assertIn("members left out: 0", out, "the dry run leaves a member of the clean 12-member fixture out")

    def test_control_clash_with_newest_main_leaves_by_name_in_the_dry_run(self):
        root = make_repo({"README.md": "x\n", "shared.txt": "line a\n"}, checks=READY)
        clash = TWELVE[-1]
        heads = add_members(root, TWELVE[:-1]) + [(clash, add_pr(root, clash, {"shared.txt": "line b\n"}))]
        queue = build_queue(root, heads)
        advance_main(root, {"shared.txt": "line c\n"})
        rc, out, err, _ci = run_tool(queue, root, clock=ticking_clock())
        self.assertIn(clash, left_out_lines(out), "the dry run does not leave #%d out by name when it clashes with main: %s" % (clash, shown(out, err)))

    def test_a_session_builds_a_train_from_the_prs_it_names(self):
        fx = own_fixture([(n, "lane lint") for n in range(301, 307)], {302, 303, 304})
        rc, out, err, chain = run_own(fx, [302, 303, 304])
        self.assertEqual(rc, 0, "a build of the session's own three PRs exits %s, not 0: %s" % (rc, shown(out, err)))
        self.assertIsNotNone(chain, "the build left no branch; the run ended with: %s" % shown(out, err))
        self.assertEqual([p2 for _s, _p1, p2 in chain], [fx["heads"][n] for n in (302, 303, 304)], "the batch is not the session's own three PRs: %s" % shown(out, err))


class BuildChain(unittest.TestCase):
    """Twelve members build a first-parent chain of no-ff merges onto the newest main, in queue order (roadmap step combine-train-build)."""

    def test_twelve_members_build_a_first_parent_chain_of_no_ff_merges(self):
        root = make_repo({"README.md": "x\n"}, checks=READY)
        heads = add_members(root, TWELVE)
        queue = build_queue(root, heads)
        base = git_ok(root, "rev-parse", "origin/main").strip()
        rc, out, err, _ci = run_build(root, queue)
        self.assertEqual(rc, 0, "a clean 12-member build exits %s, not 0: %s" % (rc, shown(out, err)))
        branch = merge.integration_branch(BUILD_NAME)
        chain = first_parent_chain(root, branch, base)
        self.assertIsNotNone(chain, "the build left no %s branch in the root; the run ended with: %s" % (branch, shown(out, err)))
        self.assertEqual(len(chain), 12, "%s holds %d commits above origin/main, not 12 merges; the run ended with: %s" % (branch, len(chain), shown(out, err)))
        self.assertTrue(all(p2 for _sha, _p1, p2 in chain), "%s has a commit on its first-parent chain with one parent: not a no-ff merge" % branch)
        self.assertEqual(chain[0][1], base, "the chain does not start at origin/main: its oldest merge's first parent is another commit")
        self.assertEqual([p1 for _s, p1, _p2 in chain[1:]], [s for s, _p1, _p2 in chain[:-1]], "the first parents do not chain: a merge does not sit on the one before it")
        self.assertEqual([p2 for _s, _p1, p2 in chain], [h for _n, h in heads], "the second parents are not the 12 member heads in queue order")


class BuildOfAnySize(unittest.TestCase):
    """The build is explicit: a runner or the owner who asks for --build gets one, of any size. The count is ruled out and the verdict gates only the
    hints, so no build prints 'merge alone' from a count (decision session-tiers, item 2)."""

    def build_of(self, count):
        root = make_repo({"README.md": "x\n"}, checks=READY)
        queue = build_queue(root, add_members(root, list(range(101, 101 + count))))
        rc, out, err, _ci = run_build(root, queue)
        return root, rc, out, err

    def assert_builds(self, count):
        root, rc, out, err = self.build_of(count)
        alone = [line for line in out.splitlines() if "merge alone" in line]
        self.assertEqual(alone, [], "%d members print 'merge alone' from a count: %s" % (count, shown(out, err)))
        self.assertNotEqual(rc, 3, "%d members exit 3, the merge-alone code: %s" % (count, shown(out, err)))
        self.assertTrue(branch_exists(root, merge.integration_branch(BUILD_NAME)), "%d members made no integration branch: %s" % (count, shown(out, err)))

    def test_three_members_build_and_print_no_merge_alone(self):
        self.assert_builds(3)

    def test_nine_members_build_and_print_no_merge_alone(self):
        self.assert_builds(9)


class BuildOneNamedAlone(unittest.TestCase):
    """One named pull request is no batch: the run prints `merge alone`, exits 3 and builds no branch."""

    def test_one_named_pr_prints_merge_alone_and_builds_no_branch(self):
        root = make_repo({"README.md": "x\n"}, checks=READY)
        queue = build_queue(root, add_members(root, TWELVE[:1]))
        rc, out, err, _ci = run_build(root, queue)
        self.assertTrue(any("merge alone" in line for line in out.splitlines()), "one named PR prints no 'merge alone' line; the run ended with: %s" % shown(out, err))
        self.assertEqual(rc, 3, "one named PR exits %s, not 3 (merge alone has its own exit code): %s" % (rc, shown(out, err)))
        alone = [line for line in out.splitlines() if "merge alone" in line]
        self.assertTrue(alone and "no integration branch built" in alone[0], "the merge alone line does not say 'no integration branch built': %s" % shown(out, err))
        self.assertFalse(branch_exists(root, merge.integration_branch(BUILD_NAME)), "one named PR made an integration branch")


class BuildLeavesMovedHeadByName(unittest.TestCase):
    """A member whose live head moved after it was queued leaves by name; the chain keeps the other eleven and neither head of that member."""

    def test_member_whose_live_head_moved_since_folding_leaves_by_name(self):
        root = make_repo({"README.md": "x\n"}, checks=READY)
        heads = add_members(root, TWELVE)
        queue = build_queue(root, heads)
        moved_number, folded = TWELVE[-1], heads[-1][1]
        moved = move_pr(root, moved_number, {"f%d.txt" % moved_number: "moved\n"})
        rc, out, err, _ci = run_build(root, queue)
        self.assertEqual(rc, 1, "a build that leaves #%d out for a moved head exits %s, not 1: %s" % (moved_number, rc, shown(out, err)))
        self.assertIn(moved_number, left_out_lines(out), "the build did not leave #%d out by name though its live head moved; the run ended with: %s" % (moved_number, shown(out, err)))
        base = git_ok(root, "rev-parse", "origin/main").strip()
        chain = first_parent_chain(root, merge.integration_branch(BUILD_NAME), base)
        self.assertIsNotNone(chain, "the build left no %s branch in the root, so the other members cannot be checked" % merge.integration_branch(BUILD_NAME))
        self.assertEqual(len(chain), 11, "the batch holds %d merges, not the 11 members whose heads did not move" % len(chain))
        seconds = [p2 for _s, _p1, p2 in chain]
        self.assertNotIn(folded, seconds, "the queued head of #%d is a second parent though its live head moved" % moved_number)
        self.assertNotIn(moved, seconds, "the moved live head of #%d is a second parent of the batch" % moved_number)


class BuildLeavesClashByName(unittest.TestCase):
    """A member that clashes with the newest main leaves by name with its path. No conflict is fixed by hand: the batch keeps main's text."""

    def test_member_that_clashes_with_newest_main_leaves_by_name_and_no_conflict_is_fixed_by_hand(self):
        root = make_repo({"README.md": "x\n", "shared.txt": "line a\n"}, checks=READY)
        clash = TWELVE[-1]
        heads = add_members(root, TWELVE[:-1]) + [(clash, add_pr(root, clash, {"shared.txt": "line b\n"}))]
        queue = build_queue(root, heads)
        newest = advance_main(root, {"shared.txt": "line c\n"})
        rc, out, err, _ci = run_build(root, queue)
        left = left_out_lines(out)
        self.assertIn(clash, left, "the build did not leave #%d out by name though it clashes with the newest main; the run ended with: %s" % (clash, shown(out, err)))
        self.assertIn("shared.txt", left[clash], "the left-out line of #%d does not name its conflicting path: %r" % (clash, left[clash]))
        branch = merge.integration_branch(BUILD_NAME)
        chain = first_parent_chain(root, branch, newest)
        self.assertIsNotNone(chain, "the build left no %s branch in the root, so no clash can be checked" % branch)
        self.assertEqual(len(chain), 11, "the batch holds %d merges, not the 11 members that clash with nothing" % len(chain))
        self.assertNotIn(heads[-1][1], [p2 for _s, _p1, p2 in chain], "the clashing head of #%d is a second parent of the batch" % clash)
        self.assertEqual(git_ok(root, "show", "%s:shared.txt" % branch), "line c\n", "shared.txt on the batch is not the newest main's text: a conflict was fixed by hand, or the clash went in")


class BuildMakesNoPush(unittest.TestCase):
    """The build pushes nothing and opens, readies and merges no pull request: the git and gh shims log every call."""

    def test_build_makes_no_git_push_and_no_gh_pr_create_ready_or_merge_call(self):
        root = make_repo({"README.md": "x\n"}, checks=READY)
        heads = add_members(root, TWELVE)
        queue = build_queue(root, heads)
        base = git_ok(root, "rev-parse", "origin/main").strip()
        shims, shim_log = write_shims()
        run_build(root, queue, shims=shims)
        self.assertIsNotNone(first_parent_chain(root, merge.integration_branch(BUILD_NAME), base), "the build made no integration branch, so the push check below proves nothing")
        shim = calls(shim_log)
        git_calls = [c[1:] for c in shim if c[0] == "git"]
        gh_calls = [c[1:] for c in shim if c[0] == "gh"]
        self.assertEqual([a for a in git_calls if "push" in a], [], "the build ran git push")
        self.assertEqual([a for a in gh_calls if a[:2] in (["pr", "create"], ["pr", "ready"], ["pr", "merge"])], [], "the build ran gh pr create, ready or merge")


class BuildPrintsFreezeBlock(unittest.TestCase):
    """The printed body is the freeze block: it reads back through merge.parse_freeze and is an integration PR of its batch (ruling own-811-c-marker-line)."""

    def test_printed_freeze_block_round_trips_through_parse_freeze_and_is_integration_pr(self):
        root = make_repo({"README.md": "x\n"}, checks=READY)
        heads = add_members(root, TWELVE)
        queue = build_queue(root, heads)
        rc, out, err, _ci = run_build(root, queue)
        begins, ends, body = printed_block(out)
        self.assertEqual((begins, ends), (1, 1), "the build printed %d begin and %d end markers, not one pair; the run ended with: %s" % (begins, ends, shown(out, err)))
        self.assertIsNotNone(body, "the printed freeze block does not run from its begin marker to its end marker")
        block = merge.parse_freeze(body)
        self.assertEqual(block["name"], BUILD_NAME, "parse_freeze reads the batch name as %r, not %r" % (block["name"], BUILD_NAME))
        self.assertEqual(block["lanes"], dict(heads), "parse_freeze reads the lanes as %r, not the 12 member heads" % (block["lanes"],))
        branch = merge.integration_branch(BUILD_NAME)
        self.assertTrue(merge.is_integration_pr({"branch": branch, "body": body}), "is_integration_pr says the printed body is not an integration PR of %s" % branch)

    def test_a_clean_build_prints_dropped_none(self):
        """A build that drops no member prints `Dropped: none` in its block. A block with no Dropped line is old data, so the marker is what tells a clean
        history from one whose drops are unread."""
        root = make_repo({"README.md": "x\n"}, checks=READY)
        heads = add_members(root, TWELVE)
        queue = build_queue(root, heads)
        rc, out, err, _ci = run_build(root, queue)
        _begins, _ends, body = printed_block(out)
        self.assertIsNotNone(body, "the printed freeze block does not run from its begin marker to its end marker: %s" % shown(out, err))
        self.assertIn("Dropped: none", body.split("\n"), "the clean build printed no `Dropped: none` line, so its block reads as old data: %s" % body)


class BuildReadsReviewedRows(unittest.TestCase):
    """--build --own reads each named pull request's row from merge.reviewed_read: a `lane lint` row (a head with no proof yet) on main is a member, any
    other row is not (merge/merge_pr_ledger.py reviewed_read). Each case names every row, stubs the reader, and serves every PR head on the origin."""

    def build_from(self, rows, bases=None, no_pull=()):
        fx = reviewed_fixture(rows, bases=bases, no_pull=no_pull)
        rc, out, err, chain = build_run(fx, own=[n for n, _act in rows])
        return fx["heads"], fx["stub"], rc, out, err, chain

    def test_rows_whose_act_is_not_lane_lint_are_left_out_of_the_batch(self):
        heads, stub, rc, out, err, chain = self.build_from(BATCH_ROWS + OTHER_ROWS)
        self.assertTrue(stub.calls, "the --own build did not read merge.reviewed_read; the run ended with: %s" % shown(out, err))
        self.assertEqual(rc, 0, "the --own build exits %s, not 0: %s" % (rc, shown(out, err)))
        self.assertIsNotNone(chain, "the build left no %s branch in the root; the run ended with: %s" % (merge.integration_branch(BUILD_NAME), shown(out, err)))
        folded = [p2 for _s, _p1, p2 in chain]
        other = [heads[n] for n, _act in OTHER_ROWS]
        self.assertEqual([h for h in folded if h in other], [], "rows whose act is not lane lint are folded into the batch as members")
        self.assertEqual(len(chain), len(MEMBERS) + 1, "the batch holds %d merges, not the %d named lane lint rows" % (len(chain), len(MEMBERS) + 1))

    def test_lane_lint_row_on_a_stacked_base_is_no_member(self):
        rows = [(n, "lane lint") for n in range(101, 114)]
        heads, stub, rc, out, err, chain = self.build_from(rows, bases=STACKED)
        self.assertTrue(stub.calls, "the --own build did not read merge.reviewed_read; the run ended with: %s" % shown(out, err))
        self.assertEqual(rc, 0, "the --own build exits %s, not 0: %s" % (rc, shown(out, err)))
        self.assertIsNotNone(chain, "the build left no %s branch in the root; the run ended with: %s" % (merge.integration_branch(BUILD_NAME), shown(out, err)))
        on_main = [n for n in range(101, 114) if n not in STACKED]
        by_head = {sha: n for n, sha in heads.items()}
        folded = [p2 for _s, _p1, p2 in chain]
        self.assertEqual([by_head.get(h, h) for h in folded], on_main,
                         "a lane lint row whose base is not main is in the batch: the batch folds %s, not the named rows on main %s (the rows on %s are #%d and #%d)"
                         % (["#%s" % by_head.get(h, h) for h in folded], ["#%d" % n for n in on_main], STACKED_BASE, *sorted(STACKED)))

    def test_lane_lint_row_on_main_stays_a_member(self):
        on_main = {n: "main" for n in STACKED}  # the same rows as the case above, each base set to main: only the base differs
        rows = [(n, "lane lint") for n in range(101, 114)]
        heads, stub, rc, out, err, chain = self.build_from(rows, bases=on_main)
        self.assertTrue(stub.calls, "the --own build did not read merge.reviewed_read; the run ended with: %s" % shown(out, err))
        self.assertEqual(rc, 0, "the --own build exits %s, not 0: %s" % (rc, shown(out, err)))
        self.assertIsNotNone(chain, "the build left no %s branch in the root; the run ended with: %s" % (merge.integration_branch(BUILD_NAME), shown(out, err)))
        folded = [p2 for _s, _p1, p2 in chain]
        self.assertEqual(folded, [heads[n] for n in range(101, 114)], "a lane lint row on main is not a member of the batch: the named rows #101 to #113 are not all folded")

    def test_lane_lint_row_with_no_pull_exits_2_naming_it_and_makes_no_branch(self):
        heads, stub, rc, out, err, chain = self.build_from([(n, "lane lint") for n in TWELVE], no_pull=(NO_PULL,))
        self.assertTrue(stub.calls, "the --own build did not read merge.reviewed_read; the run ended with: %s" % shown(out, err))
        self.assertEqual(rc, 2, "a lane lint row with no pull exits %s, not 2: %s" % (rc, shown(out, err)))
        unknown = [line for line in out.splitlines() if line.startswith("unknown")]
        self.assertTrue(unknown and ("#%d" % NO_PULL) in unknown[0], "the unknown line does not name #%d, the lane lint row with no pull: %s" % (NO_PULL, shown(out, err)))
        self.assertIsNone(chain, "a lane lint row with no pull still made the %s branch" % merge.integration_branch(BUILD_NAME))


class BuildExitCodes(unittest.TestCase):
    """Green controls on the old code too: the exit codes the build keeps for an existing branch (2, and the branch kept) and for a failed
    live-head read (2, named by ls-remote). The fixtures use the queue file the old code reads, so a red elsewhere is the build's."""

    def test_existing_branch_is_refused_with_exit_2_and_kept(self):
        root = make_repo({"README.md": "x\n"}, checks=READY)
        queue = build_queue(root, add_members(root, TWELVE))
        branch = merge.integration_branch(BUILD_NAME)
        git_ok(root, "branch", branch, "origin/main")
        before = git_ok(root, "rev-parse", "refs/heads/" + branch).strip()
        rc, out, err, _ci = run_build(root, queue)
        self.assertEqual(rc, 2, "a build onto the existing branch %s exits %s, not 2: %s" % (branch, rc, shown(out, err)))
        self.assertIn(branch, out, "the refusal does not name the existing branch %s: %s" % (branch, shown(out, err)))
        self.assertEqual(git_ok(root, "rev-parse", "refs/heads/" + branch).strip(), before, "the existing branch %s was replaced" % branch)

    def test_failed_live_head_read_exits_2_and_is_named_by_ls_remote(self):
        root = make_repo({"README.md": "x\n"}, checks=READY)
        queue = build_queue(root, add_members(root, TWELVE))
        shims, _log = write_shims(refuse=("ls-remote",))
        rc, out, err, _ci = run_build(root, queue, shims=shims)
        self.assertEqual(rc, 2, "a failed live-head read exits %s, not 2: %s" % (rc, shown(out, err)))
        self.assertIn("ls-remote", out, "the unknown line does not name the failed ls-remote read: %s" % shown(out, err))
        self.assertFalse(branch_exists(root, merge.integration_branch(BUILD_NAME)), "a failed live-head read still built an integration branch")

    def test_failed_reviewed_read_exits_2_unknown_and_makes_no_branch(self):
        import combine_train  # the tool; imported in the case, so a missing tool fails this case alone
        root = make_repo({"README.md": "x\n"}, checks=READY)
        heads = dict(add_members(root, TWELVE))
        publish_pull(root, TWELVE)
        stub = reviewed_stub([(n, "batch") for n in TWELVE], heads, fail=OSError("the reader is down"))
        try:
            rc, out, err, _ci = run_reviewed_build(root, stub, TWELVE)
        except combine_train.ReadError as e:
            self.fail("a failed merge.reviewed_read left main as ReadError instead of exiting 2 unknown: %s" % e)
        self.assertEqual(rc, 2, "a failed merge.reviewed_read exits %s, not 2: %s" % (rc, shown(out, err)))
        self.assertTrue(any(line.startswith("unknown") for line in out.splitlines()), "a failed merge.reviewed_read prints no unknown line: %s" % shown(out, err))
        self.assertFalse(branch_exists(root, merge.integration_branch(BUILD_NAME)), "a failed merge.reviewed_read still built an integration branch")

    def test_failed_main_fetch_exits_2_names_it_and_makes_no_branch(self):
        import combine_train  # the tool; imported in the case, so a missing tool fails this case alone
        root = make_repo({"README.md": "x\n"}, checks=READY)
        queue = build_queue(root, add_members(root, TWELVE))
        refspec = "+refs/heads/%s:refs/remotes/%s" % (combine_train.BASE.split("/", 1)[1], combine_train.BASE)
        shims, shim_log = write_shims(refuse=("push", refspec))
        rc, out, err, _ci = run_build(root, queue, shims=shims)
        self.assertTrue([c for c in calls(shim_log) if c[0] == "git" and refspec in c[1:]], "the build never ran the fetch of main, so the refusal proves nothing: %s" % shown(out, err))
        self.assertEqual(rc, 2, "a failed fetch of main exits %s, not 2: %s" % (rc, shown(out, err)))
        self.assertTrue(any(line.startswith("unknown") and "fetch of main failed" in line for line in out.splitlines()), "the unknown line does not name the failed fetch of main: %s" % shown(out, err))
        self.assertFalse(branch_exists(root, merge.integration_branch(BUILD_NAME)), "a failed fetch of main still built an integration branch")


def run_own(fx, own, session=OWN_ID, extra=(), caller_env=None):
    """The --own build over a reviewed_fixture, as the session `session` (None: a session with no id). -> (exit code, stdout, stderr, first-parent chain or None)."""
    base = git_ok(fx["root"], "rev-parse", "origin/main").strip()
    rc, out, err, _ci = run_reviewed_build(fx["root"], fx["stub"], own, shims=fx["shims"], session=session or "", extra=extra, caller_env=caller_env)
    return rc, out, err, first_parent_chain(fx["root"], merge.integration_branch(BUILD_NAME), base)


def own_fixture(rows, own_numbers, **kw):
    """A reviewed_fixture whose bodies name this session for `own_numbers` and another session for the rest, with main's ci-scope.sh stand-in."""
    bodies = {n: (OWN_BODY if n in own_numbers else "Session: " + OTHER_ID) for n, _act in rows}
    return reviewed_fixture(rows, bodies=bodies, **kw)


class BuildOwn(unittest.TestCase):
    """combine_train --build --own N...: a session batches only the pull requests it opened (decision session-tiers: the first test covers only a session's own PRs)."""

    ROWS = [(n, "lane lint") for n in range(301, 307)]

    def test_a_listed_pr_another_session_opened_refuses_the_whole_run(self):
        fx = own_fixture(self.ROWS, {302, 303})
        rc, out, err, chain = run_own(fx, [302, 303, 305])
        self.assertEqual(rc, 2, "a listed PR of another session exits %s, not 2: %s" % (rc, shown(out, err)))
        self.assertRegex(out, r"#305\b.*(not opened by this session|no link)", "the refusal does not name #305 and why: %s" % shown(out, err))
        self.assertIsNone(chain, "a refused run still built a branch")

    def test_a_session_with_no_id_refuses_the_whole_run(self):
        fx = own_fixture(self.ROWS, {302, 303})
        rc, out, err, chain = run_own(fx, [302, 303], session=None)
        self.assertEqual(rc, 2, "a session with no id exits %s, not 2: %s" % (rc, shown(out, err)))
        self.assertIn("no session id", out, "the refusal does not say the session has no id: %s" % shown(out, err))
        self.assertIsNone(chain, "a session with no id still built a branch")

    def test_a_listed_pr_that_is_not_reviewed_or_not_on_main_stays_out_by_name(self):
        rows = self.ROWS[:3] + [(304, "blocked on #302"), (305, "lane lint")]
        fx = own_fixture(rows, {301, 302, 303, 304, 305}, bases={305: STACKED_BASE})
        rc, out, err, chain = run_own(fx, [301, 302, 303, 304, 305])
        self.assertIsNotNone(chain, "the build left no branch: %s" % shown(out, err))
        self.assertEqual(len(chain), 3, "the batch holds %d merges, not the 3 reviewed PRs on main: %s" % (len(chain), shown(out, err)))
        self.assertRegex(out, r"not a member #304", "the build does not name the unreviewed #304: %s" % shown(out, err))
        self.assertRegex(out, r"not a member #305", "the build does not name the stacked #305: %s" % shown(out, err))

    def test_a_pr_that_turns_every_check_on_stays_out_and_is_named(self):
        fx = own_fixture(self.ROWS[:4], {301, 302, 303, 304}, edits={303: {"everything.txt": "x\n"}})
        rc, out, err, chain = run_own(fx, [301, 302, 303, 304])
        self.assertIsNotNone(chain, "the build left no branch: %s" % shown(out, err))
        self.assertNotIn(fx["heads"][303], [p2 for _s, _p1, p2 in chain], "#303 turns every check on and still joined the batch")
        self.assertRegex(out, r"not a member #303: .*every CI check", "the build does not name #303 and the reason: %s" % shown(out, err))

    def test_a_queued_pr_past_the_window_may_join_and_one_inside_it_may_not(self):
        rows = [(n, "batch") for n in (201, 204, 205)] + [(206, "lane lint")]
        fx = own_fixture(rows, {201, 204, 205, 206}, served=served_queue(order=[201, 202, 203, 204, 205]))  # the window is 3: #201 is inside it
        rc, out, err, chain = run_own(fx, [201, 204, 205, 206])
        self.assertIsNotNone(chain, "the build left no branch: %s" % shown(out, err))
        self.assertEqual([p2 for _s, _p1, p2 in chain], [fx["heads"][n] for n in (204, 205, 206)], "the batch is not the two queued PRs past the window and the ready one: %s" % shown(out, err))
        self.assertRegex(out, r"not a member #201: .*position 1 of the merge queue", "the build does not say why #201 stays out: %s" % shown(out, err))

    def test_a_cloud_session_does_not_build_where_main_has_a_merge_queue(self):
        fx = own_fixture(self.ROWS[:3], {301, 302, 303}, served=served_queue(order=[]))
        rc, out, err, chain = run_own(fx, [301, 302, 303], caller_env={"CLAUDE_CODE_REMOTE": "true"})
        self.assertIn("a cloud session cannot build where main has a merge queue", out, "the run is not refused for the cloud: %s" % shown(out, err))
        self.assertEqual(rc, 2, "a cloud session builds where main has a merge queue (exit %s): %s" % (rc, shown(out, err)))
        self.assertIsNone(chain, "a cloud session still built a branch where main has a merge queue")


class BuildNeedsOwn(unittest.TestCase):
    """--build takes its members from --own alone (ruling own-eliminate-batch-runner): no run builds every ready or queued pull request."""

    def test_build_without_own_is_refused_and_reads_nothing(self):
        for queued in (False, True):
            with self.subTest(queue=queued):
                fx = reviewed_fixture([(n, "lane lint") for n in range(301, 305)])
                queue = queue_file(list(fx["heads"].items()), [(BUILD_BATCH, "queued", list(fx["heads"]))]) if queued else None
                rc, out, err, _ci = run_tool(queue, fx["root"], clock=ticking_clock(), shims=fx["shims"], reviewed=fx["stub"], extra=BUILD_ARGS)
                self.assertIn("--build needs --own", out, "a --build with no --own is not refused for the missing list: %s" % shown(out, err))
                self.assertEqual(rc, 2, "a --build with no --own exits %s, not 2: %s" % (rc, shown(out, err)))
                self.assertEqual((fx["stub"].calls, calls(fx["log"])), ([], []), "a refused --build still read the queue or ran git or gh")
                self.assertFalse(branch_exists(fx["root"], merge.integration_branch(BUILD_NAME)), "a --build with no --own made a branch")


class NoBuildThreshold(unittest.TestCase):
    """The count of 10 is ruled out (decision session-tiers, item 2). No code path reads a count: the verdict (combine_train.batch_verdict) decides by
    minutes. Read with the language's own parser, so a comment or a docstring that names the constant is no code path."""

    SCOPE = {MERGE_PY: {"combine_hint"}, MERGE_QUEUE_PY: {"queue_hint"}, TOOL: {"build", "own_rows"}}

    @staticmethod
    def parse(path):
        with open(path, encoding="utf-8") as f:
            return ast.parse(f.read())

    def test_the_scan_finds_the_functions_it_reads(self):  # scope before subject: a scan that finds no hint or build function proves nothing below
        for path, names in self.SCOPE.items():
            defined = {node.name for node in ast.walk(self.parse(path)) if isinstance(node, ast.FunctionDef)}
            self.assertLessEqual(names, defined, "%s does not define %s, so the scan below reads no count there" % (os.path.basename(path), sorted(names - defined)))

    @classmethod
    def scanned(cls):
        """{path: function names} for the count scan: every merge tool source (the hint names SCOPE gives merge.py, in each file) and the build module."""
        names = cls.SCOPE[MERGE_PY]
        files = {os.path.join(os.path.dirname(HERE), *rel.split("/")): names for rel, _text in merge_tool_copy.source_texts(os.path.dirname(HERE))}
        files[TOOL] = cls.SCOPE[TOOL]
        return files

    def test_no_code_path_reads_a_count_of_ten(self):
        hits = []
        for path, names in self.scanned().items():
            tree = self.parse(path)
            for node in ast.walk(tree):
                if isinstance(node, ast.Name) and node.id == "BUILD_THRESHOLD" or isinstance(node, ast.Attribute) and node.attr == "BUILD_THRESHOLD":
                    hits.append("%s:%d names BUILD_THRESHOLD" % (os.path.basename(path), node.lineno))
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "getattr" and len(node.args) > 1 \
                        and isinstance(node.args[1], ast.Constant) and node.args[1].value == "BUILD_THRESHOLD":
                    hits.append("%s:%d reads BUILD_THRESHOLD by getattr" % (os.path.basename(path), node.lineno))
            for fn in (n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name in names):
                for cmp in (n for n in ast.walk(fn) if isinstance(n, ast.Compare)):
                    if any(isinstance(x, ast.Constant) and x.value == 10 and not isinstance(x.value, bool) for x in [cmp.left, *cmp.comparators]):
                        hits.append("%s:%d compares with 10 in %s" % (os.path.basename(path), cmp.lineno, fn.name))
        self.assertEqual(hits, [], "a code path still reads a count: %s" % "; ".join(hits))


# The verdict of combine_train.batch_verdict(members, measures): fold exactly when k * lint_seconds > lint_seconds + clash_rate * rebuild_seconds, with
# k the count of members that hold no proof (decision session-tiers, item 2). A member is {"number": N, "proof": bool}; measures is the four inputs,
# each a number or None (unknown). A load at or over the limit (4 per CPU, the 5-minute load average) goes alone. Any unknown goes alone, named.
MEASURE_NAMES = ("lint_seconds", "clash_rate", "rebuild_seconds", "load")


def names_measure(reason, measure):
    return any(form in reason for form in (measure, measure.replace("_", " ")))


def names_only(reason, measure):
    return names_measure(reason, measure) and not any(names_measure(reason, other) for other in MEASURE_NAMES if other != measure)


class BlockNamesEachDrop(unittest.TestCase):
    """The build writes its counts into the integration PR body, the one home being merge.freeze_lines: a `Lane:` line for each built member and a
    `Dropped:` line for each left-out member. Stdout is no record, and read_measures takes clash_rate from these lines (decision session-tiers, item 2)."""

    def test_a_clash_with_newest_main_is_a_dropped_line_in_the_printed_block(self):
        root = make_repo({"README.md": "x\n", "shared.txt": "line a\n"}, checks=READY)
        clash = TWELVE[-1]
        heads = add_members(root, TWELVE[:-1]) + [(clash, add_pr(root, clash, {"shared.txt": "line b\n"}))]
        queue = build_queue(root, heads)
        advance_main(root, {"shared.txt": "line c\n"})
        first, second = TWELVE[0], TWELVE[1]
        carried = ["Step: one done: its case is green", "Step: two left session: the rest"]
        bodies = {first: "%s\n\n```\nStep: fenced done: an example\n```" % carried[0], second: carried[1], clash: "Step: dropped done: its case is green"}
        rc, out, err, _ci = run_build(root, queue, bodies=bodies)
        printed = out.partition("integration PR body")[2].partition("\n")[2]
        self.assertEqual(sorted(line for line in printed.splitlines() if line.startswith("Step:")), carried,
                         "the combined body does not hold each built member's `Step:` lines, and those alone: %s" % printed)
        self.assertIsNotNone(merge.parse_freeze(printed), "control: the printed body with the `Step:` lines holds no freeze block")
        begins, ends, block = printed_block(out)
        self.assertIsNotNone(block, "the build printed no one freeze block (%d begin, %d end lines): %s" % (begins, ends, shown(out, err)))
        lanes = [line for line in block.splitlines() if line.startswith("Lane: #")]
        dropped = [line for line in block.splitlines() if line.startswith("Dropped: #")]
        self.assertEqual(len(lanes), 11, "the block holds %d Lane lines, want one per built member, 11: %s" % (len(lanes), block))
        self.assertEqual(dropped, ["Dropped: #%d" % clash],
                         "the block names no Dropped line for #%d, the member that clashes, so its drop is not on the PR: %s" % (clash, block))


class BatchVerdictByMinutes(unittest.TestCase):
    """The minutes rule of combine_train.batch_verdict: each case pins one input of the rule, or the proof and unknown rules that hold beside it."""

    def setUp(self):
        # The CPU limit moves with the brake mode file under CLAUDE_CONFIG_DIR. Each case reads its own empty config dir, so the
        # real state/brake-mode.json never reaches a case: no file is the normal limit.
        self.config_dir = scratch("config-")
        patch = unittest.mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": self.config_dir})
        patch.start()
        self.addCleanup(patch.stop)

    def write_mode(self, mode):
        os.makedirs(os.path.join(self.config_dir, "state"))
        with open(os.path.join(self.config_dir, "state", "brake-mode.json"), "w", encoding="utf-8") as handle:
            json.dump({"mode": mode, "until": None}, handle)

    def test_slow_lints_fold_into_one_batch(self):
        # k=4: 4 * 550 = 2200 s, against 550 + 0.1 * 600 = 610 s
        v = verdict_of(self, [member(n) for n in range(1, 5)], measures(lint=550.0, clash=0.1, rebuild=600.0, load=1.0))
        self.assertTrue(v.fold, "four lints of 550 s cost 2200 s, more than one lint plus one rebuild (610 s), so the backlog must fold: %s" % v.reason)

    def test_fast_lints_merge_alone(self):
        # k=3: 3 * 60 = 180 s, against 60 + 0.5 * 600 = 360 s
        v = verdict_of(self, [member(n) for n in range(1, 4)], measures(lint=60.0, clash=0.5, rebuild=600.0, load=1.0))
        self.assertFalse(v.fold, "three lints of 60 s cost 180 s, less than one lint plus one rebuild (360 s), so the backlog must merge alone: %s" % v.reason)

    def test_each_unknown_input_goes_alone_and_the_reason_names_only_it(self):
        for name in MEASURE_NAMES:
            with self.subTest(unknown=name):
                values = measures()
                values[name] = None
                v = verdict_of(self, [member(n) for n in range(1, 5)], values)
                self.assertFalse(v.fold, "an unknown %s did not go alone: %s" % (name, v.reason))
                self.assertTrue(names_only(v.reason, name), "the reason does not name the unknown %s alone: %s" % (name, v.reason))

    def test_a_load_at_the_limit_goes_alone_and_below_it_folds(self):
        members = [member(n) for n in range(1, 5)]
        under = verdict_of(self, members, measures(load=3.9))
        self.assertTrue(under.fold, "a load of 3.9 per CPU is under the limit, so the backlog must fold: %s" % under.reason)
        at = verdict_of(self, members, measures(load=4.0))
        self.assertFalse(at.fold, "a load of 4.0 per CPU is at the limit, so the backlog must go alone: %s" % at.reason)
        self.assertTrue(names_measure(at.reason, "load"), "the reason does not name the load limit: %s" % at.reason)

    def test_a_light_mode_takes_a_third_off_the_load_limit(self):
        # light: 4.0 * 2/3 = 2.67 per CPU. A load of 3.0 folds under the normal limit (control) and goes alone under light.
        members = [member(n) for n in range(1, 5)]
        normal = verdict_of(self, members, measures(load=3.0))
        self.assertTrue(normal.fold, "control: a load of 3.0 per CPU is under the normal limit of 4.0 with no mode file, so the backlog must fold: %s" % normal.reason)
        self.write_mode("light")
        light = verdict_of(self, members, measures(load=3.0))
        self.assertFalse(light.fold, "a load of 3.0 per CPU is over the light limit of 2.67, so the backlog must go alone: %s" % light.reason)
        self.assertTrue(names_measure(light.reason, "load"), "the reason does not name the load limit: %s" % light.reason)

    def test_a_turbo_mode_adds_a_quarter_to_the_load_limit(self):
        # turbo: 4.0 * 1.25 = 5.0 per CPU. A load of 4.5 goes alone under the normal limit (control) and folds under turbo.
        members = [member(n) for n in range(1, 5)]
        normal = verdict_of(self, members, measures(load=4.5))
        self.assertFalse(normal.fold, "control: a load of 4.5 per CPU is over the normal limit of 4.0 with no mode file, so the backlog must go alone: %s" % normal.reason)
        self.write_mode("turbo")
        turbo = verdict_of(self, members, measures(load=4.5))
        self.assertTrue(turbo.fold, "a load of 4.5 per CPU is under the turbo limit of 5.0, so the backlog must fold: %s" % turbo.reason)

    def test_equal_minutes_and_a_single_member_go_alone(self):
        # strict: 2 * 100 == 100 + 1.0 * 100
        equal = verdict_of(self, [member(1), member(2)], measures(lint=100.0, clash=1.0, rebuild=100.0, load=1.0))
        self.assertFalse(equal.fold, "equal minutes folded; the rule is strict, so the backlog goes alone: %s" % equal.reason)
        single = verdict_of(self, [member(1)], measures(lint=550.0, clash=0.0, rebuild=0.0, load=1.0))
        self.assertFalse(single.fold, "one member folded, but one lint is never a backlog: %s" % single.reason)

    def test_a_member_with_a_proof_merges_alone_and_is_not_counted(self):
        # clash_rate * rebuild_seconds is 150 s: two counted lints (200 s) do not pass it, three (300 s) do
        values = measures(lint=100.0, clash=1.5, rebuild=100.0, load=1.0)
        with_proof = verdict_of(self, [member(1), member(2), member(3, proof=True)], values)
        self.assertFalse(with_proof.fold, "a member that holds a proof was counted toward the fold: %s" % with_proof.reason)
        control = verdict_of(self, [member(1), member(2), member(3)], values)
        self.assertTrue(control.fold, "control: three members without proof fold at these minutes, so the proof is what decides the case above: %s" % control.reason)

    def test_a_zero_clash_rate_needs_no_rebuild_time_and_folds_at_two(self):
        # clash 0 times any rebuild is 0: two lints of 550 s (1100 s) against one lint (550 s) and no rebuild
        two = verdict_of(self, [member(1), member(2)], measures(lint=550.0, clash=0.0, rebuild=None, load=1.0))
        self.assertTrue(two.fold, "a clean history (clash 0) with no rebuild time must fold two lints of 550 s, since the rebuild term is 0: %s" % two.reason)

    def test_one_member_on_a_clean_history_goes_alone(self):
        # control: one lint is never a backlog, with or without a rebuild time
        one = verdict_of(self, [member(1)], measures(lint=550.0, clash=0.0, rebuild=None, load=1.0))
        self.assertFalse(one.fold, "one member folded on a clean history, but one lint is never a backlog: %s" % one.reason)

    def test_the_reason_says_the_lint_time_is_a_floor(self):
        # LINT_SECONDS is the least one lint takes, so the reason must say a reader's lint time is a floor, not the time
        v = verdict_of(self, [member(n) for n in range(1, 5)], measures(lint=550.0, clash=0.1, rebuild=600.0, load=1.0))
        reason = v.reason.lower()
        self.assertTrue("at least" in reason or "floor" in reason,
                        "the reason does not say the lint time is a floor (at least that long), so it reads as the time of a lint: %s" % v.reason)


class MeasuresFromIntegrationPRs(unittest.TestCase):
    """combine_train.read_measures(host): its inputs come from the host passed in, and the load from the one load reader (merge.mutate_load_per_cpu,
    patched here so no case reads the real machine). Reads: the closed pull list and the open pull list (two calls), then the runs of the three newest
    integration PRs that were rebuilt (a drop in the freeze block), so at most five host reads."""

    def read(self, host):
        import combine_train  # imported in the case, so a missing tool fails these cases alone
        reader = getattr(combine_train, "read_measures", None)
        self.assertIsNotNone(reader, "combine_train names no read_measures, so the verdict has no measured inputs")
        with unittest.mock.patch.object(merge, "mutate_load_per_cpu", lambda: 2.5):
            return reader(host)

    def test_lint_seconds_is_a_floor_and_measured_drops_fold_the_backlog(self):
        import combine_train  # imported in the case, so a missing tool fails these cases alone
        pr = integration_pr(3001, "measured", lanes=[3101, 3102, 3103, 3104], dropped=[3105])  # five members, one dropped
        host = RecordedHost(pulls=[pr], runs={head_of(3001): [checks_run(3001, 1200), checks_run(3001, 180, name="lane-touched-tests")]})
        got = self.read(host)
        self.assertAlmostEqual(got["clash_rate"], 0.2, msg="one drop of five members is 1/5, got %r" % (got["clash_rate"],))
        self.assertEqual(got["rebuild_seconds"], 1200, "the checks run of the rebuilt head took 1200 s, got %r" % (got["rebuild_seconds"],))
        self.assertGreaterEqual(got["lint_seconds"], combine_train.LINT_SECONDS,
                                "lint_seconds is a floor: it is at least LINT_SECONDS (%r), got %r" % (combine_train.LINT_SECONDS, got["lint_seconds"]))
        verdict = verdict_of(self, [member(n) for n in (3101, 3102, 3103, 3104)], got)
        self.assertTrue(verdict.fold, "the measured backlog must fold: %s" % verdict.reason)
        self.assertTrue(all(host.handles(c) for c in host.calls), "the reader read a route the fake does not serve: %s" % host.calls)

    def test_two_clean_integration_prs_read_zero_clash_and_fold_the_backlog(self):
        # `Dropped: none` on either PR: nothing dropped, so the clash rate is measured at 0, and no run is read, so no rebuild time is measured
        prs = [block_pr(3401, "clean-a", lanes=[3411, 3412, 3413], dropped=()), block_pr(3402, "clean-b", lanes=[3421, 3422, 3423], dropped=())]
        host = RecordedHost(pulls=prs, runs={})
        got = self.read(host)
        self.assertEqual(got["clash_rate"], 0.0, "two integration PRs with `Dropped: none` give clash 0.0, got %r" % (got["clash_rate"],))
        verdict = verdict_of(self, [member(n) for n in (3411, 3412)], got)
        self.assertTrue(verdict.fold, "two lanes on a clean history fold: one lint each (2 x 550 s) against one lint with clash 0 (its rebuild term is 0): %s"
                        % verdict.reason)

    def test_a_history_of_old_data_only_reads_clash_unknown_and_goes_alone(self):
        """Old data is a body with no Dropped line. Its drops are unread, so the clash rate is unknown (None), and the verdict goes alone and names the clash rate."""
        prs = [block_pr(3501, "old-a", lanes=[3511, 3512, 3513], dropped=None), block_pr(3502, "old-b", lanes=[3521, 3522, 3523], dropped=None)]
        got = self.read(RecordedHost(pulls=prs, runs={}))
        self.assertIsNone(got["clash_rate"], "two integration PRs with no Dropped line (old data) give clash %r, want unknown (None)" % (got["clash_rate"],))
        verdict = verdict_of(self, [member(n) for n in (3511, 3512, 3513, 3521, 3522, 3523)], got)
        self.assertFalse(verdict.fold, "an unread clash rate folded the backlog: %s" % verdict.reason)
        self.assertTrue(names_measure(verdict.reason, "clash_rate"), "the reason does not name the unknown clash rate: %s" % verdict.reason)

    def test_a_mix_counts_only_the_prs_whose_block_has_a_dropped_line(self):
        """The clash rate is the drops over the members of the PRs that have a Dropped line, `Dropped: none` included. Old data beside them counts for nothing."""
        prs = [block_pr(3601, "old", lanes=[3611, 3612, 3613], dropped=None), block_pr(3602, "none", lanes=[3621, 3622], dropped=()),
               block_pr(3603, "drop", lanes=[3631, 3632, 3633, 3634], dropped=[3635])]
        got = self.read(RecordedHost(pulls=prs, runs={head_of(3603): [checks_run(3603, 600)]}))
        self.assertIsNotNone(got["clash_rate"], "the mix gives clash None: the PRs with a Dropped line are unread")
        self.assertAlmostEqual(got["clash_rate"], 1 / 7, places=6,
                               msg="clash %r, want 1/7: one drop over the seven members of the two PRs with a Dropped line (old data counts for nothing)" % (got["clash_rate"],))

    def test_no_integration_pr_gives_none_and_the_backlog_goes_alone(self):
        ordinary = lane_pr(3200, state="closed")
        got = self.read(RecordedHost(pulls=[ordinary]))
        self.assertIsNone(got["clash_rate"], "no integration PR, yet clash_rate is %r, not unknown" % (got["clash_rate"],))
        self.assertIsNone(got["rebuild_seconds"], "no integration PR, yet rebuild_seconds is %r, not unknown" % (got["rebuild_seconds"],))
        verdict = verdict_of(self, [member(n) for n in range(1, 5)], got)
        self.assertFalse(verdict.fold, "an unmeasured clash rate folded the backlog: %s" % verdict.reason)
        self.assertTrue(names_measure(verdict.reason, "clash_rate"), "the reason does not name the unknown clash rate: %s" % verdict.reason)

    def test_the_reader_makes_at_most_five_reads_for_five_rebuilt_prs(self):
        prs = [integration_pr(3300 + i, "rebuilt-%d" % i, lanes=[3400 + 10 * i + j for j in range(3)], dropped=[3500 + i]) for i in range(5)]
        host = RecordedHost(pulls=prs, runs={head_of(p["number"]): [checks_run(p["number"], 600)] for p in prs})
        self.read(host)
        self.assertEqual(len(host.calls), 5, "five rebuilt integration PRs took %d host reads, want 5: the closed pull list, the open pull list, and the runs "
                         "of the three newest: %s" % (len(host.calls), host.calls))


BATCH12 = [(n, "lane lint") for n in TWELVE]  # the front (101) and the eleven members behind it, all lane lint rows on main (heads with no proof yet)
MID = 105  # a member in the middle of the eleven: the one the cases give runs to


def job(name, conclusion="success", status="completed", run=1):
    """One job of a head's run, as the gh shim serves it. `run` is the id of the workflow run the job belongs to."""
    return {"name": name, "status": status, "conclusion": conclusion, "run": run}


def config_files(merge_fields):
    """reviewed_fixture's `files`: main's .github/stamp.json with `merge_fields` as its merge block. The batch read takes its settings from the base's stamp."""
    return {".github/stamp.json": json.dumps({"defaultBranch": "main", "merge": merge_fields})}


class BatchMemberOwnRunGreen(unittest.TestCase):
    """--build and the combine hint drop a member whose own live head has a run with a failed job, and keep one whose runs are green,
    running, queued, absent, or cancelled with no failed job (owner word, 15:14 CST Nov 25: drop a failing member). A failed read of a
    member's runs leaves that member out, named unknown. Under stamp value none no run is read (decision private-repos-no-ci). The cases
    assert a gh call that names the member's head, not one route: the merge tool reads a head's runs through several."""

    def assert_left_out(self, jobs, named, unnamed=(), files=None):
        fx = reviewed_fixture(BATCH12, jobs={MID: jobs}, files=files)
        rc, out, err, chain = build_run(fx)
        left = left_out_lines(out)
        self.assertIn(MID, left, "the build keeps #%d though a run of its own head has a failed job; the run ended with: %s" % (MID, shown(out, err)))
        self.assertIn(named, left[MID], "the line that leaves #%d out does not name its failed job %s: %r" % (MID, named, left[MID]))
        for name in unnamed:
            self.assertNotIn(name, left[MID], "the line that leaves #%d out names %s, which did not fail: %r" % (MID, name, left[MID]))
        self.assertEqual(rc, 1, "a build that leaves #%d out for its failed job exits %s, not 1: %s" % (MID, rc, shown(out, err)))
        self.assertIsNotNone(chain, "the build left no %s branch, so the batch cannot be checked; the run ended with: %s" % (merge.integration_branch(BUILD_NAME), shown(out, err)))
        self.assertEqual(len(chain), 10, "the batch holds %d merges, not the 10 members whose runs did not fail" % len(chain))
        self.assertNotIn(fx["heads"][MID], [p2 for _s, _p1, p2 in chain], "the head of #%d is a second parent of the batch though its run failed" % MID)

    def assert_stays_in(self, jobs, what, files=None):
        fx = reviewed_fixture(BATCH12, jobs={MID: jobs}, files=files)
        rc, out, err, chain = build_run(fx)
        head = fx["heads"][MID]
        reads = [c for c in calls(fx["log"]) if c[0] == "gh" and head in " ".join(c)]
        self.assertTrue(reads, "no gh call names the head of #%d, so its runs (%s) were never read: the build keeps the member unjudged" % (MID, what))
        self.assertNotIn(MID, left_out_lines(out), "#%d with %s is left out of the build: %s" % (MID, what, shown(out, err)))
        self.assertIsNotNone(chain, "the build left no %s branch, so the batch cannot be checked; the run ended with: %s" % (merge.integration_branch(BUILD_NAME), shown(out, err)))
        self.assertEqual(len(chain), 11, "the batch holds %d merges, not the 11 members with runs that stay in" % len(chain))
        self.assertIn(head, [p2 for _s, _p1, p2 in chain], "the head of #%d with %s is not a second parent of the batch" % (MID, what))

    def test_member_with_a_failed_job_is_left_out_and_named(self):
        self.assert_left_out([job("unit-linux", "failure")], "unit-linux")

    def test_failed_job_beside_a_passing_job_still_drops_the_member(self):
        self.assert_left_out([job("build-docs"), job("unit-linux", "failure")], "unit-linux")

    def test_cancelled_run_with_a_failed_job_drops_the_member_and_names_the_failed_one(self):
        self.assert_left_out([job("e2e-linux", "cancelled"), job("unit-linux", "failure")], "unit-linux", unnamed=("e2e-linux",))

    def test_green_run_member_stays_in(self):
        self.assert_stays_in([job("unit-linux")], "a green run")

    def test_running_run_member_stays_in(self):
        self.assert_stays_in([job("unit-linux", None, "in_progress")], "a running job")

    def test_queued_run_member_stays_in(self):
        self.assert_stays_in([job("unit-linux", None, "queued")], "a queued job")

    def test_member_with_no_runs_stays_in(self):
        self.assert_stays_in([], "no run at all")

    def test_cancelled_run_without_a_failed_job_stays_in(self):
        self.assert_stays_in([job("e2e-linux", "cancelled")], "a cancelled job and no failed one")

    def test_unreadable_runs_leave_the_member_out_named_unknown(self):
        fx = reviewed_fixture(BATCH12, unreadable=[MID])
        rc, out, err, chain = build_run(fx)
        named = [line for line in out.splitlines() if re.search(r"#%d\b" % MID, line) and "unknown" in line]
        self.assertTrue(named, "no line names #%d with the word unknown: its runs could not be read and the build did not say so; the run ended with: %s" % (MID, shown(out, err)))
        self.assertEqual(rc, 2, "the build exits %s, not 2 (unknown), though the runs of #%d could not be read: %s" % (rc, MID, shown(out, err)))
        self.assertIsNotNone(chain, "the build left no %s branch, so the batch cannot be checked; the run ended with: %s" % (merge.integration_branch(BUILD_NAME), shown(out, err)))
        self.assertEqual(len(chain), 10, "the batch holds %d merges, not the 10 members whose runs were read" % len(chain))
        self.assertNotIn(fx["heads"][MID], [p2 for _s, _p1, p2 in chain], "the head of #%d is a second parent though its runs could not be read" % MID)

    def test_one_member_left_builds_nothing_and_says_why(self):
        jobs = {n: [job("unit-linux", "failure")] for n in TWELVE[1:-1]}  # every member but the last one, so one is left
        fx = reviewed_fixture(BATCH12, jobs=jobs)
        rc, out, err, _chain = build_run(fx)
        branch = merge.integration_branch(BUILD_NAME)
        self.assertFalse(branch_exists(fx["root"], branch), "one member left still made the branch %s" % branch)
        self.assertNotEqual(rc, 0, "one member left exits 0, which is a clean build: %s" % shown(out, err))
        why = [line for line in out.splitlines() if re.search(r"fewer than two|merge alone|no (integration )?branch built", line, re.I)]
        self.assertTrue(why, "one member left builds nothing and prints no line that says why: %s" % shown(out, err))

    def hint_text(self, fx, history=None, rules=()):
        """The combine hint of the fixture's repo, as the lane lint prints it: merge.combine_hint, with the build's runs read through the shim. The host
        serves the integration history (folding_history by default), so the backlog is measured, not counted; the load reads 1.0 per CPU. `rules` is
        the base's rules the host serves itself (served_history), such as a merge_queue rule; a GraphQL read is the shim's."""
        hint = io.StringIO()
        env = {"PATH": fx["shims"] + os.pathsep + os.environ.get("PATH", "")}
        host = merge.Host(cwd=fx["root"])
        served_history(host, *(history or folding_history()), rules=rules)
        with unittest.mock.patch.dict(os.environ, env), \
                unittest.mock.patch.object(merge, "other_lane_lint_pids", lambda root: [4242]), \
                unittest.mock.patch.object(merge, "reviewed_read", fx["stub"]), \
                unittest.mock.patch.object(merge, "mutate_load_per_cpu", lambda: 1.0), \
                contextlib.redirect_stdout(hint), contextlib.redirect_stderr(io.StringIO()):
            strip_caller_env()
            merge.combine_hint(fx["root"], host)
        return hint.getvalue()

    def test_a_measured_backlog_prints_the_fold_line_and_the_verdict_reason(self):
        """Addendum (a), end to end: combine_hint on a host with one integration PR (a drop in its freeze block) prints the fold line, and the
        line carries the verdict's reason, which the reader's measures give (decision session-tiers, item 2)."""
        import combine_train  # imported in the case, so a missing tool fails this case alone
        rows = [(n, "lane lint") for n in range(101, 106)]  # the front (101) and four lane lint members: a count below ten, so only the measures can fold it
        fx = reviewed_fixture(rows)
        text = self.hint_text(fx)
        line = self.names_line(text)
        self.assertIn("--build", line, "the measured backlog of four members folds, so the hint must print the build command: %s" % text[:300])
        host = merge.Host(cwd=fx["root"])
        served_history(host, *folding_history())
        with unittest.mock.patch.object(merge, "mutate_load_per_cpu", lambda: 1.0):
            measured = combine_train.read_measures(host)
        reason = verdict_of(self, [member(n) for n in range(102, 106)], measured).reason
        self.assertIn(reason, line, "the fold line does not carry the verdict's reason %r: %s" % (reason, line))

    @staticmethod
    def names_line(text):
        """The hint's line that names the ready PRs it keeps, the one with the words `passing records`. A line for a member left out is not it."""
        return next((line for line in text.splitlines() if "passing records" in line), "")

    def test_hint_names_the_members_the_build_keeps(self):
        fx = reviewed_fixture(BATCH12, jobs={MID: [job("unit-linux", "failure")]})
        rc, out, err, chain = build_run(fx)
        self.assertIsNotNone(chain, "the build left no %s branch to compare the hint with: %s" % (merge.integration_branch(BUILD_NAME), shown(out, err)))
        by_head = {head: number for number, head in fx["heads"].items()}
        kept = sorted(by_head[p2] for _s, _p1, p2 in chain)
        text = self.hint_text(fx)
        named = sorted(int(n) for n in re.findall(r"#(\d+)", self.names_line(text)))
        self.assertTrue(named, "the combine hint's names line names no PR: %s" % text[:300])
        self.assertNotIn(MID, named, "the combine hint names #%d, which the build leaves out for its failed job: %s" % (MID, text[:300]))
        self.assertEqual(named, kept, "the combine hint names %s, but the build keeps %s" % (named, kept))

    def test_hint_prints_a_line_naming_a_member_left_out_for_its_failed_job_before_the_names(self):
        fx = reviewed_fixture(BATCH12, jobs={MID: [job("unit-linux", "failure")]})
        lines = self.hint_text(fx).splitlines()
        names_at = [i for i, line in enumerate(lines) if "passing records" in line]
        self.assertTrue(names_at, "the combine hint has no names line: %s" % "\n".join(lines)[:300])
        before = [line for line in lines[:names_at[0]] if re.search(r"#%d\b" % MID, line)]
        self.assertTrue(before, "the combine hint prints no line for #%d before its names line, though the build leaves it out for its failed job: %s" % (MID, "\n".join(lines)[:300]))
        self.assertIn("unit-linux", before[0], "the combine hint's line for #%d does not name its failed job unit-linux: %r" % (MID, before[0]))

    def test_requiredchecks_none_reads_no_run_and_drops_no_member(self):
        config = json.dumps({"defaultBranch": "main", "merge": {"requiredChecks": "none"}})
        fx = reviewed_fixture(BATCH12, jobs={MID: [job("unit-linux", "failure")]}, files={".github/stamp.json": config})
        rc, out, err, chain = build_run(fx)
        heads = set(fx["heads"].values())
        reads = [c for c in calls(fx["log"]) if c[0] == "gh" and any(h in " ".join(c) for h in heads)]
        self.assertEqual(reads, [], "under requiredChecks none the build reads the runs of a member's head (%d calls): %s" % (len(reads), reads[:1]))
        self.assertNotIn(MID, left_out_lines(out), "under requiredChecks none #%d is left out for a failed run: %s" % (MID, shown(out, err)))
        self.assertEqual(rc, 0, "under requiredChecks none a build that leaves no member out exits %s, not 0: %s" % (rc, shown(out, err)))
        self.assertIsNotNone(chain, "the build left no %s branch, so the batch cannot be checked; the run ended with: %s" % (merge.integration_branch(BUILD_NAME), shown(out, err)))
        self.assertEqual(len(chain), 11, "the batch holds %d merges, not the 11 members behind the front" % len(chain))
        self.assertIn(fx["heads"][MID], [p2 for _s, _p1, p2 in chain], "under requiredChecks none #%d is not a second parent of the batch" % MID)

    def test_first_proof_member_with_a_failed_job_is_left_out_and_named(self):
        self.assert_left_out([job("unit-linux", "failure")], "unit-linux", files=config_files({"requiredChecks": merge.FIRST_PROOF}))

    def test_failed_job_that_ignore_checks_names_does_not_drop_the_member(self):
        ignore = [{"name": "unit-linux", "reason": "fixture: a known flake"}]
        self.assert_stays_in([job("unit-linux", "failure")], "a failed job that merge.ignoreChecks names", files=config_files({"ignoreChecks": ignore}))

    def test_queued_build_leaves_out_a_member_whose_own_run_failed(self):
        root = make_repo({"README.md": "x\n"}, checks=READY)
        heads = add_members(root, TWELVE)
        by_number = dict(heads)
        shims, _log = write_shims(heads={by_number[MID]: [job("unit-linux", "failure")]})
        queue = build_queue(root, heads)
        base = git_ok(root, "rev-parse", "origin/main").strip()
        rc, out, err, _ci = run_build(root, queue, shims=shims)
        left = left_out_lines(out)
        self.assertIn(MID, left, "the queued build keeps #%d though a run of its own head has a failed job; the run ended with: %s" % (MID, shown(out, err)))
        self.assertIn("unit-linux", left[MID], "the line that leaves #%d out does not name its failed job unit-linux: %r" % (MID, left[MID]))
        self.assertEqual(rc, 1, "the queued build that leaves #%d out exits %s, not 1: %s" % (MID, rc, shown(out, err)))
        chain = first_parent_chain(root, merge.integration_branch(BUILD_NAME), base)
        self.assertIsNotNone(chain, "the queued build left no %s branch; the run ended with: %s" % (merge.integration_branch(BUILD_NAME), shown(out, err)))
        self.assertEqual(len(chain), 11, "the queued batch holds %d merges, not the 11 members whose runs did not fail" % len(chain))
        self.assertNotIn(by_number[MID], [p2 for _s, _p1, p2 in chain], "the head of #%d is a second parent of the queued batch though its run failed" % MID)


# The merge-queue window: the base's merge_queue rule says how many entries the queue builds at once (max_entries_to_build). read_measures puts it
# in measures["queue"], with the whole queue's order. A member at a queue position inside the window is not free. A member past it, or not in the
# queue, is free, and a free member needs no minutes comparison. The window counts every session's entries. Only the members the caller passes are
# offered. measures["queue"]: absent when the base has no merge_queue rule; None when a read failed; else {"window": W, "order": [PR numbers in
# queue position order]}. Two more inputs come from the open pull list (one read, the Host.open_pulls route): measures["carried"], the lanes an open
# integration PR carries, as merge.integration_carriers gives them ({lane PR: that integration PR}); and measures["queue"]["batches"], the queued PR
# numbers that are open integration PRs. Absent means no open batch (a case that passes neither); None means the read failed. A carried lane and a
# queued batch are never free, whatever their queue position: a batch in the queue is never pulled out to be refolded, and a lane an open batch
# lists is never picked for another one (owner, 21:46 CST Dec 13, 2026).
MERGE_QUEUE = {"type": "merge_queue", "parameters": {"merge_method": "MERGE", "max_entries_to_build": 3}}  # a window of 3: no default in code is 3


def with_queue(queue):
    """The minutes inputs of the queue cases: lint 550 s and clash 0, so k free members fold when k is 2 or more. Load 0 is under every limit."""
    values = measures(lint=550.0, clash=0.0, rebuild=0.0, load=0.0)
    values["queue"] = queue
    return values


def lane_lints(test, verdict):
    """The count the reason prints first: the members the verdict prices as lane lints, which are the free members with no proof."""
    found = re.match(r"(\d+) lane lints", verdict.reason)
    test.assertIsNotNone(found, "the reason does not count the lane lints it prices: %s" % verdict.reason)
    return int(found.group(1))


class QueueWindow(unittest.TestCase):
    """combine_train.batch_verdict with the queue in measures: which named members are free, and that a read which failed frees nothing."""

    def setUp(self):
        BatchVerdictByMinutes.setUp(self)  # the one home of the brake-mode isolation: each case reads its own config dir

    def test_a_member_inside_the_window_is_not_free_and_those_past_it_are(self):
        # Window 3: #1 to #3 are inside, and #3 sits on the window's last position. #4 and #5 are past it, so two are free. Under the queue they go alone:
        # the batch adds a queue run (owner, 19:56 CST Dec 16, 2026: a batch must beat the queue's wait and must not add runs).
        v = verdict_of(self, [member(n) for n in (1, 2, 3, 4, 5)], with_queue({"window": 3, "order": [1, 2, 3, 4, 5]}))
        self.assertEqual(lane_lints(self, v), 2, "the free count is 2 (#4 and #5), not the 5 members the caller named, and #3 on the last position is inside: %s" % v.reason)
        self.assertFalse(v.fold, "a batch of the two free members adds a queue run, so they go alone: %s" % v.reason)

    def test_a_member_not_in_the_queue_is_free(self):
        # #9 holds no queue entry, so it is free. #1 and #2 sit inside a window of 5, so they are not.
        v = verdict_of(self, [member(n) for n in (1, 2, 9)], with_queue({"window": 5, "order": [1, 2]}))
        self.assertFalse(v.fold, "#9 is the only free member, so one lint must not fold: %s" % v.reason)
        self.assertEqual(lane_lints(self, v), 1, "the free count is 1 (#9, not queued), not 3: %s" % v.reason)

    def test_the_window_counts_the_whole_queue_not_only_the_callers_entries(self):
        # Other sessions hold #90 to #94 at the front. #1 is at position 2, inside a window of 5. #2 is at position 7, past it. Counting only the
        # caller's entries would put #2 at position 2 and leave both inside.
        v = verdict_of(self, [member(1), member(2)], with_queue({"window": 5, "order": [90, 1, 91, 92, 93, 94, 2]}))
        self.assertEqual(lane_lints(self, v), 1, "the free count is 1 (#2 at position 7; #1 is inside at 2), not 0 or 2: %s" % v.reason)
        self.assertFalse(v.fold, "one free lint must not fold: %s" % v.reason)

    def test_a_failed_read_of_the_queue_or_the_open_batches_says_unknown_and_frees_nothing(self):
        # Each failed read goes alone, and its reason says unknown. The named members are free by every other rule, so a read taken as "none" folds
        # them. The queue read fails (members 1 to 3 would be free without it). The open batches read fails: the carried lanes, or the queued batches.
        reads = {
            "queue": ([1, 2, 3], with_queue(None)),
            "carried lanes": ([6, 7, 8], with_carried(None)),
            "queued batches": ([6, 7, 8], with_queue({"window": 5, "order": [1, 2], "batches": None})),
        }
        for name, (numbers, values) in reads.items():
            with self.subTest(failed_read=name):
                v = verdict_of(self, [member(n) for n in numbers], values)
                self.assertFalse(v.fold, "a failed %s read must go alone, not fold: %s" % (name, v.reason))
                self.assertIn("unknown", v.reason, "the reason does not say unknown for a failed %s read: %s" % (name, v.reason))

    def test_a_pr_outside_the_callers_list_is_never_offered(self):
        # The caller names #6 only. #7 and #8 sit past the window in the queue too, and the batch must not take them.
        v = verdict_of(self, [member(6)], with_queue({"window": 5, "order": [1, 2, 3, 4, 5, 6, 7, 8]}))
        self.assertEqual(lane_lints(self, v), 1, "the offered set is #6 alone, so the count is 1, not the queue's free entries: %s" % v.reason)
        self.assertFalse(v.fold, "one offered member must not fold: %s" % v.reason)

    def test_a_queued_integration_pr_past_the_window_is_not_free(self):
        # Window 3: #1 to #3 are inside, #4 and #5 are past it. #5 is an integration PR in the queue, a batch that is never pulled out to be refolded,
        # wherever it sits. So only #4 is free: one lint, no fold. Without the batch rule #4 and #5 are both free, and they fold.
        v = verdict_of(self, [member(n) for n in (1, 2, 3, 4, 5)], with_queue({"window": 3, "order": [1, 2, 3, 4, 5], "batches": [5]}))
        self.assertEqual(lane_lints(self, v), 1, "the free count is 1 (#4; #5 is a queued batch), not 2: %s" % v.reason)
        self.assertFalse(v.fold, "one free lint must not fold: %s" % v.reason)

    def test_a_pr_an_open_integration_pr_carries_is_not_free(self):
        # #2 is a lane that the open integration PR carries. #1 and #3 are free, so two lints fold: 1100 s against 550 s. Counting #2 gives three.
        v = verdict_of(self, [member(n) for n in (1, 2, 3)], with_carried({2: 900}))
        self.assertEqual(lane_lints(self, v), 2, "the free count is 2 (#1 and #3; #2 is carried by an open integration PR), not 3: %s" % v.reason)
        self.assertTrue(v.fold, "two free lints of 550 s cost 1100 s, more than one lint (550 s), so they must fold: %s" % v.reason)

    def test_a_pr_no_open_integration_pr_carries_stays_free(self):
        # The control: no lane is carried, so all three members are free, and three lints fold.
        v = verdict_of(self, [member(n) for n in (1, 2, 3)], with_carried({}))
        self.assertEqual(lane_lints(self, v), 3, "no open integration PR carries a lane, so all three are free: %s" % v.reason)
        self.assertTrue(v.fold, "three free lints of 550 s cost 1650 s, more than one lint, so they must fold: %s" % v.reason)


def with_carried(carried):
    """The minutes inputs of the open-batch cases, with no queue: lint 550 s and clash 0, as with_queue. `carried` maps each lane to the open
    integration PR that carries it (merge.integration_carriers), or is None when the open pull list could not be read."""
    values = measures(lint=550.0, clash=0.0, rebuild=0.0, load=0.0)
    values["carried"] = carried
    return values


class QueueHost(RecordedHost):
    """RecordedHost with the reads that read_measures takes beyond the closed list: queue_rule (merge.Host.queue_rule: the base's merge_queue rule, or
    None), queue_order (the whole queue's PR numbers in position order, every session's) and open_pulls (the open pull list: `open_pulls` holds its PRs).
    `fail` names the read that raises merge.Stop: "rule", "order" or "open"."""

    def __init__(self, rule=None, order=(), fail=None, open_pulls=()):
        super().__init__(open_pulls=open_pulls)
        self.rule, self.order, self.fail = rule, list(order), fail

    def queue_rule(self):
        if self.fail == "rule":
            raise merge.Stop("cannot read the rules of main")
        return self.rule

    def queue_order(self):
        if self.fail == "order":
            raise merge.Stop("cannot read the merge queue")
        return list(self.order)

    def open_pulls(self):
        if self.fail == "open":
            raise merge.Stop("cannot read the open pull requests")
        return super().open_pulls()


class QueueWindowRead(unittest.TestCase):
    """combine_train.read_measures(host) puts the queue in its measures: the window from the base's merge_queue rule and the whole queue's order. A failed
    read is None, and a base with no merge_queue rule has no queue key. It also puts the open integration PRs' carried lanes (carried) and the queued
    batches (queue "batches") in its measures, both from the one open pull list; a failed open read makes both None."""

    def read(self, host):
        return MeasuresFromIntegrationPRs.read(self, host)  # the one home of the read with the load reader patched

    def test_the_window_is_the_base_rules_max_entries_to_build(self):
        got = self.read(QueueHost(rule=MERGE_QUEUE, order=[12, 11, 13]))
        self.assertIn("queue", got, "read_measures puts no queue in its measures, so the window is not read from the base's merge_queue rule: %s" % sorted(got))
        self.assertEqual(got["queue"]["window"], 3, "the window is the rule's max_entries_to_build (3), got %r" % (got["queue"],))
        self.assertEqual(got["queue"]["order"], [12, 11, 13], "the order is the whole queue in position order, got %r" % (got["queue"],))

    def test_a_failed_queue_read_is_none_not_absent(self):
        for fail in ("rule", "order"):
            with self.subTest(failed_read=fail):
                got = self.read(QueueHost(rule=MERGE_QUEUE, order=[1, 2], fail=fail))
                self.assertIn("queue", got, "a failed %s read leaves no queue key, so it cannot be told from a base with no queue" % fail)
                self.assertIsNone(got["queue"], "a failed %s read must be None, got %r" % (fail, got["queue"]))
        with self.subTest(failed_read="open"):
            got = self.read(QueueHost(rule=MERGE_QUEUE, order=[1, 2], fail="open"))
            self.assertIn("carried", got, "a failed open read leaves no carried key, so it cannot be told from no open integration PR: %s" % sorted(got))
            self.assertIsNone(got["carried"], "a failed open read must give carried None, got %r" % (got["carried"],))
            self.assertIn("batches", got.get("queue") or {}, "a failed open read leaves no queued batches key, so it cannot be told from none: %r" % (got.get("queue"),))
            self.assertIsNone(got["queue"]["batches"], "a failed open read must give the queued batches None, got %r" % (got["queue"],))

    def test_an_open_integration_pr_fills_the_carried_lanes_and_the_queued_batches(self):
        # #3900 and #3901 are open integration PRs, and #3930 is an open lane with no freeze block. #3900 holds position 2 in the queue, so it is a
        # queued batch; #3901 is not queued. #3900 carries lanes #3911 and #3912, and #3901 carries #3921.
        open_prs = [block_pr(3900, "carry-a", lanes=[3911, 3912], state="open"), block_pr(3901, "carry-b", lanes=[3921], state="open"),
                    lane_pr(3930)]
        got = self.read(QueueHost(rule=MERGE_QUEUE, order=[3930, 3900], open_pulls=open_prs))
        self.assertIn("carried", got, "read_measures puts no carried key, so no lane is read as carried by an open integration PR: %s" % sorted(got))
        self.assertEqual(got["carried"], {3911: 3900, 3912: 3900, 3921: 3901},
                         "carried is each lane -> the open integration PR that carries it, got %r" % (got["carried"],))
        self.assertEqual(got["queue"]["batches"], [3900], "the queued batches are the queued PRs that are open integration PRs, got %r" % (got["queue"],))

    def test_a_base_with_no_merge_queue_has_no_queue_key(self):
        got = self.read(QueueHost(rule=None, order=[]))
        self.assertNotIn("queue", got, "a base with no merge_queue rule has a queue key (%r), so its verdict would change" % (got.get("queue"),))


class BuildQueueWindow(unittest.TestCase):
    """combine_train --build under a merge queue (the shim serves its rule and reply): a member inside the window is no member, and a failed queue
    read builds nothing and exits 2."""

    def test_build_leaves_out_a_member_inside_the_queue_window_and_builds_the_rest(self):
        fx = reviewed_fixture(BATCH12, served=served_queue(order=[MID]))  # MID sits at position 1, inside the window of 3
        rc, out, err, chain = build_run(fx)
        self.assertIsNotNone(chain, "the build left no %s branch, so the batch cannot be checked; the run ended with: %s" % (merge.integration_branch(BUILD_NAME), shown(out, err)))
        self.assertNotIn(fx["heads"][MID], [p2 for _s, _p1, p2 in chain], "the head of #%d is a second parent of the batch, though it sits inside the queue window" % MID)
        self.assertEqual(len(chain), 10, "the batch holds %d merges, not the 10 members outside the window" % len(chain))
        self.assertRegex(out, r"not a member #%d: .*position 1 of the merge queue" % MID, "the build does not say why #%d is no member: %s" % (MID, shown(out, err)))
        self.assertNotIn(MID, left_out_lines(out), "#%d is named left out, though it is no member and gets no Dropped line: %s" % (MID, shown(out, err)))
        self.assertEqual(rc, 0, "the build exits %s, not 0: a member that is no member is no left-out exit (1): %s" % (rc, shown(out, err)))

    def test_a_failed_queue_read_exits_2_and_builds_no_branch(self):
        fx = reviewed_fixture(BATCH12, served=served_queue(failed=True))
        rc, out, err, _chain = build_run(fx)
        self.assertEqual(rc, 2, "the build exits %s, not 2 (unknown), though the merge queue cannot be read: %s" % (rc, shown(out, err)))
        self.assertIn("unknown", out, "the build does not say unknown for a failed queue read: %s" % shown(out, err))
        self.assertFalse(branch_exists(fx["root"], merge.integration_branch(BUILD_NAME)), "a failed queue read still made the branch %s" % merge.integration_branch(BUILD_NAME))
        control = reviewed_fixture(BATCH12, served=served_queue(order=[]))  # the same build with a readable, empty queue: it builds
        rc, out, err, chain = build_run(control)
        self.assertIsNotNone(chain, "control: a readable, empty queue left no %s branch; the run ended with: %s" % (merge.integration_branch(BUILD_NAME), shown(out, err)))
        self.assertEqual(rc, 0, "control: a readable, empty queue exits %s, not 0: %s" % (rc, shown(out, err)))


class HintQueueWindow(unittest.TestCase):
    """The combine hint (merge.combine_hint) under a merge queue: a member inside the window is no member, so the hint names the rest and prints,
    before its names line, a line that says why the member is left out."""

    def test_hint_leaves_out_a_member_inside_the_queue_window_and_says_why(self):
        # The base's merge_queue rule is served by the host's own REST fake (hint_text's rules); the queue's order is the shim's GraphQL reply.
        fx = reviewed_fixture(BATCH12, served={"graphql": queue_in_order([MID])})  # MID sits at position 1, inside the window of 3
        text = BatchMemberOwnRunGreen.hint_text(self, fx, rules=[MERGE_QUEUE])
        names = BatchMemberOwnRunGreen.names_line(text)
        self.assertTrue(names, "the combine hint has no names line: %s" % text[:300])
        named = sorted(int(n) for n in re.findall(r"#(\d+)", names))
        self.assertNotIn(MID, named, "the combine hint names #%d, which sits inside the queue window and is no member: %s" % (MID, text[:300]))
        self.assertEqual(named, [n for n in TWELVE[1:] if n != MID], "the combine hint names %s, not the members behind the front outside the window" % named)
        lines = text.splitlines()
        names_at = next(i for i, line in enumerate(lines) if "passing records" in line)
        why = [line for line in lines[:names_at] if re.search(r"#%d is left out of the combine: .*position 1 of the merge queue" % MID, line)]
        self.assertTrue(why, "the combine hint prints no line before its names for #%d, which sits at position 1 of the queue: %s" % (MID, "\n".join(lines)[:300]))


class QueueOrderReply(unittest.TestCase):
    """merge.Host.queue_order, the real method, with a stub gh first on PATH: it reads the queue's entries in position order, and refuses a failed
    reply and an unreadable one with merge.Stop."""

    def read(self, served):
        """-> (what queue_order returned, or the Stop it raised; the gh calls the stub logged). The stub is the only gh the read can reach."""
        cwd = scratch("queue-order-")
        shims, log = write_shims(names=("gh",), graphql=served)
        with unittest.mock.patch.dict(os.environ, {"PATH": shims + os.pathsep + os.environ.get("PATH", "")}):
            strip_caller_env()
            try:
                got = merge.Host(cwd=cwd, pause=lambda *_: None).queue_order()
            except merge.Stop as e:
                got = e
        gh_calls = [c for c in calls(log) if c[0] == "gh"]
        self.assertTrue(any("graphql" in c for c in gh_calls), "queue_order made no graphql call through the stub gh: %r" % gh_calls)  # scope: the read reached the stub
        return got

    def test_entries_come_back_in_position_order_not_reply_order(self):
        got = self.read(queue_reply([(3, 40), (1, 57), (2, 12)]))  # the reply lists position 3 first
        self.assertEqual(got, [57, 12, 40], "queue_order returned %r, not the PR numbers in position order" % (got,))

    def test_a_failed_reply_is_refused(self):
        got = self.read(QUEUE_FAILED)
        self.assertIsInstance(got, merge.Stop, "a failed queue read returned %r, not a refusal (merge.Stop)" % (got,))
        self.assertIn("merge queue", str(got), "the refusal does not name the merge queue: %s" % (got,))

    def test_an_unreadable_reply_is_refused(self):
        for label, body in (("not JSON", "<html>oops"), ("no merge queue", json.dumps({"data": {"repository": {"mergeQueue": None}}}))):
            with self.subTest(reply=label):
                got = self.read((0, body))
                self.assertIsInstance(got, merge.Stop, "a reply with %s returned %r, not a refusal (merge.Stop)" % (label, got))


if __name__ == "__main__":
    unittest.main(verbosity=2)
