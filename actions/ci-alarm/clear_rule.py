#!/usr/bin/env python3
"""The one home of the failed-run clear: does a run N of another event group clear a failed run R of the same workflow?

merge/merge.py (Host.base_state) loads this file (`load_clear_rule`) and calls `judge`; actions/ci-alarm/alarm.sh calls this file as a command (`--judge`), which calls `judge` too. One rule, two callers.

The judgment of main (`judge`, `judge_main`, `red_jobs`, `red_job_names`, `breaking_run`, `blames`): from one page of main's runs and the jobs of those it reads, which runs decide, which are red
and which job names are red. merge.py reads the page and words the verdict; this file holds the selection. `judge` fetches nothing: the caller passes `jobs_of` and `text_of`, each None on a failed read (merge.py reads through its API client, the `--judge` command through `gh_jobs` and `gh_text`).

The rule. N clears R when every job of R that "may run" in N has conclusion `success` in every N entry of that name. A job of R
is left out, and N need not have run it, when both hold: it is not red in R, and its job-level `if:` has a top-level `&&`
conjunct `github.event_name == 'X'` with X not N's event (a conjunct inside a parenthesized `&&` group counts), so it cannot run in N. Why: checks.yml gates `all-jobs-passed` and
`ci-done` on `pull_request`, so a push or schedule run always skips them, and a newer green push run never cleared a red nightly.
A job is kept (needed) when its test sits inside `||`, uses `!=`, its `if:` cannot be parsed, or its name maps to no job of the
workflow text. A red job (a completed job whose conclusion is not success, skipped, neutral or cancelled) is never left out.

Why this file reads the workflow text itself, and imports nothing from lint/ (lint/all_jobs_passed_rules.py `split_jobs`, `job_key`,
or lint/workflow_steps.py `job_block`): the action runs from a bare action path in other repos, with no checkout of this one, so only
the standard library and the files beside alarm.sh exist there. Those helpers also import lint/test_windows_split.py.

Two steps. Step one, `red_stays`, needs no workflow file: a red job of R missing from N or not passed in N is a certain red, and the
workflow is never read for it. Step two reads the workflow, once step one finds no certain red. `clears` runs both.

A job name maps to a job when exactly one job has it as `name:` or key. Two matches, or none, map to no job, and the job is kept. A plain
`if:` that goes on over later lines is read whole; a quoted one over several lines is not read, and the job is kept.

The empty-run rule (decision no-merge-onto-red-main). A push can run no suite: push-skip skips the whole run, or a docs-only push turns every
scope flag off. That run concludes `success` and must not hide an older red run of its group. A completed `success` run of the push
group (the events of events.json that share a group with `push`: push and workflow_dispatch) is EMPTY when no job of it concluded
`success` except the bookkeeping jobs `scope`, `push-skip` and `nightly-skip`. An empty run is a verdict only when it carries evidence: its `push-skip`
job is `success` and its `scope` job is `skipped`, which is the path where push-skip.py found the push tree equal to the head tree of a
pull request whose run passed (decision push-skip-on-proven-tree; checks.yml, jobs push-skip and scope). Only a `push` run carries evidence: a dispatch runs no
push-skip job. `empty_without_evidence` is that test; a caller walks past such a run to the group's newest run that is not, and when the
group has none keeps the newest run. A schedule run is left as it is.

The cap end (decision no-merge-onto-red-main, the CI alarm bullet; owner page items 549 a and 588 a, ruling R53). A job that a cancel stopped after it ran its whole job-level `timeout-minutes` is a cap end, the one test `capped`
makes (a job with no cap has GitHub's own, CAP_DEFAULT). `job_caps` reads each cap from the workflow file at the run's head: the one cap reader, which merge/merge.py calls too. `alarm_wakes` finds the cap ends of every cancelled or failed
run on the page, in its newest attempt, and of every earlier attempt of a re-run, cleared or not. A cap end is no red job and opens no issue: it wakes the batch runner through actions/ci-alarm/wake.sh.
A cap end that cannot be judged is unknown, never green (alarm_wakes): an attempt that cannot be read or has no jobs, a cancelled job with an end time and no start time or a start time and no end time, and a cancelledjob whose workflow file does not name it or
gives it a timeout-minutes that is no plain number. A cancelled push run that a newer run replaced, with no job started, is the one case with no note.

The one command (alarm.sh makes this one call): clear_rule.py --judge RUNS_JSON --flows FLOWS_JSON --repo OWNER/REPO [--self NAME] [--branch NAME] [--wakes OUT_JSON]. RUNS_JSON is the array that `gh run list --json workflowName,workflowDatabaseId,
databaseId,conclusion,createdAt,url,event,headSha,status,attempt` prints (in-flight runs included), FLOWS_JSON the workflow objects of the workflows API. This file reads the jobs of a run and a
workflow file itself, with `gh api`. It prints `green`, `red`, `alarm` (no red run, a cap end) or `unknown` on line one, then the red runs (`- workflow (conclusion): url`), the cap-end lines, or the reason it is unknown. With `--wakes` it writes the
cap ends to wake, one {key, sha, text} each, and the cap pass's notes (an attempt it could not read). Exit 0 on a verdict, 2 on an unreadable input or any other command line.
"""
import argparse
import collections
import datetime
import json
import os
import re
import shutil
import subprocess
import sys

PASS_OR_QUIET = ("success", "skipped", "neutral", "cancelled")  # a completed job with another conclusion is red
EVENT_TEST = re.compile(r"^github\.event_name\s*==\s*'([^']*)'$")
EVENT_TEST_REVERSED = re.compile(r"^'([^']*)'\s*==\s*github\.event_name$")
MATRIX_SUFFIX = re.compile(r"\s+\(.*\)$")
BOOKKEEPING = ("scope", "push-skip", "nightly-skip")  # the jobs of a push-group run that run no suite
EVENTS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "events.json")  # event -> group, the one home merge.py and alarm.sh read
CONCLUSION_BUCKET = {"success": "pass", "neutral": "skipping", "skipped": "skipping", "cancelled": "cancel"}  # a job's conclusion to its bucket; a job not completed is pending, any other conclusion is a fail
QUIET_BUCKETS = ("pass", "skipping", "pending")  # a bucket that is not red
TIMED_OUT = "timed out"  # the start of the bucket of a cancelled job that ran its full cap
CAP_DEFAULT = 360  # minutes: GitHub's own cap for a job with no job-level timeout-minutes


