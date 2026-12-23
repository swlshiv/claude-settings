#!/usr/bin/env python3
"""Fixture suite for merge/merge.py, the git and GitHub halves.

Run: python3 merge/test_merge.py
MERGE_TESTS=windows-slice runs only the marked tests. MERGE_SHARD=<i>/<n> then runs every n-th test,
starting at the i-th (1-based): the n shards are disjoint and together hold every test, so CI can split
the suite across jobs and drop none.
No network, no real repo. Every run uses a local bare origin in a temp dir, the real
actions/stamp/stamp.mjs, and a fake Host for the git half. The lock backend is
GitLock against that origin. The GitHub half (Host) is covered with a fake `gh` on PATH. The lock cases, GhLock's among them, are in
merge/test_merge_lock.py.
"""
import argparse, ast, atexit, calendar, contextlib, inspect, io, pathlib, json, os, re, shutil, signal, socket, stat, subprocess, sys, tempfile, threading, time, tokenize, types, unittest, unittest.mock
import ctypes  # the Windows-branch test patches os.name; ctypes' own import would then take the Windows path on Linux, so it loads here first

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import merge  # noqa: E402
import combine_train  # noqa: E402  the build's member rule (one home: merge/combine_train.py)
sys.path.append(os.path.join(HERE, "..", "janitor"))  # noqa: E402  janitor/sweep.py: the one sweep a confirm runs after a merge
import sweep  # noqa: E402
import agent_end_reap  # noqa: E402  janitor/agent_end_reap.py: _log_lock, the flock the after-merge lock is taken with (the test holds it as another run would)
from required_check import REQUIRED_CHECK  # noqa: E402  the one home of the required check's name (hooks/required_check.py)
import decision_watch  # noqa: E402  the one model caller (hooks/decision_watch.py); merge.py puts hooks on sys.path
import merge_options  # noqa: E402  the one home of the long option names the guard reads (hooks/merge_options.py)
sys.path.append(os.path.join(os.path.dirname(HERE), "lint"))  # append: no lint module shadows one this suite imports
import hook_catalog  # noqa: E402  the generator's concept markers and its path names (lint/hook_catalog.py, one home for the concept fixtures)
import _test_git  # noqa: E402,F401  test-run signing opt-out (lint/_test_git.py)
import _test_temp  # noqa: E402  test-temp-standard: the run folder's one home (lint/_test_temp.py)
import _test_standin  # noqa: E402  the one home of a stand-in program and of program_named (lint/_test_standin.py)
sys.path.append(os.path.join(os.path.dirname(HERE), "testing"))  # append: no testing module shadows one this suite imports
from title_codes import set_codes  # noqa: E402  the title codes a line sets (testing/title_codes.py)
import shallow_clone  # noqa: E402  the one shallow-clone fixture (testing/shallow_clone.py)
import cpu_wait  # noqa: E402  the one stand-in for the CPU wait (testing/cpu_wait.py)
import guard_load_brake  # noqa: E402  the brake's CPU judge: load_stand_in patches its reading, never the live load
REAL_CPU_WAIT = guard_load_brake.wait_for_cpu  # captured before setUpModule's quiet stand-in (cpu_wait.start_quiet) replaces it


def no_sleep(seconds):  # a case whose CPU reads under the limit never polls again: a sleep means the reading was over it
    raise AssertionError("the CPU wait slept %r s in a case whose CPU is under the limit" % (seconds,))
import merge_tool_copy  # noqa: E402  the merge tool and the family files it loads by path (testing/merge_tool_copy.py)
import disk_floor  # noqa: E402  the one stand-in for the disk floor (testing/disk_floor.py): run_ready_checks reads the drives first
from shards import iter_tests, select_shard as select_named_shard, shard_loader  # noqa: E402  the one shard helper (testing/shards.py)
from proc_fixture import stop_group, wait_for  # noqa: E402  the one home of the process helpers (testing/proc_fixture.py)
from batch_history import head_of  # noqa: E402  the batch-verdict fakes (testing/batch_history.py)
sys.path.append(os.path.join(os.path.dirname(HERE), "skills", "roadmap"))  # append: no roadmap module shadows one this suite imports
import test_build as roadmap  # noqa: E402  the roadmap fixture: STEP, session_row, BUCKET_* (one home: skills/roadmap/test_build.py)
import test_rule_audit as audit  # noqa: E402  the cite pattern and the exempt list, one home (lint/test_rule_audit.py)
import test_compliance_probes as aligned  # noqa: E402,F401  merge/test_merge_ready_pass.py reads it from here: the aligned group's record and citing-unit fixture text, one home (lint/test_compliance_probes.py)
from test_windows_split import check_row_name  # noqa: E402  the one home of the map from a job id to the name its check row carries (checks.yml, through job_names)
import ruled_store  # noqa: E402,F401  the one reader of the ruling store (lint/ruled_store.py)
sys.path.append(os.path.join(os.path.dirname(HERE), "hooks"))  # append: no hook module shadows one this suite imports
import guard as hook_guard  # noqa: E402  is_test_rel, the one home of what a test path is (hooks/guard.py)
import guard_merge as merge_guard  # noqa: E402,F401  merge/test_merge_ready_pass.py reads it from here: _ready_stood_shas, the merge guard's reader of a ready line (hooks/guard_merge.py)
from shared_names import GH_FALLBACK_LOGIN  # noqa: E402  the owner's fallback gh login (hooks/shared_names.py): a lane-lint PASS it posts counts
CITE_HOMES = audit.cite_homes()  # read live from the repo when this run starts

def printed(out, marker):
    """The first printed line of `out` that holds `marker`, or ""."""
    return next((line for line in out.splitlines() if marker in line), "")

def assert_cites(test, rid, line):
    """The printed refusal `rid` must cite a decision or a rule in its line, unless it is in the exempt list."""
    test.assertTrue(line, "no printed line for refusal %s" % rid)
    test.assertTrue(rid in audit.REFUSAL_UNCITED_EXEMPT or audit.cites(line, CITE_HOMES),
                    "refusal %s prints no cite: %s" % (rid, line))

_RUN_FOLDER = []
def run_folder():
    """This run's one folder (test-temp-standard), made on the first request and removed when the process exits. Every helper below takes its temp folder from it."""
    if not _RUN_FOLDER:
        _RUN_FOLDER.append(_test_temp.run_folder())
        atexit.register(shutil.rmtree, _RUN_FOLDER[0], True)
    return _RUN_FOLDER[0]

os.environ.update(LC_ALL="C", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
                  GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
# CI has no machine identity, and git's auto-detect of one fails there. useConfigOnly makes a local run refuse a commit with no identity
# as CI does. The env identity above covers every fixture commit, so no fixture needs a flag of its own.
_n = int(os.environ.get("GIT_CONFIG_COUNT") or 0)
os.environ.update(GIT_CONFIG_COUNT=str(_n + 1), **{"GIT_CONFIG_KEY_%d" % _n: "user.useConfigOnly", "GIT_CONFIG_VALUE_%d" % _n: "true"})
# CI sets none of these and a cloud session sets all three. A cloud session's values would make every `--confirm` case below meet the
# merge-role check and make a role writer write the live session's role file. A case that needs one sets it (CloudSession.cloud).
for _name in ("CLAUDE_CODE_REMOTE", "CLAUDE_CODE_REMOTE_SESSION_ID", "CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_HOST_SESSION_ID", "CLAUDE_CODE_ENTRYPOINT"):
    os.environ.pop(_name, None)  # the local session id reads must not leak into a case
# The config folder is one that does not exist, under this run's folder: no session record is read, as on CI, and the real
# ~/.claude is never read. A case that needs a record sets its own folder.
os.environ["CLAUDE_CONFIG_DIR"] = os.path.join(run_folder(), "config")
# The App folder (key.pem, app.json) is one that does not exist, under this run's folder: no App key is read and no App token is minted, and no
# child run reads the owner's key. A case that needs the App sets its own folder (AppFixture).
os.environ["CLAUDE_MERGE_APP_DIR"] = os.path.join(run_folder(), "app-none")
# The gh shim's App folder and mint seam, pinned the same way: bin/gh is found through ~/.claude/bin whatever PATH says (hooks/_nowindow.py),
# so a merge child that runs a gh read could reach a real App without these. The folder is missing and the port is closed.
os.environ["CLAUDE_GH_APPS_DIR"] = os.path.join(HERE, "claude-gh-apps-none")
os.environ["CLAUDE_GH_APP_API"] = "http://127.0.0.1:9"

def windows_slice(x):
    """Mark a test or a leaf class as Windows-specific. MERGE_TESTS=windows-slice runs only these.
    Put it outermost on a test, so a skip decorator below it keeps the mark. Never mark a base class."""
    x._windows_slice = True
    return x

def select_tests(suite, mode):
    """"" keeps every test. "windows-slice" keeps the marked ones. Anything else, or an empty slice, stops the run."""
    if mode == "":
        return suite
    if mode != "windows-slice":
        raise SystemExit(f"MERGE_TESTS={mode!r}: want unset or 'windows-slice'. Nothing ran.")
    keep = [t for t in iter_tests(suite) if t.__class__.__dict__.get("_windows_slice")
            or getattr(getattr(t, t._testMethodName), "_windows_slice", False)]
    if not keep:
        raise SystemExit("MERGE_TESTS=windows-slice: no test is marked. Nothing ran.")
    return unittest.TestSuite(keep)

def select_shard(suite, value):
    """MERGE_SHARD's form of testing/shards.py select_shard: the variable's name is the only difference."""
    return select_named_shard(suite, value, "MERGE_SHARD")

def sh(cwd, *cmd):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    assert r.returncode == 0, (cmd, r.stdout, r.stderr)
    return r.stdout.strip()

def tree_listed(cwd, path):
    """-> True when `git worktree list` names `path`. Git prints C:/ paths on Windows, so both sides are normalized."""
    norm = lambda p: os.path.normcase(os.path.realpath(p))
    out = sh(cwd, "git", "worktree", "list", "--porcelain")
    return norm(path) in {norm(l[9:]) for l in out.splitlines() if l.startswith("worktree ")}

def put(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if isinstance(text, bytes):  # the bytes as given, so a case writes its line ends the same on every platform
        with open(path, "wb") as f:
            f.write(text)
        return
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)

def put_shim(path, text):
    """Write an extension-less fake program and make it runnable from PATH.

    merge.py resolves programs with shutil.which, which on Windows only matches
    PATHEXT extensions (.exe/.cmd/...), never an extension-less script. So on
    Windows we also drop a matching `<name>.cmd` beside it that re-dispatches
    to the script through the current Python.
    """
    put(path, text)
    os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR)
    if os.name == "nt":
        put(path + ".cmd", '@"%s" "%%~dp0%s" %%*\n' % (sys.executable, os.path.basename(path)))

CONFIG = {
    "defaultBranch": "main",
    "regenerate": '[ -z "$MERGE_TEST_HOOK" ] || bash "$MERGE_TEST_HOOK"',
    "kinds": [{"id": "decision", "folder": "docs/decisions", "filePattern": "*.md", "prefix": "D", "pad": 3,
               "idTemplate": "{prefix}-{n}", "pendingRegex": "^id:[ \\t]*pending[ \\t]*$", "location": "frontmatter",
               "order": "filename", "numbering": "max_plus_one", "slugField": "slug", "glossField": "title"}],
    "merge": {"method": "merge", "deadlineMinutes": 5, "afterMerge": [], "deleteBranch": True},
}

def record(id_, slug):
    return f"---\nid: {id_}\nslug: {slug}\ntitle: {slug.title()}\n---\nbody\n"

FAKE_NOW = calendar.timegm((2026, 10, 2, 0, 0, 0))  # the clock of every FakeHost, one day after batch_pull's default created_at: Host.now, pinned

def complete_config(**fields):
    """CONFIG with a complete merge block (requiredChecks set), so no defaults notice prints on the base; `fields` replace its merge keys.
    CONFIG itself leaves requiredChecks out, and the notice is printed above the stop line a case reads."""
    return json.dumps(dict(CONFIG, merge=dict(CONFIG["merge"], requiredChecks=["checks"], **fields)))

FAKE_REPO = "owner/repo"  # the repository a FakeHost pull request's head and base both live in, as the info dict names them (owner/name)
# GitHub's merge_queue rule as `rules/branches/<base>` lists it (a ruleset's rule entry), for a case that puts the base on a queue
QUEUE_RULES = [{"type": "merge_queue", "parameters": {"merge_method": "MERGE", "grouping_strategy": "ALLGREEN", "max_entries_to_build": 5,
                "max_entries_to_merge": 5, "min_entries_to_merge": 1, "min_entries_to_merge_wait_minutes": 0, "check_response_timeout_minutes": 90}}]
QUEUE_RULE = QUEUE_RULES[0]

LANDED_AT = "2026-12-01T20:20:00Z"  # a pull request's merged_at, as GitHub writes it
LANDED_END = "to the merge (2026-12-01 14:20 CST)"  # how the pace wall-clock line ends for LANDED_AT


HOST_INFO = merge.Host.info  # bound at import: a case may patch merge.Host itself


class FakeHost:
    """The GitHub half, scripted. `other` is a second clone that plays a competing pusher and the merger."""
    built = True
    head_repo = base_repo = FAKE_REPO  # the repositories pr() reports: a case sets head_repo to another for a fork
    own_number = 7  # the lane's own PR: pr() serves its head from the branch; the lane-lint cases name it 7

    def now(self):
        # A method, not an instance attribute: a subclass that moves its own clock (LagHost) overrides it.
        return FAKE_NOW  # Host.now: reviewed_read reads it, so an age is the same on every run

    def server_now(self):
        return FAKE_NOW  # Host.server_now: GitHub's clock in epoch seconds; the idle red rule reads a PR's age on it, never on now()

    def __init__(self, root, other, branch="feat"):
        self.root, self.other, self.branch = root, other, branch
        self.cwd = root  # Host.cwd, the checkout that git reads run in (main sets it as Host(cwd=root))
        self.checks, self.refuse, self.on_wait, self.on_claim = (True, ""), None, None, None  # on_claim: fires once after the claim push, wait or no wait
        self.head_override, self.mergeable = None, "MERGEABLE"
        self.pr_state = "OPEN"
        self.draft = False
        self.body = ""  # the PR body gh reports: a `Drops-lines:` line in it excuses a path at the silent-undo check
        self.base, self.base_seq = "main", None  # base_seq: one base per pr() read, the last one repeats
        self.waits, self.seq, self.state = [], None, "green"  # waits: (sha, prior) per call; seq: scripted results, then self.checks
        self.pr_calls = []  # each n the run read through pr(): a refusal before any host read leaves it empty
        self.readies, self.ready_refuse = [], None  # readies: each n a draft confirm asked to mark ready; ready_refuse: the reason the host refuses
        self.batch_pulls, self.batch_pr_calls = {}, []  # batch_pulls: the pull requests add_pr holds, by number; batch_pr_calls: each branch batch_pr read
        self.posted = []  # (n, body) of each comment post_comment was asked to make: a lane-lint PASS
        self.pulls, self.pull_list_reads = None, 0  # pulls: {number: REST row} of the other PRs a case scripts (None: the own PR only); pull_list_reads: each open_pulls call
        self.changed, self.files_error = [("README.md", "modified", 0)], None  # changed: the (path, status, additions) triples pr_files reports; files_error: raised by pr_files instead
        self.changed_files = None  # the changed_files count pr reports; None is the length of changed. The count check is the real Host's, so this fake does not check it
        self.draft_rows, self.draft_reads = None, []  # draft_rows: {sha: check-run rows} a case scripts for the draft's touched-tests read; None reads a pass. draft_reads: each read path
        self.named_checks = []  # (name, state, head) rows of the check runs a head holds, state a gh bucket (pass, fail, pending); check_state reads them
        self.labels, self.label_writes = {}, []  # labels: {PR number: [label names]} pr() reports; label_writes: each ("add", n, names) or ("remove", n, name) a sync made
        self.queue_ahead, self.queue_snapshots, self.queue_stop = [], [], None  # queue_ahead: (number, head) of each entry ahead, in queue order (queue_entries); queue_snapshots: each read of the queue; queue_stop: the reason a read stops with, in place of an answer (an unreadable queue)
        self.cloud_enqueued, self.cloud_answer = [], (True, "")  # each cloud_enqueue call, and what it answers
        self.queue, self.enqueued, self.on_enqueue = None, [], None  # queue: the base's merge_queue rule a case sets (QUEUE_RULE), None for no queue; enqueued: each (n, sha) enqueue call; on_enqueue: a hook that runs inside the call, with the lock held
        self.lock_probe, self.queue_lock = None, []  # lock_probe: a callable Env sets to read the merge lock on origin (True while it is held); queue_lock: that read at each queue read, in order
        self.dequeued, self.dequeue_lock, self.on_dequeue = [], [], None  # dequeued: each n a take-out call removed from the queue; dequeue_lock: the merge lock's read inside each call; on_dequeue: a hook that runs inside the call, with the lock held
        self.fast_only_on = False  # a case sets True: the head's suite jobs were skipped by the fast-PR flag (build D), so the green proof is fast-only
        self.merge_commit = None  # the merge commit of the pull request once a queue merged it (pr() reports it as merge_commit); None while it is open
        self.landed_at = None  # GitHub's merged_at of that queue merge (pr() reports it as merged_at); None while it is open
        self.state_reads = []  # the sha of each head_state read, in order: a case proves a read named the sha it waited on

    def pr_files(self, n, changed=None):  # the (path, status, additions) triples of the pull request, as Host.pr_files reports them
        if self.files_error:
            raise merge.Stop(self.files_error)
        return list(self.changed)

    def pr_paths(self, n, changed=None):  # the new path of each changed file, as Host.pr_paths reports them; it reads pr_files, so a files_error raises here too
        return [p for p, _, _ in self.pr_files(n, changed)]

    def review_comments(self, since):  # {PR number: [review record bodies]}: none here, so a record run reads no earlier record; the record cases pass theirs through PullsHost
        return {}

    def pages(self, rel, key=None, fields=None):  # the open pull list reviewed_read reads; none open unless a case scripts one
        return []

    def pr(self, n):
        self.pr_calls.append(n)
        if n in self.batch_pulls:  # a batch case's pull request, read from its own entry
            return self.pr_info(n)
        if self.pulls is not None and n != self.own_number:  # a scripted PR: its row, or the 404 Host.pr raises for a PR that is not there
            if n not in self.pulls:
                raise merge.Stop(f"reading the pull request failed: HTTP 404: Not Found (#{n})")
            row = self.pulls[n]
            return {"head": row["head"]["sha"], "branch": row["head"]["ref"], "base": row["base"]["ref"], "state": row["state"].upper(),
                    "mergeable": "MERGEABLE", "merge_state": "CLEAN", "draft": bool(row["draft"]), "body": row["body"] or "",
                    "head_repo": self.head_repo, "base_repo": self.base_repo}
        head = merge.origin_head(self.root, self.branch)
        base = (self.base_seq.pop(0) if len(self.base_seq) > 1 else self.base_seq[0]) if self.base_seq else self.base
        info = HOST_INFO(REST.pull(n, self.head_override or head, self.branch, base, draft=self.draft))  # Host.info is the home of the field names
        del info["created"]  # this fake reports no created time for its own pull request
        info.update(state=self.pr_state, body=self.body, mergeable=self.mergeable, labels=list(self.labels.get(n, [])),
                    changed_files=len(self.changed) if self.changed_files is None else self.changed_files,
                    head_repo=self.head_repo, base_repo=self.base_repo, merge_commit=self.merge_commit, merged_at=self.landed_at)
        return info

    def open_pulls(self):
        """-> the open pull requests as `GET pulls` lists them: the own PR, then each scripted row that is open. Each call is one list read."""
        self.pull_list_reads += 1
        head = self.head_override or merge.origin_head(self.root, self.branch)
        own = REST.list_item(self.own_number, head, self.branch, self.base, body=self.body, draft=self.draft)
        return [own] + [row for row in (self.pulls or {}).values() if row["state"] == "open"]

    def required_names(self):
        return ["checks"]

    def add_labels(self, n, names):  # the one label write a sync makes per pull request: the call is recorded, no state changes here
        self.label_writes.append(("add", n, tuple(names)))

    def remove_label(self, n, name):  # one label removal: recorded, no state changes here
        self.label_writes.append(("remove", n, name))

    def head_state(self, n, sha=None):  # the real Host.head_state takes the head's sha too
        self.state_reads.append(sha)
        return self.state

    def queue_rule(self):  # the fake of Host.queue_rule: the base's merge_queue rule, or None when the base has no queue
        return self.queue

    def queue_entries(self):  # the fake of Host.queue_entries: the entries ahead in queue order; each read is recorded with the merge lock's state, and queue_stop makes it fail
        self.queue_snapshots.append(self.queue)
        self.queue_lock.append(self.lock_probe() if self.lock_probe else None)  # recorded before a stop: an unreadable queue still shows the lock it was read under
        if self.queue_stop:
            raise merge.Stop(self.queue_stop)
        return list(self.queue_ahead)

    def enqueue(self, n, sha):  # the fake of Host.enqueue (GitHub's enqueuePullRequest at expectedHeadOid sha) -> (ok, why); on_enqueue runs inside the call
        self.enqueued.append((n, sha))
        if self.on_enqueue:
            self.on_enqueue()
        return True, ""

    def dequeue(self, n):  # the fake of Host.dequeue (GitHub's dequeuePullRequest for pull request n) -> (ok, why); on_dequeue runs inside the call
        self.dequeued.append(n)
        self.dequeue_lock.append(self.lock_probe() if self.lock_probe else None)
        if self.on_dequeue:
            self.on_dequeue()
        return True, ""

    def cloud_enqueue(self, n, sha):  # the fake of Host.cloud_enqueue (the cloud's REST auto-merge route) -> (ok, why); cloud_answer scripts a refusal
        self.cloud_enqueued.append((n, sha))
        return self.cloud_answer

    def fast_only(self, sha):  # the fake of Host.fast_only: True when the head's suite jobs were skipped by the fast-PR flag (build D)
        return self.fast_only_on

    def check_state(self, n, sha, name):  # the fake of the per-check read: the state of check `name` on head `sha`, or None when that check has no row there
        rows = [state for row_name, state, head in self.named_checks if row_name == name and head == sha]
        return rows[-1] if rows else None

    def batch_member_runs(self, members, heads):  # the fake of Host.batch_member_runs -> (kept, left): no head reads a failed run here, so every member stays; the real split is pinned by BatchMemberOwnRunGreen
        return list(members), []

    def holds_head(self, head, other):  # no base holds a head this fake reads: a record's head is a past head only where a case says so
        return False

    def holds_head_gh(self, head, other):  # the GitHub compare reads as holds_head does: no base holds a head this fake reads
        return False

    def commit_read(self, sha):  # no commit has a parent: a walk from the live head ends at once, so a head this fake never had reads as no past head
        return [], None

    def base_state(self, base, flows):  # main's latest run is green unless a case says so (RedMainBrake)
        return "green", ""

    def wait_checks(self, n, sha, d, prior=None):
        self.waits.append((sha, prior))
        if prior is not None and self.on_wait:  # on_wait: a case whose premise is the wait itself. A claim-time hook is on_claim
            self.on_wait()
        return self.seq.pop(0) if self.seq else self.checks

    def merge(self, n, method, sha):
        if self.refuse:
            return None, self.refuse
        live = merge.origin_head(self.root, self.branch)
        if sha != live:  # GitHub's PUT names the head it merges: a head that moved is a 409, and nothing merges
            return None, f"409: #{n} is at {live[:9]}, not the {sha[:9]} the merge names"
        self.merged = True
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", self.base, f"origin/{self.base}")
        sh(o, "git", "merge", "-q", "--no-ff", "-m", f"merge #{n}", sha)
        sh(o, "git", "push", "-q", "origin", self.base)
        return sh(o, "git", "rev-parse", "HEAD"), ""

    def ready(self, n):  # the mark-ready call after a draft confirm's push -> (ok, why). On success the host clears the draft flag.
        self.readies.append(n)
        if self.ready_refuse:
            return False, self.ready_refuse
        if n in self.batch_pulls:  # the batch cases: the pull request's own draft flag clears too
            self.batch_pulls[n]["draft"] = False
        self.draft = False
        return True, ""

    def add_pr(self, n, branch, base="main", state="OPEN", draft=False, body=""):  # a pull request by number, with its head branch on origin
        self.batch_pulls[n] = {"branch": branch, "base": base, "state": state, "draft": draft, "body": body}

    def pr_info(self, n):  # the same fields as pr(), read from the entry add_pr or create_pr made
        p = self.batch_pulls[n]
        return {"head": merge.origin_head(self.root, p["branch"]), "branch": p["branch"], "base": p["base"], "state": p["state"],
                "mergeable": "MERGEABLE", "merge_state": "CLEAN", "draft": p["draft"], "body": p["body"],
                "head_repo": self.head_repo, "base_repo": self.base_repo}

    def batch_pr(self, branch):  # the open pull request whose head is `branch`, as (n, info), or None
        self.batch_pr_calls.append(branch)
        hits = [n for n, p in self.batch_pulls.items() if p["branch"] == branch and p["state"] == "OPEN"]
        return (hits[0], self.pr_info(hits[0])) if hits else None

    def open_prs(self):  # every open pull request as [(n, info)] in number order: a rebuild finds the on-batches among them
        return [(n, self.pr_info(n)) for n in sorted(self.batch_pulls) if self.batch_pulls[n]["state"] == "OPEN"]

    def post_comment(self, n, body):  # the fake of Host.post_comment: a comment on pull request n, recorded for the case
        self.posted.append((n, body))

    def draft_run_state(self, sha):  # the draft's touched-tests run at `sha` -> (state, lines), as Host.draft_run_state judges it
        """A case that scripts no rows (draft_rows None) reads a pass, so every other case keeps its lane. With `draft_rows`, the real judge
        reads them through DraftRunReads, and each read lands in draft_reads."""
        if self.draft_rows is None:
            return "pass", []
        return DraftRunReads(self.draft_rows, self.draft_reads).draft_run_state(sha)

    queue_depth, queue_error, queue_reads = 0, None, 0  # queued_runs reports queue_depth, or raises queue_error; queue_reads counts each read

    def queued_runs(self):  # the fake of Host.queued_runs: one read of the repo's queued CI run count
        self.queue_reads += 1
        if self.queue_error is not None:
            raise self.queue_error
        return self.queue_depth

DRAFT_RUN = 4300  # the run id that a draft's lane-touched-tests rows link to

def draft_row(name, conclusion="success", status="completed", job=1):
    """One check run of a draft head, as `pages("commits/<sha>/check-runs")` lists it. Its links name run DRAFT_RUN and job `job`; html_url and
    details_url both carry the link, as GitHub gives them. An unfinished run has no conclusion."""
    link = job_link(DRAFT_RUN, job)
    done = status == "completed"
    return {"id": 4000 + job, "name": name, "status": status, "conclusion": conclusion if done else None, "html_url": link, "details_url": link}

class DraftRunReads(merge.Host):
    """The real Host with its one read scripted: `pages` answers `commits/<sha>/check-runs` from `rows` (a head with no entry has no runs) and
    records each read's path in `reads`. Any other read answers []. The judge is merge.Host.draft_run_state itself, never a copy of it."""

    def __init__(self, rows, reads):
        super().__init__(required=["checks"], base="main", minute=60, now=lambda: 0.0, pause=lambda s: None)
        self.rows, self.reads = rows, reads

    def pages(self, rel, key=None, fields=None):
        self.reads.append(rel)
        m = re.fullmatch(r"commits/([0-9a-f]+)/check-runs", rel)
        return list(self.rows.get(m.group(1), [])) if m else []

def check_run_reads(reads):
    """The shas whose check runs were read, in the order read. A read of any other path is not in it."""
    return [m.group(1) for r in reads if (m := re.fullmatch(r"commits/([0-9a-f]+)/check-runs", r))]

MAILAUDIT_CHECK = "mailaudit-check"  # the required check a second checkout's stamp config names: a read of that config shows which checkout it came from

class RepoHost(FakeHost):
    """A FakeHost that main builds itself, the way `Host(cwd=...)` would: it keeps the keyword arguments it was built with."""
    def __init__(self, root, other, **built_with):
        super().__init__(root, other)
        self.built_with = built_with

    def refuse_pinned_mismatch(self):  # the real Host reads the pinned checks from GitHub; a fake has none
        return None

class GitCommitsHost(FakeHost):
    """A FakeHost that answers a commit read and a main-holds read from the checkout's git, as GitHub answers them once the commits are pushed.
    clean_merges_after walks a merge's parents and asks whether main holds the second one, so the plain FakeHost (no parents, holds nothing)
    cannot carry a record over a merge of main. Its own `cwd` is the checkout, where merge_state runs git, as Host.cwd is."""
    def __init__(self, root, other):
        super().__init__(root, other)
        self.cwd = root
        self.unreadable = set()  # shas whose commit read fails, as the commits API fails when it cannot answer: that read raises Stop, as Host.commit_read does

    def commit_read(self, sha):  # -> (parents, tree), as Host.commit_read gives them
        if sha in self.unreadable:
            raise merge.Stop(f"cannot read the parents of {sha[:9]} {merge.READ_CITE}: the commits API did not answer")
        return sh(self.root, "git", "log", "-1", "--format=%P", sha).split(), sh(self.root, "git", "rev-parse", f"{sha}^{{tree}}")

    def holds_head_gh(self, head, other):  # True when origin's branch `other` contains `head`: GitHub's compare reads ahead or identical
        return subprocess.run(["git", "merge-base", "--is-ancestor", head, f"origin/{other}"], cwd=self.root, capture_output=True).returncode == 0

def second_checkout(t):
    """Make a second checkout in folder t, the way copy_repos builds one: its own origin, a main whose stamp config names MAILAUDIT_CHECK, and
    a feat that holds main's tip and has one commit of its own, so its head differs from the first checkout's. -> (co, other)."""
    os.makedirs(t, exist_ok=True)
    if not copy_repos(t):
        build_repos(t)
    co, other = os.path.join(t, "co"), os.path.join(t, "other")
    cfg = json.loads(json.dumps(CONFIG))
    cfg["merge"]["requiredChecks"] = [MAILAUDIT_CHECK]
    put(os.path.join(co, ".github/stamp.json"), json.dumps(cfg))
    sh(co, "git", "add", "-A"); sh(co, "git", "commit", "-q", "-m", "mailaudit: stamp config"); sh(co, "git", "push", "-q", "origin", "main")
    sh(co, "git", "checkout", "-q", "-B", "feat", "origin/feat"); sh(co, "git", "merge", "-q", "--no-edit", "main")
    put(os.path.join(co, "docs/decisions/mail.md"), record("pending", "mail"))
    sh(co, "git", "add", "-A"); sh(co, "git", "commit", "-q", "-m", "mailaudit: feat"); sh(co, "git", "push", "-q", "origin", "feat")
    return co, other

def checkout_key(p):
    """One key for comparing a checkout path: git prints C:/ paths on Windows and os.path prints C:\\ paths for the same folder.
    None stays None, so a missing value still fails the assert that names it."""
    return None if p is None else os.path.normcase(os.path.normpath(p))

class RepoDirRuns:
    """Mixin for a case that runs merge.main from one checkout and names another with -C or --repo-dir. Needs self.co, self.b_co, self.b_other, self.now."""

    def run_from(self, cwd, argv, host=None, lock=None, tree=None):
        """-> (rc, output, seen). merge.main runs with the process in `cwd`. With no host, main builds one: a RepoHost on the second
        checkout, kept in seen["hosts"] with the keyword arguments main gave it. default_lock(root) is recorded in seen["locks"] and gives a
        GitLock at that root. add_worktree is recorded in seen["trees"]: the one place a run makes its worktree, as open_worktree and
        lane_lint both call it. With `tree` set, the run stops there (no lint runs)."""
        seen = {"hosts": [], "locks": [], "trees": []}
        real_tree = merge.add_worktree

        def make_host(**kw):
            seen["hosts"].append(RepoHost(self.b_co, self.b_other, **kw))
            return seen["hosts"][-1]

        def make_lock(root):
            seen["locks"].append(root)
            return merge.GitLock(root, now=lambda: self.now, pause=lambda s: None)

        def open_tree(root, head):
            seen["trees"].append(root)
            if tree:
                raise merge.Stop("stopped after the worktree was named")
            return real_tree(root, head)

        out, err = io.StringIO(), io.StringIO()
        here = os.getcwd()
        os.chdir(cwd)
        try:
            with contextlib.ExitStack() as stack:
                stack.enter_context(contextlib.redirect_stdout(out))
                stack.enter_context(contextlib.redirect_stderr(err))
                stack.enter_context(unittest.mock.patch.object(merge, "Host", make_host))
                stack.enter_context(unittest.mock.patch.object(merge, "default_lock", make_lock))
                stack.enter_context(unittest.mock.patch.object(merge, "add_worktree", open_tree))
                try:
                    rc = merge.main(list(argv), host=host, lock=lock)
                except SystemExit as e:  # argparse's usage error: its code is the rc
                    rc = e.code
        finally:
            os.chdir(here)
        return rc, out.getvalue() + err.getvalue(), seen

    def confirm_from(self, cwd, argv):
        """A --confirm through the two-step confirm: the first run pushes the claim and stops, the second run merges it. -> (rc, output, seen)
        of the last run, with the output of both."""
        rc, out, seen = self.run_from(cwd, argv)
        if rc == 0 and claim_pushed_line(out):
            rc, second, seen = self.run_from(cwd, argv)
            out += second
        return rc, out, seen

    def spellings(self, *tail):
        """The named checkout in each spelling argparse takes, each followed by `tail`."""
        b = self.b_co
        return [["--repo-dir", b, *tail], ["--repo-dir=" + b, *tail], ["-C", b, *tail], ["-C" + b, *tail]]

    def main_subjects(self, checkout):
        """The subjects on origin/main of `checkout`, after a fetch."""
        sh(checkout, "git", "fetch", "-q", "origin")
        return sh(checkout, "git", "log", "origin/main", "--format=%s")

class PipeOut(io.TextIOWrapper):
    """A Windows stdout piped to a reader (no PYTHONUTF8): cp1252, errors strict. getvalue() reads back what the pipe got."""
    def __init__(self):
        super().__init__(io.BytesIO(), encoding="cp1252", errors="strict")

    def getvalue(self):
        self.flush()
        return self.buffer.getvalue().decode("cp1252", errors="replace")

def build_repos(t):
    """In folder t: origin.git (main with the seed commit, feat one commit ahead of it), and two clones of it, co and other."""
    bare = os.path.join(t, "origin.git")
    sh(t, "git", "init", "-q", "--bare", "-b", "main", bare)
    seed = os.path.join(t, "seed")
    sh(t, "git", "clone", "-q", bare, seed)
    sh(seed, "git", "checkout", "-q", "-b", "main")
    put(os.path.join(seed, ".github/stamp.json"), json.dumps(CONFIG))
    put(os.path.join(seed, "docs/decisions/first.md"), record("D-001", "first"))
    sh(seed, "git", "add", "-A"); sh(seed, "git", "commit", "-q", "-m", "seed"); sh(seed, "git", "push", "-q", "origin", "main")
    sh(seed, "git", "checkout", "-q", "-b", "feat")
    put(os.path.join(seed, "docs/decisions/second.md"), record("pending", "second"))
    sh(seed, "git", "add", "-A"); sh(seed, "git", "commit", "-q", "-m", "feat: second"); sh(seed, "git", "push", "-q", "origin", "feat")
    for name in ("co", "other"):
        sh(t, "git", "clone", "-q", bare, os.path.join(t, name))

_TEMPLATE = []

def copy_repos(t):
    """Put build_repos(t)'s result in t without running git: copy a template built once per process, then point the two clones at the copy of origin.
    Setup was 14 git starts per test (a clone is the slow one on Windows); a copy is files only. False when the copy cannot be made or checked: the caller builds with git."""
    try:
        if not _TEMPLATE:
            root = os.path.realpath(tempfile.mkdtemp(prefix="test-merge-template-", dir=run_folder()))
            atexit.register(shutil.rmtree, root, True)
            build_repos(root)
            _TEMPLATE.append(root)
        tpl = _TEMPLATE[0]
        for name in ("origin.git", "co", "other"):
            shutil.copytree(os.path.join(tpl, name), os.path.join(t, name), symlinks=True)
        for name in ("co", "other"):
            cfg = os.path.join(t, name, ".git", "config")
            with open(cfg, encoding="utf-8", newline="") as f:
                text = f.read()
            # the clone's url as git wrote it: the path as given, with a backslash doubled (config escaping), or with forward slashes
            for form in (lambda p: p.replace("\\", "\\\\"), lambda p: p.replace("\\", "/"), lambda p: p):
                was, now = (form(os.path.join(base, "origin.git")) for base in (tpl, t))
                if text.count(was) == 1:
                    break
            else:
                raise OSError(f"the config of the clone {name} does not name the template origin once: {text!r}")
            with open(cfg, "w", encoding="utf-8", newline="") as f:
                f.write(text.replace(was, now))
        return True
    except (OSError, subprocess.SubprocessError) as e:
        print(f"test_merge: the repo template could not be copied ({e}); building this test's repos with git", file=sys.stderr)
        for name in os.listdir(t):
            shutil.rmtree(os.path.join(t, name), True)
        return False

class RepoTemplate(unittest.TestCase):
    """copy_repos gives each test a copy of the template build_repos makes once per process. A copy must hold what a fresh build holds: the
    same refs and trees in origin and in each clone, and each clone's url at its own origin. A copy is private to its test, its origin included."""

    def copies(self):
        """-> (fresh, copied): one folder of this run built by build_repos, one filled by copy_repos."""
        root = os.path.realpath(tempfile.mkdtemp(prefix="repo-template-", dir=run_folder()))
        fresh, copied = os.path.join(root, "fresh"), os.path.join(root, "copied")
        os.makedirs(fresh)
        os.makedirs(copied)
        build_repos(fresh)
        self.assertTrue(copy_repos(copied), "copy_repos could not copy the template")
        return fresh, copied

    def new_copy(self, root, name):
        """-> root/name, filled by copy_repos: one more copy of the template, made the way copies() makes its copy."""
        folder = os.path.join(root, name)
        os.makedirs(folder)
        self.assertTrue(copy_repos(folder), f"copy_repos could not copy the template for the copy {name}")
        return folder

    def refs_and_trees(self, folder):
        """-> each repo's refs, one line per ref with the tree that ref names: origin.git, co and other. Commit ids differ between builds, trees do not."""
        return {name: sh(os.path.join(folder, name), "git", "for-each-ref", "--format=%(refname) %(tree)") for name in ("origin.git", "co", "other")}

    def test_a_copy_matches_a_fresh_build_and_is_private_to_its_test(self):
        fresh, copied = self.copies()
        self.assertEqual(self.refs_and_trees(copied), self.refs_and_trees(fresh),
                         "a copy's refs or trees differ from a fresh build's")
        norm = lambda p: os.path.normcase(os.path.realpath(p))
        for name in ("co", "other"):
            url = sh(os.path.join(copied, name), "git", "config", "--get", "remote.origin.url")
            self.assertEqual(norm(url), norm(os.path.join(copied, "origin.git")), f"the copied clone {name} does not point at its own origin: {url}")
        second = self.new_copy(os.path.dirname(copied), "second")
        put(os.path.join(copied, "co", "only-here.txt"), "one test's edit\n")
        self.assertFalse(os.path.exists(os.path.join(second, "co", "only-here.txt")), "an edit in one copy reached another copy")

    def test_a_push_into_one_copys_origin_is_absent_from_the_origin_of_every_other_copy(self):
        fresh, copied = self.copies()
        root, ref = os.path.dirname(copied), "refs/heads/only-in-copied"
        before = self.new_copy(root, "before")  # made before the write
        sh(os.path.join(copied, "co"), "git", "push", "-q", "origin", "HEAD:" + ref)  # the write: a push from a clone to its own origin
        after = self.new_copy(root, "after")  # made after the write: a write that reached the template shows here
        def refs_of(folder):
            return sh(os.path.join(folder, "origin.git"), "git", "for-each-ref", "--format=%(refname)", ref)
        self.assertEqual(refs_of(copied), ref, "the push did not land in the origin of the copy it was pushed from")  # the scope first
        for when, folder in (("before the write", before), ("after the write", after)):
            self.assertEqual(refs_of(folder), "", f"a push into one copy's origin reached the origin of the copy made {when}")

LOCK_LOSS = (1, "error: cannot lock ref 'refs/remotes/origin/main': is at %s but expected %s" % ("a" * 40, "b" * 40))  # git's text when another fetch moved the ref
BASE_REFSPEC = "+refs/heads/main:refs/remotes/origin/main"


class Env(unittest.TestCase):
    def script_git(self, wanted, replies):
        """Each git child whose words after `git -C <root>` satisfy `wanted` takes the next of `replies`: a (rc, text) pair is that child's
        answer, and a start past the list, or a reply of None, runs for real. Every other child runs for real, and a retry pause is not
        waited for. The stand-in sits under merge.sh, so a retry inside any git helper is still seen. -> the words of each such start, in order."""
        real_run = merge._nowindow.run
        starts = []

        def scripted(args, *rest, **kwargs):
            words = list(args[3:]) if len(args) > 3 and args[1] == "-C" else []
            if words and wanted(words):
                starts.append(words)
                reply = replies[len(starts) - 1] if len(starts) <= len(replies) else None
                if reply is not None:
                    return subprocess.CompletedProcess(args, reply[0], "", reply[1])
            return real_run(args, *rest, **kwargs)

        for patch in (unittest.mock.patch.object(merge._nowindow, "run", scripted), unittest.mock.patch.object(time, "sleep", lambda seconds: None)):
            patch.start()
            self.addCleanup(patch.stop)
        return starts

    def setUp(self):
        self.new_repos()
        self.addCleanup(lambda: os.environ.pop("MERGE_TEST_HOOK", None))
        self.sweep_runs = []  # each sweep_repo call a merge makes; the stand-in reaps nothing, so no case sweeps a fixture repo
        self.sweep_look = None  # a case's read, run inside each sweep call: its value, or the error it raised, lands on that call's record
        sweep_patch = unittest.mock.patch.object(sweep, "sweep_repo", side_effect=self.record_sweep)
        self.sweep_mock = sweep_patch.start()
        self.addCleanup(sweep_patch.stop)
        self.claim_fired = [False]  # one claim per run: reset by run_merge
        self.claim_push_fires_on_claim()
        app_flag = unittest.mock.patch.object(merge, "APP_READS", False, create=True)  # main turns App reads on for its run; a case starts with them off, and the flag goes back at cleanup
        app_flag.start()
        self.addCleanup(app_flag.stop)

    def new_repos(self):
        """A new origin and two clones in a new folder of this run, with the host and the lock on them. setUp makes the first; a case
        that merges again makes another, because a merge deletes its feat from origin."""
        self.t = os.path.realpath(tempfile.mkdtemp(prefix="test-merge-", dir=run_folder()))
        self.addCleanup(shutil.rmtree, self.t, True)
        self.bare = os.path.join(self.t, "origin.git")
        self.co, self.other = (os.path.join(self.t, n) for n in ("co", "other"))
        if not copy_repos(self.t):
            build_repos(self.t)
        self.now = time.time()
        self.host = FakeHost(self.co, self.other)
        self.host.lock_probe = self.lock_ref  # the merge lock's state on origin, read at each queue read (FakeHost.queue_entries)
        self.lock = merge.GitLock(self.co, now=lambda: self.now, pause=lambda s: None)  # a retry pause is a no-op: a test never sleeps

    def claim_push_fires_on_claim(self):
        """Patch merge.git so that the claim push of a run marks the claim fired, once per run, right after the push succeeds. The flag is
        set on every claim push, so run_merge takes the second step of a two-step confirm for every case. The host's on_claim hook runs
        there only when a case sets it: a hook that moves the rival, the base, or a tree runs after the claim and before the merge's own
        reads, whether or not the merge waits on a check. Each push is the real git call; a case that patches merge.git captures this
        wrapper as its real call."""
        real = merge.git
        def git(cwd, *a, **k):
            c, out = real(cwd, *a, **k)
            host = getattr(self, "host", None)
            if (not c and a[:2] == ("push", "-q") and not self.claim_fired[0]
                    and f"HEAD:refs/heads/{getattr(host, 'branch', None)}" in a):
                self.claim_fired[0] = True
                if getattr(host, "on_claim", None):
                    host.on_claim()
            return c, out
        patch = unittest.mock.patch.object(merge, "git", git)
        patch.start()
        self.addCleanup(patch.stop)

    def in_wait(self, action):
        """Run action once, right after the run's first head read (merge.holds_base, before the claim): main moves after the head was read
        current, and before the run's own reads of the base. The per-lane run waits on no check, so the window is the head read, not a wait.
        A move before the run is refused at the start (merge-needs-current-base), so a case that needs main ahead of the head moves it here.
        One home for every class: RecordsEnv and UndoMemo both use it."""
        real = merge.holds_base
        moved = []
        def read_then_move(*a, **k):
            out = real(*a, **k)
            if not moved:
                moved.append(True)
                action()
            return out
        patch = unittest.mock.patch.object(merge, "holds_base", read_then_move)
        patch.start()
        self.addCleanup(patch.stop)

    def merge_tree_faults(self, fault, after_claim=False, only=None):
        """Every merge-tree call of the run returns `fault` instead: a (rc, out) pair, or an exception to raise. Both seams a merge-tree
        can take are patched once per test, merge.git and merge.sh (the sh that merge_tree calls); a second call changes the fault only.
        after_claim: only the calls made once this run's claim push has fired, the read the merge makes after its claim.
        only: a predicate on a call's argv; a merge-tree call it refuses runs as git gives it."""
        self.tree_fault = (fault, after_claim, only)
        if getattr(self, "tree_hooked", False):
            return
        self.tree_hooked = True
        def faulted(argv):
            fault, after, only = self.tree_fault
            if fault is None or "merge-tree" not in argv or (after and not self.claim_fired[0]) or (only is not None and not only(argv)):
                return False
            if isinstance(fault, BaseException):
                raise fault
            return True
        real_git, real_sh = merge.git, merge.sh
        def git(cwd, *a, **k):
            return self.tree_fault[0] if faulted(a) else real_git(cwd, *a, **k)
        def sh(args, *a, **k):
            return self.tree_fault[0] if faulted(args) else real_sh(args, *a, **k)
        for name, fn in (("git", git), ("sh", sh)):
            patch = unittest.mock.patch.object(merge, name, fn)
            patch.start()
            self.addCleanup(patch.stop)

    def run_once(self, args, out, err, host, lock, hosts, cwd, keep_claim):
        """One merge.main run, its output written to out and err. keep_claim: the run is the second step of a two-step confirm, so the
        claim this confirm pushed still counts as fired: a fault set after the claim fires in the run that makes those reads."""
        if not keep_claim:
            self.claim_fired[0] = False  # this run's claim push may fire the hook once
        prior = os.getcwd()
        os.chdir(cwd or self.co)
        seam = {"hosts": hosts} if hosts is not None and "hosts" in inspect.signature(merge.main).parameters else {}
        target = host or self.host
        o0, e0, r0 = len(out.getvalue()), len(err.getvalue()), len(getattr(target, "reads", []))
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                return merge.main(list(args), host=target, lock=lock or self.lock, **seam)
        finally:
            os.chdir(prior)
            self.run_texts.append(out.getvalue()[o0:] + err.getvalue()[e0:])  # this run's own output, one entry per run
            self.run_reads.append(list(getattr(target, "reads", []))[r0:])  # this run's own host reads, when the host keeps them

    def per_run_count(self, needle):
        """How many times `needle` appears in each run's output, in run order: the claim run, then the merge run."""
        return [t.count(needle) for t in self.run_texts]

    def record_sweep(self, root, confirm, restore_log_path, mode="full", attended=False, own_lock_rule=True):
        """The stand-in for janitor/sweep.py's sweep_repo: it records the call with where stdout stands, and reaps nothing. -> sweep_repo's result shape.
        `own_lock_rule` is sweep_repo's keyword, which run_safe_sweep passes; the stand-in takes it and reads no lock."""
        out = sys.stdout
        run = {"root": root, "confirm": confirm, "mode": mode, "attended": attended,
               "stdout_at": len(out.getvalue()) if hasattr(out, "getvalue") else None}
        if self.sweep_look is not None:
            try:
                run["look"] = self.sweep_look()
            except Exception as e:  # run_safe_sweep swallows an error, so a case asserts on this value, never on a raise here
                run["look"] = e
        self.sweep_runs.append(run)
        return {"root": root, "refused": None, "branches": [], "worktrees": [], "listeners": [], "pruned": None,
                "husks": [], "strays": [], "trash": []}

    def run_merge(self, *args, host=None, lock=None, stdout=None, stderr=None, hosts=None, cwd=None):
        """-> (rc, stdout + stderr). Pass a StringIO as stderr to read the error stream on its own afterwards. `hosts` is the --root seam, one
        Host per --root string. It is passed only when merge.main takes it: on a main without it, argparse refuses --root first.
        `cwd` is the clone merge runs in; self.co when not given.
        A `--confirm` runs the two-step protocol (decision: the claim stays a commit): a run that pushes its claim commit and stops is
        followed by the same confirm on the new head, which merges it. A draft's confirm and a run that merges in one step stay one run.
        run_merge_once is the single run, for the cases that pin the first step."""
        out, err = stdout or io.StringIO(), stderr or io.StringIO()
        two_step = "--confirm" in args and not getattr(host or self.host, "draft", False)  # read before the run: a ready step clears the draft flag
        self.run_texts, self.run_reads = [], []
        rc = self.run_once(args, out, err, host, lock, hosts, cwd, keep_claim=False)
        if two_step and rc == 0 and self.claim_fired[0] and not getattr(host or self.host, "merged", False):
            rc = self.run_once(args, out, err, host, lock, hosts, cwd, keep_claim=True)
        return rc, out.getvalue() + err.getvalue()

    def run_merge_once(self, *args, host=None, lock=None, stdout=None, stderr=None, hosts=None, cwd=None):
        """-> (rc, stdout + stderr) of one run of merge: no second step. A confirm that pushes a claim stops here."""
        out, err = stdout or io.StringIO(), stderr or io.StringIO()
        self.run_texts, self.run_reads = [], []
        rc = self.run_once(args, out, err, host, lock, hosts, cwd, keep_claim=False)
        return rc, out.getvalue() + err.getvalue()

    def refs(self):
        return sh(self.co, "git", "ls-remote", "origin")

    def head(self, ref="feat"):
        return sh(self.co, "git", "ls-remote", "origin", f"refs/heads/{ref}").split("\t")[0]

    def push_branch(self, name):
        """origin gets `name` at the feat head, so a head ref of that name exists there (an integration PR's batch branch)."""
        sh(self.other, "git", "fetch", "-q", "origin")
        sh(self.other, "git", "push", "-q", "origin", f"{self.head('feat')}:refs/heads/{name}")

    def show(self, ref, path):
        sh(self.co, "git", "fetch", "-q", "origin")
        return sh(self.co, "git", "show", f"origin/{ref}:{path}")

    def rev(self, expr):
        sh(self.co, "git", "fetch", "-q", "origin")
        return sh(self.co, "git", "rev-parse", expr)

    def log1(self, fmt, ref):
        sh(self.co, "git", "fetch", "-q", "origin")
        return sh(self.co, "git", "log", "-1", f"--format={fmt}", ref)

    def tree_names(self, ref):
        sh(self.co, "git", "fetch", "-q", "origin")
        return sh(self.co, "git", "ls-tree", "-r", "--name-only", ref).splitlines()

    def claims(self, ref="main"):
        sh(self.co, "git", "fetch", "-q", "origin")
        return sh(self.co, "git", "log", f"origin/{ref}", "--format=%s").splitlines().count("Claim record numbers")

    def lock_ref(self):
        return "refs/heads/merge-lock/main" in self.refs()

    def turn_draft_once_locked(self, lock):
        """main's read sees a ready PR; the read under the lock of the claim run sees a draft. The first take of `lock` turns the host's PR draft.
        The one home for a PR that turns draft under the lock: the records cases and the cloud cases both call it."""
        real_acquire, drafted = lock.acquire, []
        def acquire(*a, **k):
            token = real_acquire(*a, **k)
            if not drafted:
                drafted.append(True)
                self.host.draft = True
            return token
        lock.acquire = acquire

    def proof_lock_holders(self):
        """Record the merge lock's holder on origin (its sha, or None) at each read of a head's proof. Wraps the host's head_state as it stands
        now, so call it after a case sets the head's state reads. -> the list, filled as the run reads proofs."""
        holders, read = [], self.host.head_state
        def probe(n, sha=None, **proof):
            holders.append(self.head("merge-lock/main") or None)
            return read(n, sha, **proof)
        self.host.head_state = probe
        return holders

    def lock_text(self):
        sh(self.co, "git", "fetch", "-q", "origin", "refs/heads/merge-lock/main")
        return sh(self.co, "git", "log", "-1", "--format=%B", "FETCH_HEAD")

    def worktrees(self):
        return sh(self.co, "git", "worktree", "list").count("\n") + 1

    def competitor_push(self):
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", "feat", "origin/feat")
        put(os.path.join(o, "rival.txt"), "someone else pushed\n")
        sh(o, "git", "add", "-A"); sh(o, "git", "commit", "-q", "-m", "rival"); sh(o, "git", "push", "-q", "origin", "feat")
        return sh(o, "git", "rev-parse", "HEAD")

    def main_moves(self, files=None, start="origin/main"):
        """A person pushes a commit to main from the second clone. Default: a path no batch touches (elsewhere.txt); `files` ({path: text}) names others.
        `start` is the commit the new one sits on: a lane's head makes main's tip a descendant of that head."""
        o = self.other
        sh(o, "git", "fetch", "-q", "origin"); sh(o, "git", "checkout", "-q", "-B", "main", start)
        for path, text in (files or {"elsewhere.txt": "main moved\n"}).items():
            put(os.path.join(o, path), text)
        sh(o, "git", "add", "-A"); sh(o, "git", "commit", "-q", "-m", "main moves"); sh(o, "git", "push", "-q", "origin", "main")

    def leave_no_pending_record(self):
        """feat's one pending record is removed and pushed, so a run on feat claims nothing."""
        sh(self.other, "git", "checkout", "-q", "-B", "feat", "origin/feat")
        sh(self.other, "git", "rm", "-q", "docs/decisions/second.md")
        sh(self.other, "git", "commit", "-qm", "no pending record left"); sh(self.other, "git", "push", "-q", "origin", "feat")

    def land_queue_merge(self, after="echo ran >> after.txt"):
        """Under a merge_queue rule the queue merges pull request 7: its head lands on origin/main as a merge commit, and the local main
        stays behind it. The base's afterMerge is `after`. -> the merge commit's sha."""
        self.host.queue = QUEUE_RULE
        put_base_config(self, complete_config(afterMerge=[after]))
        self.leave_no_pending_record()
        sh(self.other, "git", "fetch", "-q", "origin")
        sh(self.other, "git", "checkout", "-q", "-B", "main", "origin/main")
        sh(self.other, "git", "merge", "-q", "--no-ff", "-m", "merge #7", "origin/feat")  # the queue's merge: GitHub's group lands the head on main
        sh(self.other, "git", "push", "-q", "origin", "main")
        merged_as = sh(self.other, "git", "rev-parse", "HEAD")
        self.host.pr_state, self.host.merge_commit = "MERGED", merged_as
        self.host.landed_at = LANDED_AT
        return merged_as

    def run_args(self, *argv, host=None, hosts=None):
        """-> (rc, stdout, stderr) of merge with argv. A usage error's SystemExit is read as its code."""
        out, err = io.StringIO(), io.StringIO()
        try:
            rc = self.run_merge(*argv, host=host, hosts=hosts, stdout=out, stderr=err)[0]
        except SystemExit as e:
            rc = e.code
        return rc, out.getvalue(), err.getvalue()

    def assert_usage_error(self, *argv):
        """A usage error: rc 2, from a parser that knows every flag in argv. stderr holds no OLD_PARSER_ERRORS text and no traceback."""
        rc, out, err = self.run_args(*argv)
        self.assertEqual(rc, 2, out + err)
        for old in OLD_PARSER_ERRORS:  # a parser that has never heard of the flag says one of these
            self.assertNotIn(old, err)
        self.assertNotIn("Traceback", err)
        return out, err

    def hook(self, fn_script):
        p = os.path.join(self.t, "hook.sh")
        put(p, fn_script)
        os.environ["MERGE_TEST_HOOK"] = p

    PUSH_REFUSAL = "refused by the test"  # the text the refusing pre-receive hook prints on stderr

    def refuse_pushes(self, text=PUSH_REFUSAL):
        """Every ref update to the origin is refused from here on: a pre-receive hook that prints `text` and exits 1."""
        hook = os.path.join(self.bare, "hooks", "pre-receive")
        put(hook, f"#!/bin/sh\necho '{text}' >&2\nexit 1\n")
        os.chmod(hook, 0o755)

    def refuse_merge_commits(self):
        """git's pre-merge-commit hook in the clone the run merges in, which every worktree of it shares: it refuses after git has made a merge
        commit, so the merge fails on a read that was clean. -> the log path the hook writes to: one line per file it finds with conflict markers
        in the tree it merged. The shell creates the log on its redirect, so the file exists once a merge reached its commit."""
        log = os.path.join(self.t, "merge-markers.log").replace("\\", "/")  # a forward-slash path reads the same in the hook's shell
        put_lf(os.path.join(self.co, ".git", "hooks", "pre-merge-commit"),
               f"#!/bin/sh\ngrep -rl '^<<<<<<< ' . >> \"{log}\" 2>/dev/null\necho 'refused by the test' >&2\nexit 1\n")
        os.chmod(os.path.join(self.co, ".git", "hooks", "pre-merge-commit"), 0o755)
        return log

class Flow(Env):
    def test_preview_presses_nothing(self):
        before = self.refs()
        rc, out = self.run_merge("7")
        self.assertEqual(rc, 0, out)
        self.assertIn("PREVIEW", out)
        self.assertIn("Record-claim: D-002", out)
        self.assertEqual(self.refs(), before)
        self.assertEqual(self.worktrees(), 1)

    def test_preview_says_the_state_of_the_head_checks(self):
        self.host.state = "red: checks: fail"
        rc, out = self.run_merge("7")
        self.assertIn("head checks: red: checks: fail", out)

    def test_head_red_claims_nothing_pushes_nothing_and_frees_the_lock(self):
        before = self.refs()
        self.host.state = "red: checks: fail"  # the head reads red before any wait
        self.host.seq = [(False, "a check is red: checks: fail")]
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 1)
        self.assertIn("a check is red: checks: fail", out)
        self.assertEqual(self.refs(), before)  # no claim push, and the lock ref is gone
        self.assertEqual(self.host.waits, [], "a red head was waited on under the lock: %s" % (self.host.waits,))

    def test_head_green_claims_and_merges_with_no_wait(self):
        rc, out = self.run_merge("7", "--confirm")  # the head is green: its claim and its merge follow with no wait under the lock
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.host.waits, [], "a green head or its claim was waited on under the lock: %s" % (self.host.waits,))
        self.assertEqual(self.claims(), 1)

    def test_head_pending_then_red_claims_nothing(self):
        before = self.refs()
        self.host.state = "red: checks: fail"  # the head reads red: refused before any claim
        self.host.seq = [(False, "a check is red: checks: fail https://x")]  # the wait saw pending, then red
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 1)
        self.assertEqual(self.refs(), before)
        self.assertEqual(self.claims(), 0)

    def test_nothing_to_claim_takes_no_wait(self):
        self.leave_no_pending_record()
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)
        self.assertIn("nothing to claim", out)
        self.assertEqual(self.host.waits, [], "a green head with nothing to claim was waited on under the lock: %s" % (self.host.waits,))

    @windows_slice
    def test_full_merge_claims_pushes_merges_syncs_cleans(self):
        # A name relative to afterMerge's own cwd (root, i.e. self.co): the command only needs to
        # prove afterMerge ran, not survive bash's own quoting of a native Windows path. An
        # absolute `self.t`-joined path here was this test's own route, not the subject: unquoted,
        # it is bash itself reading "\U" etc. as an escape and mangling the path (confirmed by
        # direct repro, independent of merge.py). See test_afterMerge_runs_in_git_bash_not_the_wsl_stub
        # for the real afterMerge defect this same line also hits.
        mark = os.path.join(self.co, "after.txt")
        cfg = dict(CONFIG, merge=dict(CONFIG["merge"], afterMerge=["echo ran > after.txt"]))
        sh(self.other, "git", "checkout", "-q", "main"); put(os.path.join(self.other, ".github/stamp.json"), json.dumps(cfg))
        sh(self.other, "git", "commit", "-qam", "cfg"); sh(self.other, "git", "push", "-q", "origin", "main")
        sh(self.co, "git", "pull", "-q", "--ff-only")
        head_takes_base(self)
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)
        self.assertIn("id: D-002", self.show("main", "docs/decisions/second.md"))
        self.assertEqual(self.claims(), 1)
        trailer = sh(self.co, "git", "log", "-1", "--format=%(trailers:key=Record-claim,valueonly)", "origin/main^2")
        self.assertEqual(trailer.strip(), "D-002")
        self.assertEqual(sh(self.co, "git", "rev-parse", "main"), sh(self.co, "git", "rev-parse", "origin/main"))
        self.assertTrue(os.path.exists(os.path.join(self.co, "docs/decisions/second.md")))
        self.assertTrue(os.path.exists(mark))
        self.assertNotIn("refs/heads/feat", self.refs())
        self.assertFalse(self.lock_ref())
        self.assertEqual(self.worktrees(), 1)

    @windows_slice
    def test_afterMerge_runs_in_git_bash_not_the_wsl_stub(self):
        """after_merge() runs its commands in resolve_program("bash"). On Windows, CreateProcess
        searches C:\\Windows\\System32 before PATH, and that folder holds the WSL launcher stub,
        not Git Bash (decision bare-bash-on-windows-can-resolve-to-the-wsl-stub; the lookup's one
        home is hooks/git_bash.py). A command that
        prints $OSTYPE tells the two apart: Git Bash (MSYS/MINGW) says "msys" or "msys-...", the
        WSL stub says "linux-gnu". The redirect target is a bare relative name so this case does
        not also depend on the separate native-path-quoting defect above."""
        cfg = dict(CONFIG, merge=dict(CONFIG["merge"], afterMerge=["echo $OSTYPE > ostype.txt"]))
        sh(self.other, "git", "checkout", "-q", "main"); put(os.path.join(self.other, ".github/stamp.json"), json.dumps(cfg))
        sh(self.other, "git", "commit", "-qam", "cfg"); sh(self.other, "git", "push", "-q", "origin", "main")
        sh(self.co, "git", "pull", "-q", "--ff-only")
        head_takes_base(self)
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)
        p = os.path.join(self.co, "ostype.txt")
        self.assertTrue(os.path.exists(p), "afterMerge did not run at all")
        with open(p) as f:
            ostype = f.read().strip()
        if os.name == "nt":
            self.assertRegex(ostype, r"msys|cygwin|mingw",
                              f"afterMerge ran under $OSTYPE={ostype!r}: that is the WSL stub, not Git Bash")
        else:
            self.assertTrue(ostype, "afterMerge ran but $OSTYPE was empty")

    def test_local_main_moves_by_fetch_when_no_worktree_holds_it(self):
        sh(self.co, "git", "checkout", "-q", "-b", "side")
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)
        self.assertEqual(sh(self.co, "git", "rev-parse", "main"), sh(self.co, "git", "rev-parse", "origin/main"))
        self.assertEqual(sh(self.co, "git", "rev-parse", "--abbrev-ref", "HEAD"), "side")

    def test_an_unrelated_dirty_file_does_not_block_the_fast_forward(self):
        put(os.path.join(self.co, "scratch.txt"), "x")
        sh(self.co, "git", "add", "scratch.txt")
        put(os.path.join(self.co, "docs/decisions/first.md"), "my edit\n")  # tracked, modified, not in the merge
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)
        self.assertEqual(sh(self.co, "git", "rev-parse", "main"), sh(self.co, "git", "rev-parse", "origin/main"))
        self.assertEqual(open(os.path.join(self.co, "scratch.txt")).read(), "x")
        self.assertEqual(open(os.path.join(self.co, "docs/decisions/first.md")).read(), "my edit\n")

    def assert_git_refuses_the_overwrite(self, rc, out, old, path, content):
        self.assertEqual(rc, 1, out)  # a failed local fast-forward exits non-zero
        self.assertIn("the merge landed. The local main did not move", out)
        self.assertIn(path, out)  # git named the blocking path
        self.assertIn(os.path.realpath(self.co), out)  # the checkout that was checked, by path (ff_main names it on both cases)
        self.assertIn("overwritten", out)  # and it was git's refusal
        self.assertNotIn("stash", out)  # never git's raw advice
        self.assertIn("Fast-forward main there by hand.", out)
        self.assertEqual(sh(self.co, "git", "rev-parse", "main"), old)
        self.assertEqual(open(os.path.join(self.co, path)).read(), content)
        self.assertIn("id: D-002", self.show("main", "docs/decisions/second.md"))

    def test_a_dirty_tracked_file_the_merge_changes_keeps_its_content_and_main_stays(self):
        o = self.other  # the PR also edits first.md, so the merge changes a file that is dirty here
        sh(o, "git", "fetch", "-q", "origin"); sh(o, "git", "checkout", "-q", "-B", "feat", "origin/feat")
        put(os.path.join(o, "docs/decisions/first.md"), record("D-001", "first") + "pr edit\n")
        sh(o, "git", "commit", "-qam", "pr edits first"); sh(o, "git", "push", "-q", "origin", "feat")
        put(os.path.join(self.co, "docs/decisions/first.md"), "my edit\n")
        old = sh(self.co, "git", "rev-parse", "main")
        rc, out = self.run_merge("7", "--confirm")
        self.assert_git_refuses_the_overwrite(rc, out, old, "docs/decisions/first.md", "my edit\n")

    def test_an_untracked_file_at_a_path_the_merge_adds_keeps_its_content_and_main_stays(self):
        put(os.path.join(self.co, "docs/decisions/second.md"), "mine\n")  # the merge adds this path
        old = sh(self.co, "git", "rev-parse", "main")
        rc, out = self.run_merge("7", "--confirm")
        self.assert_git_refuses_the_overwrite(rc, out, old, "docs/decisions/second.md", "mine\n")

    def test_after_merge_failure_is_reported_and_the_merge_stays(self):
        sh(self.other, "git", "checkout", "-q", "main")
        cfg = dict(CONFIG, merge=dict(CONFIG["merge"], afterMerge=["exit 3"]))
        put(os.path.join(self.other, ".github/stamp.json"), json.dumps(cfg))
        sh(self.other, "git", "commit", "-qam", "cfg"); sh(self.other, "git", "push", "-q", "origin", "main")
        sh(self.co, "git", "pull", "-q", "--ff-only")
        head_takes_base(self)
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 1, out)  # a failed afterMerge exits non-zero
        self.assertIn("FAILED (exit 3). The merge landed and stays.", out)
        self.assertNotIn("refs/heads/feat", self.refs())  # the rest of the cleanup still ran
        self.assertIn("id: D-002", self.show("main", "docs/decisions/second.md"))

    def test_after_merge_with_no_git_bash_reads_as_a_failed_command(self):
        """resolve_program names a path that holds no file when no Git Bash is found. The merge has landed, so a bash that cannot
        start is a failed command: after_merge returns False and prints the line, and never raises (decision
        bare-bash-on-windows-can-resolve-to-the-wsl-stub)."""
        missing = os.path.join(self.t, "no-git-bash", "bash.exe")
        buf = io.StringIO()
        with unittest.mock.patch.object(merge, "resolve_program", lambda name, env=None: missing), contextlib.redirect_stdout(buf):
            try:
                ok = merge.after_merge(self.co, ["echo ran"])
            except OSError as e:
                self.fail("after_merge raised %r: a bash that cannot start must read as a failed command, not a traceback" % (e,))
        out = buf.getvalue()
        self.assertFalse(ok, out)
        self.assertIn("could not start bash", out)
        self.assertIn("FAILED (exit 127). The merge landed and stays.", out)

    def test_conflicting_pr_is_refused_before_any_claim(self):
        self.host.mergeable = "CONFLICTING"
        before = self.head()
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 1)
        self.assertIn("CONFLICTING", out)
        self.assertEqual(self.head(), before)
        self.assertFalse(self.lock_ref())

    def test_a_refusal_says_that_no_override_lifts_it(self):
        # merge.py runs as a command, after the guard, so an owner override cannot reach a Stop
        # (decision owner-override). The printed refusal says so.
        self.host.mergeable = "CONFLICTING"
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 1, out)
        self.assertIn("CONFLICTING", out)
        self.assertIn("no override", out.lower())

    def test_a_closed_or_merged_pr_is_refused_before_any_claim(self):
        before = self.head()
        for state in ("CLOSED", "MERGED"):
            self.host.pr_state = state
            rc, out = self.run_merge("7", "--confirm")
            self.assertEqual(rc, 1, out)
            self.assertIn("the pull request is " + state, out)
            self.assertEqual(self.head(), before)
            self.assertFalse(self.lock_ref())

    def test_a_pr_the_queue_merged_runs_the_after_merge_tail_once(self):
        # build C item 6: under a merge_queue rule the queue merges the pull request. A confirm on that merged pull request runs only the
        # after-merge tail, once: the local base moves to the merge commit, the branch is cut, afterMerge runs once, and nothing is enqueued.
        # Rows: the merge lock is free, or another run holds it. The tail takes no merge lock, so the held row finishes too and leaves that lock as it was.
        # A desktop session is told to show `fin`; a command-line session is told nothing.
        for rival_holds in (False, True):
            entrypoint = "cli" if rival_holds else "claude-desktop"
            with self.subTest(another_run_holds_the_merge_lock=rival_holds), \
                    unittest.mock.patch.dict(os.environ, {"CLAUDE_CODE_ENTRYPOINT": entrypoint}):
                if rival_holds:
                    self.new_repos()  # a fresh origin and clones: the first row merged the pull request
                merged_as = self.land_queue_merge()
                if rival_holds:
                    merge.GitLock(self.other, now=lambda: self.now).acquire("main", 600)
                    rival_ref = self.head("merge-lock/main")
                    self.assertTrue(rival_ref, "scope: the rival run's merge lock is not on origin before the confirm")
                rc, out, err = self.run_args("7", "--confirm")
                self.assertEqual(rc, 0, "a confirm on a queue-merged pull request was refused:\n" + out + err)
                self.assertNotIn("is MERGED", out + err, "the refusal of a MERGED pull request was printed:\n" + out + err)
                self.assertIn(LANDED_END, out + err, "the queue path's pace window does not end at the pull request's merged_at:\n" + out + err)
                self.assertEqual(open(os.path.join(self.co, "after.txt")).read().splitlines(), ["ran"], "the afterMerge tail did not run exactly once")
                self.assertEqual(sh(self.co, "git", "rev-parse", "refs/heads/main"), merged_as, "the local base did not move to the merge commit")
                self.assertFalse(self.head(), "the after-merge tail did not cut the pull request's branch")
                self.assertEqual(self.host.enqueued, [], "a queue-merged pull request was enqueued again")
                self.assertEqual(set_codes(out + err), [] if rival_holds else ["fin"], "the title line of the after-merge run is wrong:\n" + out + err)
                if not rival_holds:
                    for part in ("at the end of this turn", "no work is left", "If work is left"):
                        self.assertIn(part, out + err, "the `fin` line may mark a session with work left as done")
                if rival_holds:
                    self.assertEqual(self.head("merge-lock/main"), rival_ref, "the after-merge tail moved the rival run's merge lock")

    def test_ff_main_refuses_a_commit_origin_main_does_not_hold(self):
        feat = self.head("feat")  # on origin, but never merged into origin/main
        main_before = sh(self.co, "git", "rev-parse", "refs/heads/main")
        with self.assertRaises(merge.Stop) as cm:
            merge.ff_main(self.co, "main", feat)
        self.assertIn("is not on origin/main", str(cm.exception))
        self.assertEqual(sh(self.co, "git", "rev-parse", "refs/heads/main"), main_before)

    def test_ff_main_names_the_state_it_finds_and_never_moves_the_base_back(self):
        # Rows, in order: the local main is behind the commit, so ff_main moves it and says "is at"; then the commit is one the local main
        # is already past, so ff_main says "already holds" and leaves the base where it is.
        behind = sh(self.co, "git", "rev-parse", "refs/heads/main")
        sh(self.other, "git", "fetch", "-q", "origin")
        sh(self.other, "git", "checkout", "-q", "-B", "main", "origin/main")
        sh(self.other, "git", "merge", "-q", "--no-ff", "-m", "merge #7", "origin/feat")
        sh(self.other, "git", "push", "-q", "origin", "main")
        merged = sh(self.other, "git", "rev-parse", "HEAD")
        self.assertNotEqual(behind, merged, "scope: origin's main did not move past the local main")

        def ff(commit):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                merge.ff_main(self.co, "main", commit)
            return buf.getvalue()

        out = ff(merged)
        self.assertIn(f"is at {merged[:9]}", out, "a behind local main did not say it moved onto the commit")
        self.assertEqual(sh(self.co, "git", "rev-parse", "refs/heads/main"), merged, "the behind local main did not move")
        out = ff(behind)
        self.assertIn(f"already holds {behind[:9]}", out, "a local main past the commit did not say it already holds it")
        self.assertEqual(sh(self.co, "git", "rev-parse", "refs/heads/main"), merged, "the local main moved back to an older commit")

    def test_a_ref_lock_loss_on_ff_main_s_fetch_is_retried_and_the_local_main_moves(self):
        sh(self.other, "git", "fetch", "-q", "origin")
        sh(self.other, "git", "checkout", "-q", "-B", "main", "origin/main")
        sh(self.other, "git", "merge", "-q", "--no-ff", "-m", "merge #7", "origin/feat")
        sh(self.other, "git", "push", "-q", "origin", "main")
        merged = sh(self.other, "git", "rev-parse", "HEAD")
        self.assertNotEqual(sh(self.co, "git", "rev-parse", "refs/heads/main"), merged, "scope: origin's main did not move past the local main")
        fetches = self.script_git(lambda words: words == ["fetch", "-q", "origin"], [LOCK_LOSS])
        stopped = None
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                merge.ff_main(self.co, "main", merged)
        except merge.Stop as e:
            stopped = str(e)
        self.assertGreaterEqual(len(fetches), 1, "precondition: ff_main's fetch never ran, so the lock loss was not injected")
        self.assertIsNone(stopped, "one ref lock loss on ff_main's fetch stopped the run instead of a retry")
        self.assertEqual(sh(self.co, "git", "rev-parse", "refs/heads/main"), merged, "the local main did not move after the retried fetch")
        self.assertEqual(len(fetches), 2, "ff_main's fetch did not run exactly twice after one lock loss")

    def test_a_push_that_says_cannot_lock_ref_is_not_retried(self):  # the control: only a fetch is safe to run again
        pushes = self.script_git(lambda words: words[0] == "push", [LOCK_LOSS])
        code, out = merge.git(self.co, "push", "-q", "origin", "HEAD:refs/heads/only-once")
        self.assertEqual(len(pushes), 1, "a push that lost a ref lock was run again")
        self.assertEqual((code, out), LOCK_LOSS, "a push that lost a ref lock did not return git's own answer")

    def test_config_without_merge_method_takes_the_default_and_says_so(self):
        put_base_config(self, json.dumps(dict(CONFIG, merge={"deadlineMinutes": 5})))  # the base leaves out method
        methods = []
        real = self.host.merge
        self.host.merge = lambda n, m, sha: (methods.append(m), real(n, m, sha))[1]
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)
        self.assertEqual(methods, ["merge"])  # the default method
        filled = [[l for l in t.splitlines() if ".github/stamp.json" in l and "method" in l] for t in self.run_texts]
        self.assertEqual([len(f) for f in filled], [1, 1], out)  # one line per run names the filled field


class MovingClock:
    """A stand-in for the time module whose monotonic() moves only as this clock's pauses move it: a pause adds `scale` times its seconds
    (scale 0 keeps the clock still). Each pause is recorded in `pauses`, and the first one runs `on_first_pause` when given. Every other
    attribute is the real time module's. A test patches it in for a module's `time`, so a wait that polls a lock sleeps nothing."""

    def __init__(self, scale=1.0, on_first_pause=None):
        self.scale, self.on_first_pause, self.pauses, self.added = scale, on_first_pause, [], 0.0

    def monotonic(self):
        return time.monotonic() + self.added

    def pause(self, seconds):
        self.pauses.append(seconds)
        self.added += self.scale * seconds
        if len(self.pauses) == 1 and self.on_first_pause:
            self.on_first_pause()

    sleep = pause

    def __getattr__(self, name):
        return getattr(time, name)

def hold_after_merge_lock(test):
    """Hold this clone's after-merge lock from the test, as a run in progress does. -> the ExitStack that lets it go (closing it twice is harmless)."""
    common = sh(test.co, "git", "rev-parse", "--path-format=absolute", "--git-common-dir")
    stack = contextlib.ExitStack()
    test.addCleanup(stack.close)
    stack.enter_context(agent_end_reap._log_lock(os.path.join(common, "merge-after-merge"), time.monotonic()))
    return stack

class AfterMergeLock(Env):
    """The after-merge steps of a queue-merged pull request (after_landed: the local base, then afterMerge) run under this clone's after-merge
    lock, the file `merge-after-merge` in the git common dir (decision merge-lock). A run that finds it held waits up to
    AFTER_MERGE_LOCK_WAIT_SECONDS. A lock that cannot be opened, or a git dir that cannot be read, runs the steps with no lock and says so.
    Each case holds the lock the way another run does: agent_end_reap._log_lock, the flock the after-merge lock itself takes."""

    def assert_steps_ran_unlocked(self, rc, text, merged_as):
        """The steps ran with no lock: the local base moved to the merge commit and afterMerge ran, and the run exits 0."""
        self.assertEqual(rc, 0, "the steps should run unlocked and the merge stays landed, but the run was refused:\n" + text)
        self.assertEqual(sh(self.co, "git", "rev-parse", "refs/heads/main"), merged_as, "the local base did not move with the steps run unlocked")
        self.assertEqual(open(os.path.join(self.co, "after.txt")).read().splitlines(), ["ran"], "afterMerge did not run with the steps run unlocked")

    def test_a_second_after_merge_run_waits_for_the_first_then_finds_the_base_moved(self):
        # The second run waits for real: its wait is AFTER_MERGE_LOCK_WAIT_SECONDS, above 0. Its first pause is the first run's turn: the first
        # run's body (the local base, then afterMerge) runs there and lets go, so the second run's next try gets the lock. The clock is a
        # stand-in, so nothing sleeps. The second run then finds the base already holding the commit (ff_main says so) and runs its own
        # afterMerge after the first's.
        merged_as = self.land_queue_merge(after="echo ran >> after.txt")
        hold = hold_after_merge_lock(self)

        def first_run_turn():
            merge.ff_main(self.co, "main", merged_as)
            merge.after_merge(self.co, ["echo first >> after.txt"])
            hold.close()

        clock = MovingClock(on_first_pause=first_run_turn)
        with unittest.mock.patch.object(agent_end_reap, "time", clock):
            rc, out, err = self.run_args("7", "--confirm")
        self.assertGreater(merge.AFTER_MERGE_LOCK_WAIT_SECONDS, 0, "the wait is 0 s, so the second run never waits for the lock")
        self.assertIn("Waiting up to", out + err, "the second run did not say that it waits for the lock:\n" + out + err)
        self.assertTrue(clock.pauses, "the second run never paused: its wait ended at once, so it did not wait for the first run:\n" + out + err)
        self.assertEqual(rc, 0, "the second run was refused:\n" + out + err)
        self.assertIn("already holds", out, "the second run did not find the local base already moved")
        self.assertEqual(open(os.path.join(self.co, "after.txt")).read().splitlines(), ["first", "ran"],
                         "the first run's afterMerge did not come before the second run's")

    def test_a_timed_out_after_merge_lock_skips_both_steps_and_the_merge_stays_landed(self):
        # The lock stays held past its wait: the run skips the local base and afterMerge, exits 1 and says so on one line. The merge has landed.
        merged_as = self.land_queue_merge(after="echo ran >> after.txt")
        main_before = sh(self.co, "git", "rev-parse", "refs/heads/main")
        hold_after_merge_lock(self)
        with unittest.mock.patch.object(merge, "AFTER_MERGE_LOCK_WAIT_SECONDS", 0, create=True):
            rc, out, err = self.run_args("7", "--confirm")
        self.assertEqual(rc, 1, "a run that timed out on the after-merge lock did not exit 1:\n" + out + err)
        self.assertEqual(len([l for l in (out + err).splitlines() if "so this run did neither" in l]), 1,
                         "the timed-out run did not say, on one line, that it skipped its steps:\n" + out + err)
        self.assertEqual(sh(self.co, "git", "rev-parse", "refs/heads/main"), main_before, "the timed-out run moved the local base")
        self.assertFalse(os.path.exists(os.path.join(self.co, "after.txt")), "the timed-out run ran afterMerge")
        self.assertEqual(self.head("main"), merged_as, "the merge did not stay landed on origin/main")

    def test_a_skipped_run_names_the_bash_install_command_that_finishes_it(self):
        # The repo's own afterMerge is `bash merge/install_from_main.sh` (.github/stamp.json). A run that skips its steps says so on one line,
        # and that line names the command, with bash, that finishes them. The lock stays held, so afterMerge never runs here.
        self.land_queue_merge(after="bash merge/install_from_main.sh")
        hold_after_merge_lock(self)
        with unittest.mock.patch.object(merge, "AFTER_MERGE_LOCK_WAIT_SECONDS", 0, create=True):
            rc, out, err = self.run_args("7", "--confirm")
        lines = [l for l in (out + err).splitlines() if "so this run did neither" in l]
        self.assertEqual(len(lines), 1, "the skipped run did not say, on one line, that it skipped its steps:\n" + out + err)
        self.assertIn("&& bash merge/install_from_main.sh` to finish it", lines[0],
                      "the line of the skipped run does not name the bash install command that finishes it:\n" + lines[0])

    def test_an_after_merge_lock_that_cannot_be_opened_runs_the_steps_unlocked_and_says_so(self):
        merged_as = self.land_queue_merge(after="echo ran >> after.txt")
        common = sh(self.co, "git", "rev-parse", "--path-format=absolute", "--git-common-dir")
        os.mkdir(os.path.join(common, "merge-after-merge.lock"))  # a lock file that cannot be opened: a directory holds its name
        rc, out, err = self.run_args("7", "--confirm")
        self.assertIn("the after-merge lock cannot be opened", out + err, "the run did not say it ran the steps with no lock:\n" + out + err)
        self.assert_steps_ran_unlocked(rc, out + err, merged_as)

    def test_an_unreadable_git_dir_runs_the_steps_unlocked_and_says_so(self):
        merged_as = self.land_queue_merge(after="echo ran >> after.txt")
        real = merge.git

        def git(cwd, *args, **kwargs):
            if args == ("rev-parse", "--path-format=absolute", "--git-common-dir"):  # only the after-merge lock reads the git dir this way
                return 128, "fatal: unable to read the git dir"
            return real(cwd, *args, **kwargs)

        with unittest.mock.patch.object(merge, "git", git):
            rc, out, err = self.run_args("7", "--confirm")
        self.assertIn("cannot be read, so the after-merge steps run with no lock", out + err,
                      "the run did not say it ran the steps with no lock:\n" + out + err)
        self.assert_steps_ran_unlocked(rc, out + err, merged_as)

def without_usage(text):
    """The text with argparse's usage block left out. The block lists every flag by design, so it is no remedy."""
    kept, in_usage = [], False
    for line in text.splitlines():
        if line.startswith("usage:"):
            in_usage = True
        elif in_usage and line.startswith(" "):
            continue
        else:
            in_usage = False
            kept.append(line)
    return "\n".join(kept)

class ConfirmHead(Env):
    """`merge <pr> --confirm --head <sha>`: a relayed yes binds to the pull request's head at relay time (decision auto-mode-owner-acts,
    section Relayed Merge Yes). The head the relay named must be the live head. A moved head is refused before anything is claimed,
    locked or merged. Without --head, confirm is as Flow tests it."""

    def test_the_live_head_the_relay_named_merges(self):
        rc, out, err = self.run_args("7", "--confirm", "--head", self.head())
        self.assertEqual(rc, 0, out + err)
        self.assertTrue(getattr(self.host, "merged", False), out + err)

    def test_the_merge_call_carries_the_relayed_head(self):
        self.leave_no_pending_record()  # no claim in this run, so the sha the merge call gets is the head the relay named
        head, sent = self.head(), []
        real = self.host.merge
        self.host.merge = lambda n, m, sha: (sent.append(sha), real(n, m, sha))[1]
        rc, out, err = self.run_args("7", "--confirm", "--head", head)
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(sent, [head], "the merge call did not carry the relayed head as its sha")
        self.assertEqual(self.host.enqueued, [], "an enqueue with no merge_queue rule on the base")

    def test_a_queue_rule_enqueues_the_relayed_head_and_sends_no_put(self):
        # build C: under a merge_queue rule the confirm enqueues the head the relay named and returns. It sends no PUT. The merge lock is held
        # around the enqueue call only (owner, 17:00 CST Dec 12, 2026): not during the proof of the head, not during the wait for another
        # run's lock. It leaves the after-merge tail to the queued merge's own confirm.
        # Rows: the merge lock is free; another run holds it and lets go after two pauses, inside the bound, so the enqueue waits and then
        # enqueues; another run holds it past the bound, so the enqueue refuses with Held after the last pause. The bound is set here
        # (15 s in 5 s pauses, three tries), so no row sleeps. The last row's clock moves 10 s per pause (each try costs its reads as much
        # as its pause), so the 15 s deadline ends the wait after two pauses, before the third try: the deadline ends it, not the count.
        bound, poll = 15, 5
        rows = (("the merge lock is free", False, None, 0, []),
                ("another run holds it and frees it within the bound", True, 2, 0, [poll] * 2),
                ("another run holds it past the bound", True, None, 0, [poll] * 3),
                ("another run holds it past the deadline, before the third try", True, None, 2, [poll] * 2))
        for i, (name, rival_holds, release_after, clock_scale, want) in enumerate(rows):
            with self.subTest(lock=name), unittest.mock.patch.object(merge, "ENQUEUE_LOCK_WAIT_SECONDS", bound, create=True), \
                    unittest.mock.patch.object(merge, "ENQUEUE_LOCK_POLL_SECONDS", poll, create=True), \
                    unittest.mock.patch.dict(os.environ, {"CLAUDE_CODE_ENTRYPOINT": "cli" if i == 1 else "claude-desktop"}):  # row 1: no desktop, no title line
                if i:
                    self.new_repos()  # a fresh origin and clones: the first row enqueued the head
                self.host.queue = QUEUE_RULE
                put_base_config(self, complete_config(afterMerge=["echo ran > after.txt"]))
                self.leave_no_pending_record()  # no claim in this run, so the sha the enqueue gets is the head the relay named
                head = self.head()
                lock_seen = []
                self.host.on_enqueue = lambda: lock_seen.append(self.lock_ref())  # read from origin inside the call, while the confirm holds the lock
                proofs = self.proof_lock_holders()  # the merge lock's holder at each read of the head's proof: this run's is never one
                rival, rival_ref, clock = merge.GitLock(self.other, now=lambda: self.now), None, MovingClock(scale=clock_scale)
                if rival_holds:
                    rival_ref = rival.acquire("main", 600)
                holders = []  # the lock's holder at each pause: the rival's, because this run holds no lock while it waits
                def pause(seconds):  # the take's pause, counted and moved by the clock; the rival run lets go after `release_after` pauses
                    holders.append(self.head("merge-lock/main"))
                    clock.pause(seconds)
                    if release_after is not None and len(clock.pauses) == release_after:
                        rival.release("main", rival_ref)
                self.lock.pause = pause
                with unittest.mock.patch.object(merge, "time", clock):
                    rc, out, err = self.run_args("7", "--confirm", "--head", head)
                self.assertFalse(getattr(self.host, "merged", False), "the PUT was sent under a merge_queue rule:\n" + out + err)
                if rival_holds and release_after is None:
                    self.assertEqual(rc, 1, "the enqueue met a lock held past the bound and was not refused:\n" + out + err)
                    self.assertIn("is held by", out + err, "the refusal does not carry the Held text:\n" + out + err)
                    self.assertEqual(self.host.enqueued, [], "a refused enqueue still enqueued the head")
                    self.assertEqual(self.head("merge-lock/main"), rival_ref, "the refused enqueue moved the rival run's merge lock")
                else:
                    self.assertEqual(rc, 0, "the queued confirm was refused:\n" + out + err)
                    self.assertEqual(self.host.enqueued, [(7, head)], "the relayed head was not enqueued under a merge_queue rule")
                    self.assertEqual(lock_seen, [True], "the enqueue ran without the merge lock: a queue run holds it around the enqueue call")
                    self.assertTrue(proofs, "scope: the head was not proved, so the lock was never read during a proof")
                    self.assertEqual([h for h in proofs if h not in (None, rival_ref)], [], "this run held the merge lock while the head was proved")
                    self.assertFalse(self.lock_ref(), "the merge lock was left held after the enqueue")
                    line = getattr(merge, "QUEUED_LINE", "")
                    self.assertTrue(line, "merge.QUEUED_LINE is not defined")
                    self.assertIn(line, out + err, "the queued confirm did not print QUEUED_LINE")
                    self.assertEqual(set_codes(out + err), [] if i == 1 else ["mq"], "the title line of the enqueue is wrong:\n" + out + err)
                    if i != 1:
                        self.assertIn("at the end of this turn", out + err, "the `mq` line asks for a rename in the middle of work")
                    self.assertTrue(self.head(), "the queued confirm cut the branch: the after-merge tail ran before the group merged")
                    self.assertFalse(os.path.exists(os.path.join(self.co, "after.txt")), "the afterMerge tail ran on the enqueue run")
                self.assertEqual(clock.pauses, want, "the enqueue waited the wrong number of pauses for the merge lock")
                self.assertEqual(holders, [rival_ref] * len(want), "this run held the merge lock during the wait for another run's lock")

    def test_a_queue_run_with_nothing_to_claim_holds_the_lock_for_the_enqueue(self):
        # Under a queue rule the lock is held only for the enqueue span: the queue read, the merge-trees and the enqueue call. It is never held
        # around a record-number claim (owner, 17:00 CST Dec 12, 2026). A base with no stamp kinds claims no number, so the enqueue is the whole
        # of the lock: it is held at the enqueue, with no wait for a lock nobody holds, and freed after.
        put_base_config(self, json.dumps(dict(CONFIG, kinds=[], merge=dict(CONFIG["merge"], requiredChecks=["checks"]))))
        self.host.queue = QUEUE_RULE
        self.leave_no_pending_record()
        head = self.head()
        pauses, held = [], []
        self.lock.pause = pauses.append
        self.host.on_enqueue = lambda: held.append(self.lock_ref())  # read from origin inside the call, while the confirm holds the lock
        rc, out, err = self.run_args("7", "--confirm", "--head", head)
        self.assertEqual(rc, 0, "a queue run with nothing to claim was refused:\n" + out + err)
        self.assertEqual(self.host.enqueued, [(7, head)], "the head was not enqueued")
        self.assertEqual(pauses, [], "the run waited for a merge lock no other run held")
        self.assertEqual(held, [True], "the enqueue of a head that claims nothing ran without the merge lock: a queue run holds it around the enqueue call")
        self.assertFalse(self.lock_ref(), "the merge lock was left held after the enqueue")

    def test_a_fast_only_green_proof_is_refused_on_the_put_path(self):
        # build D's fast PR run skips the suite jobs, so the rollup is green over a fast-only proof. With no queue the PUT path is the one that
        # would merge it: it must refuse, and name the fast-only proof.
        self.host.fast_only_on = True
        rc, out, err = self.run_args("7", "--confirm", "--head", self.head())
        self.assertFalse(getattr(self.host, "merged", False), "the PUT merged a fast-only green proof:\n" + out + err)
        self.assertNotEqual(rc, 0, out + err)
        self.assertIn("fast-only", out + err, "the refusal does not name the fast-only proof:\n" + out + err)

    def test_a_claim_push_merges_the_claim_commit_on_the_relayed_head(self):
        relayed = self.head()  # the pending record makes this run push a claim, so the head moves to the claim commit
        sent = []
        real = self.host.merge
        self.host.merge = lambda n, m, sha: (sent.append(sha), real(n, m, sha))[1]
        rc, out, err = self.run_args("7", "--confirm", "--head", relayed)
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(len(sent), 1, out + err)
        claim = sent[0]
        self.assertNotEqual(claim, relayed, "the merge call got the relayed head, not the claim commit pushed on top of it")
        sh(self.co, "git", "fetch", "-q", "origin")
        self.assertEqual(sh(self.co, "git", "rev-parse", f"{claim}^"), relayed,
                         "the merge call's sha is not the claim commit on the relayed head")

    def test_a_moved_head_is_refused_and_says_so(self):
        relayed = self.head()
        self.competitor_push()  # the head moves after the relay
        rc, out, err = self.run_args("7", "--confirm", "--head", relayed)
        self.assertNotEqual(rc, 0, out + err)
        self.assertIn("moved", out + err, "the refusal does not say the head moved")
        self.assertIn("new yes", out + err, "the refusal does not say a new yes is needed")

    def test_a_moved_head_names_no_retry_target(self):
        relayed = self.head()
        live = self.competitor_push()
        rc, out, err = self.run_args("7", "--confirm", "--head", relayed)
        self.assertNotEqual(rc, 0, out + err)  # a run that merged would print nothing to check
        self.assertIn("moved", out + err, "no moved-head refusal to check")
        text = without_usage(out + err)
        self.assertNotIn(relayed, text, "the refusal names the relayed head in full")
        self.assertNotIn(live, text, "the refusal names the live head in full")
        self.assertNotIn("--confirm", text, "the refusal names the refused command's flag --confirm")
        self.assertNotIn("--head", text, "the refusal names the refused command's flag --head")
        self.assertNotRegex(text, r"\bmerge\s+[<\d]", "the refusal names the refused command, merge <pr>")

    def test_a_moved_head_leaves_nothing_behind(self):
        relayed = self.head()
        self.competitor_push()
        rc, out, err = self.run_args("7", "--confirm", "--head", relayed)
        self.assertFalse(getattr(self.host, "merged", False), out + err)
        self.assertEqual(self.claims(), 0, "a claim was pushed for a refused head")
        self.assertFalse(self.lock_ref(), "the lock was left behind")
        self.assertEqual(self.worktrees(), 1, "a worktree was left behind")

    def test_the_main_compare_refuses_a_moved_head_before_the_lock(self):
        relayed = self.head()
        self.competitor_push()  # the head moved before main's read, so main's compare refuses it first
        taken = []
        acquire = self.lock.acquire
        self.lock.acquire = lambda b, ttl: (taken.append(b), acquire(b, ttl))[1]
        rc, out, err = self.run_args("7", "--confirm", "--head", relayed)
        self.assertNotEqual(rc, 0, out + err)
        self.assertIn("moved", out + err, "the refusal does not say the head moved")
        self.assertEqual(taken, [], "the moved head was refused only after the lock was taken")
        self.assertEqual(self.claims(), 0, "a claim was pushed for a moved head")

    def test_the_lock_compare_refuses_a_head_that_moves_after_main_reads_it(self):
        relayed = self.head()
        read, moved = self.host.pr, []
        def pr_then_move(n):
            info = read(n)  # main's read: still the relayed head
            if not moved:
                moved.append(self.competitor_push())  # the head moves after that read and before confirm re-reads under the lock
            return info
        self.host.pr = pr_then_move
        rc, out, err = self.run_args("7", "--confirm", "--head", relayed)
        self.assertTrue(moved, "the head was never moved between the two reads")
        self.assertNotEqual(rc, 0, out + err)
        self.assertIn("moved", out + err, "the refusal does not say the head moved")
        self.assertFalse(getattr(self.host, "merged", False), out + err)
        self.assertEqual(self.claims(), 0, "a claim was pushed for a moved head")

    def network_drops_the_merge_after_the_claim(self):
        """The merge call after the claim push raises a network error, once: the claim stays on the branch, unproven (NetStop). The
        per-lane run waits on no check, so the read after the claim is the merge call; a rerun gets the real call."""
        merge_call, dropped = self.host.merge, []
        def once(n, method, sha):
            if not dropped:
                dropped.append(sha)
                raise merge.NetStop("the network dropped the merge call after the claim push")
            return merge_call(n, method, sha)
        self.host.merge = once

    def test_a_rerun_on_the_tools_own_claim_commit_proceeds(self):
        relayed = self.head()
        self.network_drops_the_merge_after_the_claim()
        rc, out, err = self.run_args("7", "--confirm", "--head", relayed)  # the claim is pushed, its result is unknown, so it stays
        self.assertNotEqual(rc, 0, out + err)
        claim = self.head()
        self.assertNotEqual(claim, relayed, "the first run pushed no claim")
        sh(self.co, "git", "fetch", "-q", "origin")
        self.assertEqual(sh(self.co, "git", "rev-parse", f"{claim}^"), relayed, "the claim is not directly on the relayed head")
        rc, out, err = self.run_args("7", "--confirm", "--head", relayed)  # the live head is the tool's own claim commit on the relayed head
        self.assertEqual(rc, 0, out + err)
        self.assertTrue(getattr(self.host, "merged", False), out + err)

    def test_a_rerun_on_the_tools_revert_of_its_claim_proceeds(self):
        relayed = self.head()
        self.host.refuse = "the merge was refused after the claim push"  # the merge call refuses, so the tool reverts its own claim
        rc, out, err = self.run_args("7", "--confirm", "--head", relayed)
        self.assertNotEqual(rc, 0, out + err)
        self.assertNotEqual(self.head(), relayed, "the revert did not land on the branch")
        self.host.refuse = None
        rc, out, err = self.run_args("7", "--confirm", "--head", relayed)  # the live head is the tool's revert of its claim
        self.assertEqual(rc, 0, out + err)
        self.assertTrue(getattr(self.host, "merged", False), out + err)

    def test_a_head_that_moves_between_the_compare_and_the_put_merges_nothing(self):
        relayed = self.head()
        self.host.on_claim = self.competitor_push  # the rival lands right after the claim push: after every compare, before the PUT
        rc, out, err = self.run_args("7", "--confirm", "--head", relayed)
        self.assertNotEqual(rc, 0, out + err)
        self.assertFalse(getattr(self.host, "merged", False), "the PUT merged a head that moved after the compare")
        self.assertEqual(self.claims(), 0, "a claim reached main")

    def test_a_rival_commit_under_a_tool_claim_refuses_a_rerun_on_the_relayed_head(self):
        relayed = self.head()
        rival = self.competitor_push()  # a rival commit on the relayed head
        self.network_drops_the_merge_after_the_claim()
        rc, out, err = self.run_args("7", "--confirm", "--head", rival)  # the tool claims on the rival commit; the claim stays
        self.assertNotEqual(rc, 0, out + err)
        claim = self.head()
        self.assertNotEqual(claim, rival, "the first run pushed no claim")
        sh(self.co, "git", "fetch", "-q", "origin")
        self.assertEqual(sh(self.co, "git", "rev-parse", f"{claim}^"), rival, "the claim is not directly on the rival commit")
        rc, out, err = self.run_args("7", "--confirm", "--head", relayed)  # the live head is the tool's claim on top of a rival commit
        self.assertNotEqual(rc, 0, out + err)
        self.assertIn("moved", out + err, "the rerun was not refused as a moved head")
        self.assertFalse(getattr(self.host, "merged", False), out + err)
        self.assertEqual(self.claims(), 0, "a claim reached main")

    def test_a_rival_commit_on_top_of_a_tool_claim_refuses_a_rerun_on_the_relayed_head(self):
        relayed = self.head()
        self.network_drops_the_merge_after_the_claim()
        rc, out, err = self.run_args("7", "--confirm", "--head", relayed)  # the tool claims on the relayed head; the claim stays
        self.assertNotEqual(rc, 0, out + err)
        claim = self.head()
        self.assertNotEqual(claim, relayed, "the first run pushed no claim")
        self.competitor_push()  # a rival commit lands on top of the tool's claim
        rc, out, err = self.run_args("7", "--confirm", "--head", relayed)  # the live head is a rival commit above the claim
        self.assertNotEqual(rc, 0, out + err)
        self.assertIn("moved", out + err, "the rerun was not refused as a moved head")
        self.assertFalse(getattr(self.host, "merged", False), out + err)
        self.assertEqual(self.claims(), 0, "a claim reached main")

    def test_a_live_head_behind_the_relayed_head_is_refused(self):
        base = self.head()
        relayed = self.competitor_push()  # the relayed head is one commit past base
        sh(self.co, "git", "fetch", "-q", "origin")  # the relayed commit is local, so the walk's log runs and finds nothing above it
        sh(self.other, "git", "push", "-q", "origin", ":feat")  # the branch is cut again at the earlier commit: the live head is behind
        sh(self.other, "git", "push", "-q", "origin", f"{base}:refs/heads/feat")
        self.assertEqual(self.head(), base, "the branch was not cut back to the earlier commit")
        rc, out, err = self.run_args("7", "--confirm", "--head", relayed)
        self.assertNotEqual(rc, 0, out + err)
        self.assertIn("moved", out + err, "the rerun was not refused as a moved head")
        self.assertFalse(getattr(self.host, "merged", False), out + err)
        self.assertEqual(self.claims(), 0, "a claim reached main")

    def test_a_head_that_is_not_40_hex_is_refused_as_bad_input(self):
        out, err = self.assert_usage_error("7", "--confirm", "--head", self.head()[:7])
        self.assertFalse(getattr(self.host, "merged", False), out + err)
        self.assertEqual(self.claims(), 0, "a claim was pushed for a bad head")
        self.assertFalse(self.lock_ref(), "the lock was left behind")

# No idle-lanes pass runs after a merge (decision session-tiers, parked by the owner until the pages and messaging move).
PASS_OUTPUT = re.compile(r"idle[- ]lanes|live file|lanes to archive|check this lane|hold \(")

class ConfirmNoIdleLanePass(Env):
    """A landed `merge --confirm` prints nothing about idle lanes, whatever live file origin's record branch holds."""

    def confirm_with_live(self, read_at):
        """`merge 7 --confirm` with an idle lane in a live file read at `read_at` on origin's record branch. -> the run's text."""
        step = dict(roadmap.STEP, order=1, status="done", lane="session_a")
        lane = roadmap.session_row("session_a", "SESSION_STATUS_IDLE", "cs-build:lane", "cs-step:c1", "cs-repo:owner/fixture",
                                   status_bucket=roadmap.BUCKET_COMPLETED)
        branch, scratch = "roadmap", os.path.join(self.t, "record-scratch")
        sh(self.t, "git", "init", "-q", scratch)
        sh(scratch, "git", "remote", "add", "origin", self.bare)
        sh(scratch, "git", "checkout", "-q", "--orphan", branch)
        put(os.path.join(scratch, "roadmap/extras.json"), json.dumps({"github": "owner/fixture"}))
        put(os.path.join(scratch, "roadmap/data/steps/c1.json"), json.dumps(step))
        put(os.path.join(scratch, "roadmap/live/live.json"),
            json.dumps({"readAt": read_at, "threads": [], "pulls": [], "items": [], "sessions": [lane]}))
        sh(scratch, "git", "add", "-A")
        sh(scratch, "git", "commit", "-q", "-m", "record")
        sh(scratch, "git", "push", "-q", "origin", branch)
        rc, out, err = self.run_args("7", "--confirm")
        self.assertEqual(rc, 0, out + err)
        self.assertTrue(getattr(self.host, "merged", False), out + err)
        return out + err

    def assert_no_pass_output(self, text):
        self.assertEqual([line for line in text.splitlines() if PASS_OUTPUT.search(line)], [], text)

    def test_a_stale_live_file_prints_no_line(self):
        self.assert_no_pass_output(self.confirm_with_live("2000-01-01T00:00:00+00:00"))

    def test_a_fresh_live_file_prints_no_line(self):
        self.assert_no_pass_output(self.confirm_with_live("2999-01-01T00:00:00+00:00"))  # read after any merge

class ShallowMain(unittest.TestCase):
    """ff_main in a shallow clone of origin. The commit it moves to is on origin/main, but the clone cuts the history
    between that commit and main. The folders come from this run's run folder (test-temp-standard), not the system temp dir."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.run_dir = _test_temp.run_folder()  # test-temp-standard; lint/test_find_copies.py RunFolderSweepTest proves the sweep once
        cls.addClassCleanup(shutil.rmtree, cls.run_dir, True)

    def setUp(self):
        self.t = tempfile.mkdtemp(dir=self.run_dir)
        if not copy_repos(self.t):  # origin.git and the clones co and other, with main at the seed commit
            build_repos(self.t)
        bare, other = os.path.join(self.t, "origin.git"), os.path.join(self.t, "other")
        put(os.path.join(other, "old.txt"), "old\n")
        sh(other, "git", "add", "-A"); sh(other, "git", "commit", "-q", "-m", "old"); sh(other, "git", "push", "-q", "origin", "main")
        self.old = sh(other, "git", "rev-parse", "HEAD")
        put(os.path.join(other, "new.txt"), "new\n")
        sh(other, "git", "add", "-A"); sh(other, "git", "commit", "-q", "-m", "new"); sh(other, "git", "push", "-q", "origin", "main")
        # A shallow clone of origin, then the older commit fetched at depth 1: its object is present, and the history
        # between it and main is cut. A plain --depth 1 clone lacks the object, and then ff_main stops for another reason.
        self.shallow = os.path.join(self.t, "shallow")
        error = shallow_clone.make(bare, self.shallow, self.old)
        if error:
            raise RuntimeError("shallow fixture could not be built: " + error)

    def test_the_shallow_clone_holds_the_commit_but_cuts_its_path_to_main(self):
        self.assertEqual(sh(self.shallow, "git", "rev-parse", "--is-shallow-repository"), "true")
        self.assertEqual(subprocess.run(["git", "cat-file", "-e", self.old + "^{commit}"], cwd=self.shallow).returncode, 0)
        self.assertEqual(subprocess.run(["git", "merge-base", "--is-ancestor", self.old, "refs/remotes/origin/main"],
                                        cwd=self.shallow, capture_output=True).returncode, 1)

    def test_ff_main_in_a_shallow_clone_does_not_say_the_commit_is_off_main(self):
        main_before = sh(self.shallow, "git", "rev-parse", "refs/heads/main")
        with self.assertRaises(merge.Stop) as cm:  # no Stop is a failure: ff_main must refuse to move main here
            merge.ff_main(self.shallow, "main", self.old)
        self.assertNotIn("is not on origin/main", str(cm.exception))  # the Stop may name the shallow clone, not a false claim
        self.assertEqual(sh(self.shallow, "git", "rev-parse", "refs/heads/main"), main_before, "main moved")


class ClaudeMdFlag(Env):
    """A CLAUDE.md change is flagged and only reported (decision claude-md-change-is-flagged).
    After a merge, one line per changed rule file (CLAUDE.md, .claude/CLAUDE.md, each file under output-styles/). Never a hold.

    The PR's own paths come from git, in the merge worktree and before host.merge: `git diff --name-only <base_ref>...<sha>`
    (three dots: the PR's changes, not the base's). Not `gh pr view --json files`: FakeHost has no such read. Not the merge commit's first
    parent: under the rebase method it sees one commit. Fixtures are real commits on feat, so most cases need no stub.
    The cases pin the printed lines only. Paths are literal "/" strings: git prints "/" on Windows too.

    Edge cases:
    - A rename is a change to both paths: the old path is flagged too, and git's default rename detection hides it.
    - The timeout seam: `merge.sh` is patched for the one `git diff` call whose args hold a `...` range (the PR-paths
      read). Any other call goes to the real `sh`. A case that never reaches that call fails, so a changed read cannot pass blind.
    - The match is case-insensitive on the whole rule-file path; the line prints the path as git names it.
    - The waiting-page line (exact path skills/waiting-page/page.html) reads the same PR paths and uses the same seams. Its cases
      come after the rule-file cases, at the end of the class. A read that fails prints an UNKNOWN line that names page.html, never silence."""

    def line(self, path):
        return f"merge: #7 changes {path}, a rule file every session loads."

    def flags(self, out):
        return [l for l in out.splitlines() if "a rule file every session loads" in l]

    def on_main(self, path, text):
        """Main gains a commit, pushed from the other clone, that the PR branch does not hold."""
        o = self.other
        sh(o, "git", "fetch", "-q", "origin"); sh(o, "git", "checkout", "-q", "-B", "main", "origin/main")
        put(os.path.join(o, path), text)
        sh(o, "git", "add", "-A"); sh(o, "git", "commit", "-qm", f"main: {path}"); sh(o, "git", "push", "-q", "origin", "main")

    def pr_writes(self, files, sync_main=False):
        """The PR gains one commit that writes these paths. sync_main first merges the current origin/main into feat."""
        o = self.other
        sh(o, "git", "fetch", "-q", "origin"); sh(o, "git", "checkout", "-q", "-B", "feat", "origin/feat")
        if sync_main:
            sh(o, "git", "merge", "-q", "-m", "sync main", "origin/main")
        for path, text in files.items():
            put(os.path.join(o, path), text)
        sh(o, "git", "add", "-A"); sh(o, "git", "commit", "-qm", "pr: rule files"); sh(o, "git", "push", "-q", "origin", "feat")

    def assert_flagged(self, rc, out, *paths):
        """The merge landed first, so a red here means only that a flag line is wrong or missing. Then: one line per path,
        and every flag line comes after the merged-as line."""
        self.assertEqual(rc, 0, out)
        self.assertTrue(getattr(self.host, "merged", False), out)
        self.assertCountEqual(self.flags(out), [self.line(p) for p in paths], out)
        lines = out.splitlines()
        merged_at = [i for i, l in enumerate(lines) if l.startswith("merge: #7 merged as ")]
        self.assertEqual(len(merged_at), 1, out)
        self.assertTrue(all(i > merged_at[0] for i, l in enumerate(lines) if "a rule file every session loads" in l), out)

    def test_a_merged_pr_that_adds_claude_md_is_flagged_after_the_merged_as_line(self):
        self.pr_writes({"CLAUDE.md": "new rules\n"})
        rc, out = self.run_merge("7", "--confirm")
        self.assert_flagged(rc, out, "CLAUDE.md")

    def test_a_merged_pr_that_edits_a_claude_md_already_on_main_is_flagged(self):
        self.on_main("CLAUDE.md", "rules\n")  # the owner's fear: an edit to the file main already holds
        # an added line, not a replaced one: the silent-undo scan reads a replaced line as an undo of the commit that wrote it
        self.pr_writes({"CLAUDE.md": "rules\nand one more rule\n"}, sync_main=True)
        rc, out = self.run_merge("7", "--confirm")
        self.assert_flagged(rc, out, "CLAUDE.md")

    def test_each_changed_rule_file_gets_its_own_line(self):
        self.pr_writes({".claude/CLAUDE.md": "project rules\n", "output-styles/a.md": "a\n", "output-styles/sub/b.md": "b\n"})
        rc, out = self.run_merge("7", "--confirm")
        self.assert_flagged(rc, out, ".claude/CLAUDE.md", "output-styles/a.md", "output-styles/sub/b.md")

    def test_a_pr_that_changes_none_of_them_prints_no_line(self):
        rc, out = self.run_merge("7", "--confirm")  # the fixture PR adds docs/decisions/second.md only
        self.assert_flagged(rc, out)

    def test_a_near_miss_path_is_not_flagged(self):
        self.pr_writes({"CLAUDE.md": "rules\n", "CLAUDE.md.bak": "x\n", "output-styles.md": "x\n", "notes/output-styles/x.md": "x\n"})
        rc, out = self.run_merge("7", "--confirm")
        self.assert_flagged(rc, out, "CLAUDE.md")  # only the exact paths of the ruling

    def test_a_rule_file_that_only_main_changed_is_not_flagged(self):
        self.on_main("CLAUDE.md", "main's own change\n")  # the PR never touches it; it reaches the head only by the sync merge
        self.pr_writes({".claude/CLAUDE.md": "pr rules\n"}, sync_main=True)
        rc, out = self.run_merge("7", "--confirm")
        self.assert_flagged(rc, out, ".claude/CLAUDE.md")

    def test_the_flag_never_holds_the_merge(self):
        self.pr_writes({"CLAUDE.md": "rules\n", ".claude/CLAUDE.md": "rules\n", "output-styles/a.md": "a\n"})
        asked = unittest.mock.patch("builtins.input", side_effect=AssertionError("the merge asked for input"))
        asked.start(); self.addCleanup(asked.stop)
        rc, out = self.run_merge("7", "--confirm")  # no extra flag, no extra word
        self.assertEqual(self.host.waits, [], out)  # no wait under the lock: the head is green, and its claim-only commit counts as green
        self.assertFalse(self.lock_ref(), out)
        self.assert_flagged(rc, out, "CLAUDE.md", ".claude/CLAUDE.md", "output-styles/a.md")

    def pr_renames(self, moves):
        """Main holds each old path first. The PR merges main, then renames each (old, new), or deletes old when new is None. Same text, so git sees a rename."""
        for old, _ in moves:
            self.on_main(old, "".join(f"rule line {i}\n" for i in range(8)))
        o = self.other
        sh(o, "git", "fetch", "-q", "origin"); sh(o, "git", "checkout", "-q", "-B", "feat", "origin/feat")
        sh(o, "git", "merge", "-q", "-m", "sync main", "origin/main")
        for old, new in moves:
            if new is None:
                sh(o, "git", "rm", "-q", old)
            else:
                sh(o, "git", "mv", old, new)
        drops = [f"Drops-lines: {old} -- the test removes it" for old, new in moves if new is None]
        if drops:  # a removal of work main holds names its reason in the last paragraph (decision silent-undo-check-design)
            sh(o, "git", "commit", "-qm", "pr: delete", "-m", "\n".join(drops))
        else:
            sh(o, "git", "commit", "-qm", "pr: move")
        sh(o, "git", "push", "-q", "origin", "feat")

    def test_a_rename_out_of_output_styles_flags_the_old_path(self):  # F1: --name-only names the new path only
        self.pr_renames([("output-styles/x.md", "docs/x.md")])
        rc, out = self.run_merge("7", "--confirm")
        self.assert_flagged(rc, out, "output-styles/x.md")  # docs/x.md is no rule file

    def test_a_rename_into_claude_md_flags_the_new_path(self):
        self.pr_renames([("docs/y.md", "CLAUDE.md")])
        rc, out = self.run_merge("7", "--confirm")
        self.assert_flagged(rc, out, "CLAUDE.md")  # docs/y.md is no rule file

    def test_a_rename_away_from_claude_md_flags_the_old_path(self):  # F1: a moved CLAUDE.md
        self.pr_renames([("CLAUDE.md", "docs/c.md")])
        rc, out = self.run_merge("7", "--confirm")
        self.assert_flagged(rc, out, "CLAUDE.md")

    def unreadable(self, fail):
        """Patch merge.sh so the PR-paths read fails: `fail(args)` returns (rc, text) or raises. -> the list of args it saw.
        Only the `--name-only` diff with a `...` range and no pathspec is the PR-paths read (merge.py, the rule-file check's read). The head-config read is
        `--name-status`, and the section read (section_clash, `-- tests/guard`) is scoped, so both run for real."""
        real_sh, seen = merge.sh, []
        def stub(args, cwd=None, input=None, env=None, stdout_only=False, **kw):  # kw: other sh calls of the run pass more keywords (boot_stamp passes timeout on macOS); the real sh takes them
            if "diff" in args and "--name-only" in args and "--" not in args and any("..." in a for a in args):
                seen.append(args)
                return fail(args)
            return real_sh(args, cwd=cwd, input=input, env=env, stdout_only=stdout_only, **kw)
        patch = unittest.mock.patch.object(merge, "sh", stub)
        patch.start(); self.addCleanup(patch.stop)
        return seen

    def assert_check_could_not_run(self, rc, out, seen):
        """The merge landed (rc 0, merged, lock free) and one line after the merged-as line says the check could not run."""
        self.assertTrue(seen, "the PR-paths read never ran, so the stub did nothing")
        self.assertEqual(rc, 0, out)
        self.assertTrue(getattr(self.host, "merged", False), out)
        self.assertFalse(self.lock_ref(), out)
        self.assertEqual(self.flags(out), [], out)  # an unread diff names no file
        lines = out.splitlines()
        said = [i for i, l in enumerate(lines) if l.startswith("merge: #7 ") and "the rule-file check could not run" in l]
        merged_at = [i for i, l in enumerate(lines) if l.startswith("merge: #7 merged as ")]
        self.assertEqual((len(said), len(merged_at)), (1, 1), out)
        self.assertGreater(said[0], merged_at[0], out)

    def test_a_timeout_on_the_changed_paths_read_still_merges_and_says_the_check_could_not_run(self):  # F2
        self.pr_writes({"CLAUDE.md": "rules\n"})
        def slow(args):
            raise subprocess.TimeoutExpired(args, 1)
        seen = self.unreadable(slow)
        rc, out = self.run_merge("7", "--confirm")
        self.assert_check_could_not_run(rc, out, seen)

    def test_a_failed_changed_paths_read_still_merges_and_says_the_check_could_not_run(self):
        self.pr_writes({"CLAUDE.md": "rules\n"})
        seen = self.unreadable(lambda args: (128, "fatal: bad revision"))
        rc, out = self.run_merge("7", "--confirm")
        self.assert_check_could_not_run(rc, out, seen)

    def test_a_non_ascii_name_under_output_styles_is_flagged_with_its_real_name(self):  # git quotes it: "output-styles/caf\303\251.md"
        self.pr_writes({"output-styles/café.md": "a\n"})
        rc, out = self.run_merge("7", "--confirm")
        self.assert_flagged(rc, out, "output-styles/café.md")

    @windows_slice
    def test_a_name_outside_cp1252_on_a_piped_stdout_still_flags_and_runs_every_step_after_the_merge(self):  # N1: say() raises after the merge landed
        cfg = dict(CONFIG, merge=dict(CONFIG["merge"], afterMerge=["echo ran > after.txt"]))
        sh(self.other, "git", "checkout", "-q", "main"); put(os.path.join(self.other, ".github/stamp.json"), json.dumps(cfg))
        sh(self.other, "git", "commit", "-qam", "cfg"); sh(self.other, "git", "push", "-q", "origin", "main")
        sh(self.co, "git", "pull", "-q", "--ff-only")
        head_takes_base(self)
        self.pr_writes({"output-styles/日本.md": "a\n"})  # not in cp1252, unlike café
        pipe = PipeOut()
        try:
            rc, out = self.run_merge("7", "--confirm", stdout=pipe)
        except UnicodeEncodeError as e:
            self.fail(f"the run died with a traceback after the merge landed: {e}")
        self.assertEqual(rc, 0, out)
        self.assertTrue(getattr(self.host, "merged", False), out)
        flags = self.flags(out)
        self.assertEqual(len(flags), 1, out)  # one line, in any escaped form: only that it names the file
        self.assertTrue("output-styles/" in flags[0] and ".md" in flags[0], out)
        self.assertIn("日本".encode("utf-8"), pipe.buffer.getvalue(), "the name reaches the pipe as real UTF-8, not a backslash escape (decision one-utf8-stream-function)")
        self.assertEqual(sh(self.co, "git", "rev-parse", "main"), sh(self.co, "git", "rev-parse", "origin/main"), out)  # ff_main ran
        self.assertTrue(os.path.exists(os.path.join(self.co, "after.txt")), out)  # afterMerge ran
        self.assertNotIn("refs/heads/feat", self.refs(), out)  # cut_branch ran
        self.assertFalse(self.lock_ref(), out)

    def test_a_lower_case_root_claude_md_is_flagged(self):  # Windows loads claude.md as CLAUDE.md
        self.pr_writes({"claude.md": "rules\n", "docs/claude.md": "x\n"})
        rc, out = self.run_merge("7", "--confirm")
        self.assert_flagged(rc, out, "claude.md")  # docs/claude.md is no rule file

    def test_the_other_rule_file_paths_match_without_case_too(self):
        self.pr_writes({".Claude/claude.md": "rules\n", "Output-Styles/A.md": "a\n", "notes/Output-Styles/b.md": "b\n"})
        rc, out = self.run_merge("7", "--confirm")
        self.assert_flagged(rc, out, ".Claude/claude.md", "Output-Styles/A.md")

    PAGE_PATH = "skills/waiting-page/page.html"
    # Decision page-stale-publish: each repo's page writer republishes its own page. The merging session republishes only its
    # own repo's page, and only when it is that writer. The line is pinned word for word.
    PAGE_LINE = ('merge: #7 changes skills/waiting-page/page.html: each repo\'s page writer republishes its own waiting page. '
                 'If this session is that writer, republish only this repo\'s page now (skill waiting-page, "Update a repo\'s pages"), '
                 'and put "republished: <pages>" or a reason in the report.')

    def page_flags(self, out):
        """The republish lines of the waiting page: the line that names page.html and says it changed. The UNKNOWN line names page.html
        too, but it says UNKNOWN, so it is no republish line."""
        return [l for l in out.splitlines() if "changes skills/waiting-page/page.html:" in l]

    def page_unknowns(self, out):
        """The UNKNOWN lines of the waiting page: a read that could not run, named by its file."""
        return [l for l in out.splitlines() if l.startswith("merge: #7 ") and "UNKNOWN:" in l and "page.html" in l]

    def test_a_merged_pr_that_changes_the_page_prints_one_republish_line_after_the_merged_as_line(self):
        self.pr_writes({self.PAGE_PATH: "<!doctype html>\n"})
        rc, out = self.run_merge("7", "--confirm")
        self.assert_flagged(rc, out)  # the merge landed; page.html is no rule file, so no rule-file line
        self.assertEqual(self.page_flags(out), [self.PAGE_LINE], "the republish line is missing, doubled or worded otherwise\n" + out)
        self.assertEqual(self.page_unknowns(out), [], "the diff was readable, so no UNKNOWN line\n" + out)
        lines = out.splitlines()
        merged_at = [i for i, l in enumerate(lines) if l.startswith("merge: #7 merged as ")]
        self.assertGreater(lines.index(self.PAGE_LINE), merged_at[0], "the republish line came before the merged-as line\n" + out)

    def test_a_pr_that_changes_only_other_files_of_the_page_skill_prints_no_line_for_the_page(self):
        self.pr_writes({"skills/waiting-page/SKILL.md": "# waiting page\n", "docs/notes.md": "x\n"})
        rc, out = self.run_merge("7", "--confirm")
        self.assert_flagged(rc, out)  # the merge landed first, so the absence below is a read that ran and found no page.html
        self.assertEqual(self.page_flags(out), [], "a diff without page.html printed a republish line\n" + out)
        self.assertEqual(self.page_unknowns(out), [], "a diff that was read printed an UNKNOWN line for page.html\n" + out)

    def test_an_unreadable_changed_paths_list_prints_an_unknown_line_for_the_page(self):
        self.pr_writes({self.PAGE_PATH: "<!doctype html>\n"})
        seen = self.unreadable(lambda args: (128, "fatal: bad revision"))
        rc, out = self.run_merge("7", "--confirm")
        self.assert_check_could_not_run(rc, out, seen)  # the merge landed; the rule-file line for the unread diff is the existing one
        self.assertEqual(self.page_flags(out), [], "an unread diff printed a republish line for a file it never read\n" + out)
        unknown = self.page_unknowns(out)
        self.assertEqual(len(unknown), 1, "an unread diff must print one UNKNOWN line that names page.html\n" + out)
        lines = out.splitlines()
        merged_at = [i for i, l in enumerate(lines) if l.startswith("merge: #7 merged as ")]
        self.assertGreater(lines.index(unknown[0]), merged_at[0], "the UNKNOWN line came before the merged-as line\n" + out)

    def test_a_near_miss_of_the_page_path_prints_no_line_for_the_page(self):
        self.pr_writes({"other/page.html": "x\n", "skills/waiting-page/page.html.bak": "x\n",
                        "skills/waiting-page/page.htm": "x\n", "CLAUDE.md": "rules\n"})
        rc, out = self.run_merge("7", "--confirm")
        self.assert_flagged(rc, out, "CLAUDE.md")  # the control: the same diff was read, and its rule file is flagged
        self.assertEqual(self.page_flags(out), [], "a near-miss path printed a republish line\n" + out)
        self.assertEqual(self.page_unknowns(out), [], "a near-miss path printed an UNKNOWN line for page.html\n" + out)

    def test_a_pr_that_renames_the_page_away_still_prints_the_republish_line(self):
        self.pr_renames([(self.PAGE_PATH, "docs/old-page.md")])  # --no-renames lists the old path as a removal, so the line still prints
        rc, out = self.run_merge("7", "--confirm")
        self.assert_flagged(rc, out)  # the merge landed; neither path is a rule file
        self.assertEqual(self.page_flags(out), [self.PAGE_LINE], "a rename away from page.html printed no republish line\n" + out)

    def test_a_pr_that_deletes_the_page_still_prints_the_republish_line(self):
        self.pr_renames([(self.PAGE_PATH, None)])
        rc, out = self.run_merge("7", "--confirm")
        self.assert_flagged(rc, out)  # the merge landed; no rule file moved
        self.assertEqual(self.page_flags(out), [self.PAGE_LINE], "a deletion of page.html printed no republish line\n" + out)

SCOPE_SCRIPT = os.path.join(HERE, "..", ".github", "scripts", "ci-scope.sh")  # the real script: the one home of which jobs read which paths
GUARD_INPUTS = os.path.join(HERE, "..", ".github", "guard-inputs.txt")  # the real list ci-scope.sh reads for windows_guard; an empty or missing list turns it on
GUARD_SET = os.path.join(HERE, "..", "hooks", "guard-set.txt")  # the real list ci-scope.sh's guard arm reads; an empty or missing list turns every flag on
def scope_line(name):
    """The words of ci-scope.sh's `NAME="..."` line (JOBS, LINTS, ALL). A fixture that fakes the script's flags takes its names here, so it cannot drift from the script."""
    with open(SCOPE_SCRIPT, encoding="utf-8") as f:
        m = re.search(r'^%s="([^"]*)"' % name, f.read(), re.M)
    return m.group(1) if m else ""

CHECKS_YML = ("name: checks\non: pull_request\njobs:\n"  # `checks` comes last: a test that appends steps puts them in `checks`, the last job
             "  checks-merge-install:\n    runs-on: ubuntu-latest\n    steps:\n"
             "      - name: Merge install suite\n        run: python3 hooks/x.py\n"
             "  checks-hooks:\n    runs-on: ubuntu-latest\n    steps:\n"
             "      - name: Hooks suite\n        run: python3 hooks/x.py\n"
             "  checks-rest:\n    runs-on: ubuntu-latest\n    steps:\n"
             "      - name: Rest suite\n        run: python3 hooks/x.py\n"
             "  checks:\n    runs-on: ubuntu-latest\n    steps:\n"
             "      - name: Record slug check\n        run: python3 lint/check_slugs.py\n"
             "      - name: Guide reader suite\n        run: python3 hooks/test_reads_guide.py\n")
SLUG_LINT = '''import collections, os, re, sys
seen = collections.defaultdict(list)
for d, _, names in os.walk("docs"):
    for n in names:
        if n.endswith(".md"):
            m = re.search(r"^slug: (.+)$", open(os.path.join(d, n), encoding="utf-8").read(), re.M)
            if m:
                seen[m.group(1)].append(n)
bad = {k: v for k, v in seen.items() if len(v) > 1}
print(bad or "ok")
sys.exit(1 if bad else 0)
'''
DOC_SUITE = '''import os, sys
path = os.path.join("docs", "guide.md")  # a checks suite that reads one tracked doc, named in no list
sys.exit(1 if os.path.exists(path) and "BROKEN" in open(path, encoding="utf-8").read() else 0)
'''

class ScopedRepo:
    """The fixture for a repo whose CI is the real ci-scope.sh and a checks workflow. scoped() puts them on main, and feat then holds
    main's tip. on() commits a file set to a branch. SmallBaseMove and ExpressPath both use these: neither copies them."""

    def scoped(self, workflow=CHECKS_YML, scope=True, name="checks.yml"):
        """Main and feat both gain the CI files, the workflow under the file name `name`; feat then holds main's tip."""
        o = self.other
        sh(o, "git", "fetch", "-q", "origin"); sh(o, "git", "checkout", "-q", "-B", "main", "origin/main")
        if scope:
            with open(SCOPE_SCRIPT, encoding="utf-8") as f:
                put_lf(os.path.join(o, ".github/scripts/ci-scope.sh"), f.read())
            with open(GUARD_INPUTS, encoding="utf-8") as f:
                put_lf(os.path.join(o, ".github/guard-inputs.txt"), f.read())
        put(os.path.join(o, ".github/workflows", name), workflow)
        put(os.path.join(o, "landed-dirs.txt"), "hooks\n")
        if os.path.isfile(GUARD_SET):  # the list ci-scope.sh's guard arm reads; without it every flag is on
            with open(GUARD_SET, encoding="utf-8") as f:
                put_lf(os.path.join(o, "hooks/guard-set.txt"), f.read())
        put(os.path.join(o, "lint/check_slugs.py"), SLUG_LINT)
        put(os.path.join(o, "hooks/test_reads_guide.py"), DOC_SUITE)
        put(os.path.join(o, "hooks/x.py"), "X = 1\n")
        put(os.path.join(o, "docs/shared.md"), "one\ntwo\nthree\nfour\nfive\n")
        sh(o, "git", "add", "-A"); sh(o, "git", "commit", "-qm", "ci files"); sh(o, "git", "push", "-q", "origin", "main")
        sh(o, "git", "checkout", "-q", "-B", "feat", "origin/feat"); sh(o, "git", "merge", "-q", "--no-edit", "main"); sh(o, "git", "push", "-q", "origin", "feat")

    def on(self, branch, files, start=None):
        """Commit `files` to `branch` and push it. The branch is made from origin/`start` when given, else from origin/`branch`: a new branch needs `start`."""
        o = self.other
        sh(o, "git", "fetch", "-q", "origin"); sh(o, "git", "checkout", "-q", "-B", branch, f"origin/{start or branch}")
        for path, text in files.items():
            (put_lf if path.endswith(".sh") else put)(os.path.join(o, path), text)  # bash reads a CRLF script as a bad option on Windows
        sh(o, "git", "add", "-A"); sh(o, "git", "commit", "-qm", f"{branch} moves"); sh(o, "git", "push", "-q", "origin", branch)

    def scope_run(self, branch="feat", head_ref="", base=False):
        """Run a ci-scope.sh against `branch` as the express check runs it: EVENT, BASE_SHA, HEAD_REF and GITHUB_OUTPUT set, in the other
        checkout at branch. base=True runs origin/main's copy, the one the classifier reads; base=False runs the copy at branch.
        -> (exit code, {flag: value}). This is the fixture's own proof, read before any case relies on it."""
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "--detach", f"origin/{branch}")
        script = os.path.join(o, ".github/scripts/ci-scope.sh")
        if base:
            script = os.path.join(self.t, "base-ci-scope.sh")
            put_lf(script, sh(o, "git", "show", "origin/main:.github/scripts/ci-scope.sh") + "\n")
        out_file = os.path.join(self.t, "scope.out")
        if os.path.exists(out_file):
            os.remove(out_file)
        env = {k: v for k, v in os.environ.items() if not k.startswith("GITHUB_")}
        env.update(EVENT="pull_request", BASE_SHA=sh(o, "git", "rev-parse", "origin/main"), HEAD_REF=head_ref, GITHUB_OUTPUT=out_file)
        r = subprocess.run([merge.resolve_program("bash", env), script], cwd=o, env=env, capture_output=True, text=True, timeout=120)
        flags = {}
        if os.path.exists(out_file):
            with open(out_file, encoding="utf-8") as f:
                flags = dict(l.strip().split("=", 1) for l in f if "=" in l)
        return r.returncode, flags

    @staticmethod
    def turned_on(flags):
        """The job and suite flags that are on, counted by merge.flags_on. mutation_report is set only for a batch branch, and pr_full
        is inverse (true means a full run, so it reads on for every normal PR): both are skipped."""
        return merge.flags_on(flags, "mutation_report", "pr_full")

    @staticmethod
    def lints_on(flags):
        """The lint_* flags that are on."""
        return sorted(k for k, v in flags.items() if k.startswith("lint_") and v != "false")

class SmallBaseMove(ScopedRepo, Env):
    """The base-move cases under the per-lane merge (act 4, owner 09:48 CST Nov 12): a conflicting base is refused, a merge-tree read that
    cannot run before the claim is unknown, and a merge-tree read that cannot run after the claim push stops unknown and keeps the claim. The
    small-move suite run is removed, so the cases that pinned it are retired; their table is in the commit message."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.run_dir = _test_temp.run_folder()  # test-temp-standard: the plain repos below are made in this run's folder
        cls.addClassCleanup(shutil.rmtree, cls.run_dir, True)

    def batch_repo(self):
        """A plain repo: main at a base commit, and branch n with one commit, the batch head. -> (repo, the batch head's sha)."""
        repo = tempfile.mkdtemp(dir=self.run_dir)
        sh(repo, "git", "init", "-q")
        sh(repo, "git", "checkout", "-q", "-B", "main")
        put(os.path.join(repo, "base.txt"), "base\n"); sh(repo, "git", "add", "-A"); sh(repo, "git", "commit", "-qm", "base")
        sh(repo, "git", "checkout", "-q", "-b", "n"); put(os.path.join(repo, "n.txt"), "N\n")
        sh(repo, "git", "add", "-A"); sh(repo, "git", "commit", "-qm", "N head")
        return repo, sh(repo, "git", "rev-parse", "HEAD")

    def refused(self):
        self.host.merged = False
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 1, out)
        self.assertIn("does not hold origin/main", out)
        self.assertIn("Merge main into the branch", out)
        self.assertFalse(self.host.merged, out)
        return out

    def test_a_conflicting_main_move_is_refused(self):
        self.scoped()
        self.on("feat", {"docs/shared.md": "one\nfeat\n"})
        self.on("main", {"docs/shared.md": "one\nmain\n"})
        self.refused()

    def test_an_unreadable_merge_tree_before_the_claim_is_unknown_and_claims_nothing(self):
        """Re-point of the unreadable merge base (decision merge-needs-current-base, the per-lane read): the head is read against main's tip
        with merge-tree, and a read that cannot run before the claim is unknown, with nothing pushed."""
        self.scoped()
        self.on("main", {"docs/guide.md": "# Guide\n"})  # main moved: the head lacks its tip, so the merge is read against it
        before = self.refs()
        self.merge_tree_faults((128, "fatal: unreadable"))
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 1, out)
        self.assertRegex(out.lower(), r"unknown", "the stop does not say the result is unknown")
        self.assertEqual(self.refs(), before, "something was pushed for a read that could not run")
        self.assertFalse(getattr(self.host, "merged", False), "the PUT was made")

    def test_a_merge_tree_after_the_claim_push_that_cannot_run_stops_unknown_and_keeps_the_claim(self):
        """Re-point of the base reads the small-move proof made after its claim: a merge of the base that fails, the merge base, the worktree
        HEAD, the trees of main's commits. The per-lane merge reads the head against main's tip with merge-tree after the claim, so each way
        that read can fail is one subtest: the stop is unknown, the claim stays, and nothing is merged."""
        faults = (("exit 128", (128, "fatal: unreadable")),
                  ("exit 1 with no CONFLICT line", (1, "")),  # a failed merge that names no conflict is unknown, not a refusal (the old merge-that-fails case)
                  ("OSError", OSError(5, "Input/output error")),
                  ("timeout", subprocess.TimeoutExpired(["git", "merge-tree"], 30)),
                  ("any other error, RuntimeError", RuntimeError("boom")))  # the old any-error-after-the-push case, which the wait used to carry
        for name, fault in faults:
            with self.subTest(read=name):
                self.setUp()
                self.scoped()
                self.on("main", {"docs/guide.md": "# Guide\n"})  # main moved: the head lacks its tip, so the merge is read against it
                claimed = []
                self.host.on_claim = lambda: claimed.append(self.head())
                self.merge_tree_faults(fault, after_claim=True)
                with tempfiles_in_run_folder():
                    rc, out = self.run_merge("7", "--confirm")
                assert_unknown_stop_keeps_the_claim(self, rc, out, claimed[0] if claimed else None)
                self.assertNotIn("Traceback", out)
                self.assertEqual(self.worktrees(), 1, "a worktree was left after the stop")
                self.assertFalse(getattr(self.host, "merged", False), "the PUT was made")

    def test_a_real_conflict_with_the_base_is_still_a_refusal(self):
        """Main and the batch both change the records page. Re-point of the small-move call: the per-lane read is merge-tree of the head
        against main's tip, and it names the conflicted page. A conflict is a result, never unknown."""
        repo, _ = self.batch_repo()
        page = os.path.join(*merge.RECORDS_PAGE.split("/"))
        sh(repo, "git", "checkout", "-q", "main"); put(os.path.join(repo, page), "main\n")
        sh(repo, "git", "add", "-A"); sh(repo, "git", "commit", "-qm", "main page")
        sh(repo, "git", "checkout", "-q", "n"); put(os.path.join(repo, page), "batch\n")
        sh(repo, "git", "add", "-A"); sh(repo, "git", "commit", "-qm", "batch page")
        n_head = sh(repo, "git", "rev-parse", "HEAD")
        state, _, files = merge.merge_tree(repo, "main", n_head)
        self.assertEqual(state, "conflict", (state, files))
        self.assertIn(merge.RECORDS_PAGE, files)

class PerLaneMerge(Env):
    """Per-lane merge (rule M3): a head that is green on its own base and merges cleanly with main's tip merges. No small-move suite run,
    and no CI wait under the lock: confirm merges only a head that is already green. Each case names its cause in its first assert."""

    FIRST = "---\nid: D-001\nslug: first\ntitle: First\n---\nbody\n"  # the seed's docs/decisions/first.md

    def push_on(self, branch, text, msg):
        """Commit `text` to docs/decisions/first.md on `branch` from the second clone, and push it."""
        sh(self.other, "git", "fetch", "-q", "origin")
        sh(self.other, "git", "checkout", "-q", "-B", branch, f"origin/{branch}")
        put(os.path.join(self.other, "docs/decisions/first.md"), text)
        sh(self.other, "git", "add", "-A"); sh(self.other, "git", "commit", "-q", "-m", msg)
        sh(self.other, "git", "push", "-q", "origin", branch)

    def feat_edits_the_title(self):
        self.push_on("feat", self.FIRST.replace("title: First", "title: Feat"), "feat: title")

    def main_edits_the_body(self):
        self.push_on("main", self.FIRST.replace("body\n", "body on main\n"), "main: body")

    def test_a_green_head_behind_main_by_a_clean_merge_of_a_shared_path_merges_with_no_wait(self):
        put_base_config(self, complete_config())  # first: head_takes_base then brings the config into feat, which the head edit builds on
        self.feat_edits_the_title()  # the head changes first.md's title
        self.main_edits_the_body()  # main changes first.md's body: a shared path, two hunks, a clean merge
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)  # scope first: the merge landed
        self.assertIn("merged as", out)
        self.assertEqual(self.host.waits, [], "the head or its claim was waited on under the lock: %s" % (self.host.waits,))

    def test_a_green_head_behind_main_by_a_move_in_other_paths_merges_with_no_wait(self):
        put_base_config(self, complete_config())  # the base's config is complete, so no defaults notice precedes the stop line
        self.main_moves()  # main gains elsewhere.txt, a path no lane touches
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)  # scope first: the merge landed
        self.assertIn("merged as", out)
        self.assertEqual(self.host.waits, [], "the head or its claim was waited on under the lock: %s" % (self.host.waits,))

    def test_a_conflicting_head_is_refused_and_nothing_is_claimed_or_merged(self):
        self.feat_edits_the_title()
        self.push_on("main", self.FIRST.replace("title: First", "title: Main"), "main: title")  # the same line: the head will not merge
        before = self.refs()
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 1, out)
        self.assertNotIn("merged as", out)
        self.assertEqual(self.refs(), before)  # no claim push, no merge
        self.assertFalse(getattr(self.host, "merged", False))

    def test_a_head_that_is_not_green_is_refused_before_any_wait_and_nothing_is_claimed(self):
        self.host.state = "pending: checks: running"  # the head's checks have not reported: confirm refuses it, with no wait
        self.host.checks = (None, "a required check is pending")
        before = self.refs()
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.host.waits, [], "the head was waited on under the lock: %s" % (self.host.waits,))
        self.assertEqual(self.refs(), before)  # no claim push
        self.assertFalse(getattr(self.host, "merged", False))

    def test_batch_build_is_an_unknown_flag(self):
        rc, out, err = self.run_args("--batch-build", "x", "7")
        self.assertIn("unrecognized arguments", err, "--batch-build is still accepted as a flag: rc %s\n%s%s" % (rc, out, err))
        self.assertIn("--batch-build", err)

    def test_batch_drop_is_an_unknown_flag(self):
        rc, out, err = self.run_args("--batch-drop", "x", "7")
        self.assertIn("unrecognized arguments", err, "--batch-drop is still accepted as a flag: rc %s\n%s%s" % (rc, out, err))
        self.assertIn("--batch-drop", err)

    def test_a_draft_with_a_red_head_is_not_marked_ready(self):
        self.host.draft = True
        self.host.state = "red: checks: fail"  # a head that will not merge never goes ready
        self.host.checks = (False, "a check is red: checks: fail")
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(self.host.readies, [], "a draft with a red head was marked ready: %s" % out)

    def test_a_draft_that_will_not_merge_is_not_marked_ready(self):
        self.feat_edits_the_title()
        self.push_on("main", self.FIRST.replace("title: First", "title: Main"), "main: title")  # a conflict: the head will not merge
        self.host.draft = True
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(self.host.readies, [], "a draft that will not merge was marked ready: %s" % out)

    def test_confirm_holds_no_lock_across_a_ci_wait(self):
        """No check wait runs while the merge lock is on origin. A wait under the lock holds the base for the whole check run, which the
        lock's TTL does not cover (decision: the per-lane merge, rule M3). Each wait is checked against the lock ref at its call."""
        held = []
        real_wait = self.host.wait_checks
        def watch(n, sha, d, prior=None):
            if self.lock_ref():
                held.append(sha)
            return real_wait(n, sha, d, prior)
        self.host.wait_checks = watch
        rc, out = self.run_merge("7", "--confirm")  # a green head with a pending record: the claim is pushed, then the merge
        self.assertEqual(held, [], "a check wait ran while the merge lock was held: %s" % held)
        self.assertEqual(self.host.waits, [], "the head or its claim was waited on under the lock: %s" % (self.host.waits,))
        self.assertEqual(rc, 0, out)

    def test_a_confirm_that_merges_runs_the_safe_sweep_once_on_the_checkout_after_the_merged_as_line(self):
        put_base_config(self, complete_config())  # the base's config is complete, so no defaults notice precedes the stop line
        self.main_moves()  # main gains elsewhere.txt, a path no lane touches
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)  # scope first: the merge landed
        self.assertIn("merge: #7 merged as ", out)
        self.assertEqual(len(self.sweep_runs), 1, "the sweep ran %d times after the merge, want once: %s" % (len(self.sweep_runs), out))
        run = self.sweep_runs[0]
        self.assertEqual(os.path.realpath(run["root"]), os.path.realpath(self.co), "the sweep ran on %s, not on the checkout" % run["root"])
        self.assertIs(run["confirm"], True, "the sweep after the merge did not reap: confirm is %r" % (run["confirm"],))  # the args the lane lint's floor sweep takes (test_lane_lint.py)
        self.assertIs(run["attended"], False, "the sweep after the merge ran attended, which skips the merged and idle keeps")
        self.assertIsNotNone(run["stdout_at"], "the sweep did not run in this process, so its place in the output is unknown")
        self.assertGreater(run["stdout_at"], out.index("merge: #7 merged as "), "the sweep ran before the merged-as line was printed: " + out)

    def test_a_confirm_refused_on_a_conflict_runs_no_sweep(self):  # control: a refused merge has nothing to sweep for
        self.feat_edits_the_title()
        self.push_on("main", self.FIRST.replace("title: First", "title: Main"), "main: title")  # the same line: the head will not merge
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 1, out)  # scope first: the merge was refused
        self.assertNotIn("merged as", out)
        self.assertEqual(self.sweep_runs, [], "a refused merge ran the sweep %d times: %s" % (len(self.sweep_runs), out))

    def test_a_confirm_on_a_draft_runs_no_sweep(self):  # control: the draft step marks ready and never merges
        put_base_config(self, complete_config())
        self.host.draft = True
        rc, out = self.run_merge("7", "--confirm")
        self.assertIn("No pull request was merged.", out, "scope first: the draft step did not run, so this control proves nothing: " + out)
        self.assertFalse(getattr(self.host, "merged", False), "scope first: the draft step merged the pull request: " + out)
        self.assertEqual(self.sweep_runs, [], "the draft step ran the sweep %d times: %s" % (len(self.sweep_runs), out))

    def test_the_safe_sweep_runs_after_the_merge_lock_on_main_is_released(self):
        put_base_config(self, complete_config())
        self.main_moves()  # main gains elsewhere.txt, a path no lane touches
        self.sweep_look = lambda: self.lock.read("main")  # read inside the sweep call: the lock ref as the sweep finds it
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)  # scope first: the merge landed
        self.assertIn("merge: #7 merged as ", out)
        self.assertEqual(len(self.sweep_runs), 1, "the sweep ran %d times after the merge, want once: %s" % (len(self.sweep_runs), out))
        look = self.sweep_runs[0]["look"]
        self.assertNotIsInstance(look, Exception, "the lock read inside the sweep failed: %r" % (look,))
        self.assertTrue(look is None or look[1] <= self.now,
                        "the sweep ran while the merge lock on main was held, until %r: %s" % (look[1] if look else None, out))

    def test_a_safe_sweep_that_raises_leaves_a_landed_merge_exit_zero_with_one_line(self):
        put_base_config(self, complete_config())
        self.main_moves()
        self.sweep_mock.side_effect = RuntimeError("the sweep broke")
        try:
            rc, out = self.run_merge("7", "--confirm", stderr=io.StringIO())
        except RuntimeError as e:  # the error left the merge command: a named failure, not an error
            self.fail("a raising sweep escaped run_safe_sweep and the merge command: %s" % e)
        self.assertIn("merge: #7 merged as ", out)  # scope first: the merge landed
        self.assertEqual(self.sweep_mock.call_count, 1, "scope first: the sweep did not run once after the merge: " + out)
        self.assertEqual(rc, 0, "a sweep that raised changed the exit of a landed merge to %d: %s" % (rc, out))
        lines = [line for line in out.splitlines() if line.startswith("merge: the safe sweep")]
        self.assertEqual(len(lines), 1, "the sweep's failure printed %d lines, want one: %s" % (len(lines), out))
        self.assertIn("RuntimeError: the sweep broke", lines[0])
        self.assertNotIn("Traceback", out)

    def test_a_safe_sweep_that_refuses_leaves_a_landed_merge_exit_zero_with_one_line(self):
        put_base_config(self, complete_config())
        self.main_moves()

        def refuse(root, confirm, restore_log_path, mode="full", attended=False, own_lock_rule=True):
            return {"root": root, "refused": "no-default-base"}  # a refusal names its reason; it runs nothing

        self.sweep_mock.side_effect = refuse
        rc, out = self.run_merge("7", "--confirm", stderr=io.StringIO())
        self.assertIn("merge: #7 merged as ", out)  # scope first: the merge landed
        self.assertEqual(self.sweep_mock.call_count, 1, "scope first: the sweep did not run once after the merge: " + out)
        self.assertEqual(rc, 0, "a sweep that refused changed the exit of a landed merge to %d: %s" % (rc, out))
        lines = [line for line in out.splitlines() if line.startswith("merge: the safe sweep")]
        self.assertEqual(len(lines), 1, "the sweep's refusal printed %d lines, want one: %s" % (len(lines), out))
        self.assertIn("refused: no-default-base", lines[0])


class CutBranch(Env):
    def local_branch(self, extra):
        sh(self.co, "git", "fetch", "-q", "origin")
        sh(self.co, "git", "branch", "feat", "origin/feat")
        if extra:
            sh(self.co, "git", "checkout", "-q", "feat")
            put(os.path.join(self.co, "local-only.txt"), "x")
            sh(self.co, "git", "add", "-A"); sh(self.co, "git", "commit", "-q", "-m", "local only")
            sh(self.co, "git", "checkout", "-q", "main")
        return self.head()

    def cut(self, merged):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            merge.cut_branch(self.co, "feat", merged)
        return out.getvalue()

    def exists(self):
        return subprocess.run(["git", "-C", self.co, "rev-parse", "-q", "--verify", "refs/heads/feat"], capture_output=True).returncode == 0

    def test_local_branch_inside_the_merged_head_is_deleted(self):
        out = self.cut(self.local_branch(False))
        self.assertIn("feat here: deleted", out)
        self.assertFalse(self.exists())
        self.assertNotIn("refs/heads/feat", self.refs())

    def test_a_gone_remote_ref_counts_as_deleted(self):
        # A delete that says the remote ref is gone prints "already deleted". So does a delete that fails with another text while origin lacks
        # the branch: a race lost to another run, so origin is the one read that tells. The control: the same failure while origin still has
        # the branch prints "not deleted" with the failure's text. Each row starts from fresh clones, so one row's delete is not the next's origin.
        real_git, gone_text = merge.git, "unable to delete: the connection reset"
        rows = (("the delete says the remote ref does not exist, and origin lacks the branch", None, False, "already deleted."),
                ("the delete fails with another text, and origin lacks the branch", gone_text, False, "already deleted."),
                ("the delete fails with another text, and origin still has the branch", gone_text, True, "not deleted: " + gone_text))
        for i, (name, failure, origin_has, want) in enumerate(rows):
            with self.subTest(delete=name):
                if i:
                    self.new_repos()
                self.local_branch(False)
                if not origin_has:
                    sh(self.co, "git", "push", "-q", "origin", "--delete", "feat")
                def git(cwd, *args, **kwargs):  # only the delete's push is stood in: the reads of origin stay real
                    if failure and args == ("push", "-q", "origin", "--delete", "feat"):
                        return 1, failure
                    return real_git(cwd, *args, **kwargs)
                with unittest.mock.patch.object(merge, "git", git):
                    out = self.cut(self.head())
                self.assertIn("merge: origin/feat: " + want, out.splitlines(), "the delete's line is wrong:\n" + out)

    def test_local_only_commits_keep_the_branch(self):
        out = self.cut(self.local_branch(True))
        self.assertIn("local-only commits", out)
        self.assertTrue(self.exists())

class CutBranchTree(Env):
    """cut_branch when a worktree holds the merged branch. A clean tree whose HEAD is in the merged default branch goes,
    with its folder and its branch. Any other tree stays, with one `merge: feat kept here: ...` line that says why."""

    def setUp(self):
        super().setUp()
        self.wt = os.path.join(self.t, "wt-feat")
        self.old_cwd = os.getcwd()
        self.addCleanup(os.chdir, self.old_cwd)

    def merged_feat(self):
        """Put feat's tip on origin/main, as a merge would, and move the local main onto it. -> the merged sha."""
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", "main", "origin/main")
        sh(o, "git", "merge", "-q", "--no-ff", "-m", "merge feat", "origin/feat")
        sh(o, "git", "push", "-q", "origin", "main")
        sh(self.co, "git", "fetch", "-q", "origin")
        sh(self.co, "git", "merge", "-q", "--ff-only", "origin/main")
        return sh(self.co, "git", "rev-parse", "origin/main")

    def worktree(self):
        """A worktree on local feat, at origin/feat. Returns nothing; the caller edits it."""
        sh(self.co, "git", "branch", "feat", "origin/feat")
        sh(self.co, "git", "worktree", "add", "-q", self.wt, "feat")
        self.assertTrue(tree_listed(self.co, self.wt), "subject: the worktree must exist first")

    def cut(self, merged):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            merge.cut_branch(self.co, "feat", merged)
        return out.getvalue()

    def exists(self):
        return subprocess.run(["git", "-C", self.co, "rev-parse", "-q", "--verify", "refs/heads/feat"], capture_output=True).returncode == 0

    def listed(self):
        return sh(self.co, "git", "worktree", "list")

    def kept_lines(self, out):
        return [l for l in out.splitlines() if l.startswith("merge: feat kept here:")]

    def assertKept(self, out, why):
        lines = self.kept_lines(out)
        self.assertEqual(len(lines), 1, f"one kept line, got: {out!r}")
        self.assertRegex(lines[0], why)
        self.assertTrue(os.path.isdir(self.wt), f"the tree was removed; out: {out!r}")
        self.assertTrue(tree_listed(self.co, self.wt), self.listed())
        self.assertTrue(self.exists(), f"the branch was deleted; out: {out!r}")

    def assert_clean_tree_removed(self, merged):
        self.worktree()
        out = self.cut(merged)
        self.assertFalse(os.path.exists(self.wt), f"the worktree folder is still there; out: {out!r}")
        self.assertFalse(tree_listed(self.co, self.wt), self.listed())
        self.assertFalse(self.exists(), f"the local branch feat was not deleted; out: {out!r}")
        self.assertIn("feat here: deleted", out)

    def test_clean_merged_tree_is_removed_with_its_branch(self):
        self.assert_clean_tree_removed(self.merged_feat())

    def record_at(self, cwd):
        """A live session record whose cwd is CWD, in this case's own config folder. -> the patch that points
        CLAUDE_CONFIG_DIR there."""
        cfg = os.path.join(self.t, "cfg")
        os.makedirs(os.path.join(cfg, "sessions"))
        record = {"pid": os.getpid(), "startedAt": hook_guard._process_start_ms(os.getpid()), "cwd": cwd}
        with open(os.path.join(cfg, "sessions", "gone-record.json"), "w", encoding="utf-8") as handle:
            json.dump(record, handle)
        return unittest.mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": cfg})

    def test_clean_merged_tree_is_removed_beside_a_record_whose_folder_is_gone(self):
        """A session record whose folder was removed stands in no tree (owner, 20:53 CST 11-24, 2026): the clean merged
        tree goes with its branch, as it does with no record at all. The folder's parent stays: a missing parent reads
        unknown (`_folder_is_gone`), so only the leaf is absent here."""
        gone = os.path.join(self.t, "gone-session", "wt")
        os.makedirs(gone)
        os.rmdir(gone)
        self.assertFalse(os.path.exists(gone), "scope: the record's folder must be absent")
        self.assertTrue(os.path.isdir(os.path.dirname(gone)), "scope: the record's parent folder must stay")
        with self.record_at(gone):
            self.assert_clean_tree_removed(self.merged_feat())

    def test_clean_merged_tree_is_kept_beside_a_record_whose_parent_folder_is_gone(self):
        """With the record's parent gone too, the read is unknown, not gone: the tree stays, and its one kept line says
        the read failed. The sibling of the case above."""
        gone = os.path.join(self.t, "gone-session", "wt")
        os.makedirs(gone)
        os.rmdir(gone)
        os.rmdir(os.path.dirname(gone))
        self.assertFalse(os.path.exists(os.path.dirname(gone)), "scope: the record's parent folder must be absent")
        with self.record_at(gone):
            self.worktree()
            out = self.cut(self.merged_feat())
        self.assertKept(out, "a read on it failed")

    def test_clean_merged_tree_is_removed_when_merged_is_the_pr_head(self):
        # Production passes the PR head sha (merge.py `cut_branch(root, branch, sha)`), not origin/main.
        head = sh(self.co, "git", "rev-parse", "origin/feat")
        self.merged_feat()
        self.assert_clean_tree_removed(head)

    def test_dirty_tree_is_kept(self):
        merged = self.merged_feat()
        self.worktree()
        put(os.path.join(self.wt, "scratch.txt"), "an uncommitted edit\n")
        self.assertKept(self.cut(merged), r"feat kept here: .*dirty")

    def test_clean_merged_tree_holding_an_ignored_owner_backup_is_kept_with_its_reason(self):
        """A clean, merged tree that holds the owner's backup under `local/` is KEPT on the merge route. The
        merge reaches the tree through `remove_held_tree`, which asks the sweep's fast path. `local/` is
        git-ignored and outside the throwaway set (decided 12:24 CST Nov 30, 2026), so the one `kept
        here` line names `ignored-kept`. The branch stays too."""
        merged = self.merged_feat()
        self.worktree()
        exclude = os.path.join(self.co, sh(self.co, "git", "rev-parse", "--git-path", "info/exclude"))
        with open(exclude, "a", encoding="utf-8") as handle:
            handle.write("local/\n")
        put(os.path.join(self.wt, "local", "backup.xlsm"), "owner backup\n")
        status = sh(self.wt, "git", "status", "--porcelain", "--ignored")
        self.assertIn("!! local/", status, "scope: the backup must be git-ignored, not untracked")
        self.assertKept(self.cut(merged), r"feat kept here: .*ignored-kept")

    def test_head_with_a_commit_the_default_branch_lacks_is_kept(self):
        merged = self.merged_feat()
        self.worktree()
        put(os.path.join(self.wt, "local-only.txt"), "x\n")
        sh(self.wt, "git", "add", "-A"); sh(self.wt, "git", "commit", "-q", "-m", "local only")
        self.assertKept(self.cut(merged), r"feat kept here: .*(local-only|not in)")

    def test_tree_whose_cwd_is_inside_it_is_kept(self):
        merged = self.merged_feat()
        self.worktree()
        os.chdir(self.wt)
        self.assertKept(self.cut(merged), r"feat kept here: .*(cwd|current directory|working directory)")

    def test_tree_locked_by_a_live_agent_is_kept(self):
        sys.path.insert(0, os.path.join(HERE, "..", "hooks"))  # the process-start read the lock's verdict uses
        sys.path.insert(0, os.path.join(HERE, "..", "janitor"))
        import git_reads
        merged = self.merged_feat()
        self.worktree()
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
        self.addCleanup(lambda: (child.kill(), child.wait()))
        started = git_reads._process_start_ms(child.pid)
        self.assertIsNotNone(started, "could not read the child's start time")
        start = time.strftime("%a %b %d %H:%M:%S %Y", time.gmtime(started / 1000))
        sh(self.co, "git", "worktree", "lock", "--reason", f"claude agent agent-x (pid {child.pid} start {start})", self.wt)
        import sweep  # janitor/sweep.py, the module merge.remove_held_tree imports
        with unittest.mock.patch.object(sweep, "remove_worktree", wraps=sweep.remove_worktree) as remove:
            out = self.cut(merged)
        self.assertFalse(remove.called, f"the sweep removed a tree its own lock rule keeps; out: {out!r}")
        self.assertKept(out, r"feat kept here: .*locked: claude agent agent-x")

# ------------------------------------------------------------------ the branches a merge keeps
HELD = {"batch-map", "map-format-version", "map-skill-move", "claude-p-fetch-key"}  # the branches the repo's own config keeps

def lane_batch(env, *names):
    """Cut each lane off origin/main, push it, then merge every lane into feat with a merge commit, as an integration branch does.
    -> {lane: tip}. Without --no-ff there is no merge commit, so no second parent. Also sets env.tips."""
    o, tips = env.other, {}
    for n in names:
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", n, "origin/main")
        put(os.path.join(o, n.replace("/", "-") + ".txt"), n + "\n")
        sh(o, "git", "add", "-A"); sh(o, "git", "commit", "-q", "-m", f"lane {n}"); sh(o, "git", "push", "-q", "origin", n)
        tips[n] = sh(o, "git", "rev-parse", "HEAD")
    sh(o, "git", "checkout", "-q", "-B", "feat", "origin/feat")
    for n in names:
        sh(o, "git", "merge", "-q", "--no-ff", "-m", f"Merge remote-tracking branch 'origin/{n}' into feat", tips[n])
    sh(o, "git", "push", "-q", "origin", "feat")
    env.tips = tips
    return tips

def tool_sources():
    """(path, text) of merge/merge.py and each merge/merge_*.py: the one list the source scans read (testing/merge_tool_copy.py)."""
    return merge_tool_copy.source_texts(os.path.dirname(HERE))

def raw_tab_strings(source):
    """Source scan through tokenize. -> (line, text) of each string token that holds a raw TAB character. Tokenize reads a string
    whole, so a '#' or a quote inside a string, and a string over several lines, are never taken for code or for a comment."""
    kinds = {tokenize.STRING} | ({tokenize.FSTRING_MIDDLE} if hasattr(tokenize, "FSTRING_MIDDLE") else set())
    return [(tok.start[0], tok.string) for tok in tokenize.generate_tokens(io.StringIO(source).readline)
            if tok.type in kinds and "\t" in tok.string]

class LaneHost(FakeHost):
    """FakeHost that lands the merge as `style` says: merge (a merge commit), squash or rebase. on_merged runs once the merge is on origin."""
    style, on_merged = "merge", None

    def merge(self, n, method, sha):
        if self.style == "merge":
            got = super().merge(n, method, sha)
        else:
            o = self.other
            sh(o, "git", "fetch", "-q", "origin")
            if self.style == "squash":
                sh(o, "git", "checkout", "-q", "-B", "main", "origin/main")
                sh(o, "git", "merge", "-q", "--squash", sha)
                sh(o, "git", "commit", "-q", "-m", f"squash #{n}")
                sh(o, "git", "push", "-q", "origin", "main")
            else:  # rebase: the lane commits are replayed with new ids and the merge commits drop out
                sh(o, "git", "checkout", "-q", "-B", "rebased", sha)
                sh(o, "git", "rebase", "-q", "origin/main")
                sh(o, "git", "push", "-q", "origin", "rebased:main")
            got = sh(o, "git", "rev-parse", "HEAD"), ""
        if self.on_merged:
            self.on_merged()
        return got

class CutLanes(Env):
    """After a merge, the PR's own branch is cut and the batch's lane branches stay on origin. Driven end to end through merge.main,
    so each case reads what the merge leaves on origin."""
    def setUp(self):
        super().setUp()
        self.host = LaneHost(self.co, self.other)

    def go(self):
        return self.run_merge("7", "--confirm")

    def assert_merged(self):
        self.assertIn("id: D-002", self.show("main", "docs/decisions/second.md"))

    def test_a_lane_whose_tip_the_pr_head_merged_is_kept_and_only_the_pr_branch_is_cut(self):
        # The ruling (Nov 12 2026, per-lane merge): the cleanup deletes the PR's own branch only. A branch the PR head merged under its own name is
        # another branch, so it stays on origin, whatever its tip.
        lane_batch(self, "agent/lane1", "lane2")
        rc, out = self.go()
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.head("feat"), "", "the PR's own branch is still on origin: %s" % out)  # scope first: the PR's own branch goes
        self.assertNotEqual(self.head("agent/lane1"), "", "agent/lane1, a branch the PR head merged, was deleted: %s" % out)
        self.assertNotEqual(self.head("lane2"), "", "lane2, a branch the PR head merged, was deleted: %s" % out)

    def merge_of(self, lane):
        """The batch's newest merge commit for `lane`, on the other clone's feat."""
        return sh(self.other, "git", "log", "-1", "--merges", "--format=%H", f"--grep=origin/{lane}' into", "feat")

    def revert_on_batch(self, sha, merge=True, message=None):
        """Revert `sha` on the batch (-m 1 for a merge commit) and push. `message`, when given, replaces git's own revert message. -> the revert commit."""
        o = self.other
        if message is None:
            sh(o, "git", "revert", *(["-m", "1"] if merge else []), "--no-edit", sha)
        else:
            sh(o, "git", "revert", "--no-commit", *(["-m", "1"] if merge else []), sha)
            sh(o, "git", "commit", "-q", "-m", message)
        sh(o, "git", "push", "-q", "origin", "feat")
        return sh(o, "git", "rev-parse", "HEAD")

    def assert_refused_drop(self, rc, out, feat):
        """c110: a batch that drops a lane by a revert of its merge is refused before anything is claimed, pushed or merged."""
        self.assertEqual(rc, 1, out)
        self.assertIn("rebuild the integration branch from main without the lane", out)
        self.assertNotIn("merged as", out)
        self.assertEqual(self.claims("feat"), 0, "the refusal claimed record numbers")
        self.assertEqual(self.head("feat"), feat, "the refusal pushed to the integration branch")
        for b in self.tips:
            self.assertNotEqual(self.head(b), "", f"{b} was deleted")
        self.assertFalse(self.lock_ref())

    def test_a_batch_that_drops_a_lane_by_a_revert_is_refused(self):
        lane_batch(self, "lane1", "lane2")
        feat = self.revert_on_batch(self.merge_of("lane1"))
        rc, out = self.go()
        self.assert_refused_drop(rc, out, feat)

    def test_a_revert_naming_its_merge_mid_line_still_drops_the_lane(self):
        """The revert line does not start its line: `Revert lane1. This reverts commit <sha>.`. A revert of a merge counts wherever the line sits,
        as the batch's dropped-lane read has always counted it, so the lane is dropped and the batch is refused."""
        lane_batch(self, "lane1", "lane2")
        sha = self.merge_of("lane1")
        feat = self.revert_on_batch(sha, message=f"Revert lane1. This reverts commit {sha}.")
        rc, out = self.go()
        self.assert_refused_drop(rc, out, feat)

    def test_a_revert_naming_its_merge_in_a_bullet_still_drops_the_lane(self):
        """The revert line is a bullet: `* This reverts commit <sha>.`. The lane is dropped, as it is for git's own line-start form."""
        lane_batch(self, "lane1", "lane2")
        sha = self.merge_of("lane1")
        feat = self.revert_on_batch(sha, message=f"Revert lane1\n\n* This reverts commit {sha}.\n")
        rc, out = self.go()
        self.assert_refused_drop(rc, out, feat)

    def test_a_revert_naming_its_merge_on_an_indented_line_still_drops_the_lane(self):
        """The revert line is indented: `    This reverts commit <sha>.`. The lane is dropped, as it is for git's own line-start form."""
        lane_batch(self, "lane1", "lane2")
        sha = self.merge_of("lane1")
        feat = self.revert_on_batch(sha, message=f"Revert lane1\n\n    This reverts commit {sha}.\n")
        rc, out = self.go()
        self.assert_refused_drop(rc, out, feat)

    def test_a_revert_naming_its_merge_at_a_line_start_drops_the_lane(self):
        """Control: git's own line-start form, written through the same message argument. Green on the old and the new code."""
        lane_batch(self, "lane1", "lane2")
        sha = self.merge_of("lane1")
        feat = self.revert_on_batch(sha, message=f"Revert lane1\n\nThis reverts commit {sha}.\n")
        rc, out = self.go()
        self.assert_refused_drop(rc, out, feat)

    def test_the_preview_blocks_a_batch_that_drops_a_lane_by_a_revert(self):
        lane_batch(self, "lane1", "lane2")
        self.revert_on_batch(self.merge_of("lane1"))
        rc, out = self.run_merge("7")
        self.assertEqual(rc, 1, out)
        blocked = [l for l in out.splitlines() if l.startswith("BLOCKED:")]
        self.assertEqual(len(blocked), 1, out)
        self.assertIn("revert", blocked[0])

    def test_a_lane_reverted_then_merged_again_at_a_new_tip_is_refused(self):
        lane_batch(self, "lane1", "lane2")
        self.revert_on_batch(self.merge_of("lane1"))
        o = self.other
        sh(o, "git", "checkout", "-q", "-B", "lane1", "origin/lane1")
        put(os.path.join(o, "lane1-fix.txt"), "fix\n")
        sh(o, "git", "add", "-A"); sh(o, "git", "commit", "-q", "-m", "lane lane1 fix"); sh(o, "git", "push", "-q", "origin", "lane1")
        new_tip = sh(o, "git", "rev-parse", "HEAD")
        sh(o, "git", "checkout", "-q", "-B", "feat", "origin/feat")
        sh(o, "git", "merge", "-q", "--no-ff", "-m", "Merge remote-tracking branch 'origin/lane1' into feat", new_tip)
        sh(o, "git", "push", "-q", "origin", "feat")
        self.tips["lane1"] = new_tip
        rc, out = self.go()  # the new merge brings only the fix: the reverted lane commit stays undone, so main would lose its file
        self.assert_refused_drop(rc, out, self.head("feat"))

    def unreadable_lane_log(self):
        """c110: the one git log that reads the batch's merge commits fails. -> the merge's (rc, out)."""
        real = merge.sh
        def broken(args, *a, **k):
            if "log" in args and any("%x01" in a for a in args):
                return 128, "fatal: bad revision"
            return real(args, *a, **k)
        with unittest.mock.patch.object(merge, "sh", broken):
            return self.go()

    def test_a_failed_dropped_lane_read_refuses_and_claims_nothing(self):
        # c110: the check that guards the lane's files fails closed.
        lane_batch(self, "lane1", "lane2")
        feat = self.head("feat")
        rc, out = self.unreadable_lane_log()
        self.assertEqual(rc, 1, out)
        self.assertIn("--undo-check-unknown-ok", out)
        self.assertNotIn("merged as", out)
        self.assertEqual(self.claims("feat"), 0)
        self.assertEqual(self.head("feat"), feat)
        self.assertFalse(self.lock_ref())

    def test_a_failed_dropped_lane_read_names_its_flag_not_the_no_override_line(self):
        # the reason flag lifts this stop, so the line that no override lifts is false here (plan row merge:dropped-lane-unread)
        lane_batch(self, "lane1", "lane2")
        rc, out = self.unreadable_lane_log()
        self.assertEqual(rc, 1, out)
        self.assertIn("--undo-check-unknown-ok", out)
        self.assertNotIn("No override lifts this refusal", out)

    def test_a_dropped_lane_refusal_no_flag_lifts_still_says_no_override(self):
        # a revert that drops a lane is lifted by no flag, so the stop keeps the line (plan row merge:dropped-lane-reverted)
        lane_batch(self, "lane1", "lane2")
        self.revert_on_batch(self.merge_of("lane1"))
        rc, out = self.go()
        self.assertEqual(rc, 1, out)
        self.assertIn("rebuild the integration branch from main without the lane", out)
        self.assertIn("No override lifts this refusal", out)

    def test_a_failed_ancestry_read_in_the_dropped_lane_check_refuses(self):
        # c110: a merge-base failure is a failed read, never "not an ancestor".
        tips = lane_batch(self, "lane1", "lane2")
        import git_reads  # hooks/git_reads.py: the ancestry read merge.py makes goes through its _git
        real = git_reads._git
        def broken(where, *args, **k):
            if "merge-base" in args and tips["lane1"] in args and "origin/main" in args:
                return subprocess.CompletedProcess(args, 128, "", "fatal: simulated")
            return real(where, *args, **k)
        with unittest.mock.patch.object(git_reads, "_git", broken):
            rc, out = self.go()
        self.assertEqual(rc, 1, out)
        self.assertIn("git merge-base failed", out)
        self.assertEqual(self.claims("feat"), 0)

    @contextlib.contextmanager
    def first_lane_log_fails(self):
        """Only the first git log that reads the batch's merge commits fails: the dropped-lane check's read. Later reads answer."""
        real, n = merge.sh, {}
        def first_fails(args, *a, **k):
            if "log" in args and any("%x01" in a for a in args):
                run = len(self.run_texts)  # each run's first read fails, as a run of its own would see it
                n[run] = n.get(run, 0) + 1
                if n[run] == 1:
                    return 128, "fatal: bad revision"
            return real(args, *a, **k)
        with unittest.mock.patch.object(merge, "sh", first_fails):
            yield

    def test_the_reason_flag_lifts_a_failed_dropped_lane_read_and_logs_it(self):
        lane_batch(self, "lane1", "lane2")
        with self.first_lane_log_fails():
            rc, out = self.run_merge("7", "--confirm", "--undo-check-unknown-ok", "octopus read it")
        self.assertEqual(rc, 0, out)
        self.assertIn("dropped-lane check UNKNOWN", out)  # the scope: the check is the one unread
        self.assertIn("--undo-check-unknown-ok, reason: octopus read it", out, "the lift is logged with its flag and reason")
        self.assertNotIn("Owner override", out, "a reason flag Claude types is not an owner override")

    def test_a_failed_dropped_lane_refusal_names_a_reason_flag_not_the_owner(self):
        lane_batch(self, "lane1", "lane2")
        rc, out = self.unreadable_lane_log()
        self.assertEqual(rc, 1, out)
        named = [l for l in out.splitlines() if "--undo-check-unknown-ok" in l]
        self.assertTrue(named, "the refusal names the flag")
        for line in named:
            self.assertNotIn("owner", line, "the refusal does not name the owner as who types the flag")
            self.assertIn("reason flag", line)

    # The local side of a lane: a local branch at a lane tip, and its worktree, go with the lane when the batch took it in.
    def local_branch(self, branch, sha, tree=None):
        """A local branch at `sha`, and a worktree on it at `tree` when given. -> the worktree path, or None."""
        sh(self.co, "git", "fetch", "-q", "origin")
        sh(self.co, "git", "branch", branch, sha)
        if tree is None:
            return None
        sh(self.co, "git", "worktree", "add", "-q", tree, branch)
        return tree

    def has_local(self, branch):
        return subprocess.run(["git", "-C", self.co, "rev-parse", "-q", "--verify", f"refs/heads/{branch}"], capture_output=True).returncode == 0

    def tree_listed(self, path):
        return tree_listed(self.co, path)

    def test_a_dropped_lane_keeps_its_local_branch_and_clean_tree(self):
        tips = lane_batch(self, "lane1", "lane2")
        feat = self.revert_on_batch(self.merge_of("lane1"))  # lane1's merge is reverted on the batch: a dropped lane
        tree = self.local_branch("lane-a", tips["lane1"], os.path.join(self.t, "wt-lane-a"))
        self.assertTrue(self.tree_listed(tree), "subject: the dropped lane's worktree must exist first")
        rc, out = self.go()
        self.assert_refused_drop(rc, out, feat)
        self.assertTrue(os.path.isdir(tree), f"the dropped lane's clean tree was removed; out: {out!r}")
        self.assertTrue(self.tree_listed(tree), out)
        self.assertTrue(self.has_local("lane-a"), f"the dropped lane's local branch was deleted; out: {out!r}")

    def kept_local_lane(self, branch, tip):
        """A local lane branch at `tip`, with a clean worktree on it. -> the worktree path. Both must exist before the merge."""
        tree = self.local_branch(branch, tip, os.path.join(self.t, "wt-" + branch))
        self.assertTrue(self.tree_listed(tree), "subject: the lane's worktree must exist first")
        self.assertTrue(self.has_local(branch), "subject: the local lane branch must exist first")
        return tree

    def test_a_local_lane_branch_is_untouched_when_the_origin_heads_read_fails(self):
        tips = lane_batch(self, "lane1", "lane2")
        tree = self.kept_local_lane("lane-a", tips["lane1"])
        self.assertNotEqual(self.head("lane1"), "", "subject: origin/lane1 must exist, so the remote pass has a head to read")
        real, merged = merge.sh, []
        def failing(args, *a, **k):
            if merged and "ls-remote" in args and "--heads" in args:
                return 128, "fatal: unable to access 'https://github.com/o/r.git/': Could not resolve host: github.com"
            return real(args, *a, **k)
        self.host.on_merged = lambda: merged.append(True)
        with unittest.mock.patch.object(merge, "sh", failing):
            rc, out = self.go()
        self.assertEqual(rc, 0, out)
        self.assert_merged()
        self.assertNotEqual(self.head("lane1"), "", f"origin/lane1 was deleted; out: {out!r}")
        self.assertTrue(self.tree_listed(tree), f"the lane's clean worktree is no longer listed; out: {out!r}")
        self.assertTrue(self.has_local("lane-a"), f"a local lane branch was deleted when the origin heads read failed; out: {out!r}")

    def test_deleteBranch_false_keeps_every_lane(self):
        put_base_config(self, json.dumps(dict(CONFIG, merge=dict(CONFIG["merge"], deleteBranch=False))))
        lane_batch(self, "lane1", "lane2")
        rc, out = self.go()
        self.assertEqual(rc, 0, out)
        self.assertNotIn("merge: lane", out)
        for b in ("lane1", "lane2", "feat"):
            self.assertNotEqual(self.head(b), "")

    def test_a_batch_without_lanes_prints_no_lane_line(self):
        rc, out = self.go()  # feat holds no merge commit
        self.assertEqual(rc, 0, out)
        self.assertNotIn("merge: lane", out)

    def keepBranches_config(self, value):
        put_base_config(self, json.dumps(dict(CONFIG, merge=dict(CONFIG["merge"], keepBranches=value))))
        return self.run_merge("7")

    def test_keepBranches_takes_a_list_of_names(self):
        rc, out = self.keepBranches_config(["batch-map", "map-skill-move"])
        self.assertEqual(rc, 0, out)
        self.assertNotIn("unknown field", out)

    def test_keepBranches_that_is_not_a_list_of_names_stops_with_one_line(self):
        for bad in ("batch-map", [""], [5], [None], None):
            with self.subTest(bad=bad):
                rc, out = self.keepBranches_config(bad)
                lines = [l for l in out.splitlines() if l.strip()]
                self.assertEqual(rc, 1, out)
                self.assertEqual(len(lines), 1, out)
                self.assertIn(".github/stamp.json", lines[0])
                self.assertIn("merge.keepBranches is not valid", lines[0])

    def test_keepBranches_rejects_a_ref_path_an_origin_path_or_a_name_with_whitespace(self):
        # Ruling 4. The old check strips a name before it tests it, so " x" gets through.
        for bad in ("refs/heads/lane1", "origin/lane1", "a b", "x\t", " x", "x "):
            with self.subTest(bad=bad):
                rc, out = self.keepBranches_config([bad])
                lines = [l for l in out.splitlines() if l.strip()]
                self.assertEqual(rc, 1, out)
                self.assertEqual(len(lines), 1, out)
                self.assertIn("merge.keepBranches is not valid", lines[0])

    def test_keepBranches_rejects_a_name_that_cannot_be_a_branch(self):
        # Names that break a git ref rule are refused: glob characters, ':', '~', '^', '\', '..', and the names `git check-ref-format --branch` refuses.
        # Git refuses each of these names, except the backslash, which the rule names itself.
        for bad in ("a*b", "a?b", "a[b", "a:b", "a~b", "a^b", "a\\b", "a..b", "a.lock", "a/.b", "a@{b", "a//b", "a/", "HEAD"):
            with self.subTest(bad=bad):
                rc, out = self.keepBranches_config([bad])
                lines = [l for l in out.splitlines() if l.strip()]
                self.assertEqual(rc, 1, out)
                self.assertEqual(len(lines), 1, out)
                self.assertIn("merge.keepBranches is not valid", lines[0])

    def test_keepBranches_takes_the_names_git_check_ref_format_accepts(self):  # control
        rc, out = self.keepBranches_config(["agent/lane1", "release/1.0", "lane-1", "a_b"])
        self.assertEqual(rc, 0, out)
        self.assertNotIn("is not valid", out)

    def test_keepBranches_takes_names_that_only_start_like_a_ref_path(self):  # control: the rule must not over-reject
        rc, out = self.keepBranches_config(["agent/lane1", "refsync", "originlane"])
        self.assertEqual(rc, 0, out)
        self.assertNotIn("is not valid", out)

    def test_the_preview_says_the_merge_deletes_the_pr_branch_and_names_no_lane(self):
        # The then-line of the preview names the PR's own branch when deleteBranch is on, and no lane: batch lanes are not cut.
        rc, out = self.run_merge("7")
        self.assertEqual(rc, 0, out)
        move = [l for l in out.splitlines() if "move local main" in l]
        self.assertEqual(len(move), 1, out)
        self.assertIn("delete the branch", move[0])
        self.assertNotIn("lane", move[0])

    def test_the_preview_without_deleteBranch_names_no_lane_branches(self):  # control
        put_base_config(self, json.dumps(dict(CONFIG, merge=dict(CONFIG["merge"], deleteBranch=False))))
        rc, out = self.run_merge("7")
        self.assertEqual(rc, 0, out)
        move = [l for l in out.splitlines() if "move local main" in l]
        self.assertEqual(len(move), 1, out)
        self.assertNotIn("lane", move[0])

    def test_the_repos_own_config_keeps_the_held_branches(self):
        with open(os.path.join(HERE, "..", ".github", "stamp.json"), encoding="utf-8") as f:
            kept = json.load(f)["merge"].get("keepBranches")
        self.assertIsInstance(kept, list, "merge.keepBranches is missing from .github/stamp.json")
        self.assertLessEqual(HELD, set(kept))

class CutLanesHome(unittest.TestCase):
    """The names the merge's reads and config are built on. One home each: the keepBranches field, the ls-remote tab split,
    and the rule that no merge tool source copies a guard function or a literal of the guard's."""
    def test_the_config_field_exists(self):
        self.assertIn("keepBranches", merge.MERGE_FIELDS)

    def test_the_cherry_test_is_not_copied_into_a_tool_source(self):
        copies = [(rel, n.lineno) for rel, text in tool_sources() for n in ast.walk(ast.parse(text, rel))
                  if isinstance(n, ast.FunctionDef) and n.name == "branch_cherry_empty" or isinstance(n, ast.Constant) and n.value == "cherry"]
        self.assertEqual(copies, [], "a merge tool source copies guard.branch_cherry_empty or holds a cherry literal, at (file, line) %s. Call it." % copies)

    def test_the_ls_remote_split_is_an_escape_not_a_raw_tab(self):
        # The ls-remote parse splits on the escape \t. A raw TAB in a string is invisible in review and breaks on a re-save.
        # The scan reads each tool source through tokenize, so a string over several lines or a '#' in a string is read as a string.
        found = [(rel, line) for rel, text in tool_sources() for line, _text in raw_tab_strings(text)]
        self.assertEqual(found, [], "a merge tool source holds a raw TAB in a string, at (file, line) %s. Write it as \\t." % (found[:1],))

    def test_the_tab_scan_reads_strings_and_comments_as_tokenize_does(self):
        # Scanner self-checks, per building-scanner-respects-strings. <TAB> stands for a raw TAB character in each source.
        cases = [
            ('s = "a\\tb"  # a comment with a # and a lone quote: don\'t\n', []),           # an escape in a string, and a comment, are no raw TAB
            ('s = "a<TAB>b"\n', [1]),                                                         # a raw TAB in a string
            ('t = """one\n<TAB>two"""\n', [1]),                                              # a multi-line string: reported once, at its first line
            ('# a <TAB> in a comment\nx = 1\n', []),                                          # a TAB in a comment is not a string
            ('s = "# not a comment <TAB>"\n', [1]),                                           # a '#' inside a string does not end it
            ("# don't\ns = '<TAB>'\n", [2]),                                                   # a lone quote in a comment does not open a string
        ]
        for source, want in cases:
            with self.subTest(source=source):
                got = [line for line, _ in raw_tab_strings(source.replace("<TAB>", "\t"))]
                self.assertEqual(got, want)

def route_of(args):
    """The REST route of a `gh api` call's args, or "" for any other call."""
    return args[2] if len(args) > 2 and args[1] == "api" else ""

def assert_unknown_stop_keeps_the_claim(test, rc, out, claim):
    """A read that could not run after the claim push: the claim stays, nothing is pushed after it, and the one stop says the result is unknown and to rerun.
    Only a proven refusal reverts a claim (decision standing-merge-grant)."""
    test.assertEqual(rc, 1, out)  # the scope first: a run that merged or refused is named here, before the branch reads below, which fail once it is deleted
    test.assertIsNotNone(claim, "the claim was never pushed, so this case proves nothing about it:\n" + out)
    test.assertNotIn("reverted on", out, "a claim was reverted for a read that could not run")
    test.assertNotIn("id: pending", test.show("feat", "docs/decisions/second.md"), "the claim's record is pending on feat: the claim was reverted")
    test.assertEqual(test.head(), claim, "feat moved after the claim push: something pushed or reverted")
    test.assertRegex(out.lower(), r"unknown", "the stop does not say the result is unknown")
    test.assertRegex(out.lower(), r"re-?run|run again", "the stop does not say to rerun merge")
    test.assertFalse(test.lock_ref(), "the merge lock was left on origin")

def tempfiles_in_run_folder():
    """Patch tempfile.mkstemp to make its files in this run's folder, so a helper that writes one never uses the system temp dir."""
    real_mkstemp = tempfile.mkstemp
    def mkstemp_in_run_folder(**k):
        k.setdefault("dir", run_folder())
        return real_mkstemp(**k)
    return unittest.mock.patch.object(tempfile, "mkstemp", mkstemp_in_run_folder)

class BaseAware(Env):
    """The pull request's own base drives every step."""
    BASE = "integ"

    def setUp(self):
        super().setUp()
        sh(self.other, "git", "fetch", "-q", "origin")
        sh(self.other, "git", "push", "-q", "origin", f"origin/main:refs/heads/{self.BASE}")
        self.host.base = self.BASE
        self.modes, self.fetches, self.undo_bases = [], [], []
        real_stamp, real_git, real_undo = merge.node_stamp, merge.git, merge.undo_check
        def stamp(wt, cfgrel, mode, base):
            self.modes.append((mode, base))
            return real_stamp(wt, cfgrel, mode, base)
        def git(cwd, *a, **k):
            if "fetch" in a:
                self.fetches.append((len(self.host.waits), a))
            return real_git(cwd, *a, **k)
        def undo(wt, base_ref, unknown_ok="", pr_body="", run_state=None, retire_head=None):
            self.undo_bases.append(base_ref)
            return real_undo(wt, base_ref, unknown_ok, pr_body, run_state, retire_head)
        for name, fn in (("node_stamp", stamp), ("git", git), ("undo_check", undo)):
            p = unittest.mock.patch.object(merge, name, fn); p.start(); self.addCleanup(p.stop)

    def test_a_head_that_holds_a_record_claim_on_another_base_stops_and_claims_nothing(self):
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", "feat", "origin/feat")
        sh(o, "git", "commit", "-q", "--allow-empty", "-m", "claimed on the wrong base\n\nRecord-claim: D-002")
        sh(o, "git", "push", "-q", "origin", "feat")
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 1, out)
        assert_cites(self, "claim-off-default-base", printed(out, "holds a Record-claim"))

    def put_locks(self, *branches):
        sha = sh(self.co, "git", "commit-tree", "4b825dc642cb6eb9a060e54bf8d69288fbee4904", "-m", "lock")
        for b in branches:
            sh(self.co, "git", "push", "-q", "origin", f"{sha}:refs/heads/merge-lock/{b}")

    def test_1_confirm_into_another_base_claims_and_pushes_nothing_but_merges(self):
        feat_before = self.head()
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)
        self.assertTrue(getattr(self.host, "merged", False), out)
        self.assertNotIn("claim", [m for m, _ in self.modes])  # stamp --claim never runs
        # nothing pushed to the head branch. deleteBranch removes `feat` after the merge, so read the merge commit instead.
        sh(self.co, "git", "fetch", "-q", "origin")
        self.assertEqual(sh(self.co, "git", "rev-parse", f"origin/{self.BASE}^2"), feat_before)
        self.assertEqual(sh(self.co, "git", "log", f"{feat_before}..origin/{self.BASE}^2", "--format=%B"), "")
        self.assertNotIn("Record-claim", sh(self.co, "git", "log", f"origin/{self.BASE}^2", "--format=%B"))
        self.assertIn("id: pending", self.show(self.BASE, "docs/decisions/second.md"))  # ids stay pending
        self.assertNotIn("second.md", sh(self.co, "git", "ls-tree", "-r", "--name-only", "origin/main"))  # main untouched

    def test_2_preview_into_another_base_prints_no_claim_and_says_ids_stay_pending(self):
        rc, out = self.run_merge("7")
        self.assertEqual(rc, 0, out)
        self.assertNotIn("Record-claim", out)
        self.assertTrue(any("pending" in l.lower() and "default branch" in l.lower() for l in out.splitlines()), out)

    def test_3_the_lock_is_taken_and_released_on_the_base(self):
        calls = []
        acquire, release = self.lock.acquire, self.lock.release
        self.lock.acquire = lambda b, ttl: (calls.append(("acquire", b)), acquire(b, ttl))[1]
        self.lock.release = lambda b, tok: (calls.append(("release", b)), release(b, tok))[1]
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)
        self.assertEqual(calls, [("acquire", self.BASE), ("release", self.BASE)])

    def test_3_unlock_with_a_branch_unlocks_that_branch_only(self):
        self.put_locks("main", self.BASE)
        try:
            rc, out = self.run_merge("--unlock", self.BASE)
        except SystemExit as e:
            rc, out = e.code, "SystemExit"
        self.assertEqual(rc, 0, out)
        refs = self.refs()
        self.assertNotIn(f"refs/heads/merge-lock/{self.BASE}", refs)
        self.assertIn("refs/heads/merge-lock/main", refs)

    def test_3_bare_unlock_still_unlocks_the_default_branch(self):  # guard
        self.put_locks("main", self.BASE)
        rc, out = self.run_merge("--unlock")
        self.assertEqual(rc, 0, out)
        refs = self.refs()
        self.assertNotIn("refs/heads/merge-lock/main", refs)
        self.assertIn(f"refs/heads/merge-lock/{self.BASE}", refs)

    def test_4_a_base_that_changes_between_the_reads_stops_before_any_claim_or_push(self):
        sh(self.other, "git", "push", "-q", "origin", "origin/main:refs/heads/other-base")
        self.host.base_seq = [self.BASE, "other-base"]
        feat_before = self.head()
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.head(), feat_before)
        self.assertNotIn("claim", [m for m, _ in self.modes])
        self.assertFalse(getattr(self.host, "merged", False))
        self.assertNotIn("refs/heads/merge-lock/", self.refs())

    def test_6_undo_check_the_base_fetch_after_the_head_read_and_stamp_check_use_the_base(self):
        marks = []
        self.in_wait(lambda: marks.append(len(self.fetches)))  # the mark: the fetches made from the head's read on
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)
        self.assertTrue(marks, "the head read never ran, so no fetch is marked as after it")
        want = f"origin/{self.BASE}"
        self.assertTrue(self.undo_bases and all(b == want for b in self.undo_bases), self.undo_bases)
        checks = [b for m, b in self.modes if m == "check"]
        self.assertTrue(checks and all(b == want for b in checks), self.modes)
        after_wait = [a for _, a in self.fetches[marks[0]:]]  # fetches made once the head has been read
        self.assertTrue(any(f"+refs/heads/{self.BASE}:refs/remotes/origin/{self.BASE}" in a for a in after_wait), after_wait)
        self.assertFalse(any("+refs/heads/main:refs/remotes/origin/main" in a for a in after_wait), after_wait)

    def test_7_the_local_fast_forward_moves_the_base_not_the_default_branch(self):
        main_before = sh(self.co, "git", "rev-parse", "main")
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)
        self.assertEqual(sh(self.co, "git", "rev-parse", self.BASE), sh(self.co, "git", "rev-parse", f"origin/{self.BASE}"))
        self.assertEqual(sh(self.co, "git", "rev-parse", "main"), main_before)

    def test_8_control_a_pr_into_the_default_branch_still_claims(self):
        self.host.base = "main"
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)
        self.assertIn("claim", [m for m, _ in self.modes])
        self.assertEqual(self.claims("main"), 1)
        self.assertIn("id: D-002", self.show("main", "docs/decisions/second.md"))

    def test_A_preview_reads_the_lock_of_the_base(self):  # mutant: lock.read(cfg["defaultBranch"]) in preview()
        self.put_locks(self.BASE)  # live on integ, none on main
        rc, out = self.run_merge("7")
        self.assertEqual(rc, 0, out)
        self.assertIn(f"lock:   the merge lock on {self.BASE} is held", out)  # say() prints each line on its own line

    def test_B_a_head_that_holds_an_old_claim_stops_before_the_wait_on_another_base(self):
        o = self.other
        sh(o, "git", "fetch", "-q", "origin"); sh(o, "git", "checkout", "-q", "-B", "feat", "origin/feat")
        sh(o, "git", "commit", "-q", "--allow-empty", "-m", "Claim record numbers", "-m", "Record-claim: D-002")
        sh(o, "git", "push", "-q", "origin", "feat")
        claim = sh(o, "git", "rev-parse", "HEAD")
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 1, out)
        self.assertIn(claim[:7], out)  # names the claim commit by its short SHA
        self.assertEqual(self.host.waits, [])  # stopped before the wait
        self.assertFalse(getattr(self.host, "merged", False))
        self.assertEqual(self.head(), claim)  # nothing pushed
        self.assertNotIn("refs/heads/merge-lock/", self.refs())

# What gh 2.105 prints on stderr for some reads in an agent session, with exit 0 (the fakes print it when a case sets stderr_hint). Any text
# on stderr shows the bug: the wording is not pinned.
STDERR_HINT = "hint: gh is running in an agent session\nhint: this line is gh's own hint, on stderr\n"

# The fake GitHub REST API behind `gh api`. One home for the routes the merge tool reads and writes (c53): the shim FAKE_GH_PR
# below runs it as a program, and the in-process fakes (CapsHost, LaneHost) run it through rest_lib(). It models what `gh` does, not
# what a builder hopes it does:
#   - `-f`/`-F` fields with no `-X` make a POST (gh's own rule), so a GET that sends fields must say `-X GET`.
#   - a list read returns ONE page (`per_page`, at most the shim's page_cap, 100 on GitHub) unless `--paginate` is given.
#   - `--paginate` joins JSON-array pages into one array, and prints object pages back to back (`{...}{...}`, not valid JSON as a
#     whole). `--slurp` (needs `--paginate`, refuses `--jq`) prints the pages as one array of pages.
#   - `--jq` knows only: `.`  `.a.b`  `.a[]`  `.[]`  `.a[].b`  (applied to each page).
#   - an argument holding `&` is refused: the Windows `.cmd` shim of this suite lets cmd.exe split the command there. Send query values with `-f`.
#   - an argument holding a newline (`\n` or `\r`), a `-f` value included, is refused for the same reason: cmd.exe cuts the command at it. Send a multi-line value as JSON with `--input <file>`.
#   - `--input <file>` reads a JSON object and merges its keys into the fields (gh's own body-from-file rule, so a PUT or POST sends it). `--input -` (stdin) is refused.
#   - GraphQL (`gh pr ...`, `gh repo view`, `gh api graphql`, any other gh command) answers the HTTP 403 a Claude Code cloud session gives.
#   - the cloud agent proxy refuses a numeric-ID path: when a case sets `proxy_refuses_paged`, a `--paginate` read of more than one page
#     answers HTTP 403 on `repositories/<id>/...`, the path gh follows from the Link header. Off unless a case sets it.
#   - `issues/comments` answers a case's `issue_comments` (oldest first) once the case sets them; with none set it stays a 404.
#   - `commits/<sha>/check-runs` answers the latest rows of a sha (`sha_checks`, else `checks_seq`) by default. With `filter=all` it answers
#     `sha_attempts[sha]` instead, the rows of every attempt of each job, the older attempts too. A sha with no `sha_attempts` entry answers its latest rows.
#   - `check_times`: {check name: [started_at, completed_at]} gives the rows of that name their times, which a job's timeout-minutes cap is judged on.
#   - `echo_posts`: `issues/comments` answers the seeded comments, then each post as GitHub files it (owner OWNER, the post's body). Off unless a case sets it.
#   - `pull_files`: `pulls/<n>/files` answers the case's files, and `GET pulls/<n>` then carries `changed_files` with their count. Off unless a case sets it.
#   - `full_name`: the repo name `GET repos` answers (default o/r). Every pull request carries `created_at`.
#   - a case's `fail_page` ({"page", "text"}) answers every read of that page with the error text (rest_err), so a later page of a list read fails.
#   - a list read under `-i` prints the header block gh prints, with a `Link` header (rel="next" and rel="last", on the numeric route) while pages
#     follow, and none on the last page. A `--paginate` read prints no Link header: gh follows it itself.
GH_REST_LIB = r'''
import json, re

GRAPHQL_403 = "HTTP 403: GitHub GraphQL is not available from Claude Code sessions; use the REST API (https://api.github.com/graphql)"
TEST_MERGE_SHA = "e" * 40  # REST sets merge_commit_sha on an OPEN pull request too: the sha of GitHub's test merge
REPO_NUMERIC_ID = 424242424  # the repo's id on GitHub: the numeric path a Link header names, which the cloud agent proxy refuses

class Refused(Exception):
    """An answer the fake gives as a failure: .text is what gh prints, .code its exit status."""
    def __init__(self, text, code=1):
        super().__init__(text)
        self.text, self.code = text, code

def api_error(code, message):
    """What `gh api` prints when GitHub answers an error: the JSON body with no newline after it, then gh's own line."""
    body = json.dumps({"message": message, "documentation_url": "https://docs.github.com/rest", "status": str(code)}, separators=(",", ":"))
    return "%sgh: %s (HTTP %d)" % (body, message, code)

def parse(argv):
    """The args after `gh api` -> (method, path, params, flags, jq). Query values in the path and -f/-F fields land in params. --input FILE merges its JSON object into params."""
    for x in argv:  # every argument, a -f value too: cmd.exe cuts any argument at a newline
        if "\n" in x or "\r" in x:
            raise Refused("fake gh api: an argument holds a newline (%r). The Windows .cmd shim of this suite lets cmd.exe cut the command there. Send a multi-line value as JSON with --input <file>." % x)
    method, path, params, flags, jq, typed, body = None, None, {}, set(), None, False, None
    argv = [part for x in argv for part in (x.split("=", 1) if x.startswith("--") and "=" in x else [x])]  # --method=PUT is --method PUT
    i = 0
    while i < len(argv):
        x = argv[i]
        if "&" in x:
            raise Refused("fake gh api: an argument holds '&' (%r). The Windows .cmd shim of this suite lets cmd.exe split the command there. Send query values with -f fields and -X GET." % x)
        if x in ("-X", "--method"):
            method = argv[i + 1]; i += 2
        elif x in ("-f", "-F", "--raw-field", "--field"):
            k, _, v = argv[i + 1].partition("=")
            if k.endswith("[]"): params.setdefault(k, []).append(v)  # gh's array field: each -f k[]=v adds one element
            else: params[k] = v
            typed = True; i += 2
        elif x in ("-q", "--jq"):
            jq = argv[i + 1]; i += 2
        elif x == "--input":
            if argv[i + 1] == "-":
                raise Refused("fake gh api: --input - (stdin) is not supported by this fake: give a file path")
            body = argv[i + 1]; typed = True; i += 2
        elif x in ("-H", "--header"):
            i += 2
        elif x in ("-i", "--include"):
            flags.add("include"); i += 1
        elif x in ("--paginate", "--slurp"):
            flags.add(x[2:]); i += 1
        elif x.startswith("-"):
            raise Refused("fake gh api: the flag %s is not one this fake knows" % x)
        elif path is None:
            path = x; i += 1
        else:
            raise Refused("fake gh api: a second path %r" % x)
    if path is None:
        raise Refused("fake gh api: no path")
    path, _, query = path.lstrip("/").partition("?")
    for pair in filter(None, query.split("&")):
        k, _, v = pair.partition("="); params.setdefault(k, v)
    if body is not None:
        try:
            with open(body, encoding="utf-8") as f:
                obj = json.load(f)
        except (OSError, ValueError) as e:
            raise Refused("fake gh api: --input %s is not a readable JSON file (%s)" % (body, e))
        if not isinstance(obj, dict):
            raise Refused("fake gh api: --input %s holds JSON that is not an object" % body)
        params.update(obj)
    if "slurp" in flags and "paginate" not in flags:
        raise Refused("the `--slurp` option requires `--paginate`")
    if "slurp" in flags and jq:
        raise Refused("the `--slurp` option is not supported with `--jq` or `--template`")
    return method or ("POST" if typed else "GET"), path, params, flags, jq

def jq_lines(expr, value):
    """The few jq programs the fake knows. -> the lines gh prints: a string raw, anything else as compact JSON."""
    if not re.fullmatch(r"\.(?:[A-Za-z_]\w*|\[\])?(?:\.[A-Za-z_]\w*|\[\])*", expr):
        raise Refused("fake gh api: --jq %r is not one of: .  .a.b  .a[]  .[]  .a[].b" % expr)
    vals = [value]
    for name, each in re.findall(r"\.([A-Za-z_]\w*)|(\[\])", expr):
        vals = [v.get(name) if isinstance(v, dict) else None for v in vals] if name else [x for v in vals for x in (v if isinstance(v, list) else [])]
    return [v if isinstance(v, str) else json.dumps(v, separators=(",", ":")) for v in vals]

def listing(items, key, params, flags, jq, cap, top=None, refuse=None):
    """The text gh prints for a list read. `items` is the whole list; `key` is None for a JSON array reply, else the object field that
    holds the page (check_runs, statuses), with `top` the object's other fields. Without --paginate only the page asked for comes back.
    `refuse` names the second page's path when the proxy refuses it: a --paginate read of more than one page then answers HTTP 403."""
    size = max(1, min(int(params.get("per_page", 30)), cap))
    pages = [items[i:i + size] for i in range(0, len(items), size)] or [[]]
    if "paginate" in flags:
        if refuse and len(pages) > 1:
            raise Refused(api_error(403, "Resource not accessible by integration: " + refuse))
        chosen = pages
    else:
        n = int(params.get("page", 1))
        chosen = [pages[n - 1] if 1 <= n <= len(pages) else []]
    bodies = [c if key is None else dict(top or {}, **{key: c}) for c in chosen]
    if jq:
        return "\n".join(line for b in bodies for line in jq_lines(jq, b))
    if "slurp" in flags:
        return json.dumps(bodies)
    if key is None:
        return json.dumps([x for c in chosen for x in c])
    return "".join(json.dumps(b) for b in bodies)

def one(obj, jq):
    """The text gh prints for a single object."""
    return "\n".join(jq_lines(jq, obj)) if jq else json.dumps(obj)

RUN_OF = {"pass": ("completed", "success"), "fail": ("completed", "failure"), "pending": ("in_progress", None),
          "skipping": ("completed", "skipped"), "cancel": ("completed", "cancelled")}
STATUS_OF = {"pass": "success", "fail": "failure", "pending": "pending", "error": "error"}

def check_run(row, i, started=None, completed=None):
    """One check run from a bucket row (name, bucket, link). An unknown bucket is taken as the raw conclusion."""
    status, conclusion = RUN_OF.get(row[1], ("completed", row[1]))
    return {"id": 1000 + i, "name": row[0], "status": status, "conclusion": conclusion, "details_url": row[2] or None,
            "started_at": started, "completed_at": completed if status == "completed" else None}

def status_entry(row, i):
    return {"id": 2000 + i, "context": row[0], "state": STATUS_OF.get(row[1], row[1]), "target_url": row[2] or None, "description": ""}

def combined_state(statuses):
    """The combined status GitHub reports: "pending" when there are no statuses at all."""
    states = {s["state"] for s in statuses}
    return "failure" if states & {"failure", "error"} else "pending" if (not states or "pending" in states) else "success"

def pull(number, head, head_ref, base_ref, state="open", merged=False, draft=False, mergeable=True, mergeable_state="clean", body="", merge_commit_sha=TEST_MERGE_SHA, labels=None, base_sha=None):
    """A pull request as `GET pulls/<n>` returns it. An empty body is null, as on GitHub. `labels` are the names it carries; `base_sha` is the base commit (a fake one unless a case names a real one)."""
    return {"number": number, "state": state, "merged": merged, "draft": draft, "body": body or None, "mergeable": mergeable, "created_at": "2026-10-02T00:00:00Z",
            "mergeable_state": mergeable_state, "merge_commit_sha": merge_commit_sha, "html_url": "https://github.com/o/r/pull/%d" % number,
            "head": {"ref": head_ref, "sha": head, "label": "o:" + head_ref}, "base": {"ref": base_ref, "sha": base_sha or "b" * 40, "label": "o:" + base_ref},
            "labels": [{"name": x} for x in labels or []]}

def list_item(number, head, head_ref, base_ref, body="", draft=False, state="open", labels=None, base_sha=None):
    """A pull request as `GET pulls` lists it: no mergeable, merged or mergeable_state. An empty body is null, as on GitHub."""
    full = pull(number, head, head_ref, base_ref, state=state, draft=draft, body=body, labels=labels, base_sha=base_sha)
    return {k: v for k, v in full.items() if k not in ("merged", "mergeable", "mergeable_state")}
'''

FAKE_GH_PR = "#!/usr/bin/env python3\nimport os, sys\n" + GH_REST_LIB + r'''
d = os.environ["FAKE_GH_DIR"]; a = sys.argv[1:]
sp = os.path.join(d, "state.json"); S = json.load(open(sp))
def save(): json.dump(S, open(sp, "w"))
def note(name, line): open(os.path.join(d, name), "a").write(line + "\n")
def label_call(a):  # a case sets S label_calls: each call's argv, and its caller's token as a label, in labels.log. owner: the token a seeded login holds; none: no token in the env; other: any else. The value is never written, and the --input file is read here, since Host.api deletes it after the call.
    seeded = list((S.get("auth_tokens") or {}).values())
    tok = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    label = "none" if not tok else "owner" if tok in seeded else "other"
    login = next((k for k, v in (S.get("auth_tokens") or {}).items() if tok and v == tok), None)  # the seeded login whose token the call carries, else None
    body_has = None
    if "--input" in a:
        try: body_has = any(t in open(a[a.index("--input") + 1], encoding="utf-8").read() for t in seeded)
        except OSError: body_has = None
    open(os.path.join(d, "labels.log"), "a").write(json.dumps({"argv": a, "label": label, "login": login, "input_has_token": body_has}) + "\n")
def git(*c):  # subprocess is imported here, not at the top: most calls never start git, and the import is a measurable part of a start (a Windows .cmd shim pays it per call)
    import subprocess
    return subprocess.run(["git", *c], capture_output=True, text=True, cwd=S["other"]).stdout.strip()  # the "other" clone shares origin with the test's checkout, and gh runs wherever the caller does
def ref(name):
    """The object id of a ref on origin, "" when there is none. Read from the files of the bare repo (a loose ref, else packed-refs), so a read starts no git process:
    the same answer as `git ls-remote origin <name>`, at a cost that matters when a Windows .cmd shim answers hundreds of calls."""
    bare = S["bare"]
    try:
        return open(os.path.join(bare, *name.split("/"))).read().strip()
    except OSError:
        pass
    try:
        for line in open(os.path.join(bare, "packed-refs")):
            if line.rstrip("\n").endswith(" " + name):
                return line.split()[0]
    except OSError:
        pass
    return ""
def feat_head(): return ref("refs/heads/" + S.get("head_ref", "feat"))  # the pull request's head branch: feat, or the case's head_ref (a batch integration PR's batch-x, whose claim commit moves it)
RUN_FIELDS = ("databaseId", "name", "workflowName", "workflowDatabaseId", "status", "conclusion", "headSha", "headBranch", "event", "createdAt", "url")
def next_runs(sha=None):
    """The next answer to a workflow-run read: runs_seq, one entry a read, the last one again. An entry is (name, status, conclusion[, databaseId[, workflowDatabaseId]]).
    sha_runs: {sha: entries}, the same entries on every read of that sha, as sha_checks gives check rows. A sha in it takes no step of runs_seq,
    so a case can keep one head's run pending while the sequence answers the other reads in order.
    Without an id a run gets 9000 plus its place; without a workflow id, one derived from its name, so runs of one name share one workflow."""
    own = (S.get("sha_runs") or {}).get(sha)
    seq = S.get("runs_seq") or [[]]; cur = own if own is not None else (seq.pop(0) if len(seq) > 1 else seq[0]); save()
    return [(r[0], r[1], r[2], r[3] if len(r) > 3 else 9000 + i, r[4] if len(r) > 4 else sum(map(ord, r[0]))) for i, r in enumerate(cur)]
def run_list_json(runs, sha, argv):
    """`gh run list --json F,...` as gh prints it: only the fields asked for. A field the fake does not know is gh's refusal. Every run's createdAt is one hour before FAKE_NOW (S runs_created sets it), the same for each run."""
    fields = argv[argv.index("--json") + 1].split(",") if "--json" in argv else list(RUN_FIELDS)
    bad = [f for f in fields if f not in RUN_FIELDS]
    if bad:
        print('Unknown JSON field: "%s"' % bad[0]); sys.exit(1)
    created = S.get("runs_created", "2026-10-01T23:00:00Z")  # GitHub's ISO time, an hour before the fixture clock (FAKE_NOW) unless a case sets runs_created; this script runs in its own process and has no clock
    def obj(name, status, conclusion, rid, wf):
        full = {"databaseId": rid, "name": name, "workflowName": name, "workflowDatabaseId": wf, "status": status, "conclusion": conclusion,
                "headSha": sha, "headBranch": "feat", "event": "pull_request", "createdAt": created, "url": "https://github.com/o/r/actions/runs/%d" % rid}
        return {f: full[f] for f in fields}
    return json.dumps([obj(*r) for r in runs])
def pr_labels(n):  # the label names a case seeds on pull request n (S labels: {"<number>": [names]}), in the order they were written
    return list((S.get("labels") or {}).get(str(n), []))
def hold(kind):  # the first such call starts a helper that keeps this process's stdout open, as a detached git or gh helper can
    h = S.get("hold")
    if h and h["on"] == kind and not os.path.exists(os.path.join(d, "held")):
        open(os.path.join(d, "held"), "w").close()
        import subprocess
        subprocess.Popen([sys.executable, "-c", "import time; time.sleep(%d)" % h["seconds"]])
def ratelimit_lines():
    """The budget headers of a reply. A case sets S["ratelimit"] = {remaining, limit, reset}: a value of None leaves its header out, and any other value is printed as it is
    (a text value gives a header that is not a number). Unset, the reply carries the one header every older case reads: remaining 4999."""
    rl = S.get("ratelimit")
    if rl is None:
        return "X-Ratelimit-Remaining: 4999\r\n"
    lines = [f"X-Ratelimit-{name}: {rl[key]}\r\n" for name, key in (("Remaining", "remaining"), ("Limit", "limit"), ("Reset", "reset")) if rl.get(key) is not None]
    return "".join(lines)
def finish(text, code, include=False, link=None):
    if include and not (code and not re.search(r"\(HTTP \d{3}\)\s*$", text)):  # a transport error has no HTTP reply, so no header block
        got = int(re.search(r"\(HTTP (\d{3})\)\s*$", text).group(1)) if code else 200
        sys.stdout.buffer.write(("HTTP/1.1 %d %s\r\nContent-Type: application/json\r\n%s%s%s\r\n" % (got, "Error" if code else "OK", ratelimit_lines(), "Link: %s\r\n" % link if link else "", "Date: %s\r\n" % S["date"] if S.get("date") else "")).encode())  # S["date"]: GitHub's clock, as a case sets it; unset, the block has no Date line
    if code and S.get("errors_on_stderr"):  # a failed call's text goes to stderr, as gh prints its error (a case sets it)
        sys.stderr.write(text + "\n"); sys.exit(code)
    print(text)
    if not code and (S.get("stderr_hint") or {}).get(hint_route):  # gh's hint for an agent session: stderr text with exit 0, for the route a case names
        sys.stderr.write(S["stderr_hint"][hint_route])
    sys.exit(code)
def graphql():
    note("graphql.log", " ".join(a))
    print(GRAPHQL_403); sys.exit(1)

if S.get("label_calls"):
    label_call(a)
if a[:1] != ["api"]:
    note("calls.log", " ".join(a))
    hold(" ".join(a[:2]))
    if a[:2] == ["run", "list"]:
        rf = S.get("runs_fail_first")  # [text, ...]: the first len() calls fail, one text each, then it answers
        if rf:
            S["runs_fail_first"] = rf[1:]; S["runs_failed"] = S.get("runs_failed", 0) + 1; save()
            print(rf[0]); sys.exit(1)
        if S.get("runs_fail"):  # the text of every failing `gh run list`
            print(S["runs_fail"]); sys.exit(1)
        commit = a[a.index("--commit") + 1] if "--commit" in a else ""
        if commit and commit in {r[1] for r in S.get("open_prs", [])} and commit != feat_head():  # another open pull request's head: its own runs, and the head's script is not used
            print(json.dumps([{"name": n, "status": st, "conclusion": c} for n, st, c in S.get("other_runs", {}).get(commit, [])])); sys.exit(0)
        print(run_list_json(next_runs(commit or feat_head()), commit or feat_head(), a))
        sys.exit(0)
    if a[:2] == ["run", "watch"]:
        sys.exit(0)
    if a[:2] == ["pr", "ready"] and "--undo" not in a and os.environ.get("CLAUDE_CODE_REMOTE") != "true":  # Host.ready on a computer: `gh pr ready <n>` marks the draft ready; a cloud session has no GraphQL and falls through to graphql()
        if S.get("ready_fail"):  # the text of a refused mark (a case sets it)
            print(S["ready_fail"]); sys.exit(1)
        S["draft"] = False; save(); sys.exit(0)
    if a[:1] == ["auth"]:  # `gh auth token --user <login>` prints the login's seeded token, or exits 1 when none is seeded; any other auth call (gh auth switch) only logs
        if a[1:2] == ["token"]:
            tok = (S.get("auth_tokens") or {}).get(a[a.index("--user") + 1] if "--user" in a else "")
            if tok is None:
                sys.stderr.write("no token found for that user\n"); sys.exit(1)
            print(tok); sys.exit(0)
        sys.exit(0)
    graphql()  # gh pr ..., gh repo view, any other command: GraphQL

include = False
hint_route = "(none)"  # set once a REST route is read; the replies before it (the user read) carry no stderr hint
try:
    method, path, params, flags, jq = parse(a[1:])
    include = "include" in flags
    if path.split("/")[0] == "graphql":
        graphql()
    if method == "GET" and path == "user":  # the authenticated login: a case sets it with `login`, else it is the owner's
        finish(one({"login": S.get("login", "o")}, jq), 0, include)
    m = re.match(r"^repos/(\{owner\}/\{repo\}|[^/{}]+/[^/{}]+)(?:/(.*))?$", path)
    if not m:
        raise Refused(api_error(404, "Not Found"))
    repo, rel = m.group(1), m.group(2) or ""
    hint_route = rel or "(repo)"  # the key of a case's stderr_hint: "pulls/7", "pulls/7/files", "(repo)" for the repo read
    cap = S.get("page_cap", 100)
    refuse = "repositories/%d/%s?page=2" % (REPO_NUMERIC_ID, rel) if S.get("proxy_refuses_paged") else None  # the second page's numeric path, when the proxy refuses it
    fp = S.get("fail_page")  # {"page", "text"}: every read of that page answers the error text, so a later page of a list read fails (the listing is cut there)
    if fp and str(params.get("page", 1)) == str(fp["page"]) and method == "GET":
        raise Refused(fp["text"])
    def answer_list(items, key, top=None):
        """The answer of a list read as gh api -i prints it: the page asked for, and the Link header while pages follow. The header names the numeric
        route, which the cloud agent proxy refuses; a reader follows rel="next" on the repo route, one call per page. --paginate prints no Link header."""
        size = max(1, min(int(params.get("per_page", 30)), cap))
        last, n = max(1, -(-len(items) // size)), int(params.get("page", 1))
        if fp and "paginate" in flags and last >= int(fp["page"]):  # gh --paginate fails the whole read when one of its pages fails
            raise Refused(fp["text"])
        text = listing(items, key, params, flags, jq, cap, top, refuse=refuse)
        link = None
        if include and "paginate" not in flags and n < last:
            def url(page):
                parts = ["%s=%s" % kv for kv in params.items() if kv[0] != "page"] + ["page=%d" % page]
                return "<https://api.github.com/repositories/%d/%s?%s>" % (REPO_NUMERIC_ID, rel, "&".join(parts))
            link = '%s; rel="next", %s; rel="last"' % (url(n + 1), url(last))
        finish(text, 0, include, link)
    num = S.get("pr_number", 7)
    def refused(knob, n):  # a failure knob: a string refuses every call; a {"<PR number>": text} dict refuses the calls on those pull requests only
        return knob.get(str(n)) if isinstance(knob, dict) else knob
    rows = S.get("open_prs", [])
    numbered = {(r[3] if len(r) > 3 else 101 + i): r for i, r in enumerate(rows)}
    def named_pr(n):  # a named pull request's state, merged flag, draft, body and times: pr_extra, open and empty unless a case sets them (times: created_at and updated_at when set)
        ex = (S.get("pr_extra") or {}).get(str(n), {})
        return {"state": ex.get("state", "open"), "merged": ex.get("merged", False), "draft": ex.get("draft", False), "body": ex.get("body", ""), "base_sha": ex.get("base_sha"),
                "times": {k: ex[k] for k in ("created_at", "updated_at") if k in ex}}
    canon = rel or "(repo)"
    line = "%s %s%s%s" % (method, canon, "".join(" %s=%s" % kv for kv in sorted(params.items())), "".join(" --" + f for f in ("paginate", "slurp") if f in flags))
    m_pr, m_put = re.fullmatch(r"pulls/(\d+)", rel), re.fullmatch(r"pulls/(\d+)/merge", rel)
    m_run, m_sta = re.fullmatch(r"commits/([^/]+)/check-runs", rel), re.fullmatch(r"commits/([^/]+)/status", rel)
    m_req = re.fullmatch(r"branches/(.+)/protection/required_status_checks", rel)
    m_jobs = re.fullmatch(r"actions/runs/(\d+)/jobs", rel)  # main's runs (the red-main check): none unless a case sets base_runs / base_jobs
    after = bool(S.get("put_done")) and bool(m_pr) and method == "GET"
    note("calls.log", line + (" after-merge" if after else ""))
    note("repos.log", repo)
    kind = "merge" if m_put else "check-runs" if m_run else "status" if m_sta else "pr" if m_pr else "list" if rel == "pulls" else "repo" if not rel else "required" if m_req else "base-runs" if rel == "actions/runs" else "base-jobs" if m_jobs else "other"
    hold(kind)
    rf = (S.get("route_fail") or {}).get(kind)  # {kind: {"n", "msg"}}: the next n calls of that route fail with msg, then it answers
    if rf and rf["n"] > 0:
        rf["n"] -= 1; S["route_failed"] = dict(S.get("route_failed", {}), **{kind: S.get("route_failed", {}).get(kind, 0) + 1}); save()
        raise Refused(rf["msg"])

    if method == "GET" and not rel:
        finish(one({"default_branch": S.get("default_branch", "main"), "full_name": S.get("full_name", "o/r")}, jq), 0, include)

    elif method == "GET" and rel == "pulls":
        if S.get("open_pulls_fail"):
            raise Refused(S["open_pulls_fail"])
        want = params.get("state", "open")
        if (want != "open" and not (S.get("list_all_states") and want in ("closed", "all"))) or set(params) - {"state", "per_page", "page"}:  # closed and all are opt-in: list_all_states
            raise Refused(api_error(422, "fake gh: the open pull requests are read with state=open and per_page only, then matched on head.ref"))
        items = [{**list_item(n, r[1], r[0], r[2], body=named_pr(n)["body"], state=named_pr(n)["state"], draft=named_pr(n)["draft"], labels=pr_labels(n), base_sha=named_pr(n)["base_sha"]), **named_pr(n)["times"]}
                 for n, r in numbered.items() if want == "all" or named_pr(n)["state"] == want]
        answer_list(items, None)

    elif method == "GET" and m_pr:
        n = int(m_pr.group(1))
        if n != num and refused(S.get("pr_read_fail"), n):  # a case's failed read of another pull request: a member read after the merge
            raise Refused(refused(S["pr_read_fail"], n))
        if n in numbered and n != num:
            r, ex = numbered[n], named_pr(n)
            finish(one({**pull(n, r[1], r[0], r[2], state=ex["state"], merged=ex["merged"], draft=ex["draft"], body=ex["body"], labels=pr_labels(n), base_sha=ex["base_sha"]), **ex["times"]}, jq), 0, include)
        if n != num:
            raise Refused(api_error(404, "Not Found"))
        head = feat_head()
        if S.get("put_done"):  # a read after the merge call: the state read
            if S.get("state_read_fail"):
                raise Refused(S["state_read_fail"])
            head = S.get("state_head") or head
            merged = bool(S.get("oid")) and not S.get("read_open_after_put")  # read_open_after_put: the merge landed on main, but the pull request still reads OPEN (the Nov 25 2026 incident)
            pr = pull(n, head, S.get("head_ref", "feat"), S.get("base", "main"), "closed" if merged else "open", merged, False, None if merged else True,
                      "unknown" if merged else "clean", S.get("body", ""), S["oid"] if merged else TEST_MERGE_SHA)
        else:  # the head read
            lag = S.get("lag")
            if lag and lag["n"] > 0 and head != lag["prior"]:  # GitHub still shows the head before the push
                lag["n"] -= 1; save(); head = lag["prior"]
            vf = S.get("view_fail")  # {"n", "msg", "after"}: once the head is off `after` (the pre-claim head), the next n reads fail with msg
            if vf and vf["n"] > 0 and head != vf["after"]:
                vf["n"] -= 1; S["view_failed"] = S.get("view_failed", 0) + 1; save()
                raise Refused(vf["msg"])
            seq = S.get("mergeable_seq")  # one value per head read, the last repeats: true, false or null (GitHub is still working it out)
            if seq:
                val = seq.pop(0) if len(seq) > 1 else seq[0]; save()
            else:
                val = not (S.get("dirty_after_checks") is not None and S.get("checks_calls", 0) >= S["dirty_after_checks"])
            locked = bool(ref("refs/heads/merge-lock/main"))
            draft = bool(S.get("draft")) or (bool(S.get("draft_when_locked")) and locked)  # draft_when_locked: the PR turns draft once the merge lock is taken
            pr = pull(n, head, S.get("head_ref", "feat"), S.get("base", "main"), "open", False, draft, val, {True: "clean", False: "dirty", None: "unknown"}[val], S.get("body", ""), labels=pr_labels(n))
            if "pull_files" in S:  # opt-in: the count of the files the case seeds, as GET pulls/<n> reports it
                pr["changed_files"] = len(S["pull_files"])
            if locked and S.get("merge_state_when_locked"):  # mergeable_state once the merge lock is taken: clean for the preview read, this for every read after it
                pr["mergeable_state"] = S["merge_state_when_locked"]
            S["shown"] = S.get("shown", []) + [head]; save()
        pr["merged_at"] = S.get("merged_at") if pr["merged"] else None  # GitHub sets it only on a merged pull request
        pr.update(S.get("pr_raw") or {})  # a test's own raw fields, for the mapping table
        finish(one(pr, jq), 0, include)

    elif method == "PATCH" and m_pr:  # a close of a named pull request (the REST close): the call is in calls.log, and the row turns closed
        n = int(m_pr.group(1))
        if n == num or n not in numbered:
            raise Refused(api_error(404, "Not Found"))
        if refused(S.get("close_fail"), n):  # the text gh prints when GitHub refuses the close
            raise Refused(refused(S["close_fail"], n))
        ex = S.setdefault("pr_extra", {}).setdefault(str(n), {}); ex["state"] = params.get("state", "closed"); save()  # a reopen sends state=open
        finish(one(pull(n, numbered[n][1], numbered[n][0], numbered[n][2], state=ex["state"], body=ex.get("body", "")), jq), 0, include)

    elif method == "PUT" and m_put and int(m_put.group(1)) == num:
        S["put_done"] = True; S.setdefault("merge_fields", []).append(dict(params)); save()  # each merge call's fields, as sent: a case reads what the merge carried
        sha = params.get("sha")
        if S.get("rival_at_merge") and not S.get("rival_done"):  # a push lands between the last read and the merge call
            S["rival_done"] = True; save()
            git("fetch", "-q", "origin"); git("checkout", "-q", "-B", "feat", "origin/feat")
            open(os.path.join(S["other"], "rival.txt"), "w").write("someone else pushed\n")
            git("add", "-A"); git("commit", "-q", "-m", "rival"); git("push", "-q", "origin", "feat")
        if S.get("merge_fail"):
            raise Refused(S["merge_fail"])
        seq = S.get("merge_replies") or []  # [msg, lands(, code)] per call, the last repeats. lands: the merge reaches the server first; msg: the reply ("" for a success); code: the exit status, 1 unless given
        ent = (seq.pop(0) if len(seq) > 1 else seq[0]) if seq else ["", True]
        msg, lands, code = ent[0], ent[1], (ent[2] if len(ent) > 2 else 1)
        if seq: save()
        if not lands:
            if code:
                raise Refused(msg, code)
            finish(msg, 0, include)
        if sha is not None and feat_head() != sha:
            raise Refused(api_error(409, "Head branch was modified. Review and try the merge again."))
        B = S.get("base", "main")
        git("fetch", "-q", "origin"); git("checkout", "-q", "-B", B, "origin/" + B)
        git("merge", "-q", "--no-ff", "-m", "merge", S.get("lands_sha") or sha or feat_head()); git("push", "-q", "origin", B)  # lands_sha: the commit the merge puts on main, when a case names another commit of the branch
        S["oid"] = git("rev-parse", "HEAD"); save()
        if msg:
            finish(msg, code, include)
        finish(json.dumps({"sha": S["oid"], "merged": True, "message": "Pull Request successfully merged"}), 0, include)

    elif method == "GET" and (m_run or m_sta):
        sha = (m_run or m_sta).group(1)
        if sha != feat_head() and sha in {r[1] for r in rows}:  # another open pull request's head: its check rows as the case set them (default: the required check passed), and the read does not count against the head's script
            other = S.get("other_rows", {}).get(sha, [("checks", "pass", "")])
            if m_run:
                crs = [check_run(r, k) for k, r in enumerate(other)]
                answer_list(crs, "check_runs", {"total_count": len(crs)})
            answer_list([], "statuses", {"state": "pending", "sha": sha, "total_count": 0})
        if sha not in set(S.get("shown", [])) | {feat_head()}:
            raise Refused(api_error(422, "No commit found for SHA: " + sha))
        cf = S.get("checks_fail")  # {"n", "msg"}: the next n reads fail with msg, then it answers
        if cf and cf["n"] > 0:
            cf["n"] -= 1; S["checks_failed"] = S.get("checks_failed", 0) + 1; save()
            raise Refused(cf["msg"])
        key = "n_runs" if m_run else "n_status"
        i = S.get(key, 0); S[key] = i + 1
        # broken_from counts rounds per route (a round is one check-run read and one status read, in either order), so the second route of a round is not cut off early
        if S.get("checks_broken") and i >= S.get("broken_from", 0):
            S[key] = i; save()
            raise Refused(api_error(404, "Not Found"))  # only a 401 or 403 is a proven refusal (standing-merge-grant): this 404 is an unknown read, and a 5xx is a network stop (see GhHalf)
        if m_run:
            S["checks_calls"] = S.get("checks_calls", 0) + 1
        save()
        raw = S.get("raw_checks")  # a round written as REST objects: {"check_runs": [...], "statuses": [...]}
        if raw:
            cur = raw[min(i, len(raw) - 1)]
        else:
            seq = S["checks_seq"]; rows_now = (S.get("sha_checks") or {}).get(sha) or seq[min(i, len(seq) - 1)]  # sha_checks: the rows one sha answers, when a case's commits differ
            if m_run and params.get("filter") == "all":  # every attempt of each job (sha_attempts), not the latest rows: GitHub's filter=all
                rows_now = (S.get("sha_attempts") or {}).get(sha, rows_now)
            times = S.get("check_times") or {}  # {check name: [started_at, completed_at]}: the times a job's cap is judged on
            cur = {"check_runs": [check_run(r, k, *times.get(r[0], (None, None))) for k, r in enumerate(rows_now) if len(r) < 4 or r[3] != "status"],
                   "statuses": [status_entry(r, k) for k, r in enumerate(rows_now) if len(r) >= 4 and r[3] == "status"]}
        if m_run:
            answer_list(cur["check_runs"], "check_runs", {"total_count": len(cur["check_runs"])})
        answer_list(cur["statuses"], "statuses", {"state": combined_state(cur["statuses"]), "sha": sha, "total_count": len(cur["statuses"])})

    elif method == "POST" and re.fullmatch(r"issues/\d+/comments", rel) and os.environ.get("GH_TOKEN") and os.environ["GH_TOKEN"] in [(S.get("auth_tokens") or {}).get(l) for l in S.get("post_not_found_logins", [])]:  # a case's login whose token GitHub answers 404 Not Found to on a comment post: no comment kept
        raise Refused(api_error(404, "Not Found"))
    elif method == "POST" and re.fullmatch(r"issues/\d+/comments", rel) and S.get("post_rejects_token") and os.environ.get("GH_TOKEN"):  # a case's rejected token: a post that carries GH_TOKEN gets GitHub's 401 and keeps no comment; a post with none goes through
        raise Refused(api_error(401, "Bad credentials"))
    elif method == "POST" and re.fullmatch(r"issues/\d+/comments", rel) and refused(S.get("post_fail"), rel.split("/")[1]):  # a case's failed post: the text gh prints, and no comment kept
        raise Refused(refused(S["post_fail"], rel.split("/")[1]))
    elif method == "POST" and re.fullmatch(r"issues/\d+/comments", rel):  # a comment a lane posts (Host.post_comment): kept in the state, as GitHub files it
        S.setdefault("posted", []).append({"n": int(rel.split("/")[1]), "body": params.get("body")}); save()
        finish(one({"id": 555, "body": params.get("body")}, jq), 0, include)
    elif method == "GET" and rel == "issues/comments" and S.get("comments_fail"):  # a case's failed comment read: the text gh prints
        raise Refused(S["comments_fail"])
    elif method == "GET" and re.fullmatch(r"pulls/\d+/files", rel) and "pull_files" in S:  # opt-in: the files a case seeds (the review record and the guard read them)
        answer_list(S["pull_files"], None)
    elif method == "GET" and rel == "issues/comments" and S.get("echo_posts"):  # opt-in: the seeded comments, then each post as GitHub files it (a lane's post reads back)
        answer_list(S.get("issue_comments", []) + [{"id": 600 + k, "created_at": "2026-10-02T00:00:00Z", "updated_at": "2026-10-02T00:00:00Z", "issue_url": f"https://api.github.com/repos/o/r/issues/{p['n']}", "body": p["body"], "user": {"login": "o"}, "author_association": "OWNER"} for k, p in enumerate(S.get("posted", []))], None)
    elif method == "GET" and rel == "issues/comments" and "issue_comments" in S:  # the repo's issue comments, seeded by a case (the review record reads them)
        seen = S["issue_comments"]
        if S.get("comments_since_filter") and params.get("since"):  # opt-in: GitHub's since keeps the comments made at or after that time
            seen = [c for c in seen if (c.get("created_at") or "") >= params["since"]]
        answer_list(seen, None)

    elif method == "GET" and rel.startswith("compare/"):  # a containment read (holds_head_gh): diverged, so neither head holds the other
        finish(one({"status": "diverged"}, jq), 0, include)

    elif method == "GET" and rel == "actions/runs":
        if "head_sha" in params:  # a head's runs: the next runs_seq entry, in REST shape
            if S.get("runs_fail"):
                raise Refused(S["runs_fail"])
            rf = S.get("runs_fail_first")  # [text, ...]: the first len() reads fail, one text each, then it answers
            if rf:
                S["runs_fail_first"] = rf[1:]; S["runs_failed"] = S.get("runs_failed", 0) + 1; save()
                raise Refused(rf[0])
            runs = [{"id": rid, "name": n, "status": st, "conclusion": c or None, "head_sha": params["head_sha"], "head_branch": "feat",
                     "workflow_id": wf, "event": "pull_request", "created_at": S.get("runs_created", "2026-10-01T23:00:00Z"), "html_url": "https://github.com/o/r/actions/runs/%d" % rid}
                    for n, st, c, rid, wf in next_runs(params["head_sha"])]
            finish(one({"total_count": len(runs), "workflow_runs": runs}, jq), 0, include)
        runs = S.get("base_runs", [])
        finish(one({"total_count": len(runs), "workflow_runs": runs}, jq), 0, include)

    elif method == "GET" and m_jobs:
        jobs = (S.get("base_jobs") or {}).get(m_jobs.group(1), [])
        answer_list(jobs, "jobs", {"total_count": len(jobs)})

    elif method == "GET" and m_req:
        af = S.get("api_fail")  # {"msg", "after_checks"}: once the checks have been read that many times, each read fails with msg
        if af and S.get("checks_calls", 0) >= af["after_checks"]:
            S["api_failed"] = S.get("api_failed", 0) + 1; save()
            raise Refused(af["msg"])
        if S.get("contexts") is None:
            raise Refused(api_error(404, "Branch not protected"))
        finish(one({"strict": True, "contexts": S["contexts"], "checks": [{"context": c, "app_id": None} for c in S["contexts"]]}, jq), 0, include)

    elif method == "GET" and re.fullmatch(r"rules/branches/[^/]+", rel):  # any base: GitHub's reply when no ruleset applies is []; a case sets S["main_rules"] for the rules
        answer_list(S.get("main_rules") or [], None)

    elif method == "POST" and re.fullmatch(r"issues/\d+/labels", rel):  # a label write (Host.add_labels): the names the body carries, kept on the pull request
        pn = rel.split("/")[1]
        if refused(S.get("labels_fail"), pn):
            raise Refused(refused(S["labels_fail"], pn))
        names = params.get("labels", params.get("labels[]", []))
        cur = S.setdefault("labels", {}).setdefault(pn, [])
        cur.extend(x for x in ([names] if isinstance(names, str) else list(names)) if x not in cur); save()
        finish(json.dumps([{"name": x} for x in cur]), 0, include)
    elif method == "DELETE" and re.fullmatch(r"issues/\d+/labels/.+", rel):  # a label removal (Host.remove_label): the name is the path's last part, percent-encoded
        import urllib.parse
        pn, name = rel.split("/")[1], urllib.parse.unquote(rel.split("/", 3)[3])
        if refused(S.get("labels_fail"), pn):
            raise Refused(refused(S["labels_fail"], pn))
        cur = S.setdefault("labels", {}).get(pn, [])
        if name not in cur:
            raise Refused(api_error(404, "Not Found"))
        cur.remove(name); save()
        finish(json.dumps([{"name": x} for x in cur]), 0, include)
    else:
        raise Refused(api_error(404, "Not Found"))
except Refused as e:
    finish(e.text, e.code, include)
'''


def rest_lib():
    """GH_REST_LIB as a namespace, for the fakes that run in this process (CapsHost, LaneHost)."""
    ns = {}
    exec(GH_REST_LIB, ns)
    return types.SimpleNamespace(**{k: v for k, v in ns.items() if not k.startswith("__")})

REST = rest_lib()
rest_err = REST.api_error

def install_gh_shim(test):
    """Put the fake `gh` (FAKE_GH_PR) first on PATH for one test. Its state lives in test.state. A GraphQL call that reaches it fails the test."""
    bindir = os.path.join(test.t, "bin"); os.makedirs(bindir)
    put_shim(os.path.join(bindir, "gh"), FAKE_GH_PR)
    test.state = os.path.join(test.t, "ghstate"); os.makedirs(test.state)
    old = {k: os.environ.get(k) for k in ("PATH", "FAKE_GH_DIR")}
    os.environ["PATH"] = bindir + os.pathsep + old["PATH"]; os.environ["FAKE_GH_DIR"] = test.state
    test.addCleanup(lambda: [os.environ.__setitem__(k, v) if v is not None else os.environ.pop(k, None) for k, v in old.items()])
    test.addCleanup(assert_no_graphql, test)

def assert_no_graphql(test):
    log = pathlib.Path(test.state, "graphql.log")
    if log.exists():
        test.fail("a GraphQL call reached gh, and a Claude Code cloud session answers it HTTP 403: " + "; ".join(log.read_text().splitlines()))

# The text real gh prints for a network failure.
NET_TLS = 'Get "https://api.github.com/repos/o/r/pulls/7": net/http: TLS handshake timeout'
# Network texts NET_ERROR must match: a Windows socket, a deadline, a refused connect; git's name lookup.
NET_WSARECV = 'Get "https://api.github.com/repos/o/r/pulls/7": read tcp 10.0.0.5:51322->140.82.112.6:443: wsarecv: An existing connection was forcibly closed by the remote host'
NET_DEADLINE = 'Get "https://api.github.com/repos/o/r/pulls/7": context deadline exceeded'
NET_REFUSED = 'Get "https://api.github.com/repos/o/r/pulls/7": dial tcp 140.82.112.6:443: connect: connection refused'
NET_HOST = "fatal: unable to access 'https://github.com/swlshiv/claude-settings/': Could not resolve host: github.com"

# Rate-limit texts (`gh run list` answered HTTP 403). The request id and the
# timestamp in a text belong to the request. They are no reset time.
RATE_403 = ("failed to get runs: HTTP 403: API rate limit exceeded for user ID 309471439. If you reach out to GitHub Support for help, please include the request ID "
            "727E:322B55:45396D:E55920:6ACF7502 and timestamp 2026-10-14 12:26:42 UTC. For more on scraping GitHub and how it may affect your rights, please review our Terms of Service "
            "(https://docs.github.com/en/site-policy/github-terms/github-terms-of-service) (https://api.github.com/repos/ssemwal-cdc/q_max/actions/workflows?page=1&per_page=100)")
_SECONDARY = ("You have exceeded a secondary rate limit. Please wait a few minutes before you try again. If you reach out to GitHub Support for help, "
              "please include the request ID 1A2B:3C4D:5E6F and timestamp 2026-10-14 12:30:00 UTC.")
RATE_SECONDARY_403 = f"failed to get runs: HTTP 403: {_SECONDARY} (https://api.github.com/repos/o/r/actions/runs?head_sha=abc)"
RATE_GQL_403 = f"HTTP 403: {_SECONDARY} (https://api.github.com/graphql)"  # the form on `gh pr merge`
# `gh api` prints the JSON body, then its own line, with no newline between (see GH_API_TAIL).
RATE_API_403 = ('{"message":"API rate limit exceeded for user ID 309471439.","documentation_url":"https://docs.github.com/rest/overview/rate-limits-for-the-rest-api","status":"403"}'
                "gh: API rate limit exceeded for user ID 309471439. If you reach out to GitHub Support for help, please include the request ID 727E:322B55:45396D:E55920:6ACF7502 "
                "and timestamp 2026-10-14 12:26:42 UTC. (HTTP 403)")
RATE_API_SECONDARY_403 = ('{"message":"You have exceeded a secondary rate limit.","documentation_url":"https://docs.github.com/rest/overview/rate-limits-for-the-rest-api","status":"403"}'
                          f"gh: {_SECONDARY} (HTTP 403)")
R429 = "failed to get runs: HTTP 429: Too Many Requests (https://api.github.com/repos/o/r/actions/runs?head_sha=abc)"
# A 403 that is a permission refusal: the same three shapes, no rate limit.
PLAIN_403 = "failed to get runs: HTTP 403: Resource not accessible by integration (https://api.github.com/repos/o/r/actions/runs?head_sha=abc)"
PLAIN_403_BRANCH = "HTTP 403: Must have admin rights to Repository. (https://api.github.com/repos/o/r/branches/main/protection/required_status_checks)"
PLAIN_403_API = ('{"message":"Resource not accessible by integration","documentation_url":"https://docs.github.com/rest","status":"403"}'
                 "gh: Resource not accessible by integration (HTTP 403)")
# The GraphQL form on `gh pr checks`, `gh pr view` and `gh pr merge`: no HTTP status in the line.
RATE_GQL_ALREADY = "GraphQL: API rate limit already exceeded for user ID 309471439."

# c53: the merge tool reads and merges through the REST API (`gh api`), because a cloud session answers GraphQL with HTTP 403.
# The fake gh logs one line per call: METHOD, the route under repos/<owner>/<repo>, the fields sorted, then --paginate or --slurp.
# A read of the pull request after the merge call carries the suffix "after-merge".
MERGE_CALL = "PUT pulls/7/merge"
STATE_READ = "GET pulls/7 after-merge"
LIST_CALL = "GET pulls "
CHECKS_CALL = "GET commits/"
REPO_CALL = "GET (repo)"
NOT_MERGEABLE = rest_err(405, "Pull Request is not mergeable")
NOT_FOUND = rest_err(404, "Not Found")

# The rate waits, in seconds, when GitHub gives no reset time: one per retry. The last one is also the cap on any wait.
# The retry count is 3. The ladder waits 21 minutes in all.
RATE_LADDER = [60, 300, 900]
_HTTP_TEXT = {200: "OK", 403: "Forbidden", 404: "Not Found", 422: "Unprocessable Entity", 429: "Too Many Requests", 500: "Internal Server Error", 502: "Bad Gateway"}

def http_code_of(text):
    """The status in gh's own error line, `(HTTP 403)` or `HTTP 422: ...`. Else 400."""
    found = re.findall(r"HTTP (\d{3})", text)
    return int(found[-1]) if found else 400

def gh_i(code, body, **headers):
    """What `gh api -i` prints (measured on gh 2.98.0, on 200 and 403, with and without --jq): the status line, the headers with
    Go-canonical names, a blank line, then the body and, on a failure, gh's own error line after it. `--jq` does not strip the block. A
    keyword's underscores are dashes: Retry_After is `Retry-After`. GitHub itself answers HTTP/2.0, so the status line is too."""
    lines = [f"HTTP/2.0 {code} {_HTTP_TEXT.get(code, 'Error')}", "Content-Type: application/json; charset=utf-8",
             *(f"{k.replace('_', '-')}: {v}" for k, v in headers.items())]
    return "\r\n".join(lines) + "\r\n\r\n" + body

def without_include(args):
    """`gh api`'s args with -i/--include left out, so a fake that reads them by position keeps working wherever the build puts the flag."""
    return [x for x in args if x not in ("-i", "--include")]

class Clock:
    """A fake clock for the rate waits: each pause moves it on and records the wait, so a 900 s wait costs no time and expiry arithmetic is real.
    now() and pause() are the seams every gh caller already takes."""
    def __init__(self, t=1000.0):
        self.t, self.pauses = t, []

    def now(self):
        return self.t

    def pause(self, seconds):
        self.pauses.append(seconds)
        self.t += seconds

def drop_config(env):
    """Remove .github/stamp.json from main and feat, as in 5 of the owner's 8 repos. Then pull main into env.co."""
    o = env.other
    for b in ("main", "feat"):
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", b, f"origin/{b}")
        sh(o, "git", "rm", "-q", ".github/stamp.json")
        sh(o, "git", "commit", "-qm", f"no config on {b}")
        sh(o, "git", "push", "-q", "origin", b)
    sh(env.co, "git", "pull", "-q", "--ff-only")
    head_takes_base(env)

def stamp_marker(env):
    """Point merge.STAMP at a stub that writes a file when it runs. -> that file's path; absent unless stamp ran."""
    mark = os.path.join(env.t, "stamp-ran")
    fake = os.path.join(env.t, "marker-stamp.mjs")
    put(fake, 'import { writeFileSync } from "node:fs";\nwriteFileSync(process.env.STAMP_MARK, "ran");\n')
    for p in (unittest.mock.patch.object(merge, "STAMP", fake), unittest.mock.patch.dict(os.environ, {"STAMP_MARK": mark})):
        p.start(); env.addCleanup(p.stop)
    return mark

def gh_case_setup(test):
    """What every fake-gh case starts with: the shim on PATH, the wait's clock at zero, and a head whose one check is green. GhHalf, RestRoutes and SupersededRuns share it."""
    install_gh_shim(test)
    test.ticks, test.paused, test.at_pause = 0, [], []
    GhHalf.set(test, checks_seq=[[("checks", "pass", "")]])

WS_PROBE = " \t\n\r\f\v"  # the whitespace characters a \s repeat can take

def adjacent_whitespace_repeats(pattern):
    """-> where in `pattern` a repeat that can take a whitespace run is followed, with only skippable items between, by a repeat that can take a whitespace run too.
    Both repeats then take the same run, so a search backtracks over it once for each split between them. Reads the parsed pattern, never its source text, and reads no clock."""
    try:
        from re import _parser as sre_parse, _compiler as sre_compile  # Python 3.11 and later
    except ImportError:  # Python 3.10 and earlier
        import sre_parse, sre_compile
    repeats = (sre_parse.MAX_REPEAT, sre_parse.MIN_REPEAT)

    def begins_ws(body):
        """True when the sub-pattern `body` can consume a whitespace character at its first position."""
        compiled = sre_compile.compile(body)
        for c in WS_PROBE:
            for tail in ("", c, "x", "#2390"):
                m = compiled.match(c + tail)
                if m is not None and m.end() > 0:
                    return True
        return False

    def sub_patterns(value):
        if isinstance(value, sre_parse.SubPattern):
            yield value
        elif isinstance(value, (tuple, list)):
            for v in value:
                yield from sub_patterns(v)

    found = []

    def walk(seq, where):
        items = list(seq.data)
        for i, (op, av) in enumerate(items):
            if op not in repeats or not begins_ws(av[2]):
                continue
            for j in range(i + 1, len(items)):
                op2, av2 = items[j]
                if op2 in repeats and begins_ws(av2[2]):
                    found.append(f"{where}: items {i} and {j}")
                    break
                if not (op2 in repeats and av2[0] == 0):  # a required item stops the scan: nothing skippable lies between
                    break
        for i, (op, av) in enumerate(items):
            for sub in sub_patterns(av):
                walk(sub, f"{where}/{i}")

    walk(sre_parse.parse(pattern), "top")
    return found

class CloseKeywordReason(Env):
    """A reason flag's reason lands in the merge commit (lift_message), and GitHub closes an issue that a commit names after a closing keyword.
    So a reason with a closing keyword before an issue ref is refused, after argparse and before the lock, any host read and any write.
    The refusal gives the reword example and never prints the closing form. A closing word before an issue URL is refused the same way. A keyword with no ref or URL right after it is allowed."""
    FLAGS = ("--base-red-ok", "--undo-check-unknown-ok")
    NINE = ("close", "closes", "closed", "fix", "fixes", "fixed", "resolve", "resolves", "resolved")
    REFUSED = ([f"{word} #2390" for word in NINE]
               + ["FiXeS #2390", "CLOSED #2390", "rEsOlVeS #2390", "fixes: #2390", "fixes:#2390", "fixes#2390", "Resolves:   #2390",
                  "fixes swlshiv/claude-settings#2390", "closes owner/repo#2390", "base red; this fixes #2390 too",
                  "fixes   #2390", "fixes : #2390", "fixes\t#2390", "fixes\n#2390"])
    REFUSED_URL = ([f"{word} https://github.com/o/r/issues/2390" for word in NINE]
                   + ["Fixes: https://github.com/o/r/issues/2390", "resolves http://github.com/o/r/issues/2390",
                      "closed www.github.com/o/r/issues/2390", "fix https://github.com/o/r/pull/2390",
                      "fixes https://www.github.com/o/r/issues/2390", "closes:https://github.com/swlshiv/claude-settings/issues/2390",
                      "base red; this fixes https://github.com/o/r/issues/2390 too"])
    ALLOWED = ("PR #2390", "#2390", "fix the base", "fix the base, see #2390", "prefixes #2390", "cause and fix: PR 2390",
               "see https://github.com/o/r/issues/2390", "fix https://example.com/issues/5",
               "fixtures/x#12", "prefix fixtures/x#12")
    REWORD = "cause and fix: PR 2390"  # the example the refusal gives
    LONG_RUN = " " * 20000  # the whitespace run after a keyword: one home for the long-run cases

    def refused_each(self, flag, reasons):
        """Each refused reason, given with `flag`, stops before the host read. The PR is CLOSED, so a run that reads it stops on a CLOSED line instead."""
        self.host.pr_state = "CLOSED"
        for reason in reasons:
            with self.subTest(flag=flag, reason=reason):
                reads = len(self.host.pr_calls)
                rc, out, err = self.run_args("7", "--confirm", flag, reason)
                self.assertEqual(len(self.host.pr_calls), reads, "the reason was not refused before the host read: the run read the PR")
                self.assertEqual(rc, 1, out + err)
                self.assertIn(self.REWORD, err, "the refusal does not give the reword example")
                self.assertRegex(err, r"(?i)reword", "the refusal does not say to reword the reason")
                self.assertIsNone(merge.CLOSE_FORM.search(out + err), "the refusal prints a closing keyword before an issue ref or URL")
                self.assertNotIn("Traceback", err)

    def refusal_writes_nothing(self, flag, reason="fixes #2390"):
        """A refused reason stops the run before the lock, the claim, the merge and any host read. The PR is OPEN and green, so a run that gets past the reason merges it."""
        reads, refs = len(self.host.pr_calls), self.refs()
        rc, out, err = self.run_args("7", "--confirm", flag, reason)
        self.assertEqual(len(self.host.pr_calls), reads, "the reason was not refused before the host read: the run read the PR")
        self.assertFalse(self.lock_ref(), "the reason was not refused before the lock: the run took the merge lock")
        self.assertEqual(self.refs(), refs, "the run pushed to origin before the reason was refused")
        self.assertEqual(rc, 1, out + err)

    def test_close_keyword_base_red_ok_refuses_each_closing_form_before_the_host_read(self):
        self.refused_each("--base-red-ok", self.REFUSED)

    def test_close_keyword_undo_check_unknown_ok_refuses_each_closing_form_before_the_host_read(self):
        self.refused_each("--undo-check-unknown-ok", self.REFUSED)

    def test_close_keyword_base_red_ok_refuses_each_closing_issue_url_before_the_host_read(self):
        self.refused_each("--base-red-ok", self.REFUSED_URL)

    def test_close_keyword_undo_check_unknown_ok_refuses_each_closing_issue_url_before_the_host_read(self):
        self.refused_each("--undo-check-unknown-ok", self.REFUSED_URL)

    def test_close_keyword_base_red_ok_refused_reason_takes_no_lock_and_writes_nothing(self):
        self.refusal_writes_nothing("--base-red-ok")

    def test_close_keyword_undo_check_unknown_ok_refused_reason_takes_no_lock_and_writes_nothing(self):
        self.refusal_writes_nothing("--undo-check-unknown-ok")

    def test_close_keyword_base_red_ok_refused_issue_url_takes_no_lock_and_writes_nothing(self):
        self.refusal_writes_nothing("--base-red-ok", "fixes https://github.com/o/r/issues/2390")

    def test_close_keyword_undo_check_unknown_ok_refused_issue_url_takes_no_lock_and_writes_nothing(self):
        self.refusal_writes_nothing("--undo-check-unknown-ok", "fixes https://github.com/o/r/issues/2390")

    def reaches_host_read(self, *flag_reasons):
        """A run with these flag and reason pairs is not refused, so it reaches the PR's state read. The caller sets the PR CLOSED, so the run stops on the CLOSED line."""
        reads = len(self.host.pr_calls)
        rc, out, err = self.run_args("7", "--confirm", *flag_reasons)
        self.assertGreater(len(self.host.pr_calls), reads, "the reason was refused before the host read")
        self.assertIn("CLOSED", err, "the run did not reach the PR's state read")
        self.assertNotRegex(err, r"(?i)reword", "an allowed reason got the reword refusal")

    def test_close_keyword_allowed_reasons_reach_the_host_read_for_both_flags(self):
        # the controls: a reason with no closing form before a ref is not refused, so the run goes on to read the PR, which is CLOSED here
        self.host.pr_state = "CLOSED"
        for flag in self.FLAGS:
            for reason in self.ALLOWED:
                with self.subTest(flag=flag, reason=reason):
                    self.reaches_host_read(flag, reason)

    def test_close_keyword_pattern_has_no_adjacent_whitespace_repeats(self):
        # the cause: two repeats that both take the same whitespace run, with nothing required between them. A search backtracks over the run once for each split between them.
        found = adjacent_whitespace_repeats(merge.CLOSE_FORM.pattern)
        self.assertEqual(found, [], f"the closing-form pattern has two repeats that take the same whitespace run, with nothing required between them: {found}")

    def test_close_keyword_repeat_check_flags_each_respelling_and_passes_the_group_form(self):
        # the check's own pins, read from the parsed text: each two-run respelling is flagged, and the group form is not
        for pattern in (r"\s*:?\s*", r"\s*:{0,1}\s*", r"\s*[:-]?\s*"):
            with self.subTest(pattern=pattern):
                self.assertTrue(adjacent_whitespace_repeats(pattern), "the check does not flag a two-run respelling")
        self.assertEqual(adjacent_whitespace_repeats(r"\s*(?::\s*)?"), [], "the check flags the group form, which takes one run")

    def test_close_keyword_long_whitespace_run_keeps_its_result(self):
        # result only, no timing: a closing word with a long run and no ref after it is allowed, and the same run before a ref is refused
        cases = (("keyword, run, no ref", "fixes" + self.LONG_RUN + "x"),
                 ("keyword, run, #-less ref", "fixes" + self.LONG_RUN + "2390"),
                 ("bare keyword, run", "fix" + self.LONG_RUN),
                 ("keyword, run, colon, run, no ref", "fixes" + self.LONG_RUN[:10000] + ":" + self.LONG_RUN[:10000] + "x"))
        for label, text in cases:
            with self.subTest(case=label):
                self.assertIsNone(merge.CLOSE_FORM.search(text), "a closing word with a long run and no issue ref after it was refused")
        self.assertIsNotNone(merge.CLOSE_FORM.search("fixes" + self.LONG_RUN + "#2390"), "a closing word with a long run before an issue ref was allowed")

HEAD_RUNS_READ = "GET actions/runs head_sha="  # calls.log's line for one head's runs read (Host.runs, a REST GET with head_sha); `gh run list` before


class GhHalf(Env):
    """Host against a `gh` shim on PATH. The shim merges into the local bare origin through the `other` clone."""
    def setUp(self):
        super().setUp()
        gh_case_setup(self)

    def set(self, **kw):
        p = os.path.join(self.state, "state.json")
        f = pathlib.Path(p)
        s = json.loads(f.read_text()) if f.exists() else {"other": self.other, "bare": self.bare, "checks_calls": 0}
        s.update(kw)
        f.write_text(json.dumps(s))

    def calls(self):
        p = pathlib.Path(self.state, "calls.log")
        return p.read_text() if p.exists() else ""  # a case that makes no gh call leaves no log

    def gh_host(self, required=("checks",), pause=None, ignore=None, minute=60, repo=None):
        def tick(s):
            self.ticks += 1
            self.paused.append(s)
            assert self.ticks < 200, "the wait never ended"
            self.now += s
            if s in RATE_LADDER:  # a rate wait: what the lock on origin says as the wait starts (the clock is already at the wait's end)
                cur = self.lock.read("main")
                self.at_pause.append((s, self.now, cur[1] if cur else None))
            if pause:
                pause()
        return merge.Host(required if required in ("protection", "none", "first-proof") else list(required), "main", minute=minute, now=lambda: self.now, pause=tick, ignore=ignore, repo=repo)

    def go(self, **kw):
        return self.run_merge("7", "--confirm", host=self.gh_host(**kw))

    def proven_parent(self, rows=None):
        """Teach the fake gh the commits a clean base merge's proof is read on: the PR head as it stands, and its first parent. A base merge the
        tool makes in the run has the lane's head as its parent, and a merge already on the head has the commit it merged onto, so both are taught.
        The fake gh answers a check read only for a sha a head read returned or the head ref, so the parent answers HTTP 422 until it is taught
        here. `rows`: the check rows the parent answers, when they differ from the head's own (sha_checks). -> the parent's sha."""
        sh(self.other, "git", "fetch", "-q", "origin")
        head = sh(self.other, "git", "rev-parse", "origin/feat")
        parent = sh(self.other, "git", "rev-parse", "origin/feat^1")
        self.set(shown=[head, parent], sha_checks={parent: rows} if rows else {})
        return parent

    def test_a_red_main_run_read_through_gh_merges_the_merge(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a PR may merge onto a red main, so the red run read through gh does not refuse it."""
        # the red-main check's REST reads through the real gh call: one page of main's runs for each judged event, then the red run's jobs
        push_base(self, {".github/workflows/checks.yml": MAIN_WORKFLOW})  # only a workflow file on main is judged
        self.proven_parent()  # the merge the tool makes on the head reads its proof on the lane's head, which the fake gh must know
        self.set(base_runs=[main_run(901, "failure")], base_jobs={"901": [main_job("scope", "success"), main_job("checks", "failure", 20)]})
        rc, out = self.go()
        self.assertEqual(rc, 0, out)
        self.assertIn("checks", out)
        want = sorted(f"GET actions/runs branch=main event={e} per_page=100" for e in merge.Host.BASE_EVENTS)  # one page of 100 for each judged event of events.json, asked by event=
        reads = {line for line in self.calls().splitlines() if line.startswith("GET actions/runs branch=main")}  # the flow reads main's runs more than once: the distinct requests are the check, and a created filter in one is a different request
        self.assertEqual(sorted(reads), want, "the red-main read is not one page of 100 per judged event")
        self.assertIn("PUT pulls/7/merge", self.calls(), "the red main refused the merge call (ruling Q5 v)")

    def red_main_then_merge(self, *flags, unreadable=False):
        """Main's latest run is red, the flags go on the --confirm, and the merge call is the fake gh's. -> (rc, out, fields of each merge call)."""
        push_base(self, {".github/workflows/checks.yml": MAIN_WORKFLOW})
        self.proven_parent()  # the merge the tool makes on the head reads its proof on the lane's head, which the fake gh must know
        self.set(base_runs=[main_run(901, "failure")], base_jobs={"901": [main_job("scope", "success"), main_job("checks", "failure", 20)]})
        with contextlib.ExitStack() as stack:
            if unreadable:
                stack.enter_context(UnknownOverride.unreadable(self))
            rc, out = self.run_merge("7", "--confirm", *flags, host=self.gh_host())
        return rc, out, self.gh_state("merge_fields") or []

    def test_a_red_main_merge_writes_no_lift_into_its_commit_message(self):
        """Re-pointed by ruling Q5 v (owner, chat, 10:42 CST Nov 20, 2026): a red main needs no lift, so the merge commit message records no red lift."""
        rc, out, fields = self.red_main_then_merge("--base-red-ok", "this batch carries the checks fix")
        self.assertEqual(rc, 0, out)
        self.assertEqual(len(fields), 1, "the merge call was sent once, so the fields below are its")
        self.assertNotIn("Reason flag: --base-red-ok", fields[0].get("commit_message", ""), "a red main lift is written into the merge commit message (ruling Q5 v)")

    def test_each_lift_writes_its_own_line_into_the_merge_commit_message(self):
        # both flags are given on a red main, and an unreadable history. --base-red-ok lifts nothing there, because a PR merges onto a red main
        # (ruling Q5 v), so only the undo flag lifts a check and writes its line
        rc, out, fields = self.red_main_then_merge("--base-red-ok", "this batch carries the checks fix", "--undo-check-unknown-ok", "octopus read it", unreadable=True)
        self.assertEqual(rc, 0, out)
        self.assertEqual(len(fields), 1, "the merge call was sent once, so the fields below are its")
        self.assertIn("commit_message", fields[0], "the undo lift is written into the merge commit message")
        self.assertEqual(set(fields[0]["commit_message"].splitlines()), {"Reason flag: --undo-check-unknown-ok: octopus read it"})

    def test_no_commit_message_when_the_flags_lift_no_check(self):
        # the flags are given, but the base is green and the history readable: nothing is lifted, so GitHub's default message stays
        rc, out = self.run_merge("7", "--confirm", "--base-red-ok", "not needed here", "--undo-check-unknown-ok", "not needed here", host=self.gh_host())
        self.assertEqual(rc, 0, out)
        fields = self.gh_state("merge_fields") or []
        self.assertEqual(len(fields), 1, "the merge call was sent once, so the fields below are its")
        self.assertNotIn("commit_message", fields[0], "no check was lifted, so the merge carries no commit message")

    def test_no_commit_message_without_a_flag(self):
        rc, out = self.run_merge("7", "--confirm", host=self.gh_host())
        self.assertEqual(rc, 0, out)
        fields = self.gh_state("merge_fields") or []
        self.assertEqual(len(fields), 1, "the merge call was sent once, so the fields below are its")
        self.assertNotIn("commit_message", fields[0], "no flag was given, so the merge carries no commit message")

    def test_the_dropped_lane_lift_is_written_into_the_merge_commit_message(self):
        # the dropped-lane check's read is lifted by the same flag, so its line goes into the merge call too
        lane_batch(self, "lane1", "lane2")
        with CutLanes.first_lane_log_fails(self):
            rc, out = self.run_merge("7", "--confirm", "--undo-check-unknown-ok", "octopus read it", host=self.gh_host())
        self.assertEqual(rc, 0, out)
        self.assertIn("dropped-lane check UNKNOWN", out)  # the scope: the lift happened
        fields = self.gh_state("merge_fields") or []
        self.assertEqual(len(fields), 1, "the merge call was sent once, so the fields below are its")
        self.assertIn("commit_message", fields[0], "the dropped-lane lift is written into the merge commit message")
        self.assertEqual(set(fields[0]["commit_message"].splitlines()), {"Reason flag: --undo-check-unknown-ok: octopus read it"})

    def test_a_silent_undo_read_the_merge_run_lifts_by_the_reason_flag_is_written_into_the_merge_commit_message(self):
        # The claim run reads the history and stops. The merge run's first read cannot read the history, and the flag lifts it. The
        # merge run's read after the wait is the memo, not a second read, so this first read is the one that lifts: its line is the one the
        # merge call must carry.
        reason = "history read by hand after the wait"
        with UnknownOverride.unreadable_read(self, run=1, read=1):
            rc, out = self.run_merge("7", "--confirm", "--undo-check-unknown-ok", reason, host=self.gh_host())
        self.assertEqual(rc, 0, out)
        self.assertIn("pushed to feat", out, "the claim run stopped at its claim")
        # the merge run calls undo_check twice; the memo keeps the Unknown, so both calls say the lift. The commit message holds it once.
        self.assertEqual(self.per_run_count(f"--undo-check-unknown-ok, reason: {reason}"), [0, 2], "the lift is logged by the merge run's two undo_check calls")
        fields = self.gh_state("merge_fields") or []
        self.assertEqual(len(fields), 1, "the merge call was sent once, so the fields below are its")
        self.assertIn("commit_message", fields[0], "the lift of the merge run's read is written into the merge commit message")
        self.assertEqual(set(fields[0]["commit_message"].splitlines()), {f"Reason flag: --undo-check-unknown-ok: {reason}"})

    def test_open_pulls_lists_the_open_pr_heads_past_ghs_default_of_30(self):
        # A list read stops at its first page (30 rows by default) unless it asks for 100 a page and every page. A head past row 30 would be missed.
        # Each head comes with its sha and its PR's base, {name: (sha, base)}, read from the rows open_pulls returns.
        self.set(open_prs=[["lane2", "a" * 40, "main"], ["agent/lane1", "b" * 40, "release/1.0"]])
        got = {d["head"]["ref"]: (d["head"]["sha"], d["base"]["ref"]) for d in self.gh_host().open_pulls()}
        self.assertEqual(got, {"lane2": ("a" * 40, "main"), "agent/lane1": ("b" * 40, "release/1.0")})
        calls = self.calls()
        for part in (LIST_CALL, "state=open", "per_page=100"):  # one page holds 100 at most, so the read asks for each page by number
            self.assertIn(part, calls)

    def test_a_failed_open_pr_read_is_never_an_empty_set(self):
        # An empty set means no PR is open, and every lane would go. A failure stops (merge.Stop) or answers None.
        self.set(open_pulls_fail="HTTP 404: Not Found")
        try:
            got = self.gh_host().open_pulls()
        except merge.Stop:
            return
        self.assertIsNone(got)

    def test_the_pr_body_gh_reports_reaches_the_silent_undo_check_at_preview(self):
        # Host.pr reads the body in its read of the pull request (GET pulls/7), so a Drops-lines line in the body excuses its path.
        SilentUndo.stale_feat(self)
        self.set(body="Drops-lines: docs/decisions/first.md -- the lines are dead")
        rc, out = self.run_merge("7", host=self.gh_host())
        self.assertEqual(rc, 0, out)
        self.assertIn("ALLOWED docs/decisions/first.md: the lines are dead", out)
        self.assertIn("GET pulls/7", self.calls())

    def test_a_batch_without_lanes_reads_no_open_pr_list_after_the_merge(self):
        # No batch brake is left to read the open pull list, so a merge reads none after its PUT: nothing cuts a batch's lanes after a merge.
        rc, out = self.go()
        self.assertEqual(rc, 0, out)
        lines = self.calls().splitlines()
        put = next(i for i, l in enumerate(lines) if l.startswith(MERGE_CALL))
        self.assertEqual([l for l in lines[put + 1:] if l.startswith(LIST_CALL)], [], self.calls())

    def other_pr(self, runs, rows=(), ignore=None):
        """Pull request 8 on main, ready, with its own check rows and workflow runs: the other ready pull request a confirm must not wait on. -> the Host for run_merge."""
        other = "c" * 40
        self.set(open_prs=[["feat2", other, "main", 8]], other_rows={other: list(rows)}, other_runs={other: list(runs)})
        return self.gh_host(ignore=ignore)

    def test_confirm_merges_when_the_other_pr_workflows_have_finished(self):
        rc, out = self.run_merge("7", "--confirm", host=self.other_pr(runs=[("ci-checks", "completed", "success")], rows=[("checks", "pass", "")]))
        self.assertEqual(rc, 0, out)
        self.assertIn("PUT pulls/7/merge", self.calls())

    def test_confirm_merges_past_an_ignored_running_workflow_on_another_ready_pr(self):
        rc, out = self.run_merge("7", "--confirm", host=self.other_pr(runs=[("sync", "in_progress", None)], rows=[("checks", "pass", "")],
                                                                      ignore={"sync": "the sync job is advisory"}))
        self.assertEqual(rc, 0, out)
        self.assertIn("PUT pulls/7/merge", self.calls())

    def test_confirm_merges_while_another_ready_pr_has_a_required_check_pending(self):
        # Each ready pull request merges on its own required checks, so a pending required check on another ready pull request holds no merge.
        rc, out = self.run_merge("7", "--confirm", host=self.other_pr(runs=[], rows=[("checks", "pending", "")]))
        self.assertEqual(rc, 0, out)
        self.assertIn("PUT pulls/7/merge", self.calls())

    def test_5_base_aware_protection_mode_reads_the_protection_of_the_base(self):
        sh(self.other, "git", "fetch", "-q", "origin")
        sh(self.other, "git", "push", "-q", "origin", "origin/main:refs/heads/integ")
        self.set(base="integ", contexts=["checks"])
        self.host = None  # run_merge then lets main() build the real Host from the config
        self.run_merge("7")
        calls = self.calls()
        self.assertIn("branches/integ/protection/required_status_checks", calls)
        self.assertNotIn("branches/main/protection", calls)

    def reverted(self):
        return "id: pending" in self.show("feat", "docs/decisions/second.md")

    def gh_state(self, key):
        return json.loads(pathlib.Path(self.state, "state.json").read_text()).get(key)

    def feat_subjects(self):
        sh(self.co, "git", "fetch", "-q", "origin")
        return sh(self.co, "git", "log", "origin/feat", "--format=%s")

    def test_a_network_error_on_the_wait_read_is_retried_and_the_merge_goes_on(self):
        self.set(view_fail={"n": 1, "msg": NET_TLS, "after": self.head()})  # the first read after the claim push fails
        rc, out = self.go()
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.gh_state("view_failed"), 1)
        self.assertIn(MERGE_CALL, self.calls())
        self.assertNotIn("reverted on", out)
        self.assertEqual(self.claims("main"), 1)
        self.assertIn("id: D-002", self.show("main", "docs/decisions/second.md"))
        self.assertFalse(self.lock_ref())

    def test_three_network_errors_are_retried_and_the_fourth_try_goes_through(self):
        self.set(view_fail={"n": 3, "msg": NET_TLS, "after": self.head()})  # the boundary of "up to 3 times"
        rc, out = self.go()
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.gh_state("view_failed"), 3)
        self.assertNotIn("reverted on", out)
        self.assertIn("id: D-002", self.show("main", "docs/decisions/second.md"))

    def test_four_network_errors_stop_the_merge_and_keep_the_claim(self):
        self.set(view_fail={"n": 4, "msg": NET_TLS, "after": self.head()})
        rc, out = self.go()
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.gh_state("view_failed"), 4, out)  # one try and three retries, then stop: no fifth try
        self.assertIn("network", out.lower())
        self.assertIn("TLS handshake timeout", out)
        self.assertNotIn("reverted on", out)
        self.assertNotIn("Revert", self.feat_subjects())  # the claim stands on the branch
        self.assertIn("Claim record numbers", self.feat_subjects())
        self.assertFalse(self.reverted())
        self.assertNotIn(MERGE_CALL, self.calls())
        self.assertFalse(self.lock_ref())
        self.set(view_fail=None)  # the network is back: the next run resumes the claim and merges
        rc, out = self.go()
        self.assertEqual(rc, 0, out)
        self.assertIn("resumed", out)
        self.assertEqual(self.claims("main"), 1)

    def test_a_real_refusal_of_the_merge_reverts_the_claim_and_is_not_retried(self):
        self.set(merge_replies=[[PLAIN_403_API, False]])  # the merge call, after the claim push, answers a plain 403: refused, not a network stop
        rc, out = self.go()
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.calls().count(MERGE_CALL), 1, out)  # tried once
        self.assertIn("reverted on feat", out)
        self.assertTrue(self.reverted())
        self.assertFalse(self.lock_ref())

    def test_a_lost_merge_reply_then_not_mergeable_reads_merged_and_carries_on(self):
        self.set(merge_replies=[[NET_TLS, True], [NOT_MERGEABLE, False]])  # the merge lands, its reply is lost
        rc, out = self.go()
        self.assertEqual(rc, 0, out)
        self.assertNotIn("reverted on", out)
        self.assertEqual(self.calls().count(MERGE_CALL), 1)  # the check reads MERGED at this head: no resend (retry-net-method-safe, option c)
        self.assertIn(STATE_READ, self.calls())  # the PR state is read, and it says MERGED
        self.assertEqual(self.claims("main"), 1)
        self.assertIn("id: D-002", self.show("main", "docs/decisions/second.md"))
        self.assertFalse(self.lock_ref())

    def test_a_lost_merge_reply_then_404_reads_merged_and_carries_on(self):
        self.set(merge_replies=[[NET_TLS, True], [NOT_FOUND, False]])  # the merge lands, its reply is lost
        rc, out = self.go()
        self.assertEqual(rc, 0, out)
        self.assertNotIn("reverted on", out)
        self.assertEqual(self.calls().count(MERGE_CALL), 1)  # the check reads MERGED: no resend
        self.assertIn(STATE_READ, self.calls())
        self.assertEqual(self.claims("main"), 1)
        self.assertIn("id: D-002", self.show("main", "docs/decisions/second.md"))
        self.assertFalse(self.lock_ref())

    def test_a_plain_already_merged_answer_on_the_first_merge_reads_the_state_and_carries_on(self):
        self.set(merge_replies=[[NOT_MERGEABLE, True]])  # no network error before it
        rc, out = self.go()
        self.assertEqual(rc, 0, out)
        self.assertNotIn("reverted on", out)
        self.assertEqual(self.calls().count(MERGE_CALL), 1)
        self.assertIn(STATE_READ, self.calls())
        self.assertEqual(self.claims("main"), 1)
        self.assertIn("id: D-002", self.show("main", "docs/decisions/second.md"))
        self.assertFalse(self.lock_ref())

    def test_a_red_check_named_eof_is_a_refusal_not_a_network_retry(self):
        self.set(checks_seq=[[("checks", "pass", ""), ("EOF lint", "fail", "https://x/y")]])  # "EOF" in the JSON must not match the network pattern
        rc, out = self.go()
        self.assertEqual(self.paused, [], out)  # no retry, so no pause
        self.assertEqual(rc, 1, out)
        self.assertIn("a check is red: EOF lint: fail", out)
        self.assertNotIn("network", out.lower())
        self.assertNotIn(MERGE_CALL, self.calls())
        self.assertEqual(self.claims("feat"), 0)  # refused before the claim push

    def test_a_network_error_on_the_merge_reads_merged_and_carries_on(self):
        self.set(merge_replies=[[NET_TLS, True], [NET_TLS, False]])  # the first merge lands, its reply is lost
        rc, out = self.go()
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.calls().count(MERGE_CALL), 1)  # the check reads MERGED: no resend
        self.assertIn(STATE_READ, self.calls())
        self.assertNotIn("reverted on", out)
        self.assertEqual(self.claims("main"), 1)
        self.assertIn("id: D-002", self.show("main", "docs/decisions/second.md"))
        self.assertFalse(self.lock_ref())

    def test_four_network_errors_on_the_merge_with_the_pr_open_stop_without_a_revert(self):
        self.set(merge_replies=[[NET_TLS, False]])  # nothing lands: four calls, all lost, and the PR reads OPEN after each
        rc, out = self.go()
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.calls().count(MERGE_CALL), 4)
        self.assertIn(STATE_READ, self.calls())  # the PR state is read: OPEN
        self.assertNotIn("reverted on", out)
        self.assertIn("network", out.lower())
        self.assertIn("Claim record numbers", self.feat_subjects())  # the claim stays
        self.assertFalse(self.lock_ref())

    def go_with_fetch_after_push(self, msg):
        """The fetch of main after the claim push fails with `msg`. -> (rc, out)."""
        real_git, real_push = merge.git, merge.push_branch
        pushed = []
        def push(wt, branch, **kw):
            pushed.append(branch)
            return real_push(wt, branch, **kw)
        def git_fails(cwd, *a, input=None):
            if pushed and a[:2] == ("fetch", "-q") and a[-1] == "+refs/heads/main:refs/remotes/origin/main":
                return 1, msg
            return real_git(cwd, *a, input=input)
        with unittest.mock.patch.object(merge, "push_branch", push), unittest.mock.patch.object(merge, "git", git_fails):
            return self.go()

    def test_a_git_fetch_network_error_after_the_claim_push_stops_without_a_revert(self):
        rc, out = self.go_with_fetch_after_push(NET_TLS)  # the fetch of main loses its network
        self.assertEqual(rc, 1, out)
        self.assertNotIn("reverted on", out)
        self.assertNotIn(MERGE_CALL, self.calls())
        self.assertIn("network", out.lower())
        self.assertIn("Claim record numbers", self.feat_subjects())  # the claim stays
        self.assertFalse(self.lock_ref())

    def test_a_git_fetch_could_not_resolve_host_after_the_claim_push_stops_without_a_revert(self):
        rc, out = self.go_with_fetch_after_push(NET_HOST)
        self.assertNotIn("reverted on", out)
        self.assertEqual(rc, 1, out)
        self.assertNotIn(MERGE_CALL, self.calls())
        self.assertIn("Claim record numbers", self.feat_subjects())  # the claim stays
        self.assertFalse(self.lock_ref())

    def lost_reply_reads_merged(self, msg):
        """The merge lands, its reply is `msg`, and the retries are lost too. The PR reads MERGED at the proven head: carry on."""
        self.set(merge_replies=[[msg, True], [msg, False]])
        rc, out = self.go()
        self.assertEqual(rc, 0, out)
        self.assertNotIn("reverted on", out)
        self.assertIn(STATE_READ, self.calls())  # the PR state is read
        self.assertEqual(self.claims("main"), 1)
        self.assertIn("id: D-002", self.show("main", "docs/decisions/second.md"))
        self.assertFalse(self.lock_ref())

    def test_a_lost_merge_reply_with_a_wsarecv_error_reads_merged_and_carries_on(self):
        self.lost_reply_reads_merged(NET_WSARECV)

    def test_a_network_error_then_a_real_not_mergeable_reply_reverts_the_claim(self):
        self.set(merge_replies=[[NET_TLS, False], [NOT_MERGEABLE, False]])  # the PR reads OPEN, so the merge is resent and gets a real refusal
        rc, out = self.go()
        self.assertIn("reverted on feat", out)
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.calls().count(MERGE_CALL), 2)  # the refusal is not retried
        self.assertTrue(self.reverted())
        self.assertFalse(self.lock_ref())

    def test_already_merged_at_another_head_is_not_this_runs_merge_and_stops_without_a_revert(self):
        before = self.head()  # the branch head before the claim push: not the proven sha
        self.set(merge_replies=[[NOT_MERGEABLE, True]], state_head=before)
        rc, out = self.go()
        self.assertNotIn("reverted on", out)
        self.assertEqual(rc, 1, out)
        self.assertIn(STATE_READ, self.calls())
        self.assertIn("Claim record numbers", self.feat_subjects())  # the claim stays
        self.assertFalse(self.lock_ref())

    def test_already_merged_then_a_plain_state_read_failure_reverts_nothing(self):
        self.set(merge_replies=[[NOT_MERGEABLE, False]],
                 state_read_fail=NOT_FOUND)
        rc, out = self.go()
        self.assertNotIn("reverted on", out)
        self.assertEqual(rc, 1, out)
        self.assertIn(STATE_READ, self.calls())
        self.assertIn("Claim record numbers", self.feat_subjects())  # the claim stays
        self.assertFalse(self.lock_ref())

    # ---- only a proven refusal reverts the claim

    def test_a_merge_that_exits_zero_while_the_pr_reads_open_stops_without_a_revert(self):
        self.set(merge_replies=[["", False, 0]])  # gh exits 0 and says nothing; nothing landed; the PR reads OPEN
        rc, out = self.go()
        self.assertNotIn("reverted on", out)
        self.assertEqual(rc, 1, out)
        self.assertIn(STATE_READ, self.calls())
        self.assertIn("Claim record numbers", self.feat_subjects())  # the claim stays
        self.assertFalse(self.lock_ref())

    def required_read_fails_before_the_claim(self, msg, rate=False):
        """The required-checks read fails with `msg` at its one read under the lock, before the claim. Retried 3 times, then a stop: nothing claimed.
        `rate`: msg is a rate limit, and the run waits the whole ladder (see rate_waits_the_whole_ladder)."""
        self.set(contexts=["checks"], api_fail={"msg": msg, "after_checks": 0})
        rc, out = self.go(required="protection")
        self.assertNotIn("reverted on", out)
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.gh_state("api_failed"), 4, out)  # one try and three retries
        if rate:
            self.rate_waits_the_whole_ladder(out)
        self.assertNotIn("Claim record numbers", self.feat_subjects())  # nothing claimed: the required names are read before the claim
        self.assertFalse(self.lock_ref())

    def test_a_required_check_read_with_gh_server_error_502_stops_before_the_claim(self):
        self.required_read_fails_before_the_claim("gh: Server Error (HTTP 502)")

    def merge_reply_is_retried_then_stops(self, msg, rate=False):
        """Every merge try answers `msg` and nothing lands: a network-class error, checked (the PR reads OPEN), retried 3 times, then a stop. The PR reads OPEN: no revert. `rate`: msg is a rate limit, and the run waits the whole ladder (see rate_waits_the_whole_ladder)."""
        self.set(merge_replies=[[msg, False]])
        rc, out = self.go()
        self.assertNotIn("reverted on", out)
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.calls().count(MERGE_CALL), 4, out)  # one try and three retries
        if rate:
            self.rate_waits_the_whole_ladder(out, trailing=(merge.NET_PAUSE,))  # the merge reply left the PR open: one re-read of main, one NET_PAUSE
        self.assertIn(STATE_READ, self.calls())
        self.assertIn("Claim record numbers", self.feat_subjects())  # the claim stays
        self.assertFalse(self.lock_ref())

    def test_a_merge_reply_server_error_502_is_retried_after_a_check_then_stops_without_a_revert(self):  # the PR reads OPEN each time: nothing landed, so each resend is safe (retry-net-method-safe, option c)
        self.merge_reply_is_retried_then_stops(rest_err(502, "Server Error"))

    def fetch_fails_after_the_claim_push(self, msg):
        """The fetch of main after the claim push fails with `msg`, a network-class error: the claim stays, nothing is reverted."""
        rc, out = self.go_with_fetch_after_push(msg)
        self.assertNotIn("reverted on", out)
        self.assertEqual(rc, 1, out)
        self.assertNotIn(MERGE_CALL, self.calls())
        self.assertIn("Claim record numbers", self.feat_subjects())  # the claim stays
        self.assertFalse(self.lock_ref())

    def test_a_git_fetch_http2_stream_error_after_the_claim_push_stops_without_a_revert(self):
        self.fetch_fails_after_the_claim_push("fatal: unable to access 'https://github.com/swlshiv/claude-settings/': HTTP/2 stream 1 was not closed cleanly: INTERNAL_ERROR (err 2)")

    # ---- a read that could not run after the claim push keeps the claim (standing-merge-grant: only a proven refusal reverts it)

    def after_the_claim(self, gh=None, git_call=None, **gh_kw):
        """Run the merge with the seams wrapped, so each answer applies only once the claim is pushed: `gh(args)` answers a `gh` call,
        `git_call(args)` answers a git call made by the git helper (args after the repo path). None from an answer lets the real call run.
        -> (rc, out, the claim's sha on origin)."""
        real_sh, real_git, real_push = merge.sh, merge.git, merge.push_branch
        claimed = []
        def push(wt, branch, **kw):
            r = real_push(wt, branch, **kw)
            claimed.append(self.head(branch))
            return r
        def sh_answer(args, *a, **k):
            reply = gh(args) if gh and claimed and args[0] == "gh" else None
            return reply if reply is not None else real_sh(args, *a, **k)
        def git_answer(cwd, *a, input=None):
            reply = git_call(a) if git_call and claimed else None
            return reply if reply is not None else real_git(cwd, *a, input=input)
        with unittest.mock.patch.object(merge, "push_branch", push), unittest.mock.patch.object(merge, "sh", sh_answer), \
                unittest.mock.patch.object(merge, "git", git_answer):
            rc, out = self.go(**gh_kw)
        return rc, out, (claimed[0] if claimed else None)

    def test_a_gh_timeout_during_the_checks_wait_stops_unknown_and_keeps_the_claim(self):
        def timed_out(args):
            raise subprocess.TimeoutExpired(args, 30)
        rc, out, claim = self.after_the_claim(gh=timed_out)
        assert_unknown_stop_keeps_the_claim(self, rc, out, claim)
        self.assertNotIn(MERGE_CALL, self.calls())

    def test_a_pr_read_with_a_non_network_error_before_the_claim_stops_and_claims_nothing(self):
        self.set(view_fail={"n": 1, "msg": "gh: could not read the pull request: the reply was cut short", "after": "0" * 40})  # the first read fails
        before = self.head()
        rc, out = self.go()
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.gh_state("view_failed"), 1, out)
        self.assertIn("cut short", out)
        self.assertEqual(self.head(), before, out)  # nothing claimed or pushed
        self.assertNotIn(MERGE_CALL, self.calls())
        self.assertFalse(self.lock_ref())

    def test_a_pr_read_with_a_json_error_after_the_claim_push_stops_unknown_and_keeps_the_claim(self):
        def unparsable(args):
            return (0, "{") if route_of(args).endswith("/pulls/7") else None  # gh exits 0 and prints a reply that is not JSON
        rc, out, claim = self.after_the_claim(gh=unparsable)
        assert_unknown_stop_keeps_the_claim(self, rc, out, claim)
        self.assertNotIn(MERGE_CALL, self.calls())

    def test_an_os_error_on_a_gh_read_after_the_claim_push_stops_unknown_and_keeps_the_claim(self):
        def no_gh(args):
            raise OSError(5, "Input/output error")
        rc, out, claim = self.after_the_claim(gh=no_gh)
        assert_unknown_stop_keeps_the_claim(self, rc, out, claim)
        self.assertNotIn(MERGE_CALL, self.calls())

    def test_a_base_fetch_with_a_non_network_error_after_the_claim_push_stops_unknown_and_keeps_the_claim(self):
        def fetch_of_main(a):
            if a[:2] == ("fetch", "-q") and a[-1] == "+refs/heads/main:refs/remotes/origin/main":
                return 1, "fatal: couldn't find remote ref refs/heads/main"
            return None
        rc, out, claim = self.after_the_claim(git_call=fetch_of_main)
        assert_unknown_stop_keeps_the_claim(self, rc, out, claim)
        self.assertNotIn(MERGE_CALL, self.calls())

    def test_a_merge_that_may_have_landed_with_an_unreadable_state_says_to_finish_by_hand(self):
        self.set(merge_replies=[[NET_TLS, True], [NET_TLS, False]],  # the merge lands, its reply and the retries are lost
                 state_read_fail=NOT_FOUND)
        rc, out = self.go()
        self.assertNotIn("reverted on", out)
        self.assertEqual(rc, 1, out)
        self.assertIn("by hand", out)  # the owner's next steps are named, not only "Run again"
        self.assertRegex(out, r"(?i)after-?merge")
        self.assertRegex(out, r"(?i)check (?:the|#7)")

    def test_a_real_first_refusal_reverts_the_claim_and_is_not_retried(self):  # pin: a proven refusal still reverts
        self.set(merge_replies=[[NOT_MERGEABLE, False]])
        rc, out = self.go()
        self.assertIn("reverted on feat", out)
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.calls().count(MERGE_CALL), 1)  # a refusal is not retried
        self.assertTrue(self.reverted())
        self.assertFalse(self.lock_ref())

    def test_a_runs_read_http_500_with_green_checks_is_a_network_error_not_not_green(self):
        # every check is green, the head's runs read answers HTTP 500
        self.set(runs_fail="HTTP 500: Internal Server Error (https://api.github.com/repos/o/r/actions/runs?head_sha=abc)")
        before = self.head()
        rc, out = self.go()
        # the unknown read's refusal prints GREEN_CITE, which says "not green", so only the red head's own phrase tells them apart
        self.assertNotIn("the head's own checks are not green", out)
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.calls().count(HEAD_RUNS_READ), 4, out)  # one try and three retries
        self.assertIn("network", out.lower())
        self.assertNotIn(MERGE_CALL, self.calls())
        self.assertEqual(self.head(), before)  # nothing claimed or pushed
        self.assertFalse(self.lock_ref())

    LOCK_MARGIN = 300  # seconds, written as a literal so these cases do not read merge.LOCK_MARGIN

    def rate_waits_the_whole_ladder(self, out, trailing=()):
        """A rate limit that never clears, under the lock (a rate wait is the exception to the lock's take expiry). The run waits
        the whole ladder, 60 + 300 + 900 s, and only then stops as a network error: it never stops for the lock. As each wait starts, the lock on origin
        (read there, never lock.until) already expires LOCK_MARGIN after the wait ends. The caller counts the gh calls: 4. A settle pause is no rate wait.
        `trailing`: the pauses this path takes after the ladder, in order. Only a merge reply that leaves the PR open takes one, the NET_PAUSE re-read
        of main (Host.main_merge_of); the other paths take none. Named, never filtered: a stray retry pause still fails the list."""
        self.assertEqual([s for s in self.paused if s != merge.SETTLE_SECONDS], RATE_LADDER + list(trailing), out)
        self.assertEqual([w[0] for w in self.at_pause], RATE_LADDER, out)
        for wait, ends, expiry in self.at_pause:
            self.assertIsNotNone(expiry, f"no lock on origin at the {wait} s wait")
            self.assertGreaterEqual(expiry, int(ends + self.LOCK_MARGIN), f"the lock expires at {expiry}, before the {wait} s wait (ends {ends}) plus the margin")
        self.assertIn("network", out.lower())  # the last try fails: the ordinary network stop, not a lock stop
        self.assertNotRegex(out, r"(?i)needs the merge lock extended|cannot extend")

    def runs_read_fails_wrapped(self, msg, rate=False):
        """Every check is green and the head's runs read fails with the wrapped line `msg`: a network error, retried 3 times, then a stop. Nothing is claimed.
        `rate`: msg is a rate limit, and the run waits the whole ladder (see rate_waits_the_whole_ladder)."""
        self.set(runs_fail=msg)
        before = self.head()
        rc, out = self.go()
        # the unknown read's refusal prints GREEN_CITE, which says "not green", so only the red head's own phrase tells them apart
        self.assertNotIn("the head's own checks are not green", out)
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.calls().count(HEAD_RUNS_READ), 4, out)  # one try and three retries
        if rate:
            self.rate_waits_the_whole_ladder(out)
        else:
            self.assertIn("network", out.lower())
        self.assertNotIn(MERGE_CALL, self.calls())
        self.assertEqual(self.head(), before)  # nothing claimed or pushed
        self.assertFalse(self.lock_ref())

    def test_a_wrapped_runs_read_http_502_is_a_network_error_retried_then_stopped(self):
        self.runs_read_fails_wrapped("failed to get runs: HTTP 502: 502 Bad Gateway (https://api.github.com/repos/o/r/actions/runs?head_sha=abc)")
        self.assertEqual(self.paused, [merge.NET_PAUSE] * 3)  # a plain network error waits the normal pause

    def test_a_wrapped_runs_read_http_429_is_a_network_error_retried_then_stopped(self):
        self.runs_read_fails_wrapped("failed to get runs: HTTP 429: Too Many Requests (https://api.github.com/repos/o/r/actions/runs?head_sha=abc)", rate=True)  # a 429 is a rate limit: the whole ladder, then the network stop

    # ---- a rate-limit 403 or a 429 is a network fault, never "not green" (RATE_LADDER)

    def test_a_runs_read_rate_limit_403_is_a_network_error_retried_then_stopped(self):
        self.runs_read_fails_wrapped(RATE_403, rate=True)  # 4 calls over the whole ladder, never "not green". Its request timestamp is no reset time.

    def test_a_runs_read_secondary_rate_limit_403_is_a_network_error_retried_then_stopped(self):
        self.runs_read_fails_wrapped(RATE_SECONDARY_403, rate=True)

    def test_a_runs_read_rate_limit_403_that_clears_on_the_retry_lets_the_merge_go_on(self):
        self.set(runs_fail_first=[RATE_403])
        rc, out = self.go()
        self.assertEqual(rc, 0, out)
        self.assertNotIn("not green", out)
        self.assertEqual(self.gh_state("runs_failed"), 1)
        self.assertEqual(self.paused[0], RATE_LADDER[0], self.paused)  # the first pause is the retry's
        self.assertEqual(self.claims("main"), 1)
        self.assertFalse(self.lock_ref())

    def test_a_retry_after_in_the_gh_text_never_changes_the_rate_wait(self):
        self.set(runs_fail_first=["Retry-After: 17\n" + RATE_403])
        rc, out = self.go()
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.paused[0], RATE_LADDER[0], self.paused)  # the header's 17 s is ignored

    def checks_read_fails(self, msg, n=99, rate=False):
        """Every check is green and the head's one checks read fails n times with `msg`. A network-class text: retried 3 times, then a stop.
        The read is the head's, before any claim, so the stop says the head's checks are unknown, never green. Nothing is claimed.
        `rate`: msg is a rate limit, and the run waits the whole ladder (see rate_waits_the_whole_ladder)."""
        self.set(checks_fail={"n": n, "msg": msg})
        before = self.head()
        rc, out = self.go()
        self.assertIn("the read of the head's checks is unknown", out)
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.gh_state("checks_failed"), 4, out)  # one try and three retries
        if rate:
            self.rate_waits_the_whole_ladder(out)
        else:
            self.assertIn("network", out.lower())
        self.assertNotIn(MERGE_CALL, self.calls())
        self.assertEqual(self.head(), before)  # nothing claimed or pushed
        self.assertFalse(self.lock_ref())

    def test_a_checks_read_http_429_is_a_network_error_retried_then_stopped(self):
        self.checks_read_fails(rest_err(429, "Too Many Requests"), rate=True)  # a 429 is a rate limit: the whole ladder, then the network stop

    def test_a_checks_read_secondary_rate_limit_403_is_a_network_error_retried_then_stopped(self):
        self.checks_read_fails(RATE_API_SECONDARY_403, rate=True)

    def test_a_checks_read_primary_rate_limit_403_is_a_network_error_retried_then_stopped(self):
        self.checks_read_fails(RATE_API_403, rate=True)  # owner's grant: it retries like the 403 (the GraphQL form of this text is gone with GraphQL)

    def test_a_retry_after_on_a_checks_429_never_changes_the_rate_wait(self):
        self.set(checks_fail={"n": 1, "msg": "Retry-After: 17\n" + rest_err(429, "Too Many Requests")})
        rc, out = self.go()
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.gh_state("checks_failed"), 1)
        self.assertEqual(self.paused[0], RATE_LADDER[0], self.paused)  # the header's 17 s is ignored

    def test_a_required_check_read_with_a_rate_limit_403_stops_before_the_claim(self):
        self.required_read_fails_before_the_claim(RATE_API_403, rate=True)  # `gh api` form: nothing claimed, 4 tries over the whole ladder, then the network stop

    def test_a_required_check_read_with_a_secondary_rate_limit_403_stops_before_the_claim(self):
        self.required_read_fails_before_the_claim(RATE_API_SECONDARY_403, rate=True)

    def test_a_merge_reply_secondary_rate_limit_403_is_retried_then_stops_without_a_revert(self):
        self.merge_reply_is_retried_then_stops(RATE_API_SECONDARY_403, rate=True)

    def spare_is_the_take(self):
        """The lock's spare is its take expiry, LOCK_TTL_SECONDS, as the rate-wait cases are sized. confirm's undo-check extension (UNDO_CHECK_LOCK_SECONDS)
        would lift the expiry to about 3900 s from the take, past the end of the 900 s rung, so no rung would need an extension. It is 0 here; its real
        value is pinned by test_confirm_extends_the_lock_for_3600_s_before_each_undo_check. confirm runs no debt-check extension."""
        patch = unittest.mock.patch.object(merge, "UNDO_CHECK_LOCK_SECONDS", 0)
        patch.start()
        self.addCleanup(patch.stop)

    def test_a_rate_wait_past_the_lock_spare_extends_the_lock_and_the_merge_goes_on(self):
        # the take holds the lock LOCK_TTL_SECONDS (1200 s) at any deadline: the 60 s and 300 s waits fit its spare, and the 900 s wait, which starts
        # about 360 s in, must extend it
        self.spare_is_the_take()
        self.set(merge_replies=[[RATE_API_SECONDARY_403, False]] * 3 + [["", True]])  # three rate-limited merge tries, then the merge lands
        rc, out = self.go()
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.calls().count(MERGE_CALL), 4, out)
        self.assertEqual([s for s in self.paused if s != merge.SETTLE_SECONDS], RATE_LADDER, out)  # no wait cut short, none past the cap
        self.assertEqual([w[0] for w in self.at_pause], RATE_LADDER, out)
        for wait, ends, expiry in self.at_pause:
            self.assertGreaterEqual(expiry, int(ends + self.LOCK_MARGIN), f"the lock expires at {expiry}, before the {wait} s wait (ends {ends}) plus the margin")
        self.assertGreater(self.at_pause[2][2], self.at_pause[0][2], "the 900 s wait left the published expiry where it was: the lock was not extended")
        self.assertNotIn("reverted on", out)
        self.assertEqual(self.claims("main"), 1)  # the claim landed with the merge
        self.assertFalse(self.lock_ref())  # released

    def test_a_plain_403_on_the_runs_read_is_a_refusal_not_retried_and_not_a_network_stop(self):  # (d): green before the lane, a guard
        self.set(runs_fail=PLAIN_403)
        before = self.head()
        rc, out = self.go()
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.calls().count(HEAD_RUNS_READ), 1, out)  # a refusal is not retried
        self.assertEqual(self.paused, [])  # no retry pause
        self.assertIn("HTTP 403", out)  # the refusal's own text
        self.assertNotIn("network", out.lower())
        self.assertNotIn(MERGE_CALL, self.calls())
        self.assertEqual(self.head(), before)
        self.assertFalse(self.lock_ref())

    def test_a_plain_403_on_the_required_check_read_stops_before_the_claim_and_is_not_retried(self):  # (d): a guard
        self.set(contexts=["checks"], api_fail={"msg": PLAIN_403_API, "after_checks": 0})
        rc, out = self.go(required="protection")
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.gh_state("api_failed"), 1, out)  # tried once
        self.assertNotIn("network", out.lower())
        self.assertNotIn("Claim record numbers", self.feat_subjects())  # refused at the required names' read, before any claim
        self.assertFalse(self.lock_ref())

    def test_a_merge_lock_read_that_fails_once_with_a_json_error_is_retried_and_the_run_goes_on(self):
        # Windows credential manager: ls-remote of the lock ref fails once, then works
        real_git = merge.git
        hits = []
        def flaky(cwd, *a, input=None):
            if a[:1] == ("ls-remote",) and a[-1] == "refs/heads/merge-lock/main" and not hits:
                hits.append(1)
                return 1, "unexpected end of JSON input"
            return real_git(cwd, *a, input=input)
        with unittest.mock.patch.object(merge, "git", flaky):
            rc, out = self.go()
        self.assertEqual(hits, [1])  # the first read failed
        self.assertNotIn("cannot read the merge lock", out)
        self.assertEqual(rc, 0, out)
        self.assertIn(MERGE_CALL, self.calls())
        self.assertEqual(self.claims("main"), 1)
        self.assertFalse(self.lock_ref())

    def test_a_refusal_whose_text_names_an_http_502_title_reverts_and_is_not_retried(self):
        self.set(merge_replies=[[rest_err(405, 'Pull Request is not mergeable: #7 "Fix (HTTP 502 retry)"'), False]])  # a real refusal; its text carries a 5xx-looking title
        rc, out = self.go()
        self.assertIn("reverted on feat", out)
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.calls().count(MERGE_CALL), 1)  # a refusal is not retried
        self.assertEqual(self.paused, [merge.NET_PAUSE], "the refusal reply was not read once more after one NET_PAUSE, or another wait was taken\n" + out)  # one re-read of main: the one pause before it
        self.assertTrue(self.reverted())
        self.assertFalse(self.lock_ref())

    # ---- the Nov 25 2026 incident (PRs 3888 and 3909): the merge call answered 405 "Merge already in progress" or 502, the pull request read OPEN,
    # and origin/main held the merge commit. Only a proven refusal reverts the claim (standing-merge-grant), so a reply with the PR OPEN is a refusal
    # unless main holds this head's merge.

    def merge_reply_with_pr_open(self, reply, lands, **kw):
        """The merge call answers `reply`; the merge lands on main when `lands`; the pull request reads OPEN after the call. -> (rc, out)."""
        self.set(merge_replies=[[reply, lands]], read_open_after_put=True, **kw)
        return self.go()

    def assert_merged_and_carries_on(self, rc, out):
        """The merge landed on main at this head: the run reads it as merged, prints the merged-as line, cuts the branch, and keeps the claim."""
        self.assertEqual(rc, 0, "a merge that landed on main at this head was not read as merged\n" + out)
        self.assertNotIn("reverted on", out, "the claim was reverted though main holds this head's merge\n" + out)
        self.assertIn("merge: #7 merged as ", out, "no merged-as line: the run did not read the merge as landed\n" + out)
        self.assertEqual(self.calls().count(MERGE_CALL), 1, "the merge that landed on main was sent again")
        self.assertNotIn("refs/heads/feat", self.refs(), "the after-merge step did not cut the branch")
        self.assertEqual(self.claims("main"), 1, "the claim is not on main")
        self.assertFalse(self.lock_ref(), "the merge lock was not released")

    def test_a_405_merge_in_progress_with_the_pr_open_and_main_holding_the_head_merge_reads_merged_and_carries_on(self):
        rc, out = self.merge_reply_with_pr_open(rest_err(405, "Merge already in progress"), True)
        self.assert_merged_and_carries_on(rc, out)

    def test_a_502_merge_reply_with_the_pr_open_and_main_holding_the_head_merge_reads_merged_and_is_not_resent(self):
        rc, out = self.merge_reply_with_pr_open(rest_err(502, "Server Error"), True)
        self.assert_merged_and_carries_on(rc, out)

    def test_a_405_merge_in_progress_with_the_pr_open_and_main_without_the_head_stays_a_refusal(self):  # control: green now and after
        rc, out = self.merge_reply_with_pr_open(rest_err(405, "Merge already in progress"), False)
        self.assertEqual(rc, 1, out)
        self.assertIn("reverted on feat", out)
        self.assertEqual(self.calls().count(MERGE_CALL), 1, out)  # a refusal is not retried
        self.assertTrue(self.reverted())
        self.assertFalse(self.lock_ref())

    def test_a_405_merge_in_progress_whose_main_holds_another_commit_of_the_branch_stays_a_refusal(self):  # control: green now and after
        before = self.head()  # the branch head before the claim push: a commit of this branch that is not the proven head
        rc, out = self.merge_reply_with_pr_open(rest_err(405, "Merge already in progress"), True, lands_sha=before)
        self.assertEqual(rc, 1, out)
        self.assertIn("reverted on feat", out)
        self.assertTrue(self.reverted())
        self.assertFalse(self.lock_ref())

    def test_a_405_merge_in_progress_whose_read_of_main_fails_is_unknown_and_never_reads_merged(self):  # control: green now and after
        self.set(merge_replies=[[rest_err(405, "Merge already in progress"), True]], read_open_after_put=True)  # the merge landed on main
        real_git = merge.git
        def git_fails_after_the_merge_call(cwd, *a, input=None):  # the read of main after the merge call cannot run
            if MERGE_CALL in self.calls() and a[:1] == ("fetch",):
                return 1, "fatal: could not read origin: the object store is unreadable"
            return real_git(cwd, *a, input=input)
        with unittest.mock.patch.object(merge, "git", git_fails_after_the_merge_call):
            rc, out = self.go()
        self.assertNotEqual(rc, 0, out)  # an unknown read refuses
        self.assertNotIn("merge: #7 merged as ", out, "a failed read of main was read as a merge")
        self.assertNotIn("Traceback", out, "the run crashed rather than refused")
        self.assertNotIn("reverted on", out, "an unknown read of main reverted the claim:\n" + out)
        self.assertFalse(self.reverted(), "an unknown read of main reverted the claim on feat")

    def merge_onto_main(self, n, second=None):
        """Adds n merges on origin/main, each on the last, and pushes main by origin. Each merge keeps main's tree. Its second parent is `second`, else the commit main's first parent names (the seed)."""
        sh(self.other, "git", "fetch", "-q", "origin")
        top = sh(self.other, "git", "rev-parse", "origin/main")
        tree = sh(self.other, "git", "rev-parse", "origin/main^{tree}")
        second = second or sh(self.other, "git", "rev-parse", "origin/main^1")
        for i in range(n):
            top = sh(self.other, "git", "commit-tree", tree, "-p", top, "-p", second, "-m", f"merge {i} onto main")
        sh(self.other, "git", "push", "-q", "origin", f"{top}:refs/heads/main")

    def after_the_merge_call(self, action, nth=1):
        """A patch of merge.git: the nth fetch of main after the merge call runs `action` first, so that fetch reads main as `action` left it. nth=1 is the
        first read of main, the one the tool makes after a 405 or 502 reply. -> the patch, a context manager."""
        real_git = merge.git
        reads = []
        def git_after_the_merge_call(cwd, *a, input=None):
            if MERGE_CALL in self.calls() and a[:1] == ("fetch",) and merge.branch_refspec("main") in a:
                reads.append(True)
                if len(reads) == nth:
                    action()
            return real_git(cwd, *a, input=input)
        return unittest.mock.patch.object(merge, "git", git_after_the_merge_call)

    def test_a_405_merge_reply_with_the_pr_open_and_a_full_window_of_main_without_the_head_is_unknown_and_never_reverts(self):
        # The merge call lands this head on main, and 51 merges land above it before the tool reads main. The newest 50 merges are others: the window is full
        # and holds no merge of this head, so the read is unknown. Nothing is merged, and nothing is reverted.
        self.set(merge_replies=[[rest_err(405, "Merge already in progress"), True]], read_open_after_put=True)
        with self.after_the_merge_call(lambda: self.merge_onto_main(51)):
            rc, out = self.go()
        self.assertNotEqual(rc, 0, out)
        self.assertNotIn("merge: #7 merged as ", out, "a full window with no merge of this head was read as a merge\n" + out)
        self.assertNotIn("reverted on", out, "a full window with no merge of this head reverted the claim:\n" + out)
        self.assertFalse(self.reverted(), "a full window with no merge of this head reverted the claim on feat")
        self.assertNotIn("Traceback", out, "the run crashed rather than refused")
        self.assertEqual(self.calls().count(MERGE_CALL), 1, "the merge was sent again on an unknown read\n" + out)

    def test_a_405_merge_reply_with_the_head_as_the_last_merge_of_a_full_window_reads_merged(self):  # control: green now and after
        # The head's merge is the 50th and oldest merge in the window: a full window that holds it still reads as merged.
        self.set(merge_replies=[[rest_err(405, "Merge already in progress"), True]], read_open_after_put=True)
        with self.after_the_merge_call(lambda: self.merge_onto_main(49)):
            rc, out = self.go()
        self.assert_merged_and_carries_on(rc, out)

    def test_a_405_merge_reply_with_the_pr_open_and_main_holding_a_merge_stacked_on_the_head_is_not_this_pr_merged(self):  # control: green now and after
        # Another branch is stacked on this head: its commit is a child of the head, and main holds a merge of that child, not of the head. The merge refused, so the claim is reverted.
        self.set(merge_replies=[[rest_err(405, "Merge already in progress"), False]], read_open_after_put=True)
        def stacked_merge_on_main():
            sh(self.other, "git", "fetch", "-q", "origin")
            head = sh(self.other, "git", "rev-parse", "origin/feat")
            stacked = sh(self.other, "git", "commit-tree", sh(self.other, "git", "rev-parse", "origin/feat^{tree}"), "-p", head, "-m", "stacked on the head")
            sh(self.other, "git", "push", "-q", "origin", f"{stacked}:refs/heads/stacked")
            self.merge_onto_main(1, second=stacked)
        with self.after_the_merge_call(stacked_merge_on_main):
            rc, out = self.go()
        self.assertNotIn("merge: #7 merged as ", out, "a merge stacked on this head was read as this head's merge\n" + out)
        self.assertEqual(rc, 1, out)
        self.assertIn("reverted on feat", out, "the refused merge did not revert the claim:\n" + out)
        self.assertTrue(self.reverted(), "the refused merge did not leave the claim reverted on feat")

    def test_a_lost_merge_reply_with_main_holding_an_older_head_of_the_branch_is_not_read_as_merged(self):  # control: green now and after
        # The merge lands an older head of this branch on main, and its reply is lost with the pull request still open. That merge is not this head's:
        # nothing reads as merged, and the claim is kept. A lost reply is resent, so the merge call count is not asserted here.
        before = self.head()  # the branch head before the claim push: an older head of this branch
        rc, out = self.merge_reply_with_pr_open(NET_TLS, True, lands_sha=before)
        self.assertNotIn("merge: #7 merged as ", out, "a merge of an older head of this branch was read as this head's merge\n" + out)
        self.assertNotEqual(rc, 0, out)
        self.assertNotIn("reverted on", out, "a merge of an older head of this branch reverted the claim:\n" + out)
        self.assertFalse(self.reverted(), "a merge of an older head of this branch reverted the claim on feat")

    def side_commit(self):
        """A commit on origin/main's history that is not the PR's head: the second parent of the merges a case puts on main. -> its sha."""
        sh(self.other, "git", "fetch", "-q", "origin")
        return sh(self.other, "git", "commit-tree", sh(self.other, "git", "rev-parse", "origin/main^{tree}"),
                  "-p", sh(self.other, "git", "rev-parse", "origin/main"), "-m", "a side commit, not the head")

    def fixture_scope(self):
        """-> (merges on origin/main's first-parent line, whether the PR head is an ancestor of origin/main), read after the run."""
        sh(self.co, "git", "fetch", "-q", "origin")
        merges = int(sh(self.co, "git", "rev-list", "--merges", "--first-parent", "--count", "origin/main"))
        on_main = subprocess.run(["git", "-C", self.co, "merge-base", "--is-ancestor", self.head(), "origin/main"]).returncode == 0
        return merges, on_main

    @contextlib.contextmanager
    def head_missing_after_the_merge_call(self):
        """A patch for a clone that does not hold the PR head, after the merge call. This clone holds the head, so its id is swapped for an id the
        clone does not hold, and the real git runs on that: `cat-file -e` fails, and the ancestor read exits 128, which branch_is_ancestor answers None.
        Only the reads made after the merge call are swapped."""
        missing = "0" * 40
        real_git, real_ancestor = merge.git, merge.ancestor
        def git_without_the_head(cwd, *a, input=None):
            if MERGE_CALL in self.calls() and a == ("cat-file", "-e", f"{self.head()}^{{commit}}"):
                a = ("cat-file", "-e", f"{missing}^{{commit}}")
            return real_git(cwd, *a, input=input)
        def ancestor_without_the_head(cwd, tip, base):
            if MERGE_CALL in self.calls() and tip == self.head():
                tip = missing
            return real_ancestor(cwd, tip, base)
        with unittest.mock.patch.object(merge, "git", git_without_the_head), unittest.mock.patch.object(merge, "ancestor", ancestor_without_the_head):
            yield

    def assert_a_refusal_off_a_full_window(self, rc, out):
        """The fixture holds a full window of main and the head off main, so the refused head reads as not merged: the run refuses, the claim is
        reverted as a refusal is, and the merge call is sent once."""
        merges, on_main = self.fixture_scope()  # the scope first: the subject below holds only for a full window with the head off main
        self.assertGreaterEqual(merges, merge.MAIN_MERGE_WINDOW, "the fixture did not fill the window, so the full-window read is not under test\n" + out)
        self.assertFalse(on_main, "the head is an ancestor of main, so the fixture is not a head off main\n" + out)
        self.assertEqual(rc, 1, "a refused head off a full window of main was not read as a refusal\n" + out)
        self.assertNotIn("merge: #7 merged as ", out, "a head off main was read as merged\n" + out)
        self.assertIn("reverted on feat", out, "a head off main read as unknown, so the claim was not reverted as a refusal\n" + out)
        self.assertTrue(self.reverted(), "the claim is not reverted on feat\n" + out)
        self.assertEqual(self.calls().count(MERGE_CALL), 1, "the refused merge was sent again\n" + out)
        self.assertFalse(self.lock_ref(), "the merge lock was not released\n" + out)

    def test_a_405_merge_reply_with_the_pr_open_and_a_full_window_of_main_without_the_head_reads_not_merged_and_reverts(self):
        # The merge call lands nothing. Main's newest 50 merges are others, and the head is off main: the window is full, and the read finds the head off main.
        self.set(merge_replies=[[rest_err(405, "Merge already in progress"), False]], read_open_after_put=True)
        side = self.side_commit()
        with self.after_the_merge_call(lambda: self.merge_onto_main(merge.MAIN_MERGE_WINDOW, second=side)):
            rc, out = self.go()
        self.assert_a_refusal_off_a_full_window(rc, out)

    def test_a_405_merge_reply_with_the_pr_open_and_a_full_window_of_main_whose_clone_lacks_the_head_reads_not_merged_and_reverts(self):
        # The same window and refused merge, and this clone does not hold the head. A head the clone lacks is not on main, so the refusal stands.
        self.set(merge_replies=[[rest_err(405, "Merge already in progress"), False]], read_open_after_put=True)
        side = self.side_commit()
        with contextlib.ExitStack() as stack:
            stack.enter_context(self.after_the_merge_call(lambda: self.merge_onto_main(merge.MAIN_MERGE_WINDOW, second=side)))
            stack.enter_context(self.head_missing_after_the_merge_call())
            rc, out = self.go()
        self.assert_a_refusal_off_a_full_window(rc, out)

    def record_step(self, name, real, seen):
        """A post-merge step that records its arguments in seen[name], then calls the real step."""
        def step(*a, **k):
            seen[name] = a
            return real(*a, **k)
        return step

    def spy_post_merge_steps(self):
        """Patches the three post-merge steps that read the base range, each recording its arguments. -> (the patches, a context manager; the
        recorded arguments of each step by its name)."""
        seen, patches = {}, contextlib.ExitStack()
        for name in ("prose_judge_plan", "where_else_plan"):
            patches.enter_context(unittest.mock.patch.object(merge, name, self.record_step(name, getattr(merge, name), seen)))
        return patches, seen

    def assert_post_merge_steps_read_the_pr(self, seen, out):
        """Each post-merge step that reads the base range got a base that still lacks the PR head, so its range shows the PR's own diff and commits."""
        for name in ("prose_judge_plan", "where_else_plan"):
            self.assertIn(name, seen, f"{name} did not run after the merge\n{out}")
        sha = seen["prose_judge_plan"][1]  # the PR head the run merged
        for name in ("prose_judge_plan", "where_else_plan"):
            base = seen[name][2]
            self.assertTrue(base, f"{name} got no base, so its range cannot be read\n{out}")
            files = sh(self.co, "git", "diff", "--name-only", f"{base}...{sha}").splitlines()
            self.assertIn("docs/decisions/second.md", files, f"{name} got base {base[:9]}, whose range to the PR head lists {files}: the base already holds the head, "
                                                             "so the range is empty and the step reads no diff\n" + out)

    def test_a_405_merge_that_landed_leaves_the_post_merge_steps_a_base_whose_range_shows_the_pr(self):
        # The merge call answers 405 and the merge lands on main. The pull request reads OPEN, so the tool reads main, and that read moves origin/main
        # onto the merge. The base the post-merge steps get must still be the tip before the merge, so their range shows the PR's own diff.
        patches, seen = self.spy_post_merge_steps()
        with patches:
            rc, out = self.merge_reply_with_pr_open(rest_err(405, "Merge already in progress"), True)
        self.assertEqual(rc, 0, "the merge that landed on main was not read as merged, so the post-merge steps are not under test\n" + out)
        self.assert_post_merge_steps_read_the_pr(seen, out)

    def test_a_merge_the_pull_request_reads_as_merged_leaves_the_post_merge_steps_a_base_whose_range_shows_the_pr(self):  # control: green now and after
        # A merge the pull request reads as merged at once never reads main, so no fetch moves origin/main before the post-merge steps read their base.
        patches, seen = self.spy_post_merge_steps()
        with patches:
            rc, out = self.go()
        self.assertEqual(rc, 0, out)
        self.assert_post_merge_steps_read_the_pr(seen, out)

    def test_a_405_merge_in_progress_whose_main_holds_the_merge_only_on_a_second_read_is_not_reverted_on_the_first(self):
        # The merge call answers 405 "Merge already in progress", and the pull request reads OPEN. The merge reaches main only a moment after the first
        # read of main, so the second read holds it. A first read with no merge is not a refusal: the tool must read main again before it reverts.
        self.set(merge_replies=[[rest_err(405, "Merge already in progress"), False]], read_open_after_put=True)
        with self.after_the_merge_call(lambda: self.merge_onto_main(1, second=self.head()), nth=2):
            rc, out = self.go()
        self.assertNotIn("reverted on", out, "the claim was reverted on the first read of main, which had not yet the merge: main was not read again before the refusal\n" + out)
        self.assert_merged_and_carries_on(rc, out)

    def test_a_red_check_named_http_500_is_a_refusal_before_the_claim(self):
        # the head's one checks read is red; its name carries "HTTP 500". A red head is refused before any claim, so nothing is reverted
        before = self.head()
        self.set(checks_seq=[[("checks", "pass", ""), ("build: HTTP 500 guard", "fail", "https://x/y")]])
        rc, out = self.go()
        self.assertIn("a check is red: build: HTTP 500 guard: fail", out)
        self.assertNotIn("reverted on", out)
        self.assertEqual(rc, 1, out)
        self.assertNotIn(MERGE_CALL, self.calls())
        self.assertEqual(self.head(), before)
        self.assertNotIn(merge.NET_PAUSE, self.paused)  # no network-retry pause
        self.assertNotIn("network", out.lower())
        self.assertTrue(self.reverted())
        self.assertFalse(self.lock_ref())

    def test_green_run_merges_pinned_to_the_head_with_no_wait_and_no_watch(self):
        self.set(checks_seq=[[("checks", "pass", "")]], merged_at=LANDED_AT)
        rc, out = self.go()
        self.assertEqual(rc, 0, out)
        self.assertIn(LANDED_END, out, "the direct merge's pace window does not end at the pull request's merged_at")
        log = self.calls()
        self.assertNotIn("run watch", log)  # decision ci-wait-reads-run-status
        self.assertNotIn(30, self.paused)  # one read of the checks, and no wait between reads
        self.assertIn(MERGE_CALL + " merge_method=merge sha=" + sh(self.co, "git", "rev-parse", "origin/main^2"), log)
        self.assertEqual(log.count("PUT "), 1)  # the one write is the merge
        self.assertNotIn("DELETE", log)  # the branch is cut through git (cut_branch), never by the merge call
        self.assertIn("id: D-002", self.show("main", "docs/decisions/second.md"))
        self.assertFalse(self.lock_ref())

    def test_red_required_check_reverts_the_claim_and_merges_nothing(self):
        self.set(checks_seq=[[("checks", "fail", "https://x/y"), ("other", "pass", "")]])
        rc, out = self.go()
        self.assertEqual(rc, 1)
        self.assertIn("a check is red: checks: fail", out)
        self.assertNotIn(MERGE_CALL, self.calls())
        self.assertTrue(self.reverted())
        self.assertFalse(self.lock_ref())

    def test_a_red_check_that_is_not_required_still_stops_the_merge(self):
        self.set(checks_seq=[[("checks", "pass", ""), ("lint", "fail", "")]])
        rc, out = self.go()
        self.assertEqual(rc, 1)
        self.assertIn("a check is red: lint: fail", out)
        self.assertNotIn(MERGE_CALL, self.calls())
        self.assertTrue(self.reverted())

    @windows_slice
    def test_an_empty_required_list_is_refused(self):
        before = self.head()
        for kw, extra in (({"required": []}, {}), ({"required": "protection"}, {"contexts": []})):
            self.set(**extra)
            rc, out = self.go(**kw)
            self.assertEqual(rc, 1)
            self.assertEqual(self.head(), before)  # nothing was pushed
            self.assertFalse(self.lock_ref())
            self.assertIn("no required checks are named", out)
            self.assertNotIn(MERGE_CALL, self.calls())

    def test_one_red_entry_under_a_name_makes_the_name_red(self):
        self.set(checks_seq=[[("checks", "fail", ""), ("checks", "pass", "")]])  # a last-entry-wins map would pass
        rc, out = self.go()
        self.assertEqual(rc, 1)
        self.assertIn("a check is red: checks: fail", out)
        self.assertNotIn(MERGE_CALL, self.calls())

    def test_a_name_is_green_only_when_every_entry_passed(self):
        self.set(checks_seq=[[("checks", "pending", ""), ("checks", "pass", "")]])  # pending then pass: never green
        rc, out = self.go()
        self.assertEqual(rc, 1)
        self.assertIn("a check is pending: checks", out)

    def test_a_pull_request_gh_reads_blocked_gets_no_merge_call(self):
        self.set(pr_raw={"mergeable_state": "blocked"})
        rc, out = self.go()
        self.assertEqual(rc, 1, out)
        assert_cites(self, "blocked-or-behind", printed(out, "reads BLOCKED"))
        self.assertNotIn(MERGE_CALL, self.calls())

    def test_a_pinned_list_that_differs_from_the_protection_stops_before_the_merge(self):
        put_base_config(self, json.dumps(dict(CONFIG, merge=dict(CONFIG["merge"], requiredChecks=["gates"]))))
        self.set(contexts=["checks"])
        self.host = None  # main builds the real Host from the config, and runs the pinned check on it
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 1, out)
        assert_cites(self, "pinned-mismatch", printed(out, "pins gates"))
        self.assertNotIn(MERGE_CALL, self.calls())

    def test_a_lock_that_moves_during_the_first_rate_wait_stops_both_lock_lines(self):
        # The rival takes the lock ref during the first rate wait, so the run's extension for the next wait fails.
        self.spare_is_the_take()
        def rival():
            if self.paused and self.paused[-1] in RATE_LADDER and not getattr(self, "rival_done", False):
                self.rival_done = True
                sh(self.other, "git", "fetch", "-q", "origin", "refs/heads/merge-lock/main")
                sha = sh(self.other, "git", "commit-tree", "FETCH_HEAD^{tree}", "-p", "FETCH_HEAD", "-m", "rival lock")
                sh(self.other, "git", "push", "-q", "origin", f"{sha}:refs/heads/merge-lock/main")
        self.set(contexts=["checks"], api_fail={"msg": RATE_403, "after_checks": 1})
        rc, out = self.run_merge("7", "--confirm", host=self.gh_host(required="protection", pause=rival))
        self.assertEqual(rc, 1, out)
        assert_cites(self, "rate-wait-unextendable", printed(out, "needs the merge lock extended first"))
        assert_cites(self, "lock-extend-failed", printed(out, "cannot extend the merge lock"))

    # Decision ci-wait-reads-run-status: block never runs `gh run watch`. It pauses 30 s, and the next pass of the wait loop reads.
    # The old spin guard ("a watch that returned at once pauses a full minute") went with the watch.
    def test_a_pending_run_pauses_30_seconds_and_returns(self):
        self.gh_host().block(["checks"], {"checks": [("pending", "https://x/actions/runs/5/job/1")]})
        self.assertEqual(self.paused, [30])  # one pause, and not host.minute (60 here)

    def test_a_pending_run_starts_no_gh_watch_and_makes_no_gh_call(self):
        self.gh_host().block(["checks", "lint"], {"checks": [("pending", "https://x/actions/runs/5/job/1")],
                                                  "lint": [("pending", "https://x/actions/runs/6/job/2")]})
        self.assertNotIn("run watch", self.calls())
        self.assertEqual(self.calls(), "")  # block only pauses; the wait loop reads the checks and the runs

    def test_the_merge_sha_refuses_a_moved_head(self):
        old = self.head()
        self.competitor_push()
        commit, msg = self.gh_host().merge(7, "merge", old)
        self.assertIsNone(commit)
        self.assertIn("Head branch was modified", msg)
        self.assertIn(f"{MERGE_CALL} merge_method=merge sha={old}", self.calls())  # the sha is the head guard

    def test_protection_refusal_reverts_the_claim_and_prints_gh_whole(self):
        self.set(merge_fail=rest_err(405, 'Required status check "checks" is expected.'))
        rc, out = self.go()
        self.assertEqual(rc, 1)
        self.assertIn("the merge was refused", out)
        self.assertIn('Required status check "checks" is expected.', out)
        self.assertNotIn("DELETE", self.calls())
        self.assertTrue(self.reverted())
        self.assertNotIn("merge #", sh(self.co, "git", "log", "origin/main", "--format=%s"))

    def test_protection_names_come_from_the_api_and_an_absent_one_stops_before_the_claim(self):
        self.set(contexts=["checks", "needed"], checks_seq=[[("checks", "pass", "")]])
        rc, out = self.go(required="protection")
        self.assertEqual(rc, 1)
        self.assertIn("a check is pending: needed", out)  # a required name with no row reads pending at the head's one read
        self.assertNotIn("Claim record numbers", self.feat_subjects())
        self.assertNotIn(MERGE_CALL, self.calls())

    def test_no_protection_and_no_list_stops_with_the_remedy(self):
        before = self.head()
        self.set(contexts=None)
        rc, out = self.go(required="protection")
        self.assertEqual(rc, 1)
        self.assertIn("Set merge.requiredChecks to a list", out)
        self.assertEqual(self.head(), before)  # nothing was pushed
        self.assertTrue(self.reverted())  # still the pending record: no claim on the branch

    def test_head_red_pushes_no_claim(self):
        before = self.head()
        self.set(checks_seq=[[("checks", "fail", "https://x/y")]])
        rc, out = self.go()
        self.assertEqual(rc, 1)
        self.assertIn("checks: fail", out)
        self.assertEqual(self.head(), before)
        self.assertNotIn(MERGE_CALL, self.calls())
        self.assertFalse(self.lock_ref())

    def test_a_red_head_stop_no_flag_lifts_still_says_no_override(self):
        # no flag lifts a red head, so the stop keeps the line that says so (plan row merge:confirm-head-not-green)
        self.set(checks_seq=[[("checks", "fail", "https://x/y")]])
        rc, out = self.go()
        self.assertEqual(rc, 1, out)
        self.assertIn("the head's own checks are not green, so nothing was claimed or pushed", out)
        self.assertIn("No override lifts this refusal", out)

    def test_head_pending_then_red_pushes_no_claim(self):
        before = self.head()
        self.set(checks_seq=[[("checks", "pending", "")], [("checks", "fail", "")]])
        rc, out = self.go()
        self.assertEqual(rc, 1)
        self.assertEqual(self.head(), before)
        self.assertNotIn(MERGE_CALL, self.calls())

    def test_head_pending_claims_nothing_and_merges_nothing(self):
        self.set(checks_seq=[[("checks", "pending", "")]])  # the head's one read is pending: refused before any claim, with the check named
        before = self.head()
        rc, out = self.go()
        self.assertEqual(rc, 1, out)
        self.assertIn("a check is pending: checks", out)
        self.assertEqual(self.claims("main"), 0)
        self.assertEqual(self.head(), before)
        self.assertNotIn(MERGE_CALL, self.calls())

    def test_the_preview_names_the_head_state(self):
        for seq, want in (([("checks", "pass", "")], "head checks: green"), ([("checks", "pending", "")], "head checks: pending: checks"),
                          ([("checks", "fail", "")], "head checks: red: checks: fail")):
            self.set(checks_seq=[seq])
            rc, out = self.run_merge("7", host=self.gh_host())
            self.assertEqual(rc, 0, out)
            self.assertIn(want, out)

    def test_banchi_604_a_pending_check_that_is_not_required_is_not_waited_on_and_its_red_still_refuses(self):
        """A pending check that is not required does not hold the merge, and a red check that is not required still refuses. Ruling: step merge-waits-required-only, wait only on the required check."""
        # The head reads `design` red, not required: every check on the head counts for red, so the one read refuses before any claim.
        before = self.head()
        self.set(checks_seq=[[("checks", "pass", ""), ("design", "fail", "")]])
        rc, out = self.go()
        self.assertEqual(rc, 1)
        self.assertIn("a check is red: design: fail", out)
        self.assertNotIn(60, self.paused)  # no minute-long wait for `design`
        self.assertEqual(self.head(), before)  # refused at the head's read: nothing claimed
        self.assertNotIn(MERGE_CALL, self.calls())

    def test_a_pending_check_that_is_not_required_is_not_waited_on_and_merges_on_green(self):
        """A pending check that is not required does not hold the merge: the head's one read is green on the required check, and the merge goes on with no wait. Ruling: step merge-waits-required-only, wait only on the required check."""
        self.set(checks_seq=[[("checks", "pass", ""), ("design", "pending", "")]])
        rc, out = self.go()
        self.assertEqual(rc, 0, out)
        self.assertNotIn(60, self.paused)  # no minute-long wait for a check that is not required
        self.assertEqual(self.paused, [], out)  # no pause at all: the green head is read once and merges
        self.assertIn(MERGE_CALL, self.calls())

    def test_skipped_and_neutral_count_as_passed(self):
        self.set(checks_seq=[[("checks", "pass", ""), ("a", "skipping", ""), ("b", "pass", "")]])  # skipped and neutral both land in the skipping bucket
        rc, out = self.go()
        self.assertEqual(rc, 0, out)

    def test_a_required_check_that_is_skipped_reads_green(self):
        # B skips whole jobs on a docs-only PR. A skipped required check is not red, not pending, and the run judge agrees.
        red, pending, _ = merge.Host.classify({"checks": [("pass", "")], "checks-windows": [("skipping", "")]}, ["checks", "checks-windows"])
        self.assertEqual((red, pending), ([], []))
        runs = [{"name": "checks", "status": "completed", "conclusion": c} for c in ("success", "skipped", "neutral")]
        self.assertEqual(merge.Host.judge_runs(runs), ([], []))
        self.set(checks_seq=[[("checks", "skipping", ""), ("scope", "pass", "")]])  # a required check skipped beside a passing check reads green
        rc, out = self.go()
        self.assertEqual(rc, 0, out)

    def test_a_required_all_jobs_passed_that_only_skipped_reads_pending(self):
        # A workflow_dispatch run, or a push run in a repo whose push trigger covers branches, skips all-jobs-passed beside a passing scope check. Only a pull_request run passes it, so the head waits; it is not green.
        red, pending, _ = merge.Host.classify({"all-jobs-passed": [("skipping", "")], "scope": [("pass", "")]}, ["all-jobs-passed"])
        self.assertEqual(red, [])
        self.assertEqual(pending, ["all-jobs-passed"])

    def test_a_required_all_jobs_passed_with_a_pass_beside_its_skip_reads_green(self):
        # Two runs of one name: the pass settles it, so the skip is not pending.
        red, pending, _ = merge.Host.classify({"all-jobs-passed": [("skipping", ""), ("pass", "")]}, ["all-jobs-passed"])
        self.assertEqual((red, pending), ([], []))

    def test_a_skip_only_all_jobs_passed_beside_a_passing_check_does_not_merge(self):
        # That skip beside a passing scope check, from a dispatch run or a push run in a repo whose push trigger covers branches, must not merge. The head's one read holds it: refused before any claim, with the check named.
        self.set(checks_seq=[[("all-jobs-passed", "skipping", ""), ("scope", "pass", "")]])
        rc, out = self.go(required=["all-jobs-passed"])
        self.assertEqual(rc, 1, out)
        self.assertIn("a check is pending: all-jobs-passed", out)
        self.assertNotIn(MERGE_CALL, self.calls())

    def test_a_head_where_no_check_ran_is_unproven_not_green(self):
        # Every check skipped: the synchronize run skipped as a draft.
        red, pending, _ = merge.Host.classify({"checks": [("skipping", "")], "checks-windows": [("skipping", "")]}, ["checks", "checks-windows"])
        self.assertEqual(pending, [])
        self.assertTrue(any("no check ran on this head" in r for r in red), red)
        self.assertFalse(any("checks.yml --ref <branch>" in r for r in red), red)  # never a dispatch on the PR branch
        self.assert_empty_commit_route(" ".join(red))
        self.assertTrue(any("gh pr ready" in r for r in red), red)

    def test_a_no_check_ran_remedy_joins_the_archive_push_to_the_delete_with_and(self):
        # ci-hygiene step 5b: the archive push and the remote delete are one && chain. Without the &&, the guard refuses the delete.
        red, _, _ = merge.Host.classify({"checks": [("skipping", "")], "checks-windows": [("skipping", "")]}, ["checks", "checks-windows"])
        self.assertIn('git push origin "origin/<new-branch>:refs/heads/archive/<new-branch>" && git push origin --delete <new-branch>', " ".join(red),
                      "the archive push and the remote delete are not joined by &&")

    def test_a_no_check_ran_remedy_offers_no_push_anew_after_the_delete(self):
        # The delete ends the route. A push anew offered after it sends the reader to a second head, not to the delete.
        red, _, _ = merge.Host.classify({"checks": [("skipping", "")], "checks-windows": [("skipping", "")]}, ["checks", "checks-windows"])
        text = " ".join(red)
        at = text.rfind("delete")  # the route's last delete step
        self.assertGreaterEqual(at, 0, "the remedy has no delete step")
        self.assertNotIn("or push anew", text[at:], "the remedy offers push anew after the delete")

    def assert_empty_commit_route(self, text):
        # The route's real words, written out here so no test compares the constant with itself: an empty commit on a new branch,
        # a dispatch on that branch, and no dispatch on the PR's own branch.
        self.assertIn("git commit-tree <head-sha>^{tree} -p <head-sha>", text, "the remedy lost the empty commit on a new branch")
        self.assertIn("gh workflow run checks.yml --ref <new-branch>", text, "the remedy lost the dispatch on the new branch")
        self.assertNotIn("checks.yml --ref <branch>", text, "the remedy names the PR's own branch after --ref")

    def test_a_draft_head_with_all_jobs_passed_required_is_red_not_pending(self):
        # A draft run skips every job, scope included, so all-jobs-passed skips too. No run is coming for this head: red wins over pending.
        red, pending, _ = merge.Host.classify({"all-jobs-passed": [("skipping", "")], "scope": [("skipping", "")]}, ["all-jobs-passed"])
        self.assertEqual(pending, [])
        self.assertTrue(any("no check ran on this head" in r for r in red), red)

    def test_a_draft_head_with_all_jobs_passed_required_remedy_names_ready_or_push_not_a_dispatch(self):
        # A dispatch run skips all-jobs-passed, so a dispatch cannot pass this head. The remedy names gh pr ready or a new push.
        red, _, _ = merge.Host.classify({"all-jobs-passed": [("skipping", "")], "scope": [("skipping", "")]}, ["all-jobs-passed"])
        text = " ".join(red)
        self.assertIn("gh pr ready", text)
        self.assertIn("push", text)
        self.assertNotIn("gh workflow run", text)
        # gh pr ready is GraphQL, refused in cloud: the remedy also names the cloud route and its table.
        self.assertIn("update_pull_request", text)
        self.assertIn("route pr-ready-mcp-cloud", text)

    def test_the_stale_page_remedy_names_both_draft_routes_and_their_table(self):
        # A cloud session returns a PR to draft by MCP update_pull_request (route pr-draft-mcp-cloud), so the remedy never hands it to the owner's computer.
        for claim in ("", "c1"):
            text = merge.stale_page_remedy(7, claim)
            self.assertIn("update_pull_request", text)
            self.assertIn("gh pr ready 7 --undo", text)
            self.assertIn("route pr-draft-mcp-cloud", text)
            self.assertNotIn("owner's computer", text)

    def test_the_stale_page_remedy_names_merge_ready_for_the_ready_mark_not_a_bare_mark(self):  # red on the old code: the remedy marks ready by hand
        # The ready mark is `merge <pr> --ready`, which runs the ready checks and then marks the pull request (the lane draft PR grant). A remedy that
        # says only "mark it ready" sends the session to a bare mark that skips those checks.
        for claim in ("", "c1"):
            text = merge.stale_page_remedy(7, claim)
            self.assertIn("merge 7 --ready", text, "the stale-page remedy does not name `merge 7 --ready` for the ready mark: " + text)
            self.assertNotIn("mark it ready", text, "the stale-page remedy says `mark it ready`, a bare mark that skips the ready checks: " + text)

    def test_the_stale_page_remedy_runs_ready_twice_and_names_the_stays_a_draft_line(self):
        # The first `merge <pr> --ready` pushes the rebuilt page and leaves the pull request a draft. The second runs after the new head's draft run. In cloud,
        # the second run marks the pull request itself (in cloud by REST, unmeasured). Its "stays a draft (" line says why it did not, so the remedy names that line.
        for claim in ("", "c1"):
            text = merge.stale_page_remedy(7, claim)
            self.assertEqual(text.count("merge 7 --ready"), 2, "the stale-page remedy does not run `merge 7 --ready` twice: " + text)
            self.assertIn("stays a draft (", text, "the stale-page remedy does not name the stays-a-draft line: " + text)

    def test_a_draft_head_with_all_jobs_passed_required_stops_at_once_with_the_remedy(self):
        # The wait path. Every check and run skipped: red stops the wait on the first read, not at the 45 minute deadline.
        self.set(checks_seq=[[("all-jobs-passed", "skipping", ""), ("scope", "skipping", "")]], runs_seq=[[("checks", "completed", "skipped")]])
        rc, out = self.go(required=["all-jobs-passed"])
        self.assertEqual(rc, 1, out)
        self.assertIn("no check ran on this head", out)
        self.assertIn("gh pr ready", out)
        self.assertNotIn("gh workflow run", out)
        self.assertNotIn("Still pending", out)
        self.assertEqual(self.paused, [], out)  # no pause: the first read is the verdict
        self.assertNotIn(MERGE_CALL, self.calls())

    def test_a_docs_only_head_whose_scope_check_passed_is_not_unproven(self):
        red, pending, _ = merge.Host.classify({"scope": [("pass", "")], "checks": [("skipping", "")], "checks-windows": [("skipping", "")]}, ["checks", "checks-windows"])
        self.assertEqual((red, pending), ([], []))

    def test_a_run_list_where_every_run_skipped_and_none_pending_is_red(self):
        red, pending = merge.Host.judge_runs([{"name": "checks", "status": "completed", "conclusion": "skipped"}])
        self.assertEqual(red, ["workflow checks: skipped, no job ran"])
        self.assertEqual(pending, [])

    def test_a_success_run_and_a_skipped_run_on_the_same_head_are_green(self):
        runs = [{"name": "checks", "status": "completed", "conclusion": "success"}, {"name": "checks-windows", "status": "completed", "conclusion": "skipped"}]
        self.assertEqual(merge.Host.judge_runs(runs), ([], []))

    def test_an_older_cancelled_run_under_a_newer_success_of_the_same_name_is_superseded(self):
        # gh lists the newest run first. Only the newest run per workflow name counts.
        runs = [{"name": "checks", "status": "completed", "conclusion": "success"}, {"name": "checks", "status": "completed", "conclusion": "cancelled"}]
        self.assertEqual(merge.Host.judge_runs(runs), ([], []))

    def test_a_cancelled_run_beside_a_success_of_its_name_is_superseded(self):
        # On one head, a run of a name that ran outranks a cancelled run of that name.
        runs = [{"name": "checks", "status": "completed", "conclusion": "cancelled"}, {"name": "checks", "status": "completed", "conclusion": "success"}]
        self.assertEqual(merge.Host.judge_runs(runs), ([], []))

    def test_a_cancelled_run_with_no_newer_run_of_its_name_is_red(self):
        runs = [{"name": "checks", "status": "completed", "conclusion": "success"}, {"name": "ci", "status": "completed", "conclusion": "cancelled"}]
        red, pending = merge.Host.judge_runs(runs)
        self.assertEqual(red, ["workflow ci: cancelled"])
        self.assertEqual(pending, [])

    # Two checks runs start on one head in the same second. GitHub cancels one (concurrency).
    # judge_runs must read the live twin, not the cancelled one, whatever the list order.
    def test_a_cancelled_twin_beside_a_run_of_its_name_is_judged_by_the_run_that_ran_in_either_order(self):
        # Rows, one outcome each: a live twin waits; a succeeded twin is green (a run that ran outranks a cancelled run of its name);
        # a failed twin is red on the failure. Either order.
        cancelled = {"name": "checks", "status": "completed", "conclusion": "cancelled"}
        rows = (
            ("live", {"name": "checks", "status": "in_progress", "conclusion": ""}, ([], ["workflow checks"])),
            ("succeeded", {"name": "checks", "status": "completed", "conclusion": "success"}, ([], [])),
            ("failed", {"name": "checks", "status": "completed", "conclusion": "failure"}, (["workflow checks: failure"], [])),
        )
        for twin, other, want in rows:
            for order, runs in (("cancelled first", [cancelled, other]), ("twin first", [other, cancelled])):
                with self.subTest(twin=twin, order=order):
                    self.assertEqual(merge.Host.judge_runs(runs), want)

    def test_a_newer_skipped_run_does_not_outrank_hide_or_erase_an_older_run_of_its_name(self):
        # A draft PR marked ready in the same second. The skipped `opened` run is
        # newer than the green `ready_for_review` run of the same workflow. A skip never outranks a run that ran.
        # Rows: the older run is a success, in progress, cancelled, or failed. Each row is one pure judge_runs input.
        skipped = {"name": "checks", "status": "completed", "conclusion": "skipped"}
        rows = (
            ("success", {"name": "checks", "status": "completed", "conclusion": "success"}, ([], [])),
            ("in progress", {"name": "checks", "status": "in_progress", "conclusion": ""}, ([], ["workflow checks"])),
            ("cancelled", {"name": "checks", "status": "completed", "conclusion": "cancelled"}, (["workflow checks: cancelled"], [])),
            ("failure", {"name": "checks", "status": "completed", "conclusion": "failure"}, (["workflow checks: failure"], [])),
        )
        for older, run, want in rows:
            with self.subTest(older=older):
                self.assertEqual(merge.Host.judge_runs([skipped, run]), want)

    def test_a_head_where_every_check_skipped_is_refused_with_the_remedy(self):
        before = self.head()
        self.set(checks_seq=[[("checks", "skipping", "")]], runs_seq=[[("checks", "completed", "skipped")]])
        rc, out = self.go()
        self.assertEqual(rc, 1, out)
        self.assertIn("no check ran on this head", out)
        self.assertNotIn("checks.yml --ref feat", out)  # never a dispatch on the PR branch
        self.assert_empty_commit_route(out)
        self.assertNotIn(MERGE_CALL, self.calls())
        self.assertEqual(self.head(), before)

    def test_a_newer_skipped_run_on_the_wait_path_does_not_refuse_an_older_success(self):
        # The same race through run_state. Checks pass; the runs are skipped then success.
        before = self.head()
        self.set(checks_seq=[[("checks", "pass", "")]], runs_seq=[[("checks", "completed", "skipped"), ("checks", "completed", "success")]])
        rc, out = self.go()
        self.assertEqual(rc, 0, out)
        self.assertIn(MERGE_CALL, self.calls())
        self.assertNotEqual(self.head(), before)

    def test_a_missing_required_check_beside_a_skipped_one_is_pending_not_red(self):
        # B1: nothing has reported checks yet. The skipped checks-windows row is not proof that no check ran.
        red, pending, _ = merge.Host.classify({"checks-windows": [("skipping", "")]}, ["checks", "checks-windows"])
        self.assertEqual((red, pending), ([], ["checks"]))

    def test_a_skipped_head_with_a_run_in_progress_refuses_at_once(self):
        # B1: the skipped rows are old. The checks run is still in progress with no job rows: the head is pending, so it is refused at once.
        before = self.head()
        self.set(checks_seq=[[("checks", "skipping", "")]], runs_seq=[[("checks", "in_progress", "")], [("checks", "completed", "skipped")]])
        rc, out = self.go()
        self.assertEqual(rc, 1, out)
        self.assertIn("a check is pending: workflow checks", out)
        self.assertEqual(self.paused, [], "a pending head waited before it refused")
        self.assertIn("nothing was claimed or pushed", out)
        self.assertNotIn(MERGE_CALL, self.calls())
        self.assertEqual(self.head(), before)

    def test_the_remedy_run_in_progress_beside_old_skipped_rows_refuses_at_once(self):
        # B1: the remedy's own run. Old skipped rows and a run in progress refuse the head at once; the pass that follows is never read.
        before = self.head()
        self.set(checks_seq=[[("checks", "skipping", "")], [("checks", "pass", "")]], runs_seq=[[("checks", "in_progress", "")], [("checks", "completed", "success")]])
        rc, out = self.go()
        self.assertEqual(rc, 1, out)
        self.assertIn("a check is pending: workflow checks", out)
        self.assertEqual(self.paused, [], "a pending head waited before it refused")
        self.assertIn("nothing was claimed or pushed", out)
        self.assertNotIn(MERGE_CALL, self.calls())
        self.assertEqual(self.head(), before)

    def test_an_older_run_still_in_progress_holds_the_wait_under_a_newer_success(self):
        # B2: gh lists the newest run first. The older in-progress run is read as pending before the dedup.
        runs = [{"name": "checks", "status": "completed", "conclusion": "success"}, {"name": "checks", "status": "in_progress", "conclusion": ""}]
        self.assertEqual(merge.Host.judge_runs(runs), ([], ["workflow checks"]))

    def test_the_no_check_ran_remedy_names_the_real_branch(self):
        self.set(checks_seq=[[("checks", "skipping", "")]])
        rc, out = self.go()
        self.assertEqual(rc, 1, out)
        self.assertIn("Do not dispatch on `feat`", out)
        self.assertNotIn("<branch>", out)

    def test_cancelled_and_unknown_buckets_stop_the_run(self):
        for conclusion, bucket in (("cancelled", "cancel"), ("startup_failure", "fail")):  # the conclusion GitHub names, and the bucket it lands in
            self.set(checks_seq=[[("checks", "pass", ""), ("x", conclusion, "")]])
            rc, out = self.go()
            self.assertEqual(rc, 1, bucket)
            self.assertIn(f"x: {bucket}", out)
        self.assertNotIn(MERGE_CALL, self.calls())

    def test_an_ignore_entry_without_a_reason_refuses_the_config(self):
        for bad in ({"name": "design"}, {"name": "design", "reason": "  "}, {"reason": "r"}):
            cfg = dict(CONFIG, merge=dict(CONFIG["merge"], ignoreChecks=[bad]))
            put_base_config(self, json.dumps(cfg))
            rc, out = self.run_merge("7", "--confirm")
            self.assertEqual(rc, 1)
            self.assertIn("merge.ignoreChecks", out)
            self.assertFalse(self.lock_ref())

    def test_an_ignored_red_check_is_reported_and_the_merge_goes_on(self):
        ignore = {"design": "flaky upstream", "slow": "nightly"}
        self.set(checks_seq=[[("checks", "pass", ""), ("design", "fail", ""), ("slow", "pending", "")]])
        rc, out = self.run_merge("7", host=self.gh_host(ignore=ignore))  # the preview names what merge.ignoreChecks left out
        self.assertEqual(rc, 0, out)
        self.assertIn("design (flaky upstream): fail", out)
        rc, out = self.go(ignore=ignore)
        self.assertEqual(rc, 0, out)  # confirm no longer prints the ignored checks: its one read holds only the required ones
        self.assertIn(MERGE_CALL, self.calls())

    def test_the_preview_says_green_beside_a_pending_check_that_is_not_required(self):
        self.set(checks_seq=[[("checks", "pass", ""), ("design", "pending", "")]])
        rc, out = self.run_merge("7", host=self.gh_host())
        self.assertEqual(rc, 0, out)
        self.assertIn("head checks: green", out)  # the head's read holds only required checks; `design` is not named

    def test_a_required_check_is_never_ignored(self):
        before = self.head()
        rc, out = self.go(ignore={"checks": "flaky"})
        self.assertEqual(rc, 1)
        self.assertIn("A required check is never ignored", out)
        self.assertEqual(self.head(), before)
        self.assertNotIn(MERGE_CALL, self.calls())

    def test_classify_keeps_an_absent_required_name_pending_even_when_ignored(self):
        red, pending, _ = merge.Host.classify({"a": [("pass", "")]}, ["a", "b"], {"b": "x"})
        self.assertEqual(pending, ["b"])

    def test_classify_drops_a_cancelled_duplicate_beside_a_pass_in_either_order(self):
        names = [f"job{i}" for i in range(13)]
        got = {k: ([("cancel", "l1"), ("pass", "l2")] if i % 2 else [("pass", "l2"), ("cancel", "l1")]) for i, k in enumerate(names)}
        red, pending, _ = merge.Host.classify(got, names)
        self.assertEqual((red, pending), ([], []))

    def test_classify_reads_a_cancel_beside_pending_as_pending_not_red(self):
        red, pending, _ = merge.Host.classify({"a": [("cancel", ""), ("pending", "")]}, ["a"])
        self.assertEqual((red, pending), ([], ["a"]))

    def test_classify_keeps_a_cancel_only_name_red(self):
        red, _, _ = merge.Host.classify({"a": [("cancel", "l")]}, ["a"])
        self.assertEqual(red, ["a: cancel l"])

    def test_classify_keeps_a_cancel_beside_only_a_skip_red(self):
        red, _, _ = merge.Host.classify({"a": [("skipping", ""), ("cancel", "l")], "b": [("pass", "")]}, [])
        self.assertEqual(red, ["a: cancel l"])

    def test_classify_never_drops_a_fail_or_timeout_beside_a_cancel(self):
        t = "timed out at its 50-minute cap; re-cap or split"
        got = {"a": [("cancel", ""), ("pass", ""), ("fail", "x")], "b": [("cancel", ""), ("pass", ""), (t, "")]}
        red, _, _ = merge.Host.classify(got, ["a", "b"])
        self.assertIn("a: fail x", red)
        self.assertIn(f"b: {t}", red)
        self.assertFalse([e for e in red if "cancel" in e], red)

    def test_a_pending_run_of_a_workflow_without_the_required_job_does_not_hold_the_wait(self):
        """A pending run of a workflow that does not define a required job does not hold the wait. Ruling: step merge-waits-required-only, wait only on the required check."""
        push_base(self, {".github/workflows/ci.yml": workflow_text("ci", "ci")})  # a readable folder whose one workflow has no required job
        self.proven_parent()  # the head is a clean merge of main: its proof is read on the parent the fake gh must know
        self.set(runs_seq=[[("ci", "in_progress", "")], [("ci", "completed", "success")]])
        rc, out = self.go()
        self.assertEqual(rc, 0, out)
        self.assertNotIn(60, self.paused)  # the run did not hold a minute

    def test_a_pending_run_of_the_workflow_that_defines_the_required_job_refuses_at_once(self):
        # The folder defines the required job `checks`, so its pending run makes the head pending: refused at once, the later complete run is never read.
        # The head's own run is pending too (sha_runs): a green own run of the head would prove it, which this case does not test.
        push_base(self, {".github/workflows/checks.yml": workflow_text("checks", "checks")})
        before = self.head()
        self.proven_parent()  # the head is a clean merge of main: its proof is read on the parent the fake gh must know
        self.set(runs_seq=[[("checks", "in_progress", "")], [("checks", "completed", "success")]], sha_runs={before: [("checks", "in_progress", "")]})
        rc, out = self.go()
        self.assertEqual(rc, 1, out)
        self.assertIn("a check is pending: workflow checks", out)
        self.assertEqual(self.paused, [], "the pending run of the workflow that defines the required job waited before it refused")
        self.assertIn("nothing was claimed or pushed", out)
        self.assertNotIn(MERGE_CALL, self.calls())
        self.assertEqual(self.head(), before)

    def assert_pending_run_refused_at_once(self, runs_name, required=("checks",)):
        """A pending run that no workflow file shows to be outside the required names makes the head pending: refused at once, with no pause,
        and nothing claimed or pushed. The required names pass, so only the run holds the head. The head's own run is pending too (sha_runs), so the
        head has no green run of its own to prove it."""
        before = self.head()
        self.proven_parent()  # the head is a clean merge of main (the tool's base merge): its proof is read on the parent
        self.set(checks_seq=[[(n, "pass", "") for n in required]], runs_seq=[[(runs_name, "in_progress", "")], [(runs_name, "completed", "success")]],
                 sha_runs={before: [(runs_name, "in_progress", "")]})
        rc, out = self.go(required=required)
        self.assertEqual(self.paused, [], f"the pending run {runs_name!r} waited before it refused")
        self.assertEqual(rc, 1, out)
        self.assertIn(f"a check is pending: workflow {runs_name}", out)
        self.assertIn("nothing was claimed or pushed", out)
        self.assertNotIn(MERGE_CALL, self.calls())
        self.assertEqual(self.head(), before)

    def test_a_pending_run_with_no_workflow_folder_on_main_refuses_at_once(self):
        # No file on main shows the run to be outside the required names, so the run holds.
        self.assert_pending_run_refused_at_once("docs")

    def test_a_pending_run_whose_name_matches_no_workflow_file_refuses_at_once(self):
        # The head renamed the workflow's `name:`, so the run's name maps to no file. A name no file maps to is unknown, and it holds over a stale pass.
        push_base(self, {".github/workflows/checks.yml": workflow_text("checks-renamed", "checks")})
        self.assert_pending_run_refused_at_once("checks")

    def test_a_pending_run_of_the_file_that_defines_a_pinned_required_job_refuses_at_once(self):
        push_base(self, {".github/workflows/lint.yml": workflow_text("lint", "lint")})
        self.assert_pending_run_refused_at_once("lint", required=("lint",))

    def test_a_pending_run_whose_file_has_a_four_space_indent_refuses_at_once(self):
        # The line scan finds no job under a 4-space indent, so the file is unknown and its run holds.
        push_base(self, {".github/workflows/docs.yml": "name: docs\non: push\njobs:\n    docs:\n        runs-on: ubuntu-latest\n"})
        self.assert_pending_run_refused_at_once("docs")

    def test_a_pending_run_whose_file_has_a_flow_style_jobs_line_refuses_at_once(self):
        push_base(self, {".github/workflows/docs.yml": "name: docs\non: push\njobs: {docs: {runs-on: ubuntu-latest}}\n"})
        self.assert_pending_run_refused_at_once("docs")

    def test_a_pending_check_that_is_not_required_does_not_clear_a_no_job_ran_refusal(self):
        # The required job was skipped, so no job ran. A pending check that is not required must not stop that refusal, nor make the head wait.
        before = self.head()
        self.set(checks_seq=[[("lint", "skipping", ""), ("design", "pending", "")]], runs_seq=[[("lint", "completed", "skipped")]])
        rc, out = self.go(required=("lint",))
        self.assertEqual(rc, 1, out)
        self.assertTrue(any(s in out for s in ("no job ran", "no check ran")), out)
        self.assertEqual(self.paused, [], "a pending check that is not required waited before the no-job-ran refusal")
        self.assertNotIn(MERGE_CALL, self.calls())
        self.assertEqual(self.head(), before)

    def test_known_limit_a_required_check_red_after_the_head_read_still_gets_the_merge_call(self):
        # KNOWN LIMIT, not a goal: the head is read once, before the claim and the merge call. A required check that turns red after that
        # read is not seen again, so the merge call still goes out. Whether GitHub refuses that PUT for the merging identity is unproven
        # here: this fixture's PUT always succeeds, so the case proves only what the tool sends.
        # The claim run reads the head's checks once and the merge run reads them once more: both see pass. The red is for a read after that.
        self.set(checks_seq=[[("checks", "pass", "")], [("checks", "pass", "")], [("checks", "fail", "https://x/checks")]])
        rc, out = self.go()
        self.assertEqual(rc, 0, out)
        self.assertIn(MERGE_CALL, self.calls())
        self.assertEqual(self.paused, [], out)

    def test_a_failed_workflow_run_stops_the_run_and_an_ignored_one_does_not(self):
        before = self.head()
        self.set(runs_seq=[[("ci", "completed", "failure")]])
        rc, out = self.go()
        self.assertEqual(rc, 1)
        self.assertIn("workflow ci: failure", out)
        self.assertEqual(self.head(), before)
        rc, out = self.go(ignore={"ci": "known"})
        self.assertEqual(rc, 0, out)

    # ---- no .github/stamp.json: the defaults

    def test_no_config_preview_uses_the_defaults_and_names_the_file_once(self):
        drop_config(self)
        rc, out = self.run_merge("7", host=self.gh_host())
        self.assertEqual(rc, 0, out)
        self.assertRegex(out, r"merge_method=merge|--merge\b")  # method "merge"
        self.assertIn("run 0 afterMerge command(s)", out)  # afterMerge empty
        named = [l for l in out.splitlines() if ".github/stamp.json" in l]
        self.assertEqual(len(named), 1, out)
        self.assertIn("default", named[0].lower())
        self.assertIn(REPO_CALL, self.calls())  # defaultBranch from the host

    def test_no_config_takes_the_default_branch_from_the_host(self):
        drop_config(self)
        self.set(default_branch="trunk")
        rc, out = self.run_merge("7", host=self.gh_host())
        self.assertIn("is not the default branch (trunk)", out)

    def test_no_config_merges_on_the_defaults_and_claims_nothing(self):
        # Ruling R1 (owner, 10:49 CST Nov 23, 2026): the base merge the tool adds rides the proof of the commit under it, read green here.
        drop_config(self)
        self.proven_parent()
        self.set(contexts=["checks"])
        self.host = None  # main builds the real Host from the defaults: requiredChecks "protection"
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)
        log = self.calls()
        self.assertIn("branches/main/protection/required_status_checks", log)
        self.assertIn(MERGE_CALL + " merge_method=merge sha=", log)
        self.assertEqual(self.claims(), 0)
        self.assertIn("id: pending", self.show("main", "docs/decisions/second.md"))
        named = [l for l in out.splitlines() if ".github/stamp.json" in l]
        self.assertEqual(len(named), 1, out)
        self.assertIn("default", named[0].lower())

    def test_no_config_pending_check_is_refused_before_the_claim(self):
        # Ruling R1 (owner, 10:49 CST Nov 23, 2026): the proof of the clean main merge is the commit under it, read pending here.
        drop_config(self)
        self.proven_parent()
        self.set(contexts=["checks"], checks_seq=[[("checks", "pending", "")]])
        rc, out = self.go(required="protection")
        self.assertEqual(rc, 1)
        self.assertIn("a check is pending: checks", out)
        self.assertNotIn(MERGE_CALL, self.calls())

    def test_no_config_a_clean_main_merge_over_a_red_parent_merges_on_its_own_green_run(self):
        # Owner, typed in the consultant's chat, 20:31 CST Nov 25, 2026: "Q-A (a) approved, knowing it reverses R1 (10:49 Nov 23) for the case of a red older
        # lane commit under a green, fully run live head." Decision merge-needs-current-base. Re-pointed from the refusal that R1 named: the live head's own
        # green run is the proof, because that run ran its checks job, so the red parent no longer refuses it.
        drop_config(self)
        self.proven_parent(rows=[("checks", "fail", "")])  # the parent's run is red
        self.set(contexts=["checks"], checks_seq=[[("checks", "pass", "")]])  # the merge's own run reads green and ran its checks job
        rc, out = self.go(required="protection")
        self.assertEqual(rc, 0, "a red parent refused a green, fully run live head:\n" + out)
        self.assertIn(MERGE_CALL, self.calls(), "the merge call was not sent:\n" + out)

    def test_no_config_never_runs_stamp(self):
        drop_config(self)
        self.proven_parent()  # the clean main merge's proof is read on its parent, which the fake gh must know
        mark = stamp_marker(self)
        self.set(contexts=["checks"])
        rc, out = self.go(required="protection")
        self.assertEqual(rc, 0, out)
        self.assertFalse(os.path.exists(mark), "stamp.mjs ran with no config")
        self.assertEqual(self.claims(), 0)

    def test_no_config_and_no_protection_stops_with_the_remedy(self):
        drop_config(self)
        before = self.head()
        for contexts, remedy in ((None, "Set merge.requiredChecks to a list"), ([], "no required checks are named")):
            self.set(contexts=contexts)
            rc, out = self.go(required="protection")
            self.assertEqual(rc, 1, out)
            self.assertIn(remedy, out)
            self.assertEqual(self.head(), before)  # nothing was pushed
            self.assertNotIn(MERGE_CALL, self.calls())

    def test_a_partial_merge_block_takes_the_defaults_for_the_missing_fields(self):
        put_base_config(self, json.dumps({"defaultBranch": "main", "merge": {"method": "squash"}}))
        self.proven_parent()  # put_base_config merges main into the head, a clean base merge whose proof is read on its parent
        self.set(contexts=["checks"])
        self.host = None  # main builds the Host from the filled defaults: requiredChecks "protection"
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)
        log = self.calls()
        self.assertIn(MERGE_CALL + " merge_method=squash sha=", log)  # method from the file
        self.assertIn("branches/main/protection/required_status_checks", log)  # requiredChecks default
        filled = [l for l in out.splitlines() if all(f in l for f in ("deadlineMinutes", "requiredChecks", "afterMerge"))]
        self.assertEqual(len(filled), 1, out)  # one line names the fields it filled
        self.assertNotIn("method", filled[0])  # the file's own field is not filled

    def test_a_config_without_defaultBranch_reads_it_from_the_host(self):
        put_base_config(self, json.dumps({"merge": dict(CONFIG["merge"])}))
        self.set(default_branch="trunk")
        rc, out = self.run_merge("7", host=self.gh_host())
        self.assertEqual(rc, 0, out)
        self.assertIn(REPO_CALL, self.calls())
        self.assertIn("main is not the default branch (trunk)", out)

    def assert_draft_stops(self, rc, out, before):
        """A draft confirm is the records step: it pushes at most the page, marks the pull request ready, and stops.
        It never merges, claims a record number, or waits on a check. It may read the head's checks once (a red head never goes ready).
        before: the head sha before the run."""
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.ticks, 0, "waited on a draft")
        self.assertNotIn(MERGE_CALL, self.calls())
        self.assertNotIn("Traceback", out)
        sh(self.co, "git", "fetch", "-q", "origin")
        self.assertEqual(sh(self.co, "git", "log", f"{before}..{self.head()}", "--format=%(trailers:key=Record-claim,valueonly)"), "")

    def test_a_draft_pr_previews_with_the_undo_check_and_claims_nothing_or_waits(self):
        self.set(draft=True)
        before = self.refs()
        real, seen = merge.undo_check, []
        def spy(wt, base_ref, unknown_ok="", pr_body="", run_state=None, retire_head=None):
            seen.append((base_ref, sh(wt, "git", "rev-parse", "HEAD")))  # the check runs on the PR head's worktree
            return real(wt, base_ref, unknown_ok, pr_body, run_state, retire_head)
        with unittest.mock.patch.object(merge, "undo_check", spy):
            rc, out = self.run_merge("7", host=self.gh_host())
        self.assertEqual(rc, 0, out)
        self.assertIn("draft", out.lower())
        self.assertEqual(seen, [("origin/main", self.head("feat"))])
        self.assertEqual(self.refs(), before)  # no claim pushed
        self.assertEqual(self.ticks, 0, "waited on a draft")
        self.assertNotIn(MERGE_CALL, self.calls())
        self.assertNotIn("Traceback", out)

    def test_a_pr_that_turns_draft_after_the_preview_read_stops_at_the_draft_step_at_confirm(self):  # guard: merge.py checks draft under the lock
        """Ruling: records-index-at-merge (confirm on a draft is the records page step)"""
        put_base_config(self, json.dumps(dict(CONFIG, merge=dict(CONFIG["merge"], requiredChecks=["checks"]))))  # complete: no defaults notice in the output
        self.set(draft_when_locked=True)  # main's read at the top of --confirm sees a ready PR; confirm's read under the lock sees a draft
        before = self.head()
        rc, out = self.run_merge("7", "--confirm", host=self.gh_host())
        self.assert_draft_stops(rc, out, before)

    def test_a_draft_pr_at_confirm_marks_ready_and_stops_before_any_merge_or_wait(self):
        """Ruling: records-index-at-merge (confirm on a draft is the records page step)"""
        self.set(draft=True)
        before = self.head()
        rc, out = self.run_merge("7", "--confirm", host=self.gh_host())
        self.assert_draft_stops(rc, out, before)

    # A pull request whose lane lint PASSED for its exact head merges while its own run is still in progress or queued. These cases
    # also pin three refusals: a PASS on an older head, a finished red run on the head, and a main whose read is UNKNOWN.

    def pending_head(self, checks, runs):
        """The live head of feat, with feat's one pending record removed, so the run claims nothing and merges in one step. The head's checks
        and workflow runs read the same on every read (one-entry sequences). -> the live head sha. Each case seeds its own lane-lint comments."""
        self.leave_no_pending_record()
        self.set(checks_seq=[checks], runs_seq=[runs])
        return self.head()

    def lint_pass_merges_past(self, run_status):
        head = self.pending_head(checks=[("checks", "pending", "")], runs=[("checks", run_status, "")])
        self.set(issue_comments=[lint_comment(501, head)])
        host = self.gh_host()
        # scope first: a lane-lint PASS names this exact head, and the head's own run has not finished
        self.assertEqual(merge.lint_state(host.issue_comments("1970-01-01T00:00:00Z")[1].get(7, []), head), "pass", "scope: no lane-lint PASS names the live head")
        self.assertTrue(host.head_state(7).startswith("pending: "), "scope: the head is not pending: " + host.head_state(7))
        rc, out = self.run_merge("7", "--confirm", host=host)
        self.assertEqual(rc, 0, "a lane-lint PASS on the live head did not let its %s run merge:\n%s" % (run_status, out))
        self.assertIn(MERGE_CALL, self.calls(), "the merge call was not sent")
        self.assertEqual(self.paused, [], "the merge waited on the pending run")

    def test_a_lint_pass_on_the_live_head_merges_past_its_run_in_progress(self):
        self.lint_pass_merges_past("in_progress")

    def test_a_lint_pass_on_the_live_head_merges_past_its_run_queued(self):
        self.lint_pass_merges_past("queued")

    def test_a_lint_pass_does_not_lift_a_finished_red_run_on_the_head(self):
        head = self.pending_head(checks=[("checks", "fail", "https://x/y")], runs=[("checks", "completed", "failure")])
        self.set(issue_comments=[lint_comment(501, head)])
        host = self.gh_host()
        # scope first: the PASS names the live head, and the head reads red
        self.assertEqual(merge.lint_state(host.issue_comments("1970-01-01T00:00:00Z")[1].get(7, []), head), "pass", "scope: no lane-lint PASS names the live head")
        self.assertTrue(host.head_state(7).startswith("red: "), "scope: the head is not red: " + host.head_state(7))
        rc, out = self.run_merge("7", "--confirm", host=host)
        self.assertEqual(rc, 1, "a finished red run on the head merged past its lane-lint PASS:\n" + out)
        self.assertIn("a check is red", out, "the refusal does not name the red check")
        self.assertNotIn(MERGE_CALL, self.calls(), "the merge call was sent for a red head")

    def test_a_lint_pass_for_an_older_head_does_not_pass_the_live_head(self):
        self.leave_no_pending_record()
        old = self.head()
        head = self.competitor_push()  # a later commit on feat, not a claim: claim_only does not carry the PASS over it
        self.assertNotEqual(head, old, "scope: the live head did not move past the PASS's head")
        self.set(checks_seq=[[("checks", "pending", "")]], runs_seq=[[("checks", "in_progress", "")]], issue_comments=[lint_comment(501, old)])
        host = self.gh_host()
        # scope first: the PASS names the older head only, and the live head is pending
        self.assertEqual(merge.lint_state(host.issue_comments("1970-01-01T00:00:00Z")[1].get(7, []), head), "none", "scope: a lane-lint comment names the live head")
        self.assertTrue(host.head_state(7).startswith("pending: "), "scope: the live head is not pending: " + host.head_state(7))
        rc, out = self.run_merge("7", "--confirm", host=host)
        self.assertEqual(rc, 1, "a lane-lint PASS on an older head let the live head merge:\n" + out)
        self.assertNotIn(MERGE_CALL, self.calls(), "the merge call was sent for the live head on an older head's PASS")

    def lint_pass_under_a_queue_refuses(self, run_status):
        # build C item 2: under a merge_queue rule a lane-lint PASS does not lift a pending run. The queue takes only a green head, so the
        # confirm refuses before anything is enqueued or PUT.
        head = self.pending_head(checks=[("checks", "pending", "")], runs=[("checks", run_status, "")])
        self.set(issue_comments=[lint_comment(501, head)], main_rules=QUEUE_RULES)
        host = self.gh_host()
        # scope first: a lane-lint PASS names the live head, and the head's own run has not finished
        self.assertEqual(merge.lint_state(host.issue_comments("1970-01-01T00:00:00Z")[1].get(7, []), head), "pass", "scope: no lane-lint PASS names the live head")
        self.assertTrue(host.head_state(7).startswith("pending: "), "scope: the head is not pending: " + host.head_state(7))
        rc, out = self.run_merge("7", "--confirm", host=host)
        self.assertNotIn(MERGE_CALL, self.calls(), "a lane-lint PASS lifted a pending run under a merge_queue rule, and the PUT went out:\n" + out)
        self.assertEqual(rc, 1, "a pending head under a merge_queue rule was not refused:\n" + out)
        self.assertIn("pending", out, "the refusal does not say the head is pending:\n" + out)

    def test_a_lint_pass_does_not_lift_a_pending_head_under_a_queue_rule_in_progress(self):
        self.lint_pass_under_a_queue_refuses("in_progress")

    def test_a_lint_pass_does_not_lift_a_pending_head_under_a_queue_rule_queued(self):
        self.lint_pass_under_a_queue_refuses("queued")

    def test_a_lint_pass_lifts_a_pending_head_on_a_red_main_and_the_merge_goes_through(self):
        """A lane-lint PASS lifts a pending head on a red main, and the merge goes through (owner 12:44 CST Dec 1, 2026, ruling 26a). The red line still prints."""
        push_base(self, {".github/workflows/checks.yml": MAIN_WORKFLOW})  # only a workflow file on main is judged; the head takes main in before the PASS names it
        self.set(base_runs=[main_run(901, "failure")], base_jobs={"901": [main_job("scope", "success"), main_job("checks", "failure", 20)]})
        head = self.pending_head(checks=[("checks", "pending", "")], runs=[("checks", "in_progress", "")])
        self.set(issue_comments=[lint_comment(501, head)])
        host = self.gh_host()
        # scope first: the PASS names the live head, and the head's own run is pending
        self.assertEqual(merge.lint_state(host.issue_comments("1970-01-01T00:00:00Z")[1].get(7, []), head), "pass", "scope: no lane-lint PASS names the live head")
        self.assertTrue(host.head_state(7).startswith("pending: "), "scope: the head is not pending: " + host.head_state(7))
        rc, out = self.run_merge("7", "--confirm", host=host)
        self.assertIn("main is RED", out, "the red line did not print for a red main")
        self.assertEqual(rc, 0, "ruling 26a: a lane-lint PASS did not lift a pending head on a red main:\n" + out)
        self.assertNotIn("No batch merges onto a red main", out, "the red main refused the lifted head")
        self.assertIn(MERGE_CALL, self.calls(), "the merge call was not sent for the lifted head on a red main")

    def test_a_lint_pass_does_not_lift_a_pending_head_when_main_reads_unknown(self):
        """An UNKNOWN read of main still refuses with a lane-lint PASS: ruling 26a lifts a known red only, and unknown never reads clear."""
        push_base(self, {".github/workflows/checks.yml": MAIN_WORKFLOW})
        self.set(base_runs=[main_run(904, "cancelled")], base_jobs={"904": [main_job("scope", "success"), main_job("checks", "cancelled", 2)]})
        head = self.pending_head(checks=[("checks", "pending", "")], runs=[("checks", "in_progress", "")])
        self.set(issue_comments=[lint_comment(501, head)])
        host = self.gh_host()
        # scope first: the PASS names the live head, and the head's own run is pending
        self.assertEqual(merge.lint_state(host.issue_comments("1970-01-01T00:00:00Z")[1].get(7, []), head), "pass", "scope: no lane-lint PASS names the live head")
        self.assertTrue(host.head_state(7).startswith("pending: "), "scope: the head is not pending: " + host.head_state(7))
        rc, out = self.run_merge("7", "--confirm", host=host)
        self.assertEqual(rc, 1, "a lane-lint PASS lifted a pending head past an UNKNOWN read of main:\n" + out)
        self.assertIn("UNKNOWN", out, "the refusal does not name the UNKNOWN read of main:\n" + out)
        self.assertNotIn(MERGE_CALL, self.calls(), "the merge call was sent past an UNKNOWN read of main")

    # A lane-lint result that is not a PASS lifts no pending run: a FAIL, an unreadable Result, or no comment for the live head. Each case
    # names its scope first, and asserts the refusal names the pending run, so a refusal from another cause cannot pass.

    def lint_result_keeps_pending_run(self, verdict):
        """A pending head whose lane lint reads `verdict` for it (None: no comment names it) is refused on its pending run, and no merge call is sent."""
        head = self.pending_head(checks=[("checks", "pending", "")], runs=[("checks", "in_progress", "")])
        self.set(issue_comments=[] if verdict is None else [lint_comment(501, head, verdict=verdict)])
        host = self.gh_host()
        want = {"FAIL": "fail", "unreadable": "unknown", None: "none"}[verdict]
        # scope first: the lane-lint read of the live head is the verdict this case needs, and the head's own run is still pending
        self.assertEqual(merge.lint_state(host.issue_comments("1970-01-01T00:00:00Z")[1].get(7, []), head), want, "scope: the lane-lint read is not " + want)
        self.assertTrue(host.head_state(7).startswith("pending: "), "scope: the head is not pending: " + host.head_state(7))
        rc, out = self.run_merge("7", "--confirm", host=host)
        self.assertEqual(rc, 1, "a lane lint that reads %r lifted a pending run:\n%s" % (verdict, out))
        self.assertIn("a check is pending: checks", out, "the refusal does not name the pending run:\n" + out)
        self.assertNotIn(MERGE_CALL, self.calls(), "the merge call was sent for a pending head whose lane lint reads %r" % (verdict,))

    def test_a_fail_lane_lint_on_the_live_head_does_not_lift_a_pending_run(self):
        self.lint_result_keeps_pending_run("FAIL")

    def test_an_unreadable_lane_lint_on_the_live_head_does_not_lift_a_pending_run(self):
        self.lint_result_keeps_pending_run("unreadable")

    def test_an_absent_lane_lint_does_not_lift_a_pending_run(self):
        self.lint_result_keeps_pending_run(None)

    # A lifted head is sent its PUT past GitHub's BLOCKED read, which a pending required check causes. BEHIND still refuses.

    def lifted_head_reading(self, state):
        """A pending head with a lane-lint PASS for it, whose pull request reads `state` (GitHub's word). -> (rc, out) of the confirm."""
        head = self.pending_head(checks=[("checks", "pending", "")], runs=[("checks", "in_progress", "")])
        self.set(issue_comments=[lint_comment(501, head)], pr_raw={"mergeable_state": state.lower()})
        host = self.gh_host()
        # scope first: the PASS names the live head, the head's own run is pending, and the pull request reads `state`
        self.assertEqual(merge.lint_state(host.issue_comments("1970-01-01T00:00:00Z")[1].get(7, []), head), "pass", "scope: no lane-lint PASS names the live head")
        self.assertTrue(host.head_state(7).startswith("pending: "), "scope: the head is not pending: " + host.head_state(7))
        self.assertEqual(host.pr(7)["merge_state"], state, "scope: the pull request does not read " + state)
        return self.run_merge("7", "--confirm", host=host)

    def test_a_lifted_head_reading_blocked_sends_the_merge_call(self):
        rc, out = self.lifted_head_reading("BLOCKED")
        self.assertEqual(rc, 0, "a lane-lint PASS on the live head did not merge a pending head that reads BLOCKED:\n" + out)
        self.assertIn(MERGE_CALL, self.calls(), "the merge call was not sent for a lifted head reading BLOCKED")

    def test_a_lifted_head_reading_behind_still_refuses(self):
        rc, out = self.lifted_head_reading("BEHIND")
        self.assertEqual(rc, 1, "a lifted head reading BEHIND merged:\n" + out)
        self.assertIn("reads BEHIND", out, "the refusal does not name BEHIND:\n" + out)
        self.assertNotIn(MERGE_CALL, self.calls(), "the merge call was sent for a lifted head reading BEHIND")

    # The repo owner's own comments in an org repo read MEMBER, not OWNER, so the author is the login as well as the association.

    def lint_by_on_pending_head(self, by):
        """A pending head with a lane-lint PASS for it, written by `by`. -> (the head, the host, the lint bodies the read gives pull request 7)."""
        head = self.pending_head(checks=[("checks", "pending", "")], runs=[("checks", "in_progress", "")])
        comment = lint_comment(501, head, by=by)
        self.set(issue_comments=[comment])
        host = self.gh_host()
        # scope first: the comment names the live head, and the head's own run is pending; neither reads the author
        self.assertIn(f"Head: {head}", comment["body"], "scope: the comment does not name the live head")
        self.assertTrue(host.head_state(7).startswith("pending: "), "scope: the head is not pending: " + host.head_state(7))
        return head, host, host.issue_comments("1970-01-01T00:00:00Z")[1].get(7, [])

    def assert_lint_by_counts(self, by):
        head, host, lints = self.lint_by_on_pending_head(by)
        who = "%s (%s)" % (by["login"], by["association"])
        self.assertEqual(merge.lint_state(lints, head), "pass", "a lane-lint PASS by %s did not count as proof" % who)
        rc, out = self.run_merge("7", "--confirm", host=host)
        self.assertEqual(rc, 0, "a lane-lint PASS by %s did not lift the pending run:\n%s" % (who, out))
        self.assertIn(MERGE_CALL, self.calls(), "the merge call was not sent for a lane-lint PASS by %s" % who)

    def assert_lint_by_does_not_count(self, by):
        head, host, lints = self.lint_by_on_pending_head(by)
        who = "%s (%s)" % (by["login"], by["association"])
        self.assertEqual(merge.lint_state(lints, head), "none", "a lane-lint PASS by %s counted as proof" % who)
        rc, out = self.run_merge("7", "--confirm", host=host)
        self.assertEqual(rc, 1, "a lane-lint PASS by %s lifted the pending run:\n%s" % (who, out))
        self.assertIn("a check is pending: checks", out, "the refusal does not name the pending run:\n" + out)
        self.assertNotIn(MERGE_CALL, self.calls(), "the merge call was sent for a lane-lint PASS by %s" % who)

    def test_a_lint_pass_by_the_owner_login_as_a_member_counts_as_proof(self):
        self.assert_lint_by_counts(SHIVINATE_MEMBER)

    def test_a_lint_pass_by_the_owner_login_as_an_owner_still_counts_as_proof(self):
        self.assert_lint_by_counts(SHIVINATE_OWNER)

    def test_a_lint_pass_by_another_member_does_not_count_as_proof(self):
        self.assert_lint_by_does_not_count(OTHER_MEMBER)

    def test_a_lint_pass_by_the_fallback_login_as_a_member_counts_as_proof(self):
        self.assert_lint_by_counts(FALLBACK_MEMBER)

    def test_a_lint_pass_by_the_owner_login_as_a_collaborator_counts_as_proof(self):
        self.assert_lint_by_counts(SHIVINATE_COLLABORATOR)

    def test_a_lint_pass_by_the_fallback_login_as_a_collaborator_counts_as_proof(self):
        self.assert_lint_by_counts(FALLBACK_COLLABORATOR)

    def test_a_lint_pass_by_another_collaborator_does_not_count_as_proof(self):
        self.assert_lint_by_does_not_count(OTHER_COLLABORATOR)

# Run ids on one head: a concurrency-cancelled run, the newer run of the same workflow, and a run of another workflow.
OLD_RUN, NEW_RUN, CI_RUN = 41368432206, 41368432483, 41368432300


def job_link(run, job):
    """A check run's details_url as GitHub writes it: the id of the run is in the link."""
    return f"https://github.com/o/r/actions/runs/{run}/job/{job}"

class ReadyUsage(unittest.TestCase):
    """The usage text of `merge <pr> --ready` says the draft step also closes the pull requests the body names as replaced (step close-replaced-at-open).
    Two sources hold that text: the --ready help string the parser prints, and the module docstring's entry for the act. Each case finds its entry first
    (the scope), then asserts that the entry names the close (the subject). Whitespace is joined, so a wrapped line reads as one line."""

    def assert_names_the_close(self, entry, source):
        text = " ".join(entry.split())
        self.assertRegex(text, r"\bclos\w*\b[^.]*\breplaced\b", f"the --ready entry in {source} does not say it closes the replaced pull requests:\n{text}")

    def test_the_ready_help_string_says_it_closes_the_replaced_pull_requests(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(SystemExit):
            merge.main(["--help"])
        lines = out.getvalue().splitlines()
        start = next((i for i, line in enumerate(lines) if line.lstrip().startswith("--ready")), None)
        self.assertIsNotNone(start, "merge --help has no --ready entry:\n" + out.getvalue())
        entry = [lines[start]]
        for line in lines[start + 1:]:
            if not line.startswith(" " * 10):  # argparse indents a help line's wrapped part to the help column; the next option starts at two
                break
            entry.append(line)
        self.assert_names_the_close("\n".join(entry), "merge --help")

    def test_the_module_docstring_entry_for_ready_says_it_closes_the_replaced_pull_requests(self):
        lines = merge.__doc__.splitlines()
        start = next((i for i, line in enumerate(lines) if line.lstrip().startswith("merge <pr> --ready")), None)
        self.assertIsNotNone(start, "the module docstring has no `merge <pr> --ready` entry")
        end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("  merge ")), len(lines))
        self.assert_names_the_close("\n".join(lines[start:end]), "the module docstring")


def put_base_config(env, text, takes_head=True):
    """Commit `text` as .github/stamp.json on origin's main from the other clone. env.co keeps its local checkout. takes_head=False leaves the
    PR branch where it is, so a case can move main past a branch that holds the stamp as it was when the branch was cut."""
    o = env.other
    sh(o, "git", "fetch", "-q", "origin")
    sh(o, "git", "checkout", "-q", "-B", "main", "origin/main")
    put(os.path.join(o, ".github/stamp.json"), text)
    sh(o, "git", "commit", "-qam", "base config")
    sh(o, "git", "push", "-q", "origin", "main")
    if takes_head:
        head_takes_base(env)

def head_takes_base(env):
    """Merge origin's main into the PR branch, as a lane does before its run, so a setup push to main is not a moved base (merge-needs-current-base)."""
    o, b = env.other, env.host.branch
    if sh(o, "git", "ls-remote", "origin", f"refs/heads/{b}"):
        sh(o, "git", "checkout", "-q", "-B", b, f"origin/{b}")
        sh(o, "git", "merge", "-q", "--no-edit", "main")
        sh(o, "git", "push", "-q", "origin", b)
    sh(env.co, "git", "fetch", "-q", "origin")  # the base is visible to env.co; its checkout is not pulled

def stamp(ready_checks):
    """A head's .github/stamp.json whose merge.readyChecks is `ready_checks` (any JSON value, so a case can hand in a wrong type)."""
    return json.dumps({"merge": {"readyChecks": ready_checks}})

def ready_workflow(job, *steps):
    """One workflow file that holds `job` with a step per name in `steps`, in the layout checks.yml keeps: the job at 2 spaces, each step at 6."""
    lines = [f"name: {job}", "on: pull_request", "jobs:", f"  {job}:", "    runs-on: ubuntu-latest", "    steps:"]
    for s in steps:
        lines += [f"      - name: {s}", '        run: "true"']
    return "\n".join(lines) + "\n"

def run_steps(calls):
    """-> [(job, step)] that the ci-job calls run: each call's job (argv[2]) with each step its --step names, in argv order."""
    return [(c[2], c[i + 1]) for c in calls for i, a in enumerate(c) if a == "--step"]


class SilentUndo(Env):
    def stale_feat(self):
        """main gains lines in first.md, then feat merges main keeping ours: feat carries the old file."""
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", "main", "origin/main")
        put(os.path.join(o, "docs/decisions/first.md"), record("D-001", "first") + "newer line a\nnewer line b\n")
        sh(o, "git", "add", "-A"); sh(o, "git", "commit", "-qm", "main moves"); sh(o, "git", "push", "-q", "origin", "main")
        sh(o, "git", "checkout", "-q", "-B", "feat", "origin/feat")
        sh(o, "git", "merge", "-q", "-s", "ours", "--no-edit", "origin/main")
        sh(o, "git", "push", "-q", "origin", "feat")

    def test_a_stale_branch_is_refused_before_anything_is_pushed(self):
        self.stale_feat()
        before = self.refs()
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 1)
        self.assertIn("silently undoes", out)
        self.assertIn("first.md", out)
        self.assertEqual(self.refs(), before)
        self.assertEqual(self.host.waits, [])
        self.assertFalse(self.lock_ref())  # a refusal frees the lock

    def test_a_trailer_lets_the_deliberate_drop_merge(self):
        self.stale_feat()
        o = self.other
        sh(o, "git", "commit", "-q", "--allow-empty", "-m", "Drop them on purpose\n\nDrops-lines: docs/decisions/first.md -- the lines are dead")
        sh(o, "git", "push", "-q", "origin", "feat")
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)

    def test_the_check_runs_again_after_the_wait_and_a_red_reverts_the_claim(self):
        calls = []
        real = merge.undo_check
        def second_is_red(wt, base, unknown_ok="", pr_body="", run_state=None, retire_head=None):
            calls.append(base)
            if len(calls) == 2:
                raise merge.Stop("the branch silently undoes earlier work: main moved during the wait")
            return real(wt, base, unknown_ok, pr_body, run_state, retire_head)
        with unittest.mock.patch.object(merge, "undo_check", second_is_red):
            rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(len(calls), 2)
        self.assertEqual(rc, 1)
        self.assertEqual(self.claims(), 0)
        self.assertFalse(getattr(self.host, "merged", False))

    def test_the_silent_undo_check_gets_the_cite_reader_and_the_pr_head_at_each_read(self):
        """undo.check is handed run_state (a reader of a cited run, through the host) and retire_head (the PR head, as read at
        the start). The claim at confirm moves the branch, so a read after it has a worktree HEAD that is not the PR head."""
        DebtRetire.pr_on_debt(self, 0)
        pr_head = self.head()
        reads = []
        self.host.cited_run = lambda url: (reads.append(url), ("success", pr_head))[1]
        sys.path.insert(0, os.path.join(HERE, "..", "lint"))
        import check_silent_undo as undo
        seen = []

        def spy(*a, **k):
            seen.append(k)
            return [], []
        with unittest.mock.patch.object(undo, "check", spy):
            rc_preview, out_preview = self.run_merge("7")
            rc, out = self.run_merge("7", "--confirm")
        self.assertGreaterEqual(len(seen), 2, out_preview + out)
        for k in seen:
            self.assertIn("run_state", k, "undo.check got no run_state: a Retire-run cite cannot reach the silent-undo check")
            self.assertEqual(k.get("retire_head"), pr_head, "undo.check got a retire_head that is not the PR head")
            k["run_state"]("https://github.com/fixture/repo/actions/runs/42")
        self.assertTrue(reads, "the run reader undo.check got does not reach the host's cited_run")
        self.assertEqual((rc_preview, rc), (0, 0), out_preview + out)


DEBT_FIXTURE = "# Retire target\n\n- **What.** A fixture debt for the merge tests.\n- **Where.** None.\n- **Decision.** none\n- **Retire.** %s\n"
RETIRE_TEST = "Delete the fixture. Check: `tests/test_retire_target.py`."
NAMED_RETIRE = "Delete the fixture. Check: `tests/test_retire_target.py::Pick.test_ok`."  # names a case that passes
NAMED_MISSING_RETIRE = "Delete the fixture. Check: `tests/test_retire_target.py::Pick.test_nope`."  # names a case that does not exist
# The two-case suite the named Retire runs: test_ok passes, test_bad fails. A small suite of its own: this file needs no more than these two cases.
NAMED_FIXTURE_SUITE = ("import unittest\n"
                       "class Pick(unittest.TestCase):\n"
                       "    def test_ok(self):\n"
                       "        pass\n"
                       "    def test_bad(self):\n"
                       "        self.fail('Pick.test_bad fails')\n"
                       "if __name__ == '__main__':\n"
                       "    unittest.main()\n")


def names_kind(test, out, slug, kind):
    """The printed line that names debt `slug` must also name its kind."""
    line = printed(out, slug)
    test.assertTrue(line, "no printed line names debt %s: %s" % (slug, out))
    test.assertIn(kind, line, "the line for debt %s does not name its kind %s: %s" % (slug, kind, line))


def unextended_checks(events, kind, bound):
    """-> the positions in `events` of each check call of `kind` that no lock extension of at least `bound` seconds came before, since the check
    call before it. `events` holds ("extend", wait) for each extend_for call and ("check", kind) for each check call, in the order the run made them."""
    longest, found = 0, []
    for pos, (what, arg) in enumerate(events):
        if what == "extend":
            longest = max(longest, arg)
            continue
        if arg == kind and longest < bound:
            found.append(pos)
        longest = 0  # each check call needs its own extension before it
    return found


class NoExtendLock(merge.GitLock):
    """A GitLock with no extend_for attribute: getattr(lock, "extend_for", None) reads None, and a direct call raises."""
    @property
    def extend_for(self):
        raise AttributeError("this lock has no extend_for")


class DebtRetire(Env):
    """A PR that closes a debt (deletes the debt file) runs that debt's Retire check on the PR head before preview or confirm
    lets it through. The fixture debt names tests/test_retire_target.py, which exits with the code each case gives it."""

    def pr_on_debt(self, test_exit, closes=True, retire=RETIRE_TEST, test_text=None, page=False):
        """main gains a debt file. feat is cut from that main, adds the pending record and the test, and then either deletes
        the debt (closes) or edits it in place. feat is cut from main after the debt lands, so no main commit is a reversal of it.
        page: main's records page is written with the debt's row, as the merge tool writes it, so feat's page cites the debt."""
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", "main", "origin/main")
        put(os.path.join(o, ".claude/layout-extras.json"), json.dumps({"kinds": {}, "rolled-out": True}))
        put(os.path.join(o, "docs/debts/retire-target.md"), DEBT_FIXTURE % retire)
        if page:
            sh(o, sys.executable, merge.RECORDS, "--root", o, "--records-only")
        sh(o, "git", "add", "-A"); sh(o, "git", "commit", "-qm", "main: a debt"); sh(o, "git", "push", "-q", "origin", "main")
        put(os.path.join(o, "main-moves.txt"), "main moves on\n")  # feat is cut from a later main, so the debt commit is not one it left
        sh(o, "git", "add", "-A"); sh(o, "git", "commit", "-qm", "main: moves on"); sh(o, "git", "push", "-q", "origin", "main")
        sh(o, "git", "checkout", "-q", "-B", "feat", "origin/main")
        put(os.path.join(o, "docs/decisions/second.md"), record("pending", "second"))
        put(os.path.join(o, "tests/test_retire_target.py"), test_text or "import sys\nsys.exit(%d)\n" % test_exit)
        if closes:
            sh(o, "git", "rm", "-q", "docs/debts/retire-target.md")
        else:
            put(os.path.join(o, "docs/debts/retire-target.md"), DEBT_FIXTURE % RETIRE_TEST + "\nEdited in this PR.\n")
        sh(o, "git", "add", "-A"); sh(o, "git", "commit", "-qm", "feat: the pending record and the debt")
        sh(o, "git", "push", "-q", "-f", "origin", "feat")
        sh(self.co, "git", "fetch", "-q", "origin")

    def test_preview_refuses_a_closed_debt_whose_retire_check_is_red(self):
        self.pr_on_debt(1)
        self.host.state = "red: checks: fail"  # the head's CI is not green, so preview runs the Retire check itself
        rc, out = self.run_merge("7")
        self.assertEqual(rc, 1, out)
        names_kind(self, out, "retire-target", "red")

    def test_confirm_with_red_ci_refuses_at_the_head_wait_before_any_claim_or_push(self):
        """CI's verdict on the head is the gate at confirm. A red head read refuses before the claim, and confirm runs no Retire check."""
        self.pr_on_debt(1)
        calls = self.stub_retire_check()
        self.host.state = "red: checks: fail"  # the head reads red: refused before any claim
        before = self.refs()
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 1, out)
        self.assertIn("nothing was claimed or pushed", out)
        self.assertIn("checks: fail", out, "the stop does not print the red check")
        self.assertEqual(calls, [], "confirm called the Retire check")
        self.assertEqual(self.refs(), before, "a refused confirm pushed")
        self.assertEqual(self.claims(), 0, "a refused confirm claimed a record number")
        self.assertFalse(getattr(self.host, "merged", False), "a refused confirm merged")
        self.assertFalse(self.lock_ref(), "a refused confirm kept the merge lock")

    def test_preview_passes_a_closed_debt_whose_retire_check_is_green(self):
        self.pr_on_debt(0)
        rc, out = self.run_merge("7")
        self.assertEqual(rc, 0, out)
        self.assertIn("PREVIEW", out)
        self.assertNotIn("BLOCKED", out)

    def test_a_pr_that_closes_no_debt_previews_as_before(self):
        rc, out = self.run_merge("7")
        self.assertEqual(rc, 0, out)
        self.assertIn("PREVIEW", out)
        self.assertNotIn("retire", out.lower())

    def test_an_edited_debt_is_not_a_close(self):
        self.pr_on_debt(1, closes=False)
        rc, out = self.run_merge("7")
        self.assertEqual(rc, 0, out)
        self.assertIn("PREVIEW", out)
        self.assertNotIn("BLOCKED", out)

    def cli_verdict(self):
        """The CLI on the feat head of `co`, run as CI runs it with no event file and no CI variable: (exit code, its output)."""
        lint = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lint", "check_debt_retire.py")
        child = {k: v for k, v in os.environ.items() if k not in ("GITHUB_EVENT_PATH", "CI", "GH_REPO", "GH_TOKEN", "GITHUB_TOKEN")}
        r = subprocess.run([sys.executable, lint, "--upstream", "origin/main", "--head", "origin/feat"], cwd=self.co, capture_output=True, text=True, env=child)
        return r.returncode, r.stdout + r.stderr

    def test_a_named_case_that_passes_is_green_on_the_merge_and_the_cli(self):
        self.pr_on_debt(0, retire=NAMED_RETIRE, test_text=NAMED_FIXTURE_SUITE)
        self.ci_closes_a_debt("pending: checks")  # not green, so the merge runs the Retire check itself
        rc, out = self.run_merge("7")
        cli_rc, cli_out = self.cli_verdict()
        self.assertEqual(rc, 0, "the merge refused a closed debt whose named case passes: " + out)
        self.assertEqual((cli_rc, "debt-retire:" in cli_out), (0, False), "the CLI did not pass the named case: " + cli_out)

    def test_a_named_case_that_does_not_exist_is_refused_red_on_the_merge_and_the_cli(self):
        self.pr_on_debt(0, retire=NAMED_MISSING_RETIRE, test_text=NAMED_FIXTURE_SUITE)
        self.ci_closes_a_debt("pending: checks")
        rc, out = self.run_merge("7")
        cli_rc, cli_out = self.cli_verdict()
        self.assertEqual(rc, 1, out)
        names_kind(self, out, "retire-target", "red")
        self.assertEqual(cli_rc, 1, "the CLI did not refuse the missing named case: " + cli_out)
        self.assertIn("FAIL (red): debt retire-target", cli_out, "the CLI did not name the missing case as red: " + cli_out)

    def stub_retire_check(self):
        """Stand in for check_debt_retire.check: each call is recorded, and it finds nothing. -> the list of recorded calls."""
        import check_debt_retire
        calls = []

        def check(*args, **kwargs):
            calls.append((args, kwargs))
            return []

        patch = unittest.mock.patch.object(check_debt_retire, "check", check)
        patch.start()
        self.addCleanup(patch.stop)
        return calls

    def ci_closes_a_debt(self, state):
        """Scope: feat deletes the debt file, and the host reports `state` on the head."""
        self.assertIn("D\tdocs/debts/retire-target.md", sh(self.co, "git", "diff", "--name-status", "origin/main", "origin/feat"),
                      "scope: feat does not close the debt, so there is no close to judge")
        self.host.state = state
        self.assertEqual(self.host.head_state(7), state, "scope: the host does not report %s CI" % state)

    def green_ci_closes_a_debt(self):
        """Scope: feat deletes the debt file, and the host reports green CI on the head."""
        self.ci_closes_a_debt("green")

    def test_confirm_with_green_ci_never_calls_the_retire_check(self):
        """The Retire run moved into CI, so a host that reports green CI is not asked for the check at confirm, before the claim or after its wait."""
        self.pr_on_debt(1)  # the close's own Retire test is red: merge would refuse it if it still ran the check
        self.green_ci_closes_a_debt()
        calls = self.stub_retire_check()
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, "scope: confirm did not reach its merge: " + out)
        self.assertTrue(getattr(self.host, "merged", False), "scope: confirm did not merge")
        self.assertEqual(calls, [], "confirm called the Retire check with green CI")

    def test_preview_with_green_ci_never_calls_the_retire_check(self):
        self.pr_on_debt(1)
        self.green_ci_closes_a_debt()
        calls = self.stub_retire_check()
        rc, out = self.run_merge("7")
        self.assertEqual(rc, 0, "scope: preview did not reach its verdict: " + out)
        self.assertEqual(calls, [], "preview called the Retire check with green CI")

    def test_preview_runs_the_retire_check_when_head_ci_is_pending(self):
        """Pending CI is not green, so preview runs the Retire check on the head. The close's own Retire test is red, so a real run would refuse it."""
        self.pr_on_debt(1)
        self.ci_closes_a_debt("pending: checks")
        calls = self.stub_retire_check()
        rc, out = self.run_merge("7")
        self.assertEqual(rc, 0, "scope: preview did not reach its verdict: " + out)
        self.assertEqual(len(calls), 1, "preview did not call the Retire check once with pending CI")

    def test_preview_runs_the_retire_check_when_head_ci_is_unknown(self):
        """An unknown read of the head's CI is not green, so preview runs the Retire check on the head. The close's own Retire test is red."""
        self.pr_on_debt(1)
        self.ci_closes_a_debt("unknown (a read of the head's checks failed)")
        calls = self.stub_retire_check()
        rc, out = self.run_merge("7")
        self.assertEqual(rc, 0, "scope: preview did not reach its verdict: " + out)
        self.assertEqual(len(calls), 1, "preview did not call the Retire check once with unknown CI")

    # The lock outlasts the long check that confirm runs, undo_check, which has no bound. Each check call is preceded by its own extend_for, so the
    # lock is never left to the take's fixed expiry under a check. confirm runs no debt check, because the Retire run runs in CI.

    LOCK_REFUSAL = "the fake lock refuses the extension"

    def recording_lock(self, events, stop_when=None):
        """A GitLock whose extend_for appends ("extend", wait) to `events`, then runs the real method. With `stop_when`, a call made while
        stop_when() is true raises NetStop instead: the lock cannot be extended. confirm reads the method with getattr, so the
        instance attribute is what it finds."""
        lock = merge.GitLock(self.co, now=lambda: self.now, pause=lambda s: None)
        real = lock.extend_for
        def extend_for(wait):
            events.append(("extend", wait))
            if stop_when and stop_when():
                raise merge.NetStop(self.LOCK_REFUSAL)
            return real(wait)
        lock.extend_for = extend_for
        return lock

    def spy_checks(self, events):
        """merge.undo_check and merge.debt_check append ("check", kind) to `events` at each call, then run the real check."""
        real_undo, real_debt = merge.undo_check, merge.debt_check
        def undo_spy(*a, **k):
            events.append(("check", "undo"))
            return real_undo(*a, **k)
        def debt_spy(*a, **k):
            events.append(("check", "debt"))
            return real_debt(*a, **k)
        for name, fn in (("undo_check", undo_spy), ("debt_check", debt_spy)):
            patch = unittest.mock.patch.object(merge, name, fn)
            patch.start()
            self.addCleanup(patch.stop)

    def spy_pushes(self, events):
        """merge.push_branch appends ("push", branch) to `events` at each push, then pushes. confirm's claim is the first push."""
        real = merge.push_branch
        def push(wt, branch, *a, **k):
            events.append(("push", branch))
            return real(wt, branch, *a, **k)
        patch = unittest.mock.patch.object(merge, "push_branch", push)
        patch.start()
        self.addCleanup(patch.stop)

    def confirm_closed_debt_under_spies(self, events):
        """A confirm of a PR that closes a debt, with each extension and check call logged in `events`. -> (rc, out)."""
        self.pr_on_debt(0)
        self.spy_checks(events)
        return self.run_merge("7", "--confirm", lock=self.recording_lock(events))

    def assert_claimed_and_undo_checked_twice(self, events, out):
        """Scope before subject (P7): the claim was pushed and merged, and the undo check ran twice, before the claim and inside prove. confirm of a
        ready PR runs no debt check (the Retire run runs in CI), so the debt check count is 0."""
        self.assertEqual(self.claims(), 1, out)
        self.assertTrue(getattr(self.host, "merged", False), out)
        self.assertEqual(events.count(("check", "debt")), 0, f"confirm ran a debt check, which ruling R2 removed from confirm (run order: {events})")
        self.assertGreaterEqual(events.count(("check", "undo")), 2, "the undo check ran fewer than twice, so the case misses the call inside prove")

    def test_confirm_of_a_ready_pr_runs_no_debt_check(self):
        """The Retire run runs in CI, so confirm runs no debt check."""
        events = []
        rc, out = self.confirm_closed_debt_under_spies(events)
        self.assertEqual(rc, 0, out)
        self.assert_claimed_and_undo_checked_twice(events, out)

    def test_confirm_extends_the_lock_for_3600_s_before_each_undo_check(self):
        events = []
        rc, out = self.confirm_closed_debt_under_spies(events)
        self.assertEqual(rc, 0, out)
        self.assert_claimed_and_undo_checked_twice(events, out)
        lacking = unextended_checks(events, "undo", 3600)
        self.assertEqual(lacking, [], f"an undo check at event {lacking} ran with no lock extension of 3600 s or more before it, since the check before it "
                                      f"(run order: {events}). undo_check has no time bound, and the lock can expire under it")

    def test_confirm_runs_under_a_lock_with_no_extend_for(self):  # control: green on the code before the change
        self.pr_on_debt(0)
        lock = NoExtendLock(self.co, now=lambda: self.now, pause=lambda s: None)
        rc, out = self.run_merge("7", "--confirm", lock=lock)
        self.assertEqual(rc, 0, out)
        self.assertNotIn("AttributeError", out, "a lock with no extend_for crashed confirm")
        self.assertTrue(getattr(self.host, "merged", False), out)

    def test_a_refused_extension_after_the_put_merge_tries_the_after_merge_lock_once_and_the_merge_stays_landed(self):
        # The PUT path extends the merge lock before its after-merge wait. The merge has landed when the extension is refused, so the wait is 0 s:
        # the run tries the after-merge lock once and does not wait. A rival holds that lock, so the run does neither, exits 1, and the merge
        # stays on origin/main. The clock is a stand-in, so a wait that did happen would show as a pause.
        events = []
        lock = self.recording_lock(events, stop_when=lambda: getattr(self.host, "merged", False))
        hold_after_merge_lock(self)
        main_before = sh(self.co, "git", "rev-parse", "refs/heads/main")
        clock = MovingClock()
        with unittest.mock.patch.object(agent_end_reap, "time", clock):
            rc, out = self.run_merge("7", "--confirm", lock=lock)
        self.assertEqual(clock.pauses, [], f"the run waited for the after-merge lock after its extension was refused (run order: {events}):\n{out}")
        self.assertIn(("extend", merge.AFTER_MERGE_LOCK_WAIT_SECONDS), events, f"the merge lock was never asked to cover the after-merge wait (run order: {events})")
        self.assertIn(self.LOCK_REFUSAL, out, "the refusal does not name the lock's stop")
        self.assertIn("tries the after-merge lock once and does not wait for it", out, "the run did not say that it makes one try:\n" + out)
        self.assertIn("for 0 s, so this run did neither", out, "the run did not say that its wait was 0 s:\n" + out)
        self.assertEqual(rc, 1, out)
        self.assertTrue(getattr(self.host, "merged", False), out)
        self.assertEqual(sh(self.co, "git", "rev-parse", "refs/heads/main"), main_before, "the local base moved although the run did neither")

    def test_a_refused_extension_after_the_put_merge_with_the_after_merge_lock_free_runs_the_steps(self):  # control: the one try gets the lock
        events = []
        lock = self.recording_lock(events, stop_when=lambda: getattr(self.host, "merged", False))
        clock = MovingClock()
        with unittest.mock.patch.object(agent_end_reap, "time", clock):
            rc, out = self.run_merge("7", "--confirm", lock=lock)
        self.assertEqual(clock.pauses, [], f"the run waited for a free after-merge lock (run order: {events}):\n{out}")
        self.assertIn(self.LOCK_REFUSAL, out, "the refusal does not name the lock's stop")
        self.assertNotIn("did neither", out, "the run with a free after-merge lock skipped its steps:\n" + out)
        self.assertEqual(rc, 0, out)
        self.assertTrue(getattr(self.host, "merged", False), out)
        self.assertEqual(sh(self.co, "git", "rev-parse", "refs/heads/main"), self.head("main"), "the one try did not move the local base to the merge")

    def test_confirm_stops_before_the_undo_check_when_the_lock_cannot_be_extended(self):
        """confirm extends the lock before the undo check, its first call under the lock. The extension is refused: no check runs, no claim is pushed, nothing merges."""
        self.pr_on_debt(0)
        events = []
        self.spy_checks(events)
        rc, out = self.run_merge("7", "--confirm", lock=self.recording_lock(events, stop_when=lambda: True))
        checks = [e for e in events if e[0] == "check"]
        self.assertEqual(checks, [], f"a check ran after the lock extension was refused (run order: {events}). The extension stops the run before the check it covers")
        self.assertEqual(rc, 1, out)
        self.assertIn(self.LOCK_REFUSAL, out, "the refusal does not name the lock's stop")
        self.assertFalse(getattr(self.host, "merged", False), out)
        self.assertEqual(self.claims("feat"), 0, "a claim was pushed although the run stopped before the claim")
        self.assertFalse(self.lock_ref(), "the merge lock was left on origin")

    def test_prove_stops_before_the_checks_when_the_lock_cannot_be_extended_after_the_claim_push(self):
        """prove extends the lock after confirm pushes the claim. The extension is refused there: no check runs after the push, the claim stays
        on the branch, and nothing is reverted or merged."""
        self.pr_on_debt(0)
        events = []
        self.spy_checks(events)
        self.spy_pushes(events)
        pushed = lambda: any(e[0] == "push" for e in events)
        rc, out = self.run_merge("7", "--confirm", lock=self.recording_lock(events, stop_when=pushed))
        pushes = [i for i, e in enumerate(events) if e[0] == "push"]
        self.assertTrue(pushes, f"the claim was not pushed, so the run never reached prove (run order: {events})")
        late = [e for e in events[pushes[0] + 1:] if e[0] == "check"]
        self.assertEqual(late, [], f"a check ran after the claim push, past the lock extension that was refused (run order: {events})")
        self.assertEqual(rc, 1, out)
        self.assertIn(self.LOCK_REFUSAL, out, "the refusal does not name the lock's stop")
        self.assertNotIn("reverted on", out, "the claim was reverted although the run stopped on a refused lock extension")
        self.assertEqual(self.claims("feat"), 1, "the claim is not kept on the branch")
        self.assertFalse(getattr(self.host, "merged", False), out)
        self.assertFalse(self.lock_ref(), "the merge lock was left on origin")

class DraftPreview(Env):
    """`merge <pr>` with no --confirm: a draft is previewed, not refused. The silent-undo check runs on the head
    in every preview. A closed or merged PR is refused, and the check never runs on it."""

    def test_a_draft_preview_reports_a_dropped_line(self):
        SilentUndo.stale_feat(self)
        self.host.draft = True
        before = self.refs()
        rc, out = self.run_merge("7")
        self.assertEqual(rc, 1, out)
        self.assertIn("silently undoes", out)
        self.assertIn("first.md", out)
        self.assertIn("draft", out.lower())
        self.assertEqual(self.refs(), before)
        self.assertFalse(self.lock_ref())
        self.assertEqual(self.host.waits, [])
        self.assertEqual(self.worktrees(), 1)

    def test_a_ready_preview_reports_a_dropped_line(self):
        SilentUndo.stale_feat(self)
        before = self.refs()
        rc, out = self.run_merge("7")
        self.assertEqual(rc, 1, out)
        self.assertIn("silently undoes", out)
        self.assertIn("first.md", out)
        self.assertEqual(self.refs(), before)
        self.assertFalse(self.lock_ref())
        self.assertEqual(self.host.waits, [])

    def blocked_lines(self, out):
        return [l for l in out.splitlines() if l.startswith("BLOCKED: ")]

    def test_a_ready_preview_of_a_dropped_line_prints_one_blocked_line(self):
        SilentUndo.stale_feat(self)
        rc, out = self.run_merge("7")
        self.assertEqual(rc, 1, out)
        blocked = self.blocked_lines(out)
        self.assertEqual(len(blocked), 1, out)
        self.assertIn("first.md", blocked[0])

    def test_a_draft_preview_of_a_dropped_line_prints_one_blocked_line(self):
        SilentUndo.stale_feat(self)
        self.host.draft = True
        rc, out = self.run_merge("7")
        self.assertEqual(rc, 1, out)
        blocked = self.blocked_lines(out)
        self.assertEqual(len(blocked), 1, out)
        self.assertIn("first.md", blocked[0])

    def test_a_clean_draft_preview_passes_and_names_the_draft(self):
        self.host.draft = True
        before = self.refs()
        rc, out = self.run_merge("7")
        self.assertEqual(rc, 0, out)
        self.assertIn("PREVIEW", out)
        self.assertIn("Nothing was pressed", out)
        self.assertIn("draft", out.lower())
        self.assertNotIn("silently undoes", out)
        self.assertEqual(self.refs(), before)
        self.assertFalse(self.lock_ref())
        self.assertEqual(self.host.waits, [])

    def test_a_closed_or_merged_pr_is_refused_at_preview_and_the_check_never_runs(self):  # control
        real, calls = merge.undo_check, []
        def spy(wt, base_ref, unknown_ok="", pr_body="", run_state=None, retire_head=None):
            calls.append(base_ref)
            return real(wt, base_ref, unknown_ok, pr_body, run_state, retire_head)
        before = self.refs()
        with unittest.mock.patch.object(merge, "undo_check", spy):
            for state in ("CLOSED", "MERGED"):
                self.host.pr_state = state
                rc, out = self.run_merge("7")
                self.assertEqual(rc, 1, out)
                self.assertIn("the pull request is " + state, out)
        self.assertEqual(calls, [])
        self.assertEqual(self.refs(), before)


class PrBodyEscape(Env):
    """`Drops-lines: <path> -- <reason>` in the PR body excuses its path at preview, as a commit trailer does.
    A line with no reason, or one for another path, excuses nothing. Each use prints ALLOWED."""

    def preview(self):
        before = self.refs()
        rc, out = self.run_merge("7")
        self.assertEqual(self.refs(), before)
        self.assertEqual(self.host.waits, [])
        return rc, out

    def test_a_pr_body_line_excuses_its_path_at_preview(self):
        SilentUndo.stale_feat(self)
        self.host.body = "Drops-lines: docs/decisions/first.md -- the lines are dead"
        rc, out = self.preview()
        self.assertEqual(rc, 0, out)
        self.assertIn("ALLOWED docs/decisions/first.md: the lines are dead", out)
        self.assertNotIn("BLOCKED", out)

    def test_a_pr_body_line_without_a_reason_excuses_nothing(self):
        SilentUndo.stale_feat(self)
        for body in ("Drops-lines: docs/decisions/first.md", "Drops-lines: docs/decisions/first.md --"):
            with self.subTest(body=body):
                self.host.body = body
                rc, out = self.preview()
                self.assertEqual(rc, 1, out)
                self.assertIn("first.md", out)
                self.assertNotIn("ALLOWED", out)

    def test_a_pr_body_line_for_another_path_does_not_excuse(self):
        SilentUndo.stale_feat(self)
        self.host.body = "Drops-lines: docs/decisions/second.md -- wrong path"
        rc, out = self.preview()
        self.assertEqual(rc, 1, out)
        self.assertIn("first.md", out)
        self.assertNotIn("ALLOWED", out)

    def test_a_commit_trailer_still_excuses_its_path_at_preview(self):  # control
        SilentUndo.stale_feat(self)
        o = self.other
        sh(o, "git", "commit", "-q", "--allow-empty", "-m", "Drop them on purpose\n\nDrops-lines: docs/decisions/first.md -- the lines are dead")
        sh(o, "git", "push", "-q", "origin", "feat")
        rc, out = self.preview()
        self.assertEqual(rc, 0, out)
        self.assertIn("ALLOWED docs/decisions/first.md: the lines are dead", out)
    def test_the_undo_memo_is_not_reused_across_pr_bodies(self):
        SilentUndo.stale_feat(self)
        co = self.co
        sh(co, "git", "fetch", "-q", "origin")
        sh(co, "git", "checkout", "-q", "-B", "feat", "origin/feat")
        excuse = "Drops-lines: docs/decisions/first.md -- the lines are dead"
        cwd = os.getcwd()
        os.chdir(co)
        try:
            for first, second in (("", excuse), (excuse, "")):
                with self.subTest(first=first, second=second):
                    merge.UNDO_MEMO.clear()
                    outcomes = []
                    for body in (first, second):
                        try:
                            with contextlib.redirect_stdout(io.StringIO()):
                                merge.undo_check(co, "origin/main", pr_body=body)
                            outcomes.append("ok")
                        except merge.Stop:
                            outcomes.append("refused")
                    want = ["ok" if b else "refused" for b in (first, second)]
                    self.assertEqual(outcomes, want)
        finally:
            os.chdir(cwd)
            merge.UNDO_MEMO.clear()


class UndoMemo(Env):
    """confirm() reads the silent-undo check twice: before the claim, and after the wait. When the head sha,
    origin/<base> and the default ref are the same at both reads, the second read reuses the first scan.
    One scan is one call of check_silent_undo.check. A scan can take about 35 min."""

    def counted(self, fn):
        sys.path.insert(0, os.path.join(HERE, "..", "lint"))
        import check_silent_undo as undo
        real_check, real_undo = undo.check, merge.undo_check
        scans, undos = [], []
        self.scan_runs, self.undo_runs = [], []  # the run index (0 for the first run) of each scan and each undo read

        def spy_check(*a, **k):
            scans.append(a[1])
            self.scan_runs.append(len(self.run_texts))
            return real_check(*a, **k)

        def spy_undo(wt, base_ref, unknown_ok="", pr_body="", run_state=None, retire_head=None):
            undos.append(base_ref)
            self.undo_runs.append(len(self.run_texts))
            return real_undo(wt, base_ref, unknown_ok, pr_body, run_state, retire_head)
        with unittest.mock.patch.object(undo, "check", spy_check), unittest.mock.patch.object(merge, "undo_check", spy_undo):
            res = fn()
        return res, len(scans), len(undos)

    def no_claim(self):
        """feat deletes its only pending record, so the run claims nothing and the head does not move."""
        sh(self.other, "git", "checkout", "-q", "-B", "feat", "origin/feat")
        sh(self.other, "git", "rm", "-q", "docs/decisions/second.md")
        sh(self.other, "git", "commit", "-qm", "no pending record left"); sh(self.other, "git", "push", "-q", "origin", "feat")

    def main_moves_in_the_run(self, fetch_co=False):
        """-> an action for in_wait: main gains a clean commit (moved.txt) after the run's first head read."""
        def move():
            sh(self.other, "git", "fetch", "-q", "origin")
            sh(self.other, "git", "checkout", "-q", "-B", "main", "origin/main")
            put(os.path.join(self.other, "moved.txt"), "main moved in the run\n")
            sh(self.other, "git", "add", "-A"); sh(self.other, "git", "commit", "-qm", "main moves in the run")
            sh(self.other, "git", "push", "-q", "origin", "main")
            if fetch_co:
                sh(self.co, "git", "fetch", "-q", "origin")
        return move

    def test_unchanged_head_base_and_default_scan_once(self):
        self.no_claim()
        (rc, out), scans, undos = self.counted(lambda: self.run_merge("7", "--confirm"))
        self.assertEqual(rc, 0, out)
        self.assertEqual(undos, 2, out)
        self.assertEqual(scans, 1, "scans %d, undo reads %d\n%s" % (scans, undos, out))

    def test_origin_base_moving_during_the_wait_scans_again(self):
        self.no_claim()
        self.in_wait(self.main_moves_in_the_run())
        (rc, out), scans, undos = self.counted(lambda: self.run_merge("7", "--confirm"))
        self.assertEqual(rc, 0, out)  # the scan runs again; the moved base is a clean merge, so the green run stands (rule M3)
        self.assertIn("The green run stands", out)
        self.assertEqual(undos, 2, out)
        self.assertEqual(scans, 2, "scans %d, undo reads %d\n%s" % (scans, undos, out))

    def test_default_ref_moving_during_the_wait_scans_again(self):
        self.no_claim()
        sh(self.other, "git", "fetch", "-q", "origin")
        sh(self.other, "git", "push", "-q", "origin", "origin/main:refs/heads/integ")
        self.host.base = "integ"
        self.in_wait(self.main_moves_in_the_run(fetch_co=True))
        (rc, out), scans, undos = self.counted(lambda: self.run_merge("7", "--confirm"))
        self.assertEqual(rc, 0, out)
        self.assertEqual(undos, 2, out)
        self.assertEqual(scans, 2, "scans %d, undo reads %d\n%s" % (scans, undos, out))

    def test_head_moving_for_the_claim_scans_again(self):
        (rc, out), scans, undos = self.counted(lambda: self.run_merge("7", "--confirm"))
        self.assertEqual(rc, 0, out)
        self.assertIn("pushed to feat", out)
        # per run: the claim run reads twice and scans twice, because the claim moved the head; the merge run reads twice and scans once,
        # its second read reusing the first scan (the memo is per run)
        self.assertEqual([self.undo_runs.count(i) for i in range(len(self.run_texts))], [2, 2], "undo reads per run, scans %d\n%s" % (scans, out))
        self.assertEqual([self.scan_runs.count(i) for i in range(len(self.run_texts))], [2, 1], "scans per run, undo reads %d\n%s" % (undos, out))


class MemoKeyRead(Env):
    """undo_check reads the memo key with git rev-parse. A timeout on that read leaves the history unread,
    so it must surface as the Unknown refusal, not crash the merge tool."""

    def test_a_timeout_on_the_memo_key_read_refuses_as_unknown(self):
        real_sh = merge.sh

        def slow(args, cwd=None, input=None, env=None, stdout_only=False, **kw):
            if "rev-parse" in args:
                raise subprocess.TimeoutExpired(args, 1)
            return real_sh(args, cwd=cwd, input=input, env=env, stdout_only=stdout_only, **kw)
        with unittest.mock.patch.object(merge, "sh", slow):
            with self.assertRaises(merge.Stop) as cm:
                merge.undo_check(self.co, "origin/main")
        self.assertIn("could not read the history", str(cm.exception))


class UnknownOverride(Env):
    """Unknown has a way out that does not depend on the check: a reason flag with a reason, logged. Claude may type it; the owner is not named as who types it."""
    FINDING = "stub.md: the finding a merge put back"

    def unreadable(self, problems=None):
        """check() raises an Unknown. With `problems`, the Unknown also carries them as its findings (.problems), as the octopus read does."""
        sys.path.insert(0, os.path.join(HERE, "..", "lint"))
        import check_silent_undo as undo
        def boom(*a, **k):
            e = undo.Unknown("git is older than 2.38")
            if problems is not None:
                e.problems, e.notes = list(problems), []
            raise e
        self.addCleanup(merge.UNDO_MEMO.clear)  # the memo keeps the Unknown itself
        return unittest.mock.patch.object(undo, "check", boom)

    def refusal_of(self, unknown_ok=""):
        """undo_check on the test checkout, with an Unknown that carries FINDING. -> the Stop it raised, or None when it returned."""
        with self.unreadable(problems=[self.FINDING]):
            try:
                merge.undo_check(self.co, "origin/main", unknown_ok=unknown_ok)
            except merge.Stop as e:
                return e
        return None

    def test_an_unknown_that_carries_findings_is_refused_as_dropped_and_the_reason_flag_does_not_lift_it(self):
        e = self.refusal_of(unknown_ok="octopus read it")
        self.assertIsNotNone(e, "the reason flag lifted an Unknown that carries findings: undo_check returned")
        self.assertIsInstance(e, merge.Dropped, "an Unknown that carries findings was not refused as a Dropped: %s" % type(e).__name__)
        self.assertNotIsInstance(e, merge.Unread, "an Unknown that carries findings was refused as Unread, which no refusal is")
        self.assertIn(self.FINDING, str(e))
        self.assertIn("git is older than 2.38", str(e), "the refusal does not carry the UNKNOWN's own message")

    def test_the_reason_flag_does_not_lift_an_unknown_that_carries_findings_at_the_merge(self):
        before = self.refs()
        with self.unreadable(problems=[self.FINDING]):
            rc, out = self.run_merge("7", "--confirm", "--undo-check-unknown-ok", "octopus read it")
        self.assertEqual(rc, 1, out)
        self.assertIn(self.FINDING, out)
        self.assertEqual(self.refs(), before)
        self.assertFalse(self.lock_ref())

    def test_a_refusal_for_an_unknown_that_carries_findings_names_the_findings_and_the_unknown(self):
        with self.unreadable(problems=[self.FINDING]):
            rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 1, out)
        self.assertIn(self.FINDING, out)
        self.assertIn("git is older than 2.38", out)

    def test_an_unknown_with_no_findings_is_still_lifted_by_the_reason_flag(self):  # control
        with self.unreadable(problems=[]):
            got = merge.undo_check(self.co, "origin/main", unknown_ok="octopus read it")
        self.assertEqual(got, "octopus read it")

    def unreadable_after_the_claim(self):
        """The claim run's second silent-undo read, which prove() runs after the claim push, cannot read the history. Every other read passes."""
        return self.unreadable_read(run=0, read=2)

    def unreadable_read(self, run, read):
        """The silent-undo check raises Unknown on read number `read` (1-based) of run number `run` (0 for the claim run). Reads are
        counted per run, and every other read passes. A run's later undo_check reuses the memo of an Unknown, so it makes no second check call."""
        sys.path.insert(0, os.path.join(HERE, "..", "lint"))
        import check_silent_undo as undo
        real, calls = undo.check, {}
        def first_then_boom(*a, **k):
            r = len(self.run_texts)
            calls[r] = calls.get(r, 0) + 1
            if r == run and calls[r] == read:
                raise undo.Unknown("git is older than 2.38")
            return real(*a, **k)
        return unittest.mock.patch.object(undo, "check", first_then_boom)

    def test_unknown_refuses_and_names_the_flag(self):
        before = self.refs()
        with self.unreadable():
            rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 1)
        self.assertIn("--undo-check-unknown-ok", out)
        self.assertEqual(self.refs(), before)
        self.assertFalse(self.lock_ref())

    def test_the_reason_flag_with_a_reason_goes_on_and_logs_it(self):
        with self.unreadable():
            rc, out = self.run_merge("7", "--confirm", "--undo-check-unknown-ok", "octopus merge; history read by hand")
        self.assertEqual(rc, 0, out)
        self.assertIn("--undo-check-unknown-ok, reason: octopus merge; history read by hand", out, "the lift is logged with its flag and reason")
        self.assertNotIn("Owner override", out, "a reason flag Claude types is not an owner override")

    def test_the_silent_undo_refusal_names_a_reason_flag_not_the_owner(self):
        # the refusal line that names the flag must say it is a reason flag, and must not say the owner accepts the unknown
        with self.unreadable():
            rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 1, out)
        named = [l for l in out.splitlines() if "--undo-check-unknown-ok" in l]
        self.assertTrue(named, "the refusal names the flag")
        for line in named:
            self.assertNotIn("owner", line, "the refusal does not name the owner as who types the flag")
            self.assertIn("reason flag", line)

    def test_the_flag_with_no_reason_does_not_go_on(self):
        with self.unreadable():
            rc, out = self.run_merge("7", "--confirm", "--undo-check-unknown-ok", " ")
        self.assertEqual(rc, 1)

    def test_the_flag_never_excuses_a_finding(self):
        SilentUndo.stale_feat(self)
        rc, out = self.run_merge("7", "--confirm", "--undo-check-unknown-ok", "just let it through")
        self.assertEqual(rc, 1)
        self.assertIn("silently undoes", out)

    def test_the_pre_claim_unknown_stop_names_the_flag_not_the_no_override_line(self):
        # the reason flag lifts this stop, so the line that no override lifts is false here (before any claim is pushed)
        before = self.refs()
        with self.unreadable():
            rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 1, out)
        self.assertIn("silent-undo check could not read the history", out)
        self.assertIn("--undo-check-unknown-ok", out)
        self.assertNotIn("No override lifts this refusal", out)
        self.assertEqual(self.refs(), before)

    def test_the_post_claim_unknown_stop_names_the_flag_not_the_no_override_line(self):
        # the read after the claim push runs through prove() and fail(); the same flag lifts it, so the no-override line is false
        with self.unreadable_after_the_claim():
            rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 1, out)
        self.assertIn("pushed to feat", out, "the claim was pushed first, so this stop is the one after the claim")
        self.assertIn("silent-undo check could not read the history", out)
        self.assertIn("--undo-check-unknown-ok", out)
        self.assertNotIn("No override lifts this refusal", out)
        self.assertFalse(self.lock_ref())

EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"

def dead_pid():
    p = subprocess.Popen([sys.executable, "-c", "pass"]); p.wait()
    return p.pid

class LockHolder(Env):
    """The lock names its holder; the Held text says alive, dead, or cannot tell."""
    def push_lock(self, message):
        sha = sh(self.co, "git", "commit-tree", EMPTY_TREE, "-m", message)
        sh(self.co, "git", "push", "-q", "origin", f"{sha}:refs/heads/merge-lock/main")

    def lock_msg(self):
        sh(self.co, "git", "fetch", "-q", "origin", "refs/heads/merge-lock/main")
        return sh(self.co, "git", "log", "-1", "--format=%B", "FETCH_HEAD")

    def peek(self, *args):
        """Run `merge 7 --confirm *args`. At the head's one read under the lock (Host.head_state), read the lock message and run a second merge.
        Returns (lock message, the second run's output). A run that never reaches that read gives ("", "")."""
        seen = {"msg": "", "second": ""}
        orig = self.host.head_state
        def read(n, sha=None):
            if not seen["msg"]:
                seen["msg"] = self.lock_msg()
                seen["second"] = self.run_merge("8", "--confirm")[1]
            return orig(n, sha)
        self.host.head_state = read
        try:
            self.run_merge("7", "--confirm", *args)
        except SystemExit:
            pass  # argparse refuses an unknown flag: the lock was never taken
        return seen["msg"], seen["second"]

    def old_message(self, expires):
        return f"merge lock\nexpires: {int(expires)}\nowner: abc123"

    def new_message(self, host, pid, expires=None, platform=None, boot=None):
        boot = merge.boot_stamp() if boot is None else boot  # "" writes no boot line, as a lock from before c189 has none
        return (f"merge lock\nexpires: {int(expires or self.now + 600)}\nowner: abc123\n"
                f"pr: 445\nbranch: b\nhost: {host}\npid: {pid}\nstarted: 1790000000\nplatform: {platform or sys.platform}"
                + (f"\nboot: {boot}" if boot else ""))

    def held(self, message):
        self.push_lock(message)
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 1, out)
        return out

    @windows_slice
    def test_the_lock_records_the_holder_and_a_second_run_sees_it_alive(self):
        msg, second = self.peek("--session", "S")
        lines = msg.splitlines()
        self.assertEqual(lines[:1], ["merge lock"], msg)
        for want in ("pr: 7", "branch: feat", f"host: {socket.gethostname()}", f"pid: {os.getpid()}", "session: S"):
            self.assertIn(want, lines, msg)
        self.assertTrue(any(re.fullmatch(r"started: \d+", l) for l in lines), msg)
        self.assertTrue(any(re.fullmatch(r"expires: \d+", l) for l in lines), msg)
        self.assertTrue(any(re.fullmatch(r"owner: \w+", l) for l in lines), msg)
        for want in ("PR #7", "feat", '"S"', f"pid {os.getpid()}", socket.gethostname(), "alive"):
            self.assertIn(want, second)
        self.assertNotIn("dead", second)
        self.assertNotIn("Cannot tell", second)

    def test_no_session_flag_writes_no_session_line(self):
        msg, _ = self.peek()
        self.assertIn("pr: 7", msg.splitlines())
        self.assertNotIn("session:", msg)

    @windows_slice
    def test_a_lock_on_this_host_whose_pid_is_gone_is_taken_over_with_one_line(self):  # c189: it was refused with "Run: merge --unlock" (#746)
        pid = dead_pid()
        self.push_lock(self.new_message(socket.gethostname(), pid))
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)
        said = [l for l in out.splitlines() if "took over" in l]
        self.assertEqual(len(said), 1, out)
        for want in ("PR #445", "branch b", f"pid {pid}", "dead"):
            self.assertIn(want, said[0])
        self.assertFalse(self.lock_ref())
        self.assertNotIn("merge --unlock", out)

    def test_a_pid_missing_on_a_machine_that_booted_apart_stays_refused(self):  # cloud VMs share a hostname: a pid absent here proves nothing about the holder's VM
        out = self.held(self.new_message(socket.gethostname(), dead_pid(), boot="some-other-boot"))
        self.assertNotIn("took over", out)
        self.assertIn("Cannot tell if the holder is alive", out)

    def test_a_lock_with_no_boot_line_stays_refused(self):
        out = self.held(self.new_message(socket.gethostname(), dead_pid(), boot=""))
        self.assertNotIn("took over", out)
        self.assertIn("Cannot tell if the holder is alive", out)

    def test_the_lock_records_the_boot(self):
        self.assertIn(f"boot: {merge.boot_stamp()}", self.peek()[0].splitlines())

    def test_the_windows_lock_boot_matches_a_later_read_across_a_second(self):  # Windows stamps are whole seconds, so two reads can straddle a second; cache_clear keeps a cached stamp from hiding that
        reads, now, kernel32 = [], [1000.0], types.SimpleNamespace(GetTickCount64=lambda: 500)  # 500 ms of uptime
        def clock():  # a fake clock: each read steps 0.2 s, and the lock's boot line must still equal a stamp read after it
            now[0] = round(now[0] + 0.2, 1)
            reads.append(now[0])
            return now[0]
        getattr(merge.boot_stamp, "cache_clear", lambda: None)()
        try:
            with unittest.mock.patch.object(merge.sys, "platform", "win32"), unittest.mock.patch.object(merge.os, "name", "nt"), \
                    unittest.mock.patch.object(ctypes, "WinDLL", lambda name: kernel32, create=True), unittest.mock.patch.object(merge.time, "time", clock):
                msg = merge.lock_message(600, 1000, {"pr": 7, "branch": "b"})
                self.assertTrue(reads, "the Windows branch of boot_stamp never read the clock")
                stamp = merge.boot_stamp()
                self.assertTrue(stamp, "the Windows branch gave no boot stamp")
                self.assertIn("boot: " + stamp, msg.splitlines(), f"the lock's boot line is not the stamp read after it, {stamp}:\n{msg}")
        finally:
            getattr(merge.boot_stamp, "cache_clear", lambda: None)()

    def test_the_windows_boot_stamp_is_the_same_on_every_call(self):  # Windows stamps are whole seconds, so a read can land either side of a second; the memo must give every call the first answer
        now, kernel32 = [1000.2], types.SimpleNamespace(GetTickCount64=lambda: 500)  # 500 ms of uptime
        def clock():  # returns 1000.2, 1000.4, 1000.6, ...: the stamp int(t - 0.5) is 999, 999, then 1000
            t = now[0]
            now[0] = round(t + 0.2, 1)
            return t
        getattr(merge.boot_stamp, "cache_clear", lambda: None)()
        try:
            with unittest.mock.patch.object(merge.sys, "platform", "win32"), unittest.mock.patch.object(merge.os, "name", "nt"), \
                    unittest.mock.patch.object(ctypes, "WinDLL", lambda name: kernel32, create=True), unittest.mock.patch.object(merge.time, "time", clock):
                first = merge.boot_stamp()
                self.assertTrue(first, "the Windows branch of boot_stamp gave no boot stamp")
                for _ in range(2):  # the clock passes 1000.5 on the third call, so a boot_stamp without a memo fails there
                    self.assertEqual(merge.boot_stamp(), first, "boot_stamp gave a different stamp on a later call in one process: its memo is missing")
        finally:
            getattr(merge.boot_stamp, "cache_clear", lambda: None)()

    @unittest.skipUnless(sys.platform.startswith("linux"), "the pid namespace link is Linux's")
    def test_the_linux_boot_stamp_names_the_pid_namespace(self):  # the same boot id runs under any container's own pid numbers
        self.assertIn(os.readlink("/proc/self/ns/pid"), merge.boot_stamp())

    def test_a_dead_holder_on_another_host_stays_refused(self):
        out = self.held(self.new_message("some-other-host-xyz", dead_pid()))
        self.assertNotIn("took over", out)

    def test_held_says_cannot_tell_for_another_host(self):
        out = self.held(self.new_message("some-other-host-xyz", os.getpid()))
        self.assertIn("PR #445", out)
        self.assertIn("some-other-host-xyz", out)
        self.assertIn("Cannot tell if the holder is alive", out)
        self.assertNotIn("The holder is alive", out)
        self.assertNotIn("The holder is dead", out)

    def test_held_says_cannot_tell_for_an_old_lock_and_the_old_lock_still_expires(self):
        out = self.held(self.old_message(self.now + 600))
        self.assertIn("Cannot tell if the holder is alive", out)
        self.assertIn("merge --unlock", out)
        self.now += 601
        self.assertTrue(self.lock.acquire("main", 600))

    def test_a_new_lock_expires_too(self):
        self.push_lock(self.new_message(socket.gethostname(), os.getpid(), expires=self.now + 600))
        self.now += 601
        self.assertTrue(self.lock.acquire("main", 600))

    def test_the_preview_lock_line_says_the_holder_state(self):
        self.push_lock(self.new_message(socket.gethostname(), dead_pid()))
        rc, out = self.run_merge("7")
        self.assertIn("PR #445", out)
        self.assertIn("dead", out)

    def test_a_session_with_a_newline_cannot_add_an_expires_or_owner_line(self):
        msg, _ = self.peek("--session", "x\nexpires: 1\nowner: evil\r\nexpires: 2")
        lines = msg.splitlines()
        self.assertIn("pr: 7", lines, msg)  # the run took the lock at all
        self.assertEqual(len([l for l in lines if l.startswith("expires:")]), 1, msg)
        self.assertEqual(len([l for l in lines if l.startswith("owner:")]), 1, msg)
        self.assertNotIn("owner: evil", lines)
        self.assertEqual(len([l for l in lines if l.startswith("session:")]), 1, msg)

    def test_a_long_session_is_capped(self):
        msg, _ = self.peek("--session", "a" * 5000)
        self.assertIn("pr: 7", msg.splitlines(), msg)
        self.assertLess(len(msg), 1000)

    def garbled(self, **fields):
        f = {"pid": os.getpid(), "started": 1790000000}; f.update(fields)
        try:
            out = self.held(f"merge lock\nexpires: {int(self.now + 600)}\nowner: abc123\npr: 445\nbranch: b\n"
                            f"host: {socket.gethostname()}\npid: {f['pid']}\nstarted: {f['started']}\nplatform: {sys.platform}")
        except Exception as e:
            self.fail(f"the Held text crashed: {type(e).__name__}: {e}")
        self.assertIn("Cannot tell if the holder is alive", out)
        self.assertNotIn("Traceback", out)
        self.assertNotIn("The holder is dead", out)

    def test_a_garbled_pid_or_started_field_reads_cannot_tell(self):
        # Rows: a pid too big for the OS; a non-ASCII digit in pid; in started; a twenty-digit started.
        # Each row is a fresh fixture: garbled() pushes the lock ref, and a second push is rejected.
        for fields in (dict(pid=10 ** 12), dict(pid="²"), dict(started="²"), dict(started="1" * 20)):
            with self.subTest(fields=fields):
                self.setUp()
                self.garbled(**fields)

    @windows_slice
    def test_the_same_host_name_on_another_platform_reads_cannot_tell_never_dead(self):
        other = "linux" if sys.platform == "win32" else "win32"
        out = self.held(self.new_message(socket.gethostname(), dead_pid(), platform=other))
        self.assertIn("Cannot tell if the holder is alive", out)
        self.assertNotIn("The holder is dead", out)

    @windows_slice
    def test_a_lock_with_no_platform_line_reads_cannot_tell_never_dead(self):
        msg = self.new_message(socket.gethostname(), dead_pid()).rsplit("\nplatform:", 1)[0]
        self.assertNotIn("platform:", msg)
        out = self.held(msg)
        self.assertIn("Cannot tell if the holder is alive", out)
        self.assertNotIn("The holder is dead", out)

    def test_the_lock_records_this_platform(self):
        msg, _ = self.peek()
        self.assertIn(f"platform: {sys.platform}", msg.splitlines(), msg)

    def test_the_module_usage_names_session(self):
        self.assertIn("--session", merge.__doc__)

    def test_a_blank_session_writes_no_session_line(self):
        msg, _ = self.peek("--session", " \t ")
        self.assertIn("pr: 7", msg.splitlines(), msg)
        self.assertNotIn("session:", msg)

    @windows_slice
    @unittest.skipUnless(os.name == "nt", "the Windows probe: os.kill(pid, 0) is CTRL_C_EVENT there")
    def test_windows_liveness_never_calls_os_kill(self):
        self.push_lock(self.new_message(socket.gethostname(), os.getpid()))
        calls = []
        def fake_kill(pid, sig):
            calls.append((pid, sig))
            raise OSError("must not be called")
        with unittest.mock.patch.object(os, "kill", fake_kill):
            rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(calls, [])
        self.assertIn("The holder is alive", out)


class RateLimitWait(unittest.TestCase):
    """retry_net and Host.gh on a rate-limited call: how many tries, and how long each wait is. The pause
    is a recorder, so nothing sleeps. A rate-limit text (403 or 429, any form) is retried 3 times. With no reset time from GitHub the waits are
    RATE_LADDER: 60, 300, 900 s. A reset time (a `Retry-After` header, in seconds) is the wait instead, capped at 900 s. Any other network error
    waits merge.NET_PAUSE. Before each rate wait the call runs Host.before_wait (confirm sets it to the lock's extend_for): it
    extends the lock past the wait, or raises NetStop, and then the call stops in place of the wait.
    Headers are read only from a `gh api -i` block: the reply starts with a status line, then the headers (gh_i builds one, in the shape gh 2.98.0
    prints). A header-like line anywhere else is text. Real `gh run list` has no -i, so on it the
    ladder is the only wait. These scan gh's output, not source text, so the string-opener cases of building-scanner-respects-strings do not apply."""
    NOW = 1000.0

    def setUp(self):
        self.pauses, self.calls = [], 0

    def replies(self, *seq):
        """Patch merge.sh so each gh call answers the next of `seq` (the last repeats). Counts them in self.calls."""
        self.calls = 0
        def sh(args, cwd=None, input=None, env=None, stdout_only=False, **_):  # canned replies carry no stderr text, so the keywords change nothing
            self.calls += 1
            return seq[min(self.calls, len(seq)) - 1]
        p = unittest.mock.patch.object(merge, "sh", sh)
        p.start(); self.addCleanup(p.stop)

    def host(self):
        return merge.Host(required=["checks"], base="main", minute=60, now=lambda: self.NOW, pause=self.pauses.append)

    def clocked_host(self, before_wait=None):
        """-> (host, clock). The pauses move the clock on. `before_wait` is what confirm hands the host once the lock is taken: the lock's extend_for
        (see LockExtensionReachesHost in merge/test_merge_lock.py). It gets the wait in seconds."""
        clock = Clock(self.NOW)
        host = merge.Host(required=["checks"], base="main", minute=60, now=clock.now, pause=clock.pause)
        host.before_wait = before_wait
        return host, clock

    def retry(self, *seq):
        """-> merge.retry_net's result over the replies `seq`."""
        self.calls = 0
        def call():
            self.calls += 1
            return seq[min(self.calls, len(seq)) - 1]
        return merge.retry_net(call, self.pauses.append)

    # retry_net: the tries and the ladder
    def test_a_rate_limit_403_is_retried_with_the_rate_wait(self):
        self.assertEqual(self.retry((1, RATE_403), (1, RATE_SECONDARY_403), (0, "[]")), (0, "[]", 2))
        self.assertEqual(self.pauses, [60, 300])  # a rate limit waits the ladder, not NET_PAUSE

    def test_the_rate_waits_with_no_reset_are_60_300_900_seconds(self):  # the three waits, 21 minutes in all
        self.assertEqual(self.retry(*([(1, RATE_403)] * 3), (0, "[]")), (0, "[]", 3))
        self.assertEqual(self.pauses, [60, 300, 900])

    def test_a_graphql_rate_limit_already_exceeded_is_retried_with_the_rate_wait(self):
        self.assertEqual(self.retry((1, RATE_GQL_ALREADY), (0, "[]")), (0, "[]", 1))
        self.assertEqual(self.pauses, [60])

    def test_a_rate_limit_403_that_never_clears_is_tried_four_times(self):
        self.assertEqual(self.retry((1, RATE_403)), (1, RATE_403, 3))
        self.assertEqual(self.calls, 4)  # one try and three retries
        self.assertEqual(self.pauses, [60, 300, 900])

    def test_a_429_is_retried_with_the_rate_wait(self):
        self.assertEqual(self.retry((1, R429), (0, "[]")), (0, "[]", 1))
        self.assertEqual(self.pauses, [60])

    def test_a_plain_403_is_not_retried(self):  # (d): green before the lane, a guard
        for out in (PLAIN_403, PLAIN_403_BRANCH, PLAIN_403_API):
            with self.subTest(out=out[:70]):
                self.pauses.clear()
                self.assertEqual(self.retry((1, out), (0, "[]")), (1, out, 0))
                self.assertEqual(self.pauses, [])

    def test_a_plain_network_error_waits_the_normal_pause_whatever_its_headers(self):  # the NET_PAUSE half of the rule: a guard, green before the lane
        for out in (NET_TLS, "failed to get runs: HTTP 502: 502 Bad Gateway (https://api.github.com/repos/o/r/actions/runs?head_sha=abc)",
                    "Retry-After: 120\n" + NET_TLS,
                    gh_i(502, '{"message":"Server Error"}gh: Server Error (HTTP 502)', Retry_After=120)):  # a 5xx is not a rate limit: its Retry-After is no rate wait
            with self.subTest(out=out[:40]):
                self.pauses.clear()
                self.assertEqual(self.retry((1, out), (0, "[]")), (0, "[]", 1))
                self.assertEqual(self.pauses, [merge.NET_PAUSE])

    # retry_net: a reset time from GitHub is the wait. It is read from a `gh api -i` block only.
    def test_a_retry_after_in_a_gh_i_block_is_the_rate_wait(self):
        for body in (RATE_API_403, RATE_API_SECONDARY_403):
            for secs in (5, 120, 600):  # below the first rung, between the rungs, above the second
                with self.subTest(body=body[:40], retry_after=secs):
                    self.pauses.clear()
                    self.assertEqual(self.retry((1, gh_i(403, body, Retry_After=secs)), (0, "[]")), (0, "[]", 1))
                    self.assertEqual(self.pauses, [secs])

    def test_a_retry_after_name_is_read_in_any_case(self):
        self.assertEqual(self.retry((1, gh_i(403, RATE_API_403, Retry_After=17).replace("Retry-After", "retry-after")), (0, "[]")), (0, "[]", 1))
        self.assertEqual(self.pauses, [17])

    def test_a_retry_after_over_900_seconds_waits_900(self):  # the cap: 15 minutes
        for secs in (900, 901, 3600, 86400):
            with self.subTest(retry_after=secs):
                self.pauses.clear()
                self.assertEqual(self.retry((1, gh_i(403, RATE_API_SECONDARY_403, Retry_After=secs)), (0, "[]")), (0, "[]", 1))
                self.assertEqual(self.pauses, [900])

    def test_each_retry_honors_its_own_retry_after(self):
        seq = [(1, gh_i(403, RATE_API_403, Retry_After=s)) for s in (30, 45, 600)]
        self.assertEqual(self.retry(*seq, (0, "[]")), (0, "[]", 3))  # three retries, then the call goes through
        self.assertEqual(self.pauses, [30, 45, 600])

    def test_an_unreadable_retry_after_is_never_a_negative_or_an_oversized_wait(self):  # a guard: the exact wait is free, bounded by 0 and 900
        for value in ("soon", "-5", "0", ""):
            with self.subTest(retry_after=value):
                self.pauses.clear()
                self.assertEqual(self.retry((1, gh_i(403, RATE_API_403, Retry_After=value)), (0, "[]")), (0, "[]", 1))
                self.assertEqual(len(self.pauses), 1)
                self.assertTrue(0 <= self.pauses[0] <= 900, self.pauses)

    def test_a_header_like_line_outside_a_gh_i_block_never_changes_the_rate_wait(self):  # a guard: no status line ahead of it, so it is text, not a header
        for text in (R429, RATE_403, RATE_SECONDARY_403, RATE_GQL_ALREADY):
            for header in ("Retry-After: 5", "retry-after: 17", "Retry-After: 600"):
                with self.subTest(text=text[:40], header=header):
                    self.pauses.clear()
                    self.assertEqual(self.retry((1, header + "\n" + text), (0, "[]")), (0, "[]", 1))
                    self.assertEqual(self.pauses, [60])

    # Host.gh: no gh command it runs prints headers, so a header-like line is text, near, far or past.
    def test_a_header_like_reset_time_outside_a_gh_i_block_never_changes_the_rate_wait_on_a_429_or_a_rate_limit_403(self):  # a guard
        for text in (R429, RATE_403):
            for header in (f"X-Ratelimit-Reset: {int(self.NOW) + 5}", f"X-Ratelimit-Reset: {int(self.NOW) + 23}",
                           f"X-RateLimit-Reset: {int(self.NOW) + 3600}"):
                with self.subTest(text=text[:40], header=header):
                    self.pauses.clear()
                    self.replies((1, header + "\n" + text), (0, "[]"))
                    self.assertEqual(self.host().gh(["run", "list"]), (0, "[]"))
                    self.assertEqual(self.pauses, [60])

    def test_a_header_like_reset_time_already_past_waits_the_rate_wait_never_a_negative_time(self):  # a guard
        self.replies((1, f"X-Ratelimit-Reset: {int(self.NOW) - 100}\n" + R429), (0, "[]"))
        self.host().gh(["run", "list"])
        self.assertEqual(self.pauses, [60])

    def test_a_rate_limit_waits_the_rate_wait_whatever_its_timestamp_says(self):
        self.replies((1, RATE_403), (0, "[]"))  # "timestamp 2026-10-14 12:26:42 UTC" is the request's time, not a reset
        self.host().gh(["run", "list"])
        self.assertEqual(self.pauses, [60])

    def test_a_rate_limit_that_never_clears_is_a_net_stop_after_three_retries(self):  # (e)
        self.replies((1, RATE_403))
        with self.assertRaises(merge.NetStop) as cm:
            self.host().gh(["run", "list"])
        self.assertEqual(self.calls, 4)
        self.assertEqual(self.pauses, [60, 300, 900])
        self.assertIn("API rate limit exceeded", str(cm.exception))  # the stop shows gh's own words

    def test_a_plain_403_is_returned_at_once_by_host_gh(self):  # (d): a guard
        self.replies((1, PLAIN_403))
        self.assertEqual(self.host().gh(["run", "list"]), (1, PLAIN_403))
        self.assertEqual((self.calls, self.pauses), (1, []))

    def test_a_rate_wait_in_host_gh_prints_one_line_before_the_wait(self):
        self.replies((1, RATE_403), (0, "[]"))
        buf, snapshots = io.StringIO(), []
        host = merge.Host(required=["checks"], base="main", minute=60, now=lambda: self.NOW, pause=lambda s: snapshots.append(buf.getvalue()))
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            self.assertEqual(host.gh(["run", "list"]), (0, "[]"))
        assert_one_rate_wait_line(self, buf.getvalue(), snapshots)

    def test_each_rate_wait_in_host_gh_prints_its_own_line_naming_the_call_and_the_wait(self):
        self.replies(*([(1, RATE_403)] * 3), (0, "[]"))
        buf, snapshots = io.StringIO(), []
        host = merge.Host(required=["checks"], base="main", minute=60, now=lambda: self.NOW, pause=lambda s: snapshots.append(buf.getvalue()))
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            self.assertEqual(host.gh(["run", "list"]), (0, "[]"))
        assert_rate_wait_lines(self, buf.getvalue(), snapshots, [60, 300, 900], "gh run list")

    def test_a_plain_403_prints_no_wait_line(self):  # control
        self.replies((1, PLAIN_403))
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            self.assertEqual(self.host().gh(["run", "list"]), (1, PLAIN_403))
        self.assertNotRegex(buf.getvalue(), r"(?i)\bwait")

    # Host.gh and the lock: before_wait runs before each rate wait and decides it. The clock moves on with each pause, so the waits add up as they do in a run.
    def test_before_wait_runs_before_each_rate_wait_and_the_merge_goes_on(self):
        seen = []
        host, clock = self.clocked_host(before_wait=lambda wait: seen.append((wait, clock.now(), list(clock.pauses))))
        self.replies(*([(1, RATE_403)] * 3), (0, "[]"))
        self.assertEqual(host.gh(["run", "list"]), (0, "[]"))
        self.assertEqual(clock.pauses, [60, 300, 900])
        self.assertEqual(seen, [(60, self.NOW, []), (300, self.NOW + 60, [60]), (900, self.NOW + 360, [60, 300])])  # the wait, the clock and the pauses so far: each hook call comes before its own pause

    def test_host_gh_stops_with_a_net_stop_when_the_lock_cannot_be_extended_for_a_wait(self):
        def refuse(wait):
            if wait == 900:
                raise merge.NetStop("cannot extend the merge lock on main for a wait of 900 s. Run again.")
        host, clock = self.clocked_host(before_wait=refuse)
        self.replies((1, RATE_403))
        with self.assertRaises(merge.NetStop) as cm:
            host.gh(["run", "list"])
        self.assertEqual(clock.pauses, [60, 300])
        self.assertEqual(self.calls, 3)  # no fourth try: the stop comes in place of the third wait
        self.assertRegex(str(cm.exception), r"(?i)merge lock")  # the stop says why: the lock could not be extended
        self.assertIn("API rate limit exceeded", str(cm.exception))  # and shows gh's own words

    def test_host_gh_never_starts_a_rate_wait_when_the_first_extension_fails(self):
        def refuse(wait):
            raise merge.NetStop("cannot extend the merge lock on main for a wait of 60 s. Run again.")
        host, clock = self.clocked_host(before_wait=refuse)
        self.replies((1, RATE_403))
        with self.assertRaises(merge.NetStop) as cm:
            host.gh(["run", "list"])
        self.assertEqual((clock.pauses, self.calls), ([], 1))
        self.assertRegex(str(cm.exception), r"(?i)merge lock")

    def test_a_plain_network_error_never_runs_before_wait(self):  # a guard: only a rate wait needs the lock extended; a 5 s network pause is inside any lock
        calls = []
        host, clock = self.clocked_host(before_wait=calls.append)
        self.replies((1, NET_TLS), (0, "[]"))
        self.assertEqual(host.gh(["run", "list"]), (0, "[]"))
        self.assertEqual((calls, clock.pauses), ([], [merge.NET_PAUSE]))

    # (f) two helpers the extension leans on: the header block of an empty reply, and a whole-second wait
    def test_a_gh_i_reply_with_headers_and_no_body_has_an_empty_body(self):  # the empty body leaves no blank line after the headers
        for out in ("HTTP/2 200\nx: y", "HTTP/2.0 204 No Content\r\nX-Y: z\r\n"):
            with self.subTest(out=out):
                headers, body = merge.split_headers(out)
                self.assertEqual(body, "")
                self.assertEqual(len(headers), 1, headers)
        self.assertEqual(merge.split_headers("HTTP/2 200\nx: y"), ({"x": "y"}, ""))

    def test_a_reply_with_a_blank_line_still_splits_at_it(self):  # a guard: the empty-body rule leaves the normal block alone
        self.assertEqual(merge.split_headers("HTTP/2.0 403 Forbidden\r\nRetry-After: 17\r\n\r\nbody\nmore"), ({"retry-after": "17"}, "body\nmore"))

    def test_the_rate_wait_is_a_whole_number_of_seconds_whatever_the_clock_reads(self):
        reset = {"x-ratelimit-remaining": "0", "x-ratelimit-reset": "1100"}
        for now, want in ((1000.0, 100), (1000.4, 100), (1000.6, 100), (999.5, 101)):  # 99.4 s, 99.6 s and 100.5 s round up
            with self.subTest(now=now):
                got = merge.rate_wait(reset, 1, now)
                self.assertEqual((got, type(got)), (want, int))
        got = merge.rate_wait({"retry-after": "12"}, 1, 1000.5)
        self.assertEqual((got, type(got)), (12, int))
        got = merge.rate_wait({}, 2, 1000.5)
        self.assertEqual((got, type(got)), (300, int))  # the ladder rung
        got = merge.rate_wait({"x-ratelimit-remaining": "0", "x-ratelimit-reset": "9999"}, 1, 1000.5)
        self.assertEqual((got, type(got)), (900, int))  # the cap

class UnattendedGitEnv(unittest.TestCase):
    """merge.py's git calls (sh() and git()) start git with GIT_TERMINAL_PROMPT=0 and GCM_INTERACTIVE=never, so a
    credential prompt cannot wait with no window. Probe 15:19 CST Dec 17 on Windows: with GIT_TERMINAL_PROMPT=0 alone a
    Git Credential Manager prompt waited until a 25 s kill; with GCM_INTERACTIVE=never it failed in 1 s."""
    WANT = {"GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"}

    def child_env(self, call):
        """The env the one child process `call` starts got, with _nowindow.run replaced by a recorder. A call that passes no
        env gets os.environ, so the two variables are removed from it for the run: the runner's own copies cannot pass."""
        seen = []

        def record(argv, **kw):
            env = kw.get("env")
            seen.append(dict(os.environ) if env is None else dict(env))
            return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")

        with unittest.mock.patch.dict(os.environ), unittest.mock.patch.object(merge._nowindow, "run", record):
            for name in self.WANT:
                os.environ.pop(name, None)
            call()
        self.assertEqual(len(seen), 1, "the call started %d children, not one" % len(seen))
        return seen[0]

    def assert_both(self, env):
        wrong = {name: env.get(name) for name, value in self.WANT.items() if env.get(name) != value}
        self.assertEqual(wrong, {}, "the git child ran without its unattended-git variables (name: value it got): %r" % wrong)

    def test_the_git_helper_gives_its_git_child_both_variables(self):
        self.assert_both(self.child_env(lambda: merge.git(".", "ls-remote", "origin")))

    def test_sh_with_no_env_gives_a_git_child_both_variables(self):
        self.assert_both(self.child_env(lambda: merge.sh(["git", "ls-remote", "origin"])))

    def test_sh_with_a_caller_env_gives_a_git_child_both_variables(self):
        env = {"PATH": os.environ.get("PATH", "")}
        self.assert_both(self.child_env(lambda: merge.sh(["git", "fetch", "origin"], env=env)))

    def test_sh_raw_and_live_stderr_give_a_git_child_both_variables(self):
        for label, kw in (("raw", {"raw": True}), ("live_stderr", {"live_stderr": True})):
            with self.subTest(branch=label):
                self.assert_both(self.child_env(lambda: merge.sh(["git", "fetch", "origin"], **kw)))

    def test_control_the_recorder_sees_both_variables_a_caller_passes(self):
        # Control, green on the old code: a caller's env that holds both reaches the child, so the recorder is not what
        # fails the cases above.
        env = dict(self.WANT, PATH=os.environ.get("PATH", ""))
        self.assert_both(self.child_env(lambda: merge.sh(["git", "fetch", "origin"], env=env)))

    def test_a_caller_value_for_either_variable_is_overridden_and_the_other_keys_stay(self):
        # The forced values replace a caller's, as the hook's bounded_git and janitor/sweep.py do: a stray
        # GCM_INTERACTIVE=always or GIT_TERMINAL_PROMPT=1 must not reach the git child, and the caller's other keys must.
        env = {"PATH": os.environ.get("PATH", ""), "GIT_TERMINAL_PROMPT": "1", "GCM_INTERACTIVE": "always", "CALLER_KEEPS": "kept"}
        seen = self.child_env(lambda: merge.sh(["git", "fetch", "origin"], env=env))
        self.assert_both(seen)
        self.assertEqual(seen.get("CALLER_KEEPS"), "kept", "the caller's own key did not reach the git child: %r" % seen.get("CALLER_KEEPS"))

    def test_a_git_named_by_path_or_exe_gets_both_variables(self):
        # The program forms stamp_git passes: a git found by its full path, or named git.exe. The gate reads the basename,
        # so a path does not stop the variables; a gate of `args[0] == "git"` would, and this case turns red.
        for label, program in (("path", os.path.join("some", "dir", "git")), ("exe", "git.exe")):
            with self.subTest(form=label):
                self.assert_both(self.child_env(lambda p=program: merge.sh([p, "ls-remote", "origin"])))

@windows_slice
class ResolveProgram(unittest.TestCase):
    """resolve_program (merge.py): bash never resolves under System32; a bare name finds its .cmd shim."""
    @unittest.skipUnless(os.name == "nt", "the System32 WSL stub is a Windows case")
    def test_bash_skips_system32(self):
        t = tempfile.mkdtemp(prefix="test-resolve-", dir=run_folder()); self.addCleanup(shutil.rmtree, t, True)
        sysroot = os.path.join(t, "Win"); good = os.path.join(t, "good")
        for d in (os.path.join(sysroot, "System32"), good):
            os.makedirs(d); put(os.path.join(d, "bash.exe"), "x")
        env = {"PATH": os.pathsep.join([os.path.join(sysroot, "System32"), good]), "SystemRoot": sysroot,
               "ProgramFiles": os.path.join(t, "none")}
        self.assertEqual(merge.resolve_program("bash", env), os.path.join(good, "bash.exe"))

    @unittest.skipUnless(os.name == "nt", "PATHEXT lookup of a .cmd shim is a Windows case")
    def test_a_bare_name_finds_its_cmd_shim(self):
        t = tempfile.mkdtemp(prefix="test-resolve-", dir=run_folder()); self.addCleanup(shutil.rmtree, t, True)
        put_shim(os.path.join(t, "fakeprog"), "x")
        got = merge.resolve_program("fakeprog", {"PATH": t})
        self.assertEqual(os.path.normcase(got), os.path.normcase(os.path.join(t, "fakeprog.cmd")))

    def test_the_program_files_git_bash_wins_over_system32(self):
        t = tempfile.mkdtemp(prefix="test-resolve-", dir=run_folder()); self.addCleanup(shutil.rmtree, t, True)
        sysroot = os.path.join(t, "Win"); pf = os.path.join(t, "PF")
        git_bash = os.path.join(pf, "Git", "bin", "bash.exe")
        for f in (os.path.join(sysroot, "System32", "bash.exe"), git_bash):
            os.makedirs(os.path.dirname(f)); put(f, "x")
        env = {"PATH": os.path.join(sysroot, "System32"), "SystemRoot": sysroot, "ProgramFiles": pf}
        with unittest.mock.patch.object(merge.os, "name", "nt"):
            self.assertEqual(merge.resolve_program("bash", env), git_bash)

@windows_slice
@unittest.skipUnless(os.name == "nt", "pid_alive's kernel32 branches exist only on Windows")
class PidAlive(unittest.TestCase):
    """pid_alive (merge.py) on Windows, with kernel32 faked so it runs on any OS."""
    def probe(self, handle, last_error=0, exit_code=259):
        k = unittest.mock.Mock()
        k.OpenProcess.return_value = handle
        k.GetExitCodeProcess.side_effect = lambda h, ref: (setattr(ref._obj, "value", exit_code), 1)[1]
        with unittest.mock.patch.object(merge.os, "name", "nt"), \
             unittest.mock.patch("ctypes.WinDLL", create=True, return_value=k) as k_loader, \
             unittest.mock.patch("ctypes.get_last_error", create=True, return_value=last_error):
            result = merge.pid_alive(1234)
        k_loader.assert_called_once_with("kernel32", use_last_error=True)
        return result, k

    def test_access_denied_reads_alive(self):
        alive, k = self.probe(0, last_error=5)
        self.assertTrue(alive)
        k.GetExitCodeProcess.assert_not_called()

    def test_a_process_that_exited_reads_dead_and_its_handle_is_closed(self):
        alive, k = self.probe(77, exit_code=1)
        self.assertFalse(alive)
        k.CloseHandle.assert_called_once_with(77)

    def test_a_still_active_process_reads_alive_and_its_handle_is_closed(self):
        alive, k = self.probe(77, exit_code=259)
        self.assertTrue(alive)
        k.CloseHandle.assert_called_once_with(77)

@windows_slice
class SliceSelector(unittest.TestCase):
    """MERGE_TESTS=windows-slice keeps only the marked tests; no value keeps all; an unknown value stops."""
    def all_tests(self):
        return unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])

    def marked(self, t):
        return bool(t.__class__.__dict__.get("_windows_slice") or getattr(getattr(t, t._testMethodName), "_windows_slice", False))

    def test_the_slice_keeps_only_marked_tests_and_all_of_them(self):
        full = list(iter_tests(self.all_tests()))
        got = list(iter_tests(select_tests(self.all_tests(), "windows-slice")))
        self.assertTrue(0 < len(got) < len(full), (len(got), len(full)))
        self.assertTrue(all(self.marked(t) for t in got))
        self.assertEqual(len(got), sum(self.marked(t) for t in full))

    def test_the_slice_holds_the_windows_probe_and_the_bash_resolver_cases(self):
        """The exact slice, bar this class. Dropping or adding a mark must change this list on purpose."""
        got = {f"{t.__class__.__name__}.{t._testMethodName}" for t in iter_tests(select_tests(self.all_tests(), "windows-slice"))
               if t.__class__.__name__ != "SliceSelector"}
        self.assertEqual(got, {
            "ClaudeMdFlag.test_a_name_outside_cp1252_on_a_piped_stdout_still_flags_and_runs_every_step_after_the_merge",
            "Flow.test_afterMerge_runs_in_git_bash_not_the_wsl_stub",
            "Flow.test_full_merge_claims_pushes_merges_syncs_cleans",
            "GhHalf.test_an_empty_required_list_is_refused",
            "LockHolder.test_a_lock_with_no_platform_line_reads_cannot_tell_never_dead",
            "LockHolder.test_a_lock_on_this_host_whose_pid_is_gone_is_taken_over_with_one_line",
            "LockHolder.test_the_lock_records_the_holder_and_a_second_run_sees_it_alive",
            "LockHolder.test_the_same_host_name_on_another_platform_reads_cannot_tell_never_dead",
            "LockHolder.test_windows_liveness_never_calls_os_kill",
            "PidAlive.test_a_process_that_exited_reads_dead_and_its_handle_is_closed",
            "PidAlive.test_a_still_active_process_reads_alive_and_its_handle_is_closed",
            "PidAlive.test_access_denied_reads_alive",
            "ResolveProgram.test_a_bare_name_finds_its_cmd_shim",
            "ResolveProgram.test_bash_skips_system32",
            "ResolveProgram.test_the_program_files_git_bash_wins_over_system32"})

    def test_no_value_keeps_every_test(self):
        full = len(list(iter_tests(self.all_tests())))
        self.assertEqual(len(list(iter_tests(select_tests(self.all_tests(), "")))), full)

    def test_an_unknown_value_fails_loudly_and_runs_nothing(self):
        with self.assertRaises(SystemExit) as cm:
            select_tests(self.all_tests(), "windows_slice")
        self.assertIn("MERGE_TESTS", str(cm.exception))
        r = subprocess.run([sys.executable, os.path.abspath(__file__)], capture_output=True, text=True,
                           env=dict(os.environ, MERGE_TESTS="bogus"), timeout=60)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("MERGE_TESTS", r.stdout + r.stderr)
        self.assertNotIn("Ran ", r.stdout + r.stderr)

class ShardSelector(unittest.TestCase):
    """MERGE_SHARD=<i>/<n> splits a selection into n disjoint shards that together hold every test."""
    def all_tests(self):
        return unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])

    def ids(self, suite):
        return [t.id() for t in iter_tests(suite)]

    def test_the_shards_are_disjoint_and_hold_every_test(self):
        for base in (self.all_tests, lambda: select_tests(self.all_tests(), "windows-slice")):
            full = self.ids(base())
            for n in (1, 2, 3, 4):
                shards = [self.ids(select_shard(base(), f"{i}/{n}")) for i in range(1, n + 1)]
                self.assertEqual(sorted(sum(shards, [])), sorted(full), n)
                self.assertTrue(all(abs(len(a) - len(b)) <= 1 for a in shards for b in shards), n)

    def test_no_value_keeps_every_test(self):
        self.assertEqual(self.ids(select_shard(self.all_tests(), "")), self.ids(self.all_tests()))

    def test_a_bad_value_fails_loudly_and_runs_nothing(self):
        for bad in ("0/2", "3/2", "1", "1/0", "a/b", "1/2/3"):
            with self.assertRaises(SystemExit) as cm:
                select_shard(self.all_tests(), bad)
            self.assertIn("MERGE_SHARD", str(cm.exception))
        r = subprocess.run([sys.executable, os.path.abspath(__file__)], capture_output=True, text=True,
                           env=dict(os.environ, MERGE_SHARD="2/1"), timeout=60)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("MERGE_SHARD", r.stdout + r.stderr)
        self.assertNotIn("Ran ", r.stdout + r.stderr)

    def test_a_shard_that_selects_no_test_refuses_and_runs_nothing(self):
        class Two(unittest.TestCase):
            def test_first(self):
                pass

            def test_second(self):
                pass

        two = unittest.defaultTestLoader.loadTestsFromTestCase(Two)
        self.assertEqual(len(list(iter_tests(select_shard(two, "2/2")))), 1, "2/2 over two tests must keep one test")
        with self.assertRaises(SystemExit) as cm:
            select_shard(two, "3/3")
        self.assertIn("MERGE_SHARD", str(cm.exception))
        self.assertIn("holds no test", str(cm.exception))

def workflow_text(name, *jobs):
    """A workflow file whose top-level name is `name`, with one job per id in `jobs`, one step each."""
    lines = [f"name: {name}", "on: push", "jobs:"]
    for job in jobs:
        lines += [f"  {job}:", "    runs-on: ubuntu-latest", "    steps:", "      - run: echo ok"]
    return "\n".join(lines) + "\n"


class SilentWait(Env):
    """Silence: merge printed only the launch line for minutes. A long step printed
    nothing before it started. A `gh` call whose helper keeps its stdout open also blocks silently (measured:
    subprocess.run waits for the pipe, not the child). Each case holds one call that way and checks that merge
    prints a line before the call blocks. Not a GhHalf subclass: the GhHalf tests must not run twice."""
    set, calls, gh_host, go = GhHalf.set, GhHalf.calls, GhHalf.gh_host, GhHalf.go

    def setUp(self):  # the fake-gh setup of GhHalf.setUp, without its tests
        Env.setUp(self)
        install_gh_shim(self)
        self.ticks, self.paused, self.at_pause = 0, [], []
        self.set(checks_seq=[[("checks", "pass", "")]])

    def hold_run(self, on, seconds, host):
        """Run the merge in a thread, hold the first `on` call, and read stdout while it is held.
        -> (text printed while held, rc or the thread's error, text printed in all)."""
        out, err, result = io.StringIO(), io.StringIO(), {}
        self.set(hold={"on": on, "seconds": seconds})

        def go():
            try:
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    first = merge.main(["7", "--confirm"], host=host, lock=self.lock)  # the claim step: pushes the claim and stops
                    claimed = claim_pushed_line(out.getvalue() + err.getvalue())
                    result["rc"] = merge.main(["7", "--confirm"], host=host, lock=self.lock) if first == 0 and claimed else first  # the merge step
            except BaseException as e:  # a crash in the thread must fail the test, not vanish
                result["error"] = repr(e)

        cwd = os.getcwd()
        os.chdir(self.co)
        try:
            t = threading.Thread(target=go, daemon=True)
            t.start()
            marker = os.path.join(self.state, "held")
            stop = time.time() + 60
            while not os.path.exists(marker) and time.time() < stop:
                time.sleep(0.05)
            self.assertTrue(os.path.exists(marker), "the held call never started")
            time.sleep(4)  # a human watching the terminal gets this long before anything is said
            seen = out.getvalue()
            t.join(seconds + 60)
            self.assertFalse(t.is_alive(), "the merge did not end")
        finally:
            os.chdir(cwd)
        return seen, result.get("rc", result.get("error")), out.getvalue() + err.getvalue()

    def assert_names_the_held_step(self, seen, step):
        """The last line printed while the call was held must say merge is waiting or doing that step. A claim's
        `pushed` line is not that: it says what happened, not what merge is blocked on."""
        last = seen.splitlines()[-1] if seen.strip() else ""
        self.assertRegex(last, r"(?i)waiting|checking|merging", f"while `{step}` was held the last line was {last!r}; printed so far: {seen!r}")

    def test_a_held_check_read_names_its_step_before_it_blocks(self):
        seen, _, _ = self.hold_run("check-runs", 12, self.gh_host())
        self.assert_names_the_held_step(seen, "the check runs read")

    def test_a_held_merge_call_names_its_step_before_it_blocks(self):
        seen, rc, out = self.hold_run("merge", 12, self.gh_host())
        self.assertEqual(rc, 0, out)
        self.assert_names_the_held_step(seen, "the merge call")

    def test_red_required_check_beside_skipped_jobs_refuses_at_once(self):
        self.set(checks_seq=[[("checks", "fail", "https://x/checks"), ("scope", "skipping", ""), ("check-windows", "skipping", "")]],
                 runs_seq=[[("checks", "completed", "failure"), ("check-windows", "completed", "skipped")]])
        rc, out = self.go(required=("checks", "scope"))
        self.assertEqual(rc, 1, out)
        self.assertIn("a check is red", out)
        self.assertEqual(self.paused, [], "a red head waited before it refused")
        self.assertNotIn(MERGE_CALL, self.calls())

    def test_zero_contexts_and_a_required_name_with_no_run_say_what_they_wait_on(self):
        self.set(checks_seq=[[]], runs_seq=[[("check", "in_progress", None)]])
        rc, out = self.go(required=("check",))
        self.assertEqual(rc, 1, out)
        self.assertIn("a check is pending: check", out)  # the refusal names the required check it found pending; the run's own line was the wait's

_real_threading = threading  # the real module. merge's `threading` name is swapped in the scan cases, this name is not

class TickEvent:
    """Stands in for threading.Event in merge.undo_check. wait() returns only when a test releases a tick,
    so the heartbeat thread runs when the test says so. set() ends it, as a real Event does."""
    def __init__(self):
        self.flag, self.ticks = _real_threading.Event(), _real_threading.Semaphore(0)

    def wait(self, timeout=None):
        self.ticks.acquire()
        return self.flag.is_set()

    def set(self):
        self.flag.set()
        self.ticks.release()

    def is_set(self):
        return self.flag.is_set()

    def tick(self):
        self.ticks.release()

class QuickEvent(_real_threading.Event):
    """A real Event whose wait() ignores its timeout and waits 20 ms: the heartbeat's 60 s pass, made tiny."""
    def wait(self, timeout=None):
        return super().wait(0.02)

class FakeThreading:
    """merge's `threading` name for one undo_check call. Event is the test's stand-in. Thread is the real class,
    and every thread it makes is kept, so the test can join it. Any other name is the real module's."""
    def __init__(self, event_cls):
        self.Event, self.threads = event_cls, []

    def Thread(self, *a, **k):
        t = _real_threading.Thread(*a, **k)
        self.threads.append(t)
        return t

    def __getattr__(self, name):
        return getattr(_real_threading, name)

class ScanProgress(Env):
    """The silent-undo scan (lint/check_silent_undo.py) can run for 14 minutes on a long branch. merge.undo_check
    printed nothing until it ended. It must print a start line with the size of the scan, and an end line.
    The scanner is replaced by a stub here: the cases test merge's lines around the call, not the scan."""

    def run_undo(self):
        """-> (text printed before the scanner was called, text printed in all)."""
        out, seen = io.StringIO(), []
        stub = unittest.mock.MagicMock()

        def scan(cwd, upstream, head, default=None, tool=None, pr_body="", run_state=None, retire_head=None):
            seen.append(out.getvalue())
            return [], []

        stub.check.side_effect = scan
        with unittest.mock.patch.dict(sys.modules, {"check_silent_undo": stub}), contextlib.redirect_stdout(out):
            merge.undo_check(self.co, "origin/main")
        return seen[0], out.getvalue()

    def test_a_start_line_with_the_size_comes_before_the_scan(self):
        before, _ = self.run_undo()
        self.assertRegex(before, r"(?m)^merge: scanning for silent undos \(\d+ commits?", f"printed before the scan: {before!r}")

    def test_the_scan_says_when_it_ends(self):
        _, after = self.run_undo()
        self.assertRegex(after, r"(?m)^merge: silent-undo scan done", f"printed after the scan: {after!r}")

    def stub(self, check=None):
        """A stand-in for lint/check_silent_undo: no finding, no progress hook, and a real Unknown class, so an
        error that is not Unknown reaches merge's finally, not a TypeError in its except clause."""
        s = unittest.mock.MagicMock()
        s.progress, s.Unknown = None, type("Unknown", (Exception,), {})
        s.check.side_effect = check if check is not None else (lambda *a, **k: ([], []))
        return s

    def run_undo_scan(self, stub, event_cls=None, on_line=None):
        """Run merge.undo_check on the test checkout with `stub` as the scanner. event_cls swaps in merge's
        threading.Event. on_line(line, from_main_thread) sees each line merge prints, after it prints. -> the printed text."""
        out, real_say = io.StringIO(), merge.say

        def say(*lines):
            real_say(*lines)
            for line in lines:
                if on_line:
                    on_line(line, _real_threading.current_thread() is _real_threading.main_thread())

        fake = FakeThreading(event_cls or _real_threading.Event)
        with unittest.mock.patch.dict(sys.modules, {"check_silent_undo": stub}), unittest.mock.patch.object(merge, "threading", fake), \
                unittest.mock.patch.object(merge, "say", say), contextlib.redirect_stdout(out):
            try:
                merge.undo_check(self.co, "origin/main")
            finally:
                for t in fake.threads:
                    t.join(1)
        return out.getvalue()

    def test_no_heartbeat_prints_after_the_scan_is_done(self):
        """The race: a beat is due as the scan ends. The done line prints first. Then a tick lets the beat's wait
        return, and the beat prints, before done.set() runs. The done line's hook holds merge until that beat has printed."""
        made, beat_printed = [], _real_threading.Event()

        def make_event():
            made.append(TickEvent())
            return made[-1]

        def on_line(line, from_main):
            if from_main and line.startswith("merge: silent-undo scan done"):
                made[0].tick()
                beat_printed.wait(0.5)
            elif not from_main:
                beat_printed.set()

        out = self.run_undo_scan(self.stub(), event_cls=make_event, on_line=on_line)
        lines = out.splitlines()
        done = [i for i, line in enumerate(lines) if line.startswith("merge: silent-undo scan done")]
        self.assertTrue(done, f"no done line printed: {out!r}")
        self.assertEqual(done[-1], len(lines) - 1, f"printed after the scan was done: {lines[done[-1] + 1:]}")

    def test_a_scan_that_outlasts_the_interval_prints_a_beat_before_it_ends(self):
        """A 20 ms beat (QuickEvent) and a scan that holds until a beat prints, for up to 1 s."""
        beat_printed, during = _real_threading.Event(), []

        def on_line(line, from_main):
            if not from_main and line.startswith("merge: silent-undo scan:"):
                beat_printed.set()

        def check(*a, **k):
            during.append(beat_printed.wait(1))
            return [], []

        out = self.run_undo_scan(self.stub(check), event_cls=QuickEvent, on_line=on_line)
        self.assertEqual(during, [True], f"no beat printed during the scan: {out!r}")

    def test_the_progress_hook_is_cleared_after_a_scan_and_when_the_scan_raises(self):
        # Rows: the scan returns (no check error); the scan raises. Either way the hook must not stay set.
        for check in (None, RuntimeError("scan broke")):
            with self.subTest(scan="raises" if check else "returns"):
                merge.UNDO_MEMO.clear()  # a memo hit skips the scan, so the second row must start empty
                stub = self.stub(check)
                if check is None:
                    self.run_undo_scan(stub)
                else:
                    with self.assertRaises(RuntimeError):
                        self.run_undo_scan(stub)
                self.assertIsNone(stub.progress, "the progress hook stayed set after the scan")

# ---- the records page is rebuilt at merge time --------------------------------------------------------------------

# The records-only mode of lint/hook_catalog.py: it writes docs/records.md and nothing else. The merge
# tool passes it with --root on every run, so a root with catalog parts gets no docs/catalog.md in its merge commit.
RECORDS_ONLY = "--records-only"

FAKE_RECORDS = '''import json, os, sys
CATALOG_HEAD, CONCEPT_BLOCK = "catalog", None  # this copy's renders; fake_generator sets them for a copy
a = sys.argv[1:]
root = a[a.index("--root") + 1]
with open(os.environ["RECORDS_CALLS"], "a") as f:
    f.write(json.dumps(a) + "\\n")
mode = os.environ.get("RECORDS_MODE", "")  # set by RecordsEnv.generator_mode, for one run
if mode == "fail":
    print("records: the generator failed")
    sys.exit(1)
if mode == "no-settings" and "--records-only" not in a and "--concepts" not in a and any(os.path.isdir(os.path.join(root, d)) for d in ("hooks", "skills", "mods")) and not os.path.isfile(os.path.join(root, "settings.json")):
    print("hook_catalog: cannot read settings.json")  # the real plain run reads settings.json when the tree has catalog parts, and exits 2 without it
    sys.exit(2)
if os.path.exists(os.path.join(root, "debts", "bad.md")):
    print("records: debts/bad.md has no What")
    sys.exit(1)
CONCEPT_REL = "docs/concepts/merge-pilot.md"  # the one concept page of the fixtures (CONCEPT_PAGE)
BEGIN, END = "<!-- concept-rulings:begin -->", "<!-- concept-rulings:end -->"
cpath = os.path.join(root, *CONCEPT_REL.split("/"))
now = wanted = None  # the page on disk, and the same page with its block set to CONCEPT_BLOCK
if CONCEPT_BLOCK is not None and os.path.isfile(cpath):
    with open(cpath, encoding="utf-8", newline="") as f:
        now = f.read()
    if BEGIN in now and END in now:
        before_block, rest = now.split(BEGIN, 1)
        wanted = before_block + BEGIN + "\\n" + CONCEPT_BLOCK + END + rest.split(END, 1)[1]
if "--concepts" in a:  # the concept pages are the real generator's; this copy writes or checks only the one page the fixtures commit
    if wanted is not None and "--check" in a:
        if wanted != now:
            print("Hook catalog check: %s is stale: run python3 lint/hook_catalog.py --concepts" % CONCEPT_REL)
            sys.exit(1)
    elif wanted is not None and mode != "silent":
        with open(cpath, "w", encoding="utf-8", newline="\\n") as f:
            f.write(wanted)
    sys.exit(0)
d = os.path.join(root, "debts")
names = sorted(n[:-3] for n in os.listdir(d)) if os.path.isdir(d) else []
pages = {"docs/records.md": "records\\n" + "".join("- %s\\n" % n for n in names)}
if "--records-only" not in a and any(os.path.isdir(os.path.join(root, d)) for d in ("hooks", "skills", "mods")):  # a plain run writes the catalog too, when the tree has catalog parts
    parts = ["%s/%s" % (d, n) for d in ("hooks", "skills", "mods") if os.path.isdir(os.path.join(root, d)) for n in sorted(os.listdir(os.path.join(root, d)))]
    pages["docs/catalog.md"] = CATALOG_HEAD + "\\n" + "".join("- %s\\n" % p for p in parts)
if "--check" in a:  # the ready check: a page on disk must be what a run writes. silent writes nothing, so it still checks
    stale = [p for p, text in pages.items() if not os.path.isfile(os.path.join(root, *p.split("/"))) or open(os.path.join(root, *p.split("/")), "rb").read() != text.encode()]
    if wanted is not None and wanted != now:  # the plain check reads the concept page too, as the real generator's does
        stale.append(CONCEPT_REL)
    for p in stale:
        print("Hook catalog check: %s is stale: run python3 lint/hook_catalog.py" % p)
    sys.exit(1 if stale else 0)
if mode == "silent":
    sys.exit(0)  # writes nothing, so the tree is the same after the run
os.makedirs(os.path.join(root, "docs"), exist_ok=True)
for p, text in pages.items():
    target = os.path.join(root, *p.split("/"))
    os.makedirs(os.path.dirname(target), exist_ok=True)
    with open(target, "w", newline="\\n") as f:
        f.write(text)
'''

def fake_generator(catalog="catalog", concept=None):
    """FAKE_RECORDS with one copy's renders: `catalog` is the first line of the catalog page, `concept` the block its --concepts write puts in
    the concept page (None: that write changes nothing). The tool's copy and a head's own lint/hook_catalog.py differ only in these."""
    line = 'CATALOG_HEAD, CONCEPT_BLOCK = "catalog", None'
    assert FAKE_RECORDS.count(line) == 1, "fixture: the fake generator's render line moved"
    return FAKE_RECORDS.replace(line, "CATALOG_HEAD, CONCEPT_BLOCK = %r, %r" % (catalog, concept))

DEBT_TEXT = "# Gap one\n\n- **What.** The check misses one case.\n- **Where.** x\n- **Decision.** none\n- **Retire.** y\n"

def page(*names):
    """The page the fake generator writes for these debts."""
    return "records\n" + "".join("- %s\n" % n for n in names)

def put_lf(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if isinstance(text, bytes):  # the bytes as given, so a case writes its line ends the same on every platform
        with open(path, "wb") as f:
            f.write(text)
        return
    with open(path, "w", newline="\n") as f:
        f.write(text)

CONCEPT_PAGE = "docs/concepts/merge-pilot.md"  # the concept page of the fixtures: it lists ruling r1, which the store holds
REAL_GENERATOR = os.path.join(HERE, "..", "lint", "hook_catalog.py")  # the real generator: RecordsEnv patches merge.RECORDS to a fake, and a concept page needs the real one

def concept_page_text(block="STALE JUNK the regeneration must replace\n", purpose="Purpose: keep the merge pilot small.\n", records=()):
    """The concept page the fixtures commit. It lists ruling r1, then each slug of `records` as a `- record:` member, and `block` is what the generator
    rewrites from the store. A decision on no concept page fails the Hook catalog check, so a case whose tree holds a decision lists it in `records`."""
    members = "- ruling: r1\n" + "".join("- record: %s\n" % slug for slug in records)
    return "# Concept: merge pilot\n\n" + purpose + "\n## Members\n\n" + members + "\n" + hook_catalog.CONCEPT_BEGIN + "\n" + block + hook_catalog.CONCEPT_END + "\n"

def concept_store(env, text):
    """Move origin's roadmap branch on: its ruling r1 holds `text`, pushed from env's second clone on top of the branch's own commits, and
    fetched into env.co. A store that moves past a page's recorded commit changes that page's block. -> the store's tip."""
    o = env.other
    sh(o, "git", "fetch", "-q", "origin")
    exists = subprocess.run(["git", "rev-parse", "--verify", "-q", "origin/roadmap"], cwd=o, capture_output=True).returncode == 0
    sh(o, "git", "checkout", "-q", "-B", "roadmap", "origin/roadmap" if exists else "origin/main")
    put_lf(os.path.join(o, "roadmap", "rulings", "r1.json"), json.dumps({"id": "r1", "at": "2026-11-01T10:00:00-06:00", "ruling": text, "source": "owner"}))
    sh(o, "git", "add", "-A")
    sh(o, "git", "commit", "-qm", "roadmap: ruling r1 says " + text)
    sh(o, "git", "push", "-q", "origin", "roadmap")
    sh(env.co, "git", "fetch", "-q", "origin")
    return sh(env.co, "git", "rev-parse", "origin/roadmap")

class RecordsEnv(Env):
    """Helpers for the records-page cases. Holds no test."""
    def use_fake_records(self, catalog="catalog", concept=None):
        """Patch merge.RECORDS to the fake generator (fake_generator, with these renders) for this case. Sets self.calls (its log) and self.prog."""
        self.calls, self.prog = os.path.join(self.t, "records-calls.log"), os.path.join(self.t, "records.py")
        put(self.prog, fake_generator(catalog, concept))
        for p in (unittest.mock.patch.object(merge, "RECORDS", self.prog, create=True),  # create: a missing name is a failure, not an error
                  unittest.mock.patch.dict(os.environ, {"RECORDS_CALLS": self.calls})):
            p.start(); self.addCleanup(p.stop)

    def generator_mode(self, mode):
        """Run the fake generator in `mode` for as long as the returned context lasts: "fail" exits 1, "silent" writes nothing (FAKE_RECORDS reads RECORDS_MODE)."""
        return unittest.mock.patch.dict(os.environ, {"RECORDS_MODE": mode})

    def generator_calls(self):
        """-> the argument lists of the fake generator's runs in this case, one list a run, in order. [] when it has not run."""
        if not os.path.exists(self.calls):
            return []
        with open(self.calls) as f:
            return [json.loads(line) for line in f if line.strip()]

    def generator_runs(self):
        """-> how many times the fake generator has run in this case: its call log has one line a run."""
        if not os.path.exists(self.calls):
            return 0
        with open(self.calls) as f:
            return sum(1 for _ in f)

    def tool_page(self, parent, changes=None, hand="", rebuild=True):
        """-> the sha of the commit the merge tool writes for a records-page rebuild on `parent`. The tool's own rebuild and commit run in a worktree
        of this run's folder. `changes` are written before the rebuild, so they join the commit. `hand` is text added to the page after the rebuild.
        `rebuild=False` makes a page the tool did not write: the page is `hand` alone, or removed when `hand` is None."""
        wt = os.path.join(self.t, "page-wt")
        sh(self.co, "git", "worktree", "add", "-q", "--detach", wt, parent)
        try:
            page_path = os.path.join(wt, *merge.RECORDS_PAGE.split("/"))
            for path, text in (changes or {}).items():
                put_lf(os.path.join(wt, *path.split("/")), text)
            if rebuild:
                merge.rebuild_records(wt)
                if hand:
                    with open(page_path, "a", newline="\n") as f:
                        f.write(hand)
            elif hand is None:
                os.remove(page_path)
            else:
                put_lf(page_path, hand)
            return merge.commit_claim(wt, None)
        finally:
            sh(self.co, "git", "worktree", "remove", "--force", wt)

    def concept_commit(self, parent, page=None, message=merge.PAGE_SUBJECT):
        """-> the sha of a commit over `parent` that carries a concept page filled from the store's tip. A tracked page keeps its block empty
        on main (decision records-index-at-merge), so `--concepts` writes none: the filled page comes from `--concepts --out`, the run the
        pages workflow makes, into a folder of this run, and one commit copies it into the tree. `page`, when given, is the file the tree
        holds before the run. Records members need the generator's records commit, so the filled page is the generator's, not a render here."""
        wt = os.path.join(self.t, "concept-wt")
        out = tempfile.mkdtemp(prefix="concept-out-", dir=self.t)
        sh(self.co, "git", "worktree", "add", "-q", "--detach", wt, parent)
        try:
            if page is not None:
                put_lf(os.path.join(wt, *CONCEPT_PAGE.split("/")), page)
            sh(wt, sys.executable, REAL_GENERATOR, "--root", wt, "--concepts", "--out", out)
            with open(os.path.join(out, *CONCEPT_PAGE.split("/")), "rb") as handle:
                put_lf(os.path.join(wt, *CONCEPT_PAGE.split("/")), handle.read())
            sh(wt, "git", "add", "-A")
            sh(wt, "git", "-c", "user.name=merge", "-c", "user.email=merge@localhost", "commit", "-q", "-m", message)
            return sh(wt, "git", "rev-parse", "HEAD")
        finally:
            sh(self.co, "git", "worktree", "remove", "--force", wt)

    def assert_page_scope(self, sha, parent, files=None):
        """Scope before subject (P7): the walk from `parent` to `sha` is `sha` alone, `sha` has one parent, its subject is PAGE_SUBJECT, and the
        files it changes are `files` (the records page by default)."""
        self.assertEqual(sh(self.co, "git", "rev-list", f"{parent}..{sha}").split(), [sha], "fixture: the walk from the parent to the page commit is not that commit alone")
        self.assertEqual(sh(self.co, "git", "rev-list", "--parents", "-n", "1", sha).split()[1:], [parent], "fixture: the page commit does not have one parent")
        self.assertEqual(sh(self.co, "git", "log", "-1", "--format=%s", sha), merge.PAGE_SUBJECT, "fixture: the page commit's subject is not PAGE_SUBJECT")
        changed = sh(self.co, "git", "diff-tree", "--no-commit-id", "--name-only", "-r", sha).split()
        self.assertEqual(sorted(changed), sorted(files or [merge.RECORDS_PAGE]), "fixture: the page commit changes other files than it should")

    def kinds_off(self, ready_checks=None):
        """The base holds claude-settings' own config: no stamp kinds, so no claim. `ready_checks` names merge.readyChecks on the base, when
        given: the draft step then runs its ready checks, and so their CPU wait."""
        config = dict(CONFIG, kinds=[])
        if ready_checks:
            config["merge"] = dict(CONFIG["merge"], readyChecks=ready_checks)
        self.on("main", {".github/stamp.json": json.dumps(config)}, "no stamp kinds")
        sh(self.co, "git", "pull", "-q", "--ff-only")
        head_takes_base(self)

    def on(self, branch, files, msg="records"):
        """Push one commit to origin/<branch> from the second clone, as a person or another run would. A None value removes that path."""
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", branch, f"origin/{branch}")
        for rel, text in files.items():
            if text is None:
                sh(o, "git", "rm", "-q", rel)
            else:
                put_lf(os.path.join(o, rel), text)
        sh(o, "git", "add", "-A"); sh(o, "git", "commit", "-qm", msg); sh(o, "git", "push", "-q", "origin", branch)

    def main_debt_conflicts(self):
        """main adds the debt the head adds, with other text: the merge of the head and main conflicts on it. Under rule M3 a clean base
        move stands, so a case that needs a refused head moves main this way."""
        self.on("main", {"debts/gap-one.md": DEBT_TEXT.replace("Gap one", "Main gap")}, "untooled push")

    def drop(self, branch, rel, msg):
        """Push one commit to origin/<branch> from the second clone that removes rel, as a person would."""
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", branch, f"origin/{branch}")
        sh(o, "git", "rm", "-q", rel); sh(o, "git", "commit", "-qm", msg); sh(o, "git", "push", "-q", "origin", branch)

    def draft_confirm(self, lock=None):
        """--confirm on the pull request while it is a draft: the records step, then the mark-ready call. Never a merge."""
        self.host.draft = True  # a draft, whatever the last step left
        return self.run_merge("7", "--confirm", lock=lock)

    def preview_line(self, out, label):
        """The one preview line that starts `  <label>:`."""
        lines = [l for l in out.splitlines() if l.startswith(f"  {label}:")]
        self.assertEqual(len(lines), 1, out)
        return lines[0]

    def draft_preview(self):
        """The preview of the pull request while it is a draft. -> its output. Presses nothing."""
        self.host.draft = True
        rc, out = self.run_merge("7")
        self.assertEqual(rc, 0, out)
        return out

    def claim_head(self, files=None):
        """Push a head that holds a Record-claim for D-002 under the default config, with files added. The ready confirm resumes
        that claim, so a stale page on it is pushed as a page commit: the resumed path, which a refusal never reaches."""
        files = dict(files or {})
        files["docs/decisions/second.md"] = record("D-002", "second")
        self.on("feat", files, "Claim record numbers\n\nRecord-claim: D-002")

    def assert_remedy(self, text):
        """The remedy in order: back to draft, `merge 7 --confirm` on the draft, then ready."""
        self.assertRegex(text, r"draft[\s\S]*merge 7 --confirm[\s\S]*ready", text)

    def assert_revert_remedy(self, text):
        """The remedy for a head that holds a Record-claim on a base that stamps nothing for it: revert that claim commit,
        then the records step on the draft. The draft step refuses a claim head, so `merge 7 --confirm` is never named before the revert."""
        self.assertRegex(text, r"holds a Record-claim", text)
        self.assertRegex(text, r"[Rr]evert[^.]*claim", text)
        revert = re.search(r"[Rr]evert", text)
        before, after = text[:revert.start()], text[revert.start():]
        self.assertNotIn("merge 7 --confirm", before, text)
        self.assertIn("records step", after, text)
        self.assertIn("draft", after, text)

    def assert_refused_on_ready(self, rc, out, refs_before):
        """A ready pull request with a stale page and nothing to claim or resume: refused before any check wait, with nothing
        pushed, claimed or merged, the lock freed and the worktree dropped. The remedy is back to draft."""
        self.assert_refused_untouched(rc, out, refs_before)
        self.assert_remedy(out)

    def assert_refused_untouched(self, rc, out, refs_before):
        """A refusal before any check wait: nothing pushed, claimed or merged, the lock freed and the worktree dropped."""
        self.assertEqual(rc, 1, out)
        self.assertEqual(self.refs(), refs_before, "pushed or claimed on a refusal")
        self.assertEqual(self.host.waits, [], "waited on checks before refusing")
        self.assertFalse(getattr(self.host, "merged", False), out)
        self.assertFalse(self.lock_ref(), "the lock was not released")
        self.assertEqual(self.worktrees(), 1, "the worktree was not dropped")

    def spy_merge(self):
        """Replace the host's merge with a recorder. -> the list of shas it was asked to merge."""
        asked = []
        def merge_call(n, method, sha):
            asked.append(sha)
            return None, "spy: a draft confirm must not merge"
        self.host.merge = merge_call
        return asked

    def reject_pushes(self, branch):
        """A pre-receive hook on origin that refuses any push to branch, as a branch rule would."""
        put_lf(os.path.join(self.bare, "hooks", "pre-receive"),
               "#!/bin/sh\nstatus=0\nwhile read old new ref; do\n"
               f"  if [ \"$ref\" = \"refs/heads/{branch}\" ]; then\n    echo \"pre-receive: refused $ref\" >&2\n    status=1\n  fi\n"
               "done\nexit $status\n")
        os.chmod(os.path.join(self.bare, "hooks", "pre-receive"), 0o755)

def claim_pushed_line(out):
    """The stop line of a two-step confirm: the one line that says the claim is pushed and to confirm again. '' when there is none."""
    return next((l for l in out.splitlines() if "claim" in l and "pushed" in l and "confirm" in l), "")

class QueueEntriesRead(unittest.TestCase):
    """Host.queue_entries: the merge-queue entries ahead, in queue order, from one GraphQL read. An entry GitHub marks UNMERGEABLE is about to
    be dropped from the queue, so no head need clear it: it is left out."""

    def test_an_unmergeable_entry_is_left_out(self):
        body = {"data": {"repository": {"mergeQueue": {"entries": {"pageInfo": {"hasNextPage": False}, "nodes": [
            {"position": 1, "state": "QUEUED", "pullRequest": {"number": 5, "headRefOid": "a" * 40}},
            {"position": 2, "state": "UNMERGEABLE", "pullRequest": {"number": 6, "headRefOid": "b" * 40}},
            {"position": 3, "state": "QUEUED", "pullRequest": {"number": 8, "headRefOid": "c" * 40}}]}}}}}
        host = merge.Host(["checks"], "main", minute=60, now=lambda: 0, pause=lambda s: None)
        with unittest.mock.patch.object(host, "gh", lambda args, cwd=None: (0, json.dumps(body))), \
                unittest.mock.patch.dict(os.environ, {"CLAUDE_CODE_REMOTE": ""}):  # the GraphQL read is a computer's
            got = host.queue_entries()
        self.assertEqual(got, [(5, "a" * 40), (8, "c" * 40)], "the UNMERGEABLE entry was not left out of the entries ahead")


SECTION_ON_MAIN = "tests/guard/s43880-hook-timeout-row.py"  # main holds section 43880; its header and its name carry the number
SECTION_HEAD_FREE = "tests/guard/s43881-agent-tree-scratch.py"  # the control: the head adds a number main does not hold

def section_text(number):
    """A guard test section file: its first line names its number, as hooks/test_guard.py reads it."""
    return "# section %d\n" % number

def fail_section_diff(test, ref=None):
    """Patch merge.git so the diff of added guard section files exits 128 for `ref` (for every ref when None): a read that cannot run. Only that call
    fails; the merge's other reads run as git gives them. -> the calls it hit, read by the caller after the run."""
    real = merge.git  # the claim-push wrapper of setUp, so its hook still runs
    folder = os.path.dirname(SECTION_ON_MAIN)
    hits = []
    def git(cwd, *a, **k):
        if a[:5] == ("diff", "--name-only", "--no-renames", "-z", "--diff-filter=A") and a[-1] == folder and (ref is None or a[-3].endswith("..." + ref)):
            hits.append(a)
            return 128, "fatal: simulated read failure"
        return real(cwd, *a, **k)
    patch = unittest.mock.patch.object(merge, "git", git)
    patch.start()
    test.addCleanup(patch.stop)
    return hits

class HoldsBaseCause(unittest.TestCase):
    """holds_base's UNKNOWN text names the cause git gave (hooks/git_reads.branch_ancestry): git's exit and stderr, a git that cannot
    start, or a shallow clone only when the shallow probe says so. A full clone never gets the shallow-clone cause."""

    def setUp(self):
        self.t = os.path.realpath(tempfile.mkdtemp(prefix="holds-base-", dir=run_folder()))
        self.addCleanup(shutil.rmtree, self.t, True)
        self.source = os.path.join(self.t, "source")
        os.makedirs(self.source)
        sh(self.source, "git", "init", "-q", "-b", "main")
        put(os.path.join(self.source, "a.txt"), "one\n")
        sh(self.source, "git", "add", "-A")
        sh(self.source, "git", "commit", "-q", "-m", "first")
        self.first = sh(self.source, "git", "rev-parse", "HEAD")
        put(os.path.join(self.source, "b.txt"), "two\n")
        sh(self.source, "git", "add", "-A")
        sh(self.source, "git", "commit", "-q", "-m", "second")
        self.second = sh(self.source, "git", "rev-parse", "HEAD")
        sh(self.source, "git", "checkout", "-q", "-b", "side", self.first)
        put(os.path.join(self.source, "side.txt"), "side\n")
        sh(self.source, "git", "add", "-A")
        sh(self.source, "git", "commit", "-q", "-m", "side")
        self.side = sh(self.source, "git", "rev-parse", "HEAD")
        sh(self.source, "git", "checkout", "-q", "main")

    def test_an_unknown_revision_in_a_full_clone_names_git_exit_and_stderr_not_a_shallow_clone(self):
        missing = "f" * 40
        self.assertEqual(sh(self.source, "git", "rev-parse", "--is-shallow-repository"), "false", "scope: the clone is shallow, so the cause is not a full clone's")
        done = subprocess.run(["git", "-C", self.source, "merge-base", "--is-ancestor", "main", missing], capture_output=True, text=True)
        self.assertEqual(done.returncode, 128, "scope: git does not exit 128 on an unknown revision")
        first_line = done.stderr.strip().splitlines()[0]
        why, _ = merge.holds_base(self.source, "main", missing)
        self.assertIsNotNone(why, "an unknown revision was read as holding the base")
        self.assertIn("128", why, "the UNKNOWN text does not name git's exit 128: " + why)
        self.assertIn(first_line, why, "the UNKNOWN text does not name git's stderr: " + why)
        self.assertNotIn("shallow", why, "the UNKNOWN text blames a shallow clone for a full clone: " + why)

    def test_a_git_that_cannot_start_names_could_not_start_not_a_shallow_clone(self):
        import git_reads  # hooks/git_reads.py: the ancestry read holds_base makes goes through its _nowindow
        class NoStart(object):
            def run(self, args, **kwargs):
                raise FileNotFoundError(2, "No such file or directory", "git")
            def run_until_hang(self, args, hang=None, **kwargs):
                raise FileNotFoundError(2, "No such file or directory", "git")
        with unittest.mock.patch.object(git_reads, "_nowindow", NoStart()):
            why, _ = merge.holds_base(self.source, "main", self.side)
        self.assertIsNotNone(why, "a git that cannot start was read as holding the base")
        self.assertIn("could not start: FileNotFoundError", why, "the UNKNOWN text does not name a git that cannot start: " + why)
        self.assertNotIn("shallow", why, "the UNKNOWN text blames a shallow clone for a git that cannot start: " + why)

    @contextlib.contextmanager
    def merge_base_is(self, code):
        """Each `git ... merge-base` the tool starts runs `code` in Python instead, with the hang stop at 1 s."""
        class Stand(subprocess.Popen):
            def __init__(proc, args, *a, **kw):
                super().__init__([sys.executable, "-c", code] if "merge-base" in args else args, *a, **kw)
        with unittest.mock.patch.object(subprocess, "Popen", Stand), unittest.mock.patch.dict(os.environ, {"VERDICT_HANG_SECONDS": "1"}):
            yield

    IDLE = "import time; time.sleep(20)"  # silent, no CPU, and exit 0 (an ancestor) if it is left to end
    BUSY = "import time\nt = time.monotonic()\nwhile time.monotonic() - t < 5: pass"  # silent but working, past the window

    def test_a_hung_ancestry_read_is_stopped_and_named_a_hang(self):
        with self.merge_base_is(self.IDLE):
            why, _ = merge.holds_base(self.source, "main", self.first)
        self.assertIsNotNone(why, "a read that hung was left to end and read as holding the base")
        self.assertIn(merge._nowindow.HANG_WORDS, why, "the UNKNOWN text does not name the hang: " + why)

    def test_the_bare_ancestor_read_stops_a_hung_git_too(self):
        with self.merge_base_is(self.IDLE):
            self.assertIsNone(merge.ancestor(self.source, self.first, "main"), "a hung read gave an answer")

    def test_a_busy_silent_read_past_the_window_is_not_stopped(self):  # control: CPU use is progress
        with self.merge_base_is(self.BUSY):
            self.assertIs(merge.ancestor(self.source, self.first, "main"), True)

    def test_a_shallow_clone_that_cuts_the_path_names_the_shallow_clone(self):  # control: green on the old code, the shallow probe answers
        where = os.path.join(self.t, "shallow")
        error = shallow_clone.make(self.source, where, self.first)
        self.assertEqual(error, "", "the shallow fixture could not be built: " + error)
        facts = shallow_clone.facts(where, self.first)
        self.assertTrue(facts["shallow"] and facts["pin_present"] and facts["ancestor_rc"] == 1,
                        "scope: the clone does not reach the unknown shape: %r" % (facts,))
        why, _ = merge.holds_base(where, self.first, self.second)
        self.assertIsNotNone(why, "a shallow clone that cut the path was read as holding the base")
        self.assertIn("shallow clone", why, "the UNKNOWN text does not name the shallow clone: " + why)

    def test_a_shallow_clone_read_that_exits_128_names_the_shallow_clone(self):
        where = os.path.join(self.t, "shallow-128")
        error = shallow_clone.make(self.source, where, self.second)  # the clone holds main's tip, cut before its parent
        self.assertEqual(error, "", "the shallow fixture could not be built: " + error)
        facts = shallow_clone.facts(where, self.first)
        self.assertTrue(facts["shallow"] and not facts["pin_present"] and facts["ancestor_rc"] == 128,
                        "scope: the clone does not reach an exit 128 past the cut: %r" % (facts,))
        why, _ = merge.holds_base(where, "HEAD", self.first)
        self.assertIsNotNone(why, "a read past the cut was read as holding the base")
        self.assertIn("128", why, "the UNKNOWN text does not name git's exit 128: " + why)
        self.assertIn("shallow clone", why, "the UNKNOWN text does not name the shallow clone for a read past the cut: " + why)


class MergeImport(unittest.TestCase):
    """merge.py imports the records generator when it loads. With that import blocked, the tool prints one clear line and
    exits non-zero, with no traceback."""
    def tool_root(self):
        """A root with merge/merge.py copied in, and a gh shim that fails if the tool reaches it."""
        root = os.path.realpath(tempfile.mkdtemp(prefix="test-merge-import-", dir=run_folder()))
        self.addCleanup(shutil.rmtree, root, True)
        tool = os.path.join(root, "merge", "merge.py")
        merge_tool_copy.copy_merge_tool(os.path.dirname(HERE), root)  # merge.py and the family files it loads by path (testing/merge_tool_copy.py)
        put_shim(os.path.join(root, "bin", "gh"), "#!/bin/sh\necho gh-blocked >&2\nexit 1\n")  # a stray gh call fails here
        old = os.environ.get("PATH", "")
        os.environ["PATH"] = os.path.join(root, "bin") + os.pathsep + old
        self.addCleanup(os.environ.__setitem__, "PATH", old)
        return root, tool

    def assert_one_clear_line(self, r, *names):
        out = r.stdout + r.stderr
        self.assertNotEqual(r.returncode, 0, out)
        self.assertNotIn("Traceback", out)
        lines = [l for l in out.splitlines() if l.strip()]
        self.assertEqual(len(lines), 1, out)
        self.assertTrue(lines[0].startswith("merge: "), out)
        self.assertRegex(lines[0], r"hook_catalog|records")
        for n in names:  # the error's own type, so a different one-line failure does not pass
            self.assertIn(n, lines[0], out)

    def test_a_blocked_generator_import_stops_with_one_line(self):
        root, tool = self.tool_root()
        code = "import runpy, sys; sys.modules['hook_catalog'] = None; sys.argv = sys.argv[1:]; runpy.run_path(sys.argv[0], run_name='__main__')"
        r = subprocess.run([sys.executable, "-c", code, tool, "7", "--confirm"], cwd=root, capture_output=True, text=True)
        self.assert_one_clear_line(r)

    def test_a_syntax_error_in_the_generator_stops_with_one_line(self):
        # The generator file is real and broken at import: merge.py must name the error in one line, as it does for ImportError.
        root, tool = self.tool_root()
        put(os.path.join(root, "lint", "hook_catalog.py"), "RECORDS_PAGE = 'docs/records.md'\ndef broken(:\n    pass\n")
        r = subprocess.run([sys.executable, tool, "7", "--confirm"], cwd=root, capture_output=True, text=True)
        self.assert_one_clear_line(r, "SyntaxError")

    def test_a_name_error_in_the_generator_stops_with_one_line(self):
        # A top-level name the module never binds: the import raises NameError before RECORDS_PAGE exists.
        root, tool = self.tool_root()
        put(os.path.join(root, "lint", "hook_catalog.py"), "RECORDS_PAGE = missing_name\n")
        r = subprocess.run([sys.executable, tool, "7", "--confirm"], cwd=root, capture_output=True, text=True)
        self.assert_one_clear_line(r, "NameError")

    def test_the_copy_holds_each_family_file_merge_loads(self):
        """The copy holds merge.py and each family file it loads by path. Without them the copy fails to load, so the cases above
        would pass on a copy that never ran the tool."""
        root, _ = self.tool_root()
        families = merge_tool_copy.family_files(os.path.dirname(HERE))
        self.assertTrue(families, "merge.py loads no family file, so this case proves nothing")
        for rel in families:
            self.assertTrue(os.path.isfile(os.path.join(root, rel)), "the copy lacks %s, which merge.py loads by path" % rel)

def parser_long_options(parser):
    """Every long option the parser's actions name."""
    return {s for action in parser._actions for s in action.option_strings if s.startswith("--")}

def unsorted_store_true_options(parser):
    """The store_true long options that are neither a check mode (MERGE_CHECK_MODES) nor named in ParserOptions.MERGE_OR_MODIFIER_OPTIONS."""
    store_true = {s for action in parser._actions if isinstance(action, argparse._StoreTrueAction)
                  for s in action.option_strings if s.startswith("--")}
    return sorted(store_true - set(merge_options.MERGE_CHECK_MODES) - set(ParserOptions.MERGE_OR_MODIFIER_OPTIONS))

class ParserOptions(unittest.TestCase):
    """The parser's long options and MERGE_OPTIONS, which the guard reads to name a prefix, are one list. Adding an option to
    one and not the other fails here. The CI wait reads MERGE_CHECK_MODES as the modes that merge nothing, so each check mode
    must be a parser option, and each store_true option must be sorted: a check mode, or a merge act or modifier named here."""
    # The store_true options that merge a pull request, or only modify a merge or a check mode (read from the parser help).
    # copy-of: hooks/merge_options.py: MERGE_OPTIONS holds no split of its store_true options; test_each_named_merge_option_is_a_parser_option keeps each name a parser option
    MERGE_OR_MODIFIER_OPTIONS = ("--confirm", "--express", "--touched-tests", "--json", "--labels", "--post", "--status", "--write")

    def test_the_parser_long_options_are_the_merge_options(self):
        self.assertEqual(parser_long_options(merge.build_parser()), set(merge_options.MERGE_OPTIONS))

    def test_each_check_mode_is_a_long_option_of_the_parser(self):
        long_options = parser_long_options(merge.build_parser())
        missing = [m for m in merge_options.MERGE_CHECK_MODES if m not in long_options]
        self.assertEqual(missing, [], "MERGE_CHECK_MODES names options build_parser() does not add: %s" % missing)

    def test_each_store_true_option_is_a_check_mode_or_named_here(self):
        unsorted = unsorted_store_true_options(merge.build_parser())
        self.assertEqual(unsorted, [], "these store_true options are in neither MERGE_CHECK_MODES nor MERGE_OR_MODIFIER_OPTIONS, "
                         "so sort each one: %s" % unsorted)

    def test_each_named_merge_option_is_a_parser_option(self):
        long_options = parser_long_options(merge.build_parser())
        stale = [o for o in self.MERGE_OR_MODIFIER_OPTIONS if o not in long_options]
        self.assertEqual(stale, [], "MERGE_OR_MODIFIER_OPTIONS names options build_parser() no longer adds: %s" % stale)

def assert_one_rate_wait_line(test, text, snapshots):
    """A rate wait prints one line that says it waits, why (a rate limit) and for how long (60 s). `snapshots` holds the
    captured output at each pause: the line must already be there when the wait starts, so a 60 s wait never looks like a hang."""
    lines = [ln for ln in text.splitlines() if re.search(r"wait", ln, re.I)]
    test.assertEqual(len(lines), 1, f"want one wait line, got {text!r}")
    test.assertRegex(lines[0], r"(?i)rate[ -]limit", "the wait line must say why it waits")
    test.assertRegex(lines[0], r"\b60 ?s(econds)?\b", "the wait line must say how long")
    test.assertEqual(len(snapshots), 1, "one rate wait is one pause")
    test.assertIn(lines[0], snapshots[0], "the wait line must print before the wait starts")

def assert_rate_wait_lines(test, text, snapshots, waits, call):
    """One line per rate wait, in order: it says why (a rate limit), names `call` and gives the wait (N s), and it is already printed when its own
    wait starts. `waits` are the seconds, one per retry."""
    lines = [ln for ln in text.splitlines() if re.search(r"wait", ln, re.I)]
    test.assertEqual(len(lines), len(waits), f"want one wait line per wait, got {text!r}")
    test.assertEqual(len(snapshots), len(waits), "one rate wait is one pause")
    for i, (line, secs) in enumerate(zip(lines, waits)):
        test.assertRegex(line, r"(?i)rate[ -]limit", "the wait line must say why it waits")
        test.assertIn(call, line, "the wait line must name the call")
        test.assertRegex(line, rf"\b{secs} ?s(econds)?\b", f"the wait line must say how long: {secs} s")
        test.assertIn(line, snapshots[i], "the wait line must print before its wait starts")

class HostDefaultBranchRateRetry(unittest.TestCase):
    """host_default_branch (`gh api repos/{owner}/{repo}`, run in the checkout's root) on a rate-limit error. It retries like Host.gh:
    the ladder (60, 300, 900 s), three retries, then NetStop. The function has no pause parameter, so the pauses are recorded by
    patching merge.time.sleep. A fix must call time.sleep at call time, or this test sleeps for real."""
    def patched(self, *seq):
        """merge.sh answers `seq` in order (the last repeats). merge.time.sleep records. -> (gh calls, pauses). self.cwds holds the folder of each call."""
        seq, calls, pauses, self.cwds = list(seq), [], [], []
        def fake(args, cwd=None, input=None, env=None, stdout_only=False):
            calls.append(args); self.cwds.append(cwd)
            return seq.pop(0) if len(seq) > 1 else seq[0]
        for target in ((merge, "sh", fake), (merge.time, "sleep", pauses.append)):
            p = unittest.mock.patch.object(*target)
            p.start(); self.addCleanup(p.stop)
        return calls, pauses

    def test_the_default_branch_is_one_rest_read_of_the_repo_in_the_checkout(self):
        calls, pauses = self.patched((0, '{"default_branch":"trunk","full_name":"o/r"}'))
        self.assertEqual(merge.host_default_branch("/repo"), "trunk")
        self.assertEqual(len(calls), 1, calls)
        self.assertEqual(calls[0][:3], ["gh", "api", "repos/{owner}/{repo}"], calls)  # REST: `gh repo view` is GraphQL
        self.assertEqual(self.cwds, ["/repo"])
        self.assertNotIn("graphql", " ".join(calls[0]))

    def test_a_repo_answer_without_a_default_branch_is_a_stop(self):
        for body in ('{"message":"Not Found"}', '{"default_branch":null}', "[]", "not json"):
            with self.subTest(body=body):
                self.patched((0, body))
                with self.assertRaises(merge.Stop):
                    merge.host_default_branch("/repo")

    def test_a_rate_limited_repo_read_is_retried_and_returns_the_default_branch(self):
        calls, pauses = self.patched((1, RATE_API_403), (0, '{"default_branch":"trunk"}'))
        try:
            got = merge.host_default_branch("/repo")
        except merge.Stop as e:
            self.fail(f"host_default_branch stopped on a rate limit: {e}")
        self.assertEqual(got, "trunk")
        self.assertEqual((len(calls), pauses), (2, RATE_LADDER[:1]))

    def test_a_rate_limit_that_never_clears_is_a_net_stop_after_three_retries(self):
        calls, pauses = self.patched((1, RATE_API_403))
        try:
            merge.host_default_branch("/repo")
        except merge.NetStop:
            pass
        except merge.Stop as e:
            self.fail(f"a rate limit that never clears stopped as a plain Stop, not a NetStop: {e}")
        else:
            self.fail("host_default_branch returned without a stop")
        self.assertEqual((len(calls), pauses), (4, RATE_LADDER))

    def test_a_502_is_retried_after_the_normal_pause_and_then_a_net_stop(self):
        calls, pauses = self.patched((1, rest_err(502, "Server Error")))
        with self.assertRaises(merge.NetStop):
            merge.host_default_branch("/repo")
        self.assertEqual((len(calls), pauses), (4, [merge.NET_PAUSE] * 3))

    def test_a_permission_403_stops_at_once(self):
        calls, pauses = self.patched((1, PLAIN_403_API))
        with self.assertRaises(merge.Stop):
            merge.host_default_branch("/repo")
        self.assertEqual((len(calls), pauses), (1, []))

# ------------------------------------------------------------------ CI time caps
# The merge tool warns when a job has used over 70% of its cap. The job times come from the check runs
# read the tool already makes (their started_at and completed_at). A job's cap is read
# from the workflow files on disk. A job ended by its cap is a check cancelled after its full cap of minutes.
# That verdict is "re-cap or split", not a test failure. When merge.deadlineMinutes is below the floor, load_config
# waits the floor and prints one fix line. The floor is the largest job timeout-minutes in the base's workflows,
# plus 5, clamped at 360. A provisional 60-minute cap counts.
# CapsHost fails the test on any gh call other than the REST reads the merge tool makes (the pull request, the check runs, the statuses, the head's runs).
from datetime import datetime, timedelta, timezone

HEAD_SHA = "a" * 40
START = datetime(2026, 10, 22, 10, 0, 0, tzinfo=timezone.utc)
CAP_LINE = "job checks: 40 of 50 min; raise the cap from measured runs, or split its slowest suite"
RE_CAP = "re-cap or split"
REPO = pathlib.Path(HERE).parent

CHECKS_WORKFLOW = "\n".join([
    "name: checks", "on: push", "jobs:",
    "  checks:", "    runs-on: ubuntu-latest", "    timeout-minutes: 50", "    steps:", "      - run: echo ok",
    "  scope:", "    runs-on: ubuntu-latest", "    timeout-minutes: 10", "    steps:", "      - run: echo ok",
]) + "\n"

# A new job with the provisional 60-minute cap (fewer than 5 green runs). The floor is then 65.
PROVISIONAL_WORKFLOW = "\n".join([
    "name: checks", "on: push", "jobs:",
    "  checks:", "    runs-on: ubuntu-latest", "    timeout-minutes: 50", "    steps:", "      - run: echo ok",
    "  fresh:", "    runs-on: ubuntu-latest",
    "    # provisional: fewer than 5 green runs", "    timeout-minutes: 60", "    steps:", "      - run: echo ok",
]) + "\n"

# Max job cap in this file is 50. Traps that a naive scan would read as caps: a step cap of 90, a
# block-scalar line of 99, a comment of 120, a quoted string holding "# timeout-minutes: 130", and a lone quote.
TRAPS_WORKFLOW = "\n".join([
    "name: checks", "on: push", "jobs:",
    "  checks:", "    runs-on: ubuntu-latest", "    timeout-minutes: 50", "    steps:",
    "      - run: echo it's fine",
    "      - run: |", "          echo \"timeout-minutes: 99\"", "          # timeout-minutes: 120",
    "      - run: \"echo # timeout-minutes: 130\"",
    "      - name: slow step", "        timeout-minutes: 90", "        run: echo ok",
]) + "\n"

SYNC_WORKFLOW = "\n".join([
    "name: sync", "on: push", "jobs:",
    "  sync:", "    runs-on: ubuntu-latest", "    timeout-minutes: 60", "    steps:", "      - run: echo ok",
]) + "\n"


def at(minutes):
    return (START + timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")


def check(name, bucket, minutes):
    """One check run as a row of name, bucket, link, startedAt and completedAt: the job ran from START for `minutes`. CapsHost serves it as a REST check run."""
    return {"name": name, "bucket": bucket, "link": "https://github.com/swlshiv/claude-settings/actions/runs/100/job/200",
            "startedAt": at(0), "completedAt": at(minutes)}


def run(conclusion):
    return {"name": "checks", "status": "completed", "conclusion": conclusion, "databaseId": 100}


def rest_runs(runs, sha):
    """-> the workflow_runs that `GET actions/runs?head_sha=<sha>` answers for `runs`, given in gh run-list shape (name, status, conclusion, databaseId,
    workflowDatabaseId, createdAt, event). A field left out takes the default here. A run not concluded has a null conclusion, as REST gives it."""
    return [{"id": r.get("databaseId", 100 + i), "name": r["name"], "status": r["status"], "conclusion": r.get("conclusion") or None,
             "workflow_id": r.get("workflowDatabaseId", sum(map(ord, r["name"]))), "event": r.get("event", "pull_request"),
             "created_at": r.get("createdAt", "2026-10-01T23:00:00Z"), "head_sha": sha, "head_branch": "feat"} for i, r in enumerate(runs)]


def stamp_text(deadline):
    return json.dumps({"defaultBranch": "main", "merge": {"method": "merge", "deadlineMinutes": deadline}}) + "\n"


def push_base(env, files):
    """Commit `files` (path -> text or bytes) on origin's main from the other clone, then fast-forward env.co to it."""
    o = env.other
    sh(o, "git", "fetch", "-q", "origin")
    sh(o, "git", "checkout", "-q", "-B", "main", "origin/main")
    for path, data in files.items():
        full = os.path.join(o, *path.split("/"))
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as f:
            f.write(data if isinstance(data, bytes) else data.encode("utf-8"))
    sh(o, "git", "add", "-A")
    sh(o, "git", "commit", "-q", "-m", "base files")
    sh(o, "git", "push", "-q", "origin", "main")
    sh(env.co, "git", "pull", "-q", "--ff-only", "origin", "main")
    head_takes_base(env)


class CapsHost(merge.Host):
    """A real Host whose only seam is `gh`. It serves fixture REST objects for the calls the merge tool makes: the pull request, the check runs of
    its head (with started_at and completed_at), the commit statuses (none), and the head's workflow runs (actions/runs). Any other gh call fails the test."""
    def __init__(self, cwd, checks, runs):
        super().__init__(required=["checks"], base="main", minute=60, pause=lambda s: None, cwd=cwd)
        self.fixture = {"checks": checks, "runs": runs}

    def gh(self, args, cwd=None):
        if args[:1] != ["api"]:
            raise AssertionError(f"unexpected gh call: {args}")
        method, path, params, flags, jq = REST.parse(args[1:])
        m = re.fullmatch(r"repos/(?:\{owner\}/\{repo\}|[^/]+/[^/]+)/(.*)", path)
        rel = m.group(1) if m else path
        if method == "GET" and rel == "pulls/7":
            return 0, REST.one(REST.pull(7, HEAD_SHA, "feat", "main"), jq)
        if method == "GET" and rel == f"commits/{HEAD_SHA}/check-runs":
            rows = [REST.check_run((r["name"], r["bucket"], r["link"]), i, r.get("startedAt"), r.get("completedAt")) for i, r in enumerate(self.fixture["checks"])]
            return 0, REST.listing(rows, "check_runs", params, flags, jq, 100, {"total_count": len(rows)})
        if method == "GET" and rel == f"commits/{HEAD_SHA}/status":
            return 0, REST.listing([], "statuses", params, flags, jq, 100, {"state": "pending", "total_count": 0})  # GitHub's combined state for no statuses
        if method == "GET" and rel == "pulls":  # the open pull list: no other open pull request in these cases
            return 0, REST.listing([], None, params, flags, jq, 100)
        if method == "GET" and rel == "actions/runs":  # the head's runs (Host.runs): the fixture's runs, in REST shape
            return 0, REST.one({"total_count": len(self.fixture["runs"]), "workflow_runs": rest_runs(self.fixture["runs"], params["head_sha"])}, jq)
        raise AssertionError(f"unexpected gh call: {args}")


class JobCapWarning(Env):
    """Case a (the 70% line) and case b (the timeout verdict), through a real Host with fixture gh output."""
    def setUp(self):
        super().setUp()
        push_base(self, {".github/workflows/checks.yml": CHECKS_WORKFLOW})

    def read(self, host, fn):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            result = fn(host)
        return result, out.getvalue()

    def test_a_checks_read_prints_one_line_for_a_job_at_80_percent_and_none_at_50(self):
        host = CapsHost(self.co, [check("checks", "pass", 40), check("scope", "pass", 5)], [run("success")])
        _, out = self.read(host, lambda h: h.checks(7))
        hits = [l for l in out.splitlines() if "job checks:" in l]
        self.assertEqual(len(hits), 1, out)
        self.assertIn(CAP_LINE, hits[0], out)
        self.assertNotIn("job scope", out)

    def test_a_cancel_at_the_full_cap_is_a_timeout_not_a_test_failure(self):
        host = CapsHost(self.co, [check("checks", "cancel", 50)], [run("cancelled")])
        (verdict, why), _ = self.read(host, lambda h: h.head_read(7))
        self.assertEqual(verdict, "red", why)
        self.assertIn(RE_CAP, why)

    def test_a_cancel_sooner_than_the_cap_is_not_a_timeout(self):
        host = CapsHost(self.co, [check("checks", "cancel", 2)], [run("cancelled")])
        (verdict, why), _ = self.read(host, lambda h: h.head_read(7))
        self.assertEqual(verdict, "red", why)
        self.assertNotIn(RE_CAP, why)


LANE_TOUCHED = REPO / ".github" / "workflows" / "lane-touched-tests.yml"


class StampDeadlineFloor(Env):
    """Recovery rule: a deadline under the floor does not stop the merge. The merge waits max(deadlineMinutes, floor)
    and prints one line naming the fix. The floor is the largest job timeout-minutes plus 5, clamped at 360."""
    def test_a_deadline_under_the_largest_cap_plus_five_takes_the_floor_and_names_the_fix(self):
        push_base(self, {".github/stamp.json": merge_stamp_text(54), ".github/workflows/checks.yml": CHECKS_WORKFLOW})
        rc, out, waits = confirmed_wait(self)
        self.assertEqual(rc, 0, out)
        self.assertEqual(set(waits), {55}, out)
        self.assertEqual(self.per_run_count(fix_line(55)), [1, 1], out)  # one line per run: the claim run and the merge run

    def test_a_deadline_at_the_largest_cap_plus_five_takes_itself_and_names_nothing(self):
        push_base(self, {".github/stamp.json": merge_stamp_text(55), ".github/workflows/checks.yml": CHECKS_WORKFLOW})
        rc, out, waits = confirmed_wait(self)
        self.assertEqual(rc, 0, out)
        self.assertEqual(set(waits), {55}, out)
        self.assertNotIn("raise merge.deadlineMinutes", out)

    def test_the_floor_is_the_largest_job_cap_in_any_file_and_ignores_steps_comments_and_strings(self):
        push_base(self, {".github/stamp.json": merge_stamp_text(64), ".github/workflows/checks.yml": TRAPS_WORKFLOW,
                         ".github/workflows/sync.yml": SYNC_WORKFLOW})
        rc, out, waits = confirmed_wait(self)
        self.assertEqual(rc, 0, out)
        self.assertEqual(set(waits), {65}, "the traps (99, 120, 130, step cap 90) must not raise the floor")
        self.assertEqual(self.per_run_count(fix_line(65)), [1, 1], out)  # one line per run: the claim run and the merge run

    def test_a_provisional_sixty_minute_cap_sets_the_floor_at_sixty_five(self):
        push_base(self, {".github/stamp.json": merge_stamp_text(55), ".github/workflows/checks.yml": PROVISIONAL_WORKFLOW})
        rc, out, waits = confirmed_wait(self)
        self.assertEqual(rc, 0, out)
        self.assertEqual(set(waits), {65}, out)
        self.assertEqual(self.per_run_count(fix_line(65)), [1, 1], out)  # one line per run: the claim run and the merge run

    def test_a_repo_with_no_workflow_has_no_floor(self):
        push_base(self, {".github/stamp.json": merge_stamp_text(5)})
        rc, out, waits = confirmed_wait(self)
        self.assertEqual(rc, 0, out)
        self.assertEqual(set(waits), {5}, out)
        self.assertNotIn("raise merge.deadlineMinutes", out)


GITHUB_JOB_LIMIT_MINUTES = 360  # GitHub's per-job maximum: a job with no timeout-minutes ends there (merge.py clamps its floor at this too)


class RepoDeadlineFloor(unittest.TestCase):
    """The repo's own merge.deadlineMinutes against its workflow files. Decision time-limits-end-hangs-only removes every job
    time cap, so each job ends at GitHub's own limit, and the deadline must wait at least that long. Red while a job sets a cap or the
    deadline is below the limit."""
    def test_the_repos_deadline_is_at_least_github_job_limit(self):
        # Named failure: merge.deadlineMinutes is under GitHub's job limit, so a job with no cap outruns the merge tool's wait.
        deadline = json.loads((REPO / ".github" / "stamp.json").read_bytes())["merge"]["deadlineMinutes"]
        self.assertGreaterEqual(deadline, GITHUB_JOB_LIMIT_MINUTES,
                                f"merge.deadlineMinutes is {deadline}; a job with no cap runs to {GITHUB_JOB_LIMIT_MINUTES} minutes, so it must be at least that")


# ------------------------------------------------------------------ CI time caps: guard read, root caps, quoted caps
def captured(fn):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        result = fn()
    return result, out.getvalue()


def cap_workflow(cap_text, job="checks", name=None):
    """A one-job workflow: job `job` with `timeout-minutes: <cap_text>`, named `name` when given, written as the file holds it."""
    named = [f"    name: {name}"] if name else []
    return "\n".join([
        "name: checks", "on: push", "jobs:",
        f"  {job}:", "    runs-on: ubuntu-latest", *named, f"    timeout-minutes: {cap_text}", "    steps:", "      - run: echo ok",
    ]) + "\n"


# Job checks has a literal 50 and job fresh an expression. Only the literal sets the floor, which is 55.
MIXED_WORKFLOW = "\n".join([
    "name: checks", "on: push", "jobs:",
    "  checks:", "    runs-on: ubuntu-latest", "    timeout-minutes: 50", "    steps:", "      - run: echo ok",
    "  fresh:", "    runs-on: ubuntu-latest", "    timeout-minutes: ${{ inputs.cap }}", "    steps:", "      - run: echo ok",
]) + "\n"

# Job checks has an expression cap (unknown) and job scope a literal 10.
EXPR_AND_LITERAL_WORKFLOW = "\n".join([
    "name: checks", "on: push", "jobs:",
    "  checks:", "    runs-on: ubuntu-latest", "    timeout-minutes: ${{ inputs.cap }}", "    steps:", "      - run: echo ok",
    "  scope:", "    runs-on: ubuntu-latest", "    timeout-minutes: 10", "    steps:", "      - run: echo ok",
]) + "\n"


class CapReviewRound1(Env):
    """The guard's read prints nothing (F1), caps come from the repo root (F3), and quoted or
    expression caps are read as the merge tool reads them (F5)."""
    def setUp(self):
        super().setUp()
        push_base(self, {".github/workflows/checks.yml": CHECKS_WORKFLOW})

    def test_f1_head_read_writes_nothing_to_stdout_when_a_job_is_over_seventy_percent(self):
        host = CapsHost(self.co, [check("checks", "pass", 40), check("scope", "pass", 5)], [run("success")])
        (verdict, detail), out = captured(lambda: host.head_read(7))
        self.assertEqual(verdict, "green", detail)
        self.assertEqual(out, "", "head_read is the guard's read and must print nothing")

    def test_f3_a_cancel_at_the_full_cap_is_a_timeout_when_run_from_a_subdirectory(self):
        old = os.getcwd()
        os.chdir(os.path.join(self.co, "docs", "decisions"))
        self.addCleanup(os.chdir, old)
        host = CapsHost(None, [check("checks", "cancel", 50)], [run("cancelled")])
        (verdict, why), _ = captured(lambda: host.head_read(7))
        self.assertEqual(verdict, "red", why)
        self.assertIn(RE_CAP, why)

    def test_f5_a_double_quoted_cap_reads_as_its_number_for_the_warning(self):
        push_base(self, {".github/workflows/checks.yml": cap_workflow('"50"')})
        host = CapsHost(self.co, [check("checks", "pass", 40)], [run("success")])
        _, out = captured(lambda: host.checks(7))
        self.assertIn(CAP_LINE, out)

    def test_f5_a_single_quoted_cap_reads_as_its_number_for_a_timeout(self):
        push_base(self, {".github/workflows/checks.yml": cap_workflow("'50'")})
        host = CapsHost(self.co, [check("checks", "cancel", 50)], [run("cancelled")])
        (verdict, why), _ = captured(lambda: host.head_read(7))
        self.assertEqual(verdict, "red", why)
        self.assertIn(RE_CAP, why)

    def test_f5_an_expression_cap_is_unknown_so_it_gives_no_warning_and_no_timeout(self):
        push_base(self, {".github/workflows/checks.yml": EXPR_AND_LITERAL_WORKFLOW})
        host = CapsHost(self.co, [check("checks", "pass", 40), check("scope", "pass", 9)], [run("success")])
        _, out = captured(lambda: host.checks(7))
        self.assertIn("job scope: 9 of 10 min", out, "the literal cap must still warn: the control proves the path is live")
        self.assertNotIn("job checks", out)
        host = CapsHost(self.co, [check("checks", "cancel", 50)], [run("cancelled")])
        (verdict, why), _ = captured(lambda: host.head_read(7))
        self.assertEqual(verdict, "red", why)
        self.assertNotIn(RE_CAP, why)


def merge_stamp_text(deadline):
    """A base stamp.json as this suite's CONFIG, with the given merge.deadlineMinutes, so a merge can run through it."""
    merge_block = {"method": "merge", "deadlineMinutes": deadline, "afterMerge": [], "deleteBranch": True}
    return json.dumps({**CONFIG, "merge": merge_block}) + "\n"


def confirmed_takes(env):
    """Merge the fixture PR with --confirm. -> (rc, output, the deadline confirm reads for each run, the TTL each lock take is given). The
    deadline is read where confirm receives the config, after the floor, so a floored deadline shows there: the lock no longer carries it, since
    the take holds the fixed LOCK_TTL_SECONDS (decision merge-lock)."""
    takes = []
    take = env.lock.acquire
    def record(base, ttl):
        takes.append(ttl)
        return take(base, ttl)
    env.lock.acquire = record
    try:
        with unittest.mock.patch.object(merge, "confirm", wraps=merge.confirm) as spy:
            rc, out = env.run_merge("7", "--confirm", host=FakeHost(env.co, env.other))
    finally:
        del env.lock.acquire
    deadlines = [call.args[1]["merge"]["deadlineMinutes"] for call in spy.call_args_list]  # confirm(root, cfg, ...): the config is the second argument
    env.assertTrue(deadlines, "confirm was never called, so no deadline was read")
    return rc, out, deadlines, takes


def confirmed_wait(env):
    """Merge the fixture PR with --confirm. -> (rc, output, the floored deadline each confirm run reads). See confirmed_takes."""
    rc, out, deadlines, _takes = confirmed_takes(env)
    return rc, out, deadlines


def fix_line(floor):
    return f"raise merge.deadlineMinutes in .github/stamp.json to at least {floor}"


class CapReviewFloor(Env):
    """Recovery rule: the floor is min(largest cap + 5, 360) (F2), and a quoted or expression cap
    is read as the merge tool reads it when it sets the floor (F5)."""
    def test_f2_a_cap_of_356_takes_the_clamped_floor_of_360_at_a_deadline_of_360(self):
        push_base(self, {".github/stamp.json": merge_stamp_text(360), ".github/workflows/checks.yml": cap_workflow("356")})
        rc, out, waits = confirmed_wait(self)
        self.assertEqual(rc, 0, out)
        self.assertEqual(set(waits), {360}, out)
        self.assertNotIn("raise merge.deadlineMinutes", out)

    def test_f2_a_cap_of_360_takes_the_clamped_floor_of_360_at_a_deadline_of_359(self):
        push_base(self, {".github/stamp.json": merge_stamp_text(359), ".github/workflows/checks.yml": cap_workflow("360")})
        rc, out, waits = confirmed_wait(self)
        self.assertEqual(rc, 0, out)
        self.assertEqual(set(waits), {360}, out)
        self.assertEqual(self.per_run_count(fix_line(360)), [1, 1], out)  # one line per run: the claim run and the merge run

    def test_f5_a_double_quoted_cap_sets_the_floor_like_a_plain_cap(self):
        push_base(self, {".github/stamp.json": merge_stamp_text(54), ".github/workflows/checks.yml": cap_workflow('"50"')})
        rc, out, waits = confirmed_wait(self)
        self.assertEqual(rc, 0, out)
        self.assertEqual(set(waits), {55}, out)
        self.assertEqual(self.per_run_count(fix_line(55)), [1, 1], out)  # one line per run: the claim run and the merge run

    def test_f5_an_expression_cap_sets_no_floor(self):
        push_base(self, {".github/stamp.json": merge_stamp_text(5), ".github/workflows/checks.yml": cap_workflow("${{ inputs.cap }}")})
        rc, out, waits = confirmed_wait(self)
        self.assertEqual(rc, 0, out)
        self.assertEqual(set(waits), {5}, out)
        self.assertNotIn("raise merge.deadlineMinutes", out)

    def test_f5_the_literal_cap_sets_the_floor_beside_an_expression_cap(self):
        push_base(self, {".github/stamp.json": merge_stamp_text(54), ".github/workflows/checks.yml": MIXED_WORKFLOW})
        rc, out, waits = confirmed_wait(self)
        self.assertEqual(rc, 0, out)
        self.assertEqual(set(waits), {55}, out)
        self.assertEqual(self.per_run_count(fix_line(55)), [1, 1], out)  # one line per run: the claim run and the merge run


class DuplicateJobIds(Env):
    """F8: one job id in two workflow files keeps the larger cap, for the floor and for the warning."""
    def test_f8_the_floor_keeps_the_larger_of_two_caps_for_one_job_id(self):
        push_base(self, {".github/stamp.json": merge_stamp_text(104),
                         ".github/workflows/a.yml": cap_workflow("100"),
                         ".github/workflows/b.yml": cap_workflow("10")})
        rc, out, waits = confirmed_wait(self)
        self.assertEqual(rc, 0, out)
        self.assertEqual(set(waits), {105}, out)
        self.assertEqual(self.per_run_count(fix_line(105)), [1, 1], out)  # one line per run: the claim run and the merge run

    def test_f8_the_warning_keeps_the_larger_of_two_caps_for_one_job_id(self):
        push_base(self, {".github/workflows/a.yml": cap_workflow("100"), ".github/workflows/b.yml": cap_workflow("10")})
        host = CapsHost(self.co, [check("checks", "pass", 60)], [run("success")])
        _, out = captured(lambda: host.checks(7))
        self.assertNotIn("job checks", out, "60 of 100 is under 70 percent: the smaller cap of 10 must not be the one kept")


class NestedCheckout(Env):
    """F9: a folder holding .git ends the search for workflows. A nested checkout with none reads none, not the parent's."""
    def setUp(self):
        super().setUp()
        push_base(self, {".github/workflows/checks.yml": CHECKS_WORKFLOW})

    def test_f9_a_nested_checkout_with_no_workflows_reads_no_cap_from_the_parent(self):
        nested = os.path.join(self.co, "nested")
        os.makedirs(nested)
        sh(nested, "git", "init", "-q")
        host = CapsHost(nested, [check("checks", "cancel", 50)], [run("cancelled")])
        (verdict, why), _ = captured(lambda: host.head_read(7))
        self.assertEqual(verdict, "red", why)
        self.assertNotIn(RE_CAP, why)


MAIN_WORKFLOW = "\n".join([
    "name: checks", "on: push", "jobs:",
    "  checks:", "    runs-on: ubuntu-latest", "    timeout-minutes: 50", "    steps:", "      - run: echo ok",
    "  scope:", "    runs-on: ubuntu-latest", "    timeout-minutes: 10", "    steps:", "      - run: echo ok",
    "  checks-macos:", "    runs-on: macos-latest", "    timeout-minutes: 30", "    steps:", "      - run: echo ok",
]) + "\n"


def ago(hours):
    """The UTC instant `hours` before the FakeHost clock, as GitHub gives a run's created_at."""
    return (datetime.fromtimestamp(FAKE_NOW, timezone.utc) - timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")


def main_run(id_, conclusion, status="completed", name="checks", event="push", path=".github/workflows/checks.yml", sha=None, run_attempt=1, message=None, created_at=None):
    """One run on main, as `GET actions/runs` lists it. Its head is `sha`, or a sha of its own id. A re-run keeps its id, at `run_attempt` 2 or more.
    `created_at` defaults to a day before the FakeHost clock.
    `message` is the head commit's message, as GitHub gives it in `head_commit` and `display_title`: a merge commit names its pull request in it."""
    run = {"id": id_, "name": name, "path": path, "event": event, "status": status, "conclusion": conclusion if status == "completed" else None,
           "head_sha": sha or f"{id_:040x}", "html_url": f"https://github.com/o/r/actions/runs/{id_}", "run_attempt": run_attempt}
    run["created_at"] = created_at or ago(24)
    if message is not None:
        run["display_title"], run["head_commit"] = message.splitlines()[0], {"message": message}
    return run


def main_job(name, conclusion, minutes=1):
    """One completed job of a main run, as `GET actions/runs/<id>/jobs` lists it: it ran from START for `minutes`."""
    return {"name": name, "status": "completed", "conclusion": conclusion, "started_at": at(0), "completed_at": at(minutes),
            "html_url": f"https://github.com/o/r/actions/runs/1/job/{len(name)}"}


class PinnedMismatchStopsMain(Env):
    """c189 part 1: main() itself refuses a pinned list that disagrees with protection, before any lock is taken."""
    def test_main_refuses_before_taking_the_lock(self):
        fake = self.host
        def refuse():
            raise merge.Stop("merge.requiredChecks pins gates, but the branch protection of main requires checks.")
        fake.refuse_pinned_mismatch = refuse
        with unittest.mock.patch.object(merge, "Host", lambda **kw: fake):
            out_buf, err = io.StringIO(), io.StringIO()
            cwd = os.getcwd()
            os.chdir(self.co)
            try:
                with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err):
                    rc = merge.main(["7", "--confirm"], lock=self.lock)
            finally:
                os.chdir(cwd)
        self.assertEqual(rc, 1, out_buf.getvalue() + err.getvalue())
        self.assertIn("pins gates", err.getvalue())
        self.assertFalse(self.lock_ref())

def github_read(args, rules, contexts, read_error=None):
    """-> (code, output) of one `gh api` read of main's rules and classic protection, as GitHub answers it. `rules` is main's effective rules, []
    when no ruleset applies: the rules/branches/main read gives them, a page at a time. `contexts` is the classic required checks, None for no
    classic protection (a 404). `read_error`, when set, is the (code, output) that fails every ruleset read. Any other call fails the case."""
    rel = args[1].split("/", 3)[-1]  # repos/{owner}/{repo}/<rel>
    jq = args[args.index("--jq") + 1] if "--jq" in args else None
    if rel == "branches/main/protection/required_status_checks":
        if contexts is None:
            return 1, rest_err(404, "Branch not protected")
        return 0, REST.one({"contexts": contexts}, jq)
    if rel == "rules/branches/main" and read_error:
        return read_error
    if rel == "rules/branches/main":  # a list read: the page asked for, 30 rules to a page unless per_page asks for more
        _method, _path, params, flags, _jq = REST.parse(args[1:])
        return 0, REST.listing(rules, None, params, flags, jq, 100)
    raise AssertionError("unexpected gh call: " + " ".join(args))


class ProtectionHost(merge.Host):
    """Host whose reads of main answer as GitHub does with no ruleset (see github_read): `contexts` (a list) is the classic required checks,
    None for no classic protection (a 404). No other gh call is answered."""
    def __init__(self, required, contexts):
        super().__init__(required=required, base="main", pause=lambda s: None)
        self.contexts = contexts

    def gh(self, args, cwd=None):
        return github_read(args, [], self.contexts)

class MergeChecksFromProtection(unittest.TestCase):
    """c189 part 1: main's own stamp.json pins no required check (merge.requiredChecks "none"), and a pinned list that disagrees with a non-empty branch protection is refused."""
    def test_main_config_pins_required_checks_to_first_proof(self):
        """Ruling own-merge-on-lint-pass: a PR whose lane lint passed merges without waiting for its own CI run. The repo has CI on
        its base, so its local confirm needs a proof of the head: main's stamp pins requiredChecks "first-proof" (decision merge-needs-current-base)."""
        with open(os.path.join(HERE, "..", ".github", "stamp.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["merge"]["requiredChecks"], "first-proof", 'main\'s stamp must pin requiredChecks "first-proof" (decision merge-needs-current-base)')

    def test_a_pinned_list_that_disagrees_with_protection_is_refused_naming_both_sets(self):  # #746: pinned gates*, protection held checks*
        host = ProtectionHost(["gates", "gates-guard"], ["checks", "checks-guard"])
        with self.assertRaises(merge.Stop) as cm:
            host.refuse_pinned_mismatch()
        for name in ("gates", "gates-guard", "checks", "checks-guard"):
            self.assertIn(name, str(cm.exception))

    def test_a_pinned_list_equal_to_protection_passes_in_any_order(self):
        ProtectionHost(["b", "a"], ["a", "b"]).refuse_pinned_mismatch()

    def test_an_empty_protection_leaves_the_pinned_list_alone(self):
        ProtectionHost(["a"], []).refuse_pinned_mismatch()

    def test_an_unreadable_protection_says_so_and_keeps_the_pinned_list(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            ProtectionHost(["a"], None).refuse_pinned_mismatch()
        self.assertIn("pinned", out.getvalue())

    def test_protection_mode_reads_nothing_extra(self):
        host = ProtectionHost("protection", ["x"])
        host.gh = lambda *a, **k: self.fail("a gh read was made")
        host.refuse_pinned_mismatch()

REQUIRED_RULE = {"type": "required_status_checks", "parameters": {"required_status_checks": [{"context": REQUIRED_CHECK}]}}
NO_CHECK_RULES = [{"type": "deletion"}, {"type": "non_fast_forward"}]  # the blocks ruling r adds that name no check

class RulesHost(merge.Host):
    """Host whose reads of main answer as GitHub does. `rules` is main's effective rules, [] when no ruleset applies: the rules/branches/main
    read gives them. `contexts` is the classic required checks,
    None for no classic protection (a 404). `read_error`, when set, is the (code, output) that fails every ruleset read. Any other gh call fails the case."""
    def __init__(self, rules, contexts, read_error=None):
        super().__init__(required="protection", base="main", pause=lambda s: None)
        self.rules, self.contexts, self.read_error = rules, contexts, read_error

    def gh(self, args, cwd=None):
        return github_read(args, self.rules, self.contexts, self.read_error)

class RulesetFirst(unittest.TestCase):
    """The merge tool reads main's ruleset first and the classic protection second. A repo whose ruleset holds the required checks and that
    has no classic protection must still merge, so the names come from the ruleset. The ruleset's one check is the rollup, all-jobs-passed (decision `main-branch-protection`)."""

    def read(self, call):
        try:
            return call()
        except merge.Stop as e:
            self.fail("the merge tool stopped on main's required checks: %s" % e)

    def test_a_ruleset_alone_names_the_required_check(self):
        host = RulesHost([REQUIRED_RULE, *NO_CHECK_RULES], contexts=None)
        self.assertEqual(self.read(host.protection_names), [REQUIRED_CHECK],
                         "a ruleset that requires the rollup, with no classic protection, names the rollup")

    def test_a_ruleset_alone_does_not_stop_the_merge(self):
        host = RulesHost([REQUIRED_RULE, *NO_CHECK_RULES], contexts=None)
        self.assertEqual(self.read(host.required_names), [REQUIRED_CHECK],
                         "the wait has names to wait for: a repo with a ruleset and no classic protection merges")

    def test_the_ruleset_is_read_before_the_classic_protection(self):
        host = RulesHost([REQUIRED_RULE], contexts=["checks"])
        self.assertEqual(self.read(host.protection_names), [REQUIRED_CHECK],
                         "the ruleset's names come first, so the classic list does not name the checks here")

    def test_a_ruleset_without_a_check_rule_hands_the_names_to_the_classic_protection(self):
        host = RulesHost(NO_CHECK_RULES, contexts=["checks"])
        self.assertEqual(self.read(host.protection_names), ["checks"],
                         "a ruleset with no status-check rule leaves the names to the classic protection")

    def test_no_ruleset_and_no_classic_protection_names_nothing(self):
        host = RulesHost([], contexts=None)
        self.assertIsNone(self.read(host.protection_names), "no ruleset and no classic protection name no check")

    def test_every_context_the_ruleset_requires_is_named(self):
        two = {"type": "required_status_checks", "parameters": {"required_status_checks": [{"context": REQUIRED_CHECK}, {"context": "extra-check"}]}}
        host = RulesHost([two], contexts=None)
        self.assertEqual(self.read(host.protection_names), [REQUIRED_CHECK, "extra-check"],
                         "the wait names every check the ruleset requires, not only the first")

    def test_a_check_rule_on_page_two_of_the_rules_read_is_named(self):
        # GitHub gives 30 rules to a page by default, so the check rule (the 31st) is on page 2 and only a read that asks for it holds it
        two = {"type": "required_status_checks", "parameters": {"required_status_checks": [{"context": REQUIRED_CHECK}, {"context": "extra-check"}]}}
        rules = [NO_CHECK_RULES[i % 2] for i in range(30)] + [two]
        self.assertEqual(rules.index(two), 30, "the scope: the check rule is past the first page of 30")
        host = RulesHost(rules, contexts=None)
        self.assertEqual(self.read(host.protection_names), [REQUIRED_CHECK, "extra-check"],
                         "the check rule on page 2 names nothing: the rules read stops at page 1")

    def test_a_failed_ruleset_read_stops_and_does_not_fall_back_to_the_classic_list(self):
        host = RulesHost([], contexts=["checks"], read_error=(1, rest_err(403, "Resource not accessible by integration")))
        try:
            names = host.protection_names()
        except merge.Stop:
            return
        self.fail("a failed ruleset read must stop the merge, not fall back to the classic list (got %r)" % (names,))

    def test_an_http_404_on_the_ruleset_read_stops_the_merge(self):
        host = RulesHost([], contexts=["checks"], read_error=(1, rest_err(404, "Not Found")))
        reads = []
        answer = host.gh
        host.gh = lambda args, cwd=None: (reads.append(args[1]), answer(args, cwd))[1]  # the scope: the routes the merge reads
        stopped, names = False, None
        try:
            names = host.protection_names()
        except merge.Stop:
            stopped = True
        self.assertTrue(any(r.endswith("/rules/branches/main") for r in reads), "the merge must read main's ruleset before the classic list")
        self.assertTrue(stopped, "a 404 on the ruleset read reads as no ruleset, so the classic list answered for it (got %r): the merge must stop" % (names,))

class RulesReadNetwork(unittest.TestCase):
    """A network error on the rules read is a NetStop: Host.gh raises it once its retries fail. The rules read must keep it a NetStop. A plain Stop
    is read by the pinned-list check as an unreadable protection, so the run would go on where a network error must stop it."""

    def host(self):
        return merge.Host(required=["checks"], base="main", pause=lambda s: None)

    def net_down(self):
        """Every gh call fails with a network text, as a dropped connection does."""
        return unittest.mock.patch.object(merge, "sh", lambda argv, cwd=None, stdout_only=False, **_: (1, NET_DEADLINE))

    def test_a_network_error_on_the_rules_read_is_a_net_stop_out_of_protection_names(self):
        with self.net_down():
            try:
                names = self.host().protection_names()
            except merge.NetStop:
                return
            except merge.Stop as e:
                self.fail("a network error on the rules read stopped as a plain Stop, not a NetStop: %s" % e)
        self.fail("a network error on the rules read named %r instead of stopping" % (names,))

    def test_a_network_error_on_the_rules_read_is_a_net_stop_out_of_the_pinned_check(self):
        with self.net_down(), contextlib.redirect_stdout(io.StringIO()):
            try:
                self.host().refuse_pinned_mismatch()
            except merge.NetStop:
                return
            except merge.Stop as e:
                self.fail("a network error on the rules read stopped the pinned check as a plain Stop: %s" % e)
        self.fail("a network error on the rules read let the pinned check go on as an unreadable protection, not a stop")

@unittest.skipIf(os.name == "nt", "a Windows process gets no SIGTERM handler run")
class SignalReleasesLock(Env):
    """c189 part 3: a run stopped by SIGTERM, SIGHUP or SIGINT releases the merge lock and removes its temporary tree (#746 left one live for 2.7 h).
    A launched run is the same child under merge/launch.py, the process a signal to a real run reaches first."""
    def start_run(self, launched):
        if not launched:
            return subprocess.Popen([sys.executable, __file__, "--sigchild", self.co], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.launch_tmp = os.path.join(self.t, "launch-tmp")  # the TMPDIR of the launched run: its merge-wt folders show here
        os.makedirs(self.launch_tmp)
        tree = os.path.join(self.t, "launch-tree")
        os.makedirs(os.path.join(tree, "merge"))
        # The tree's merge.py execs this file's --sigchild child, so the launcher's child runs the real lock path and only the Host is faked.
        put(os.path.join(tree, "merge", "merge.py"), "import os, sys\nos.execv(sys.executable, [sys.executable, %r, '--sigchild', %r])\n" % (os.path.abspath(__file__), self.co))
        env = {**os.environ, "TMPDIR": self.launch_tmp}
        return subprocess.Popen([sys.executable, os.path.join(HERE, "launch.py"), tree, "--dev"], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                text=True, start_new_session=True)

    def launch_trees(self):
        """The merge-wt folders this run left in its TMPDIR."""
        return [n for n in os.listdir(self.launch_tmp) if n.startswith("merge-wt-")]

    def stop_with(self, sig, launched=False):
        child = self.start_run(launched)
        try:
            for line in child.stdout:  # merge's own lines come first
                if line.strip() == "READY":
                    break
            else:
                self.fail("the run never reached the wait: " + child.stderr.read())
            self.assertTrue(self.lock_ref())
            if launched:
                self.assertEqual(len(self.launch_trees()), 1, "scope: one merge-wt folder must exist while the run is up, got %r" % self.launch_trees())
            child.send_signal(sig)
            child.wait(timeout=60)
        finally:
            if child.poll() is None:
                if launched:
                    stop_group(child)  # the launcher leads its own group: the child it execs is in that group
                else:
                    child.kill(); child.wait()
        err = child.stderr.read()
        child.stdout.close(); child.stderr.close()
        self.assertNotEqual(child.returncode, 0)
        self.assertFalse(self.lock_ref(), "%s did not release the merge lock:\n%s" % (sig.name, err))
        if launched:
            self.assertEqual(self.launch_trees(), [], "%s did not remove the merge-wt tree of the run" % sig.name)
            self.assertEqual(self.worktrees(), 1, "%s left a worktree registered in the checkout" % sig.name)

    def test_sigterm_releases_the_lock(self):
        self.stop_with(signal.SIGTERM)

    def test_sigint_releases_the_lock(self):  # a control: Python's own KeyboardInterrupt already unwinds the finally; only SIGTERM needs the handler
        self.stop_with(signal.SIGINT)

    def test_sigterm_to_the_launcher_releases_the_lock_and_tree(self):  # a control: TERM is handled, so the run's finally removes the tree too
        self.stop_with(signal.SIGTERM, launched=True)

    def test_sighup_to_the_launcher_releases_the_lock_and_tree(self):
        self.stop_with(signal.SIGHUP, launched=True)


# Open pull requests and check runs, as the reads of a head script them (PullsHost). Another ready pull request's CI holds no merge.
BATCH_LINK = "https://github.com/o/r/actions/runs/88"
OWN_SHA, OTHER_SHA = "a" * 40, "b" * 40
# Containment: a head that holds another head (compare status ahead or identical).
N63_SHA = "476f456c" + "0" * 32  # head of #63, the pull request that merges
P65_SHA = "b8416ca" + "1" * 33  # head of #65, which holds N63_SHA
Q66_SHA = "c0ffee0" + "2" * 33  # head of #66, which does not hold N63_SHA

def batch_pull(number, sha, base="main", draft=False, created_at="2026-10-01T00:00:00Z", head_ref=None, body=None):
    """An open pull request as `pages("pulls")` lists it, with the fields the pulls read takes and created_at, which the review list reads.
    head_ref names the head branch; the default is feat<number>. body, when given, is the pull request's body (a batch's freeze block)."""
    d = {"number": number, "draft": draft, "created_at": created_at, "base": {"ref": base}, "head": {"ref": head_ref or "feat%d" % number, "sha": sha}}
    if body is not None:
        d["body"] = body
    return d

def pr_file(name, previous=None, status="modified", additions=0):
    """One changed file of a pull request, as `pulls/<n>/files` lists it. `previous` is the old name of a rename: GitHub gives it only then.
    `additions` is the lines the file adds; a file with only removed lines has 0."""
    d = {"filename": name, "status": status, "additions": additions}
    if previous is not None:
        d["previous_filename"] = previous
    return d

def batch_run(name, status="in_progress", conclusion=None):
    """A check run of a head as `pages("commits/<sha>/check-runs")` lists it. Pending unless its status is completed."""
    return {"name": name, "status": status, "conclusion": conclusion, "details_url": BATCH_LINK, "started_at": None, "completed_at": None}

class PullsHost(merge.Host):
    """A real Host whose reads are scripted at `pages`, the one seam: the open pull list, the check runs and statuses of each head, and the
    repo-wide issue comments. `list_calls` keeps (path, fields) of every list read, in order. Any other read is a failed case.
    `count_gh` runs the real Host.pages and Host.api over a scripted `gh` instead, which answers each REST route with the shape `gh api` gives
    and keeps the route of every call in `gh_calls`: the cost of one read, counted at the one seam every call goes through.
    `gh` also answers `pulls/<n>` from the open list, and the compare read of two heads: `compares` maps (base sha, head sha) to the status
    GitHub would answer. A pair not listed is "diverged", so unrelated heads never contain each other. The base branch's read,
    `compare/<base>...<head>`, is keyed ("main", head sha) in the same map. `compare_error` answers every compare read;
    `base_compare_error` answers only the base branch's read. `files` are the changed files of the pull requests (`pulls/<n>/files`, one page
    per 100), and `files_error` fails that read. `changed_files` is the count `pulls/<n>` reports (None: the length of `files`). `repo` is the
    OWNER/NAME the host names its repo by (Host.repo): the header of a `--reviewed --root` block reads it. `commits` maps a commit sha to its
    parent shas: `gh` answers `commits/<sha>` with them, and a sha not listed is a 404, as GitHub answers an unknown commit. `trees` maps a
    commit sha to its tree sha, which the same answer names under commit.tree.sha. `bodies` maps a pull request number to its body, as `pulls/<n>`
    and the open list give it (a replacement names its source pull request in that body)."""
    def __init__(self, pulls, check_rows, pulls_error=None, required=("checks",), workflow_runs=None, ignore=None, compares=None, compare_error=None,
                 base_compare_error=None, comments=(), comments_error=None, count_gh=False, files=None, files_error=None, changed_files=None, repo=None,
                 commits=None, trees=None, bodies=None, per_issue=None, per_issue_error=None, events=None, filter_since=False):
        super().__init__(list(required), base="main", minute=60, pause=lambda s: None, ignore=ignore, repo=repo)
        self.bodies = dict(bodies or {})  # pull request number -> its body
        self.per_issue = {int(k): list(v) for k, v in (per_issue or {}).items()}  # issue number -> its comments, served by issues/<n>/comments in the order given
        self.per_issue_error = {int(k): v for k, v in (per_issue_error or {}).items()}  # issue number -> the message of a failed read of its comments
        self.events = None if events is None else {int(k): list(v) for k, v in events.items()}  # issue number -> its events; None: the events read is unscripted
        self.filter_since = filter_since  # True: the repo-wide read answers only the comments updated at or after its `since`, as GitHub does
        self.pulls = [{**d, "body": self.bodies[d["number"]]} if d["number"] in self.bodies else d for d in pulls]
        self.check_rows, self.pulls_error = check_rows, pulls_error
        self.comments, self.comments_error = list(comments), comments_error  # the repo-wide issue comments, oldest first
        self.files = list(files) if files is not None else [pr_file("README.md")]  # the changed files of every pull request, as `pulls/<n>/files` lists them
        self.files_error = files_error  # the (code, output) text of a failed files read
        self.changed_files = changed_files  # the changed_files count of `pulls/<n>`; None is the length of files
        self.workflow_runs = workflow_runs or {}  # sha -> the workflow runs `GET actions/runs?head_sha=<sha>` answers (gh run-list shape, see rest_runs)
        self.run_reads = []  # the head sha of each `actions/runs` read this host answers, in order: the runs reads of a head
        self.compares, self.compare_error, self.base_compare_error = compares or {}, compare_error, base_compare_error  # the (code, output) of a failed read
        self.reads = []
        self.list_calls = []
        self.count_gh, self.gh_calls = count_gh, []
        if count_gh:  # the branch protection names the required checks, as a real repo does
            self.required, self.protection = "protection", list(required)
        self.compare_reads = []  # (first operand, second operand) of each compare read
        self.commit_reads = []  # the sha of each commits/<sha> read, in order
        self.commits = dict(commits or {})  # sha -> its parent shas, the commit read's answer
        self.trees = dict(trees or {})  # sha -> its tree sha, which the same answer names under commit.tree.sha
        self.rules = []  # main's effective rules, as rules/branches/main answers them: [] when no ruleset applies

    def gh(self, args, cwd=None):
        if args[:1] == ["api"] and re.fullmatch(r"repos/[^/]+/[^/]+/actions/runs", args[1]):  # a head's runs (Host.runs): answered and kept in run_reads, not in gh_calls (the cost pins count the other reads)
            return 0, self.answer("actions/runs", args[1:])
        if self.count_gh and args[0] == "api":
            rel = args[1].split("/", 3)[-1]  # repos/{owner}/{repo}/<rel>
            self.gh_calls.append(rel)
            if self.files_error and re.fullmatch(r"pulls/\d+/files", rel):
                return 1, self.files_error
            m = re.fullmatch(r"pulls/(\d+)", rel)
            if m:
                return self.pull_reply(int(m.group(1)))
            return 0, self.answer(rel, args[1:])
        route = args[1] if args[:1] == ["api"] else ""
        m = re.search(r"/pulls/(\d+)$", route)
        if m:
            return self.pull_reply(int(m.group(1)))
        m = re.search(r"/compare/([^/]+)\.\.\.([^/]+)$", route)
        if m:
            self.compare_reads.append(m.groups())
            is_base = re.fullmatch(r"[0-9a-f]{40}", m.group(1)) is None  # compare/<base branch>...<head>: the base read
            if self.compare_error or (is_base and self.base_compare_error):
                return self.compare_error or self.base_compare_error
            return 0, json.dumps({"status": self.compares.get(m.groups(), "diverged")})
        m = re.search(r"/commits/([0-9a-f]{40})$", route)
        if m:
            sha = m.group(1)
            self.commit_reads.append(sha)
            if sha not in self.commits:
                return 1, "gh: Not Found (HTTP 404)"
            answer = {"sha": sha, "parents": [{"sha": p} for p in self.commits[sha]]}
            if sha in self.trees:
                answer["commit"] = {"tree": {"sha": self.trees[sha]}}
            return 0, json.dumps(answer)
        raise AssertionError("unexpected gh call: " + " ".join(args))

    def pull_reply(self, n):
        """-> (code, output) of `pulls/<n>`: the open pull request n, as the REST read gives it."""
        found = [d for d in self.pulls if d["number"] == n]
        if not found:
            return 1, "gh: Not Found (HTTP 404)"
        count = len(self.files) if self.changed_files is None else self.changed_files
        return 0, json.dumps({**found[0], "state": "open", "merged": False, "mergeable": True, "mergeable_state": "clean", "body": self.bodies.get(n, ""),
                              "changed_files": count})

    def files_reply(self, rel, params, flags):
        """`pulls/<n>/files`: the page asked for, 100 to a page (REST.listing). Under -i, a Link header with rel="next" while pages follow, as gh
        prints it. The header's URL is never followed: a reader asks for each page by number."""
        text = REST.listing(self.files, None, params, flags, None, 100)
        size = max(1, min(int(params.get("per_page", 30)), 100))
        page, last = int(params.get("page", 1)), max(1, -(-len(self.files) // size))
        if "include" not in flags or "paginate" in flags or page >= last:
            return text
        link = '<https://api.github.com/repos/{owner}/{repo}/%s?page=%d>; rel="next"' % (rel, page + 1)
        return "HTTP/1.1 200 OK\nLink: %s\n\n%s" % (link, text)

    def answer(self, rel, argv):
        """The reply of one REST route for the request's own flags, as the fake gh gives it (REST.listing): the page asked for, or with
        --paginate every page in the --slurp shape. The protection answers its --jq value. A list read that asks for a page gets that page."""
        _method, _path, params, flags, _jq = REST.parse(argv)
        m = re.fullmatch(r"commits/([^/]+)/(check-runs|status)", rel)
        if rel == "actions/runs":  # a head's runs (Host.runs): the runs its sha holds, one reply, and the read is kept per head in run_reads
            self.run_reads.append(params["head_sha"])
            runs = self.workflow_runs.get(params["head_sha"], [])
            return json.dumps({"total_count": len(runs), "workflow_runs": rest_runs(runs, params["head_sha"])})
        if rel == "pulls":
            return REST.listing(self.pulls, None, params, flags, None, 100)
        if re.fullmatch(r"pulls/\d+/files", rel):
            return self.files_reply(rel, params, flags)
        if rel == "issues/comments":
            return REST.listing(self.comments, None, params, flags, None, 100)
        if rel == f"rules/branches/{self.base}":
            return json.dumps(self.rules)
        if rel == f"branches/{self.base}/protection/required_status_checks":
            return json.dumps(self.protection)
        if m and m.group(2) == "check-runs":
            return REST.listing(self.check_rows.get(m.group(1), []), "check_runs", params, flags, None, 100)
        if m:
            return REST.listing([], "statuses", params, flags, None, 100)
        raise AssertionError("unexpected route: " + rel)

    def pages(self, rel, key=None, fields=None):
        if self.count_gh:
            return merge.Host.pages(self, rel, key, fields)
        self.reads.append(rel)
        self.list_calls.append((rel, dict(fields or {})))
        if rel == "pulls":
            if self.pulls_error:
                raise merge.Stop(self.pulls_error)
            return self.pulls
        m = re.fullmatch(r"issues/(\d+)/comments", rel)
        if m:  # one issue's comments, as a read of that issue gives them (the source a replacement names is read this way when the repo-wide list lacks it)
            if int(m.group(1)) in self.per_issue_error:
                raise merge.Stop(self.per_issue_error[int(m.group(1))])
            return self.per_issue.get(int(m.group(1)), [])
        if rel == "issues/comments":
            if self.comments_error:
                raise merge.Stop(self.comments_error)
            since = (fields or {}).get("since", "")
            return [c for c in self.comments if c["updated_at"] >= since] if self.filter_since else self.comments
        m = re.fullmatch(r"issues/(\d+)/events", rel)
        if m and self.events is not None:
            return self.events.get(int(m.group(1)), [])
        m = re.fullmatch(r"commits/([^/]+)/check-runs", rel)
        if m:
            return self.check_rows.get(m.group(1), [])
        if re.fullmatch(r"commits/[^/]+/status", rel):
            return []
        if re.fullmatch(r"pulls/\d+/files", rel):
            if self.files_error:
                raise merge.Stop(self.files_error)
            return self.files
        raise AssertionError("unexpected read: " + rel)

class OtherPrHoldsNoHead(unittest.TestCase):
    """head_read judges the settled head alone. Another ready pull request's running CI holds no merge, and no read of the open pull
    requests is made for it."""

    def other_pr_busy_host(self):
        """Own head green; pull request 2 on main, ready, with its check still running."""
        host = PullsHost([batch_pull(1, OWN_SHA), batch_pull(2, OTHER_SHA)],
                         {OWN_SHA: [batch_run("checks", "completed", "success")], OTHER_SHA: [batch_run("checks")]})
        self.assertEqual(host.check_state(2, OTHER_SHA, "checks"), "pending", "precondition: pull request 2's check is running")
        return host

    def test_head_read_is_green_while_another_ready_pr_runs_ci(self):
        verdict, detail = self.other_pr_busy_host().head_read(1)
        self.assertEqual(verdict, "green", "another ready pull request's running CI held the settled head: %s" % detail)

    def test_head_read_reads_no_open_pull_request_list(self):
        host = self.other_pr_busy_host()
        host.head_read(1)
        self.assertNotIn("pulls", host.reads, "head_read read the open pull requests for another ready pull request's CI")

    def test_host_has_no_other_pr_brake(self):
        for name in ("batch_brake", "batch_running", "busy_parts"):
            with self.subTest(name=name):
                self.assertFalse(hasattr(merge.Host, name), "merge.Host still has %s, the read of another ready pull request's CI" % name)


class LoneLaneConfirm(Env):
    """A confirm of a lone lane, with no other ready pull request on its base, merges. The other-PR confirm cases are in GhHalf."""

    def test_confirm_proceeds_when_no_other_pr_blocks(self):
        rc, out = self.run_merge("1", "--confirm")
        self.assertEqual(rc, 0, out)
        self.assertTrue(getattr(self.host, "merged", False))

class ExpressPath(ScopedRepo, Env):
    """confirm with a bare --express: a prose-only pull request whose body names a ruling in the store (origin/roadmap's rulings) goes on
    to the merge. Every other case refuses before anything is pushed."""

    RULINGS = ("r55", "timer-allowed-when-cheaper")  # the real ids; the second has the hyphens the id pattern allows
    FLAG_ARGV = ("7", "--confirm", "--express")
    FAIL_PRELUDE = 'for n in code mods; do echo "$n=false" >> "$GITHUB_OUTPUT"; done; exit 3\n'  # for stub_scope: prints two flags off, then fails
    SILENT_PRELUDE = "exit 0\n"  # for stub_scope: exits 0 and writes no flag
    JOB_FLAGS_OFF = ('checks_windows checks_windows_merge checks_windows_rest checks_windows_sweep checks_macos shell_macos '
                     'pointer_windows checks_guard code mods guard sweep shoot')  # the script's JOBS and suite names, minus the lint flags
    ALL_OFF_PRELUDE = ('for n in %s %s %s; do echo "$n=false" >> "$GITHUB_OUTPUT"; done; exit 0\n'
                       % (JOB_FLAGS_OFF, scope_line("LINTS"), scope_line("DOCS")))  # for stub_scope: every flag off, the lint and doc flags too, exits 0
    NO_LINT_PRELUDE = ('for n in %s %s; do echo "$n=false" >> "$GITHUB_OUTPUT"; done; exit 0\n'
                       % (JOB_FLAGS_OFF, scope_line("DOCS")))  # for stub_scope: every job, suite and doc flag off, no lint flag written, exits 0

    def setUp(self):
        super().setUp()
        self.scoped()  # the real ci-scope.sh and landed-dirs.txt on main; feat holds main's tip, plus its own pending record only

    def store(self, ids):
        """origin/roadmap holds rulings/<id>.json for each id. The branch is made after co's clone, so a read that does not fetch it sees no entry."""
        self.on("roadmap", {f"roadmap/rulings/{i}.json": json.dumps({"id": i}) + "\n" for i in ids}, start="main")

    def stub_scope(self, prelude, branch="feat", drop=None):
        """ci-scope.sh is main's, with `prelude` put in after its shebang line, committed to `branch`. Without `drop` it only inserts: the
        silent-undo check reads no removed line. `drop` names one `NAME="..."` line of the script to remove as well (asserted: exactly one).
        On main, feat then merges it: the classifier runs origin/main's copy, and a head that touches the
        script turns every flag on through main's own arm, so the head must not diff the script against main."""
        with open(SCOPE_SCRIPT, encoding="utf-8") as f:
            first, rest = f.read().split("\n", 1)
        if drop:
            lines = rest.split("\n")
            kept = [ln for ln in lines if not ln.startswith(f'{drop}="')]
            self.assertEqual(len(lines) - len(kept), 1, f"ci-scope.sh has no single {drop}= line to drop")
            rest = "\n".join(kept)
        self.on(branch, {".github/scripts/ci-scope.sh": first + "\n" + prelude + rest})
        if branch == "main":
            o = self.other
            sh(o, "git", "checkout", "-q", "-B", "feat", "origin/feat"); sh(o, "git", "merge", "-q", "--no-edit", "main"); sh(o, "git", "push", "-q", "origin", "feat")

    def stub_flags_prelude(self, on=(), doc_on=()):
        """A stub ci-scope.sh body for stub_scope: every job, suite, lint and doc flag the script names, off (the names come from the
        script's own lines, so they cannot drift), then `true` for each name in `on` and `doc_on`, written last so it wins. A name the
        script does not yet name is written too, so the stub stands in for the script the express reader reads."""
        off = " ".join([self.JOB_FLAGS_OFF, scope_line("LINTS"), scope_line("DOCS")])
        lines = ['for n in %s; do echo "$n=false" >> "$GITHUB_OUTPUT"; done' % off]
        if on or doc_on:
            lines.append('for n in %s; do echo "$n=true" >> "$GITHUB_OUTPUT"; done' % " ".join(list(on) + list(doc_on)))
        return "\n".join(lines) + "\nexit 0\n"

    def assert_doc_flags_on(self, *names):
        """The scope assert, before a doc case relies on it (P7): the real ci-scope.sh writes each named doc flag as true, and turns on
        no job and no suite for the fixture's feat."""
        rc, flags = self.scope_run()
        self.assertEqual(rc, 0, "the real ci-scope.sh exits %d on the fixture's feat" % rc)
        for n in names:
            self.assertIn(n, flags, "the real ci-scope.sh writes no %s line for the fixture: %r" % (n, flags))
            self.assertEqual(flags[n], "true", "the real ci-scope.sh sets %s off for the fixture: %r" % (n, flags))
        self.assertEqual(self.turned_on(flags), [], "the fixture is not prose-only: the real ci-scope.sh turns on %r" % self.turned_on(flags))

    def test_scope_run_finds_bash_through_resolve_program(self):
        """A bare `bash` on a Windows runner is the WSL stub in System32, which exits 1 on any script (decision
        bare-bash-on-windows-can-resolve-to-the-wsl-stub): scope_run runs the program merge.resolve_program returns for bash, as the merge tool does."""
        argvs = []
        def fake_run(argv, *a, **k):
            argvs.append(list(argv))
            return subprocess.CompletedProcess(argv, 0, "", "")
        with unittest.mock.patch.object(merge, "resolve_program", lambda name, env=None: "/resolved/" + name), \
             unittest.mock.patch.object(subprocess, "run", fake_run):
            self.scope_run()
        self.assertEqual(argvs[-1][0], "/resolved/bash", "scope_run did not run the program merge.resolve_program found for bash")
        self.assertTrue(argvs[-1][1].endswith("ci-scope.sh"), argvs[-1])

    def assert_prose_only(self):
        rc, flags = self.scope_run()
        self.assertEqual(rc, 0, "the real ci-scope.sh exits %d on the fixture's feat" % rc)
        self.assertTrue(flags, "the real ci-scope.sh wrote no flags for the fixture")
        self.assertEqual(self.turned_on(flags), [], "the fixture is not prose-only: the real ci-scope.sh turns on %r" % self.turned_on(flags))

    def assert_turns_on(self):
        rc, flags = self.scope_run()
        self.assertEqual(rc, 0, "the real ci-scope.sh exits %d on the fixture's feat" % rc)
        self.assertTrue(self.turned_on(flags), "the real ci-scope.sh turns no job on for this fixture, so the case proves nothing: %r" % flags)

    def require_express_flag(self):
        """The scope assert, before any case relies on the flag (P7): merge's parser takes a bare --express. A parser that refuses it
        fails here, with the last line of its own message, and the case stops before it runs."""
        err = io.StringIO()
        try:
            with contextlib.redirect_stderr(err):
                merge.build_parser().parse_args(list(self.FLAG_ARGV))
        except SystemExit:
            last = (err.getvalue().strip().splitlines() or ["(no message)"])[-1]
            self.fail("merge's parser has no --express flag, so the express path cannot run: " + last)

    def record_express(self):
        """Wrap merge.express_refusal to keep each call's return. Patched only after require_express_flag, so the name it wraps is read on a parser that takes the flag."""
        self.require_express_flag()
        real = merge.express_refusal
        calls = []
        def recording(*a, **k):
            result = real(*a, **k)
            calls.append(result)
            return result
        patch = unittest.mock.patch.object(merge, "express_refusal", recording)
        patch.start()
        self.addCleanup(patch.stop)
        return calls

    def run_express(self):
        """-> (rc, out) of `merge 7 --confirm --express`, after the flag assert. Its temp files go to the run folder."""
        self.require_express_flag()
        with tempfiles_in_run_folder():
            return self.run_merge(*self.FLAG_ARGV)

    def assert_refused(self, rc, out, before, *markers):
        """A refusal: rc 1, nothing pushed (the refs are as they were before the run), no merge, and each marker named in the output."""
        self.assertEqual(rc, 1, "expected a refusal with rc 1:\n" + out)
        self.assertEqual(self.refs(), before, "the refused run pushed to origin:\n" + out)
        self.assertFalse(getattr(self.host, "merged", False), "the refused run merged:\n" + out)
        for m in markers:
            self.assertIn(m.lower(), out.lower(), "the refusal does not name %r:\n%s" % (m, out))

    def test_merge_keeps_no_store_path_constant(self):
        self.assertFalse(hasattr(merge, "RULED_STORE_PATH"), "merge.RULED_STORE_PATH is a second spelling of the store path")

    def test_the_express_usage_text_does_not_say_the_batch_brake_holds(self):
        """The --express block of merge's usage text (its docstring, the block that starts at `merge <pr> --confirm --express`) does not
        say a batch brake holds. The block is read on its own, up to the next usage line."""
        doc = merge.__doc__ or ""
        start = doc.find("merge <pr> --confirm --express")
        self.assertNotEqual(start, -1, "the usage text has no --express block")
        end = doc.find("  merge --unlock", start)
        block = doc[start:end] if end != -1 else doc[start:]
        self.assertNotIn("The batch brake still holds", block, "the --express usage text still says the batch brake holds: %s" % block)

    def test_the_parser_takes_a_bare_express_flag(self):
        self.require_express_flag()
        args = merge.build_parser().parse_args(list(self.FLAG_ARGV))
        self.assertIs(args.express, True, "--express is not a bare flag: it parsed as %r" % (args.express,))

    def test_express_takes_no_value(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            merge.build_parser().parse_args(["7", "--confirm", "--express", "r55"])

    def test_a_prose_only_pr_with_r55_merges(self):
        self.store(self.RULINGS)
        self.host.body = "Ruling: r55\n"
        self.assert_prose_only()
        calls = self.record_express()
        rc, out = self.run_express()
        self.assertEqual(rc, 0, out)
        self.assertTrue(self.host.merged, out)
        self.assertEqual(calls, [None, None], "express_refusal should run once per run (the claim run, the merge run) and return None on a pass: %r" % (calls,))

    def test_a_prose_only_pr_with_a_hyphenated_ruling_merges(self):
        self.store(self.RULINGS)
        self.host.body = "Ruling: timer-allowed-when-cheaper\n"
        self.assert_prose_only()
        calls = self.record_express()
        rc, out = self.run_express()
        self.assertEqual(rc, 0, out)
        self.assertTrue(self.host.merged, out)
        self.assertEqual(calls, [None, None], "express_refusal should run once per run (the claim run, the merge run) and return None on a pass: %r" % (calls,))

    def assert_lint_only_on(self, *lints):
        """The scope assert, before a prose case relies on it (P7): the real ci-scope.sh turns on no job and no suite for the fixture's feat,
        and exactly the lint flags `lints`."""
        self.assert_prose_only()
        rc, flags = self.scope_run()
        self.assertEqual(self.lints_on(flags), sorted(lints), "the real ci-scope.sh's lint flags for the fixture: %r" % flags)

    def test_a_claude_md_change_merges(self):
        """CLAUDE.md sets lint_ruling_kind and no job. A ruled prose change with it still goes on to the merge."""
        self.store(self.RULINGS)
        self.host.body = "Ruling: r55\n"
        self.on("feat", {"CLAUDE.md": "rules\n"})
        self.assert_lint_only_on("lint_ruling_kind")
        calls = self.record_express()
        rc, out = self.run_express()
        self.assertEqual(rc, 0, out)
        self.assertTrue(self.host.merged, out)
        self.assertEqual(calls, [None, None], "express_refusal should run once per run (the claim run, the merge run) and return None on a pass: %r" % (calls,))

    def test_a_plan_record_change_merges(self):
        """A file under docs/plans/ sets lint_plan_refuter and no job, beside the decision record's lint_ruling_kind."""
        self.store(self.RULINGS)
        self.host.body = "Ruling: r55\n"
        self.on("feat", {"docs/plans/example.md": "# Plan\n"})
        self.assert_lint_only_on("lint_plan_refuter", "lint_ruling_kind")
        calls = self.record_express()
        rc, out = self.run_express()
        self.assertEqual(rc, 0, out)
        self.assertTrue(self.host.merged, out)
        self.assertEqual(calls, [None, None], "express_refusal should run once per run (the claim run, the merge run) and return None on a pass: %r" % (calls,))

    def test_a_test_folder_note_merges(self):
        """A .md under a test folder sets lint_red_run and no job: the red-run lint reads it, no suite does."""
        self.store(self.RULINGS)
        self.host.body = "Ruling: r55\n"
        self.on("feat", {"skills/example/tests/notes.md": "# Notes\n"})
        self.assert_lint_only_on("lint_red_run", "lint_ruling_kind")
        calls = self.record_express()
        rc, out = self.run_express()
        self.assertEqual(rc, 0, out)
        self.assertTrue(self.host.merged, out)
        self.assertEqual(calls, [None, None], "express_refusal should run once per run (the claim run, the merge run) and return None on a pass: %r" % (calls,))

    def test_a_job_flag_beside_a_lint_flag_still_turns_the_job_on(self):
        """The control for the lint-only cases: a code path beside the decision record turns its job on, and the lint flag is on too.
        A count that skips the lint flags must not skip a job."""
        self.on("feat", {"hooks/note.py": "X = 2\n"})
        rc, flags = self.scope_run()
        self.assertEqual(rc, 0, "the real ci-scope.sh exits %d on the fixture's feat" % rc)
        self.assertIn("lint_ruling_kind", self.lints_on(flags), "the decision record no longer sets its lint flag: %r" % flags)
        self.assertIn("code", self.turned_on(flags), "the code path no longer turns the code job on beside a lint flag: %r" % flags)

    def test_a_prose_pr_across_two_doc_groups_merges(self):
        """A rules file and a docs file set two doc flags and no job flag: the express check reads the doc flags as prose and merges."""
        self.store(self.RULINGS)
        self.host.body = "Ruling: r55\n"
        self.on("feat", {"CLAUDE.md": "# Rules\n", "docs/shared.md": "one\ntwo\nthree\nfour\nsix\n"})
        self.assert_doc_flags_on("doc_rules", "doc_other")
        calls = self.record_express()
        rc, out = self.run_express()
        self.assertEqual(rc, 0, out)
        self.assertTrue(self.host.merged, out)
        self.assertEqual(calls, [None, None], "express_refusal should run once per run (the claim run, the merge run) and return None on a pass: %r" % (calls,))

    def test_a_doc_flag_on_is_no_job_for_express(self):
        """A script that turns only a doc flag on: express reads it as prose and merges. The doc flags pick which .md-reading steps of
        the pull request's own run start, and express relies on those steps, so a doc flag never refuses a diff."""
        self.store(self.RULINGS)
        self.host.body = "Ruling: r55\n"
        self.stub_scope(self.stub_flags_prelude(doc_on=("doc_decisions",)), branch="main")
        rc_scope, flags = self.scope_run(base=True)
        self.assertEqual(rc_scope, 0, "the stub scope script does not exit 0: %d" % rc_scope)
        self.assertEqual(flags.get("doc_decisions"), "true", "the stub does not turn doc_decisions on, so the case proves nothing: %r" % flags)
        self.on("feat", {"docs/decisions/x.md": record("pending", "x")})
        calls = self.record_express()
        rc, out = self.run_express()
        self.assertEqual(rc, 0, out)
        self.assertTrue(self.host.merged, out)
        self.assertEqual(calls, [None, None], "express_refusal should run once per run (the claim run, the merge run) and return None on a pass: %r" % (calls,))

    def test_a_job_flag_beside_a_doc_flag_refuses_and_names_only_the_job_flag(self):
        """A script that turns checks_windows and doc_any on: the refusal names checks_windows, and does not name doc_any, a doc flag."""
        self.store(self.RULINGS)
        self.host.body = "Ruling: r55\n"
        self.stub_scope(self.stub_flags_prelude(on=("checks_windows",), doc_on=("doc_any",)), branch="main")
        rc_scope, flags = self.scope_run(base=True)
        self.assertEqual(rc_scope, 0, "the stub scope script does not exit 0: %d" % rc_scope)
        self.assertEqual((flags.get("checks_windows"), flags.get("doc_any")), ("true", "true"),
                         "the stub does not turn both flags on, so the case proves nothing: %r" % flags)
        self.on("feat", {"CLAUDE.md": "# Rules\n"})
        before = self.refs()
        rc, out = self.run_express()
        self.assert_refused(rc, out, before, "checks_windows", "CLAUDE.md")
        self.assertNotIn("doc_any", out, "the refusal names doc_any, a doc flag, as a job: %s" % out)

    def test_a_script_that_writes_no_doc_flag_is_refused_as_unknown(self):
        """Control: a script whose ALL names the doc flags, and that writes none of them, is refused as unknown. On main the reader
        reports the name it cannot expand; once the doc flags are named, it reports each one missing. Either way the refusal holds."""
        self.store(self.RULINGS)
        self.host.body = "Ruling: r55\n"
        self.stub_scope('ALL="$JOBS $LINTS $DOCS"\nfor n in %s %s; do echo "$n=false" >> "$GITHUB_OUTPUT"; done\nexit 0\n'
                        % (self.JOB_FLAGS_OFF, scope_line("LINTS")), branch="main")
        before = self.refs()
        rc, out = self.run_express()
        self.assert_refused(rc, out, before, "unknown", "wrote no flag for")

    def test_a_code_file_in_the_pr_is_refused(self):
        self.store(self.RULINGS)
        self.host.body = "Ruling: r55\n"
        self.on("feat", {"hooks/note.py": "X = 2\n"})
        self.assert_turns_on()
        before = self.refs()
        rc, out = self.run_express()
        self.assert_refused(rc, out, before, "hooks/note.py")

    def test_an_unmapped_file_is_refused(self):
        self.store(self.RULINGS)
        self.host.body = "Ruling: r55\n"
        self.on("feat", {"notes.txt": "a note\n"})  # no arm of ci-scope.sh names it: the catch-all turns every job on
        self.assert_turns_on()
        before = self.refs()
        rc, out = self.run_express()
        self.assert_refused(rc, out, before, "notes.txt")

    def test_a_hooks_md_file_that_a_suite_reads_is_refused(self):
        self.store(self.RULINGS)
        self.host.body = "Ruling: r55\n"
        self.on("feat", {"hooks/x.md": "# Note\n"})  # a .md file, but the hooks/* arm comes first and turns suites on
        self.assert_turns_on()
        before = self.refs()
        rc, out = self.run_express()
        self.assert_refused(rc, out, before, "hooks/x.md")

    def test_a_plain_english_map_md_file_is_refused(self):
        self.store(self.RULINGS)
        self.host.body = "Ruling: r55\n"
        self.on("feat", {"skills/plain-english-map/x.md": "# Note\n"})  # a .md file the map suite reads: the mods arm
        self.assert_turns_on()
        before = self.refs()
        rc, out = self.run_express()
        self.assert_refused(rc, out, before, "skills/plain-english-map/x.md")

    def test_a_mods_file_beside_a_lint_flag_is_refused_naming_the_job(self):
        """mods/* turns checks_windows, checks_macos and mods on. The decision record's lint flag rides along, and the refusal still names the job."""
        self.store(self.RULINGS)
        self.host.body = "Ruling: r55\n"
        self.on("feat", {"mods/notes.md": "# Notes\n"})
        rc_scope, flags = self.scope_run()
        self.assertEqual(rc_scope, 0, "the real ci-scope.sh exits %d on the fixture's feat" % rc_scope)
        self.assertIn("checks_windows", self.turned_on(flags), "mods/notes.md no longer turns checks_windows on: %r" % flags)
        before = self.refs()
        rc, out = self.run_express()
        self.assert_refused(rc, out, before, "mods/notes.md", "checks_windows")

    def test_a_scope_script_with_no_lint_flag_is_refused_naming_each_lint(self):
        """merge reads the lint flags from the script's LINTS line, as it reads the job flags. A script that writes every job flag and no lint
        flag is refused as unknown, and the refusal names each lint flag the script lacks."""
        self.store(self.RULINGS)
        self.host.body = "Ruling: r55\n"
        self.stub_scope(self.NO_LINT_PRELUDE, branch="main")
        rc_scope, flags = self.scope_run()
        self.assertEqual(rc_scope, 0, "the stub scope script does not exit 0: %d" % rc_scope)
        self.assertEqual(self.lints_on(flags), [], "the stub scope script wrote a lint flag, so the case proves nothing: %r" % flags)
        before = self.refs()
        rc, out = self.run_express()
        self.assert_refused(rc, out, before, "unknown", *scope_line("LINTS").split())

    def assert_main_script_lacks(self, name):
        """The scope assert, before a case relies on it (P7): origin/main's ci-scope.sh has no `NAME="` line, and its ALL line still names
        $NAME, so the reader meets the name with no line behind it."""
        script = sh(self.other, "git", "show", "origin/main:.github/scripts/ci-scope.sh")
        self.assertIsNone(re.search(r'^%s="' % name, script, re.M), f"origin/main's ci-scope.sh still has a {name}= line")
        every = re.search(r'^ALL="([^"]*)"', script, re.M)
        self.assertIsNotNone(every, "origin/main's ci-scope.sh has no ALL line")
        self.assertIn("$" + name, every.group(1).split(), f"origin/main's ALL line does not name ${name}")

    # The real DOCS= line is removed on main, not a prelude added: ALL still names $DOCS, so the reader cannot tell which doc flags the
    # script names, and it refuses as unknown. Named failure: a script with a missing DOCS= line is read as naming no doc flag, and passes.
    def test_a_scope_script_with_no_docs_line_is_refused_naming_docs(self):
        self.store(self.RULINGS)
        self.host.body = "Ruling: r55\n"
        self.stub_scope("", branch="main", drop="DOCS")
        self.assert_main_script_lacks("DOCS")
        before = self.refs()
        rc, out = self.run_express()
        self.assert_refused(rc, out, before, "unknown", "$DOCS", "the script has no DOCS= line")

    # The same for the LINTS= line: ALL names $LINTS and the script has no LINTS= line, so the refusal names LINTS.
    def test_a_scope_script_with_no_lints_line_is_refused_naming_lints(self):
        self.store(self.RULINGS)
        self.host.body = "Ruling: r55\n"
        self.stub_scope("", branch="main", drop="LINTS")
        self.assert_main_script_lacks("LINTS")
        before = self.refs()
        rc, out = self.run_express()
        self.assert_refused(rc, out, before, "unknown", "$LINTS", "the script has no LINTS= line")

    def test_a_missing_store_entry_is_refused(self):
        self.store(self.RULINGS)
        self.host.body = "Ruling: r56\n"  # the store holds r55 and the hyphenated id, not r56
        self.assert_prose_only()
        before = self.refs()
        rc, out = self.run_express()
        self.assert_refused(rc, out, before, "r56")

    def test_no_roadmap_branch_is_refused(self):
        self.host.body = "Ruling: r55\n"  # origin has no roadmap branch at all
        self.assert_prose_only()
        before = self.refs()
        rc, out = self.run_express()
        self.assert_refused(rc, out, before, "roadmap")

    def test_a_store_with_no_rulings_is_refused(self):
        self.on("roadmap", {"roadmap/README.md": "# Roadmap\n"}, start="main")  # the branch exists, and holds no ruling
        self.host.body = "Ruling: r55\n"
        self.assert_prose_only()
        before = self.refs()
        rc, out = self.run_express()
        self.assert_refused(rc, out, before, "r55")

    def test_an_invalid_ruling_line_is_refused(self):
        self.store(self.RULINGS)
        self.assert_prose_only()
        bodies = {  # each body, and the express refusal's own text for it (merge.express_refusal)
            "no Ruling line": ("", "it has none"),
            "a Ruling line with no id": ("Ruling:\n", "reads ''"),
            "an uppercase id": ("Ruling: R55\n", "reads 'R55'"),
            "a path, not an id": ("Ruling: ../r55\n", "reads '../r55'"),
            "an invalid first line, then a valid one": ("Ruling: R55\nRuling: r55\n", "reads 'R55'"),
        }
        for name, (body, text) in bodies.items():
            with self.subTest(body=name):
                self.host.body = body
                before = self.refs()
                rc, out = self.run_express()
                self.assert_refused(rc, out, before, "--express needs a `Ruling: <id>` line", text)

    def test_a_scope_script_that_fails_is_refused_as_unknown(self):
        self.store(self.RULINGS)
        self.host.body = "Ruling: r55\n"
        self.stub_scope(self.FAIL_PRELUDE, branch="main")
        rc_scope, _ = self.scope_run()
        self.assertEqual(rc_scope, 3, "the stub scope script does not fail with exit 3: exit %d" % rc_scope)
        before = self.refs()
        rc, out = self.run_express()
        self.assert_refused(rc, out, before, "unknown")
        # A scope script that goes silent is stopped on a hang: its exit is the stop's own, and reads as unknown.
        sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "testing"))
        import silent_child as stand_in  # a silent, idle child that a hang stop must end (testing/silent_child.py)
        picks = lambda argv: any("merge-express-" in str(a) and str(a).endswith(".sh") for a in argv[1:])
        with stand_in.silent_child(merge._nowindow, picks) as reached:
            rc, out = self.run_express()
        self.assertTrue(reached, "scope: the scope script's start was not picked")
        self.assert_refused(rc, out, before, "unknown", "exit %d" % merge._nowindow.HANG_EXIT)

    def test_a_scope_script_that_writes_nothing_is_refused_as_unknown(self):
        self.store(self.RULINGS)
        self.host.body = "Ruling: r55\n"
        self.stub_scope(self.SILENT_PRELUDE, branch="main")
        self.assertEqual(self.scope_run(), (0, {}), "the stub scope script does not exit 0 with no flag")
        before = self.refs()
        rc, out = self.run_express()
        self.assert_refused(rc, out, before, "unknown")

    def test_without_express_a_non_prose_pr_merges_as_before(self):
        self.on("feat", {"hooks/note.py": "X = 2\n"})
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)
        self.assertTrue(self.host.merged, out)

    def test_without_express_a_failing_scope_script_changes_nothing(self):
        self.stub_scope(self.FAIL_PRELUDE)
        rc, out = self.run_merge("7", "--confirm")
        self.assertEqual(rc, 0, out)
        self.assertTrue(self.host.merged, out)

    def test_the_head_scope_script_is_not_the_one_read(self):
        """The classifier reads origin/main's ci-scope.sh. This head edits that script to write every flag off and exit 0: a HEAD: read
        would run that copy and accept it. Main's copy refuses it for two reasons: a diff that touches ci-scope.sh turns every flag on
        through main's own arm, and hooks/note.py turns code on. The refusal names hooks/note.py because the diff lists it."""
        self.store(self.RULINGS)
        self.host.body = "Ruling: r55\n"
        self.stub_scope(self.ALL_OFF_PRELUDE)  # feat's own copy: every flag off, exit 0
        self.on("feat", {"hooks/note.py": "X = 2\n"})
        head_rc, head_flags = self.scope_run()
        self.assertEqual(head_rc, 0, "the head's own script does not exit 0: %d" % head_rc)
        self.assertEqual(self.turned_on(head_flags), [], "the head's own script should say prose-only, or the case proves nothing: %r" % head_flags)
        base_rc, base_flags = self.scope_run(base=True)
        self.assertEqual(base_rc, 0, "main's script does not exit 0 on feat: %d" % base_rc)
        self.assertIn("code", self.turned_on(base_flags), "main's script should turn code on for hooks/note.py: %r" % base_flags)
        before = self.refs()
        rc, out = self.run_express()
        self.assert_refused(rc, out, before, "hooks/note.py")

    def test_a_prose_pr_on_a_batch_head_ref_still_merges(self):
        """A batch- head ref sets mutation_report, which is not a job: the express check ignores it, so a prose-only PR on batch-x merges."""
        self.store(self.RULINGS)
        self.host.body = "Ruling: r55\n"
        sh(self.other, "git", "fetch", "-q", "origin")
        sh(self.other, "git", "push", "-q", "origin", "origin/feat:refs/heads/batch-x")
        self.host.branch = "batch-x"
        rc_scope, flags = self.scope_run(branch="batch-x", head_ref="batch-x")
        self.assertEqual(rc_scope, 0, "the real ci-scope.sh does not exit 0 on batch-x: %d" % rc_scope)
        self.assertEqual(flags.get("mutation_report"), "true", "the batch- head ref did not set mutation_report, so the case proves nothing: %r" % flags)
        self.assertEqual(self.turned_on(flags), [], "the batch- head ref turns a job on: %r" % flags)
        calls = self.record_express()
        rc, out = self.run_express()
        self.assertEqual(rc, 0, out)
        self.assertTrue(self.host.merged, out)
        self.assertEqual(calls, [None, None], "express_refusal should run once per run (the claim run, the merge run) and return None on a pass: %r" % (calls,))

ROLE_SESSION = "cse_role_check_test"
OLD_PARSER_ERRORS = ("unrecognized arguments", "invalid int value")  # what merge.py's parser says to `--role` before the writer exists

class CloudSession(Env):
    """The cloud-session fixture, one home for MergeRoleCheck and StandingGrantSwitch: a run's config dir, a made-up session id, and
    cloud() and run_main() to run merge as a cloud session. Every case runs with CLAUDE_CONFIG_DIR in this run's folder, so no case
    touches the live role file. No test lives here."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.run_dir = run_folder()  # test-temp-standard: the run's one folder, removed at exit; lint/test_find_copies.py RunFolderSweepTest proves the sweep once

    def setUp(self):
        super().setUp()
        self.cfg = tempfile.mkdtemp(dir=self.run_dir)
        self.role_file = os.path.join(self.cfg, "state", "merge-role.json")
        base = unittest.mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": self.cfg, "CLAUDE_CODE_REMOTE_SESSION_ID": ROLE_SESSION})
        base.start()
        self.addCleanup(base.stop)

    @contextlib.contextmanager
    def cloud(self, **env):
        """A cloud session's environment: remote, a session id and this case's config dir. A keyword is an env name; None unsets it."""
        values = {"CLAUDE_CODE_REMOTE": "true", "CLAUDE_CODE_REMOTE_SESSION_ID": ROLE_SESSION, "CLAUDE_CONFIG_DIR": self.cfg, **env}
        with unittest.mock.patch.dict(os.environ):
            for name, value in values.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value
            yield

    def put_role(self, role, session=ROLE_SESSION, step=None):
        data = {"session": session, "role": role}
        if step is not None:
            data["step"] = step  # a lane's record names the step its own pull request carries (ruling own-lanes-merge-claude-settings-prs)
        put(self.role_file, json.dumps(data))

    def cloud_holder(self):
        """The holder id of this cloud session's lease: lease.holder_id of the cloud environment, session_<x> for cse_<x>, never the raw id."""
        import lease  # hooks/lease.py, on sys.path from the top of merge.py: the one home of a lease record
        with self.cloud():
            return lease.holder_id(os.environ)

    def take_lease(self, name, holder=None, given=False, lifted=False):
        """Take lease/<name> on origin for `holder` (default: this cloud session's holder), from the second clone, with hooks/lease.py's own
        take, so the record on origin is the one a real hat leaves. `given` gives it back after the take; `lifted` lifts it. -> the holder."""
        import lease
        holder = holder or self.cloud_holder()
        taken = lease.take(self.other, "origin", name, holder)
        self.assertIn(taken.status, ("taken", "own"), "the lease was not taken for %s: %r" % (holder, taken))  # own: this holder took it before, so no push
        if given:
            self.assertEqual(lease.give(self.other, "origin", name, holder), "given", "the lease was not given back")
        if lifted:
            self.assertEqual(lease.lift(self.other, "origin", name), "lifted", "the lease was not lifted")
        return holder

    def assert_reads_standing(self):
        """Scope first (P7): this cloud session reads as the standing role, by the same read the gate makes (merge.read_merge_role)."""
        with self.cloud():
            self.assertEqual(merge.read_merge_role(self.co), merge.STANDING_ROLE, "scope: this session does not read as standing")

    def lane_setup(self):
        """The merge role for a case that tests something else: a lane on its own step's pull request (branch feat), in the lane merge repo."""
        self.put_role("lane", step="feat")
        self.host.repo = merge.LANE_MERGE_REPO

    def count_lease_reads(self, run):
        """Run `run()` and count hooks/lease.py's reads (lease.read) and its git starts (lease._git) in it. -> (reads, starts, run's result).
        The cost pin of ruling 992a: merge.py is the one lease reader, so a cloud run reads the lease at most once per hat it reads."""
        import lease  # hooks/lease.py, on sys.path from the top of merge.py
        reads, starts = [], []
        real_read, real_git = lease.read, lease._git

        def read(*args, **kwargs):
            reads.append(args)
            return real_read(*args, **kwargs)

        def git(*args, **kwargs):
            starts.append(args)
            return real_git(*args, **kwargs)
        with unittest.mock.patch.object(lease, "read", read), unittest.mock.patch.object(lease, "_git", git):
            result = run()
        return len(reads), len(starts), result

    def put_bytes(self, data):
        os.makedirs(os.path.dirname(self.role_file), exist_ok=True)
        with open(self.role_file, "wb") as f:
            f.write(data)

    def role_files(self):
        """{path: bytes} of every file under this case's config dir."""
        found = {}
        for d, _, names in os.walk(self.cfg):
            for n in names:
                with open(os.path.join(d, n), "rb") as f:
                    found[os.path.join(d, n)] = f.read()
        return found

    def read_role_file(self):
        with open(self.role_file, encoding="utf-8") as f:
            data = json.load(f)
        return data["session"], data["role"]

    def run_main(self, *argv, **env):
        """-> (rc, stdout, stderr) of merge.main in a cloud session. A usage error exits through argparse: its code is the rc."""
        out, err = io.StringIO(), io.StringIO()
        with self.cloud(**env):
            try:
                rc = self.run_merge(*argv, stdout=out, stderr=err)[0]
            except SystemExit as e:
                rc = e.code
        return rc, out.getvalue(), err.getvalue()

    def assert_writer_refused(self, *argv, rc_is=None, **env):
        """A `--role` call that failed from the writer: rc not 0, a line on stderr that is no old-parser error, and no file changed."""
        before = self.role_files()
        rc, out, err = self.run_main(*argv, **env)
        self.assertNotEqual(rc, 0, out + err)
        if rc_is is not None:
            self.assertEqual(rc, rc_is, out + err)
        self.assertTrue(err.strip(), "the refusal said nothing on stderr")
        for old in OLD_PARSER_ERRORS:  # the failure must come from the writer, not from a parser that has never heard of --role
            self.assertNotIn(old, err)
        self.assertEqual(self.role_files(), before, "the refused call changed the config dir")
        return err

    def assert_reaches_host(self, *argv, **env):
        """The run got past any role check to the host read. The PR is closed, so the run then stops with that one line and merges nothing."""
        self.host.pr_state = "CLOSED"
        reads = len(self.host.pr_calls)
        rc, out, err = self.run_main(*argv, **env)
        self.assertGreater(len(self.host.pr_calls), reads, out + err)
        self.assertIn("CLOSED", err)
        self.assertNotRegex(err, r"(?i)batch[ -]runner")

    def scripted_records(self, *bodies):
        """Pull request 7's review records, served through both readers of record bodies (review_comments and issue_comments), so the
        case does not depend on which one the gate reads."""
        records = {7: [(body, "2026-10-02T00:00:00Z", "2026-10-02T00:00:00Z") for body in bodies]}
        self.host.review_comments = lambda since: {7: [body for body, _, _ in records[7]]}
        self.host.issue_comments = lambda since: (records, {})

    def assert_passing_record(self, body, changed):
        """P7, the scope before the gate reads it: `body` is one passing reviewer record on the live head, whatever its model, and `changed`
        holds a code path (not a doc). A case that passes calls this first, so its red comes from the gate alone."""
        rec = merge.parse_review(body)
        self.assertIsNotNone(rec, "the case's review record does not parse")
        self.assertEqual(merge.review_state(rec, self.head())[0], "done", "the case's review record is not a passing record on the live head")
        self.assertTrue(any(not merge.is_doc(p) for p, _, _ in changed), "the case holds no code path")

    def commit_feat(self, files):
        """Push one commit to origin/feat from the second clone, as a session's own edit lands: the head the merge reads moves to it."""
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", "feat", "origin/feat")
        for path, text in files.items():
            put(os.path.join(o, path), text)
        sh(o, "git", "add", "-A"); sh(o, "git", "commit", "-qm", "feat moves"); sh(o, "git", "push", "-q", "origin", "feat")

    def named_confirm(self):
        """-> run_main of `merge 7 --confirm --head <live head>`: a confirm that names the head its CI ran on
        (decision auto-mode-owner-acts). The head is read when the call is made, so a case that moves feat first reads the moved head."""
        return self.run_main("7", "--confirm", "--head", self.head())


class ReadyBatchHasNoProof(unittest.TestCase):
    """merge.ready_batch_numbers, the one home of the ready filter that the hint and `--build` read. A member is a head with no proof yet, so a `lane lint`
    row is in the set, and a `batch` row (a lint PASS, which is proof) is not: it merges alone under first-proof (F2, case B)."""

    def test_a_head_with_a_lint_pass_is_not_in_the_set(self):
        rows = [{"number": 5, "act": "lane lint"}, {"number": 7, "act": "lane lint"}, {"number": 8, "act": "batch"}]
        pulls = [{"number": n, "base": {"ref": "main"}} for n in (5, 7, 8)]
        got = merge.ready_batch_numbers(rows, pulls)
        self.assertEqual(got, [5, 7], "the set holds %r: want [5, 7], the two heads with no proof (the front 5 is dropped by the caller), and no head "
                         "with a lint PASS (8, act batch)" % (got,))


def stale_head_of(number):
    """The head pull request `number` had before its live head (head_of): a lane-lint PASS that names it is no PASS on the live head."""
    return "%040x" % (0xdef000 + number)

class ReadyBatchReadsLint(Env):
    """The lint state of a ready head decides whether it is in the batch set. merge.reviewed_read gives a head with no lane-lint comment, one whose
    lint FAILED and one whose lint is unreadable the same act, `lane lint`, and ready_batch_numbers takes every such row. These cases run the real reader,
    served by a PullsHost, so they hold whatever row the reader gives: the set is ready_batch_numbers on its rows, and the --build member set is
    what combine_train.own_rows and own_refusal take on the same reader, every pull request taken as this session's own. Every head here is ready: a passing review record, with the lint `verdicts` gives it."""

    def host_for(self, verdicts, drafts=(), batch=None, created=None, posted=None, labels=None, unrecorded=(), events=None, filter_since=False):
        """-> a PullsHost of ready heads: `verdicts` maps a pull request number to its lint, a verdict word (PASS, FAIL), "unknown" (a comment that names the
        head with no Result line), "stale" (a PASS that names the head the pull request had before its live one) or None (no lint comment). The head is
        head_of(number). `drafts` holds the numbers of reviewed drafts (batch_pull's draft flag); each carries the same passing review record. `batch`, when
        given, is (number, name, lanes): an open integration PR `number` on the integration branch of batch `name`, whose freeze block carries `lanes`
        (their heads are head_of). It has no review record, so it reads `no record` and is no member of the set.
        The options, each a map from a pull request number unless said: `created` gives its created_at, `posted` the created_at of its record comment,
        `labels` its label names; `unrecorded` lists open pull requests with no record (created_at and labels apply); `events` gives its events; `filter_since`
        makes the repo-wide comment read honour `since` (PullsHost)."""
        created, posted, labels = created or {}, posted or {}, labels or {}
        pulls, comments = [], []
        for n, verdict in sorted(verdicts.items()):
            head = head_of(n)
            pulls.append(batch_pull(n, head, draft=n in drafts, created_at=created.get(n, "2026-10-01T00:00:00Z")))
            comments.append(review_comment(900 + n, n, record_text(rounds=REVIEW_PASS, head=head, n=n), created=posted.get(n, "2026-10-02T00:00:00Z")))
            if verdict == "unknown":
                body = "\n".join([LANE_LINT_MARKER, f"PR: #{n}", f"Head: {head}"]) + "\n"  # no Result line: lint_state reads it unknown
                comments.append({**lint_comment(700 + n, head, n=n), "body": body})
            elif verdict == "stale":
                comments.append(lint_comment(500 + n, stale_head_of(n), "PASS", n=n))
            elif verdict:
                comments.append(lint_comment(500 + n, head, verdict, n=n))
        for n in unrecorded:
            pulls.append(batch_pull(n, head_of(n), created_at=created.get(n, "2026-10-01T00:00:00Z")))
        for d in pulls:
            if d["number"] in labels:
                d["labels"] = [{"name": name} for name in labels[d["number"]]]
        if batch:
            number, name, lanes = batch
            pulls.append(batch_pull(number, head_of(number), head_ref=merge.integration_branch(name),
                                    body="\n".join(merge.freeze_lines(name, {n: head_of(n) for n in lanes}))))
        host = PullsHost(pulls, {}, comments=comments, events=events, filter_since=filter_since)
        host.cwd = self.co  # the clone the reader's git reads would use, never the checkout the test runs in
        return host

    def read(self, verdicts, drafts=(), batch=None):
        """-> (the reader's lines, its ledger rows, its pull list): merge.reviewed_read on host_for(verdicts, drafts, batch)."""
        rows, host = [], self.host_for(verdicts, drafts, batch)
        lines, pulls, _totals = merge.reviewed_read(host, None, ledger=rows)
        return lines, rows, pulls

    @staticmethod
    def states(lines):
        """-> {number: the state word the reader prints for it}, e.g. `lint fail`."""
        got = {}
        for line in lines:
            m = re.match(r"#(\d+) \S+ \S+ ([^:]+):", line)
            if m:
                got[int(m.group(1))] = m.group(2)
        return got

    def test_a_lint_fail_and_an_unreadable_lint_are_no_member_of_the_set(self):
        lines, rows, pulls = self.read({5: None, 7: "FAIL", 8: None, 9: "unknown", 10: None})
        states = self.states(lines)
        self.assertEqual(states, {5: "no lint", 7: "lint fail", 8: "no lint", 9: "lint unknown", 10: "no lint"},
                         "scope: the reader's states are not the fixture's, so the set says nothing about lint: %r" % (states,))
        got = merge.ready_batch_numbers(rows, pulls)
        self.assertEqual(got, [5, 8, 10], "the set holds %r: want [5, 8, 10], the heads with no lint yet; #7 (lint FAIL) and #9 (lint unknown) are no member"
                         % (got,))

    def test_the_build_takes_no_head_whose_lint_failed_or_is_unreadable(self):
        members = self.build_members(self.host_for({5: None, 7: "FAIL", 8: None, 9: "unknown", 10: None}), [5, 7, 8, 9, 10])
        self.assertEqual(members, [5, 8, 10], "--build takes %r: want [5, 8, 10]; #7 (lint FAIL) and #9 (lint unknown) are no member" % (members,))

    def test_heads_with_no_lint_yet_are_the_set_and_the_build_members(self):
        lines, rows, pulls = self.read({5: None, 8: None, 10: None})
        self.assertEqual(self.states(lines), {5: "no lint", 8: "no lint", 10: "no lint"}, "scope: the reader's states are not the fixture's: " + "\n".join(lines))
        self.assertEqual(merge.ready_batch_numbers(rows, pulls), [5, 8, 10], "heads with no lint yet are no longer the set: %r" % (rows,))

    def scope(self, host, expected):
        """Scope before subject: the reader's state word for each pull request is `expected`, or a failed case that prints the reader's lines."""
        lines, _pulls, _totals = merge.reviewed_read(host, None, ledger=[])
        self.assertEqual(self.states(lines), expected, "scope: the reader's states are not the fixture's:\n" + "\n".join(lines))

    def build_members(self, host, numbers):
        """-> the members --build --own takes of `numbers` on `host`, whose reader rows combine_train.own_rows reads; each body counts as this session's."""
        real = merge.reviewed_read

        def served(_h, cfgrel=None, facts=None, ledger=None):  # own_rows opens its own Host on the root; the reader is this case's
            return real(host, cfgrel, facts, ledger=ledger)
        own = combine_train.own_session
        with unittest.mock.patch.object(merge, "reviewed_read", served), unittest.mock.patch.object(own, "own_body_id", lambda: "local_case"), \
                unittest.mock.patch.object(own, "own_session_link", lambda body: True):
            members, _heads, state = combine_train.own_rows(self.co, numbers)
        return [n for n in members if combine_train.own_refusal(n, state[n], {}) is None]

    def test_a_reviewed_draft_with_a_lint_pass_on_its_head_is_a_member_of_the_set(self):
        # A reviewed draft whose lint PASS names its live head is a batch member; the ready heads with no lint yet stay members beside it.
        lines, rows, pulls = self.read({5: None, 7: "PASS", 8: None}, drafts={7})
        self.assertEqual(self.states(lines), {5: "no lint", 7: "ready", 8: "no lint"}, "scope: the reader's states are not the fixture's:\n" + "\n".join(lines))
        got = merge.ready_batch_numbers(rows, pulls)
        self.assertEqual(got, [5, 7, 8], "the set holds %r: want [5, 7, 8]; the reviewed draft #7 with a lint PASS on its head is no member" % (got,))

    def test_a_reviewed_draft_with_a_lint_pass_on_its_head_is_in_the_build(self):
        # The same member rule through --build --own: #7 is a member beside the ready heads.
        host = self.host_for({5: None, 7: "PASS", 8: None, 9: None}, drafts={7})
        self.scope(host, {5: "no lint", 7: "ready", 8: "no lint", 9: "no lint"})
        members = self.build_members(host, [5, 7, 8, 9])
        self.assertEqual(members, [5, 7, 8, 9], "--build takes %r: want [5, 7, 8, 9]: the reviewed draft #7 with a lint PASS is a member"
                         % (members,))

    def test_a_reviewed_draft_with_no_pass_at_its_head_is_no_member(self):
        # A draft with no lint, a lint FAIL, an unreadable lint, or a PASS on an older head is no batch member: it would fold without proof. A guard:
        # a draft reads `merge --ready`, which the set never takes, so this holds now and the member rule must keep it.
        lines, rows, pulls = self.read({5: None, 7: None, 8: "FAIL", 9: "unknown", 10: "stale", 11: None}, drafts={7, 8, 9, 10})
        self.assertEqual(self.states(lines), {5: "no lint", 7: "ready", 8: "lint fail", 9: "ready", 10: "ready", 11: "no lint"},
                         "scope: the reader's states are not the fixture's:\n" + "\n".join(lines))
        got = merge.ready_batch_numbers(rows, pulls)
        self.assertEqual(got, [5, 11], "the set holds %r: want [5, 11]; the drafts #7 (no lint), #8 (lint FAIL), #9 (unreadable lint) and #10 (PASS on an "
                         "older head) are no member" % (got,))
        lines, rows, pulls = self.read({7: None, 8: "FAIL"}, drafts={7, 8})  # the empty state: drafts only, none with a PASS
        self.assertEqual(self.states(lines), {7: "ready", 8: "lint fail"}, "scope: the reader's states are not the fixture's:\n" + "\n".join(lines))
        self.assertEqual(merge.ready_batch_numbers(rows, pulls), [], "the set of drafts with no lint PASS is not empty")

    def test_a_ready_head_with_a_lint_pass_stays_out_and_one_with_no_lint_stays_in(self):
        # A ready head with no lint yet is a member; one with a lint PASS is proof, merges alone, and stays out. A guard: this holds now too.
        lines, rows, pulls = self.read({5: None, 7: "PASS", 9: None})
        self.assertEqual(self.states(lines), {5: "no lint", 7: "done", 9: "no lint"}, "scope: the reader's states are not the fixture's:\n" + "\n".join(lines))
        got = merge.ready_batch_numbers(rows, pulls)
        self.assertEqual(got, [5, 9], "the set holds %r: want [5, 9]; the ready head #7 with a lint PASS is proof, so it is no member" % (got,))

    def test_a_reviewed_draft_with_a_lint_pass_on_its_head_carries_pass_and_that_head_in_the_row(self):
        # The JSON row (merge --reviewed --json) of a draft carries lint "pass" and the head its PASS names.
        host = self.host_for({5: None, 7: "PASS"}, drafts={7})
        self.scope(host, {5: "no lint", 7: "ready"})
        rows = {r["number"]: r for r in merge.reviewed_json(host)["rows"]}
        self.assertEqual(rows[7].get("lint"), "pass", "the row of draft #7 says lint %r: want 'pass', the lint of its head" % (rows[7].get("lint"),))
        self.assertIn(head_of(7), rows[7].values(), "the row of draft #7 does not carry the head its PASS names (%s): %r" % (head_of(7), rows[7]))

    def test_a_reviewed_draft_row_carries_none_fail_or_unknown(self):
        # The row of a draft carries its lint state: none (no comment, or a PASS on an older head), fail or unknown. A draft's lint is carried in its row
        # only when it fails, so the other three rows are the change.
        host = self.host_for({5: None, 7: None, 8: "FAIL", 9: "unknown", 10: "stale"}, drafts={7, 8, 9, 10})
        self.scope(host, {5: "no lint", 7: "ready", 8: "lint fail", 9: "ready", 10: "ready"})
        rows = {r["number"]: r for r in merge.reviewed_json(host)["rows"]}
        for n, want in ((7, "none"), (8, "fail"), (9, "unknown"), (10, "none")):
            with self.subTest(draft=n):
                self.assertEqual(rows[n].get("lint"), want, "the row of draft #%d says lint %r: want %r, the lint state of its head" % (n, rows[n].get("lint"), want))

    def test_a_reviewed_draft_an_open_integration_pr_carries_is_no_member(self):
        # Open integration PR #20 carries draft #7, and #7's lint PASS is on its head. The draft is no member, as a ready head that #20 carries is not
        # (its act reads `in #20`). Without #20 the same draft is a member: the control.
        lines, rows, pulls = self.read({5: None, 7: "PASS", 8: None}, drafts={7})
        got = merge.ready_batch_numbers(rows, pulls)
        self.assertEqual(got, [5, 7, 8], "control: without an integration PR the set holds %r: want [5, 7, 8]" % (got,))
        lines, rows, pulls = self.read({5: None, 7: "PASS", 8: None}, drafts={7}, batch=(20, "x", (7,)))
        integ = [d for d in pulls if d["number"] == 20]
        self.assertTrue(integ and merge.is_integration_pr({"branch": integ[0]["head"]["ref"], "body": integ[0].get("body") or ""}),
                        "scope: #20 is not read as an integration PR that carries #7: %r" % (integ,))
        self.assertEqual({r["number"]: r["lint"] for r in rows if r["number"] == 7}, {7: "pass"}, "scope: draft #7 holds no lint PASS on its head, so the carry is not the one under test")
        self.assertEqual(self.states(lines), {5: "no lint", 7: "ready", 8: "no lint", 20: "no record"}, "scope: the reader's states are not the fixture's:\n" + "\n".join(lines))
        got = merge.ready_batch_numbers(rows, pulls)
        self.assertEqual(got, [5, 8], "the set holds %r: want [5, 8]; the reviewed draft #7 with a lint PASS is carried by integration PR #20, so it is no member" % (got,))

    def test_a_ready_head_an_integration_pr_carries_with_a_lint_pass_stays_out(self):
        # The ready-head path that the draft mirrors: a ready head with a lint PASS that integration PR #20 carries reads act `in #20`, so it is no member.
        lines, rows, pulls = self.read({5: None, 7: "PASS", 8: None}, batch=(20, "x", (7,)))
        self.assertEqual({r["number"]: r["act"] for r in rows}.get(7), "in #20", "scope: ready head #7 does not read act `in #20`: " + "\n".join(lines))
        got = merge.ready_batch_numbers(rows, pulls)
        self.assertEqual(got, [5, 8], "the set holds %r: want [5, 8]; the ready head #7 that integration PR #20 carries is no member" % (got,))

    NO_FOLD = {"lint_seconds": 550.0, "clash_rate": 1.0, "rebuild_seconds": 2000.0, "load": 0.1}  # one batch lint and the clash rebuild cost more than any k here: no fold

    def combine_read(self, host, measures=None):
        """-> (the calls batch_verdict gets, the hint's text): combine_hint on `host` with read_measures fixed at `measures` (NO_FOLD by default). Each call is
        recorded as combine_hint built its members; batch_verdict itself runs, so the reason the hint prints is the real one."""
        calls, real = [], combine_train.batch_verdict

        def recording(members, m):
            calls.append([dict(x) for x in members])
            return real(members, m)
        out = io.StringIO()
        with unittest.mock.patch.object(combine_train, "read_measures", lambda _h: dict(measures or self.NO_FOLD)), \
                unittest.mock.patch.object(combine_train, "batch_verdict", side_effect=recording), contextlib.redirect_stdout(out):
            merge.combine_hint(self.co, host, trigger="a queue of 3 runs")
        return calls, out.getvalue()

    def test_a_reviewed_draft_with_a_lint_pass_holds_proof_so_k_counts_only_the_lane_lints(self):
        # The set is #7, #8 and #9 (#5 is the front). #7 is a reviewed draft whose lint PASS is on its head: it holds proof, so the verdict does not count it
        # as a lane lint (decision session-tiers, item 2). Two lane lints remain: k is 2, and the hint's reason is the verdict on two.
        host = self.host_for({5: None, 7: "PASS", 8: None, 9: None}, drafts={7})
        self.scope(host, {5: "no lint", 7: "ready", 8: "no lint", 9: "no lint"})
        calls, text = self.combine_read(host)
        self.assertIn("no train is built", text, "scope: the hint folded, so the reason under test is not the one printed: " + text)
        self.assertEqual(len(calls), 1, "scope: the verdict was not made once (%d calls): %s" % (len(calls), text))
        self.assertEqual([m["number"] for m in calls[0]], [7, 8, 9], "scope: the verdict's members are not #7, #8 and #9: %r" % (calls[0],))
        k = sum(1 for m in calls[0] if not m.get("proof"))
        self.assertEqual(k, 2, "the verdict counts %d members with no proof, want 2: the draft #7 holds a lint PASS, so it holds proof: %r" % (k, calls[0]))
        want = combine_train.batch_verdict([{"number": 8, "proof": False}, {"number": 9, "proof": False}], dict(self.NO_FOLD)).reason
        self.assertIn(want, text, "the hint's reason is not the verdict on two lane lints: want %r in %r" % (want, text))

    def test_two_lane_lints_in_the_set_count_two_in_the_verdict(self):
        # The control: #7 and #8 are lane lints, and the draft #9 has no PASS, so it is no member. k is 2 on the head too.
        host = self.host_for({5: None, 7: None, 8: None, 9: None}, drafts={9})
        self.scope(host, {5: "no lint", 7: "no lint", 8: "no lint", 9: "ready"})
        calls, text = self.combine_read(host)
        self.assertIn("no train is built", text, "scope: the hint folded, so the reason under test is not the one printed: " + text)
        self.assertEqual(len(calls), 1, "scope: the verdict was not made once (%d calls): %s" % (len(calls), text))
        self.assertEqual([m["number"] for m in calls[0]], [7, 8], "scope: the verdict's members are not #7 and #8: %r" % (calls[0],))
        want = combine_train.batch_verdict([{"number": 7, "proof": False}, {"number": 8, "proof": False}], dict(self.NO_FOLD)).reason
        self.assertIn(want, text, "the hint's reason is not the verdict on two lane lints: want %r in %r" % (want, text))



DAY_SECONDS = 86400

def iso_at(epoch):
    """-> the UTC time `epoch` as a GitHub timestamp: the form the comment window's cut and the comments' times are compared in."""
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(epoch))

class BatchVerdictQueueWait(unittest.TestCase):
    """Decision session-tiers, the batch test (owner, 19:56 CST Dec 16, 2026): a batch must beat the merge queue's wait and must not add runs.
    Under a merge_queue rule the verdict also compares the queue's wait for the members alone with the batch's, and the queue runs of each. One queue
    run is timed by the rebuild median (a stand-in: no queue run is timed)."""

    @staticmethod
    def values(window, ahead, clash=0.1, rebuild=600.0):
        """measures with a merge queue of `window` builds at once and `ahead` entries that are no member."""
        return {"lint_seconds": 550.0, "clash_rate": clash, "rebuild_seconds": rebuild, "load": 0.1, "carried": {},
                "queue": {"window": window, "order": list(range(900, 900 + ahead)), "batches": []}}

    @staticmethod
    def members(count):
        return [{"number": n, "proof": False} for n in range(1, count + 1)]

    def test_the_batch_that_would_not_beat_the_queue_wait_goes_alone(self):
        # Three members, window 5, two entries ahead: the queue builds all five at once (1 run time), the batch needs a draft run then a queue run (2).
        v = combine_train.batch_verdict(self.members(3), self.values(window=5, ahead=2))
        self.assertFalse(v.fold, "scope-control: the lint terms alone fold this backlog, so the queue's wait is the only reason to go alone; the verdict folds: %s" % v.reason)
        self.assertIn("queue", v.reason, "the reason does not name the queue's wait: %s" % v.reason)

    def test_the_batch_that_adds_a_run_goes_alone(self):
        # Two members, a queue with room: alone two queue runs; the batch is a draft run, a queue run and the expected rebuild: more than two.
        v = combine_train.batch_verdict(self.members(2), self.values(window=5, ahead=0))
        self.assertFalse(v.fold, "a batch of two that adds a run folds: %s" % v.reason)
        self.assertIn("run", v.reason, "the reason does not name the runs: %s" % v.reason)

    def test_control_the_batch_that_beats_the_queue_wait_folds(self):
        # Six members, window 2, four entries ahead: alone ceil(10/2) = 5 run times, batch 1 + ceil(5/2) = 4 plus the expected rebuild 0.1, and 2.1 runs against 6.
        v = combine_train.batch_verdict(self.members(6), self.values(window=2, ahead=4))
        self.assertTrue(v.fold, "a batch that beats the queue's wait and adds no run goes alone: %s" % v.reason)

    def test_no_merge_queue_leaves_the_verdict_to_the_lint_terms(self):
        values = self.values(window=5, ahead=0)
        del values["queue"]
        v = combine_train.batch_verdict(self.members(3), values)
        self.assertTrue(v.fold, "with no merge queue the verdict adds a queue test: %s" % v.reason)

    def test_a_clean_history_still_tests_the_queue_wait(self):
        # Clash rate 0 leaves no rebuild time, and the one run time cancels out of the comparison, so the ruling still holds.
        v = combine_train.batch_verdict(self.members(3), self.values(window=5, ahead=2, clash=0, rebuild=None))
        self.assertFalse(v.fold, "a clash rate of 0 skips the queue's wait: %s" % v.reason)

    def test_control_a_clean_history_folds_a_batch_that_beats_the_wait(self):
        v = combine_train.batch_verdict(self.members(6), self.values(window=2, ahead=4, clash=0, rebuild=None))
        self.assertTrue(v.fold, "a batch that beats the wait goes alone on a clean history: %s" % v.reason)

    def test_entries_behind_queued_members_do_not_delay_them_alone(self):
        # The members are queued at positions 1 to 6 with six more behind: alone they end in 3 run times at window 2, not 6.
        values = self.values(window=2, ahead=0)
        values["queue"]["order"] = [1, 2, 3, 4, 5, 6] + list(range(900, 906))
        waited = combine_train.queue_wait(self.members(6), values)
        self.assertIn("6 alone end in about 30.00 min", waited["text"])


class QueueHintReads(Env):
    """What the queue hint reads, through combine_hint (its own call), on the real reader: merge.reviewed_read served by a PullsHost whose clock is
    FAKE_NOW. The repo-wide comment read starts at the newer of the oldest open pull request's creation and seven days back (comment_floor, hint_read).
    The hint reads no CI column (head_state) and no label event (reviewed_read's hint_days branches). The controls run reviewed_read with no hint: the
    window and those reads are the hint's alone. The asserts name what the reader sent or read, so the red runs on the old code are asserts."""

    def hint(self, host):
        """-> what combine_hint prints for `host`. A trigger is given, as queue_hint gives one, so the comment window applies."""
        host.now = lambda: FAKE_NOW  # comment_floor reads the host's clock: pinned, so the cut is one value on every run
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            merge.combine_hint(self.co, host, trigger="the CI queue holds 3 queued runs")
        return out.getvalue()

    def reviewed(self, host):
        """Control: the reviewed list with no hint, its own call."""
        host.now = lambda: FAKE_NOW
        merge.reviewed_read(host, None, ledger=[])

    @staticmethod
    def comment_reads(host):
        """-> the `since` of each repo-wide comment read the host made, in order."""
        return [fields.get("since") for rel, fields in host.list_calls if rel == "issues/comments"]

    def test_the_hint_reads_comments_from_seven_days_back_when_the_oldest_pull_request_is_older(self):
        old = iso_at(FAKE_NOW - 30 * DAY_SECONDS)
        cut = iso_at(FAKE_NOW - 7 * DAY_SECONDS)
        host = ReadyBatchReadsLint.host_for(self, {7: "PASS", 8: "PASS"}, created={7: old, 8: iso_at(FAKE_NOW - DAY_SECONDS)})
        self.hint(host)
        sent = self.comment_reads(host)
        self.assertEqual(len(sent), 1, "scope: the hint made %d repo-wide comment reads, want one: %r" % (len(sent), host.list_calls))
        self.assertLess(old, cut, "scope: the oldest pull request is not older than the window, so the floor is not in play")
        self.assertEqual(sent[0], cut, "the hint's comment read starts at %s, the oldest pull request's creation, not seven days back (%s)" % (sent[0], cut))

    def test_the_reviewed_list_reads_comments_from_the_oldest_pull_request_control(self):
        """Control, green on the old code and the new: the window is the hint's alone, so the reviewed list reads from the oldest creation."""
        old = iso_at(FAKE_NOW - 30 * DAY_SECONDS)
        host = ReadyBatchReadsLint.host_for(self, {7: "PASS", 8: "PASS"}, created={7: old, 8: iso_at(FAKE_NOW - DAY_SECONDS)})
        self.reviewed(host)
        self.assertEqual(self.comment_reads(host), [old], "the reviewed list's comment read did not start at the oldest pull request's creation %s: %r" % (old, host.list_calls))

    def test_the_hint_reads_from_the_oldest_creation_when_that_is_inside_the_window_control(self):
        """Control, green on both: an oldest pull request opened two days back is the newer bound, so the read starts at its creation."""
        young = iso_at(FAKE_NOW - 2 * DAY_SECONDS)
        host = ReadyBatchReadsLint.host_for(self, {7: "PASS"}, created={7: young})
        self.hint(host)
        self.assertEqual(self.comment_reads(host), [young], "the hint's comment read did not start at the oldest creation %s inside the window: %r" % (young, host.list_calls))

    def hint_fixture(self):
        """A ready head with a record and a lint PASS (#7: a CI column the reviewed list reads), and an open pull request with the batch label and no
        record (#9: a label event the reviewed list reads, since no record gives it a state the label rule skips)."""
        event = {"event": "labeled", "label": {"name": "batch"}, "created_at": iso_at(FAKE_NOW - DAY_SECONDS)}
        return ReadyBatchReadsLint.host_for(self, {7: "PASS"}, unrecorded=(9,), labels={9: ["batch"]}, events={9: [event]})

    def test_the_hint_reads_no_ci_column_and_no_label_event(self):
        host = self.hint_fixture()
        self.hint(host)
        self.assertIn("issues/comments", host.reads, "scope: the hint never reached the reader's comment read: %r" % (host.list_calls,))
        self.assertNotIn("commits/%s/check-runs" % head_of(7), host.reads, "the hint read the CI column of #7 (its check runs): %r" % (host.reads,))
        self.assertNotIn("issues/9/events", host.reads, "the hint read the label events of #9, which the hint judges no age by: %r" % (host.reads,))

    def test_the_reviewed_list_reads_the_ci_column_and_the_label_event_control(self):
        """Control, green on the old code and the new: the same fixture with no hint reads both."""
        host = self.hint_fixture()
        self.reviewed(host)
        self.assertIn("commits/%s/check-runs" % head_of(7), host.reads, "the reviewed list did not read the CI column of #7: %r" % (host.reads,))
        self.assertIn("issues/9/events", host.reads, "the reviewed list did not read the label events of #9: %r" % (host.reads,))

    def test_a_record_posted_today_puts_its_pull_request_in_the_hint_set(self):
        """#7 was opened forty days back and its record was posted two hours before the read, a lane lint still to run: it is in the set. #8 was opened an
        hour before the read, after the record, so a comment read that starts at the newest creation would hide the record."""
        host = ReadyBatchReadsLint.host_for(self, {7: None}, unrecorded=(8,), created={7: iso_at(FAKE_NOW - 40 * DAY_SECONDS), 8: iso_at(FAKE_NOW - 3600)},
                                            posted={7: iso_at(FAKE_NOW - 2 * 3600)}, filter_since=True)
        seen = []
        real = merge.ready_batch_numbers
        def watch(rows, pulls):
            seen.append(real(rows, pulls))
            return seen[-1]
        with unittest.mock.patch.object(merge, "ready_batch_numbers", watch):
            self.hint(host)
        self.assertEqual(len(seen), 1, "scope: the hint sorted its ready rows %d times, want once: %r" % (len(seen), host.list_calls))
        self.assertEqual(seen[0], [7], "the hint's set is %r, want [7]: the comment read dropped the record #7 posted today" % (seen[0],))

class RouteCostLine(Env):
    """The one stderr line a run ends with, `merge: gh calls N (owner A, App B; owner by phase: ...): <method> <route>: <count>, ...` (merge.route_cost_line), from a run that builds its own
    real Host, so the Host's route counts reach it: the gh shim answers, and the line counts the calls by route, biggest first. Not a GhHalf subclass:
    the GhHalf tests must not run twice."""
    set, calls = GhHalf.set, GhHalf.calls

    def setUp(self):
        super().setUp()
        gh_case_setup(self)

    def test_a_run_ends_with_one_stderr_line_of_gh_calls_by_route(self):
        self.set(checks_seq=[[("checks", "pass", "")]])
        out, err = io.StringIO(), io.StringIO()
        prior = os.getcwd()
        os.chdir(self.co)
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = merge.main(["--reviewed"])  # no host argument: main builds its own Host, and the line counts that Host's calls
        finally:
            os.chdir(prior)
        self.assertEqual(rc, 0, out.getvalue() + err.getvalue())
        lines = [x for x in err.getvalue().splitlines() if x.startswith("merge: gh calls ")]
        self.assertEqual(len(lines), 1, "a run that made gh calls printed %d gh-call lines on stderr, want one: %s" % (len(lines), err.getvalue()))
        self.assertEqual(err.getvalue().splitlines()[-1], lines[0], "the gh-call line is not the run's last stderr line: %s" % err.getvalue())
        m = re.fullmatch(r"merge: gh calls (\d+) \(owner (\d+), App (\d+); owner by phase: ([^()]*)\): ([A-Z]+ \S+: \d+(?:, [A-Z]+ \S+: \d+)*)", lines[0])
        self.assertIsNotNone(m, "the gh-call line is not `merge: gh calls N (owner A, App B; owner by phase: <name> k, ..., none j): <method> <route>: <count>, ...`: " + lines[0])
        total, owner, app = int(m.group(1)), int(m.group(2)), int(m.group(3))
        self.assertEqual(owner + app, total, "the owner's and the App's calls do not add up to the total %d: %s" % (total, lines[0]))
        self.assertEqual(app, 0, "a run with no App folder counted App calls: " + lines[0])
        phases = [(name, int(k)) for name, k in (p.rsplit(" ", 1) for p in m.group(4).split(", "))]
        self.assertEqual(phases[-1][0], "none", "the owner's calls by phase do not end with none: " + lines[0])
        self.assertEqual(sum(k for _n, k in phases), owner, "the owner's calls by phase do not add up to the owner's %d: %s" % (owner, lines[0]))
        named = [k for _n, k in phases[:-1]]
        self.assertEqual(named, sorted(named, reverse=True), "the phases are not biggest first: " + lines[0])
        started = set(re.findall(r"merge: phase (\S+): start", out.getvalue()))
        self.assertTrue({n for n, _k in phases[:-1]} <= started, "a phase in the line never started in this run: %s (started: %s)" % (lines[0], sorted(started)))
        routes = [(method, route, int(count)) for method, route, count in re.findall(r"([A-Z]+) (\S+?): (\d+)", m.group(5))]
        self.assertEqual(sum(c for _m, _r, c in routes), total, "the per-route counts do not add up to the total %d: %s" % (total, lines[0]))
        self.assertEqual([c for _m, _r, c in routes], sorted((c for _m, _r, c in routes), reverse=True), "the routes are not biggest first: " + lines[0])
        self.assertEqual(total, len(self.calls().splitlines()), "the line counts %d gh calls, the shim logged %d: %s" % (total, len(self.calls().splitlines()), lines[0]))

class RouteCostSplit(unittest.TestCase):
    """route_cost_line's split of a run's gh calls by who paid (the owner's login, or the App's token) and, for the owner's calls, by the phase each one was
    made in (merge.timed_phase). Each case makes its calls through Host.gh on a hand-built Host, with merge.sh answering from a list, so the counts are the
    ones a run keeps: an App call is `app=True`, and a refused App read is sent again as the owner by a second call, as Host.api does."""
    replies = RateLimitWait.replies  # merge.sh answers each gh call with the next reply (the last one again)
    FILES = ["api", "repos/o/r/pulls/7/files", "-X", "GET"]
    PULLS = ["api", "repos/o/r/pulls", "-X", "GET"]
    COMMENTS = ["api", "repos/o/r/issues/comments", "-X", "GET"]
    OK = (0, "[]")
    FORBIDDEN = (1, "HTTP/1.1 403 Forbidden\r\nContent-Type: application/json\r\n\r\n{\"message\":\"Resource not accessible by integration\"}")
    NET = (1, "error connecting to api.github.com")  # a network error: gh's retry takes it, up to NET_RETRIES times
    TOKEN = "ghs_test_split"

    def setUp(self):
        super().setUp()
        self.host = merge.Host(repo="o/r", pause=lambda s: None)

    @contextlib.contextmanager
    def phase(self, name):
        """merge.timed_phase, with its start and end lines kept out of the test's output."""
        with contextlib.redirect_stdout(io.StringIO()), merge.timed_phase(name):
            yield

    def line(self):
        return merge.route_cost_line([self.host])

    def test_the_line_splits_the_calls_by_who_paid_and_by_the_phase_of_each_owner_call(self):
        self.replies(self.OK)
        for _ in range(3):
            with self.phase("prove"):
                self.host.gh(self.FILES)
        for _ in range(2):
            with self.phase("lock"):
                self.host.gh(self.COMMENTS)
        self.host.gh(self.PULLS)  # the owner's, outside any phase
        with self.phase("prove"):
            for _ in range(2):
                self.host.gh(self.FILES, token=self.TOKEN, app=True)  # the App's, in the same phase: the owner's split leaves them out
        self.assertEqual(self.line(), "merge: gh calls 8 (owner 6, App 2; owner by phase: prove 3, lock 2, none 1): GET pulls/{n}/files: 5, GET issues/comments: 2, GET pulls: 1")

    def test_a_run_with_no_app_call_says_app_0(self):
        self.replies(self.OK)
        self.host.gh(self.PULLS)
        self.host.gh(self.PULLS)
        self.assertEqual(self.line(), "merge: gh calls 2 (owner 2, App 0; owner by phase: none 2): GET pulls: 2")

    def test_an_app_read_refused_and_sent_again_counts_once_as_app_and_once_as_owner(self):
        self.replies(self.FORBIDDEN, self.OK)
        self.host.gh(self.FILES, token=self.TOKEN, app=True)  # the App's reply is 403: gh does not send it again itself
        self.host.gh(self.FILES)  # sent again as the owner
        self.assertEqual(self.line(), "merge: gh calls 2 (owner 1, App 1; owner by phase: none 1): GET pulls/{n}/files: 2")

    def test_a_retried_call_counts_every_try_for_the_one_who_paid(self):
        self.replies(self.NET, self.NET, self.OK, self.NET, self.NET, self.OK)
        self.host.gh(self.PULLS)  # the owner's: two network errors, then a reply, so three calls
        self.host.gh(self.PULLS, token=self.TOKEN, app=True)  # the App's: three calls
        self.assertEqual(self.line(), "merge: gh calls 6 (owner 3, App 3; owner by phase: none 3): GET pulls: 6")

    def test_the_phases_are_listed_biggest_first_and_none_last(self):
        self.replies(self.OK)
        with self.phase("lock"):
            self.host.gh(self.FILES)
        with self.phase("prove"):
            for _ in range(4):
                self.host.gh(self.FILES)
        with self.phase("merge-call"):
            for _ in range(2):
                self.host.gh(self.FILES)
        self.host.gh(self.FILES)  # outside any phase
        self.assertEqual(self.line(), "merge: gh calls 8 (owner 8, App 0; owner by phase: prove 4, merge-call 2, lock 1, none 1): GET pulls/{n}/files: 8")

    def test_a_call_after_a_phase_ends_or_raises_counts_under_none(self):
        self.replies(self.OK)
        with self.phase("prove"):
            self.host.gh(self.PULLS)
            self.host.gh(self.PULLS)
        with self.assertRaises(RuntimeError):
            with self.phase("lock"):
                self.host.gh(self.PULLS)
                raise RuntimeError("the phase stopped")
        self.host.gh(self.PULLS)  # after the phase that stopped: no phase is active
        self.host.gh(self.PULLS)
        self.assertEqual(self.line(), "merge: gh calls 5 (owner 5, App 0; owner by phase: prove 2, lock 1, none 2): GET pulls: 5")

OWN_SESSION_LINK ="https://claude.ai/code/session_" + ROLE_SESSION[len("cse_"):]  # the link a session's pull request ends with: session_<x> for cse_<x> (hooks/override.py remote_session_id)
OWN_PR_BODY = "Small edit.\n\n" + OWN_SESSION_LINK + "\n"
OTHER_PR_BODY = "Small edit.\n\nhttps://claude.ai/code/session_another_session\n"







REMEDY_FORBIDDEN = ("git checkout", "git switch", "git stash", "git reset", "--force", "--admin", "--no-verify", "gh pr merge")  # acts a refusal never names (rule git-remedy-never-names-target)


class LocalConfirmNeedsProof(ScopedRepo, CloudSession):
    """A local `merge N --confirm` in a repo with a CI workflow on its base. The stamp says merge.requiredChecks "first-proof" (decision
    merge-needs-current-base): CI is live, so a local confirm needs a proof of the head, a green all-jobs-passed rollup or a lane-lint PASS that names the
    live head, as a cloud confirm does (lint_check runs before confirm there). Under "none" a repo merges with no CI read, workflow file or not
    (decision private-repos-no-ci); the cases that pin that are at the end of the class. Each case runs through the fake gh, as GhHalf does, and borrows
    GhHalf's helpers so GhHalf's own tests do not run twice."""
    set, calls, gh_host, go = GhHalf.set, GhHalf.calls, GhHalf.gh_host, GhHalf.go
    proven_parent = GhHalf.proven_parent

    def setUp(self):  # the cloud-session fixture, whose config dir keeps the live role file out of every case, then the fake-gh setup of GhHalf.setUp
        CloudSession.setUp(self)
        gh_case_setup(self)

    def workflow_base(self, parent_rows=None, required="first-proof"):
        """Main gains the checks workflow, and feat merges main as a lane's base merge does. The head is then the tool's clean base merge, so its proof
        is read on the parent: `parent_rows` are the check rows the parent answers (None: the default rows). `required` is the stamp's value on main.
        -> the head's sha, read from origin."""
        main_config = dict(CONFIG, merge=dict(CONFIG["merge"], requiredChecks=required, deadlineMinutes=60))  # the deadline covers the workflow's 50-minute job
        push_base(self, {".github/workflows/checks.yml": MAIN_WORKFLOW, ".github/stamp.json": json.dumps(main_config)})
        self.proven_parent(rows=parent_rows)
        self.assertEqual(sh(self.co, "git", "ls-tree", "--name-only", "origin/main", "--", ".github/workflows/checks.yml"), ".github/workflows/checks.yml",
                         "scope: main has no workflow file")
        self.assertEqual(sh(self.co, "git", "rev-parse", "origin/feat^2"), sh(self.co, "git", "rev-parse", "origin/main"), "scope: feat is not a clean merge of main")
        return self.head("feat")

    def local_go(self, required="first-proof", **kw):
        """A local confirm, as a computer runs it: CLAUDE_CODE_REMOTE and the session id are unset. One run, not run_merge's two steps: under
        "none" the stamp's head merges in the run that claims it (no second step), and a second run would read the merged pull request. -> (rc, output).
        Every case but the unknown-value one reads a stamp that the config accepts, so a refusal at config load fails the case here, not in its own assert."""
        with self.cloud(CLAUDE_CODE_REMOTE=None, CLAUDE_CODE_REMOTE_SESSION_ID=None):
            rc, out = self.run_merge_once("7", "--confirm", host=self.gh_host(required=required, **kw))
        self.assertNotIn("is not valid", out, f"the stamp's requiredChecks {required!r} was refused at config load, so no proof rule ran: " + out)
        return rc, out

    def local_draft_go(self, checks, runs, required=("all-jobs-passed",), workflow=False, **gh_state):
        """A local confirm of a draft PR, run as a computer runs it. On a computer merge.Host.ready runs `gh pr ready`, which this case does not run:
        the stand-in records each number it is asked to mark and answers ready. The base's stamp names the same
        list the host reads, so no defaults notice prints. `required` is a list of check names, or a stamp value ("first-proof", "none") taken as it is.
        `workflow` puts the draft workflow on the head, so the head owes a draft run. `gh_state` adds more fake-gh keys to the draft (runs_fail).
        -> (rc, output, marked numbers)."""
        required_value = required if isinstance(required, str) else list(required)
        put_base_config(self, json.dumps(dict(CONFIG, merge=dict(CONFIG["merge"], requiredChecks=required_value))))
        if workflow:
            self.on("feat", {".github/workflows/lane-touched-tests.yml": LANE_TOUCHED.read_text(encoding="utf-8")})
        self.set(draft=True, checks_seq=[checks], runs_seq=[runs], **gh_state)
        marked = []

        def mark_ready(n):
            marked.append(n)
            return True, ""
        host = self.gh_host(required=required_value)
        host.ready = mark_ready
        with self.cloud(CLAUDE_CODE_REMOTE=None, CLAUDE_CODE_REMOTE_SESSION_ID=None):
            rc, out = self.run_merge_once("7", "--confirm", host=host)
        return rc, out, marked

    def assert_remedy_is_clean(self, out):
        for fragment in REMEDY_FORBIDDEN:
            self.assertNotIn(fragment, out, f"the refusal names {fragment!r}, a target a refusal never names:\n" + out)

    def test_no_proof_refuses_under_first_proof_in_a_repo_with_a_workflow(self):
        self.workflow_base()
        self.set(checks_seq=[[("checks", "pass", "")]])  # a green check row, and no rollup and no lane-lint PASS
        rc, out = self.local_go()
        self.assertNotIn(MERGE_CALL, self.calls(), "a local confirm under none merged a head with no proof")
        self.assertEqual(rc, 1, out)
        self.assertIn("--lane-lint", out, "the refusal does not say to run the lint")
        self.assert_remedy_is_clean(out)

    def test_a_green_rollup_on_the_head_merges_under_first_proof(self):  # control: a green rollup is a proof
        self.workflow_base()
        self.set(checks_seq=[[("all-jobs-passed", "pass", ""), ("checks", "pass", "")]])
        rc, out = self.local_go()
        self.assertEqual(rc, 0, out)
        self.assertIn(MERGE_CALL, self.calls())

    def test_a_lane_lint_pass_lifts_a_pending_run_and_merges_under_first_proof(self):  # control: a lint PASS lifts a pending run
        head = self.workflow_base()
        self.set(checks_seq=[[("checks", "pass", "")]], runs_seq=[[("checks", "in_progress", "")]], issue_comments=[lint_comment(501, head, "PASS")])
        rc, out = self.local_go()
        self.assertEqual(rc, 0, out)
        self.assertIn(MERGE_CALL, self.calls())
        self.assertEqual(self.paused, [], "the pending run waited although a lane-lint PASS names the head")

    def test_a_lane_lint_pass_does_not_lift_a_red_run_under_first_proof(self):
        head = self.workflow_base()
        self.set(checks_seq=[[("checks", "pass", "")]], runs_seq=[[("checks", "completed", "failure")]], issue_comments=[lint_comment(501, head, "PASS")])
        rc, out = self.local_go()
        self.assertNotIn(MERGE_CALL, self.calls(), "a red run on the head merged beside a lane-lint PASS")
        self.assertEqual(rc, 1, out)

    def test_a_lane_lint_pass_on_an_older_head_refuses_under_first_proof(self):
        old = self.workflow_base()
        self.on("feat", {"docs/notes.md": "a note\n"})  # a commit of its own: no claim, and no clean merge of main
        self.assertNotEqual(self.head("feat"), old, "scope: feat did not move past the head the PASS names")
        self.set(checks_seq=[[("checks", "pass", "")]], issue_comments=[lint_comment(501, old, "PASS")])
        rc, out = self.local_go()
        self.assertNotIn(MERGE_CALL, self.calls(), "a lane-lint PASS on an older head merged the new head")
        self.assertEqual(rc, 1, out)

    def test_a_failed_run_read_refuses_as_unknown_under_first_proof(self):
        self.workflow_base()
        self.set(checks_seq=[[("checks", "pass", "")]], runs_fail="HTTP 404: Not Found")
        rc, out = self.local_go()
        self.assertNotIn(MERGE_CALL, self.calls(), "a failed run read let the merge go on")
        self.assertEqual(rc, 1, out)
        self.assertIn("unknown", out, "a failed run read did not read as unknown")

    def test_a_red_rollup_refuses_even_with_a_lane_lint_pass_under_first_proof(self):
        head = self.workflow_base()
        self.set(checks_seq=[[("all-jobs-passed", "fail", ""), ("checks", "pass", "")]], issue_comments=[lint_comment(501, head, "PASS")])
        rc, out = self.local_go()
        self.assertNotIn(MERGE_CALL, self.calls(), "a red all-jobs-passed rollup merged beside a lane-lint PASS")
        self.assertEqual(rc, 1, out)

    def test_a_pending_run_with_no_lane_lint_pass_refuses_with_the_remedy_under_first_proof(self):
        self.workflow_base()
        self.set(checks_seq=[[("checks", "pass", "")]], runs_seq=[[("checks", "in_progress", "")]])
        rc, out = self.local_go()
        self.assertNotIn(MERGE_CALL, self.calls(), "a pending run with no lane-lint PASS merged")
        self.assertEqual(rc, 1, out)
        self.assertIn("--lane-lint", out, "the refusal does not say to run the lint")
        self.assertIn("wait", out, "the refusal does not say to wait for the run")
        assert_shared_proof_wording(self, out)
        self.assert_remedy_is_clean(out)

    def test_a_pending_run_under_a_merge_queue_names_a_green_run_of_the_live_head_not_the_lint(self):
        """Under a merge queue only a green run of the live head counts (decision merge-needs-current-base), and a lane-lint PASS does not. So the
        refusal names that run and never tells the session to run `merge --lane-lint`. The head is a lane commit, not a base merge, so its own
        pending run is the proof the remedy is about (the case above keeps the lint remedy for a repo with no queue)."""
        put_base_config(self, json.dumps(dict(CONFIG, merge=dict(CONFIG["merge"], requiredChecks="first-proof"))))
        self.set(main_rules=QUEUE_RULES)
        self.on("feat", {"lane.txt": "lane work\n"})
        head = self.head("feat")
        self.set(checks_seq=[[("checks", "pass", "")]], runs_seq=[[("checks", "in_progress", "")]])
        self.assertIsNotNone(self.gh_host(required="first-proof").queue_rule(), "scope: main has no merge queue, so the refusal is not under one")
        rc, out = self.local_go()
        self.assertNotIn(MERGE_CALL, self.calls(), "a pending run under a merge queue merged")
        self.assertEqual(rc, 1, out)
        self.assertIn("a check is pending", out, "scope: the refusal does not name the pending run:\n" + out)
        self.assertNotIn("--lane-lint", out, "under a merge queue the refusal tells the session to run the lint, which proves nothing there:\n" + out)
        self.assertIn("green run", out, "under a merge queue the refusal does not name a green run:\n" + out)
        self.assertIn(head[:9], out, "under a merge queue the refusal does not name the live head %s:\n%s" % (head[:9], out))
        self.assert_remedy_is_clean(out)

    def test_a_green_rollup_on_the_parent_of_a_clean_merge_of_main_merges_under_first_proof(self):  # control: a green rollup on the carried proof is a proof
        self.workflow_base(parent_rows=[("all-jobs-passed", "pass", "")])
        self.set(checks_seq=[[("checks", "pass", "")]])
        rc, out = self.local_go()
        self.assertEqual(rc, 0, out)
        self.assertIn(MERGE_CALL, self.calls())

    def test_a_red_rollup_on_the_parent_of_a_clean_merge_of_main_refuses_under_first_proof(self):
        self.workflow_base(parent_rows=[("all-jobs-passed", "fail", "")])
        self.set(checks_seq=[[("checks", "pass", "")]])
        rc, out = self.local_go()
        self.assertNotIn(MERGE_CALL, self.calls(), "a red rollup under a clean merge of main merged")
        self.assertEqual(rc, 1, out)
        self.assert_remedy_is_clean(out)

    def test_a_repo_with_no_workflow_merges_on_a_lane_lint_pass_under_none(self):  # control: green on the old code
        put_base_config(self, json.dumps(dict(CONFIG, merge=dict(CONFIG["merge"], requiredChecks="none"))))  # a stamp that says none, and no workflow file
        self.set(checks_seq=[[("checks", "pass", "")]], issue_comments=[lint_comment(501, self.head("feat"))])  # under none the join needs a lane-lint comment that names the head (step pushdown-runs-child-lane-lint)
        self.assertEqual(sh(self.co, "git", "ls-tree", "--name-only", "origin/main", "--", ".github/workflows"), "", "scope: main has a workflow folder")
        rc, out = self.local_go(required="none")
        self.assertEqual(rc, 0, out)
        self.assertIn(MERGE_CALL, self.calls())

    def test_a_cloud_confirm_still_refuses_with_no_lane_lint_pass(self):  # control: a cloud confirm refuses before the lock
        head = self.workflow_base()
        self.set(checks_seq=[[("checks", "pass", "")]], issue_comments=[])  # the comment list reads, and no lane-lint PASS names the head
        with self.cloud():
            self.put_role("lane", step="feat")  # the cloud confirm needs a merge role, and it names its head with --head
            host = self.gh_host(required="first-proof")
            host.repo = merge.LANE_MERGE_REPO  # a lane merges in its own repo only
            rc, out = self.run_merge_once("7", "--confirm", "--head", head, host=host)
        self.assertEqual(rc, 1, out)
        self.assertIn("not ready to join", out, "the cloud confirm no longer refuses before the lock when no lane-lint PASS names the head: " + out)
        self.assertNotIn(MERGE_CALL, self.calls())

    def test_none_with_a_workflow_file_merges_on_a_lane_lint_pass_and_reads_no_ci_run(self):
        """Red on the branch head: the confirm asks for a proof when a workflow file sits on the base, whatever the stamp says. Under "none" no CI
        is read (decision private-repos-no-ci), so a red head with a lane-lint PASS merges on main. The PASS is owed under none (step pushdown-runs-child-lane-lint)."""
        head = self.workflow_base(required="none")
        self.set(checks_seq=[[("checks", "fail", "")]], runs_seq=[[("checks", "completed", "failure")]], issue_comments=[lint_comment(501, head)])  # a red head: a read would refuse it
        rc, out = self.local_go(required="none")
        self.assertEqual(rc, 0, out)
        self.assertIn(MERGE_CALL, self.calls(), "under none with a workflow file the confirm refused a head with no proof")
        # lint_check (owner pick 1025 b) reads the head's own check-runs and status once, to see whether CI already proved the head. Any other CI read is out.
        reads = [line for line in self.calls().splitlines() if ("check-runs" in line or "/status" in line or "actions/runs" in line) and f"commits/{head}/" not in line]
        self.assertEqual(reads, [], "under none the confirm read CI beyond the head's own check rows: a run, or something of main")

    def test_a_red_main_and_a_pending_head_with_a_lane_lint_pass_merge_under_first_proof(self):
        """Ruling own-merge-on-lint-pass and Q5 v: a lint-passed head merges at once, onto a red main too. Under first-proof no run of main is read
        (Host.base_state), so main's red run does not block the PASS lift."""
        head = self.workflow_base()
        self.set(checks_seq=[[("checks", "pass", "")]], runs_seq=[[("checks", "in_progress", "")]], issue_comments=[lint_comment(501, head, "PASS")],
                 base_runs=[main_run(901, "failure")], base_jobs={"901": [main_job("scope", "success"), main_job("checks", "failure", 20)]})
        rc, out = self.local_go()
        self.assertEqual(rc, 0, out)
        self.assertIn(MERGE_CALL, self.calls())
        self.assertNotIn("actions/runs branch=main", self.calls(), "under first-proof the confirm read main's runs, which no state of main may block")
        self.assertEqual(self.paused, [], "the pending head waited although a lane-lint PASS names it")

    def test_a_red_own_run_with_no_check_ran_beside_a_failed_workflow_refuses_above_a_green_proof(self):
        """The own head's state reads `red: no check ran ...; workflow checks: failure`. head_check_red drops any state
        that names NO_CHECK_RAN, so the failed run above a green proof merged. NO_CHECK_RAN may exempt a head only when it is the sole red entry."""
        self.workflow_base(parent_rows=[("all-jobs-passed", "pass", "")])  # the carried proof is green
        self.set(checks_seq=[[("all-jobs-passed", "skipping", ""), ("checks", "skipping", "")]], runs_seq=[[], [("checks", "completed", "failure")]])
        rc, out = self.local_go()
        self.assertNotIn(MERGE_CALL, self.calls(), "a failed own run above a green proof merged, because no check ran named it")
        self.assertEqual(rc, 1, out)
        self.assertIn("the own run of", out)
        self.assert_remedy_is_clean(out)

    def test_a_head_whose_every_check_skipped_with_no_failed_run_merges_above_a_green_proof(self):  # control: NO_CHECK_RAN alone is the draft's verdict
        self.workflow_base(parent_rows=[("all-jobs-passed", "pass", "")])
        self.set(checks_seq=[[("all-jobs-passed", "skipping", ""), ("checks", "skipping", "")]], runs_seq=[[]])
        rc, out = self.local_go()
        self.assertEqual(rc, 0, out)
        self.assertIn(MERGE_CALL, self.calls())

    def test_an_own_head_with_no_check_ran_and_a_skipped_run_merges_above_a_green_proof(self):
        """Red on the branch head: a draft's own head reads NO_CHECK_RAN and "workflow checks: skipped, no job ran" together, and
        head_check_red counts that pair as red, so the own-head check refuses the proven head. The own head's run list holds one real
        skipped run (the control above reads runs_seq=[[]] and never builds this shape). The proof read is the first run read, and it is empty."""
        self.workflow_base(parent_rows=[("all-jobs-passed", "pass", "")])  # the carried proof is green
        self.set(checks_seq=[[("all-jobs-passed", "skipping", ""), ("checks", "skipping", "")]], runs_seq=[[], [("checks", "completed", "skipped")]])
        rc, out = self.local_go()
        self.assertEqual(rc, 0, out)
        self.assertIn(MERGE_CALL, self.calls(), "the proven head was refused above a draft's skipped own run")

    def test_a_ready_head_whose_run_skipped_beside_a_passing_foreign_check_merges_above_a_green_proof(self):  # pin, main today: a ready head is not a draft, and its foreign row does not block a green proof
        self.workflow_base(parent_rows=[("all-jobs-passed", "pass", "")])  # the carried proof is green
        self.set(checks_seq=[[("all-jobs-passed", "skipping", ""), ("checks", "skipping", ""), ("dependabot", "pass", "")]], runs_seq=[[], [("checks", "completed", "skipped")]])
        rc, out = self.local_go()
        self.assertEqual(rc, 0, out)
        self.assertIn(MERGE_CALL, self.calls(), "a ready head with a skipped run and a passing foreign check was refused above a green proof:\n" + out)

    def test_a_ready_head_whose_run_skipped_with_no_proof_is_refused_as_no_check_ran(self):  # pin, main today: no foreign row, no proof, the "no check ran" refusal
        self.workflow_base()
        self.set(checks_seq=[[("all-jobs-passed", "skipping", ""), ("checks", "skipping", "")]], runs_seq=[[], [("checks", "completed", "skipped")]])
        rc, out = self.local_go()
        self.assertEqual(rc, 1, out)
        self.assertIn("no check ran", out, "a ready head with every check skipped and no proof was not refused as no check ran:\n" + out)
        self.assertNotIn(MERGE_CALL, self.calls())

    def test_a_ready_head_whose_run_skipped_beside_a_passing_foreign_check_with_no_proof_is_refused_as_pending(self):  # pin, main today: the foreign row turns the refusal to "pending", which names a run that never starts
        self.workflow_base()
        self.set(checks_seq=[[("all-jobs-passed", "skipping", ""), ("checks", "skipping", ""), ("dependabot", "pass", "")]], runs_seq=[[], [("checks", "completed", "skipped")]])
        rc, out = self.local_go()
        self.assertEqual(rc, 1, out)
        self.assertIn("a check is pending: all-jobs-passed", out, "a ready head with a passing foreign check and no proof was not refused as pending:\n" + out)
        self.assertNotIn(MERGE_CALL, self.calls())

    def test_a_draft_whose_checks_and_run_all_skipped_is_marked_ready(self):
        """Red on the branch head: a draft's head reads NO_CHECK_RAN with "workflow checks: skipped, no job ran" (its checks and its run both skip).
        head_check_red counts that pair as red, so draft_step stops before the ready mark. The stamp is a list, as a repo with a required job has."""
        rc, out, marked = self.local_draft_go(checks=[("all-jobs-passed", "skipping", ""), ("checks", "skipping", "")], runs=[("checks", "completed", "skipped")])
        self.assertEqual(rc, 0, out)
        self.assertEqual(marked, [7], "the draft whose checks and run all skipped did not go ready:\n" + out)
        self.assertNotIn(MERGE_CALL, self.calls())

    def test_a_draft_whose_run_skipped_beside_a_passing_foreign_check_is_marked_ready(self):
        """Red on the branch head: a draft's run skipped every job, as the draft guard means, and its head held one passing check row
        from another app (dependabot). classify adds NO_CHECK_RAN only when no row passed, so that row removed it, and the lone "workflow checks:
        skipped, no job ran" entry reads red, which head_check_red does not exempt. The draft is not a failure, so it must go ready."""
        rc, out, marked = self.local_draft_go(checks=[("checks", "skipping", ""), ("dependabot", "pass", "")], runs=[("checks", "completed", "skipped")],
                                              required=("checks",))
        self.assertEqual(marked, [7], "the draft whose run skipped beside a passing foreign check did not go ready:\n" + out)
        self.assertEqual(rc, 0, out)
        self.assertNotIn(MERGE_CALL, self.calls())

    def test_a_draft_whose_run_skipped_with_no_other_check_is_marked_ready(self):  # pin: the draft's own skipped checks and run, with no other row
        rc, out, marked = self.local_draft_go(checks=[("checks", "skipping", "")], runs=[("checks", "completed", "skipped")], required=("checks",))
        self.assertEqual(marked, [7], "the draft whose every check and run skipped did not go ready:\n" + out)
        self.assertEqual(rc, 0, out)

    def test_a_draft_whose_run_skipped_beside_a_passing_foreign_and_a_failed_check_stays_a_draft(self):  # pin, must stay red: a failing row is red beside the foreign pass
        rc, out, marked = self.local_draft_go(checks=[("checks", "skipping", ""), ("dependabot", "pass", ""), ("lint", "fail", "")],
                                              runs=[("checks", "completed", "skipped")], required=("checks",))
        self.assertEqual(rc, 1, out)
        self.assertIn("lint: fail", out, "the refusal does not name the failed check:\n" + out)
        self.assertEqual(marked, [], "a draft with a failed check beside a passing foreign check was marked ready:\n" + out)
        self.assertNotIn(MERGE_CALL, self.calls())

    def test_a_draft_with_a_failed_check_beside_a_skipped_run_stays_a_draft(self):  # control: a failed check is red beside the skipped pair
        rc, out, marked = self.local_draft_go(checks=[("all-jobs-passed", "skipping", ""), ("checks", "fail", "")], runs=[("checks", "completed", "skipped")])
        self.assertEqual(rc, 1, out)
        self.assertEqual(marked, [], "a draft with a failed check was marked ready:\n" + out)
        self.assertNotIn(MERGE_CALL, self.calls())

    def test_a_red_draft_run_refuses_the_ready_mark_under_first_proof(self):
        """Under first-proof the draft's head is judged by its all-jobs-passed rollup, as a local confirm judges it. The rollup is red, so the draft stays a draft."""
        rc, out, marked = self.local_draft_go(checks=[("all-jobs-passed", "fail", ""), ("checks", "pass", "")], runs=[], required="first-proof", workflow=True)
        self.assertEqual(marked, [], "a red draft run under first-proof did not refuse the ready mark:\n" + out)
        self.assertEqual(rc, 1, out)

    def test_an_unknown_draft_run_read_refuses_the_ready_mark_under_first_proof(self):
        """The draft's run list cannot be read under first-proof, so its verdict is unknown, and an unknown run is no proof of the head."""
        rc, out, marked = self.local_draft_go(checks=[("all-jobs-passed", "pass", ""), ("checks", "pass", "")], runs=[], required="first-proof",
                                              workflow=True, runs_fail="HTTP 404: Not Found")
        self.assertEqual(marked, [], "an unknown draft run under first-proof did not refuse the ready mark:\n" + out)
        self.assertEqual(rc, 1, out)

    def test_a_red_draft_check_does_not_refuse_the_ready_mark_under_none(self):  # control: green on the old code, which reads no check under none
        rc, out, marked = self.local_draft_go(checks=[("checks", "fail", "")], runs=[("checks", "completed", "failure")], required="none", workflow=True)
        self.assertEqual(marked, [7], "a red draft check under none refused the ready mark:\n" + out)
        self.assertEqual(rc, 0, out)

    def test_an_unreadable_carried_proof_with_a_lane_lint_pass_refuses_under_first_proof(self):
        """The carried proof could not be read, and a PASS names the live head. Deleting unread_proof means the lift
        does not apply to an unknown proof: the read that could not run is a Stop."""
        head = self.workflow_base()
        self.set(shown=[head], checks_seq=[[("all-jobs-passed", "pass", "")]], issue_comments=[lint_comment(501, head, "PASS")])  # the parent is not taught
        rc, out = self.local_go()
        self.assertNotIn(MERGE_CALL, self.calls(), "an unreadable proof was lifted by a lane-lint PASS and the head merged")
        self.assertEqual(rc, 1, out)
        self.assertIn("unknown", out)

    def test_an_unknown_required_checks_value_is_refused_at_config_load(self):  # control: green on the old code, which refuses every value it does not know
        put_base_config(self, json.dumps(dict(CONFIG, merge=dict(CONFIG["merge"], requiredChecks="first"))))
        self.set(checks_seq=[[("checks", "pass", "")]])
        with self.cloud(CLAUDE_CODE_REMOTE=None, CLAUDE_CODE_REMOTE_SESSION_ID=None):
            rc, out = self.run_merge_once("7", "--confirm", host=self.gh_host(required="first"))
        self.assertEqual(rc, 1, out)
        self.assertIn("requiredChecks", out, "the refusal does not name the stamp field")
        self.assertNotIn(MERGE_CALL, self.calls())




class LaneConfirmHead(CloudSession):
    """A lane's `merge <pr> --confirm` names the head its CI ran on (decision auto-mode-owner-acts). With no
    --head the confirm is refused before the lock, any claim or any write. The refusal names the --head flag, the way
    through, and never the live head (git-remedy-never-names-target). With --head set to the live head it proceeds.
    A session with no lane role is not checked here: MergeRoleCheck and Flow pin those paths."""

    def setUp(self):
        super().setUp()
        self.lane_setup()

    def assert_scope(self):
        """The case probes the lane branch, so the role it probes is read back first (P7). The read names the clone, not the process directory."""
        with self.cloud():
            self.assertEqual(merge.read_merge_role(self.co), "lane", "the case did not record the lane role it probes")

    def refused_without_head(self):
        """`merge 7 --confirm` with no --head in the lane's session: rc 1, a line on stderr, nothing merged. -> stderr"""
        self.assert_scope()
        rc, out, err = self.run_main("7", "--confirm")
        self.assertEqual(rc, 1, "a lane's confirm with no --head was not refused: " + out + err)
        self.assertFalse(getattr(self.host, "merged", False), "a lane's confirm with no --head merged")
        self.assertNotIn("Traceback", err)
        return err

    def test_a_confirm_with_no_head_is_refused_before_the_lock_claim_or_write(self):
        self.assert_scope()
        taken = []
        acquire = self.lock.acquire
        self.lock.acquire = lambda b, ttl: (taken.append(b), acquire(b, ttl))[1]
        refs = self.refs()
        rc, out, err = self.run_main("7", "--confirm")
        self.assertEqual(rc, 1, "a lane's confirm with no --head was not refused: " + out + err)
        self.assertEqual(taken, [], "the refused confirm took the lock")
        self.assertEqual(self.refs(), refs, "the refused confirm pushed a claim or took the lock")
        self.assertEqual(self.claims(), 0, "the refused confirm pushed a claim to main")
        self.assertEqual(self.worktrees(), 1, "the refused confirm left a worktree")
        self.assertFalse(getattr(self.host, "merged", False), out + err)
        self.assertNotIn("Traceback", err)

    def test_the_refusal_says_the_merge_needs_the_head_the_ci_ran_on(self):
        err = self.refused_without_head()
        self.assertRegex(err, r"(?i)needs the head the CI ran on", "the refusal does not say the merge needs the head the CI ran on")

    def test_the_refusal_names_the_head_flag_and_no_live_head(self):
        err = self.refused_without_head()
        head = self.head()
        self.assertIn("--head", err, "the refusal does not name the --head flag, the way through")
        self.assertNotIn("--confirm", err, "the refusal names the refused command's flag --confirm")
        self.assertNotRegex(err, r"\bmerge\s+[<\d]", "the refusal names the refused command, merge <pr>")
        self.assertNotIn(head[:7], err, "the refusal names the live head")
        self.assertNotRegex(err, r"[0-9a-f]{40}", "the refusal names a full sha")

    def test_a_confirm_with_the_live_head_flag_merges(self):
        # the control: the head flag is the way through, so the refusal above is the missing flag and nothing else
        self.assert_scope()
        rc, out, err = self.named_confirm()
        self.assertEqual(rc, 0, out + err)
        self.assertTrue(getattr(self.host, "merged", False), out + err)

REPO_ROOT = os.path.dirname(HERE)

# ------------------------------------------------------------------ the review record
# The review record is a comment on the pull request. `merge <pr> --review-record` prints it, a lane posts it, and `merge --reviewed` reads
# the records of the open pull requests. Every case builds its record with record_text(), the one literal copy of the form. A case reaches
# the new names of merge.py through review_fn, so each case fails on its own while a name is missing.

REVIEW_MARKER = "<!-- review-record -->"
REVIEW_CI_LINE = "CI: read live by merge --reviewed"
REVIEW_HEAD = "a1b2c3d4" * 5  # 40 hex characters
REVIEW_OLD_HEAD = "0f" * 20
REVIEW_PASS = ("Round 1: reviewer, sonnet, PASS",)
REVIEW_FAILED_THREE = ("Round 1: reviewer, sonnet, FAIL", "Round 2: reviewer, sonnet, FAIL", "Round 3: reviewer, opus, FAIL")
REVIEW_GRANT_TEXT = "#7, item 1 a, owner, 2026-11-08 06:08 CST"  # the Grant text of an old log with a fourth review pass: the fixtures' own pull request, and a real cite time
REVIEW_FLAGS = ("--round", "1:reviewer:sonnet:PASS")  # the record's own flags: no --kind (normal is the default) and no --guard (the one review path has none)
REVIEW_FOOTER = "\n\n---\n_Generated by [Claude Code](https://claude.ai/code)_"  # the footer a GitHub post carries, a lane's or the server's

def record_text(rounds=REVIEW_PASS, head=REVIEW_HEAD, kind=None, net="not owed", n=7, marker=REVIEW_MARKER, fix=(), grant=(), stale=()):
    """The record line by line, in the order the form gives. A keyword replaces one field, so a case changes only what it tests. `kind` None
    gives the form with no Kind line (normal is the default); a value is printed as written, so a case can build a stale record (`normal`,
    `delete-only`) or `docs-only`. `stale` holds lines an old record carried, such as `Guard or check: no`, placed where that line stood. `fix`
    holds the fix check lines, which follow the rounds and come before Net value. `grant` holds the Grant lines, which follow Head and come
    before the rounds."""
    kind_lines = [f"Kind: {kind}"] if kind is not None else []
    return "\n".join([marker, f"PR: #{n}", f"Head: {head}", *kind_lines, *stale,
                      *grant, *rounds, *fix, f"Net value: {net}", REVIEW_CI_LINE]) + "\n"

def fix_verifier_line(verdict="PASS", head=REVIEW_OLD_HEAD, role="reviewer", model=merge.REVIEW_FIX_GUARD_MODEL):
    """The one literal of the fix check line: the reviewed head the fix diff starts from, the role, the model and the verdict."""
    return f"Fix check: {head}, {role}, {model}, {verdict}"

def review_fn(test, name):
    """The merge.py name `name` (a function or a constant), or a failed case that says it is missing."""
    fn = getattr(merge, name, None)
    if fn is None:
        test.fail(f"merge.{name} is not defined")
    return fn

def parse_text(test, text):
    rec = review_fn(test, "parse_review")(text)
    test.assertIsNotNone(rec, "parse_review refused a well-formed record:\n" + text)
    return rec

def record_verdict(test, text, head=REVIEW_HEAD):
    """-> (state, why) of the record, as review_state gives them."""
    return review_fn(test, "review_state")(parse_text(test, text), head)

def record_state(test, text, head=REVIEW_HEAD):
    return record_verdict(test, text, head)[0]

def posted_body(test, out):
    """The record printed in `out`, from its marker line through its CI line: the text a lane posts."""
    lines = out.splitlines()
    test.assertIn(REVIEW_MARKER, lines, "no review record in the output:\n" + out)
    start = lines.index(REVIEW_MARKER)
    ends = [i for i in range(start, len(lines)) if lines[i].startswith("CI:")]
    test.assertTrue(ends, "the printed record has no CI line:\n" + out)
    return "\n".join(lines[start:ends[0] + 1]) + "\n"

def review_comment(cid, number, body, created="2026-10-02T00:00:00Z", updated=None):
    """A comment on issue or pull request `number`, as the repo-wide comment list gives it. `updated` is its updated_at; None means never edited."""
    return {"id": cid, "created_at": created, "updated_at": updated or created, "issue_url": f"https://api.github.com/repos/o/r/issues/{number}", "body": body}

UNPARSED_CID = 9051724  # the id of a review-record comment that does not parse; distinctive, so no other output line holds it
LANE_LINT_MARKER = "<!-- lane-lint -->"  # the first line of a lane's lint comment (decision lanes-run-no-full-ci-job); lint_body pins the rest of its form
OWNER = {"login": "o", "association": "OWNER"}  # the repo's owner, as a comment object names its author
NOT_OWNER = {"login": "mallory", "association": "NONE"}
SHIVINATE_MEMBER = {"login": "shivinate7", "association": "MEMBER"}  # the repo owner's login in an org repo: its comments read MEMBER
SHIVINATE_OWNER = {"login": "shivinate7", "association": "OWNER"}  # the same login in a personal repo
OTHER_MEMBER = {"login": "someone", "association": "MEMBER"}  # another member of the org
FALLBACK_MEMBER = {"login": GH_FALLBACK_LOGIN, "association": "MEMBER"}  # the owner's fallback login (hooks/shared_names.py): its comments read MEMBER in an org repo too
SHIVINATE_COLLABORATOR = {"login": "shivinate7", "association": "COLLABORATOR"}  # the owner's login given access to a repo of an org it is not a member of
FALLBACK_COLLABORATOR = {"login": GH_FALLBACK_LOGIN, "association": "COLLABORATOR"}  # the owner's fallback login, given access the same way
OTHER_COLLABORATOR = {"login": "someone", "association": "COLLABORATOR"}  # another collaborator

def lint_body(head, verdict="PASS", n=7):
    """The one literal of a lane-lint comment: the marker, the pull request, the head the lint read, and its verdict."""
    return "\n".join([LANE_LINT_MARKER, f"PR: #{n}", f"Head: {head}", f"Result: {verdict}"]) + "\n"

def assert_shared_proof_wording(test, out):
    """A remedy that names the lane lint says first that a green CI run of the head is the proof, and that with no merge queue, on a computer,
    the lint is another way (ruling own-cloud-lint-goes-to-ci). It also says that where no CI run can prove the head the lane lint is the proof,
    in the cloud too: that repo has no other. One home: every refusal case that reads such a remedy asks it."""
    text = " ".join(out.split()).lower()
    test.assertIn("green ci run of this head", text, "the remedy does not name a green CI run of this head as the proof: " + out)
    test.assertIn("no merge queue", text, "the remedy does not say the lint is a way only with no merge queue: " + out)
    test.assertIn("on a computer", text, "the remedy does not say the lint is a way only on a computer: " + out)
    only = [s for s in re.split(r"(?<=\.)\s+", text) if re.search(r"where no ci run can prove (the|this) head", s)]
    test.assertTrue(only, "the remedy does not say what proves a head where no CI run can prove the head: " + out)
    test.assertTrue(any("lint" in s and "on a computer" not in s for s in only),
                    "the sentence for a head that no CI run can prove does not name the lane lint, or limits it to a computer: " + out)

def lint_comment(cid, head, verdict="PASS", n=7, by=OWNER):
    """A comment on pull request n as the repo-wide issue comment list gives it: its body and its author."""
    return {"id": cid, "created_at": "2026-10-02T00:00:00Z", "issue_url": f"https://api.github.com/repos/o/r/issues/{n}",
            "body": lint_body(head, verdict, n), "user": {"login": by["login"]}, "author_association": by["association"]}

def lint_of(n, head):
    """The lane-lint PASS of pull request n at `head`, as the comment list gives it. A done pull request needs one (decision lanes-run-no-full-ci-job)."""
    return lint_comment(500 + n, head, n=n)

def list_line(test, out, n):
    """The one `merge --reviewed` line for pull request n."""
    lines = [l for l in out.splitlines() if l.startswith(f"#{n} ")]
    test.assertEqual(len(lines), 1, f"want one line for #{n}:\n" + out)
    return lines[0]

REVIEW_FIX_PASS = (REVIEW_OLD_HEAD, "reviewer", merge.REVIEW_FIX_GUARD_MODEL, "PASS")  # the parsed fix check tuple: reviewed head, role, model, verdict; every fix check runs on that model (owner item 444 a)
REVIEW_FIX_FAIL = (REVIEW_OLD_HEAD, "reviewer", merge.REVIEW_FIX_GUARD_MODEL, "FAIL")
# A replacement pull request (live head REVIEW_HEAD) names its source in its body. Its source is #6: the record and the lane lint of
# #6's head carry to the replacement when the two heads hold the same tree. Trees are compared, never heads (step review-carries-by-tree).
REPLACES_SOURCE = 6
REPLACES_BODY = "Replaces #6\n\nThe same change, re-cut as a new commit.\n"
SOURCE_HEAD = "3a" * 20  # the source's head: the Head of its record and the head its lint read
SOURCE_TREE = "7c" * 20  # the tree of SOURCE_HEAD, which the replacement holds too when it is a re-cut
OTHER_TREE = "9d" * 20  # a tree no record reviewed

def fix_state(test, fix, **kw):
    """-> (state, why) of a record built without a fix line, with `fix` set on its parsed dict. review_state runs without the parser, so a
    case tests the fix rule alone."""
    rec = parse_text(test, record_text(**kw))
    rec["fix"] = fix
    return review_fn(test, "review_state")(rec, REVIEW_HEAD)

def reprint(test, rec):
    """review_body of a parsed record. The parser's `grant` key is left out: review_body prints no Grant line, so the record must hold none."""
    test.assertIsNone(rec["grant"], "a record with a Grant line cannot be printed again")
    return review_fn(test, "review_body")(**{k: v for k, v in rec.items() if k != "grant"})

def body_of(test, rounds, net, **fields):
    """review_body for pull request 7 at REVIEW_HEAD, with `fields` (kind, fix) and no guard. A merge.py that still takes a guard
    argument fails here by name, before any call that would pass it one."""
    fn = review_fn(test, "review_body")
    test.assertNotIn("guard", inspect.signature(fn).parameters, "merge.review_body still takes a guard argument, so it prints the old form")
    return fn(7, REVIEW_HEAD, rounds, net, **fields)

class ReviewEnv(Env):
    """The review-record cases' flags and records. The run helpers (run_args, assert_usage_error) are Env's. No test lives here."""

    def flags(self, *extra):
        """The review flags, with --head set to the live head of the feature branch, then `extra`."""
        return (*REVIEW_FLAGS, "--head", self.head(), *extra)

    def record_host(self, *comments, head=REVIEW_HEAD, files=None, **reads):
        """A host whose pull request 7 is at `head`, with the repo's review record comments in the order given, oldest first, and the files given
        (default: one non-guard file). `reads` are PullsHost's other scripted reads, such as commits and compares."""
        return PullsHost([batch_pull(7, head)], {}, comments=comments, files=files, **reads)

    def git_commit(self, parent, changes, *more_parents, tree=None, message="fixture"):
        """-> the sha of a commit whose tree is `parent`'s tree with `changes` ({path: text}) written over it, and whose parents are `parent`
        then `more_parents`. The tree is built in an index of this run's folder, so the checkout's own files and index stay as they are.
        `tree`, when given, is the tree the commit holds, and `changes` is not read: a case that needs git's own merge tree names it."""
        env = {**os.environ, "GIT_INDEX_FILE": os.path.join(self.t, "fixture.index"), "GIT_AUTHOR_NAME": "fixture", "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
               "GIT_COMMITTER_NAME": "fixture", "GIT_COMMITTER_EMAIL": "fixture@example.invalid"}

        def git_in(*cmd, text=None):
            r = subprocess.run(cmd, cwd=self.co, env=env, input=text, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, f"the fixture's {cmd[1]} failed:\n{r.stderr}")
            return r.stdout.strip()

        if tree is None:
            git_in("git", "read-tree", parent)
            if changes:  # one hash-object and one update-index for all the changes: five git processes a commit, whatever its change count
                names = [os.path.join(self.t, "fixture.blob.%d" % i) for i in range(len(changes))]
                for name, text in zip(names, changes.values()):
                    put(name, text)
                blobs = git_in("git", "hash-object", "-w", "--no-filters", *names).split()
                git_in("git", "update-index", *(arg for blob, path in zip(blobs, changes)
                                                for arg in ("--add", "--cacheinfo", f"100644,{blob},{path}")))
            tree = git_in("git", "write-tree")
        parents = [arg for p in (parent, *more_parents) for arg in ("-p", p)]
        return git_in("git", "commit-tree", tree, *parents, "-m", message)

    def is_ancestor(self, a, b):
        """True when commit `a` is an ancestor of `b` in the checkout."""
        return subprocess.run(["git", "merge-base", "--is-ancestor", a, b], cwd=self.co, capture_output=True).returncode == 0

    def real_commits(self):
        """Real commits, pushed to origin, so a read of their objects finds what a real repo would. origin's main is `seed` before the fixture and
        `main3` after it; main, main2 and main3 are its plain commits. `fixed` is a head whose fix diff started at `pre`. `feat` is a branch off
        `seed` that is not on main. Each merge has `fixed` first, except where its name says otherwise: `clean` and `clean2` are git's clean merges
        of main and main2, `edited` is the clean merge plus one file, `conflicted` is a conflict with main3 resolved by hand, `stacked` merges
        `feat`, and `octopus` has three parents. `plain` is a commit on `fixed`, `clean_plain` a commit on `clean`, and `after_plain` a clean merge
        of main on `plain`. `empty` and `clean_empty` add a commit with no change on `fixed` and on `clean`. -> the shas by name, with `parents` and
        `trees` for each (git's own answers), `on_main`, the compare answers on main, and `on_stack`, the compare answers of `feat` (the second parent
        of `stacked`) on feat-base, which holds `feat`, and on main, which does not."""
        sh(self.co, "git", "fetch", "-q", "origin")
        seed = sh(self.co, "git", "rev-parse", "origin/main")
        pre = self.git_commit(seed, {"p.txt": "p\n"})
        fixed = self.git_commit(pre, {"a.txt": "a\n"})
        main = self.git_commit(seed, {"b.txt": "b\n"})
        main2 = self.git_commit(main, {"c.txt": "c\n"})
        main3 = self.git_commit(main2, {"a.txt": "m\n"})
        feat = self.git_commit(seed, {"d.txt": "d\n"})
        plain = self.git_commit(fixed, {"e.txt": "e\n"})
        clean = self.git_commit(fixed, {"b.txt": "b\n"}, main)
        clean2 = self.git_commit(clean, {"c.txt": "c\n"}, main2)
        clean_plain = self.git_commit(clean, {"f.txt": "f\n"})
        after_plain = self.git_commit(plain, {"b.txt": "b\n"}, main)
        edited = self.git_commit(fixed, {"b.txt": "b\n", "x.txt": "x\n"}, main)
        conflicted = self.git_commit(fixed, {"a.txt": "resolved\n", "b.txt": "b\n", "c.txt": "c\n"}, main3)
        stacked = self.git_commit(fixed, {"d.txt": "d\n"}, feat)
        octopus = self.git_commit(fixed, {"b.txt": "b\n"}, main, seed)
        empty = self.git_commit(fixed, {})
        clean_empty = self.git_commit(clean, {})
        names = dict(seed=seed, pre=pre, fixed=fixed, main=main, main2=main2, main3=main3, feat=feat, plain=plain, clean=clean, clean2=clean2,
                     clean_plain=clean_plain, after_plain=after_plain, edited=edited, conflicted=conflicted, stacked=stacked, octopus=octopus,
                     empty=empty, clean_empty=clean_empty)
        pushes = [f"{sha}:refs/heads/fixture-{name}" for name, sha in names.items()]
        sh(self.co, "git", "push", "-q", "origin", *pushes, f"{main3}:refs/heads/main", f"{feat}:refs/heads/feat-base")
        sh(self.co, "git", "fetch", "-q", "origin")
        shas = list(names.values())
        parents = {c: sh(self.co, "git", "log", "-1", "--format=%P", c).split() for c in shas}
        trees = {c: sh(self.co, "git", "rev-parse", f"{c}^{{tree}}") for c in shas}
        on_main = {(c, "main"): ("identical" if c == main3 else "ahead") for c in shas if self.is_ancestor(c, "origin/main")}
        for name, p1, p2, merged in (("clean", fixed, main, clean), ("clean2", clean, main2, clean2), ("stacked", fixed, feat, stacked),
                                     ("after_plain", plain, main, after_plain)):
            r = subprocess.run(["git", "merge-tree", "--write-tree", p1, p2], cwd=self.co, capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.split()[:1]), (0, [trees[merged]]), f"the fixture's {name} merge is not git's clean merge")
        r = subprocess.run(["git", "merge-tree", "--write-tree", fixed, main], cwd=self.co, capture_output=True, text=True)
        self.assertNotEqual(r.stdout.split()[:1], [trees[edited]], "the fixture's edited merge has git's clean merge tree")
        r = subprocess.run(["git", "merge-tree", "--write-tree", fixed, main3], cwd=self.co, capture_output=True, text=True)
        self.assertEqual(r.returncode, 1, "the fixture's hand-resolved merge does not conflict with main3 in git")
        # on_stack is scripted as GitHub answers it: feat...feat-base reads identical, and feat...main reads diverged. The cases then never rely on
        # the host's default answer for either compare.
        self.assertEqual(sh(self.co, "git", "rev-parse", "origin/feat-base"), feat, "fixture: origin's feat-base is not feat, so on_stack is not true")
        self.assertFalse(self.is_ancestor(feat, "origin/main"), "fixture: feat is on origin's main, so on_stack's main answer is not true")
        on_stack = {(feat, "feat-base"): "identical", (feat, "main"): "diverged"}
        return types.SimpleNamespace(**names, parents=parents, trees=trees, on_main=on_main, on_stack=on_stack)

    def reviewed_host(self, fx, head, base="main", comments=None, more=(), compares=None, draft=False):
        """Pull request 7 at `head` on base `base`, with the repo's commits, trees and compares as `fx` gives them. The record is a PASS on fx.fixed
        with no fix line, and a lane-lint PASS names `head`: a done record reads done only with that lint at the live head (decision
        lanes-run-no-full-ci-job). Both are the defaults, unless `comments` is given. `more` holds the other open pull requests, as batch_pull gives them.
        `compares` replaces fx.on_main, for a case that reads a compare of another base. `draft` makes pull request 7 a reviewed draft (batch_pull's flag)."""
        if comments is None:
            comments = [review_comment(1, 7, record_text(head=fx.fixed, rounds=REVIEW_PASS)), lint_of(7, head)]
        compares = fx.on_main if compares is None else compares
        return PullsHost([batch_pull(7, head, base=base, draft=draft), *more], {}, comments=comments, commits=fx.parents, trees=fx.trees, compares=compares)

    def reviewed_line(self, host, head, state, msg):
        """-> the output of `merge --reviewed`, after one check: pull request 7's line names `head` and reads `state`."""
        rc, out, err = self.run_args("--reviewed", host=host)
        self.assertEqual(rc, 0, out + err)
        line = list_line(self, out, 7)
        self.assertRegex(line, rf"^#7 feat7 {head[:9]} {state}: ", msg)
        return out

    def main_only_clone(self):
        """A clone of origin that holds main's history alone, as a single-branch clone does: the commits of the other branches are absent until a fetch.
        --no-local makes git send only the objects reachable from main, where a local clone would copy every object of origin."""
        path = os.path.join(self.t, "main-only")
        sh(self.t, "git", "clone", "-q", "--no-local", "--single-branch", "--branch", "main", self.bare, path)
        return path

    def has_commit(self, cwd, sha):
        """True when the checkout at `cwd` holds `sha` as a commit."""
        return subprocess.run(["git", "-C", cwd, "cat-file", "-e", f"{sha}^{{commit}}"], capture_output=True).returncode == 0

    def facts(self, fx, shas):
        """Add the parents and trees of `shas` to fx, from git's own answers in this checkout."""
        for line in sh(self.co, "git", "log", "--no-walk=unsorted", "--format=%H %P %T", *shas).splitlines():
            sha, *parents, tree = line.split()
            fx.parents[sha], fx.trees[sha] = parents, tree

    def git_merged(self, a, b):
        """-> (rc, tree) of git's own merge of a and b in the checkout, as merge-tree --write-tree answers it: the first word is the tree. `b` is
        passed as the product code passes it: a conflicted merge's tree names the labels given, so a case passes the ref name the product reads main by."""
        r = subprocess.run(["git", "merge-tree", "--write-tree", a, b], cwd=self.co, capture_output=True, text=True)
        words = r.stdout.split()
        return r.returncode, (words[0] if words else None)

    def main_tip(self):
        """The tip of main as the product code reads it: origin/main in the host checkout (refs/remotes/origin/<base>)."""
        return sh(self.co, "git", "rev-parse", "origin/main")

    def merge_carry_fixture(self):
        """Real commits in the checkout, at small size, for the merge-tree carry. `H` is the record's head: it adds a.txt to the seed. `M` is main's
        tip: it adds b.txt to the seed, and is pushed to origin main and fetched, so refs/remotes/origin/main reads M (the ref the merge reads main's
        tip from). `L` is the live head, a re-cut off M whose tree is git's clean merge of H and M (the shape of #3429 and #3435, at small size). `L2`
        is L plus one file. `Hc` changes b.txt, so git's merge of Hc and M conflicts, and `Lc` holds that conflicted tree, merged by the ref name the carry reads main by (git writes the names into its conflict markers). `H_eq` is off the seed and
        holds H's tree. Each premise is read from git's own answers and asserted here, so a red case never rests on a wrong fixture."""
        def tree(c):
            return sh(self.co, "git", "rev-parse", f"{c}^{{tree}}")

        seed = sh(self.co, "git", "rev-parse", "origin/main")
        H = self.git_commit(seed, {"a.txt": "record head\n"}, message="fixture: record head")
        M = self.git_commit(seed, {"b.txt": "main moved\n"}, message="fixture: main moved")
        Hc = self.git_commit(seed, {"b.txt": "record changes b\n"}, message="fixture: record changes b")
        sh(self.co, "git", "push", "-q", "origin", f"{M}:refs/heads/main")
        sh(self.co, "git", "fetch", "-q", "origin")
        self.assertEqual(self.main_tip(), M, "fixture: origin/main is not the main tip M")
        rc, merged = self.git_merged(H, M)
        self.assertEqual(rc, 0, "fixture: git's merge of the record's Head and main is not clean")
        L = self.git_commit(M, {"a.txt": "record head\n"}, message="fixture: re-cut of H on M")
        self.assertEqual(tree(L), merged, "fixture: the tree of L is not git's merge of H and M")
        self.assertNotEqual(tree(L), tree(H), "fixture: L holds H's own tree, so the carry is an equal-tree one")
        L2 = self.git_commit(M, {"a.txt": "record head\n", "x.txt": "extra\n"}, message="fixture: re-cut of H on M, plus x")
        self.assertEqual(sh(self.co, "git", "diff-tree", "-r", "--name-only", merged, tree(L2)), "x.txt", "fixture: L2 is not git's merge plus x.txt")
        rc, conflicted = self.git_merged(Hc, "refs/remotes/origin/main")
        self.assertEqual(rc, 1, "fixture: git's merge of Hc and main does not conflict")
        Lc = self.git_commit(M, {}, tree=conflicted, message="fixture: conflicted merge tree")
        H_eq = self.git_commit(seed, {"a.txt": "record head\n"}, message="fixture: record head, re-cut with an equal tree")
        self.assertEqual(tree(H_eq), tree(H), "fixture: H_eq does not hold H's tree")
        commits = [seed, H, M, Hc, L, L2, Lc, H_eq]
        self.assertEqual(len(set(commits)), len(commits), "fixture: two commits of the fixture share a sha, so one stands for both")
        fx = types.SimpleNamespace(parents={}, trees={}, H=H, M=M, Hc=Hc, L=L, L2=L2, Lc=Lc, H_eq=H_eq, merged=merged)
        self.facts(fx, commits)
        return fx

    def stale_tip_fixture(self, fx):
        """The remote's main moves to M2 by a direct update of the bare origin's ref, after M2 reaches the bare on a side ref. No push to main
        runs from this checkout, so its own refs/remotes/origin/main stays at M, as a host checkout reads it before its next fetch.
        -> (M2, L): L is a live head, a commit off M2 whose tree is git's clean merge of H and M2."""
        M2 = self.git_commit(fx.M, {"c.txt": "main moved again\n"}, message="fixture: main moved again")
        sh(self.co, "git", "push", "-q", self.bare, f"{M2}:refs/heads/fixture-m2")
        sh(self.co, "git", "--git-dir", self.bare, "update-ref", "refs/heads/main", M2)
        self.assertEqual(sh(self.co, "git", "ls-remote", self.bare, "refs/heads/main").split("\t")[0], M2, "fixture: the remote's main is not M2")
        self.assertEqual(self.main_tip(), fx.M, "fixture: the checkout's origin/main moved, so it is not the stale tip the case needs")
        rc, merged = self.git_merged(fx.H, M2)
        self.assertEqual(rc, 0, "fixture: git's merge of the record's Head and M2 is not clean")
        L = self.git_commit(M2, {}, tree=merged, message="fixture: re-cut of H on the moved main")
        self.facts(fx, [M2, L])
        return M2, L

    def remote_main_gone(self):
        """Origin's main ref is deleted on the bare origin, so the refspec fetch_main_once makes (`+refs/heads/main:...`) exits non-zero, while the
        checkout's own refs/remotes/origin/main keeps the tip it had. Other branches still fetch. -> that tip. The premises are asserted here."""
        tip = self.main_tip()
        sh(self.co, "git", "--git-dir", self.bare, "update-ref", "-d", "refs/heads/main")
        r = subprocess.run(["git", "fetch", "-q", "origin", "+refs/heads/main:refs/remotes/origin/main"], cwd=self.co, capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0, "fixture: the fetch of main succeeds after main is deleted on origin")
        self.assertEqual(self.main_tip(), tip, "fixture: a failed fetch moved the checkout's origin/main")
        return tip

    def count_main_fetches(self):
        """Count each `git fetch` of main's refspec, the one fetch_main_once makes, and let every call through. -> the list of the counted argv."""
        calls, real = [], merge.git

        def git(root, *a, **k):
            if a[:2] == ("fetch", "-q") and any(x.startswith("+refs/heads/main:") for x in a):
                calls.append(a)
            return real(root, *a, **k)

        patch = unittest.mock.patch.object(merge, "git", git)
        patch.start()
        self.addCleanup(patch.stop)
        return calls

    def fork_merge(self, fx):
        """-> the sha of a merge of main into a commit off the reviewed head, which only this checkout holds: it is never pushed, so origin lacks it
        and a main-only clone cannot read it. The merge's tree is git's clean merge of its parents. Its parents and trees go into fx."""
        fork = self.git_commit(fx.fixed, {"g.txt": "g\n"})
        live = self.git_commit(fork, {"b.txt": "b\n"}, fx.main)
        self.facts(fx, [fork, live])
        return live

    def clean_merges_after_fixed(self, fx, n):
        """-> the shas of n clean merges of main after fx.fixed, oldest first. Main's k-th commit adds m<k>.txt to main's (k-1)-th, and merge k
        joins it to the merge before, adding the same file, so git's merge of the two is clean and its tree is that sum. The compares say each
        main commit holds, as the scripted answers do elsewhere. Adds the parents, trees and compares of each commit to fx."""
        heads, mains, main = [fx.fixed], [], fx.seed
        for k in range(1, n + 1):
            main = self.git_commit(main, {f"m{k}.txt": f"{k}\n"})
            mains.append(main)
            heads.append(self.git_commit(heads[-1], {f"m{k}.txt": f"{k}\n"}, main))
        self.facts(fx, mains + heads[1:])
        for m in mains:
            fx.on_main[(m, "main")] = "ahead"
        return heads[1:]

    def base_tip(self, sha):
        """Move origin's main to `sha`. real_commits leaves main at main3, and `clean` conflicts with main3 (both add a.txt), so a case that needs
        a clean merge of main moves main to main2: main moved on after the record's merge, and git's merge of main2 with the clean merge is clean."""
        sh(self.co, "git", "push", "-q", "-f", "origin", f"{sha}:refs/heads/main")
        sh(self.co, "git", "fetch", "-q", "origin")

    def base_without_kinds(self, fx):
        """Move origin's main to a commit on main3 whose stamp config has no record kinds, so the base claims nothing (claim_only). -> its sha."""
        no_kinds = self.git_commit(fx.main3, {".github/stamp.json": json.dumps(dict(CONFIG, kinds=[]))})
        self.base_tip(no_kinds)
        return no_kinds

    def claim_over(self, parent, changes, message="Claim record numbers\n\nRecord-claim: D-002", more_parents=()):
        """-> the sha of a commit over `parent`: its tree is the one git_commit builds for `changes`, and its message is a claim commit's (a Record-claim
        trailer, which claim_only reads) unless `message` names another. `more_parents` follow `parent`. The tree is git_commit's, so the fixture
        stays one home; only the message and the parents differ."""
        plain = self.git_commit(parent, changes)
        tree = sh(self.co, "git", "rev-parse", f"{plain}^{{tree}}")
        parents = [arg for p in (parent, *more_parents) for arg in ("-p", p)]
        return sh(self.co, "git", "commit-tree", tree, *parents, "-m", message)

    def page_over(self, parent, changes=None, message=merge.PAGE_SUBJECT):
        """-> the sha of a records-page commit over `parent`: one parent, and the records page alone changed unless `changes` names more. Its
        subject is PAGE_SUBJECT, the subject page_only reads; `message` replaces it for a case that needs another."""
        return self.claim_over(parent, changes or {merge.RECORDS_PAGE: "records page, rebuilt\n"}, message=message)


ACCEPT_AT = "2026-11-15 01:50 CST"  # the time an old record's Owner accepted line carried; no record reads it now



def hex_head(c):
    """A full 40-hex head: one hex digit repeated, so each pull request of a case has its own."""
    return c * 40

def green():
    return [batch_run("checks", "completed", "success")]

def running():
    return [batch_run("checks", "in_progress")]

def record_of(n, head, rounds=REVIEW_PASS, net="not owed"):
    """The review record comment of pull request n at `head`, as the repo's comment list gives it."""
    return review_comment(n, n, record_text(n=n, head=head, rounds=rounds, net=net))


REAL_INVOKE_MODEL = decision_watch.invoke_model  # captured at import, before the test base swaps in its stub
REAL_RUN = decision_watch._nowindow.run  # captured at import, before the test base wraps it


def base_model_stub(prompt, *args, **kwargs):
    """decision_watch.invoke_model for every test, unless the test opts back in to REAL_INVOKE_MODEL: no subprocess, and the merge
    reads the call as UNKNOWN."""
    return None, "stubbed by the test base"


class ModelStarted(BaseException):
    """Raised when a test would start `claude -p`. A BaseException, so the judge's `except Exception` cannot turn it into UNKNOWN."""


def is_claude_start(args):
    """True when args starts `claude`, judged by the program's base name: decision_watch._program hands a full path when claude is on PATH,
    and a bare-name match misses that start."""
    return _test_standin.program_named(args, "claude")


def guarded_run(args, **kwargs):
    """decision_watch._nowindow.run with `claude` refused: a test that tries it fails with ModelStarted."""
    if is_claude_start(args):
        raise ModelStarted("a test started `claude -p`: patch decision_watch.invoke_model, or opt in to REAL_INVOKE_MODEL")
    return REAL_RUN(args, **kwargs)


def install_model_guard():
    """The test base: every test in this file gets base_model_stub and guarded_run, whatever its base class. setUpModule calls it, and so
    do the two child-process branches under __main__, which run merge.main with no unittest run."""
    unittest.mock.patch.object(decision_watch, "invoke_model", base_model_stub).start()
    unittest.mock.patch.object(decision_watch._nowindow, "run", guarded_run).start()
    unittest.addModuleCleanup(unittest.mock.patch.stopall)


def setUpModule():
    install_model_guard()
    cpu_wait.start_quiet()  # the ready checks' CPU wait returns at once here: a live wait reads this host's load and has no time cap
    disk_floor.start_clear()  # the ready checks refuse a full disk: a live floor reads this host's drives, so the module stands it in


class ModelGuard(unittest.TestCase):
    """The model guard that setUpModule installs, checked in this file's own process. A family file inherits this class, so the
    setUpModule of that file is checked the same way."""

    def test_the_model_stub_and_the_claude_guard_are_in_place(self):
        # Without setUpModule, decision_watch.invoke_model is the real function, and it starts `claude -p` through _nowindow.run.
        # The identity asserts read names only, so a red run starts no program.
        self.assertIs(decision_watch.invoke_model, base_model_stub,
                      "decision_watch.invoke_model is not the test base's stub, so a case could start claude -p")
        self.assertIs(decision_watch._nowindow.run, guarded_run, "decision_watch._nowindow.run is not the claude guard")


BATCH_BEGIN, BATCH_END = "<!-- batch-freeze:begin -->", "<!-- batch-freeze:end -->"  # the marker lines of a batch pull request's frozen block


LINT_STATES = {  # what ci-job answers for the batch head's lint, as ci_job_run returns it: state, lines, log, liftable
    "pass": ("pass", [], [], False),
    "fail": ("fail", ["FAIL: lint-marker"], [], False),
    "unknown": ("unknown", ["unknown: lint-marker"], [], True),
}

def load_stand_in(case, per_cpu=None, limit=None, reads=None):
    """Stands the brake's CPU reading in for `case`: `per_cpu` is the 5-minute load per CPU (None is unread, which judges ok), `limit` the
    Busy limit the reading is judged by (the darwin row, on every platform), and the brake mode is normal. Each read of the load appends
    to `reads` when given. The patches end with the case (addCleanup), so the live load is never read by a case that does not ask for it."""
    def read():
        if reads is not None:
            reads.append("load")
        return per_cpu

    def mode():
        if reads is not None:
            reads.append("mode")
        return guard_load_brake.MODE_NORMAL
    stand_ins = [("read_load_per_cpu", read), ("brake_mode", mode)]
    if limit is not None:
        stand_ins.append(("cpu_limit", lambda platform=None, mode=None: limit))
    for name, stand_in in stand_ins:
        patch = unittest.mock.patch.object(guard_load_brake, name, stand_in)
        patch.start()
        case.addCleanup(patch.stop)

class DraftReady(CloudSession):
    """A lane's draft, as merge --confirm readies it: the ready checks run first, and the mark ready follows only when they pass. The
    draft step never merges, so a failing check or a refused mark leaves the draft as it is. Each case's first assert names the
    behaviour it claims, so its red names the cause. The batch cases of this class were retired with the batch flags (act 4).
    This class holds the helpers alone: the cases are DraftReady in merge/test_merge_ready_pass.py, which inherits it."""

    def setUp(self):
        super().setUp()
        self.heads = {}  # lane PR number -> its head sha on origin, as lane() leaves it
        self.check_reads = []  # one (tree, lane pushes so far) per ready check the run made: ready_check_answers appends it
        load_stand_in(self)  # the ready run judges the CPU: unread, so every case here runs as it did before the judge read the load

    def lane(self, n, page=False, claim=False, debt=False, files=None, plain=False, workflow=False):
        """Lane PR #n: a branch on origin with one commit of its own, off origin/main, and an open pull request in the host. -> its head sha.
        debt: the commit adds a debt record, which gives the records page a row. The generator reads the layout's folders, so only a debt
        makes a page here: without one the generator writes nothing, and the page is current whatever the head holds.
        page: the commit also carries the records page the merge tool would write for its tree, so the page is current.
        claim: the commit is a Record-claim for D-002, as a lane that claims a number is.
        files: {path: text} the commit adds before any generator runs. plain: the commit also carries the plain run's pages (the records page
        and the catalog), as the ready pass's rebuild would write them for its tree.
        workflow: the commit adds the draft workflow lane-touched-tests.yml, so the head owes a draft run."""
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", f"lane-{n}", "origin/main")
        put(os.path.join(o, "lanes", f"{n}.txt"), f"lane {n}\n")
        for rel, text in (files or {}).items():
            put_lf(os.path.join(o, *rel.split("/")), text)
        msg = f"lane {n}"
        if debt:
            put(os.path.join(o, "debts", "gap-one.md"), DEBT_TEXT)
        if workflow:
            put(os.path.join(o, ".github", "workflows", "lane-touched-tests.yml"), LANE_TOUCHED.read_text(encoding="utf-8"))
        if claim:
            put(os.path.join(o, "docs/decisions/second.md"), record("D-002", "second"))
            msg = "Claim record numbers\n\nRecord-claim: D-002"
        sh(o, "git", "add", "-A")
        if page:
            sh(o, sys.executable, merge.RECORDS, "--root", o, "--records-only")
            sh(o, "git", "add", "-A")
        if plain:
            sh(o, sys.executable, merge.RECORDS, "--root", o)
            sh(o, "git", "add", "-A")
        sh(o, "git", "commit", "-q", "-m", msg)
        sh(o, "git", "push", "-q", "origin", f"lane-{n}")
        self.record_pushes()  # after the lane's own push, so a case counts only the pushes the run makes
        self.host.add_pr(n, f"lane-{n}")
        self.heads[n] = self.head(f"lane-{n}")
        return self.heads[n]

    def ready_checks_on_main(self):
        """origin's main names one ready check, so a draft confirm must run it before the ready mark (merge.readyChecks)."""
        put_base_config(self, json.dumps(dict(CONFIG, merge=dict(CONFIG["merge"], readyChecks=["check invariants"]))))

    @contextlib.contextmanager
    def ready_check_answers(self, checks_state, generator=False, events=None, keys=None):
        """merge.ci_job_run answers a ready check (its --pinned run) with LINT_STATES[checks_state]. The temp tree lives in this run's folder.
        generator: the Hook catalog check step answers with the generator's own --check, run in the ready tree (generator_check), not with
        checks_state. events: a list that each ready check's answer appends to, as ("ready", its step name), in the order the checks ran.
        keys: a list that each ready check's answer appends to, as the inputs of the rerun cache key that bin/ci-job cache_key reads for
        the run: the head it keys on (CI_JOB_HEAD_SHA, else HEAD of the tree), HEAD's parents and message, HEAD's tree, and the sha of the
        base the run names (--base, resolved). The worktree's path and the environment are not in the key, so neither is recorded.
        Yields the --pinned calls the run made, so a case reads whether a ready check ran."""
        ran = []

        def answer(wt, *args, **kw):
            if "--pinned" in args:
                ran.append(args)
                if events is not None and "--step" in args:
                    events.append(("ready", args[args.index("--step") + 1]))
                self.check_reads.append((sh(wt, "git", "rev-parse", "HEAD^{tree}"), self.lane_pushes()))  # the tree the check reads, and the lane's pushes before it
                if keys is not None and "--base" in args:
                    base = args[args.index("--base") + 1]
                    keys.append((kw.get("head_sha") or sh(wt, "git", "rev-parse", "HEAD"), sh(wt, "git", "show", "-s", "--format=%P%n%B", "HEAD"),
                                 sh(wt, "git", "rev-parse", "HEAD^{tree}"), sh(wt, "git", "rev-parse", base)))
                state = LINT_STATES[checks_state]
                if generator and "--step" in args and args[args.index("--step") + 1] == "Hook catalog check":
                    state = self.generator_check(wt)
                if state[0] == "pass" and kw.get("raw") is not None:  # ci-job prints one PASS line per step it ran: a declared step with no line reads unknown
                    kw["raw"].extend("PASS %s: ok" % args[i + 1] for i, arg in enumerate(args) if arg == "--step")
                return state
            return LINT_STATES["pass"]
        with unittest.mock.patch.object(merge, "ci_job_run", side_effect=answer), \
                unittest.mock.patch.object(tempfile, "tempdir", self.run_dir):
            yield ran

    def record_pushes(self):
        """origin's pre-receive hook appends each ref update to pushes.log in the bare repo, where the push lands, so a case counts the
        pushes the run made. The hook accepts every push: a refusal is a case's own (refuse_pushes)."""
        hook = os.path.join(self.bare, "hooks", "pre-receive")
        put_lf(hook, "#!/bin/sh\nwhile read old new ref; do\n  echo \"$ref $new\" >> pushes.log\ndone\nexit 0\n")
        os.chmod(hook, 0o755)

    def lane_pushes(self, n=101):
        """The shas pushed to lane n's branch on origin, in the order they landed (record_pushes). [] before any is recorded."""
        try:
            with open(os.path.join(self.bare, "pushes.log"), encoding="utf-8") as f:
                rows = [line.split() for line in f if line.strip()]
        except FileNotFoundError:
            return []
        return [new for ref, new in rows if ref == f"refs/heads/lane-{n}"]

    def parents(self, sha):
        """The parents of commit sha, in order."""
        sh(self.co, "git", "fetch", "-q", "origin")
        return sh(self.co, "git", "rev-list", "--parents", "-n", "1", sha).split()[1:]

    def ready_run(self):
        """`merge 101 --ready`, the lane's one act on its draft. -> (rc, stdout and stderr together)."""
        rc, out, err = self.run_args("101", "--ready")
        return rc, out + err

    # A draft that lacks main's tip, where the two edits to shared.txt merge cleanly. The lane edits the top line; main, once the lane
    # branches off it, edits the bottom line. So main's new commit touches a file the pull request touches.
    SHARED = "shared.txt"
    SHARED_LANE = "TOP\nmiddle\nbottom\n"
    SHARED_MAIN = "top\nmiddle\nBOTTOM\n"

    def shared_lane(self, n=101, page=False, debt=False):
        """Lane #n, which edits the top line of shared.txt. main holds the file before the lane branches off it. -> the lane's head."""
        self.main_moves({self.SHARED: b"top\nmiddle\nbottom\n"})  # bytes: put writes them as given, so main holds LF on Windows as the lane's put_lf does
        return self.lane(n, files={self.SHARED: self.SHARED_LANE}, page=page, debt=debt)

    def main_shares_a_file(self):
        """main gains a commit that edits the bottom line of shared.txt, the file the lane edits: a clean merge with the lane."""
        self.main_moves({self.SHARED: self.SHARED_MAIN.encode()})  # bytes, as in shared_lane

    def touched(self, base, head):
        """The files `head` changes since `base`, as a set."""
        return set(sh(self.co, "git", "diff", "--name-only", base, head).split())

    def covered_by_draft_run(self, verdict):
        """The host reads `verdict` for the one ready row, check invariants, as Host.draft_ready_rows does for a head whose draft run ran it."""
        self.host.draft_ready_rows = lambda sha, groups: {"check invariants": (verdict, job_link(4300, 1))}

    # The ready pass refuses unless the draft run passed on the head. The draft run is the rows the judge reads on info["head"]:
    # the touched job and the test jobs, the Linux leg's `run (ubuntu-latest)` among them.
    def draft_run_rows_on_lane_draft(self, rows, n=101, workflow=False, files=None):
        """Lane draft n, a draft, with the draft-run rows of its head set to `rows` (the real judge reads them). `workflow` puts the draft
        workflow in the head's tree, and `files` adds {path: text} to it (lane()). -> the head's sha."""
        head = self.lane(n, workflow=workflow, files=files)
        self.host.batch_pulls[n]["draft"] = True
        self.host.draft_rows = {head: rows}
        return head

    # The draft run is judged on the head the pull request keeps, but only this tool's own page commits sit above a head: a records page the
    # generator writes under the page subject, and a clean merge of the base (proven_head, the one reader of which head a PR's checks prove).
    # A green run on the lane commit stands under the tool's own page, so a retry that finds the page pushed asks for no second draft run.

    def green_rows(self):
        return [draft_row("touched"), draft_row("run (ubuntu-latest)", job=3)]

    def page_over_lane(self, n, changes=None, generate=True, message=merge.PAGE_SUBJECT):
        """Lane n's branch gets one commit more, pushed to origin. generate: the commit is the tool's own records page, the commit
        RecordsEnv.tool_page writes over the head (`changes` join it before the rebuild). Otherwise it is a commit by hand: `changes` as
        written, under `message`. -> the new head."""
        sh(self.co, "git", "fetch", "-q", "origin")  # the lane commit was made in the other clone: this clone reads it from origin
        if generate:
            page = RecordsEnv.tool_page(self, self.head(f"lane-{n}"), changes=changes)
            sh(self.co, "git", "push", "-q", "origin", f"{page}:refs/heads/lane-{n}")
            return page
        o = self.other
        sh(o, "git", "fetch", "-q", "origin")
        sh(o, "git", "checkout", "-q", "-B", f"lane-{n}", "origin/" + f"lane-{n}")
        for rel, text in (changes or {}).items():
            put_lf(os.path.join(o, *rel.split("/")), text)
        sh(o, "git", "add", "-A")
        sh(o, "git", "commit", "-q", "-m", message)
        sh(o, "git", "push", "-q", "origin", f"lane-{n}")
        sh(self.co, "git", "fetch", "-q", "origin")
        return self.head(f"lane-{n}")

    def draft_on_top(self, n, lane_rows=None, page_rows=None, changes=None, generate=True, message=merge.PAGE_SUBJECT, debt=True):
        """Lane n: a draft with the draft workflow, its lane commit (with a debt, so the generator has a row to write), and one commit more on
        top (page_over_lane). The draft run rows are scripted per head; None leaves a head with no rows. -> (lane head, top head)."""
        lane = self.lane(n, workflow=True, debt=debt)
        top = self.page_over_lane(n, changes=changes, generate=generate, message=message)
        self.host.batch_pulls[n]["draft"] = True
        self.host.draft_rows = {sha: rows for sha, rows in ((lane, lane_rows), (top, page_rows)) if rows is not None}
        self.assertEqual(self.host.pr_info(n)["head"], top, "scope: the pull request's head is not the commit on top")
        return lane, top

    def assert_page_scope_on(self, top, parent):
        """Scope before subject: `top` is one commit over `parent`, its subject is PAGE_SUBJECT and the records page alone changed (RecordsEnv's
        assert_page_scope, the one home of that read)."""
        sh(self.co, "git", "fetch", "-q", "origin")
        RecordsEnv.assert_page_scope(self, top, parent)

    def ready_text(self):
        """`merge 101 --ready` with stdout and stderr in one stream, so the lines read in the order they printed. -> (rc, text)."""
        buf = io.StringIO()
        try:
            rc = self.run_merge("101", "--ready", stdout=buf, stderr=buf)[0]
        except SystemExit as e:
            rc = e.code
        return rc, buf.getvalue()

    def assert_refused_ready(self, rc, out, what):
        self.assertEqual(self.host.readies, [], f"{what}: the draft was marked ready: {out}")
        self.assertEqual(rc, 1, f"{what}: exited {rc}, not 1: {out}")
        self.assertTrue(self.host.batch_pulls[101]["draft"], f"{what}: the draft left draft: {out}")

    # The safety side: a commit that is not the tool's own page commit, on top of a green lane run, keeps the refusal. The mutants of these
    # cases read the head below the top commit (the first parent, or the second), and must go red.

    def debt_close_on_green_head(self, test_exit):
        """DebtRetire's close fixture, run on PR 7 of this class: feat deletes a debt whose Retire test exits with `test_exit`, and the host reads green CI."""
        DebtRetire.pr_on_debt(self, test_exit)
        DebtRetire.ci_closes_a_debt(self, "green")

    def spy_rebuilds(self, events, runs=None):
        """merge.rebuild_records appends ("rebuild",) to `events` at each rebuild of the records page, then runs the real rebuild. With `runs`, each
        generator run (merge.run_records) appends its caller: "write" for the records write (rebuild_records, or rebuild_pages' own write), "proof" for
        pages_generated, else the caller's name. Then it runs the real one."""
        real = merge.rebuild_records
        def rebuild(wt):
            events.append(("rebuild",))
            return real(wt)
        patch = unittest.mock.patch.object(merge, "rebuild_records", rebuild)
        patch.start()
        self.addCleanup(patch.stop)
        if runs is None:
            return
        real_run = merge.run_records
        def run(*args, **kwargs):
            caller = sys._getframe(1)  # the function that called run_records
            name = caller.f_code.co_name
            outer = caller.f_back.f_code.co_name if caller.f_back is not None else ""
            runs.append("write" if name == "rebuild_records" or (name == "write" and outer == "rebuild_pages") else "proof" if name == "pages_generated" else name)
            return real_run(*args, **kwargs)
        patch_run = unittest.mock.patch.object(merge, "run_records", run)
        patch_run.start()
        self.addCleanup(patch_run.stop)

    def page_citing_close(self):
        """PR 7 is a draft that deletes retire-target, whose Retire test exits 1. The head's records page still cites that debt."""
        self.ready_checks_on_main()
        DebtRetire.pr_on_debt(self, 1, page=True)
        self.host.draft = True
        self.assertIn("retire-target", sh(self.co, "git", "show", "origin/feat:docs/records.md"), "fixture: the head's records page does not cite the debt the close deletes")

    def run_draft_on_close(self, route, events):
        """`merge 7 <route>` on page_citing_close's draft, with each page rebuild, debt check and push logged in `events`. -> (rc, out, ran)."""
        DebtRetire.spy_checks(self, events)
        DebtRetire.spy_pushes(self, events)
        self.spy_rebuilds(events)
        with self.ready_check_answers("pass", events=events) as ran:
            rc, out = self.run_merge("7", route)
        return rc, out, ran

    def assert_page_pushed_before_the_debt_refusal(self, route):
        """The page goes out before the debt-close lint, and every ready check that needs no pushed page runs before the page goes out
        (run_ready_checks before the push, the debt row after it). Only the debt retire row needs the pushed page."""
        self.page_citing_close()
        events = []
        rc, out, ran = self.run_draft_on_close(route, events)
        self.assertTrue(ran, "scope: the ready checks made no ci-job call: " + out)
        self.assertIn("fail debt retire", out, "scope: the debt-close lint did not refuse the close: " + out)
        self.assertEqual(rc, 1, "scope: the draft exited %s, not 1: %s" % (rc, out))
        rebuilds = [i for i, e in enumerate(events) if e == ("rebuild",)]
        checks = [i for i, e in enumerate(events) if e == ("check", "debt")]
        self.assertTrue(rebuilds and checks, f"scope: the run did not both rebuild the page and run the debt check (run order: {events})")
        self.assertLess(rebuilds[0], checks[0], f"the records page was rebuilt after the debt-close check refused (run order: {events})")
        pushes = [i for i, e in enumerate(events) if e == ("push", "feat")]
        self.assertTrue(pushes, f"the rebuilt records page was not pushed before the debt-close lint refused, so the head keeps its cite of the deleted debt (run order: {events})")
        self.assertLess(pushes[0], checks[0], f"the rebuilt records page was pushed after the debt-close check refused (run order: {events})")
        ready = [i for i, e in enumerate(events) if e == ("ready", "check invariants")]
        self.assertTrue(ready, f"scope: the ready check of main did not run in the run (run order: {events})")
        self.assertLess(ready[0], pushes[0], f"a ready check that needs no pushed page ran after the records page was pushed (run order: {events})")

    def wait_with_quick_checks(self, checks_state):
        """Lane 101, a draft whose draft run is not finished, and readyChecks on main. `merge 101 --ready` runs with the ready checks answering
        `checks_state`. -> (rc, text in print order, the ready checks' ci-job calls, the events of the run)."""
        self.ready_checks_on_main()
        self.draft_run_rows_on_lane_draft([draft_row("touched", status="in_progress")], workflow=True)
        events = []
        with self.ready_check_answers(checks_state, events=events) as ran:
            rc, out = self.ready_text()
        return rc, out, ran, events

    def point_lane_at_base(self, name):
        """Lane #101 names `name` as its base: a branch of origin at main's tip, so the base exists. Call after lane(), which sets the pull request."""
        sh(self.other, "git", "fetch", "-q", "origin")
        sh(self.other, "git", "push", "-q", "origin", f"origin/main:refs/heads/{name}")  # a base other than the default, at main's tip
        self.host.batch_pulls[101]["base"] = name

    def busy_wait_with_quick_checks(self, checks_state="pass", touched="in_progress", checks_read=None, base=None, per_cpu=9.0):
        """wait_with_quick_checks on a Mac over the Busy limit: the load reads 9.0 per CPU against a limit of 4.0, and the CPU wait is a
        recorder. `touched` is the status of the lane-touched-tests row (in_progress: the draft run is not finished; completed: it passed).
        `checks_read` replaces the host's read of the `checks` run (Host.draft_ready_rows), for a case that names its answer.
        `base` names another base for the lane's pull request, for a case that runs on one (point_lane_at_base).
        `per_cpu` under the limit of 4.0 makes it an idle Mac.
        -> (rc, text in print order, the ready checks' ci-job calls, the caller of each CPU wait, the events of the run)."""
        self.ready_checks_on_main()
        self.draft_run_rows_on_lane_draft([draft_row("touched", status=touched)], workflow=True)
        if base is not None:
            self.assertNotEqual(base, CONFIG["defaultBranch"], "scope: the case names the default base, not another one")
            self.point_lane_at_base(base)
            self.assertEqual(self.host.batch_pulls[101]["base"], base, "scope: lane #101 does not name the base %s" % base)
        if checks_read is not None:
            self.host.draft_ready_rows = checks_read
        events = []
        waits = cpu_wait.Recorder(events)
        load_stand_in(self, per_cpu=per_cpu, limit=4.0)
        with cpu_wait.patched(waits), self.ready_check_answers(checks_state, events=events) as ran:
            rc, out = self.ready_text()
        return rc, out, ran, waits.callers, events

    def stale_waiting_lane(self):
        """Lane 101, a draft whose draft run is not finished, with a stale catalog on its head and the Hook catalog check on main. -> the head."""
        self.use_fake_generator()
        self.hook_catalog_check_on_main()
        return self.draft_run_rows_on_lane_draft([draft_row("touched", status="in_progress")], workflow=True,
                                                 files={"hooks/guard.sh": "echo guard\n", merge.CATALOG_PAGE: "stale catalog\n"})

    def waiting_run_keys(self, when, keys):
        """One `merge 101 --ready` while the draft run is not finished. The commit clock is the synthetic epoch second `when`, so two runs
        that differ only in `when` make commits that differ only in their dates. The ready checks' cache keys are appended to `keys`. -> the run's text."""
        date = f"@{when} +0000"
        with unittest.mock.patch.dict(os.environ, {"GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date}):
            with self.ready_check_answers("pass", generator=True, keys=keys) as ran:
                rc, out = self.ready_text()
        self.assertTrue(ran, "scope: the waiting ready checks made no ci-job call: " + out)
        self.assertEqual(rc, 1, "a draft run not finished exited %s, not 1: %s" % (rc, out))
        self.assertIn("is not finished, not a pass", out, "scope: the draft run was not refused as not finished: " + out)
        return out

    def waiting_stale_catalog_refusal(self, head):
        """`merge 101 --ready` on a draft whose draft run is not finished, with the ready checks answering pass. The check reads the tree the
        waiting pass leaves, which holds the catalog as it stood unless the pass rebuilt it. -> (rc, out): the case reads the page from it."""
        self.host.batch_pulls[101]["draft"] = True
        self.host.draft_rows = {head: [draft_row("touched", status="in_progress")]}
        with self.ready_check_answers("pass") as ran:
            rc, out = self.ready_text()
        self.assertTrue(ran, "scope: the waiting ready checks made no ci-job call: " + out)
        self.assertIn("is not finished, not a pass", out, "scope: the draft run was not refused as not finished: " + out)
        self.assertEqual(rc, 1, "a draft run not finished exited %s, not 1: %s" % (rc, out))
        self.assertEqual(self.lane_pushes(), [], "the waiting pass pushed to the lane: " + out)
        return rc, out

    # A lane cut before main dropped a generated page still tracks it. The page main no longer tracks is not rebuilt: nothing is committed for it,
    # one line says so, and the pass goes on. A page main still tracks is rebuilt as today. A base tree that cannot be read stops the pass.

    def main_keeps_pages(self, rels, text="old page\n"):
        """origin/main tracks each page in `rels`, so a lane cut now tracks them too: one commit on main, pushed to origin. Each page holds `text`."""
        o = self.other
        sh(o, "git", "fetch", "-q", "origin"); sh(o, "git", "checkout", "-q", "-B", "main", "origin/main")
        for rel in rels:
            put(os.path.join(o, *rel.split("/")), text)
        sh(o, "git", "add", "-A"); sh(o, "git", "commit", "-qm", "main keeps the generated pages"); sh(o, "git", "push", "-q", "origin", "main")

    def main_drops_pages(self, rels, start="origin/main"):
        """origin/main deletes each page in `rels`, as a base that no longer tracks them does: one commit, pushed to origin. `start`: the commit
        main's new commit sits on (a lane's head, when the lane edits a page main drops: a merge of the two would conflict)."""
        o = self.other
        sh(o, "git", "fetch", "-q", "origin"); sh(o, "git", "checkout", "-q", "-B", "main", start)
        sh(o, "git", "rm", "-q", *rels); sh(o, "git", "commit", "-qm", "main drops the generated pages"); sh(o, "git", "push", "-q", "origin", "main")

    def page_pushes(self, rel):
        """The shas pushed to lane 101 that change `rel`. A branch delete (merge's deleteBranch) is a push of the zero sha, which holds no commit to read."""
        return [s for s in self.lane_pushes() if s.strip("0") and rel in sh(self.co, "git", "diff-tree", "--no-commit-id", "--name-only", "-r", s).split()]

    def assert_lane_tracks_and_main_does_not(self, head, rels, tracks=False):
        """Scope before subject: the lane head tracks each page of `rels` and origin/main does not (`tracks`: origin/main tracks them too)."""
        sh(self.co, "git", "fetch", "-q", "origin")
        for rel in rels:
            self.assertEqual(sh(self.co, "git", "ls-tree", "--name-only", head, "--", rel), rel, f"scope: the lane head does not track {rel}")
            self.assertEqual(sh(self.co, "git", "ls-tree", "--name-only", "origin/main", "--", rel), rel if tracks else "", f"scope: origin/main tracks {rel} = {tracks} is not the fixture")

    def untracked_lane(self, rels=(merge.RECORDS_PAGE, hook_catalog.PAGE)):
        """Lane 101 on a stale debt, a green draft run, cut while main tracks `rels`; then main drops them. -> the lane head."""
        self.main_keeps_pages(rels)
        head = self.lane(101, debt=True, workflow=True)
        self.main_drops_pages(rels)
        self.host.batch_pulls[101]["draft"] = True
        self.host.draft_rows = {head: self.green_rows()}
        self.assert_lane_tracks_and_main_does_not(head, rels)
        return head

    def assert_failing_close_still_refused(self, route):
        """The debt-close lint's verdict holds whatever the order: the draft refuses, stays a draft, and nothing merges."""
        self.page_citing_close()
        rc, out, ran = self.run_draft_on_close(route, [])
        self.assertTrue(ran, "scope: the ready checks made no ci-job call: " + out)
        self.assertIn("fail debt retire", out, "the debt-close lint did not refuse a close whose Retire test is red: " + out)
        self.assertEqual(rc, 1, "the draft exited %s, not 1, with a red debt close: %s" % (rc, out))
        self.assertEqual(self.host.readies, [], "a draft whose debt close was refused was marked ready: " + out)
        self.assertTrue(self.host.draft, "a draft whose debt close was refused left draft: " + out)
        self.assertFalse(getattr(self.host, "merged", False), "a draft whose debt close was refused was merged: " + out)

    def use_fake_generator(self, catalog="catalog", concept=None):
        """RecordsEnv's fake generator for this case: the records page and the catalog are the fake's, rendered with `catalog` and `concept`
        (None: it writes no concept page)."""
        RecordsEnv.use_fake_records(self, catalog, concept)

    def hook_catalog_check_on_main(self):
        """origin's main names the Hook catalog check as its one ready check, so a draft confirm runs the generator's check before the ready mark."""
        put_base_config(self, json.dumps(dict(CONFIG, merge=dict(CONFIG["merge"], readyChecks=["Hook catalog check"]))))

    def generator_check(self, wt):
        """The answer of the Hook catalog check step: the --check of the head's own lint/hook_catalog.py, run in the ready tree, since the step runs
        the head's generator; the tool's copy answers for a head that carries none. -> (state, lines, log, liftable), as LINT_STATES."""
        own = os.path.join(wt, "lint", "hook_catalog.py")
        done = subprocess.run([sys.executable, own if os.path.isfile(own) else merge.RECORDS, "--root", wt, "--check"], capture_output=True, text=True)
        if done.returncode == 0:
            return LINT_STATES["pass"]
        return ("fail", ["FAIL: Hook catalog check"] + [l for l in (done.stdout + done.stderr).splitlines() if l.strip()], [], False)

    def commit_message(self, sha):
        """-> the full message of commit `sha`. The commit lands on origin by a push, so origin is fetched first."""
        sh(self.co, "git", "fetch", "-q", "origin")
        return sh(self.co, "git", "log", "-1", "--format=%B", sha)

    def pushed_files(self, sha):
        """-> the paths that commit `sha` changes, against its first parent."""
        return sh(self.co, "git", "diff-tree", "--no-commit-id", "--name-only", "-r", sha).split()

    def tracked_names(self, sha):
        """-> the paths commit `sha` tracks. The commit lands on origin by a push, so origin is fetched first."""
        sh(self.co, "git", "fetch", "-q", "origin")
        return sh(self.co, "git", "ls-tree", "-r", "--name-only", sha).split()

    def page_at(self, sha, path):
        """-> the text of `path` at commit or tree `sha`, read without a fetch: a fetch would move this clone's roadmap ref, which a case may set back by hand."""
        return sh(self.co, "git", "show", f"{sha}:{path}")

    def checked_page(self, path):
        """-> the text of `path` in the tree the last ready check read: the page the ready pass left, pushed or not."""
        return self.page_at(self.check_reads[-1][0], path)

    def verified_runs(self, sha):
        """-> the generator runs that the ready pass's Verified line of commit `sha` names, in the order written. None when the commit
        carries no such line, or more than one."""
        end = " -> each exited 0 and the tree changed"
        lines = [line for line in self.commit_message(sha).splitlines() if line.startswith("Verified: ") and line.endswith(end)]
        return lines[0][len("Verified: "):-len(end)].split("; ") if len(lines) == 1 else None

    # --ready by a standing cloud session. The standing check reads no session link of a ready pull request (owner, 13:01 CST Dec 17, 2026, "any PR, correct."; owner,
    # 18:15 CST Dec 19, 2026, "ya ok sg fix"), so --ready makes no claim that --confirm will refuse a body without the link.
    def ready_as(self, role, body, n=101):
        """`merge <n> --ready` as a cloud session that records `role` (None: no role file), on lane draft n whose body is `body`. -> (rc, stdout, stderr)."""
        self.lane(n)
        self.host.batch_pulls[n]["draft"] = True
        self.host.batch_pulls[n]["body"] = body
        if role is None:  # a subtest's earlier role file would otherwise still name a role here
            if os.path.exists(self.role_file):
                os.remove(self.role_file)
        elif role == "standing":  # ruling own-1009-b-lease-by-hand: a standing session holds its lease, and the roster file is no proof
            self.take_lease("coordinator")
            self.assert_reads_standing()
        else:
            self.put_role(role)
        return self.run_main(str(n), "--ready")

    def session_note(self, text):
        """The lines of `text` that carry this session's own link. The note is the only ready output that names it."""
        return [line for line in text.splitlines() if OWN_SESSION_LINK in line]

    # --ready on a draft whose head lacks main's tip, where the two edits to shared.txt merge cleanly. The head is kept: no merge of main
    # is made or pushed. The records page commit still goes on the head when the page is stale.

    def other_base_lane(self, checks, main_files=None, workflow=False):
        """Lane 101 cut before main moves, and a release branch at main's new tip, which the lane lacks: the lane's draft names release.
        checks: main declares the ready check first, so release carries it too. main_files: what main's new commit sets (None: main_moves' own
        path). workflow: the lane owes a draft run. -> the lane's head."""
        if checks:
            self.ready_checks_on_main()
        old = self.lane(101, workflow=workflow)
        self.main_moves(main_files)
        sh(self.other, "git", "push", "-q", "origin", "main:refs/heads/release")
        self.host.batch_pulls[101].update(base="release", draft=True)
        return old

    # A draft's --confirm runs the records step only: it pushes what the page needs and never a merge of main. The ready pull request is
    # left as it is, whatever main holds.

    # The draft step's guards: a --confirm that turns draft after its preview pushes no merge of main, and a head that is an ancestor of
    # main is kept. The turned-draft case is green on the current code and red under its named mutant.


# `merge --touches [--run RUN_ID] [--case TEXT]... [--file PATH]...`: the open pull requests that already touch a failing case or a named file.
# The incident's fixtures: red main run 42559512356 failed two brief-destructive-git cases, and open pull 2390 already fixes them.
# The run's record names no case. The two cases here are the ones the fix's patch edits the body of, so the names come from that patch.
TOUCH_RUN = "42559512356"
TOUCH_GUARD = "hooks/test_guard.py"
TOUCH_FIX = "fix-brief-destructive-git-windows"
TOUCH_CASE_A = "brief-destructive-git: a reset --hard in a scratch repo under a session scratchpad is allowed"
TOUCH_CASE_B = "brief-destructive-git: a brief whose scratch `git -C` segment is joined to a reset outside it is denied"
TOUCH_NONE = "no open pull request touches them."
TOUCH_UNKNOWN = f"unknown: no failing case read from run {TOUCH_RUN}; pass --case or --file"

def touch_sha(n):
    """The 40-hex head of open pull request n: its number, four digits, ten times over, so its first nine characters name it."""
    return f"{n:04d}" * 10

def touch_head(n, ref, state):
    """The start of the line `merge --touches` prints for pull request n: `#N HEADREF SHA9 draft|ready: `."""
    return f"#{n} {ref} {touch_sha(n)[:9]} {state}: "

def touch_pull(n, ref, draft=False):
    """An open pull request as `pages("pulls")` lists it, on the head branch `ref`."""
    return batch_pull(n, touch_sha(n), draft=draft, head_ref=ref)

def touch_file(path, *lines):
    """A changed file as `pulls/N/files` lists it: its path, and its patch made of `lines`, the diff's own lines."""
    return {"filename": path, "patch": "\n".join(lines) + "\n"}

def failed_case(name):
    """A failing case's line in a run's log, in the form hooks/test_guard.py prints: FAIL, the got and want verdicts, the tool, the case's name."""
    return "%s  %-6s(want %-6s)  [%-11s] %s" % ("FAIL", "allow", "deny", "Bash", name)

# #2390's patch for hooks/test_guard.py, as the fix made it: the two hunks that edit a failing case's body.
# Each case's name is on a context line, unchanged, and its body is in `-` and `+` lines. No `+` line names a failing case.
INCIDENT_PATCH = r"""@@ -21529,7 +21531,10 @@ add("brief-destructive-git: git stash list is a read and is allowed", "allow",
 add("brief-destructive-git: git status is allowed", "allow",
     tool="Agent", prompt="Run `git status`.", subagent_type="builder", model="sonnet")
 add("brief-destructive-git: a reset --hard in a scratch repo under a session scratchpad is allowed", "allow",
-    tool="Agent", prompt="Try it first: `git -C " + SCRATCH_REPO + " reset --hard`.",
+    tool="Agent", prompt="Try it first: `git -C '" + SCRATCH_REPO + "' reset --hard`.",
+    subagent_type="builder", model="sonnet")
+add("brief-destructive-git: a reset --hard in a scratch repo named with forward slashes is allowed", "allow",
+    tool="Agent", prompt="Try it first: `git -C " + SCRATCH_REPO.replace(os.sep, "/") + " reset --hard`.",
     subagent_type="builder", model="sonnet")
 add("brief-destructive-git: the brief's own allow paragraphs, as a test-author brief, are allowed", "allow",
     tool="Agent", prompt=BRIEF_ALLOW_PARAGRAPHS, subagent_type="test-author")
@@ -21564,7 +21569,7 @@ add("brief-destructive-git: builder brief that orders `git worktree remove x` is
     tool="Agent", prompt="Then run `git worktree remove x`.", subagent_type="builder", model="sonnet")
 add("brief-destructive-git: a brief whose scratch `git -C` segment is joined to a reset outside it is denied", "deny",
     BRIEF_DESTRUCTIVE, tool="Agent",
-    prompt="Compare: `git -C " + SCRATCH_REPO + " status && git reset --hard origin/main`.",
+    prompt="Compare: `git -C '" + SCRATCH_REPO + "' status && git reset --hard origin/main`.",
     subagent_type="builder", model="sonnet")
 add("brief-destructive-git: a reset under an inline ``` span line that is not a fence is denied", "deny",
     BRIEF_DESTRUCTIVE, tool="Agent", prompt="```git status```\nRun `git reset --hard origin/main`.",
"""


def incident_fix_files():
    """#2390's changed files: hooks/test_guard.py as its fix commit changed it, its failing cases' names on context lines."""
    return [touch_file(TOUCH_GUARD, *INCIDENT_PATCH.splitlines())]


def incident_host(plus_lines=False, **reads):
    """The open pulls of the incident, listed out of order: #2390 is the fix, and its patch is the one its commit made (incident_fix_files);
    #2401 is unrelated. `plus_lines` swaps #2390's patch for a synthetic one that adds both cases on `+` lines. Only tests of the `+`-line
    match and of the job reads use it. None of them claims to be the incident."""
    pulls = [touch_pull(2401, "docs-x"), touch_pull(2390, TOUCH_FIX)]
    fix = ([touch_file(TOUCH_GUARD, "@@ -1,1 +1,2 @@", f"+    {TOUCH_CASE_A}", f"+    {TOUCH_CASE_B}")] if plus_lines else incident_fix_files())
    files = {2390: fix, 2401: [touch_file("docs/x.md", "@@ -1,1 +1,1 @@", "+a docs line")]}
    return TouchesHost(pulls, files, **reads)

def run_jobs(*rows):
    """A run's jobs as its jobs read lists them, and each job's log as its log read returns it. A row is (id, name, conclusion, log text); a job
    with conclusion None is still running. -> (jobs, job_logs): the `jobs` and `job_logs` of TouchesHost, keyed as its reads key them."""
    listed = [{"id": i, "name": name, "status": "in_progress" if conclusion is None else "completed", "conclusion": conclusion}
              for i, name, conclusion, _log in rows]
    return {TOUCH_RUN: listed}, {str(i): log for i, _name, _conclusion, log in rows}

def cost_host(**reads):
    """Three open pulls, for the cost pin: #2390 (the fix, ready), #2401 (unrelated) and #2402 (a draft that touches the guard file, with no case)."""
    pulls = [touch_pull(2390, TOUCH_FIX), touch_pull(2401, "docs-x"), touch_pull(2402, "wip-guard-tests", draft=True)]
    files = {2390: [touch_file(TOUCH_GUARD, "@@ -1,1 +1,2 @@", f"+    {TOUCH_CASE_A}")],
             2401: [touch_file("docs/x.md", "@@ -1,1 +1,1 @@", "+a docs line")],
             2402: [touch_file(TOUCH_GUARD, "@@ -1,1 +1,1 @@", "+a guard line")]}
    return TouchesHost(pulls, files, **{"logs": {TOUCH_RUN: [failed_case(TOUCH_CASE_A)]}, **reads})

def unit_failed_line(name):
    """A failing unittest case's line in a run's log, in the form unittest prints: FAIL, the test's name, then its dotted id in merge/test_merge.py."""
    return f"FAIL: {name} (merge.test_merge.TouchesRead.{name})"


READY_SHA = "e" * 40  # the head the draft_ready_rows and draft_ready_read cases read

class ReadyRunsHost(merge.Host):
    """The real Host with the reads the ready rows make scripted: `runs` answers the workflow runs of a head (`runs_of`: sha -> runs),
    `pages` answers the jobs of a run (`jobs_of`: run id -> jobs) and the statuses of a head (`statuses_of`: sha -> statuses, newest first).
    `statuses_error` is the Stop message a statuses read raises. Every other read answers []. The judges are the real Host methods."""

    def __init__(self, runs_of, jobs_of, statuses_of=None, statuses_error=None):
        super().__init__(required=["checks"], base="main", minute=60, now=lambda: 0.0, pause=lambda s: None, cwd=REPO_ROOT)  # cwd: the checkout whose workflows name the jobs
        self.runs_of, self.jobs_of = runs_of, jobs_of
        self.statuses_of, self.statuses_error = statuses_of or {}, statuses_error

    def runs(self, sha):
        return list(self.runs_of.get(sha, []))

    def pages(self, rel, key=None, fields=None):
        m = re.fullmatch(r"actions/runs/(\d+)/jobs", rel)
        if m:
            return list(self.jobs_of.get(int(m.group(1)), []))
        m = re.fullmatch(r"commits/([0-9a-f]+)/statuses", rel)
        if m:
            if self.statuses_error:
                raise merge.Stop(self.statuses_error)
            return list(self.statuses_of.get(m.group(1), []))
        return []

def ready_run(rid, status="completed", name=merge.Host.READY_FLOW, event="pull_request"):
    """One workflow run of a head, as Host.runs lists it: the ready flow's own pull request run unless a case names another."""
    return {"databaseId": rid, "name": name, "event": event, "status": status, "url": "https://github.com/o/r/actions/runs/%d" % rid}

def ready_job(rid, jid, conclusion, steps, name="checks"):
    """One job of run `rid`: `steps` is {step name: conclusion}, the steps of that job as the jobs read lists them. `name` is the job's id
    in checks.yml; its row carries the name checks.yml gives it (check_row_name)."""
    return {"id": jid, "name": check_row_name(name), "conclusion": conclusion, "html_url": job_link(rid, jid),
            "steps": [{"name": st, "conclusion": c} for st, c in steps.items()]}

class DraftReadyRowsJudge(unittest.TestCase):
    """merge.Host.draft_ready_rows reads each ready row from the newest checks run of the head: a row whose step passed or failed, or was
    skipped in a job that succeeded, is read. Any other row is left out, so the ready pass runs it here. Each case scripts its runs and
    jobs through ReadyRunsHost and reads the rows through the real judge."""

    ROW = "check invariants"

    def read(self, runs, jobs, rows=(ROW,)):
        self.assertNotEqual(check_row_name("checks"), "checks", "the job's check name is its id, so these cases probe no name map")
        return ReadyRunsHost({READY_SHA: runs}, jobs).draft_ready_rows(READY_SHA, merge.ready_job_groups(list(rows)))

    def test_a_passed_step_of_a_finished_job_reads_as_pass_with_its_job_link(self):
        got = self.read([ready_run(7)], {7: [ready_job(7, 70, "success", {self.ROW: "success"})]})
        self.assertEqual(got, {self.ROW: ("pass", job_link(7, 70))}, "a passed step of a succeeded job read as %r" % (got,))

    def test_a_failed_step_of_a_finished_job_reads_as_fail_with_its_job_link(self):
        got = self.read([ready_run(7)], {7: [ready_job(7, 70, "failure", {self.ROW: "failure"})]})
        self.assertEqual(got, {self.ROW: ("fail", job_link(7, 70))}, "a failed step of a failed job read as %r" % (got,))

    def test_a_skipped_step_of_a_succeeded_job_reads_as_skip(self):  # control: CI's scope job skipped the step for the diff
        got = self.read([ready_run(7)], {7: [ready_job(7, 70, "success", {self.ROW: "skipped"})]})
        self.assertEqual(got, {self.ROW: ("skip", job_link(7, 70))}, "a skipped step of a succeeded job read as %r" % (got,))

    def test_a_skipped_step_of_a_failed_job_is_left_out_for_the_ready_pass(self):
        got = self.read([ready_run(7)], {7: [ready_job(7, 70, "failure", {self.ROW: "skipped"})]})
        self.assertEqual(got, {}, "a skipped step of a failed job was read as %r, not left out for the ready pass to run" % (got,))

    def test_a_cancelled_job_a_run_not_finished_a_missing_step_and_a_cancelled_step_read_nothing(self):
        with self.subTest(case="a cancelled job"):
            got = self.read([ready_run(7)], {7: [ready_job(7, 70, "cancelled", {self.ROW: "success"})]})
            self.assertEqual(got, {}, "a passed step of a cancelled job was read as %r" % (got,))
        with self.subTest(case="a run not finished"):
            got = self.read([ready_run(7, status="in_progress")], {7: [ready_job(7, 70, "success", {self.ROW: "success"})]})
            self.assertIsNone(got, "a run still in progress was read as %r, not as None (the run is unfinished, not a head with no run)" % (got,))
        with self.subTest(case="a step missing from a finished job"):
            got = self.read([ready_run(7)], {7: [ready_job(7, 70, "success", {"some other step": "success"})]})
            self.assertEqual(got, {}, "a finished job with no step of the row's name was read as %r, not left out for the ready pass to run" % (got,))
        with self.subTest(case="a step cancelled in a finished job"):
            got = self.read([ready_run(7)], {7: [ready_job(7, 70, "success", {self.ROW: "cancelled"})]})
            self.assertEqual(got, {}, "a cancelled step of a finished job was read as %r, not left out for the ready pass to run" % (got,))

    def test_no_run_of_the_head_reads_nothing(self):  # control: the empty answer the ready pass runs every row for
        self.assertEqual(self.read([], {}), {}, "a head with no run read a row")

    def test_a_run_still_running_reads_differently_from_no_run(self):  # red on the old code: both answer {}, so a busy Mac cannot tell them apart
        running = self.read([ready_run(7, status="in_progress")], {})
        none = self.read([], {})
        self.assertNotEqual(running, none, "a ready run still running and a head with no run read the same (%r), so the busy Mac cannot wait on the one and run the rows for the other" % (running,))

    def test_the_newest_run_decides_and_another_workflow_or_a_push_run_is_ignored(self):
        with self.subTest(case="the newest run decides"):
            runs = [ready_run(7), ready_run(9)]
            jobs = {7: [ready_job(7, 70, "success", {self.ROW: "success"})], 9: [ready_job(9, 90, "failure", {self.ROW: "failure"})]}
            self.assertEqual(self.read(runs, jobs), {self.ROW: ("fail", job_link(9, 90))}, "the older passed run decided over the newer failed one")
        with self.subTest(case="another workflow or a push run"):
            runs = [ready_run(8, name="other"), ready_run(9, event="push")]
            jobs = {8: [ready_job(8, 80, "success", {self.ROW: "success"})], 9: [ready_job(9, 90, "success", {self.ROW: "success"})]}
            self.assertEqual(self.read(runs, jobs), {}, "a run of another workflow or a push run was read as a ready row")


class DraftRunJudge(unittest.TestCase):
    """merge.Host.draft_run_state judges one head's draft rows (decision lanes-run-no-full-ci-job; workflow lane-touched-tests.yml). A touched job
    that was skipped, as a ready pull request's is, proves no touched test ran, so the verdict is unknown. Rows that share a name are one job's
    runs, and the newest id decides, whatever order the rows come in. Each case scripts its rows and reads them through DraftRunReads, which runs
    the real judge."""

    SHA = "c" * 40

    def judge(self, rows):
        return DraftRunReads({self.SHA: rows}, []).draft_run_state(self.SHA)

    def test_a_touched_row_skipped_with_no_test_rows_is_unknown_not_a_pass(self):
        state, lines = self.judge([draft_row("touched", "skipped")])
        self.assertEqual(state, "unknown", "a skipped touched job with no test rows was judged %r, a pass with no proof a touched test ran: %s" % (state, lines))

    def test_a_touched_row_that_succeeded_with_no_test_rows_passes(self):  # control: green on the old code
        state, lines = self.judge([draft_row("touched")])
        self.assertEqual(state, "pass", "a touched job that succeeded with no test rows was judged %r: %s" % (state, lines))

    def test_a_failed_older_run_and_a_passed_newer_run_of_one_job_pass_in_either_order(self):  # control: green on the old code
        older, newer = draft_row("run (windows-latest)", "failure", job=2), draft_row("run (windows-latest)", job=5)
        self.assertLess(older["id"], newer["id"], "precondition: the passed run is not the newer one, so the case probes nothing")
        for rows in ([draft_row("touched"), older, newer], [draft_row("touched"), newer, older]):
            with self.subTest(order=[r["id"] for r in rows]):
                state, lines = self.judge(rows)
                self.assertEqual(state, "pass", "a re-run that passed after a failed run was judged %r, not pass: %s" % (state, lines))

    def test_a_passed_older_run_and_a_failed_newer_run_of_one_job_fail_in_either_order_and_name_the_newer_link(self):  # control: green on the old code
        older, newer = draft_row("run (windows-latest)", job=2), draft_row("run (windows-latest)", "failure", job=5)
        self.assertLess(older["id"], newer["id"], "precondition: the failed run is not the newer one, so the case probes nothing")
        for rows in ([draft_row("touched"), older, newer], [draft_row("touched"), newer, older]):
            with self.subTest(order=[r["id"] for r in rows]):
                state, lines = self.judge(rows)
                self.assertEqual(state, "fail", "a re-run that failed after a passed run was judged %r, not fail: %s" % (state, lines))
                self.assertIn(job_link(DRAFT_RUN, 5), "\n".join(lines), "the failure does not name the newer run's link: %s" % lines)

    # The draft run's Linux leg is a test job the judge reads, as the Windows and macOS test jobs are.
    def test_a_failed_ubuntu_test_job_run_fails_the_draft_and_names_its_link(self):
        state, lines = self.judge([draft_row("touched"), draft_row("run (ubuntu-latest)", "failure", job=3)])
        self.assertEqual(state, "fail", "a failed run (ubuntu-latest) left the draft judged %r, not fail: %s" % (state, lines))
        self.assertIn(job_link(DRAFT_RUN, 3), "\n".join(lines), "the failure does not name the ubuntu run's link: %s" % lines)

    def test_a_passed_ubuntu_test_job_run_with_a_touched_pass_passes(self):  # control: green on the old code
        state, lines = self.judge([draft_row("touched"), draft_row("run (ubuntu-latest)", job=3)])
        self.assertEqual(state, "pass", "a passed run (ubuntu-latest) beside a touched pass was judged %r, not pass: %s" % (state, lines))

    # The Linux leg is two shards, each a test job with its own name (`run (ubuntu-latest, shard i of 2)`). Both names match the judge's
    # pattern, and a red in either shard, or a cancelled shard, reads the draft as fail. Each case is green on the old code: the pattern
    # already matches the shard names, and a cancelled row already reads fail, so these pin both.
    SHARD_1, SHARD_2 = "run (ubuntu-latest, shard 1 of 2)", "run (ubuntu-latest, shard 2 of 2)"

    def test_both_linux_shard_names_match_the_judge_test_job_pattern(self):  # control: green on the old code
        for name in (self.SHARD_1, self.SHARD_2):
            with self.subTest(name=name):
                self.assertIsNotNone(merge.Host.DRAFT_TEST_JOB.match(name), "the judge reads no test job named %r, so its red row is skipped" % name)

    def test_a_failed_linux_shard_two_fails_the_draft_and_names_its_link(self):  # control: green on the old code
        state, lines = self.judge([draft_row("touched"), draft_row(self.SHARD_1, job=3), draft_row(self.SHARD_2, "failure", job=4)])
        self.assertEqual(state, "fail", "a failed Linux shard 2 of 2 left the draft judged %r, not fail: %s" % (state, lines))
        self.assertIn(job_link(DRAFT_RUN, 4), "\n".join(lines), "the failure does not name shard 2's link: %s" % lines)

    def test_a_failed_linux_shard_one_fails_the_draft_and_names_its_link(self):  # control: green on the old code
        state, lines = self.judge([draft_row("touched"), draft_row(self.SHARD_1, "failure", job=3), draft_row(self.SHARD_2, job=4)])
        self.assertEqual(state, "fail", "a failed Linux shard 1 of 2 left the draft judged %r, not fail: %s" % (state, lines))
        self.assertIn(job_link(DRAFT_RUN, 3), "\n".join(lines), "the failure does not name shard 1's link: %s" % lines)

    def test_a_cancelled_linux_shard_fails_the_draft_and_is_never_a_pass_or_unknown(self):  # control: green on the old code
        state, lines = self.judge([draft_row("touched"), draft_row(self.SHARD_1, job=3), draft_row(self.SHARD_2, "cancelled", job=4)])
        self.assertEqual(state, "fail", "a cancelled Linux shard 2 of 2 was judged %r, not fail: %s" % (state, lines))

    def test_both_linux_shards_passing_with_a_touched_pass_passes(self):  # control: green on the old code
        state, lines = self.judge([draft_row("touched"), draft_row(self.SHARD_1, job=3), draft_row(self.SHARD_2, job=4)])
        self.assertEqual(state, "pass", "two passed Linux shards beside a touched pass were judged %r, not pass: %s" % (state, lines))


class TouchesHost(PullsHost):
    """The reads of `merge --touches`, scripted over PullsHost: the open pulls (`pages("pulls")`, PullsHost's list read, whose Stop is `pulls_error`),
    each open pull's changed files (`pull_files`; `files_error` maps a pull number to the Stop its read raises) and a run's failed lines
    (`failed_lines`; `logs_error` is its Stop). `file_calls` and `log_calls` keep each call's argument, in order. A gh route is an error, unless
    `count_gh` runs the real Host reads (pull_files, failed_lines, pages, api) over scripted gh; then `gh_calls` names each route it asked, `jobs`
    maps a run id to the jobs `actions/runs/N/jobs` lists, and `job_logs` maps a job id to the text `actions/jobs/N/logs` returns."""

    def __init__(self, pulls=(), files=None, logs=None, pulls_error=None, files_error=None, logs_error=None, count_gh=False, jobs=None, job_logs=None):
        super().__init__(list(pulls), {}, pulls_error=pulls_error, count_gh=count_gh)
        self.files, self.logs = files or {}, logs or {}
        self.files_error, self.logs_error = files_error or {}, logs_error
        self.jobs, self.job_logs = jobs or {}, job_logs or {}
        self.file_calls, self.log_calls = [], []

    def gh(self, args, cwd=None):
        if not self.count_gh:  # the flag makes no gh call of its own: any route here is a read the cost pin does not allow
            raise AssertionError("unexpected gh call: " + " ".join(args))
        return super().gh(args, cwd)

    def answer(self, rel, argv):
        """The routes a touches read asks over gh: the open pulls and each pull's files as list reads, a run's jobs as a list read, a job's log."""
        _method, _path, params, flags, _jq = REST.parse(argv)
        m = re.fullmatch(r"pulls/(\d+)/files", rel)
        if m:
            return self.list_reply(argv, rel, self.files.get(int(m.group(1)), []), None, params, flags)
        if rel == "pulls":
            return self.list_reply(argv, rel, self.pulls, None, params, flags)
        m = re.fullmatch(r"actions/runs/(\d+)/jobs", rel)
        if m:
            return self.list_reply(argv, rel, self.jobs.get(m.group(1), []), "jobs", params, flags)
        m = re.fullmatch(r"actions/jobs/(\d+)/logs", rel)
        if m:
            return self.job_logs.get(m.group(1), "")
        return super().answer(rel, argv)

    def list_reply(self, argv, rel, items, key, params, flags):
        """A list read's reply as gh api prints it: the page asked for. Under -i it starts with the header block, whose Link (rel="next")
        names the next page while pages follow, as GitHub sends it."""
        body = REST.listing(items, key, params, flags, None, 100)
        if "-i" not in argv:
            return body
        size = max(1, min(int(params.get("per_page", 30)), 100))
        last, n = max(1, -(-len(items) // size)), int(params.get("page", 1))
        link = f'Link: <https://api.github.com/repos/o/r/{rel}?page={n + 1}>; rel="next"\n' if n < last else ""
        return "HTTP/2.0 200 OK\n" + link + "\n" + body

    def pull_files(self, n):
        if self.count_gh:  # the real read: Host.pull_files, one gh call per page
            return merge.Host.pull_files(self, n)
        self.file_calls.append(n)
        if n in self.files_error:
            raise merge.Stop(self.files_error[n])
        return self.files.get(n, [])

    def failed_lines(self, run_id):
        if self.count_gh:  # the real read: Host.failed_lines, one jobs read and one log read per failed job
            return merge.Host.failed_lines(self, run_id)
        self.log_calls.append(str(run_id))
        if self.logs_error:
            raise merge.Stop(self.logs_error)
        return self.logs.get(str(run_id), [])

class TouchesRead(Env):
    """`merge --touches [--run RUN_ID] [--case TEXT]... [--file PATH]...`: one line per open pull request that touches a named file, or holds a
    named case in a `+` line of its patch (never a `-` line, a context line or the `+++` header). With --run, the run's failed lines name the cases.
    The read lists the open pulls, each one's files and, for --run, the run's failed lines. It takes no lock and merges and posts nothing."""

    def assert_touches_usage(self, *argv, why=None):
        """A usage error (rc 2) from a parser that knows --touches: stderr holds none of OLD_PARSER_ERRORS, which is what a parser without the flag prints.
        `why` leads the failure message with the cause. -> stderr, for a caller that reads the refusal's text."""
        rc, out, err = self.run_args(*argv, host=incident_host())
        self.assertEqual(rc, 2, (why + "\n" if why else "") + out + err)
        for old in OLD_PARSER_ERRORS:
            self.assertNotIn(old, err, f"the parser does not know --touches (it says {old!r}) for argv {argv}")
        self.assertNotIn("Traceback", err, out + err)
        return err

    def test_the_incident_fix_is_named_by_its_file_and_the_unrelated_pull_is_not(self):
        host = incident_host()
        rc, out, err = self.run_args("--touches", "--file", TOUCH_GUARD, host=host)
        self.assertEqual(rc, 0, out + err)
        self.assertIn(2401, host.file_calls, "the read never reached the files of #2401")
        self.assertEqual(out.splitlines(), [touch_head(2390, TOUCH_FIX, "ready") + f"file {TOUCH_GUARD}"], out)

    def test_a_case_on_a_plus_line_names_its_pull_and_the_unrelated_pull_is_not(self):
        head = touch_head(2390, TOUCH_FIX, "ready")
        for argv, want in (
            (("--case", TOUCH_CASE_A), [head + f"case {TOUCH_CASE_A}"]),
            (("--case", TOUCH_CASE_B), [head + f"case {TOUCH_CASE_B}"]),
            (("--file", TOUCH_GUARD, "--case", TOUCH_CASE_A), [head + f"file {TOUCH_GUARD}; case {TOUCH_CASE_A}"]),
        ):
            with self.subTest(argv=argv):
                host = incident_host(plus_lines=True)
                rc, out, err = self.run_args("--touches", *argv, host=host)
                self.assertEqual(rc, 0, out + err)
                self.assertIn(2401, host.file_calls, "the read never reached the files of #2401")
                self.assertEqual(out.splitlines(), want, out)

    def test_a_run_of_the_incident_never_reads_clear_on_its_fix(self):
        # Setup first (P7): the fixture is the incident's shape. Each failing case's name is on a context line of #2390's patch, and its body changed.
        patch = [t for f in incident_host().files[2390] for t in f["patch"].splitlines()]
        for case in (TOUCH_CASE_A, TOUCH_CASE_B):
            self.assertTrue(any(t.startswith(" ") and case in t for t in patch), "setup: no context line of #2390's patch names " + case)
            self.assertFalse(any(t.startswith(("+", "-")) and case in t for t in patch), "setup: a + or - line of #2390's patch names " + case)
        head = touch_head(2390, TOUCH_FIX, "ready")
        rc, out, err = self.run_args("--touches", "--file", TOUCH_GUARD, host=incident_host())  # the control: the file query finds the fix
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(out.splitlines(), [head + f"file {TOUCH_GUARD}"], "setup: the file query did not name #2390:\n" + out)
        host = incident_host(logs={TOUCH_RUN: [failed_case(TOUCH_CASE_A), failed_case(TOUCH_CASE_B)]})
        rc, out, err = self.run_args("--touches", "--run", TOUCH_RUN, host=host)
        self.assertIn(2390, host.file_calls, "the --run read never reached the files of #2390")
        if rc == 0:
            self.assertTrue(any(line.startswith(head) for line in out.splitlines()),
                            "the --run query read clear: exit 0 and no line names #2390, which holds both failing cases:\n" + out)
        else:
            self.assertIn("unknown", out + err, f"the --run query exited {rc} without saying unknown:\n" + out + err)

    def test_a_case_on_a_minus_line_context_or_plus_plus_plus_header_does_not_match(self):
        pull = touch_pull(2430, "guard-tests")
        files = {2430: [touch_file(TOUCH_GUARD, f"+++ {TOUCH_CASE_A}", "@@ -1,2 +1,2 @@", f"-{TOUCH_CASE_B}", f" {TOUCH_CASE_A}", "+kept line")]}
        for case in (TOUCH_CASE_A, TOUCH_CASE_B):
            with self.subTest(case=case):
                host = TouchesHost([pull], files)
                rc, out, err = self.run_args("--touches", "--case", case, host=host)
                self.assertEqual(rc, 0, out + err)
                self.assertIn(2430, host.file_calls, "the read never reached the files of #2430")
                self.assertEqual(out.splitlines(), [TOUCH_NONE], "a case off a `+` line matched:\n" + out)
        host = TouchesHost([pull], files)  # the control: the same patch names a `+` line, so the match itself works
        rc, out, err = self.run_args("--touches", "--case", "kept line", host=host)
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(out.splitlines(), [touch_head(2430, "guard-tests", "ready") + "case kept line"], out)

    def test_an_added_line_that_starts_with_three_pluses_is_matched_by_its_case(self):
        pull = touch_pull(2440, "count-alpha")
        files = {2440: [touch_file("src/count_alpha.c", "@@ -1,1 +1,2 @@", "+++count_alpha_case();")]}  # an added line, not a `+++ ` header: no space after the pluses
        host = TouchesHost([pull], files)
        rc, out, err = self.run_args("--touches", "--case", "count_alpha_case", host=host)
        self.assertIn(2440, host.file_calls, "the read never reached the files of #2440")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(out.splitlines(), [touch_head(2440, "count-alpha", "ready") + "case count_alpha_case"],
                         "an added line that starts with +++ and no space was skipped as a header:\n" + out + err)

    def test_a_real_plus_plus_plus_b_file_header_is_still_skipped(self):
        pull = touch_pull(2441, "header-only")
        files = {2441: [touch_file("src/count_alpha_case.c", "+++ b/src/count_alpha_case.c")]}  # the only `+` line is a file header; its path holds the case
        host = TouchesHost([pull], files)
        rc, out, err = self.run_args("--touches", "--case", "count_alpha_case", host=host)
        self.assertIn(2441, host.file_calls, "the read never reached the files of #2441")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(out.splitlines(), [TOUCH_NONE], "a `+++ b/` file header matched a case:\n" + out + err)

    def test_no_match_prints_the_none_line_and_exits_0(self):
        host = TouchesHost([])  # the empty state: no open pull, so no file is read
        rc, out, err = self.run_args("--touches", "--file", TOUCH_GUARD, host=host)
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(host.file_calls, [], "a file was read with no open pull request")
        self.assertEqual(out.splitlines(), [TOUCH_NONE], out)
        host = TouchesHost([touch_pull(2401, "docs-x")], {2401: [touch_file("docs/x.md", "+a docs line")]})
        rc, out, err = self.run_args("--touches", "--file", TOUCH_GUARD, host=host)
        self.assertEqual(rc, 0, out + err)
        self.assertIn(2401, host.file_calls, "the read never reached the files of #2401")
        self.assertEqual(out.splitlines(), [TOUCH_NONE], out)

    def test_a_draft_is_named_draft_and_a_ready_pull_ready(self):
        pulls = [touch_pull(2402, "wip-guard-tests", draft=True), touch_pull(2390, TOUCH_FIX)]  # out of order
        files = {n: [touch_file(TOUCH_GUARD, f"+    {TOUCH_CASE_A}")] for n in (2390, 2402)}
        rc, out, err = self.run_args("--touches", "--file", TOUCH_GUARD, host=TouchesHost(pulls, files))
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(out.splitlines(), [touch_head(2390, TOUCH_FIX, "ready") + f"file {TOUCH_GUARD}",
                                            touch_head(2402, "wip-guard-tests", "draft") + f"file {TOUCH_GUARD}"], out)

    def test_a_failed_read_prints_nothing_and_says_unknown(self):
        pulls = [touch_pull(2390, TOUCH_FIX), touch_pull(2401, "docs-x")]  # in order: #2390 matches before #2401's read fails
        files = {2390: [touch_file(TOUCH_GUARD, f"+    {TOUCH_CASE_A}")], 2401: [touch_file("docs/x.md", "+a docs line")]}
        for read, host, argv in (
            ("the open pulls", TouchesHost(pulls, files, pulls_error="reading the open pulls failed: HTTP 502"), ("--file", TOUCH_GUARD)),
            ("the files of #2401", TouchesHost(pulls, files, files_error={2401: "reading the files of #2401 failed: HTTP 502"}), ("--file", TOUCH_GUARD)),
            ("the run's failed lines", TouchesHost(pulls, files, logs_error="reading the run's failed lines failed: HTTP 502"), ("--run", TOUCH_RUN)),
        ):
            with self.subTest(read=read):
                rc, out, err = self.run_args("--touches", *argv, host=host)
                self.assertEqual(rc, 1, out + err)
                self.assertEqual(out, "", "a failed read printed a partial result")
                self.assertIn("unknown", out + err, "a failed read did not say unknown")

    def test_a_run_with_no_failing_lines_is_unknown_and_never_clear(self):
        rc, out, err = self.run_args("--touches", "--run", TOUCH_RUN, host=incident_host(logs={TOUCH_RUN: []}))
        self.assertEqual(rc, 1, out + err)
        self.assertIn(TOUCH_UNKNOWN, out + err, "a run with no failing lines printed no unknown line")
        self.assertNotIn(TOUCH_NONE, out + err, "a run with no failing lines read as clear")
        # with --file too, the silent run is still unknown beside the file: the file alone is a query of its own, and it runs
        rc, out, err = self.run_args("--touches", "--run", TOUCH_RUN, "--file", TOUCH_GUARD, host=incident_host(logs={TOUCH_RUN: []}))
        self.assertEqual(rc, 1, out + err)
        self.assertIn("merge: unknown", err, "a silent run beside --file read clear:\n" + out + err)
        rc, out, err = self.run_args("--touches", "--file", TOUCH_GUARD, host=incident_host())
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(out.splitlines(), [touch_head(2390, TOUCH_FIX, "ready") + f"file {TOUCH_GUARD}"], out)

    def test_a_run_url_is_read_as_the_run_id_it_names(self):
        """--run takes an Actions run URL as well as the id: the URL is read as the id it names, so both forms give one answer."""
        logs = {TOUCH_RUN: [failed_case(TOUCH_CASE_A)]}
        url = f"https://github.com/swlshiv/claude-settings/actions/runs/{TOUCH_RUN}"
        by_id = incident_host(logs=logs)  # the control: the id, as the run's own query reads it
        rc, out, err = self.run_args("--touches", "--run", TOUCH_RUN, host=by_id)
        self.assertEqual(by_id.log_calls, [TOUCH_RUN], "setup: the id read did not read run %s: %s" % (TOUCH_RUN, by_id.log_calls))
        self.assertEqual(rc, 0, out + err)
        self.assertIn(touch_head(2390, TOUCH_FIX, "ready"), out, "setup: the id read did not name #2390:\n" + out)
        by_url = incident_host(logs=logs)
        rc, out_url, err_url = self.run_args("--touches", "--run", url, host=by_url)
        self.assertEqual(by_url.log_calls, [TOUCH_RUN], "--run %s read run %s, not the id it names" % (url, by_url.log_calls))
        self.assertEqual(rc, 0, out_url + err_url)
        self.assertEqual(out_url, out, "--run with the URL gave another answer than the id:\n" + out_url)

    def test_it_stands_alone_and_needs_a_selector(self):
        for argv in (("--touches",),
                     ("7", "--touches", "--file", TOUCH_GUARD),
                     ("--touches", "--file", TOUCH_GUARD, "--reviewed"),
                     ("--touches", "--file", TOUCH_GUARD, "--confirm"),
                     ("--touches", "--file", TOUCH_GUARD, "--unlock"),
                     ("--touches", "--file", TOUCH_GUARD, "--role", "coordinator"),
                     ("7", "--touches", "--file", TOUCH_GUARD, "--review-record", "--head", REVIEW_HEAD),
                     ("7", "--touches", "--file", TOUCH_GUARD, "--lane-lint"),
                     ("--touches", "--file", TOUCH_GUARD, "--idle-lanes")):
            with self.subTest(argv=argv):
                self.assert_touches_usage(*argv)
        rc, out, err = self.run_args("--touches", "--file", TOUCH_GUARD, host=incident_host())  # the control: the flag alone is valid
        self.assertEqual(rc, 0, out + err)

    def test_touches_with_release_check_is_refused_like_the_other_flags(self):
        # Setup first: the flag alone reads the one pull that touches the file, so the refusal below cannot come from a fixture that reads nothing.
        rc, out, err = self.run_args("--touches", "--file", TOUCH_GUARD, host=incident_host())
        self.assertEqual(rc, 0, "setup: the --touches read with --file alone did not run:\n" + out + err)
        self.assertEqual(out.splitlines(), [touch_head(2390, TOUCH_FIX, "ready") + f"file {TOUCH_GUARD}"],
                         "setup: the --touches read named the wrong pull:\n" + out)
        err = self.assert_touches_usage("--touches", "--file", TOUCH_GUARD, "--release-check", "5",
                                        why="--touches beside --release-check exited 0, so the release check never ran and no refusal was printed")
        self.assertRegex(err, r"error: [^\n]*stands alone", "the refusal does not say --touches stands alone:\n" + err)

    def test_a_run_query_reads_one_list_page_each_pulls_files_and_the_run_once(self):
        host = cost_host()
        rc, out, err = self.run_args("--touches", "--run", TOUCH_RUN, host=host)
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(host.list_calls, [("pulls", {"state": "open"})], "the open pulls were not read as one list page")
        self.assertEqual(sorted(host.file_calls), [2390, 2401, 2402], "the files were not read once per open pull")
        self.assertEqual(host.log_calls, [TOUCH_RUN], "the run's failed lines were not read once")
        host = cost_host()  # no --run: the failed lines are not read at all
        rc, out, err = self.run_args("--touches", "--file", TOUCH_GUARD, host=host)
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(host.log_calls, [], "a query with no --run read the run's failed lines")
        self.assertEqual(sorted(host.file_calls), [2390, 2401, 2402], "the files were not read once per open pull")

    def test_it_takes_no_lock_and_moves_no_ref_or_file(self):
        before, status = self.refs(), sh(self.co, "git", "status", "--porcelain")
        rc, out, err = self.run_args("--touches", "--run", TOUCH_RUN, host=incident_host(plus_lines=True, logs={TOUCH_RUN: [failed_case(TOUCH_CASE_A)]}))
        self.assertEqual(rc, 0, out + err)
        self.assertFalse(self.lock_ref(), "--touches took the merge lock")
        self.assertEqual(self.refs(), before, "--touches moved a ref")
        self.assertEqual(sh(self.co, "git", "status", "--porcelain"), status, "--touches wrote a file in the checkout")

    def test_a_full_page_of_open_pulls_is_read_in_full(self):
        numbers = range(2301, 2401)  # 100 open pulls, one full page
        pulls = [touch_pull(n, f"feat-{n}") for n in numbers]
        files = {n: [touch_file("docs/x.md", "+a docs line")] for n in numbers}
        files[2301] = [{"filename": "docs/logo.png"}]  # a binary file has no patch
        files[2350] = [touch_file(TOUCH_GUARD, f"+    {TOUCH_CASE_A}")]
        host = TouchesHost(pulls, files)
        rc, out, err = self.run_args("--touches", "--file", TOUCH_GUARD, host=host)
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(sorted(host.file_calls), list(numbers), "the files of an open pull were not read")
        self.assertEqual(out.splitlines(), [touch_head(2350, "feat-2350", "ready") + f"file {TOUCH_GUARD}"], out)
        host = TouchesHost(pulls, files)  # the patch-less file still matches by its path
        rc, out, err = self.run_args("--touches", "--file", "docs/logo.png", host=host)
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(out.splitlines(), [touch_head(2301, "feat-2301", "ready") + "file docs/logo.png"], out)

    def test_a_run_line_with_a_reason_note_names_its_case_without_the_note(self):
        note = "  (the reason does not name rule 'brief-destructive-git': the Bash call was allowed)"  # test_guard's suffix on a line that has a reason
        host = incident_host(plus_lines=True, logs={TOUCH_RUN: [failed_case(TOUCH_CASE_A) + note]})
        rc, out, err = self.run_args("--touches", "--run", TOUCH_RUN, host=host)
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(out.splitlines(), [touch_head(2390, TOUCH_FIX, "ready") + f"case {TOUCH_CASE_A}"],
                         "the note after the case was read as part of the case:\n" + out)

    def test_a_unittest_fail_line_names_its_case_and_the_file_of_its_module(self):
        name = "test_a_brief_orders_the_reset_is_denied"
        module_pull = touch_pull(2430, "guard-tests")  # touches the module's own file, with no case text
        case_pull = touch_pull(2431, "case-tests")  # names the test in a `+` line of another file
        files = {2430: [touch_file("merge/test_merge.py", "+an unrelated line")], 2431: [touch_file("docs/x.md", f"+    {name}")]}
        host = TouchesHost([module_pull, case_pull], files, logs={TOUCH_RUN: [unit_failed_line(name)]})
        rc, out, err = self.run_args("--touches", "--run", TOUCH_RUN, host=host)
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(out.splitlines(), [touch_head(2430, "guard-tests", "ready") + "file merge/test_merge.py",
                                            touch_head(2431, "case-tests", "ready") + f"case {name}"],
                         "the unittest line named no case, or no file from its module:\n" + out)

    def test_a_run_whose_failing_lines_name_no_case_is_unknown_beside_a_file_or_case(self):
        unparsed = ["FAIL: the runner stopped before any case ran"]  # a failing line with no case text: it parses to nothing
        for argv in (("--file", TOUCH_GUARD), ("--case", TOUCH_CASE_A)):
            with self.subTest(argv=argv):
                rc, out, err = self.run_args("--touches", "--run", TOUCH_RUN, *argv, host=incident_host(logs={TOUCH_RUN: unparsed}))
                self.assertEqual(rc, 1, out + err)
                self.assertIn("merge: unknown", err, "the run's unparsed failing lines read clear beside " + argv[0] + ":\n" + out + err)

    def test_a_red_job_that_timed_out_or_was_cancelled_is_unknown_beside_a_file(self):
        for conclusion in ("timed_out", "cancelled"):
            with self.subTest(conclusion=conclusion):
                jobs = {TOUCH_RUN: [{"id": 301, "name": "tests", "conclusion": conclusion}]}  # the real jobs read, over scripted gh
                rc, out, err = self.run_args("--touches", "--run", TOUCH_RUN, "--file", TOUCH_GUARD, host=incident_host(jobs=jobs, count_gh=True))
                self.assertEqual(rc, 1, out + err)
                self.assertIn("merge: unknown", err, f"a {conclusion} red job read clear beside --file:\n" + out + err)

    def touches_run(self, rows, *argv, pulls=None, files=None):
        """`merge --touches --run RUN` beside argv, over the run of `rows` (run_jobs) and the open pulls: the `+`-line pulls of incident_host(plus_lines=True),
        unless `pulls` and `files` name others. These tests are about the job reads and the unknown lines, not the incident's shape, which
        test_a_run_of_the_incident_never_reads_clear_on_its_fix pins. -> (rc, out, err). The scope is read first: the run's jobs were listed, and the
        log of each failed job was read (the rollup job's log is not asked for), so a verdict below is about the log lines and never about a read that did not run."""
        jobs, logs = run_jobs(*rows)
        if pulls is None:
            host = incident_host(plus_lines=True, jobs=jobs, job_logs=logs, count_gh=True)
        else:
            host = TouchesHost(pulls, files, jobs=jobs, job_logs=logs, count_gh=True)
        rc, out, err = self.run_args("--touches", "--run", TOUCH_RUN, *argv, host=host)
        self.assertIn(f"actions/runs/{TOUCH_RUN}/jobs", host.gh_calls, "the run's jobs were not listed")
        for i, name, conclusion, _log in rows:
            if conclusion == "failure" and name != REQUIRED_CHECK:
                self.assertIn(f"actions/jobs/{i}/logs", host.gh_calls, f"the log of failed job {i} was never read")
        return rc, out, err

    def unparsed_beside_parsed_rows(self):
        """Job 1 logs a case no open pull touches, so its case alone reads clear on the tip; job 2's log holds only the exit line, which parses to nothing."""
        other = "brief-destructive-git: a case no open pull request touches"
        return ((201, "tests", "failure", failed_case(other)), (202, "lint", "failure", "Error: Process completed with exit code 1."))

    def test_a_failed_job_that_logs_no_case_beside_a_parsed_one_is_unknown_never_clear(self):
        rc, out, err = self.touches_run(self.unparsed_beside_parsed_rows())
        self.assertEqual(rc, 1, "a failed job that logged no case read clear beside a parsed one:\n" + out + err)
        self.assertIn("merge: unknown", err, "a failed job that logged no case printed no unknown beside a parsed one:\n" + out + err)
        self.assertNotIn(TOUCH_NONE, out + err, "the clear line printed beside a failed job that logged no case")

    def test_a_failed_job_that_logs_no_case_beside_a_parsed_one_keeps_its_matches_on_stdout(self):
        rc, out, err = self.touches_run(self.unparsed_beside_parsed_rows(), "--file", TOUCH_GUARD)
        self.assertEqual(rc, 1, "a failed job that logged no case read clear beside --file:\n" + out + err)
        self.assertIn("merge: unknown", err, "a failed job that logged no case printed no unknown beside --file:\n" + out + err)
        self.assertEqual(out.splitlines(), [touch_head(2390, TOUCH_FIX, "ready") + f"file {TOUCH_GUARD}"],
                         "the matches on stdout changed beside the unknown:\n" + out)

    def test_a_startup_failure_action_required_or_running_job_beside_a_parsed_failure_is_unknown(self):
        for conclusion in ("startup_failure", "action_required", None):
            with self.subTest(conclusion=conclusion):
                rows = ((201, "tests", "failure", failed_case(TOUCH_CASE_A)), (202, "lint", conclusion, ""))
                rc, out, err = self.touches_run(rows)
                self.assertEqual(rc, 1, f"a job with conclusion {conclusion!r} beside a parsed failed job read clear:\n" + out + err)
                self.assertIn("merge: unknown", err, f"a job with conclusion {conclusion!r} printed no unknown beside a parsed failed job:\n" + out + err)
                self.assertNotIn(TOUCH_NONE, out + err, f"the clear line printed beside a job with conclusion {conclusion!r}")
                self.assertEqual(out.splitlines(), [touch_head(2390, TOUCH_FIX, "ready") + f"case {TOUCH_CASE_A}"],
                                 "the matches on stdout changed beside the unknown:\n" + out)

    def test_a_failed_job_with_an_empty_log_beside_a_parsed_failure_is_unknown(self):
        rc, out, err = self.touches_run(((201, "tests", "failure", failed_case(TOUCH_CASE_A)), (202, "lint", "failure", "")))  # HTTP 200, no lines
        self.assertEqual(rc, 1, "a failed job with an empty log read clear beside a parsed failed job:\n" + out + err)
        self.assertIn("merge: unknown", err, "a failed job with an empty log printed no unknown beside a parsed failed job:\n" + out + err)
        self.assertNotIn(TOUCH_NONE, out + err, "the clear line printed beside a failed job with an empty log")
        self.assertEqual(out.splitlines(), [touch_head(2390, TOUCH_FIX, "ready") + f"case {TOUCH_CASE_A}"],
                         "the matches on stdout changed beside the unknown:\n" + out)

    def test_a_failing_line_that_names_no_case_beside_a_parsed_one_in_one_job_is_unknown(self):
        pull7 = touch_pull(7, "wrapper-cases")  # open pull 7 adds the unparsed line's case to hooks/test_wrappers.py
        files = {7: [touch_file("hooks/test_wrappers.py", '+    check("test_wrappers name without bracket")')]}
        one_job = ((201, "tests", "failure", failed_case("case alpha") + "  (note)\nFAIL  name without bracket  (note)"),)  # one log, two failing lines
        rc, out, err = self.touches_run(one_job, pulls=[pull7], files=files)
        self.assertEqual(rc, 1, "a failing line that names no case read clear beside a parsed one in the same job:\n" + out + err)
        self.assertIn("merge: unknown", err, "a failing line that names no case printed no unknown beside a parsed one in the same job:\n" + out + err)
        self.assertNotIn(TOUCH_NONE, out + err, "the clear line printed beside a failing line that names no case")

    def test_a_job_with_only_the_parsed_line_still_gives_its_answer(self):
        pull7 = touch_pull(7, "wrapper-cases")
        files = {7: [touch_file("hooks/test_wrappers.py", '+    check("test_wrappers name without bracket")')]}
        rc, out, err = self.touches_run(((201, "tests", "failure", failed_case("case alpha") + "  (note)"),), pulls=[pull7], files=files)
        self.assertEqual(rc, 0, "a job whose only failing line names a case read as unknown:\n" + out + err)
        self.assertNotIn("merge: unknown", err, "a job whose only failing line names a case printed unknown:\n" + err)
        self.assertEqual(out.splitlines(), [TOUCH_NONE], "the job with only the parsed line did not give its answer:\n" + out)

    def test_a_unittest_summary_line_beside_a_parsed_fail_keeps_the_parsed_answer(self):
        name = "test_a_brief_orders_the_reset_is_denied"
        pull = touch_pull(2431, "case-tests")  # names the test in a `+` line, so the parsed FAIL line has an answer to give
        files = {2431: [touch_file("docs/x.md", f"+    {name}")]}
        rows = ((201, "tests", "failure", unit_failed_line(name) + "\nFAILED (failures=1)"),)  # the summary line parses to no case
        rc, out, err = self.touches_run(rows, pulls=[pull], files=files)
        self.assertEqual(rc, 0, "the unittest summary line beside a parsed FAIL read as unknown:\n" + out + err)
        self.assertNotIn("merge: unknown", err, "the unittest summary line printed unknown beside a parsed FAIL:\n" + err)
        self.assertEqual(out.splitlines(), [touch_head(2431, "case-tests", "ready") + f"case {name}"],
                         "the parsed FAIL line did not keep its answer beside the summary line:\n" + out)

    def test_the_unittest_summary_pattern_needs_a_separator_between_counts(self):
        # counts with no separator let the pattern backtrack without end (CodeQL py/redos)
        self.assertIsNotNone(merge.UNITTEST_SUMMARY.fullmatch("FAILED (failures=2, errors=1)"), "unittest's own summary line no longer matches")
        self.assertIsNone(merge.UNITTEST_SUMMARY.fullmatch("FAILED (0=0000=0)"), "two counts with no separator matched")

    def test_success_skipped_and_neutral_jobs_beside_a_parsed_failure_read_clear(self):
        for conclusion in ("success", "skipped", "neutral"):
            with self.subTest(conclusion=conclusion):
                rc, out, err = self.touches_run(((201, "tests", "failure", failed_case(TOUCH_CASE_A)), (202, "lint", conclusion, "")))
                self.assertEqual(rc, 0, f"a job with conclusion {conclusion!r} beside a parsed failed job read as unknown:\n" + out + err)
                self.assertNotIn("merge: unknown", err, f"a job with conclusion {conclusion!r} printed unknown beside a parsed failed job:\n" + err)
                self.assertEqual(out.splitlines(), [touch_head(2390, TOUCH_FIX, "ready") + f"case {TOUCH_CASE_A}"], out)

    def test_the_all_jobs_passed_rollup_failing_beside_a_parsed_failure_is_not_read_unknown(self):
        rc, out, err = self.touches_run(((201, "tests", "failure", failed_case(TOUCH_CASE_A)),
                                         (202, REQUIRED_CHECK, "failure", f"{REQUIRED_CHECK}: failure")))  # the rollup fails in every red run, with this one line
        self.assertEqual(rc, 0, "the rollup job's failure read as unknown beside a parsed failed job:\n" + out + err)
        self.assertNotIn("merge: unknown", err, "the rollup job's failure printed unknown beside a parsed failed job:\n" + err)
        self.assertEqual(out.splitlines(), [touch_head(2390, TOUCH_FIX, "ready") + f"case {TOUCH_CASE_A}"], out)

    def test_two_failed_jobs_that_each_log_a_case_read_clear(self):
        rc, out, err = self.touches_run(((201, "tests", "failure", failed_case(TOUCH_CASE_A)), (202, "lint", "failure", failed_case(TOUCH_CASE_B))))
        self.assertEqual(rc, 0, "two failed jobs that each log a case read as unknown:\n" + out + err)
        self.assertNotIn("merge: unknown", err, "two failed jobs that each log a case printed unknown:\n" + err)
        self.assertEqual(out.splitlines(), [touch_head(2390, TOUCH_FIX, "ready") + f"case {TOUCH_CASE_A}; case {TOUCH_CASE_B}"], out)

    def test_a_changed_file_with_no_patch_makes_its_pull_unknown_for_a_case(self):
        pulls = [touch_pull(2390, TOUCH_FIX), touch_pull(2401, "docs-x")]
        files = {2390: [touch_file(TOUCH_GUARD, f"+    {TOUCH_CASE_A}")],  # holds the case in a `+` line: its own match still prints
                 2401: [{"filename": "docs/logo.png"}]}  # a binary file: GitHub gives it no patch
        unknown = touch_head(2401, "docs-x", "ready") + "unknown: file docs/logo.png has no patch to read"
        match = touch_head(2390, TOUCH_FIX, "ready") + f"case {TOUCH_CASE_A}"
        rc, out, err = self.run_args("--touches", "--case", TOUCH_CASE_A, host=TouchesHost(pulls, files))
        self.assertEqual(rc, 1, out + err)
        self.assertIn(unknown, (out + err).splitlines(), "the patch-less file did not make its pull unknown:\n" + out + err)
        self.assertIn(match, (out + err).splitlines(), "the pull that holds the case lost its line beside the unknown one:\n" + out + err)
        self.assertNotIn(TOUCH_NONE, out + err, "a case query read a pull with a patch-less file as clear")
        rc, out, err = self.run_args("--touches", "--file", "docs/logo.png", host=TouchesHost(pulls, files))  # the control: a file query matches by path
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(out.splitlines(), [touch_head(2401, "docs-x", "ready") + "file docs/logo.png"], out)

    def test_an_empty_run_case_or_file_is_a_usage_error(self):
        for argv in (("--run", ""), ("--run", "", "--file", TOUCH_GUARD), ("--case", ""), ("--case", "", "--file", TOUCH_GUARD),
                     ("--file", ""), ("--file", "", "--case", TOUCH_CASE_A)):
            with self.subTest(argv=argv):
                self.assert_touches_usage("--touches", *argv)

    def test_a_file_spelled_with_a_leading_dot_slash_matches_its_path(self):
        rc, out, err = self.run_args("--touches", "--file", "./" + TOUCH_GUARD, host=incident_host())
        self.assertEqual(rc, 0, out + err)
        lines = out.splitlines()
        self.assertEqual(len(lines), 1, "the ./ spelling matched no pull, or more than the fix:\n" + out)
        self.assertTrue(lines[0].startswith(touch_head(2390, TOUCH_FIX, "ready")), "the ./ spelling did not name #2390:\n" + out)
        self.assertRegex(lines[0], rf"file (\./)?{re.escape(TOUCH_GUARD)}$", "the file hit does not name the file")

    def test_an_os_error_from_a_read_is_unknown_with_no_traceback(self):
        no_gh = os.path.join(self.t, "no-gh")  # a PATH with no gh on it: the read's program cannot start
        os.makedirs(no_gh)
        home = os.path.join(self.t, "home")  # an empty HOME: a machine with the gh shim at ~/.claude/bin/gh starts that shim instead, and it exits 127, not with an OSError
        os.makedirs(home)
        with unittest.mock.patch.dict(os.environ, {"PATH": no_gh, "HOME": home}):
            self.assertEqual(merge.resolve_program("gh"), "gh", "the case needs a gh that nothing finds: the lookup found a program, so the read would not fail to start")
            try:
                rc, out, err = self.run_args("--touches", "--file", TOUCH_GUARD, host=merge.Host(pause=lambda s: None))
            except OSError as e:
                self.fail(f"an OSError from a read escaped merge.main instead of printing a `merge: unknown` line: {e!r}")
        self.assertEqual(rc, 1, out + err)
        self.assertIn("merge: unknown", err, out + err)
        self.assertNotIn("Traceback", err, err)

    def test_a_run_query_makes_each_gh_read_once_over_the_real_host(self):
        jobs = {TOUCH_RUN: [{"id": 201, "name": "tests", "conclusion": "failure"}, {"id": 202, "name": "lint", "conclusion": "failure"},
                            {"id": 203, "name": "build", "conclusion": "success"}]}
        job_logs = {"201": failed_case(TOUCH_CASE_A), "202": failed_case(TOUCH_CASE_B)}  # the log of each failed job, one line each
        pulls = [touch_pull(2390, TOUCH_FIX), touch_pull(2401, "docs-x"), touch_pull(2402, "wip-many", draft=True)]
        files = {2390: [touch_file(TOUCH_GUARD, f"+    {TOUCH_CASE_A}")],
                 2401: [touch_file("docs/x.md", "+a docs line")],
                 2402: [touch_file(f"docs/gen/{i:03d}.md", "+a generated line") for i in range(101)]}  # 101 files: two pages of 100
        host = TouchesHost(pulls, files, jobs=jobs, job_logs=job_logs, count_gh=True)
        rc, out, err = self.run_args("--touches", "--run", TOUCH_RUN, host=host)
        self.assertEqual(rc, 0, out + err)
        expected = [f"actions/runs/{TOUCH_RUN}/jobs",  # the run: one jobs read, then one log read per failed job (not the passing one)
                    "actions/jobs/201/logs", "actions/jobs/202/logs",
                    "pulls",  # the open pulls: one page
                    "pulls/2390/files", "pulls/2401/files", "pulls/2402/files", "pulls/2402/files"]  # each pull's files; 2402's two pages
        self.assertEqual(sorted(host.gh_calls), sorted(expected), "the gh calls of a run query differ from one read each:\n" + "\n".join(host.gh_calls))

    def test_the_module_docstring_names_the_flag_and_each_read_it_makes(self):
        lines = (merge.__doc__ or "").splitlines()
        start = next((i for i, line in enumerate(lines) if "merge --touches" in line), None)
        self.assertIsNotNone(start, "merge.py's module docstring does not name `merge --touches`")
        end = start + 1
        while end < len(lines) and lines[end].startswith("  ") and not lines[end].startswith("  merge "):  # the entry's continuation lines, up to the next entry
            end += 1
        entry = "\n".join(lines[start:end])
        for kind in ("pull list", "pulls/N/files", "jobs read", "log read"):
            self.assertIn(kind, entry, f"the `merge --touches` entry of merge.py's docstring does not name the {kind} read")


LOCAL_SID = "local-tier-check-session"  # what a local Bash call carries in CLAUDE_CODE_SESSION_ID



class StaleBatchCites(unittest.TestCase):
    """The merge tool's refusal cites name live homes and no retired batch-CI rule (debt merge-stale-texts-and-cites). Red while RED_CITE,
    DROP_CITE, BATCH_CITE or READ_CITE holds a retired phrase, names no decision or rule that exists, or names a line number."""
    CITES = ("RED_CITE", "DROP_CITE", "BATCH_CITE", "READ_CITE")
    RETIRED = ("no batch merges onto a red base", "a batch that drops a lane", "nothing merges while another ready pull request's CI runs")

    def test_no_cite_holds_a_retired_batch_phrase(self):
        for name in self.CITES:
            text = getattr(merge, name, None)
            self.assertIsInstance(text, str, f"merge.py names no {name} string")
            for phrase in self.RETIRED:
                with self.subTest(constant=name, phrase=phrase):
                    self.assertNotIn(phrase, text, f"{name} still names the retired batch rule {phrase!r}")

    def test_each_cite_names_a_decision_or_rule_that_exists(self):
        decisions, anchors = audit.cite_homes(root=str(REPO))  # the one home of the cite pattern and the homes it reads (lint/test_rule_audit.py)
        for name in self.CITES:
            text = getattr(merge, name, "")
            found = audit.CITE_RE.findall(text)
            with self.subTest(constant=name):
                self.assertTrue(found, f"{name} names no decision or rule: {text!r}")
                for kind, slug in found:
                    homes = decisions if kind == "decision" else anchors
                    self.assertIn(slug, homes, f"{name} names {kind} {slug}, which no file or rule anchor holds")

    def test_the_red_base_cite_names_the_per_lane_rule(self):
        text = getattr(merge, "RED_CITE", "")
        self.assertIn(("rule", "git-red-main-reverts"), audit.CITE_RE.findall(text),
                      f"RED_CITE does not name rule git-red-main-reverts: {text!r}")

    def test_the_frozen_block_cite_names_the_batch_freeze_decision(self):
        # FREEZE_CITE governs the frozen-block refusals and the duplicate-head stop (decision batch-freeze-lane-set).
        text = getattr(merge, "FREEZE_CITE", "")
        self.assertIn(("decision", "batch-freeze-lane-set"), audit.CITE_RE.findall(text),
                      f"FREEZE_CITE does not name decision batch-freeze-lane-set: {text!r}")

    def test_the_read_cite_names_a_live_decision_and_not_the_retired_one(self):
        # READ_CITE governs a failed read, which refuses: it names a decision that has a file in docs/decisions, never the retired batch-CI one.
        text = getattr(merge, "READ_CITE", "")
        decisions = [slug for kind, slug in audit.CITE_RE.findall(text) if kind == "decision"]
        self.assertTrue(decisions, f"READ_CITE names no decision: {text!r}")
        self.assertNotIn("no-merge-during-batch-ci", decisions, f"READ_CITE names the retired batch-CI decision: {text!r}")
        live, _anchors = audit.cite_homes(root=str(REPO))
        for slug in decisions:
            self.assertIn(slug, live, f"READ_CITE names decision {slug}, which has no file in docs/decisions")

    def test_the_frozen_block_cite_is_not_the_batch_brake_cite(self):  # control: green on the code before the change
        self.assertNotEqual(getattr(merge, "FREEZE_CITE", None), getattr(merge, "BATCH_CITE", None),
                            "FREEZE_CITE is the batch brake's cite, BATCH_CITE, which does not govern the frozen block")

    def test_no_cite_names_a_line_number(self):
        for name in self.CITES:
            text = getattr(merge, name, "")
            with self.subTest(constant=name):
                self.assertIsNone(re.search(r"\bline \d+\b", text), f"{name} cites a line number, which moves: {text!r}")


RESET_EPOCH = 1800000000  # 08:00 UTC, which is 02:00 CST
RESET_CST = time.strftime("%H:%M", time.gmtime(RESET_EPOCH - 6 * 3600)) + " CST"  # the clock time a refusal names

def sha_of(k):
    """A head sha for pull request k: 40 hex digits of a digest, so they differ in their first nine (the line may print a short sha)."""
    import hashlib  # local: the one digest per pull request number, and no module-level import for one helper
    return hashlib.sha1(f"pr{k}".encode()).hexdigest()

def reaped_child_pid():
    """A pid whose process has run to its end, so no live process holds it."""
    child = subprocess.Popen([sys.executable, "-c", "pass"])
    child.wait(timeout=60)
    return child.pid


class StaleMergeTrees(unittest.TestCase):
    """merge.add_worktree sweeps the merge-wt-* trees a dead merge run left in the temp folder. A tree goes, with its git
    registration, when its lock reason names `merge tool, pid N` and N is dead. A tree whose pid is alive stays, and so
    does a locked tree whose reason names no merge pid. The temp folder is this test's own fixture, so no case reaches the
    real temp folder."""

    def setUp(self):
        work = os.path.realpath(tempfile.mkdtemp(dir=run_folder()))
        self.addCleanup(shutil.rmtree, work, True)
        self.repo = os.path.join(work, "repo")
        self.tmpdir = os.path.join(work, "tmp")
        os.makedirs(self.repo)
        os.makedirs(self.tmpdir)
        sh(self.repo, "git", "init", "-q", "-b", "main")
        sh(self.repo, "git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false",
           "commit", "-q", "--allow-empty", "-m", "base")
        self.head = sh(self.repo, "git", "rev-parse", "HEAD")
        patch = unittest.mock.patch.object(tempfile, "tempdir", self.tmpdir)
        patch.start()
        self.addCleanup(patch.stop)
        # The hold check reads processes through sweep.processes_in. An empty reader keeps a live pid on the runner from deciding
        # a dead tree's verdict. A case that needs a live child found by its working folder calls read_real_processes.
        self.real_processes_in = sweep.processes_in
        processes = unittest.mock.patch.object(sweep, "processes_in", return_value=([], []))
        self.fake_processes_in = processes.start()
        self.addCleanup(processes.stop)
        self.dropped_by_case = set()  # the folders a case dropped or removed itself: make_tree's cleanup drops those a second time

    def read_real_processes(self):
        """Put the real process reader back for this case."""
        restore = unittest.mock.patch.object(sweep, "processes_in", self.real_processes_in)
        restore.start()
        self.addCleanup(restore.stop)

    def read_own_processes(self, own):
        """Put the real process reader back, reporting only the pids in OWN. The runner's other pids are no part of the case: an
        unreadable one under an ended ancestor would keep a tree for a reason the case does not test. -> the list of what the real
        reader answered, one entry per read, so a case can see that it read a process table."""
        reads = []
        real = self.real_processes_in

        def scoped(path):
            inside, unreadable = real(path)
            reads.append(inside)
            if inside is None:  # the enumeration failed: pass that through, so the case sees it
                return inside, unreadable
            return [p for p in inside if p in own], [p for p in unreadable if p in own]

        patch = unittest.mock.patch.object(sweep, "processes_in", side_effect=scoped)
        patch.start()
        self.addCleanup(patch.stop)
        return reads

    def make_tree(self, name, reason, root=None, prefix="merge-wt-"):
        """A <prefix><name> folder with a locked worktree in it, as the merge tool makes one (prefix merge-wt- or merge-fresh-),
        under ROOT (default the temp folder). -> (folder, worktree)."""
        tmp = os.path.join(root or self.tmpdir, prefix + name)
        wt = os.path.join(tmp, "tree")
        os.makedirs(tmp)
        sh(self.repo, "git", "worktree", "add", "-q", "--detach", "--lock", "--reason", reason, wt, self.head)
        self.addCleanup(self.drop_at_exit, tmp, wt)
        return tmp, wt

    def locked_trees(self):
        """Each registered worktree's real path -> its lock reason, or None when it is not locked."""
        trees, path = {}, None
        for line in sh(self.repo, "git", "worktree", "list", "--porcelain").splitlines():
            if line.startswith("worktree "):
                path = os.path.realpath(line[len("worktree "):])
                trees[path] = None
            elif line == "locked" or line.startswith("locked "):
                trees[path] = line[len("locked"):].strip()
        return trees

    def test_a_tree_whose_merge_pid_is_dead_goes_and_a_live_one_stays(self):
        dead = reaped_child_pid()
        stale_tmp, stale_wt = self.make_tree("stale", "merge tool, pid %d" % dead)
        live_tmp, live_wt = self.make_tree("live", "merge tool, pid %d" % os.getpid())
        before = self.locked_trees()
        self.assertEqual(before.get(os.path.realpath(stale_wt)), "merge tool, pid %d" % dead,
                         "scope: the dead tree must be locked with its merge reason before add_worktree runs")
        self.assertEqual(before.get(os.path.realpath(live_wt)), "merge tool, pid %d" % os.getpid(),
                         "scope: the live tree must be locked with its merge reason before add_worktree runs")

        tmp, wt = merge.add_worktree(self.repo, self.head)
        self.addCleanup(merge.drop_worktree, self.repo, tmp, wt)

        self.assertTrue(self.fake_processes_in.called,
                        "scope: the hold check must read processes through the fake, or the fake decides nothing")
        self.assertFalse(os.path.exists(stale_tmp),
                         "a merge-wt tree whose merge pid %d is dead must be removed when add_worktree starts" % dead)
        self.assertNotIn(os.path.realpath(stale_wt), self.locked_trees(),
                         "the dead tree's git registration must go with its folder")
        self.assertTrue(os.path.isdir(live_tmp), "a merge-wt tree whose merge pid is alive must stay")
        self.assertIn(os.path.realpath(live_wt), self.locked_trees(), "the live tree must stay registered")
        self.assertTrue(os.path.isdir(tmp), "add_worktree must return the tree it made")

    @unittest.skipUnless(os.name == "nt", "the real process reader and pid_alive's kernel32 branch are Windows's: this case runs in the Windows CI job")
    def test_a_real_exited_merge_pid_on_windows_has_its_tree_removed(self):
        """No fake reader: a real child that ran and exited, named by a tree's lock reason, must not keep the tree on Windows. The hold
        check reads the runner's live processes here, scoped to this case's own pid, so an unrelated unreadable pid on the runner
        cannot keep the tree."""
        dead = reaped_child_pid()
        reads = self.read_own_processes({dead})
        stale_tmp, stale_wt = self.make_tree("stale", "merge tool, pid %d" % dead)
        tmp, wt = merge.add_worktree(self.repo, self.head)
        self.addCleanup(merge.drop_worktree, self.repo, tmp, wt)
        self.assertTrue(reads and reads[0] is not None, "scope: the hold check must read the real process table, or the case proves nothing about the reader")
        self.assertFalse(os.path.exists(stale_tmp),
                         "a merge-wt tree whose merge pid %d is a real exited process must be removed on Windows" % dead)

    def test_a_locked_tree_whose_reason_names_no_merge_pid_stays(self):
        dead = reaped_child_pid()
        stale_tmp, _ = self.make_tree("stale", "merge tool, pid %d" % dead)
        other_tmp, _ = self.make_tree("other", "someone else's tree")
        tmp, wt = merge.add_worktree(self.repo, self.head)
        self.addCleanup(merge.drop_worktree, self.repo, tmp, wt)
        self.assertFalse(os.path.exists(stale_tmp), "control: the dead merge tree must be removed in this run")
        self.assertTrue(os.path.isdir(other_tmp), "a merge-wt tree whose lock reason names no merge pid must stay")

    def test_a_dead_merge_tree_outside_the_temp_folder_stays(self):
        """The sweep reaches only a merge-wt folder that is a direct child of the temp folder. A dead-locked one elsewhere stays."""
        dead = reaped_child_pid()
        stale_tmp, _ = self.make_tree("stale", "merge tool, pid %d" % dead)
        outside = os.path.join(os.path.dirname(self.tmpdir), "outside")
        os.makedirs(outside)
        far_tmp, far_wt = self.make_tree("far", "merge tool, pid %d" % dead, root=outside)
        self.assertEqual(self.locked_trees().get(os.path.realpath(far_wt)), "merge tool, pid %d" % dead,
                         "scope: the dead tree outside the temp folder must be locked with its merge reason before add_worktree runs")
        tmp, wt = merge.add_worktree(self.repo, self.head)
        self.addCleanup(merge.drop_worktree, self.repo, tmp, wt)
        self.assertFalse(os.path.exists(stale_tmp), "control: the dead merge tree inside the temp folder must be removed in this run")
        self.assertTrue(os.path.isdir(far_tmp), "a dead-locked merge-wt tree outside the temp folder must stay")
        self.assertIn(os.path.realpath(far_wt), self.locked_trees(), "the dead-locked tree outside the temp folder must stay registered")


    # The three run folders that a CI job or a guard run makes in the temp folder. Each name carries its maker's pid, as
    # <prefix><pid><suffix>, so a folder whose maker died is found by its name. The forms are this test's contract.
    PLAIN_KINDS = {
        "ci-job-lint": "ci-job-lint-%d-run",
        "ci-job-pin": "ci-job-pin-%d-0123abc-run",
        "mutate_guard": "mutate_guard_%d-run",
    }

    def make_folder(self, name):
        """A run folder with one file in it, directly under the temp folder. -> its path."""
        folder = os.path.join(self.tmpdir, name)
        os.makedirs(folder)
        with open(os.path.join(folder, "run.log"), "w", encoding="utf-8") as handle:
            handle.write("run\n")
        return folder

    def test_a_run_folder_whose_pid_is_dead_goes_and_a_live_one_stays(self):
        """A merge-fresh tree names its maker's pid in its lock reason, and a ci-job-lint, ci-job-pin or mutate_guard folder
        names it in its name. Once that pid is dead, the next add_worktree removes each kind. A folder whose pid lives stays,
        and so does a folder that names no pid."""
        dead, live = reaped_child_pid(), os.getpid()
        dead_fresh_tmp, dead_fresh_wt = self.make_tree("dead", "merge tool, pid %d" % dead, prefix="merge-fresh-")
        live_fresh_tmp, live_fresh_wt = self.make_tree("live", "merge tool, pid %d" % live, prefix="merge-fresh-")
        dead_run = {"merge-fresh": dead_fresh_tmp}
        live_run = {"merge-fresh": live_fresh_tmp}
        legacy_run = {}
        for kind, pattern in self.PLAIN_KINDS.items():
            dead_run[kind] = self.make_folder(pattern % dead)
            live_run[kind] = self.make_folder(pattern % live)
            legacy_run[kind] = self.make_folder(pattern.replace("%d", "legacy"))

        self.assertEqual(self.locked_trees().get(os.path.realpath(dead_fresh_wt)), "merge tool, pid %d" % dead,
                         "scope: the dead merge-fresh tree must be locked with its reason before add_worktree runs")
        for kind, folder in list(dead_run.items()) + list(legacy_run.items()):
            self.assertTrue(os.path.isdir(folder), "scope: the %s folder must exist before add_worktree runs" % kind)

        tmp, wt = merge.add_worktree(self.repo, self.head)
        self.addCleanup(merge.drop_worktree, self.repo, tmp, wt)
        for kind, folder in dead_run.items():
            with self.subTest(kind=kind, pid="dead"):
                self.assertFalse(os.path.exists(folder), "a %s folder whose pid %d is dead must be removed when add_worktree starts" % (kind, dead))
        with self.subTest(kind="merge-fresh", part="registration"):
            self.assertNotIn(os.path.realpath(dead_fresh_wt), self.locked_trees(),
                             "the dead merge-fresh tree's git registration must go with its folder")
        for kind, folder in live_run.items():
            with self.subTest(kind=kind, pid="live"):
                self.assertTrue(os.path.isdir(folder), "a %s folder whose pid %d is alive must stay" % (kind, live))
        for kind, folder in legacy_run.items():
            with self.subTest(kind=kind, pid="none"):
                self.assertTrue(os.path.isdir(folder), "a %s folder that names no pid must stay" % kind)

    def start_holder(self, cwd, held=None, name="holder"):
        """A live process, in its own group, whose working folder is `cwd`. With `held`, it also holds that file open. -> the Popen.
        It writes its marker after it holds what it holds, so the sweep never runs before the holder does."""
        ready = os.path.join(os.path.dirname(self.tmpdir), name + ".ready")
        code = "import time\n" + ("f = open(%r)\n" % held if held else "") + ("open(%r, 'w').close()\ntime.sleep(300)\n" % ready)
        proc = subprocess.Popen([sys.executable, "-c", code], cwd=cwd, start_new_session=True,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(stop_group, proc)
        self.assertTrue(wait_for(ready, 60, proc), "fixture: the holder %s never started" % name)
        return proc

    @staticmethod
    def holds_inside(proc, folder):
        """True when proc's working folder, or a file it has open, is `folder` or lies under it. Reads /proc, so Linux only."""
        base = os.path.realpath(folder)
        fds = os.path.join("/proc", str(proc.pid), "fd")
        paths = [os.path.realpath("/proc/%d/cwd" % proc.pid)] + [os.path.realpath(os.path.join(fds, n)) for n in os.listdir(fds)]
        return any(p == base or p.startswith(base + os.sep) for p in paths)

    @unittest.skipUnless(os.path.isdir("/proc/self"), "the holder's working folder is read from /proc")
    def test_a_merge_fresh_tree_with_a_live_child_in_it_stays(self):
        """A merge-fresh tree whose launcher pid is dead stays while a live process has its working folder in it. A dead tree with
        no process in it, in the same sweep, goes."""
        dead = reaped_child_pid()
        control_tmp, _ = self.make_tree("gone", "merge tool, pid %d" % dead, prefix="merge-fresh-")
        held_tmp, held_wt = self.make_tree("held", "merge tool, pid %d" % dead, prefix="merge-fresh-")
        self.read_real_processes()  # the live child is found by its working folder, which only the real reader reads
        holder = self.start_holder(held_wt)
        self.assertTrue(self.holds_inside(holder, held_tmp), "scope: the live child must have its working folder in the tree before add_worktree runs")

        tmp, wt = merge.add_worktree(self.repo, self.head)
        self.addCleanup(merge.drop_worktree, self.repo, tmp, wt)
        self.assertFalse(os.path.exists(control_tmp), "control: a dead merge-fresh tree with no process in it must be removed")
        self.assertTrue(os.path.isdir(held_tmp), "a merge-fresh tree whose launcher pid is dead must stay while a live child runs in it")
        self.assertIn(os.path.realpath(held_wt), self.locked_trees(), "a merge-fresh tree with a live child in it must stay registered")

    @unittest.skipUnless(os.path.isdir("/proc/self"), "the holder's open files are read from /proc")
    def test_a_merge_fresh_tree_with_a_live_child_holding_a_file_in_it_stays(self):
        """A merge-fresh tree whose launcher pid is dead stays while a live process holds a file open in it, though the process's
        working folder is elsewhere. A dead tree with no process in it, in the same sweep, goes."""
        dead = reaped_child_pid()
        control_tmp, _ = self.make_tree("gone", "merge tool, pid %d" % dead, prefix="merge-fresh-")
        held_tmp, held_wt = self.make_tree("held", "merge tool, pid %d" % dead, prefix="merge-fresh-")
        held_file = os.path.join(held_wt, "held.txt")
        with open(held_file, "w", encoding="utf-8") as handle:
            handle.write("held\n")
        holder = self.start_holder(os.path.dirname(self.tmpdir), held=held_file)
        self.assertTrue(self.holds_inside(holder, held_tmp), "scope: the live child must hold a file in the tree before add_worktree runs")

        tmp, wt = merge.add_worktree(self.repo, self.head)
        self.addCleanup(merge.drop_worktree, self.repo, tmp, wt)
        self.assertFalse(os.path.exists(control_tmp), "control: a dead merge-fresh tree with no process in it must be removed")
        self.assertTrue(os.path.isdir(held_tmp), "a merge-fresh tree whose launcher pid is dead must stay while a live child holds a file in it")

    @unittest.skipUnless(os.path.isdir("/proc/self"), "the holder's working folder is read from /proc")
    def test_a_run_folder_of_each_kind_with_a_dead_pid_stays_while_a_live_child_is_in_it(self):
        """A ci-job-lint, ci-job-pin or mutate_guard folder whose pid is dead stays while a live process has its working folder in
        it. A dead folder with no process in it, in the same sweep, goes."""
        dead = reaped_child_pid()
        held, holders, control = {}, {}, {}
        self.read_real_processes()  # each live child is found by its working folder, which only the real reader reads
        for kind, pattern in self.PLAIN_KINDS.items():
            control[kind] = self.make_folder(pattern % dead)
            held[kind] = self.make_folder((pattern % dead).replace("run", "held"))
            holders[kind] = self.start_holder(held[kind], name=kind)
            self.assertTrue(self.holds_inside(holders[kind], held[kind]), "scope: the %s live child must be in its folder before add_worktree runs" % kind)

        tmp, wt = merge.add_worktree(self.repo, self.head)
        self.addCleanup(merge.drop_worktree, self.repo, tmp, wt)
        for kind in self.PLAIN_KINDS:
            with self.subTest(kind=kind, part="control"):
                self.assertFalse(os.path.exists(control[kind]), "control: a dead %s folder with no process in it must be removed" % kind)
            with self.subTest(kind=kind, part="held"):
                self.assertTrue(os.path.isdir(held[kind]), "a %s folder whose pid %d is dead must stay while a live child runs in it" % (kind, dead))

    # A read-only folder stops a removal on POSIX only, and root removes it anyway: the cases that need one run as a POSIX user.
    BLOCKABLE = os.name != "nt" and not (hasattr(os, "geteuid") and os.geteuid() == 0)
    BLOCKABLE_WHY = "a read-only folder stops a removal on POSIX only, and root removes it anyway"

    def blocked_tree(self, name, where="tree"):
        """A locked merge-wt tree from make_tree, with a read-only folder that git cannot empty: `stuck` in the worktree (where "tree") or in
        the merge-wt folder beside it (where "folder"). -> (tmp, wt, stuck)."""
        tmp, wt = self.make_tree(name, "merge tool, pid %d" % os.getpid())
        stuck = os.path.join(wt if where == "tree" else tmp, "stuck")
        os.makedirs(stuck)
        with open(os.path.join(stuck, "held.txt"), "w", encoding="utf-8") as handle:
            handle.write("held\n")
        os.chmod(stuck, 0o500)
        self.addCleanup(os.chmod, stuck, 0o700)  # registered after make_tree's cleanup, so it runs first: the drop can empty the folder
        return tmp, wt, stuck

    def drop_printed(self, tmp, wt):
        """drop_worktree of one tree, with what it prints on either stream. -> (its return value, the non-blank lines it printed)."""
        self.dropped_by_case.add(tmp)
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            ret = merge.drop_worktree(self.repo, tmp, wt)
        return ret, [line for line in out.getvalue().splitlines() if line.strip()]

    def drop_at_exit(self, tmp, wt):
        """make_tree's cleanup. A folder the case already dropped or removed gets a second drop here, and that drop's output is no claim
        of the case, so it stays off the run's output. Any other folder's drop prints as usual."""
        if tmp not in self.dropped_by_case:
            merge.drop_worktree(self.repo, tmp, wt)
            return
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            merge.drop_worktree(self.repo, tmp, wt)

    def refused_removal(self, name):
        """A blocked tree, and a twin in the same state. The twin's removal runs through git alone, so the expected exit code and first
        stderr line come from git, with the twin's tree path swapped for the blocked tree's. -> (tmp, wt, the twin's exit code, that line)."""
        tmp, wt, _ = self.blocked_tree(name)
        twin_tmp, twin_wt, _ = self.blocked_tree(name + "-twin")
        merge.git(self.repo, "worktree", "unlock", twin_wt)
        code, out = merge.git(self.repo, "worktree", "remove", "--force", twin_wt)
        self.dropped_by_case.add(twin_tmp)  # the case ran the twin's removal itself, so the twin's cleanup is a second drop
        first = out.splitlines()[0] if out.strip() else ""
        return tmp, wt, code, first.replace(twin_wt, wt)

    @unittest.skipUnless(BLOCKABLE, BLOCKABLE_WHY)
    def test_a_refused_worktree_removal_prints_one_line(self):
        """`git worktree remove` exits non-zero on a tree it cannot empty: drop_worktree prints one line for that tree, and no more."""
        tmp, wt, stuck = self.blocked_tree("refused")
        self.assertFalse(os.access(stuck, os.W_OK), "scope: the blocked folder must be read-only, or the removal is not refused")
        _, printed = self.drop_printed(tmp, wt)
        self.assertEqual(len(printed), 1, "a removal git refuses prints one line for the tree; printed %r" % (printed,))

    @unittest.skipUnless(BLOCKABLE, BLOCKABLE_WHY)
    def test_the_line_for_a_refused_removal_names_the_tree(self):
        tmp, wt, stuck = self.blocked_tree("refused")
        self.assertFalse(os.access(stuck, os.W_OK), "scope: the blocked folder must be read-only, or the removal is not refused")
        _, printed = self.drop_printed(tmp, wt)
        self.assertTrue(any(os.path.basename(tmp) in line for line in printed),
                        "the line for a refused removal names the merge-wt folder %s; printed %r" % (os.path.basename(tmp), printed))

    @unittest.skipUnless(BLOCKABLE, BLOCKABLE_WHY)
    def test_the_line_for_a_refused_removal_carries_the_exit_code(self):
        tmp, wt, code, first = self.refused_removal("refused")
        self.assertNotEqual(code, 0, "scope: the twin's removal must be refused by git, or the case proves nothing")
        _, printed = self.drop_printed(tmp, wt)
        # the path and git's own text hold digits: strip them, so only the tool's exit code can match
        rest = [line.replace(first, "").replace(wt, "").replace(tmp, "") for line in printed]
        self.assertTrue(any(re.search(r"\b%d\b" % code, line) for line in rest),
                        "the line for a refused removal carries git's exit code %d; printed %r" % (code, printed))

    @unittest.skipUnless(BLOCKABLE, BLOCKABLE_WHY)
    def test_the_line_for_a_refused_removal_carries_the_first_stderr_line(self):
        tmp, wt, code, first = self.refused_removal("refused")
        self.assertNotEqual(code, 0, "scope: the twin's removal must be refused by git, or the case proves nothing")
        self.assertTrue(first, "scope: git must print a stderr line for the refused twin, or the case proves nothing")
        _, printed = self.drop_printed(tmp, wt)
        self.assertTrue(any(first in line for line in printed),
                        "the line for a refused removal carries git's first stderr line %r; printed %r" % (first, printed))

    @unittest.skipUnless(BLOCKABLE, BLOCKABLE_WHY)
    def test_a_refused_worktree_removal_returns_false(self):
        tmp, wt, stuck = self.blocked_tree("refused")
        self.assertFalse(os.access(stuck, os.W_OK), "scope: the blocked folder must be read-only, or the removal is not refused")
        ret, _ = self.drop_printed(tmp, wt)
        self.assertIs(ret, False, "drop_worktree returns False for a tree it did not remove, so the caller reads it as kept; returned %r" % (ret,))

    @unittest.skipUnless(BLOCKABLE, BLOCKABLE_WHY)
    def test_a_folder_left_after_a_removal_prints_one_line(self):
        """The tree is removed, but the merge-wt folder beside it cannot be emptied: the folder stays, and drop_worktree says so once."""
        tmp, wt, stuck = self.blocked_tree("left", where="folder")
        self.assertFalse(os.access(stuck, os.W_OK), "scope: the folder beside the tree must be read-only, or the folder does not stay")
        _, printed = self.drop_printed(tmp, wt)
        self.assertEqual(len(printed), 1, "a merge-wt folder that stays after the removal prints one line for the tree; printed %r" % (printed,))

    @unittest.skipUnless(BLOCKABLE, BLOCKABLE_WHY)
    def test_a_folder_left_after_a_removal_returns_false(self):
        tmp, wt, stuck = self.blocked_tree("left", where="folder")
        self.assertFalse(os.access(stuck, os.W_OK), "scope: the folder beside the tree must be read-only, or the folder does not stay")
        ret, _ = self.drop_printed(tmp, wt)
        self.assertIs(ret, False, "drop_worktree returns False when the merge-wt folder stays, so the caller reads the tree as kept; returned %r" % (ret,))

    def test_a_removal_that_succeeds_prints_no_line(self):
        """Control: a tree git removes and the folder empties, so there is nothing to report."""
        tmp, wt = self.make_tree("clean", "merge tool, pid %d" % os.getpid())
        self.assertTrue(os.path.isdir(tmp), "scope: the tree must exist before the drop, or the case proves nothing")
        _, printed = self.drop_printed(tmp, wt)
        self.assertEqual(printed, [], "a removal that succeeds prints no line; printed %r" % (printed,))

    def test_a_removal_that_succeeds_returns_true(self):
        tmp, wt = self.make_tree("clean", "merge tool, pid %d" % os.getpid())
        self.assertTrue(os.path.isdir(tmp), "scope: the tree must exist before the drop, or the case proves nothing")
        ret, _ = self.drop_printed(tmp, wt)
        self.assertIs(ret, True, "drop_worktree returns True for a tree it removed; returned %r" % (ret,))

    def test_dropping_a_tree_that_is_already_gone_prints_no_line_and_returns_true(self):
        """A tree the first drop removed is gone. git refuses a removal of a gone tree, and that is no failure: the second drop prints
        nothing and returns True."""
        tmp, wt = self.make_tree("twice", "merge tool, pid %d" % os.getpid())
        first_ret, _ = self.drop_printed(tmp, wt)
        self.assertIs(first_ret, True, "scope: the first drop of a clean tree must return True, or the second drop proves nothing; returned %r" % (first_ret,))
        self.assertFalse(os.path.exists(tmp), "scope: the first drop must remove the folder, or the second drop is not a drop of a gone tree")
        ret, printed = self.drop_printed(tmp, wt)
        self.assertEqual(printed, [], "a drop of a tree that is already gone prints no line; printed %r" % (printed,))
        self.assertIs(ret, True, "a drop of a tree that is already gone returns True; returned %r" % (ret,))


class ProducerFolderNames(unittest.TestCase):
    """A run folder that a real producer makes carries the run's pid in its name, so the merge tool's sweep can find it once the
    run is dead. Each case calls the producer itself, so a producer that drops the pid goes red here."""

    def test_mutate_guard_names_its_work_folder_with_the_run_pid(self):
        """A default run of hooks/mutate_guard.py names its work folder with the pid of that run. The run stops once it has named it.
        The mutation list is empty here: a stale anchor in the real list ends a run before its work folder, and that is not this case."""
        import mutate_guard  # noqa: E402  the real tool, from hooks/ (on the path, see the top of this file)
        made = []

        class Stop(Exception):
            """Ends the run as soon as the work folder is named: nothing past it is needed here."""

        def mkdtemp(*args, **kwargs):
            made.append(kwargs.get("prefix"))
            raise Stop()

        patches = [unittest.mock.patch.object(tempfile, "mkdtemp", mkdtemp), unittest.mock.patch.object(sys, "argv", ["mutate_guard.py"]),
                   unittest.mock.patch.object(mutate_guard, "MUTATIONS", [])]
        with contextlib.ExitStack() as stack:
            for patch in patches:
                stack.enter_context(patch)
            try:
                mutate_guard.main()
            except Stop:
                pass
        self.assertEqual(len(made), 1, "scope: a default run must reach its work folder as its first temp folder, made %r" % made)
        self.assertEqual(made[0], "mutate_guard_%d-" % os.getpid(),
                         "mutate_guard must name its work folder with the run's pid, got prefix %r" % made[0])


class WorkFolderOnSignal(unittest.TestCase):
    """hooks/mutate_guard.py's work folder is removed when a signal ends the run, as when it ends normally. Each case starts the real main() in
    a child with no mutation, and the mutant run is a block, so the folder exists while the run is up. A TERM or HUP skips the folder's cleanup
    unless the run handles the signal."""

    def start_child(self, end=False, second_term=False):
        """A run of the child with its TMPDIR in a folder of this run. end: the block returns at once, so the run ends by itself.
        second_term: the child sends itself a TERM from inside the work folder's clean-up, as a group TERM does after the first."""
        tmp = tempfile.mkdtemp(prefix="mutate-sig-", dir=run_folder())
        env = {**os.environ, "TMPDIR": tmp, "MUTATE_END": "1" if end else "", "MUTATE_SECOND_TERM": "1" if second_term else ""}
        proc = subprocess.Popen([sys.executable, os.path.abspath(__file__), "--mutate-child"], env=env, stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
        self.addCleanup(stop_group, proc)
        for line in proc.stdout:  # the child prints READY once its work folder exists and the mutant run starts
            if line.strip() == "READY":
                break
        else:
            self.fail("the run never reached the mutant run: " + proc.stderr.read())
        return proc, tmp

    @staticmethod
    def work_folders(tmp, pid):
        """The work folders of the run `pid` in its TMPDIR."""
        return [n for n in os.listdir(tmp) if n.startswith("mutate_guard_%d-" % pid)]

    @unittest.skipIf(os.name == "nt", "a Windows process gets no SIGTERM handler run, so its work folder is not removed there")
    def test_sigterm_removes_the_work_folder(self):
        self.assert_signal_removes_work_folder(signal.SIGTERM)

    @unittest.skipIf(os.name == "nt", "a Windows process gets no SIGHUP handler run, so its work folder is not removed there")
    def test_sighup_removes_the_work_folder(self):
        self.assert_signal_removes_work_folder(signal.SIGHUP)

    @unittest.skipIf(os.name == "nt", "a Windows process gets no SIGTERM handler run, so its work folder is not removed there")
    def test_a_second_term_in_clean_up_still_removes_the_work_folder(self):
        """A group TERM sends the child a second TERM while the work folder is removed. That TERM must not cut the removal short."""
        proc, tmp = self.start_child(second_term=True)
        self.assertEqual(len(self.work_folders(tmp, proc.pid)), 1, "scope: one work folder named with the run's pid must exist while the run is up")
        proc.send_signal(signal.SIGTERM)
        try:
            proc.wait(timeout=60)
        except subprocess.TimeoutExpired:
            self.fail("the mutate_guard run did not exit within 60 s of a TERM")
        self.assertEqual(self.work_folders(tmp, proc.pid), [], "a second TERM during clean-up cut the work folder's removal short")

    def assert_signal_removes_work_folder(self, sig):
        proc, tmp = self.start_child()
        held = self.work_folders(tmp, proc.pid)
        self.assertEqual(len(held), 1, "scope: one work folder named with the run's pid must exist while the run is up, got %r" % held)
        proc.send_signal(sig)
        try:
            proc.wait(timeout=60)
        except subprocess.TimeoutExpired:
            self.fail("the mutate_guard run did not exit within 60 s of %s" % sig.name)
        self.assertEqual(self.work_folders(tmp, proc.pid), [], "%s to the mutate_guard run left its work folder behind" % sig.name)

    def test_a_normal_end_removes_the_work_folder(self):  # a control: the run's own finally removes the folder when no signal comes
        proc, tmp = self.start_child(end=True)
        self.assertEqual(len(self.work_folders(tmp, proc.pid)), 1, "scope: one work folder must exist while the run is up")
        proc.wait(timeout=60)
        self.assertEqual(proc.returncode, 0, proc.stderr.read())
        self.assertEqual(self.work_folders(tmp, proc.pid), [], "a normal end left the work folder behind")


TYPE_DOCS, TYPE_SCREENS, TYPE_PLUMBING = "type:docs", "type:screens", "type:plumbing"

class HostInfoLabels(unittest.TestCase):
    """Host.info reads a pull request's label names from the REST object it already holds: a single read and a list row alike, no extra call."""
    def test_a_single_read_carries_its_label_names(self):
        row = REST.pull(7, "a" * 40, "feat", "main")
        row["labels"] = [{"name": TYPE_DOCS}, {"name": merge.PR_BATCH_LABEL}]
        self.assertEqual(merge.Host.info(row).get("labels"), [TYPE_DOCS, merge.PR_BATCH_LABEL], "Host.info does not return the pull request's label names")

    def test_a_list_row_carries_its_label_names(self):
        row = REST.list_item(7, "a" * 40, "feat", "main")
        row["labels"] = [{"name": TYPE_SCREENS}]
        self.assertEqual(merge.Host.info(row).get("labels"), [TYPE_SCREENS], "Host.info does not return the label names of a list row")

    def test_a_pull_request_with_no_label_reads_an_empty_list(self):
        self.assertEqual(merge.Host.info(REST.pull(7, "a" * 40, "feat", "main")).get("labels"), [], "Host.info gives no empty label list for a pull request with no label")

class HostOpenPrOfHead(unittest.TestCase):
    """Host.open_pr_of_head, the REST read of the open pull request whose head is HEAD. No caller reads it now: bin/cheap-lints reads the body with
    open_pr_body (one `gh pr list`), and `--diff` reads no GitHub at all. It is one
    `commits/<sha>/pulls` read, matched on the open state and on the head's own sha, never on a branch name. A failed or unreadable reply
    is a Stop, so the caller reads the description as not read, never as empty."""
    HEAD = "c" * 40

    def read_head(self, reply, sha=HEAD):
        host = merge.Host(required=["checks"], base="main", minute=60, now=lambda: 1000.0, pause=lambda s: None)
        with unittest.mock.patch.object(host, "api", return_value=reply) as api:
            found = host.open_pr_of_head(sha)
        return found, api

    def test_an_open_pull_request_whose_head_is_the_sha_is_found(self):
        rows = [REST.pull(8, "d" * 40, "moved", "main"), REST.pull(7, self.HEAD, "feat", "main", body="Rules checked: x - no change")]
        found, api = self.read_head((0, json.dumps(rows)))
        api.assert_called_once_with("commits/%s/pulls" % self.HEAD, memo=False)  # one fresh read of the commit's pull requests
        self.assertIsNotNone(found, "an open pull request whose head is HEAD is not found")
        self.assertEqual((found["head"], found["branch"], found["body"]), (self.HEAD, "feat", "Rules checked: x - no change"),
                         "the found pull request is not the one whose head is HEAD: %r" % found)

    def test_a_closed_pull_request_whose_head_is_the_sha_is_not_found(self):
        found, _api = self.read_head((0, json.dumps([REST.pull(7, self.HEAD, "feat", "main", state="closed")])))
        self.assertIsNone(found, "a closed pull request with head HEAD is found: %r" % found)

    def test_an_open_pull_request_whose_head_moved_past_the_sha_is_not_found(self):
        found, _api = self.read_head((0, json.dumps([REST.pull(7, "d" * 40, "feat", "main")])))
        self.assertIsNone(found, "an open pull request whose head moved off HEAD is found: %r" % found)

    def test_no_pull_request_holds_the_sha_reads_none(self):
        found, _api = self.read_head((0, "[]"))
        self.assertIsNone(found, "an empty reply gives a pull request: %r" % found)

    def test_a_failed_or_unreadable_read_is_a_stop(self):
        for reply in ((1, 'HTTP/2 500\n\n{"message":"Server Error"}'), (0, "not json"), (0, json.dumps({"message": "Not Found"}))):
            with self.subTest(reply=reply):
                with self.assertRaises(merge.Stop):
                    self.read_head(reply)


class ReviewTallySinceForm(unittest.TestCase):
    """`merge --review-tally --since` takes a UTC time only, as before: a bare day is a usage refusal (exit 2) that reads no comment. The status sweep's
    --since takes a day as well (since_arg), so the two forms are read by different flags."""

    def run_tally(self, *argv):
        """-> (rc, output, host) of `merge --review-tally <argv>` through merge.main, with a PullsHost that holds no comment. A usage refusal exits through argparse."""
        host = PullsHost([], {}, comments=[])
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            try:
                rc = merge.main(["--review-tally", *argv], host=host)
            except SystemExit as e:
                rc = e.code
        return rc, out.getvalue(), host

    def test_a_bare_day_after_review_tally_since_is_refused_as_before_and_reads_no_comment(self):
        rc, out, host = self.run_tally("--since", "2026-11-14")
        self.assertEqual(rc, 2, f"--review-tally --since 2026-11-14 exits {rc}, want the usage refusal, 2: {out[-300:]}")
        self.assertIn("is not a UTC time like 2026-11-14T00:00:00Z", out, f"the refusal does not name the UTC form: {out[-300:]}")
        self.assertEqual(host.list_calls, [], f"the refused run read the comments anyway: {host.list_calls}")

    def test_control_a_utc_time_after_review_tally_since_still_runs_and_reads_the_comments(self):
        rc, out, host = self.run_tally("--since", "2026-11-14T00:00:00Z")
        self.assertEqual(rc, 0, f"--review-tally with a UTC --since exits {rc}: {out[-300:]}")
        self.assertEqual([rel for rel, _fields in host.list_calls], ["issues/comments"], "the tally did not read the comments once")

class ReadyMarkHost(unittest.TestCase):
    """The real merge.Host.ready. On a computer it marks a draft ready with `gh pr ready <n>` (the repo's -R, no --undo) and returns (True, ""); a refused call returns its output. A cloud session has no GraphQL: it posts pulls/<n>/ccr/ready_for_review and reads the pull request back (GitHub's answer to that route is unmeasured, so these cases answer it)."""
    PASSED, MOVED = "a" * 40, "b" * 40

    def host(self, sent, answer=(0, "")):
        h = merge.Host(repo=FAKE_REPO, cwd=os.getcwd())
        h.gh = lambda args, cwd=None, **kw: (sent.append(list(args)), answer)[1]  # records each gh call and answers it; no gh runs
        return h

    def test_a_computer_marks_the_draft_ready_with_gh_pr_ready(self):
        sent = []
        with unittest.mock.patch.dict(os.environ, {"CLAUDE_CODE_REMOTE": ""}):
            ok, why = self.host(sent).ready(7)
        self.assertEqual(sent, [["pr", "ready", "7", "-R", FAKE_REPO]], "the local ready mark sent no `gh pr ready 7 -R <repo>`: %r" % sent)
        self.assertTrue(ok, why)

    def test_a_refused_ready_mark_returns_the_refusal_output(self):
        sent = []
        with unittest.mock.patch.dict(os.environ, {"CLAUDE_CODE_REMOTE": ""}):
            ok, why = self.host(sent, answer=(1, "HTTP 422: Unprocessable Entity")).ready(7)
        self.assertFalse(ok, "a refused ready mark reads as marked")
        self.assertIn("HTTP 422", why, "the refusal's output did not reach the caller: %r" % why)

    def cloud_ready(self, post=(0, '{"note": "ccr-answer-marker"}'), draft_after=False, moved=False, passed=PASSED, moved_after=False, ready_before=False):
        """The caller's read of the pull request at the head that passed, then ready(7) in cloud, over a fake REST that answers the POST with `post`.
        `draft_after`: the draft field of every read after the POST. `moved`, `moved_after`: the head moves after the caller's read, or with the POST.
        `ready_before`: the pull request is no draft before ready. `passed`: the head the ready pass checked, None for no pass. A `post` that is an
        exception is raised, as Host.gh does on a network error. -> (ok, why, the gh calls of ready alone); ok is merge.Stop when ready stops."""
        sent, state = [], {"head": self.PASSED, "draft": True}

        def gh(args, cwd=None, **kw):
            sent.append(list(args))
            if "POST" in args:
                state["draft"] = draft_after
                if moved_after:
                    state["head"] = self.MOVED
                if isinstance(post, Exception):
                    raise post
                return post
            row = REST.pull(7, state["head"], "feat", "main")
            row["draft"] = state["draft"]
            return 0, json.dumps(row)

        host = merge.Host(repo=FAKE_REPO, cwd=os.getcwd())
        host.gh = gh
        with unittest.mock.patch.dict(os.environ, {"CLAUDE_CODE_REMOTE": "true"}), unittest.mock.patch.object(merge, "APP_READS", False):
            self.assertEqual(host.pr(7)["head"], self.PASSED, "fixture: the caller's read is not at the passed head")
            if moved:
                state["head"] = self.MOVED
            if ready_before:
                state["draft"] = False
            host.passed_head = passed
            del sent[:]
            try:
                ok, why = host.ready(7)
            except merge.Stop as e:
                ok, why = merge.Stop, str(e)
        return ok, why, sent

    def posted(self, sent):
        """Assert that the one write is the ready mark by REST. -> the index of that call in `sent`."""
        route = "repos/%s/pulls/7/ccr/ready_for_review" % FAKE_REPO
        writes = [i for i, args in enumerate(sent) if "GET" not in args]
        self.assertEqual([sent[i][:4] for i in writes], [["api", route, "-X", "POST"]], "a cloud session did not POST the ready mark once: %r" % sent)
        return writes[0]

    def assert_handed_over(self, why):
        self.assertIn("owner's computer", why, "the refusal does not hand the mark to a session on the owner's computer: %r" % why)
        for name in ("MCP", "mcp__", "update_pull_request"):  # the guard refuses that call to a lane
            self.assertNotIn(name, why, "the refusal names the MCP call, which the guard refuses to a lane: %r" % why)

    def test_a_cloud_session_marks_ready_by_rest_and_reads_it_back(self):
        ok, why, sent = self.cloud_ready()
        at = self.posted(sent)
        self.assertIn("repos/%s/pulls/7" % FAKE_REPO, [args[1] for args in sent[at + 1:]], "the pull request was not read back after the POST: %r" % sent)
        self.assertTrue(ok, why)

    def test_a_refused_cloud_ready_mark_prints_the_answer_and_hands_it_over(self):
        ok, why, sent = self.cloud_ready(post=(1, "HTTP 403: ccr-refusal-marker"), draft_after=True)
        self.posted(sent)
        self.assertFalse(ok, "a refused ready mark reads as marked")
        self.assertIn("HTTP 403: ccr-refusal-marker", why, "GitHub's answer did not reach the caller: %r" % why)
        self.assert_handed_over(why)

    def test_an_accepted_cloud_ready_mark_that_reads_back_as_draft_is_not_ready(self):
        ok, why, sent = self.cloud_ready(draft_after=True)
        self.posted(sent)
        self.assertFalse(ok, "a pull request that still reads as a draft is reported ready")
        self.assertIn("ccr-answer-marker", why, "GitHub's answer did not reach the caller: %r" % why)
        self.assert_handed_over(why)

    def test_a_cloud_ready_mark_on_a_moved_head_is_not_reported_ready(self):
        ok, why, _sent = self.cloud_ready(moved=True)
        self.assertFalse(ok, "a head that did not pass the ready checks is reported ready")
        self.assertIn("head", why.lower(), "the answer does not say that the head moved: %r" % why)

    def test_a_cloud_ready_mark_with_no_passed_head_stops_and_posts_nothing(self):
        ok, why, sent = self.cloud_ready(passed=None)
        self.assertEqual([args for args in sent if "POST" in args], [], "a ready mark was posted though no head passed the ready checks: %r" % sent)
        self.assertIs(ok, merge.Stop, "a run with no passed head did not stop: %r" % why)

    def test_a_cloud_ready_post_lost_to_the_network_is_judged_by_the_read_back(self):
        lost = merge.Stop("ccr-network-marker")
        ok, why, sent = self.cloud_ready(post=lost)
        self.posted(sent)
        self.assertIs(ok, True, "a lost reply on a mark that landed is not read back as ready: %r" % why)
        ok, why, sent = self.cloud_ready(post=lost, draft_after=True)
        self.posted(sent)
        self.assertIs(ok, False, "a lost reply on a pull request that still reads as a draft is not a plain refusal: %r" % why)
        self.assertIn("ccr-network-marker", why, "the network error did not reach the caller: %r" % why)

    def test_a_head_that_moves_after_the_cloud_ready_post_is_not_reported_ready(self):
        ok, why, sent = self.cloud_ready(moved_after=True)
        self.posted(sent)
        self.assertIs(ok, merge.Stop, "a pull request ready at an unchecked head did not stop the run: %r" % why)
        ok, why, sent = self.cloud_ready(moved_after=True, draft_after=True)
        self.posted(sent)
        self.assertIs(ok, False, "a draft at a new head is not a plain refusal: %r" % why)
        self.assertIn("--ready", why, "the refusal does not say to run --ready again: %r" % why)

    def test_a_pull_request_already_ready_at_a_moved_head_stops_with_nothing_posted(self):
        ok, why, sent = self.cloud_ready(moved=True, ready_before=True)
        self.assertEqual([args for args in sent if "POST" in args], [], "a ready mark was posted for a moved head: %r" % sent)
        self.assertIs(ok, merge.Stop, "a pull request already ready at an unchecked head did not stop the run: %r" % why)




class QueueCiteWording(unittest.TestCase):
    def test_the_queue_cite_does_not_call_the_queue_a_trial(self):
        """The merge queue stands (decision merge-needs-current-base, section "The queue (on, standing)"), so the cite that every queue refusal
        prints must not call it a one-day trial."""
        cite = merge.QUEUE_CITE.lower()
        self.assertIn("merge-needs-current-base", cite, "scope: QUEUE_CITE does not name the queue decision: " + merge.QUEUE_CITE)  # so an empty cite cannot pass the wording checks
        for word in ("trial", "one-day"):
            self.assertNotIn(word, cite, "QUEUE_CITE calls the queue %r, but the queue stands: %s" % (word, merge.QUEUE_CITE))


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--sigchild":
        # A run that holds the lock in its merge call for a minute, for a signal to reach. It prints READY once it holds the lock.
        class Sleep(FakeHost):
            def merge(self, n, method, sha):
                print("READY", flush=True)
                time.sleep(60)
                return None, "slept"
        install_model_guard()
        cpu_wait.start_quiet()  # a child: a patch in the test process does not reach it, and a confirm may reach the ready checks
        disk_floor.start_clear()  # a child: the floor is stood in here too, for the same reason
        os.chdir(sys.argv[2])
        host, lock = Sleep(sys.argv[2], None), merge.GitLock(sys.argv[2])
        if merge.main(["7", "--confirm"], host=host, lock=lock):  # the first confirm pushes the claim and stops
            sys.exit(1)
        sys.exit(merge.main(["7", "--confirm"], host=host, lock=lock))  # the second confirm merges the claim: its merge call sleeps
    if len(sys.argv) == 3 and sys.argv[1] == "--child":
        # A run that dies without cleanup: os._exit at the merge call after the claim push, so no `finally` runs.
        class Die(FakeHost):
            def merge(self, n, method, sha):
                os._exit(9)
        install_model_guard()
        cpu_wait.start_quiet()  # a child: a patch in the test process does not reach it, and a confirm may reach the ready checks
        disk_floor.start_clear()  # a child: the floor is stood in here too, for the same reason
        os.chdir(sys.argv[2])
        host, lock = Die(sys.argv[2], None), merge.GitLock(sys.argv[2])
        if merge.main(["7", "--confirm"], host=host, lock=lock):  # the first confirm pushes the claim and stops
            sys.exit(1)
        sys.exit(merge.main(["7", "--confirm"], host=host, lock=lock))  # the second confirm merges the claim: its merge call dies
    if len(sys.argv) == 2 and sys.argv[1] == "--mutate-child":
        # hooks/mutate_guard.py's real main() with no mutation: it names and makes its work folder, then calls the mutant run, which is a
        # block here. The block ends when stdin closes, or at once when MUTATE_END is set.
        import mutate_guard
        def block(*args, **kwargs):
            print("READY", flush=True)
            if not os.environ.get("MUTATE_END"):
                sys.stdin.read()
            return 0
        if os.environ.get("MUTATE_SECOND_TERM"):
            # The clean-up's rmtree gets a TERM first, as a group TERM sends the child a second one; the real rmtree then runs.
            real_rmtree = mutate_guard.shutil.rmtree
            def rmtree_after_a_term(path, *args, **kwargs):
                os.kill(os.getpid(), signal.SIGTERM)
                return real_rmtree(path, *args, **kwargs)
            mutate_guard.shutil.rmtree = rmtree_after_a_term
        mutate_guard.MUTATIONS = []
        mutate_guard.mutate_shared.run_mutants = block
        sys.exit(mutate_guard.main())
    unittest.main(testLoader=shard_loader("MERGE_SHARD", lambda s: select_tests(s, os.environ.get("MERGE_TESTS", ""))))
