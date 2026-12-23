#!/usr/bin/env python3
"""The daily skip decision: it decides whether the daily scheduled run of checks.yml can skip (decision push-skip-on-proven-tree;
owner, 13:44 CST Nov 23, answer a to Q5). A push to main runs the Linux fast jobs only, and a PR run may narrow its Windows scope, so
the daily is the net for a Windows break that an import caused. A push run the push skip proved does not stand in for it.

Writes one line to $GITHUB_OUTPUT (stdout when unset): skip=true or skip=false. It exits 0 on every path, so the skip job is a
visible success and scope reads its output. skip=true only when ALL of these hold:
  (a) the newest completed schedule run of checks.yml, other than this run, succeeded, and no other schedule run is still going;
  (b) that daily ran at this run's head sha (main did not move since it);
  (c) no push run of checks.yml on main was created after that daily, whatever it concluded, and the newest push run, if there is
      one, is at this run's head sha (owner pick on item 893, relayed 14:14 CST Nov 15: a day main did not move skips).
Any read failure, a missing page, a red, cancelled or running daily, and no prior daily write skip=false and say "unknown" or the
reason. The push runs read must reach the green daily: a full page of push runs that ends newer than it hides the pushes after it.

It writes a second line, queue_proven=true|false (owner, 23:21 CST Dec 12, 2026). It is true only when a merge queue run of this very commit
(HEAD_SHA) passed in full: all-jobs-passed and scope succeeded, and so did each job the daily skips on this proof, none skipped and each
with a step of its own that ran (actions/push-skip/push-skip.py queue_run_proves, the one reader of a queue run's proof; the jobs it judges
are the needed jobs whose if ends in the fast-PR clause, read from checks.yml by lint/all_jobs_passed_rules.py queue_proof_jobs). A job the
daily still runs is not judged: the macOS jobs, the Windows guard shards 2 to 5 and merge shards 2 to 10 (a merge group never starts them),
the lint jobs, and mutation-report, which keeps its job on the daily but builds no report there (its action skips on a schedule, and its
steps never run on a merge_group either). The scope step takes the line and ci-scope.sh acts on no value of it: a queue run follows the flags
of its own diff, and the daily skips no job on its pass (owner, 01:18 CST Dec 14 2026: main runs what is touched plus the mandatory gates; a nightly full run feeds stable). Every
failed read, a red, cancelled or missing queue run, and a head with no queue run (a direct push, an admin merge) write false.

It also prints `range: <green daily head>..<this head> (<N> merges)` to stdout and to $GITHUB_STEP_SUMMARY: N counts the push runs
created after the green daily (the newest successful daily other than this run); when the push read is a full page that never reached
the daily, the line says `at least N merges`. With none: `range: unknown (no green daily)`.

Input (env): REPO (owner/name), HEAD_SHA, GITHUB_RUN_ID (this run, whose own record never blocks), GH_TOKEN. RUNS_JSON is a stand-in
for the read: a JSON list of run records in the shape of the Actions runs API (lint/test_nightly_skip.py).
Cost per daily, no file kept, no process kept: one schedule runs read, and one push runs read per 100 push runs back to the green daily
(up to five pages). The skip decision reads no jobs: the run records and the head compare decide. The queue proof adds one runs read for
the merge group runs of this head and, when it has one, one jobs read of the newest.
"""
import functools
import importlib.util
import json
import os
import sys
import types
import urllib.parse
import urllib.request

WORKFLOW = ".github/workflows/checks.yml"
API = "https://api.github.com"
PAGE = 100  # the runs page size
MAX_RUN_PAGES = 5  # push run pages read at most; a daily this far behind runs everything
MAX_PUSH_RUNS = 100  # more merges than this since the green daily and the daily runs everything


PUSH_SKIP = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "actions", "push-skip", "push-skip.py")


class Unknown(Exception):
    """The runs read could not be judged: the script says skip=false."""


