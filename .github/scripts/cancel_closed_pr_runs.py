#!/usr/bin/env python3
"""Cancels CI runs nobody needs, for .github/workflows/cancel-on-close.yml: the runs of a pull request that was closed or
went back to draft, and a merge queue run that a newer group of the same pull request replaced.

Usage: cancel_closed_pr_runs.py PR_NUMBER OWNER/REPO           (env: GH_TOKEN, read by the gh CLI)
       cancel_closed_pr_runs.py --replaced-queue OWNER/REPO    (env: GH_TOKEN, and GITHUB_RUN_ID of the merge_group run)

With a PR number it re-reads the PR from the API instead of trusting the event, lists the repo's runs that have not finished, and cancels
each one select_runs picks. A closed PR loses every unfinished run of its head branch. An open draft PR loses only the
`checks` runs created before its newest converted_to_draft event (select_draft_runs): the PR left review, so the full run
that review started has no reader, while a lane-touched-tests run, which draft starts, keeps going. An open ready PR loses
nothing. It fails safe: any other state, another open PR on the same head branch, a read it cannot parse or a gh call that
fails cancels nothing, and an unreadable input exits non-zero so the run shows red; the draft path names such a read
"unknown".

GitHub does not cancel a queue run when the queue replaces its group, and no Actions trigger reports a replaced group:
the new group's run is the signal. With --replaced-queue it reads its own run, which names the new group, and cancels what
select_replaced_queue_runs picks, less each run whose group branch still exists. A read that fails cancels nothing and
exits non-zero. Stdlib only, hooks/_nowindow.py included.
"""
import datetime
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))), "hooks"))
try:
    from _nowindow import resolve_program  # the one home of finding a program (hooks/_nowindow.py; the workflow checks out the whole repo)
except ImportError:  # the cancel still runs without the helper, and gh then starts by its bare name
    resolve_program = lambda name, env=None: name

# The run statuses GitHub lists as not finished. A completed run has nothing left to cancel.
ACTIVE_STATUSES = ("queued", "in_progress", "waiting", "pending", "requested")
# The workflow whose full run a PR's return to draft, or a replaced queue group, cancels (the `name:` of
# .github/workflows/checks.yml).
CHECKS_WORKFLOW = "checks"
QUEUE_ARG = "--replaced-queue"
# The branch of a merge queue group: gh-readonly-queue/<base branch>/pr-<number>-<base sha>.
QUEUE_BRANCH = re.compile(r"gh-readonly-queue/(.+)/pr-([0-9]+)-[0-9a-f]+")
DRAFT_EVENT = "converted_to_draft"
TIME_FORM = "%Y-%m-%dT%H:%M:%SZ"


def pr_is_closed(state):
    return state == "closed"


def pr_is_open_draft(pr):
    """True for an open PR whose draft flag is true. A missing or non-boolean flag is not a draft."""
    return isinstance(pr, dict) and pr.get("state") == "open" and pr.get("draft") is True


def _head_of(pr):
    """(head ref, head repo full name) of a PR dict, or None when the PR names either as anything but a non-empty string.
    A deleted fork has a null head repo."""
    head = pr.get("head") if isinstance(pr, dict) else None
    repo = head.get("repo") if isinstance(head, dict) else None
    ref = head.get("ref") if isinstance(head, dict) else None
    name = repo.get("full_name") if isinstance(repo, dict) else None
    if not (isinstance(ref, str) and ref and isinstance(name, str) and name):
        return None
    return ref, name


def head_in_repo(pr, repo):
    """True when the PR's head branch lives in this repo. A fork's runs belong to the fork's author."""
    head = _head_of(pr)
    return head is not None and head[1] == repo


def other_open_pr_shares_head(open_prs, pr):
    """True when an open PR other than this one has the same head branch in the same head repo. Closing one of two PRs
    on a branch must leave the runs the other still needs."""
    head = _head_of(pr)
    if head is None or not isinstance(open_prs, list):
        return False
    return any(isinstance(other, dict) and other.get("number") != pr.get("number") and _head_of(other) == head
               for other in open_prs)


