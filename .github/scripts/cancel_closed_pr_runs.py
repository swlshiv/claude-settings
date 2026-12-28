#!/usr/bin/env python3
"""Cancels CI runs nobody needs, for .github/workflows/cancel-on-close.yml: the runs of a pull request that was closed or
went back to draft, and the run of a merge queue group whose branch the queue deleted unmerged, less a front entry's run
with a failed job. After a deleted group's cancel it also posts the required check as failed on a front group that is
already red.

Usage: cancel_closed_pr_runs.py PR_NUMBER OWNER/REPO         (env: GH_TOKEN, read by the gh CLI)
       cancel_closed_pr_runs.py --deleted-queue OWNER/REPO   (env: GH_TOKEN, DELETED_REF, DELETED_REF_TYPE)

With a PR number it re-reads the PR from the API instead of trusting the event, lists the repo's runs that have not finished, and cancels
each one select_runs picks. A closed PR loses every unfinished run of its head branch. An open draft PR loses only the
`checks` runs created before its newest return-to-draft event (select_draft_runs): the PR left review, so the full run
that review started has no reader, while a lane-touched-tests run, which draft starts, keeps going. An open ready PR loses
nothing. It fails safe: any other state, another open PR on the same head branch, a read it cannot parse or a gh call that
fails cancels nothing, and an unreadable input exits non-zero so the run shows red; the draft path names such a read
"unknown". A draft that was closed and opened again, with no return to draft, cancels nothing and exits 0.

GitHub does not cancel a queue run when the queue replaces its group. The queue deletes a group's branch when the group
merges or is replaced, and that delete event is the signal. With --deleted-queue it cancels the unfinished `checks` queue
runs of the deleted branch, less each run the base branch already holds (the group merged), the run at the head of a
live branch of the same name (the group was rebuilt), and each run with a failed job whose group's base commit is on the
base branch: it was the front entry, and it finishes to list every other failure (decision run-cancel). However it left
the queue counts, a drop for its red, a hand dequeue, a new push or a rebuild: keeping it costs runner time only. It makes every read before the first cancel, so a failed read cancels nothing and exits non-zero.

An entry that turned red behind others posted nothing then (actions/ci-done-comment/early_red.py posts for the front
only), and it becomes the front when the group ahead merges, which deletes a branch. So after the cancels the script finds
the live group whose base commit the base branch holds, and posts through that poster when its unfinished run has a failed
job that the required check needs, by the default branch's checks.yml and by the group's own, and its head carries no
failed required check. A failed read or post there changes
neither the cancels nor the exit code. Stdlib only: this repo's own modules included.
"""
import datetime
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "merge"))
from queue_runs import job_failed  # noqa: E402  the one home of what a failed job is (merge/queue_runs.py)

sys.path.insert(0, os.path.join(ROOT, "hooks"))
try:
    from _nowindow import resolve_program  # the one home of finding a program (hooks/_nowindow.py; the workflow checks out the whole repo)
except ImportError:  # the cancel still runs without the helper, and gh then starts by its bare name
    resolve_program = lambda name, env=None: name

EARLY_RED = os.path.join(ROOT, "actions", "ci-done-comment", "early_red.py")

# The run statuses GitHub lists as not finished. A completed run has nothing left to cancel.
ACTIVE_STATUSES = ("queued", "in_progress", "waiting", "pending", "requested")
# The workflow whose full run a PR's return to draft, or a deleted queue group, cancels (the `name:` of
# .github/workflows/checks.yml).
CHECKS_WORKFLOW = "checks"
QUEUE_ARG = "--deleted-queue"
QUEUE_PREFIX = "gh-readonly-queue/"
# The branch of a merge queue group: gh-readonly-queue/<base branch>/pr-<number>-<base sha>.
QUEUE_BRANCH = re.compile(QUEUE_PREFIX + r"(.+)/pr-[0-9]+-[0-9a-f]+")
# The issue events API says convert_to_draft; the pull_request webhook action says converted_to_draft.
DRAFT_EVENTS = ("convert_to_draft", "converted_to_draft")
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
    """The created_at of the newest return-to-draft event, or None when there is none. An event whose time cannot be
    read is a ReadError: the cut-off would be wrong."""
    times = []
    for event in events if isinstance(events, list) else []:
        if isinstance(event, dict) and event.get("event") in DRAFT_EVENTS:
            when = _utc(event.get("created_at"))
            if when is None:
                raise ReadError(f"a {event['event']} event has no readable time")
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


def deleted_group_runs(runs, branch, repo):
    """{run id: head sha} of the unfinished merge_group `checks` runs of this repo on the queue branch."""
    heads = {}  # by run id: a run that changed status between two list reads is listed twice
    for run in runs:
        if not isinstance(run, dict) or run.get("event") != "merge_group" or run.get("head_branch") != branch:
            continue
        if run.get("name") != CHECKS_WORKFLOW or run.get("status") not in ACTIVE_STATUSES:
            continue
        head_repo = run.get("head_repository")
        if isinstance(head_repo, dict) and head_repo.get("full_name") == repo and type(run.get("id")) is int:
            heads[run["id"]] = run.get("head_sha")
    return heads