def api_get(url, token):
    req = urllib.request.Request(url, headers={
        "Authorization": "Bearer " + token, "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def is_checks(run):
    return str(run.get("path") or "").split("@")[0] == WORKFLOW


def created(run):
    return str(run.get("created_at") or "")


def runs_page(base, query, token):
    try:
        body = api_get(base + "?" + urllib.parse.urlencode(query), token)
    except Exception as ex:  # any read error (URLError, a cut-off http.client.IncompleteRead, bad JSON) is an unknown state
        raise Unknown("the runs read failed (%s: %s)" % (type(ex).__name__, ex))
    page = body.get("workflow_runs") if isinstance(body, dict) else None
    if not isinstance(page, list):
        raise Unknown("the runs read has no workflow_runs list")
    return page


def is_push(run):
    return is_checks(run) and run.get("event") == "push" and run.get("head_branch") == "main"


def green_daily(runs, self_id):
    """The newest successful completed schedule run of checks.yml other than this run, or None."""
    done = [r for r in runs if is_checks(r) and r.get("event") == "schedule" and r.get("status") == "completed" and r.get("id") != self_id]
    ok = [r for r in done if r.get("conclusion") == "success"]
    return max(ok, key=created) if ok else None


def read_live(env):
    """The run records from the API: main's schedule runs, then the push runs back to the green daily, one page at a time. Raises
    Unknown when a read fails or the pages do not reach the green daily within MAX_RUN_PAGES."""
    token, repo = env.get("GH_TOKEN"), env.get("REPO")
    if not token or not repo:
        raise Unknown("no RUNS_JSON and no GH_TOKEN or REPO to read runs with")
    if not env.get("GITHUB_RUN_ID"):
        raise Unknown("no GITHUB_RUN_ID, so this run's own record cannot be told from another daily")
    base = "%s/repos/%s/actions/workflows/%s/runs" % (API, repo, os.path.basename(WORKFLOW))
    runs = runs_page(base, {"event": "schedule", "branch": "main", "per_page": str(PAGE)}, token)
    daily = green_daily(runs, int_or_none(env.get("GITHUB_RUN_ID")))
    if daily is not None:
        for number in range(1, MAX_RUN_PAGES + 1):
            page = runs_page(base, {"event": "push", "branch": "main", "per_page": str(PAGE), "page": str(number)}, token)
            runs += page
            if len(page) < PAGE or any(created(r) < created(daily) for r in page):
                break
    # A full last page that never reached the daily is left as read: decide() sees a full page that ends newer than the daily.
    return runs


def int_or_none(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def read_runs(env):
    """The run records: the stand-in when RUNS_JSON is set, else the live read. Raises Unknown on anything that is not a list of records."""
    raw = env.get("RUNS_JSON")
    if raw is None:
        return read_live(env)
    try:
        runs = json.loads(raw)
    except ValueError as ex:
        raise Unknown("RUNS_JSON is not JSON (%s)" % ex)
    if not isinstance(runs, list):
        raise Unknown("RUNS_JSON is not a list of runs")
    return runs


def check_shape(runs, head):
    if not all(isinstance(r, dict) for r in runs):
        raise Unknown("a run record is not an object")
    if not head:
        raise Unknown("no HEAD_SHA, so main's head cannot be judged")


def push_read_is_short(pushes, daily):
    """True when the push runs read is a full page whose oldest run is newer than the daily: the pushes between them were not read."""
    return len(pushes) >= PAGE and min(created(r) for r in pushes) > created(daily)


def range_line(runs, head, self_id):
    """The range line: the green daily's head to this head, and the push runs created after that daily. A push read that stopped
    short of the daily gives a floor, so the count says "at least"."""
    daily = green_daily(runs, self_id)
    if daily is None:
        return "range: unknown (no green daily)"
    pushes = [r for r in runs if is_push(r)]
    merges = [r for r in pushes if created(r) > created(daily)]
    floor = "at least " if push_read_is_short(pushes, daily) else ""
    return "range: %s..%s (%s%d merges)" % (daily.get("head_sha"), head, floor, len(merges))


def decide(runs, head, self_id=None):
    """(skip, reason) over a list of run records. `reason` says why a false is false."""
    check_shape(runs, head)
    schedules = [r for r in runs if is_checks(r) and r.get("event") == "schedule" and r.get("id") != self_id]
    if any(r.get("status") != "completed" for r in schedules):
        return False, "another daily is still running, which is unknown"
    done = [r for r in schedules if r.get("status") == "completed"]
    if not done:
        return False, "no daily has completed yet"
    newest = max(done, key=created)
    if newest.get("conclusion") != "success":
        return False, "the newest daily concluded '%s', not success" % newest.get("conclusion")
    pushes = [r for r in runs if is_push(r)]
    if push_read_is_short(pushes, newest):
        raise Unknown("the push runs page is full and does not reach the green daily")
    since = sorted((r for r in pushes if created(r) > created(newest)), key=created, reverse=True)
    if len(since) > MAX_PUSH_RUNS:
        raise Unknown("more than %d push runs since the green daily" % MAX_PUSH_RUNS)
    if pushes and max(pushes, key=created).get("head_sha") != head:
        return False, "the newest push run is not at this run's head"
    if not since:
        # The daily fires only on a day main moved (owner pick on item 893): the green daily at this very head ran every slow leg for it.
        if newest.get("head_sha") == head:
            return True, "no push run since the green daily, and it ran at this run's head"
        return False, "no push run since the green daily, and it ran at another head, so this head is unknown"
    # Main moved since the green daily, so the daily runs everything (owner, 13:44 CST Nov 23, Q5 a). The newest push run since gives
    # the reason.
    r = since[0]
    if r.get("status") != "completed":
        return False, "push run %s is still running, which is unknown" % r.get("id")
    if r.get("conclusion") != "success":
        return False, "push run %s concluded '%s'" % (r.get("id"), r.get("conclusion"))
    return False, "main moved since the green daily (%d push runs, the newest %s), and a push never runs the Windows shards" % (
        len(since), r.get("id"))


@functools.lru_cache(maxsize=None)
def _push_skip():
    """push-skip.py is the one home of a queue run's proof. Its name has a hyphen, so it loads by path; it loads this file the same way."""
    spec = importlib.util.spec_from_file_location("push_skip", PUSH_SKIP)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def queue_proven(env):
    """(proven, reason): whether a merge queue run of this head passed in full. Any failure to judge, a read error included, is (False, reason).
    The reads go through this file's api_get (looked up when called), so one reader serves the daily and its tests."""
    reader = types.SimpleNamespace(API=API, api_get=lambda url, token: api_get(url, token))
    try:
        return _push_skip().queue_run_proves(env, reader)
    except Exception as ex:  # push-skip's Unknown, a record shape the read did not expect, or a module that does not load: all unknown
        return False, "unknown (%s: %s)" % (type(ex).__name__, ex)


def emit(line, summary):
    print(line)
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(line + "\n")


def main(env=None):
    env = os.environ if env is None else env
    summary = env.get("GITHUB_STEP_SUMMARY")
    self_id = int_or_none(env.get("GITHUB_RUN_ID"))
    head = env.get("HEAD_SHA")
    try:
        runs = read_runs(env)
        check_shape(runs, head)
        emit(range_line(runs, head, self_id), summary)
        skip, reason = decide(runs, head, self_id)
        emit("nightly-skip: skip=%s (%s)" % (str(skip).lower(), reason), summary)
    except Unknown as ex:
        skip = False
        emit("nightly-skip: unknown (%s), so the daily runs everything" % ex, summary)
    # The stand-in runs (RUNS_JSON) hold no queue run, so a stand-in read never reaches the live read of one.
    queued, why = (False, "stand-in run records hold no merge queue run") if env.get("RUNS_JSON") is not None else queue_proven(env)
    emit("nightly-skip: queue_proven=%s (%s)" % (str(queued).lower(), why), summary)
    line = "skip=%s\nqueue_proven=%s\n" % (str(skip).lower(), str(queued).lower())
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