def _is_candidate(run, pr, repo, default_branch):
    """An unfinished pull_request run on this PR's head branch, from this repo, before its PR list is read."""
    if not isinstance(run, dict):
        return False
    run_id = run.get("id")
    if not isinstance(run_id, int) or isinstance(run_id, bool):
        return False
    if run.get("event") != "pull_request" or run.get("status") not in ACTIVE_STATUSES:
        return False
    branch = run.get("head_branch")
    # A run on the default branch is a merged commit's verdict, never a PR's.
    if not isinstance(branch, str) or not branch or branch == default_branch or branch != _head_of(pr)[0]:
        return False
    head_repo = run.get("head_repository")
    return isinstance(head_repo, dict) and head_repo.get("full_name") == repo


def _lists_this_pr(run, pr_number):
    # GitHub lists no PR for a run of a closed PR, so an empty list is the usual shape. Another PR's run names only that PR.
    prs = run.get("pull_requests")
    if not isinstance(prs, list):
        return False
    return not prs or any(isinstance(item, dict) and item.get("number") == pr_number for item in prs)


def select_runs(runs, pr, repo, default_branch, own_run_id=None):
    """The ids of the runs to cancel: an unfinished pull_request run of this PR's head branch, at any head SHA, from this
    repo, off the default branch, whose pull_requests list is empty or names this PR. pr is the dict GET pulls/N returns.

    The cancel job is itself an unfinished run of the closed PR, so own_run_id is never selected: it would cancel itself
    before the older runs."""
    if not isinstance(runs, list) or not head_in_repo(pr, repo):
        return []
    return [run["id"] for run in runs
            if _is_candidate(run, pr, repo, default_branch) and _lists_this_pr(run, pr.get("number"))
            and run["id"] != own_run_id]


def _utc(text):
    """A GitHub UTC time as a datetime, or None when it is not in that form."""
    if not isinstance(text, str):
        return None
    try:
        return datetime.datetime.strptime(text, TIME_FORM)
    except ValueError:
        return None


def newest_draft_time(events):
    """The created_at of the newest converted_to_draft event, or None when there is none. An event whose time cannot be
    read is a ReadError: the cut-off would be wrong."""
    times = []
    for event in events if isinstance(events, list) else []:
        if isinstance(event, dict) and event.get("event") == DRAFT_EVENT:
            when = _utc(event.get("created_at"))
            if when is None:
                raise ReadError(f"a {DRAFT_EVENT} event has no readable time")
            times.append(when)
    return max(times) if times else None


def select_draft_runs(runs, pr, repo, default_branch, draft_at, own_run_id=None):
    """The ids to cancel when an open PR went back to draft at draft_at: the runs select_runs picks that are `checks` runs
    created before draft_at. A run with no readable creation time is kept."""
    picked = set(select_runs(runs, pr, repo, default_branch, own_run_id))
    out = []
    for run in runs if isinstance(runs, list) else []:
        if run.get("id") in picked and run.get("name") == CHECKS_WORKFLOW:
            created = _utc(run.get("created_at"))
            if created is not None and created < draft_at:
                out.append(run["id"])
    return out


def count_other_pr_runs(runs, pr, repo, default_branch):
    """How many runs on the PR's head branch select_runs leaves because their list names only other PRs."""
    if not isinstance(runs, list) or not head_in_repo(pr, repo):
        return 0
    return sum(1 for run in runs if _is_candidate(run, pr, repo, default_branch)
               and isinstance(run.get("pull_requests"), list) and run["pull_requests"]
               and not _lists_this_pr(run, pr.get("number")))


def _queue_group(run):
    """(base branch, PR number) of a merge_group run, or None when it is another event or its branch names no group."""
    if not isinstance(run, dict) or run.get("event") != "merge_group":
        return None
    branch = run.get("head_branch")
    named = QUEUE_BRANCH.fullmatch(branch) if isinstance(branch, str) else None
    return (named.group(1), int(named.group(2))) if named else None


