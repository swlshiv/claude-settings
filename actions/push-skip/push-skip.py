#!/usr/bin/env python3
"""The push skip decision: it decides whether a push to main can skip the checks its tree already passed (decision push-skip-on-proven-tree).

This is the shared action's script (actions/push-skip/action.yml). Child repos pin the action, and this repo's checks.yml calls it.
Writes two lines to $GITHUB_OUTPUT (stdout when unset): skip=true or skip=false, then base=<40-hex sha or empty>. It exits 0 on every
path, so the push-skip job is a visible success and scope reads its output.

base is the proven base of a scoped push (proven_base): the head of the newest completed, successful push run of the calling workflow
on main whose suites ran, among the runs with an id below this run's GITHUB_RUN_ID (a newer run is never a base and never a stop, and
this run's own record never counts). Empty means every flag stays on. A run not yet completed (queued, in progress, waiting, requested,
pending) on its first attempt is passed over with no read. A run not completed on attempt 2 or later (a re-run in flight, whose first
attempt completed) gives none, and the printed line names that run. A run that push-skip skipped whole is passed over. A cancelled run that no job started in and a newer push run replaced
(clear_rule.superseded_run) is passed over, at the cost of one jobs read. A completed run that is not a success (red, cancelled after a job started, timed out) gives none, and the printed line names that run and its conclusion. Any read error, malformed reply, or full page
with no usable run gives none and says "unknown". A skip=true push, and any event but a push, writes an empty base: scope does not run
on a skip, and a schedule or dispatch run never scopes.

skip=true only when the push commit's tree equals the head tree of a pull request the push commit belongs to, and that pull request's
run passed, narrowed or full, in one of two forms, or when a merge queue run of the push commit itself passed (form 3). Main then runs none
of its suites for that merge:
  1. a batch-* head (an integration pull request): its all-jobs-passed check run concluded success and so did every suite job.
  2. any other merged pull request head (a lone lane): its newest checks run is a completed pull request run, concluded success or cancelled (the
     cancel-on-close workflow cancels the whole run after a merge), in which all-jobs-passed and every suite job succeeded. A suite step that scope skipped (a narrowed run) does not stop the skip: the
     suites the diff left out are not re-run on main until a later change touches them.
  3. the push commit itself: a merge queue ran it as a group's head before main moved to it. Its newest merge queue run of the calling
     workflow is completed and concluded success, in which all-jobs-passed and every suite job succeeded, judged as form 2 judges
     a pull request run. A cancelled merge queue run proves nothing (form 2's cancelled run is the cancel-on-close workflow's, which
     cancels a queue run only when the queue deleted its group's branch unmerged). PROOF_EVENTS names the events whose run proves a commit (PR_HEAD_EVENT for a pull request head, PUSH_COMMIT_EVENT for the push commit), and each runs read of a proof run takes its event from it.
A records-only run (every suite job skipped, scope and all-jobs-passed succeeded) is proven too, unless the fast-PR marker job
(QUEUE_DEFERRED_JOB) ran: a queued ready run has that shape, and its suites run in the merge queue, so it proves nothing.
A suite job that the run skipped (conclusion skipped) is proven, never a gap, only when all three hold: its name is a key of the
calling workflow's all-jobs-passed scope-skips input, the same run's scope job succeeded, and the same run's all-jobs-passed
succeeded. The map is read from the caller's workflow file with the rules reader (scope_skips_map), never from testing/, since a
pinned copy of this action has no testing/. Any other skipped job is not proven.
Anything else runs everything: a direct push, an admin merge with no green run, a tree mismatch, a red, draft or
in-progress run, a cancelled run whose jobs did not all pass, a run of another head or workflow, gives skip=false (the push then runs
its scoped suites: scope diffs from base when there is one, else every flag is on). A schedule or workflow_dispatch run (EVENT) never skips. Any error from the read,
of any type, writes skip=false and says "unknown": an unknown state never skips, and an unknown base gives every flag on.

The suite jobs are the jobs all-jobs-passed needs in the CALLING repo's workflow ($GITHUB_WORKSPACE/$WORKFLOW), minus the bookkeeping
jobs. lint/all_jobs_passed_rules.py reads them (split_jobs, the one reader), loaded from this action's own checkout, so a child repo
that pins this action by SHA gets the reader its pin carries. Nothing is copied here.

A skipped push run clears no red nightly: a push run with push-skip success and scope skipped is evidence for the push group only,
and a skipped job is never a pass (actions/ci-alarm/clear_rule.py, merge/test_merge.py).

Input (env): PUSH_TREE (the push commit's tree sha), REPO (owner/name), GH_TOKEN, HEAD_SHA (the push commit), EVENT (the event name),
GITHUB_WORKSPACE (the calling checkout; unset reads this repo), WORKFLOW (the calling workflow's path, default
.github/workflows/checks.yml). PRS_JSON is a stand-in for the read: a JSON list of integration PR heads, each {"head_branch",
"tree", "status", "conclusion"} (lint/test_push_skip.py). Cost per push: one pull request list read; per batch head its commit and
one page of its check runs; per merged lone-lane head its commit, and, only when its tree is the push's tree, one runs read
and one jobs read; a push that no pull request proved adds one runs read for a merge queue run of the push commit, and one jobs read when
the commit has such a run; plus one read of the workflow file (the suite jobs and the scope-skips map come from the same text). A push that does not
skip adds the base search: one push runs read, then one jobs read per completed green push run it walks past (a run skipped whole is
walked past) until it finds one whose suites ran. No file written, no process kept.
"""
import functools
import importlib.util
import json
import os
import sys
import re
import urllib.parse