class ReadError(Exception):
    pass


def gh_api(args):
    try:
        return subprocess.run([resolve_program("gh"), "api", *args], capture_output=True, text=True, encoding="utf-8",
                              errors="replace", check=False)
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


def read_pr(repo, pr_number):
    out = read_text(["-X", "GET", f"repos/{repo}/pulls/{pr_number}"])
    try:
        pr = json.loads(out)
    except ValueError as e:
        raise ReadError(f"the PR is not JSON: {e}")
    if not isinstance(pr, dict):
        raise ReadError("the PR read is not an object")
    return pr


def list_active_runs(repo):
    runs = []
    for status in ACTIVE_STATUSES:
        runs += _json_lines(["-X", "GET", "--paginate", f"repos/{repo}/actions/runs", "-f", f"status={status}",
                             "-f", "per_page=100", "--jq", ".workflow_runs[]"])
    return runs


def list_pr_events(repo, pr_number):
    return _json_lines(["-X", "GET", "--paginate", f"repos/{repo}/issues/{pr_number}/events", "-f", "per_page=100",
                        "--jq", ".[]"])


def event_action():
    """The action of the event that started this run, or None when its file cannot be read. It only tells a reopened draft
    from a failed read: what is cancelled comes from the API reads alone."""
    try:
        with open(os.environ.get("GITHUB_EVENT_PATH", ""), encoding="utf-8") as f:
            event = json.load(f)
    except (OSError, ValueError):
        return None
    return event.get("action") if isinstance(event, dict) else None


def list_open_prs_on_head(repo, pr):
    owner = pr["head"]["repo"]["full_name"].split("/")[0]
    return _json_lines(["-X", "GET", "--paginate", f"repos/{repo}/pulls", "-f", "state=open",
                        "-f", f"head={owner}:{pr['head']['ref']}", "-f", "per_page=100", "--jq", ".[]"])


def live_queue_heads(repo):
    """{branch: head sha} of the merge queue group branches that exist now."""
    heads = {}
    for ref in _json_lines(["-X", "GET", "--paginate", f"repos/{repo}/git/matching-refs/heads/{QUEUE_PREFIX}",
                            "--jq", ".[]"]):
        name = ref.get("ref") if isinstance(ref, dict) else None
        target = ref.get("object") if isinstance(ref, dict) else None
        sha = target.get("sha") if isinstance(target, dict) else None
        if not (isinstance(name, str) and name.startswith("refs/heads/") and sha):
            raise ReadError("a live queue ref names no branch or commit")
        heads[name.removeprefix("refs/heads/")] = sha
    return heads


def base_holds(repo, base, sha):
    """True when the base branch already holds sha, so its group merged."""
    status = read_text(["-X", "GET", f"repos/{repo}/compare/{base}...{sha}", "--jq", ".status"]).strip()
    if status not in ("ahead", "behind", "identical", "diverged"):
        raise ReadError(f"the compare of {base}...{sha} gave no status")
    return status in ("behind", "identical")


def failed_jobs(repo, run_id):
    """The jobs of the run's latest attempt that failed (queue_runs.job_failed), across every page of the jobs read."""
    return list(filter(job_failed, _json_lines(["-X", "GET", "--paginate", f"repos/{repo}/actions/runs/{run_id}/jobs",
                                                "-f", "per_page=100", "--jq", ".jobs[]"])))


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


def needed_job_names(text):
    """(the required check's name, the check names of the jobs it needs) by this checks.yml text. Imported here, so that a
    broken import stops the front check alone."""
    sys.path.insert(0, os.path.join(ROOT, "lint"))
    from all_jobs_passed_rules import needs_of
    from required_check import REQUIRED_CHECK
    from workflow_steps import job_block, job_names
    labels = job_names(text)
    return REQUIRED_CHECK, {labels[job] for job in needs_of(job_block(text, REQUIRED_CHECK)) or [] if job in labels}


def group_needed_job_names(repo, sha):
    """The check names of the needed jobs that can turn the group's own required check red: its rollup runs the checks.yml
    at sha, where a change may drop a job from `needs` or let it continue on error."""
    text = read_text(["-X", "GET", f"repos/{repo}/contents/.github/workflows/checks.yml", "-f", f"ref={sha}",
                      "-H", "Accept: application/vnd.github.raw+json"])
    sys.path.insert(0, os.path.join(ROOT, "lint"))
    from workflow_steps import gating_text
    return needed_job_names(gating_text(text))[1]


def has_failed_check(repo, sha, name):
    """True when the commit already carries a failed check run of this name. filter=all: a newer pending row of the
    same name must not hide the posted one."""
    rows = _json_lines(["-X", "GET", "--paginate", f"repos/{repo}/commits/{sha}/check-runs", "-f", f"check_name={name}",
                        "-f", "filter=all", "-f", "per_page=100", "--jq", ".check_runs[]"])
    return any(row.get("name") == name and row.get("conclusion") == "failure" for row in rows)