def select_replaced_queue_runs(runs, own_run, repo):
    """The ids of the queue runs a newer group replaced. own_run is the run a merge_group event started. A pick is an
    unfinished merge_group `checks` run of this repo, for the same PR, at another head than own_run, and never the newest
    such run in the list (run ids rise with creation). The newest is kept even when own_run is at another head: a cancel
    job that started late must not cancel a group newer than its own. Run id order does not prove a group is gone, so the
    caller also keeps each pick whose group branch still exists."""
    group = _queue_group(own_run)
    head = own_run.get("head_sha") if group else None
    if not head or not isinstance(runs, list):
        return []
    heads = {}  # by run id: a run that changed status between two list reads is listed twice
    for run in runs:
        if _queue_group(run) != group or run.get("name") != CHECKS_WORKFLOW or run.get("status") not in ACTIVE_STATUSES:
            continue
        head_repo = run.get("head_repository")
        if isinstance(head_repo, dict) and head_repo.get("full_name") == repo and type(run.get("id")) is int:
            heads[run["id"]] = run.get("head_sha")
    newest = max(heads, default=None)
    return [run_id for run_id, sha in heads.items() if run_id != newest and sha and sha != head]


class ReadError(Exception):
    pass


def gh_api(args):
    try:
        return subprocess.run([resolve_program("gh"), "api", *args], capture_output=True, text=True, check=False)
    except OSError as e:
        raise ReadError(f"gh did not start: {e}")


def read_text(args):
    done = gh_api(args)
    if done.returncode != 0:
        raise ReadError(f"gh api {' '.join(args)} failed: {done.stderr.strip()}")
    return done.stdout


def _json_lines(args):
    """One JSON value per line of a --jq filter that ends in [], across every page. --paginate alone joins page objects
    into invalid JSON."""
    items = []
    for line in read_text(args).splitlines():
        if line.strip():
            try:
                items.append(json.loads(line))
            except ValueError as e:
                raise ReadError(f"a list line is not JSON: {e}")
    return items


def _read_object(path, what):
    out = read_text(["-X", "GET", path])
    try:
        value = json.loads(out)
    except ValueError as e:
        raise ReadError(f"{what} is not JSON: {e}")
    if not isinstance(value, dict):
        raise ReadError(f"{what} read is not an object")
    return value


def read_pr(repo, pr_number):
    return _read_object(f"repos/{repo}/pulls/{pr_number}", "the PR")


def list_active_runs(repo):
    runs = []
    for status in ACTIVE_STATUSES:
        runs += _json_lines(["-X", "GET", "--paginate", f"repos/{repo}/actions/runs", "-f", f"status={status}",
                             "-f", "per_page=100", "--jq", ".workflow_runs[]"])
    return runs


def list_pr_events(repo, pr_number):
    return _json_lines(["-X", "GET", "--paginate", f"repos/{repo}/issues/{pr_number}/events", "-f", "per_page=100",
                        "--jq", ".[]"])


def list_open_prs_on_head(repo, pr):
    owner = pr["head"]["repo"]["full_name"].split("/")[0]
    return _json_lines(["-X", "GET", "--paginate", f"repos/{repo}/pulls", "-f", "state=open",
                        "-f", f"head={owner}:{pr['head']['ref']}", "-f", "per_page=100", "--jq", ".[]"])


def list_live_queue_branches(repo):
    """The branches of the merge queue groups that still exist. A group the queue replaced has lost its branch."""
    refs = _json_lines(["-X", "GET", "--paginate", f"repos/{repo}/git/matching-refs/heads/gh-readonly-queue/",
                        "--jq", ".[]"])
    names = [ref.get("ref") if isinstance(ref, dict) else None for ref in refs]
    if not all(isinstance(name, str) and name.startswith("refs/heads/") for name in names):
        raise ReadError("a live queue ref names no branch")
    return {name[len("refs/heads/"):] for name in names}


def cancel_runs(repo, ids):
    """Asks GitHub to cancel each run and returns how many could not be."""
    failed = 0
    for run_id in ids:
        done = gh_api(["-X", "POST", f"repos/{repo}/actions/runs/{run_id}/cancel"])
        # A run that finished since the list answers 409; there was nothing left to cancel.
        if done.returncode == 0 or "HTTP 409" in done.stderr:
            print(f"cancelled run {run_id}")
        else:
            failed += 1
            print(f"could not cancel run {run_id}: {done.stderr.strip()}", file=sys.stderr)
    return failed