def top_level_split(expr, op):
    """expr split at each `op` outside a single-quoted string and outside parentheses, or None when a quote or a paren is unbalanced.
    A doubled quote inside a string is an escaped quote, which the quote toggle reads as a close and a reopen."""
    parts, depth, quoted, start, i = [], 0, False, 0, 0
    while i < len(expr):
        ch = expr[i]
        if ch == "'":
            quoted = not quoted
        elif not quoted:
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth < 0:
                    return None
            elif depth == 0 and expr.startswith(op, i):
                parts.append(expr[start:i])
                start = i + len(op)
                i += len(op)
                continue
        i += 1
    if quoted or depth:
        return None
    parts.append(expr[start:])
    return parts


def unwrap(expr):
    """expr without any pair of parentheses that wraps all of it, or None when it is unbalanced."""
    expr = expr.strip()
    while expr.startswith("(") and expr.endswith(")"):
        inner = expr[1:-1]
        if top_level_split(inner, "\0") is None:  # the outer pair is not a matched pair, as in (a) && (b)
            break
        expr = inner.strip()
    return expr if top_level_split(expr, "\0") is not None else None


def other_event_only(expr, event):
    """True when the expression has a top-level `&&` conjunct `github.event_name == 'X'` with X not `event`: it is false in a run of `event`.
    False for everything else, including any expression with a top-level `||` and any expression this reader cannot parse."""
    expr = unwrap(expr or "")
    if not expr:
        return False
    ors = top_level_split(expr, "||")
    ands = top_level_split(expr, "&&")
    if ors is None or ands is None or len(ors) > 1:
        return False
    for part in ands:
        part = unwrap(part)
        if part is None:
            return False
        m = EVENT_TEST.match(part) or EVENT_TEST_REVERSED.match(part)
        if m and m.group(1).lower() != event.lower():
            return True
        if len(ands) > 1 and other_event_only(part, event):  # a parenthesized `&&` group is a conjunct of the whole: (A && B) && C
            return True
    return False


def strip_comment(value):
    """A YAML plain scalar without its trailing ` #` comment; a `#` inside a quoted string stays."""
    quote = None
    for i, ch in enumerate(value):
        if quote:
            quote = None if ch == quote else quote
        elif ch in "'\"":
            quote = ch
        elif ch == "#" and (i == 0 or value[i - 1] in " \t"):
            return value[:i].rstrip()
    return value.rstrip()


def closes_quote(value):
    """True when a value that starts with a quote ends that quote on the same line (a doubled single quote inside is an escaped quote)."""
    q = value[0]
    i = 1
    while i < len(value):
        if value[i] == q:
            if q == "'" and value[i + 1:i + 2] == "'":
                i += 2
                continue
            return value[i + 1:].strip() == "" or value[i + 1:].lstrip().startswith("#")
        if q == '"' and value[i] == "\\":
            i += 1
        i += 1
    return False


def scalar(value, rest):
    """A job-level scalar: `value` is the text after `key:` on its line, `rest` the lines after it. Handles a plain, a quoted, and a
    block (`|` or `>`) scalar. A `${{ ... }}` wrapper is removed. None when the value is a form this reader does not handle."""
    value = value.strip()
    if re.match(r"^[|>][+-]?\d*[ \t]*(#.*)?$", value):
        body = []
        for line in rest:
            if line.strip() and len(line) - len(line.lstrip(" ")) <= 4:
                break
            body.append(line.strip())
        value = " ".join(x for x in body if x)
    else:
        if value[:1] in ("'", '"') and not closes_quote(value):
            return None  # a quoted scalar over several lines: not read, so the job stays needed
        parts = [strip_comment(value)]
        for line in rest:  # a plain scalar goes on over each later line indented deeper than the key
            if not line.strip():
                continue
            if len(line) - len(line.lstrip(" ")) <= 4:
                break
            if not line.strip().startswith("#"):
                parts.append(strip_comment(line.strip()))
        value = " ".join(x for x in parts if x)
    for q in ("'", '"'):
        if len(value) >= 2 and value[0] == q and value[-1] == q and q not in value[1:-1].replace(q * 2, ""):
            value = value[1:-1].replace(q * 2, q) if q == "'" else value[1:-1]
    value = value.strip()
    if value.startswith("${{"):
        if not value.endswith("}}") or "${{" in value[3:]:
            return None
        value = value[3:-2].strip()
    elif "${{" in value:
        return None
    return value


def parse_jobs(text):
    """{job key: {"name": its name: or None, "if": its job-level if: expression, None when it has none, False when unreadable}} of a workflow text."""
    lines = text.replace("\r\n", "\n").split("\n")
    jobs, key, in_jobs = {}, None, False
    for i, line in enumerate(lines):
        if re.match(r"^\S", line) and not line.startswith("#"):
            in_jobs = bool(re.match(r"^jobs:[ \t]*(#.*)?$", line))
            key = None
            continue
        if not in_jobs:
            continue
        m = re.match(r"^  (?:([\w.-]+)|\"([^\"]*)\"|'([^']*)'):[ \t]*(#.*)?$", line)
        if m:
            key = m.group(1) or m.group(2) or m.group(3)
            jobs[key] = {"name": None, "if": None}
            continue
        m = re.match(r"^    (name|if):[ \t]*(.*)$", line)
        if m and key is not None:
            got = scalar(m.group(2), lines[i + 1:])
            if m.group(1) == "name":
                jobs[key]["name"] = got if got and "${{" not in got else None
            else:
                jobs[key]["if"] = got if got is not None else False
    return jobs


def job_for(name, jobs):
    """The job of the workflow a run's job name belongs to: the one job whose name: or key is the name; a matrix suffix ` (...)` is
    dropped and the same try made. None when no job maps, and None when more than one job does (the name is ambiguous)."""
    for candidate in (name, MATRIX_SUFFIX.sub("", name)):
        keys = [key for key, job in jobs.items() if job["name"] == candidate or key == candidate]
        if len(keys) > 1:
            return None
        if keys:
            return jobs[keys[0]]
    return None


def is_red(job):
    return job.get("status") == "completed" and job.get("conclusion") not in PASS_OR_QUIET