def post_red_front(repo, base, runs, live):
    """Posts the required check as failed on the head of base's front group when that group's unfinished run is already
    red. runs and live are the run list and the live queue branches that the cancel part read. Each group with an
    unfinished run at its live head costs a compare until a post, and each of those whose base commit the base branch
    holds costs a jobs read."""
    for branch, head in live.items():
        named = QUEUE_BRANCH.fullmatch(branch)
        if not named or named.group(1) != base:
            continue
        ids = [run_id for run_id, sha in deleted_group_runs(runs, branch, repo).items() if sha == head]
        if not ids or not base_holds(repo, base, branch.rsplit("-", 1)[1]):
            continue
        # The default branch's checks.yml: a failed job outside its `needs` costs no further read.
        with open(os.path.join(ROOT, ".github", "workflows", "checks.yml"), encoding="utf-8") as handle:
            required, needed = needed_job_names(handle.read())
        for run_id in ids:
            red = [job.get("name") for job in failed_jobs(repo, run_id) if job.get("name") in needed]
            if red:
                group_needed = group_needed_job_names(repo, head)
                red = [name for name in red if name in group_needed]
            if not red or has_failed_check(repo, head, required):
                continue
            url = next((run.get("html_url") for run in runs if run.get("id") == run_id), None)
            if not url:
                raise ReadError(f"run {run_id} names no URL")
            print(f"the front group {branch} is already red at {red[0]}: posting {required} as failed", flush=True)
            subprocess.run([sys.executable, EARLY_RED, red[0]], check=False,
                           env=dict(os.environ, REPO=repo, GROUP_SHA=head, RUN_URL=url))
            return


def cancel_deleted_queue_runs(repo, ref, ref_type):
    """Cancels the unmerged runs of a deleted merge queue branch and returns the exit code. ref is the delete event's ref,
    bare or under refs/heads/."""
    if not ref or not ref_type:
        print("nothing cancelled: unknown: the deleted ref or its type is empty", file=sys.stderr)
        return 1
    branch = ref.removeprefix("refs/heads/")
    if ref_type != "branch" or not branch.startswith(QUEUE_PREFIX):
        print(f"the deleted {ref_type} {branch} is no merge queue branch: nothing cancelled")
        return 0
    try:
        named = QUEUE_BRANCH.fullmatch(branch)
        if not named:
            raise ReadError(f"the branch {branch} names no merge queue group")
        listed = list_active_runs(repo)
        runs = deleted_group_runs(listed, branch, repo)
        # Read after the run list: a group rebuilt during the list is then among the live branches.
        live_heads = live_queue_heads(repo)
        live = live_heads.get(branch)
        ids = [run_id for run_id, sha in runs.items()
               if sha and sha != live and not base_holds(repo, named.group(1), sha)]
        # A front entry's run with a failed job finishes, to list every other failure.
        ids = [run_id for run_id in ids
               if not (failed_jobs(repo, run_id) and base_holds(repo, named.group(1), branch.rsplit("-", 1)[1]))]
        failed = cancel_runs(repo, ids)
    except ReadError as e:
        print(f"nothing cancelled: unknown: {e}", file=sys.stderr)
        return 1
    print(f"{len(ids)} run(s) selected for {branch}, {failed} failed", flush=True)
    try:
        post_red_front(repo, named.group(1), listed, live_heads)
    except Exception as e:  # whatever goes wrong here, the cancels are made and their exit code stands
        print(f"the front group was not checked: unknown: {e}", file=sys.stderr)
    return 1 if failed else 0


def main(argv):
    if len(argv) == 3 and argv[1] == QUEUE_ARG and "/" in argv[2]:
        return cancel_deleted_queue_runs(argv[2], os.environ.get("DELETED_REF", ""), os.environ.get("DELETED_REF_TYPE", ""))
    if len(argv) != 3 or not argv[1].isdigit() or "/" not in argv[2]:
        print(f"usage: cancel_closed_pr_runs.py PR_NUMBER|{QUEUE_ARG} OWNER/REPO", file=sys.stderr)
        return 2
    pr_number, repo = int(argv[1]), argv[2]
    # Read before any gh call: an unreadable id cannot be left out of the cancel, so nothing may be cancelled.
    raw_run_id = os.environ.get("GITHUB_RUN_ID", "")
    if raw_run_id and not (raw_run_id.isascii() and raw_run_id.isdigit()):
        print(f"nothing cancelled: GITHUB_RUN_ID is not a number: {raw_run_id!r}", file=sys.stderr)
        return 1
    own_run_id = int(raw_run_id) if raw_run_id else None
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
            events = list_pr_events(repo, pr_number)
            draft_at = newest_draft_time(events)
            if draft_at is None:
                # A close of a draft that is open again: it was never ready, so no run is stale. With no reopened event, the
                # PR read may be older than the close.
                if event_action() == "closed" and any(e.get("event") == "reopened" for e in events):
                    print(f"PR {pr_number} is an open draft that was closed and opened again, with no return to draft: nothing cancelled")
                    return 0
                raise ReadError(f"the PR has no {' or '.join(DRAFT_EVENTS)} event, so there is no cut-off time")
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
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main(sys.argv))
