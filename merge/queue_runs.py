#!/usr/bin/env python3
"""The replaced queue run rule: the merge tool cancels each unfinished `checks` run of the merge queue whose queue branch is gone and whose head is not on its base (GitHub replaced the group, and the run keeps moving), less a front entry's run with a failed job.

Callers: merge.py, after a successful enqueue and in a confirm of a pull request the queue merged (decision run-cancel).

This module reads and writes only through the host it is given (merge.Host or a fake): unfinished_runs, queue_branches, on_base, has_failed_job, cancel_run. It imports nothing from merge.py, which loads it.
The caller passes `errors` (merge.Stop and the like). Nothing here is a verdict: it returns None, and a failed read or a refused cancel prints one line.

The runs are read FIRST and the live queue branches SECOND, so a group made between the two reads has its branch in the second. THIRD, each run on a gone branch is read against the base its branch names, and every such read is made before any cancel.
FOURTH, a run that would be cancelled has its jobs read (job_failed). One with a failed job, whose group's base commit (in its branch name) is on the base, is kept: it was the front entry, and it finishes to list every other failure (decision run-cancel). However it left the queue counts, a drop for its red, a hand dequeue, a new push or a rebuild: keeping it costs runner time only.
A merged group has no branch either, but its head is on its base: its run is kept, since it proves the base's tree (decision push-skip-on-proven-tree). A failed read of any of them cancels nothing.
The host raises on an empty branch list (merge.Host.queue_branches), so a list that names no branch is a failed read here.

A cloud session makes no call. No file is written, no timer, no process is kept. The cost in calls is decision run-cancel's.
"""
import os
import re

QUEUE_BRANCH = re.compile(r"gh-readonly-queue/(.+)/pr-(\d+)-")  # the base, which may hold a slash, and the pull request number
RUN_EVENT = "merge_group"
WORKFLOW = "checks"
DONE = "completed"


def queue_pr(run):
    """-> (base, pull request number) of a run that may be cancelled when its queue branch is gone, else None. A run of another event or workflow, a finished run and a run on no queue branch are None."""
    if run.get("event") != RUN_EVENT:
        return None
    if run.get("name") != WORKFLOW:
        return None
    if run.get("status") == DONE:
        return None
    match = QUEUE_BRANCH.match(run.get("headBranch") or "")
    return (match.group(1), int(match.group(2))) if match else None


def job_failed(job):
    """True when a job of the jobs read failed, or a step of a job still running did: the early red check is a step of the failing job, so the queue can drop the entry before that job has a conclusion. .github/scripts/cancel_closed_pr_runs.py imports it."""
    if job.get("conclusion") is None:
        return any(step.get("conclusion") == "failure" for step in job.get("steps") or [])
    return job["conclusion"] == "failure"


def cancel_replaced(host, say, errors):
    """Cancel each replaced run, one printed line each."""
    from shared_names import is_cloud  # here: the cancel script imports this module with only merge/ on sys.path
    if is_cloud():
        return
    reading = "the unfinished runs"
    try:
        found = [(run, queue_pr(run)) for run in host.unfinished_runs()]
        found = [(run, *pr) for run, pr in found if pr is not None]
        if not found:
            return
        reading = "the live queue branches"
        live = set(host.queue_branches())
        replaced = []
        for run, base, n in found:
            if run["headBranch"] in live:
                continue
            reading = f"whether run {run['databaseId']} of #{n} is on {base}"
            if host.on_base(base, run["headSha"]):
                continue
            reading = f"the failed jobs of run {run['databaseId']} of #{n}"
            if host.has_failed_job(run["databaseId"]):
                reading = f"whether run {run['databaseId']} of #{n} was the front entry"
                if host.on_base(base, run["headBranch"].rsplit("-", 1)[1]):
                    continue
            replaced.append((run, n))
    except errors as e:
        say(f"merge: unknown: {reading} could not be read, so no run is cancelled: {' '.join(str(e).split())}")
        return
    for run, n in replaced:
        try:
            ok, why = host.cancel_run(run["databaseId"])
        except errors as e:
            ok, why = False, e
        if ok:
            say(f"merge: cancelled run {run['databaseId']} of #{n}: its queue branch {run['headBranch']} is gone")
        else:
            say(f"merge: run {run['databaseId']} of #{n} not cancelled: {' '.join(str(why).split())}")
