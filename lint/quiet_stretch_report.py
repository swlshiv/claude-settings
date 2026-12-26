#!/usr/bin/env python3
"""Each CI step's longest quiet stretch in recent green runs, and 1.5 x it. It reports only and changes no stop (decision hang-stop).

    python3 lint/quiet_stretch_report.py [--per-event N]

It reads the logs of the newest N (default 2) successful runs of each event in EVENTS, for each workflow in WORKFLOWS, with
`gh api`. The figures are the `verdict: longest quiet stretch:` lines that bin/verdict and bin/hang-shell print, one per run under
the hang stop. A row is (job name, step id, the line's command). Parallel steps interleave in a job log, so a line names its own
step and command, never read from where it sits. A command whose log header shows more often than it has rows is `unmeasured` for
the rest. A figure is at most one wake (15 s) over the true stretch. A run whose output held a heartbeat is marked: no stretch of
it exceeds the beat interval, so its figure is no window.

Cost: run by hand only, no new process but its gh reads, no file. One list read per workflow and event, one job-list read per run,
one log read per successful job (checks.yml holds about 100 jobs, so a default run is some hundreds of reads). It prints the count,
and the runs and job logs it read. A failed read prints `unknown` and why, and exits 1: it never reads as an empty report.
"""
import argparse
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "hooks"))
import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch
import _nowindow  # noqa: E402  the one home of bin/verdict's loader
import ci_wake  # noqa: E402  the one home of the gh call and its escape flag
from guard_merge import merge_module  # noqa: E402  merge.py, for LOG_PREFIX

WORKFLOWS = ("checks.yml", "lane-touched-tests.yml")
EVENTS = ("schedule", "merge_group", "push", "pull_request")
ESCAPE_FLAG = ci_wake.ESCAPE_FLAG
WINDOW = 1.5  # the window design of decision hang-stop
HEADER = "##[group]Run "
USES = re.compile(r"^\S+@\S+$")  # an action step's header: it has no hang shell


class Unread(Exception):
    pass


def gh_read(args):
    """(rc, stdout, stderr) of `gh <args>`, stopped only on silence."""
    try:
        return ci_wake.gh(args, os.getcwd(), hang=ci_wake.READ_TIMEOUT)
    except (ci_wake.Unknown, ci_wake.Hung) as e:
        return 1, "", str(e)


def one(read, path, calls, log=False):
    args = ["api", "-X", "GET", path]
    calls[0] += 1
    rc, out, err = read(args)
    if log and rc != 0 and ESCAPE_FLAG in out + err:  # gh 2.105 refuses a log with escapes; an older gh rejects the flag
        calls[0] += 1
        rc, out, err = read([args[0], ESCAPE_FLAG, *args[1:]])
    if rc != 0:
        raise Unread("%s: %s" % (path, (err or out).strip() or "gh exited %d" % rc))
    if log:
        return out
    try:
        return json.loads(out)
    except ValueError:
        raise Unread("%s: gh printed no JSON" % path)


def collect(read, per_event, calls):
    """-> ({(job, step, command): [longest stretch of each run]}, the keys that beat, {(job, command): (most steps with no line, of how many)},
    {workflow: [runs read, job logs read]})."""
    verdict = _nowindow.load_verdict()
    line = re.compile(re.escape(verdict.LONGEST_WORDS) + r"(\d+)( beats)? step=(\S+) run=(.*)")
    prefix = merge_module().LOG_PREFIX
    stretches, beat, unmeasured, counts = {}, set(), {}, {w: [0, 0] for w in WORKFLOWS}
    for workflow in WORKFLOWS:
        for event in EVENTS:
            runs = one(read, "repos/{owner}/{repo}/actions/workflows/%s/runs?status=success&event=%s&per_page=%d"
                       % (workflow, event, per_event), calls)["workflow_runs"]
            for run in runs:
                counts[workflow][0] += 1
                jobs, page = [], 1
                while True:
                    got = one(read, "repos/{owner}/{repo}/actions/runs/%s/jobs?per_page=100&page=%d" % (run["id"], page), calls)
                    jobs += got["jobs"]
                    if not got["jobs"] or len(jobs) >= got["total_count"]:
                        break
                    page += 1
                for job in jobs:
                    if job["conclusion"] != "success":
                        continue
                    longest, shown = {}, {}  # this log's figure per row, and how often each header shows
                    text = one(read, "repos/{owner}/{repo}/actions/jobs/%s/logs" % job["id"], calls, log=True)
                    counts[workflow][1] += 1
                    for raw in text.splitlines():
                        body = prefix.sub("", raw, count=1).rstrip()
                        if body.startswith(HEADER) and not USES.match(body[len(HEADER):]):
                            command = (job["name"], verdict.run_label(body[len(HEADER):]))
                            shown[command] = shown.get(command, 0) + 1
                        m = line.fullmatch(body)
                        if m:
                            key = (job["name"], m.group(3), m.group(4))
                            longest[key] = max(longest.get(key, 0), int(m.group(1)))
                            if m.group(2):
                                beat.add(key)
                    for command, n in shown.items():  # counted within one log: a step id can change between runs
                        silent = n - sum(1 for job_name, _step, run_name in longest if (job_name, run_name) == command)
                        if silent > 0:
                            unmeasured[command] = max(unmeasured.get(command, (0, 0)), (silent, n))
                    for key, seconds in longest.items():
                        stretches.setdefault(key, []).append(seconds)
    return stretches, beat, unmeasured, counts


def rows(stretches, beat, unmeasured, counts):
    out = []
    for key, found in sorted(stretches.items(), key=lambda kv: (-max(kv[1]), kv[0])):
        note = " (its output beats: not a window)" if key in beat else ""
        out.append("%ds window=%ds runs=%d %s | %s [%s]%s"
                   % (max(found), math.ceil(WINDOW * max(found)), len(found), key[0], key[2], key[1], note))
    if stretches:
        top = max(max(v) for v in stretches.values())
        out.append("longest of any step: %ds window=%ds" % (top, math.ceil(WINDOW * top)))
    else:
        out.append("no run read carries the stretch line: nothing is measured")
    for (job, command), (silent, n) in sorted(unmeasured.items()):
        out.append("unmeasured: %s | %s%s" % (job, command, " (%d of %d steps)" % (silent, n) if n > 1 else ""))
    out += ["read: %s %d runs, %d job logs" % (workflow, *found) for workflow, found in counts.items()]
    return out


def main(argv, read=gh_read, out=None):
    out = out or sys.stdout
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--per-event", type=int, default=2)
    args = ap.parse_args(argv)
    calls = [0]
    try:
        report = rows(*collect(read, args.per_event, calls))
    except Unread as e:
        print("unknown: a read failed, %s" % e, file=out)
        return 1
    for text in report:
        print(text, file=out)
    print("gh calls: %d" % calls[0], file=out)
    return 0


if __name__ == "__main__":
    utf8_streams.force_utf8_streams()
    sys.exit(main(sys.argv[1:]))