def concluded(name, jobs, want):
    """True when `jobs` has the job name and every entry of that name is completed with conclusion `want`."""
    got = [j.get("conclusion") if j.get("status") == "completed" else None for j in jobs if j["name"] == name]
    return bool(got) and all(c == want for c in got)


def passed_in(name, n_jobs):
    """True when N has the job name and every entry of that name is a success."""
    return concluded(name, n_jobs, "success")


def rule_events():
    """The events the empty-run rule judges: those of events.json in the same group as `push`."""
    events = base_events()
    return sorted(e for e, group in events.items() if group == events["push"])


def base_events():
    """events.json: event -> group, the runs of the base's own commits that main is judged on. The groups judge apart, except for the cross-group clears."""
    with open(EVENTS_FILE, encoding="utf-8") as f:
        return json.load(f)


def empty_without_evidence(jobs, event):
    """True when a completed `success` run of `event` (a push-group event) ran no check and carries no evidence (the module docstring).
    Empty: no job but `scope`, `push-skip` and `nightly-skip` concluded success. Evidence: a `push` run whose push-skip job is success and scope job is skipped.
    Callers check the run-level conditions (the event is in rule_events, the run concluded success) before they read the jobs."""
    # The one home of "proven push" (push-skip success and scope skipped). This file runs from a bare action path in other repos
    # (module docstring), so it imports only the standard library.
    if any(j.get("status") == "completed" and j.get("conclusion") == "success" and j["name"] not in BOOKKEEPING for j in jobs):
        return False
    return not (event == "push" and concluded("push-skip", jobs, "success") and concluded("scope", jobs, "skipped"))


def job_started(job):
    """True when a job row shows the job ran. Measured on GitHub (Nov 2026, the `stable` workflow's job-level concurrency group, cancel-in-progress false: a pending job a newer run replaced):
    the row has `started_at` (the cancel time), `runner_id` 0 and `steps` []. A job that ran has a runner, or has steps: a runner that took the job and died at setup left `steps` [].
    Unmeasured: the shape of a pending workflow-level run that a newer run of its group replaced (no jobs, or rows like that one). A row with no `runner_id` and no `steps` key
    is judged by `started_at`, a shape only the test fixtures give."""
    if job.get("runner_id"):
        return True
    if "steps" in job:
        return bool(job["steps"])
    return bool(job.get("started_at"))


def superseded_run(run, runs, jobs, key):
    """True when `run` is a cancelled push run that no job started in and that a newer run of its file and group replaced (decision test-strategy-reset, the replaced push run). GitHub cancels a pending
    run of a concurrency group when a newer run of the group arrives; the run proves nothing, and the verdict is the one the newer run's turn gives. Only a push run is replaced: a schedule run
    keeps its own group, and a dispatch run shares the push group in events.json but is never replaced. A cancel with no newer run is a human cancel,
    and a cancel after a job started is a real cancel: neither is superseded. `runs` is the page, any status; a run is newer when its id is larger. `key(r)` is r's (file, group), the same
    key the caller judges by, and None for a run the caller does not judge. `jobs(run)` is the run's jobs, called only for a cancelled run that has a newer run, and it raises or gives None on a failed read."""
    if run.get("status") != "completed" or run.get("conclusion") != "cancelled" or run.get("event") != "push":
        return False
    mine = key(run)
    if mine is None or not any(n["id"] > run["id"] and key(n) == mine for n in runs):
        return False
    rows = jobs(run)
    return rows is not None and not any(job_started(j) for j in rows)


def red_stays(r_jobs, n_jobs):
    """Step one, needs no workflow file: True when a red job of R is missing from N or not passed in N. Such a red is certain, whatever any
    job's `if:` says, so a caller that finds it never reads the workflow file."""
    return any(not passed_in(j["name"], n_jobs) for j in r_jobs if is_red(j))


def needed_names(r_jobs, n_event, text):
    """The job names of R that N must have passed: every name but those left out (see the module docstring)."""
    jobs = parse_jobs(text)
    names = {j["name"] for j in r_jobs}
    red = {j["name"] for j in r_jobs if is_red(j)}
    left_out = set()
    for name in names - red:
        job = job_for(name, jobs)
        if job and job["if"] and other_event_only(job["if"], n_event):
            left_out.add(name)
    return names - left_out


def clears(r_jobs, n_jobs, n_event, text):
    """True when N, a run of `n_event` of the same workflow as R, clears R's red jobs. `text` is the workflow file at N's head; step one
    (red_stays) runs first, and the text is read only for step two (needed_names). An R with no jobs is never cleared. Callers check the
    run-level conditions (newer, newest of its group, success, another group)."""
    if not r_jobs or red_stays(r_jobs, n_jobs):
        return False
    return all(passed_in(x, n_jobs) for x in needed_names(r_jobs, n_event, text))


