#!/usr/bin/env python3
"""The replaced queue run rule: the merge tool cancels each unfinished `checks` run of the merge queue whose queue branch is gone (GitHub replaced the group, and the run keeps moving).

Callers: merge.py, after a successful enqueue and in a confirm of a pull request the queue merged (decision run-cancel).

This module reads and writes only through the host it is given (merge.Host or a fake): unfinished_runs, queue_branches, cancel_run. It imports nothing from merge.py, which loads it.
The caller passes `errors` (merge.Stop and the like). Nothing here is a verdict: it returns None, and a failed read or a refused cancel prints one line.

The runs are read FIRST and the live queue branches SECOND, so a group made between the two reads has its branch in the second. A failed read of either cancels nothing.
The host raises on an empty branch list (merge.Host.queue_branches), so a list that names no branch is a failed read here.

A cloud session makes no call. No file is written, no timer, no process is kept. The cost in calls is decision run-cancel's.
"""
import os
import re

QUEUE_BRANCH = re.compile(r"gh-readonly-queue/.+/pr-(\d+)-")  # .+ is the base, which may hold a slash
RUN_EVENT = "merge_group"
WORKFLOW = "checks"
DONE = "completed"


def queue_pr(run):
    """-> the pull request number of a run that is cancelled when its queue branch is gone, else None. A run of another event or workflow, a finished run and a run on no queue branch are None."""
    if run.get("event") != RUN_EVENT:
        return None
    if run.get("name") != WORKFLOW:
        return None
    if run.get("status") == DONE:
        return None
    match = QUEUE_BRANCH.match(run.get("headBranch") or "")
    return int(match.group(1)) if match else None


def cancel_replaced(host, say, errors):
    """Cancel each replaced run, one printed line each."""
    if os.environ.get("CLAUDE_CODE_REMOTE") == "true":
        return
    reading = "the unfinished runs"
    try:
        found = [(run, queue_pr(run)) for run in host.unfinished_runs()]
        found = [(run, n) for run, n in found if n is not None]
        if not found:
            return
        reading = "the live queue branches"
        live = set(host.queue_branches())
    except errors as e:
        say(f"merge: unknown: {reading} could not be read, so no run is cancelled: {' '.join(str(e).split())}")
        return
    for run, n in found:
        if run["headBranch"] in live:
            continue
        try:
            ok, why = host.cancel_run(run["databaseId"])
        except errors as e:
            ok, why = False, e
        if ok:
            say(f"merge: cancelled run {run['databaseId']} of #{n}: its queue branch {run['headBranch']} is gone")
        else:
            say(f"merge: run {run['databaseId']} of #{n} not cancelled: {' '.join(str(why).split())}")