BATCH_PREFIX = "batch-"
MAIN = "main"
FULL_SHA = re.compile(r"[0-9a-f]{40}")
ROLLUP = "all-jobs-passed"
RUNNER_STEPS = ("Set up job", "Complete job")  # the steps the runner adds to every job, which conclude success when every step of the job skipped
PR_HEAD_EVENT = "pull_request"  # the run that proves a pull request head
PUSH_COMMIT_EVENT = "merge_group"  # the run that proves the push commit itself: the merge queue ran it as a group's head before main moved to it
PROOF_EVENTS = (PR_HEAD_EVENT, PUSH_COMMIT_EVENT)  # the events whose run of the workflow proves a commit; each runs read of a proof run takes its event from here
CANCEL_PROOF_EVENTS = (PR_HEAD_EVENT,)  # only a pull request run is cancelled after its merge (cancel-on-close), so only its cancelled run still proves the head; a merge queue run is cancelled only when the queue dropped or replaced its group and deleted its branch unmerged
DEFAULT_WORKFLOW = ".github/workflows/checks.yml"
PAGE = 100
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))  # the checkout this action came from: a pinned child repo gets claude-settings' copy
LINT = os.path.join(ROOT, "lint")
NIGHTLY_SKIP = os.path.join(ROOT, ".github", "scripts", "nightly-skip.py")
CLEAR_RULE = os.path.join(ROOT, "actions", "ci-alarm", "clear_rule.py")


class Unknown(Exception):
    """The read could not be judged: the script says skip=false."""


@functools.lru_cache(maxsize=None)
def _nightly_skip():
    """nightly-skip.py is the one home of the API reader. Its name has a hyphen, so it loads by path."""
    spec = importlib.util.spec_from_file_location("nightly_skip", NIGHTLY_SKIP)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@functools.lru_cache(maxsize=None)