class JobCaps(dict):
    """{job id or job name: timeout-minutes}, read by `get`. A job named with an expression (a matrix job's `run (${{ matrix.os }})`) is keyed by that
    text, and its check runs are named by the expanded text (`run (windows-latest)`), so `get` also matches a name against each such key, the
    expression standing for any text. The matrix values are not in the file (`fromJSON` of a step's output), so a key cannot be expanded.
    `get` has two readings. The default is the match merge.py's Host.buckets, `job_buckets` and merge's mutation-test cap read: an exact key, else an expression key. It is what `get` was
    before the CI alarm, so merge's verdict on a job is unchanged (decision no-merge-onto-red-main). `matrix=True` is the alarm's (`cap_ends`, `cap_unread`): it also tries the name with its
    matrix suffix ` (...)` dropped, a leg of a matrix job whose key has no expression. The one `get`, no second reader.
    `known` is every job id and job name of the files, capped or not, and `unread` the ones whose `timeout-minutes` is no plain number: with them the CI alarm tells a job with no
    cap (GitHub's default applies) from a job the files do not name or a cap it cannot read, where the cap end cannot be judged."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.known, self.unread = set(), set()

    def get(self, name, default=None, matrix=False):
        """The cap of the job `name`: an exact key, else an expression key (the largest cap when several match). With `matrix`, the same on the name with its matrix suffix dropped
        (`candidates`), so `get(matrix=True)` and `knows` never disagree about which job a check run is."""
        for candidate in self.candidates(name) if matrix else (name,):
            if candidate in self:
                return self[candidate]
            hits = [cap for key, cap in self.items() if "${{" in key and (m := expression_name(key)) and m.fullmatch(candidate)]
            if hits:
                return max(hits)
        return default

    @staticmethod
    def matches(name, ids):
        """True when `name` is one of `ids` (job ids and names of the files), an expression in an id standing for any text."""
        return name in ids or any("${{" in key and (m := expression_name(key)) and m.fullmatch(name) for key in ids)

    def candidates(self, name):
        """-> the job names a check run `name` may be: the name, then the name with its matrix suffix ` (...)` dropped. Not the second when the name is itself a job of the files:
        `lint (docs)` with no cap is a job of its own (GitHub's 360), not a leg of `lint`."""
        stripped = MATRIX_SUFFIX.sub("", name)
        return (name,) if stripped == name or self.matches(name, self.known) else (name, stripped)

    def names(self, name, ids):
        """True when `name` is one of `ids` by the match of `get(matrix=True)`: the expression standing for any text, and a matrix suffix ` (...)` dropped."""
        return any(self.matches(candidate, ids) for candidate in self.candidates(name))

    def knows(self, name):
        """True when a job of the files has this id or name."""
        return self.names(name, self.known)

    def cap_unread(self, name):
        """True when the job's `timeout-minutes` is an expression or any other value that is no plain number, so it has no cap in `get`."""
        return self.get(name, matrix=True) is None and self.names(name, self.unread)


def expression_name(key):
    """-> the pattern a job name written with expressions matches once expanded, or None when it has no text beside the expressions (such a key would match every name)."""
    parts = re.split(r"\$\{\{.*?\}\}", key)
    return re.compile(".+".join(re.escape(p) for p in parts)) if any(parts) else None


def job_caps(texts):
    """-> JobCaps ({job id or job name: timeout-minutes}) from workflow file texts. The one home of the cap reader: merge/merge.py's `job_caps` calls it, and the CI alarm
    reads each run's cap from the workflow file at the run's head. A line scan, since the repo has no YAML reader:
    only a job's own keys count, at four spaces under a two-space job id under `jobs:`. A step's cap, a comment, a block scalar
    and a quoted string are deeper or start with another character. A quoted number counts. An expression (`${{ ... }}`) in timeout-minutes is unknown: the job has no cap, and its ids
    are in `unread`."""
    caps = JobCaps()
    for text in texts:
        in_jobs, job, jobs = False, None, []
        for line in text.splitlines():
            if re.match(r"[^\s#]", line):
                in_jobs, job = line.startswith("jobs:"), None
            elif in_jobs and (m := re.match(r"^ {2}([\w-]+):\s*(?:#.*)?$", line)):
                job = {"ids": [m.group(1)], "cap": None, "unread": False}
                jobs.append(job)
            elif job and (m := re.match(r"^ {4}name:\s*(.+?)\s*$", line)):
                job["ids"].append(m.group(1).strip("'\""))
            elif job and (m := re.match(r"^ {4}timeout-minutes:\s*['\"]?(\d+)['\"]?\s*(?:#.*)?$", line)):
                job["cap"] = int(m.group(1))
            elif job and re.match(r"^ {4}timeout-minutes:\s*[^\s#]", line):
                job["unread"] = True
        for j in jobs:
            caps.known.update(j["ids"])
            if j["unread"] and not j["cap"]:
                caps.unread.update(j["ids"])
        for i, cap in ((i, j["cap"]) for j in jobs if j["cap"] for i in j["ids"]):
            caps[i] = max(cap, dict.get(caps, i, 0))  # one id in two files: the larger cap, so neither the floor nor the warning runs short; dict.get, since JobCaps.get also matches a pattern and would read another job's cap
    return caps


def job_minutes(row):
    """Minutes a check row ran, from startedAt to completedAt. None when either is missing or the job has not finished (gh gives a pending one the zero time)."""
    try:
        a, b = (datetime.datetime.fromisoformat(row[k].replace("Z", "+00:00")) for k in ("startedAt", "completedAt"))
    except (KeyError, AttributeError, ValueError):
        return None
    return (b - a).total_seconds() / 60 if b > a else None


def run_row(r, link):
    """A check run, or an Actions job (the same fields), as the row `job_buckets` and merge.py's check reads judge."""
    bucket = "pending" if r["status"] != "completed" else CONCLUSION_BUCKET.get(r.get("conclusion"), "fail")
    return {"name": r["name"], "bucket": bucket, "link": link, "startedAt": r.get("started_at"), "completedAt": r.get("completed_at")}


def capped(bucket, cap, used):
    """`bucket` after the job's cap: a cancel that ran its full cap (`used` minutes, `cap` the job's timeout-minutes) is a timeout, which reads red apart from a test failure."""
    if cap and used is not None and bucket == "cancel" and used >= cap:
        return f"{TIMED_OUT} at its {cap}-minute cap; re-cap or split"
    return bucket


def job_buckets(jobs, caps):
    """-> {job name: [(bucket, link), ...]} of the jobs API rows `jobs`, each judged against its cap in `caps` ({job id or name: minutes})."""
    got = {}
    for j in jobs:
        d = run_row(j, j.get("html_url"))
        got.setdefault(d["name"], []).append((capped(d["bucket"], caps.get(d["name"]), job_minutes(d)), d.get("link") or ""))
    return got


def start_missing(job):
    """True when a completed job row has an end time and no start time: how long it ran cannot be read, so whether a cancel stopped it at its cap cannot be judged. A row with neither time
    is a job cancelled before it ran (the shape only the test fixtures give; GitHub stamps the cancel time as the start), which holds no cap end."""
    return job.get("status") == "completed" and bool(job.get("completed_at")) and not job.get("started_at")


def end_missing(job):
    """True when a completed job row has a start time and no end time: how long it ran cannot be read (`job_minutes` is None), so whether a cancel stopped it at its cap cannot be judged."""
    return job.get("status") == "completed" and bool(job.get("started_at")) and not job.get("completed_at")


def cap_ends(jobs, caps):
    """-> [(job name, cap, whole minutes run)] for the jobs API rows `jobs` of one attempt that ended at their cap: completed, cancelled, and run for at least the cap
    (`capped`, the one test). A job with no cap in `caps` has GitHub's default, CAP_DEFAULT. The caller passes only jobs whose cap it has read: `alarm_wakes` leaves out a job the files do not name and one whose `timeout-minutes` is no plain number, since 360 would be a guess for them. A job with no start or end
    time, or that ended at its start (cancelled before it ran), is no cap end here. A job with an end and no start, or a start and no end, is no cap end here either, but `start_missing` and `end_missing` find it, and `alarm_wakes` calls it unknown."""
    ends, caps = [], caps if isinstance(caps, JobCaps) else JobCaps(caps)  # a plain {name: minutes} reads as a JobCaps with no `known`
    for j in jobs:
        if j.get("status") != "completed" or j.get("conclusion") != "cancelled":
            continue
        used = job_minutes(run_row(j, None))
        cap = caps.get(j["name"], matrix=True) or CAP_DEFAULT
        if capped("cancel", cap, used).startswith(TIMED_OUT):
            ends.append((j["name"], cap, int(used)))
    return ends


def red_jobs(jobs, caps, ignore=()):
    """-> (got, red, names) for the jobs of one finished run: `got` is job_buckets; `red` the lines `name: bucket link` of its red jobs (a job in `ignore` has none; a job
    cancelled or timed out at its cap is not red); `names` the red jobs' names, sorted, ignored ones too. The one home of what makes a job of a main run red."""
    got = job_buckets(jobs, caps)
    steps = {k: v for k, rows in got.items() if (v := [x for x in rows if x[0] != "cancel" and not x[0].startswith(TIMED_OUT)])}
    red = [f"{k}: {b} {link}".strip() for k, rows in steps.items() if k not in ignore for b, link in rows if b not in QUIET_BUCKETS]
    return got, red, sorted(k for k, rows in steps.items() if any(b not in QUIET_BUCKETS for b, _ in rows))


def red_job_names(jobs, caps):
    """-> the names of the red jobs of one finished run, sorted (red_jobs, names)."""
    return red_jobs(jobs, caps)[2]


def blames(first):
    """True when the breaking run `first` names its commit as the breaking merge: red again on a re-run, and not a schedule run (a nightly tests the
    base's head at run time, not the commit that started it, so that commit is no suspect)."""
    return (first.get("run_attempt") or 1) > 1 and first["event"] != "schedule"


def breaking_run(judged, newest_red, events=None):
    """-> (run, going): the first red run with a green parent. `judged` is the runs of main newest first. From `newest_red`, walk the runs of its workflow file and event
    group, newest first, past every red run to the first green one; the oldest red run before it is the first red run with a green parent. A cancelled, skipped or neutral
    run proves nothing and is stepped over. (None, None) when no green parent is on the page (a lone red run, or a page red to its end);
    (None, run) when `run`, an older run still going (a re-run in flight), stops the walk: the run under it may be red or green, so no run is blamed."""
    events = events or base_events()
    key = (newest_red["path"], events[newest_red["event"]])
    first = None
    for r in judged[judged.index(newest_red):]:
        if (r["path"], events[r["event"]]) != key:
            continue
        if r["status"] != "completed":
            return None, r
        if r["conclusion"] == "success":
            break
        if r["conclusion"] not in ("skipped", "neutral", "cancelled"):
            first = r
    else:
        return None, None
    return first, None


def replaced_in_span(judged, newest_red, events, jobs, key):
    """-> the superseded runs (`superseded_run`) in the span of the breaking merge walked from `newest_red`: the runs of its file and group between the breaking run and the green parent, newest first.
    `judged` is the runs of main newest first, so `newest_red` is a newer run of the group for each of them. A replaced run proved nothing, so its commit may be the one that broke the base.
    The walk is breaking_run's: each failed run restarts the list, so the failed run it ends on is the breaking run, and a replaced run above it is outside the span.
    Call it only once `breaking_run` found a first red run: the walk then ends at a green run. `jobs(run)` and `key(run)` are superseded_run's."""
    mine = (newest_red["path"], events[newest_red["event"]])
    found = []
    for r in judged[judged.index(newest_red):]:
        if (r["path"], events[r["event"]]) != mine:
            continue
        if r["status"] != "completed" or r["conclusion"] == "success":
            break
        if r["conclusion"] not in ("skipped", "neutral", "cancelled"):
            found = []
        elif superseded_run(r, judged, jobs, key):
            found.append(r)
    return found


Red = collections.namedtuple("Red", "run lines names")  # a red run: the run, its red jobs' lines (empty when it ended red with no red job), their names (empty then too)
Judgment = collections.namedtuple("Judgment", "verdict red cancelled unknown judged order blamed base_head replaced", defaults=({},))


class ReadFailed(Exception):
    """jobs_of or text_of returned None: a read failed, so the verdict is unknown."""


def judge(runs, flows, ignore, caps, jobs_of, text_of, detail=True):
    """-> a Judgment of main from one page of its runs (decision no-merge-onto-red-main, the red-main check; the one home of the selection that decides whether main is red).
    `runs` is the page of workflow runs newest first, `flows` the workflow paths on main, `ignore` the names left out (a workflow name, a job name), `caps` the jobs' timeout-minutes,
    and `jobs_of(run)` and `text_of(run)` the jobs of a run and the workflow file at its head, each None on a failed read. Each is read at most once.
    verdict: green, red or unknown. red: a Red per red run, newest first, one per file and group. cancelled: the cancelled runs with no red job that no run cleared. unknown: the re-runs in flight.
    judged: the runs the verdict is taken from, newest first. order: the red runs, the head group's first, each the start of a walk to its breaking run. blamed: the full head shas of the breaking merges, each with the head shas of the runs replaced inside its span (`replaced_in_span`). replaced: {id of the red run a walk starts from: the runs replaced in its span}.
    base_head: the head sha of the newest run on the page. A failed read gives unknown with nothing else.
    `detail=False` (the CI alarm, which names runs and no jobs, and passes no caps): a run that did not succeed and that no run could clear (`candidates`) is red with no jobs read.

    Judged: per workflow file in `flows` and per event group (events.json maps an event to its group; an event not in it is never judged), the newest completed run on main, or a re-run in
    flight (not completed, `run_attempt` above 1) when one is newer: it makes the verdict unknown, never green, since the older run under it is the one being re-run. A dispatch clears an older
    failed push (one group). A failed run R with at least one red job is cleared by a run N of the same file and another group only when N is newer than R, is the newest completed run of its
    own group, concluded success, and `clears` holds (the workflow file read at N's head: one read per such N, none for a cancelled R). So a green nightly that ran other jobs never clears a failed push,
    and a newer green push run clears a red nightly. An R with no red job is never cleared by that rule. N's jobs are read only when R has a red job or is cancelled with no red job, and such an N exists.
    A superseded run (`superseded_run`: cancelled, no job started, a newer run of its file and group on the page in any status) is stepped over like an empty run: the older run of its group is the verdict.
    A run that did not succeed with no red job: a timed-out job explains it; else a cancelled run R is unknown, never swapped for an older run unless it is superseded, or a run N clears it. R is then on a commit older
    than the base's head. N clears it when it is such a candidate on another head than R's, every job R ran (not skipped) is in N by exact name with every entry of that name success, and every job R
    skipped is in N. An R with no jobs stays unknown. Any other run that did not succeed is red (a broken workflow file runs no job).
    An empty run is no verdict (empty_without_evidence): the newest run of a group that is not empty is the group's verdict, so an older red run stays red; a page with no run of the group that is not
    empty keeps the newest run. A schedule run is judged as it is. A newest-first walk of the push group's green runs costs one jobs read each, down to the first that is not empty. A cancelled run that has a newer run of its group on the page costs one jobs read, to see whether a job started."""
    events = base_events()
    judged = [r for r in runs if (r["status"] == "completed" or (r.get("run_attempt") or 1) > 1)
              and r["event"] in events and r["name"] not in ignore and r["path"].split("@")[0] in flows]
    base_head = next((r.get("head_sha") for r in runs if r["event"] in events), None)  # the newest run on the page starts at the base's head
    jobs_read, texts = {}, {}

    def jobs(r):  # a run's jobs, read once
        if r["id"] not in jobs_read:
            if (got := jobs_of(r)) is None:
                raise ReadFailed
            jobs_read[r["id"]] = got
        return jobs_read[r["id"]]

    def text(n):  # the workflow file at n's head, read once
        key = (n["path"].split("@")[0], n.get("head_sha"))
        if key not in texts:
            if (got := text_of(n)) is None:
                raise ReadFailed
            texts[key] = got
        return texts[key]
    try:
        red, cancelled, unknown, red_runs = [], [], [], []
        rule = rule_events()

        def empty(r):  # a green run of the push group that ran no suite and carries no evidence: no verdict; one jobs read, cached
            return r["conclusion"] == "success" and r["event"] in rule and empty_without_evidence(jobs(r), r["event"])
        def group(r):  # (file, group) of a run the judgment reads, else None
            return (r["path"], events[r["event"]]) if r["event"] in events and r["name"] not in ignore and r["path"].split("@")[0] in flows else None
        newest, settled = {}, set()  # per (file, group): the newest run, but never an empty or superseded one while an older run of the group is not; with none, the newest run
        for r in judged:  # newest first
            key = (r["path"], events[r["event"]])
            if key in settled:
                continue
            newest.setdefault(key, r)
            if not empty(r) and not superseded_run(r, runs, jobs, group):
                newest[key] = r
                settled.add(key)
        age = {r["id"]: i for i, r in enumerate(judged)}  # `judged` is newest first

        def candidates(r, cancelled=False):
            """The runs that may clear r, from `newest`: newer than r, the newest of their group, successful, of another group of r's file; with `cancelled`, also on another head than r's. No jobs are read."""
            return [n for n in newest.values()
                    if n["path"].split("@")[0] == r["path"].split("@")[0] and events[n["event"]] != events[r["event"]]
                    and age[n["id"]] < age[r["id"]] and n["conclusion"] == "success"
                    and not (cancelled and (not r.get("head_sha") or n.get("head_sha") == r["head_sha"]))]

        def cleared(r, cancelled=False):
            """True when a newer, newest-of-its-group, successful run of another group of r's file passed what r needs. Call it only for an r with a red job,
            or, with `cancelled`, for an r cancelled with no red job: the run must then also be on another head than r's, pass every job r ran
            (not skipped) and contain every job r skipped. A failed r is judged by red_stays first (no file read), then clears, with the workflow file at n's head.
            r's jobs are read only when a candidate exists."""
            cands = candidates(r, cancelled)
            if not cands or not jobs(r):
                return False
            names = {j["name"] for j in jobs(r)}
            need = {j["name"] for j in jobs(r) if j.get("conclusion") != "skipped"} if cancelled else names
            for n in cands:
                if not cancelled:
                    if red_stays(jobs(r), jobs(n)):
                        continue  # a certain red: no workflow read, so a failed read cannot turn it into unknown
                    if clears(jobs(r), jobs(n), n["event"], text(n)):
                        return True
                    continue
                theirs = {}
                for j in jobs(n):
                    theirs.setdefault(j["name"], []).append(j.get("conclusion") if j.get("status") == "completed" else None)
                if all(theirs.get(x) and all(c == "success" for c in theirs[x]) for x in need) and all(x in theirs for x in names):
                    return True
            return False
        for r in newest.values():
            if r["status"] != "completed":  # a re-run in flight: its jobs are mid-change, so none are read
                unknown.append(r)
                continue
            if r["conclusion"] in ("success", "skipped", "neutral"):
                continue
            if not detail and r["conclusion"] != "cancelled" and not candidates(r):  # no run could clear it: red, and its jobs need no read
                red.append(Red(r, [], []))
                red_runs.append(r)
                continue
            got, lines, names = red_jobs(jobs(r), caps, ignore)
            if lines:
                if not cleared(r):
                    red.append(Red(r, lines, names))
                    red_runs.append(r)
            elif any(b.startswith(TIMED_OUT) for rows in got.values() for b, _ in rows):
                continue
            elif r["conclusion"] == "cancelled":
                if not cleared(r, cancelled=True):
                    cancelled.append(r)
            else:
                red.append(Red(r, [], []))
                red_runs.append(r)
        # One walk per red group (red_runs holds one run per file and group): a red nightly or a red run of another file never hides the
        # push run that broke the base. The head group (push, dispatch) goes first, so its breaking merge or re-run leads the detail.
        order = sorted(red_runs, key=lambda r: (events[r["event"]] != events["push"], age[r["id"]]))
        blamed, replaced = [], {}
        for r in order:  # full shas, as data
            first = breaking_run(judged, r, events)[0]
            if first and first.get("head_sha") and blames(first):
                replaced[r["id"]] = replaced_in_span(judged, r, events, jobs, group)
                blamed += [first["head_sha"]] + [x["head_sha"] for x in replaced[r["id"]] if x.get("head_sha")]
    except ReadFailed:
        return Judgment("unknown", [], [], [], judged, [], [], base_head, {})
    verdict = "red" if red else "unknown" if unknown or cancelled else "green"
    return Judgment(verdict, red, cancelled, unknown, judged, order, blamed, base_head, replaced)


def judge_main(runs, flows, ignore, caps, jobs_of, text_of):
    """-> (verdict, red) of `judge`: red is [(run id, red job names)] for each red run, newest first. The pair the red-main check and its tests compare."""
    j = judge(runs, flows, ignore, caps, jobs_of, text_of)
    return j.verdict, [(e.run["id"], e.names) for e in j.red]


ALARM_RED = ("failure", "timed_out", "startup_failure")  # the conclusions the alarm alarms on; any other conclusion outside PASS_OR_QUIET never does


def alarm_runs(rows, workflows, own):
    """-> the runs `judge` reads, newest first, from the rows of `gh run list` and the workflow objects of the workflows API (`own` is the alarm's own workflow name, left out).
    A run is kept only when its workflow is not deleted and has its file under .github/workflows (a Pages build has none) and its event is in events.json. A completed run whose
    conclusion is neither red nor in PASS_OR_QUIET (action_required, stale) is `neutral`: it never alarms, and it still speaks for its group. The rows' names become the API's."""
    paths = {w["id"]: w["path"] for w in workflows if w.get("state") != "deleted" and str(w.get("path", "")).startswith(".github/workflows/")}
    events = base_events()
    runs = []
    for r in sorted(rows, key=lambda row: row["createdAt"], reverse=True):
        if r["workflowName"] == own or r["workflowDatabaseId"] not in paths or r["event"] not in events:
            continue
        conclusion = r.get("conclusion")
        if r["status"] == "completed" and conclusion not in ALARM_RED + PASS_OR_QUIET:
            conclusion = "neutral"
        runs.append({"id": r["databaseId"], "name": r["workflowName"], "path": paths[r["workflowDatabaseId"]], "event": r["event"], "status": r["status"], "conclusion": conclusion,
                     "run_attempt": r.get("attempt") or 1, "head_sha": r.get("headSha"), "url": r.get("url")})
    return runs


def gh_api(args):
    """The stdout of `gh api ARGS`, or None when gh fails."""
    try:
        # nowindow: reached only by --judge, which alarm.sh (a bash step on a CI runner) calls; the action imports only the standard library and cannot load hooks/_nowindow.py, so shutil.which finds gh here, not resolve_program
        done = subprocess.run([shutil.which("gh") or "gh", "api", *args], capture_output=True, text=True)
    except OSError:
        return None
    return done.stdout if done.returncode == 0 else None


def gh_jobs(repo, run_id, attempt=None):
    """The jobs of a run over every page (of its attempt `attempt` when given, else its newest), or None when a read fails or its answer is not a list of jobs."""
    out = gh_api([f"repos/{repo}/actions/runs/{run_id}{f'/attempts/{attempt}' if attempt else ''}/jobs?per_page=100", "--paginate"])
    if out is None:
        return None
    docs, decoder, i = [], json.JSONDecoder(), 0
    while True:  # --paginate prints one JSON document per page
        while i < len(out) and out[i].isspace():
            i += 1
        if i >= len(out):
            break
        try:
            doc, i = decoder.raw_decode(out, i)
        except ValueError:
            return None
        docs.append(doc)
    if not docs or not all(isinstance(d, dict) and isinstance(d.get("jobs"), list) for d in docs):
        return None
    return [j for d in docs for j in d["jobs"]]


def gh_text(repo, path, ref):
    """The workflow file `path` at `ref`, or None when the read fails or the file is empty."""
    return gh_api([f"repos/{repo}/contents/{path}?ref={ref}", "-H", "Accept: application/vnd.github.raw+json"]) or None


Wake = collections.namedtuple("Wake", "key sha text")  # one cap-end attempt to report: the wake.sh KEY (`cap:<run id>:<attempt>`), the run's head commit, and the comment text


def alarm_wakes(runs, branch, jobs_read, text_of):
    """-> (wakes, notes): a Wake for each attempt with a cap end, newest run first, and the reasons an attempt could not be judged. Every cap end in the page of `runs` (alarm_runs) counts,
    cleared or not (owner, page item 549 a, Nov 12 2026): a job of a cancelled or failed run's newest attempt, and of each earlier attempt of any run that was re-run (item 588 a). A run of a
    first attempt still going, and a run that passed or was skipped on its first attempt, are not read. `jobs_read(run id, attempt)` is the jobs of that attempt (attempt None: the newest), None on
    a failed read; `text_of(run)` the workflow file at the run's head, None on a failed read. Each attempt costs one jobs read; the workflow file is read once per file and head, and only when a job was
    cancelled after a full minute. A failed read is a note, never a cap end and never green. So is each case where an attempt cannot be judged: it has no jobs, a job a cancel stopped has an end time and no start time or a start time and no end time
    (`start_missing`, `end_missing`), or a job a cancel stopped after a full minute is not named in the workflow file or has a `timeout-minutes` that is no plain number (`JobCaps.knows`, `cap_unread`), since GitHub's 360 would be
    a guess for it; a job so noted is left out of the cap ends, a note and never a wake. A job with a name and no `timeout-minutes` has that 360. A cancelled push run that a newer run of its file and group replaced, with no job started (`superseded_run`), proves nothing and is no note.
    Unmeasured: whether GitHub gives such a replaced run no jobs or rows of jobs that never ran; the test is the same one `judge` steps over it with."""
    wakes, notes, texts = [], [], {}
    events = base_events()

    def group(x):
        return (x["path"], events[x["event"]])
    for r in runs:
        attempt = r["run_attempt"]
        reads = [(attempt, None)] if r["status"] == "completed" and r["conclusion"] in ("cancelled", *ALARM_RED) else []
        reads += [(a, a) for a in range(1, attempt)]
        for number, arg in reads:
            jobs = jobs_read(r["id"], arg)
            if jobs is None:
                notes.append(f"the jobs of run {r['id']} attempt {number} could not be read, so its cap ends are not judged")
                continue
            if arg is None and superseded_run(r, runs, lambda _: jobs, group):
                continue
            if not jobs:
                notes.append(f"run {r['id']} attempt {number} has no jobs, so its cap ends are not judged")
                continue
            stopped = [j for j in jobs if j.get("status") == "completed" and j.get("conclusion") == "cancelled"]
            for j in stopped:
                if start_missing(j):
                    notes.append(f"job {j['name']} of run {r['id']} attempt {number} was cancelled with no start time, so its cap end is not judged")
                elif end_missing(j):
                    notes.append(f"job {j['name']} of run {r['id']} attempt {number} was cancelled with its end time not read, so its cap end is not judged")
            ran = [j["name"] for j in stopped if (job_minutes(run_row(j, None)) or 0) >= 1]
            if not ran:
                continue
            key = (r["path"], r.get("head_sha"))
            if key not in texts:
                texts[key] = text_of(r)
            if texts[key] is None:
                notes.append(f"the workflow file of run {r['id']} could not be read, so its cap ends are not judged")
                continue
            caps = job_caps([texts[key]])
            for name in ran:
                if not caps.knows(name):
                    notes.append(f"job {name} of run {r['id']} attempt {number} is not in the workflow file at the run's head, so its cap is not read")
                elif caps.cap_unread(name):
                    notes.append(f"job {name} of run {r['id']} attempt {number} has a timeout-minutes that is no plain number, so its cap is not read")
            skipped = {name for name in ran if not caps.knows(name) or caps.cap_unread(name)}  # noted above: a cap that is not read is a note, never a wake
            ends = cap_ends([j for j in jobs if j["name"] not in skipped], caps)
            if not ends:
                continue
            lines = [f"  cap end: job {name} ran {used} min, cap {cap} min, run {r['id']} attempt {number}" for name, cap, used in ends]
            text = "\n".join([f"CI job hit its time cap on {branch}: {ends[0][0]}", "", f"- {r['name']} ({r['conclusion'] or r['status']}): {r['url']}", *lines])
            wakes.append(Wake(f"cap:{r['id']}:{number}", r.get("head_sha") or "", text))
    return wakes, notes


def alarm_verdict(rows, workflows, repo, own, branch="main"):
    """-> (verdict, lines, wakes, notes) for the CI alarm: `judge` over the rows of `gh run list` (alarm_runs), then `alarm_wakes` over the same runs.
    red: a line `- workflow (conclusion): url` per red run, newest first. alarm: no red run and at least one cap end; the lines are the cap-end lines of the wakes. unknown: no wake, and one line,
    the reason: a re-run in flight (the older run under it is the one being re-run), a failed read of the judge, or a note of the cap pass. green: the rest.
    A cancelled run with no red job is never red (decision no-merge-onto-red-main): the judge reads none of its jobs, so a red job of it counts for nothing. The cap pass does read them, since a cap end
    wakes the batch runner and opens no issue (owner, R53). The judge has no job caps, so a job cancelled at its cap reads as a cancel there. A wake is made whatever the judge says: a red run
    does not hide a cap end, and a re-run in flight does not. A judge that is unknown beside a wake (a re-run in flight, a failed read) keeps the verdict `alarm` and adds one note, so alarm.sh still prints the reason as a warning."""
    runs = alarm_runs(rows, workflows, own)
    read = {}  # (run id, attempt) -> jobs: each read once, for the judge and the cap pass

    def jobs_read(run_id, attempt=None):
        if (run_id, attempt) not in read:
            read[(run_id, attempt)] = gh_jobs(repo, run_id, attempt)
        return read[(run_id, attempt)]

    def jobs_of(r):
        return [] if r["conclusion"] == "cancelled" else jobs_read(r["id"])

    def text_of(n):
        return gh_text(repo, n["path"].split("@")[0], n.get("head_sha"))
    j = judge(runs, sorted({r["path"] for r in runs}), (), {}, jobs_of, text_of, detail=False)
    wakes, notes = alarm_wakes(runs, branch, jobs_read, text_of)
    if j.unknown:
        unknown = "; ".join(f"run {r['id']} of {r['name']} is being re-run (attempt {r['run_attempt']}, {r['status']}): {r['url']}" for r in j.unknown)
    elif j.verdict == "unknown" and not j.cancelled:  # a read gave None: never a green
        unknown = "a read of the jobs of a run or of a workflow file failed"
    else:
        unknown = None
    if j.red:
        return "red", [f"- {e.run['name']} ({e.run['conclusion']}): {e.run['url']}" for e in j.red], wakes, notes
    if wakes:
        # The wake stays, and the verdict stays `alarm`, but the judge's unknown is still said: a note, which alarm.sh prints as a warning.
        return "alarm", [line for w in wakes for line in w.text.splitlines() if line.startswith("  cap end:")], wakes, notes + ([f"the judge is unknown: {unknown}"] if unknown else [])
    if unknown:
        return "unknown", [unknown], wakes, notes
    if notes:
        return "unknown", ["; ".join(notes)], wakes, notes
    return "green", [], wakes, notes


def main(argv):
    p = argparse.ArgumentParser()
    p.add_argument("--judge", metavar="RUNS_JSON", help="print the alarm's verdict from the file of runs (needs --flows and --repo)")
    p.add_argument("--flows", metavar="FLOWS_JSON")
    p.add_argument("--repo")
    p.add_argument("--self", dest="own", default="", help="the alarm's own workflow name, left out of the runs")
    p.add_argument("--branch", default="main", help="the branch the runs are of, named in a wake's text")
    p.add_argument("--wakes", metavar="OUT_JSON", help="write the cap pass here, as {wakes: [{key, sha, text}], notes: [text]}")
    a = p.parse_args(argv)
    try:
        if a.judge:
            if not a.flows or not a.repo:
                raise ValueError("--judge needs --flows and --repo")
            with open(a.judge, encoding="utf-8") as f:
                rows = json.load(f)
            with open(a.flows, encoding="utf-8") as f:
                workflows = json.load(f)
            verdict, lines, wakes, notes = alarm_verdict(rows, workflows, a.repo, a.own, a.branch)
            if a.wakes:
                with open(a.wakes, "w", encoding="utf-8") as f:
                    json.dump({"wakes": [w._asdict() for w in wakes], "notes": notes}, f)
            print("\n".join([verdict, *lines]))
            return 0
        raise ValueError("--judge is the only command")
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        print(f"clear_rule: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