def cancel_replaced_queue_runs(repo, own_run_id):
    """Cancels the queue runs that the group of run own_run_id replaced. Returns the exit code."""
    try:
        own_run = _read_object(f"repos/{repo}/actions/runs/{own_run_id}", "the own run")
        if _queue_group(own_run) is None:
            raise ReadError("the own run names no merge queue group")
        runs = list_active_runs(repo)
        picked = select_replaced_queue_runs(runs, own_run, repo)
        # Read after the run list: a group that formed during the list is then among the live branches.
        live = list_live_queue_branches(repo)
        branches = {run.get("id"): run.get("head_branch") for run in runs}
        ids = [run_id for run_id in picked if branches[run_id] not in live]
        failed = cancel_runs(repo, ids)
    except ReadError as e:
        print(f"nothing cancelled: unknown: {e}", file=sys.stderr)
        return 1
    print(f"{len(ids)} replaced queue run(s) selected, {failed} failed")
    return 1 if failed else 0


def main(argv):
    if len(argv) != 3 or not (argv[1].isdigit() or argv[1] == QUEUE_ARG) or "/" not in argv[2]:
        print(f"usage: cancel_closed_pr_runs.py PR_NUMBER|{QUEUE_ARG} OWNER/REPO", file=sys.stderr)
        return 2
    # Read before any gh call: an unreadable id cannot be left out of the cancel, so nothing may be cancelled.
    raw_run_id = os.environ.get("GITHUB_RUN_ID", "")
    if raw_run_id and not (raw_run_id.isascii() and raw_run_id.isdigit()):
        print(f"nothing cancelled: GITHUB_RUN_ID is not a number: {raw_run_id!r}", file=sys.stderr)
        return 1
    own_run_id = int(raw_run_id) if raw_run_id else None
    repo = argv[2]
    if argv[1] == QUEUE_ARG:
        if own_run_id is None:
            print("nothing cancelled: GITHUB_RUN_ID is empty", file=sys.stderr)
            return 1
        return cancel_replaced_queue_runs(repo, own_run_id)
    pr_number = int(argv[1])
    draft_mode = False
    try:
        pr = read_pr(repo, pr_number)
        state = pr.get("state")
        if not isinstance(state, str) or not state:
            raise ReadError("the PR state came back empty")
        draft_mode = pr_is_open_draft(pr)
        if not pr_is_closed(state) and not draft_mode:
            print(f"PR {pr_number} is {state} and not a draft, not closed: nothing cancelled")
            return 0
        if _head_of(pr) is None:
            raise ReadError("the PR names no head branch or head repo")
        if not head_in_repo(pr, repo):
            print(f"PR {pr_number} has its head in a fork: nothing cancelled")
            return 0
        if other_open_pr_shares_head(list_open_prs_on_head(repo, pr), pr):
            print(f"another open PR shares the head branch {pr['head']['ref']}: nothing cancelled", file=sys.stderr)
            return 0
        default_branch = read_text([f"repos/{repo}", "--jq", ".default_branch"]).strip()
        if not default_branch:
            raise ReadError("the default branch came back empty")
        draft_at = None
        if draft_mode:
            # One read, before the run list: a PR that went to draft has the event; a PR with none has no cut-off.
            draft_at = newest_draft_time(list_pr_events(repo, pr_number))
            if draft_at is None:
                raise ReadError(f"the PR has no {DRAFT_EVENT} event, so there is no cut-off time")
        runs = list_active_runs(repo)
        if draft_mode:
            ids = select_draft_runs(runs, pr, repo, default_branch, draft_at, own_run_id)
        else:
            ids = select_runs(runs, pr, repo, default_branch, own_run_id)
        skipped = count_other_pr_runs(runs, pr, repo, default_branch)
        if skipped:
            print(f"{skipped} run(s) skipped: they name only another PR", file=sys.stderr)
        # A reopen, or a return to ready, during the list must stop the cancel, so the PR is read again right before the loop.
        again = read_pr(repo, pr_number)
        state = again.get("state")
        holds = pr_is_open_draft(again) if draft_mode else isinstance(state, str) and pr_is_closed(state)
        if not holds:
            print(f"PR {pr_number} is {state or 'unreadable'} and changed since the first read: nothing cancelled")
            return 0
    except ReadError as e:
        print(f"nothing cancelled: {'unknown: ' if draft_mode else ''}{e}", file=sys.stderr)
        return 1
    failed = cancel_runs(repo, ids)
    print(f"{len(ids)} run(s) selected for PR {pr_number}, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