def _clear_rule():
    """actions/ci-alarm/clear_rule.py is the one home of "a superseded run" (superseded_run), loaded by path as this action's other readers are."""
    spec = importlib.util.spec_from_file_location("clear_rule", CLEAR_RULE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@functools.lru_cache(maxsize=None)
def _rules():
    """lint/all_jobs_passed_rules.py is the one reader of a workflow's jobs, loaded by path since lint/ is no package."""
    sys.path.insert(0, LINT)
    spec = importlib.util.spec_from_file_location("all_jobs_passed_rules", os.path.join(LINT, "all_jobs_passed_rules.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def workflow_path(env):
    """The calling workflow's repo-relative path, as a run's `path` names it."""
    return env.get("WORKFLOW") or DEFAULT_WORKFLOW


@functools.lru_cache(maxsize=None)
def _suite_jobs(file):
    """The jobs a passing pull request run must have succeeded in: every job all-jobs-passed needs, except the bookkeeping jobs that
    decide, skip or fan in. Unknown when the workflow cannot be read or yields no check, since an empty list would let any run stand."""
    try:
        rules = _rules()
        with open(file, encoding="utf-8") as handle:
            text = handle.read()
        needed, _off, _problems = rules.split_jobs(text)
        names = rules.job_names(text)  # the check rows carry each job's name, not its id
        bookkeeping = {"scope", rules.ALL_JOBS_PASSED_JOB, rules.FAN_IN, rules.PUSH_SKIP_JOB, rules.NIGHTLY_SKIP_JOB}
    except Exception as ex:  # a missing file, a reader import error or a parse error all leave the suite list unknown
        raise Unknown("the suite jobs could not be read from %s (%s: %s)" % (file, type(ex).__name__, ex))
    suites = tuple(names.get(name, name) for name in needed if name not in bookkeeping)
    if not suites:
        raise Unknown("%s yields no suite job" % file)
    return suites


@functools.lru_cache(maxsize=None)
def _proof_jobs(file):
    """The jobs the daily skips on a queue run's proof: those whose job-level if carries the fast-PR clause and not the daily clause
    (rules.queue_proof_jobs). Unknown when the workflow cannot be read or yields none, since an empty list would let any run stand."""
    try:
        with open(file, encoding="utf-8") as handle:
            text = handle.read()
        labels = _rules().job_names(text)
        names = tuple(labels.get(name, name) for name in _rules().queue_proof_jobs(text))
    except Exception as ex:
        raise Unknown("the queue proof jobs could not be read from %s (%s: %s)" % (file, type(ex).__name__, ex))
    if not names:
        raise Unknown("%s yields no job the daily skips on a queue proof" % file)
    return names


def proof_jobs(env):
    """The jobs the strict reader judges: under GITHUB_WORKSPACE, or this repo's own when that is unset."""
    return _proof_jobs(os.path.join(env.get("GITHUB_WORKSPACE") or ROOT, workflow_path(env)))


def suite_jobs(env):
    """The suite jobs of the calling repo's workflow: under GITHUB_WORKSPACE, or this repo's own when that is unset."""
    return _suite_jobs(os.path.join(env.get("GITHUB_WORKSPACE") or ROOT, workflow_path(env)))


@functools.lru_cache(maxsize=None)
def _scope_skips(file):
    """The jobs the calling workflow's all-jobs-passed scope-skips input names, less those named for the fast-PR flag: a pull request run
    that skipped a suite job because its base has a merge queue never ran that suite, so it proves nothing for a push (the queue's own
    run is the proof). Unknown when the file or the reader cannot be read."""
    try:
        rules = _rules()
        with open(file, encoding="utf-8") as handle:
            text = handle.read()
        labels = rules.job_names(text)
        return frozenset(labels.get(name, name) for name, flags in rules.scope_skips_map(text).items() if rules.PR_FULL_FLAG not in flags)
    except Exception as ex:
        raise Unknown("the scope-skips map could not be read from %s (%s: %s)" % (file, type(ex).__name__, ex))


def scope_skips(env):
    """The names in the calling workflow's scope-skips input: a skipped job of one of them may be proven by its scope run."""
    return _scope_skips(os.path.join(env.get("GITHUB_WORKSPACE") or ROOT, workflow_path(env)))


def get(path, query, env, api=None):
    """One GET of the repo's REST API. `api` is the module with API and api_get that reads it: nightly-skip.py's by default, or the caller's own
    (the daily passes its own reader, so one reader serves both and a test's stand-in for it reaches here)."""
    api = api or _nightly_skip()
    url = "%s/repos/%s/%s" % (api.API, env["REPO"], path)
    if query:
        url += "?" + urllib.parse.urlencode(query)
    try:
        return api.api_get(url, env["GH_TOKEN"])
    except Exception as ex:  # any read error (URLError, a cut-off http.client.IncompleteRead, bad JSON) is an unknown state
        raise Unknown("the read of %s failed (%s: %s)" % (path, type(ex).__name__, ex))


def check_runs(env, sha):
    """The check runs of `sha`: one page of every job. Unknown on a full page, since a newer run may be missing."""
    body = get("commits/%s/check-runs" % sha, {"per_page": str(PAGE)}, env)
    runs = body.get("check_runs") if isinstance(body, dict) else None
    if not isinstance(runs, list):
        raise Unknown("the check runs read has no check_runs list")
    if len(runs) >= PAGE:
        raise Unknown("the check runs read is a full page, so a newer run may be missing")
    return runs


def newest_result(runs, name):
    """(status, conclusion) of the newest check run called `name` that ran, a queued one included. A skipped one is the draft run's,
    or a job the run left out, so it is not a result. ("none", None) when no check run ran."""
    ran = [r for r in runs if isinstance(r, dict) and r.get("name") == name and r.get("conclusion") != "skipped"]
    if not ran:
        return "none", None
    # A run with no started_at is queued and not started yet, so it is the newest: an older green run must not stand for it.
    newest = max(ran, key=lambda r: str(r.get("started_at") or "￿"))
    return newest.get("status"), newest.get("conclusion")


def rollup_result(env, sha, runs=None):
    """(status, conclusion) of the newest all-jobs-passed check run on `sha`. `runs` is the head's check runs when the caller read them."""
    return newest_result(check_runs(env, sha) if runs is None else runs, ROLLUP)


def suites_not_success(runs, env):
    """The checks whose newest check run that ran is missing or did not complete with success, sorted. A check the run skipped is no
    gap when the caller's scope-skips map names it and the same head's scope check run succeeded. The caller has read the head's
    all-jobs-passed as success, which is the third condition."""
    scope_ok = newest_result(runs, "scope") == ("completed", "success")
    deferred = newest_result(runs, _rules().QUEUE_DEFERRED_JOB) != ("none", None)
    if scope_ok and records_only_run(suite_jobs(env), lambda name: skipped_only(runs, name), deferred):
        return []  # a records-only run: the rollup the caller read as success is the proof (see records_only_run)
    skippable = scope_skips(env) if scope_ok else frozenset()
    return sorted(name for name in suite_jobs(env) if newest_result(runs, name) != ("completed", "success")
                  and not (name in skippable and skipped_only(runs, name)))


def records_only_run(suites, skipped, deferred):
    """True when every suite job was skipped and the fast-PR marker did not run (`deferred`), so the run is a records-only run once its scope and all-jobs-passed jobs have
    succeeded, which the caller has read. all-jobs-passed passes an all-skipped run only when scope's records_only_skip output is
    "true" (actions/all-jobs-passed/check.sh). The REST jobs read has no job outputs, so that rollup success is the readable proof.
    A queued ready run has the same shape, and the marker job is what tells them apart: its suites run in the merge queue."""
    return not deferred and bool(suites) and all(skipped(name) for name in suites)


def skipped_only(runs, name):
    """True when `name` has a check run, and every one concluded skipped: it never ran, as opposed to missing from the run."""
    rows = [r for r in runs if isinstance(r, dict) and r.get("name") == name]
    return bool(rows) and all(r.get("conclusion") == "skipped" for r in rows)


def proof_run_gap(env, sha, event, strict=False, api=None):
    """(run, gap) for the newest checks run of the commit `sha` with `event`, one of PROOF_EVENTS: gap is None when it is green, else the
    reason it proves nothing. run is None when the commit has no such run. Raises Unknown on a read that cannot be judged. `sha` is a
    pull request head (PR_HEAD_EVENT), or the push commit itself (PUSH_COMMIT_EVENT), which a merge queue ran as a group's head. Green:
    the run, all-jobs-passed and every suite job succeeded. A step that scope skipped inside a succeeded job is no gap (a narrowed run).
    So is a records-only run: scope and all-jobs-passed succeeded and every suite job was skipped. A newest run that concluded cancelled
    counts too when those job checks pass, for a pull request run only (CANCEL_PROOF_EVENTS): the cancel-on-close workflow cancels the
    whole run after a merge, which leaves the run cancelled and its jobs green. A merge queue run that was cancelled proves nothing.
    A run of another event is no proof for this commit, whatever it concluded.
    `strict` (the daily's reader, queue_run_proves) drops both excuses: a records-only run and a suite job that scope skipped are gaps, so the
    run is green only when all-jobs-passed, scope and every job it judges succeeded, since a daily that skips a suite must know it ran in full.
    It judges only the jobs the daily skips on this proof (proof_jobs, read from checks.yml), and asks each for a step of its own that
    succeeded (ran_a_step), since a job whose every step skipped still ends success."""
    body = get("actions/runs", {"head_sha": sha, "event": event, "per_page": str(PAGE)}, env, api)
    page = body.get("workflow_runs") if isinstance(body, dict) else None
    if not isinstance(page, list):
        raise Unknown("the runs read has no workflow_runs list")
    if len(page) >= PAGE:
        raise Unknown("the runs read is a full page, so a newer run may be missing")
    workflow = workflow_path(env)
    mine = [r for r in page if isinstance(r, dict) and r.get("head_sha") == sha and r.get("event") == event
            and str(r.get("path") or "").split("@")[0] == workflow]
    if not mine:
        return None, "no %s %s run on the head" % (workflow, event)
    newest = max(mine, key=lambda r: (str(r.get("run_started_at") or r.get("created_at") or ""), r.get("id") or 0))
    allowed = [("completed", "success")] + [("completed", "cancelled")] * (event in CANCEL_PROOF_EVENTS)
    if (newest.get("status"), newest.get("conclusion")) not in allowed:
        return newest, "its newest run is %s/%s" % (newest.get("status"), newest.get("conclusion"))
    jobs_body = get("actions/runs/%s/jobs" % newest.get("id"), {"per_page": str(PAGE)}, env, api)
    jobs = jobs_body.get("jobs") if isinstance(jobs_body, dict) else None
    if not isinstance(jobs, list) or not all(isinstance(j, dict) for j in jobs):
        raise Unknown("the jobs read has no jobs list")
    if len(jobs) >= PAGE:
        raise Unknown("the jobs read is a full page, so a job may be missing")
    def conclusions(name):
        return [(j.get("status"), j.get("conclusion")) for j in jobs if j.get("name") == name]

    def succeeded(name):
        return bool(conclusions(name)) and all(c == ("completed", "success") for c in conclusions(name))

    def skipped(name):
        return bool(conclusions(name)) and all(c == ("completed", "skipped") for c in conclusions(name))

    def ran_a_step(name):
        """True when every job called `name` lists steps and one of its own concluded success. The runner's steps (RUNNER_STEPS, Post ...) are
        no step of its own: a job whose steps all skipped still ends success with them. A job with no steps list, or a null one, is no proof."""
        rows = [j for j in jobs if j.get("name") == name]
        return bool(rows) and all(
            isinstance(row.get("steps"), list) and any(
                isinstance(x, dict) and x.get("conclusion") == "success" and x.get("name") not in RUNNER_STEPS
                and not str(x.get("name") or "").startswith("Post ") for x in row["steps"]) for row in rows)

    marker = _rules().QUEUE_DEFERRED_JOB
    deferred = bool(conclusions(marker)) and not skipped(marker)
    if not strict and succeeded("scope") and succeeded(ROLLUP) and records_only_run(suite_jobs(env), skipped, deferred):
        return newest, None  # a records-only run: every suite job skipped, and the rollup's success is the proof
    skippable = scope_skips(env) if succeeded("scope") and not strict else frozenset()
    gaps = [] if not strict or succeeded("scope") else ["scope did not succeed"]
    # The strict reader judges the rollup and the jobs the daily skips on this proof (proof_jobs); a job the daily still runs is no part of it.
    for name in (ROLLUP,) + (proof_jobs(env) if strict else suite_jobs(env)):
        # A suite job the run skipped is proven by the map and this run's scope job. The rollup is never skippable: it must succeed.
        proven_skip = name in skippable and name != ROLLUP and skipped(name)
        if not succeeded(name) and not proven_skip:
            gaps.append("%s did not succeed" % name)
        elif strict and name != ROLLUP and not ran_a_step(name):
            gaps.append("%s ran no step of its own: its steps list is missing, or every step of it was skipped" % name)
    return newest, "; ".join(gaps) if gaps else None


def queue_run_proves(env, api=None):
    """(proven, reason) for the daily (nightly-skip.py): True when a merge queue run of the commit HEAD_SHA itself passed in full, so the suites
    that run ran there on this very tree. Strict (proof_run_gap): no records-only run, no suite job skipped by scope. A read that cannot be
    judged raises Unknown, and the caller says false."""
    if not env.get("GH_TOKEN") or not env.get("REPO") or not env.get("HEAD_SHA"):
        raise Unknown("no GH_TOKEN, REPO or HEAD_SHA to read the merge queue run with")
    run, gap = proof_run_gap(env, env["HEAD_SHA"], PUSH_COMMIT_EVENT, strict=True, api=api)
    if gap:
        return False, gap if run is None else "the %s run %s is not covered, %s" % (run.get("event"), run.get("id"), gap)
    return True, "the %s run %s of this head passed in full" % (run.get("event"), run.get("id"))


def read_heads(env):
    """The pull request heads that may cover the push: the stand-in when PRS_JSON is set, else the pull requests the push commit
    belongs to. Each record has its head's tree and its result: for a batch head, the all-jobs-passed result (not success when a
    check did not succeed); for a merged lone-lane head whose tree is the push's tree, a success record with full_run set (the run passed), kept only
    when its run is a green pull request run. Raises Unknown on anything that is not a list of records."""
    raw = env.get("PRS_JSON")
    if raw is not None:
        try:
            heads = json.loads(raw)
        except ValueError as ex:
            raise Unknown("PRS_JSON is not JSON (%s)" % ex)
        if not isinstance(heads, list):
            raise Unknown("PRS_JSON is not a list of pull request heads")
        return heads
    if not env.get("GH_TOKEN") or not env.get("REPO") or not env.get("HEAD_SHA"):
        raise Unknown("no PRS_JSON and no GH_TOKEN, REPO or HEAD_SHA to read pull requests with")
    prs = get("commits/%s/pulls" % env["HEAD_SHA"], {"per_page": str(PAGE)}, env)
    if not isinstance(prs, list):
        raise Unknown("the pull request read is not a list")
    if len(prs) >= PAGE:
        raise Unknown("the pull request read is a full page, so a head may be missing")
    heads = []
    for pr in prs:
        head = pr.get("head") if isinstance(pr, dict) else None
        if not isinstance(head, dict) or not head.get("sha"):
            raise Unknown("a pull request has no head sha")
        branch = head.get("ref") or ""
        batch = branch.startswith(BATCH_PREFIX)
        if not batch and not pr.get("merged_at"):
            print("push-skip: pull request #%s (%s) is not merged, so it proves nothing for main" % (pr.get("number"), branch))
            continue  # a lone lane's pull request that was not merged is no proof for main, and its head is not read
        commit = get("git/commits/%s" % head["sha"], None, env)
        tree = (commit.get("tree") or {}).get("sha") if isinstance(commit, dict) else None
        if not tree:
            raise Unknown("the commit read of a pull request head has no tree")
        if not batch:
            if tree != env.get("PUSH_TREE"):
                print("push-skip: pull request #%s (%s) head tree %s is not the push tree %s, so no run proved the push tree"
                      % (pr.get("number"), branch, tree[:7], str(env.get("PUSH_TREE"))[:7]))
                continue  # another tree covers nothing, so its run is not read
            _run, gap = proof_run_gap(env, head["sha"], PR_HEAD_EVENT)
            if gap:
                print("push-skip: merged pull request head %s is not covered, %s" % (branch, gap))
            else:
                heads.append({"head_branch": branch, "tree": tree, "status": "completed", "conclusion": "success", "full_run": True})
            continue
        if tree != env.get("PUSH_TREE"):
            print("push-skip: batch head %s tree %s is not the push tree %s, so it covers nothing"
                  % (branch, tree[:7], str(env.get("PUSH_TREE"))[:7]))
        runs = check_runs(env, head["sha"])
        status, conclusion = rollup_result(env, head["sha"], runs)
        if (status, conclusion) == ("completed", "success"):
            # A job can succeed with its test steps skipped by a flag, which all-jobs-passed cannot see, so a green rollup counts only when every check also succeeded.
            missing = suites_not_success(runs, env)
            if missing:
                conclusion = "suite jobs not success: " + ", ".join(missing)
                print("push-skip: batch head %s is not covered, %s" % (branch, conclusion))
        else:
            print("push-skip: batch head %s is not covered, all-jobs-passed is %s" % (branch, conclusion if status == "completed" else status))
        heads.append({"head_branch": branch, "tree": tree, "status": status, "conclusion": conclusion})
    return heads


def push_commit_proof(env):
    """The head record a green merge queue run (PUSH_COMMIT_EVENT) of the push commit itself gives, or none. A merge queue runs a group's
    head commit before main moves to it, so that run is the same commit on the same workflow as the push: its tree is the push's tree, and
    it is judged as a pull request run is (proof_run_gap). A pull request run of the push commit is no proof here: a pull request that
    contains the commit is read through its own head (read_heads). A commit with no merge queue run is the usual push and prints a gap."""
    run, gap = proof_run_gap(env, env["HEAD_SHA"], PUSH_COMMIT_EVENT)
    if gap:
        if run is not None:
            print("push-skip: the %s run %s of the push commit is not covered, %s" % (run.get("event"), run.get("id"), gap))
        return []
    print("push-skip: the %s run %s of the push commit passed in full, so it proves the push" % (run.get("event"), run.get("id")))
    return [{"head_branch": str(run.get("head_branch") or ""), "tree": env.get("PUSH_TREE"), "status": "completed", "conclusion": "success", "full_run": True}]


def decide(heads, push_tree):
    """True when the push can skip. `heads` is a list of pull request head records: a batch head, or a lone lane's head with full_run."""
    if not all(isinstance(h, dict) for h in heads):
        raise Unknown("a pull request head record is not an object")
    if not push_tree:
        raise Unknown("no PUSH_TREE, so the push commit's tree cannot be compared")
    return any((str(h.get("head_branch") or "").startswith(BATCH_PREFIX) or h.get("full_run") is True) and h.get("tree") == push_tree
               and h.get("status") == "completed" and h.get("conclusion") == "success" for h in heads)


def proven_base(env):
    """The full sha a scoped push diffs from, or "" for none: the head of the newest completed, successful push run of the calling
    workflow on main whose suites ran. Candidates are push runs of the calling workflow on main with an id below this run's
    GITHUB_RUN_ID (with it unset, every run): a newer run is never a base and never a stop, and this run's own record never counts.
    Walking newest to oldest, a run that is not completed (queued, in_progress, waiting, requested, pending) on its first attempt is
    passed over with no read. A run not completed on attempt 2 or later is a re-run in flight: its first attempt completed, and the
    walk cannot read that as green, so it gives no base. A missing run_attempt reads as attempt 1. A cancelled run that no job started in, with a newer push run on the page or this run (clear_rule.superseded_run),
    is passed over: a newer run replaced it. A completed run that is not a success (red, cancelled after a job started, timed out) gives no base, because main is then
    not known green. A completed success with no suite job succeeded was skipped whole by push-skip, so it is passed over. Raises
    Unknown on a read that cannot be judged, a malformed reply, a head that is no full sha, a GITHUB_RUN_ID or run id that cannot be
    compared, and a full page that held no usable run (an older one may exist); the caller then writes an empty base."""
    body = get("actions/runs", {"event": "push", "branch": MAIN, "per_page": str(PAGE)}, env)
    page = body.get("workflow_runs") if isinstance(body, dict) else None
    if not isinstance(page, list) or not all(isinstance(r, dict) for r in page):
        raise Unknown("the push runs read has no list of runs")
    workflow = workflow_path(env)
    own = str(env.get("GITHUB_RUN_ID") or "")
    if own and not own.isdigit():
        raise Unknown("GITHUB_RUN_ID %r is no run id, so the runs newer than this one cannot be set aside" % own)
    mine = [r for r in page if r.get("event") == "push" and r.get("head_branch") == MAIN
            and str(r.get("path") or "").split("@")[0] == workflow]
    seen = list(mine)  # every push run of the workflow on the page: a run newer than a candidate may replace it (superseded_run)
    if own:
        if not all(isinstance(r.get("id"), int) for r in mine):
            raise Unknown("a push run has no integer id, so the runs newer than this one cannot be set aside")
        mine = [r for r in mine if r["id"] < int(own)]
        seen.append({"id": int(own)})  # this run is newer than every candidate, on the page or not

    def jobs_of(run):
        jobs_body = get("actions/runs/%s/jobs" % run.get("id"), {"per_page": str(PAGE)}, env)
        jobs = jobs_body.get("jobs") if isinstance(jobs_body, dict) else None
        if not isinstance(jobs, list) or not all(isinstance(j, dict) for j in jobs):
            raise Unknown("the jobs read of push run %s has no jobs list" % run.get("id"))
        if len(jobs) >= PAGE:
            raise Unknown("the jobs read of push run %s is a full page, so a job may be missing" % run.get("id"))
        return jobs
    newest_first = sorted(mine, key=lambda r: (str(r.get("created_at") or ""), r.get("id") if isinstance(r.get("id"), int) else 0), reverse=True)
    for run in newest_first:
        if run.get("status") != "completed":
            if (run.get("run_attempt") or 1) > 1:
                print("push-skip: push run %s is a re-run in flight (attempt %s), and its first attempt completed, so main is not known green and the push has no base"
                      % (run.get("id"), run.get("run_attempt")))
                return ""
            continue
        if run.get("conclusion") == "cancelled" and _clear_rule().superseded_run(run, seen, jobs_of, lambda r: "push"):
            print("push-skip: push run %s was cancelled before any job started and a newer push run replaced it, so it is passed over" % run.get("id"))
            continue
        if run.get("conclusion") != "success":
            print("push-skip: push run %s concluded %s, so main is not known green and the push has no base" % (run.get("id"), run.get("conclusion")))
            return ""
        jobs = jobs_of(run)
        suites = set(suite_jobs(env))
        if not any(j.get("name") in suites and (j.get("status"), j.get("conclusion")) == ("completed", "success") for j in jobs):
            continue
        sha = run.get("head_sha")
        if not isinstance(sha, str) or not FULL_SHA.fullmatch(sha):
            raise Unknown("push run %s has a head_sha that is no full 40-hex sha (%r)" % (run.get("id"), sha))
        print("push-skip: base %s, the head of push run %s" % (sha[:7], run.get("id")))
        return sha
    if len(page) >= PAGE:
        raise Unknown("the push runs read is a full page with no usable run, so an older base may exist")
    print("push-skip: no completed, successful push run of %s ran its suites, so the push has no base" % workflow)
    return ""


def main(env=None):
    env = os.environ if env is None else env
    event = env.get("EVENT") or "push"
    try:
        if event != "push":
            skip = False  # only a push skips: a schedule or manual run is the check on what a pull request run scoped out
            print("push-skip: a %s run never skips" % event)
        else:
            heads = read_heads(env)
            skip = decide(heads, env.get("PUSH_TREE"))
            if not skip and env.get("PRS_JSON") is None:  # the stand-in is the whole read: it names no run of the push commit
                heads += push_commit_proof(env)
                skip = decide(heads, env.get("PUSH_TREE"))
            if not skip and not heads:
                print("push-skip: no pull request covers the push tree %s" % str(env.get("PUSH_TREE"))[:7])
            print("push-skip: skip=%s" % str(skip).lower())
    except Exception as ex:  # Unknown, or a record shape the reads did not expect: either way the push runs everything and the job stays green
        skip = False
        print("push-skip: unknown (%s), so the push runs everything" % ex)
    base = ""
    if event == "push" and not skip:
        try:
            base = proven_base(env)
        except Exception as ex:  # any read error or odd record: no base, so scope turns every flag on
            print("push-skip: unknown (%s), so the push has no base" % ex)
    line = "skip=%s\nbase=%s\n" % (str(skip).lower(), base)
    out = env.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a", encoding="utf-8") as f:
            f.write(line)
    else:
        sys.stdout.write(line)
    return 0


if __name__ == "__main__":
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "hooks"))
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main())
